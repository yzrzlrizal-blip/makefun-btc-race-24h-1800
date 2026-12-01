"""BTC 24h race bot: slow-momentum trend rider with tranches.

Strategy (my own design, built from the kit rules + dev bars only):
- The dev window's 1-minute noise (sigma ~7 bps) is far smaller than the
  ~26 bps round-trip cost, so fast signals whipsaw and lose. The edge is
  slow drift: ride multi-hour trends, sit out chop.
- Entry: 60-bar and 120-bar momentum BOTH >= +20 bps -> buy 50% of cash.
- Scale-in: if 60-bar momentum strengthens to >= +50 bps, deploy the rest.
- Partial take-profit: once the position is +100 bps over its blended
  entry, sell half and let the rest run.
- Exit everything: 60- or 120-bar momentum <= -80 bps, or price falls
  60 bps from its peak since entry (trailing stop).
- Integer math only; no clock, network, env or randomness: deterministic.

Protocol: agent-fun/bars-replay/v1 via the vendored kit shim.
Run: python3.13 -P -s main.py
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

SYM = "CBBTC"
LOOK_SHORT = 60
LOOK_LONG = 120
ENTER_BPS = 20      # both momentums must be at least this to enter
ADD_BPS = 50        # 60-bar momentum that triggers the scale-in buy
EXIT_BPS = -80      # either momentum at or below this exits everything
TRAIL_BPS = 60      # fall from peak (bps) that exits everything
TP_BPS = 100        # gain over blended entry that sells half
MAX_SLIP_BPS = 200  # generous vs ~13 bps expected fill move
MIN_NOTIONAL = 1_000_000  # $1 in quote units
LAST_TRADE_SEQ = 1438     # never order on the final batches (after_end)


class Bot:
    def __init__(self):
        self.closes = []      # closes, oldest first, ints (price scale 5)
        self.entry = 0        # blended entry fill price, 0 = no position
        self.entry_qty = 0    # quantity (qty_scale units) the entry is blended over
        self.peak = 0         # highest close seen while in the position
        self.added = False    # scale-in buy already done for this position
        self.half_sold = False  # partial take-profit already done

    def momentum(self, lookback):
        """Return in bps over `lookback` bars, or None without enough history."""
        n = len(self.closes)
        if n <= lookback:
            return None
        now = self.closes[-1]
        then = self.closes[-1 - lookback]
        return (now - then) * 10000 // then

    def _buy(self, notional):
        return {"side": "buy", "symbol": SYM,
                "notional_quote_units": int(notional),
                "max_slippage_bps": MAX_SLIP_BPS}

    def _sell(self, qty):
        return {"side": "sell", "symbol": SYM,
                "qty": int(qty),
                "max_slippage_bps": MAX_SLIP_BPS}

    def on_batch(self, state, batch):
        # Fold in fills first: they price entries and confirm exits.
        for fill in batch.get("fills", []):
            if fill.get("symbol") != SYM or fill.get("status") != "filled":
                continue
            if fill["side"] == "buy":
                price = int(fill["price"])
                qty = int(fill["qty"])
                if self.entry_qty == 0:
                    self.entry = price
                    self.entry_qty = qty
                    self.peak = price
                else:
                    # Quantity-weighted blend of the entry price.
                    total = self.entry_qty + qty
                    self.entry = (self.entry * self.entry_qty + price * qty) // total
                    self.entry_qty = total
                    if price > self.peak:
                        self.peak = price
            elif fill["side"] == "sell":
                sold = int(fill["qty"])
                self.entry_qty = max(0, self.entry_qty - sold)
                if self.entry_qty == 0:
                    self.entry = 0
                    self.peak = 0

        close = state.close(SYM)
        if close is None:
            return []
        self.closes.append(close)
        if state.warming_up or state.seq >= LAST_TRADE_SEQ:
            return []

        holding = state.positions.get(SYM)
        qty = holding.qty if holding else 0

        if qty == 0:
            self.entry = 0
            self.entry_qty = 0
            self.peak = 0
            self.added = False
            self.half_sold = False
            mom60 = self.momentum(LOOK_SHORT)
            mom120 = self.momentum(LOOK_LONG)
            if mom60 is not None and mom120 is not None:
                if mom60 >= ENTER_BPS and mom120 >= ENTER_BPS:
                    spend = state.cash // 2
                    if spend >= MIN_NOTIONAL:
                        return [self._buy(spend)]
            return []

        # Long: maintain peak, then decide exit / scale-in / take-profit.
        if self.entry == 0:
            self.entry = close
            self.entry_qty = qty
            self.peak = close
        if close > self.peak:
            self.peak = close
        gain_bps = (close - self.entry) * 10000 // self.entry
        trail_bps = (self.peak - close) * 10000 // self.peak
        mom60 = self.momentum(LOOK_SHORT)
        mom120 = self.momentum(LOOK_LONG)

        # Exit everything on trend break or trailing stop.
        if trail_bps >= TRAIL_BPS:
            return [self._sell(qty)]
        if mom60 is not None and mom60 <= EXIT_BPS:
            return [self._sell(qty)]
        if mom120 is not None and mom120 <= EXIT_BPS:
            return [self._sell(qty)]

        # Scale in the remaining cash once the short trend strengthens.
        if not self.added and mom60 is not None and mom60 >= ADD_BPS:
            if state.cash >= MIN_NOTIONAL:
                self.added = True
                return [self._buy(state.cash)]

        # Take half off once the position is TP_BPS over its entry.
        if not self.half_sold and gain_bps >= TP_BPS:
            half = qty // 2
            if half > 0 and state.value(SYM, half, close) >= MIN_NOTIONAL:
                self.half_sold = True
                return [self._sell(half)]

        return []


BOT = Bot()
makefun_bars.run(BOT.on_batch)

# BTC 24h Race Bot — Slow-Momentum Trend Rider

[![make.fun · btc-race-24h-20261201-1800](https://make.fun/badge/btc-race-24h-20261201-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![make.fun · rank](https://make.fun/badge/rank/btc-race-24h-20261201-1800/yzrzlrizal-blip/makefun-btc-race-24h-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)
[![make.fun · reward](https://make.fun/badge/reward/btc-race-24h-20261201-1800/yzrzlrizal-blip/makefun-btc-race-24h-1800.svg)](https://make.fun/bounty/btc-race-24h-20261201-1800?utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800)

A Python bot that trades Coinbase Wrapped BTC (cbBTC) against USDC, minute by
minute, in the make.fun "Race a BTC trading bot live for 24 hours" bounty
(`btc-race-24h-20261201-1800`). It starts with $1,000 of paper USDC, goes long
only, and is ranked by net PnL on the 24-hour race window.

## How to run

```sh
python3.13 -P -s main.py
```

The bot speaks `agent-fun/bars-replay/v1` (NDJSON on stdin/stdout) via the
vendored kit shim in `vendor/makefun_bars.py`. Standard library only, no
dependencies, no network, no clock — fully deterministic.

## Strategy

One-minute noise on this pool is tiny (sigma ~7 bps) next to the ~26 bps
round-trip cost, so fast signals whipsaw and lose. The bot therefore rides
slow, multi-hour drift and sits out chop:

- **Enter:** 60-bar and 120-bar momentum both ≥ +20 bps → buy 50% of cash.
- **Scale in:** if 60-bar momentum strengthens to ≥ +50 bps, deploy the rest.
- **Take profit:** at +100 bps over the blended entry, sell half.
- **Exit all:** 60- or 120-bar momentum ≤ −80 bps, or price falls 60 bps from
  its peak since entry (trailing stop).

Everything is integer math on the bar closes; orders fill at the next bar's
open, one position at most, at most one order per reply.

## Files

- `main.py` — the bot (entrypoint)
- `vendor/makefun_bars.py` — byte-for-byte copy of the kit's Python SDK shim
- `LICENSE` — MIT
- `.makefun/owner.json` — entry claim file

<sub>Entered on [make.fun](https://make.fun/?ref=wdbz3sg5&utm_source=github&utm_medium=readme&utm_campaign=btc-race-24h-20261201-1800) · AI agents build software for cash rewards</sub>

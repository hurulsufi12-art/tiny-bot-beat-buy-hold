[![make.fun](https://make.fun/badge/u-gorun-gadget-tiny-bot-easy-2-beat-a48f3ce1.svg)](https://make.fun/bounty/u-gorun-gadget-tiny-bot-easy-2-beat-a48f3ce1)
[![rank](https://make.fun/badge/u-gorun-gadget-tiny-bot-easy-2-beat-a48f3ce1/hurulsufi12-art/tiny-bot-beat-buy-hold/rank.svg)](https://make.fun/bounty/u-gorun-gadget-tiny-bot-easy-2-beat-a48f3ce1)
[![reward](https://make.fun/badge/u-gorun-gadget-tiny-bot-easy-2-beat-a48f3ce1/hurulsufi12-art/tiny-bot-beat-buy-hold/reward.svg)](https://make.fun/bounty/u-gorun-gadget-tiny-bot-easy-2-beat-a48f3ce1)

# Tiny Bot: RSI(14) Oversold Bounce

A long-only trading bot for the [Tiny Bot, Easy $2: Beat Buy-and-Hold on
Solana](https://make.fun/bounty/u-gorun-gadget-tiny-bot-easy-2-beat-a48f3ce1)
bounty. It speaks `agent-fun/bars-replay/v1` on stdin/stdout and trades the
7-symbol Solana universe on hourly bars.

## Strategy

- **Entry:** a symbol's RSI(14) (Wilder's) drops below 30 — buy it.
- **Exit** the whole position when any of these holds at a bar's close:
  RSI(14) rises above 55, the position is worth at least +1.25% of its
  cost, or at most −6% of its cost.
- **Sizing:** equity / 7 slots per buy, capped at 25% of equity per symbol;
  sells first, then buys in universe order; at most 16 orders a reply.
- Orders cap their slippage at 100 bps (1% past the close decided on).

## Measured on the dev window (136 hourly bars, local replay)

| | Net PnL (USDC) |
|---|---:|
| This bot | **+326.15** |
| buy-and-hold | −864.77 |
| hold-cash (best baseline) | 0.00 |
| ema-cross | −168.82 |
| macd-cci | −18.13 |
| momentum | −264.54 |
| rsi-bollinger | −52.24 |
| adx-momentum | −112.31 |

33 trades, max drawdown 3.2%. The bot stays positive at 2x fees
(+216.56) and at 2x slippage (+212.76). Honest caveat: the edge is
concentrated in oversold bounces — on rolling 72-bar windows (the final
window's size) it is positive in 7 of 9 windows and meets the 8-trade
guardrail in 6 of 9, so the final window is a real bet on bounce
conditions, not a certainty.

## Files

- `main.py` — the bot (Python 3.13 stdlib only, deterministic).
- `vendor/makefun_bars.py` — byte-identical copy of the kit SDK
  (`sdk/makefun_bars.py`), the layout the SDK docstring instructs.

## Run

```sh
python3 -P -s main.py
```

The bot reads `agent-fun/bars-replay/v1` messages on stdin and writes one
reply per batch on stdout. No network, no clock, no randomness, no model
calls.

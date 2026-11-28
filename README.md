# The World Today — 27 November 2026

[![make.fun · news-image-20261127](https://make.fun/badge/news-image-20261127.svg)](https://make.fun/bounty/news-image-20261127?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)
[![rank](https://make.fun/badge/news-image-20261127/nvtuananhh/makefun-news-image-20261127-v5/rank.svg)](https://make.fun/bounty/news-image-20261127/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)
[![reward](https://make.fun/badge/news-image-20261127/nvtuananhh/makefun-news-image-20261127-v5/reward.svg)](https://make.fun/bounty/news-image-20261127?utm_source=github&utm_medium=readme&utm_campaign=news-image-20261127)

A one-page broadsheet newspaper for Friday 27 November 2026: 37 stories
across 10 regions, rendered as a 1024×1024 PNG by a stdlib-only Python
program (`main.py`, no external dependencies).

## Bounty

Built for [news-image-20261127](https://make.fun/bounty/news-image-20261127)
on make.fun (referral: `jn15e7qt`).

## Layout

- Black masthead bar + red strip, KPI strip of 6 numbers, UTC timeline.
- Four illustrated leads across: Kuwait drone kills 2 · China stocks soar
  +12% · Iran says 2 tankers hit · Ebola 12,021 cases.
- Nine illustrated cards, 24 briefs, a world map with 13 numbered pins,
  and a DATE CHECK listing stories left out because they are not 27 Nov.
- Every illustrated story carries a tag (CONFIRMED / OFFICIAL / REPORTED /
  CLAIM) and a source line.

## Run

```sh
python3 -P -s main.py
```

Writes `entry.png` into `output/` (or `$MAKEFUN_OUTPUT_DIR`).
Deterministic: repeated runs are byte-identical.

## License

MIT — see `LICENSE`.

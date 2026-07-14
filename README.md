# DW735 Price Tracker

Static GitHub Pages dashboard tracking DEWALT DW735X (new) and DW735R (factory
reconditioned) 13" planers against a $650.00 buy target across 14 retailers,
with a 5-year rolling verified-price history.

## Architecture

```
[price checker]                [this repo]                      [browser]
Claude scheduled task  --->  runs/incoming.json  --push-->  GitHub Action
(or any automation)          applies run, commits            data/*.json
                             data/prices.json                     |
                             data/history.json   <--- fetched on every
                                                       page load (no cache)
```

- `index.html` fetches `data/prices.json` and `data/history.json` with a
  cache-busting query string on **every page load**, so each visit shows the
  most recently committed check — no rebuild needed.
- The page itself cannot check retailer prices live (static hosting has no
  server side, and retailer sites block cross-origin browser requests), so
  "refreshed on load" means "latest committed data on load."
- Historical lows are computed client-side from the 5-year rolling log.

## Setup

1. Create a GitHub repo, push these files, enable **Settings → Pages →
   Deploy from branch** (main, `/` root).
2. Point the daily automation at the repo: it should PUT a `runs/incoming.json`
   (format documented in `scripts/apply_run.py`) via the GitHub contents API
   using a fine-grained personal access token scoped to this repo with
   `contents: read/write`. The push triggers the workflow, which merges the
   run, prunes history older than 5 years, and commits.
3. Alternatively, run `python3 scripts/apply_run.py runs/incoming.json`
   locally and push.

## Manual refresh

The **Actions → Apply price-check run → Run workflow** button (also in the
GitHub mobile app) re-applies any pending run. Do not embed a refresh button
in the page itself — it would require shipping a write-capable token to every
visitor's browser.

## Data integrity rules (enforced by `scripts/apply_run.py`)

- A price displays as current only if verified on the run date shown.
- Unverified rows have their price cleared — never carried forward.
- MAP-hidden rows are tagged explicitly.
- Verified prices append to `data/history.json`; entries older than 5 years
  are pruned on each run.

## Keep-alive note

GitHub disables `schedule`-triggered workflows in public repos after 60 days
without repository activity. Daily data commits count as activity, so this is
only a concern if the checker stops pushing.

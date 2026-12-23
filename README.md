# osrs-mcp

An MCP server for looking up Old School RuneScape players, Grand Exchange prices, and wiki pages. It pulls from four public APIs so you don't have to wire them up yourself:

- WiseOldMan for stats, gains, records, achievements, competitions, groups, and name history
- RuneLite Sync for quests, diaries, combat achievements, music tracks, and collection log (only works if the player has synced via the RuneLite WikiSync plugin)
- OSRS Wiki API for search and page lookups
- OSRS Wiki real-time prices API for Grand Exchange data and price history

## Hosted endpoint

There's a public instance up at `https://osrs-mcp.fen.gg/mcp` with no auth. Point any MCP client that supports streamable HTTP at it and you're sorted. If you're planning to hammer it, run your own copy instead.

## Running it locally

Requires Python 3.12+ and `uv`:

```bash
git clone https://github.com/fenneh/osrs-mcp && cd osrs-mcp
uv sync
```

By default it speaks stdio, which is what most desktop MCP clients want. To wire it into Claude Code:

```json
{
  "mcpServers": {
    "osrs": {
      "command": "uv",
      "args": ["--directory", "/path/to/osrs-mcp", "run", "python", "-m", "osrs_mcp"]
    }
  }
}
```

If you want streamable HTTP instead:

```bash
uv run python -m osrs_mcp --http --port 3000
# Endpoint: http://localhost:3000/mcp
```

You can also pass `--host` (or set `OSRS_MCP_HOST` and `PORT`, which default to `0.0.0.0` and `3000`). There's a `Dockerfile` in the root if you'd rather stick it in a container.

## Tools

### Player

- `get_player(username, sections?)` - combined snapshot from WiseOldMan (`overview`, `skills`, `bosses`, `activities`) and RuneLite Sync (`quests`, `diaries`, `combat_achievements`, `music`, `collection_log`). Skips `music` and `collection_log` by default because they're massive and rarely what you asked for.
- `get_player_gains(username, period?, metric?, start_date?, end_date?)` - XP, boss kill, or activity gains over a period (`5min`, `day`, `week`, `month`, `year`) or an ISO date range.
- `get_player_records(username, period?, metric?)` - personal best records from WiseOldMan.
- `get_player_achievements(username, include_progress?)` - completed WiseOldMan milestones, plus in-progress ones if `include_progress` is true.
- `get_player_competitions(username, status?)` - competitions the player is in, optionally filtered to `upcoming`, `ongoing`, or `finished`.
- `get_player_groups(username)` - clans and groups the player belongs to.
- `get_player_name_history(username)` - past display names.
- `update_player(username)` - asks WiseOldMan to refresh from the OSRS hiscores. Rate-limited upstream to about once per 60 seconds per player.

### Wiki

- `wiki_search(query, limit?)` - search `oldschool.runescape.wiki`.
- `wiki_page(title, format?)` - fetch a page as `wikitext` (default, much easier for an LLM to read) or `html`. Follows redirects and returns `null` if the page doesn't exist.

### Grand Exchange

- `ge_item(name_or_id)` - current high/low prices plus item metadata (buy limit, alch values, examine text). Checks numeric ID and exact name first, then falls back to substring matching, so `whip` finds `Abyssal whip`.
- `ge_item_history(name_or_id, timestep?)` - historical price and volume timeseries. `timestep` is `5m`, `1h` (default), `6h`, or `24h`.

## Tests

Everything runs offline with mocked HTTP via `respx`:

```bash
uv run pytest
```

## Docs and links

- [`llms.txt`](llms.txt) - full tool signatures, return shapes, CLI flags, and env vars (built for agents integrating this, or if you just want the dry reference)
- [`AGENTS.md`](AGENTS.md) - repo layout, gotchas, and dev commands for coding agents working in here

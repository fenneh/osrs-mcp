# AGENTS.md

Guide for coding agents working in the `osrs-mcp` repository.
For MCP tool reference, CLI usage, and runtime behaviour, see `llms.txt`.

## Dev commands

```bash
uv sync --frozen
uv run pytest -v
uv run ruff check .
uv run ruff format --check .
uv run ty check src/
```

All tests run offline using `respx` HTTP mocks and `fastmcp.Client(mcp)` in-process; never hit live upstream APIs in unit tests. CI runs lint (`.github/workflows/lint.yml`), tests (`.github/workflows/test.yml`), and typecheck (`.github/workflows/typecheck.yml`) on Python 3.12.

## Repository layout

```text
src/osrs_mcp/
  __init__.py          # Package version (__version__)
  __main__.py          # CLI entrypoint (`python -m osrs_mcp`) for stdio or --http
  server.py            # FastMCP("osrs-mcp") instance + tool registration trigger
  clients.py           # Module-level singleton clients (wom, runelite, wiki, prices)
  wiseoldman.py        # WiseOldManClient + WiseOldManError
  runelite.py          # RuneLiteSyncClient + RuneLiteSyncError
  wiki.py              # WikiClient + WikiError
  prices.py            # PricesClient (24h cached /mapping) + PricesError
  tools/
    __init__.py        # Imports all 12 tool modules to execute @mcp.tool decorators
    get_player.py
    get_player_gains.py
    get_player_records.py
    get_player_achievements.py
    get_player_competitions.py
    get_player_groups.py
    get_player_name_history.py
    update_player.py
    wiki_search.py
    wiki_page.py
    ge_item.py
    ge_item_history.py
tests/
  test_clients.py      # Direct async client tests with respx
  test_tools.py        # End-to-end FastMCP tool tests with respx
Dockerfile             # Container image running `python -m osrs_mcp --http` on $PORT
pyproject.toml         # Hatchling build, deps, ruff and pytest config
```

## Key invariants

1. **Tool registration via import side effects (`server.py`, `tools/__init__.py`)**:
   - `server.py` calls `_register_tools()`, which imports `osrs_mcp.tools`. Each tool file registers itself with `@mcp.tool` at import time.
   - Adding a new file under `src/osrs_mcp/tools/` will NOT register the tool unless it is imported in `src/osrs_mcp/tools/__init__.py`. Update `tests/test_tools.py::test_lists_all_twelve_tools` when adding or renaming tools.
2. **Singleton clients and mapping cache (`clients.py`, `prices.py`)**:
   - `wom`, `runelite`, `wiki`, and `prices` are constructed once at import time in `clients.py`.
   - `PricesClient.mapping()` caches `/mapping` in memory for 24 hours (`MAPPING_TTL_SECONDS = 24 * 3600`) guarded by an `asyncio.Lock`. In tests that invoke `ge_item` or `ge_item_history` through `mcp`, cached entries from an earlier test stay in `clients.prices._mapping_cache` unless reset.
3. **Selective concurrent upstream calls (`tools/get_player.py`, `tools/get_player_achievements.py`)**:
   - `get_player` MUST only call `wom.player()` when at least one WOM section is requested, and MUST only call `runelite.sync()` when at least one wiki section is requested. When both are needed, fetch them concurrently with `asyncio.gather()`.
   - `DEFAULT_SECTIONS` intentionally excludes `music` and `collection_log` because those payloads are very large.
4. **Upstream error and missing-data conventions**:
   - `RuneLiteSyncClient.sync()` returns `None` on HTTP 404 (players without the RuneLite WikiSync plugin); other 4xx/5xx responses raise `RuneLiteSyncError`. `get_player` translates `None` into `wiki_sync_status: "not_found"` with requested wiki sections set to `None`.
   - `WikiClient.page()` returns `None` when the MediaWiki response contains an `"error"` key.
   - `update_player` catches `WiseOldManError` and returns `{"error": e.message, "status": e.status}` so rate-limit failures (~1/60s per player) return cleanly to MCP clients.
   - `ge_item` and `ge_item_history` return `{"error": "item not found: ..."}` when `prices.resolve()` returns `None`.
5. **Descriptive User-Agent header**:
   - All four clients send `User-Agent: osrs-mcp/0.1 (+https://github.com/fenneh/osrs-mcp)`. WiseOldMan and the OSRS Wiki/Prices APIs expect a descriptive User-Agent and may block generic HTTP client defaults; keep this header on all upstream clients.
6. **Module invocation only**:
   - `pyproject.toml` does not define `[project.scripts]`. Run the server with `uv run python -m osrs_mcp` (or `python -m osrs_mcp`).

## Style and conventions

- Python 3.12+ with standard typing (`list[...]`, `dict[...]`, `X | None`, `Literal[...]`).
- Ruff lint config in `pyproject.toml`: `select = ["E", "F", "I"]`. Always run `uv run ruff check .` and `uv run ruff format --check .`.
- Type checking runs with `ty` (`uv run ty check src/`).
- Pytest uses `asyncio_mode = "auto"` in `pyproject.toml`, so `async def test_*` functions do not need `@pytest.mark.asyncio`.
- Keep each MCP tool in its own module under `src/osrs_mcp/tools/` matching the tool name.

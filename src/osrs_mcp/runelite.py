from typing import Any
from urllib.parse import quote

import httpx

BASE_URL = "https://sync.runescape.wiki"
USER_AGENT = "osrs-mcp/0.1 (+https://github.com/fenneh/osrs-mcp)"


class RuneLiteSyncError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"RuneLite sync {status}: {message}")
        self.status = status
        self.message = message


class RuneLiteSyncClient:
    def __init__(self, client: httpx.AsyncClient):
        self._client = client

    @classmethod
    def build(cls) -> "RuneLiteSyncClient":
        client = httpx.AsyncClient(
            base_url=BASE_URL,
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=httpx.Timeout(20.0, connect=5.0),
        )
        return cls(client)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def sync(
        self, username: str, profile: str = "STANDARD"
    ) -> dict[str, Any] | None:
        encoded_user = _encode_segment(username, "username")
        encoded_profile = _encode_segment(profile, "profile")
        resp = await self._client.get(
            f"/runelite/player/{encoded_user}/{encoded_profile}"
        )
        if resp.status_code == 404:
            return None
        if resp.status_code >= 400:
            raise RuneLiteSyncError(resp.status_code, resp.text or resp.reason_phrase)
        try:
            data = resp.json()
        except ValueError as e:
            raise RuneLiteSyncError(
                resp.status_code, "Invalid JSON response from RuneLite sync"
            ) from e
        if data is None:
            return None
        if not isinstance(data, dict):
            raise RuneLiteSyncError(
                resp.status_code, "Unexpected response format from RuneLite sync"
            )
        return data


def _encode_segment(value: str, name: str) -> str:
    cleaned = value.strip()
    if not cleaned or cleaned in {".", ".."}:
        raise ValueError(f"{name} must be a non-empty valid path segment")
    return quote(cleaned, safe="")

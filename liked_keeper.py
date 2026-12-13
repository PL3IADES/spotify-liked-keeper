#!/usr/bin/env python3
"""Keep a small Spotify Liked Songs library while archiving overflow by week.

This has no third-party dependencies and is designed for GitHub Actions. It is
safe to run repeatedly: it confirms every archived URI is in its private
playlist before removing it from Liked Songs.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import datetime

API = "https://api.spotify.com/v1"
TOKEN = "https://accounts.spotify.com/api/token"
PLAYLIST_BATCH = 100
LIBRARY_BATCH = 20  # Current /me/library URI limit.


def fail(message: str) -> None:
    raise SystemExit(f"ERROR: {message}")


def take(items: list, size: int):
    for index in range(0, len(items), size):
        yield items[index : index + size]


def request_token(client_id: str, refresh_token: str) -> str:
    data = urllib.parse.urlencode({"grant_type": "refresh_token", "client_id": client_id, "refresh_token": refresh_token}).encode()
    request = urllib.request.Request(TOKEN, data, {"Content-Type": "application/x-www-form-urlencoded"})
    try:
        with urllib.request.urlopen(request) as response:
            return json.load(response)["access_token"]
    except urllib.error.HTTPError as error:
        fail(f"Spotify token refresh failed ({error.code}). Reauthorize and replace SPOTIFY_REFRESH_TOKEN.")


class Spotify:
    def __init__(self, token: str):
        self.token = token

    def request(self, method: str, path: str, body: dict | None = None, query: dict | None = None):
        url = API + path
        if query:
            url += "?" + urllib.parse.urlencode(query)
        data = json.dumps(body).encode() if body is not None else None
        headers = {"Authorization": f"Bearer {self.token}", "Accept": "application/json"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        for attempt in range(6):
            try:
                with urllib.request.urlopen(urllib.request.Request(url, data, headers, method=method)) as response:
                    raw = response.read()
                    return json.loads(raw) if raw else None
            except urllib.error.HTTPError as error:
                if error.code == 429 and attempt < 5:
                    time.sleep(int(error.headers.get("Retry-After", "2")) + 1)
                    continue
                fail(f"Spotify {method} {path} failed ({error.code}): {error.read().decode(errors='replace')}")

    def pages(self, path: str) -> list[dict]:
        output, offset = [], 0
        while True:
            page = self.request("GET", path, query={"limit": 50, "offset": offset})
            output.extend(page["items"])
            if not page.get("next"):
                return output
            offset += len(page["items"])

    def liked(self) -> list[dict]:
        records = []
        for saved in self.pages("/me/tracks"):
            track = saved.get("track") or {}
            if track.get("uri") and saved.get("added_at"):
                records.append({"uri": track["uri"], "added_at": saved["added_at"]})
        return sorted(records, key=lambda item: item["added_at"], reverse=True)

    def user_playlists(self) -> list[dict]:
        return self.pages("/me/playlists")

    def playlist_uris(self, playlist_id: str) -> set[str]:
        output, offset = set(), 0
        while True:
            page = self.request("GET", f"/playlists/{playlist_id}/items", query={"limit": 50, "offset": offset})
            output.update(item["item"]["uri"] for item in page["items"] if item.get("item") and item["item"].get("uri"))
            if not page.get("next"):
                return output
            offset += len(page["items"])

    def archive_playlist(self, label: str, known: dict[str, dict]) -> dict:
        name = f"Liked archive — {label}"
        if name in known:
            return known[name]
        playlist = self.request("POST", "/me/playlists", {"name": name, "description": f"Automatically archived Spotify Liked Songs from ISO week {label}.", "public": False, "collaborative": False})
        known[name] = playlist
        print(f"Created private playlist: {name}")
        return playlist


def week_label(timestamp: str) -> str:
    moment = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    year, week, _ = moment.isocalendar()
    return f"{year}-W{week:02d}"


def main() -> None:
    client_id = os.environ.get("SPOTIFY_CLIENT_ID")
    refresh_token = os.environ.get("SPOTIFY_REFRESH_TOKEN")
    try:
        keep = int(os.environ.get("KEEP_COUNT", "150"))
    except ValueError:
        fail("KEEP_COUNT must be a positive integer.")
    if not client_id or not refresh_token:
        fail("Set SPOTIFY_CLIENT_ID and SPOTIFY_REFRESH_TOKEN.")
    if keep < 1:
        fail("KEEP_COUNT must be at least 1.")

    spotify = Spotify(request_token(client_id, refresh_token))
    liked = spotify.liked()
    overflow = liked[keep:]
    print(f"Liked Songs: {len(liked)}; retaining newest {keep}; archive candidates: {len(overflow)}.")
    if not overflow:
        return

    groups: dict[str, list[str]] = defaultdict(list)
    for item in overflow:
        groups[week_label(item["added_at"])].append(item["uri"])
    user_id = spotify.request("GET", "/me")["id"]
    known = {
        playlist["name"]: playlist
        for playlist in spotify.user_playlists()
        if playlist.get("owner", {}).get("id") == user_id
    }
    confirmed: list[str] = []
    for label, uris in groups.items():
        playlist = spotify.archive_playlist(label, known)
        present = spotify.playlist_uris(playlist["id"])
        needed = [uri for uri in uris if uri not in present]
        for batch in take(needed, PLAYLIST_BATCH):
            spotify.request("POST", f"/playlists/{playlist['id']}/items", {"uris": batch})
        present = spotify.playlist_uris(playlist["id"])
        absent = set(uris) - present
        if absent:
            fail(f"{len(absent)} item(s) did not verify in Liked archive — {label}; no songs were removed from Liked Songs.")
        confirmed.extend(uris)
        print(f"Verified Liked archive — {label}: {len(uris)} track(s).")

    for batch in take(confirmed, LIBRARY_BATCH):
        spotify.request("DELETE", "/me/library", query={"uris": ",".join(batch)})
    remaining = {item["uri"] for item in spotify.liked()}
    still_liked = set(confirmed) & remaining
    if still_liked:
        fail(f"Removal verification failed: {len(still_liked)} archived track(s) remain liked.")
    print(f"Complete. {len(remaining)} liked songs remain.")


if __name__ == "__main__":
    main()

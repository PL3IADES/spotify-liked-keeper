# Spotify Liked Keeper

Keep your Spotify Liked Songs list small, current, and downloaded without losing your history. This free, dependency-free GitHub Actions automation retains your newest 150 liked songs and moves older songs into private weekly archive playlists.

For example, songs from the overflow of Liked Songs land in `Liked archive — 2026-W50`. The tool verifies every song is present in its archive before unliking it.

## What it does

- Runs daily in GitHub Actions, independently of any personal computer.
- Does nothing while Liked Songs has 150 or fewer tracks.
- Archives only the oldest excess tracks, grouped by ISO week.
- Appends safely to an archive playlist that already exists.
- Verifies archive membership before removing Liked Songs entries, then verifies the removal.
- Uses only Python's standard library.

## Spotify folder limitation

Spotify playlist folders are not available in the Web API: apps cannot create folders or place playlists inside them. Create an archive folder (for example, `Liked Songs Archive`) in Spotify yourself, then occasionally drag the `Liked archive — …` playlists into it. The playlists remain private and visible in your Spotify library.

## Deploy your own copy

1. Fork this repository or create a public repository from it.
2. Create or reuse a Spotify developer app, and add an HTTPS callback URL you control for the initial authorization. A local PKCE callback works well too: `http://127.0.0.1:8888/callback`.
3. Obtain a Spotify **user refresh token** with these scopes: `user-library-read`, `user-library-modify`, `playlist-read-private`, and `playlist-modify-private`.
4. In GitHub: **Settings → Secrets and variables → Actions**, add:
   - `SPOTIFY_CLIENT_ID`
   - `SPOTIFY_REFRESH_TOKEN`
5. Enable the `Keep Liked Songs small` workflow and run it once with **Actions → Run workflow**.

The repository must stay public for free GitHub-hosted Actions minutes. GitHub disables schedules after 60 days without repository activity; this project includes a small monthly heartbeat workflow that commits only a timestamp to keep its schedules alive.

### Reusing an existing local authorization

If you have an existing app `.env.local` and a token file made by the companion bootstrap tool, run this after publishing the repository:

```bash
python3 setup_github_secrets.py \
  --repo YOUR_GITHUB_USER/spotify-liked-keeper \
  --credentials-file /path/to/.env.local \
  --token-file /path/to/.spotify-token.json
```

It passes the values directly to `gh secret set` and never prints them. `gh auth login` must already have access to that repository.

## Configuration

Set `KEEP_COUNT` in `.github/workflows/archive.yml` to change the retained count; the default is `150`.

## Maintenance

Spotify refresh tokens can expire or be revoked. If a workflow reports a token-refresh failure, authorize again and replace the `SPOTIFY_REFRESH_TOKEN` secret. Never commit either secret or put it in an issue, pull request, or workflow log.

## Local run

```bash
export SPOTIFY_CLIENT_ID='...'
export SPOTIFY_REFRESH_TOKEN='...'
export KEEP_COUNT=150
python3 liked_keeper.py
```

## License

[MIT](LICENSE)

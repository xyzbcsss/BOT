# Custom Discord Bot

Everything is in **`bot.py`** — one flat file, plus `storage.py` next to it. No subfolders, so uploading or editing individual files on GitHub is simple: just these 4 files, all at the repo root.

- **Moderation** — `ban`, `unban`, `kick`, `mute`/`unmute`, `warn`, `warnings`, `clearwarnings`
- **Auto-responses** — `addresponse`, `removeresponse`, `responses` (exact-match trigger → reply)
- **Roles** — `setautorole`/`removeautorole` (assigns a role on join), `role` (toggles a role on a member), `createrole`, `deleterole`
- **Roblox daily stats** — `setmilestone`, `removemilestone`, `milestonestatus`: posts one daily stats update for a tracked Roblox game to a channel
- **Info** — `commands` (alias `cmds`): lists everything, grouped by category

All commands work both as `,prefix` commands and as `/slash` commands.

## Files

```
bot.py            <- everything: all commands, all logic
storage.py        <- tiny JSON read/write helper used by bot.py
requirements.txt  <- dependencies
.env.example      <- template for local testing (Railway uses its own Variables tab instead)
```

## Setup

1. **Create a bot application**
   - discord.com/developers/applications → New Application
   - Bot tab → Reset Token → copy it
   - Under **Privileged Gateway Intents**, enable **Server Members Intent** and **Message Content Intent**

2. **Invite it**
   - OAuth2 → URL Generator → scopes `bot` + `applications.commands`
   - Bot permissions: `Ban Members`, `Kick Members`, `Moderate Members`, `Manage Roles`, `Manage Messages`, `Send Messages`, `Read Message History`
   - Open the generated URL, add it to your server
   - In Server Settings → Roles, drag the bot's role **above** any role it needs to manage

3. **Run it**
   - Locally: `pip install -r requirements.txt`, copy `.env.example` → `.env` with your token, `python bot.py`
   - On Railway: push these 4 files to a GitHub repo, set `DISCORD_TOKEN` in the Variables tab, deploy

## Notes

- Data (warnings, auto-responses, autorole config, milestone config) is stored as JSON files in a `/data` folder created automatically at runtime.
- Roblox daily stats: get the place ID from the game's URL (`roblox.com/games/PLACE_ID/Game-Name`). The bot posts one update per day (checked hourly).
- To edit anything later, just open the single file on GitHub and use the pencil icon — no folder structure to worry about.

"""
All-in-one Discord bot.

Everything lives in this one file on purpose — no cogs/ subfolder,
no package imports, so uploading/editing on GitHub is just this file
plus storage.py sitting next to it. Nothing to drag-and-drop as a folder.

Features:
  - Moderation: ban, unban, kick, mute/unmute, warn, warnings, clearwarnings
  - Auto-responses: addresponse, removeresponse, responses
  - Roles: setautorole, removeautorole, role (toggle), createrole, deleterole
  - Roblox daily stats: setmilestone, removemilestone, milestonestatus
  - commands: lists everything, grouped by category
"""
import os
import datetime as dt
import logging

import aiohttp
import discord
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

import storage

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------
load_dotenv()

TOKEN = os.getenv("DISCORD_TOKEN")
PREFIX = os.getenv("COMMAND_PREFIX", ",")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
log = logging.getLogger("bot")

intents = discord.Intents.default()
intents.members = True
intents.message_content = True

bot = commands.Bot(command_prefix=PREFIX, intents=intents, help_command=None)


def _dm_ok(member: discord.Member) -> bool:
    return not member.bot


# ---------------------------------------------------------------------------
# Moderation
# ---------------------------------------------------------------------------
WARN_STORE = "warnings"


class Moderation(commands.Cog):
    """Ban / kick / mute / warn commands."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="ban", description="Ban a member from the server.")
    @app_commands.describe(member="Member to ban", reason="Reason for the ban")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def ban(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
            return await ctx.send("You can't ban someone with an equal or higher role than you.")
        if _dm_ok(member):
            try:
                await member.send(f"You were banned from **{ctx.guild.name}**. Reason: {reason}")
            except discord.HTTPException:
                pass
        await ctx.guild.ban(member, reason=f"{reason} | by {ctx.author}")
        embed = discord.Embed(title="Member Banned", color=discord.Color.red())
        embed.add_field(name="User", value=f"{member} ({member.id})", inline=False)
        embed.add_field(name="Reason", value=reason, inline=False)
        embed.set_footer(text=f"Banned by {ctx.author}")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="unban", description="Unban a user by ID.")
    @app_commands.describe(user_id="The user ID to unban", reason="Reason for the unban")
    @commands.has_permissions(ban_members=True)
    @commands.bot_has_permissions(ban_members=True)
    async def unban(self, ctx: commands.Context, user_id: str, *, reason: str = "No reason provided"):
        try:
            user = await self.bot.fetch_user(int(user_id))
        except (ValueError, discord.NotFound):
            return await ctx.send("Couldn't find that user ID.")
        await ctx.guild.unban(user, reason=f"{reason} | by {ctx.author}")
        await ctx.send(f"Unbanned **{user}**.")

    @commands.hybrid_command(name="kick", description="Kick a member from the server.")
    @app_commands.describe(member="Member to kick", reason="Reason for the kick")
    @commands.has_permissions(kick_members=True)
    @commands.bot_has_permissions(kick_members=True)
    async def kick(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        if member.top_role >= ctx.author.top_role and ctx.author.id != ctx.guild.owner_id:
            return await ctx.send("You can't kick someone with an equal or higher role than you.")
        if _dm_ok(member):
            try:
                await member.send(f"You were kicked from **{ctx.guild.name}**. Reason: {reason}")
            except discord.HTTPException:
                pass
        await ctx.guild.kick(member, reason=f"{reason} | by {ctx.author}")
        embed = discord.Embed(title="Member Kicked", color=discord.Color.orange())
        embed.add_field(name="User", value=f"{member} ({member.id})", inline=False)
        embed.add_field(name="Reason", value=reason, inline=False)
        embed.set_footer(text=f"Kicked by {ctx.author}")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="mute", description="Timeout a member for a number of minutes.")
    @app_commands.describe(member="Member to mute", minutes="Duration in minutes (default 10)", reason="Reason")
    @commands.has_permissions(moderate_members=True)
    @commands.bot_has_permissions(moderate_members=True)
    async def mute(self, ctx: commands.Context, member: discord.Member, minutes: int = 10, *, reason: str = "No reason provided"):
        if minutes <= 0 or minutes > 40320:
            return await ctx.send("Duration must be between 1 minute and 28 days.")
        until = discord.utils.utcnow() + dt.timedelta(minutes=minutes)
        await member.timeout(until, reason=f"{reason} | by {ctx.author}")
        embed = discord.Embed(title="Member Muted", color=discord.Color.dark_gold())
        embed.add_field(name="User", value=f"{member} ({member.id})", inline=False)
        embed.add_field(name="Duration", value=f"{minutes} minute(s)", inline=True)
        embed.add_field(name="Reason", value=reason, inline=False)
        embed.set_footer(text=f"Muted by {ctx.author}")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="unmute", description="Remove a member's timeout.")
    @app_commands.describe(member="Member to unmute")
    @commands.has_permissions(moderate_members=True)
    async def unmute(self, ctx: commands.Context, member: discord.Member):
        await member.timeout(None, reason=f"Unmuted by {ctx.author}")
        await ctx.send(f"Unmuted **{member}**.")

    @commands.hybrid_command(name="warn", description="Warn a member. Warnings are tracked per-server.")
    @app_commands.describe(member="Member to warn", reason="Reason for the warning")
    @commands.has_permissions(moderate_members=True)
    async def warn(self, ctx: commands.Context, member: discord.Member, *, reason: str = "No reason provided"):
        data = storage.load(WARN_STORE)
        gkey, ukey = str(ctx.guild.id), str(member.id)
        data.setdefault(gkey, {}).setdefault(ukey, [])
        data[gkey][ukey].append({
            "reason": reason,
            "moderator": str(ctx.author),
            "moderator_id": ctx.author.id,
            "timestamp": discord.utils.utcnow().isoformat(),
        })
        storage.save(WARN_STORE, data)
        count = len(data[gkey][ukey])

        if _dm_ok(member):
            try:
                await member.send(f"You were warned in **{ctx.guild.name}**. Reason: {reason} (warning #{count})")
            except discord.HTTPException:
                pass

        embed = discord.Embed(title="Member Warned", color=discord.Color.yellow())
        embed.add_field(name="User", value=f"{member} ({member.id})", inline=False)
        embed.add_field(name="Reason", value=reason, inline=False)
        embed.add_field(name="Total warnings", value=str(count), inline=True)
        embed.set_footer(text=f"Warned by {ctx.author}")
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="warnings", description="List a member's warnings.")
    @app_commands.describe(member="Member to check")
    @commands.has_permissions(moderate_members=True)
    async def warnings_cmd(self, ctx: commands.Context, member: discord.Member):
        data = storage.load(WARN_STORE)
        entries = data.get(str(ctx.guild.id), {}).get(str(member.id), [])
        if not entries:
            return await ctx.send(f"**{member}** has no warnings.")
        embed = discord.Embed(title=f"Warnings for {member}", color=discord.Color.yellow())
        for i, w in enumerate(entries, start=1):
            embed.add_field(
                name=f"#{i} — {w['timestamp'][:10]}",
                value=f"{w['reason']} (by {w['moderator']})",
                inline=False,
            )
        await ctx.send(embed=embed)

    @commands.hybrid_command(name="clearwarnings", description="Clear all warnings for a member.")
    @app_commands.describe(member="Member to clear")
    @commands.has_permissions(moderate_members=True)
    async def clearwarnings(self, ctx: commands.Context, member: discord.Member):
        data = storage.load(WARN_STORE)
        gkey, ukey = str(ctx.guild.id), str(member.id)
        data.setdefault(gkey, {})[ukey] = []
        storage.save(WARN_STORE, data)
        await ctx.send(f"Cleared all warnings for **{member}**.")

    async def cog_command_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to use that command.")
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("I don't have the permissions I need to do that.")
        elif isinstance(error, commands.MemberNotFound):
            await ctx.send("Couldn't find that member.")
        else:
            raise error


# ---------------------------------------------------------------------------
# Auto-responses
# ---------------------------------------------------------------------------
AUTORESPONSE_STORE = "autoresponses"


class AutoResponses(commands.Cog):
    """Trigger -> response auto-replies, per server."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    def _guild_data(self, guild_id: int) -> dict:
        data = storage.load(AUTORESPONSE_STORE)
        return data.setdefault(str(guild_id), {})

    @commands.hybrid_command(name="addresponse", description="Add an auto-response trigger.")
    @app_commands.describe(trigger="Text that triggers the response", response="What the bot replies with")
    @commands.has_permissions(manage_guild=True)
    async def addresponse(self, ctx: commands.Context, trigger: str, *, response: str):
        data = storage.load(AUTORESPONSE_STORE)
        gdata = data.setdefault(str(ctx.guild.id), {})
        gdata[trigger.lower()] = response
        storage.save(AUTORESPONSE_STORE, data)
        await ctx.send(f"Added auto-response: `{trigger}` → {response}")

    @commands.hybrid_command(name="removeresponse", description="Remove an auto-response trigger.")
    @app_commands.describe(trigger="Trigger to remove")
    @commands.has_permissions(manage_guild=True)
    async def removeresponse(self, ctx: commands.Context, trigger: str):
        data = storage.load(AUTORESPONSE_STORE)
        gdata = data.setdefault(str(ctx.guild.id), {})
        key = trigger.lower()
        if key not in gdata:
            return await ctx.send(f"No auto-response found for `{trigger}`.")
        del gdata[key]
        storage.save(AUTORESPONSE_STORE, data)
        await ctx.send(f"Removed auto-response for `{trigger}`.")

    @commands.hybrid_command(name="responses", description="List all auto-responses for this server.")
    async def responses(self, ctx: commands.Context):
        gdata = self._guild_data(ctx.guild.id)
        if not gdata:
            return await ctx.send("No auto-responses set up yet. Add one with `/addresponse`.")
        embed = discord.Embed(title="Auto-Responses", color=discord.Color.blurple())
        for trigger, response in gdata.items():
            embed.add_field(name=trigger, value=response[:200], inline=False)
        await ctx.send(embed=embed)

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message):
        if message.author.bot or not message.guild:
            return
        gdata = self._guild_data(message.guild.id)
        if not gdata:
            return
        content = message.content.lower().strip()
        if content in gdata:
            await message.channel.send(gdata[content])

    async def cog_command_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to manage auto-responses.")
        else:
            raise error


# ---------------------------------------------------------------------------
# Roles
# ---------------------------------------------------------------------------
AUTOROLE_STORE = "autorole"


class Roles(commands.Cog):
    """Autorole on member join, plus a toggling role command and create/delete role commands."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="setautorole", description="Set the role automatically given to new members.")
    @app_commands.describe(role="Role to auto-assign on join")
    @commands.has_permissions(manage_roles=True)
    async def setautorole(self, ctx: commands.Context, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await ctx.send("I can't assign a role higher than or equal to my own top role. Move my role up first.")
        data = storage.load(AUTOROLE_STORE)
        data[str(ctx.guild.id)] = role.id
        storage.save(AUTOROLE_STORE, data)
        await ctx.send(f"New members will now automatically get **{role.name}**.")

    @commands.hybrid_command(name="removeautorole", description="Disable the autorole feature for this server.")
    @commands.has_permissions(manage_roles=True)
    async def removeautorole(self, ctx: commands.Context):
        data = storage.load(AUTOROLE_STORE)
        if data.pop(str(ctx.guild.id), None) is None:
            return await ctx.send("Autorole isn't currently set up.")
        storage.save(AUTOROLE_STORE, data)
        await ctx.send("Autorole disabled.")

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        data = storage.load(AUTOROLE_STORE)
        role_id = data.get(str(member.guild.id))
        if not role_id:
            return
        role = member.guild.get_role(role_id)
        if role is None:
            return
        try:
            await member.add_roles(role, reason="Autorole on join")
        except discord.Forbidden:
            pass

    @commands.hybrid_command(name="role", description="Toggle a role on a member — removes it if they have it, adds it if they don't.")
    @app_commands.describe(member="Member to toggle the role on", role="Role to toggle")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def role_toggle(self, ctx: commands.Context, member: discord.Member, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await ctx.send("I can't manage a role higher than or equal to my own top role.")
        if role in member.roles:
            await member.remove_roles(role, reason=f"Toggled off by {ctx.author}")
            await ctx.send(f"Removed **{role.name}** from **{member}** (they already had it).")
        else:
            await member.add_roles(role, reason=f"Toggled on by {ctx.author}")
            await ctx.send(f"Gave **{role.name}** to **{member}**.")

    @commands.hybrid_command(name="createrole", description="Create a new role.")
    @app_commands.describe(name="Name for the new role", color="Hex color, e.g. #ff0000 (optional)")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def createrole(self, ctx: commands.Context, name: str, color: str = None):
        discord_color = discord.Color.default()
        if color:
            try:
                discord_color = discord.Color(int(color.lstrip("#"), 16))
            except ValueError:
                return await ctx.send("Invalid hex color. Example: `#ff0000`.")
        role = await ctx.guild.create_role(name=name, color=discord_color, reason=f"Created by {ctx.author}")
        await ctx.send(f"Created role **{role.name}**.")

    @commands.hybrid_command(name="deleterole", description="Delete a role.")
    @app_commands.describe(role="Role to delete")
    @commands.has_permissions(manage_roles=True)
    @commands.bot_has_permissions(manage_roles=True)
    async def deleterole(self, ctx: commands.Context, role: discord.Role):
        if role >= ctx.guild.me.top_role:
            return await ctx.send("I can't delete a role higher than or equal to my own top role.")
        name = role.name
        await role.delete(reason=f"Deleted by {ctx.author}")
        await ctx.send(f"Deleted role **{name}**.")

    async def cog_command_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to manage roles.")
        elif isinstance(error, commands.BotMissingPermissions):
            await ctx.send("I don't have the `Manage Roles` permission.")
        elif isinstance(error, commands.RoleNotFound):
            await ctx.send("Couldn't find that role.")
        else:
            raise error


# ---------------------------------------------------------------------------
# Roblox daily stats
# ---------------------------------------------------------------------------
ROBLOX_STORE = "roblox_milestones"

PLACE_TO_UNIVERSE = "https://apis.roblox.com/universes/v1/places/{place_id}/universe"
GAME_DETAILS = "https://games.roblox.com/v1/games?universeIds={universe_id}"
GAME_VOTES = "https://games.roblox.com/v1/games/votes?universeIds={universe_id}"
CHECK_INTERVAL_HOURS = 1


class RobloxMilestones(commands.Cog):
    """Posts a Roblox game's stats (visits, players, favorites, rating) to a channel once a day."""

    def __init__(self, bot: commands.Bot):
        self.bot = bot
        self.session: aiohttp.ClientSession | None = None

    async def cog_load(self):
        self.session = aiohttp.ClientSession()
        self.daily_loop.start()

    async def cog_unload(self):
        self.daily_loop.cancel()
        if self.session:
            await self.session.close()

    async def _resolve_universe_id(self, place_id: int) -> int | None:
        async with self.session.get(PLACE_TO_UNIVERSE.format(place_id=place_id)) as resp:
            if resp.status != 200:
                return None
            payload = await resp.json()
            return payload.get("universeId")

    async def _fetch_stats(self, universe_id: int) -> dict | None:
        async with self.session.get(GAME_DETAILS.format(universe_id=universe_id)) as resp:
            if resp.status != 200:
                return None
            payload = await resp.json()
            games = payload.get("data") or []
            if not games:
                return None
            game = games[0]

        stats = {
            "name": game.get("name"),
            "visits": game.get("visits", 0),
            "playing": game.get("playing", 0),
            "favorites": game.get("favoritedCount", 0),
        }

        async with self.session.get(GAME_VOTES.format(universe_id=universe_id)) as resp:
            if resp.status == 200:
                votes_payload = await resp.json()
                votes = (votes_payload.get("data") or [{}])[0]
                stats["upvotes"] = votes.get("upVotes", 0)
                stats["downvotes"] = votes.get("downVotes", 0)

        return stats

    @commands.hybrid_command(name="setmilestone", description="Post a Roblox game's daily stats in a channel.")
    @app_commands.describe(place_id="The Roblox place ID (from the game's URL)", channel="Channel to post the daily update in")
    @commands.has_permissions(manage_guild=True)
    async def setmilestone(self, ctx: commands.Context, place_id: str, channel: discord.TextChannel):
        try:
            place_id_int = int(place_id)
        except ValueError:
            return await ctx.send("Place ID must be a number.")

        await ctx.defer() if ctx.interaction else None
        universe_id = await self._resolve_universe_id(place_id_int)
        if universe_id is None:
            return await ctx.send("Couldn't resolve that place ID to a Roblox game. Double check it's correct.")

        stats = await self._fetch_stats(universe_id)
        if stats is None:
            return await ctx.send("Found the game but couldn't fetch its stats. Try again shortly.")

        data = storage.load(ROBLOX_STORE)
        data[str(ctx.guild.id)] = {
            "place_id": place_id_int,
            "universe_id": universe_id,
            "channel_id": channel.id,
            "last_daily_post": None,
        }
        storage.save(ROBLOX_STORE, data)
        await ctx.send(f"Now posting daily stats for **{stats['name']}** in {channel.mention}.")

    @commands.hybrid_command(name="removemilestone", description="Stop posting daily Roblox stats for this server.")
    @commands.has_permissions(manage_guild=True)
    async def removemilestone(self, ctx: commands.Context):
        data = storage.load(ROBLOX_STORE)
        if data.pop(str(ctx.guild.id), None) is None:
            return await ctx.send("Nothing is currently being tracked.")
        storage.save(ROBLOX_STORE, data)
        await ctx.send("Stopped posting daily Roblox stats.")

    @commands.hybrid_command(name="milestonestatus", description="Show current tracked Roblox game stats right now.")
    async def milestonestatus(self, ctx: commands.Context):
        data = storage.load(ROBLOX_STORE)
        cfg = data.get(str(ctx.guild.id))
        if not cfg:
            return await ctx.send("No Roblox game is being tracked. Set one up with `/setmilestone`.")

        await ctx.defer() if ctx.interaction else None
        stats = await self._fetch_stats(cfg["universe_id"])
        if stats is None:
            return await ctx.send("Couldn't fetch live stats right now — try again shortly.")
        await ctx.send(embed=self._build_embed(stats, title=f"{stats['name']} — Live Stats"))

    @staticmethod
    def _build_embed(stats: dict, title: str, color=discord.Color.blue()) -> discord.Embed:
        embed = discord.Embed(title=title, color=color, timestamp=discord.utils.utcnow())
        embed.add_field(name="Visits", value=f"{stats['visits']:,}", inline=True)
        embed.add_field(name="Active Players", value=f"{stats['playing']:,}", inline=True)
        embed.add_field(name="Favorites", value=f"{stats['favorites']:,}", inline=True)
        if "upvotes" in stats:
            total_votes = stats["upvotes"] + stats["downvotes"]
            ratio = (stats["upvotes"] / total_votes * 100) if total_votes else 0
            embed.add_field(name="Rating", value=f"👍 {stats['upvotes']:,} / 👎 {stats['downvotes']:,} ({ratio:.1f}%)", inline=True)
        return embed

    @tasks.loop(hours=CHECK_INTERVAL_HOURS)
    async def daily_loop(self):
        data = storage.load(ROBLOX_STORE)
        if not data:
            return
        changed = False
        today = dt.datetime.now(dt.timezone.utc).date().isoformat()

        for guild_id, cfg in list(data.items()):
            if cfg.get("last_daily_post") == today:
                continue
            channel = self.bot.get_channel(cfg["channel_id"])
            if channel is None:
                continue
            stats = await self._fetch_stats(cfg["universe_id"])
            if stats is None:
                continue
            embed = self._build_embed(stats, title=f"📊 Daily Update — {stats['name']}", color=discord.Color.blue())
            try:
                await channel.send(embed=embed)
            except discord.HTTPException:
                pass
            cfg["last_daily_post"] = today
            changed = True

        if changed:
            storage.save(ROBLOX_STORE, data)

    @daily_loop.before_loop
    async def before_daily_loop(self):
        await self.bot.wait_until_ready()

    async def cog_command_error(self, ctx: commands.Context, error: commands.CommandError):
        if isinstance(error, commands.MissingPermissions):
            await ctx.send("You don't have permission to configure milestone tracking.")
        else:
            raise error


# ---------------------------------------------------------------------------
# Info / commands list
# ---------------------------------------------------------------------------
CATEGORY_META = {
    "Moderation": ("🛡️ Moderation", discord.Color.red()),
    "AutoResponses": ("💬 Auto-Responses", discord.Color.blurple()),
    "Roles": ("🎭 Roles", discord.Color.purple()),
    "RobloxMilestones": ("🎮 Roblox Daily Stats", discord.Color.green()),
    "Info": ("ℹ️ Info", discord.Color.light_grey()),
}


class Info(commands.Cog):
    def __init__(self, bot: commands.Bot):
        self.bot = bot

    @commands.hybrid_command(name="commands", aliases=["cmds"], description="List every command this bot supports.")
    async def commands_list(self, ctx: commands.Context):
        prefix = ctx.prefix if ctx.prefix else PREFIX
        embed = discord.Embed(
            title="📋 Commands",
            description=f"Prefix commands use `{prefix}`, or use `/` for slash commands everywhere.",
            color=discord.Color.blurple(),
        )
        for cog_name, cog in self.bot.cogs.items():
            visible = [c for c in cog.get_commands() if not c.hidden]
            if not visible:
                continue
            label, _ = CATEGORY_META.get(cog_name, (f"📦 {cog_name}", discord.Color.default()))
            lines = []
            for cmd in sorted(visible, key=lambda c: c.name):
                desc = cmd.description or cmd.short_doc or "No description."
                lines.append(f"**`{prefix}{cmd.name}`** — {desc}")
            embed.add_field(name=label, value="\n".join(lines), inline=False)
        embed.set_footer(text="Tip: type / in chat to see live argument hints for every command.")
        await ctx.send(embed=embed)


# ---------------------------------------------------------------------------
# Startup
# ---------------------------------------------------------------------------
@bot.event
async def on_ready():
    log.info(f"Logged in as {bot.user} (ID: {bot.user.id})")
    try:
        synced = await bot.tree.sync()
        log.info(f"Synced {len(synced)} slash command(s)")
    except Exception as e:
        log.warning(f"Slash command sync failed: {e}")
    await bot.change_presence(activity=discord.Game(name=f"{PREFIX}commands"))


async def main():
    if not TOKEN:
        raise SystemExit("DISCORD_TOKEN is not set. Add it in Railway's Variables tab (see .env.example).")

    async with bot:
        await bot.add_cog(Moderation(bot))
        await bot.add_cog(AutoResponses(bot))
        await bot.add_cog(Roles(bot))
        await bot.add_cog(RobloxMilestones(bot))
        await bot.add_cog(Info(bot))
        await bot.start(TOKEN)


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())

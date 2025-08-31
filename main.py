import discord
from discord.ext import commands
import re, json, os

intents = discord.Intents.default()
intents.message_content = True
intents.members = True

bot = commands.Bot(command_prefix="?", intents=intents)

# ================== WARNINGS SYSTEM ==================
warnings = {}

# ================== BAD WORD FILTER ==================
if os.path.exists("badwords.json"):
    with open("badwords.json", "r") as f:
        bad_words = json.load(f)
else:
    bad_words = [
        "fuck", "shit", "bitch", "asshole", "nigga", "nigger",
        "cunt", "faggot", "whore", "slut"
    ]
    with open("badwords.json", "w") as f:
        json.dump(bad_words, f)

def save_badwords():
    with open("badwords.json", "w") as f:
        json.dump(bad_words, f)

def compile_patterns():
    patterns = []
    for word in bad_words:
        word = word.lower()
        # Detect leetspeak and bypass tricks
        w = (
            word.replace("a", "[a@4]")
                .replace("i", "[i1!|]")
                .replace("e", "[e3]")
                .replace("o", "[o0]")
                .replace("u", "[uµv]")
        )
        regex = r"\b" + r"[^a-zA-Z0-9]*".join(list(w)) + r"\b"
        patterns.append(re.compile(regex, re.IGNORECASE))
    return patterns

bad_word_patterns = compile_patterns()

@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    msg_content = message.content.lower()

    for pattern in bad_word_patterns:
        if pattern.search(msg_content):
            try:
                await message.delete()
            except discord.Forbidden:
                pass
            await message.channel.send(
                f"🚫 {message.author.mention}, watch your language!",
                delete_after=5
            )
            return
    await bot.process_commands(message)

# Admin Commands to manage word filter
@bot.command()
@commands.has_permissions(administrator=True)
async def addword(ctx, *, word):
    word = word.lower().strip()
    if word not in bad_words:
        bad_words.append(word)
        save_badwords()
        global bad_word_patterns
        bad_word_patterns = compile_patterns()
        await ctx.send(f"✅ Added `{word}` to the filter list.")
    else:
        await ctx.send("⚠️ Word already in filter.")

@bot.command()
@commands.has_permissions(administrator=True)
async def removeword(ctx, *, word):
    word = word.lower().strip()
    if word in bad_words:
        bad_words.remove(word)
        save_badwords()
        global bad_word_patterns
        bad_word_patterns = compile_patterns()
        await ctx.send(f"✅ Removed `{word}` from the filter list.")
    else:
        await ctx.send("❌ Word not found in filter.")

@bot.command()
@commands.has_permissions(administrator=True)
async def listwords(ctx):
    if bad_words:
        await ctx.send("🚫 **Filtered Words:**\n" + ", ".join(bad_words))
    else:
        await ctx.send("✅ No words are currently filtered.")

# ================== MODERATION COMMANDS ==================

@bot.command()
@commands.has_permissions(kick_members=True)
async def kick(ctx, member: discord.Member, *, reason="No reason provided"):
    await member.kick(reason=reason)
    await ctx.send(f"👢 {member} has been kicked. Reason: {reason}")

@bot.command()
@commands.has_permissions(ban_members=True)
async def ban(ctx, member: discord.Member, *, reason="No reason provided"):
    await member.ban(reason=reason)
    await ctx.send(f"🔨 {member} has been banned. Reason: {reason}")

@bot.command()
@commands.has_permissions(ban_members=True)
async def unban(ctx, *, member_name):
    banned_users = await ctx.guild.bans()
    for ban_entry in banned_users:
        user = ban_entry.user
        if (user.name + "#" + user.discriminator) == member_name:
            await ctx.guild.unban(user)
            await ctx.send(f"✅ {member_name} has been unbanned.")
            return
    await ctx.send("❌ User not found in ban list.")

@bot.command()
@commands.has_permissions(manage_messages=True)
async def clear(ctx, amount: int):
    await ctx.channel.purge(limit=amount + 1)
    await ctx.send(f"🧹 Cleared {amount} messages.", delete_after=3)

@bot.command()
@commands.has_permissions(manage_roles=True)
async def mute(ctx, member: discord.Member, *, reason="No reason provided"):
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if not mute_role:
        mute_role = await ctx.guild.create_role(name="Muted")
        for channel in ctx.guild.channels:
            await channel.set_permissions(mute_role, send_messages=False, speak=False)

    await member.add_roles(mute_role, reason=reason)
    await ctx.send(f"🔇 {member} has been muted. Reason: {reason}")

@bot.command()
@commands.has_permissions(manage_roles=True)
async def unmute(ctx, member: discord.Member):
    mute_role = discord.utils.get(ctx.guild.roles, name="Muted")
    if mute_role in member.roles:
        await member.remove_roles(mute_role)
        await ctx.send(f"🔊 {member} has been unmuted.")
    else:
        await ctx.send("❌ This user is not muted.")

@bot.command()
@commands.has_permissions(kick_members=True)
async def warn(ctx, member: discord.Member, *, reason="No reason provided"):
    if member.id not in warnings:
        warnings[member.id] = []
    warnings[member.id].append(reason)
    await ctx.send(f"⚠️ {member} has been warned. Reason: {reason}")

@bot.command()
async def warnings_list(ctx, member: discord.Member):
    if member.id in warnings and warnings[member.id]:
        embed = discord.Embed(title=f"Warnings for {member}", color=discord.Color.orange())
        for i, reason in enumerate(warnings[member.id], 1):
            embed.add_field(name=f"Warning {i}", value=reason, inline=False)
        await ctx.send(embed=embed)
    else:
        await ctx.send("✅ This user has no warnings.")

@bot.command()
@commands.has_permissions(manage_channels=True)
async def lock(ctx):
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = False
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔒 Channel locked.")

@bot.command()
@commands.has_permissions(manage_channels=True)
async def unlock(ctx):
    overwrite = ctx.channel.overwrites_for(ctx.guild.default_role)
    overwrite.send_messages = True
    await ctx.channel.set_permissions(ctx.guild.default_role, overwrite=overwrite)
    await ctx.send("🔓 Channel unlocked.")

# =========================================================

@bot.event
async def on_ready():
    print(f"{bot.user} is online and ready! 🚀")

# Run bot
import os
bot.run(os.getenv("BOT_TOKEN"))
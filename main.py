import discord
from discord.ext import commands
import os
from collections import defaultdict
import time
import asyncio
from flask import Flask
from threading import Thread

app = Flask('')

@app.route('/')
def home():
    return "alive"

def keep_alive():
    Thread(target=lambda: app.run(host='0.0.0.0', port=8080)).start()

intents = discord.Intents.all()
bot = commands.Bot(command_prefix='+', intents=intents)

jailed_users = {}
message_count = defaultdict(list)
join_times = []

SPAM_LIMIT = 5
SPAM_TIME = 5
RAID_LIMIT = 5
RAID_TIME = 10
JAIL_CHANNELS = ['اخبار-سجن', 'شات-سجن']
JAIL_ROLE = 'سجين'

def parse_duration(duration_str):
    if not duration_str:
        return None
    unit = duration_str[-1]
    try:
        value = int(duration_str[:-1])
    except:
        return None
    if unit == 'm':
        return value * 60
    elif unit == 'd':
        return value * 86400
    return None

@bot.event
async def on_ready():
    print(f'{bot.user} has connected to Discord!')
    for guild in bot.guilds:
        for channel in guild.text_channels:
            try:
                webhooks = await channel.webhooks()
                for webhook in webhooks:
                    if webhook.user and webhook.user.id != bot.user.id:
                        await webhook.delete()
            except:
                pass

@bot.event
async def on_message(message):
    if message.webhook_id:
        try:
            await message.delete()
            await message.channel.send('🚨 ويبهوك غير مصرح به تم حذفه!')
            channel = message.channel
            webhooks = await channel.webhooks()
            for webhook in webhooks:
                await webhook.delete()
        except:
            pass
        return
    if message.author.bot:
        return
    user_id = message.author.id
    now = time.time()
    message_count[user_id] = [t for t in message_count[user_id] if now - t < SPAM_TIME]
    message_count[user_id].append(now)
    if len(message_count[user_id]) >= SPAM_LIMIT:
        try:
            await message.author.timeout(discord.utils.utcnow() + discord.timedelta(minutes=5))
            await message.channel.send(f'⚠️ {message.author.mention} تم كتمه بسبب السبام!')
            message_count[user_id] = []
        except:
            pass
        return
    await bot.process_commands(message)

@bot.event
async def on_member_join(member):
    now = time.time()
    join_times.append(now)
    recent = [t for t in join_times if now - t < RAID_TIME]
    join_times.clear()
    join_times.extend(recent)
    if len(recent) >= RAID_LIMIT:
        try:
            await member.guild.edit(verification_level=discord.VerificationLevel.high)
            for channel in member.guild.text_channels:
                await channel.send('🚨 رايد مكتشف! تم رفع مستوى الحماية!')
                break
        except:
            pass

@bot.command(name='سجن')
@commands.has_permissions(administrator=True)
async def jail(ctx, member: discord.Member, duration: str = None):
    try:
        roles = [r for r in member.roles if r != ctx.guild.default_role]
        jailed_users[member.id] = [r.id for r in roles]
        for role in roles:
            await member.remove_roles(role)
        jail_role = discord.utils.get(ctx.guild.roles, name=JAIL_ROLE)
        if not jail_role:
            jail_role = await ctx.guild.create_role(name=JAIL_ROLE)
        await member.add_roles(jail_role)
        for channel in ctx.guild.text_channels:
            if channel.name not in JAIL_CHANNELS:
                await channel.set_permissions(member, read_messages=False, send_messages=False)
            else:
                await channel.set_permissions(member, read_messages=True, send_messages=True)
        if duration:
            seconds = parse_duration(duration)
            if seconds:
                await ctx.send(f'⛓️ {member.mention} تم سجنه لمدة {duration}!')
                await asyncio.sleep(seconds)
                if member.id in jailed_users:
                    for role_id in jailed_users[member.id]:
                        role = ctx.guild.get_role(role_id)
                        if role:
                            await member.add_roles(role)
                    await member.remove_roles(jail_role)
                    for channel in ctx.guild.text_channels:
                        await channel.set_permissions(member, overwrite=None)
                    del jailed_users[member.id]
                    await ctx.send(f'✅ {member.mention} انتهت مدة سجنه!')
                return
        await ctx.send(f'⛓️ {member.mention} تم سجنه!')
    except Exception as e:
        await ctx.send(f'خطأ: {str(e)}')

@bot.command(name='اعفاء')
@commands.has_permissions(administrator=True)
async def unjail(ctx, member: discord.Member):
    try:
        jail_role = discord.utils.get(ctx.guild.roles, name=JAIL_ROLE)
        if jail_role:
            await member.remove_roles(jail_role)
        if member.id in jailed_users:
            for role_id in jailed_users[member.id]:
                role = ctx.guild.get_role(role_id)
                if role:
                    await member.add_roles(role)
            del jailed_users[member.id]
        for channel in ctx.guild.text_channels:
            await channel.set_permissions(member, overwrite=None)
        await ctx.send(f'✅ {member.mention} تم اعفاؤه!')
    except Exception as e:
        await ctx.send(f'خطأ: {str(e)}')

if __name__ == '__main__':
    keep_alive()
    token = os.getenv('DISCORD_TOKEN')
    if not token:
        raise ValueError('DISCORD_TOKEN environment variable not set')
    bot.run(token)

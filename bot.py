# bot.py
import asyncio
import json
from pathlib import Path

import discord
from discord import app_commands

config = json.loads(
    Path(__file__).with_name("config.json").read_text(encoding="utf-8")
)

TOKEN = config["token"]
GUILD_ID = int(config["guild_id"])
DM_INTERVAL = max(1.0, float(config.get("dm_interval", 1.0)))

SERVER = discord.Object(id=GUILD_ID)
active_guilds = set()


class DMBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync(guild=SERVER)

    async def on_ready(self):
        print(f"봇 로그인 완료 : {self.user}")


bot = DMBot()


@bot.tree.command(
    name="디엠",
    description="대상 역할을 가진 유저들에게 DM을 보냅니다.",
    guild=SERVER,
)
@app_commands.guild_only()
@app_commands.default_permissions(manage_guild=True)
@app_commands.checks.has_permissions(manage_guild=True)
@app_commands.describe(
    역할="DM을 받을 대상 역할",
    멘트="보낼 DM 내용",
)
async def dm_command(
    interaction: discord.Interaction,
    역할: discord.Role,
    멘트: str,
):
    guild = interaction.guild

    if guild is None:
        return

    if 역할.is_default():
        await interaction.response.send_message(
            "@everyone 역할은 사용할 수 없습니다.", ephemeral=True
        )
        return

    if not 멘트.strip() or len(멘트) > 2000:
        await interaction.response.send_message(
            "멘트는 1~2000자로 입력해주세요.", ephemeral=True
        )
        return

    if guild.id in active_guilds:
        await interaction.response.send_message(
            "이미 발송 중입니다.", ephemeral=True
        )
        return

    active_guilds.add(guild.id)
    성공 = 실패 = 0

    try:
        await interaction.response.defer(ephemeral=True, thinking=True)

        async for member in guild.fetch_members(limit=None):
            if member.bot or 역할 not in member.roles:
                continue

            try:
                await member.send(
                    멘트,
                    allowed_mentions=discord.AllowedMentions.none(),
                )
                성공 += 1
            except discord.HTTPException:
                실패 += 1

            await asyncio.sleep(DM_INTERVAL)

        await interaction.edit_original_response(
            content=(
                f"발송 완료\n"
                f"역할 : {역할.name}\n"
                f"성공 : {성공}명\n"
                f"실패 : {실패}명"
            )
        )

    except discord.HTTPException:
        if interaction.response.is_done():
            await interaction.edit_original_response(
                content=f"요청 오류로 중단되었습니다.\n성공 : {성공}명\n실패 : {실패}명"
            )
    finally:
        active_guilds.discard(guild.id)


@dm_command.error
async def dm_error(interaction: discord.Interaction, error):
    message = (
        "서버 관리 권한이 필요합니다."
        if isinstance(error, app_commands.MissingPermissions)
        else "명령어 실행 중 오류가 발생했습니다."
    )
    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


if __name__ == "__main__":
    bot.run(TOKEN)
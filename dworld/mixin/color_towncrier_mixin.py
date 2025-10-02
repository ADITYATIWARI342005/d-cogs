import asyncio
import re
from typing import Dict, Optional
from redbot.core import commands


class ColorTowncrierMixin:
    """Mixin class for color management and towncrier functionality"""

    def __init__(self):
        # Track towncrier tasks by guild ID
        self.towncrier_tasks: Dict[int, asyncio.Task] = {}

    async def cog_load(self):
        """Start towncrier tasks for guilds that have it enabled"""
        await super().cog_load()
        
        # Start towncrier tasks for all guilds that have it enabled
        for guild in self.bot.guilds:
            towncrier_config = await self.config.guild(guild).towncrier()
            if towncrier_config["enabled"]:
                await self._start_towncrier_task(guild.id)

    async def cog_unload(self):
        """Stop all towncrier tasks when the cog is unloaded"""
        await super().cog_unload()
        
        # Stop all towncrier tasks
        for guild_id in list(self.towncrier_tasks.keys()):
            await self._stop_towncrier_task(guild_id)

    async def _start_towncrier_task(self, guild_id: int):
        """Start the towncrier task for a specific guild"""
        # Stop existing task if any
        await self._stop_towncrier_task(guild_id)
        
        # Create and start new task
        task = asyncio.create_task(self._towncrier_loop(guild_id))
        self.towncrier_tasks[guild_id] = task

    async def _stop_towncrier_task(self, guild_id: int):
        """Stop the towncrier task for a specific guild"""
        if guild_id in self.towncrier_tasks:
            task = self.towncrier_tasks[guild_id]
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass
            del self.towncrier_tasks[guild_id]

    async def _towncrier_loop(self, guild_id: int):
        """The main loop for towncrier periodic messages"""
        try:
            while True:
                guild = self.bot.get_guild(guild_id)
                if not guild:
                    break

                towncrier_config = await self.config.guild(guild).towncrier()
                
                # Check if still enabled
                if not towncrier_config["enabled"]:
                    break
                
                messages = towncrier_config["messages"]
                if not messages:
                    # No messages, wait for interval and continue
                    await asyncio.sleep(towncrier_config["interval"])
                    continue

                # Get the current message
                current_index = towncrier_config["current_index"]
                if current_index >= len(messages):
                    current_index = 0
                    await self.config.guild(guild).towncrier.current_index.set(current_index)

                message = messages[current_index]
                actor_name = towncrier_config["actor_name"]

                # Broadcast the message via websocket
                await self.server.broadcast_towncrier_message(
                    server=str(guild_id),
                    actor_name=actor_name,
                    message=message
                )

                # Update to next message
                next_index = (current_index + 1) % len(messages)
                await self.config.guild(guild).towncrier.current_index.set(next_index)

                # Wait for the interval
                await asyncio.sleep(towncrier_config["interval"])

        except asyncio.CancelledError:
            # Task was cancelled, this is expected
            pass
        except Exception as e:
            print(f"[ERROR] Towncrier loop error for guild {guild_id}: {e}")

    @commands.group(name="color", invoke_without_command=True)
    async def color(self, ctx):
        """Color management commands"""
        await ctx.send_help(ctx.command)

    @color.command(name="set")
    async def color_set(self, ctx, color: str):
        """Set your custom color (hex format: #RRGGBB)"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        # Check if user colors are allowed in this guild
        allow_colors = await self.config.guild(ctx.guild).allow_user_colors()
        if not allow_colors:
            await ctx.send("❌ User color customization is disabled in this server.")
            return

        # Validate hex color format
        if not self._is_valid_hex_color(color):
            await ctx.send(
                "❌ Invalid color format. Please use hex format like `#FF0000` for red, `#00FF00` for green, etc."
            )
            return

        # Normalize the color (ensure uppercase and # prefix)
        color = color.upper()
        if not color.startswith("#"):
            color = "#" + color

        # Save the color
        await self.config.member(ctx.author).custom_color.set(color)
        
        # Create a color preview (using Unicode colored squares if possible)
        await ctx.send(f"✅ Your color has been set to: `{color}`")

        # Broadcast the color update via websocket if the user is online
        if ctx.author.status != "offline":
            role_color = "#ffffff"
            if ctx.author.top_role and ctx.author.top_role.color.value != 0:
                role_color = f"#{ctx.author.top_role.color.value:06x}"

            status_mapping = {
                "online": "online",
                "idle": "idle",
                "dnd": "dnd",
                "offline": "offline",
                "invisible": "offline",
            }

            status = status_mapping.get(str(ctx.author.status), "offline")

            await self.server.broadcast_presence(
                server=str(ctx.guild.id),
                uid=str(ctx.author.id),
                status=status,
                username=ctx.author.display_name,
                role_color=color,  # Use custom color instead of role color
            )

    @color.command(name="reset")
    async def color_reset(self, ctx):
        """Reset your custom color to use your role color"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        # Check if user colors are allowed in this guild
        allow_colors = await self.config.guild(ctx.guild).allow_user_colors()
        if not allow_colors:
            await ctx.send("❌ User color customization is disabled in this server.")
            return

        # Reset the color
        await self.config.member(ctx.author).custom_color.set(None)
        await ctx.send("✅ Your custom color has been reset. You'll now use your role color.")

        # Broadcast the color update via websocket if the user is online
        if ctx.author.status != "offline":
            role_color = "#ffffff"
            if ctx.author.top_role and ctx.author.top_role.color.value != 0:
                role_color = f"#{ctx.author.top_role.color.value:06x}"

            status_mapping = {
                "online": "online",
                "idle": "idle",
                "dnd": "dnd",
                "offline": "offline",
                "invisible": "offline",
            }

            status = status_mapping.get(str(ctx.author.status), "offline")

            await self.server.broadcast_presence(
                server=str(ctx.guild.id),
                uid=str(ctx.author.id),
                status=status,
                username=ctx.author.display_name,
                role_color=role_color,  # Use role color
            )

    @color.command(name="show")
    async def color_show(self, ctx, member: Optional[commands.MemberConverter] = None):
        """Show your current color or another member's color"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        target = member or ctx.author
        
        # Get the custom color
        custom_color = await self.config.member(target).custom_color()
        
        # Get the role color
        role_color = "#ffffff"
        if target.top_role and target.top_role.color.value != 0:
            role_color = f"#{target.top_role.color.value:06x}"

        if custom_color:
            await ctx.send(
                f"**{target.display_name}'s Colors:**\n"
                f"• Custom Color: `{custom_color}`\n"
                f"• Role Color: `{role_color}`\n"
                f"• Currently Using: Custom Color"
            )
        else:
            await ctx.send(
                f"**{target.display_name}'s Colors:**\n"
                f"• Custom Color: Not set\n"
                f"• Role Color: `{role_color}`\n"
                f"• Currently Using: Role Color"
            )

    def _is_valid_hex_color(self, color: str) -> bool:
        """Validate if a string is a valid hex color"""
        # Remove # if present
        if color.startswith("#"):
            color = color[1:]
        
        # Check if it's exactly 6 characters and all hex
        if len(color) != 6:
            return False
        
        try:
            int(color, 16)
            return True
        except ValueError:
            return False

    async def get_user_color(self, member, guild) -> str:
        """Get the effective color for a user (custom or role color)"""
        # Check if custom colors are allowed
        allow_colors = await self.config.guild(guild).allow_user_colors()
        if not allow_colors:
            # Fall back to role color
            if member.top_role and member.top_role.color.value != 0:
                return f"#{member.top_role.color.value:06x}"
            return "#ffffff"

        # Get custom color
        custom_color = await self.config.member(member).custom_color()
        if custom_color:
            return custom_color

        # Fall back to role color
        if member.top_role and member.top_role.color.value != 0:
            return f"#{member.top_role.color.value:06x}"
        
        return "#ffffff"

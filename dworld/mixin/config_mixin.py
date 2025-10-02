from redbot.core import commands


class ConfigMixin:
    """Mixin class for d-world configuration commands"""

    def __init__(self):
        # Set up default config structure
        default_guild = {
            "passworded": False,
            "ignoreOfflineMembers": False,
            "allow_user_colors": True,
            "towncrier": {
                "enabled": False,
                "actor_name": "Town Crier",
                "interval": 3600,  # seconds (1 hour default)
                "messages": [],
                "current_index": 0
            }
        }
        default_global = {
            "client_id": None,
            "client_secret": None,
        }
        default_member = {
            "custom_color": None,
        }
        self.config.register_guild(**default_guild)
        self.config.register_global(**default_global)
        self.config.register_member(**default_member)

    @commands.group(name="dworldconfig", invoke_without_command=True)
    async def dworldconfig(self, ctx):
        """Configuration commands for d-world"""
        await ctx.send_help(ctx.command)

    @commands.is_owner()
    @dworldconfig.command(name="setclientid")
    async def setclientid(self, ctx, client_id: str):
        """Set the global OAuth2 client ID"""
        # Get the old client ID for comparison
        old_client_id = await self.config.client_id()

        await self.config.client_id.set(client_id)
        await ctx.send("Global OAuth2 client ID has been set.")

        # If the client ID changed and there are connected clients, broadcast the update to all servers
        if old_client_id != client_id:
            # Broadcast to all connected servers
            for guild in self.bot.guilds:
                await self.server.broadcast_client_id_update(str(guild.id), client_id)
            await ctx.send(
                "✅ Client ID update has been sent to all connected clients across all servers."
            )

    @commands.is_owner()
    @dworldconfig.command(name="updateclientid")
    async def updateclientid(self, ctx, client_id: str):
        """Update the global OAuth2 client ID and notify all connected clients"""
        # Set the new client ID
        await self.config.client_id.set(client_id)

        # Broadcast the update to all connected clients across all servers
        for guild in self.bot.guilds:
            await self.server.broadcast_client_id_update(str(guild.id), client_id)

        await ctx.send(
            f"✅ Global OAuth2 client ID has been updated to `{client_id}` and sent to all connected clients."
        )

    @commands.is_owner()
    @dworldconfig.command(name="setclientsecret")
    async def setclientsecret(self, ctx, client_secret: str):
        """Set the global OAuth2 client secret"""
        await self.config.client_secret.set(client_secret)
        await ctx.send("Global OAuth2 client secret has been set.")

    @commands.is_owner()
    @dworldconfig.command(name="status")
    async def status(self, ctx):
        """Show the current global OAuth2 configuration and server status"""
        client_id = await self.config.client_id()
        client_secret = await self.config.client_secret()

        # Check if credentials are set
        client_id_status = "✅ Set" if client_id else "❌ Not set"
        client_secret_status = "✅ Set" if client_secret else "❌ Not set"

        # Count servers with various configurations
        passworded_servers = []
        ignore_offline_servers = []
        color_disabled_servers = []
        towncrier_enabled_servers = []
        
        for guild in self.bot.guilds:
            if await self.config.guild(guild).passworded():
                passworded_servers.append(guild.name)
            if await self.config.guild(guild).ignoreOfflineMembers():
                ignore_offline_servers.append(guild.name)
            if not await self.config.guild(guild).allow_user_colors():
                color_disabled_servers.append(guild.name)
            towncrier_config = await self.config.guild(guild).towncrier()
            if towncrier_config["enabled"]:
                towncrier_enabled_servers.append(guild.name)

        status_msg = f"""**D-World Configuration Status**

**Global OAuth2 Settings:**
• Client ID: {client_id_status}
• Client Secret: {client_secret_status}

**Server Protection:**
• Protected servers: {len(passworded_servers)}
• Server list: {", ".join(passworded_servers) if passworded_servers else "None"}

**Offline Member Filtering:**
• Servers ignoring offline members: {len(ignore_offline_servers)}
• Server list: {", ".join(ignore_offline_servers) if ignore_offline_servers else "None"}

**User Color Settings:**
• Servers with colors disabled: {len(color_disabled_servers)}
• Server list: {", ".join(color_disabled_servers) if color_disabled_servers else "None"}

**Towncrier (Periodic Messages):**
• Servers with towncrier enabled: {len(towncrier_enabled_servers)}
• Server list: {", ".join(towncrier_enabled_servers) if towncrier_enabled_servers else "None"}

**WebSocket Server:**
• Status: Running on port 3000
• Connected clients: {len(self.server.connections)}"""

        if client_id:
            status_msg += f"\n• Current Client ID: `{client_id}`"

        await ctx.send(status_msg)

    @commands.mod()
    @dworldconfig.command(name="toggleprotection")
    async def toggleprotection(self, ctx):
        """toggle the password protection for the d-back server"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        # Check if OAuth2 credentials are set (global config)
        client_id = await self.config.client_id()
        client_secret = await self.config.client_secret()

        if not client_id or not client_secret:
            await ctx.send(
                "❌ Global OAuth2 client ID and client secret must be set before enabling password protection.\n"
                "Use `dworldconfig setclientid <id>` and `dworldconfig setclientsecret <secret>` first."
            )
            return

        # Get current password protection state
        current_state = await self.config.guild(ctx.guild).passworded()

        # Toggle the state
        new_state = not current_state
        await self.config.guild(ctx.guild).passworded.set(new_state)

        # Send confirmation message
        status = "enabled" if new_state else "disabled"
        await ctx.send(f"Password protection has been **{status}** for this server.")

    @commands.mod()
    @dworldconfig.command(name="toggleignoreoffline")
    async def toggleignoreoffline(self, ctx):
        """Toggle whether to ignore offline members in user data for this server"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        # Get current state
        current_state = await self.config.guild(ctx.guild).ignoreOfflineMembers()

        # Toggle the state
        new_state = not current_state
        await self.config.guild(ctx.guild).ignoreOfflineMembers.set(new_state)

        # Send confirmation message
        status = "enabled" if new_state else "disabled"
        await ctx.send(
            f"Ignoring offline members has been **{status}** for this server."
        )

    @commands.mod()
    @dworldconfig.command(name="toggleusercolors")
    async def toggleusercolors(self, ctx):
        """Toggle whether users can set their own colors in this server"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        # Get current state
        current_state = await self.config.guild(ctx.guild).allow_user_colors()

        # Toggle the state
        new_state = not current_state
        await self.config.guild(ctx.guild).allow_user_colors.set(new_state)

        # Send confirmation message
        status = "enabled" if new_state else "disabled"
        await ctx.send(
            f"User color customization has been **{status}** for this server."
        )

    @commands.mod()
    @dworldconfig.group(name="towncrier", invoke_without_command=True)
    async def towncrier(self, ctx):
        """Towncrier configuration commands"""
        await ctx.send_help(ctx.command)

    @commands.mod()
    @towncrier.command(name="toggle")
    async def towncrier_toggle(self, ctx):
        """Toggle the towncrier periodic messaging system"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        # Get current towncrier config
        towncrier_config = await self.config.guild(ctx.guild).towncrier()
        
        # Toggle enabled state
        new_state = not towncrier_config["enabled"]
        await self.config.guild(ctx.guild).towncrier.enabled.set(new_state)

        status = "enabled" if new_state else "disabled"
        await ctx.send(f"Towncrier has been **{status}** for this server.")

        # If enabling, start the task; if disabling, stop it
        if new_state:
            await self._start_towncrier_task(ctx.guild.id)
        else:
            await self._stop_towncrier_task(ctx.guild.id)

    @commands.mod()
    @towncrier.command(name="setactor")
    async def towncrier_setactor(self, ctx, *, actor_name: str):
        """Set the name of the towncrier actor"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        if len(actor_name) > 100:
            await ctx.send("Actor name must be 100 characters or less.")
            return

        await self.config.guild(ctx.guild).towncrier.actor_name.set(actor_name)
        await ctx.send(f"Towncrier actor name set to: **{actor_name}**")

    @commands.mod()
    @towncrier.command(name="setinterval")
    async def towncrier_setinterval(self, ctx, interval: int):
        """Set the interval between towncrier messages (in seconds)"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        if interval < 60:
            await ctx.send("Interval must be at least 60 seconds.")
            return

        if interval > 86400:  # 24 hours
            await ctx.send("Interval cannot exceed 24 hours (86400 seconds).")
            return

        await self.config.guild(ctx.guild).towncrier.interval.set(interval)
        
        # Convert to human readable
        hours = interval // 3600
        minutes = (interval % 3600) // 60
        seconds = interval % 60
        
        time_str = []
        if hours > 0:
            time_str.append(f"{hours} hour{'s' if hours != 1 else ''}")
        if minutes > 0:
            time_str.append(f"{minutes} minute{'s' if minutes != 1 else ''}")
        if seconds > 0:
            time_str.append(f"{seconds} second{'s' if seconds != 1 else ''}")
        
        time_display = ", ".join(time_str)
        await ctx.send(f"Towncrier interval set to: **{time_display}** ({interval} seconds)")

        # Restart the task if currently enabled
        towncrier_config = await self.config.guild(ctx.guild).towncrier()
        if towncrier_config["enabled"]:
            await self._stop_towncrier_task(ctx.guild.id)
            await self._start_towncrier_task(ctx.guild.id)

    @commands.mod()
    @towncrier.command(name="addmessage")
    async def towncrier_addmessage(self, ctx, *, message: str):
        """Add a message to the towncrier rotation"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        if len(message) > 2000:
            await ctx.send("Message must be 2000 characters or less.")
            return

        # Get current messages
        towncrier_config = await self.config.guild(ctx.guild).towncrier()
        messages = towncrier_config["messages"]
        
        # Add new message
        messages.append(message)
        await self.config.guild(ctx.guild).towncrier.messages.set(messages)

        await ctx.send(f"Added message to towncrier rotation. Total messages: **{len(messages)}**")

    @commands.mod()
    @towncrier.command(name="removemessage")
    async def towncrier_removemessage(self, ctx, index: int):
        """Remove a message from the towncrier rotation by index (1-based)"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        # Get current messages
        towncrier_config = await self.config.guild(ctx.guild).towncrier()
        messages = towncrier_config["messages"]
        
        if not messages:
            await ctx.send("No messages in towncrier rotation.")
            return

        # Convert to 0-based index
        index -= 1
        
        if index < 0 or index >= len(messages):
            await ctx.send(f"Invalid index. Use a number between 1 and {len(messages)}.")
            return

        # Remove message
        removed_message = messages.pop(index)
        await self.config.guild(ctx.guild).towncrier.messages.set(messages)

        # Reset current index if needed
        current_index = towncrier_config["current_index"]
        if current_index >= len(messages):
            await self.config.guild(ctx.guild).towncrier.current_index.set(0)

        await ctx.send(f"Removed message: **{removed_message[:100]}{'...' if len(removed_message) > 100 else ''}**")

    @commands.mod()
    @towncrier.command(name="listmessages")
    async def towncrier_listmessages(self, ctx):
        """List all towncrier messages"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        towncrier_config = await self.config.guild(ctx.guild).towncrier()
        messages = towncrier_config["messages"]
        
        if not messages:
            await ctx.send("No messages configured for towncrier.")
            return

        message_list = []
        for i, msg in enumerate(messages, 1):
            preview = msg[:50] + "..." if len(msg) > 50 else msg
            message_list.append(f"{i}. {preview}")

        await ctx.send(f"**Towncrier Messages:**\n" + "\n".join(message_list))

    @commands.mod()
    @towncrier.command(name="status")
    async def towncrier_status(self, ctx):
        """Show towncrier status and configuration"""
        if not ctx.guild:
            await ctx.send("This command can only be used in a server.")
            return

        towncrier_config = await self.config.guild(ctx.guild).towncrier()
        
        status = "✅ Enabled" if towncrier_config["enabled"] else "❌ Disabled"
        actor_name = towncrier_config["actor_name"]
        interval = towncrier_config["interval"]
        message_count = len(towncrier_config["messages"])
        
        # Convert interval to human readable
        hours = interval // 3600
        minutes = (interval % 3600) // 60
        seconds = interval % 60
        
        time_str = []
        if hours > 0:
            time_str.append(f"{hours}h")
        if minutes > 0:
            time_str.append(f"{minutes}m")
        if seconds > 0:
            time_str.append(f"{seconds}s")
        
        time_display = " ".join(time_str) if time_str else "0s"

        status_msg = f"""**Towncrier Status:**
• Status: {status}
• Actor Name: {actor_name}
• Interval: {time_display} ({interval} seconds)
• Messages: {message_count}"""

        await ctx.send(status_msg)

    async def _start_towncrier_task(self, guild_id: int):
        """Helper method to start towncrier task - implementation in ColorTowncrierMixin"""
        pass  # This will be overridden by the ColorTowncrierMixin

    async def _stop_towncrier_task(self, guild_id: int):
        """Helper method to stop towncrier task - implementation in ColorTowncrierMixin"""
        pass  # This will be overridden by the ColorTowncrierMixin

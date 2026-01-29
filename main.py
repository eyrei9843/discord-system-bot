# main.py - Vollständiger System Bot für Discord
import discord
from discord.ext import commands, tasks
from discord.ui import View, Button, Select, Modal, TextInput
import os
import json
import asyncio
import datetime
from typing import Optional, Dict, List
import aiohttp
from flask import Flask
from threading import Thread
import logging
import random
import string
from datetime import timedelta

# ========== FLASK SERVER FÜR UPTIME ==========
app = Flask('')

@app.route('/')
def home():
    return "Bot is online! 🚀"

def run_flask():
    app.run(host='0.0.0.0', port=8080)

def keep_alive():
    t = Thread(target=run_flask)
    t.start()

# ========== BOT INITIALISIERUNG ==========
intents = discord.Intents.all()
bot = commands.Bot(command_prefix='!', intents=intents, help_command=None)

# ========== DATEN SPEICHERUNG ==========
class DataStorage:
    def __init__(self):
        self.tickets_file = 'tickets.json'
        self.giftcards_file = 'giftcards.json'
        self.transactions_file = 'transactions.json'
        self.tweak_appointments_file = 'appointments.json'
        self.support_team_file = 'support_team.json'
        self.load_data()
    
    def load_data(self):
        for file in [self.tickets_file, self.giftcards_file, self.transactions_file, 
                    self.tweak_appointments_file, self.support_team_file]:
            if not os.path.exists(file):
                with open(file, 'w') as f:
                    json.dump({}, f)
    
    def save_ticket(self, ticket_id, data):
        with open(self.tickets_file, 'r') as f:
            tickets = json.load(f)
        tickets[ticket_id] = data
        with open(self.tickets_file, 'w') as f:
            json.dump(tickets, f, indent=2)
    
    def get_ticket(self, ticket_id):
        with open(self.tickets_file, 'r') as f:
            tickets = json.load(f)
        return tickets.get(ticket_id)
    
    def save_giftcard(self, code, data):
        with open(self.giftcards_file, 'r') as f:
            cards = json.load(f)
        cards[code] = data
        with open(self.giftcards_file, 'w') as f:
            json.dump(cards, f, indent=2)
    
    def get_giftcard(self, code):
        with open(self.giftcards_file, 'r') as f:
            cards = json.load(f)
        return cards.get(code)

storage = DataStorage()

# ========== WELCOMER SYSTEM ==========
class WelcomeSystem:
    def __init__(self):
        self.welcome_channels = {}
        self.welcome_messages = {}
        self.auto_roles = {}
    
    async def send_welcome(self, member: discord.Member):
        """Sendet Willkommensnachricht"""
        channel_id = self.welcome_channels.get(str(member.guild.id))
        if channel_id:
            channel = member.guild.get_channel(channel_id)
            if channel:
                embed = discord.Embed(
                    title=f"👋 Willkommen {member.name}!",
                    description=f"Herzlich willkommen auf **{member.guild.name}**!",
                    color=discord.Color.green()
                )
                embed.set_thumbnail(url=member.display_avatar.url)
                embed.add_field(name="Member #", value=f"#{member.guild.member_count}", inline=True)
                embed.add_field(name="Account erstellt", value=member.created_at.strftime("%d.%m.%Y"), inline=True)
                embed.set_footer(text=f"ID: {member.id}")
                
                await channel.send(embed=embed)
                
                # Auto-Role geben
                role_id = self.auto_roles.get(str(member.guild.id))
                if role_id:
                    role = member.guild.get_role(role_id)
                    if role:
                        try:
                            await member.add_roles(role)
                        except:
                            pass
    
    async def send_booster_thanks(self, member: discord.Member):
        """Dankt Boostern"""
        if member.premium_since:
            embed = discord.Embed(
                title="💎 Server Booster!",
                description=f"Danke {member.mention} für das Boostern des Servers!",
                color=discord.Color.purple()
            )
            embed.set_thumbnail(url=member.display_avatar.url)
            embed.add_field(name="Booster seit", value=member.premium_since.strftime("%d.%m.%Y %H:%M"), inline=True)
            
            # In allen Welcome Channels posten
            for guild in bot.guilds:
                channel_id = self.welcome_channels.get(str(guild.id))
                if channel_id:
                    channel = guild.get_channel(channel_id)
                    if channel:
                        await channel.send(embed=embed)

welcome_system = WelcomeSystem()

# ========== TICKET SYSTEM ==========
class TicketSystem:
    def __init__(self):
        self.ticket_categories = {}
        self.support_roles = {}
        self.ticket_counters = {}
    
    async def create_ticket(self, interaction: discord.Interaction, ticket_type: str, description: str):
        """Erstellt ein neues Ticket"""
        guild = interaction.guild
        user = interaction.user
        
        # Ticket Counter erhöhen
        counter = self.ticket_counters.get(guild.id, 0) + 1
        self.ticket_counters[guild.id] = counter
        
        # Ticket Channel erstellen
        category_id = self.ticket_categories.get(guild.id)
        category = guild.get_channel(category_id) if category_id else None
        
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            user: discord.PermissionOverwrite(view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True, manage_channels=True)
        }
        
        # Support Rolle hinzufügen
        support_role_id = self.support_roles.get(guild.id)
        if support_role_id:
            support_role = guild.get_role(support_role_id)
            if support_role:
                overwrites[support_role] = discord.PermissionOverwrite(view_channel=True, send_messages=True)
        
        ticket_channel = await guild.create_text_channel(
            name=f"ticket-{counter}-{user.name}",
            category=category,
            overwrites=overwrites
        )
        
        # Ticket ID generieren
        ticket_id = f"{guild.id}-{counter}"
        
        # Ticket Daten speichern
        ticket_data = {
            "id": ticket_id,
            "user_id": user.id,
            "user_name": user.name,
            "type": ticket_type,
            "description": description,
            "channel_id": ticket_channel.id,
            "created_at": datetime.datetime.now().isoformat(),
            "status": "open",
            "claimed_by": None,
            "messages": []
        }
        storage.save_ticket(ticket_id, ticket_data)
        
        # Ticket Embed
        embed = discord.Embed(
            title=f"🎫 Ticket #{counter} - {ticket_type.upper()}",
            description=f"**Erstellt von:** {user.mention}\n**Typ:** {ticket_type}\n**Beschreibung:**\n{description}",
            color=discord.Color.blue(),
            timestamp=datetime.datetime.now()
        )
        embed.set_footer(text=f"Ticket ID: {ticket_id}")
        
        # Ticket Buttons
        view = TicketView(ticket_id)
        
        await ticket_channel.send(
            content=f"{user.mention} | <@&{support_role_id}>" if support_role_id else user.mention,
            embed=embed,
            view=view
        )
        
        # DM Bestätigung
        try:
            dm_embed = discord.Embed(
                title="✅ Ticket erstellt",
                description=f"Dein Ticket wurde erstellt!\n**Channel:** {ticket_channel.mention}\n**ID:** {ticket_id}",
                color=discord.Color.green()
            )
            await user.send(embed=dm_embed)
        except:
            pass
        
        return ticket_channel

class TicketView(View):
    def __init__(self, ticket_id):
        super().__init__(timeout=None)
        self.ticket_id = ticket_id
    
    @discord.ui.button(label="🔒 Schließen", style=discord.ButtonStyle.red, custom_id="close_ticket")
    async def close_ticket(self, interaction: discord.Interaction, button: Button):
        ticket_data = storage.get_ticket(self.ticket_id)
        if not ticket_data:
            await interaction.response.send_message("Ticket nicht gefunden!", ephemeral=True)
            return
        
        # Nur Support oder Ticket-Ersteller können schließen
        is_support = any(role.id == ticket_system.support_roles.get(interaction.guild.id) for role in interaction.user.roles)
        is_creator = interaction.user.id == ticket_data["user_id"]
        
        if not (is_support or is_creator):
            await interaction.response.send_message("Du hast keine Berechtigung!", ephemeral=True)
            return
        
        # Ticket als geschlossen markieren
        ticket_data["status"] = "closed"
        ticket_data["closed_at"] = datetime.datetime.now().isoformat()
        ticket_data["closed_by"] = interaction.user.id
        storage.save_ticket(self.ticket_id, ticket_data)
        
        # Channel sperren
        channel = interaction.guild.get_channel(ticket_data["channel_id"])
        if channel:
            await channel.set_permissions(interaction.guild.default_role, send_messages=False)
            await channel.send(f"🔒 Ticket geschlossen von {interaction.user.mention}")
        
        await interaction.response.send_message("Ticket geschlossen!", ephemeral=True)
    
    @discord.ui.button(label="📋 Transkript", style=discord.ButtonStyle.gray, custom_id="transcript")
    async def get_transcript(self, interaction: discord.Interaction, button: Button):
        ticket_data = storage.get_ticket(self.ticket_id)
        if not ticket_data:
            await interaction.response.send_message("Ticket nicht gefunden!", ephemeral=True)
            return
        
        # Hier würde Transkript-Logik kommen
        await interaction.response.send_message("Transkript-Funktion in Entwicklung!", ephemeral=True)
    
    @discord.ui.button(label="👤 Claim", style=discord.ButtonStyle.green, custom_id="claim_ticket")
    async def claim_ticket(self, interaction: discord.Interaction, button: Button):
        ticket_data = storage.get_ticket(self.ticket_id)
        if not ticket_data:
            await interaction.response.send_message("Ticket nicht gefunden!", ephemeral=True)
            return
        
        # Nur Support kann claimen
        is_support = any(role.id == ticket_system.support_roles.get(interaction.guild.id) for role in interaction.user.roles)
        if not is_support:
            await interaction.response.send_message("Nur Support kann Tickets claimen!", ephemeral=True)
            return
        
        if ticket_data["claimed_by"]:
            await interaction.response.send_message(f"Ticket bereits geclaimed von <@{ticket_data['claimed_by']}>", ephemeral=True)
            return
        
        # Ticket claimen
        ticket_data["claimed_by"] = interaction.user.id
        storage.save_ticket(self.ticket_id, ticket_data)
        
        await interaction.response.send_message(
            f"✅ Ticket geclaimed von {interaction.user.mention}",
            ephemeral=False
        )

ticket_system = TicketSystem()

# ========== GIFT CARD SHOP ==========
class GiftCardShop:
    def __init__(self):
        self.products = {
            "steam_10": {"name": "Steam Card 10€", "price": 10.0, "stock": 100},
            "steam_20": {"name": "Steam Card 20€", "price": 20.0, "stock": 50},
            "psn_10": {"name": "PSN Card 10€", "price": 10.0, "stock": 80},
            "xbox_10": {"name": "Xbox Card 10€", "price": 10.0, "stock": 60},
            "amazon_25": {"name": "Amazon Card 25€", "price": 25.0, "stock": 40}
        }
    
    def generate_code(self, length=16):
        """Generiert einen Giftcard Code"""
        chars = string.ascii_uppercase + string.digits
        return ''.join(random.choice(chars) for _ in range(length))
    
    async def create_giftcard(self, product_id: str, buyer_id: int) -> Optional[str]:
        """Erstellt eine neue Giftcard"""
        product = self.products.get(product_id)
        if not product or product["stock"] <= 0:
            return None
        
        # Code generieren
        code = self.generate_code()
        
        # Giftcard speichern
        card_data = {
            "code": code,
            "product": product["name"],
            "value": product["price"],
            "buyer_id": buyer_id,
            "purchased_at": datetime.datetime.now().isoformat(),
            "redeemed": False,
            "redeemed_by": None,
            "redeemed_at": None
        }
        storage.save_giftcard(code, card_data)
        
        # Stock reduzieren
        product["stock"] -= 1
        
        return code
    
    def get_card_info(self, code: str):
        """Holt Giftcard Informationen"""
        return storage.get_giftcard(code)

giftcard_shop = GiftCardShop()

# ========== TICKET OPTIONEN MODAL ==========
class TicketOptionsModal(Modal, title="Ticket erstellen"):
    def __init__(self, ticket_type: str):
        super().__init__()
        self.ticket_type = ticket_type
        
        self.description = TextInput(
            label="Beschreibung",
            placeholder="Beschreibe dein Anliegen...",
            style=discord.TextStyle.long,
            required=True,
            max_length=1000
        )
        
        if ticket_type == "exchange":
            self.amount = TextInput(
                label="Betrag",
                placeholder="z.B. 50€",
                required=True
            )
            self.from_currency = TextInput(
                label="Von Währung",
                placeholder="z.B. PayPal",
                required=True
            )
            self.to_currency = TextInput(
                label="Zu Währung",
                placeholder="z.B. Paysafe",
                required=True
            )
            self.add_item(self.amount)
            self.add_item(self.from_currency)
            self.add_item(self.to_currency)
        
        self.add_item(self.description)
    
    async def on_submit(self, interaction: discord.Interaction):
        description = self.description.value
        
        if self.ticket_type == "exchange":
            extra_info = f"**Betrag:** {self.amount.value}\n**Von:** {self.from_currency.value}\n**Zu:** {self.to_currency.value}\n\n**Beschreibung:**\n{description}"
            await ticket_system.create_ticket(interaction, "exchange", extra_info)
        else:
            await ticket_system.create_ticket(interaction, self.ticket_type, description)
        
        await interaction.response.send_message("✅ Ticket wird erstellt...", ephemeral=True)

# ========== TICKET SELECT MENU ==========
class TicketSelectView(View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.select(
        placeholder="🎫 Wähle Ticket-Typ...",
        options=[
            discord.SelectOption(label="Support", value="support", description="Allgemeine Hilfe", emoji="🛠️"),
            discord.SelectOption(label="Exchange", value="exchange", description="Währung tauschen", emoji="💱"),
            discord.SelectOption(label="Tweak Termin", value="tweak", description="Tweak Beratung", emoji="⚙️"),
            discord.SelectOption(label="Problem", value="problem", description="Problemmeldung", emoji="🚨"),
            discord.SelectOption(label="Sonstiges", value="other", description="Anderes Anliegen", emoji="❓")
        ]
    )
    async def select_callback(self, interaction: discord.Interaction, select: Select):
        ticket_type = select.values[0]
        modal = TicketOptionsModal(ticket_type)
        await interaction.response.send_modal(modal)

# ========== SHOP VIEW ==========
class ShopView(View):
    def __init__(self):
        super().__init__(timeout=None)
    
    @discord.ui.select(
        placeholder="🛒 Wähle Produkt...",
        options=[
            discord.SelectOption(label="Steam Card 10€", value="steam_10", emoji="🎮"),
            discord.SelectOption(label="Steam Card 20€", value="steam_20", emoji="🎮"),
            discord.SelectOption(label="PSN Card 10€", value="psn_10", emoji="🎮"),
            discord.SelectOption(label="Xbox Card 10€", value="xbox_10", emoji="🎮"),
            discord.SelectOption(label="Amazon Card 25€", value="amazon_25", emoji="📦")
        ]
    )
    async def select_callback(self, interaction: discord.Interaction, select: Select):
        product_id = select.values[0]
        product = giftcard_shop.products.get(product_id)
        
        if not product:
            await interaction.response.send_message("Produkt nicht verfügbar!", ephemeral=True)
            return
        
        embed = discord.Embed(
            title=f"🛒 {product['name']}",
            description=f"**Preis:** {product['price']}€\n**Verfügbar:** {product['stock']} Stück",
            color=discord.Color.gold()
        )
        
        view = PurchaseView(product_id)
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)

class PurchaseView(View):
    def __init__(self, product_id):
        super().__init__(timeout=300)
        self.product_id = product_id
    
    @discord.ui.button(label="✅ Kaufen", style=discord.ButtonStyle.green)
    async def purchase(self, interaction: discord.Interaction, button: Button):
        # Hier würde Zahlungslogik kommen
        # Für Demo: Direkt generieren
        code = await giftcard_shop.create_giftcard(self.product_id, interaction.user.id)
        
        if code:
            try:
                # DM an User senden
                embed = discord.Embed(
                    title="🎁 Gutschein Kauf erfolgreich!",
                    description=f"Hier ist dein Code:\n**`{code}`**\n\nBewahre ihn sicher auf!",
                    color=discord.Color.green()
                )
                embed.set_footer(text="Code wurde auch im Ticket gespeichert")
                await interaction.user.send(embed=embed)
                
                # Ticket für Buchhaltung erstellen
                product = giftcard_shop.products[self.product_id]
                description = f"**Gekauft:** {product['name']}\n**Code:** ||{code}||\n**Käufer:** {interaction.user.mention}"
                await ticket_system.create_ticket(interaction, "giftcard", description)
                
                await interaction.response.send_message("✅ Kauf erfolgreich! Checke deine DMs!", ephemeral=True)
            except:
                await interaction.response.send_message("✅ Kauf erfolgreich! Konnte keine DM senden.", ephemeral=True)
        else:
            await interaction.response.send_message("❌ Produkt nicht verfügbar!", ephemeral=True)

# ========== TWEAK TERMIN SYSTEM ==========
class TweakAppointmentSystem:
    def __init__(self):
        self.appointments = {}
    
    async def create_appointment(self, user_id: int, date: str, time: str, description: str):
        """Erstellt einen Tweak Termin"""
        appointment_id = f"tweak-{datetime.datetime.now().timestamp()}"
        
        appointment_data = {
            "id": appointment_id,
            "user_id": user_id,
            "date": date,
            "time": time,
            "description": description,
            "created_at": datetime.datetime.now().isoformat(),
            "status": "pending",
            "assigned_to": None
        }
        
        # In Datei speichern
        with open(storage.tweak_appointments_file, 'r') as f:
            appointments = json.load(f)
        appointments[appointment_id] = appointment_data
        with open(storage.tweak_appointments_file, 'w') as f:
            json.dump(appointments, f, indent=2)
        
        # Support informieren
        for guild in bot.guilds:
            support_role_id = ticket_system.support_roles.get(guild.id)
            if support_role_id:
                support_role = guild.get_role(support_role_id)
                if support_role:
                    embed = discord.Embed(
                        title="📅 Neuer Tweak Termin",
                        description=f"**User:** <@{user_id}>\n**Datum:** {date}\n**Zeit:** {time}\n**Beschreibung:** {description}",
                        color=discord.Color.blue()
                    )
                    try:
                        await support_role.send(embed=embed)
                    except:
                        pass
        
        return appointment_id

tweak_system = TweakAppointmentSystem()

# ========== DM BOT FÜR TICKETS ==========
class DMBotSystem:
    def __init__(self):
        self.dm_listeners = {}
    
    async def send_ticket_update(self, ticket_id: str, message: discord.Message):
        """Sendet Ticket-Updates per DM"""
        ticket_data = storage.get_ticket(ticket_id)
        if not ticket_data:
            return
        
        user_id = ticket_data["user_id"]
        
        try:
            user = await bot.fetch_user(user_id)
            embed = discord.Embed(
                title=f"📨 Update in Ticket #{ticket_id.split('-')[-1]}",
                description=f"**Von:** {message.author.name}\n\n{message.content}",
                color=discord.Color.blue(),
                timestamp=datetime.datetime.now()
            )
            
            # Anhänge hinzufügen
            if message.attachments:
                attachment_list = "\n".join([f"[{att.filename}]({att.url})" for att in message.attachments])
                embed.add_field(name="Anhänge", value=attachment_list, inline=False)
            
            await user.send(embed=embed)
            
            # Nachricht im Ticket loggen
            if "messages" not in ticket_data:
                ticket_data["messages"] = []
            
            ticket_data["messages"].append({
                "author": message.author.name,
                "content": message.content,
                "timestamp": message.created_at.isoformat(),
                "attachments": [att.url for att in message.attachments]
            })
            
            storage.save_ticket(ticket_id, ticket_data)
            
        except Exception as e:
            print(f"Fehler beim Senden von DM: {e}")

dm_system = DMBotSystem()

# ========== BOT EVENTS ==========
@bot.event
async def on_ready():
    print(f'✅ Bot eingeloggt als {bot.user}')
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching,
        name="deine Tickets 🎫"
    ))
    
    # Starte Aufgaben
    if not update_status.is_running():
        update_status.start()

@bot.event
async def on_member_join(member: discord.Member):
    """Wenn ein Member joinet"""
    await welcome_system.send_welcome(member)

@bot.event
async def on_member_update(before: discord.Member, after: discord.Member):
    """Wenn ein Member geboostet hat"""
    if not before.premium_since and after.premium_since:
        await welcome_system.send_booster_thanks(after)

@bot.event
async def on_message(message: discord.Message):
    """Nachrichten verarbeiten"""
    # Ignoriere Bot-Nachrichten
    if message.author.bot:
        return
    
    # Prüfe ob Nachricht in einem Ticket-Channel ist
    if message.channel.name.startswith("ticket-"):
        # Finde Ticket ID
        for ticket_id, ticket_data in storage.load_all_tickets().items():
            if ticket_data.get("channel_id") == message.channel.id:
                # Sende Update per DM
                await dm_system.send_ticket_update(ticket_id, message)
                break
    
    await bot.process_commands(message)

# ========== BOT COMMANDS ==========
@bot.command(name="setup")
@commands.has_permissions(administrator=True)
async def setup_system(ctx: commands.Context):
    """Richtet das System auf dem Server ein"""
    embed = discord.Embed(
        title="⚙️ System Setup",
        description="Richte alle Systeme ein",
        color=discord.Color.blue()
    )
    
    # Welcome Channel fragen
    embed.add_field(name="Schritt 1: Welcome Channel", 
                   value="Mentione den Welcome Channel:", inline=False)
    await ctx.send(embed=embed)
    
    def check(m):
        return m.author == ctx.author and m.channel == ctx.channel and m.channel_mentions
    
    try:
        msg = await bot.wait_for('message', timeout=60.0, check=check)
        welcome_channel = msg.channel_mentions[0]
        welcome_system.welcome_channels[str(ctx.guild.id)] = welcome_channel.id
    except:
        await ctx.send("❌ Timeout! Setup abgebrochen.")
        return
    
    # Support Rolle fragen
    embed = discord.Embed(
        title="Schritt 2: Support Rolle",
        description="Mentione die Support Rolle:",
        color=discord.Color.blue()
    )
    await ctx.send(embed=embed)
    
    def check_role(m):
        return m.author == ctx.author and m.channel == ctx.channel and m.role_mentions
    
    try:
        msg = await bot.wait_for('message', timeout=60.0, check=check_role)
        support_role = msg.role_mentions[0]
        ticket_system.support_roles[ctx.guild.id] = support_role.id
        welcome_system.auto_roles[str(ctx.guild.id)] = support_role.id
    except:
        await ctx.send("❌ Timeout! Setup abgebrochen.")
        return
    
    # Ticket Kategorie fragen
    embed = discord.Embed(
        title="Schritt 3: Ticket Kategorie",
        description="Gib die ID der Ticket Kategorie ein:",
        color=discord.Color.blue()
    )
    await ctx.send(embed=embed)
    
    def check_cat(m):
        return m.author == ctx.author and m.channel == ctx.channel
    
    try:
        msg = await bot.wait_for('message', timeout=60.0, check=check_cat)
        category_id = int(msg.content)
        category = ctx.guild.get_channel(category_id)
        if category:
            ticket_system.ticket_categories[ctx.guild.id] = category_id
    except:
        await ctx.send("❌ Ungültige Kategorie ID!")
        return
    
    # Setup komplett
    embed = discord.Embed(
        title="✅ Setup komplett!",
        description=f"""
        **Welcome Channel:** {welcome_channel.mention}
        **Support Rolle:** {support_role.mention}
        **Ticket Kategorie:** {category.name if category else 'Nicht gefunden'}
        
        Nutze `!panel` um das Control Panel zu erstellen.
        """,
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command(name="panel")
@commands.has_permissions(administrator=True)
async def create_panel(ctx: commands.Context):
    """Erstellt das Control Panel"""
    embed = discord.Embed(
        title="🎮 System Control Panel",
        description="Wähle eine Option:",
        color=discord.Color.purple()
    )
    
    embed.add_field(name="🎫 Ticket erstellen", 
                   value="Erstelle ein Support-Ticket", inline=False)
    embed.add_field(name="🛒 Giftcards kaufen", 
                   value="Kaufe Gaming Giftcards", inline=False)
    embed.add_field(name="📅 Tweak Termin", 
                   value="Buche einen Tweak Termin", inline=False)
    embed.add_field(name="🛠️ Support", 
                   value="Hilfe und Support", inline=False)
    
    view = View()
    view.add_item(Button(label="🎫 Ticket", style=discord.ButtonStyle.blurple, 
                        custom_id="create_ticket"))
    view.add_item(Button(label="🛒 Shop", style=discord.ButtonStyle.green, 
                        custom_id="open_shop"))
    view.add_item(Button(label="📅 Termin", style=discord.ButtonStyle.gray, 
                        custom_id="create_appointment"))
    view.add_item(Button(label="🛠️ Hilfe", style=discord.ButtonStyle.red, 
                        custom_id="get_help"))
    
    await ctx.send(embed=embed, view=view)

@bot.command(name="ticket")
async def create_ticket_cmd(ctx: commands.Context, *, description: str = None):
    """Erstellt ein Ticket"""
    if not description:
        await ctx.send("Bitte gib eine Beschreibung an! `!ticket <Beschreibung>`")
        return
    
    await ticket_system.create_ticket(ctx.interaction, "command", description)
    await ctx.message.add_reaction("✅")

@bot.command(name="shop")
async def shop_command(ctx: commands.Context):
    """Zeigt den Giftcard Shop"""
    embed = discord.Embed(
        title="🛒 Giftcard Shop",
        description="Wähle eine Giftcard zum Kaufen:",
        color=discord.Color.gold()
    )
    
    for product_id, product in giftcard_shop.products.items():
        embed.add_field(
            name=f"{product['name']} - {product['price']}€",
            value=f"Verfügbar: {product['stock']} Stück",
            inline=False
        )
    
    view = ShopView()
    await ctx.send(embed=embed, view=view)

@bot.command(name="termin")
async def create_appointment_cmd(ctx: commands.Context, datum: str, uhrzeit: str, *, beschreibung: str):
    """Bucht einen Tweak Termin"""
    appointment_id = await tweak_system.create_appointment(
        ctx.author.id, datum, uhrzeit, beschreibung
    )
    
    embed = discord.Embed(
        title="✅ Termin gebucht!",
        description=f"""
        **Datum:** {datum}
        **Uhrzeit:** {uhrzeit}
        **Beschreibung:** {beschreibung}
        
        Unser Support wird sich bei dir melden.
        """,
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command(name="redeem")
async def redeem_giftcard(ctx: commands.Context, code: str):
    """Löst eine Giftcard ein"""
    card_data = giftcard_shop.get_card_info(code)
    
    if not card_data:
        await ctx.send("❌ Ungültiger Code!")
        return
    
    if card_data["redeemed"]:
        await ctx.send("❌ Code bereits eingelöst!")
        return
    
    # Code als eingelöst markieren (in echt würde hier Zahlung erfolgen)
    card_data["redeemed"] = True
    card_data["redeemed_by"] = ctx.author.id
    card_data["redeemed_at"] = datetime.datetime.now().isoformat()
    storage.save_giftcard(code, card_data)
    
    embed = discord.Embed(
        title="🎉 Giftcard eingelöst!",
        description=f"Du hast **{card_data['value']}€ {card_data['product']}** erhalten!",
        color=discord.Color.green()
    )
    await ctx.send(embed=embed)

@bot.command(name="stats")
async def show_stats(ctx: commands.Context):
    """Zeigt Bot Statistiken"""
    with open(storage.tickets_file, 'r') as f:
        tickets = json.load(f)
    
    with open(storage.giftcards_file, 'r') as f:
        giftcards = json.load(f)
    
    open_tickets = sum(1 for t in tickets.values() if t.get("status") == "open")
    sold_cards = len(giftcards)
    
    embed = discord.Embed(
        title="📊 Bot Statistiken",
        color=discord.Color.blue(),
        timestamp=datetime.datetime.now()
    )
    
    embed.add_field(name="Offene Tickets", value=open_tickets, inline=True)
    embed.add_field(name="Verkaufte Giftcards", value=sold_cards, inline=True)
    embed.add_field(name="Server", value=len(bot.guilds), inline=True)
    embed.add_field(name="User", value=len(bot.users), inline=True)
    embed.add_field(name="Uptime", value=f"{bot.uptime}", inline=True)
    embed.add_field(name="Ping", value=f"{round(bot.latency * 1000)}ms", inline=True)
    
    await ctx.send(embed=embed)

# ========== TASKS ==========
@tasks.loop(minutes=5)
async def update_status():
    """Aktualisiert den Bot Status"""
    with open(storage.tickets_file, 'r') as f:
        tickets = json.load(f)
    
    open_tickets = sum(1 for t in tickets.values() if t.get("status") == "open")
    
    await bot.change_presence(activity=discord.Activity(
        type=discord.ActivityType.watching,
        name=f"{open_tickets} offene Tickets"
    ))

# ========== BUTTON HANDLERS ==========
@bot.event
async def on_interaction(interaction: discord.Interaction):
    """Handled Button Interaktionen"""
    if interaction.data.get("component_type") == 2:  Button
        custom_id = interaction.data.get("custom_id")
        
        if custom_id == "create_ticket":
            view = TicketSelectView()
            await interaction.response.send_message(
                "Wähle den Ticket-Typ:",
                view=view,
                ephemeral=True
            )
        
        elif custom_id == "open_shop":
            view = ShopView()
            await interaction.response.send_message(
                "Wähle eine Giftcard:",
                view=view,
                ephemeral=True
            )
        
        elif custom_id == "create_appointment":
            modal = Modal(title="Tweak Termin buchen")
            modal.add_item(TextInput(label="Datum", placeholder="DD.MM.YYYY"))
            modal.add_item(TextInput(label="Uhrzeit", placeholder="HH:MM"))
            modal.add_item(TextInput(
                label="Beschreibung",
                placeholder="Was möchtest du tun lassen?",
                style=discord.TextStyle.long
            ))
            await interaction.response.send_modal(modal)
        
        elif custom_id == "get_help":
            embed = discord.Embed(
                title="🛠️ Hilfe & Support",
                description="""
                **📖 Verfügbare Commands:**
                `!ticket <beschreibung>` - Erstellt ein Ticket
                `!shop` - Öffnet den Giftcard Shop
                `!termin <datum> <uhrzeit> <beschreibung>` - Bucht Termin
                `!redeem <code>` - Löst Giftcard ein
                `!stats` - Zeigt Statistiken
                
                **🎫 Ticket Arten:**
                • Support - Allgemeine Hilfe
                • Exchange - Währung tauschen
                • Tweak - Tweak Beratung
                • Problem - Probleme melden
                
                **🛒 Shop:**
                Steam, PSN, Xbox, Amazon Cards
                """,
                color=discord.Color.blue()
            )
            await interaction.response.send_message(embed=embed, ephemeral=True)

# ========== HELPER FUNCTIONS ==========
def storage_load_all_tickets(self):
    """Lädt alle Tickets"""
    with open(self.tickets_file, 'r') as f:
        return json.load(f)

DataStorage.load_all_tickets = storage_load_all_tickets

# ========== ERROR HANDLING ==========
@bot.event
async def on_command_error(ctx: commands.Context, error):
    """Handled Command Errors"""
    if isinstance(error, commands.MissingPermissions):
        await ctx.send("❌ Du hast keine Berechtigung für diesen Befehl!")
    elif isinstance(error, commands.MissingRequiredArgument):
        await ctx.send(f"❌ Fehlendes Argument: `{error.param.name}`")
    else:
        await ctx.send(f"❌ Fehler: {str(error)}")
        print(f"Error: {error}")

# ========== START BOT ==========
if __name__ == "__main__":
    # Starte Flask Server für Uptime
    keep_alive()
    
    # Bot Token aus Umgebungsvariablen holen
    TOKEN = os.environ.get('MTQ2NjUzMTg4NTAxNzcyNzA0OA.GdQQRT.LPbjpdPcNr4Ji7_ISYG65YCrhkRddM0SSuu7w4')
    
    if not TOKEN:
        print("❌ DISCORD_TOKEN nicht gefunden!")
        print("Setze ihn in Replit Secrets!")
    else:
        bot.run(TOKEN)
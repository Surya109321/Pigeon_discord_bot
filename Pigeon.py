import datetime
import random
import time
import aiosqlite
import discord
from discord.ext import commands, tasks
from config import TOKEN

intents = discord.Intents.default()
intents.message_content = True

# Restricted commands: "pigeon market_event <event_type>", "pigeon reset_hello", "pigeon reset_daily", and "pigeon debug_commands"
# Secret commands: "pigeon roast", "pigeon are", and "pigeon fry"

bot = commands.Bot(command_prefix="pigeon ", intents=intents)

SURYA_ID = 1389704407876374645


def is_surya():
  async def predicate(ctx):
    return ctx.author.id == SURYA_ID

  return commands.check(predicate)


DB_NAME = "pigeon_network.db"
TOTAL_FLIGHT_DURATION = 300

async def init_db():
  """Initializes all SQLite database tables for Pigeon."""
  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute("""
            CREATE TABLE IF NOT EXISTS user_inventories (
                user_id TEXT PRIMARY KEY,
                gold INT DEFAULT 10,
                silver INT DEFAULT 50,
                bronze INT DEFAULT 100
            )
        """)
    await db.execute("""
            CREATE TABLE IF NOT EXISTS flights (
                flight_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                origin TEXT,
                destination TEXT,
                item_type TEXT,
                amount INT,
                arrival_time REAL
            )
        """)
    await db.execute("""
            CREATE TABLE IF NOT EXISTS resources (
                resource_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT,
                keyword TEXT,
                content TEXT
            )
        """)
    await db.execute("""
            CREATE TABLE IF NOT EXISTS bounties (
                bounty_id INTEGER PRIMARY KEY AUTOINCREMENT,
                creator_id TEXT,
                description TEXT,
                status TEXT DEFAULT 'Open',
                claimer_id TEXT
            )
        """)
    await db.execute("""
            CREATE TABLE IF NOT EXISTS greeted_users (
                user_id TEXT PRIMARY KEY
            )
        """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS player_items (
            user_id TEXT,
            item_id TEXT,
            quantity INT DEFAULT 1,
            PRIMARY KEY (user_id, item_id)
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS stocks (
            ticker TEXT PRIMARY KEY,
            name TEXT,
            currency TEXT,
            price INT,
            previous_price INT
        )
    """)
    await db.execute("""
        CREATE TABLE IF NOT EXISTS portfolios (
            user_id TEXT,
            ticker TEXT,
            shares INT DEFAULT 0,
            PRIMARY KEY (user_id, ticker)
        )
    """)
    default_stocks = [
        ("SEED", "Sunflower Seed Co.", "bronze", 20, 20),
        ("NEST", "Twig & Feather Real Estate", "silver", 15, 15),
        ("CAW", "Global Carrier Airlines", "gold", 5, 5),
    ]
    await db.executemany(
        """
            INSERT OR IGNORE INTO stocks (ticker, name, currency, price, previous_price)
            VALUES (?, ?, ?, ?, ?)
        """,
        default_stocks,
    )
    await db.commit()

@bot.command()
async def directory(ctx):
  """Usage: pigeon directory"""
  embed = discord.Embed(
      title="Pigeon Command Directory",
      description=(
          "Here is the complete handbook for all cross-server carrier pigeon"
          " operations:"
      ),
      color=discord.Color.teal(),
  )
  embed.add_field(
      name="Economy & Flight",
      value=(
          "• `pigeon dispatch <ServerID> <item> <amount>` — Send cargo across"
          " servers\n• `pigeon flights` — Open live flight radar & progress"
          " bars\n• `pigeon cancel <flight_id>` — Recall an active flight\n•"
          " `pigeon send <item> <amount> <user_id>` — Send items directly to a user"
          "\n• `pigeon balance` - Check your balance\n• `pigeon inventory` - view "
          "all of the permanent items you have purchased\n• `pigeon market` - Opens"
          "the Pigeon Stock Market\n• `pigeon invest & pigeon sell` - Buy and sell "
          "stocks to earn more dinero"
      ),
      inline=False,
  )
  embed.add_field(
      name="Teamwork & Nesting",
      value=(
          "• `pigeon stash <keyword> <content>` — Save a link/snippet\n• `pigeon"
          " nest <keyword>` — Retrieve a stashed item\n• `pigeon bounty"
          " <desc>` — Post a team task\n• `pigeon bounties` — View open tasks\n•"
          " `pigeon claim <id>` — Claim a task\n• `pigeon poll <question>` —"
          " Create a poll\n• `pigeon high_five` - Teamwork makes the dream work"
      ),
      inline=False,
  )
  embed.add_field(
      name="Social & Utilities",
      value=(
          "•`pigeon dm <user_id> <msg>` — Send a cross-server ID-based DM"
          " \n• `pigeon hello` — Greet the bot\n• `pigeon daily` - Collect "
          "your daily loot\n• `pigeon shop & pigeon buy <item_id>` - Visit "
          "the pigeon market and spend some of your dinero\n• `pigeon wordchain`"
          " - Play the game"
      ),
      inline=False,
  )
  embed.set_footer(
      text=(
          "Command Prefix: pigeon | Built to solve the issue of "
          "cross-server coordination and to create a model economy "
          "for learning purposes"
      )
  )
  
  await ctx.send(embed=embed)

import random
five = random.choice(["high five!", "\U0001FAF8", "\U0001FAF7"])
@bot.command()
async def high_five(ctx):
  await ctx.send(f"{five}")

SHOP_ITEMS = {
    "speed_seed": {
        "name": "⚡ Express Speed Seed",
        "currency": "silver",
        "price": 30,
        "description": "Cuts all your active flight times in half immediately!",
    },
    "golden_feather": {
        "name": "🪶 Golden Feather",
        "currency": "gold",
        "price": 15,
        "description": "Unlocks a shiny flex badge and upgrades your status.",
    },
    "crumb_pack": {
        "name": "🍞 Crumb Pack",
        "currency": "bronze",
        "price": 50,
        "description": "Restocks your balance with +10 Silver.",
    },
}

@bot.command()
async def shop(ctx):
  """Usage: pigeon shop"""
  embed = discord.Embed(
      title="🏪 The Carrier Pigeon Shop",
      description="Spend your hard-earned gold, silver, and bronze! Use `pigeon buy <item_id>` to purchase.",
      color=discord.Color.purple(),
  )

  for item_id, info in SHOP_ITEMS.items():
    embed.add_field(
        name=f"{info['name']} (`{item_id}`)",
        value=f"**Cost:** `{info['price']} {info['currency'].title()}`\n{info['description']}",
        inline=False,
    )

  embed.set_footer(text="Example: pigeon buy speed_seed")
  await ctx.send(embed=embed)

@bot.command()
async def inventory(ctx):
  """Usage: pigeon inventory"""
  user_id = str(ctx.author.id)

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT item_id, quantity FROM player_items WHERE user_id = ?",
        (user_id,),
    ) as cursor:
      items = await cursor.fetchall()

  if not items:
    await ctx.send(
        f"{ctx.author.mention}, your item collection is empty! Visit `pigeon"
        " shop` to buy permanent gear."
    )
    return

  embed = discord.Embed(
      title=f"Permanent Inventory — {ctx.author.display_name}",
      description="Rare badges, collectibles, and gear owned by you:",
      color=discord.Color.blurple(),
  )

  for item_id, qty in items:
    item_info = SHOP_ITEMS.get(item_id, {"name": item_id.title(), "description": "Special item"})
    qty_display = f" (x{qty})" if qty > 1 else ""
    
    embed.add_field(
        name=f"{item_info['name']}{qty_display}",
        value=item_info["description"],
        inline=False,
    )

  embed.set_footer(text="Permanent items stay with you forever!")
  await ctx.send(embed=embed)

@bot.command()
async def buy(ctx, item_id: str):
  """Usage: pigeon buy <item_id>"""
  user_id = str(ctx.author.id)
  item_id = item_id.lower()

  if item_id not in SHOP_ITEMS:
    await ctx.send(
        f"Item `{item_id}` doesn't exist! Type `pigeon shop` to see valid item IDs."
    )
    return

  item = SHOP_ITEMS[item_id]
  currency = item["currency"]
  price = item["price"]

  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute(
        """
            INSERT INTO user_inventories (user_id) 
            VALUES (?) 
            ON CONFLICT(user_id) DO NOTHING
        """,
        (user_id,),
    )
    await db.commit()

    async with db.execute(
        f"SELECT {currency} FROM user_inventories WHERE user_id = ?", (user_id,)
    ) as cursor:
      row = await cursor.fetchone()
      current_bal = row[0] if row else 0

    if current_bal < price:
      await ctx.send(
          f"**Not enough {currency.title()}!** You need `{price}`, but only have `{current_bal}`."
      )
      return

    await db.execute(
        f"UPDATE user_inventories SET {currency} = {currency} - ? WHERE user_id = ?",
        (price, user_id),
    )

    effect_msg = ""
    if item_id == "speed_seed":
      current_time = time.time()
      await db.execute(
          """
              UPDATE flights 
              SET arrival_time = ? + ((arrival_time - ?) / 2)
              WHERE user_id = ? AND arrival_time > ?
          """,
          (current_time, current_time, user_id, current_time),
      )
      effect_msg = "All of your active flights just got a **2x speed boost**!"

    elif item_id == "crumb_pack":
      await db.execute(
          "UPDATE user_inventories SET silver = silver + 10 WHERE user_id = ?",
          (user_id,),
      )
      effect_msg = "**+10 Silver** has been added to your treasury!"

    elif item_id == "golden_feather":
      await db.execute(
          """
              INSERT INTO player_items (user_id, item_id, quantity) 
              VALUES (?, ?, 1)
              ON CONFLICT(user_id, item_id) 
              DO UPDATE SET quantity = quantity + 1
          """,
          (user_id, item_id),
      )
      effect_msg = "You now permanently possess the legendary Golden Feather"

    await db.commit()

  await ctx.send(
      f"**Purchase Complete!** You bought **{item['name']}** for `{price} {currency.title()}`.\n {effect_msg}"
  )

@bot.command()
async def balance(ctx):
  """Usage: pigeon balance"""
  user_id = str(ctx.author.id)

  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute(
        """
            INSERT INTO user_inventories (user_id) 
            VALUES (?) 
            ON CONFLICT(user_id) DO NOTHING
        """,
        (user_id,),
    )
    await db.commit()

    async with db.execute(
        "SELECT gold, silver, bronze FROM user_inventories WHERE user_id = ?",
        (user_id,),
    ) as cursor:
      row = await cursor.fetchone()

  gold, silver, bronze = row if row else (10, 50, 100)

  embed = discord.Embed(
      title=f"🪙 Pigeon Treasury — {ctx.author.display_name}",
      description="Here are the contents of your resources:",
      color=discord.Color.gold(),
  )
  embed.add_field(name="🟡 Gold", value=f"`{gold}` units", inline=True)
  embed.add_field(name="⚪ Silver", value=f"`{silver}` units", inline=True)
  embed.add_field(name="🟤 Bronze", value=f"`{bronze}` units", inline=True)
  embed.set_footer(
      text="Use `pigeon dispatch` or `pigeon send` to trade resources."
  )

  await ctx.send(embed=embed)

@bot.command()
@commands.cooldown(1, 86400, commands.BucketType.user)
async def daily(ctx):
  """Usage: pigeon daily"""
  user_id = str(ctx.author.id)

  gold_reward = 5
  silver_reward = 25
  bronze_reward = 50

  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute(
        """
            INSERT INTO user_inventories (user_id) 
            VALUES (?) 
            ON CONFLICT(user_id) DO NOTHING
        """,
        (user_id,),
    )

    await db.execute(
        """
            UPDATE user_inventories 
            SET gold = gold + ?, silver = silver + ?, bronze = bronze + ? 
            WHERE user_id = ?
        """,
        (gold_reward, silver_reward, bronze_reward, user_id),
    )
    await db.commit()

  embed = discord.Embed(
      title=f"Daily Loot Claimed — {ctx.author.display_name}",
      description="Your carrier pigeon returned with your daily loot!",
      color=discord.Color.green(),
  )
  embed.add_field(name="🟡 Gold Added", value=f"`+{gold_reward}`", inline=True)
  embed.add_field(name="⚪ Silver Added", value=f"`+{silver_reward}`", inline=True)
  embed.add_field(name="🟤 Bronze Added", value=f"`+{bronze_reward}`", inline=True)
  embed.set_footer(text="Come back in 24 hours for your next reward!")

  await ctx.send(embed=embed)

@bot.event
async def on_command_error(ctx, error):
  if isinstance(error, commands.CommandNotFound):
    return
  
  elif isinstance(error, commands.CommandOnCooldown):
    hours, remainder = divmod(int(error.retry_after), 3600)
    minutes, _ = divmod(remainder, 60)
    await ctx.send(
        f"Pigeons are resting! You can claim your next daily reward in **{hours} hours and {minutes} minutes**."
    )
    return

  elif isinstance(error, commands.CheckFailure):
    await ctx.send("🔒 **Access Denied!** Only the bot creator can run this command.")
  elif isinstance(error, commands.MissingRequiredArgument):
    await ctx.send("❌ **Missing argument!** Type `pigeon directory` for correct usage.")
  elif isinstance(error, commands.BadArgument):
    await ctx.send("❌ **Invalid input!** Make sure you are using numbers for IDs or amounts.")
  else:
    await ctx.send(f"❌ An unexpected error occurred: `{error}`")
    raise error

@tasks.loop(minutes=5)
async def update_stock_prices():
  """Fluctuates stock prices every 5 minutes by -25% to +30%."""
  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute("SELECT ticker, price FROM stocks") as cursor:
      stocks = await cursor.fetchall()

    for ticker, current_price in stocks:
      # Random change between -25% and +30%
      change_percent = random.uniform(-0.25, 0.30)
      new_price = max(1, round(current_price * (1 + change_percent)))

      await db.execute(
          """
              UPDATE stocks 
              SET previous_price = ?, price = ? 
              WHERE ticker = ?
          """,
          (current_price, new_price, ticker),
      )
    await db.commit()


@update_stock_prices.before_loop
async def before_update_stock_prices():
  await bot.wait_until_ready()

@bot.command()
async def market(ctx):
  """Usage: pigeon market"""
  user_id = str(ctx.author.id)

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT ticker, name, currency, price, previous_price FROM stocks"
    ) as cursor:
      stocks = await cursor.fetchall()

    async with db.execute(
        "SELECT ticker, shares FROM portfolios WHERE user_id = ? AND shares > 0",
        (user_id,),
    ) as cursor:
      holdings = dict(await cursor.fetchall())

  embed = discord.Embed(
      title="📈 Pigeon Stock Exchange (PSE)",
      description="Prices update every 5 minutes! Use `pigeon invest <ticker> <shares>` or `pigeon sell <ticker> <shares>`.",
      color=discord.Color.green(),
  )

  for ticker, name, currency, price, prev_price in stocks:
    diff = price - prev_price
    if diff > 0:
      trend = f"🟢 +{diff}"
    elif diff < 0:
      trend = f"🔴 {diff}"
    else:
      trend = "⚪ 0"

    owned = holdings.get(ticker, 0)
    embed.add_field(
        name=f"{name} (`{ticker}`)",
        value=(
            f"**Price:** `{price} {currency.title()}` ({trend})\n"
            f"**Your Shares:** `{owned}`"
        ),
        inline=False,
    )

  await ctx.send(embed=embed)


@bot.command()
async def invest(ctx, ticker: str, shares: int):
  """Usage: pigeon invest CAW 2"""
  user_id = str(ctx.author.id)
  ticker = ticker.upper()

  if shares <= 0:
    await ctx.send("You must buy at least 1 share!")
    return

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT name, currency, price FROM stocks WHERE ticker = ?", (ticker,)
    ) as cursor:
      stock = await cursor.fetchone()

    if not stock:
      await ctx.send(
          f"Ticker `{ticker}` not found! Type `pigeon market` to see active stocks."
      )
      return

    name, currency, price = stock
    total_cost = price * shares

    await db.execute(
        "INSERT INTO user_inventories (user_id) VALUES (?) ON CONFLICT(user_id) DO NOTHING",
        (user_id,),
    )

    async with db.execute(
        f"SELECT {currency} FROM user_inventories WHERE user_id = ?", (user_id,)
    ) as cursor:
      row = await cursor.fetchone()
      current_bal = row[0] if row else 0

    if current_bal < total_cost:
      await ctx.send(
          f"Not enough {currency.title()}! `{shares}` shares of `{ticker}`"
          f" cost `{total_cost}`, but you only have `{current_bal}`."
      )
      return

    await db.execute(
        f"UPDATE user_inventories SET {currency} = {currency} - ? WHERE user_id = ?",
        (total_cost, user_id),
    )
    await db.execute(
        """
            INSERT INTO portfolios (user_id, ticker, shares) 
            VALUES (?, ?, ?)
            ON CONFLICT(user_id, ticker) 
            DO UPDATE SET shares = shares + ?
        """,
        (user_id, ticker, shares, shares),
    )
    await db.commit()

  await ctx.send(
      f"Invested! Bought `{shares}` shares of **{name} (`{ticker}`)**"
      f" for `{total_cost} {currency.title()}`."
  )


@bot.command()
async def sell(ctx, ticker: str, shares: int):
  """Usage: pigeon sell CAW 2"""
  user_id = str(ctx.author.id)
  ticker = ticker.upper()

  if shares <= 0:
    await ctx.send("You must sell at least 1 share!")
    return

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT name, currency, price FROM stocks WHERE ticker = ?", (ticker,)
    ) as cursor:
      stock = await cursor.fetchone()

    if not stock:
      await ctx.send(f"Ticker `{ticker}` not found!")
      return

    name, currency, price = stock

    async with db.execute(
        "SELECT shares FROM portfolios WHERE user_id = ? AND ticker = ?",
        (user_id, ticker),
    ) as cursor:
      row = await cursor.fetchone()
      owned_shares = row[0] if row else 0

    if owned_shares < shares:
      await ctx.send(
          f"You only own `{owned_shares}` shares of `{ticker}`!"
      )
      return

    payout = price * shares

    await db.execute(
        "UPDATE portfolios SET shares = shares - ? WHERE user_id = ? AND ticker = ?",
        (shares, user_id, ticker),
    )
    await db.execute(
        f"UPDATE user_inventories SET {currency} = {currency} + ? WHERE user_id = ?",
        (payout, user_id),
    )
    await db.commit()

  await ctx.send(
      f"Sold! Cashed out `{shares}` shares of **{name} (`{ticker}`)**"
      f" for `{payout} {currency.title()}`!"
  )

@tasks.loop(seconds=30)
async def check_arrivals():
  """Runs every 30 seconds to process landed carrier pigeon flights."""
  current_time = time.time()

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        """
            SELECT flight_id, user_id, origin, item_type, amount 
            FROM flights 
            WHERE arrival_time <= ?
        """,
        (current_time,),
    ) as cursor:
      landed_flights = await cursor.fetchall()

    if not landed_flights:
      return

    for flight_id, recipient_id, origin, item_type, amount in landed_flights:
      async with db.execute(
          "SELECT 1 FROM user_inventories WHERE user_id = ?", (recipient_id,)
      ) as cursor:
        exists = await cursor.fetchone()

      if not exists:
        await db.execute(
            """
                INSERT INTO user_inventories (user_id, gold, silver, bronze) 
                VALUES (?, 10, 50, 100)
            """,
            (recipient_id,),
        )

      await db.execute(
          f"""
              UPDATE user_inventories 
              SET {item_type} = {item_type} + ? 
              WHERE user_id = ?
          """,
          (amount, recipient_id),
      )

      await db.execute(
          "DELETE FROM flights WHERE flight_id = ?", (flight_id,)
      )
      await db.commit()

      try:
        user = await bot.fetch_user(int(recipient_id))
        clean_item = item_type.replace("_", " ").title()
        await user.send(
            f"**Carrier Pigeon Landed!** A pigeon flew in from **{origin}**"
            f" carrying **{amount} {clean_item}** for your loft!"
        )
      except Exception:
        pass


@check_arrivals.before_loop
async def before_check_arrivals():
  await bot.wait_until_ready()


# Bot Event
@bot.event
async def on_ready():
  await init_db()
  if not check_arrivals.is_running():
    check_arrivals.start()
  if not update_stock_prices.is_running():
    update_stock_prices.start()
  print(f"{bot.user} says caw caw caw")

@bot.command()
async def hello(ctx):
  """Greets the user. Shows the directory automatically on the very first hello."""
  user_id = str(ctx.author.id)
  username = ctx.author.name

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT 1 FROM greeted_users WHERE user_id = ?", (user_id,)
    ) as cursor:
      has_greeted = await cursor.fetchone()

    if not has_greeted:
      await db.execute(
          "INSERT INTO greeted_users (user_id) VALUES (?)", (user_id,)
      )
      await db.commit()

      await ctx.send(
          f"Caw! Hello, {ctx.author.mention}. Since this is"
          " your first time calling me, here is your command handbook:"
      )
      await directory(ctx)
      return

  if username == "s_k109":
    await ctx.send("Hello Surya")
  else:
    current_hour = datetime.datetime.utcnow().hour
    if 5 <= current_hour < 12:
      time_greeting = "Good morning"
    elif 12 <= current_hour < 17:
      time_greeting = "Good afternoon"
    elif 17 <= current_hour < 21:
      time_greeting = "Good evening"
    else:
      time_greeting = "caw caw"

    await ctx.send(f"{time_greeting}, {ctx.author.mention}.")


@bot.command()
async def dispatch(ctx, dest_guild_id: str, item_type: str, amount: int):
  """Usage: pigeon dispatch <ServerID> <gold/silver/bronze> <amount>"""
  user_id = str(ctx.author.id)
  origin_server = str(ctx.guild.name) if ctx.guild else "Private Message"
  item_type = item_type.lower()

  valid_items = ["gold", "silver", "bronze"]
  if item_type not in valid_items:
    await ctx.send(
        "Invalid item type! Choose from: `gold`, `silver`, `bronze`."
    )
    return

  if amount <= 0:
    await ctx.send("You must send a positive amount of resources!")
    return

  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute(
        """
            INSERT INTO user_inventories (user_id) 
            VALUES (?) 
            ON CONFLICT(user_id) DO NOTHING
        """,
        (user_id,),
    )
    await db.commit()

    async with db.execute(
        f"SELECT {item_type} FROM user_inventories WHERE user_id = ?", (user_id,)
    ) as cursor:
      row = await cursor.fetchone()
      current_balance = row[0] if row and row[0] is not None else 10

      if current_balance < amount:
        await ctx.send(
            f"Not enough items! You only have `{current_balance}` {item_type}."
        )
        return

    await db.execute(
        f"UPDATE user_inventories SET {item_type} = {item_type} - ? WHERE user_id = ?",
        (amount, user_id),
    )
    arrival_time = time.time() + TOTAL_FLIGHT_DURATION
    await db.execute(
        """
            INSERT INTO flights (user_id, origin, destination, item_type, amount, arrival_time)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
        (user_id, origin_server, dest_guild_id, item_type, amount, arrival_time),
    )
    await db.commit()

  await ctx.send(
      f"Flight Dispatched! Your carrier pigeon is flying to Server"
      f" `{dest_guild_id}` carrying **{amount}x {item_type.title()}**. ETA: 5 minutes."
  )


def build_flight_progress_bar(
    remaining_seconds: float, total_seconds: float
) -> str:
  elapsed = max(0.0, total_seconds - remaining_seconds)
  progress_ratio = min(1.0, elapsed / total_seconds)
  bar_length = 10
  pigeon_pos = int(progress_ratio * bar_length)

  track = ["━"] * bar_length
  if pigeon_pos >= bar_length:
    track[-1] = "🕊️"
  else:
    track[pigeon_pos] = "🕊️"

  return f"🏠 `{''.join(track)}` 🏰 ({int(progress_ratio * 100)}%)"


@bot.command()
async def flights(ctx):
  """Usage: pigeon flights"""
  user_id = str(ctx.author.id)
  current_time = time.time()

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        """
            SELECT flight_id, origin, destination, item_type, amount, arrival_time
            FROM flights
            WHERE user_id = ?
            ORDER BY arrival_time ASC
        """,
        (user_id,),
    ) as cursor:
      active_flights = await cursor.fetchall()

  if not active_flights:
    await ctx.send(
        f"{ctx.author.mention}, all of your carrier pigeons are currently"
        " resting. Use `pigeon dispatch` to send one out."
    )
    return

  embed = discord.Embed(
      title=f"📡 Pigeon Flight Radar — {ctx.author.display_name}",
      description="Live telemetry for your carrier pigeons currently crossing the server void:",
      color=discord.Color.teal(),
  )

  for flight in active_flights:
    flight_id, origin_guild, dest_guild, item_type, amount, arrival_time = flight
    remaining = max(0.0, arrival_time - current_time)
    clean_item = item_type.replace("_", " ").title()
    unix_arrival = int(arrival_time)

    progress_bar = build_flight_progress_bar(remaining, TOTAL_FLIGHT_DURATION)

    if remaining <= 0:
      status_line = "🛬 **Landing now!** (Awaiting next sweep)"
    else:
      status_line = f"⏳ **ETA:** <t:{unix_arrival}:R> (at <t:{unix_arrival}:t>)"

    embed.add_field(
        name=f"Flight #{flight_id} • Carrying {amount}x {clean_item}",
        value=(
            f"**Route:** `{origin_guild}` ➔ `{dest_guild}`\n"
            f"{progress_bar}\n"
            f"{status_line}"
        ),
        inline=False,
    )

  embed.set_footer(text="Carrier pigeons deliver automatically upon landing.")
  await ctx.send(embed=embed)


@bot.command()
async def cancel(ctx, flight_id: int):
  """Usage: pigeon cancel <flight_id>"""
  user_id = str(ctx.author.id)

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        """
            SELECT flight_id, item_type, amount 
            FROM flights 
            WHERE flight_id = ? AND user_id = ?
        """,
        (flight_id, user_id),
    ) as cursor:
      flight = await cursor.fetchone()

    if not flight:
      await ctx.send(
          f"{ctx.author.mention}, you don't have an active flight with ID"
          f" `#{flight_id}`!"
      )
      return

    _, item_type, amount = flight

    await db.execute(
        f"""
            UPDATE user_inventories 
            SET {item_type} = {item_type} + ? 
            WHERE user_id = ?
        """,
        (amount, user_id),
    )
    await db.execute("DELETE FROM flights WHERE flight_id = ?", (flight_id,))
    await db.commit()

  clean_item = item_type.replace("_", " ").title()
  await ctx.send(
      f"**Flight #{flight_id} Recalled!** Your carrier pigeon turned around"
      f" and safely returned. **{amount} {clean_item}** have been refunded to"
      " your inventory."
  )


@bot.command()
async def send(ctx, item_type: str, amount: int, recipient_id: int):
  """Usage: pigeon send silver 5 <UserID>"""
  item_type = item_type.lower()
  valid_items = ["gold", "silver", "bronze"]
  if item_type not in valid_items:
    await ctx.send(
        "Invalid resource. Choose from: `gold`, `silver`, or `bronze`."
    )
    return

  if amount <= 0:
    await ctx.send("You must send a positive amount of resources")
    return

  sender_id = str(ctx.author.id)
  origin_server = str(ctx.guild.name) if ctx.guild else "Private Message"

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        f"SELECT {item_type} FROM user_inventories WHERE user_id = ?",
        (sender_id,),
    ) as cursor:
      row = await cursor.fetchone()

    current_bal = row[0] if row else 0

    if current_bal < amount:
      await ctx.send(
          f"You don't have enough {item_type}. You currently have"
          f" `{current_bal}` units."
      )
      return

    await db.execute(
        f"UPDATE user_inventories SET {item_type} = {item_type} - ? WHERE"
        " user_id = ?",
        (amount, sender_id),
    )

    arrival_time = time.time() + TOTAL_FLIGHT_DURATION
    await db.execute(
        """
            INSERT INTO flights (user_id, origin, destination, item_type, amount, arrival_time)
            VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            str(recipient_id),
            origin_server,
            str(recipient_id),
            item_type,
            amount,
            arrival_time,
        ),
    )
    await db.commit()

  try:
    recipient = await bot.fetch_user(recipient_id)
    recipient_name = recipient.name
  except Exception:
    recipient_name = f"User ID `{recipient_id}`"

  clean_item = item_type.title()
  await ctx.send(
      f"Carrier Pigeon Dispatched. **{amount} {clean_item}** are flying"
      f" to **{recipient_name}**. Estimated arrival time: **5 minutes**"
  )


@bot.command()
async def stash(ctx, keyword: str, *, content: str):
  """Usage: pigeon stash api_docs https://..."""
  user_id = str(ctx.author.id)
  keyword = keyword.lower()

  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute(
        "INSERT INTO resources (user_id, keyword, content) VALUES (?, ?, ?)",
        (user_id, keyword, content),
    )
    await db.commit()

  await ctx.send(
      f"Stashed! Saved under keyword `#{keyword}`. Type"
      f" `pigeon nest {keyword}` to retrieve it anytime."
  )


@bot.command()
async def nest(ctx, keyword: str):
  """Usage: pigeon nest api_docs"""
  keyword = keyword.lower()

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT content FROM resources WHERE keyword = ? ORDER BY resource_id"
        " DESC LIMIT 1",
        (keyword,),
    ) as cursor:
      result = await cursor.fetchone()

  if not result:
    await ctx.send(
        f"No resource found stored under `#{keyword}` in the nest!"
    )
    return

  content = result[0]
  await ctx.send(f"📦 **Retrieved from Nest (`#{keyword}`):**\n{content}")


@bot.command()
async def bounty(ctx, *, description: str):
  """Usage: pigeon bounty Finish UI"""
  creator_id = str(ctx.author.id)

  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute(
        "INSERT INTO bounties (creator_id, description, status) VALUES (?, ?,"
        " 'Open')",
        (creator_id, description),
    )
    await db.commit()

  await ctx.send(
      "**New Bounty Posted to the Board!** Team members can type `pigeon"
      " bounties` to view active tasks."
  )


@bot.command()
async def bounties(ctx):
  """Usage: pigeon bounties"""
  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT bounty_id, description, status FROM bounties WHERE status ="
        " 'Open'"
    ) as cursor:
      open_bounties = await cursor.fetchall()

  if not open_bounties:
    await ctx.send("The bounty board is completely empty! Great job team.")
    return

  embed = discord.Embed(
      title="📋 Active Hackathon Bounties",
      description=(
          "Use `pigeon claim <id>` to take a task and notify the team."
      ),
      color=discord.Color.gold(),
  )
  for b_id, desc, status in open_bounties:
    embed.add_field(name=f"Bounty #{b_id}", value=f"• {desc}", inline=False)

  await ctx.send(embed=embed)


@bot.command()
async def claim(ctx, bounty_id: int):
  """Usage: pigeon claim 1"""
  user_id = str(ctx.author.id)

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute(
        "SELECT status FROM bounties WHERE bounty_id = ?", (bounty_id,)
    ) as cursor:
      row = await cursor.fetchone()

    if not row:
      await ctx.send(f"Bounty `#{bounty_id}` does not exist.")
      return

    if row[0] == "Claimed":
      await ctx.send(
          f"Bounty `#{bounty_id}` has already been claimed by someone else!"
      )
      return

    await db.execute(
        "UPDATE bounties SET status = 'Claimed', claimer_id = ? WHERE bounty_id"
        " = ?",
        (user_id, bounty_id),
    )
    await db.commit()

  await ctx.send(
      f"🎯 {ctx.author.mention} has claimed **Bounty #{bounty_id}**! Good luck"
      " hacking!"
  )


@bot.command()
async def poll(ctx, *, question: str):
  """Usage: pigeon poll Question"""
  embed = discord.Embed(
      title="📊 Carrier Pigeon Poll",
      description=f"**{question}**",
      color=discord.Color.blue(),
  )
  embed.set_footer(text=f"Poll dispatched by {ctx.author.name}")

  poll_message = await ctx.send(embed=embed)
  await poll_message.add_reaction("👍")
  await poll_message.add_reaction("👎")

CHAIN_STARTERS = [
    "pigeon", "feather", "flight", "beacon", "packet",
    "server", "network", "cipher", "script", "python"
]

import asyncio
@bot.command()
async def wordchain(ctx):
  """Usage: pigeon wordchain"""
  current_word = random.choice(CHAIN_STARTERS)
  used_words = {current_word}
  last_player = None
  turn_count = 0

  embed = discord.Embed(
      title="🔗 Flock Word Chain!",
      description=(
          f"Starting word: **`{current_word.upper()}`**\n\n"
          f"Reply with any single English word starting with **`{current_word[-1].upper()}`**!\n"
          "• **+5 Bronze** per valid word\n"
          "• **+15 Silver** bonus for the last player standing\n"
          "• **12 seconds** per turn — no repeating words!"
      ),
      color=discord.Color.teal(),
  )
  await ctx.send(embed=embed)

  def check(message):
    if message.author.bot or message.channel != ctx.channel:
      return False
    if last_player and message.author == last_player and turn_count > 1:
      return False

    word = message.content.strip().lower()
    return (
        word.isalpha()
        and len(word) >= 2
        and word.startswith(current_word[-1])
        and word not in used_words
    )

  async with aiosqlite.connect(DB_NAME) as db:
    while True:
      try:
        msg = await bot.wait_for("message", timeout=12.0, check=check)
      except asyncio.TimeoutError:
        break

      current_word = msg.content.strip().lower()
      used_words.add(current_word)
      last_player = msg.author
      turn_count += 1
      player_id = str(msg.author.id)
      await db.execute(
          """
              INSERT INTO user_inventories (user_id) 
              VALUES (?) 
              ON CONFLICT(user_id) DO NOTHING
          """,
          (player_id,),
      )
      await db.execute(
          "UPDATE user_inventories SET bronze = bronze + 5 WHERE user_id = ?",
          (player_id,),
      )
      await db.commit()

      await msg.add_reaction("✅")
      await ctx.send(
          f"**{msg.author.display_name}** played **`{current_word.upper()}`** (+5 Bronze)!\n"
          f"➡️ Next letter: **`{current_word[-1].upper()}`** *(12s)*"
      )

    if last_player:
      winner_id = str(last_player.id)
      await db.execute(
          "UPDATE user_inventories SET silver = silver + 15 WHERE user_id = ?",
          (winner_id,),
      )
      await db.commit()

      await ctx.send(
          f"Time is up! Chain ended at {turn_count} words.\n"
          f"🏆 **{last_player.mention}** was the last carrier standing and wins **`+15 Silver`**!"
      )
    else:
      await ctx.send("Time is up! Nobody joined the word chain.")


@bot.command()
async def are(ctx):
  await ctx.send("you" 
                 "are you"
                 "coming to the tree")

@bot.command()
async def fry(ctx):
  await ctx.send("CAW cAw *sizzle*")

@bot.command()
async def awake(ctx):
  await ctx.send(f"{bot.user} has awaken")

@bot.command()
async def roast(ctx, user_id: int):
  """Usage: pigeon roast <UserID>"""
  custom_roasts = {
      1571708315954581594: (
          f""
      ),
      1389704407876374645: "Nice try.",
  }
  general_roasts = ["You are a loser", "Pack it up"]

  try:
    target_user = await bot.fetch_user(user_id)
    if user_id in custom_roasts:
      chosen_roast = custom_roasts[user_id]
    else:
      chosen_roast = random.choice(general_roasts)

    await ctx.send(f"**{target_user.name}**, {chosen_roast}")
  except Exception as e:
    await ctx.send(f"Something went wrong: {e}")


@bot.command()
async def dm(ctx, user_id: int, *, message: str):
  """Usage: pigeon dm <UserID> Hello!"""
  try:
    user = await bot.fetch_user(user_id)
    await user.send(
        f"**Carrier Pigeon message from {ctx.author.name}:** {message}"
    )
    await ctx.send(
        f"✅ Successfully dispatched a carrier pigeon to **{user.name}**!"
    )
  except discord.Forbidden:
    await ctx.send(
        f"Could not DM user `{user_id}`. They have DMs closed or blocked the"
        " bot."
    )
  except Exception as e:
    await ctx.send(f"Could not find a user with ID `{user_id}`: {e}")


#restricted commands
@bot.command()
@is_surya()
async def market_event(ctx, event_type: str):
  """Usage: pigeon market_event boom OR pigeon market_event crash"""
  event_type = event_type.lower()

  if event_type not in ["boom", "crash"]:
    await ctx.send("Invalid event! Use `pigeon market_event boom` or `pigeon market_event crash`.")
    return

  async with aiosqlite.connect(DB_NAME) as db:
    async with db.execute("SELECT ticker, price FROM stocks") as cursor:
      stocks = await cursor.fetchall()

    for ticker, current_price in stocks:
      if event_type == "boom":
        # increase prices by +50% to +100%
        multiplier = random.uniform(1.50, 2.00)
      else:
        # crash prices by -40% to -70%
        multiplier = random.uniform(0.30, 0.60)

      new_price = max(1, round(current_price * multiplier))

      await db.execute(
          """
              UPDATE stocks 
              SET previous_price = ?, price = ? 
              WHERE ticker = ?
          """,
          (current_price, new_price, ticker),
      )
    await db.commit()

  if event_type == "boom":
    embed = discord.Embed(
        title="🚀 BREAKING NEWS: MARKET BOOM!",
        description="A massive tailwind just hit the Pigeon Stock Exchange! All stock prices have skyrocketed!",
        color=discord.Color.green(),
    )
  else:
    embed = discord.Embed(
        title="📉 BREAKING NEWS: MARKET CRASH!",
        description="A sudden flock panic just hit the Pigeon Stock Exchange! Stock prices have plummeted!",
        color=discord.Color.red(),
    )

  embed.set_footer(text="Type `pigeon market` to view updated share prices!")
  await ctx.send(embed=embed)

@bot.command()
@is_surya()
async def reset_daily(ctx):
  """Usage: pigeon reset_daily"""
  daily.reset_cooldown(ctx)
  await ctx.send(
      "🔄 You can run `pigeon daily` again right now."
  )

@bot.command()
@is_surya()
async def reset_hello(ctx):
  """Usage: pigeon reset_hello"""
  user_id = str(ctx.author.id)

  async with aiosqlite.connect(DB_NAME) as db:
    await db.execute("DELETE FROM greeted_users WHERE user_id = ?", (user_id,))
    await db.commit()

  await ctx.send(
      "🔄 Next time you type `pigeon hello`, you will"
      " see the first-time welcome and directory again."
  )


@bot.command()
@is_surya()
async def debug_commands(ctx):
  """Lists all commands currently registered in the bot's memory."""
  command_names = [c.name for c in bot.commands]
  await ctx.send(f"Currently loaded commands: `{', '.join(command_names)}`")


# all error handler
@bot.event
async def on_command_error(ctx, error):
  if isinstance(error, commands.CommandNotFound):
    return
  elif isinstance(error, commands.CheckFailure):
    await ctx.send(
        "🔒 **Access Denied!** Only the bot creator can run this command."
    )
  elif isinstance(error, commands.MissingRequiredArgument):
    await ctx.send(
        "❌ **Missing argument!** You left out a required piece for this"
        " command. Type `pigeon directory` for correct usage."
    )
  elif isinstance(error, commands.BadArgument):
    await ctx.send(
        "❌ **Invalid input!** Make sure you are using numbers for IDs or"
        " amounts."
    )
  else:
    await ctx.send(f"❌ An unexpected error occurred: `{error}`")
    raise error


bot.run(TOKEN)
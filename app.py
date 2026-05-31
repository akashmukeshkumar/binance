from flask import Flask, render_template, request, jsonify
import requests
import pandas as pd
import threading
import time

app = Flask(__name__)

# ==========================================
# 🚨 TELEGRAM DATA UPDATED 🚨
TELEGRAM_BOT_TOKEN = "8868478851:AAGJEAoaRHhIquz5Y5xDEkEQHfnDyXW27dM" 
TELEGRAM_CHAT_ID = "8674901074" 
# ==========================================

tracked_coins = {}
all_live_prices = {}

def send_telegram_message(message):
    """Telegram par message bhejne ka function"""
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
        payload = {"chat_id": TELEGRAM_CHAT_ID, "text": message, "parse_mode": "HTML"}
        requests.post(url, json=payload)
    except Exception as e:
        print("Telegram Alert Failed:", e)

def fetch_historical_high_low(symbol, days):
    try:
        url = f"https://api.binance.com/api/v3/klines?symbol={symbol}&interval=1d&limit={days}"
        response = requests.get(url).json()
        df = pd.DataFrame(response, columns=['time', 'open', 'high', 'low', 'close', 'volume', 'close_time', 'qav', 'num_trades', 'taker_base_vol', 'taker_quote_vol', 'ignore'])
        return df['high'].astype(float).max(), df['low'].astype(float).min()
    except Exception:
        return 0, 0

def background_scanner():
    print("🚀 Background Scanner with Telegram Bot Started...")
    
    # Jab engine start ho toh Telegram par test message bhej de
    send_telegram_message("✅ <b>Crypto Scanner Engine is Online!</b>\n24/7 Monitoring Started.")

    for symbol in tracked_coins:
        high, low = fetch_historical_high_low(symbol, tracked_coins[symbol]['days'])
        tracked_coins[symbol]['high'] = high
        tracked_coins[symbol]['low'] = low

    last_refresh_time = time.time()

    while True:
        try:
            current_time = time.time()
            if current_time - last_refresh_time > 43200: # 12 hours refresh
                for symbol in tracked_coins:
                    high, low = fetch_historical_high_low(symbol, tracked_coins[symbol]['days'])
                    tracked_coins[symbol]['high'] = high
                    tracked_coins[symbol]['low'] = low
                last_refresh_time = current_time

            # Get Live Prices
            live_prices = requests.get("https://api.binance.com/api/v3/ticker/price").json()
            global all_live_prices
            all_live_prices = {item['symbol']: float(item['price']) for item in live_prices}

            # Alert Logic
            for symbol, config in tracked_coins.items():
                current_price = all_live_prices.get(symbol, 0)
                
                # HIGH ALERT
                if current_price >= config['high'] and config['high'] > 0:
                    msg = f"🚀 <b>[HIGH ALERT]</b>\n\n<b>{symbol}</b> crossed <b>{config['days']} Days High!</b>\n💰 Current Price: <b>${current_price}</b>"
                    print(msg)
                    send_telegram_message(msg)
                    # Spam rokne ke liye limit ko thora oopar set kar diya
                    tracked_coins[symbol]['high'] = current_price * 1.01 

                # DIP ALERT
                elif current_price <= config['low'] and config['low'] > 0:
                    msg = f"🩸 <b>[DIP ALERT]</b>\n\n<b>{symbol}</b> dropped to <b>{config['days']} Days Low!</b>\n💰 Current Price: <b>${current_price}</b>"
                    print(msg)
                    send_telegram_message(msg)
                    # Spam rokne ke liye limit ko thora neeche set kar diya
                    tracked_coins[symbol]['low'] = current_price * 0.99 

                # TARGET HIT ALERT
                elif config['target'] > 0 and abs(current_price - config['target']) / config['target'] < 0.001:
                    msg = f"🎯 <b>[TARGET HIT]</b>\n\n<b>{symbol}</b> reached your manual target!\n💰 Price: <b>${current_price}</b>"
                    print(msg)
                    send_telegram_message(msg)
                    # Alert ke baad target ko zero kar do taake baar baar message na aaye
                    tracked_coins[symbol]['target'] = 0 

        except Exception as e:
            pass
        
        time.sleep(2) # 2 seconds scan loop

thread = threading.Thread(target=background_scanner, daemon=True)
thread.start()

@app.route('/')
def home():
    return render_template('index.html')

@app.route('/api/data')
def get_data():
    response_data = {}
    for symbol, price in all_live_prices.items():
        config = tracked_coins.get(symbol)
        if config:
            response_data[symbol] = {"current": price, "tracked": True, **config}
        else:
            response_data[symbol] = {"current": price, "tracked": False}
    return jsonify(response_data)

@app.route('/api/update', methods=['POST'])
def update_coin():
    data = request.json
    symbol = data.get('symbol').upper()
    days = int(data.get('days', 30))
    target = float(data.get('target', 0))

    high, low = fetch_historical_high_low(symbol, days)
    tracked_coins[symbol] = {"days": days, "target": target, "high": high, "low": low}
    
    # Telegram Confirmation
    send_telegram_message(f"⚙️ <b>Settings Updated:</b>\nPair: {symbol}\nDays: {days}\nTarget: ${target if target > 0 else 'None'}")
    
    return jsonify({"status": "Success"})

if __name__ == '__main__':
    app.run(debug=True, use_reloader=False)
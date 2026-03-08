import discord
from discord import app_commands
import hmac, hashlib, base64, struct, io, json, aiohttp
from PIL import Image
import asyncio
from flask import Flask, render_template_string, request
import threading
import os

# ======================================================
# CREDENTIALS
# ======================================================
RR_BEARER_TOKEN = "eyJhbGciOiJSUzI1NiIsImtpZCI6Ill3ckZ1MFFYTmp5SWhxZXBIN0dlamZwOE9nTSIsInR5cCI6ImF0K2p3dCIsIng1dCI6Ill3ckZ1MFFYTmp5SWhxZXBIN0dlamZwOE9nTSJ9.eyJuYmYiOjE3NzI5MjU3ODMsImV4cCI6MTc3Mjk2ODk4MywiaXNzIjoiaHR0cHM6Ly9hdXRoLnJlYy5uZXQiLCJjbGllbnRfaWQiOiJyZWNyb29tIiwicm9sZSI6ImdhbWVDbGllbnQiLCJjaWQiOiIxMzczNSIsInJuLnBsYXQiOiIwIiwicm4ucGxhdGlkIjoiNzY1NjExOTg3MzM5ODgxMTkiLCJybi5kZXZpY2VjbGFzcyI6IjIiLCJybi52ZXIiOiIyMDI2MDIwNS4wMSIsInJuLmFzaWQiOiIxNzcyOTI1NjQ0MDE0Iiwicm4uZHVpZCI6InZFTzllOUJLIiwicm4ubG9jYWxlIjoiZW4iLCJybi5zayI6IjIzODE3MDcyNSIsInN1YiI6IjY1MDgzNDk4OSIsImF1dGhfdGltZSI6MTc3MjkyNTc4MiwiaWRwIjoibG9jYWwiLCJqdGkiOiIxQkE1RkY0MTI0MEZDNDUwQ0YzNzA3RDI0NEJGRTU1NSIsImlhdCI6MTc3MjkyNTc4Mywic2NvcGUiOlsicm4iLCJvZmZsaW5lX2FjY2VzcyJdLCJhbXIiOlsiY2FjaGVkX2xvZ2luIl19.S3gOnx1QM8c2ljpGo4Fc5l-AKyFsFbfj_voMttc0CokzMCIn5lVUYwEchXczrunLBmN545oPMbIOYMtfFnFFCKdfxWO2OtXNPvAK6U6VOSZZtJBQofgrqGcSSVMn3qRrODu6l7UNw3VmA5HRp12FRFlOU9TOY0Okbg9qoYVb5emoEmaniNT6bYquXF2gtp4c-DsLU1dBPP8RxN15MGPcbiIt6C3WTQ5tbbMi-RNyaY19ViqtlJNtT7Lr-S3zFPxqRwf7QE0uYZe-2R4EP-xNdGLgUQN7wiaJWYyCfZ7qliBqLXs3gvZY5RZl0LsttLRbYMjxS-A9EcS3RTCIfa43GQ"
RR_SECRET_KEY = "G0SCt0ZH6Ez17m+mTiIcertwEiIsPhfPgBh9e8uiJG4="
DISCORD_BOT_TOKEN = "MTQ3OTk2Njk2NTIxOTk4NzQ4Ng.G0qEk-.wNLTmsu4dlKYyAcxSV27rBAHIvkA5xtry0vF6A"

# ======================================================
# WEB SERVER (SNEAKYHUB STYLE)
# ======================================================
app = Flask(__name__)

HTML_TEMPLATE = '''
<!DOCTYPE html>
<html>
<head>
    <title>RecNet Hub</title>
    <style>
        body { background-color: #1a1b1e; color: #e0e0e0; font-family: sans-serif; display: flex; flex-direction: column; align-items: center; justify-content: center; height: 100vh; margin: 0; }
        .container { background: #0d0d0d; padding: 30px; border-radius: 8px; border: 1px solid #282a2e; width: 380px; text-align: center; }
        h2 { font-size: 16px; margin-bottom: 20px; text-transform: uppercase; letter-spacing: 1px; }
        input[type="file"] { margin: 20px 0; color: #888; }
        button { background: #5865F2; color: white; border: none; padding: 12px; width: 100%; border-radius: 4px; font-weight: bold; cursor: pointer; }
        button:hover { background: #4752c4; }
    </style>
</head>
<body>
    <div class="container">
        <h2>Stored Filename</h2>
        <form action="/" method="post" enctype="multipart/form-data">
            <input type="file" name="file" accept="image/*" required>
            <button type="submit">UPLOAD TO RECNET</button>
        </form>
    </div>
</body>
</html>
'''

@app.route('/', methods=['GET', 'POST'])
def home():
    if request.method == 'POST':
        return "Upload feature active via Discord! Web processing coming soon."
    return render_template_string(HTML_TEMPLATE)

# ======================================================
# BOT LOGIC
# ======================================================
def get_sig(key_b64, uri, body):
    try:
        key = base64.b64decode(key_b64)
        h = hmac.new(key, digestmod=hashlib.sha256)
        h.update(uri.encode('ascii'))
        if body:
            h.update(struct.pack('<I', len(body)))
            if len(body) > 2048:
                step = len(body) // 16
                for i in range(16): h.update(body[i * step : i * step + 128])
            else: h.update(body)
        return base64.b64encode(h.digest()).decode()
    except Exception: return None

class BotClient(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.tree.sync()

client = BotClient()

@client.tree.command(name="upload", description="Quickly upload an image to RecRoom")
async def upload(interaction: discord.Interaction, image: discord.Attachment):
    await interaction.response.defer(ephemeral=False) # Public response
    
    try:
        image_bytes = await image.read()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        img_data = buf.getvalue()

        uri = "/api/images/v4/uploadsaved"
        bd = "BestHTTP_HTTPMultiPartForm_8249FBB0"
        meta = json.dumps({"playerIds": None, "savedImageType": 1, "roomId": 1, "playerEventId": 0, "accessibility": 0, "description": "Quick Upload"}, separators=(',', ':'))
        
        body = (f"--{bd}\r\nContent-Disposition: form-data; name=\"imgMeta\"\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {len(meta)}\r\n\r\n{meta}\r\n"
                f"--{bd}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"file.png\"\r\nContent-Type: image/png\r\nContent-Length: {len(img_data)}\r\n\r\n").encode() + img_data + f"\r\n--{bd}--\r\n".encode()

        sig = get_sig(RR_SECRET_KEY.strip(), uri, body)
        headers = {"Authorization": f"Bearer {RR_BEARER_TOKEN.strip()}", "X-RNSIG": sig, "Content-Type": f"multipart/form-data; boundary={bd}", "User-Agent": "BestHTTP"}

        connector = aiohttp.TCPConnector(ssl=False)
        async with aiohttp.ClientSession(connector=connector) as session:
            async with session.post("https://api.rec.net/api/images/v4/uploadsaved", data=body, headers=headers) as resp:
                if resp.status == 200:
                    res_data = await resp.json()
                    fname = res_data.get('ImageName')
                    embed = discord.Embed(title="✅ Success!", color=0x2ecc71)
                    embed.add_field(name="Stored Filename", value=f"`{fname}`", inline=False)
                    embed.set_image(url=f"https://img.rec.net/{fname}")
                    await interaction.followup.send(embed=embed)
                else:
                    await interaction.followup.send(f"❌ API Error {resp.status}")

    except Exception as e:
        await interaction.followup.send(f"⚠️ Error: {str(e)}")

# ======================================================
# RUNNER
# ======================================================
def run_web():
    # Railway provides a PORT environment variable
    port = int(os.environ.get("PORT", 8080))
    app.run(host='0.0.0.0', port=port)

async def main():
    # Start Web Dashboard thread
    threading.Thread(target=run_web, daemon=True).start()
    async with client:
        await client.start(DISCORD_BOT_TOKEN)

if __name__ == "__main__":
    asyncio.run(main())

import discord
from discord import app_commands
import hmac, hashlib, base64, struct, io, json, cloudscraper, ssl, aiohttp
from PIL import Image

# ======================================================
# STEP 1: FILL IN YOUR PRIVATE CREDENTIALS
# ======================================================
RR_BEARER_TOKEN = "eyJhbGciOiJSUzI1NiIsImtpZCI6Ill3ckZ1MFFYTmp5SWhxZXBIN0dlamZwOE9nTSIsInR5cCI6ImF0K2p3dCIsIng1dCI6Ill3ckZ1MFFYTmp5SWhxZXBIN0dlamZwOE9nTSJ9.eyJuYmYiOjE3NzI5MjU3ODMsImV4cCI6MTc3Mjk2ODk4MywiaXNzIjoiaHR0cHM6Ly9hdXRoLnJlYy5uZXQiLCJjbGllbnRfaWQiOiJyZWNyb29tIiwicm9sZSI6ImdhbWVDbGllbnQiLCJjaWQiOiIxMzczNSIsInJuLnBsYXQiOiIwIiwicm4ucGxhdGlkIjoiNzY1NjExOTg3MzM5ODgxMTkiLCJybi5kZXZpY2VjbGFzcyI6IjIiLCJybi52ZXIiOiIyMDI2MDIwNS4wMSIsInJuLmFzaWQiOiIxNzcyOTI1NjQ0MDE0Iiwicm4uZHVpZCI6InZFTzllOUJLIiwicm4ubG9jYWxlIjoiZW4iLCJybi5zayI6IjIzODE3MDcyNSIsInN1YiI6IjY1MDgzNDk4OSIsImF1dGhfdGltZSI6MTc3MjkyNTc4MiwiaWRwIjoibG9jYWwiLCJqdGkiOiIxQkE1RkY0MTI0MEZDNDUwQ0YzNzA3RDI0NEJGRTU1NSIsImlhdCI6MTc3MjkyNTc4Mywic2NvcGUiOlsicm4iLCJvZmZsaW5lX2FjY2VzcyJdLCJhbXIiOlsiY2FjaGVkX2xvZ2luIl19.S3gOnx1QM8c2ljpGo4Fc5l-AKyFsFbfj_voMttc0CokzMCIn5lVUYwEchXczrunLBmN545oPMbIOYMtfFnFFCKdfxWO2OtXNPvAK6U6VOSZZtJBQofgrqGcSSVMn3qRrODu6l7UNw3VmA5HRp12FRFlOU9TOY0Okbg9qoYVb5emoEmaniNT6bYquXF2gtp4c-DsLU1dBPP8RxN15MGPcbiIt6C3WTQ5tbbMi-RNyaY19ViqtlJNtT7Lr-S3zFPxqRwf7QE0uYZe-2R4EP-xNdGLgUQN7wiaJWYyCfZ7qliBqLXs3gvZY5RZl0LsttLRbYMjxS-A9EcS3RTCIfa43GQ"
RR_SECRET_KEY = "G0SCt0ZH6Ez17m+mTiIcertwEiIsPhfPgBh9e8uiJG4="
DISCORD_BOT_TOKEN = "MTQ3OTk2Njk2NTIxOTk4NzQ4Ng.G4Q6jw.ZCsHz1U2t19xiEQL3-Y-Lnn97Fk169kbGIkzIg"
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
                for i in range(16): 
                    h.update(body[i * step : i * step + 128])
        else: 
            h.update(body)
        return base64.b64encode(h.digest()).decode()
    except Exception:
        return None

class BotClient(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        print("Syncing commands...")
        await self.tree.sync()

    async def on_ready(self):
        print("----------------------------------------")
        print(f'✅ Bot is ONLINE as: {self.user}')
        print("----------------------------------------")

client = BotClient()

@client.tree.command(name="upload", description="Quickly upload an image to RecRoom")
async def upload(interaction: discord.Interaction, image: discord.Attachment):
    await interaction.response.defer(ephemeral=True)
    
    if not image.content_type or "image" not in image.content_type:
        return await interaction.followup.send("❌ Error: File must be an image.")

    try:
        image_bytes = await image.read()
        img = Image.open(io.BytesIO(image_bytes)).convert("RGBA")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        img_data = buf.getvalue()

        scraper = cloudscraper.create_scraper()
        uri = "/api/images/v4/uploadsaved"
        bd = "BestHTTP_HTTPMultiPartForm_8249FBB0"
        meta = json.dumps({"playerIds": None, "savedImageType": 1, "roomId": 1, "playerEventId": 0, "accessibility": 0, "description": "Quick Upload"}, separators=(',', ':'))
        body = (f"--{bd}\r\nContent-Disposition: form-data; name=\"imgMeta\"\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Length: {len(meta)}\r\n\r\n{meta}\r\n"
                f"--{bd}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"file.png\"\r\nContent-Type: image/png\r\nContent-Length: {len(img_data)}\r\n\r\n").encode() + img_data + f"\r\n--{bd}--\r\n".encode()

        sig = get_sig(RR_SECRET_KEY.strip(), uri, body)
        headers = {"Authorization": f"Bearer {RR_BEARER_TOKEN.strip()}", "X-RNSIG": sig, "Content-Type": f"multipart/form-data; boundary={bd}", "User-Agent": "BestHTTP"}

        response = scraper.post("https://api.rec.net/api/images/v4/uploadsaved", data=body, headers=headers)
        if response.status_code == 200:
            res_data = response.json()
            await interaction.followup.send(f"✅ **Success!** https://img.rec.net/{res_data.get('ImageName')}")
        else:
            await interaction.followup.send(f"❌ **API Error {response.status_code}**")
    except Exception as e:
        await interaction.followup.send(f"⚠️ **Error:** {str(e)}")

# --- FORCED SSL BYPASS FOR WINDOWS ---
async def main():
    # This bypasses the "Key too weak" error by creating a custom SSL context
    ssl_context = ssl.create_default_context()
    ssl_context.check_hostname = False
    ssl_context.verify_mode = ssl.CERT_NONE
    
    connector = aiohttp.TCPConnector(ssl=ssl_context)
    
    async with client:
        # We manually override the connector to fix your specific error
        client.http.connector = connector 
        await client.start(DISCORD_BOT_TOKEN)

if __name__ == "__main__":
    import asyncio
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass

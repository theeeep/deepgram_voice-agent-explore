import asyncio
import json
import os

import websockets
from dotenv import load_dotenv

load_dotenv()


def sts_connect():
    api_key = os.getenv("DEEPGRAM_API_KEY")
    if not api_key:
        raise Exception("DEEPGRAM_API_KEY not found!")

    sts_ws = websockets.connect("wss://agent.deepgram.com/v1/agent/converse", subprotocols=["token", api_key])
    return sts_ws


def load_config():
    with open("config.json", "r") as f:
        return json.load(f)


async def handle_barge_in(decoded, twilio_ws, streamsid):
    pass


async def handle_text_message(decoded, sts_ws, streamsid):
    pass


async def sts_sender(sts_ws, audio_queue):
    pass


# Voice Agent
async def sts_receiver(sts_ws, twilio_ws, streamsid_queue):
    pass


# Twilio
async def twilio_receiver(twilio_ws, audio_queue, streamsid_queue):
    pass


async def twilio_handler(twilio_ws):
    """
    Handles the Twilio WebSocket connection.

    This function manages the lifecycle of a call, including:
    1. Setting up queues for audio data and stream identifiers.
    2. Connecting to the Deepgram Agent.
    3. Sending the initial agent configuration.
    4. Running concurrent tasks for sending and receiving data between Twilio and Deepgram.
    5. Closing the connection when the call ends.
    """
    # Queue to hold incoming audio data from Twilio
    audio_queue = asyncio.Queue()
    # Queue to hold the stream SID from Twilio, identifying the active media stream.
    streamsid_queue = asyncio.Queue()

    # Establish a connection to the Deepgram Agent WebSocket.
    async with sts_connect() as sts_ws:
        # Load the agent configuration from the JSON file.
        config_message = load_config()
        # Send the configuration to Deepgram to initialize the agent.
        await sts_ws.send(json.dumps(config_message))

        # Run three concurrent tasks:
        # 1. sts_sender: Sends audio from our audio_queue to Deepgram.
        # 2. sts_receiver: Receives responses from Deepgram and sends them to Twilio.
        # 3. twilio_receiver: Receives audio from Twilio and puts it in our audio_queue.
        await asyncio.wait(
            [
                asyncio.ensure_future(sts_sender(sts_ws, audio_queue)),
                asyncio.ensure_future(sts_receiver(sts_ws, twilio_ws, streamsid_queue)),
                asyncio.ensure_future(twilio_receiver(twilio_ws, audio_queue, streamsid_queue)),
            ]
        )

        # Once the tasks are complete (e.g., call ends), close the Twilio WebSocket.
        await twilio_ws.close()


async def main():
    await websockets.serve(twilio_handler, "localhost", 5000)
    print("Started Server...")
    await asyncio.Future()


if __name__ == "__main__":
    asyncio.run(main())

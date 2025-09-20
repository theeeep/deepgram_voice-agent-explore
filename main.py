import asyncio
import base64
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
    if decoded["type"] == "UserStartedSpeaking":
        clear_message = {
            "event": "clear",
            "streamSid": streamsid,
        }
        await twilio_ws.send(json.dumps(clear_message))


async def handle_text_message(decoded, sts_ws, streamsid, twilio_ws):
    await handle_barge_in(decoded, twilio_ws, streamsid)

    # TODO: handle function calling


# will take the audio chunks from the `audio_queue` and send them to the Deepgram Agent (`sts_ws`)
async def sts_sender(sts_ws, audio_queue):
    print("sts_sender started")
    while True:
        chunk = await audio_queue.get()
        await sts_ws.send(chunk)


# The "mouth" that listens to the Deepgram Agent and sends audio to Twilio
async def sts_receiver(sts_ws, twilio_ws, streamsid_queue):
    """
    Receives messages from the Deepgram Agent and forwards them to Twilio.

    This function acts as the "mouth" of the agent, handling two types of
    messages from Deepgram:
    1. Text messages (JSON): These are control messages or transcripts which are
       passed to `handle_text_message`.
    2. Audio messages (bytes): This is the synthesized voice from the agent.
       This function encodes it and sends it to Twilio to be played on the call.
    """
    print("sts_receiver started")
    # Wait for the stream SID to be available, ensuring we know which call
    # to send audio back to.
    streamsid = await streamsid_queue.get()

    # Asynchronously iterate through messages from the Deepgram websocket.
    async for message in sts_ws:
        # Check if the message is a string (JSON).
        if type(message) is str:
            print(message)
            # Decode the JSON string into a Python dictionary.
            decoded = json.loads(message)
            # Pass the decoded message to a handler for further processing.
            # This is where you'd handle agent intents, barge-in, etc.
            await handle_text_message(decoded, sts_ws, streamsid, twilio_ws)
            # Continue to the next message.
            continue

        # If the message is not a string, it's raw audio data (bytes).
        # This is the agent's voice, encoded in µ-law format.
        raw_mulaw = message

        # Prepare a Twilio 'media' message. This is the required format
        # for sending audio to be played on the call.
        media_message = {
            "event": "media",
            "streamSid": streamsid,
            "media": {
                # The audio payload must be base64 encoded and sent as a string.
                "payload": base64.b64encode(raw_mulaw).decode("ascii")
            },
        }

        # Send the JSON-formatted media message to the Twilio websocket.
        # Twilio will then play this audio back to the user.
        await twilio_ws.send(json.dumps(media_message))


# The "ear" that listens to Twilio, processes the incoming audio, and puts it into the `audio_queue`.
async def twilio_receiver(twilio_ws, audio_queue, streamsid_queue):
    """
    Receives and processes audio data from the Twilio WebSocket.

    This function listens for messages from Twilio, specifically handling 'start',
    'media', and 'stop' events. It decodes the base64-encoded audio from 'media'
    events, buffers it, and then chunks it into a consistent size before
    placing it into the audio_queue for the sts_sender to process.
    """
    # Create a buffer to accumulate incoming audio data.
    inbuffer = bytearray(b"")
    # Define the desired chunk size in bytes. This corresponds to 200ms of audio
    # at an 8000Hz sample rate, which is a common size for streaming ASR.
    BUFFER_SIZE = 20 * 160

    # Asynchronously iterate through messages from the Twilio WebSocket.
    async for message in twilio_ws:
        try:
            # Parse the incoming JSON message.
            data = json.loads(message)
            event = data["event"]

            # Handle the 'start' event to get the stream SID.
            if event == "start":
                print("get our streamsid")
                start = data["start"]
                streamsid = start["streamSid"]
                # Place the stream SID in the queue for other tasks to use.
                streamsid_queue.put_nowait(streamsid)
            # The 'connected' event is a confirmation and can be ignored.
            elif event == "connected":
                continue
            # Handle the 'media' event, which contains the audio data.
            elif event == "media":
                media = data["media"]
                # Decode the base64-encoded audio payload.
                chunk = base64.b64decode(media["payload"])
                # Process only the 'inbound' track (audio from the user).
                if media["track"] == "inbound":
                    inbuffer.extend(chunk)
            # Handle the 'stop' event to end the session.
            elif event == "stop":
                break

            # Process the buffer and create audio chunks.
            while len(inbuffer) >= BUFFER_SIZE:
                # Extract a chunk of the defined size.
                chunk = inbuffer[:BUFFER_SIZE]
                # Put the audio chunk into the queue for the sender.
                audio_queue.put_nowait(chunk)
                # Remove the processed chunk from the buffer.
                inbuffer = inbuffer[BUFFER_SIZE:]
        except Exception as e:
            # If any error occurs, print it and break the loop to terminate.
            print(f"Error in twilio_receiver: {e}")
            break


# The main entry point for a call, which orchestrates the other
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

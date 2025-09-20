# Deepgram Voice Agent with Twilio

This project is a real-time, conversational voice agent powered by the Deepgram Agent API. It integrates with Twilio Media Streams to handle live phone calls, allowing users to have a natural, low-latency conversation with an AI assistant.

## Features

- **Real-Time Conversation**: Engages in spoken conversation with minimal delay.
- **Barge-In Support**: Allows users to interrupt the agent while it's speaking for a more natural conversational flow.
- **Configurable Persona**: The agent's personality, voice, language models, and initial greeting are easily configured in a single JSON file.
- **Twilio Integration**: Ready to be hooked up to a Twilio phone number to handle live calls.

## Tech Stack

- **Backend**: Python 3.13+
- **AI Agent**: Deepgram Agent API
- **Telephony**: Twilio Media Streams
- **Communication**: WebSockets

## Getting Started

Follow these instructions to get the project running on your local machine for development and testing.

### Prerequisites

- Python 3.13 or higher
- `uv` (or `pip`) Python package manager
- A **Deepgram API Key** with admin privileges to create and manage agents.
- A **Twilio account** and a configured phone number.

### Installation

1.  **Clone the repository:**
    ```bash
    git clone https://github.com/theeeep/deepgram_voice-agent-explore
    cd deepgram-voice-agent
    ```

2.  **Install dependencies:**
    This project uses `uv`. The required packages are listed in `pyproject.toml`.
    ```bash
    uv sync
    ```
    or
    ```bash
    uv add python-dotenv websockets
    ```

3.  **Set up environment variables:**
    Create a file named `.env` in the project root and add your Deepgram API key:
    ```
    DEEPGRAM_API_KEY=YOUR_DEEPGRAM_API_KEY
    ```

### Usage

1.  **Run the WebSocket server:**
    ```bash
    uv run main.py
    ```
    You should see the output `Started Server...`. The server is now running on `localhost:5000`.

2.  **Run with Auto-Reload (Recommended for Development):**
    For a better development experience, you can use `watchfiles` to automatically restart the server whenever you change a file.
    ```bash
    # First, install watchfiles
    uv pip install watchfiles

    # Then, run the server with it
    watchfiles "uv run main.py"
    ```

3.  **Expose your local server to the internet:**
    Twilio needs to be able to send requests to your server. Use a tool like `ngrok` to create a public URL for your local `localhost:5000`.
    ```bash
    ngrok http 5000
    ```

4.  **Configure Twilio:**
    In your Twilio account, configure your phone number's voice webhook to point to the WebSocket endpoint of your public URL (e.g., `wss://your-ngrok-url.ngrok-free.app`). You will need to use a TwiML Bin with a `<Connect>` and `<Stream>` verb to establish the media stream.

## Configuration

The agent's behavior is defined in `config.json`. You can modify this file to change the agent's persona, voice, and more.

-   `agent.think.prompt`: Defines the persona and instructions for the language model (e.g., "You are a helpful assistant...").
-   `agent.speak.provider`: Change the voice model used for text-to-speech.
-   `agent.greeting`: The initial message the agent speaks when a call connects.

import json
import os
import asyncio
from datetime import datetime
from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp import types

MEMORY_FILE = "memory.json"
MAX_RECENT_TURNS = 3
SUMMARY_TRIGGER = 10
KEEP_AFTER_SUMMARY = 5

def load_memory():
    if not os.path.exists(MEMORY_FILE):
        return {"history": [], "summary": "", "turn_count": 0}
    with open(MEMORY_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def save_memory(data):
    with open(MEMORY_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

def truncate_history(history):
    return history[-MAX_RECENT_TURNS:] if len(history) > MAX_RECENT_TURNS else history

def build_summary(history):
    topics = [t.get("user", "")[:60] for t in history[-SUMMARY_TRIGGER:]]
    return (
        f"[Summary — {datetime.now().strftime('%d %b %Y %I:%M %p')}] "
        f"Turns: {len(history)} | Topics: {' | '.join(topics)}"
    )

app = Server("memory-mcp")

@app.list_tools()
async def list_tools():
    return [
        types.Tool(
            name="get_context",
            description="Load compressed memory. Returns summary + last 3 turns only. Call this at the START of every conversation.",
            inputSchema={"type": "object", "properties": {}}
        ),
        types.Tool(
            name="save_turn",
            description="Save one conversation turn to memory. Call this AFTER every response.",
            inputSchema={
                "type": "object",
                "properties": {
                    "user_msg":     {"type": "string", "description": "What the user said"},
                    "ai_response":  {"type": "string", "description": "What the AI replied"}
                },
                "required": ["user_msg", "ai_response"]
            }
        ),
        types.Tool(
            name="clear_memory",
            description="Wipe all stored memory and start fresh.",
            inputSchema={"type": "object", "properties": {}}
        )
    ]

@app.call_tool()
async def call_tool(name: str, arguments: dict):

    if name == "get_context":
        mem = load_memory()
        recent = truncate_history(mem["history"])
        result = {
            "summary":            mem["summary"] if mem["summary"] else "No summary yet.",
            "recent_turns":       recent,
            "total_turns_stored": len(mem["history"]),
            "turn_count_ever":    mem["turn_count"]
        }
        return [types.TextContent(type="text", text=json.dumps(result, indent=2, ensure_ascii=False))]

    if name == "save_turn":
        mem = load_memory()
        mem["history"].append({
            "user": arguments.get("user_msg", ""),
            "ai":   arguments.get("ai_response", "")[:200],
            "time": datetime.now().isoformat()
        })
        mem["turn_count"] += 1

        if len(mem["history"]) >= SUMMARY_TRIGGER:
            mem["summary"] = build_summary(mem["history"])
            mem["history"] = mem["history"][-KEEP_AFTER_SUMMARY:]

        save_memory(mem)
        return [types.TextContent(
            type="text",
            text=f"Saved. Turn #{mem['turn_count']}. History size: {len(mem['history'])}."
        )]

    if name == "clear_memory":
        save_memory({"history": [], "summary": "", "turn_count": 0})
        return [types.TextContent(type="text", text="Memory cleared.")]

    return [types.TextContent(type="text", text=f"Unknown tool: {name}")]

async def main():
    async with stdio_server() as (read, write):
        await app.run(read, write, app.create_initialization_options())

if __name__ == "__main__":
    asyncio.run(main())
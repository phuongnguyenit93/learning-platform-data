# JSON-RPC Messages: Request, Response, Notification, and Request ID

> **Chapter:** Protocol Contract and Version Compatibility  
> **Scope:** Spring AI MCP — understanding the message exchange contract between MCP Client and MCP Server before implementing tools in an AI application.

## Learning Objectives

After this lesson, you will be able to:

1. Read an MCP message and distinguish between a **request**, **response**, and **notification** based on JSON-RPC fields.
2. Match a request with its response using `id`, even when multiple commands execute concurrently or return results out of send order.
3. Distinguish between **JSON-RPC protocol errors** and **MCP tool execution errors**.
4. Explain how the sequence `initialize` → `notifications/initialized` → `tools/list` → `tools/call` appears when Spring AI connects to MCP.
5. Identify common pitfalls when changing protocol versions, choosing a transport, or building a tool-call tracking mechanism.

## 1. Where Does JSON-RPC Sit in MCP?

The **Model Context Protocol (MCP)** specifies how an AI application communicates with systems that provide **tools**, **resources**, and **prompts**. **JSON-RPC 2.0** is the message envelope layer: it describes which side is requesting an operation, which side is replying, which messages are purely informational, and how to correlate both ends of the exchange.

In a Spring AI application, `ChatClient` can use tools exposed by an MCP Server via an MCP Client. Beneath the Java integration layer are JSON-RPC messages with a uniform structure. Understanding this structure helps you analyze logs, verify compatibility, and pinpoint errors before diving into application source code.

JSON-RPC answers the question **“how are requests sent and results received?”**. MCP adds semantics for methods such as `initialize`, `tools/list`, `tools/call`, and capabilities that must be negotiated. Not every arbitrary JSON-RPC method can be treated as a valid MCP operation.

### Three Message Types

| Type | Identifying Fields | Requires Reply? | MCP Example |
| --- | --- | --- | --- |
| **Request** | Has `jsonrpc`, `method`, and `id` | Yes: a response with the same `id` | `tools/list`, `tools/call` |
| **Response** | Has `jsonrpc`, `id`, and **either** `result` or `error` | It is the reply itself; never send a response to a response | Result of `tools/call` |
| **Notification** | Has `jsonrpc` and `method`, **no `id`** | No | `notifications/initialized`, `notifications/tools/list_changed` |

The core distinguishing feature is **the presence of `id`**, not the method name or whether the message travels from client to server. MCP can exchange messages bidirectionally depending on negotiated capabilities and the rules of each method.

## 2. Request: Asking the Peer to Perform an Operation

A request has the basic shape:

~~~json
{
  "jsonrpc": "2.0",
  "id": 101,
  "method": "tools/list",
  "params": {}
}
~~~

Field meanings:

| Field | Role | Notes |
| --- | --- | --- |
| `jsonrpc` | Identifies the message envelope specification version | Value is the string `"2.0"`; **not** the MCP version |
| `id` | Correlation key to match with the response | Uses a string or integer; normal MCP requests must not use `null` and require unique IDs within the same session |
| `method` | Name of the MCP operation | A string, e.g., `tools/list`; must be supported in the current state/capabilities |
| `params` | Operation arguments | Usually a JSON object and may be omitted when not needed |

Example of a request calling a tool:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-202",
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    }
  }
}
~~~

`method` is the **MCP protocol** operation, whereas `params.name` is the name of the **tool exposed by the MCP Server**. Confusing these two fields can cause the application to send a nonexistent method or skip the tool lookup step.

## 3. Response: Success or Protocol Error

Every valid request has a corresponding response with the **exact same `id` as the request**. A successful response carries the `result` field:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-202",
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order DH-108 is being delivered."
      }
    ],
    "isError": false
  }
}
~~~

If processing the request fails at the JSON-RPC/MCP layer, the response carries the `error` field:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-202",
  "error": {
    "code": -32602,
    "message": "Invalid params",
    "data": {
      "reason": "Missing argument orderId"
    }
  }
}
~~~

**Rules to remember:**

- A response must have **either `result` or `error`**, never both at the same time.
- A response does not have `method` because the method was already specified in the request.
- `error.code` is a numeric error code, `error.message` is a message string; `error.data` is optional detail and should not be assumed to be sent by every server.
- `id` in a response is used to match the request. When an ID cannot be determined due to malformed JSON, an error response with `id: null` may be returned; that is not a valid ID to use when creating MCP requests yourself.

Common JSON-RPC 2.0 error codes:

| Code | Name | Typical Situation |
| ---: | --- | --- |
| `-32700` | Parse error | Received data is not valid JSON |
| `-32600` | Invalid Request | Request object shape is invalid |
| `-32601` | Method not found | Method is not supported |
| `-32602` | Invalid params | Arguments do not match method/schema |
| `-32603` | Internal error | Internal error while processing request |

These are codes at the **protocol layer**. A tool that was invoked validly but fails in business logic (for example, order not found, downstream service returns an error) can return a **`result` with `isError: true`**:

~~~json
{
  "jsonrpc": "2.0",
  "id": "call-203",
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order DH-999 not found."
      }
    ],
    "isError": true
  }
}
~~~

In this case, JSON-RPC completed the request; the **tool** itself is reporting an error. This distinction is critical when deciding whether to log an error, retry the call, or return the message to the AI model. Do not automatically treat every `isError: true` as a connection error or a JSON-RPC error.

## 4. Notification: One-Way Notice

A notification uses `method` just like a request, but **has no `id` field**:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

In the MCP lifecycle, the client sends `notifications/initialized` after processing the `initialize` response to indicate that initialization is complete. Another example is the server notifying that the tool list has changed:

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

A tool-list-changed notification is only meaningful when the server has declared support for that notification capability and the client handles it appropriately. Upon receiving the notification, the client typically calls `tools/list` again if it needs to refresh tool metadata.

**Never send a response to a notification.** The sender of a notification must also not wait for a response based on a nonexistent ID. If business logic requires an acknowledgment result, use a protocol-defined request/response method instead of arbitrarily adding `id` to a notification.

## 5. Request ID: Matching Replies Correctly Under Concurrency

Suppose the MCP Client sends two consecutive requests:

~~~json
{"jsonrpc":"2.0","id":31,"method":"tools/list"}
{"jsonrpc":"2.0","id":32,"method":"resources/list"}
~~~

The server may complete `resources/list` before `tools/list`:

~~~json
{"jsonrpc":"2.0","id":32,"result":{"resources":[]}}
{"jsonrpc":"2.0","id":31,"result":{"tools":[]}}
~~~

The client must rely on **`id` to match results**, not on the position of the response in the data stream.

~~~mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP Server
    C->>S: request id=31, tools/list
    C->>S: request id=32, resources/list
    S-->>C: response id=32, result
    S-->>C: response id=31, result
    Note over C: Match response by id, not by order
~~~

A solid ID management mechanism should:

- Generate unique IDs within the session scope as required by the applicable MCP version, even when multiple requests are in flight.
- Store the correlation `id → pending call` along with start time, method, and timeout.
- Remove pending state upon receiving a response or when a request is canceled/timed out; do not confuse a late-arriving response with a new request.
- Track each request direction separately when both client and server are allowed to initiate requests; do not enforce response ordering.

Some systems choose incrementing numeric IDs while others use unique strings; **the returned ID type must match the exact type and value sent**. Do not coerce string `"31"` and number `31` into the same key.

## 6. Full End-to-End Example: From Handshake to Tool Call

The following messages are illustrative examples; the tool names and versions shown are not fixed requirements for every system. Both sides must support a compatible MCP version.

**Step 1 — Client sends initialization request:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-06-18",
    "capabilities": {},
    "clientInfo": {
      "name": "spring-ai-demo-client",
      "version": "1.0.0"
    }
  }
}
~~~

Note that **`params.protocolVersion` is the MCP version**, independent of `jsonrpc: "2.0"`. Client and server must handle version negotiation according to the MCP specification they support, rather than assuming both sides always use the same version.

**Step 2 — Server returns response with the same ID:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-06-18",
    "capabilities": {
      "tools": {
        "listChanged": true
      }
    },
    "serverInfo": {
      "name": "orders-mcp-server",
      "version": "1.0.0"
    }
  }
}
~~~

The server advertises its tools capability and that it can emit notifications when the list changes.

**Step 3 — Client notifies that initialization is complete:**

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
~~~

This is a **notification**, so there is no response for this message itself.

**Step 4 — Client requests the list of tools:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list"
}
~~~

~~~json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "get_order_status",
        "description": "Look up order status by order ID.",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {
              "type": "string",
              "description": "Order ID"
            }
          },
          "required": ["orderId"]
        }
      }
    ]
  }
}
~~~

`inputSchema` is the argument contract of the tool. When using Spring AI, the corresponding metadata tells the application the tool's name, meaning, and how to pass parameters.

**Step 5 — Client calls the tool and receives the result:**

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {
      "orderId": "DH-108"
    }
  }
}
~~~

~~~json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "Order DH-108 is being delivered."
      }
    ],
    "isError": false
  }
}
~~~

**Step 6 — Server notifies of tool changes (if any):**

~~~json
{
  "jsonrpc": "2.0",
  "method": "notifications/tools/list_changed"
}
~~~

The client can send a new `tools/list` request with a **new ID** to fetch the updated list. Do not treat this notification as a duplicate of the response for `id: 2`.

## 7. Connection to Spring AI and MCP Transports

In Spring AI, a Java method exposed as a tool through the appropriate mechanism (such as the `@Tool` annotation combined with MCP Server configuration) is represented in the metadata returned by `tools/list`. When a tool call passes through the MCP Client, the protocol sends `tools/call` with `arguments`; the result is fed back into the `ChatClient` execution flow via the tool callback integration layer.

~~~text
User → ChatClient → MCP Client → JSON-RPC tools/call → MCP Server
                                            ↓                     ↓
                                       id, arguments         Java Tool
                                            ↑                     ↓
Model ← ChatClient ← MCP Client ← JSON-RPC response ← Tool result
~~~

Two version layers must be distinguished:

- **JSON-RPC 2.0** defines the shape of requests, responses, notifications, and IDs.
- **MCP version** defines the methods, capabilities, schemas, and operational rules supported by both sides. The `initialize` exchange indicates the MCP version used in the session.

The same message contract is carried over different **transports**. With **stdio**, each JSON-RPC message is sent as line-delimited data; writing arbitrary logs to the server's `stdout` can corrupt the protocol stream, so application logs should go to `stderr`. With **Streamable HTTP**, requests are exchanged over HTTP and messages can be delivered via a streaming mechanism such as SSE per the applicable transport specification. Do not conclude “no response” just because you don't immediately see a JSON line after the request: inspect the message type, ID, lifecycle, and transport mechanism.

When configuring Spring AI MCP Client/Server, choose compatible library versions, the appropriate transport, and the actual capabilities supported by both endpoints. Starter names, configuration properties, and Java APIs may change across Spring AI releases; the JSON-RPC contract in these examples serves as the baseline for observing behavior at the protocol level.

## 8. Common Errors and How to Diagnose Them

| Symptom | First Check | Resolution |
| --- | --- | --- |
| Sent `tools/call` but received no result | Does the request have an `id`? Are the connection and timeout still active? | Send a valid request with an ID; check transport and correlation logs |
| Received response but displayed result for the wrong operation | Is response `id` matched to the right request? | Match by ID, not by order of receipt |
| Server returned `-32601` | Is `method` correct and supported? | Verify method name, initialization state, and capabilities |
| Server returned `-32602` | Do `params`/`arguments` match the schema? | Compare against `inputSchema` from `tools/list` |
| Response has `result.isError: true` | What business error did the tool report? | Handle as a tool execution error; inspect `content` to diagnose |
| Client doesn't see new tools | Does the server support `listChanged` and did it send the notification? | Handle the notification and re-request `tools/list` |
| Both sides interpret methods differently | What MCP version was negotiated? | Check `initialize`, capabilities, and library compatibility |
| Stdio server cannot parse messages | Are logs or banners mixed into `stdout`? | Reserve `stdout` exclusively for the protocol; send logs to `stderr` |

When logging for diagnostics, keep `method`, `id`, send/receive timestamps, error type, and tool name, while masking tokens, credentials, and sensitive data inside `params` or `content`.

## 9. Self-Check

**Scenario A.** You receive the message `{"jsonrpc":"2.0","method":"notifications/tools/list_changed"}`. Should you wait for a response with an ID?

**Answer:** No. This is a notification because it has no `id`; the client can proactively call `tools/list` with a new request if it needs to update.

**Scenario B.** Client sends requests `id: 7` and `id: 8`, and the server returns response `id: 8` first. Is the protocol broken?

**Answer:** No. Concurrent processing can reorder completion; use `id` to match responses accurately.

**Scenario C.** `tools/call` returns a response with `result.isError: true`. Should this be recorded as `-32603 Internal error`?

**Answer:** Do not infer that. `isError` reports an error at the tool execution layer; `-32603` only applies if the response contains an `error` object with the corresponding `code`.

**Scenario D.** Both sides use `"jsonrpc":"2.0"` yet tools still cannot be called. Why?

**Answer:** Using JSON-RPC 2.0 alone does not guarantee MCP compatibility. You must check the MCP version negotiated during `initialize`, server-declared capabilities, argument schemas, initialization lifecycle, and transport.

## Key Takeaways

A request has an `id` and expects a response; a response uses that same `id` for correlation and carries either `result` **or** `error`; a notification has no `id` and receives no response. In Spring AI MCP, these three message types form the foundation for discovering tools, calling tools, handling errors, and maintaining the contract between MCP Client and MCP Server across versions and transports.

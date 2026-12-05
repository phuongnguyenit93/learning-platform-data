# Distinguishing SSE in Streamable HTTP from the Legacy HTTP SSE Transport

> **Lesson goal:** Distinguish the two ways MCP uses Server-Sent Events (SSE), read message flows accurately on the wire, choose compatible transports for MCP Clients/Servers in Spring AI, and diagnose common issues when migrating from legacy HTTP+SSE to Streamable HTTP.

**Context:** This lesson belongs to the **Choosing Transports and Execution Models** chapter of the **SPRING_AI_MCP** module. In this module, a Spring AI application uses MCP to discover and invoke **tools**, read **resources**, retrieve **prompts**, and integrate tools with `ChatClient`. Today's topic focuses strictly on **transporting MCP messages over HTTP**: even though the word "SSE" appears in both, the two connection styles have very different contracts.

## 1. Two Concepts Often Lumped Together as "MCP SSE"

**Server-Sent Events (SSE)** is a mechanism for streaming text-based events over an HTTP response with `Content-Type: text/event-stream`. An event can carry an event name, data, and an ID, for example:

```text
event: message
id: evt-42
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

In this example, the `data` payload is a JSON-RPC message embedded inside an SSE event. SSE is **a way to encode and transmit events over an HTTP stream**; it does not define MCP method names, authorization, or tool data.

MCP has two HTTP designs worth distinguishing:

1. **Legacy HTTP+SSE transport:** The client opens **a separate SSE stream** from the server; the server sends an `endpoint` event indicating the URL the client must use for subsequent POST requests. Return messages from Server → Client travel over that separate SSE stream.
2. **Streamable HTTP:** The client sends MCP messages to **a single MCP endpoint** via HTTP POST; the server can return a JSON response directly or return an SSE stream **inside the POST response itself**. The client may also open an **optional GET SSE** stream to the same endpoint if the server supports it.

Key takeaway: **"Uses SSE" is not enough to identify the transport.** You must inspect which request opens SSE, where outbound messages are sent, and whether the server requires the legacy `endpoint` event.

In the history of the MCP specification, Streamable HTTP was introduced to replace the legacy HTTP+SSE model starting from specification version **2025-03-26**. Systems may still retain the legacy transport for compatibility; never assume every Spring AI/MCP SDK version supports both using the same configuration.

## 2. Background: HTTP, SSE, and JSON-RPC Are Three Separate Layers

| Layer | Responsibility | Observable Signals |
| --- | --- | --- |
| **HTTP** | Carries requests/responses, methods, URLs, headers, and status codes. | `GET /mcp`, `POST /mcp`, `200`, `202`, `405`. |
| **SSE** | Represents a sequence of events inside an HTTP response body. | `Content-Type: text/event-stream`, `event:`, `id:`, `data:` lines. |
| **MCP / JSON-RPC** | Defines protocol requests, responses, notifications, and methods. | `initialize`, `tools/list`, `tools/call`, `notifications/initialized`. |

An MCP request has an `id` and expects a JSON-RPC response with the matching `id`. An MCP notification **has no `id`** and must not expect a JSON-RPC response. Separately, an SSE event may carry its own **event ID** to support stream resumption. These two ID types serve completely different functions.

Example transport-independent MCP message:

```json
{
  "jsonrpc": "2.0",
  "id": 5,
  "method": "tools/list",
  "params": {}
}
```

This message can travel in an HTTP POST body under either transport style. The difference lies in **how the endpoint is discovered** and **where the response is received**.

## 3. Legacy HTTP+SSE: One Receive Channel, One Send Endpoint

### 3.1. Connection Flow

In the legacy HTTP+SSE transport, the client typically performs:

1. Sends an HTTP GET to the configured SSE URL, such as `GET /sse`, with `Accept: text/event-stream`.
2. The server holds the SSE response open and emits an event named **`endpoint`**. The event data contains the URL the client must use to **POST JSON-RPC messages**.
3. The client sends MCP requests/notifications via POST to the advertised URL, such as `/messages?sessionId=...`.
4. The server sends JSON-RPC return messages as **`message` events on the open GET SSE stream**.
5. If the receive stream breaks, the client must handle reconnection and server/SDK-specific session mechanics.

The two endpoints in this example are **illustrative paths**, not fixed path names for every legacy MCP Server.

```mermaid
sequenceDiagram
    participant C as MCP Client (legacy)
    participant S as MCP Server (legacy)
    C->>S: GET /sse, Accept: text/event-stream
    S-->>C: HTTP 200 + SSE stream held open
    S-->>C: event: endpoint; data: /messages?sessionId=...
    C->>S: POST /messages?... (tools/list, id=5)
    S-->>C: HTTP POST: message receipt acknowledgment
    S-->>C: SSE GET stream: event: message; response id=5
```

**Identifying characteristic:** the JSON-RPC response to a POST call typically arrives on **the GET-opened SSE channel**, rather than inside the body of that HTTP POST itself. The client must manage both channels.

### 3.2. Legacy Message Framing Example

Client opens the connection:

```http
GET /sse HTTP/1.1
Host: legacy.example.test
Accept: text/event-stream
```

Server returns the SSE stream; the first event provides the send URL:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream

event: endpoint
data: /messages?sessionId=sample-session

```

Client then POSTs `tools/list`:

```http
POST /messages?sessionId=sample-session HTTP/1.1
Host: legacy.example.test
Content-Type: application/json

{"jsonrpc":"2.0","id":5,"method":"tools/list","params":{}}
```

The `tools/list` response arrives on the GET SSE stream:

```text
event: message
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

This is a **logical flow illustration**. Exact POST acknowledgment status codes, session management, authentication, and headers depend on the specific legacy implementation. Never treat `/messages` or the `sessionId` query parameter as rules that apply to Streamable HTTP.

### 3.3. Why Are There Two Channels?

SSE is a **unidirectional stream from Server to Client** over a single HTTP response. Under the legacy design, MCP used a GET SSE stream as the long-lived receive channel; Client → Server traffic used separate POST requests. This allowed the server to push messages asynchronously, but forced the client to correlate POSTs with events arriving on a separate channel.

An application can run reliably for a long time on the legacy transport. A developer's problem is not that "legacy SSE doesn't work," but that **it does not share the same connection contract** as Streamable HTTP.

## 4. Streamable HTTP: POST Is the Primary Path, SSE Is a Response Mode

In Streamable HTTP, the MCP Client interacts with **a single MCP endpoint** exposed by the server, such as `https://mcp.example.test/mcp`.

### 4.1. Basic Rules for POST

A Streamable HTTP Client sends each JSON-RPC message via **HTTP POST** to the MCP endpoint with `Content-Type: application/json`. Per the transport contract, the request includes `Accept` for both `application/json` and `text/event-stream` so the client accepts either response format.

For a POST containing a **JSON-RPC request**, the server can respond with:

- **`Content-Type: application/json`:** the body is a standard JSON-RPC response.
- **`Content-Type: text/event-stream`:** the body is an SSE stream over which the server may send permitted MCP messages and ultimately deliver the matching response for that request.

For a POST containing only a **notification or JSON-RPC response**, when validly accepted by the server, the protocol exchange typically completes with **HTTP 202 Accepted and no body**. The client does not wait for a JSON-RPC response to `notifications/initialized`.

```mermaid
flowchart TD
    C["Client POST /mcp with JSON-RPC"] --> K{"Message kind?"}
    K -->|"Request with id"| R{"Server chooses body format"}
    R -->|"application/json"| J["Single JSON-RPC response"]
    R -->|"text/event-stream"| E["SSE on the POST response"]
    K -->|"Notification or JSON-RPC response"| A["HTTP 202 if accepted, no body"]
    E --> X["Event data contains JSON-RPC message"]
```

Thus, **a Streamable HTTP Client cannot assume every POST returns JSON**, nor can it assume every POST opens an SSE stream. Both forms belong to the same transport.

### 4.2. Initialization via POST

Protocol framing example at session start:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18","capabilities":{},"clientInfo":{"name":"support-assistant","version":"1.0.0"}}}
```

In this example, `2025-06-18` is merely an **illustrative protocol milestone**, not a claim about the latest version. The server can return a plain JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: opaque-session-example

{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-06-18","capabilities":{"tools":{}},"serverInfo":{"name":"order-mcp","version":"1.0.0"}}}
```

**Note:** The `Mcp-Session-Id` header appears only if the server implements transport-level session management. It is neither mandatory in every session nor an access credential.

After a successful `initialize` response, the client sends a separate notification:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: opaque-session-example
MCP-Protocol-Version: 2025-06-18

{"jsonrpc":"2.0","method":"notifications/initialized"}
```

When accepted under the notification flow, the typical HTTP response is:

```http
HTTP/1.1 202 Accepted
Content-Length: 0
```

Do not call `tools/list` or `tools/call` before the client completes the initialization step required by the active MCP version.

### 4.3. A POST Request Can Receive JSON

Example:

```http
POST /mcp HTTP/1.1
Host: mcp.example.test
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: opaque-session-example
MCP-Protocol-Version: 2025-06-18

{"jsonrpc":"2.0","id":5,"method":"tools/list","params":{}}
```

The server chooses a JSON response:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":5,"result":{"tools":[]}}
```

No SSE events occur in this exchange, yet the connection **is still Streamable HTTP**.

### 4.4. A POST Request Can Also Receive SSE

The client sends the same `tools/list` as above. The server may choose an SSE response:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream

event: message
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

The client must parse the SSE framing, extract the JSON-RPC payload, and match the response with `id: 5` to the pending request. A complex POST stream may carry additional valid server notifications or requests per MCP rules, so client logic must distinguish message types rather than assuming the first event is always the final result.

**Difference from legacy HTTP+SSE:** the SSE response here belongs to **that `POST /mcp` HTTP response**. The client does not wait for an `endpoint` event to learn a different POST URL.

### 4.5. GET SSE in Streamable HTTP Is Optional

Streamable HTTP also allows an MCP Client to issue an **HTTP GET to the same endpoint** to open an SSE stream for server-initiated messages when the server supports this capability. Example:

```http
GET /mcp HTTP/1.1
Host: mcp.example.test
Accept: text/event-stream
Mcp-Session-Id: opaque-session-example
MCP-Protocol-Version: 2025-06-18
```

If supported, the server can reply `200 OK` with `text/event-stream`. If the server does not offer a GET SSE stream, **`405 Method Not Allowed` is a contract-compliant outcome**, not proof that the Streamable HTTP server is broken.

This GET stream is meant for messages the server may proactively initiate per the protocol (and certain permitted stream continuations). **Never arbitrarily use GET SSE to deliver the response for an unrelated POST** merely because both use SSE; request-to-stream correlation must follow the transport specification.

### 4.6. Streamable HTTP Sequence Diagram

```mermaid
sequenceDiagram
    participant C as MCP Client (Streamable)
    participant S as MCP Server (/mcp)
    C->>S: POST /mcp initialize id=1
    S-->>C: JSON response id=1 + capabilities + session if any
    C->>S: POST /mcp notifications/initialized
    S-->>C: 202 Accepted (no JSON-RPC response)
    C->>S: POST /mcp tools/list id=5
    alt Server returns application/json
        S-->>C: HTTP JSON-RPC response id=5
    else Server returns text/event-stream
        S-->>C: SSE on the POST response itself, carrying message id=5
    end
    opt Client wants proactive events and Server supports GET
        C->>S: GET /mcp Accept: text/event-stream
        S-->>C: SSE stream
    end
```

## 5. Side-by-Side Contract Comparison

| Criterion | Legacy HTTP+SSE | Streamable HTTP |
| --- | --- | --- |
| How it starts | **GET SSE** to the configured address. | **POST JSON-RPC**, typically starting with `initialize`. |
| URL for sending messages | Received via the **`endpoint`** event over SSE. | Uses the configured **MCP endpoint**; no `endpoint` event needed. |
| Client → Server channel | HTTP POST to a separate message endpoint. | HTTP POST to the same MCP endpoint. |
| Server → Client channel | Long-lived GET SSE stream. | JSON or SSE response on POST; optional GET SSE. |
| JSON-RPC response for POST request | Typically arrives over the separate GET SSE stream. | Arrives in the **POST response**, as JSON or SSE events. |
| Can an invocation skip SSE? | Response delivery relies on SSE. | Yes: the server can return `application/json`. |
| If GET returns 405 | Fails to open the essential legacy SSE channel. | Completely normal if the server does not expose GET SSE. |
| Example endpoints | `GET /sse` and `POST /messages`. | `POST /mcp`; `GET /mcp` if supported. |
| Client mental model | Manage a shared SSE channel and a server-supplied POST path. | Manage individual HTTP requests/responses, optional streams, and sessions if present. |
| Status for new adoption | Maintained for legacy compatibility. | Preferred candidate for new network integrations when both sides support it. |

**There is no automatic conversion just by changing `SSE` to `Streamable HTTP` in config.** The client must follow the right connection sequence, HTTP methods, headers, response parsing, and session management for the corresponding transport.

## 6. Three Kinds of IDs That Must Not Be Confused

When reading HTTP/SSE logs, at least three distinct identifiers can appear:

| Identifier | Example | Role |
| --- | --- | --- |
| **JSON-RPC `id`** | `5` in `tools/list`. | Correlates an MCP request with its matching MCP response. |
| **SSE event `id:`** | `evt-42`. | Identifies an event within a stream, potentially supporting resumption if implemented. |
| **`Mcp-Session-Id`** | `opaque-session-example`. | Identifies a server-managed HTTP session, if issued. |

Example:

```text
Mcp-Session-Id: opaque-session-example

event: message
id: evt-42
data: {"jsonrpc":"2.0","id":5,"result":{"tools":[]}}

```

Here:

- `opaque-session-example` belongs to the MCP **session**.
- `evt-42` belongs to the **SSE event stream**.
- `5` belongs to the **JSON-RPC call**.

Incrementing the `JSON-RPC id` does not imply the SSE event ID increments in lockstep. Likewise, sending `Last-Event-ID` never substitutes for `Mcp-Session-Id`.

### 6.1. When the Network Drops Mid-Stream

If an SSE stream breaks, separate three cases:

1. **A listen-only GET SSE stream** drops: the client may need to reopen GET per Client/Server policy without automatically assuming the MCP session died.
2. **A POST request's SSE response** drops before the final result: the client may not know how far the request progressed; re-invoking depends on resumption support and operation safety.
3. **Session expired or server restarted:** the client must establish a new session and re-run `initialize` per transport rules.

Some Streamable HTTP implementations can use **SSE event IDs** and `Last-Event-ID` to resume an event stream as described by the spec. This is a **conditional feature**—never assume every server supports it or guarantees replay of every response. When a server emits no event IDs or does not store events, the client must treat an interrupted stream as potentially having lost data.

**Especially for write tools:** if the client loses connection after sending `create_refund`, you cannot conclude the action did not run. Use an idempotency key, status reconciliation, or equivalent business safeguard before retrying. Reopening SSE alone does not eliminate duplicate execution risk.

## 7. One SSE Stream Does Not Equal One MCP Session

In Streamable HTTP, one logical session can span many HTTP requests and multiple TCP-level connections. A server **may** manage stateful sessions and return `Mcp-Session-Id` after `initialize`; if issued, the client must include that header as required by the transport. Another server may opt for a stateless design without equivalent session tracking, depending on SDK capabilities and deployment architecture.

Example of ordering when sessions are used:

```text
1. POST /mcp initialize
   -> 200 OK + protocolVersion + Mcp-Session-Id (if server issues one)

2. POST /mcp notifications/initialized
   -> includes the issued session ID and matching protocol headers

3. POST /mcp tools/list
   -> JSON response or POST SSE response

4. [Optional] GET /mcp
   -> listens for SSE from Server if Server supports it
```

Closing a GET SSE stream does not necessarily terminate the session. Completing a POST does not necessarily terminate the session. Conversely, when the server reports that a session is no longer valid, the client must not keep using stale readiness state or cached tool lists as if the server still held that session.

Requirements around the `MCP-Protocol-Version` header and session cancellation/deletion depend on the spec version and SDK implementation. When configuring Spring AI, compare **the MCP versions supported by Client, Server, and transport**, rather than relying solely on the Spring Boot version or endpoint name.

## 8. Why Are Transport SSE and Model Output Streaming Different Things?

In a Spring AI application using `ChatClient`, the word "streaming" also appears in the model API: the LLM can emit tokens or answer chunks incrementally. That stream is **completely separate** from MCP's SSE transport stream.

```mermaid
flowchart LR
    U["User"] <-->|"App HTTP<br/>may stream the answer"| H["AI Host + ChatClient"]
    H <-->|"Model API<br/>token streaming if enabled"| L["LLM"]
    H <-->|"MCP Client / Streamable HTTP<br/>JSON or SSE"| S["MCP Server"]
    S --> D["Tools / Resources / Prompts"]
```

Examples:

- The model can stream tokens to the UI while an MCP `tools/list` call uses a **plain JSON response**.
- The model can have token streaming disabled while an MCP `tools/call` returns over a **POST SSE response**.
- The application can use one SSE stream from Host to browser and **a separate SSE stream** between MCP Client and Server. The two streams sit on completely independent boundaries.

Therefore, when a user reports "the stream broke," clarify whether the failure is in the **UI**, **LLM**, or **MCP HTTP** stream. Each stream has its own timeouts, identifiers, and resumption conditions.

## 9. Choices in Spring AI: Transports Must Match on Both Sides

Spring AI and the MCP Java SDK support building MCP Servers and Clients. In an AI application, the **MCP Client** typically lives inside the Spring Boot Host, while the **MCP Server** exposes tools, resources, or prompts. To integrate with `ChatClient`, the MCP Client must complete the handshake, discover tools, and pass permitted tools to tool calling.

### 9.1. Sound Configuration Workflow

1. Identify the actual Spring AI and MCP Java SDK versions in both applications.
2. Confirm which transports each side supports: `STDIO`, **legacy HTTP+SSE**, **Streamable HTTP**, or multiple.
3. Choose a shared transport per the documentation of **that exact version**, and inspect the matching starter, client factory, and configuration properties.
4. Configure the exact endpoint. For legacy, the client needs the **initial GET SSE** URL; for Streamable HTTP, the client needs the **MCP POST endpoint** URL.
5. Configure HTTPS, authentication, timeouts, and required headers; verify `initialize` and `tools/list`.
6. Register only valid, authorized tool callbacks with `ChatClient`; server-side business logic remains responsible for enforcing permissions.

Never infer one Spring AI release's YAML property names from another release. Some releases/starters separate `sse` and `streamable-http` settings; field names, default endpoints, and support levels change across versions. Selecting the right transport implementation in configuration matters far more than checking whether "the server has SSE enabled."

### 9.2. Deployment Selection Diagram

```mermaid
flowchart TD
    Q["AI app needs MCP over the network"] --> T{"Do both Client and Server<br/>support Streamable HTTP?"}
    T -->|"Yes"| N["Choose Streamable HTTP<br/>with shared MCP endpoint"]
    T -->|"No"| R{"Do both support<br/>legacy HTTP+SSE?"}
    R -->|"Yes"| O["Use HTTP+SSE temporarily<br/>with a migration plan"]
    R -->|"No"| X["Stop integration<br/>upgrade one side or pick a common transport"]
    N --> V["Verify initialize + tools/list<br/>JSON and POST SSE"]
    O --> W["Verify GET SSE + endpoint event<br/>and POST message"]
```

### 9.3. Two Conceptual Configuration Examples

Conceptual example illustrating structure:

```yaml
# Illustrative intent — not a copy-pasteable application.yml
mcpConnection:
  name: order-server
  transport: streamable-http
  endpoint: https://mcp.example.test/mcp
  requestTimeout: configured-by-application
```

When integrating with a legacy MCP Server:

```yaml
# Illustrative intent — choose the actual starter and properties for your Spring AI release
mcpConnection:
  name: old-order-server
  transport: legacy-http-sse
  initialSseEndpoint: https://old.example.test/sse
  messageEndpoint: discovered-from-endpoint-event
```

Keys like `mcpConnection`, `transport`, and `initialSseEndpoint` here are **conceptual placeholders**, not official Spring AI configuration properties. Real configurations must use the namespaces, starters, and APIs for your active release, and must never hardcode a legacy POST URL when the server advertises it dynamically via an event.

### 9.4. Impact on `ChatClient`

`ChatClient` should not care whether SSE events arrived via GET or POST. The MCP integration layer converts server tools into callbacks the Host can offer to the model; the transport SDK handles HTTP, SSE parsing, and JSON-RPC correlation.

With a server exposing only `tools`, a typical flow is:

```mermaid
sequenceDiagram
    actor U as User
    participant H as Host / ChatClient
    participant M as LLM
    participant C as MCP Client
    participant S as MCP Server
    H->>C: Initialize connection with chosen transport
    C->>S: initialize
    S-->>C: protocolVersion + capabilities
    C->>S: notifications/initialized
    C->>S: tools/list
    S-->>C: Tool list
    H->>M: Prompt + permitted tools
    M-->>H: Request get_order_status
    H->>C: Invoke callback
    C->>S: tools/call (over configured transport)
    S-->>C: MCP result or error
    C-->>H: Tool result
    H->>M: Processed tool data
    M-->>H: Answer content
    H-->>U: Response to user
```

MCP does not grant business authorization merely because the handshake succeeded. The server must still authenticate callers and enforce data read/write permissions; the Host must allowlist appropriate tools, especially tools with side effects.

## 10. Backward Compatibility and Legacy → Streamable HTTP Migration Plan

A common scenario: a system still runs a legacy client opening `GET /sse`, while the backend team replaces the MCP Server with a new application serving only `POST /mcp`. In that situation, **the legacy client cannot deduce Streamable HTTP's POST endpoint** simply from receiving a 200 or reaching the server.

A safe upgrade plan includes these steps:

1. **Inventory:** record the MCP SDK, Spring AI, starter, and URL versions for every Client and Server. Clearly separate clients on the legacy transport from those on Streamable HTTP.
2. **Prepare the Server:** add the Streamable HTTP endpoint supported by the SDK; if legacy clients remain, keep a separate legacy endpoint running during the transition window.
3. **Verify the new contract:** send `initialize` via POST, verify JSON or SSE responses, `initialized` notifications, `tools/list`, `tools/call`, and optional GET SSE.
4. **Migrate Clients one by one:** reconfigure transport and endpoint; inspect actual messages instead of just checking for HTTP 200.
5. **Validate operations:** test proxies, load balancers, authentication, sessions, timeouts, stream buffering, and network-drop recovery.
6. **Retire legacy when ready:** decommission the old SSE endpoint only after confirming zero remaining dependent clients, backed by metrics and a rollback plan.

**One Server can serve both transports** if the framework and deployment configuration support it, but they remain **two distinct contracts**. Never assume every GET SSE request is legacy or every SSE event is Streamable HTTP merely because they share a domain. Distinguish them by endpoint, method, request/response pattern, and Client configuration.

### 10.1. Two Separate Compatibility Layers

Switching transports does not mean changing the semantics of all tools. For instance, `get_order_status(orderId)` can keep the same business logic, yet you must verify:

| Layer | What to Verify During Migration |
| --- | --- |
| **Transport** | Methods/endpoints, HTTP headers, JSON or SSE bodies, sessions, and resumption. |
| **MCP protocol** | Handshake version, capabilities, schemas, and method names. |
| **AI application** | Whether tool callbacks register properly, whether tool names collide, which permissions are granted. |
| **Business logic** | Authenticated actor, validation, timeouts, duplicate write prevention. |

A single successful `tools/list` is an important milestone but not complete verification: run actual `tools/call` tests and at least one failure scenario.

## 11. Reading Logs and Diagnosing Transport Mismatches

| Symptom | Likely Cause | Priority Check |
| --- | --- | --- |
| Client waits forever for an `endpoint` event while Server exposes `POST /mcp`. | Client uses legacy HTTP+SSE; Server serves only Streamable HTTP. | Check whether the first request is `GET /sse` or `POST /mcp`; verify client type. |
| Streamable Client POSTs to `/sse` and gets `404`/`405`. | Wrong endpoint or Server supports only legacy SSE. | Verify the actual MCP endpoint on the Server, HTTP method, and HTTP logs. |
| POST `tools/list` returns `text/event-stream`, causing Client JSON parse errors. | Client parses only plain HTTP JSON, not SSE responses. | Check `Accept` header and SDK transport; support JSON **and** SSE in Streamable HTTP. |
| GET `/mcp` returns `405`, yet POST works. | Server does not implement optional GET SSE. | Do not treat GET 405 as a broken transport; test POST `initialize`/`tools/list`. |
| POST `initialized` notification returns `202`, Client waits for JSON. | Client mistook a notification for a request. | Check method and presence of `id`; notifications have no JSON-RPC response. |
| Initial SSE connection succeeds, then POST returns 401/403. | Only one of the two channels is authenticated; credentials missing on POST. | Verify auth on **every request**, principal propagation, and server security policy. |
| Works locally, fails behind a proxy. | Proxy buffering, idle timeouts, dropped connections, or header rewrites. | Inspect `Content-Type`, SSE flushing, keepalives, timeouts, and reverse proxy config. |
| Server restart breaks client tool calls. | Old session is no longer valid. | Classify session errors; re-initialize cleanly per lifecycle rules. |
| Write tool executes twice after reconnect. | Blind retry without knowing prior attempt's outcome. | Idempotency keys, state reconciliation, and retry policy for side-effecting calls. |
| SSE appears, but tools are missing in `ChatClient`. | MCP Client uninitialized, missing tools capability, version mismatch, or missing callback mapping. | Trace `initialize` → `initialized` → `tools/list` and allowlist configuration. |

### 11.1. Quick Log Comparison Example

**Legacy HTTP+SSE:**

```text
GET  /sse                         -> 200 text/event-stream
SSE  event: endpoint              -> data: /messages?sessionId=...
POST /messages?sessionId=...      -> JSON-RPC initialize
SSE  event: message               -> JSON-RPC initialize response
```

**Streamable HTTP:**

```text
POST /mcp                         -> JSON-RPC initialize
HTTP 200 application/json         -> initialize response
POST /mcp                         -> notifications/initialized
HTTP 202                          -> no response body
POST /mcp                         -> tools/list
HTTP 200 text/event-stream        -> response encoded as SSE
```

Logging just the method, path, `Content-Type`, and where the JSON-RPC response appears is enough to catch many transport misconfigurations. Also include a request correlation ID and duration, while masking tokens, private data, and sensitive session IDs.

## 12. Operating SSE Reliably and Safely

### 12.1. Streaming Across Network Infrastructure

SSE responses can live longer than typical JSON responses. When deploying behind proxies or load balancers:

- Ensure the proxy **does not buffer the entire SSE response** until completion before forwarding to the client.
- Review idle timeouts across proxy, load balancer, client, and server; heartbeat/keepalive frames may be required per transport design.
- Test request cancellation, client disconnects, and caps on concurrent open streams.
- Measure open stream counts, request durations, disconnect rates, and event parse errors.
- If the server stores session state, plan session routing or shared state properly when scaling across multiple instances.

In Streamable HTTP, **never apply the same timeout to every request**: short JSON calls, long SSE streams, and slow business operations behave differently. Still, enforce reasonable resource limits to prevent hung streams.

### 12.2. Authentication and Endpoint Protection

An MCP Server can expose highly sensitive tools. Over HTTP, apply defense in depth:

1. Use HTTPS whenever exchanging data or credentials over a network.
2. Enforce authentication/authorization on every relevant request, including both **GET SSE and POST**, rather than checking only on initial connect.
3. Validate `Origin` and restrict access appropriately to reduce cross-origin or DNS rebinding risks, especially for locally running servers.
4. Never treat `Mcp-Session-Id`, SSE event IDs, or JSON-RPC `id` values as proof of identity.
5. Expose only permitted tools to the Host; enforce actual permissions at the Server and business backend.
6. Treat data returned by tools/resources as **untrusted input**, never promoting strings inside it into system instructions for the model.

The server returning `200 OK` and opening an SSE stream only means the transport is working. It does not prove the client is authorized to issue refunds, read confidential documents, or call every tool.

## 13. Practice Exercise: Classifying Requests and Verifying Compatibility

**Scenario:** A customer support assistant uses Spring AI `ChatClient` and an MCP Client to look up orders. There are two MCP Servers:

- **Server A:** Legacy HTTP+SSE; the client must call `GET /sse`, receive an `endpoint` event, and POST to that URL.
- **Server B:** Streamable HTTP; the client sends `POST /mcp` and receives JSON or SSE responses; the server does not support GET SSE.

### 13.1. Tasks

1. Draw two sequence diagrams from initialization through `tools/list`. Mark **which URL is configured on the Client** and **which URL is advertised by the legacy Server**.
2. Write a Streamable HTTP `initialize` request with `Accept: application/json, text/event-stream`, and describe the two valid response formats for a **JSON-RPC request**.
3. State whether Server B returning `405` when the client calls `GET /mcp` is sufficient to declare the server broken; describe an alternative check.
4. Explain why `POST /mcp` returning `202 Accepted` after `notifications/initialized` can be completely valid.
5. Describe how the Host should react if `tools/call` suffers a mid-stream SSE disconnect. Distinguish **read-only** tools from **write** tools.
6. Design a test to catch a client bug that confuses the SSE event `id` with the JSON-RPC `id`.
7. List the parameters that must be verified when migrating a Client from Server A to Server B: Spring AI/MCP SDK version, transport, endpoints, auth, sessions, proxies, timeouts, and tool callbacks.

### 13.2. Completion Criteria

| Criterion to Demonstrate | Passing Standard |
| --- | --- |
| Transport identification | Based on GET/POST patterns and response delivery, not merely the presence of SSE. |
| Understanding Streamable HTTP | Knows POST can return JSON or SSE, and GET SSE is optional. |
| Understanding legacy | Knows a GET SSE channel and `endpoint` event are required to obtain the POST URL. |
| Lifecycle grasp | `initialize` response → `notifications/initialized` → business calls. |
| Error recovery | Never retries write tools unconditionally; never fabricates answers when source data is lost. |
| Access control | Never uses session IDs or tool arguments as proof of authentication. |

## 14. Self-Check Questions

**Q1.** A server returns SSE in the response to `POST /mcp`. Is this legacy HTTP+SSE?

**Answer:** No. SSE returned in the response to a POST against the MCP endpoint is a normal mode of **Streamable HTTP**. Legacy uses a separate GET SSE channel and advertises the POST URL via an `endpoint` event.

**Q2.** If a Streamable HTTP server returns `application/json` for `tools/list`, is it missing "streaming"?

**Answer:** No. Streamable HTTP allows either direct JSON responses or SSE depending on the request and server behavior. The transport name does not force every response to stream events.

**Q3.** Does `GET /mcp` returning `405 Method Not Allowed` mean `POST /mcp` cannot invoke MCP?

**Answer:** No. GET SSE is optional in Streamable HTTP. Test POST `initialize` and standard MCP requests.

**Q4.** Can event `id: evt-42` be used to match a response to `tools/list` with `id: 5`?

**Answer:** No. Request/response correlation must use the **JSON-RPC ID** inside `data`. The SSE event ID identifies events in the stream and may assist stream resumption.

**Q5.** Can a legacy MCP Server with `/sse` become compatible with a Streamable HTTP Client just by changing the URL to `/sse`?

**Answer:** Unlikely, and usually no. An endpoint must implement Streamable HTTP's POST/GET behavior alongside a compatible client. Changing a URL string does not supply a missing transport contract.

**Q6.** Why must `tools/call` never be retried unconditionally after an SSE disconnect?

**Answer:** Because the tool may already have succeeded on the server before the response stream broke. For write operations, blind retries can mutate data twice. Use idempotency or status reconciliation before retrying.

---

**Key takeaway:** **Legacy HTTP+SSE** uses GET SSE as a dedicated receive channel and an `endpoint` event to announce the POST URL. **Streamable HTTP** sends messages via POST to a single MCP endpoint; each POST request may receive JSON or SSE, while GET SSE on the same endpoint is optional. When implementing with Spring AI, align transports on both MCP Client and MCP Server, verify lifecycle and access controls, and test both JSON and SSE responses as well as disconnect scenarios thoroughly.

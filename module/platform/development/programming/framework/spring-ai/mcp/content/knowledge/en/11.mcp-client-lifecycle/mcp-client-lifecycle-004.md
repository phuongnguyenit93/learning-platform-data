# Connecting to legacy HTTP SSE when systems still require it

## Lesson objective

Within the **Building an MCP Client and Managing Its Lifecycle** chapter of the **SPRING_AI_MCP** module, this lesson guides you through connecting to an **MCP Server using the legacy HTTP+SSE transport** when an organization cannot upgrade all clients and servers simultaneously. The goal is not to encourage building new systems on the legacy transport, but to help you **identify, integrate, operate safely, and plan the replacement** of an existing connection.

After this lesson, you will be able to:

- Explain how **legacy HTTP+SSE** consists of a **GET SSE** stream from server to client and **HTTP POST** requests from client to server.
- Distinguish the event stream, **`endpoint` event**, message POST URL, `sessionId`, and JSON-RPC messages.
- Understand why **legacy SSE is not the same as Streamable HTTP**, even though Streamable HTTP can also use `text/event-stream` to return responses.
- Configure a **Spring AI MCP Client** to connect to a legacy server appropriately for your version and use approved tools with `ChatClient`.
- Manage the connection lifecycle: opening the stream, obtaining the POST endpoint, `initialize`, discovering capabilities, calling tools, handling disconnects, and cleaning up resources.
- Diagnose path, session, proxy buffering, timeout, authorization, and stateful tool retry errors.
- Build a compatibility test matrix and a migration plan to **Streamable HTTP** once both sides are ready.

**Context:** Spring AI connects AI applications to **tools, resources, and prompts** via the Model Context Protocol (MCP). The transport carries those protocol messages; it **does not** decide which tools are permitted or which resources a user may read. Connecting successfully over HTTP+SSE does not bypass authentication, authorization, or business-rule checks.

> **Version boundaries:** starter names, properties, and Java transport APIs depend on the Spring AI/MCP Java SDK version. This lesson provides illustrative configurations and snippets for versions that support legacy SSE; verify against your project's release. Do not assume the latest Spring AI release still retains this transport, do not assume legacy endpoints are Streamable HTTP defaults, and do not treat dates inside protocol examples as the latest version.

## 1. Identifying legacy HTTP+SSE accurately

**Legacy HTTP+SSE** (often called **legacy SSE transport**, or simply **SSE**) is an asymmetric two-channel model:

- **Server → Client:** a long-lived **HTTP GET** connection is opened to an **SSE endpoint**, commonly `/sse`. The server pushes Server-Sent Events (`Content-Type: text/event-stream`).
- **Client → Server:** the MCP Client sends **JSON-RPC** messages via **HTTP POST** to a **message endpoint** announced by the server, commonly shaped like `/message?sessionId=...` or `/messages?sessionId=...` depending on the implementation.
- **JSON-RPC responses:** are normally sent by the server **back over the SSE stream**, rather than as a JSON body containing an `id` in the HTTP POST response itself.

This is a crucial distinction: **POST accepts the request and SSE delivers the response**, so a client that simply sends POST and waits for a JSON response body may hang or falsely conclude the call failed.

```mermaid
flowchart LR
    subgraph H["Host application: Spring AI"]
      U["User"] --> CHAT["ChatClient"]
      CHAT --> MC["MCP Client"]
    end
    subgraph S["Legacy MCP Server"]
      SSE["GET /sse<br/>SSE stream"]
      MSG["POST /message<br/>JSON-RPC inbox"]
      CORE["MCP Server<br/>tools/resources/prompts"]
      MSG --> CORE
      CORE --> SSE
    end
    MC -->|"1. Open GET /sse"| SSE
    SSE -->|"2. event: endpoint<br/>data: POST URL"| MC
    MC -->|"3. POST JSON-RPC"| MSG
    SSE -->|"4. event: message<br/>data: JSON-RPC"| MC
```

### SSE is a stream format, not the name of every transport using SSE

Distinguish clearly:

| Criterion | **Legacy** HTTP+SSE | **Streamable HTTP** |
| --- | --- | --- |
| Starting point | Client sends **GET** to an SSE endpoint, typically `/sse`. | Client can start with **POST** `initialize` to an MCP endpoint, typically `/mcp`. |
| Where JSON-RPC is sent | Server announces the POST endpoint via **`event: endpoint`**. | JSON-RPC POSTs go to the configured **MCP endpoint**; no waiting for an `endpoint` event. |
| Server → client channel | A dedicated SSE stream, typically kept open for the session. | Can return **JSON** or **SSE** on POST; optional GET SSE if supported by the server. |
| POST response | Usually an HTTP acknowledgement, while the JSON-RPC response travels over SSE. | POST can return the JSON-RPC response in a JSON body or over SSE depending on the message. |
| Session | Legacy implementations typically use `sessionId` in the message endpoint URL. | Server may use `Mcp-Session-Id` per the newer transport contract. |
| `Accept` header | GET SSE requires `text/event-stream`; POST sends a JSON body. | Streamable HTTP POST needs to advertise acceptance of **`application/json` and `text/event-stream`**. |
| Direction | Maintained while legacy systems still depend on it. | Preferred for new systems when client/server versions support it. |

Do not equate **`text/event-stream`** in an HTTP response with **legacy HTTP+SSE**. To identify the transport, look at **the connection setup sequence and message routing**, not just a MIME type.

## 2. The characteristic handshake sequence of legacy SSE

In a typical legacy SSE model, the client **cannot send initialize** until it learns the message endpoint provided by the server.

### 2.1. Opening the SSE stream

The client opens:

```http
GET /sse HTTP/1.1
Host: localhost:8080
Accept: text/event-stream
```

If the endpoint and access permissions are valid, the server responds:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Connection: keep-alive

event: endpoint
data: /message?sessionId=example-session-123

```

`example-session-123` is only an illustrative ID. The URL in the `data:` field may be a relative path or an absolute URL depending on the server and SDK. **The client must not infer from `/sse` that the POST endpoint is always `/message`.** It must use the endpoint provided, while **constraining target URLs to trusted server origins** per security policy.

An `event: endpoint` is not the response to `initialize`. It only supplies the address where the client should send subsequent JSON-RPC messages.

### 2.2. Sending initialize over the POST endpoint

After receiving and validating the endpoint, the client POSTs:

```http
POST /message?sessionId=example-session-123 HTTP/1.1
Host: localhost:8080
Content-Type: application/json

{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"legacy-sse-lab","version":"1.0"}}}
```

The date `2024-11-05` here is **an illustrative `protocolVersion` value from the older protocol generation**, not a default recommendation or the latest version. Always use the version negotiated and supported by both client and server.

The POST may be acknowledged by the HTTP server with `202 Accepted` **without containing a JSON-RPC response**. The server sends the JSON-RPC response over the open SSE stream:

```text
event: message
data: {"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2024-11-05","capabilities":{"tools":{}},"serverInfo":{"name":"legacy-stock-server","version":"1.0"}}}

```

The client matches `id: 1` on the SSE event to the POST request with `id: 1`. This handles **asynchronous responses across two HTTP channels**; you cannot rely solely on the POST HTTP status to conclude `initialize` succeeded.

### 2.3. Completing initialize and discovering capabilities

After receiving a valid initialize response, the client sends the notification:

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

This notification is sent via **POST to the message endpoint**. Once initialization lifecycle completes, the client can call `tools/list`, `resources/list`, `resources/templates/list`, `prompts/list`, or other operations **if the server declared supporting capabilities**.

```mermaid
sequenceDiagram
    participant H as Host / Spring AI
    participant C as Legacy SSE MCP Client
    participant E as GET /sse
    participant P as POST message endpoint
    participant S as MCP Server
    H->>C: Open connection
    C->>E: GET Accept: text/event-stream
    E-->>C: event: endpoint (POST URL)
    C->>C: Validate URL and bind session
    C->>P: POST initialize (id=1)
    P->>S: Forward JSON-RPC
    P-->>C: HTTP 202 or acknowledgement
    S-->>E: JSON-RPC initialize result
    E-->>C: event: message (id=1)
    C->>P: POST notifications/initialized
    C->>P: POST tools/list (id=2)
    S-->>E: JSON-RPC tools/list result
    E-->>C: event: message (id=2)
    H->>C: Call lookup_stock
    C->>P: POST tools/call (id=3)
    S-->>E: JSON-RPC tool result
    E-->>C: event: message (id=3)
    C-->>H: Tool result
```

The diagram illustrates a typical legacy SSE lifecycle. Exact HTTP acknowledgement codes, SSE flush strategies, and timeout handling depend on the server/SDK; **the invariant to test is that the POST channel sends JSON-RPC and the SSE channel receives JSON-RPC from the server**.

## 3. Reading the two key SSE event types properly

Server-Sent Events use text lines, separating events with **blank lines**. In legacy MCP SSE operations, two event names are particularly important.

| SSE event | `data:` content | Meaning |
| --- | --- | --- |
| **`endpoint`** | URL or path used to POST JSON-RPC. | Client records the message endpoint address for the connection session. |
| **`message`** | Serialized JSON-RPC message. | Client parses JSON-RPC and dispatches by `id` or notification type. |

Example of two consecutive events:

```text
event: endpoint
data: /message?sessionId=example-session-123

event: message
data: {"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

```

**Do not parse the entire SSE response as a single JSON object**; use an SSE parser according to SSE framing, then parse JSON inside the payload of `message`. An SSE event can span multiple `data:` lines under general SSE rules; use a dedicated client/transport rather than splitting strings with a naive regex.

### Why must the SSE stream stay open?

The `GET /sse` stream is the channel for receiving responses and notifications from the server. If you close the GET stream right after receiving the `endpoint` event and only continue sending POSTs, the client will never receive JSON-RPC results.

Therefore, the client lifecycle must manage **two active channels together**:

1. **Receive stream:** the SSE connection and parser, whose connection health must be monitored.
2. **Send channel:** HTTP client POSTs to the message endpoint, capable of sending multiple JSON-RPC requests for the same session.

The number of underlying TCP connections is managed by the HTTP client and server; "two channels" refers to **communication roles**, not a promise of two fixed physical sockets.

### What not to infer from the `endpoint` event

- Do not assume the POST endpoint always has the same path on every server.
- Do not treat the session ID in the URL as proof of user authentication.
- Do not automatically forward tokens to a different hostname returned by an untrusted server.
- Do not switch to Streamable HTTP simply because the server exposes a `/mcp` route elsewhere.
- Do not assume the URL lives forever; the endpoint may be bound to a specific SSE session.

## 4. Configuring Spring AI MCP Client when a legacy server is required

Spring AI supports MCP Client so host applications can connect to MCP Servers and use exposed tools. In Spring AI branches that still support **legacy SSE**, auto-configuration can declare a connection like:

```yaml
spring:
  ai:
    mcp:
      client:
        sse:
          connections:
            legacy-stock:
              url: http://localhost:8080
```

Configuration meaning:

- `legacy-stock` is the **logical name** of an MCP Server the host needs to connect to.
- `url` is the **base server** address in this illustrative configuration. Some client/transport versions provide a separate property for the SSE endpoint or default to opening `/sse` from the base URL; other versions require a specific URL/path.
- The matching MCP Client starter and SSE transport must be present in your dependencies. **Adding YAML alone does not guarantee connectivity** if the Spring AI/MCP SDK version no longer supports this transport type.
- When applying it, inspect which path the actual GET request hits and which POST endpoint the legacy server announces; do not edit URLs by guesswork.

**Important:** this is **host/client-side** configuration, not configuration for an MCP Server. Do not confuse `spring.ai.mcp.client.sse` with Streamable HTTP server configuration or STDIO server configuration.

### Dependencies and compatibility

A Spring AI application requires compatible Spring Boot and **MCP Client starter** versions. Depending on the release, the starter may belong to the `spring-ai-starter-mcp-client` family and use the underlying transport from the MCP Java SDK. Do not mix a configuration snippet from an older Spring AI version with a newer BOM and SDK without verifying it.

Before choosing dependencies, verify:

1. Whether the Spring AI release you use **still includes legacy SSE auto-configuration**.
2. Whether the Java transport invoked by the starter **understands the `endpoint` event**.
3. Which MCP protocol version the legacy server uses and whether it actually responds to initialize.
4. Where SSE path options, base URL, HTTP headers, HTTP client customization, timeouts, and authentication can be configured.
5. What restart/reconnect policy the host can apply without creating infinite retry storms.

If a newer release no longer supports the transport, **maintain a compatible adapter/client within a controlled operational scope** or upgrade the server; do not try sending Streamable HTTP requests to a legacy SSE endpoint and blame the tools for the failure.

### Java pattern according to MCP Client architecture

Some MCP Java SDK lines provide a dedicated HTTP SSE client transport, often named similarly to `HttpClientSseClientTransport`. The following example shows only the **conceptual API sequence**; builder signatures, client types, and close methods must be confirmed against your actual SDK version.

```java
// ARCHITECTURAL PSEUDOCODE - not guaranteed to compile across all SDKs.
//
// var transport = HttpClientSseClientTransport.builder(baseUrl)
//         .sseEndpoint("/sse") // if the SDK version allows path configuration
//         .build();
//
// var client = McpClient.async(transport)
//         .clientInfo("spring-ai-host", "1.0")
//         .build();
//
// try {
//     var initializeResult = client.initialize().block();
//     // Inspect server capabilities after initialize.
//     var toolsResult = client.listTools().block();
//     // Only pass host-approved tools to ChatClient.
// } finally {
//     // Close client and transport per the SDK version's API.
// }
```

If your project uses **Spring AI auto-configuration**, prefer using the lifecycle and beans created by the starter rather than simultaneously instantiating a second SDK client for the same connection. The point of this example is to separate **the transport responsible for GET/POST SSE** from **the MCP Client responsible for initialize and MCP calls**.

## 5. Integrating legacy server tools with ChatClient

A legacy server can still expose `tools/list` and respond to `tools/call` under the MCP contract supported by that version. Spring AI MCP Client can adapt compatible tools into callbacks for `ChatClient`, depending on the starter/SDK used.

Data flow:

```mermaid
flowchart LR
    U["User question"] --> C["Spring AI ChatClient"]
    C --> MODEL["LLM proposes tool"]
    MODEL --> HOST["Host checks permitted tools"]
    HOST --> MCP["Legacy SSE MCP Client"]
    MCP -->|"POST tools/call"| SRV["Legacy MCP Server"]
    SRV -->|"SSE event: message"| MCP
    MCP --> HOST
    HOST --> C
```

For example, the host asks "How many units of `BOOK-01` are in stock?". The server exposes the `lookup_stock` tool whose input schema requires `sku`. The host can supply approved callbacks to `ChatClient`:

```java
// INTEGRATION POINT PATTERN: approvedMcpTools are callbacks
// retrieved and filtered via a compatible MCP Client starter.
ChatClient chatClient = chatClientBuilder
        .defaultToolCallbacks(approvedMcpTools)
        .build();

String answer = chatClient.prompt()
        .user("Check inventory for SKU BOOK-01")
        .call()
        .content();
```

The snippet above **does not create the SSE connection itself** and does not show how `approvedMcpTools` is obtained in every release; it only shows the **integration point between the host and MCP tools**. Before testing `ChatClient`, use an MCP Client/Inspector directly to confirm `initialize`, `tools/list`, and `tools/call` already work.

Distinguish clearly:

- **Server exposes a tool:** name, description, and schema appear in `tools/list`.
- **Host permits a tool:** which callbacks a user/chat session may access.
- **Server authorizes the action:** permission checks on resources, tenants, and business operations.

A tool exposed by a legacy server is not automatically safe to enable for every LLM. When connecting legacy sources into a modern system, review permissions and input schemas strictly rather than merely checking that the endpoint responds.

## 6. Managing the lifecycle of a legacy SSE MCP Client

An MCP Client does more than issue a one-off HTTP request. It must manage **the MCP session and transport connection state** throughout the time the host uses its tools.

### Operational states to track

```mermaid
stateDiagram-v2
    [*] --> Configured
    Configured --> Connecting: GET /sse
    Connecting --> EndpointKnown: receive endpoint event
    EndpointKnown --> Initializing: POST initialize
    Initializing --> Ready: initialize result + initialized
    Ready --> Ready: tools/list, tools/call...
    Ready --> Disconnected: SSE lost / HTTP error
    Connecting --> Failed: GET failed
    Initializing --> Failed: timeout / protocol error
    Disconnected --> Connecting: bounded retry
    Failed --> Connecting: retry once root cause recovers
    Ready --> Closing: application shutdown
    Disconnected --> Closing: application shutdown
    Failed --> Closing: application shutdown
    Closing --> [*]
```

These states represent a **recommended orchestration model**, not official enum names in the MCP SDK.

### Startup

- Read configuration for server URL, TLS, timeouts, credentials, and the allowed server list.
- Open the GET SSE stream; verify HTTP status and `Content-Type: text/event-stream`.
- Wait for a valid `endpoint` event within a bounded timeout; verify the URL stays within trusted server bounds.
- Send `initialize` via POST; wait for the JSON-RPC response over SSE, and verify `protocolVersion` and capabilities.
- Send `notifications/initialized` per the negotiated MCP lifecycle.
- Only once the connection is ready should the host advertise compatible tools/resources/prompts for tasks.

**GET SSE timeouts differ from regular HTTP response read timeouts:** the stream may stay open for a long time without terminating its body. If the HTTP client enforces a short total timeout on the entire GET stream, connections will be severed even when the server is healthy. Configure appropriate **connect timeouts**, **heartbeat/idle/read timeouts**, and **per-call timeouts**.

### Serving requests

The client sends each JSON-RPC request via POST, remembers its `id`, and waits for the result with the matching `id` to arrive on SSE. With concurrent requests, correlate responses strictly by `id`, never relying on response arrival order.

The HTTP response to a POST only indicates **to what extent the HTTP endpoint accepted the message**; it does not prove the handler has completed. A `202 Accepted` with no JSON body can be completely valid behavior.

### Shutdown

When the host application stops or drops a connection:

- Stop accepting new MCP requests.
- Drain or cancel pending requests according to policy.
- Close the MCP Client/transport using the SDK API to release the SSE stream and HTTP connections.
- Clean up host callbacks/registries bound to the old session if no longer valid.
- Avoid retaining tokens, session IDs, or handler references from the terminated connection.

Do not invent a JSON-RPC method named `shutdown` if the SDK/protocol version does not define one. **Transport closure and server lifecycle** must follow SDK APIs and the version contract.

## 7. Disconnects, reconnection, and safe retries

An MCP Client using legacy SSE depends on **a continuous receive stream**. When that stream breaks, assume the session state **may have changed**.

### Do not keep the old message endpoint unconditionally

If a new GET SSE connection returns:

```text
event: endpoint
data: /message?sessionId=new-session-456

```

then the old POST URL containing `sessionId=example-session-123` is not guaranteed to remain valid. Depending on the implementation, the old session may have been evicted, lost its registered handlers, or detached from the new stream.

A conservative strategy:

1. Mark the current client as **not ready**.
2. Stop allowing new calls over the old session and track pending requests.
3. Close or abort the broken connection via the SDK API.
4. Attempt reconnection using **exponential backoff with jitter and a retry cap**, avoiding reconnect storms.
5. Receive the new `endpoint` event and **reinitialize MCP if the session changed**.
6. Refresh capabilities and required tool/resource/prompt catalogs before the host resumes calls.
7. Only retry business calls after evaluating **idempotency** or verifying execution status.

There is no **universal, guaranteed full-message replay mechanism** across all legacy SSE servers. SSE includes `id`/`Last-Event-ID` in the general spec, but **do not assume older MCP SDKs and servers support request recovery via that mechanism**.

### Why must write tools never be retried blindly?

Consider this scenario:

- The client POSTs `tools/call` for `reserve_stock`.
- The server commits the stock reservation.
- The SSE stream drops before the JSON-RPC result reaches the client.
- The host sees a timeout and re-POSTs the exact same request.

The consequence can be **double-reserving stock**. This is a response-delivery issue across two channels, not evidence that the operation never ran.

For read-only tools, bounded retries may be appropriate; for write tools, use idempotency keys, transactions, or state-query APIs, and report an "unknown/unconfirmed" status to the user when evidence is missing. Never let the LLM claim an action succeeded without a reliable result.

### Monitoring connection health

Signals worth measuring:

| Metric | Meaning |
| --- | --- |
| Time to open GET SSE and receive `endpoint`. | Detects route/transport issues early. |
| Time from `initialize` to result. | Separates startup latency from tool execution latency. |
| SSE disconnect and reconnect rate. | Stability of the receive path. |
| In-flight pending JSON-RPC requests. | Detects hangs or channel congestion. |
| POST acknowledgement latency. | Detects delivery issues to the message endpoint. |
| Time from POST to SSE result. | End-to-end business MCP processing latency. |
| 401/403/404/405/5xx rates. | Auth, session, routing, method, and upstream errors. |
| `id` correlation or SSE parse errors. | Framing or session inconsistencies. |

Never log raw session URLs containing tokens, cookies, private data payloads, or full `tools/call` payloads with sensitive details. Use correlation IDs and mask sensitive fields.

## 8. Testing with curl to understand the legacy flow

**`curl` is useful for inspecting headers and SSE events, but it does not replace a full MCP Client**. Manual testing requires keeping one terminal open to receive events while sending POSTs from another terminal.

### 8.1. Terminal A: open the stream

```bash
curl -i -N \
  -H "Accept: text/event-stream" \
  "http://localhost:8080/sse"
```

`-i` shows headers, `-N` disables curl buffering. Look for a `200 OK` response with `Content-Type: text/event-stream`, followed by an event like:

```text
event: endpoint
data: /message?sessionId=example-session-123

```

If the response is 404, first verify the server has enabled the **legacy SSE endpoint** and that the URL/path are right. Do not randomly switch to `/mcp` and assume you connected using the same transport.

### 8.2. Terminal B: POST initialize

Use the **actual endpoint and session ID** received from Terminal A. The following example uses an illustrative value only to show syntax:

```bash
curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2024-11-05","capabilities":{},"clientInfo":{"name":"manual-curl-client","version":"1.0"}}}'
```

If Terminal B receives HTTP 202 with an empty body, **switch back to Terminal A** to look for `event: message` containing the JSON-RPC response with `id:1`. A 202 does not mean initialize succeeded; you must see the matching request ID result on SSE.

Next, POST `notifications/initialized` and `tools/list` (according to server capabilities and proper order):

```bash
curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","method":"notifications/initialized"}'

curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'
```

The tool list result will appear in Terminal A's SSE stream. If the server enforces authentication, supply appropriate headers/cookies **for both GET SSE and POST message** per policy, not only one direction.

### 8.3. POST tools/call

Suppose `tools/list` returned the `lookup_stock` tool:

```bash
curl -i \
  -X POST "http://localhost:8080/message?sessionId=example-session-123" \
  -H "Content-Type: application/json" \
  --data-binary '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"lookup_stock","arguments":{"sku":"BOOK-01"}}}'
```

On success, SSE may emit:

```text
event: message
data: {"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"BOOK-01 has 12 items in stock"}],"isError":false}}

```

This is an **illustrative** response. The tool may return structured results or errors depending on the version. Match on `id=3`, rather than treating the POST's 202 line as business output.

### 8.4. Limitations of manual testing

- `curl` does not manage the full MCP Client state machine.
- Once the GET command exits, the POST session may become invalid.
- Manually pasting session IDs into a terminal risks exposing IDs in shell history/logs; never do this with production secrets.
- If the server requires tokens, Origin, or other headers, unauthenticated examples must be adapted accordingly.
- This example assumes the server supports an older protocol generation. Do not test with an incompatible protocol version and conclude the server is "broken."

For regression testing, use an SDK client **with legacy SSE support** that exercises both receiving the `endpoint` event and dispatching JSON-RPC results.

## 9. Security: two URLs and a session do not grant permissions by themselves

Legacy SSE separates the receive connection from the send connection. This creates clear points that require protection:

### Authenticate both directions

- **GET SSE** must restrict which clients may open streams and receive server-sent data.
- **POST message** must verify auth and bind it to the **right session and principal**.
- Tokens or session IDs should be treated as sensitive; avoid storing them in raw access logs whenever possible.
- Every tool must check operation permissions and data scope on the **server/service**.

A `sessionId` in a query string is only a transport session identifier. **It does not replace authentication**, especially when URLs can appear in proxy logs, browsers, telemetry systems, or leak accidentally.

### Validating URLs received from the endpoint event

The client receives a URL via a server-supplied message. If the client blindly joins an arbitrary path and POSTs credentials to another address, it creates a risk of token theft or leaking sensitive data externally.

You should:

- Only connect to **configured, trusted base URLs/MCP Servers**.
- Upon receiving the `endpoint` event, only accept paths/URLs within the defined origin and policy; validate scheme, host, and port.
- Never forward the `Authorization` header to arbitrary cross-origin URLs.
- Prevent DNS rebinding or redirection to unapproved internal networks or metadata services.
- Use HTTPS across untrusted networks; `http://localhost` is only suitable for local labs or policy-secured environments.

### CORS, Origin, and reverse proxies

For browser-based clients, CORS may need configuration for both GET SSE and POST JSON, including preflight requests. However, **CORS is not authentication**. The server also needs an appropriate Origin policy, especially when bound to localhost to mitigate DNS rebinding risks.

For reverse proxies:

- Ensure `/sse` and the message endpoint route to the **same session-management system**.
- If multiple server instances exist, configure sticky routing or a shared session registry; otherwise, a POST may hit an instance unaware of the session created during GET.
- Preserve `Content-Type: text/event-stream` and **disable SSE buffering**.
- Do not override SSE responses to `Content-Type: application/json`.
- Tune idle timeouts, keepalives, and concurrent stream limits carefully.
- Verify authentication is preserved on both GET and POST across gateway rewrites.

Do not loosen permissions on a legacy MCP Server merely to silence client errors: if the server handles sensitive data, harden protections before wiring it into modern host applications.

## 10. Diagnosing errors from observed symptoms

| Symptom | Likely cause | How to check |
| --- | --- | --- |
| GET `/sse` returns **404**. | Wrong path, proxy rewrite issue, or server only supports Streamable HTTP. | Verify actual server transport and endpoint. |
| GET `/sse` returns **405**. | Route does not support GET; client hit wrong endpoint. | Check method/route; do not assume every SSE on `/mcp` is legacy. |
| GET returns 200 but `Content-Type` is not `text/event-stream`. | Proxy altered header, or returning HTML/login/REST response. | Inspect response headers/body and auth redirects. |
| GET opens stream but no `endpoint` event arrives. | Server handshake incomplete, SSE parser stuck, or proxy buffering. | Enable `-N`, inspect server logs, timeouts, and proxy buffering. |
| POST to `/message` returns **404**. | Wrong POST path, wrong session, or expired session. | Use actual URL from `endpoint` event; check instance/session routing. |
| POST returns **202** but caller times out. | Client expects JSON in POST instead of reading SSE; or handler/SSE failed. | Watch SSE `message` events with matching `id`. |
| `tools/list` gets no response. | Initialize incomplete, SSE dropped, or request sent to wrong session. | Check event ordering and connection state. |
| `tools/list` returns an empty list. | Server exposes no tools or permissions/catalog differ from expected. | Check capabilities, tool registration, and permissions. |
| HTTP **401/403**. | Missing/expired auth, rejected scope or Origin. | Check both GET and POST; do not use session ID instead of auth. |
| SSE data arrives all in one chunk when server finishes. | Buffering in proxy or HTTP client. | Disable buffering; inspect flushing and per-event timing. |
| Connections drop repeatedly after a fixed interval. | Mismatched idle timeout or keepalive/heartbeat. | Compare proxy, client, and server timeouts. |
| Concurrent requests mix up results. | Client correlates by arrival order instead of `id`, or sessions mixed. | Verify correlation ID and isolate sessions per client. |
| Reconnect succeeds but tools start failing. | Client reuses stale POST endpoint or capabilities. | Refresh endpoint and re-run initialize/catalog for the new session. |
| Write call duplicated after SSE loss. | Non-idempotent retry. | Use state check/idempotency before retrying. |

**Layer-by-layer analysis:** if GET cannot open SSE, the error is in transport/HTTP. If `endpoint` arrived but POST does not reach the route, the error is in message delivery/session routing. If `tools/list` works but `tools/call` reports invalid parameters, the error is in the tool contract. If the tool matches the schema but is denied permission, the error is authorization; do not weaken transport controls to bypass policy.

### HTTP status is not the business outcome

A legacy system may return `202 Accepted` for a POST. That is an **HTTP acknowledgement**, not the result of `tools/call`. In all error reports and telemetry, separate:

1. Was the HTTP request received?
2. Did the server dispatch the JSON-RPC request?
3. Did the SSE result return with the matching `id`?
4. Did the tool succeed or report failure via `isError`/JSON-RPC error?
5. What side effects occurred in the business system before the timeout?

Separating these layers avoids both false failure reports and re-executing operations that already succeeded.

## 11. Compatibility test matrix for legacy HTTP+SSE

A thorough test suite must cover the **two-channel path**, **MCP lifecycle**, **tool results**, and **session/disconnect scenarios**. Unit-testing a Java service alone does not prove legacy SSE transport works.

| Case | Trigger | Expected result |
| --- | --- | --- |
| Open SSE stream | GET `/sse` with Accept SSE. | HTTP 200, SSE Content-Type, stream stays open. |
| Receive endpoint event | Server emits `event: endpoint`. | Client parses and accepts POST URL within trusted bounds. |
| Malicious/invalid endpoint URL | Server attempts to supply cross-origin URL. | Client rejects or enforces policy; never leaks token to unknown origin. |
| Initialize succeeds | POST initialize then read SSE. | Receives matching result by `id`; valid capabilities/protocolVersion. |
| Initialize protocol mismatch | Client/server share no supported version. | Clear compatibility error; client not marked Ready. |
| Initialized notification | POST notification after initialize. | Server accepts notification; empty HTTP ack allowed. |
| Tool discovery | POST `tools/list`. | SSE returns catalog and expected tool schemas. |
| Call read tool | `tools/call` for `lookup_stock`. | SSE returns result matching `id` and permissions. |
| Concurrent calls | Two requests with different `id`s. | Client matches results by `id`, independent of arrival order. |
| Unauthorized tool | SKU/tenant outside caller's scope. | Denied by service; no data leaked. |
| Wrong session on POST | Send POST with expired ID. | Reports session error; never dispatches tool to another session. |
| GET stream severed | Network drop / kill SSE connection. | Client marks disconnected and stops accepting new calls silently. |
| Reconnect | Open new SSE and receive new endpoint. | Client refreshes session and reinitializes as needed. |
| POST accepted but SSE lost | Simulate lost response after write tool. | No blind retry; checks state/idempotency. |
| Reverse proxy buffering | Proxy buffers SSE frames. | Detected via delay between server emission and client receipt. |
| Custom legacy path | Server announces `/messages` instead of `/message`. | Client uses URL from event rather than hardcoding path. |
| Auth on both endpoints | GET or POST missing/invalid token. | Blocked properly on each channel; no session/data leakage. |
| Pointing at newer server | Server only supports Streamable HTTP `POST /mcp`. | Legacy SSE client reports incompatibility; never treats `/mcp` as `/sse`. |

### Behavioral test scenario

```text
Given: A Spring AI MCP Client compatible with legacy HTTP+SSE
And:   A legacy MCP Server exposing GET /sse and a POST message endpoint

When:  the client opens GET SSE
Then:  it receives an endpoint event and records the JSON-RPC POST URL

When:  the client POSTs initialize to the received URL
Then:  the JSON-RPC result appears on the SSE stream
And:   the client completes notifications/initialized

When:  the client POSTs tools/list
Then:  an SSE message event contains the tool list and schemas

When:  the client POSTs tools/call id=17
Then:  the SSE event matching id=17 is correlated properly
And:   the host exposes only approved tools

When:  the SSE stream drops during a write tool
Then:  the client does not claim the operation succeeded or failed
And:   does not blindly retry without duplicate-prevention checks
```

Run at least one real integration test using an **MCP Client configured for legacy SSE transport**. Running tests only with a Streamable HTTP client is insufficient because it does not exercise the `endpoint` event or the split POST/SSE flow.

## 12. When to keep supporting vs. when to migrate to Streamable HTTP?

Keep legacy HTTP+SSE **conditionally** when external servers, deployed apps, or operational workflows cannot yet upgrade. That is very different from choosing legacy SSE for a brand-new project.

### Controlled migration plan

```mermaid
flowchart TD
    A["Inventory legacy SSE servers/clients"] --> B["Identify MCP version, auth, tools, resources, prompts"]
    B --> C{"Do both server and client support Streamable HTTP?"}
    C -->|Not yet| D["Keep bounded legacy SSE adapter<br/>security patches, timeouts, error metrics"]
    D --> B
    C -->|Yes| E["Trial Streamable HTTP in parallel environment"]
    E --> F["Compare initialize, tools/list,<br/>tools/call, resources, prompts"]
    F --> G["Migrate client groups gradually,<br/>monitor results and errors"]
    G --> H["Retire legacy SSE endpoints on schedule"]
```

Key steps:

1. **Inventory:** identify which clients call `GET /sse`, which POST endpoints are exposed, and which MCP/SDK versions are pinned.
2. **Harden before migrating:** verify auth/Origin, TLS, session binding, timeouts, and tool permissions on the running system.
3. **Stand up the new path:** deploy an independent Streamable HTTP endpoint (e.g., `/mcp`) with supporting server/SDK versions; do not assume both transports are enabled simultaneously without explicit configuration.
4. **Test contract parity:** compare `tools/list`, `inputSchema`, `tools/call`, resources/prompts, and business errors between both paths, not just HTTP 200.
5. **Migrate clients:** switch transport configuration to Streamable HTTP group by host group; never point an old SSE client at the new endpoint.
6. **Keep observing:** measure failed session rates, latency, tool outcomes, timeouts, and duplicate actions.
7. **Retire the legacy path:** once no dependencies remain, shut down `/sse`/message endpoints according to notice and operational schedule.

You may need **dual transport** during a transition window, but the two transports do not share sessions with one another. Even when exposing the same tool, each client must initialize its own transport and obey its own endpoint and session rules.

### Signs you should not prolong legacy SSE

- The legacy SDK is unmaintained or fails security requirements.
- Proxies/infrastructure frequently drop streams and timeouts/buffering cannot be tuned.
- Session binding is unsafe, hard to authorize, or hard to observe.
- Long-lived SSE connection counts exceed infrastructure capacity.
- Newer servers only support Streamable HTTP, and maintaining the legacy adapter causes more errors.
- Critical write tools face duplication risks that the legacy stack cannot mitigate.

When immediate migration is impossible, isolate the connection in a dedicated adapter or client with least privilege and a clear retirement plan.

## 13. Hands-on exercise

You operate a Spring AI host using `ChatClient` to support order lookups. A partner's legacy MCP Server only opens `GET /events` and emits:

```text
event: endpoint
data: /rpc/messages?sessionId=legacy-789

```

The server also supports a `get_order_status` tool taking `orderId`. However, after deploying behind a reverse proxy, four symptoms appear:

1. The client always POSTs to `/message` and receives 404.
2. After fixing the URL, POST returns 202, yet the application waits for JSON in the POST response and times out.
3. When keeping the SSE connection open for a long time, the proxy disconnects after a period with no events.
4. A `mark_order_dispatched` tool ran, but the SSE result was lost; the host retried and changed the state a second time.

**Tasks:**

- Diagram the two GET and POST channels of the legacy transport, showing why both `/events` and `/rpc/messages` must be routed properly by the proxy.
- Explain how to extract the actual POST endpoint from `event: endpoint` and validate target URLs safely.
- Describe how the client receives JSON-RPC responses from `event: message` and correlates `id` properly.
- Propose timeout/buffering/reconnect settings and explain how to establish a new session after reconnecting.
- Design an idempotency mechanism or status check before retrying `mark_order_dispatched`.
- Outline a parallel rollout path to test Streamable HTTP while ensuring both client and server support it and preserving permissions and tool contracts.
- List at least five regression test cases before promoting the new configuration to operations.

**Acceptance criteria:** distinguishes legacy transport from Streamable HTTP, does not hardcode a POST endpoint contradicting the server's `endpoint` event, does not treat HTTP 202 as a JSON-RPC result, governs sessions/credentials properly, and does not blindly retry write tools.

## Key takeaway

**MCP's legacy HTTP+SSE has two directions: GET an SSE stream to receive `endpoint` and `message` events; POST JSON-RPC messages to the message URL announced by the server.** The client must keep the SSE stream open, correlate responses by JSON-RPC `id`, complete `initialize`, and only then use supported tools/resources/prompts. With Spring AI, use a version-compatible transport/starter and keep access permissions and client lifecycles explicit; a `202 Accepted` on POST never replaces the result delivered over SSE. Retain the legacy transport only while systems still depend on it, test thoroughly, secure both endpoints, and migrate to **Streamable HTTP** once a verified compatible path is ready.

# Connecting to a Streamable HTTP server with the proper endpoint

In the **SPRING_AI_MCP** module, Spring AI helps AI applications access tools, resources, and prompts through the **Model Context Protocol (MCP)**. An MCP Client can discover a Server's tools and expose the appropriate ones to `ChatClient`, but that only happens when the Client connects over the right **transport**, to the right **endpoint**, completes `initialize`, and maintains the session per contract.

This lesson belongs to the chapter **Building an MCP Client and Managing Its Lifecycle**. Its focus is connecting an MCP Client to an **MCP Server over Streamable HTTP**, avoiding confusing a web page or health check URL with the MCP endpoint, avoiding connecting with legacy HTTP+SSE by mistake, and properly handling authentication, sessions, optional SSE streams, timeouts, reconnection, and closing the Client.

> **Version convention:** protocol examples use `protocolVersion: "2025-03-26"` to illustrate Streamable HTTP. In practice, you must choose an MCP version supported by **both** the MCP Java SDK and the Server; required headers, session management, and Spring AI Starter APIs may differ across versions. Paths such as `/mcp` and port `8080` below are **lab assumptions**, not guaranteed defaults of every Starter.

## 1. Objectives to achieve

After this lesson, learners will be able to:

1. Identify the **full MCP endpoint address** from Server/gateway configuration, rather than inferring it solely from hostname or port.
2. Distinguish **Streamable HTTP** from **legacy HTTP+SSE** and avoid using the wrong MCP Client type.
3. Perform or observe the `initialize` handshake, `notifications/initialized`, and inspect `capabilities`.
4. Understand how the Client sends JSON-RPC over HTTP POST, receives JSON or SSE responses, and handles GET SSE when supported by the Server.
5. Use session ID, protocol version, and authentication consistently with the **negotiated session**.
6. Wire the MCP Client to Spring AI `ChatClient` and verify that tools are adapted and actually invoked.
7. Diagnose endpoint errors, wrong paths, reverse proxies, TLS, HTTP statuses, expired sessions, protocol errors, and business tool errors.
8. Close connections, clean up resources, and reconnect without causing duplicate side effects.

The running example is a simulated business MCP Server `orders-mcp` exposing `lookup_order_status`, a shipping policy resource, and the `delivery_update` prompt. All order IDs, servers, tokens, and sample responses are **test data**.

## 2. Identifying the right endpoint type before configuring the Client

### 2.1. Do not confuse the base URL with the MCP endpoint

Suppose a Spring Boot MCP Server application is listening on `localhost:8080`. Multiple URLs belong to the same Server but serve different purposes:

| Address | Assumed role | Should it be used as the MCP endpoint? |
| --- | --- | --- |
| `http://localhost:8080` | Application origin/base URL | **Uncertain**; lacks MCP path info |
| `http://localhost:8080/actuator/health` | HTTP health check | **No**; does not handle MCP JSON-RPC |
| `http://localhost:8080/api/orders` | Business REST API | **No**; not an MCP transport |
| `http://localhost:8080/sse` | Legacy MCP transport SSE endpoint, if configured | **Do not use** for a Streamable HTTP Client |
| `http://localhost:8080/messages` | Legacy message-posting endpoint, if present | **Do not use** for a Streamable HTTP Client |
| `http://localhost:8080/mcp` | **Assuming** the Server registered the Streamable HTTP MCP endpoint here | **Yes**, after verifying actual config |

**The proper endpoint is the URL that the Server/transport actually registered to receive MCP messages.** Just because a URL returns HTTP `200` does not mean the MCP Client can successfully `initialize` against it.

When library documentation mentions "server URL", clarify whether it expects a **base URL** or a **full MCP URL**. One transport API may take a base URL plus a separate `/mcp` path option; another API takes the full URL. If you pass `http://localhost:8080/mcp` to a constructor that appends `/mcp` automatically, requests may go to the wrong path `/mcp/mcp`.

### 2.2. Checkpoints in the deployment environment

```mermaid
flowchart LR
    C["MCP Client<br/>Spring AI / Java SDK"] -->|POST /mcp| G["Gateway / Ingress<br/>TLS, auth, prefix"]
    G -->|Forward exact path| S["MCP Server<br/>Streamable HTTP handler"]
    S --> T["Tools · Resources · Prompts"]
    C -.->|Wrong /sse, /actuator/health| X["Not an MCP endpoint"]
```

Before configuring the Client, gather seven pieces of information:

1. **Scheme:** `http` for a local lab or `https` in appropriately secured environments.
2. **Host:** DNS/IP that is **actually reachable by the Client**, not only a host seen in Server logs.
3. **Port:** public port of the gateway or direct Server port.
4. **MCP Path:** the path published/configured by the server transport, e.g., `/mcp`.
5. **Reverse proxy base path:** whether the gateway adds a prefix like `/ai-tools` or strips prefixes.
6. **Authentication:** Bearer token, mTLS, or active policy; the Client must have permission both to reach the endpoint and to invoke tools.
7. **Versions:** supported Starter/SDK and MCP protocol version.

With Docker, `localhost` **inside the Client container** points to that container itself, not necessarily the MCP Server container or the host machine. In Kubernetes, use the appropriate service DNS or route. A Server bound to `127.0.0.1` is only reachable from that network namespace; changing the Client URL alone will not make the Server reachable over the network.

### 2.3. Example path behind a reverse proxy

Suppose an internal Server accepts `POST /mcp` at `http://orders-mcp:8080/mcp` and the gateway exposes:

```text
https://gateway.example.internal/ai-tools/orders/mcp
```

This is the URL an external Client needs to use **if the gateway routes and strips the prefix properly**. Do not assemble paths by guesswork:

```text
Client public URL:     /ai-tools/orders/mcp
Gateway route:        /ai-tools/orders/*  -> orders-mcp:8080/*
Upstream MCP URL:     /mcp
```

If the gateway **does not strip the prefix**, upstream may receive `/ai-tools/orders/mcp` and return `404`. If the SDK also appends `/mcp`, the result may become `/ai-tools/orders/mcp/mcp`. Observe the request path **actually arriving at the Server** before adjusting configuration.

## 3. How does Streamable HTTP differ from legacy HTTP+SSE?

Both transports use HTTP and can use Server-Sent Events (SSE), but **message flows differ**.

| Characteristic | Legacy HTTP+SSE | Streamable HTTP |
| --- | --- | --- |
| Common starting point | Client opens GET to the SSE endpoint | Client sends POST `initialize` to the MCP endpoint |
| Where Client sends JSON-RPC | Separate message endpoint announced over SSE in the legacy model | **POST to the MCP endpoint** |
| Where Server sends JSON-RPC responses | Over the open legacy SSE stream | HTTP JSON response or SSE response as appropriate |
| GET SSE | Core part of the legacy model | May be supported, **not required by default** |
| Session | Managed per version and legacy transport rules | May use `Mcp-Session-Id` depending on version/Server |
| Interoperability across transports | Not automatically compatible | Not automatically compatible |

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant L as Legacy HTTP+SSE Server
    participant N as Streamable HTTP Server
    rect rgb(245,245,245)
    Note over C,L: Legacy
    C->>L: GET /sse
    L-->>C: SSE endpoint: /messages?...
    C->>L: POST /messages (tools/list)
    L-->>C: Result via SSE stream
    end
    rect rgb(235,245,255)
    Note over C,N: Streamable HTTP
    C->>N: POST /mcp (initialize)
    N-->>C: JSON or SSE response
    C->>N: POST /mcp (tools/list)
    N-->>C: JSON or SSE response
    end
```

If the Client only supports HTTP+SSE and the Server only exposes Streamable HTTP, **merely changing the URL string is not enough**. You must choose the matching transport implementation, use a compatible SDK, or place the Server behind a tested adapter.

## 4. MCP Client connection sequence over Streamable HTTP

A session ready to invoke tools consists of: **transport initialization → initialize → initialized notification → capability/tool discovery → business call**.

```mermaid
sequenceDiagram
    participant App as Spring AI Host
    participant Client as MCP Client
    participant HTTP as HTTP MCP Transport
    participant Server as MCP Server
    App->>Client: Create client from verified endpoint/auth
    Client->>HTTP: initialize
    HTTP->>Server: POST /mcp (JSON-RPC initialize)
    Server-->>HTTP: result: protocolVersion + capabilities
    HTTP-->>Client: initialize result + session metadata if any
    Client->>HTTP: notifications/initialized
    HTTP->>Server: POST /mcp (notification)
    Client->>HTTP: tools/list
    HTTP->>Server: POST /mcp
    Server-->>HTTP: Tool list
    HTTP-->>Client: Tool metadata
    Client-->>App: Expose tools to host
    App->>Client: tools/call
    Client->>HTTP: POST /mcp
    HTTP->>Server: Execute tool after authorization check
    Server-->>HTTP: JSON-RPC result
    HTTP-->>Client: CallToolResult
    Client-->>App: Result
```

### Step 1 — Send initialize

Example raw HTTP request to a hypothetical MCP endpoint:

```http
POST /mcp HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/json, text/event-stream

{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": {
      "name": "orders-client-lab",
      "version": "1.0.0"
    }
  }
}
```

Key points:

- `Content-Type: application/json` describes the JSON-RPC body sent via POST.
- `Accept: application/json, text/event-stream` lets the Client receive responses in formats allowed by the transport.
- `protocolVersion` must be a version supported by the Client; the Server responds with the protocol version to use under negotiation rules.
- `clientInfo` identifies the Client application name and version; it is not an authentication credential.
- If the Server requires auth, include valid headers provided by the host layer; never embed real tokens in documentation, logs, or prompts.

### Step 2 — Read initialize result and capabilities

Illustrative response when the Server returns JSON:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Mcp-Session-Id: lab-session-opaque-123

{
  "jsonrpc": "2.0",
  "id": 1,
  "result": {
    "protocolVersion": "2025-03-26",
    "capabilities": {
      "tools": {},
      "resources": {},
      "prompts": {}
    },
    "serverInfo": {
      "name": "orders-mcp",
      "version": "1.0.0"
    }
  }
}
```

This is an **example**, not an executed transcript. `Mcp-Session-Id` is a header **conditional on the Server issuing a session**; not every initialize response includes this header.

The Client should record:

1. The `protocolVersion` returned by the Server and accepted by the Client.
2. Actual `capabilities`: whether tools/resources/prompts are present or only a subset.
3. The Session ID if issued, kept scoped to the auth context and never exposed publicly.
4. The endpoint and transport that connected successfully.

If the Server returns a version the Client **does not support**, the Client should not guess that all methods remain compatible. Handle it per the protocol version's negotiation rules or fail with diagnostics.

### Step 3 — Send `notifications/initialized`

After initialize completes, the Client sends the notification:

```json
{
  "jsonrpc": "2.0",
  "method": "notifications/initialized"
}
```

This is a JSON-RPC **notification without an `id`**. It is not treated as a request expecting a JSON-RPC response. When sent over Streamable HTTP, the Server may simply acknowledge at the HTTP level per the transport contract.

If the Server issued a session ID, subsequent requests must carry the appropriate session header. When the protocol version requires the `MCP-Protocol-Version` header, the Client sends the **negotiated value**, not an arbitrary constant copied from an example.

### Step 4 — Verify `tools/list` before LLM integration

Example request:

```http
POST /mcp HTTP/1.1
Host: localhost:8080
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: lab-session-opaque-123
MCP-Protocol-Version: 2025-03-26

{
  "jsonrpc": "2.0",
  "id": 2,
  "method": "tools/list",
  "params": {}
}
```

**Note:** the session/protocol headers in this sample illustrate the case where sessions and protocol headers are used. Do not send a fabricated session ID or add headers that the Server/version does not understand; let the MCP Java SDK transport generate and manage headers per the specification.

Example business response:

```json
{
  "jsonrpc": "2.0",
  "id": 2,
  "result": {
    "tools": [
      {
        "name": "lookup_order_status",
        "description": "Look up order status within permitted scope",
        "inputSchema": {
          "type": "object",
          "properties": {
            "orderId": {"type": "string", "minLength": 1}
          },
          "required": ["orderId"],
          "additionalProperties": false
        }
      }
    ]
  }
}
```

If `tools/list` is paginated in the version/implementation you use, the Client must fetch all pages rather than treating the first page as the complete catalog. If the Server only declares `tools`, do not blindly call `resources/list` or `prompts/list` and mark the Server as broken for not implementing optional capabilities.

### Step 5 — Call a real tool

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "method": "tools/call",
  "params": {
    "name": "lookup_order_status",
    "arguments": {
      "orderId": "A-1001"
    }
  }
}
```

A valid `CallToolResult` may contain:

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      {
        "type": "text",
        "text": "IN_TRANSIT"
      }
    ],
    "isError": false
  }
}
```

This is what proves the Server actually processed an MCP call through the endpoint under test. **A successful `initialize` does not prove the tool handler works**, and the model answering with the right status does not prove it called MCP.

## 5. Session ID, protocol headers, and HTTP lifecycle

With Streamable HTTP, distinguish three separate concepts:

| Component | Purpose | What it does NOT mean |
| --- | --- | --- |
| **HTTP connection** | A specific request/response or SSE stream | The full MCP Client lifecycle |
| **MCP session** | Session context if the Server manages sessions | User identity or access permissions |
| **MCP protocol version** | Agreed contract for methods, messages, and capabilities | Version of Spring AI/MCP Java SDK or endpoint URL |

### 5.1. Session ID is optional

Depending on the version and Server mode, the initialize response may include an `Mcp-Session-Id` header. In that case, the Client must retain and send this header on subsequent requests per the Server's session rules. Do **not invent** a session ID or reuse an ID from a previous session after the Server has invalidated it.

If the Server does not issue a session, do not fabricate a Session ID from cookies, IP, or Client name. Follow the stateless or stateful mode implemented by the transport version and Server.

### 5.2. What does an expired session mean?

When the Server indicates a session is invalid or expired per transport rules, the Client must **reinitialize** instead of endlessly resending requests with the stale ID. Some versions use HTTP `404` to indicate the session is no longer recognized by the Server; however, **every HTTP 404 must be investigated in context**:

- A `404` because the `/mcp` route is not registered is an endpoint error.
- A `404` when the route exists but the session ID is invalid is a session error.
- A `404` caused by a gateway rewriting the path incorrectly is a routing error, not a session error.

Inspect route/handler logs and safely shareable headers to classify it accurately.

### 5.3. Using `MCP-Protocol-Version` properly

Some Streamable HTTP versions specify that the Client include the `MCP-Protocol-Version` header on requests after initialize. The header value must reflect the negotiated version, not the Spring Boot version or application API version.

Do not hardcode this header in a custom filter when the MCP Java SDK already manages it. The safe approach is to let the SDK implement the version's requirements and only add inspection/observability that does not leak sensitive data.

### 5.4. Ending a session

When the application no longer needs the MCP Client:

1. Stop issuing new tool calls.
2. Wait for or cancel in-flight requests according to deadlines and business semantics.
3. Use the SDK version's MCP Client/transport close API.
4. If sessions are used and the Server supports an HTTP session termination method, let the SDK follow the contract; some Servers may not support `DELETE` requests for session termination.
5. Close connection pools, threads, and resources **owned by the application itself** if not managed automatically by the SDK/Spring.

**Closing a TCP connection or SSE stream does not automatically mean the MCP session on the Server has been deleted.** Conversely, an expired session does not mean the entire Server application has shut down.

## 6. Receiving JSON or SSE: do not assume only one response format

A Streamable HTTP Server can answer an MCP request with either an HTTP JSON response or an SSE response according to the version/transport. Even for the same `tools/call`, two Server implementations may choose different response modes.

### JSON response

```text
POST /mcp
  Content-Type: application/json
  Accept: application/json, text/event-stream
<- HTTP 200 application/json
<- {"jsonrpc":"2.0","id":3,"result":{...}}
```

### SSE response

```text
POST /mcp
  Content-Type: application/json
  Accept: application/json, text/event-stream
<- HTTP 200 text/event-stream
<- event: message
<- data: {"jsonrpc":"2.0","id":3,"result":{...}}
```

With SSE, the Client must **parse individual events** and decode the JSON-RPC message inside `data`; do not parse the entire `text/event-stream` body as a single JSON document. One response stream may contain messages per the version contract, and the Client must correlate `id` properly.

### GET SSE may not be supported

In Streamable HTTP, the Client may issue a GET to the MCP endpoint to receive server-initiated messages when supported by the Server and version. However, the Server **may not expose a GET SSE stream**, or may only allow certain interaction types. If GET is rejected per contract (e.g., `405 Method Not Allowed`), do not conclude that `tools/call` over POST also failed.

For notifications, subscriptions, sampling, or features requiring Server-to-Client messages outside a single response, verify:

- Has the Server declared the corresponding capability?
- Does the Client support the needed message types and transport streams?
- Does any proxy terminate connections or buffer SSE?
- Does the session/lifecycle allow the Server to send messages at that point?
- Is the feature required by the protocol version to be tied to a related request?

**Do not treat SSE as a mechanism for "the Server freely sends any arbitrary request anytime"** if the protocol version enforces correlation rules or lifecycle constraints.

## 7. Configuring Spring AI MCP Client: right version and right URL

Spring AI has different MCP Client Starter families, such as `spring-ai-starter-mcp-client` and `spring-ai-starter-mcp-client-webflux`, depending on the version and usage. The Client Starter helps establish connections via the MCP Java SDK; transport configuration and connection properties can vary across release lines.

### 7.1. Choosing the right dependencies

| Purpose | Common component | What to verify |
| --- | --- | --- |
| Connect MCP Client to Server over HTTP | Spring AI MCP Client Starter + appropriate MCP Java SDK transport | Does the selected Starter line include **Streamable HTTP**? |
| Reactive Client app or WebFlux transport needed | `spring-ai-starter-mcp-client-webflux` when supported by version | HTTP client, stream lifecycle, timeouts |
| Spring AI app using MCP tools | MCP Client integration / corresponding `ToolCallbackProvider` | Are tools actually discovered and provided to `ChatClient`? |
| App managing MCP Client manually | MCP Java SDK Client and Streamable HTTP transport | Sync/Async mode, endpoint constructor, initialize, close APIs |
| Target HTTP Server | Spring AI MCP Server WebMVC/WebFlux Starter or SDK | Server enables the right transport, not only legacy SSE |

Do not infer that the names `webflux` or `webmvc` change protocol-level `tools`/`resources`/`prompts` capabilities; they describe how the application handles HTTP and reactive/servlet programming. Capabilities must be verified in `initialize` and through actual methods.

### 7.2. Version-neutral endpoint specification sheet

To avoid mixing up properties across Starter releases, first record connection details **in your application's own model**:

```yaml
# LAB CONNECTION INFO TEMPLATE, NOT
# the default property tree of Spring AI Starter
lab:
  mcp:
    server-id: orders
    transport: streamable-http
    full-endpoint: http://localhost:8080/mcp
    protocol-version-policy: negotiated
    connect-timeout: 3s
    request-timeout: 10s
    authentication: local-test-only
```

These `lab.*` fields **only describe application-defined settings** and are not read automatically by Spring AI. During implementation:

1. Lock the Spring Boot, Spring AI BOM, and MCP Java SDK versions.
2. Select a starter that supports the required transport.
3. Open the configuration reference for **that exact version** to confirm the property group name for Streamable HTTP, `connections` definitions, URL format, and timeouts.
4. Supply the exact **base URL or full endpoint** expected by your chosen starter/constructor, without appending the path twice.
5. Protect credentials with secret management; never commit real secrets in YAML.
6. Start the Client, observe `initialize`, and call `tools/list` directly to verify.

Some Spring AI versions use configuration groups under `spring.ai.mcp.client` with transport-specific connections. Do not copy an `sse.connections` config, change the path to `/mcp`, and assume it is Streamable HTTP: the transport implementation itself must also change.

### 7.3. Integration code at the conceptual level

If the project does not rely entirely on auto-configuration, you can construct an MCP Client using the MCP Java SDK APIs. Logical lifecycle:

```text
endpoint = verifiedFullMcpEndpoint()
transport = createStreamableHttpTransportForSdkVersion(
    endpoint,
    authenticatedHttpClient,
    requestTimeout
)
client = createMcpClientForSdkVersion(transport)
try:
    init = client.initialize()
    requireCompatibleProtocolVersion(init.protocolVersion)
    verifyServerCapabilities(init.capabilities)
    tools = client.listTools()
    assert tools includes "lookup_order_status"

    // Only then create the tool adapter / invoke business operations.
    callResult = client.callTool(
        name="lookup_order_status",
        arguments={"orderId":"A-1001"}
    )
    handleMcpToolResult(callResult)
finally:
    client.closeUsingSdkLifecycle()
```

This is **pseudocode**, not Java class/method names guaranteed valid across every SDK version. In particular, transport creation/closing order, auto-initialize behavior, and sync/async APIs depend on the SDK. Avoid triggering another `initialize` cycle if the Starter already manages it; sending duplicate initialize calls out of lifecycle order can cause session errors.

### 7.4. Do not confuse client-only config with Server config

A Client needs a reachable URL, while the Server needs endpoint registration and network binding:

| Side | Key configuration | Common mistake |
| --- | --- | --- |
| MCP Server | Enable Streamable HTTP, actual path, HTTP server port/bind, auth | Starting a web app without an MCP handler |
| MCP Client | Select Streamable HTTP transport, right URL/base path, timeouts, auth | Using `/sse` or appending `/mcp` twice |
| Gateway | Path routing/rewriting, TLS, body limits, SSE/proxy settings | Wrong prefix stripping, improper stream buffering |
| Spring AI Host | Tool callback mapping; AI and authorization rules | Assuming the model automatically discovers tools without registration |
| MCP Java SDK | Session, initialize, JSON-RPC, lifecycle | Manually managing headers/sessions against SDK conventions |

## 8. From MCP Client to `ChatClient`

A connected MCP Client is a **necessary condition**, not sufficient for `ChatClient` to invoke tools. There are two separate checks:

1. **MCP layer:** Client performs `initialize`, `tools/list`, and `tools/call` against the right Server and receives real data.
2. **AI layer:** Application supplies appropriate callbacks to the model; the model emits a tool call; the adapter dispatches via MCP; the result feeds back into inference.

```mermaid
sequenceDiagram
    actor U as User
    participant H as ChatClient
    participant Model as Chat Model
    participant Adapter as MCP Tool Callback
    participant C as MCP Client
    participant S as MCP Server
    U->>H: Where is order A-1001?
    H->>Model: Prompt + tool metadata
    Model-->>H: Tool call lookup_order_status
    H->>Adapter: Execute tool
    Adapter->>C: tools/call
    C->>S: POST /mcp
    S-->>C: IN_TRANSIT
    C-->>Adapter: MCP tool result
    Adapter-->>H: Tool response
    H->>Model: Real result
    Model-->>H: Interpret data
    H-->>U: Status IN_TRANSIT
```

An illustrative answer might be: "Order A-1001 is currently in transit (`IN_TRANSIT`)." Required evidence is a **trace of the tool callback and `tools/call`** to the MCP endpoint; if you only check text output, an LLM could hallucinate a status without calling any tool.

Resources and prompts require dedicated handling paths: the application reads `resources/read` or `prompts/get` through the MCP Client when capabilities allow, then uses the content per permissions and context. Do not assume they are automatically converted into tool callbacks.

### Write tools with side effects

When exposing a tool like `create_support_ticket`, the Host must enforce user confirmation, `tickets:write`, and idempotency. If HTTP times out after the Server has already created the ticket, **do not automatically retry with a new ID**. A network transport does not eliminate duplicate business execution risks.

## 9. Authentication, authorization, and HTTP connection safety

Setting the right endpoint while skipping auth can cause `401/403` errors—or worse, expose a sensitive MCP Server unintentionally on the network.

### 9.1. HTTP authentication

Depending on architecture, the Server/gateway may require Bearer tokens, mTLS, session auth, or compatible identity solutions. When using a token in the lab:

```http
POST /mcp HTTP/1.1
Host: orders.example.internal
Authorization: Bearer <host-issued-token>
Content-Type: application/json
Accept: application/json, text/event-stream
```

`<host-issued-token>` is a placeholder. Never store real tokens in tool descriptions, prompts, output logs, URL queries, or public learning files. Separate HTTP requests within the same session must comply with the Server's auth policy; **`Mcp-Session-Id` is not proof that the user is authenticated**.

### 9.2. Business authorization on the MCP Server

Even after the Client initializes:

- `lookup_order_status` must check the `orders:read` scope and the principal's tenant.
- `create_support_ticket` requires the `tickets:write` scope, confirmation, and idempotency.
- `resources/read` must check URI access rights, rather than relying solely on a filtered `resources/list`.
- `prompts/get` may contain user-group-specific content and requires similar access checks.
- The tenant must come from a trusted authentication context, **never** from a `tenantId` supplied by the LLM as an argument.

### 9.3. Protecting the endpoint from unintended access

For MCP HTTP running on a user's machine or internal network, consider checking the `Origin` header per the specification/transport and Server policy to defend against unwanted cross-origin access, including DNS rebinding. Do not treat CORS as an authentication mechanism. In networked production environments, use TLS, allowlists, least privilege, rate limiting, and monitoring.

A reverse proxy may forward identity to the Server, but only trust headers set by an **authenticated and controlled** proxy. Never accept an arbitrary `X-Tenant-Id` header from the Internet as a basis for authorization.

## 10. Handling MCP Client timeouts, reconnection, and shutdown

An MCP Client has a longer lifecycle than a single HTTP POST. A Spring Boot application may hold an MCP Client managed by the Spring context, or instantiate a Client for a specific task. In both cases, distinguish between **network drops**, **session expiration**, **retries**, **reinitialization**, and **application shutdown**.

### 10.1. Layering timeouts properly

| Timeout | What it controls | Example consequence |
| --- | --- | --- |
| TCP/TLS connect | Time to establish connection | DNS/TLS/network unreachable |
| HTTP request | Time waiting for response | Slow tool execution |
| Stream/idle | Time with no SSE events/bytes | Proxy drops SSE connection |
| MCP operation | Business deadline for `tools/call` | Tool received, result not yet returned |
| Shutdown | Time waiting for in-flight/close | Lingering JVM threads or connections |
| Backend | Deadline for DB/HTTP calls inside Server tool | Tool may have partially executed |

In a lab, you might choose a 3-second connect timeout, a 10-second tool request timeout, and a 5-second shutdown timeout. These are **application-chosen values**, not Spring AI defaults. Budgets must align; do not make an outer timeout substantially shorter than the time the backend needs to commit without state tracking or idempotency.

### 10.2. Retries must not mask contract errors

| Status | How to handle |
| --- | --- |
| DNS/TCP/TLS connection failure | Bounded retry if transient; log exact endpoint |
| HTTP 401/403 | Check credentials/scopes; **do not retry indefinitely** |
| HTTP 404 due to wrong path | Fix the endpoint; retrying the same URL will not help |
| Expired session | Create a new session per SDK/Server rules |
| JSON-RPC `-32601` | Check method/capability/version; do not retry as a network error |
| JSON-RPC `-32602` | Fix arguments/schema |
| `tools/call` returns `isError=true` | Handle per business error code; do not treat as transport failure |
| Timeout after read-only tool | Bounded retry allowed per policy |
| Timeout after write tool | Check state and idempotency before any retry |

Do not configure automatic `HttpClient` retries for **all POSTs** to an MCP endpoint. For JSON-RPC requests with side effects, a retry by a proxy or SDK can replay an operation the backend already executed.

### 10.3. Reconnection and refreshing metadata

When transport is interrupted:

1. Mark the current session/callbacks untrustworthy if the session is no longer valid.
2. Close or clean up the broken connection via the SDK.
3. Establish a new transport/session under a bounded backoff reconnect policy.
4. Run `initialize` and verify capabilities/version as needed.
5. Refetch `tools/list` and any dependent resources/prompts; do not assume prior subscriptions/notifications remain active.
6. Update the tool callbacks used by `ChatClient` according to your application/Starter mechanism.
7. Only re-invoke operations that are safe after checking state.

If your SDK version handles reconnection internally, do not build two competing reconnect loops. Test the actual behavior of the Client Starter before adding application-layer retries.

### 10.4. Closing the Client under the right owner

If the Client is a Starter/Spring-managed bean, let the bean/SDK lifecycle close connection pools, SSE subscribers, and sessions. If the application creates the MCP Client manually, close it explicitly via the corresponding API. Avoid calling `System.exit` to "close an HTTP Client," and never reuse a closed Client on subsequent chat turns.

Cached metadata and `ToolCallback` instances referencing the Client also require an invalidation policy after close or reconnect so they do not call into a stale session.

## 11. Diagnosing wrong endpoints by symptom

| Symptom | Common cause | Verification step |
| --- | --- | --- |
| `Connection refused` | Wrong host/port, Server not listening, bound only to loopback | Check where Server binds and test from Client's network |
| `UnknownHostException` | Wrong DNS/service name or namespace mismatch | Verify DNS from the Client container/pod |
| TLS handshake error | Wrong scheme, certificate, hostname, or trust store | Verify HTTPS endpoint and trust chain |
| HTTP 404 on `POST /mcp` | Route not registered or bad proxy rewrite | Compare public path and upstream path |
| Request sent to `POST /mcp/mcp` | SDK appends path a second time | Distinguish base URL vs. endpoint path property |
| HTTP 405 on `POST` | Route does not accept POST; Client hit wrong endpoint | Check Server transport and allowed methods |
| HTTP 405 on GET `/mcp` | Server may not support GET SSE stream | Test POST `initialize`; GET is not always required |
| HTTP 401 | Missing/expired credentials | Check gateway/Server auth mechanism |
| HTTP 403 | Insufficient route/role/scope permissions | Check principal/tenant; do not downgrade to anonymous |
| HTTP 406/415 | `Accept` or `Content-Type` breaks contract | Check JSON/SSE headers required by version |
| HTTP 400 | Invalid JSON-RPC, protocol header, or HTTP request | Inspect detailed response and safe Server logs |
| HTTP 404 when sending old session | Session may have been deleted/expired | Distinguish from wrong path; reinitialize per contract |
| `tools/list` empty | Server has not registered tools or wrong permissions/metadata | Verify `capabilities`, handlers, and principal |
| Stream misses events | Proxy buffering, timeout, broken SSE parser | Test streaming end-to-end and listener handling |
| Tool returns `result.isError=true` | Business tool execution failed | Read business error code and handler trace |
| `ChatClient` does not use tool | Callbacks not attached, model skips tool, or permissions/metadata | Trace tool invocations and results |

**Specifically:** if you open `http://localhost:8080/mcp` in a browser and see 405 or no HTML page, that does not prove the endpoint is wrong. Browsers normally send GET, whereas MCP requests primarily use POST. Conversely, GET returning 200 HTML from the app does not prove it is an MCP endpoint either.

### Short diagnostic flowchart

```mermaid
flowchart TD
    A["Client cannot invoke tool"] --> B{"POST initialize to the right<br/>MCP endpoint?"}
    B -->|No| C["Check scheme, host, port,<br/>path, proxy, transport"]
    B -->|Yes| D{"Initialize succeeded?"}
    D -->|No| E["Check auth, headers,<br/>JSON-RPC, version, session"]
    D -->|Yes| F{"tools/list contains target tool?"}
    F -->|No| G["Check capabilities,<br/>registration, permissions"]
    F -->|Yes| H{"Direct tools/call succeeds?"}
    H -->|No| I["Classify protocol,<br/>tool error, auth, and backend"]
    H -->|Yes| J["Verify adapter + ChatClient<br/>actually invoke the tool"]
```

## 12. Hands-on exercise: connecting to a simulated MCP Server

Goal: Client connects to `http://localhost:8080/mcp`, reads the tool list, and calls `lookup_order_status("A-1001")`. Assume the Server actually exposes this endpoint via **Streamable HTTP**, not legacy SSE.

### Preparation

- Compatible JDK, Spring Boot, and Spring AI/MCP Java SDK for your environment.
- A simulated MCP Server exposing at least `lookup_order_status`.
- Client can reach the exact host/port/path from its runtime environment.
- If using TLS/auth, valid test credentials are ready; never use production keys.
- Client/Server logging enabled for request correlation without logging tokens.

### Direct HTTP test with curl

The illustrative command below uses POSIX shell and a lab endpoint without auth. If the Server returns a session ID, extract it from the initialize response header and pass it into subsequent requests per contract; **do not run subsequent commands verbatim with a placeholder session ID**.

```bash
curl -i -N -X POST "http://localhost:8080/mcp" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"lab-probe","version":"1.0.0"}}}'
```

Inspect the response: it may be `application/json` or `text/event-stream`. If `Mcp-Session-Id` is present, preserve the actual value received. After initialize, send `notifications/initialized` with the matching session metadata and proceed to call `tools/list`.

Example request bodies for the next two operations:

```json
{"jsonrpc":"2.0","method":"notifications/initialized"}
```

```json
{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}
```

`curl` only helps test raw HTTP transport; an appropriate MCP Java SDK Client manages framing, sessions, headers, initialized notifications, and streams much more safely than assembling them manually.

### Testing ChatClient once MCP is working

Ask: "What is the status of order A-1001?". Expected behavior:

- MCP Client has initialized and knows the `lookup_order_status` tool.
- The adapter has provided that tool to `ChatClient`.
- The model requests calling `lookup_order_status` with `orderId=A-1001`.
- A `tools/call` hits the expected HTTP endpoint and gets the result from the Server.
- The answer strictly reflects Server data without fabrication.

A correct answer **without a tool invocation trace** does not satisfy the exercise requirements.

## 13. Endpoint, protocol, and lifecycle test matrix

Tests should be executed with locked Client/Server versions, recording transport, endpoint, and principal. For deliberate negative tests, PASS means **rejected and properly classified**, not that every HTTP request returns 200.

| Test ID | Scenario | PASS criterion |
| --- | --- | --- |
| `URL-01` | Valid full MCP endpoint | POST `initialize` reaches the right path and succeeds |
| `URL-02` | Base URL missing MCP path | Clear error; identifies exact path to configure |
| `URL-03` | `/mcp/mcp` caused by double-appending path | Wrong route detected; base/full URL corrected |
| `URL-04` | Mistakenly pointing to legacy `/sse` | Client reports transport/endpoint incompatibility |
| `URL-05` | Gateway with prefix and rewrite | Public endpoint routes to upstream MCP handler |
| `URL-06` | Containerized Client misusing `localhost` | Correct DNS/service host identified |
| `INIT-01` | Valid `initialize` sent | Receives `protocolVersion`/`capabilities`/`serverInfo` |
| `INIT-02` | Client/Server share no protocol version | Compatibility error diagnosed; no invalid method calls |
| `INIT-03` | `notifications/initialized` sent | Lifecycle completes per contract |
| `SESS-01` | Server issues `Mcp-Session-Id` | Client echoes header properly on subsequent requests |
| `SESS-02` | Server issues no session | Client does not fabricate an ID |
| `SESS-03` | Session expired/invalidated | Client distinguishes session error from wrong path; reinitializes properly |
| `HTTP-01` | JSON response | Client parses JSON-RPC result accurately |
| `HTTP-02` | SSE response | Client parses JSON-RPC messages inside events |
| `HTTP-03` | GET SSE rejected | POST MCP still works if GET is not required |
| `HTTP-04` | Invalid `Content-Type`/`Accept` | Clear header error; not confused with business error |
| `AUTH-01` | Missing token when Server requires auth | HTTP auth rejects request; no data leakage |
| `AUTH-02` | Valid token lacking tool permission | Tool/Server rejects based on scope |
| `AUTH-03` | Tenant `alpha` queries `beta`'s order | No cross-tenant data leakage |
| `TOOL-01` | Call `tools/list` | Accurate tool list and schemas |
| `TOOL-02` | Call `tools/call` with `A-1001` | Receives expected result from handler |
| `TOOL-03` | Call non-existent method | Receives proper JSON-RPC error without crashing |
| `TOOL-04` | Handler returns `isError=true` | Tool error classified separately from HTTP failure |
| `LIFE-01` | Close MCP Client cleanly | No leaked sessions/connections/threads owned by Client |
| `LIFE-02` | Proxy/Server drops during read-only tool | Bounded deadline and reconnect |
| `LIFE-03` | Server restarts or session becomes invalid | Client reinitializes and refreshes tool metadata |
| `LIFE-04` | Timeout after write tool | Idempotency/state verified before retrying |
| `CHAT-01` | ChatClient uses tool after connecting | Trace shows tool callback and HTTP MCP request |
| `CAP-01` | Server exposes resources/prompts | Client reads via proper APIs with authorization |
| `COMP-01` | Upgrade Starter/MCP Java SDK | Endpoint, session, and tool integration still pass |

If a capability is not exposed by the Server or not required by the project, mark **N/A** with a reason. Conversely, if the exercise requires HTTP connectivity to tools and the Client fails to `initialize`, then even if ChatClient answers the order question, it is a **FAIL**.

### Fields to capture in logs

```text
connection_id
client_sdk_version
server_sdk_version
transport = streamable_http
public_endpoint (excluding token)
upstream_route
negotiated_protocol_version
session_issued = true/false (do not log sensitive ID)
initialize_outcome
tools_list_count
tool_call_name
http_status
jsonrpc_error_code
tool_result_is_error
request_latency_ms
reconnect_attempt
```

Never log access tokens, cookies, JSON payloads containing personal data, or sensitive session IDs. Use dedicated sanitized correlation IDs if needed.

## 14. Definition of Done and practice handoff

An MCP Client connection to a Streamable HTTP Server is considered **complete** when all of the following have evidence:

| Group | Mandatory requirement | Evidence |
| --- | --- | --- |
| Endpoint | Scheme, host, port, path, and gateway route correct | HTTP request path reaching MCP handler |
| Transport | Client genuinely uses Streamable HTTP, not legacy SSE | Initialize via POST to matching endpoint |
| Protocol | Version negotiated and capabilities confirmed | Initialize result |
| Session | Headers/sessions managed properly if used by Server | Subsequent requests succeed; expiry tested |
| Auth | Connections and calls controlled per principal/tenant | 401/403 tests and tool/resource permissions |
| Tools | `tools/list`/`tools/call` over MCP work | Direct transcript or trace |
| Response modes | JSON and SSE per modes actually supported by Server | Successful parsing results |
| Lifecycle | Bounded timeouts, reconnect, close, and cleanup | Disconnect/close tests |
| Spring AI | `ChatClient` uses tool callbacks from MCP | Trace of model tool call and Server invocation |
| Failure handling | Distinguishes HTTP, JSON-RPC, and tool errors | Categorized error test results |

Report template you can use:

```markdown
# Streamable HTTP MCP Client — Connection Report

Client application:
Client Spring Boot version:
Spring AI version:
MCP Java SDK version:
Server version:
Transport: Streamable HTTP
Public MCP endpoint:
Server upstream MCP endpoint:
Protocol version negotiated:
Capabilities:
Session enabled:
Authentication:
Timeout policy:

| Test group | Test IDs | PASS/FAIL/N/A | Evidence |
| --- | --- | --- | --- |
| URL/route | URL-01..URL-06 | | |
| Initialize | INIT-01..INIT-03 | | |
| Session | SESS-01..SESS-03 | | |
| HTTP response modes | HTTP-01..HTTP-04 | | |
| Authorization | AUTH-01..AUTH-03 | | |
| Tools | TOOL-01..TOOL-04 | | |
| Lifecycle | LIFE-01..LIFE-04 | | |
| ChatClient | CHAT-01 | | |
| Capabilities | CAP-01 | | |
| Compatibility | COMP-01 | | |

Remaining issues:
Rollback/reconnect strategy:
Decision: COMPLETED / NEEDS_WORK
```

**Completion rule:** only mark COMPLETED when **the endpoint is right**, **the transport is right**, **the handshake is valid**, **the tool is actually invoked**, **authorization is enforced**, and **the lifecycle is tested**. An HTTP URL responding or a plausible-sounding model answer alone is not enough to confirm a working MCP connection.

## 15. Self-check questions

1. What is the difference between a **base URL** and a **full MCP endpoint**? Why can `/mcp/mcp` occur?
2. Why is opening `GET /mcp` in a browser not a complete Streamable HTTP connectivity test?
3. Can a Client using the legacy HTTP+SSE transport connect to a Streamable HTTP Server just by changing the URL?
4. Which values must be obtained from `initialize` before calling `tools/list`?
5. When must `Mcp-Session-Id` be sent, and why does a session ID not replace authentication?
6. How do you distinguish an HTTP `404` caused by a wrong path from a `404` caused by an expired session?
7. Why must the Client accept either JSON or SSE responses per contract rather than parsing only one format?
8. Is GET SSE mandatory for `tools/call` to work over Streamable HTTP?
9. Why can Spring AI `ChatClient` still produce a plausible answer even when the MCP Client is not working?
10. When a write tool times out, how do you prevent duplicate execution?
11. When an HTTP Client reconnects, how should tools/resources/prompts metadata and subscriptions be handled?
12. What evidence besides HTTP status `200` is required for a passing connectivity test?

**Key takeaway:** connecting a Spring AI MCP Client to a Streamable HTTP Server begins with the **actual endpoint URL** and the **right transport implementation**, followed by `initialize`, capabilities, sessions, tools, and `ChatClient` integration. Do not guess paths from framework names, do not mix legacy `/sse` with Streamable HTTP `/mcp`, and do not treat a session ID as authorization. Verify `tools/list`/`tools/call` directly, handle HTTP JSON/SSE per version, and test failures/reconnection to prove the connection operates reliably.

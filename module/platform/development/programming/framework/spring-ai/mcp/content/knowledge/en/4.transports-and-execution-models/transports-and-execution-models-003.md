# Streamable HTTP with HTTP Requests and Optional SSE Streams

## 1. Where Does Streamable HTTP Fit in Spring AI MCP?

In a Spring Boot application integrated with **Spring AI MCP**, an MCP Client may need to invoke tools on a remote MCP Server: looking up orders, retrieving knowledge resources, or fetching prompt templates. When the client and server run in different processes or on different machines, they need a **transport** to carry Model Context Protocol (MCP) messages. **Streamable HTTP** is an HTTP-based transport where the client sends messages via HTTP requests and the server can reply with either a single JSON object or a **Server-Sent Events (SSE)** stream.

The single most important idea: **SSE is optional in Streamable HTTP**. A tool call can complete through a standard HTTP POST → JSON response pair. When multiple messages need to be delivered over time, the server can respond with an SSE stream on the POST request itself; depending on implemented capabilities, the client may also open a GET request to receive server-initiated events.

This lesson belongs to the **Choosing Transports and Execution Models** chapter and focuses on how Streamable HTTP works in the `SPRING_AI_MCP` ecosystem: building an MCP Server/Client, using tools with `ChatClient`, controlling access, choosing synchronous or asynchronous execution flows, and testing failure scenarios. After this lesson, you will be able to:

- Explain the roles of HTTP POST, JSON responses, SSE responses, and HTTP GET within an MCP connection.
- Distinguish Streamable HTTP from the `stdio` transport and legacy HTTP+SSE.
- Recognize the lifecycle of initialization, sessions, capability discovery, and tool invocation.
- Sketch Spring AI MCP Server/Client configurations using Streamable HTTP.
- Build strategies for timeouts, authentication, retries, observability, and stream interruption handling.

## 2. Message Flow Structure

### 2.1. HTTP Is the Primary Entry Point; SSE Is Used When Streaming Is Needed

In Streamable HTTP, the MCP Server exposes an **MCP endpoint** to receive requests. The client sends JSON-RPC messages via HTTP POST to that endpoint. Depending on the message type and the server's decision, the server can return either a single JSON-RPC response in the HTTP body or a `text/event-stream` response where each SSE event carries a JSON-RPC message.

```mermaid
flowchart TD
    C[MCP Client in Spring Boot] -->|HTTP POST /mcp<br/>JSON-RPC| S[MCP Server]
    S --> D{Message type and<br/>response mode}
    D -->|JSON-RPC request| J[HTTP 200 + application/json<br/>single JSON-RPC response]
    D -->|JSON-RPC request needing streaming| E[HTTP 200 + text/event-stream<br/>SSE events]
    D -->|Client-sent notification/response| A[HTTP 202 Accepted<br/>no body]
    C -.->|GET /mcp if server supports it| G[SSE stream from server]
    G -.-> C
    J --> C
    E --> C
    A --> C
```

| Scenario | Client Request | Typical Valid Response | When to Use |
|---|---|---|---|
| Initialize, list tools, call tool | `POST` with a JSON-RPC request | `application/json` or `text/event-stream` | Any operation expecting a JSON-RPC response |
| Send a client-side notification or JSON-RPC response | `POST` with the corresponding message | `202 Accepted`, empty body | Initialized notification, or replying to a server-initiated request |
| Receive server-initiated messages | `GET` with `Accept: text/event-stream` | SSE or `405 Method Not Allowed` if unsupported | Only when needed and the server provides a GET stream |
| Terminate a server-issued session | `DELETE` with session ID, if supported | Success or `405` when active termination is disallowed | Session lifecycle management; not every server requires it |

**Never equate SSE with "every returned result is streamed."** An MCP Server that only handles short-lived tools and does not push unsolicited events can still support Streamable HTTP via POST and JSON responses. Conversely, even when SSE is used, **the client still sends new requests via HTTP POST**; SSE is strictly the server → client direction of an open response or stream, not a bidirectional channel like WebSocket.

### 2.2. One Endpoint, Two Primary Methods

With the illustrative endpoint `http://localhost:8081/mcp`:

```http
POST /mcp HTTP/1.1
Host: localhost:8081
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":2,"method":"tools/list"}
```

A server may respond immediately:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"jsonrpc":"2.0","id":2,"result":{"tools":[]}}
```

Or the server may open a streaming response:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream

data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progress":50,"total":100}}

data: {"jsonrpc":"2.0","id":2,"result":{"tools":[]}}

```

This is an **illustration of the transport mechanism**, not guaranteed log output from Spring AI. A server only emits notifications allowed by the protocol and the actual request context; `notifications/progress`, for example, requires a matching progress-tracking context. Actual response payloads vary by SDK, protocol version, and server configuration.

An optional HTTP GET carries no JSON-RPC request in its body. If the server supports it, the client can use GET to maintain a stream for server-initiated messages. If the server does not support a GET stream, `405 Method Not Allowed` is normal transport behavior, not necessarily a bug in the MCP Server.

### 2.3. Comparing Streamable HTTP with Other Transports

| Characteristic | `stdio` | Legacy HTTP+SSE | Streamable HTTP |
|---|---|---|---|
| Typical environment | Server is a child process on the same host | Older HTTP setup with a separate SSE channel | Internal HTTP services, cloud, containers, microservices |
| Client → server | Stdin lines | HTTP POST to a separate message endpoint | HTTP POST to the MCP endpoint |
| Server → client | Stdout lines | SSE on a dedicated event endpoint | JSON or SSE on POST; GET SSE if supported |
| Connection management | Process lifecycle | Long-lived SSE channel plus send endpoint | HTTP request/response, optional server sessions, SSE when needed |
| Notes | Never print regular logs to stdout | Mainly for legacy compatibility | Must align endpoint, headers, session handling, timeouts, and SSE support |

**Core difference:** Streamable HTTP does not require maintaining an open SSE connection just to send every message. It unifies request submission over POST and lets the server choose JSON or SSE per response.

## 3. Lifecycle of an MCP Connection over Streamable HTTP

### 3.1. Initialize and the Initialized Notification

Before invoking tools, client and server perform the MCP initialization handshake. The client sends a JSON-RPC `initialize` request containing its proposed protocol version, client capabilities, and client info. The server responds with the selected protocol version, its capabilities, and server info. The client then sends `notifications/initialized` to signal completion of the initialization phase.

```mermaid
sequenceDiagram
    autonumber
    participant C as Spring AI MCP Client
    participant S as Spring AI MCP Server
    participant B as OrderService
    C->>S: POST /mcp initialize (JSON-RPC)
    S-->>C: 200 JSON or SSE, capabilities, session header if any
    C->>S: POST /mcp notifications/initialized
    S-->>C: 202 Accepted
    C->>S: POST /mcp tools/list, id=2
    S-->>C: 200 JSON or SSE: tool list
    opt Client needs GET stream and server supports it
        C->>S: GET /mcp, Accept: text/event-stream
        S-->>C: SSE notifications/requests per capabilities
    end
    C->>S: POST /mcp tools/call, id=3
    S->>B: Check permissions and look up order
    B-->>S: Business result
    S-->>C: JSON or SSE: JSON-RPC response id=3
```

Illustrative initialize payload for inspecting with an MCP client or HTTP test tool:

```json
{
  "jsonrpc": "2.0",
  "id": 1,
  "method": "initialize",
  "params": {
    "protocolVersion": "2025-03-26",
    "capabilities": {},
    "clientInfo": { "name": "support-assistant", "version": "1.0.0" }
  }
}
```

`2025-03-26` is an **example protocol version**, not a fixed requirement for all Spring AI releases. In real applications, the client and server SDKs negotiate a mutually supported version. Never alter `protocolVersion` manually just to bypass an error without checking SDK compatibility.

### 3.2. Session ID and Protocol Version HTTP Headers

Streamable HTTP can operate either **statefully** or **statelessly** at the transport layer:

- A server **may** issue `Mcp-Session-Id` in the HTTP response to `initialize`. When issued, the client must send that header back on subsequent requests within the session so the server can locate the session context.
- If the server **does not** issue a session ID, the client must never fabricate an ID and assume the server understands it.
- On requests following initialization, the client sends `MCP-Protocol-Version` matching the negotiated version along with any headers the server requires.
- A session ID does not replace caller identity or authentication tokens. Every request must still satisfy the server's authentication and authorization policies.
- For servers that require a session ID, a missing header can cause request errors; a non-existent or expired session typically returns `404 Not Found`, requiring the client to initialize a new session per the rules.

Example headers after initialization:

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream
Mcp-Session-Id: <server-issued-session-id>
MCP-Protocol-Version: 2025-03-26
Authorization: Bearer <access-token>
```

Values in angle brackets are illustrative placeholders. If the server does not use sessions, omit the session header; if a server is intended for a local unauthenticated environment, connection protections must be evaluated separately. Never share a single `Mcp-Session-Id` across different users as a substitute for authorization.

### 3.3. Three Commonly Confused Identifiers

| Data | Purpose | Where It Lives |
|---|---|---|
| JSON-RPC `id` | Correlates a JSON-RPC response with its request | Inside the message body; e.g., `id: 3` |
| `Mcp-Session-Id` | Associates HTTP requests belonging to a server-managed session | HTTP header, if issued by the server |
| SSE `id` | Marks an event to support stream resumption when implemented | `id:` line inside SSE, depending on support |

Never use an SSE event ID as a substitute for the JSON-RPC `id`, and never use a session ID as a business transaction idempotency key.

## 4. Plain HTTP Responses vs. SSE Streams in Detail

### 4.1. POST Returning a Single JSON Response

This is the standard path for fast, read-only tool lookups:

```http
POST /mcp HTTP/1.1
Content-Type: application/json
Accept: application/json, text/event-stream

{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"getOrderStatus","arguments":{"orderId":"A123"}}}
```

```json
{
  "jsonrpc": "2.0",
  "id": 3,
  "result": {
    "content": [
      { "type": "text", "text": "{\"orderId\":\"A123\",\"status\":\"IN_TRANSIT\"}" }
    ],
    "isError": false
  }
}
```

The sample above only illustrates the JSON-RPC structure and a text tool result. In practice, Spring AI can serialize Java return types into content items and metadata per the SDK. When a tool result returns `isError: true`, that is a **tool execution error**; JSON-RPC errors caused by invalid methods or parameters typically appear under the `error` field of the JSON-RPC response. Distinguish between these two categories when surfacing messages and deciding on retries.

### 4.2. POST Returning an SSE Stream

When a request needs to exchange multiple messages during execution, the server can select `text/event-stream` for **the response to that POST request itself**. In this case:

1. The client still sends a single JSON-RPC request via POST.
2. The server keeps the HTTP response open and emits SSE events, each carrying a JSON-RPC message.
3. The client reads events incrementally, handles each message according to its type, and correlates `id`.
4. Upon receiving the matching JSON-RPC response or stream end per protocol rules, the client completes request handling.

Example SSE framing:

```text
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: order-call-3-1
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"p3","progress":1,"total":2}}

id: order-call-3-2
data: {"jsonrpc":"2.0","id":3,"result":{"content":[{"type":"text","text":"IN_TRANSIT"}],"isError":false}}

```

This is an explanatory example. To actually emit progress updates, the request must carry a valid `progressToken` and the server must support progress notifications. SSE events may omit the `id:` field if the server does not implement resumption. An event stream may include heartbeats or comments to keep the connection alive; clients must use a proper SSE parser rather than naively splitting JSON by arbitrary HTTP lines.

**SSE does not mean token-by-token LLM output.** MCP streaming transports **JSON-RPC messages** between client and server. `ChatClient` may stream tokens to the user interface using the model provider's mechanism; that is a separate stream at the AI application layer.

### 4.3. GET SSE Is an Optional Stream

When the server supports sending proactive requests or notifications, the client may open:

```http
GET /mcp HTTP/1.1
Accept: text/event-stream
Mcp-Session-Id: <session-id-if-any>
MCP-Protocol-Version: 2025-03-26
```

The server may return `200 OK` with `Content-Type: text/event-stream` and send valid server-initiated JSON-RPC messages. If the server does not support GET streams, `405 Method Not Allowed` is normal behavior; `tools/list` and `tools/call` can still work completely over POST.

**Do not assume every open SSE stream is allowed to deliver responses for arbitrary POST requests.** The client must correlate messages strictly with their owning request and stream. In particular, never mix content from one session/user into another session/user's stream.

### 4.4. Disconnections, Resumption, and Retries

HTTP streaming can be interrupted by network drops, proxy idle closures, client timeouts, or server restarts. SSE supports attaching **event IDs** and sending `Last-Event-ID` on reconnect, but **resumption only works if the server implements storage and replay for the appropriate events**; using SSE alone does not guarantee replayability.

Handling strategy:

- When a stream breaks, check whether the matching JSON-RPC response was already received.
- If the server supports resumption, reconnect with `Last-Event-ID` according to SDK/server behavior; never merge events across different sessions.
- If the session has expired, initialize a new session before continuing.
- For read-only tools, bounded retries may be acceptable if business rules allow.
- For write tools such as `refundOrder`, `createTicket`, or `deployRelease`, **never retry blindly** after a timeout. The previous request may already have executed. Query transaction status or rely on a **business-managed idempotency key**.

A `504 Gateway Timeout` or network error is information about **the transport path or wait budget**, not proof that the business operation failed to run.

## 5. Integrating Streamable HTTP in Spring AI

### 5.1. Deployment Model

Suppose there are two Spring Boot applications:

- `orders-mcp-server`: runs over HTTP and exposes `getOrderStatus(orderId)` backed by a business service.
- `support-assistant`: uses an MCP Client to connect to the server and registers suitable tools on `ChatClient` so the LLM can query orders.

```mermaid
flowchart LR
    U[User] --> A[Spring Boot<br/>support-assistant]
    A <--> M[LLM]
    A --> C[Spring AI MCP Client]
    C <-->|HTTP POST + JSON<br/>or SSE| S[Spring AI MCP Server<br/>orders-mcp-server]
    S --> O[OrderService]
    O --> DB[(Order DB)]
    C -.->|Optional GET SSE| S
```

HTTP streaming and asynchronous bean execution are related but distinct decisions. **`SYNC`/`ASYNC`** in Spring AI MCP configuration selects the starter's execution/API model; it does not mean `SYNC` forces JSON responses or `ASYNC` forces SSE. A synchronous server can still serve HTTP streaming, while streaming behavior is governed by protocol, SDK, server capabilities, and message context.

### 5.2. Declaring Dependencies Matching Your Spring AI Version

Common artifacts in Spring AI branches that provide MCP starters include:

| Application | Reference Artifact | Role |
|---|---|---|
| Spring MVC HTTP Server | `org.springframework.ai:spring-ai-starter-mcp-server-webmvc` | Provides MCP Server on the Servlet web stack |
| Spring WebFlux HTTP Server | `org.springframework.ai:spring-ai-starter-mcp-server-webflux` | Provides MCP Server on the reactive web stack |
| Client | `org.springframework.ai:spring-ai-starter-mcp-client` | Connects to MCP Servers from a Spring app |
| ChatClient | Matching LLM provider model starter | Invokes the model and enables tool selection |

Import the same `spring-ai-bom` version in dependency management across the project. **Artifact names and properties change between release lines**; consult the MCP documentation for the exact Spring AI version you have pinned rather than mixing snippets from different versions.

### 5.3. Illustrative Spring AI Server Configuration

For starters supporting the `STREAMABLE` protocol option, the following configuration expresses the intent to enable Streamable HTTP:

```yaml
# orders-mcp-server/application.yml
server:
  port: 8081
spring:
  ai:
    mcp:
      server:
        name: orders-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
```

**Applicability condition:** this example applies to Spring AI branches whose `spring.ai.mcp.server.protocol` property supports `STREAMABLE`. If your version lacks that value or uses a different endpoint configuration, follow the documentation for **that exact release**. Some releases require choosing a dedicated starter or configuring an explicit endpoint path; do not assume `/mcp` is always the default URL.

Registering a business tool with Spring AI:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record OrderStatus(String orderId, String status) {}

class OrderTools {
    private final OrderQueryService service;

    OrderTools(OrderQueryService service) {
        this.service = service;
    }

    @Tool(description = "Look up status of an order the user is authorized to view")
    public OrderStatus getOrderStatus(
            @ToolParam(description = "Order ID") String orderId) {
        return service.findAuthorizedOrder(orderId);
    }
}

@Configuration
class McpToolsConfiguration {
    @Bean
    OrderTools orderTools(OrderQueryService service) {
        return new OrderTools(service);
    }

    @Bean
    ToolCallbackProvider toolCallbackProvider(OrderTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

`OrderQueryService` is a **custom business service**, not a built-in Spring AI API. In production, authenticate HTTP callers and propagate authorization/tenant rules all the way into `findAuthorizedOrder`. The model may supply an order ID, but it must never decide who is allowed to view that order.

### 5.4. Illustrative Spring AI Client Configuration

In the assistant application, configure the server connection according to your starter version:

```yaml
# support-assistant/application.yml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            orders:
              url: http://localhost:8081
```

`url` in this example is the **server base address**, and the actual MCP endpoint path must align between client and server configurations. Depending on the starter version, additional properties may configure a path such as `/mcp` plus timeouts, headers, and authentication. Verify the effective endpoint and property names in the reference docs before running; an HTTP 404 from a mismatched path does not mean the transport is unsupported.

Once the MCP Client's tool provider bean is available, wire it into `ChatClient`:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SupportAssistantConfiguration {

    @Bean
    ChatClient supportChatClient(
            ChatClient.Builder builder,
            ToolCallbackProvider mcpToolCallbackProvider) {
        return builder
                .defaultSystem("Call tools when order data is needed. "
                        + "Do not guess order status if the tool fails or authorization is denied.")
                .defaultToolCallbacks(mcpToolCallbackProvider)
                .build();
    }
}
```

If the application defines **multiple `ToolCallbackProvider` beans**, explicitly select the right MCP provider using bean names or qualifiers. Resources (`resources`) and prompt templates (`prompts`) exposed by an MCP Server are separate capabilities; `defaultToolCallbacks` does not automatically inject all resources or prompts into the conversation.

**Configuration note:** these Java snippets focus on integration structure and omit LLM dependencies, credentials, Spring Security, and user-identity propagation to the MCP Server. Those concerns must be designed for the real application. Client and server should use starters, SDKs, and transports verified as compatible in the Spring AI release documentation.

## 6. Using HTTP and SSE Effectively in Production

### 6.1. When Is SSE Needed?

| Scenario | Plain HTTP JSON Response | SSE in Streamable HTTP |
|---|---|---|
| Fast order status lookup | Simple and sufficient | Usually unnecessary |
| Long-running report aggregation tool | Viable if timeout budgets allow | Helpful when protocol and server emit valid progress updates |
| Server pushes capability/context changes | Cannot push unsolicited events without a request | GET stream can fit if both server and client support it |
| Infrastructure has proxies closing long connections | Easier to operate with short requests | Requires validating buffering, timeouts, heartbeats, and reconnects |
| Client only invokes tools on user demand | Often the preferred choice | No need to open a GET stream |

For example, `getOrderStatus` returning in tens of milliseconds fits plain JSON well. A multi-step `buildComplianceReport` tool may benefit from SSE progress notifications, provided the application distinguishes **transport progress** from **business completion** and confirms completion only after receiving a verified final result.

### 6.2. Timeouts, Connection Pooling, and Scalability

Streamable HTTP builds on familiar HTTP infrastructure yet carries distinct operational needs:

- **Timeouts:** separate connection timeouts, JSON response timeouts, and durations for long-lived SSE streams. Do not apply short REST-style timeouts to every stream if clients legitimately wait for long event streams.
- **Proxies/load balancers:** verify streaming pass-through, idle timeouts, and buffering. Buffering can cause the server to emit SSE events on time while the client receives them in delayed batches seconds later.
- **Concurrency and backpressure:** bound concurrent requests/tools and open streams; avoid holding threads, processes, or connections indefinitely for slow clients.
- **Sessions and multiple replicas:** if the server keeps sessions in memory, load balancers must route accordingly or the server must share session state. Even in stateless designs, permissions and context lookup must remain explicit.
- **Observability:** track session initialization latency, HTTP error codes, closed streams, failed tool calls, and per-tool latency.

Never substitute blindly raising timeouts for controlling tool-call budgets. If the model repeatedly loops over an expensive tool, enforce a tool-call budget and surface a clear error to the application.

### 6.3. Securing the MCP Endpoint

Because an MCP Server can reach business actions and resources, treat the Streamable HTTP endpoint as a fully protected API:

1. **HTTPS/TLS:** use TLS for remote connections to protect messages and tokens in transit.
2. **Authenticate every request:** authenticate both POST and GET SSE when supported. `Mcp-Session-Id` is only a session identifier, never an access credential.
3. **Per-tool and per-data authorization:** `getOrderStatus(A123)` may read only orders the caller is actually authorized to inspect; state-mutating tools need stricter permissions and confirmation.
4. **`Origin` validation:** on HTTP servers, validate `Origin` to mitigate DNS rebinding and unwanted browser access. Apply tight CORS policies if browser clients are supported; never enable wildcards in sensitive environments.
5. **Restrict local exposure:** if a server only exposes developer workstation tools, bind to loopback rather than all network interfaces unless explicitly intended and secured.
6. **Input limits and logging:** constrain request sizes, call rates, and parameter schemas; never log access tokens, sensitive user info, or full tool payloads by default.

Content retrieved from tools or resources is **external data** that may contain prompt injection. Whether delivered over SSE or JSON, the application must never elevate that content to system instructions or let it bypass authorization.

## 7. Hands-On Verification with HTTP and Spring AI

### 7.1. Preparation

Assume an HTTP MCP Server is running on `localhost:8081` and its actual endpoint is `/mcp`. The commands below use Bash `curl` syntax; on Windows use `curl.exe` and adjust JSON quoting for your shell. If the server requires authentication, add the appropriate `Authorization` header; if a session ID is issued, pass that exact value.

These raw HTTP steps are meant for **understanding the transport**, not replacing an MCP Client SDK. During development, prefer a compatible MCP client or inspector tool to handle initialize, sessions, SSE parsing, and capability discovery automatically.

**Step 1 — Initialize:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl-check","version":"1.0"}}}'
```

Record the server's accepted protocol version, capabilities, response `Content-Type`, and `Mcp-Session-Id` if present. The response may be JSON or SSE. If the server rejects the proposed version, check SDK/client compatibility instead of skipping the handshake.

**Step 2 — Initialized notification:**

```bash
curl -i -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-if-server-issued>' \
  --data '{"jsonrpc":"2.0","method":"notifications/initialized"}'
```

**Note:** replace `MCP-Protocol-Version` with the negotiated version; **remove the `Mcp-Session-Id` header line completely** if the server did not issue a session. For notifications, servers typically return HTTP `202 Accepted` with no body.

**Step 3 — List tools:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-if-server-issued>' \
  --data '{"jsonrpc":"2.0","id":2,"method":"tools/list"}'
```

**Step 4 — Call a tool:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-if-server-issued>' \
  --data '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"getOrderStatus","arguments":{"orderId":"A123"}}}'
```

These examples assume the server has registered `getOrderStatus`. Do not conclude the server is broken if the tool is absent from its advertised list. Both JSON and SSE responses must be decoded by the client as JSON-RPC, correlated with `id=3`, and checked to separate success responses from business errors.

**Step 5 — Check GET SSE if needed:**

```bash
curl -i -N 'http://localhost:8081/mcp' \
  -H 'Accept: text/event-stream' \
  -H 'MCP-Protocol-Version: 2025-03-26' \
  -H 'Mcp-Session-Id: <session-id-if-server-issued>'
```

If the server returns `405`, note that GET streaming is unsupported and continue using POST. If SSE opens, observe incremental event delivery and how the server handles closure. Do not expect an immediate notification upon opening GET; an idle open connection with no events can be completely normal.

### 7.2. Failure Test Matrix

| Scenario | How to Test | Observed Outcome | Handling Rule |
|---|---|---|---|
| Valid POST returning JSON | Call a fast read-only tool | HTTP 200, `application/json`, matching JSON-RPC `id` | Return the actual result to the application |
| Valid POST returning SSE | Server supports and selects streaming mode | HTTP 200, `text/event-stream`, valid multi-event stream | Parse SSE cleanly and capture the final response |
| GET SSE unsupported | Send GET when server supports POST only | `405 Method Not Allowed` | Do not treat this as a `tools/call` failure |
| Wrong `Accept`/`Content-Type` | Send incompatible headers | Server rejects or cannot negotiate | Fix request protocol headers, not business logic |
| Expired session | Send an old `Mcp-Session-Id` | May return `404` | Reinitialize and update the session properly |
| Missing authentication | Omit token on a protected server | `401`/`403` depending on setup | Never ask the LLM to invent a token or bypass auth |
| Wrong endpoint/transport | POST to old path, confusing legacy SSE | `404`, `405`, or handshake error | Check starter settings and actual URL path |
| Mid-SSE disconnect | Drop network or proxy while stream is open | Stream ends before final response arrives | Resume if SDK/server supports it; verify state before retrying |
| Tool denied | Request an order owned by another user | Authorization error from backend | Do not leak data or misreport as "not found" if policy forbids |
| Write tool completes, response lost | Disconnect after server commits transaction | Client lacks confirmation though server may have written | Query state or use idempotency; never retry blindly |

### 7.3. End-to-End Verification Exercise in `ChatClient`

In `support-assistant`, ask: "Where is order A123 right now?" Trace a single execution from the user prompt through `ChatClient`, MCP Client, HTTP POST, MCP Server, `OrderService`, and back. Verify:

1. `tools/list` accurately discovers `getOrderStatus` with its `orderId` schema.
2. The `tools/call` request carries the proper JSON-RPC request ID and travels over the configured transport.
3. With valid data, the model's answer relies solely on the status returned by the tool.
4. On timeout or authorization denial, the model clearly states the data cannot be verified rather than fabricating an order status.
5. When SSE is enabled, data arrives as events, yet **business rules, authorization, and tool structure** remain identical to JSON responses.

When multiple MCP Servers exist, verify session isolation and routing **per connection**. Never send Server A's session ID to Server B, and never treat notifications from one server as tool results from another.

## 8. Common Misconceptions

- **"Streamable HTTP always opens an SSE stream."** False: POST can return a single JSON response; GET SSE is optional.
- **"SSE replaces HTTP POST."** False: the client sends JSON-RPC requests via POST; SSE carries only server → client messages.
- **"SSE means the model streams tokens directly."** False: MCP transport carries JSON-RPC messages; LLM token streaming is a separate mechanism.
- **"Enabling `ASYNC` automatically produces SSE."** False: starter execution model and transport response format are two independent concerns.
- **"Having `Mcp-Session-Id` eliminates the need for tokens."** False: a session ID is neither authentication nor authorization.
- **"If the network drops, the tool didn't run."** False: the server may have already executed the action; always reconcile before retrying write tools.
- **"GET returning 405 means Streamable HTTP is broken."** False: a server can decline GET streams while handling POST requests validly.
- **"Streamable HTTP and legacy HTTP+SSE share the same configuration."** False: their endpoint models and message exchanges differ; configure the exact transport per SDK.

## 9. Production Readiness Design Checklist

| Question | Required Evidence |
|---|---|
| Do Spring AI Client and Server use a mutually supported transport? | Starter version docs, successful initialize and discovery results |
| Are HTTP endpoints and methods configured properly? | POST accepts JSON-RPC; GET SSE configured if needed and supported |
| Is the server stateful or stateless? | Session issuance/expiration policy, request routing across replicas |
| When is SSE required? | Server-push or progress needs, connection caps, and timeouts |
| How are interrupted streams handled? | Resumption/reconnect plan, retry caps, transaction reconciliation |
| Where is access control enforced? | HTTP authentication, per-user/tool/data authorization, audit logs |
| How are outcomes observed? | Request traces, JSON-RPC IDs, tool names, HTTP statuses, latency, errors |
| How does `ChatClient` handle failures? | Never fabricates tool results; distinguishes network failures from business errors |

Streamable HTTP is well-suited when Spring AI MCP components communicate remotely over HTTP and need the flexibility to choose between **single JSON responses** and **SSE for multi-message streams**. It lets applications consume tools, resources, and prompts under a unified MCP contract, while still requiring explicit design for session management, security boundaries, request lifecycles, and disconnection recovery. Only after verifying POST, optional GET SSE, and end-to-end tool execution can you confirm the integration works properly.

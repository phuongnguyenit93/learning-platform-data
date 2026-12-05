# Handling Dropped Connections and Stream Resumption When Supported

## 1. The Problem When Running an MCP Server over HTTP

An AI assistant using **Spring AI MCP** can call an MCP Server over HTTP to look up data, fetch resources, or run business operations. For a fast tool, the client sends a request and gets the result immediately. However, if an operation takes a long time, the server streams results over **Server-Sent Events (SSE)**, or the network is unstable, the connection may close before the client receives the final response.

For example, the `support-assistant` application calls the `generate_report` tool on `reports-mcp-server`. The server has already generated most of the report, yet a reverse proxy closes the SSE connection due to a timeout. The client sees only a network error. That **does not prove** the tool never ran, failed to finish, or was canceled. If the client automatically resends a write tool, the system might create two reports or duplicate a transaction.

In the **Deploying an MCP Server over HTTP** chapter, this lesson examines two questions:

1. How should a Spring application detect and handle dropped connections, timeouts, or expired sessions?
2. When supported by the MCP Server and SDK, how can the client perform **SSE stream resumption** to recover missed events?

After this lesson, you will be able to distinguish **HTTP connections**, **MCP sessions**, **SSE streams**, **JSON-RPC calls**, and **business state**; design reconnect/retry policies; describe how to store and replay SSE events safely; and write integration tests for Spring AI MCP Server/Client, including when using tools, resources, and prompts under the same MCP contract.

## 2. Distinguish Five State Layers When a Connection Drops

```mermaid
flowchart TD
    U[User requests task] --> A[Spring AI ChatClient / MCP Host]
    A --> C[MCP Client]
    C -->|HTTP POST tools/call| S[MCP Server]
    S --> B[Business Spring Service]
    B --> D[(Database / Job Store)]
    S -->|JSON or SSE| C
    X{HTTP connection dropped} -.-> C
    X -.-> S
    C --> R{Can outcome be verified?}
    R -->|Resumable| E[GET with Last-Event-ID]
    E --> S
    R -->|Not resumable| Q[Query business status]
    Q --> B
```

| Layer | Identifier or Signal | When Connection Drops, What May Still Exist? |
|---|---|---|
| HTTP request/connection | HTTP status, socket, timeout | The connection may die while the server is still processing or has already written data |
| SSE stream | Events `id:`, `data:`; `Last-Event-ID` | Transmission was cut; events can be replayed if the server implements storage and resume |
| MCP session | `Mcp-Session-Id` if issued by server | Session may remain valid even though an HTTP request ended; or it may have expired |
| JSON-RPC request | `id` field in JSON-RPC, e.g., `id: 42` | Sent tool call may still be running; client may have missed the response |
| Business transaction | `operationId`, job status, idempotency key | Business work may not have started, be running, or have completed independently of HTTP |

**Operational principle:** a failed SSE read only indicates the transport connection was interrupted. To determine the business outcome, you need a verified final JSON-RPC response or a status query against the business system.

### 2.1. Disconnect Scenarios to Recognize

- **Before sending the request:** TCP/TLS connection failed, DNS wrong, or server not running. Usually there is no evidence the server received the tool call.
- **After sending the request but before receiving a response:** client timeout or proxy returns `502`/`504`. Unknown how far the server processed it.
- **Mid-SSE stream:** client received some events, but not the final JSON-RPC response. Recoverable via resumption only if supported by the server.
- **After receiving the final response:** operation is confirmed at the MCP level; a subsequent connection close must not be misinterpreted as a failure of the completed tool.
- **Session deleted or expired:** new requests no longer belong to a valid session. Typically requires re-initialization and capability discovery; never blindly resend tools whose status is unknown.
- **Server process restart:** connections are certainly lost; whether resumption works depends on whether state/session/event stores survive restarts.

## 3. Streamable HTTP and SSE Fundamentals

### 3.1. A Tool Call May Return JSON or SSE

With **Streamable HTTP**, the MCP Client sends JSON-RPC messages via **HTTP POST** to the MCP endpoint. When a JSON-RPC request requires a response, the server can return `application/json` with a single JSON-RPC response or `text/event-stream` with SSE events carrying JSON-RPC messages. Client-sent JSON-RPC notifications are typically acknowledged with an empty-body HTTP `202 Accepted`.

```mermaid
sequenceDiagram
    participant C as MCP Client
    participant S as MCP HTTP Server
    C->>S: POST /mcp (tools/call id=42)
    alt Normal response
        S-->>C: 200 application/json, response id=42
    else SSE response
        S-->>C: 200 text/event-stream
        S-->>C: SSE event 1
        S-->>C: SSE event 2
        S-->>C: JSON-RPC response id=42
    end
```

SSE in MCP carries **JSON-RPC messages**, not language model tokens. A `ChatClient` may stream LLM text to a UI, but that is a separate stream from SSE between the MCP Client and MCP Server.

### 3.2. GET SSE Is an Optional Capability

An MCP Server may support **HTTP GET** on the same MCP endpoint so the client can open an SSE stream for server-initiated messages. If the server does not support GET streams, returning `405 Method Not Allowed` is normal; POST tool calls can still work fine.

In designs supporting **resumption**, the client can issue **GET with `Last-Event-ID`** to ask the server to replay events after a previously received checkpoint. This requires a **server-side event storage and recovery mechanism**; merely enabling HTTP or returning SSE is insufficient.

### 3.3. Example of SSE with Event IDs

An illustrative streaming response to a `tools/call` request:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: run-42-001
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"job-42","progress":25,"total":100}}

id: run-42-002
data: {"jsonrpc":"2.0","method":"notifications/progress","params":{"progressToken":"job-42","progress":75,"total":100}}

id: run-42-003
data: {"jsonrpc":"2.0","id":42,"result":{"content":[{"type":"text","text":"Report is ready"}],"isError":false}}

```

This is a **format example**. Progress notifications are valid only when the client proposed/supplied a progress token and relevant capabilities allow them. Not every Spring AI server emits progress events, attaches `id:`, or supports stream resumption. The event ID here is an illustrative server-generated string; do not confuse it with JSON-RPC `id=42`.

Suppose the client processed and saved `run-42-001`, then the connection dropped before receiving `run-42-002`. When resumption is implemented, the reconnect request may look like:

```http
GET /mcp HTTP/1.1
Host: localhost:8081
Accept: text/event-stream
Last-Event-ID: run-42-001
Mcp-Session-Id: <session-id-if-issued-by-server>
MCP-Protocol-Version: <negotiated-protocol-version>
Authorization: Bearer <token-if-required>
```

The server identifies the client's session/stream, validates permissions, locates stored events, and can replay events after `run-42-001`. If event `run-42-003` (the final response) is also stored, the client can receive the response **without re-invoking** `tools/call`.

## 4. How Does Resumption Work?

### 4.1. Conditions for Resuming a Stream

In the Streamable HTTP model, **resumption is an optional capability**, not a default MCP guarantee. All of the following practical conditions must hold:

1. The server uses SSE and attaches **event IDs** to events that may need recovery.
2. The server stores events along with session/stream associations, governed by appropriate capacity and retention policies.
3. The server supports replay queries by `Last-Event-ID` on GET requests when resuming a stream.
4. The client persists the ID of the **last safely processed event** and reconnects to the right MCP endpoint/session and protocol version.
5. The session and access permissions remain valid; replayed events must belong strictly to the stream, session, and authorized user.
6. Both client and server/SDK provide compatible support; if the SDK lacks resumption hooks or mechanisms, never assume simply adding a header will make it work.

Supporting GET SSE for proactive server notifications **does not automatically imply** replaying an old POST stream. During implementation, specifically test disconnecting a POST SSE stream and reconnecting using the SDK in use.

### 4.2. Notes on Event ID Scope

Event IDs should be generated so they do not collide across resumable streams within the same session. A server must guarantee **it never replays messages from another stream** just because a client sends an arbitrary ID. With multiple replicas, the event store needs routing or shared storage; if events live only in one pod's RAM and the load balancer routes the client to another pod, resumption will fail.

| ID Type | Purpose | Used to Resume SSE? |
|---|---|---|
| `id` in JSON-RPC request | Correlate request/response | No; the same request ID does not locate missed events |
| SSE `id:` | Mark an event on a stream | Yes, when stored by the server and `Last-Event-ID` is supported |
| `Mcp-Session-Id` | Identify server-issued MCP session | Context metadata; not a resume cursor by itself |
| `operationId` | Track work in a business service | Used to query job/transaction status, not an SSE offset |
| Idempotency key | Prevent duplicate write execution | Does not replace SSE event IDs |

### 4.3. Conditional Recovery Flow

```mermaid
flowchart TD
    A[Receive SSE event and save last processed event ID] --> B{Did SSE stream end abnormally?}
    B -->|No| Z[Complete on valid response]
    B -->|Yes| C{Received final JSON-RPC response?}
    C -->|Yes| Z
    C -->|No| D{Do Server/SDK support resumption?}
    D -->|Yes| E[Verify session validity and reconnect]
    E --> F[GET + Last-Event-ID]
    F --> G{Replay succeeded?}
    G -->|Yes| H[Deduplicate events, receive final response]
    H --> Z
    G -->|No| I[Query business status / report uncertain]
    D -->|No| I
    I --> J{Is tool safe to retry?}
    J -->|Read-only with bounded retry| K[Retry per policy]
    J -->|Write or unknown status| L[Reconcile using operation ID/idempotency]
```

Before receiving the final JSON-RPC response, the client should not announce “execution failed” solely because the connection dropped. Uncertainty must be surfaced clearly to the application or user.

### 4.4. Replay Can Deliver Duplicate Events

After reconnecting, a client may receive an event it had just processed before the network drop (e.g., an internal checkpoint hadn't been flushed yet). Therefore, the receiver should persist the **last processed event**, compare event IDs, and handle events idempotently where needed. Likewise, never apply an event ID from session A to session B, nor treat an SSE event from another tool call as the response to the current request.

MCP resumption aims at **transport message recovery**; it does not create an exactly-once guarantee for business actions. A replayed result event does not mean the service should execute the business action again.

## 5. Designing a Fault-Tolerant HTTP MCP Server

### 5.1. Separating Transport, Sessions, and Business Logic

```mermaid
flowchart LR
    C[MCP Client] <-->|POST / GET SSE| H[Spring HTTP Transport]
    H <--> S[Session Manager]
    H <--> E[Optional Event Store]
    H --> M[MCP Tool Handler]
    M --> W[Spring Service]
    W <--> J[(Job Store / DB)]
    E <--> P[(TTL Memory / Redis / DB)]
```

**Transport:** accepts POSTs, maintains SSE connections, and handles disconnects; it should never be the authority deciding whether an order has completed.

**Session manager:** manages server-issued sessions, lifetimes, access control, and relationships between sessions and HTTP requests. A session may stay alive after a stream drops; each SDK version has its own policy.

**Event store (if resumption is supported):** stores replayable messages keyed by session/stream and event ID. Enforce TTLs, max event counts, memory limits, and cleanup on session expiry. Never persist full sensitive payloads indefinitely.

**Service/job store:** tracks `PENDING`, `RUNNING`, `SUCCEEDED`, and `FAILED` from actual state. An HTTP call may drop while background work continues, depending on application design and SDK cancellation behavior.

### 5.2. Event Store Design Sketch

**Design-level data model** for illustration, not a built-in `EventStore` API guaranteed across all Spring AI versions:

```text
StoredMcpEvent
  sessionId       session identifier, if any
  streamId        original stream identifier
  eventId         unique ID within transport scope
  sequence        event order within stream
  jsonRpcPayload  sent JSON-RPC payload
  createdAt       creation timestamp
  expiresAt       expiration timestamp
  ownerKey        recipient authorization binding info
```

Recommended write and replay flow:

1. Generate the event ID and persist the payload before or atomically with emitting to the stream, using an appropriate consistency mechanism.
2. Record the binding between event, session, stream, and authenticated identity.
3. On GET with `Last-Event-ID`, verify session and permissions before querying events.
4. Locate the exact original stream and emit **events after the received cursor** in order.
5. If events have expired, the session is invalid, or the server lacks resume support, return a clear SDK-compliant status/error rather than leaking data from the wrong stream.
6. Evict or expire events per retention policy; track replay counts to monitor operational errors.

To limit sensitive exposure, store only the minimum payload required for recovery. Conversely, storing event IDs without payloads is generally **insufficient** to replay a response; weigh this against your actual recovery goals.

### 5.3. Do Not Assume Background Work Continues After Disconnect

The server may cancel processing when a client disconnects, let the task run to completion, or offload the task to a separate job. Behavior depends on the SDK, Reactor/Servlet stack, cancellation hooks, timeouts, and whether the app dispatches work to a worker queue. For long-running tasks, manage them with a queryable `operationId` instead of relying on an HTTP connection staying open forever.

A report-generation workflow typically splits into two tools:

| Tool | Nature | Minimum Output |
|---|---|---|
| `start_report` | Initiates job, uses idempotency key and permissions | `operationId`, status `QUEUED` or `RUNNING` |
| `get_report_status` | Read-only job status check | `operationId`, `status`, `resultUri` if finished |

When a stream drops or cannot resume, the client queries `get_report_status` instead of blindly calling `start_report` again. Even when a server does not support resumption, the job/status pattern cleanly solves business reconciliation.

## 6. Spring AI MCP HTTP Server and Client Examples

### 6.1. Choosing Dependencies and Versions

For Spring Boot applications, starters in MCP-enabled Spring AI releases typically include:

| Role | Reference Dependency | Notes |
|---|---|---|
| MCP Server via Spring MVC | `org.springframework.ai:spring-ai-starter-mcp-server-webmvc` | Servlet/Web MVC, appropriate HTTP transport config |
| MCP Server via WebFlux | `org.springframework.ai:spring-ai-starter-mcp-server-webflux` | Reactive HTTP stack |
| MCP Client | `org.springframework.ai:spring-ai-starter-mcp-client` | Connects to MCP Server |
| Conversational app | Matching model starter | Lets `ChatClient` call LLMs and use tools |

Import the `org.springframework.ai:spring-ai-bom` for a Spring AI version verified compatible with your Spring Boot and JDK versions. **Starter names, properties, and stream resumption support vary across Spring AI/MCP Java SDK versions**; the configuration snippets below are starting points for lines with matching features. Never assume that seeing SSE in an HTTP response means the starter already includes an event store and reconnect API.

### 6.2. Configuring a Streamable HTTP Server

For Spring AI versions whose server protocol property supports `STREAMABLE`, reference config:

```yaml
# reports-mcp-server/application.yml
server:
  port: 8081
spring:
  ai:
    mcp:
      server:
        name: reports-mcp
        version: 1.0.0
        type: SYNC
        protocol: STREAMABLE
```

This example only shows selecting **Streamable HTTP**; it **does not enable resumption**. Check your version's documentation to see which endpoint the server exposes (typically `/mcp`), whether it issues session IDs, and whether GET SSE and event resumption are supported. If the SDK requires registering a custom event store or handler, configure it via documented APIs; never invent a property like `resumption.enabled=true` hoping it works.

### 6.3. Spring Tool Calling a Durable Stateful Service

For disconnect-prone tasks, business logic should manage jobs. Below is a **Java design-boundary pattern**, where `ReportJobService` and the records are defined by your application:

```java
import org.springframework.ai.tool.annotation.Tool;
import org.springframework.ai.tool.annotation.ToolParam;
import org.springframework.stereotype.Component;

record StartReportResult(String operationId, String status) {}
record ReportStatusResult(String operationId, String status, String resultUri) {}

@Component
class ReportTools {

    private final ReportJobService jobs;

    ReportTools(ReportJobService jobs) {
        this.jobs = jobs;
    }

    @Tool(description = "Create or retrieve a report request by deduplication key")
    public StartReportResult start_report(
            @ToolParam(description = "Unique application-side request key") String requestKey,
            @ToolParam(description = "Authorized report type code") String reportType) {
        // Service checks permissions and processes requestKey per idempotency rules.
        return jobs.startOrGetExisting(requestKey, reportType);
    }

    @Tool(description = "Check report status by operation ID")
    public ReportStatusResult get_report_status(
            @ToolParam(description = "Server-issued operation ID") String operationId) {
        return jobs.findAuthorizedStatus(operationId);
    }
}
```

`ReportJobService` is a class **you must implement** using transactions, a database, or a queue. Never delegate idempotency key generation to the LLM: `requestKey` should be created or validated by the application layer, bound to actor/tenant and business parameters. If the model invents a fresh key on every retry, deduplication breaks down.

Register the tools with the MCP Server via a provider:

```java
import org.springframework.ai.tool.ToolCallbackProvider;
import org.springframework.ai.tool.method.MethodToolCallbackProvider;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class McpReportToolsConfiguration {
    @Bean
    ToolCallbackProvider reportToolCallbacks(ReportTools tools) {
        return MethodToolCallbackProvider.builder()
                .toolObjects(tools)
                .build();
    }
}
```

The Java snippets above only demonstrate **tool orchestration**, not transport-level event replay logic. Actual resumption registration APIs depend on the MCP SDK in your version; writing tools alone does not make GET `Last-Event-ID` work.

### 6.4. Configuring the MCP Client

In the `support-assistant` application, configure the connection following common Spring AI patterns:

```yaml
spring:
  ai:
    mcp:
      client:
        type: SYNC
        streamable-http:
          connections:
            reports:
              url: http://localhost:8081
```

Cross-check `url`, endpoints, and session properties against your exact starter version. Some configurations allow specifying custom MCP paths, timeouts, authentication, and HTTP transport clients; where absent, use extension points supported by the SDK. **`type: SYNC` does not prevent using SSE**; API execution style and transport response format are orthogonal axes.

Once MCP callbacks are wired into `ChatClient`, the app can let the model pick `get_report_status` or `start_report`; connection-error handling still belongs in the MCP Client/host and service. Never let the model proclaim “the report is complete” when only 75% progress or an HTTP 200 without a final result was received.

## 7. Client-Side Reconnect, Retry, and Idempotency Policies

### 7.1. Decision Rules After Disconnect

| Observed Condition | Client Action | Rationale |
|---|---|---|
| Final JSON-RPC tool response received | Complete request and store result | Confirmed at the MCP level |
| SSE dropped after event ID, server supports resume | Reconnect via SDK-supported path and `Last-Event-ID` | Fetch missed events without re-invoking the tool |
| SSE dropped, server lacks resume support | Return uncertain status; query business status if available | Cannot determine outcome from transport |
| Session no longer valid | Re-initialize and re-discover capabilities; reconcile prior call | A new session does not automatically restore prior work |
| Read-only tool, no side effects | Bounded retry with same arguments after classifying error | Read retries are generally safer |
| Write tool or unknown idempotency | Query `operationId`; reuse same idempotency key if retrying | Prevent duplicate transactions |
| `401`/`403` error | Fix permissions/credentials instead of retrying in a loop | Auth errors cannot be fixed by reconnecting |

### 7.2. Backoff and Retry Budget

A general retry strategy can combine **exponential backoff with jitter**, a maximum retry count, an overall timeout budget, and immediate stop on non-retryable errors. Illustrative example for transient connection failures on a **read-only tool**:

| Next Attempt | Illustrative Delay Before Jitter | Condition |
|---|---|---|
| 1 | 250 ms | Only for transient network/5xx errors |
| 2 | 500 ms | Request remains within time budget |
| 3 | 1,000 ms | Stop if budget exceeded or `401`/`403` received |

This is an illustrative application policy, not a Spring AI SDK default. Retries must depend on **error classification and tool semantics**, never blindly re-sending `tools/call` on every exception.

### 7.3. Resuming Events Does Not Mean Business Retry

For a write tool, distinguish three distinct actions:

1. **Reconnect SSE:** reopen the receive channel from an event ID; goal is to fetch results already sent or in flight.
2. **Query status:** call a read-only status tool using an operation ID; goal is to learn how far the work progressed.
3. **Retry command:** request re-execution of business logic; permitted only when proven safe or backed by a service-enforced idempotency key.

An operational policy might permit step 1 or step 2 while restricting step 3. Remember that an MCP session is not an idempotency key, and a JSON-RPC request ID alone does not prevent duplicate calls.

## 8. Security and Consistency During SSE Recovery

### 8.1. Re-Authenticate Every Connection

An HTTP GET used for resumption is **a new network request**. The server must enforce authentication and authorization just like any other request, even when the client sends valid `Mcp-Session-Id` and `Last-Event-ID` headers. Those two headers are not proof of identity.

Key requirements:

- Use HTTPS over networks; configure strict `Origin` checks on the MCP HTTP server to mitigate DNS rebinding risks.
- Verify session/token, actor, and tenant before accessing the event store.
- Never treat unpredictable event IDs as access control. Even if an ID leaks, outsiders must remain blocked from reading events.
- Bound and protect payloads stored in the event store, especially if they include customer details, credentials, or sensitive tool outputs.
- Prevent cross-stream replay: events belonging to session/user A must never be emitted onto B's stream.
- Never log raw tokens/session IDs, sensitive parameters, or full SSE payloads into standard access logs.

### 8.2. Scaling Across Multiple Replicas

With two Spring Boot pods behind a load balancer, an SSE stream may be handled by pod A while reconnect hits pod B. If the event store resides in pod A's RAM, pod B cannot replay prior events. Two design approaches exist:

| Approach | Advantages | Risks or Conditions |
|---|---|---|
| Sticky sessions / routing back to origin instance | Minimal architecture change while origin stays alive | Cannot recover if origin instance dies; still requires TTL and access controls |
| Clearly scoped shared event store | Can resume across replicas if supported by SDK/app | Requires ordering consistency, memory caps, secure storage, and session management |

Do not assume Redis or a DB makes Spring AI support resumption automatically. **The transport SDK must know how to read/write that event store** using your version's API, and you must test failover when the load balancer switches replicas.

### 8.3. Observability and Alerts

To investigate dropped connections, track separated metrics:

- `mcp_http_requests_total` by method/status/endpoint (project-defined labels).
- Open SSE streams, streams closed prior to final response, and stream durations.
- Reconnect counts, resume success rates, unknown event ID errors, and expired-TTL events.
- Session expiration rates, `401`/`403` errors, `404`s, and `405`s when clients request GET SSE.
- Tool execution latencies and actual business job states, including commands running when clients disconnect.

These metric names are **naming suggestions**, not metrics auto-exported by Spring AI. Use correlation IDs in application logs to stitch together HTTP, JSON-RPC, tool calls, and operation IDs, while redacting sensitive identifiers.

## 9. Hands-On Lab: Simulating Disconnects and Recovery

### 9.1. Preparing the Environment

Run `reports-mcp-server` over HTTP and `support-assistant` via MCP Client. Use a fast read tool like `get_report_status` for baseline verification, then use a simulated long-running tool or one emitting progress events if supported by your SDK. If your Spring AI version lacks an event store/resumption, **exercise the non-resumable branch**, observe the error, and reconcile via the status tool; do not fake resumption behavior.

Verify the actual endpoint exposed by your starter before issuing raw HTTP calls. The examples below assume the MCP endpoint is `http://localhost:8081/mcp` and client/server support the illustrative protocol version `2025-03-26`.

**Step 1 — Initialize over HTTP:**

```bash
curl -i -N -X POST 'http://localhost:8081/mcp' \
  -H 'Content-Type: application/json' \
  -H 'Accept: application/json, text/event-stream' \
  --data '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"resume-lab","version":"1.0"}}}'
```

Record the negotiated protocol version and `Mcp-Session-Id` if issued. Complete initialization with `notifications/initialized`, then call `tools/list` via POST before invoking a tool. With raw HTTP, send the exact `MCP-Protocol-Version` and session headers required by the server.

**Step 2 — Call a tool via POST:**

```http
POST /mcp HTTP/1.1
Host: localhost:8081
Content-Type: application/json
Accept: application/json, text/event-stream
MCP-Protocol-Version: 2025-03-26
Mcp-Session-Id: <include-only-if-server-issued>

{"jsonrpc":"2.0","id":42,"method":"tools/call","params":{"name":"get_report_status","arguments":{"operationId":"RPT-42"}}}
```

Do not copy the session header placeholder verbatim if the server does not use sessions; replace `operationId` with a real ID from your test dataset. Use MCP Inspector or the MCP Client SDK when you want schema inspection and automatic SSE parsing.

**Step 3 — Induce a controlled failure:** close the client connection mid-SSE stream after one event, or configure a test proxy to terminate the connection early. Do not shut down the entire server if testing **resume while the server still holds events**; shutting down the server is a separate test for session loss and restart recovery.

**Step 4 — Resume if supported:** if your SDK/server persists event IDs and supports recovery, use the SDK's reconnect hook or issue a GET request with the saved `Last-Event-ID`. Protocol example:

```http
GET /mcp HTTP/1.1
Host: localhost:8081
Accept: text/event-stream
Last-Event-ID: run-42-001
MCP-Protocol-Version: 2025-03-26
Mcp-Session-Id: <include-only-if-server-issued>
```

A `GET` returning `405 Method Not Allowed` may simply mean the server does not offer a GET stream. If the server supports GET yet cannot replay the old ID, record the error code and SDK message; **do not assume** every server returns the same HTTP status code for this case.

**Step 5 — Business reconciliation:** query the status of job `RPT-42` via the read tool or backend service. If the work completed while the MCP response was lost, the application should surface the verified status from the service and avoid recreating the job unnecessarily.

### 9.2. Minimum Test Matrix

| Scenario | How to Trigger | Expected Outcome |
|---|---|---|
| Complete JSON response | Tool responds quickly | Client parses JSON-RPC response; no SSE resume needed |
| Uninterrupted SSE | Streaming tool, server supported | Events arrive in order; final response matches JSON-RPC ID |
| Interrupted SSE with resumption | Drop stream after first event; server retains events | GET `Last-Event-ID` receives missed events and response if within retention |
| Interrupted SSE without support | Server lacks event store/GET stream | Client reports uncertain; queries status tool or performs conditional retry |
| Drop after write tool completes | Cut response before client receives it | No duplicate transaction; reconciled via operation ID/idempotency |
| Expired session | Use stale session ID | Re-initialize; re-verify permissions/capabilities before new requests |
| Invalid or cross-user event ID | Send `Last-Event-ID` from another session | Server refuses to leak events; rejects or reports unable to resume |
| Server restart | Restart mid-stream | Recovers only if state and event store survive and SDK supports it; otherwise reconcile |
| Proxy closes idle SSE | Lower idle timeout, keep stream quiet | Detect disconnect, reconnect within budget; tune proxy if appropriate |
| GET SSE unsupported | Send GET to POST-only server | `405` is valid; POST tools remain functional |

### 9.3. Result Evaluation Criteria

The lab passes when:

1. `tools/list` and `tools/call` are verified before inducing network faults.
2. Logs/traces show the HTTP connection closing **before or after** the final JSON-RPC response.
3. JSON-RPC request IDs, SSE event IDs, session IDs, and operation IDs are accurately distinguished.
4. Resumption is demonstrated **only when** the SDK/server genuinely supports event storage and replay.
5. When unable to resume, the app displays an unverified status and queries business state instead of guessing.
6. For write tools, dropped connections do not increase transaction counts thanks to service-level idempotency.
7. Events cannot be retrieved using another user's session/event ID.

## 10. Common Misconceptions and Operational Checklist

### 10.1. Easy-to-Make Mistakes

- **“Using Streamable HTTP automatically gives you resume.”** False: it requires event IDs, an event store, server/SDK support, and `Last-Event-ID` handling.
- **“Receiving SSE means receiving the entire result.”** False: the stream can close before the final JSON-RPC response.
- **“GET SSE is mandatory for every MCP Server.”** False: a server may support POST only and return `405` for GET.
- **“`Mcp-Session-Id` is the last event ID.”** False: session IDs and SSE event IDs serve two separate purposes.
- **“A dropped connection means the tool was canceled.”** False: cancellation or continuation depends on implementation and backend state.
- **“Retrying `tools/call` is always safe.”** False: write tools may already have executed; reconcile with idempotency.
- **“Resume guarantees exactly-once business execution.”** False: resume only replays transport messages; it does not replace transactions or deduplication.
- **“Having `Last-Event-ID` means authentication can be skipped.”** False: a GET resume is a new request and must undergo full access control.

### 10.2. Pre-Deployment Checklist

| Question | Evidence to Verify |
|---|---|
| Does the server genuinely support Streamable HTTP and SSE? | Version docs, `Content-Type`, and successful initialize/tools call |
| Are GET SSE and resumption supported? | SDK APIs, event store config, and reconnect test with `Last-Event-ID` |
| Where is the event store kept and what is its TTL? | Retention design, quotas, storage monitoring, and restart behavior |
| How are sessions managed? | Issuance/expiry flow for `Mcp-Session-Id`, behavior on 404 or lost sessions |
| How are drops before the final response handled? | Decision tree across resume, status query, or uncertain reporting |
| Which tools are safe to retry? | List of read-only/idempotent tools, retry budgets, and error policies |
| Can replay cross user/tenant/stream boundaries? | Authorization tests on GET endpoint, event IDs, and sessions |
| Are connection drop rates measured? | HTTP/SSE metrics, correlation IDs, and actual job statuses |
| How does `ChatClient` respond when tool status is uncertain? | Never claims success or failure without evidence |

The core rule for handling dropped connections is to **keep transport state separated from business state**. In Spring AI MCP over HTTP, SSE resumption can help clients recover missed messages **when genuinely supported by the server and SDK**, yet it never guarantees single execution of business transactions. Combining per-request authentication, session management, bounded event storage, idempotency, and status lookup tools ensures MCP Server/Client applications behave reliably even on unstable networks.

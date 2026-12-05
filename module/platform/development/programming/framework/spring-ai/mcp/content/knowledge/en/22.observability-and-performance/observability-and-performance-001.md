# Correlating Conversations, MCP Requests, and Service Calls with Correlation IDs

> **Lesson goal:** Design end-to-end traceability for a user request flowing through **Spring AI `ChatClient` → model/tool callback → MCP Client → MCP Server → backend**. You will distinguish between `conversationId`, `turnId`, `toolCallId`, `MCP JSON-RPC id`, `traceId`/`spanId`, `correlationId`, and `businessOperationId`; know where to generate and propagate them; connect logs, traces, and metrics without leaking sensitive data; handle fan-out, retries, and async execution; and verify evidence on both STDIO and Streamable HTTP.

**Lesson placement:** This lesson belongs to the **Observability and Performance Optimization** chapter of the **SPRING_AI_MCP** module. Spring AI enables AI applications to use the Model Context Protocol to access **tools, resources, and prompts** under a unified contract—building MCP Servers/Clients, integrating `ChatClient`, choosing transports, enforcing permissions, and testing failure scenarios. To diagnose why a tool is slow, fails, or is invoked twice, we need to know **which call belongs to which conversation turn, went through which Server, and produced what side effect in the backend**.

**Technical scope:** Examples involving Micrometer Observation, Spring Security, Spring AI, and the MCP Java SDK illustrate **integration architecture**. Callback/transport hook APIs, auto-observation configuration, metric names, and trace context propagation capabilities vary across versions. Names such as `app.mcp.observability.*`, `ConversationContext`, or `McpExecutionTraceContext` are **application-defined types/configurations**, not mandatory MCP standards. When implementing, always check against your pinned dependency versions and observe actual HTTP/STDIO traffic.

## 1. The Problem: “Why Was the Order Checked Twice?”

A user asks:

> “Where is order OD-104 right now, and if delivery is delayed, which policy applies?”

The Host has `ChatClient` and two MCP Servers:

```text
orders-mcp:  orders_get_status(orderId)
policy-mcp:  policy_search_documents(query)
```

A single turn might unfold as follows:

```text
HTTP POST /chat
  └─ ChatClient request
      ├─ model response: 2 tool calls
      │   ├─ Orders MCP: tools/call id=7
      │   │   └─ Orders Service: GET /orders/OD-104
      │   └─ Policy MCP: tools/call id=3
      │       └─ Search Service: POST /documents/search
      └─ model response: synthesized answer
```

When a user complains, “it took 12 seconds and the Orders tool was called twice,” you need to answer:

- Did the two Orders calls belong to the **same user turn** or two different turns?
- Did the model propose the tool twice, or was a single call **retried over HTTP**?
- Which request is JSON-RPC `id=7`, and on which **connection**?
- Was the latency caused by the model, queueing at the Host, MCP Client initialization, the MCP Server, the DB, or downstream HTTP?
- Did the second call cause any side effects?
- Are we allowed to search logs by `orderId`, or do we need an ID that contains no personal data?

Logs that merely say `INFO calling orders_get_status` are **not enough**. You need a multi-layered correlation design with explicit trust boundaries.

## 2. What Is a Correlation ID and What Is It Not?

A **correlation ID** is an identifier used by a system to link events belonging to the same business or technical scope. It is useful for querying logs, inspecting traces, and investigating errors.

Not all IDs carry the same meaning. An ID that is valid at the JSON-RPC layer can be completely inappropriate as a conversation ID.

| ID | Scope | Who generates/controls it? | Used for |
| --- | --- | --- | --- |
| **`conversationId`** | A multi-turn conversation. | Trusted Host/application. | Linking turns, history, and user support. |
| **`turnId`** | A single user → assistant turn. | Host. | Grouping tool calls, model requests, and retries within one turn. |
| **`hostRequestId`** | A single HTTP/API request to the Host. | Gateway/Host. | Finding logs for a specific HTTP call. |
| **`modelToolCallId`** | A tool proposal emitted by the model/provider. | Model provider/adapter. | Matching a tool proposal with its tool result in the model protocol. |
| **`toolExecutionId`** | A single Host execution of a callback/tool. | Host. | Tracking admission, authorization, timeout, and retries. |
| **`mcpConnectionId`** | A configured Client–Server connection. | Host's trusted registry. | Knowing which Server a tool was sent to. |
| **`mcpRpcRequestId`** | A single JSON-RPC request on an MCP connection/session. | Request initiator. | Matching request/response and `notifications/cancelled`. |
| **`traceId`** | A distributed trace. | Tracing system, optionally linked from a trusted upstream. | Grouping spans across components. |
| **`spanId`** | A single operation/span inside a trace. | Tracer. | Determining duration, parent–child hierarchy, and per-step errors. |
| **`backendRequestId`** | A specific downstream request. | Target service/gateway. | Searching API/DB/gateway logs in the backend. |
| **`businessOperationId`** | A durable business action. | Application/backend. | Idempotency, transaction reconciliation, and async job status. |

**Key takeaway:** A `traceId` is not a `conversationId`. A long conversation typically has **many traces**, one per turn or request. Conversely, a single turn can create many child spans and sometimes multiple linked traces if it runs through queues or batch jobs.

### 2.1. Example of a Meaningful ID Chain

```text
conversationId     = conv-demo-2f8d
turnId             = turn-demo-013
hostRequestId      = http-demo-9ca4
traceId            = 4bf92f3577b34da6a3ce929d0e0e4736

modelToolCallId     = model-tool-demo-A
toolExecutionId     = exec-demo-102
mcpConnectionId     = orders-prod
mcpRpcRequestId     = 7
backendRequestId    = svc-req-demo-44
businessOperationId = none (read-only tool)
```

All values above are **dummy fixtures**, not real system identifiers.

### 2.2. Two IDs Commonly Misused

**JSON-RPC `id`** only serves to match a request with its response **within the context of a connection/protocol**. Both the Orders Client and the Policy Client **can use `id=7`**. If you query logs using only the number `7`, you may correlate the wrong Server.

**`modelToolCallId`** is assigned by the model provider in a tool-calling response. It is **not** the MCP Client's JSON-RPC request ID. The Spring AI layer may turn one tool proposal into one or more execution attempts via an adapter; a separate `toolExecutionId` is needed to link them.

## 3. Distinguishing Log Correlation from Distributed Tracing

**Log correlation** answers: “Which log entries belong to the same request, turn, or tool execution?”

**Distributed tracing** answers: “Which operations are children of which, how long did each take, and which step failed?”

**Metrics** answer: “Has overall system health changed—p95 latency, error rate, in-flight calls, retry counts?”

```mermaid
flowchart LR
    U["User turn<br/>turnId"] --> T["Trace<br/>traceId"]
    T --> S1["Span: Host HTTP request"]
    S1 --> S2["Span: ChatClient/model"]
    S2 --> S3["Span: MCP tool execution"]
    S3 --> S4["Span: MCP Server tool handler"]
    S4 --> S5["Span: Backend HTTP/DB"]
    S1 -.-> L["Structured logs<br/>traceId + turnId"]
    S3 -.-> L
    S4 -.-> L
    S5 -.-> L
    S3 -.-> M["Metrics<br/>tool + duration + outcome"]
    S4 -.-> M
```

**A span has a `traceId` + `spanId`; spans in the same trace can have parent–child relationships or links.** Logs often add business-oriented IDs such as `conversationId` and `toolExecutionId` so you can look up events directly using a customer support ID without guessing the trace.

### 3.1. Use Both “Stable” IDs and Trace IDs

A `conversationId` persists across page refreshes or even multiple days; it helps inspect conversation history.

A `traceId` typically spans the lifetime of **one request/workflow trace**; it helps inspect the latency tree. Attach `conversationId` as a **log field** or controlled span attribute rather than replacing the trace ID with the conversation ID.

### 3.2. Correlation Does Not Automatically Prove Causality

Two events with the same `conversationId` do not necessarily belong to the same tool call. Some background operations may run after the turn has already finished. Conversely, two events with different trace IDs can still belong to the same `businessOperationId` if execution goes through a queue and recovers after a restart.

To explain behavior accurately, you need **layered IDs + parent/span links + business state**, rather than “copying the same string into every field.”

## 4. Drawing the Activity Tree for a Turn with Two Tools

```mermaid
sequenceDiagram
    actor U as User
    participant H as Spring AI Host
    participant M as Model
    participant C1 as Orders MCP Client
    participant S1 as Orders MCP Server
    participant B as Orders Service
    participant C2 as Policy MCP Client
    participant S2 as Policy MCP Server
    U->>H: Chat turn (conversationId, turnId)
    H->>H: Start trace + host span
    H->>M: Model request
    M-->>H: tool calls: Orders and Policy
    par Orders branch
        H->>C1: Execute tool (toolExecutionId=A)
        C1->>S1: tools/call (MCP id=7)
        S1->>B: GET /orders/OD-104 (trace context)
        B-->>S1: Status + backend request ID
        S1-->>C1: JSON-RPC response id=7
    and Policy branch
        H->>C2: Execute tool (toolExecutionId=B)
        C2->>S2: tools/call (MCP id=7)
        S2-->>C2: JSON-RPC response id=7
    end
    H->>M: Tool results, synthesize
    M-->>H: Answer
    H-->>U: Result and request reference
```

Both Servers having `id=7` is **not a conflict at all**. Each branch must be distinguished by `mcpConnectionId`/session and `toolExecutionId`, while tracing observes parent/child relationships or links when context propagation is supported.

### 4.1. Scope of a Turn vs. a Model Call

A turn may call the model multiple times: first the model proposes tools, the Host runs the tools, and then the model generates the final answer. If logs only record `modelRequestId` without `turnId`, model requests belonging to the same turn become hard to group.

Suggested structure:

```text
turnId
  modelRequestId #1
    modelToolCallId A -> toolExecutionId A
    modelToolCallId B -> toolExecutionId B
  modelRequestId #2
    assistant answer
```

A `modelToolCallId` may be missing or structured differently depending on the provider. Always fall back to a Host-generated `toolExecutionId`, and never fabricate an “official model ID” from a timestamp.

## 5. Flow Across Layers: Which IDs Must Be Preserved Where?

| Boundary | Should preserve | Should not assume |
| --- | --- | --- |
| Browser → Spring AI Host | Authenticated session, `conversationId`, new `turnId`, request/trace context. | That client-supplied userId/trace headers are trustworthy. |
| Host → `ChatClient` | Turn context, active observation/span. | That a prompt carries trace context down to tools on its own. |
| Model → ToolCallback | Model tool-call ID if provided by the provider, plus a new `toolExecutionId`. | That the model creates or delegates a correlation ID. |
| ToolCallback → MCP Client | Connection identity, tool execution context, deadline. | That the JSON-RPC ID equals the model tool-call ID. |
| MCP Client → Server over HTTP | W3C trace context via transport hook if compatible, separate auth. | That all SDKs automatically forward every custom header. |
| MCP Client → Server over STDIO | JSON-RPC `id`, process/connection identity; may need a dedicated bridge for tracing. | That STDIO has HTTP headers or per-request env vars. |
| MCP Server → downstream HTTP | Tracing propagation via configured HTTP client/observation. | That `tools/call` automatically shares a trace with the backend without context wiring. |
| Server → DB/job | Span/activity, backend job ID, idempotency ID for write operations. | That the DB understands conversation IDs on its own. |
| Backend → Host response | Outcome, permitted backend request/job reference. | That a successful tool result proves the entire workflow has finished. |

**Mandatory distinction:** Correlation is **observability data**; authorization/identity has its own source of truth. `traceparent` or `X-Correlation-ID` is not proof that a user is allowed to read an order.

## 6. Creating Context at the Spring AI Host Boundary

Consider a Spring Boot API receiving a question and creating a new `turnId`. Context must come from the **trusted Host layer**; a user sending a string claiming “admin conversation” does not mean the Host should accept it.

### 6.1. Minimal DTO (Application Type, Not SDK)

```java
import java.util.UUID;

public record ConversationContext(
        String conversationId,
        String turnId,
        String hostRequestId,
        String authenticatedPrincipalId,
        String tenantId) {

    public static String newOpaqueId(String prefix) {
        return prefix + "-" + UUID.randomUUID();
    }
}
```

An application may have persisted conversation IDs rather than always creating new ones. `newOpaqueId` is merely an example of generating an ID from which neither the user nor the order can be inferred.

### 6.2. Who Owns `conversationId`?

A common pattern:

1. The Host creates a conversation when the user starts and stores ownership.
2. Subsequent turns send the conversation reference from the Client.
3. The Host verifies that the user/tenant **is authorized for that conversation**.
4. The Host creates a new `turnId` for each turn.
5. The conversation ID is used only as a **reference**, never granting access to history without authentication/authorization.

**Do not use a conversation ID as a bearer token.** Someone who guesses or obtains a conversation ID must not be allowed to view another user's conversation content.

### 6.3. Simplified Spring Boot Controller Example

```java
// Application-specific API; services/records are defined by the project.
@PostMapping("/chat")
public ResponseEntity<ChatResponse> chat(
        @RequestBody ChatRequest input,
        Authentication authentication) {

    // Authentication was previously verified by Spring Security.
    String principalId = authentication.getName();
    String conversationId = conversationAccess.requireOwned(
            input.conversationId(), authentication);

    ConversationContext context = new ConversationContext(
            conversationId,
            ConversationContext.newOpaqueId("turn"),
            ConversationContext.newOpaqueId("req"),
            principalId,
            tenantResolver.fromAuthenticatedPrincipal(authentication));

    ChatResponse output = chatWorkflow.answer(input.message(), context);
    return ResponseEntity.ok(output);
}
```

This is an **architectural composition example**, omitting full imports, validation, and CSRF handling. Do not infer from this code that `conversationAccess.requireOwned` or `chatWorkflow.answer` are built-in Spring AI APIs.

## 7. Propagating IDs in Logs: MDC Is Useful but Has Limits

In synchronous Java applications, **SLF4J MDC** lets you bind log fields to the current thread:

```java
import org.slf4j.MDC;

void handleTurn(ConversationContext context) {
    try (MDC.MDCCloseable conversation =
                    MDC.putCloseable("conversationId", context.conversationId());
         MDC.MDCCloseable turn =
                    MDC.putCloseable("turnId", context.turnId());
         MDC.MDCCloseable request =
                    MDC.putCloseable("hostRequestId", context.hostRequestId())) {

        log.info("Chat turn started");
        chatWorkflow.answerWithContext(context);
    }
}
```

Fields like `conversationId` and `turnId` are log metadata; do not put prompt contents or access tokens into MDC.

### 7.1. Structured Log Example

```json
{
  "timestamp": "2026-11-28T10:00:01Z",
  "level": "INFO",
  "service": "spring-ai-host",
  "event": "mcp.tool.invoke",
  "conversationId": "conv-demo-2f8d",
  "turnId": "turn-demo-013",
  "hostRequestId": "http-demo-9ca4",
  "toolExecutionId": "exec-demo-102",
  "mcpConnectionId": "orders-prod",
  "tool": "orders_get_status",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7"
}
```

This log format is **designed for this lesson**, not Spring Boot's default output. Your logging framework must be configured to include MDC/tracing fields in its JSON or console layout.

### 7.2. MDC Does Not Automatically Cross Every Thread Boundary

MDC is typically thread-local. When work moves to `@Async`, `ExecutorService`, or Reactor, **MDC can be lost** or, worse, **leak into another request** if context is not cleared/restored.

Avoid:

```java
MDC.put("turnId", context.turnId());
executor.submit(() -> callMcpTool());
// No guarantee the task runs on this thread or receives the corresponding MDC.
```

Instead:

- Pass an authenticated `ConversationContext` **explicitly** to the operation.
- Use appropriate context propagation utilities, `TaskDecorator`, or Micrometer context-propagation.
- For reactive flows, use Reactor `Context` and tested context propagation integration.
- In worker threads, restore/clear MDC in a `finally` block.
- Do not rely on `InheritableThreadLocal` as a general solution for thread pools.

### 7.3. Example Executor Wrapper Preserving MDC via Snapshot

```java
import org.slf4j.MDC;
import java.util.Map;
import java.util.concurrent.Executor;

static Executor mdcPropagating(Executor delegate) {
    return runnable -> {
        Map<String, String> captured = MDC.getCopyOfContextMap();
        delegate.execute(() -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                runnable.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        });
    };
}
```

**Important limitation:** This wrapper only propagates the **MDC logging map**; it does not automatically propagate **OpenTelemetry/Micrometer trace context, `SecurityContext`, Reactor `Context`**, or access permissions. For real distributed traces, use the corresponding propagation API. Never read privileged data from MDC, since MDC can be set in logging contexts without authentication guarantees.

## 8. Micrometer Observation and Tracing in Spring Boot

With Spring Boot and Spring AI, the standard approach is to leverage **Micrometer Observation** for timed operations and **Micrometer Tracing** (bridged to OpenTelemetry or Brave depending on your stack) for distributed traces.

A typical logical flow:

```text
ObservationRegistry
  -> observations (HTTP, model calls, custom MCP tool activity)
  -> observation handlers / tracing bridge
  -> spans + trace/span IDs
  -> exporter / collector / trace backend

Meters (counters, timers, gauges)
  -> metrics backend / dashboard / alerts
```

**Warning:** Not every version of the Spring AI MCP Client automatically creates a span for each `tools/call`. If you want spans **from the Host tool callback through to the MCP Server**, verify what instrumentation already exists first, then fill in any gaps; avoid creating duplicate spans when the SDK already observes the same operation.

### 8.1. Commonly Needed Dependencies/Capabilities

```text
spring-boot-starter-actuator
micrometer-tracing-bridge-otel    (when using the OpenTelemetry bridge)
OTLP exporter or an instrumentation/exporter matching your backend
Selected MCP Java SDK / Spring AI MCP starter
```

This is only a **capability checklist for design**, not an immutable artifact list and BOM for every Spring Boot release. Lock compatible versions and do not accidentally add multiple tracing bridges at once.

### 8.2. Application-Level Configuration Example

```yaml
management:
  tracing:
    sampling:
      probability: 0.1

# This is a CUSTOM app-defined policy, not a Spring AI property.
app:
  mcp:
    observability:
      log-conversation-id: true
      trace-tool-execution: true
      redact-tool-arguments: true
      metrics-per-connection: true
```

`management.tracing.sampling.probability` is a standard Spring Boot property in versions supporting Micrometer Tracing, though how you configure the OTLP exporter, endpoint, and auto-instrumentation **depends on your specific release**. `app.mcp.observability` has no effect unless your application binds and reads it.

### 8.3. Creating a Custom Observation for a Tool Execution

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class ObservedMcpToolExecutor {
    private final ObservationRegistry registry;
    private final ToolInvoker delegate; // application interface, not SDK

    public ObservedMcpToolExecutor(
            ObservationRegistry registry, ToolInvoker delegate) {
        this.registry = registry;
        this.delegate = delegate;
    }

    public ToolResult execute(ToolRequest request) {
        Observation observation = Observation
                .createNotStarted("app.mcp.tool.execute", registry)
                .lowCardinalityKeyValue(
                        "mcp.connection", request.trustedConnectionId())
                .lowCardinalityKeyValue(
                        "tool.name", request.approvedToolName())
                .start();

        try (Observation.Scope scope = observation.openScope()) {
            return delegate.invoke(request);
        } catch (RuntimeException ex) {
            observation.error(ex);
            throw ex;
        } finally {
            observation.stop();
        }
    }
}
```

Types like `ToolInvoker`, `ToolRequest`, and `ToolResult` are **application abstractions**, not MCP or Spring AI classes. The pattern above models **a synchronous operation**. If `delegate.invoke` only **dispatches asynchronously** and returns immediately, `observation.stop()` must be tied to **actual completion, cancellation, or failure**, rather than stopping the span at dispatch time.

**Key reminder:** Low-cardinality tags must only hold a **bounded** set of values. `request.approvedToolName()` and `trustedConnectionId()` must come from a trusted registry/configuration, not arbitrary strings from the model. Never put `conversationId`, raw `orderId`, or raw `query` into low-cardinality metric tags.

### 8.4. Adding Events/Attributes Without Metric Cardinality Explosion

A trace span may carry `toolExecutionId` or `turnId` as **high-cardinality diagnostic attributes** if policy permits and personal data rules are respected. Moving every unique value into **metrics dimensions**, however, will cause unbounded time-series growth.

**Trace span attributes and metric labels have different cost and cardinality models.** Never turn a correlation ID into a label on a counter just to make it “easy to search.”

## 9. W3C Trace Context over MCP Streamable HTTP

When an MCP Client calls an MCP Server over HTTP, distributed tracing typically propagates context using the **W3C Trace Context** standard, via the `traceparent` header and, when needed, `tracestate`.

Example:

```http
POST /mcp HTTP/1.1
Host: orders-mcp.example.internal
Content-Type: application/json
Accept: application/json, text/event-stream
Authorization: Bearer TOKEN_REDACTED
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01

{"jsonrpc":"2.0","id":7,"method":"tools/call","params":{"name":"orders_get_status","arguments":{"orderId":"OD-104"}}}
```

Meaning of `traceparent`:

```text
version   = 00
trace-id  = 4bf92f3577b34da6a3ce929d0e0e4736 (32 hex chars)
parent-id = 00f067aa0ba902b7 (16 hex chars)
flags     = 01 (sampled flag)
```

**There is no rule that “JSON-RPC `id` must equal the trace ID.”** JSON-RPC `id=7` matches the response; `traceparent` links the trace across the HTTP hop.

### 9.1. Who Injects the Header?

The MCP Client HTTP transport can use your system's HTTP library/instrumentation to inject `traceparent`, **provided** the transport actually receives the tracing context and does not strip headers. This depends on your Spring AI/MCP SDK version and customizers:

1. Start an active observation/span in the Host before calling the tool.
2. Ensure the transport actually uses an HTTP client configured with a W3C propagator.
3. Inject trace context **into the HTTP request sent to the target MCP Server**.
4. Have the MCP Server extract the header on inbound HTTP and create a child span as appropriate.
5. When the Server calls downstream services, ensure its HTTP client continues injecting context according to policy.

Without step (2) or (4), you may end up with **two disconnected traces** even though the tool call succeeds. Verify this **on actual requests and traces**, not just because a tracing dependency was added.

### 9.2. `X-Correlation-ID` Is an Optional Application Header

Some organizations want a separate support/log-lookup ID:

```http
X-Correlation-ID: corr-demo-2a41
```

This header is **not required by MCP** or W3C Trace Context. It can be used if:

- The Gateway/Host generates or normalizes a trusted value;
- Downstream services are explicitly configured to preserve the header;
- The ID contains no PII/secrets and enforces length/character constraints;
- It is never used for authorization decisions;
- It is never confused with JSON-RPC `id`.

Never blindly trust a correlation header sent by an Internet client; it could be used to forge logs/traces or inject control characters. The trust boundary should **validate or regenerate** it according to policy.

### 9.3. Tracing Headers Are Not Bearer Tokens

`traceparent` and `X-Correlation-ID` support observability; they **do not authenticate or authorize**. They cannot replace `Authorization: Bearer`, issuer/audience/scope validation, or data access checks on the Server.

## 10. STDIO Has No HTTP Headers: How Do You Link Traces?

This is a technical boundary that is frequently misjudged.

```text
Spring AI Host
    └─ MCP Client
         ├── stdin  → JSON-RPC lines → Server process
         ├── stdout ← JSON-RPC lines ← Server process
         └── stderr ← logs          ← Server process
```

STDIO **has no HTTP `traceparent` header**. Spawning an MCP Server process with an environment variable like `TRACE_ID=...` also **does not solve** per-request correlation when **a single process is shared across multiple tool calls or tenants**.

### 10.1. Three Possible Implementation Levels

| Level | Design | Observability Outcome |
| --- | --- | --- |
| **A. Host-only tracing** | Host span ends at the MCP Client SDK; Server logs separately. | Shows wait time at the Host, but no distributed trace extending into the Server. |
| **B. Server-side log correlation** | Client/Server use mutually supported request metadata, or Server logs connection + JSON-RPC ID; mapping is looked up on Host. | Allows correlating events, though the trace tree is not necessarily linked automatically. |
| **C. Full cross-process tracing** | Uses a **protocol-compatible context propagation bridge** supported by both sides/SDKs and tested per request. | Server can create a child span of the Host and continue the trace to the backend. |

**Do not invent an arbitrary top-level JSON-RPC `traceId` field and treat it as standard MCP.** Any MCP extensions or metadata, if used, must conform to **the protocol version and SDK mechanisms**, with safeguards for compatibility, security, and namespacing.

### 10.2. Pragmatic Correlation Without a Bridge

If W3C trace context cannot be propagated over STDIO:

```text
Host log:
  traceId=HOST_TRACE_1
  toolExecutionId=exec-A
  connection=orders-local
  rpcId=42

Server log:
  localTraceId=SERVER_TRACE_2
  process/connection identity=orders-local
  rpcId=42
  tool=orders_get_status
```

You can investigate by **connection/process instance + RPC ID + timestamp** when logs are designed consistently. Just do not claim they form **a single unified trace** if actual propagation does not exist.

For an STDIO Server shared across multiple users, avoid using environment variables as a channel for per-user identity or trace context. Those variables are visible to every request inside the same process.

### 10.3. Clean stdout, Diagnostic stderr

An STDIO MCP Server must write **only valid JSON-RPC messages** to stdout. When instrumenting or logging:

```text
stdout: {"jsonrpc":"2.0","id":42,"result":{...}}
stderr: {"level":"INFO","traceId":"...", "event":"tool.completed"}
```

Logging correlation IDs to stdout will break framing even if the output is valid JSON. Configure your logger/appender to write to **stderr** or a separate collector. Do not use `redirectErrorStream(true)` on the Host side, as it mixes stderr into stdout.

## 11. `ToolCallbackProvider` and the Ideal Observation Point

Spring AI can turn MCP tool definitions into callbacks for `ChatClient`. A very useful place to measure is the **boundary between the Host and the callback**:

```text
ChatClient/model tool proposal
  ↓
Tool selection / allowlist
  ↓
Observed + policy-enforcing callback wrapper
  ├─ create toolExecutionId
  ├─ open observation/span
  ├─ validate caller, tool, arguments policy
  ├─ call MCP Client adapter
  ├─ capture outcome / duration
  └─ close span, release resources
```

This point captures **one logical tool execution**. If the underlying HTTP transport retries three times, you should also record **attempt spans** to distinguish them:

```text
app.mcp.tool.execute (logical execution)
  ├─ mcp.rpc.attempt #1 → timeout
  ├─ mcp.rpc.attempt #2 → 503
  └─ mcp.rpc.attempt #3 → success
```

Do not count each attempt as “one tool action” when measuring how often the model proposed a tool, and do not mark a write tool as retryable unless replay safety/idempotency is verified.

### 11.1. Do Not Expose Correlation Fields as Tool Arguments

Anti-pattern:

```json
{
  "name": "orders_get_status",
  "arguments": {
    "orderId": "OD-104",
    "traceId": "model-generated-value",
    "principalId": "admin"
  }
}
```

The model can fabricate or alter arguments. Trusted `traceId` and `principalId` must come from the **Host/tracing/security context**, not from a schema filled in by the model.

A system may include a business correlation field in a tool contract if explicitly designed, but **values supplied by the model must never be treated as a trusted source**, and principals/permissions must never be placed there.

### 11.2. Tool Names and Collisions

Two MCP Servers might expose a tool with the same name, `search`. If an observation only records:

```text
tool.name=search
```

then metrics/traces cannot easily tell which Server was slow. Attach `mcp.connection=policy-prod` or a **registry-assigned server key**. Never use an untrusted Server's self-reported `serverInfo.name` as a security identifier.

### 11.3. Watch Out for Duplicate Auto-Observation

If your Spring AI or MCP SDK version already creates an observation for a call, adding another wrapper may double-count metrics. Distinguish between:

- Host-level logical tool execution;
- MCP Client transport request;
- MCP Server handler execution;
- Downstream service request.

Each span should represent **a distinct piece of work** with consistent naming. Do not add a wrapper that simply duplicates an existing span.

## 12. On the MCP Server Side: Propagating Traces to the Backend

The MCP Server receives `tools/call`, checks schema/permissions, calls business services, and returns `CallToolResult`. This is where a server-side span belongs:

```text
mcp.server.tool.handle
   ├─ authorization_check
   ├─ validate_arguments
   ├─ backend.http.request / db.query
   └─ serialize_result
```

Over Streamable HTTP, the Server can extract W3C trace context from inbound HTTP requests via Spring Web MVC/WebFlux/tracing instrumentation **if configured**. Over STDIO, use a dedicated bridge or local trace as described in section 10.

### 12.1. Which Duration Measurement Is Accurate?

**Client-side latency**:

```text
T_client = time(receive MCP result) - time(send/queue tool request)
```

This may include queueing, marshaling/serialization, transport, session startup, network time, and Server processing.

**Server-side latency**:

```text
T_server = time(handler completes) - time(handler starts)
```

This focuses on Server and backend processing. Do not **compute `T_client − T_server`** and claim it is exact “network latency,” especially when clocks differ or queueing, streaming, and retries misalign boundaries.

### 12.2. Tracing Does Not Replace Authorization

A trace span tagged `tenantId=A` does not prove the request was authenticated as tenant A. The Server must obtain identity from a trusted authentication context; tracing may only record **the check result** as an allowed attribute.

On connections using a service account, the Host may know the end user while the Server **only knows the service identity**. Do not assume the Server enforced per-user authorization merely because the Host logged `principalId`.

## 13. Extending Tracing to HTTP, DB, and Queues

An MCP tool calls:

```text
Orders MCP Server
  ├─ HTTP GET /orders/{id}
  ├─ JDBC SELECT ...
  └─ Publish event / async export job
```

### 13.1. Downstream HTTP

When the Server uses an HTTP client supported by Spring instrumentation with an active span, it can inject `traceparent`. Verify:

- The actual HTTP client instance has the tracing filter/interceptor attached.
- Headers are sent **only to trusted endpoints** per policy.
- Request/sensitive headers are redacted in logs.
- Spans close when the HTTP exchange actually finishes, including on errors/timeouts.
- Retries produce diagnostic attempt spans without duplicating business metrics.

### 13.2. JDBC

The Server can record DB spans with operation/type, query latency, and error category **without necessarily logging raw SQL with literal values**. SQL statements containing `orderId`, tokens, or PII should not be shipped verbatim to the trace backend unless governed by an appropriate data policy.

For very slow queries, compare the p95/p99 of DB duration against MCP handler duration rather than looking only at total `ChatClient` elapsed time.

### 13.3. Async Jobs and Trace Links

If a tool kicks off a long export:

```text
Host request trace A
  -> MCP Server accepts export job
     -> jobId=job-demo-104

Later:
  background worker trace B
     -> export pages
     -> upload result
```

Here, the worker may start **after request A has already ended**. If queue propagation supports storing trace context, the worker can create a linked span by design; when the workflow is decoupled enough, a **span link** between trace A and trace B is usually much better than forcing the entire background job into an indefinitely long child span.

`jobId` is a business ID for reconciliation, **not** a substitute for a trace ID. Where appropriate, store a secure mapping:

```text
jobId → initiating turnId/traceId + initiating principal/tenant reference
```

This mapping must be protected by authorization and never inferred solely from public logs.

## 14. Retries: One Intent, Multiple MCP Requests

Example:

```text
turnId=turn-013
toolExecutionId=exec-102
  ├─ attempt=1; MCP JSON-RPC id=7; HTTP timeout
  └─ attempt=2; MCP JSON-RPC id=8; success
```

One **`toolExecutionId`** can span **multiple transport attempts**, each with a different `mcpRpcRequestId`/request ID. Represent this clearly in telemetry:

| Attribute | Value | Meaning |
| --- | --- | --- |
| `toolExecutionId` | `exec-102` | One logical execution intent. |
| `attempt` | `1`, `2` | Transport/invocation attempt number. |
| `mcpRpcRequestId` | `7`, `8` | JSON-RPC request ID for each attempt. |
| `result` | timeout, success | Outcome of each attempt. |
| `businessOperationId` | Preserved for write/idempotent ops | Transaction correlation and duplicate-execution prevention. |

**Especially important:** For write tools, the first request may have already committed even if the Client timed out. Correlation aids investigation, **but does not make retries safe on its own**. You must have an idempotency key and check source-of-truth state before retrying.

### 14.1. The `attempt` Field Is Not Standardized by MCP

`attempt` is an observability attribute designed by your Host/transport wrapper. Do not put it in `tools/call.arguments` and expect the model to maintain it accurately. It must be tracked by a trusted **retry controller**.

### 14.2. Cancellation Must Also Match the Exact Request

If the Client sends `notifications/cancelled` to cancel MCP request `id=7`, that refers to **request 7 on the corresponding connection**. Neither `toolExecutionId` nor `traceId` substitutes for `params.requestId`. Keep enough mapping to cancel the exact in-flight attempt.

## 15. Fan-Out and Multi-User Conversations

A single Spring AI Host can serve hundreds of concurrent conversations, each turn invoking multiple tools, with each Server sharing a connection.

### 15.1. Never Store “Current Conversation ID” in a Singleton

Anti-pattern:

```java
public class GlobalTraceState {
    static String currentConversationId;
}
```

When two requests run concurrently, the value gets overwritten, attributing A's logs/traces to B. This is both an observability bug and a potential authorization flaw if a developer ever reads that field to make access decisions.

Instead, use:

- Context per request/turn.
- Trace context per async task.
- Explicit arguments for operations that do not automatically preserve context.
- Context cleanup when a task finishes.
- Concurrency tests covering two principals/tenants.

### 15.2. One Trace with Multiple Parallel Child Spans

```mermaid
flowchart TD
    R["Host turn span"] --> M["Model completion span"]
    M --> A["Tool execution: Orders"]
    M --> B["Tool execution: Policy"]
    A --> A1["Orders MCP client attempt"]
    A1 --> A2["Orders Server handler"]
    A2 --> A3["Orders API call"]
    B --> B1["Policy MCP client attempt"]
    B1 --> B2["Policy Server search"]
```

The Orders and Policy spans can **overlap in time**. Do not sum their durations and assume the total equals the turn's wall-clock latency; inspect the critical path and overall wait time.

### 15.3. Connection IDs Must Be Stable, Not Session Secrets

`orders-prod` should be a Host-configured name sufficient to identify the Server. An HTTP `Mcp-Session-Id` may be used in the transport lifecycle, but it is **not** a public log-lookup handle or proof of authentication; avoid logging raw session IDs if they may be sensitive. On reconnect, add an internal connection-instance or session-generation identifier if you need to distinguish reused JSON-RPC IDs.

## 16. Where Trace Context Most Commonly Gets Lost

| Location | Cause | Mitigation |
| --- | --- | --- |
| Controller → executor | ThreadLocal/MDC does not follow new threads. | Pass context explicitly, use `TaskDecorator`/context propagation, restore/clear. |
| `ChatClient` → ToolCallback | Adapter does not open/maintain an observation inside the callback. | Instrument the callback boundary and test active trace context. |
| MCP Client → HTTP | HTTP library lacks tracing instrumentation or headers are filtered out. | Wire-test `traceparent`, attach the right interceptor. |
| MCP Client → STDIO | No HTTP headers; no context bridge. | Keep host-side trace + mapping; add a compatible bridge if needed. |
| MCP Server → HTTP service | Outbound HTTP client does not inject context. | Instrument HTTP client and validate downstream extraction. |
| MCP Server → background job | Queue drops context or worker runs much later. | Persist metadata/trace link per policy; never use a singleton. |
| Timeout/cancellation | Span closes before backend completion or leaks. | State-aware completion and cleanup. |
| HTTP retry | New attempt gets a new trace/span/ID without logical mapping. | Preserve `toolExecutionId` and tag `attempt`. |

**Especially with Reactor:** `ThreadLocal` MDC does not automatically cross every scheduler boundary. Use Reactor `Context` and Micrometer context propagation enabled and tested for your specific version. Do not assume `contextWrite` automatically turns a Reactor Context field into a W3C propagation header unless the HTTP transport has the proper hook.

### 16.1. Reactor Context Example

```java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

// chatWorkflow is an application service returning Mono<ChatResponse>.
Mono<ChatResponse> answerReactive(
        ChatRequest input, ConversationContext conversation) {

    return chatWorkflow.answerReactive(input, conversation)
            .contextWrite(Context.of(
                    "conversationId", conversation.conversationId(),
                    "turnId", conversation.turnId()));
}
```

This only places metadata into **Reactor `Context`**. Code in downstream publishers must **read `Context`** or use proper context-propagation integration. It does **not automatically** update every log MDC, `SecurityContext`, MCP JSON-RPC message, or HTTP tracing header.

## 17. Safe Logging: A Correlation ID Is Not License to Log Everything

A useful trace does not need to contain the entire conversation. MCP tools can return addresses, account numbers, files, emails, tokens, or internal content.

### 17.1. What to Log vs. What Not to Log

| Safe to log under policy | Should not be logged verbatim |
| --- | --- |
| `traceId`, `spanId`, `turnId`, `toolExecutionId` | Access tokens, refresh tokens, API keys, cookies, authorization codes. |
| **Approved** tool name, connection ID, operation category | Full conversation prompts or tool arguments containing sensitive data. |
| Duration, timeout category, retry attempt count | File contents, resource bodies, JSON-RPC payloads containing PII. |
| HTTP status, MCP error category, `isError` outcome | Raw `Authorization` headers or DB credentials. |
| Output byte count, item count, sanitized result size | Full tool results or model answers without data classification. |
| Protected business operation reference | Any direct identifying ID not permitted for storage/lookup. |

**Avoid putting raw `orderId`, emails, queries, or prompts in span names.** Span names and metric tags are often retained longer in telemetry pipelines and exposed more broadly than business data.

### 17.2. A “Hashed ID” Is Not Automatically Anonymous

Hashing an email without a salt/secret can be reversed via dictionary attacks. When you need to correlate sensitive identifiers, use a Host-generated opaque ID or policy-backed tokenization/HMAC with managed keys, rotation, and access controls. Do not put `userId`/`tenantId` directly in metric tags if cardinality and privacy forbid it.

### 17.3. Preventing Log Injection via Headers

A client might send an `X-Correlation-ID` containing newlines or an excessively long string to corrupt logs. The Gateway/Host must validate length and character set or regenerate it, use structured logging, and avoid raw string concatenation into log lines.

## 18. Which Metrics Help Optimize MCP Performance?

Traces help diagnose a single case; metrics reveal system-wide trends.

| Suggested Metric (application-defined) | Type | Meaning |
| --- | --- | --- |
| `app_mcp_tool_calls_total` | Counter | Logical tool executions by outcome. |
| `app_mcp_tool_duration_seconds` | Timer/histogram | Latency by tool, Server/connection, and outcome. |
| `app_mcp_transport_attempts_total` | Counter | Transport attempts/retries. |
| `app_mcp_transport_errors_total` | Counter | Timeout, connection, protocol, and HTTP auth errors. |
| `app_mcp_inflight_calls` | Gauge | Currently running tool calls. |
| `app_mcp_response_bytes` | Distribution summary | Response payload sizes. |
| `app_mcp_queue_wait_seconds` | Timer | Delay waiting for a permit/queue before dispatch. |
| `app_mcp_cancel_requested_total` | Counter | Cancellation requests issued. |
| `app_mcp_unknown_outcome_total` | Counter | Side-effecting operations with unknown outcome. |
| `app_chat_turn_duration_seconds` | Timer | End-to-end duration of a user turn. |

These names are **design suggestions**, not built-in metrics emitted by Spring AI. Micrometer uses different naming conventions/exporters, so actual metric names in Prometheus/OTLP may differ.

### 18.1. Avoiding Cardinality Explosion

**Use tags with a bounded set of values:**

```text
tool.name = orders_get_status | policy_search_documents
mcp.connection = orders-prod | policy-prod
outcome = success | tool_error | transport_error | cancelled | unknown
transport = stdio | streamable_http
```

**Do not use as metric tags:**

```text
conversationId = unique per conversation
turnId = unique per turn
traceId = unique per trace
orderId = unique per order
query = free-text generated by model/user
```

Unique IDs belong in **log search and trace diagnostics** with appropriate retention and access controls, not as labels on every time series.

### 18.2. p95 Is Not the Latency of Every Request

For example, `p95=800 ms` means roughly 95% of observations fall **at or below** that threshold within the measured distribution/window, not that “every request takes under 800 ms.” Under low traffic, p99 can fluctuate wildly. Always inspect sample counts, histogram bucket resolution, and time windows before declaring a regression.

## 19. Reading Traces to Spot Bottlenecks

A hypothetical trace:

```text
Host turn:                         10,000 ms
  Model first completion:           1,800 ms
  Tools parallel:
    Orders MCP (client):            6,500 ms
      Orders Server processing:     6,050 ms
        Orders DB query:            5,700 ms
    Policy MCP (client):              600 ms
      Policy Server processing:       430 ms
  Model final completion:           1,400 ms
```

The standout bottleneck is **Orders DB query**, not `ChatClient` initialization or Policy MCP. Note that these durations are **illustrative** and are not guaranteed to sum exactly to 10,000 ms due to overhead and parallel execution.

### 19.1. Critical-Path Analysis Technique

1. Confirm the Host span covers the entire user turn.
2. Separate the time spent by the model proposing tools from tool execution time.
3. Check whether child spans overlap or run sequentially.
4. Inspect queue wait, connect/read timeouts, and retry counts.
5. For a slow MCP Server, drill down into backend HTTP/DB spans.
6. If Server spans are missing due to broken propagation, document a **visibility gap**; do not blame the entire difference on the network.
7. Prioritize fixing operations on the critical path rather than optimizing a branch that does not affect total latency.

### 19.2. Separating Startup Latency from Steady-State Latency

With STDIO, the first connection may have to spawn a JVM, boot Spring Boot, run `initialize`, and list tools. If benchmarks mix startup with steady-state tool latency, p95 will mislead your targets.

Consider measuring separately:

```text
mcp.stdio.process.spawn
mcp.client.initialize
mcp.tools.list
mcp.tool.execute
```

Over HTTP, there is also DNS, TLS, connection setup, and session startup. Never assume a slow first tool call is caused by business handler logic.

## 20. Sampling and Retention: Can You Still Investigate Without a Trace?

You cannot keep every trace with every payload forever. Spring/Micrometer/OpenTelemetry pipelines often apply **sampling** (head-based or tail-based depending on collector/stack) and retention limits.

### 20.1. Sampling Must Not Break Correlation

When a request is not sampled:

- Metrics should still record call counts, latency, and errors per policy.
- Logs can retain `hostRequestId`/`turnId` and possibly the trace ID depending on the implementation.
- Never return a “trace URL” to users when no trace data exists in the backend.
- For hard-to-reproduce incidents, increase sampling **in a controlled way** temporarily or by policy, without mass-collecting PII.

**Not every tracing SDK guarantees injecting a trace ID into logs for unsampled requests.** Test with your project's actual sampling configuration.

### 20.2. Do Not Sample Based on Sensitive Prompt Contents

When raising observability for errors, key off **error category, latency, non-sensitive tenant tier, or operational policy**, rather than capturing full conversation/tool payloads just because a trace errored.

### 20.3. Retention Aligned with Business Needs

A `conversationId` can outlive traces, and backend jobs may run or remain relevant for days. Once traces expire per retention, the system still needs an **audit/operation status reference** for business needs rather than relying on the trace backend as the source of truth for transaction state.

## 21. Testing End-to-End Correlation Without a Real Model

Design a **fake MCP Server** and a **mock downstream Orders API** to verify context propagation along the real execution path.

### 21.1. Testing HTTP Propagation

```text
Given:
  Spring AI Host receives a request with turnId=turn-demo-013
  Host MCP connection = orders-prod
  HTTP MCP transport has a tracing propagator
  Mock Orders MCP Server records inbound traceparent

When:
  Host executes orders_get_status once

Then:
  Host has a distinct toolExecutionId
  Outbound MCP HTTP request carries a valid traceparent if transport is configured
  MCP JSON-RPC id is used to match the correct response
  Server creates a span linked to the Host's trace (if instrumented)
  Downstream Orders API receives the corresponding trace context
  No tokens/PII appear in log/trace attributes
```

You do not need to assert that every `spanId` equals a hardcoded value, since tracers generate new IDs per request. Instead, assert **trace ID, parent–child, or span-link relationships** appropriate to your transport and exporter.

### 21.2. Testing STDIO Without a Propagation Bridge

```text
Given:
  Host creates trace H and toolExecutionId=exec-A
  MCP Server runs as a child process over STDIO
  One process serves multiple requests

When:
  Host sends tools/call id=42

Then:
  STDIO stdout contains only valid JSON-RPC
  Server stderr log records id=42 + connection/process identity
  Host log records exec-A -> connection + id=42
  Do not assert Server traceId == Host traceId without a bridge
```

If you add a bridge supported by your tested SDK version, add an **end-to-end context propagation** test while verifying that the extension does not break JSON-RPC or mix identities across concurrent requests.

### 21.3. Testing Multiple Tools with the Same `rpcId`

Given:

```text
orders-prod: tools/call id=7
policy-prod: tools/call id=7
```

Expected: two distinct execution records, accurate connection/source attribution, separate trace/span branches, and no log-joining solely because `7` collided.

### 21.4. Testing Context Loss on Executor/Reactor Thread Switches

Run two concurrent requests:

```text
User A → turn-A → executor thread-1 → Orders tool
User B → turn-B → executor thread-2 → Policy tool
```

Expected:

- No log entry for A contains `turn-B` or vice versa.
- MDC is restored/cleared after every task.
- Trace parent is preserved when propagation is configured.
- Authorization does not rely on `MDC.get("principalId")`.
- Cancelling request A does not wipe the context in use by B.

### 21.5. Testing Retries

Simulate attempt 1 timing out and attempt 2 succeeding:

```text
toolExecutionId = exec-A
attempt #1 -> RPC id=42 -> timeout
attempt #2 -> RPC id=43 -> success
```

Assert:

- Logical execution count = 1.
- Attempt count = 2.
- Both attempt spans carry distinct errors/outcomes.
- Trace/log mappings do not conflate `id=42` and `id=43`.
- For write tools, retries do not run without idempotency/reconciliation.

## 22. Correlation, Security, and Performance Test Matrix

| ID | Scenario | Expected Behavior |
| --- | --- | --- |
| T01 | One conversation with two turns. | Same conversationId, different turnId. |
| T02 | One turn calls the model twice. | Same turnId, distinct model request IDs. |
| T03 | Model proposes two tools. | Each tool gets its own toolExecutionId. |
| T04 | Two MCP Servers use JSON-RPC id=7. | Distinguished by connection/session. |
| T05 | MCP Client retries a request. | Preserves logical execution, logs attempt and new RPC ID. |
| T06 | Tool result arrives after user cancellation. | Never attributed to another turn. |
| T07 | Write tool times out after committing. | Has businessOperationId/idempotency for reconciliation. |
| T08 | HTTP transport supports W3C propagation. | Server extracts `traceparent` and links trace. |
| T09 | HTTP transport fails to inject header. | Test catches broken trace instead of assuming auto-propagation. |
| T10 | Server calls downstream HTTP. | Client library injects context if instrumented. |
| T11 | STDIO without a propagation bridge. | Mapping/logs only; does not assume identical trace ID. |
| T12 | STDIO Server logs to stdout. | Test fails on protocol violation; move logs to stderr. |
| T13 | STDIO Server logs to stderr. | Protocol works cleanly; diagnostics stay separate. |
| T14 | User-supplied X-Correlation-ID is huge or malformed. | Validated or regenerated; no log injection. |
| T15 | Tool result contains prompt injection trying to alter trace. | Cannot alter trusted IDs or security context. |
| T16 | Client sends principalId=admin in arguments. | Never treated as an authorized identity. |
| T17 | Two tenants execute concurrently. | No cross-leakage of MDC, trace data, tokens, or caches. |
| T18 | Async executor fails to propagate MDC. | Test detects missing fields; fix context propagation. |
| T19 | Reactor switches schedulers. | Context/tracing preserved via config, not thread-locals. |
| T20 | Observation closes right at async dispatch. | Test catches wrong duration; close on completion. |
| T21 | Auto-observation and custom wrapper measure the same span. | Detects duplicate metrics/traces; separates logical/attempt. |
| T22 | Metrics use traceId as a label. | Policy review rejects high cardinality. |
| T23 | Span contains raw prompt/Authorization token. | Redaction/security test fails. |
| T24 | Low trace sampling rate. | Metrics stay complete; log correlation follows policy. |
| T25 | HTTP 401 before reaching MCP handler. | Trace/logs distinguish transport auth failure from tool error. |
| T26 | MCP JSON-RPC error with HTTP 200. | Not misclassified as a network failure. |
| T27 | `CallToolResult.isError=true`. | Recorded as tool_error, not success. |
| T28 | Orders DB query is slow. | Visibility into downstream span or explicit gap documented. |
| T29 | Fan-out runs two tools in parallel. | Overlapping durations are not summed as wall time. |
| T30 | Child STDIO process restarts and reuses IDs. | Connection instance/generation distinguishes sessions. |
| T31 | MCP Server returns job ACCEPTED. | Job ID and trace link recorded for async processing. |
| T32 | Job finishes after initial trace retention expires. | Business status/audit remains independent of trace retention. |
| T33 | Cancel notification uses `requestId`. | Matches exact JSON-RPC request ID, not turnId. |
| T34 | User asks support about a request reference. | Support can look up logs without exposing full chat content. |
| T35 | Logs capture request body/PII for debugging. | Data classification and redaction prevent exposure. |
| T36 | One tenant continuously creates many conversations. | Metric dimensions stay bounded; observability avoids overload. |

## 23. Hands-On Lab: Wiring `ChatClient` → MCP Orders → Backend

**Context:** Build a sample Spring AI Host using `ChatClient` and an MCP Client calling a read-only order tool. The MCP Orders Server exposes:

```text
orders_get_status(orderId: string)
```

The Server calls a backend:

```text
GET https://orders-api.example.internal/orders/{orderId}
```

Implement **two modes**: (A) MCP Streamable HTTP with trace propagation over HTTP when instrumented; (B) MCP STDIO with log mapping when no bridge is present.

### 23.1. Tasks

**Step 1 — Define IDs:** Have the Host generate `conversationId` and `turnId`; generate `toolExecutionId` per callback execution; obtain the connection ID from the registry. Preserve `modelToolCallId` when provided by the model provider.

**Step 2 — Build log context:** Attach `conversationId`, `turnId`, and `hostRequestId` to structured logs. Use MDC for synchronous requests and explicit context propagation for async work.

**Step 3 — Create observations:** Wrap a tool execution with `ObservationRegistry`; keep low-cardinality tags limited to connection/tool/outcome. Never put `traceId`, `orderId`, or `conversationId` in metric labels.

**Step 4 — Measure client tool latency:** Record how long the Host waits for an MCP result and classify outcomes into success, tool error, transport error, cancellation, and timeout.

**Step 5 — HTTP tracing:** Configure MCP transport HTTP client/server instrumentation to propagate `traceparent`, and verify against a mock HTTP endpoint. Do not assume auto-configuration suffices if actual requests lack the header.

**Step 6 — Backend tracing:** Have the MCP Orders Server call the Orders API with an active trace context and downstream HTTP tracing. Verify parent/child relationships or links.

**Step 7 — STDIO:** Run the Server locally over stdin/stdout. Never log to stdout; log `connection/process identity + JSON-RPC id` in Server logs and the mapping in Host logs.

**Step 8 — Fan-out:** Add Policy MCP and send JSON-RPC `id=7` to both Servers. Prove logs never mix up Servers or tool executions.

**Step 9 — Retries:** Simulate the Orders API timing out once then succeeding. Separate logical tool execution from transport attempts; do not count one model tool proposal as two model-initiated tool calls.

**Step 10 — Async context:** Move one tool onto an executor/Reactor scheduler and verify `turnId` and trace context are neither lost nor leaked between two users.

**Step 11 — Privacy:** Test that no Bearer tokens, emails, raw order data, prompts, or full tool results appear in telemetry outside approved policy.

**Step 12 — Dashboard:** Chart count, errors, and p95 latency by connection/tool, retry counts, and in-flight calls; identify a DB bottleneck from a trace.

**Step 13 — Incident drill:** Make the Orders tool take 6 seconds and Policy take 0.4 seconds. Locate the exact trace/turn, explain the critical path, and distinguish startup from steady-state latency.

**Step 14 — Cleanup:** On user cancellation, clean up MDC, observations, and listeners, and record an honest outcome. If a write tool has an unknown side effect, reconcile via job/`businessOperationId` rather than relying on the trace ID.

### 23.2. Completion Criteria

| Criterion | Evidence |
| --- | --- |
| Layered IDs | Conversation, turn, tool execution, RPC, trace, and span serve distinct roles. |
| Accurate attribution | Connection ID and RPC ID present; Servers never conflated. |
| HTTP propagation | `traceparent` actually sent and extracted when enabled. |
| STDIO | Clean JSON-RPC on stdout, logs on stderr, and per-request mapping. |
| Spring AI | `ChatClient`/`ToolCallbackProvider` instrumented at the proper boundary. |
| Async | No context lost or leaked across threads or subscribers. |
| Retries | Logical execution and attempts separated. |
| Business safety | Idempotency and reconciliation independent of tracing. |
| Performance | p95/errors tracked; tool latency separated from backend latency. |
| Privacy | No unauthorized secrets/PII/raw payloads logged. |
| Empirical verification | Tested with mock transport/Server and trace exporter, not just model output text. |

## 24. Self-Check Questions

**1. Can `conversationId` be used as the `traceId` for an entire conversation?**

No. A conversation can span many turns, whereas a distributed trace typically covers one request/workflow. Use `conversationId` to link multiple traces rather than replacing the trace ID.

**2. Is it a protocol error if two MCP Servers both use JSON-RPC `id=7`?**

No. IDs are scoped to a request/connection; combine them with `mcpConnectionId` and session/generation to tell them apart.

**3. Is `modelToolCallId` guaranteed to equal `mcpRpcRequestId`?**

No. The model provider and MCP JSON-RPC belong to two different protocols; the Host should map them via `toolExecutionId`.

**4. If Micrometer tracing is enabled, will every STDIO MCP Server automatically share the Host's `traceId`?**

No. STDIO has no HTTP headers; you need a compatible bridge or accept two traces/logs linked by connection and RPC ID mapping.

**5. Is `X-Correlation-ID` a mandatory standard MCP header?**

No. It is an optional application header. W3C Trace Context uses `traceparent`/`tracestate` on HTTP-capable transports.

**6. Should `traceId`, `conversationId`, and `orderId` be placed in metric labels?**

No. They have high cardinality and may be sensitive. Use bounded-cardinality tags and keep unique IDs in logs/traces according to policy.

**7. Why shouldn't `MDC.get("principalId")` be used as the basis for authorization?**

Because MDC is for logging and can be missing or misbound if context propagation fails. Identity must come from a trusted authentication/authorization context.

**8. If the Host observes 6.5 seconds of tool latency and the Server handler reports 6 seconds, can we conclude network latency is 0.5 seconds?**

Not necessarily. Boundaries differ, and queueing, serialization, retries, or clock skew can affect the difference. You need finer-grained spans and critical-path analysis.

**9. If a tool executes two attempts after a timeout, how many model proposals should be counted?**

If the model proposed the tool once, the logical model tool call count is one, while transport attempts equal two. Metrics must distinguish these two counters.

**10. Why keep `businessOperationId` if you already have `traceId`?**

Trace IDs serve observability; business operation IDs support durable state, idempotency, and transaction reconciliation, even after traces expire.

**11. If a span does not appear due to sampling, does that mean the tool was never called?**

No. Sampling can drop spans. Cross-check logs, metrics, and appropriate business records.

**12. Can an STDIO logger print JSON logs to stdout as long as they parse as valid JSON?**

No. STDIO stdout is reserved for **valid MCP JSON-RPC messages**, not arbitrary JSON lines. Send logs to stderr or a dedicated collector.

**13. If both Orders and Policy tool calls run in parallel, can we add their durations to get the turn's total latency?**

No. Overlapping spans do not add up to wall time; examine wall-clock duration and the critical path.

**14. Why shouldn't `traceId` be exposed in tool arguments for the model to fill in?**

Because model arguments are not a trusted source of tracing context. The Host/tracer must generate and propagate correlation metadata through trusted adapters and transports.

**15. Can `traceparent` replace an OAuth Bearer token?**

No. Trace context neither authenticates nor authorizes, and it does not prove access rights to any resource.

**16. When a tool returns `CallToolResult.isError=true` with HTTP status 200, what outcome should be recorded?**

Record **`tool_error`** per MCP semantics rather than marking success simply because HTTP transport succeeded.

**17. Why can context be lost when running with `@Async` or Reactor?**

Because MDC/`ThreadLocal` is bound to the current thread, while async and reactive pipelines can switch threads. Proper context propagation, explicit metadata passing, and concurrency testing are required.

**18. What proves that a distributed trace is actually connected across MCP HTTP?**

**Evidence that real requests carry `traceparent`**, the Server extracts it properly, and the tracing backend displays the expected span/link relationships; simply adding dependencies is not enough.

---

**Takeaway:** To trace “which question triggered which tool and where it slowed down,” never rely on a single ID for everything. Keep **`conversationId` for history, `turnId` for a turn, `toolExecutionId` for one logical execution, `mcpConnectionId` + JSON-RPC `id` for MCP requests, `traceId`/`spanId` for distributed tracing, and `businessOperationId` for durable transactions**. Over **HTTP**, verify that W3C `traceparent` is truly injected and extracted; over **STDIO**, never assume HTTP headers or automatic propagation exist. Combine **correlated logs, properly scoped spans, and low-cardinality metrics**, protect PII and credentials, test fan-out, retries, and async flows, and keep authorization and idempotency separate from telemetry. Only when you have real evidence across **Host → MCP → backend** will your system have the visibility needed for root-cause error analysis and principled performance optimization.

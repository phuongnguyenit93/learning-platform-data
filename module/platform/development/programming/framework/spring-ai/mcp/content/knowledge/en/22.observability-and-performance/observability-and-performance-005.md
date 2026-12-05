# Tracing Across ChatClient, MCP Client, and MCP Server When Integration Allows

> **Chapter:** Observability and Performance Optimization  
> **Module:** SPRING_AI_MCP  
> **Context:** Spring AI integrates the Model Context Protocol (MCP) so AI applications can access tools, resources, and prompts through a unified contract. A user request may flow through `ChatClient`, `ChatModel`, `ToolCallbackProvider`, the MCP Client, STDIO/HTTP transport, the MCP Server, and then a database or external API. To diagnose a slow or failed answer, you must connect **traces, spans, metrics, and logs** across components **when your SDK version and environment actually support it**. You cannot assume that simply enabling Spring Boot Actuator automatically places every MCP call inside one continuous distributed trace.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish trace, span, `traceId`, `spanId`, parent/child, span link, conversation ID, and business correlation ID.
2. Identify the observations Spring AI records around `ChatClient`, `ChatModel`, advisors, and tool calling.
3. Map the span-by-span path from `ChatClient` to MCP Client, transport, MCP Server, and domain services.
4. Configure Spring Boot Actuator, Micrometer Tracing, and OpenTelemetry/OTLP for the right Spring Boot release line.
5. Explain W3C `traceparent`, `tracestate`, `baggage` over HTTP and MCP `_meta` metadata.
6. Understand when STDIO/Streamable HTTP can propagate trace context and when only log correlation is available.
7. Add observations at the MCP gateway/handler in Java without fabricating MCP Java SDK API methods.
8. Measure latency, timeouts, retries, streaming, and cancellation accurately along the real lifecycle.
9. Keep prompts, tool arguments/results, tokens, PII, and sensitive tenant data out of observability telemetry.
10. Test end-to-end tracing, context propagation, sampling, concurrency, and upgrade regressions.

## 1. Why Does a Single AI Request Need Multiple Spans?

A user asks:

> “Where is order DH-108 right now, and is it eligible for a return?”

A single `ChatClient` turn may call the model to plan, invoke `get_order_status`, invoke `check_return_eligibility`, and call the model again to synthesize the response. If you only have a log reading `response_time=2400ms`, you cannot tell whether the time went to the model provider, MCP transport, backend service, or database.

~~~mermaid
flowchart LR
    U["User request"] --> C["ChatClient"]
    C --> M["ChatModel/provider"]
    M --> C
    C --> P["ToolCallbackProvider"]
    P --> MC["MCP Client"]
    MC --> T["HTTP / STDIO"]
    T --> MS["MCP Server"]
    MS --> H["Tool handler"]
    H --> D["Domain service"]
    D --> DB["DB / internal API"]
    DB --> D
    D --> MS
    MS --> T
    T --> C
    C --> R["Response"]
~~~

A useful trace needs to answer:

- How many model turns and tool calls ran?
- Which tool was slowest? How many retries happened?
- Did the error occur in the model, JSON-RPC, MCP handler, authentication, or database?
- Did the server commit the request while the client lost the response?
- Where did a reactive callback lose its parent context?
- Was a `resources/read` or `prompts/get` call left uninstrumented?
- Did two concurrent users calling the same tool get their traces or tenant contexts mixed up?

**A missing span does not prove an operation never ran.** It may have been dropped by sampling, missing instrumentation, or never exported.

## 2. Trace, Span, Metric, and Log: Distinct Concepts

| Component | Meaning | Example |
| --- | --- | --- |
| Trace | End-to-end journey of an operation | HTTP request → model → MCP → DB |
| Span | Timed unit of work with start/end/attributes | `spring.ai.tool` |
| Trace ID | Identifies one trace, typically 32 hex chars | `4bf92f3577b34da6a3ce929d0e0e4736` |
| Span ID | Identifies one span, typically 16 hex chars | `00f067aa0ba902b7` |
| Parent span | Direct causal relationship | MCP Server span is a child of client HTTP span when propagation works |
| Span link | Relationship between traces ill-suited to parent–child hierarchy | Background job running after request finished |
| Correlation ID | Application identifier for searching logs/workflows | `demo-op-100` |
| Metric | Aggregated numeric telemetry | P95 latency, tool error count |
| Log | Discrete diagnostic event | `get_order_status timeout attempt=2` |

### 2.1. Never Conflate IDs

~~~text
conversationId:       conv-demo-09
businessOperationId:  return-demo-123
traceId:              4bf92f3577b34da6a3ce929d0e0e4736
spanId:               00f067aa0ba902b7
jsonRpcId:            17
toolCallId:           tool-call-demo-1
~~~

- A conversation can span many chat turns, each generating one or more traces.
- JSON-RPC `id` matches a request to its response, not a span ID.
- `toolCallId` used by the model/adapter is not a user identity.
- Legacy transport `Mcp-Session-Id` is not a trace ID.
- A business idempotency key is a deduplication contract, not a telemetry ID.

**A Trace ID is not a credential; never use it in place of authentication, authorization, or idempotency.**

## 3. Ideal Tracing vs. Reality

A **desired** trace tree using synthetic timings:

~~~text
HTTP POST /chat                          2400ms
└── spring.ai.chat.client                 2240ms
    ├── gen_ai.client.operation            780ms
    │   └── model HTTP request              745ms
    ├── spring.ai.tool                      610ms
    │   └── app.mcp.client.call              580ms
    │       └── MCP HTTP POST                550ms
    │           └── MCP Server tools/call    520ms
    │               └── domain.order.read   470ms
    │                   └── db.query         445ms
    └── gen_ai.client.operation             750ms
        └── model HTTP request              720ms
~~~

**This is an observability target, not a guaranteed default Spring AI span tree.**

An actual capture may show two disconnected traces:

~~~text
Trace A
  HTTP POST /chat
  └── spring.ai.chat.client
      ├── gen_ai.client.operation
      └── spring.ai.tool

Trace B
  MCP Server HTTP POST /mcp
  └── domain.order.read
      └── db.query
~~~

Possible causes include an SDK not injecting/extracting W3C context, an async callback dropping context, uninstrumented transport, or sampling differences. Never report “end-to-end tracing PASS” when the two span trees are actually disconnected.

### 3.1. Three Observability Levels to Name Accurately

| Level | Criterion |
| --- | --- |
| **Continuous distributed tracing** | Shared `traceId` and valid parent–child/span links across processes |
| **Multi-trace correlation** | Independent logs or spans carry a valid correlation ID |
| **Per-service observability** | Each service emits its own metrics/logs/spans without linking a request across hops |

A correlation ID is still valuable, yet **does not prove** parent–child causality.

## 4. Which Observations Does Spring AI Emit?

According to Spring AI 2.x Observability documentation, key observations include:

| Component | Typical Observation | Useful For |
| --- | --- | --- |
| `ChatClient.call()` / `stream()` | `spring.ai.chat.client` | Chat turn processing duration |
| Advisors | `spring.ai.advisor` | Advisor chain latency |
| `ChatModel.call()` / `stream()` | `gen_ai.client.operation` | Model/provider latency |
| Tool calling | `spring.ai.tool` | Tool execution duration |
| VectorStore (when used) | `db.vector.client.operation` | Query/add/delete/upsert |
| Instrumented HTTP client/server | Library-specific names | Network timing, HTTP status |

Observation names, attributes, and metric names can differ across Spring AI 1.x, 2.x, providers, and SDKs. **Never infer that every MCP Client/Server gets its own span merely because `spring.ai.tool` is present.**

### 4.1. Tool Attributes and Data Limits

Illustrative attributes documented in Spring AI:

~~~text
spring.ai.tool.definition.name
spring.ai.tool.type
spring.ai.tool.call.id
spring.ai.tool.call.arguments    (optional; sensitive)
spring.ai.tool.call.result       (optional; sensitive)
~~~

Managed tool names work well for grouping metrics. Raw arguments/results can contain order numbers, emails, documents, prompt injections, or credentials: **do not export those contents by default**.

### 4.2. `ToolCallbackProvider` Does Not Guarantee Distributed Tracing

Java example integrating tools:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.model.ChatModel;
import org.springframework.ai.tool.ToolCallbackProvider;

public ChatClient buildClient(
        ChatModel model,
        ToolCallbackProvider mcpTools) {
    return ChatClient.builder(model)
            .defaultToolCallbacks(mcpTools)
            .build();
}
~~~

`defaultToolCallbacks(mcpTools)` simply registers tool callbacks. If a callback performs an MCP HTTP request using an instrumented client, child spans may appear; if the client uses an uninstrumented transport, you only see the `ChatClient` side.

**Spring AI Client `ToolContext` is not equivalent to the MCP Server's request context or HTTP principal.**

### 4.3. Streaming Can Prevent Proper Span Nesting

`ChatClient.stream()` runs over a reactive pipeline. Some SDKs switch threads or use async callbacks, dropping the active `Observation` unless context propagation is configured properly. Current Spring AI docs also note HTTP span limitations in certain streaming paths. Test against your exact build rather than assuming `call()` and `stream()` yield identical span graphs.

## 5. Preparing Spring Boot Actuator, Micrometer, and OTLP

**First:** lock your Spring Boot line, Spring AI BOM, and transport. Tracing setup differs between Boot 3.x and Boot 4.x.

### 5.1. Spring Boot 3.x

For a Spring Boot 3.5 application, common dependencies:

~~~xml
<dependencies>
  <dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
  </dependency>
  <dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-tracing-bridge-otel</artifactId>
  </dependency>
  <dependency>
    <groupId>io.opentelemetry</groupId>
    <artifactId>opentelemetry-exporter-otlp</artifactId>
  </dependency>
</dependencies>
~~~

Example configuration:

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
~~~

`probability: 1.0` is **for tests only** to inspect all spans. Production requires sampling tuned to traffic volume, data sensitivity, and telemetry budget.

### 5.2. Spring Boot 4.x

Boot 4 documentation introduces a different OpenTelemetry starter and property structure:

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-opentelemetry</artifactId>
</dependency>
~~~

Boot 4 example (verify against your exact release):

~~~yaml
management:
  tracing:
    sampling:
      probability: 1.0
  opentelemetry:
    tracing:
      export:
        otlp:
          endpoint: http://localhost:4318/v1/traces
~~~

Never mix Boot 3 and Boot 4 dependencies/properties in the same configuration without checking your release. Having an MCP or `ChatClient` starter does not replace exporter setup.

### 5.3. Verify the Collector Before Adding MCP

1. Boot the application with tracer and Actuator configured.
2. Send a test HTTP request to a simple endpoint.
3. Confirm local spans are created.
4. Confirm the exporter delivers spans to the OTLP collector/trace backend.
5. Verify `service.name` and resource attributes.
6. Confirm log correlation once the logging bridge is configured.
7. Only then test `ChatClient` and MCP.

**Having dependencies on the classpath does not prove traces reach the collector.** Wrong URLs, broken exporters, or sampling can all leave the backend empty.

## 6. W3C `traceparent`, `tracestate`, and `baggage`

Example `traceparent`:

~~~text
00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
~~~

Structure:

- Version `00`.
- 16-byte Trace ID (32 hex chars).
- 8-byte Parent Span ID (16 hex chars).
- 2-hex-char trace flags (e.g., sampled bit).

`tracestate` carries vendor-specific tracing state. `baggage` carries key/value pairs propagated with the context across services.

### 6.1. HTTP Tracing Across MCP

~~~text
App current span
  -> HTTP client injects W3C traceparent/tracestate
  -> reverse proxy forwards per policy
  -> MCP Server extracts context
  -> Server handler span
  -> Domain/DB spans
~~~

Verify every link in the chain:

1. Is the HTTP client used by the MCP SDK instrumented?
2. Is the current span still active in the thread/reactive context when dispatching?
3. Are the request headers actually injected on the wire?
4. Does a gateway or reverse proxy strip or overwrite headers?
5. Does the MCP HTTP Server extract the header and create a server span with the right parent?
6. Do async handlers preserve trace context downstream?
7. Do exporters in both processes persist spans cleanly?

An HTTP client built from Spring Boot's auto-configured `RestClient.Builder` can propagate automatically; **an MCP SDK constructing its own HTTP client does not necessarily use that builder**.

### 6.2. W3C Metadata Is Not Authentication

External clients can craft arbitrary `traceparent` values, so:

- Validate format and length.
- Reject all-zero IDs per W3C rules.
- Never use `traceId` in place of user identity, JWT, or object ACLs.
- Never put bearer tokens, sensitive tenants, or PII into `baggage`.
- Cap `tracestate` and `baggage` sizes to prevent overload.
- Define a trust boundary when accepting a remote parent.

Trace context supports observability—it never grants access to read a resource or invoke a tool.

## 7. MCP `_meta` and Version-Specific Tracing Conventions

In MCP 2026-07-28, SEP-414 documents W3C keys inside request `_meta`:

~~~text
traceparent
tracestate
baggage
~~~

These keys have **no prefix**, an intentional exception to metadata namespacing rules. Modern MCP also passes version/capability metadata inside `_meta` per request.

Illustrative example:

~~~json
{
  "jsonrpc": "2.0",
  "id": 42,
  "method": "tools/call",
  "params": {
    "name": "get_order_status",
    "arguments": {"orderId": "DH-108"},
    "_meta": {
      "io.modelcontextprotocol/protocolVersion": "2026-07-28",
      "io.modelcontextprotocol/clientCapabilities": {},
      "traceparent": "00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01"
    }
  }
}
~~~

**This example focuses on trace context** and does not claim to include every field required by all modern SDKs. Real clients must satisfy full handshake, discovery, and metadata requirements for the chosen revision.

### 7.1. Having `traceparent` Does Not Mean the SDK Connected the Trace

An SDK might preserve `_meta.traceparent` verbatim without extracting it into the active tracer context. As a result, Server domain spans still start a separate root trace.

To truly connect the span graph:

1. The Client has an active span.
2. The Client injects valid trace context into the carrier.
3. The Server receives and validates the carrier.
4. The Server extracts the remote parent into its tracer context.
5. Domain handlers create spans inside that scope.
6. Exporters record matching `traceId` and parentage.

Never simply grep for `_meta.traceparent` in logs and declare “distributed tracing works.”

### 7.2. HTTP-Layer Metadata Differs from MCP-Layer Metadata

On Streamable HTTP, both may be present:

~~~text
HTTP header traceparent
JSON-RPC params._meta.traceparent
~~~

Precedence rules when both exist depend on protocol version and SDK implementation. Follow the real spec/adapter and trust policy; never overwrite one with the other by guesswork.

### 7.3. Legacy MCP 2025 vs. Modern MCP 2026 Differ

Legacy 2025-11-25 and earlier revisions have a different lifecycle and session model than modern 2026-07-28. Some legacy SDKs/transports can still pass HTTP W3C context or extension metadata, yet **you must not force modern 2026 `_meta` requirements onto legacy targets**.

Lock Spring AI BOM + MCP Java SDK + transport in integration tests. Where an SDK lacks automatic support, add manual instrumentation or a correlation fallback.

### 7.4. Never Derive Authorization from `_meta`

A payload carrying `_meta.isAdmin=true` or `_meta.tenantId=tenant-a` is still client-controlled data. Never treat those fields as a verified principal; enforce authentication and tenant/object ACLs in the backend.

## 8. STDIO: No HTTP Headers

MCP STDIO uses `stdin`/`stdout` between Host and child process:

~~~text
Spring AI application
  -> MCP Client
     -> child MCP Server via STDIO
        -> Tool handler
        -> Domain service
~~~

There is no HTTP `traceparent` header. Suitable options:

1. When protocol and SDK support it, inject/extract W3C trace context in message `_meta`.
2. Use instrumentation provided by the actual MCP Java SDK.
3. Where unsupported, use an application correlation ID passed in contracted metadata.
4. Claim only “log correlation” when active parent–child spans do not exist.
5. Never log to stdout.

### 8.1. STDIO stdout Must Remain a Pure Protocol Stream

~~~text
stdout: JSON-RPC messages only
stderr: sanitized diagnostics or trace logs
~~~

Printing `System.out.println("traceId=...")` to stdout can break the MCP Client parser. Use stderr or a separate telemetry exporter.

### 8.2. Environment Variables Do Not Carry Per-Request Parents

`OTEL_SERVICE_NAME` and collector endpoints let the process export traces, but cannot carry the parent span of individual `tools/call` requests. Never use a global `CURRENT_TRACE_ID` variable across concurrent requests.

## 9. Adding an Observation at the MCP Client Gateway

When the SDK does not emit sufficient spans per MCP call, the application can wrap its MCP invocation boundary with Micrometer `Observation`.

~~~java
package example.mcp.observability;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

public final class TracedOrderMcpGateway {

    private final ObservationRegistry registry;
    private final OrderMcpGateway delegate;

    public TracedOrderMcpGateway(
            ObservationRegistry registry,
            OrderMcpGateway delegate) {
        this.registry = registry;
        this.delegate = delegate;
    }

    public OrderStatusDto getOrderStatus(String orderId) {
        return Observation.createNotStarted(
                "app.mcp.client.call", registry)
            .lowCardinalityKeyValue("mcp.method", "tools/call")
            .lowCardinalityKeyValue(
                "mcp.tool.name", "get_order_status")
            .lowCardinalityKeyValue("mcp.transport", "http")
            .observe(() -> delegate.getOrderStatus(orderId));
    }
}
~~~

`OrderMcpGateway` and `OrderStatusDto` are **application-defined classes**, not MCP SDK APIs. `delegate` wraps the MCP sync client, async client, or `ToolCallback` per your version.

### 9.1. What Does This Observation Provide?

- Measures wall-clock duration of the synchronous adapter.
- Provides a meaningful observation name with low-cardinality tags.
- Separates MCP tool time from `ChatModel` time.
- Records error classifications or attempt counts if extended by the app.
- Lets a configured tracing bridge create spans when registry/tracer are wired.

### 9.2. Limits with Async/Reactive Calls

`Observation.observe(...)` in the example wraps a **synchronous lambda**. If `delegate` returns a `Mono`/`Flux`, the network call may execute after the span already closed. For reactive flows, bind observations to **actual subscription, `onComplete`, `onError`, and `cancel`**, and propagate Reactor `Context`.

Never call `Thread.sleep` on an event loop or close a span right when a method returns an unsubscribed publisher.

### 9.3. Never Put `orderId` into a Metric Label

Registered tool names belong in labels; `orderId`, emails, or raw arguments have high cardinality and may contain PII. Use an access-controlled audit store when you need links to specific business entities.

## 10. Adding Observations at the MCP Server Handler

An HTTP server span often only sees the `/mcp` route, not whether the body is `tools/call`, `resources/read`, or `prompts/get`. To break down latency by operation, add an observation at the handler, dispatcher, or service layer.

Pseudocode:

~~~text
handleMcpOperation(request, verifiedCaller):
  method = validatedMcpMethod(request)
  target = allowedTargetNameOrUnknown(request)

  observation = start("app.mcp.server.operation")
    lowCardinality:
      mcp.method = method
      mcp.target = target
      mcp.outcome = success|error|denied

  within observation:
    validate input/schema
    authorize principal + tenant + object
    invoke domain service
    sanitize result
  finally:
    stop observation
~~~

**Do not treat `start` or `validatedMcpMethod` as real Java SDK APIs.** Real extension points depend on Spring AI MCP annotations, request exchanges, callbacks, and versions.

### 10.1. Cap Unregistered Tool Names

When a caller sends an arbitrarily long or random tool name, never pass it straight into a metric label. Collapse unknown names into a fixed `unknown` label while checking length and log safety. Otherwise, a client can trigger a cardinality explosion.

### 10.2. Tools, Resources, and Prompts All Need Observation

A server may expose:

- `tools/list`, `tools/call`.
- `resources/list`, `resources/read`.
- `prompts/list`, `prompts/get`.
- Completions or subscriptions when capabilities allow.

`spring.ai.tool` does not cover all three MCP groups on its own. Add observations on the corresponding handlers if you want full coverage.

### 10.3. Telemetry Must Never Fail Business Calls Needlessly

An unavailable collector should drop or degrade telemetry per policy rather than blocking threads or failing an order-lookup tool because the exporter timed out. Separate mandatory business audits from general observability.

## 11. Context Propagation Across Thread Boundaries

### 11.1. `CompletableFuture` or Executors

~~~text
HTTP request thread has parent span
    -> CompletableFuture.supplyAsync(...)
    -> executor thread loses ThreadLocal context
    -> MCP Client call creates new trace root
~~~

Use the official Micrometer/OTel/Spring context propagation wrappers for your executor. Never store `currentTraceId`, `currentTenant`, or tokens in a shared mutable singleton.

### 11.2. Reactor and WebFlux

In Reactor, context can live inside reactive `Context`. You must:

- Instrument at actual subscription time.
- Propagate across scheduler switches and callbacks.
- End spans on complete, error, or cancel.
- Never block event-loop threads on tracing/exporters.
- Keep caller/security context separate from tracing context.
- Ensure two concurrent requests never cross-contaminate contexts.

Seeing matching `traceId` values in logs via MDC **does not prove** parent–child spans are linked; verify in the exporter.

## 12. Streaming, TTFT, and Wall-Clock Time

A streaming request has multiple milestones:

| Milestone | Meaning |
| --- | --- |
| `user_request_received` | App receives request |
| `model_request_started` | Model request sent |
| `model_first_token_received` | TTFT when provider streams tokens |
| `tool_callback_started` | Tool invocation starts |
| `mcp_request_sent` | MCP Client dispatches request |
| `mcp_server_received` | MCP Server receives request |
| `domain_service_started` | Business logic starts |
| `mcp_result_received` | Tool result received |
| `model_final_completed` | Model finishes |
| `user_response_completed` | App finishes sending response |

**TTFB** (time to first HTTP byte) does not equal **TTFT** (time to first model token). The first SSE event may be a control or heartbeat frame rather than answer content.

### 12.1. End Spans with the Real Lifecycle

`ChatClient.stream()` returns a publisher; the span must stay open until stream completion or cancellation, not when the method returns the `Flux`. If the user cancels after token 10, record the outcome as `cancelled` per instrumentation rather than reporting success.

### 12.2. Cancellation Does Not Roll Back Write Tools

If a tool already committed a transaction before the client cancels the stream, the span may record cancellation even though the business side effect succeeded. Rely on transaction state and idempotency keys—never treat span status as proof of rollback.

### 12.3. Never Sum Parallel Span Durations

Two tools running concurrently for 500 ms total 1,000 ms of span duration yet take roughly 500 ms of wall-clock time. Find bottlenecks via critical path, concurrency overlap, and start/end timestamps.

## 13. Retries and Error Classification in Traces

A read operation might retry:

~~~text
app.mcp.client.call get_order_status 1250ms
  ├─ attempt 1  220ms => HTTP 503
  ├─ backoff    250ms
  ├─ attempt 2  300ms => timeout
  ├─ backoff    230ms
  └─ attempt 3  250ms => success
~~~

This span tree is **application-designed**; do not assume the MCP Java SDK automatically creates per-attempt spans.

### 13.1. HTTP Outcome Differs from MCP Tool Outcome

| Scenario | Recorded in Tracing |
| --- | --- |
| HTTP 401 | Authentication failure; do not log bearer token |
| HTTP 403 | Authorization denied |
| JSON-RPC invalid params | Protocol/validation error |
| Unknown tool | Registry/protocol error |
| HTTP 200 + `isError=true` | Tool execution error |
| HTTP 503/504 | Transport/upstream error |
| Timeout | Unknown whether backend already committed |
| User cancels | Cancellation |
| Retries exhausted | Exhausted attempts/deadline |

An HTTP 200 alone does not prove the tool succeeded. Never retry a write tool solely because a span errored, since response failures can happen **after the server committed**.

### 13.2. A Trace ID Is Not an Idempotency Key

`create_return_request` may commit and then lose its response. Tracing helps spot the incident, yet cannot prevent creating duplicate requests. Use idempotency keys, transactions, reconciliation, and business state checks—never JSON-RPC `id` or `traceId` for deduplication.

## 14. Metrics Alongside Tracing

The metric names below are **application recommendations**, not default metrics guaranteed by every SDK.

| Metric | Goal |
| --- | --- |
| `app.mcp.client.calls` | Calls by method and outcome |
| `app.mcp.client.duration` | Client operation latency |
| `app.mcp.server.calls` | Server request count |
| `app.mcp.server.duration` | Server handler latency |
| `app.mcp.tool.errors` | Tool execution errors |
| `app.mcp.transport.errors` | Transport failures |
| `app.mcp.retries` | Extra retry attempts |
| `app.mcp.inflight` | Concurrent in-flight operations |
| `app.mcp.stream.cancelled` | Cancelled streams |
| `app.mcp.trace.propagation.miss` | Missing expected parent context |
| `app.mcp.domain.duration` | Domain service latency |
| `app.mcp.invalid.inputs` | Validation failures |
| `app.mcp.response.bytes` | Response size distribution |

Micrometer meter names may be transformed during Prometheus export. Do not expect identical dots/underscores across every backend.

### 14.1. Use Low-Cardinality Labels Only

Appropriate:

~~~text
mcp.method = tools/call
mcp.tool.name = get_order_status
mcp.transport = http|stdio
mcp.outcome = success|error|timeout|denied
~~~

Inappropriate:

~~~text
orderId = DH-108
traceId = 4bf92f...
userEmail = ...
promptText = ...
authorization = Bearer ...
~~~

`traceId` is unique per trace and causes massive cardinality growth if placed in metric labels. User data also risks privacy leaks.

### 14.2. Percentiles and Histograms

P50 captures typical latency; P95/P99 expose tail latency. Best practices:

- Separate `ChatModel`, MCP transport, and domain service latencies.
- Group by registered tool names or operation classes.
- Monitor MCP tool error rates alongside HTTP 5xx rates.
- Measure total operation duration **including** retries and backoff.
- Separate streaming durations from unary tool latencies.
- Avoid drawing conclusions from tiny sample sizes.

## 15. Security and Access Control for Traces

Exporters, collectors, Jaeger, Tempo, and Zipkin store telemetry data. Traces may be viewed by staff unauthorized to read business documents. Never send raw prompts, tool arguments, or tool outputs to telemetry by default.

### 15.1. Configuration to Suppress Content Capture

Spring AI 2.x documents content-logging properties such as:

~~~yaml
spring:
  ai:
    chat:
      client:
        observations:
          log-prompt: false
          log-completion: false
      observations:
        log-prompt: false
        log-completion: false
    tools:
      observations:
        include-content: false
~~~

Verify exact property names against your Spring AI version. Disabling these flags **does not guarantee** another HTTP SDK, gateway, or APM agent won't log bodies; audit the whole pipeline.

### 15.2. Data That Must Stay Out of Spans, Logs, and Baggage

- Bearer/refresh tokens, API keys, cookies.
- Raw prompts, model completions, and chat memory.
- Unfiltered `tools/call.arguments` or `CallToolResult.content`.
- Emails, street addresses, phone numbers, account numbers.
- Private resource URIs or file paths containing secrets.
- Binary contents, images, or internal documents.
- Stack traces or SQL queries revealing infrastructure secrets.
- Unauthorized `tenantId`/role claims propagated openly.
- Baggage carrying identifiers or credentials.

### 15.3. Minimal Structured Log

~~~json
{
  "timestamp": "2026-11-28T10:10:00Z",
  "service": "orders-mcp",
  "traceId": "4bf92f3577b34da6a3ce929d0e0e4736",
  "spanId": "00f067aa0ba902b7",
  "mcpMethod": "tools/call",
  "toolName": "get_order_status",
  "outcome": "timeout",
  "durationMs": 520,
  "attempt": 2
}
~~~

This is an application log schema, not a mandatory MCP format. Apply retention, masking, and role-based access control on the tracing backend.

### 15.4. External Trace Context Is Untrusted Input

A caller can craft a `traceId` and send huge `baggage`. Always:

1. Validate W3C format.
2. Cap total size and key counts.
3. Strip baggage carrying secrets or PII.
4. Defend against log injection via escaping/sanitization.
5. Never use trace metadata to grant permissions.
6. Apply quotas/sampling to prevent telemetry DoS.
7. Enforce trust boundaries when accepting a remote parent.

## 16. Correlation When the SDK Lacks Propagation Support

If the MCP Client cannot inject or the MCP Server cannot extract trace context, use an application correlation ID over a deliberately designed and validated metadata channel or HTTP header.

~~~text
App log:
  correlation=demo-op-100 tool=get_order_status outcome=timeout

MCP Server log:
  correlation=demo-op-100 method=tools/call outcome=error
~~~

Never push IDs into model prompts or tool arguments when the schema lacks that field. Never trust a caller-supplied string as business identity or authorization.

### 16.1. Honest Status Reporting

~~~text
Correlation available: YES
Same traceId across processes: NO / UNKNOWN
Parent-child relationship verified: NO
Both services export telemetry: YES
~~~

Correlation does not replace distributed tracing. It still aids triage, provided you state its limits clearly.

### 16.2. Background Work and Span Links

If an MCP tool launches a job that runs hours later, the original trace ends before the job starts. Never keep a parent span open indefinitely. Use business operation IDs or span links when supported by your SDK/tracer, protecting correlation metadata per policy.

## 17. Unit, Integration, and End-to-End Testing

### 17.1. Unit Testing Observations

Use `ObservationRegistry` with a test handler or in-memory recorder to verify:

- Exact observation names.
- Low-cardinality tags.
- Observation closes on both success and error.
- Zero raw prompts, tokens, or PII in attributes.
- Unknown tool names never enter metric labels verbatim.
- Retry counts are not multiplied erroneously.
- Tool error `isError=true` is never recorded as a false success.

Unit tests do not need a live collector; never assert exact nanosecond timings.

### 17.2. Testing Streamable HTTP

1. Start App/`ChatClient` and MCP Server in separate test contexts or processes.
2. Enable 100% sampling **in tests only**.
3. Use a test collector or in-memory span exporter.
4. Use a fake `ChatModel` that selects `get_order_status`.
5. Verify app spans `spring.ai.chat.client`/`spring.ai.tool`.
6. Check that outbound MCP Client HTTP requests carry W3C trace context if supported by the integration.
7. Verify the server extracts the remote parent and creates a child span.
8. Assert matching `traceId` and `parentSpanId` **against the actually injected span**, rather than guessing from diagrams.
9. Exercise `isError`, HTTP 403, timeouts, and cancellation.
10. Scan exported spans/logs for canary secrets.
11. Run two users concurrently and verify neither traces nor tenants mix.
12. If auto-propagation is absent, report partial tracing and test the correlation fallback.

### 17.3. Testing STDIO

1. Spawn the MCP Server child process.
2. Verify stdout carries only JSON-RPC messages.
3. If supported by the SDK, pass `_meta.traceparent` per request.
4. Verify the server extracts and creates per-request spans.
5. Send two concurrent requests with distinct trace IDs.
6. Inspect stderr/exporter instead of printing logs to stdout.
7. Restart the process and verify stale context is never reused.
8. When propagation is absent, test log correlation and document the gap.

### 17.4. Using a Fake `ChatModel` to Test Tool Decisions

~~~text
ChatClient receives test prompt
  -> fake model selects get_order_status
  -> ToolCallbackProvider invokes MCP Client
  -> MCP Server returns fake order status
  -> fake model produces fixed final response
  -> inspect spans, metrics, logs
~~~

Real LLMs vary tool call counts or skip tools, making negative/integration tests flaky. Use a fake model for the tracing contract; save live models for separate evaluations.

## 18. Tracing and Performance Test Matrix

| Code | Scenario | Expected Result |
| --- | --- | --- |
| T1 | `ChatClient.call()` succeeds | Observation emitted when enabled |
| T2 | `ChatClient.stream()` completes | Span closes at proper lifecycle end |
| T3 | Advisor runs | Advisor observation emitted if supported |
| T4 | Model selects a tool | `spring.ai.tool` or equivalent span emitted |
| T5 | Instrumented MCP Client HTTP | W3C carrier present |
| T6 | MCP Server HTTP extracts carrier | Same `traceId` and valid parentage |
| T7 | Gateway strips header | Trace gap detected |
| T8 | Uninstrumented HTTP SDK | Partial trace documented honestly |
| T9 | STDIO supports `_meta` tracing | Server extracts context accurately |
| T10 | STDIO has no bridge | Correlation fallback works |
| T11 | Legacy MCP version | Modern-only rules not forced |
| T12 | Modern MCP 2026-07-28 | `_meta` conforms to version |
| T13 | Malformed `traceparent` | No crash; rejected/ignored per policy |
| T14 | All-zero Trace ID | Never propagated as valid context |
| T15 | Oversized baggage | Size limit enforced |
| T16 | Baggage contains fake token | Never exported to telemetry |
| T17 | Two tenants call concurrently | No cross-contamination of security/trace context |
| T18 | Reactor switches schedulers | Parent kept when configured |
| T19 | `CompletableFuture` switches threads | Context preserved or gap flagged |
| T20 | HTTP 200 with `isError=true` | Recorded as tool error |
| T21 | HTTP 401/403 | Classified as auth failure; bearer never logged |
| T22 | MCP Client timeout | Span closes with accurate outcome |
| T23 | Streaming cancellation | Span does not leak open |
| T24 | Read tool retries | Attempts/backoff recorded accurately |
| T25 | Write tool commits then loses response | Trace never replaces idempotency |
| T26 | OTLP collector outage | Business path unaffected per policy |
| T27 | Low sampling rate | Missing trace does not imply request never ran |
| T28 | Prompt/result contains canary | Raw content never exported |
| T29 | Very long unknown tool name | Cardinality attack prevented |
| T30 | STDIO debug log printed to stdout | Test fails |
| T31 | Two tools run in parallel | Spans reflect overlap |
| T32 | Cache hit | No fake network span recorded |
| T33 | `resources/read`, `prompts/get` | Observed when integration supports it |
| T34 | Spring AI/MCP Java SDK upgrade | Tracing contract holds or gap surfaced |
| T35 | Model P95 increases | Trace isolates model bottleneck |
| T36 | MCP domain P95 increases | Trace isolates server bottleneck |
| T37 | Wrong exporter endpoint | Collector gap caught |
| T38 | Permissions revoked | Trace neither grants access nor leaks data |
| T39 | Tool execution error has PII canary | Never leaks into spans/logs |
| T40 | Caller-forged correlation ID | Never becomes trusted identity |

### 18.1. Accurate Parentage Assertions

~~~text
appHttpSpan.traceId == appChatSpan.traceId

IF propagationSupported:
  outboundContext.traceId == serverMcpSpan.traceId
  outboundContext.spanId == serverMcpSpan.parentSpanId

IF propagationUnsupported:
  record PARTIAL_TRACE
  verify safe correlation fallback
~~~

An HTTP client span may sit between the app wrapper and the MCP Server. The true parent is **the injected span context**, not a span guessed by the test.

### 18.2. Privacy Canary Tests

Use synthetic values:

~~~text
prompt: TEST_PRIVATE_PROMPT_CANARY
tool arguments: TEST_ORDER_CANARY
baggage: TEST_UNSAFE_BAGGAGE_CANARY
~~~

Scan spans, logs, exported telemetry, and metric labels to ensure none of these strings appear where policy forbids them. Never use real tokens or real PII as test fixtures.

## 19. Hands-On Lab: Observing One Question Across Two MCP Tools

**Context:** Spring Boot + Spring AI `ChatClient` handling an order question. The MCP Server provides `get_order_status`, `check_return_eligibility`, resource `kb://policy/returns`, and prompt `explain-return-policy`.

**Requirements:**

1. Lock Spring Boot, Spring AI BOM, MCP Java SDK, and transport/protocol versions.
2. Enable Actuator/Micrometer Tracing/OpenTelemetry and verify the collector.
3. Use a Fake `ChatModel` for deterministic dual tool calls.
4. Verify `spring.ai.chat.client`, `gen_ai.client.operation`, and `spring.ai.tool` where supported.
5. Add an `app.mcp.client.call` `Observation` at the app-controlled gateway.
6. For HTTP, verify W3C headers and remote parentage; for STDIO, test `_meta` if supported by the SDK.
7. Add server handler/domain observations using your actual API version.
8. If the SDK does not link context, document the gap and use a contracted correlation ID.
9. Measure model, callback, MCP network, domain/database, and end-to-end latencies.
10. Simulate `isError=true`, HTTP 403, timeout, and cancellation; record accurate outcomes.
11. For retries, track attempts and backoff without multiplying business side effects.
12. Test two concurrent users/tenants with zero context cross-talk.
13. Disable raw prompt/tool content logging and run canary tests.
14. Build a dashboard with P50/P95/P99 per allowlisted tool, error rate, and in-flight counts.
15. Verify a collector outage does not stall business requests.
16. Execute tests T1–T40 matching actual capabilities.
17. Test an SDK upgrade and compare span graphs/metadata to catch regressions.
18. Write a bottleneck report backed by span and metric evidence.

**Completion criteria:** trace the path across supported hops; claim distributed tracing only when remote parentage is verified; report partial traces clearly when a bridge is absent; classify errors/timeouts/cancellations accurately; keep secrets out of traces/logs and never replace authorization.

## 20. Self-Check Questions

**1. Are a Trace ID and a Conversation ID the same thing?**  
No. A conversation can span many traces and many chat turns.

**2. Does enabling Actuator guarantee the MCP Server span automatically becomes a child of the `ChatClient` span?**  
No. Actual instrumentation and trace context propagation are required.

**3. Is `traceparent` proof that the caller is authenticated?**  
No. A client can set it arbitrarily; the backend must still verify bearer identity and ACLs.

**4. Does seeing `_meta.traceparent` in a request prove the trace is connected?**  
No. The Server must extract the context, create/export spans, and maintain accurate parentage.

**5. Does STDIO use an HTTP `traceparent` header?**  
No. You need message metadata/SDK mechanisms or correlation as a fallback.

**6. Why shouldn't `traceId` be placed in Prometheus labels?**  
Extremely high cardinality because every trace ID is unique.

**7. Can HTTP 200 coincide with a tool error?**  
Yes. `CallToolResult.isError=true` signals a tool error even when HTTP transport succeeds.

**8. Does a Reactor scheduler automatically carry `ThreadLocal` tracer context?**  
Not by default. Integrated context propagation is required.

**9. Can we add the span durations of two parallel tools to get wall-clock latency?**  
No. Overlapping spans require critical-path analysis.

**10. Does stream cancellation prove a write tool rolled back on the backend?**  
No. Stream cancellation does not prove transaction rollback.

**11. Why shouldn't raw tool results be logged in traces by default?**  
Because they can contain secrets, PII, or internal documents.

**12. Does a shared correlation ID prove parent–child spans?**  
Not yet. You must verify `traceId` and `parentSpanId`/span links directly.

**13. Must a collector outage force business tools to fail?**  
Not in normal observability; exporters need bounded timeouts and budgets.

**14. What should you check when upgrading the SDK?**  
Span lifecycles, W3C propagation, `_meta`, observation names, and error mapping in the new release.

**15. Is an MCP session ID a trace ID or an access credential?**  
No. It is a legacy transport session handle and never replaces tracing or authentication.

## Reference Documentation

- Spring AI Observability: https://docs.spring.io/spring-ai/reference/observability/index.html
- Spring AI Tool Calling: https://docs.spring.io/spring-ai/reference/api/tools.html
- Spring AI MCP Integration: https://docs.spring.io/spring-ai/reference/api/mcp/mcp-overview.html
- Spring Boot 3.5 Tracing: https://docs.spring.io/spring-boot/3.5/reference/actuator/tracing.html
- Spring Boot Tracing (current): https://docs.spring.io/spring-boot/reference/actuator/tracing.html
- Spring Framework Observability: https://docs.spring.io/spring-framework/reference/integration/observability.html
- MCP Java SDK: https://java.sdk.modelcontextprotocol.io/
- MCP 2026-07-28 Transports: https://modelcontextprotocol.io/specification/2026-07-28/basic/transports
- MCP 2026-07-28 Release Candidate: https://blog.modelcontextprotocol.io/posts/2026-07-28-release-candidate/
- W3C Trace Context: https://www.w3.org/TR/trace-context/
- OpenTelemetry Context Propagation: https://opentelemetry.io/docs/concepts/context-propagation/

**Version note:** observation names, dependency properties, MCP request metadata, and SDK callback APIs depend on Spring Boot 3/4, Spring AI 1.x/2.x, legacy/modern MCP, and transport. Every example must be verified against your actual dependencies before production.

## Takeaway

To trace a Spring AI MCP system, observe **`ChatClient`, `ChatModel`, tool callbacks, MCP Client, transport, MCP Server, and domain services** separately. Spring AI provides observations such as `spring.ai.chat.client` and `spring.ai.tool`, yet **does not automatically guarantee** the entire MCP Client/Server chain shares one trace. Over HTTP, verify W3C headers; over STDIO or modern MCP, use `_meta.traceparent` when supported by your SDK. Claim end-to-end distributed tracing only when **real `traceId`/remote parentage is verified**; otherwise, use safe correlation and document the gap explicitly. Trace context is never a credential; tool errors differ from HTTP status; metrics must avoid high-cardinality labels; and prompts, PII, and raw tool results must never leak into telemetry. **Good observability provides accurate evidence of path, performance, and failure—even when it means honestly pointing out what remains unmeasured.**

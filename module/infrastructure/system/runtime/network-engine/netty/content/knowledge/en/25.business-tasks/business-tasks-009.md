# Propagating User Context, Logs, and Traces

## 1. Context: why does context easily get lost in Netty?

In the **Business Tasks** chapter of the `RUNTIME_NETWORK_ENGINE_NETTY` module, a server typically receives a request on a Channel, runs a chain of handlers in the pipeline, offloads blocking I/O or long computations to a separate executor, and then sends the result back to the client. Netty organizes asynchronous I/O using EventLoops; in return, **a single request can traverse multiple callbacks and multiple threads** before completing.

At every step, the system still needs to know:

- Which **authenticated user or service principal**, which tenant, and with what verified permissions does this request belong to?
- Which **request** does this log entry belong to so events of the same operation can be correlated?
- Which **trace/span** does work on Netty, the executor, and downstream services belong to in order to diagnose slowness or errors?

If you rely solely on `ThreadLocal` such as SLF4J MDC, data can vanish when a callback executes on another thread. Conversely, if you forget to clear MDC on a shared thread, logs from user A can be misattributed to user B. That is both an observability bug and a potential log information leak.

Lesson goal: **build an explicit request context, pass it across asynchronous boundaries, set up and clean up logging context with proper scoping, and link traces across components**. Examples use Java, Netty, SLF4J MDC, and illustrate OpenTelemetry integration points.

## 2. Distinguishing context types

| Component | Purpose | Scope and notes |
| --- | --- | --- |
| **Principal / actorId** | Identifies the authenticated user or service | Obtained from trusted authentication; never treat a client-sent `user-id` header as proof of identity |
| **tenantId** | Scopes data and authorization per tenant | Verify tenant access authorization; never trust a tenant value simply because it parsed |
| **requestId / correlationId** | Correlates logs and responses for one business request | Unique within a sufficiently wide scope; bound length/characters if accepting client-supplied values |
| **traceId** | Links all spans of a distributed transaction | One trace can span multiple downstream requests; obtained from valid trace context, never used for authorization |
| **spanId** | Identifies one step of work inside a trace | Changes when creating child spans; not synonymous with `requestId` |
| **MDC** | Attaches fields like `requestId`, `traceId` to each log record | Usually **thread**-bound; must be set and restored across thread switches |
| **OpenTelemetry Context** | Carries the active span and baggage along the logical execution flow | Thread-scoped when `makeCurrent()` is called; must be captured and re-scoped at each async boundary |
| **Netty Channel Attribute** | Stores state for a connection | Suitable for `connectionId` and connection-level session info; not automatically accurate per request, especially with HTTP/2 multiplexing |

**Key rule:** authentication context, logging context, and tracing context are related, yet do not replace one another. `traceId` is an investigation tool; `principal`/`tenant` is verified security data; `requestId` is a business correlation key.

## 3. Choosing the right scope: connection, request, thread

In Netty, a Channel can receive many sequential requests, and an EventLoop can serve very many Channels. With HTTP/2, multiple streams/requests can also run concurrently over the same TCP connection. Therefore, keeping a `currentUser` or `currentRequestId` variable on the EventLoop thread or shared Channel is insufficient to represent the active request.

For example, with a TCP server authenticated once per connection:

- An `AttributeKey` on the Channel can hold the **authenticated session** if the protocol genuinely binds sessions to connections; handle logout, session rotation, and connection close.
- When receiving each message/request, read the verified session, authorize, and **create a dedicated `RequestContext` for the request**.
- When the request runs asynchronously, the worker receives its own `RequestContext`, even while the Channel keeps receiving other requests.
- With HTTP/2, multiplexed WebSocket requests, or multiplexed protocols, hold context per request/stream; never overwrite a single `requestId` field on the parent Channel.

**Do not store global state** such as `static currentUser`, long-lived `ThreadLocal`s, or a shared MDC map across requests. `ThreadLocal` reflects only the currently running thread; when a callback jumps threads, it has no idea which request created it.

## 4. Visualizing a request flow across an executor

~~~mermaid
sequenceDiagram
    participant Client
    participant Netty as EventLoop / Pipeline
    participant Auth as Authentication
    participant Pool as Business Executor
    participant DB as Database / Downstream
    Client->>Netty: request + traceparent (if any)
    Netty->>Auth: Authenticate and authorize
    Auth-->>Netty: verified principal + tenant
    Netty->>Netty: Create RequestContext + server span
    Netty->>Netty: MDC scope -> log request_received -> clear
    Netty->>Pool: submit(requestContext, businessWork)
    Netty-->>Netty: Continue handling I/O
    Pool->>Pool: Restore context/MDC, start child span
    Pool->>DB: Call downstream, inject trace context
    DB-->>Pool: Result or error
    Pool->>Pool: End span, restore prior MDC
    Pool->>Netty: eventLoop.execute(completion)
    Netty->>Netty: Re-scope, check deadline/request
    Netty-->>Client: Response + requestId
    Netty->>Netty: End server span, clean up request state
~~~

Every callback must receive **captured context values**, then open a short scope on the thread where the callback actually runs. Never open an OpenTelemetry `Scope` or MDC state on the EventLoop and close it on a worker: a scope is bound to the thread where it was opened.

## 5. Designing an immutable RequestContext

A controllable approach is modeling minimal context as an immutable object passed explicitly alongside the request. Java 11 example:

~~~java
public final class RequestContext {
    private final String requestId;
    private final String actorId;
    private final String tenantId;
    private final String traceId;

    public RequestContext(
            String requestId,
            String actorId,
            String tenantId,
            String traceId) {
        this.requestId = java.util.Objects.requireNonNull(requestId);
        this.actorId = java.util.Objects.requireNonNull(actorId);
        this.tenantId = java.util.Objects.requireNonNull(tenantId);
        this.traceId = java.util.Objects.requireNonNull(traceId);
    }

    public String requestId() { return requestId; }
    public String actorId()   { return actorId; }
    public String tenantId()  { return tenantId; }
    public String traceId()   { return traceId; }
}
~~~

**The context creation point sits after authentication/authorization**, or after the system assigns an explicit anonymous identity per policy. If the client sends a `requestId`, validate length limits, allowed characters, and trust policy; in many systems, the server generates a new internal `requestId` via UUID/ULID and records the client value separately if genuinely needed.

The `traceId` field should come from the tracing API after parsing trace context, not by copying the raw `traceparent` header verbatim as an arbitrary string. Nor does a valid `traceId` prove the sender is authorized to view data in that trace.

Do not pack full access tokens, cookies, passwords, sensitive payloads, or mutable `Principal` objects into `RequestContext` just for logging convenience. Store only minimal identifiers or normalized values; if business work needs permissions, pass a dedicated permission structure and re-verify it remains valid for the business operation.

## 6. MDC in SLF4J: setting, propagating, and cleaning properly

Logging libraries such as Logback can insert MDC fields into log patterns/JSON. For example, an ideal record looks like:

~~~json
{
  "time": "2026-11-30T04:22:00Z",
  "level": "INFO",
  "message": "business_completed",
  "requestId": "req-73f2",
  "traceId": "9f2c1b5d4c6b7a8899aabbccddeeff00",
  "actorId": "u-284",
  "tenantId": "t-11"
}
~~~

This is sample data, not a Netty-generated format. Your log encoder configuration must pull matching keys from MDC and enforce access/retention controls based on data sensitivity.

MDC typically uses `ThreadLocal`, so it **does not automatically follow `CompletableFuture`, `Executor`, `EventLoop`, or callbacks**. The snippet below populates needed MDC fields on the current thread and restores prior MDC when exiting:

~~~java
import java.util.Map;
import org.slf4j.MDC;

public final class RequestMdcScope implements AutoCloseable {
    private final Map<String, String> previous;

    private RequestMdcScope(RequestContext context) {
        previous = MDC.getCopyOfContextMap();
        MDC.clear();
        MDC.put("requestId", context.requestId());
        MDC.put("traceId", context.traceId());
        // Add only log-safe IDs, never tokens or PII.
        MDC.put("actorId", context.actorId());
        MDC.put("tenantId", context.tenantId());
    }

    public static RequestMdcScope open(RequestContext context) {
        return new RequestMdcScope(context);
    }

    @Override
    public void close() {
        if (previous == null) {
            MDC.clear();
        } else {
            MDC.setContextMap(previous);
        }
    }
}
~~~

~~~java
try (RequestMdcScope ignored = RequestMdcScope.open(requestContext)) {
    log.info("request_received");
    // Short synchronous processing on EventLoop.
} // Restores MDC that existed before entering scope.
~~~

Why **restore** instead of merely calling `MDC.clear()` at the end: a nested operation may have a valid context from an outer layer. The scope must preserve prior state on exit. Using SLF4J MDC requires a logging binding that supports MDC; configurations using a no-op MDC will omit log fields even though the code runs.

Never set MDC in `handlerAdded()` expecting every subsequent `channelRead()` to stay accurate. Those events execute at different times and scopes; with HTTP/2, requests are also distinct from the connection.

## 7. Netty example: passing context across pools and callbacks

Suppose the pipeline has decoded and authenticated the request, producing a `BusinessRequest` holding the payload and its own `RequestContext`. An appropriate outbound encoder turns `BusinessReply` into protocol frames. These two classes are illustrative DTOs:

~~~java
public final class BusinessRequest {
    private final RequestContext context;
    private final String payload;

    public BusinessRequest(RequestContext context, String payload) {
        this.context = java.util.Objects.requireNonNull(context);
        this.payload = java.util.Objects.requireNonNull(payload);
    }

    public RequestContext context() { return context; }
    public String payload() { return payload; }
}

public final class BusinessReply {
    private final String requestId;
    private final String status;
    private final String body;

    public BusinessReply(String requestId, String status, String body) {
        this.requestId = requestId;
        this.status = status;
        this.body = body;
    }

    public String requestId() { return requestId; }
    public String status() { return status; }
    public String body() { return body; }
}
~~~

The following handler runs blocking work on an executor, sets MDC separately on the worker and inside the EventLoop return callback. `businessService.apply(payload)` represents a synchronous call already configured with downstream timeouts.

~~~java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import java.util.concurrent.RejectedExecutionException;
import java.util.function.Function;

public final class ContextAwareBusinessHandler
        extends SimpleChannelInboundHandler<BusinessRequest> {

    private static final Logger log =
            LoggerFactory.getLogger(ContextAwareBusinessHandler.class);

    private final Executor businessPool;
    private final Function<String, String> businessService;

    public ContextAwareBusinessHandler(
            Executor businessPool, Function<String, String> businessService) {
        this.businessPool = businessPool;
        this.businessService = businessService;
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, BusinessRequest req) {
        final RequestContext rc = req.context();
        final String payload = req.payload(); // Immutable, already validated data.

        try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
            log.info("business_submitted");
        }

        final CompletableFuture<String> task;
        try {
            task = CompletableFuture.supplyAsync(() -> {
                try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
                    log.info("business_started");
                    return businessService.apply(payload);
                }
            }, businessPool);
        } catch (RejectedExecutionException overloaded) {
            try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
                log.warn("business_rejected");
                ctx.writeAndFlush(
                    new BusinessReply(rc.requestId(), "BUSY", ""));
            }
            return;
        }

        task.whenComplete((value, failure) -> {
            // On completion, callback may run on a worker.
            // Marshal Channel operations and request state back to EventLoop.
            ctx.channel().eventLoop().execute(() -> {
                try (RequestMdcScope ignored = RequestMdcScope.open(rc)) {
                    if (!ctx.channel().isActive()) {
                        log.info("request_abandoned_channel_closed");
                        return;
                    }
                    if (failure != null) {
                        log.warn("business_failed", failure);
                        ctx.writeAndFlush(
                            new BusinessReply(rc.requestId(), "ERROR", ""));
                    } else {
                        log.info("business_completed");
                        ctx.writeAndFlush(
                            new BusinessReply(rc.requestId(), "OK", value));
                    }
                }
            });
        });
    }
}
~~~

This example mainly illustrates **thread boundaries and MDC**. For real production use, combine a bounded-queue executor, per-request deadlines, pending/completed states, Channel write error handling, and single-response rules. During server shutdown, `eventLoop.execute(...)` may be rejected; shutdown logic must manage outstanding callbacks and finish requests/traces cleanly. Never block the EventLoop waiting on tasks with `Future.get()` or `join()`.

**Why not set MDC once and wait?** On the EventLoop, `business_submitted` logs under context A. After leaving that scope, the EventLoop can immediately process context B for another Channel. When the worker runs later, it must open scope A itself; when the callback returns to the EventLoop, scope A must be opened a third time. Missing any step causes logs to lack `requestId` or inherit stale data from previous work.

The handler receiving `BusinessRequest` in the example does not pass a reference-counted `ByteBuf` to workers. If your codec emits `ByteBuf` or `ByteBufHolder`, decode/copy data into an independently owned DTO before submitting, or `retain`/`release` properly across errors, rejections, and shutdown. A correct context paired with a freed payload is still a broken implementation.

## 8. Distributed tracing with OpenTelemetry

MDC lets you search logs by correlation keys, while **distributed tracing** models parent–child relationships and durations across steps. OpenTelemetry typically uses propagators to read/write W3C Trace Context format:

- **traceparent:** carries upstream version, trace-id, parent-id, and trace-flags.
- **tracestate:** tracing system vendor metadata (if present).
- **baggage:** key-value attributes propagated across calls; never stuff tokens, PII, or tenant secrets into baggage.

Typically, on the server:

1. Read request headers; use **`TextMapPropagator`** to extract parent context rather than manual byte-offset parsing.
2. Start a **server span** from the extracted parent context; the new span gets a new `spanId` and shares `traceId` if the parent was valid.
3. Keep a reference to the request's OpenTelemetry `Context` (or a holder containing it) for reuse at task submission and completion callbacks.
4. Create an **internal span** around business processing; when calling downstream HTTP/gRPC, use the propagator to inject context into outbound carriers.
5. Record error status and exceptions on spans per policy; end each span **exactly once** when its operation finishes.

Sample OpenTelemetry API snippet showing how to capture and reopen a `Context` across threads:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;

// On request-receiving thread: parent was extracted by propagator.
// tracer is configured once at application level.
Span serverSpan = tracer.spanBuilder("netty.handle-request")
    .setParent(extractedParent)
    .setSpanKind(SpanKind.SERVER)
    .startSpan();
Context captured = extractedParent.with(serverSpan);

// When submitting to worker, pass captured explicitly as a value.
businessPool.execute(() -> {
    try (Scope ignored = captured.makeCurrent()) {
        Span child = tracer.spanBuilder("business.execute").startSpan();
        try (Scope childScope = child.makeCurrent()) {
            runBlockingBusinessOperation();
        } catch (RuntimeException ex) {
            child.recordException(ex);
            throw ex;
        } finally {
            child.end();
        }
    }
});

// serverSpan.end() must be called by request completion logic:
// after response/timeout/cancel, exactly once, NOT placed right
// after the submit call above.
~~~

This is an API illustration skeleton, omitting carrier extraction/injection, timeouts, and response callbacks. The application needs compatible OpenTelemetry dependencies, a configured tracer/provider, and an exporter or collector. In practice you can use existing Netty/HTTP client instrumentation and add business spans as needed; avoid creating duplicate server spans for the same request when auto-instrumentation is active.

**Never keep a `Scope` open across an asynchronous await.** A `Scope` is valid only on the current thread. If a callback is registered inside a scope yet runs after the scope closes, it does not automatically inherit logical context. Capture `Context` and call `makeCurrent()` inside the callback itself. Even if the callback happens to execute synchronously on the same thread before the scope closes, this discipline prevents completion-timing bugs.

### 8.1. How do logs and traces connect?

When emitting logs, loggers/encoders can read `traceId` and `spanId` from the active span via instrumentation/logging integration or MDC. If populating MDC manually from `RequestContext`, ensure the logged `traceId` matches the active trace context. When a child span changes `spanId`, do not keep a stale `spanId` in MDC throughout execution; let instrumentation update `spanId` from the active span, or update it upon entering the child scope.

**Sampling** can cause a request to carry a `traceId` whose spans are not stored by the exporter. Thus, failing to find a trace does not prove a request never ran; cross-check `requestId`, metrics, and policy-retained logs.

### 8.2. Downstream propagation

When calling other services via HTTP/gRPC, use OpenTelemetry's propagator to **inject** active context into outbound headers. Ensure instrumentation matches your HTTP client; forwarding raw inbound `traceparent` headers verbatim skips the current span and breaks parent–child hierarchy.

A downstream service extracts context, starts its own server span, and continues the trace. If your trust boundary disallows external clients from supplying baggage/trace headers, filter, cap sizes, and normalize at ingress.

## 9. Security and privacy in logging

Log context serves investigation and operations. It must never become an authorization source or a store for secrets. Practical rules:

| Practice | Why |
| --- | --- |
| Obtain `actorId`/`tenantId` after authentication and authorization | Prevents logging self-asserted client identities and misattributing actions |
| Put only allowlisted IDs and attributes into MDC | Reduces risk of leaking tokens, cookies, emails, phone numbers, sensitive payloads |
| Cap length/characters of correlation IDs, user agents, and client-controlled fields | Prevents log forging, newline injection, oversized records, and cardinality explosions |
| Use structured logging; avoid concatenating raw inputs into log messages | Keeps queries reliable and stops user input from altering log structure |
| Restrict log access and manage retention | Traces/logs can expose behavior, business flows, and internal topology |
| Ensure context cleanup on every path | Prevents subsequent requests from inheriting prior request context |

Never log full request/response bodies just for debugging convenience in production. When incident payloads must be captured, gate behind explicit controls, mask sensitive data, and bound retention.

## 10. Common errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| EventLoop logs have `requestId`, worker logs lack it | MDC is `ThreadLocal` and was not passed across executor | Capture `RequestContext`, open MDC scope inside task |
| Logs for request B show request A's user | Forgot to close/restore MDC in thread pool | Use try-with-resources and verify exception/rejection paths |
| Concurrent HTTP/2 requests overwrite each other's `requestId` | Attached request context to parent Channel instead of stream/request | Carry context per message/stream and completion callback |
| Trace breaks after `CompletableFuture` or `ChannelFuture` | Callback runs after `Scope` closed; context not captured | Pass `Context` into callback and call `makeCurrent()` inside it |
| One request produces two server spans | Manual span duplicates auto-instrumentation | Clarify instrumentation sources and span boundaries |
| Logs have `traceId` but backend shows no trace | Sampling, exporter failure, `traceId` mismatch, or retention | Check exporter/sampling, structured logs, and metrics |
| All requests appear as the same user | Trusting `user-id` header or storing a global variable | Use verified principal and create per-request context |
| Completion logs appear after client timeout | Worker kept running and callback skipped request-state check | Track deadlines/request state; emit once and handle late completions |

## 11. Testing context propagation in Netty

**Testing every execution boundary** matters more than asserting response payloads alone. Pair `EmbeddedChannel` for the pipeline with a fake or latch/Future-controlled executor to dictate deterministically when tasks finish.

Minimum scenarios:

1. **Two distinct requests on one Channel:** requests A and B have different `requestId`/`actorId`/`traceId`; complete B before A. Verify each callback's logs retain its matching context and responses correlate via `requestId`.
2. **Two Channels sharing an EventLoop:** run request A inside an MDC scope, then process B on the same thread; verify B's MDC contains none of A's fields.
3. **MDC cleanup after exception:** make `businessService` throw an error; verify error logs carry the right context while worker MDC reverts to its prior state.
4. **Full queue:** executor throws `RejectedExecutionException`; rejection logs and `BUSY` responses carry the exact `requestId`. Ensure EventLoop never executes blocking business work via `CallerRunsPolicy`.
5. **Channel close or timeout:** worker replies late; no second response is sent and no context/tracing span is retained indefinitely.
6. **Cross-service tracing:** use an in-memory exporter to verify `parentId` of business span, server span, `traceId`, and HTTP client injection; verify each span ends exactly once.
7. **Untrusted input:** malformed `traceparent` headers, huge correlation IDs, newline characters, spoofed tenant values; verify permissions stay unaffected and logs are not forged.
8. **HTTP/2 multiplexing:** two streams on the same connection running concurrently; zero context leakage between streams.

For log assertions, attach a test appender or structured log capture to inspect exact MDC values on each log event. Reading MDC on the test thread at the end is insufficient to prove worker MDC was correct: inspect **at the moment each log is emitted**. For traces, assert exported spans by ID/relationships without relying on wall-clock order or `Thread.sleep()`.

## 12. Production readiness checklist

- Identity and tenant contexts originate from verified authentication and bind to valid authorization?
- `RequestContext` is immutable, carried per request/stream, separated from connection state?
- Unique `requestId` and valid `traceId`/`spanId` generated or extracted per standard?
- MDC opened and restored at **every** log site across EventLoop, executors, and callbacks?
- Overload, timeouts, Channel close, write failure, duplicate completion, and shutdown handled?
- Accurate downstream propagation, baggage policy, and no duplicate auto-instrumentation?
- Log safety enforced: field allowlists, ID normalization, sensitive data masking, retention limits?
- Verified interleaved requests on the same thread never cross-contaminate context, especially with HTTP/2?

Proper context organization links execution history from inbound request through Netty pipeline, business workers, and downstream services back to the response. The consistent principle is **business context travels with the request; MDC and tracing scopes are opened only for the active execution slice and always cleaned up properly**.

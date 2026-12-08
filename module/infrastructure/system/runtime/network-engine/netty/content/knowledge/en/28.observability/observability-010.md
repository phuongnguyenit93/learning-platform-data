# Tracing Across Callbacks and Executor Boundaries

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, we build asynchronous network clients and servers with Netty using `EventLoop`, `Channel`, pipeline handlers, codecs, and TCP/UDP transports; at the same time we must manage `ByteBuf`, reference counting, backpressure, TLS, and avoid blocking the event loop. *Observability* is essential for pinpointing where a request is slowing down, failing, or getting lost inside an asynchronous processing flow.

Suppose a request arrives at the server over TCP, gets decoded in the pipeline, moves to a business-processing executor, calls another service through a Netty client, and then returns to a `ChannelFutureListener` when the response is written. These steps can run on **different threads** at different points in time. If you simply store a `traceId` in a `ThreadLocal` or MDC and assume it "follows the request automatically," logs and spans can lose correlation or even bleed into an unrelated request reusing the same worker thread.

Core lesson takeaway: **traces follow logical operations, whereas threads merely execute short segments**. To preserve causality across callbacks, futures, and executors, you must actively **capture → propagate → activate → restore** the tracing context.

## 1. Learning Objectives

After studying this lesson, you will be able to:

1. Distinguish `trace`, `span`, `span context`, `requestId`, `traceparent`, MDC, and `ThreadLocal`-based context.
2. Identify asynchronous boundaries in Netty: inbound handlers, outbound listeners, `EventLoop.execute/schedule`, `DefaultEventExecutorGroup`, and `CompletableFuture`.
3. Propagate context across callbacks by capturing at registration time, activating when the callback runs, and restoring the prior context on exit.
4. Build properly parented spans covering the full request lifecycle without leaving scopes open across async waits.
5. Separate transport errors, business errors, and write errors; cross-reference logs, metrics, and traces for diagnosis.
6. Test context propagation, prevent MDC leaks across requests, and avoid recording sensitive data.

## 2. The Problem: One Request, Many Threads and Many Callbacks

A Netty connection is bound to an `EventLoop` that handles the Channel's I/O events. Pipeline handlers run on the Channel's event loop by default, though handlers can be assigned a separate `EventExecutorGroup` or offload work to another executor. A `ChannelFutureListener` fires when a future completes; never assume the listener always executes inside the scope or on the thread that called `addListener`.

Example of steps a single request can traverse:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant E as Netty EventLoop
    participant W as Business worker
    participant B as Backend
    C->>E: TCP frame / Request R17
    Note over E: Decode, extract traceparent
    E->>E: Start SERVER span
    E->>W: workerPool.execute(task)
    Note over E,W: Executor boundary / ThreadLocal does not auto-propagate
    W->>B: Call backend with trace context
    B-->>W: Result
    W->>E: eventLoop.execute(complete)
    Note over W,E: Another callback boundary
    E-->>C: writeAndFlush(response)
    Note over E: ChannelFutureListener logs send outcome
    E->>E: End SERVER span
~~~

Typical observability bugs:

- Inbound logs show `traceId=T1`, yet worker logs lack any trace ID.
- A worker pool processes request T2 immediately after T1 and T2's logs still carry `traceId=T1` because MDC was not cleared.
- Outbound clients start fresh traces, preventing downstream services from linking into the upstream request trace.
- A server span ends as soon as the handler returns, while database queries and response writes are still running.
- Every operation on the same Channel gets lumped into a single span, even when TCP/HTTP/2 or custom protocols allow multiple concurrent in-flight requests.

We need a context model tied to **requests and execution branches**, rather than thread or connection lifetimes.

## 3. Shared Vocabulary of Distributed Tracing

| Concept | Meaning | Typical Scope |
| --- | --- | --- |
| **Trace** | Entire chain of work for an operation spanning multiple components | From ingress request through related tasks and services |
| **Span** | A unit of work with a name, start/end timestamps, attributes, and events | Request handling, DB query, outbound RPC |
| **Span context** | `traceId`, `spanId`, and flags/tracestate for linking, serializable across networks | Between processes or in-process |
| **Parent–child** | A child span representing a step within a parent span | Server → business → outbound RPC |
| **Span link** | Connects a span to another span context when parent–child does not fit | Multi-source batches, decoupled async work |
| **Request/correlation ID** | Business or protocol ID used to match requests and responses | Correlation, idempotency, business lookup |
| **MDC** | Per-thread key–value map for logging | Logs emitted by code currently running on that thread |
| **Context** | Object holding active state, e.g., OpenTelemetry `Context` | Carried across in-process scopes and network propagators |

**`requestId` does not replace `traceId`.** One request can generate multiple spans in the same trace, retry multiple times, or trigger multiple RPCs; conversely, a single trace can contain multiple sub-requests. `traceparent` carries W3C-standard tracing metadata—it neither confirms business success nor acts as a security token.

An illustrative trace tree:

~~~text
Trace aaaa... (traceId)
└─ SERVER /orders.create            [spanId 01]
   ├─ INTERNAL validate-order       [spanId 02]
   ├─ CLIENT inventory.reserve      [spanId 03]
   │  └─ SERVER inventory.reserve   [spanId 04, another service]
   └─ INTERNAL persist-order        [spanId 05]
~~~

If the backend is invoked after a delay or an executor hop, it still joins the original trace when context is propagated properly. If a callback accidentally picks up whatever context happened to sit on the worker thread when it ran, the parent becomes an unrelated request's span.

## 4. Which Boundaries Require Context Propagation?

Not every API introduces a new thread boundary, and staying on the same thread does not guarantee the right context is active. Identify **when work is registered versus when it actually executes**.

| Handoff Point | What Happens | What You Must Do |
| --- | --- | --- |
| `channelRead(...)` after decoder | Handler receives a message from inbound pipeline | Extract context from request metadata and start a SERVER span |
| `ctx.fireChannelRead(msg)` | Message advances in pipeline, possibly to a dedicated executor | Ensure downstream handlers receive context attached to message/operation; do not rely on `ThreadLocal` |
| `channel.writeAndFlush(msg)` + `addListener` | Async write; listener runs on future completion | Capture context and re-activate inside the listener |
| `eventLoop.execute(task)` / `schedule(task,...)` | Task runs later, possibly on a thread different from caller | Capture before enqueueing; activate when task executes |
| `pipeline.addLast(group, handler)` | Netty dispatches handler on `EventExecutorGroup` | Pass context explicitly per request across handler/executor handoffs |
| `CompletableFuture.thenApplyAsync(...)` / `whenComplete(...)` | Continuations may run on completion thread or default executor | Wrap each continuation or use a context-propagating executor |
| Callbacks from HTTP/DB/RPC clients | Results arrive through another callback API | Re-activate original operation's context; finish span once |
| Messages to other services | Via HTTP headers, gRPC metadata, binary protocol fields | Inject trace context into outbound request; extract on receiver |

**Never skip propagation just because Netty binds a Channel to one EventLoop.** One EventLoop serves multiple Channels, and one Channel can have multiple concurrent requests in multiplexed protocols. `ThreadLocal` reflects only whatever code happens to be executing on that thread right then.

## 5. Four Core Operations: Capture → Propagate → Activate → Restore

In OpenTelemetry Java, `Context.current()` returns the context currently active in scope. A `Context` reference can be captured for later callbacks; `makeCurrent()` returns a `Scope`, which must be closed on the same thread once the synchronous block finishes.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.netty.channel.ChannelFuture;

// Called while request context is already active.
void writeObserved(ChannelFuture writeFuture) {
    Context captured = Context.current(); // Capture IMMEDIATELY when registering callback

    writeFuture.addListener(future -> {
        try (Scope scope = captured.makeCurrent()) {
            // Span.current(), log correlation, and child spans
            // see the captured operation's context.
            if (!future.isSuccess()) {
                reportWriteFailure(future.cause()); // application helper
            }
        } // Scope closes: restores prior thread context
    });
}
~~~

A `Scope` must live only for **the duration of a synchronous code block**. Never open a scope in an inbound handler, leave it open while waiting for a future, and close it from a callback thread. Doing so breaks `ThreadLocal` semantics and leaks context to subsequent requests.

Proper lifecycle:

~~~text
Inbound callback:
    activate(requestContext)
    registerCallback(capture requestContext)
    deactivate(requestContext)       # restore thread state immediately

... waiting period; many other requests may run ...

Completion callback:
    activate(capturedRequestContext)
    observe result / schedule next step
    deactivate(capturedRequestContext)
~~~

To start a child span inside a callback, use `SpanBuilder` while the right context is active or call `setParent(...)` explicitly. Start spans when logical work actually begins; end them when logical work finishes, not when callback registration returns.

## 6. Propagating Context Across `EventLoop`, Worker Pools, and Return Callbacks

In Netty, I/O handlers must stay fast and nonblocking. If business work involves blocking I/O, offload to a dedicated bounded-queue executor; when done, dispatch result writes back to the appropriate executor. Context propagation must cover **both the outbound trip and the return trip**.

The snippet below illustrates a utility wrapping `Runnable` submissions across executors to activate context on the executing thread. It focuses solely on **context propagation**, omitting timeouts, cancellations, backpressure, and executor-shutdown handling.

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.Executor;

final class TraceAwareTasks {
    private TraceAwareTasks() {}

    static Runnable wrap(Context captured, Runnable task) {
        return () -> {
            try (Scope scope = captured.makeCurrent()) {
                task.run();
            }
        };
    }

    static void submit(Executor executor, Runnable task) {
        Context captured = Context.current();
        executor.execute(wrap(captured, task));
    }
}
~~~

Two-boundary usage example:

~~~java
// Inside inbound handler, requestContext is active.
Context requestContext = Context.current();

blockingPool.execute(TraceAwareTasks.wrap(requestContext, () -> {
    // Runs on dedicated worker; blocking APIs allowed per policy.
    OrderResult result = orderService.process(command);

    // Schedule back onto handler's executor to touch the pipeline.
    ctx.executor().execute(
        TraceAwareTasks.wrap(requestContext, () -> {
            ctx.writeAndFlush(encode(result));
        })
    );
}));
~~~

Operational notes:

- `ctx.executor()` is the executor bound to that handler context; if the handler uses an `EventExecutorGroup`, it may differ from `ctx.channel().eventLoop()`. Code managing handler state must stay consistent with the executor owning that state.
- `ctx.channel().eventLoop()` is the Channel's I/O EventLoop. Never run `Thread.sleep()`, `Future.sync()/await()`, blocking JDBC, or blocking API calls on an EventLoop.
- `execute(...)` can throw `RejectedExecutionException` when queues are full or shutting down. Error paths must fail/cancel the request, record the error, and end the span once. Production callers must wrap the snippet above in full error handling.
- If `command` holds a `ByteBuf` or objects backed by decoder buffers, pass it to workers only with strict ownership guarantees: decode into an independent object, copy, or pair `retain/release` carefully. Trace context never extends a reference-counted buffer's lifetime.
- When async tasks may finish out of order, match results via `requestId` or correlation ID rather than callback arrival order.

### 6.1. When a Handler Uses `DefaultEventExecutorGroup`

Netty allows:

~~~java
import io.netty.util.concurrent.DefaultEventExecutorGroup;

DefaultEventExecutorGroup businessGroup = new DefaultEventExecutorGroup(8);
pipeline.addLast(businessGroup, "businessHandler", businessHandler);
~~~

Callbacks on `businessHandler` then execute on an `EventExecutor` from that group instead of directly on the Channel's default EventLoop. Still, this does not make MDC or OpenTelemetry context follow messages automatically. Extract/activate context **per request** inside that handler, or wrap messages with their context.

Furthermore, do not treat `DefaultEventExecutorGroup` as an unbounded pool for long blocking operations. Channels sharing an executor can stall each other; if offloading to another dedicated pool, bound queues and concurrency. On service shutdown, shut down the group and fail cancelled requests cleanly per lifecycle design.

## 7. Preserving Traces Across `CompletableFuture` and Listeners

`CompletableFuture` has subtle execution semantics:

- `thenApply(...)` or `whenComplete(...)` *may* run on the thread completing the future or inline on the registering thread if already complete.
- `thenApplyAsync(...)` and `whenCompleteAsync(...)` run on an executor (defaulting to the common pool if omitted), with no guarantee of inheriting active context.
- Async results can arrive after the request timed out or the Channel closed.

Wrapper example:

~~~java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CompletableFuture;

Context requestContext = Context.current();
CompletableFuture<OrderResult> result = callBackendAsync(command);

result.whenComplete((value, failure) -> {
    try (Scope scope = requestContext.makeCurrent()) {
        if (failure != null) {
            recordFailure(failure);
        } else {
            recordResult(value);
        }

        // Across another enqueue boundary:
        ctx.executor().execute(
            TraceAwareTasks.wrap(requestContext, () -> {
                finishRequestIfPending(value, failure);
            })
        );
    }
});
~~~

This is **pseudocode inside a handler**: `callBackendAsync`, `recordFailure`, and `finishRequestIfPending` are application methods. Production systems must handle `RejectedExecutionException`, cancellation/timeouts, and ensure single completion even if the callback runs after Channel close.

A subtle bug is wrapping only the first executor hop while forgetting subsequent continuations. Map the entire callback chain and mark every point where **a task is registered to execute later**; propagation is complete only when every boundary is covered. Automatic instrumentation wrappers exist in some tracing libraries, yet you should verify their exact coverage and behavior rather than mixing conflicting mechanisms blindly.

## 8. Creating SERVER Spans from Protocol Data and Propagating to Downstream RPCs

### 8.1. Context Must Cross Network Boundaries

When a Netty client calls another server, Java's `Context.current()` cannot cross TCP by itself. The protocol needs metadata fields carrying trace context. HTTP uses W3C `traceparent` and `tracestate`; custom binary protocols must allocate equivalent header/metadata fields with size and format validation.

Illustrative metadata layout:

~~~text
requestId: order-8172
operation: CreateOrder
traceparent: 00-4bf92f3577b34da6a3ce929d0e0e4736-00f067aa0ba902b7-01
tracestate: vendorA=value
payloadLength: 172
payload: ...
~~~

`traceparent` here follows the W3C format; exact fields depend on your protocol. `requestId` handles business correlation, whereas `traceparent` encodes trace linkage. Never rely on trace IDs for user authentication or replay protection; external input is untrusted and requires size bounds, format checks, and trust/sampling policies.

### 8.2. Extract on Server, Inject on Client

OpenTelemetry provides `TextMapPropagator`; you can implement `TextMapGetter` and `TextMapSetter` for custom metadata carriers. Simplified example:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import io.opentelemetry.context.propagation.TextMapGetter;
import io.opentelemetry.context.propagation.TextMapSetter;
import io.opentelemetry.context.propagation.TextMapPropagator;
import java.util.Map;

// RpcEnvelope carries metadata(Map<String,String>).
record RpcEnvelope(Map<String, String> metadata, byte[] payload) {}

TextMapGetter<RpcEnvelope> getter = new TextMapGetter<>() {
    @Override
    public Iterable<String> keys(RpcEnvelope carrier) {
        return carrier.metadata().keySet();
    }

    @Override
    public String get(RpcEnvelope carrier, String key) {
        return carrier == null ? null : carrier.metadata().get(key);
    }
};

TextMapSetter<Map<String, String>> setter =
    (headers, key, value) -> headers.put(key, value);

// Server receives request and extracts parent from metadata.
Context remoteParent = propagator.extract(
    Context.current(), incomingRpc, getter);
Span serverSpan = tracer.spanBuilder("rpc.CreateOrder")
    .setSpanKind(SpanKind.SERVER)
    .setParent(remoteParent)
    .startSpan();
Context serverContext = remoteParent.with(serverSpan);

try (Scope scope = serverContext.makeCurrent()) {
    // Decode / validate / register work with this context.
    scheduleBusinessWork(serverContext, incomingRpc);
} // Scope closes immediately; call serverSpan.end() when operation completes.

// When making an outbound RPC:
// activeContext is the context holding the corresponding CLIENT span.
Map<String, String> outboundHeaders = new java.util.HashMap<>();
propagator.inject(activeContext, outboundHeaders, setter);
~~~

This snippet shows **Java API fragments**; `propagator`, `tracer`, `incomingRpc`, `activeContext`, and `scheduleBusinessWork` are supplied by the application. `RpcEnvelope` models a metadata-bearing protocol; real code must validate header counts and sizes. For outbound RPCs, start a **CLIENT span**, build `activeContext = parent.with(clientSpan)`, and inject from that context; the receiving server extracts `remoteParent` to start a child SERVER span.

**Common pitfall:** calling `propagator.inject(Context.current(), ...)` inside a worker or callback without activating the request context first injects an empty header or another request's traceparent. Ensure the CLIENT span's context is active or passed explicitly before injecting.

### 8.3. Should You Store Context in `Channel.attr(...)`?

Only store state on the Channel when it genuinely belongs to **the whole session/Channel** (e.g., authenticated tenant or connection metadata). On servers allowing concurrent requests per Channel, storing `currentRequestContext` in a Channel attribute lets later requests overwrite earlier ones, corrupting trace linkage.

For request–response protocols, maintain a lifecycle-managed map keyed by `requestId`/stream ID, storing each request's context, deadline, and state. Remove entries on completion or timeout. For HTTP/2, WebSocket multiplexing, or custom pipelined/multiplexed protocols, strict per-request boundaries are essential.

## 9. Managing Span Lifecycles Across Timeouts, Retries, Cancellations, and Errors

A span measures **the duration of a defined operation**, not how long a `ThreadLocal` was active. Implementation rules:

- **Server span:** start when a valid ingress request is identified (per instrumentation policy) and end when the operation completes, fails, cancels, or times out. If ending when the response is queued to send, document that; if ending after the write future completes, the span includes outbound write time. Never mix two end definitions silently.
- **Client span:** start per outbound operation, end when the correlated response/completion arrives or on error/timeout. `writeAndFlush` success does not mean the server finished business processing.
- **Child spans:** measure meaningful steps (encoding, DB queries, RPCs, business logic); avoid creating a span per byte or trivial function call.
- **Retries:** one logical operation may involve multiple attempts. Model either a CLIENT span per attempt or events on a logical span, ensuring names, links, and attributes match reality.
- **Cancellation:** closing a Channel does not guarantee downstream jobs stopped; release resources and end the span per policy while noting the backend may still be running.
- **Completion races:** success callbacks, timeouts, and `channelInactive` can race closely. Enforce single-completion state so `span.end()` or response writes never happen twice.

Simple pattern to end a span exactly once:

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.StatusCode;
import java.util.concurrent.atomic.AtomicBoolean;

final class RequestTraceLifecycle {
    private final Span span;
    private final AtomicBoolean done = new AtomicBoolean(false);

    RequestTraceLifecycle(Span span) { this.span = span; }

    void finish(Throwable failure) {
        if (!done.compareAndSet(false, true)) return;

        if (failure != null) {
            span.recordException(failure);
            span.setStatus(StatusCode.ERROR);
        }
        span.end();
    }
}
~~~

This minimal pattern leaves specific error semantics (such as recording cancellation/timeout `event`/`attribute` details) to your policy. Attach completion attributes or events **before calling `span.end()`**. Never put sensitive data into exception messages or span attributes.

With a write callback:

~~~java
// requestContext holds the server span; lifecycle was created for the request.
Context requestContext = Context.current();
ChannelFuture write = ctx.writeAndFlush(response);
write.addListener(f -> {
    try (Scope scope = requestContext.makeCurrent()) {
        if (!f.isSuccess()) lifecycle.finish(f.cause());
        else lifecycle.finish(null);
    }
});
~~~

Here the **end milestone is write future completion**, so the span spans until Netty finishes the outbound write per pipeline semantics—not client receipt or processing. In production code, synchronous exceptions from `writeAndFlush(...)` and executor rejections must also invoke `finish(...)` so spans never dangle.

## 10. MDC and Log Correlation: Even with traceId, Logs Can Still Be Wrong

Many applications use SLF4J/Logback with MDC:

~~~java
import org.slf4j.MDC;
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import java.util.Map;

static void withTraceMdc(Runnable action) {
    Map<String, String> previous = MDC.getCopyOfContextMap();
    try {
        SpanContext span = Span.current().getSpanContext();
        if (span.isValid()) {
            MDC.put("traceId", span.getTraceId());
            MDC.put("spanId", span.getSpanId());
        } else {
            MDC.remove("traceId");
            MDC.remove("spanId");
        }
        action.run();
    } finally {
        if (previous == null) MDC.clear();
        else MDC.setContextMap(previous);
    }
}
~~~

This helper **does not activate OpenTelemetry Context by itself**. Invoke it *inside* `try (Scope scope = captured.makeCurrent())` so `Span.current()` resolves to the right span.

Combined example:

~~~java
Runnable observed = () -> {
    try (Scope scope = capturedContext.makeCurrent()) {
        withTraceMdc(() -> {
            logger.info("Processing order {}", safeOrderId);
            performStep();
        });
    }
};
workerPool.execute(observed);
~~~

Important rules:

- MDC is a thread-local map; failing to restore it in `finally` causes reused worker threads to log the prior request's `traceId`.
- `Scope.close()` and MDC restoration must run at the end of the block on **the same thread** that activated them. Never pass a `Scope` to another thread to close.
- Automatic logging–tracing integrations may inject trace/span IDs automatically. If enabled, avoid duplicate injection or conflicting ID sources; verify actual configuration.
- `traceId` and `spanId` are technical correlation fields. Never place tokens, credentials, full payloads, secrets, or unnecessary user data into MDC or traces.
- Never use `traceId` or `userId` as high-cardinality metric labels; leave detailed correlation to traces and logs.

## 11. Distinguishing Logs, Metrics, Spans, and Netty Events

| Operational Question | Right Telemetry | Example |
| --- | --- | --- |
| Which components did a specific request pass through? | Distributed trace | SERVER span → DB span → CLIENT RPC span |
| How many requests failed by type/route? | Low-cardinality metric | `request_errors_total{operation,error_kind}` |
| Why did request R17 fail? | Log with `traceId`, `requestId`, and error kind | "backend timeout after 2 attempts" |
| Is the bottleneck the EventLoop or worker pool? | EventLoop lag, queue depth, active workers, span durations | Queue wait 200 ms, handler execution 5 ms |
| Disconnect or business timeout? | Channel lifecycle events, transport metrics, client/server spans | `channelInactive` before business ACK |
| `ByteBuf` leak or growing queues? | Memory/allocator metrics and leak logs | Direct memory climbs while traffic drops |

Illustrative metric set:

- `rpc_requests_total{operation,outcome}`, `rpc_request_duration_seconds{operation}`, and `rpc_inflight_requests{operation}`.
- `channel_active`, `channel_inactive_total{reason}`, `connection_establish_duration_seconds`, and `tls_handshake_duration_seconds`.
- `eventloop_task_queue_depth`, `eventloop_scheduling_delay_seconds`, `business_executor_queue_depth`, and `business_executor_rejected_total`.
- `outbound_write_failures_total`, `request_timeout_total`, `bytebuf_allocator_used_direct_bytes`, and `channel_nonwritable_total`.

Exact metric names depend on your metrics framework and exporter; Netty does not emit all of these automatically. Avoid heavy instrumentation directly on the EventLoop; synchronous logging or network telemetry pushes inside handlers add latency and can amplify incidents.

**Never draw conclusions from a single trace alone:** sampling drops spans, and incomplete traces can result from propagation bugs or slow exporters. Cross-check with aggregate metrics and correlated logs.

## 12. Tracing Across Timeouts, Late Callbacks, and Backpressure

When callbacks arrive late, three issues often collide:

1. The request passed its deadline; its logical promise already completed with a timeout.
2. The worker still returns a result; a callback holds the old request's context.
3. The Channel closed or turned unwritable; writing a response fails and buffers must be released by the rightful owner.

How to handle this:

- Keep a `RequestState` keyed by `requestId` holding the captured `Context`, deadline, `PENDING/COMPLETED/CANCELLED` state, payload ownership, and timer.
- Every completion path uses compare-and-set so final completion happens once. Timeout paths cancel timers/clean up the map; late callbacks detect the finished state and only release retained resources.
- When moving work from inbound to workers, decode `ByteBuf` payloads into independent objects or manage `retain` strictly, releasing exactly once on completion/error/cancel. Keeping a trace context alive **does not** keep a `ByteBuf` valid.
- When `Channel.isWritable() == false`, apply backpressure and bounded queues instead of spawning infinite callbacks or response buffers. Record span events/attributes if prolonged wait times aid diagnosis.
- Never let telemetry exporters, loggers, or instrumentation callbacks call `Future.sync()`, `Thread.sleep()`, or blocking I/O on the EventLoop.

You can split a **business processing span** ending once the logical result is ready from a **response write span** measuring outbound writes; that keeps business processing separate from slow-client outbound delays. Whichever model you choose, document span semantics so dashboards stay consistent.

## 13. End-to-End Incident Analysis Example

Context: a server receives `CreateOrder` over Netty/TLS. Trace T9 records:

~~~text
Time       Thread / Executor       Event                       Trace/Span
00.000     eventloop-2             Decode R17, extract T9       T9 / SERVER s1
00.003     eventloop-2             Register business task      T9 / SERVER s1
00.011     worker-4                Validate order               T9 / INTERNAL s2
00.017     worker-4                Start inventory RPC          T9 / CLIENT s3
00.221     client-eventloop-1      RPC timeout callback         T9 / CLIENT s3
00.223     worker-4                Finish business (error)      T9 / SERVER s1
00.226     eventloop-2             writeAndFlush(error)         T9 / SERVER s1
00.229     eventloop-2             write listener completed     T9 / SERVER s1
~~~

If the `RPC timeout callback` log lacks a `traceId`, check where context was captured on callback registration and activated when it ran. If the next request's logs carry `traceId` T9, inspect MDC `finally` blocks and `Scope.close()`. If the SERVER span reports only 3 ms while p99 request latency is 229 ms, the span likely ended right after worker enqueueing instead of awaiting operation completion.

Never infer "the RPC failed on the remote side" solely from a write future result or client timeout. When an outbound RPC has side effects and an ambiguous outcome, follow idempotency contracts and state lookups; tracing provides diagnostic evidence, not exactly-once guarantees.

## 14. Testing Context Propagation Across Callbacks and Executors

`EmbeddedChannel` excels at testing codecs, pipeline handlers, and events/promises deterministically. Tests verifying actual thread switches should use controlled test executors or small thread pools; never run every callback on the same thread and assume propagation works.

| Scenario | What to Verify |
| --- | --- |
| Inbound request with valid `traceparent` | SERVER span inherits trace ID and remote parent; no unintended new root trace |
| Two concurrent requests on one Channel | Each keeps distinct context without overwriting via Channel attributes |
| `ChannelFutureListener` runs after inbound handler returns | Listener still sees captured context; scope closes after callback |
| Listener runs inline because future already completed | Context remains accurate regardless of callback timing |
| Task runs on reused worker thread | Subsequent request does not inherit prior request's MDC/trace |
| `CompletableFuture` completes on another thread | Continuation sees correct parent span for logs and child spans |
| Worker executor saturated and rejects task | Request completes with error; no dangling pending state or span |
| Channel closes before callback | No double-complete; timers, `ByteBuf`s, and pending maps cleaned up |
| Timeout and response race closely | Only one branch finishes request/span; late callback handled safely |
| Outbound RPC to downstream server | Downstream extracts exact `traceparent` from CLIENT span |
| Malformed inbound `traceparent` | Parser does not crash; applies fallback and header limits per policy |
| Sampling drops span | Business logic succeeds; metrics/logs do not depend on span export |

### 14.1. Example Test Intentionally Crossing Threads

~~~java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;

// Test excerpt; parentContext holds an active span.
ExecutorService executor = Executors.newSingleThreadExecutor();
CountDownLatch latch = new CountDownLatch(1);
AtomicReference<String> observedTraceId = new AtomicReference<>();
Context captured = parentContext;

try {
    executor.execute(TraceAwareTasks.wrap(captured, () -> {
        observedTraceId.set(Span.current().getSpanContext().getTraceId());
        latch.countDown();
    }));

    if (!latch.await(2, TimeUnit.SECONDS)) {
        throw new AssertionError("Callback did not finish");
    }
    String expected = Span.fromContext(captured)
                          .getSpanContext().getTraceId();
    if (!expected.equals(observedTraceId.get())) {
        throw new AssertionError("Trace context was lost");
    }
} finally {
    executor.shutdownNow();
}
~~~

This is an excerpt, not a complete JUnit class. The `await` call appears **strictly on the test thread**, never inside a Netty EventLoop. For MDC, submit a second untraced task on the same executor and assert that MDC contains no leftover IDs after the first callback exits.

When running with OpenTelemetry SDK or a javaagent in tests, avoid brittle exact span-count assertions if auto-instrumentation also emits spans; instead assert parent ID, trace ID, status, end timing, and cleanup. Also benchmark instrumentation throughput/overhead before enabling high sampling rates in production.

## 15. Adoption Checklist for a Netty Project

1. Define **the unit of tracing as the request/operation**, not threads or entire Channels; distinguish spans, correlation IDs, and business IDs.
2. Extract `traceparent` at ingress; create SERVER spans with proper parents and tie context to request lifecycle.
3. Capture `Context` at registration time for `ChannelFutureListener`, `EventLoop.schedule`, `CompletableFuture`, or executor submissions.
4. Activate context inside every callback/task using `try (Scope scope = ...makeCurrent())`; close scopes on the same thread when the block ends.
5. When using MDC, sync from the active span and restore MDC in `finally` to prevent cross-request leaks.
6. Inject CLIENT span context into metadata on outbound TCP/UDP/HTTP calls; never expect `ThreadLocal` to cross the network.
7. Document start/end milestones for every span; route timeouts, cancellations, write failures, and late callbacks through single-completion logic.
8. Keep async paths nonblocking with bounded queues; never let tracing hold `ByteBuf`s, request objects, or worker tasks past deadlines.
9. Observe traces alongside EventLoop/worker queue metrics, request latency, transport errors, and backpressure while limiting sensitive data and cardinality.
10. Test at least one real thread-switch boundary and one worker-thread reuse scenario to catch dropped or leaked contexts.

**Self-check:** a handler on `eventloop-1` starts a SERVER span and calls `CompletableFuture.supplyAsync(...)`. Inside `supplyAsync`, which span does `Span.current()` point to? **There is no guarantee** it will be the request's SERVER span, because `ThreadLocal`-backed scopes do not cross executor boundaries automatically. You must capture context before enqueueing, activate it inside the task, and close the scope on exit. The same rule applies to callbacks returning to the EventLoop and `ChannelFutureListener`s.

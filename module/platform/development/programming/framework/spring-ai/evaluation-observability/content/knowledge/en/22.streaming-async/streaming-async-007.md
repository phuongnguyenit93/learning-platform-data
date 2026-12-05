# Handling Broken Traces When SDKs Switch Threads in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling testing; simultaneously measure metrics, traces, tokens, cost, and latency to isolate regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Recognize broken traces when an SDK dispatches requests, reads streams, or invokes callbacks on its own executor or thread pool.
2. Distinguish **in-process context propagation**, **cross-network HTTP/RPC trace propagation**, and **MDC/log correlation**.
3. Capture OpenTelemetry Context or Micrometer context at the right boundary, restore context inside callbacks, and close scopes on the exact thread running the callback.
4. Pick the right strategy when an SDK accepts an executor, exposes only callbacks, manages threads internally, or is already auto-instrumented.
5. Manage span lifecycles for async calls/streams across complete, error, and cancel without orphan spans, leaked spans, or broken parent links.
6. Test parent–child traces across thread switches, distinguish propagation bugs from sampling/exporter issues, and link traces with RAG evaluation, token usage, and cost.

## 1. Signs That an SDK Thread Switch Broke Your Trace

A Spring AI application running on WebFlux may handle an incoming request on an event-loop thread, then call an asynchronous model SDK. The SDK hands work off to an HTTP dispatcher, worker pool, or private callback executor. Model results arrive and the UI receives chunks, yet tracing shows:

- The HTTP span has a trace ID, while the callback handling the answer has no current span.
- The model call span becomes a new root trace instead of a child of the request.
- Logs inside the callback lose MDC or the correlation ID.
- A span is created but never stopped when the stream is cancelled.
- Traces share a trace ID yet have wrong parent–child links or durations.

These symptoms must be analyzed separately. **Losing current context inside a callback**, **failing to inject trace context into the outbound provider request**, and **spans being dropped by sampling/exporter configuration** are three different root causes.

```mermaid
flowchart LR
    HTTP["HTTP request thread A"] --> P["Parent span / active context"]
    P --> SDK["SDK async call"]
    SDK --> NET["SDK HTTP dispatcher"]
    SDK --> CB["SDK callback thread B"]
    CB --> APP["Application callback"]
    P -. "Context must be captured" .-> CAP["Captured context"]
    CAP -. "restore in callback" .-> CB
    NET -. "traceparent over network" .-> PROVIDER["Model provider"]
    APP --> END["complete / error / cancel"]
```

Switching threads by itself does not break a distributed trace when instrumentation and propagation are properly configured. Problems arise when **context is not carried across the boundary**, or the SDK is uninstrumented at outbound dispatch or callback invocation.

## 2. Three Propagation Layers to Distinguish

| Layer | Question | Common Mechanism | Common Failure |
| --- | --- | --- | --- |
| **In-process** | Which span is current for a callback on thread B? | OpenTelemetry Context, Micrometer Context Propagation, executor/callback wrappers | Thread A's `ThreadLocal` is absent on thread B |
| **Over the network** | Does the receiving provider/service know the parent trace? | W3C Trace Context (`traceparent`, `tracestate`) or matching propagator | SDK HTTP client omits headers or propagation is disabled |
| **Log correlation** | Do callback logs contain the trace/request ID? | MDC bridge, logging instrumentation, `ThreadLocal` accessor | Trace is intact while MDC was not restored; or MDC has request ID while span parent is wrong |

Do not treat `request_id` appearing in logs as proof of valid tracing. A request ID can be passed explicitly as a parameter while the callback still has no current span. Conversely, a span can be valid while the logger is not configured to populate trace IDs into MDC.

### Trace ID, Span ID, and Parent Span ID

- **Trace ID** links multiple spans belonging to the same trace.
- **Span ID** identifies a specific operation.
- **Parent span ID** identifies which span directly spawned the child operation.
- **Baggage** carries metadata across service boundaries per propagator rules; never use it for sensitive data or large payloads.

If a callback runs on a new thread without context, code creating a new span can accidentally start **another root span**. If context was captured after the parent span ended, the trace may still link structurally, though you must examine detached-job semantics and parent lifetimes.

## 3. Why Do SDKs Switch Threads?

Async SDKs commonly separate multiple stages of work:

| Component | Role | Threads Potentially Used |
| --- | --- | --- |
| HTTP dispatcher | Sends requests and reads socket responses | Dedicated event loop / dispatcher |
| Streaming parser | Converts bytes into events/chunks | Reader / worker thread |
| Callback executor | Invokes `onNext`, `onError`, `onComplete`, or listeners | SDK-managed or application-supplied executor |
| Completion stage | Completes a `CompletableFuture` | Upstream completing thread or specified executor |
| Retry/backoff scheduler | Handles retries, delays, and timeouts | Dedicated scheduler/timer |
| Tool callback | Runs application integration code | Separate executor, possibly nested async stages |

Not every SDK sticks to a single thread. One request might receive headers on thread A, the first chunk on thread B, subsequent chunks on thread C, and the terminal callback on thread D. Never store an open `Scope` or global mutable `currentSpan` assuming every callback runs sequentially on one worker.

### Distinguishing Thread Switches from Process Boundaries

If the SDK calls a remote service, HTTP/RPC propagation must happen on the client transport. If the SDK merely dispatches callbacks to another thread inside the same JVM, you need in-process context propagation. Wrapping callbacks alone **does not inject `traceparent` into outbound HTTP requests**; outbound HTTP header injection **does not restore the current span inside application callbacks**.

## 4. Inspecting the SDK Before Adding Instrumentation Wrappers

Before writing wrappers, check which extension points the SDK exposes:

1. Can you pass an `Executor`/`ExecutorService` into the client builder?
2. Can you pass a separate callback executor to the streaming listener?
3. Are there `whenComplete`, `thenApply`, listener, or event consumer APIs under your control?
4. Does the SDK use an HTTP client already instrumented by OpenTelemetry Java Agent or Micrometer Tracing?
5. Does the SDK provide built-in context propagation integration for Reactor, OpenTelemetry, or your framework?
6. Does the SDK create its own model-call span, or does Spring AI already create the corresponding observation/span?

Picking the right boundary reduces the risk of duplicate spans. If the SDK is already auto-instrumented at HTTP transport and Spring AI already creates a model observation, do not add a third "model call" span with identical semantics just to patch missing MDC in logs.

### Selection Matrix

| SDK Behavior | Preferred Strategy |
| --- | --- |
| SDK accepts an app-supplied executor | Pass an executor wrapped with captured context or built-in context propagation |
| SDK accepts callbacks/listeners | Capture context upon registration; restore inside each callback |
| SDK returns `CompletableFuture` | Wrap callbacks/stages; pass a propagating executor to `*Async` methods |
| SDK creates its own executor with a config hook | Wrap the executor at the configuration hook; verify on real callbacks |
| SDK creates internal threads with no hook | Use callback wrappers, SDK integration, or auto-instrumentation; if none apply, document the gap |
| SDK uses an already-instrumented HTTP transport | Verify outbound spans and `traceparent`; avoid double header injection |

## 5. OpenTelemetry Context: Capture and Restore Inside Callbacks

OpenTelemetry Java uses `Context` to hold the current span and other context values. When calling an SDK on a thread that holds a parent span, capture context at that exact moment:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context captured = Context.current();

sdkClient.callAsync(request).whenComplete((response, error) -> {
    try (Scope ignored = captured.makeCurrent()) {
        if (error != null) {
            recordFailure(error);
        } else {
            processResponse(response);
        }
    }
});
```

`captured.makeCurrent()` restores context on the **thread executing the callback**. `Scope.close()` restores whatever context was previously on that thread. This works whether the SDK invokes the callback from a worker pool or inline on the completing thread.

### Never Hold a Scope Open Across an Async Wait

A common mistake is opening a scope before invoking the SDK and closing it inside the callback:

```java
// Do not do this: scope is opened on the calling thread
// but the callback may run on a different thread.
Scope scope = Context.current().makeCurrent();
sdkClient.callAsync(request).whenComplete((response, error) -> {
    processResponse(response);
    scope.close();
});
```

A `Scope` represents current thread state, not a handle transferable to another worker. Capture `Context` (a restorable immutable value), then open and close a fresh scope **inside the callback**.

### Chained Callbacks

`whenComplete` restores context only for that callback. A subsequent stage or downstream callback is not guaranteed to retain context if it runs on another executor. Wrap each callback that needs tracing:

```java
Context captured = Context.current();

CompletableFuture<Result> result =
        sdkClient.callAsync(request)
        .thenApply(response -> {
            try (Scope ignored = captured.makeCurrent()) {
                return mapResponse(response);
            }
        })
        .thenApplyAsync(mapped -> {
            try (Scope ignored = captured.makeCurrent()) {
                return evaluate(mapped);
            }
        }, evaluationExecutor);
```

This snippet illustrates restoring context inside each callback. If `mapResponse` returns a new `CompletionStage`, propagate context to that stage as well; never assume the first callback's scope stays active across nested async work.

## 6. Wrapping an SDK-Supplied Executor

If the SDK lets you pass an executor, you can capture context once at the boundary and wrap an executor for that request/operation:

```java
import io.opentelemetry.context.Context;
import java.util.concurrent.Executor;

Context captured = Context.current();
Executor contextAwareExecutor = captured.wrap(delegateExecutor);

// Pass contextAwareExecutor to the SDK builder or request options
// if the SDK actually uses the configured executor for callbacks.
SdkClient client = SdkClient.builder()
        .callbackExecutor(contextAwareExecutor)
        .build();
```

`Context.wrap(Executor)` returns an executor wrapper bound to the captured context. This fits when every task submitted through that executor belongs to the same operation. For an application-wide shared executor, **never** wrap it once with one request's context and share it across all requests; each operation needs its own context.

### Per-Task Capture vs. Fixed Capture?

| Strategy | When Context Is Captured | Best When |
| --- | --- | --- |
| `captured.wrap(executor)` | Capture one `Context` before wrapping | One SDK operation fires multiple callbacks sharing one parent context |
| `Context.taskWrapping(executor)` | Captures context at task submission time (per API/version) | Shared executor where tasks are submitted while the right context is current |
| Wrap each callback with `captured.makeCurrent()` | When callback executes | SDK exposes no executor config, only listeners/callbacks |

For SDKs that submit internal tasks from threads lacking current context, a capture-at-submit wrapper may capture an **empty context**. In that case, use a wrapper pre-captured at the original boundary or pass context explicitly into the callback.

### Verify the SDK Actually Uses That Executor

Some SDKs use the supplied executor solely for callbacks while keeping separate pools for the HTTP dispatcher, parser, and retry scheduler. Inspect actual thread names and trace spans. Never assume the entire SDK is context-aware just because you passed an `Executor`.

## 7. When the SDK Exposes No Executor Hook: Wrap Callbacks/Listeners

When the SDK manages its own threads, your control point is the callback/listener registered by the application. Capture context **before registering** the listener:

```java
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

Context streamContext = Context.current();

SdkStreamListener listener = new SdkStreamListener() {
    @Override
    public void onNext(SdkEvent event) {
        try (Scope ignored = streamContext.makeCurrent()) {
            handleEvent(event);
        }
    }

    @Override
    public void onError(Throwable error) {
        try (Scope ignored = streamContext.makeCurrent()) {
            recordStreamError(error);
        }
    }

    @Override
    public void onComplete() {
        try (Scope ignored = streamContext.makeCurrent()) {
            recordStreamCompleted();
        }
    }
};

sdkClient.stream(request, listener);
```

`SdkStreamListener` and `SdkEvent` are illustrative names; substitute the SDK's actual listener types. Each callback opens and closes its own scope. Never keep a single scope open for the duration of the stream because callbacks may run on different threads.

### When an SDK Only Returns a `CompletableFuture`

Wrap completion callbacks with the captured context:

```java
Context operationContext = Context.current();

CompletableFuture<Response> future =
        sdkClient.invokeAsync(request);

future.whenComplete((response, error) -> {
    try (Scope ignored = operationContext.makeCurrent()) {
        if (error != null) {
            recordFailure(error);
        } else {
            recordSuccess(response);
        }
    }
});
```

If the SDK returns a future onto which another library later attaches a callback, that library's callback may execute outside this scope. Wrap **every callback performing traced work**, or chain onto an executor with propagation for that stage.

## 8. Creating a Span for an SDK Streaming Operation

When an SDK lacks suitable instrumentation and the application needs a span at the subscription boundary, you can create a custom span. Ensure it clearly represents an **application-level SDK stream** span and does not duplicate an agent-created HTTP client span.

Java example using the OpenTelemetry API:

```java
import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanKind;
import io.opentelemetry.api.trace.StatusCode;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;

import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

Context parent = Context.current();
Span span = tracer.spanBuilder("app.ai.sdk.stream")
        .setParent(parent)
        .setSpanKind(SpanKind.INTERNAL)
        .startSpan();
Context streamContext = parent.with(span);

AtomicBoolean ended = new AtomicBoolean();
AtomicLong chunkCount = new AtomicLong();

void onChunk(SdkEvent event) {
    try (Scope ignored = streamContext.makeCurrent()) {
        chunkCount.incrementAndGet();
        span.addEvent("sdk.stream.chunk");
        // Do not record raw prompts or sensitive text as span attributes.
        handleEvent(event);
    }
}

void finish(String outcome, Throwable error) {
    if (!ended.compareAndSet(false, true)) {
        return;
    }
    try (Scope ignored = streamContext.makeCurrent()) {
        span.setAttribute("stream.outcome", outcome);
        span.setAttribute("stream.chunk_count", chunkCount.get());
        if (error != null) {
            span.recordException(error);
            span.setStatus(StatusCode.ERROR);
        }
    } finally {
        span.end();
    }
}
```

These are illustrative methods inside an adapter; `tracer`, `handleEvent`, and `SdkEvent` are provided by the app/SDK. `SpanKind.INTERNAL` fits an internal wrapper operation; `CLIENT` spans for network calls should be managed by HTTP/RPC instrumentation or the transport adapter with proper semantics.

### Ending Exactly Once

Streaming may still fire a terminal callback after the application has actively cancelled. Use an atomic flag or idempotent lifecycle guard so `span.end()` is never called twice:

```java
void onError(Throwable error) {
    finish("error", error);
}

void onComplete() {
    finish("completed", null);
}

void cancel(SdkCallHandle handle) {
    try {
        handle.cancel();
    } finally {
        finish("cancelled", null);
    }
}
```

`SdkCallHandle` is an illustrative type; real cancel APIs vary by SDK. If the SDK provides no callback confirming cancellation, the app only knows it **requested cancellation**, not that the provider stopped processing or stopped billing. Record both outcome and boundary explicitly.

### Do Not Keep a Span Active Outside Callbacks

You can hold the `Span` reference to attach events/attributes per OpenTelemetry's contract, while keeping the active `Scope` strictly inside callbacks. Call `span.end()` only when the operation actually finishes at the chosen boundary. For a request with multiple model attempts, create a separate span or child operation per attempt; never reuse an already-ended span.

## 9. Micrometer `Observation` and `ContextSnapshot`

If your Spring Boot / Spring AI app uses Micrometer Observation and Micrometer Tracing, stick to **that same instrumentation stack** rather than creating manual OpenTelemetry spans in parallel for every operation.

Micrometer Context Propagation captures and restores registered `ThreadLocal`s via `ContextSnapshot`. Example:

```java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

ContextSnapshotFactory snapshotFactory =
        ContextSnapshotFactory.builder().build();

// Capture on the thread holding the Observation/ThreadLocals to propagate,
// provided the corresponding accessors are registered.
ContextSnapshot snapshot = snapshotFactory.captureAll();

sdkClient.invokeAsync(request).whenComplete((response, error) -> {
    try (ContextSnapshot.Scope ignored = snapshot.setThreadLocals()) {
        if (error != null) {
            recordFailure(error);
        } else {
            processResponse(response);
        }
    }
});
```

`ContextSnapshot` captures only values with registered `ThreadLocalAccessor`s present at capture time. If an OpenTelemetry `Context` lives only in a separate carrier without a matching bridge/accessor, do not assume `captureAll()` picks it up automatically.

### Using `Observation` for the Operation Lifecycle

Example creating an `Observation` at the application boundary:

```java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;

Observation observation = Observation
        .createNotStarted("app.ai.sdk.stream", observationRegistry)
        .lowCardinalityKeyValue("stage", "model-stream");

observation.start();

// Capture context per the application's Micrometer configuration.
// Each callback opens its own scope and closes it right after the callback.
ContextSnapshot snapshot = snapshotFactory.captureAll();

sdkClient.invokeAsync(request).whenComplete((response, error) -> {
    try (ContextSnapshot.Scope ignored = snapshot.setThreadLocals()) {
        if (error != null) {
            observation.error(error);
        } else {
            recordResult(response);
        }
    } finally {
        observation.stop();
    }
});
```

This compact example fits a **single completion callback**. For a multi-event streaming listener, do not stop on the first callback; keep the observation lifecycle open until complete/error/cancel while opening and closing scopes individually per callback. If a parent `Observation` is needed, attach the parent from the request/orchestration using Micrometer's API and configured context propagation.

### Do Not Mix Two Stacks Arbitrarily

| Stack in Use | Preference |
| --- | --- |
| OpenTelemetry API/SDK or Java Agent | `io.opentelemetry.context.Context` and corresponding instrumentation/propagators |
| Micrometer Observation + Micrometer Tracing | `Observation`, Context Propagation, and Spring Boot-configured bridge |
| Spring Boot integrating OpenTelemetry via Micrometer bridge | Follow the active bridge; avoid creating parallel spans at the same boundary |
| SDK with built-in instrumentation | Inspect which spans, context carriers, and callbacks it wraps |

The two stacks can interoperate, provided you know which bridge owns the boundary. Creating both a custom OTel span and a Micrometer Observation with the same meaning for one model call produces duplicate spans/metrics and extra instrumentation overhead.

## 10. Traces Over the Network: Check Outbound Propagation Separately

Having active context inside the JVM does not guarantee the provider receives trace context. With an instrumented HTTP client, instrumentation typically:

1. Reads the current span/context when sending the request.
2. Starts a client span per configuration.
3. Injects trace context into HTTP headers, usually via W3C Trace Context.
4. Exports the span after the request/response completes.

If the SDK uses an uninstrumented custom HTTP transport, traces may terminate at your app even when callbacks restore context properly. Verify:

- Which HTTP client the SDK uses and whether it has auto-instrumentation.
- Whether an outbound client span is created.
- Whether the request actually carries `traceparent`/propagation headers per policy.
- Whether a proxy/gateway strips or rewrites headers.
- Whether the provider accepts/propagates trace context or only supports correlation IDs.

### Do Not Manually Inject `traceparent` When Auto-Instrumentation Already Does

Double-injecting or creating duplicate client spans can corrupt parents, overwrite headers, or clutter the trace tree. If you must instrument a custom transport, use OpenTelemetry's propagator API at the **exact outbound request boundary**, never hand-assembling `traceparent` strings from trace ID and span ID.

Conceptual example:

```java
// Pseudocode: use a TextMapSetter matching the HTTP request builder.
TextMapSetter<RequestBuilder> setter =
        (carrier, key, value) -> carrier.header(key, value);

GlobalOpenTelemetry.getPropagators()
        .getTextMapPropagator()
        .inject(Context.current(), requestBuilder, setter);
```

This is a directional API example; `RequestBuilder`/setter must match the real HTTP client and should not be used if agent/client instrumentation already injects headers. Baggage must be allowlisted; never put tenant secrets, prompts, or personal data into headers.

## 11. When Traces Are Still Missing: Propagation, Sampling, or Exporter?

Not every missing trace is a context propagation failure.

| Observation | Cause to Check | Evidence |
| --- | --- | --- |
| Callback has no current span, trace ID empty | Context not captured/restored | Check `Context.current()` before and inside callback |
| Callback has right trace ID yet span becomes root | Parent context not attached when building span | Check `parentSpanId` and span creation timing |
| Local spans look right, provider sees no trace | Missing outbound HTTP/RPC propagation | Inspect client spans and transport headers |
| Span exists in SDK, missing in backend | Sampling/exporter/collector/network | Check sampled flag, exporter logs, collector |
| Span appears with no end time | Terminal callback/cancel failed to stop span | Test complete/error/cancel and verify end timestamps |
| Logs lack trace ID while trace tree is right | MDC/logging correlation bridge unconfigured | Check logging instrumentation/accessors |
| Two root traces appear for one request | SDK or callback created span from `Context.root()`/no parent | Inspect span-creation code and SDK instrumentation |
| Parent span ended before background job | Detached work used an unsuitable parent lifecycle | Use a separate job trace / span link / correlation |
| Fails only on retry | Context captured on first run; retries fail to re-apply right context | Test each attempt and executor submit boundary |
| Trace lost when stream cancels | Cancellation does not reach adapter cleanup | Trace cancel signal and span end |

### Inspection Order

1. Log/inspect current trace/span before calling the SDK.
2. Log/inspect current trace/span inside the callback on the SDK thread.
3. Verify the callback has the right parent context after restoration.
4. Verify the created span has the right `parentSpanId`.
5. Verify terminal callbacks call `end`/`stop`.
6. Check the sampled flag, exporter, and collector.
7. Check outbound headers/client span if cross-network tracing is expected.

Never log raw prompts, authorization headers, or document contents for diagnostics. Trace/span IDs, thread names, attempt IDs, and controlled event types are sufficient.

## 12. Testing Context When an SDK Callback Switches Threads

The test below uses the OpenTelemetry API to verify that a callback on another executor still sees the right trace context. It does not call a real provider.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import io.opentelemetry.api.trace.Span;
import io.opentelemetry.api.trace.SpanContext;
import io.opentelemetry.api.trace.Tracer;
import io.opentelemetry.context.Context;
import io.opentelemetry.context.Scope;
import org.junit.jupiter.api.Test;

import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

class SdkThreadContextTest {

    @Test
    void restoresCapturedContextOnSdkCallbackThread(Tracer tracer)
            throws Exception {
        ExecutorService sdkExecutor =
                Executors.newSingleThreadExecutor();
        Span parent = tracer.spanBuilder("http.request").startSpan();
        try {
            Context captured;
            try (Scope ignored = parent.makeCurrent()) {
                captured = Context.current();
            }

            SpanContext expected = parent.getSpanContext();
            CompletableFuture<SpanContext> callback =
                    CompletableFuture.supplyAsync(
                            () -> {
                                try (Scope ignored = captured.makeCurrent()) {
                                    return Span.current().getSpanContext();
                                }
                            },
                            sdkExecutor);

            SpanContext actual = callback.get();
            assertEquals(expected.getTraceId(), actual.getTraceId());
            assertEquals(expected.getSpanId(), actual.getSpanId());
        } finally {
            parent.end();
            sdkExecutor.shutdownNow();
        }
    }
}
```

This test uses a `Tracer` provided by a test fixture/DI. It verifies current context, **not whether an exporter recorded a child span**.

### Testing Real Parent–Child Spans

A tracing integration test should:

1. Use an in-memory exporter or test tracer provider.
2. Start a parent span and capture context.
3. Run the SDK callback on a single-thread executor with the context wrapper.
4. Start a child span inside the callback.
5. End both child and parent spans.
6. Assert the child has the same trace ID, `parentSpanId` equal to the parent's span ID, and a valid end timestamp.

Never compare trace IDs alone: two root spans can share a trace ID due to misapplied context while still lacking the intended parent–child relationship.

## 13. Testing Stream Termination, Cancel, and Thread Reuse

With streaming SDKs, test both multi-event callbacks and terminal paths:

| Scenario | Expected Result |
| --- | --- |
| `onNext` on worker A, `onComplete` on worker B | Every callback restores context properly |
| `onError` after several chunks | Span records exception and ends exactly once |
| Cancel before first chunk | Span outcome cancelled, no first-content metric |
| Cancel after partial output | Partial response flagged, span ended |
| Terminal callback arrives after cancel | Idempotent cleanup, span never ended twice |
| Two interleaved requests on the same pool | No cross-request mixing of trace/tenant/correlation |
| Retries | Each attempt gets appropriate span/context and distinct ID |
| Shared executor | Request A's captured context never leaks to Request B |
| Callback spawns a new async stage | New stage is also wrapped or uses a propagating executor |
| SDK spawns unhooked internal threads | Callback wrapper/instrumentation still creates parent link at controlled boundary |

### Thread Reuse Is a Mandatory Test

Worker pools reuse threads. Test request A finishing, then request B running on the exact same worker; B's callbacks must never see A's context. `Scope.close()` or `ContextSnapshot.Scope.close()` restoring prior thread state is critical.

### Cancellation Must Reach Both the SDK and the Observation

If the application stops the span without calling the SDK's cancel API, the provider may keep generating tokens. If it cancels the SDK without stopping the span, traces may hang open. The adapter must coordinate both and record:

- `cancel_requested`: the application requested cancellation.
- `cancel_observed`: the SDK/stream emitted a cancel signal or matching callback.
- `provider_usage_state`: final/partial/unavailable if provider usage exists.

Never claim the provider stopped billing simply because the subscriber cancelled.

## 14. Spring AI and RAG: Valid Traces Must Pair with Valid Evidence

In a RAG application, a trace may include:

```text
HTTP request
  query rewrite
  vector retrieval
  ACL filter
  rerank
  final context assembly
  model SDK request
    SDK transport / provider call
    stream callbacks
  response delivery
  async evaluation job
```

If model callbacks run on an SDK thread where context is lost, the trace splits into an orphan root span. Even when propagation works, **groundedness still requires evidence provenance**:

- Record corpus/index version and ACL/filter context.
- Store a manifest referencing the exact final chunks sent to that model call.
- Attach `request_id`, `call_id`, `attempt_number`, and model/prompt/pipeline versions.
- Measure retrieval latency, model TTFC, completion duration, and client first-visible at separate boundaries.
- Attach token usage to the exact attempt; cancellations may lack final usage.
- Score relevance, fact coverage, groundedness, citation support, and completeness per rubric.

A valid parent–child trace proves only that execution relationships were recorded; it does not prove the model received sufficient evidence or produced a right answer.

### Multi-Turn Tool Calling

A request may call the model to choose a tool, run the tool on another executor, and call the model a second time to write the answer. Each step needs context:

| Operation | Context to Link |
| --- | --- |
| Model call 1 | Request parent, model attempt 1 |
| Tool execution | Child/linked operation with tool call ID and tenant policy |
| Model call 2 | Same request, new call ID, final tool result placed into prompt |
| Evaluation job | Separate job span or appropriate trace link; evidence manifest matching call 2 |

If the tool SDK switches threads internally, apply the same capture/restore discipline at callback/executor boundaries. Never attach a tool result to model call 1's span if that result was only produced afterward.

## 15. Which Metrics and Trace Attributes Should You Record?

Use low-cardinality attributes for group analysis:

| Attribute / Metric | Purpose |
| --- | --- |
| `sdk.name`, `sdk.version` | Detect behavior shifts after upgrades |
| `stage=model_stream/tool_callback/evaluation` | Distinguish operations |
| `outcome=completed/error/cancelled` | Analyze terminal paths |
| `executor.type` or executor group | Compare callback/thread boundaries |
| `pipeline_version`, model family | Analyze regressions across versions |
| `callback.thread.name` (only if policy permits; avoid high cardinality) | Diagnose worker switches in traces/logs |
| `request_id`, `call_id`, `attempt_number` | Correlation in traces/logs/audits, never metric labels |
| `trace_id`, `span_id`, `parent_span_id` | Verify trace hierarchy |
| `first_content_latency`, `stream_duration` | Measure latency at explicit boundaries |
| `usage_state`, input/output tokens, estimated cost | Track usage coverage and cost |

Never put raw prompts, answers, document text, API keys, authorization headers, or tenant secrets into span attributes. Tracing backends are often accessible to more systems than business data stores.

### Distinguishing Missing Spans from Missing Metrics

A span dropped by sampling does not necessarily mean metrics are missing; metrics may be emitted by another `ObservationHandler`. Conversely, a span may be exported while metrics are absent due to an unconfigured handler or registry. When dashboards lack data, inspect **both the instrumentation path and the exporter/registry**.

## 16. Practice Exercise

A Spring AI application receives request `req-007` on thread `reactor-http-nio-3`. The model SDK uses its own callback executor:

| Timestamp | Thread | Event |
| --- | --- | --- |
| T0 | `reactor-http-nio-3` | HTTP parent span is active |
| T1 | `reactor-http-nio-3` | Calls `sdkClient.streamAsync()` |
| T2 | `sdk-http-2` | SDK sends HTTP request |
| T3 | `sdk-callback-5` | First chunk callback; `Span.current()` is invalid |
| T4 | `sdk-callback-7` | Next chunk callback; MDC lacks request ID |
| T5 | `sdk-callback-7` | `onComplete`; custom span is never ended |

The tracing backend shows the HTTP span and SDK HTTP client span share a trace ID, while the custom callback span is a root span. Some requests are cancelled mid-stream.

**Questions:**

1. At T3, what needs to be captured/restored, and when?
2. At T2, what proves outbound propagation works? Should `traceparent` be injected manually?
3. Why does sharing a trace ID not prove the custom callback span has the right parent?
4. How should callbacks on `sdk-callback-5` and `sdk-callback-7` be handled without keeping a single `Scope` open throughout?
5. On cancellation, how should the span end and what signal should go to the SDK?
6. If the SDK does not allow configuring an executor, where should propagation be placed?
7. If auto-instrumentation already creates an HTTP client span and Spring AI already creates a model observation, what mistake must you avoid when adding a custom span?

### Suggested Answers

1. Capture `Context.current()` while the request parent is active, before registering the stream / calling the SDK. Inside each callback, use `try (Scope ignored = captured.makeCurrent())` and close it immediately after the callback.
2. Inspect the SDK HTTP client span and propagation headers on the outbound request/transport. If auto-instrumentation already injects W3C trace context, do not inject it manually a second time.
3. Trace ID only groups spans into a trace; `parentSpanId` defines direct parent–child hierarchy. The custom span could be a root span or a child of the wrong span within the same trace.
4. Each `onNext`, `onError`, and `onComplete` callback opens and closes its own scope using the captured context. Never retain a single `Scope` opened at T1 until T5.
5. Invoke the SDK's cancel API when available, record `cancel_requested`/`cancel_observed`, and end the span exactly once in idempotent cleanup. Never claim the provider stopped billing immediately.
6. Capture context before registering callbacks and wrap every callback. If the SDK exposes a listener hook, place the wrapper in the listener adapter; if built-in SDK instrumentation exists, inspect it first.
7. Avoid duplicate spans/metrics for the same model call or HTTP request. Clearly define the custom span's boundary and parent relationship.

## Takeaways

- **An SDK thread switch is an async boundary:** `ThreadLocal` does not follow automatically; capture context where the parent is active and restore it inside each callback.
- **In-process context differs from network propagation:** a callback wrapper does not inject `traceparent`; outbound HTTP instrumentation does not restore the current span inside app callbacks.
- **Scopes must open and close on the same thread:** use captured OpenTelemetry `Context` or Micrometer `ContextSnapshot`; never pass an open `Scope` to another worker.
- **Pick the right control point:** wrap the SDK-supplied executor, callbacks/listeners, or async stages; if the SDK exposes no hooks, use appropriate instrumentation and document limitations.
- **Manage the full lifecycle:** complete, error, and cancel all require cleanup; cancellation should coordinate with the SDK API and does not mean provider billing immediately stopped.
- **Verify `parentSpanId`, not just trace ID:** separate propagation issues from sampling, exporter, and MDC issues.
- **Connect tracing with RAG quality:** valid traces must be paired with evidence manifests, prompt/model/pipeline versions, usage, cost, relevance, groundedness, and citation support to explain regressions.

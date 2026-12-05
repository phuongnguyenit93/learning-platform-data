# Propagating Observations Across Reactor Context and Schedulers in Spring AI

> **Chapter:** Streaming and Asynchronous Processing  
> **Module:** `SPRING_AI_EVALUATION_OBSERVABILITY` — evaluate Spring AI application quality using datasets, relevance, fact checking, and RAG/tool calling tests; simultaneously measure metrics, traces, tokens, cost, and latency to pinpoint regressions across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why a `Flux` still executes properly while **parent–child trace/span links or correlation IDs are lost** after `publishOn`, `subscribeOn`, `flatMap`, or handing off to an executor.
2. Distinguish **Reactor Context**, **ThreadLocal**, **Micrometer Observation/Scope**, and **Micrometer Context Propagation**; avoid confusing carrying an object in context with having it *active* as an observation on the thread.
3. Choose between **explicit propagation via `contextWrite/deferContextual`** and **automatic or controlled ThreadLocal restoration**, depending on your Reactor/Micrometer/Spring Boot versions.
4. Start and stop an observation **per subscription** for Spring AI streams, attach the right parent observation, stop on complete/error/cancel, and avoid holding a `Scope` open across schedulers.
5. Design `StepVerifier` tests for scheduler switches, multiple subscribers, errors, and cancellations, and verify the **trace hierarchy** rather than only checking that logs share a trace ID.
6. Connect observations to RAG pipelines, tool calling, and retrieval, generation, token, cost, and latency metrics without leaking data or inflating cardinality.

## 1. Scenario: Streaming Works, Yet the Trace Breaks

Suppose a Spring WebFlux API receives a policy question. The app uses Spring AI to retrieve documents, rerank them, build prompt context, and stream the answer. Every chunk reaches the browser, yet the tracing backend shows:

- The HTTP request span has `trace_id=A`.
- The vector search span sometimes belongs to `trace_id=A` and sometimes stands alone.
- The model call span appears under a different trace after `publishOn`.
- When the client disconnects, the stream observation never emits a stop event.

These symptoms do not necessarily mean the model or vector database is broken. They often stem from **how context is propagated or where observations are created/closed**.

```mermaid
flowchart LR
    HTTP["HTTP request observation"] --> R["Reactor Context"]
    R --> AUTH["Auth / retrieval"]
    AUTH --> PUB["publishOn: thread switch"]
    PUB --> RERANK["Rerank / tool"]
    RERANK --> SUB["Spring AI stream subscribe"]
    SUB --> MODEL["Model events"]
    MODEL --> END["complete / error / cancel"]
    R -. "context can still carry data" .-> MODEL
    PUB -. "ThreadLocal does not follow threads automatically" .-> TL["Active Observation Scope"]
```

**Two separate concerns:** (1) Does the context carry the right parent/correlation info? (2) Where instrumentation libraries read it, is that info **restored into an active observation**? Solving (1) does not automatically guarantee (2).

## 2. Four Concepts That Must Not Be Conflated

| Concept | Scope / Mechanism | What It Guarantees | What It Does Not Guarantee |
| --- | --- | --- | --- |
| **Reactor `Context`** | Immutable data attached to a **Subscriber**, read via `ContextView` | Compatible operators can read per-subscription data, even across schedulers | Automatically updating `ThreadLocal`/MDC or creating child spans |
| **Java `ThreadLocal`** | Variable bound to the currently executing thread | Synchronous libraries can find current context on the same thread | Moving automatically to another thread on `publishOn/subscribeOn` |
| **Micrometer `Observation`** | Lifecycle measuring an operation: start/error/stop, tags, handlers | Can emit metrics/traces depending on registry and handlers | Automatically becoming the active observation inside every async callback |
| **`Observation.Scope`** | Binds an observation as current on the thread between `openScope()` → `close()` | Synchronous code inside the scope can access the current observation | Being safe to open on thread A and arbitrarily close on thread B |
| **Micrometer Context Propagation** | Bridge between ThreadLocal accessors and context carriers | Can capture/restore registered ThreadLocals per contract | Automatically propagating every ThreadLocal or fixing every library's instrumentation |

In real architectures, all four often appear together. Storing an `Observation` object in Reactor Context to call `parentObservation(...)` is **explicit reference propagation**; it does not make `ObservationRegistry.getCurrentObservation()` return that observation on every thread.

### Difference from Trace ID

`trace_id`, `span_id`, baggage/correlation ID, and `request_id` are also distinct:

- **Trace ID:** links spans belonging to a single distributed trace.
- **Span ID:** identifies one unit of work; each child span has its own span ID.
- **Request ID:** application-level business or HTTP request identifier; can exist even when tracing is disabled.
- **Baggage:** metadata propagated across services when configured; can add overhead or leak data if sensitive fields are included.

Do not treat a `request_id` string in Reactor Context as proof that Micrometer built proper parent–child span relationships. Inspect actual span relationships.

## 3. Reactor Context Follows the Subscriber, Not the Thread

Reactor `Context` is typically written via `contextWrite(...)` and read via `deferContextual(...)`. Conceptually, data flows from **downstream subscribers up to upstream operators** during subscription assembly; it is not a global mutable map.

Java 17+ example using Reactor:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.util.context.Context;

Mono<String> pipeline = Mono.deferContextual(ctx -> {
        String requestMarker = ctx.get("requestMarker");
        return Mono.just("first=" + requestMarker);
    })
    .publishOn(Schedulers.parallel())
    .flatMap(prefix -> Mono.deferContextual(ctx -> {
        String requestMarker = ctx.get("requestMarker");
        return Mono.just(prefix + ", second=" + requestMarker);
    }))
    .subscribeOn(Schedulers.boundedElastic())
    .contextWrite(Context.of("requestMarker", "demo-42"));

// A normal subscription emits:
// first=demo-42, second=demo-42
```

`publishOn` and `subscribeOn` switch execution threads, yet operators reading `ContextView` still receive the marker for that subscription. **This example proves Reactor Context behavior; it does not prove active Micrometer Observation/ThreadLocal behavior.**

### Common Mistake: Writing Context in the Wrong Direction

`contextWrite` affects operators **upstream** of where it sits in the chain, not operators placed afterward in source order.

```java
Mono<String> upstream = Mono.deferContextual(ctx ->
        Mono.just(ctx.getOrDefault("locale", "missing")));

Mono<String> works = upstream
        .contextWrite(ctx -> ctx.put("locale", "vi"));
// works sees locale=vi in the upstream deferContextual.

Mono<String> downstreamRead = upstream
        .contextWrite(ctx -> ctx.put("locale", "vi"))
        .flatMap(ignored -> Mono.deferContextual(ctx ->
                Mono.just(ctx.getOrDefault("locale", "missing"))));
// deferContextual in the downstream branch after contextWrite
// does not necessarily see "vi"; it may receive "missing".
```

To share a context key across multiple operators, place `contextWrite` at the appropriate subscriber/downstream boundary and read with `deferContextual` where needed. Never work around this with a `static` field or a global `ThreadLocal` holding the request ID.

### When Should You Create a Private Key?

Use keys that do not collide easily:

```java
private static final Object REQUEST_CONTEXT_KEY = new Object();

// Write: .contextWrite(ctx -> ctx.put(REQUEST_CONTEXT_KEY, correlation))
// Read:  .deferContextual(ctx -> Mono.just(ctx.get(REQUEST_CONTEXT_KEY)))
```

For components within the same application, an explicit object key prevents two libraries from sharing the string `"traceId"` with conflicting meanings. Never store secrets or user records in Reactor Context without clear justification and access controls.

## 4. What Scheduler Switches Do and Do Not Do

A RAG pipeline often spans multiple schedulers or asynchronous I/O steps:

| Operator / Mechanism | Typical Effect | Observation Risk |
| --- | --- | --- |
| `publishOn(scheduler)` | Switches execution thread for downstream signals from that operator onward | ThreadLocal/active Scope may be missing on the new thread |
| `subscribeOn(scheduler)` | Affects where subscription starts and the corresponding upstream chain | Parent scope from the service-calling thread may not be active on the subscribe thread |
| `flatMap` | Subscribes to inner publishers, potentially interleaved/async | Mixes up observations/correlations if shared mutable state is used |
| `parallel()/runOn` | Splits signals across multiple rails/worker threads | Never share a single opened Scope across multiple workers |
| `boundedElastic()` | Suitable scheduler for bounded blocking work | Blocking calls may miss MDC/ThreadLocal without a bridge |
| `CompletableFuture` / plain Java executor | Leaves the Reactor operator chain | Does not automatically receive Reactor Context or active Observation |
| Hot publisher / `share()/cache()` | Multiple subscribers may share one upstream | One upstream model call differs from downstream subscription count |

**Which thread is running is an execution detail**, not request identity. Inside a `flatMap` processing multiple questions concurrently, never assign a global `currentRequestId` for telemetry: interleaved signals will corrupt traces and metrics.

### Distinguishing Schedulers from Async Tools/Clients

Not every Spring AI call uses Reactor end-to-end across the entire stack. Code exposing a reactive publisher may still invoke a synchronous SDK, `CompletableFuture`, or gRPC client inside its adapter. When crossing a boundary that **leaves Reactor**, verify the propagation mechanism specific to that boundary.

Placing `publishOn(boundedElastic())` before a blocking call does not automatically create a parent span, does not replace timeout configuration, and does not guarantee ThreadLocals are copied.

## 5. Observation: Create, Attach Parent, Start, Error, Stop

Micrometer `Observation` can record metrics/traces when `ObservationRegistry` has appropriate handlers configured. A streaming flow needs a **clear observation lifecycle**, typically starting upon subscription to the measured unit of work and stopping on complete/error/cancel.

```text
HTTP observation (parent)
    |
    +-- RAG pipeline observation
         |
         +-- retrieval / rerank / tool observations
         |
         +-- model stream subscription observation
              start: subscribe
              onNext: chunks 0..N
              doOnError: record error
              doFinally: completed / error / cancelled
              stop: after recording outcome
```

**Scope differs from lifecycle:** `observation.start()` begins the operation's lifecycle, `observation.openScope()` makes it current **on the current thread**, and `observation.stop()` ends the lifecycle. An `Observation.Scope` need not (and should not) stay open across seconds of streaming when callbacks can hop threads.

### Easy-to-Make Mistake

```java
// WRONG: opening Scope on the Flux assembly thread and closing in a callback on another thread.
Observation.Scope scope = observation.openScope();
return modelFlux
        .publishOn(Schedulers.parallel())
        .doFinally(signal -> scope.close());
```

Using a scope like this can corrupt the thread's current observation, attach spans to the wrong parent, or retain thread-local state longer than intended.

If you genuinely need access to the current observation inside a **short synchronous section**, open and close the scope within **the same callback/thread**:

```java
Flux<String> withScopedLogging = modelFlux
        .doOnNext(chunk -> {
            try (Observation.Scope ignored = observation.openScope()) {
                // Runs synchronously inside this exact onNext callback.
                // A ThreadLocal-based library can see the observation here.
            }
        });
```

This snippet **does not propagate the active scope to the next callback**. Each callback needs a proper context-restoration mechanism or its own local scope if a library must read a ThreadLocal. Do not treat this as the sole strategy for an entire pipeline; framework context propagation may be a better fit.

## 6. Java: Propagating Parent Observation via Reactor Context

The example below defines a clear boundary for **one subscription**. It uses a private key to store an `Observation` in Reactor Context and **explicitly attaches the parent** to the newly created observation. On completion, error, or cancellation, the observation is stopped via `doFinally`.

The code assumes Java 17+, Micrometer Observation, and a compatible Reactor version. It focuses on **explicit parent linking and lifecycle**, rather than replacing Micrometer's automatic thread-local restoration.

```java
import java.util.Objects;
import java.util.function.Supplier;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import reactor.core.publisher.Flux;

public final class ReactorObservationBoundary {
    private ReactorObservationBoundary() {}

    private static final Object CURRENT_OBSERVATION_KEY = new Object();

    public static <T> Flux<T> withParent(
            Flux<T> source, Observation parent) {
        Objects.requireNonNull(source, "source");
        Objects.requireNonNull(parent, "parent");
        return source.contextWrite(
                ctx -> ctx.put(CURRENT_OBSERVATION_KEY, parent));
    }

    public static <T> Flux<T> observeSubscription(
            String observationName,
            Supplier<Flux<T>> sourceFactory,
            ObservationRegistry registry) {

        Objects.requireNonNull(observationName, "observationName");
        Objects.requireNonNull(sourceFactory, "sourceFactory");
        Objects.requireNonNull(registry, "registry");

        return Flux.deferContextual(parentContext -> {
            Observation child = Observation
                    .createNotStarted(observationName, registry)
                    .lowCardinalityKeyValue("stage", "model-stream");

            parentContext
                    .<Observation>getOrEmpty(CURRENT_OBSERVATION_KEY)
                    .ifPresent(child::parentObservation);
            child.start();

            Flux<T> source;
            try {
                source = Objects.requireNonNull(
                        sourceFactory.get(), "model publisher");
            } catch (RuntimeException failure) {
                source = Flux.error(failure);
            }

            return source
                    .doOnError(child::error)
                    .doFinally(signal -> {
                        String outcome = switch (signal) {
                            case ON_COMPLETE -> "completed";
                            case ON_ERROR -> "error";
                            case CANCEL -> "cancelled";
                            default -> "other";
                        };
                        child.lowCardinalityKeyValue("outcome", outcome);
                        child.stop();
                    })
                    // Upstream publishers can read child explicitly.
                    .contextWrite(ctx ->
                            ctx.put(CURRENT_OBSERVATION_KEY, child));
        });
    }
}
```

### Usage with a Single Subscription

```java
import reactor.core.publisher.Flux;

// Inside a service with ChatClient and ObservationRegistry.
Flux<String> answer = ReactorObservationBoundary
        .observeSubscription(
                "app.ai.model.stream.subscription",
                () -> chatClient.prompt()
                        .user(question)
                        .stream()
                        .content(),
                observationRegistry);

// HTTP/WebFlux will subscribe to answer.
// Before subscription, supplier has not created the stream and observation has not started.
```

If the request already has a **parent Observation** managed by HTTP or orchestration, attach it via `withParent(...)` where the stream is created. Ensure the parent belongs to the **exact request and subscription** and that the parent's lifetime meaningfully encloses the child; never share a static parent across requests.

**Having no parent is a valid state:** When `CURRENT_OBSERVATION_KEY` is absent, the boundary still starts a new observation; if tracing is configured, it can become a root observation/span. Never attach a fake parent using an ID from another request.

### Conditions for This Code to Work Correctly

1. `Flux.deferContextual` ensures per-subscription state; multiple subscribers to a cold pipeline create **multiple observations and multiple model calls**.
2. `parentObservation(...)` establishes an **explicit relationship** between Micrometer Observations. It does not automatically make the Spring AI SDK read an active observation from `ThreadLocal`.
3. `contextWrite` here carries an **Observation object** for compatible upstream operators; it does not automatically register a `ThreadLocalAccessor` or restore `Observation.Scope`.
4. `doOnError` records the exception on `child` while forwarding the error downstream; `doFinally` records the outcome and stops even on cancel.
5. When `retry` wraps this boundary, each attempt creates a new child; track request-level and attempt-level separately.
6. If the application or Spring AI already instruments model calls, avoid creating **two observations representing the exact same thing** and double-counting metrics. This boundary can serve as a custom subscription-level span while internal model/provider spans sit below it.

## 7. Context Propagation: Bridging Reactor Context to ThreadLocal

Micrometer Context Propagation provides **ThreadLocalAccessor** and **context snapshots** to capture/restore registered state. Reactor integrates with this mechanism in compatible versions, though the **degree of automation depends on dependencies and configuration**.

Two practical approaches:

| Approach | Idea | Pros | Watch Out For |
| --- | --- | --- | --- |
| **Explicit via Reactor Context** | Pass parent/correlation with `contextWrite`, read with `deferContextual`; attach parent when creating child | Clear, testable, minimal reliance on ambient thread state | Libraries that only check `ThreadLocal` do not read Reactor Context automatically |
| **Micrometer Context Propagation** | Register accessors, capture into context, restore scope at supported operators/boundaries | Convenient integration with `ThreadLocal`-based instrumentation | Must verify Reactor/Micrometer/Spring versions, overhead, and parent span accuracy |

In supported Reactor versions, automatic context propagation can be enabled **at bootstrap**:

```java
import reactor.core.publisher.Hooks;

// Place at bootstrap, before creating measured subscriptions.
// Only after compatible context-propagation and accessors are configured.
Hooks.enableAutomaticContextPropagation();
```

**Important note:** This is process-wide for Reactor; do not toggle it per request. It does not guarantee every arbitrary `ThreadLocal` is restored: an accessor must exist and the carrier must hold the value to restore. Depending on versions and configuration, default mode only restores `ThreadLocal` in supported operators, while automatic mode has a different scope. Check documentation and run integration tests for your **actual dependency versions**, rather than extrapolating from a snippet.

### `contextCapture()` and the Subscription Point

`contextCapture()` can capture **registered ThreadLocals** from the current thread into Reactor Context when subscription occurs. It is useful when calling a reactive chain from imperative code that already holds an active observation and proper accessors. However:

- If subscription occurs on a thread without the expected `ThreadLocal`, the snapshot may be empty.
- Explicit `contextWrite` from a trusted reactive entrypoint is often clearer.
- Nothing guarantees a `CompletableFuture` or custom executor will automatically read Reactor Context.
- Enabling automatic mode does not replace verifying trace hierarchy and lifetimes.

Example *illustrating operator placement only*:

```java
Flux<String> publisher = sourceFlux
        // Meaningful only when appropriate ThreadLocalAccessors are registered
        // and the caller subscribes within the expected ThreadLocal scope.
        .contextCapture();
```

Do not treat `contextCapture()` as a magic fix for every orphan span. Verify that data is actually captured and restored **inside real callbacks**, especially across scheduler switches.

## 8. Crossing Into an Executor or CompletableFuture

Reactor operators do not control every thread in the system. For example, an advisor may call an SDK using `CompletableFuture.supplyAsync(...)` or a blocking JDBC driver via an executor:

```text
Reactor pipeline (ContextView holds observation)
    |
    +-- submit task -> external Executor (different thread)
                           |
                           +-- ThreadLocal may be empty
                           +-- model SDK / JDBC / HTTP call
```

A safe strategy:

1. Read parent/correlation from the **current Reactor Context** at the boundary.
2. Create a child `Observation` and pass it **explicitly** to the adapter if you control the adapter.
3. If a library requires `ThreadLocal`, use a compatible **ContextSnapshot/capture/restore** mechanism with try-with-resources to close the scope **on the same task thread**.
4. In the completion callback, pass results back to the publisher while keeping correlation/attempt IDs; avoid relying on which thread executes the callback.
5. Test parent span linkage and verify no `ThreadLocal` leaks between consecutive tasks on the same thread pool.

Pseudo-flow (not verbatim compilable code):

```text
captured = capture registered observation context at submit boundary
executor.submit(() -> {
    scope = restore captured thread-locals on THIS worker thread
    try:
        call blocking SDK; emit result/error
    finally:
        scope.close() on THIS worker thread
})
```

Never pass an already-opened `Observation.Scope` from the request thread into a background task. Pass a **restorable context**, not a scope bound to the origin thread.

### When Should You Use `boundedElastic`?

For blocking work, `Schedulers.boundedElastic()` prevents blocking the event loop, but **does not by itself define tracing semantics**. If a Spring AI adapter already offers a native async/reactive API, prefer it; if wrapping a blocking SDK on `boundedElastic`, keep the publisher lazy and test propagation at the boundary:

```java
Mono<String> callBlockingAdapter = Mono
        .fromCallable(() -> legacyClient.fetchAnswer(question))
        .subscribeOn(Schedulers.boundedElastic());
```

This snippet illustrates scheduling only; whether `legacyClient` sees the current `Observation` depends on configured propagation, not on `subscribeOn` itself.

## 9. Spring AI: Placing Observations at the Right RAG and Model Boundaries

In a Spring AI app, retrieval may run inside an advisor, a dedicated service, or a tool before streaming from `ChatModel`. A good trace must reflect the **actual path of data**:

```text
HTTP request span
  RAG pipeline span
    vector search        corpus/index version, rank metrics
    metadata/ACL filter  authorized count
    reranker             selected count, latency
    final context build  manifest ref, truncated count
    model stream attempt
      first nonblank content
      response chunks
      terminal complete/error/cancel
    evaluation           groundedness, citation support, completeness
```

Do not assume results from an external `VectorStore.similaritySearch(...)` match what an advisor actually used if the advisor performs query rewriting, filtering, or reranking. To verify groundedness, inspect the **final context sent to that exact model call**, not just retrieved source IDs.

### Embedding Observation Into a Spring AI Stream

For versions supporting `ChatClient` content streaming:

```java
import reactor.core.publisher.Flux;

Flux<String> stream = ReactorObservationBoundary
        .observeSubscription(
                "app.ai.answer.content.subscription",
                () -> chatClient.prompt()
                        .user(question)
                        .stream()
                        .content(),
                observationRegistry)
        .contextWrite(ctx ->
                ctx.put("requestCorrelation", correlationId));

// Return stream to Spring WebFlux; do not call blockLast()/collectList()
// just to record metrics or hold trace context.
```

`requestCorrelation` sits in Reactor Context for audit correlation and must not automatically be used as a high-cardinality time-series metric tag. If you need an explicit parent observation, obtain the real parent from the request/orchestration layer and attach it via `withParent` per the boundary contract.

### Streaming ChatResponse and Usage

`ChatClient.stream().content()` typically yields text only. If you need end-of-stream token usage/finish reasons to know whether the response actually completed, you may need `ChatResponse` streaming or the corresponding provider adapter (version-dependent). Observation context does not generate usage data; it simply links **telemetry to the right model attempt**.

On cancellation, final usage may be absent. Report `usage_state=UNAVAILABLE/PARTIAL` instead of `tokens=0`. A failed attempt may still incur provider cost.

## 10. Troubleshooting Map When Traces Break Across Schedulers

| Symptom | Hypothesis to Check | Evidence / Test |
| --- | --- | --- |
| Correlation marker in `deferContextual` is right, active observation in callback is null | Reactor Context has data, but ThreadLocal was not restored | Check accessors, automatic mode, and callback scope |
| After `publishOn`, child span becomes a root span | Active parent lost on the new thread | Compare parent–child links before/after scheduler switch |
| `subscribeOn` causes missing request span | ThreadLocal snapshot captured on the wrong thread | Trace entrypoint flow and `contextCapture/contextWrite` placement |
| Concurrent `flatMap` attaches spans to the wrong request | Shared state or mutable variable outside subscription | Run interleaved requests; use per-subscription keys and state |
| `doFinally` does not stop observation on client cancel | Stop attached only to `doOnComplete` or misplaced operator | Test explicit cancellation / HTTP disconnect |
| Trace breaks when calling async SDK | Executor/`CompletableFuture` lacks a bridge | Test context restore at the task boundary |
| Two identically named spans appear for one model call | Spring AI instrumentation and custom wrapper overlap | Inspect handlers, model attempt IDs, and boundaries |
| Parent span stopped before child span | Request and subscription lifecycles are not properly nested | Inspect start/stop timestamps of parent and child |
| `MDC` works on initial thread but is empty on worker | MDC is a separate ThreadLocal lacking an accessor | Test MDC propagation independently of Observation |
| Trace count spikes with `retry(2)` | Each attempt re-subscribes | Attach `request_id` and `attempt_number`; do not count attempts as requests |

### When the Trace ID Is Right, Yet Measurements Are Still Wrong

A trace can link spans properly while starting the observation too early (when assembling a cold `Flux`) or stopping too late. Latency will still be inflated or observations leaked. Always verify **lifecycle** independently of parent–child linkage.

Similarly, you can measure p95 stream duration accurately while failing to capture advisor context: sound operational metrics do not prove sound RAG groundedness.

## 11. Testing Reactor Context Across `publishOn` and `subscribeOn`

This test verifies **Reactor Context** across two schedulers only. It does not verify Micrometer active `Observation`; that requires a separate test with `ObservationRegistry` and a tracing handler.

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.atomic.AtomicBoolean;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class ReactorContextPropagationTest {

    @Test
    void contextIsReadableAcrossSchedulerSwitches() {
        AtomicBoolean firstWasRead = new AtomicBoolean();

        Mono<String> pipeline = Mono.deferContextual(ctx -> {
                String marker = ctx.get("marker");
                firstWasRead.set(true);
                return Mono.just(marker);
            })
            .publishOn(Schedulers.parallel())
            .flatMap(left -> Mono.deferContextual(ctx ->
                    Mono.just(left + "/" + ctx.get("marker"))))
            .subscribeOn(Schedulers.boundedElastic())
            .contextWrite(ctx -> ctx.put("marker", "request-42"));

        StepVerifier.create(pipeline)
                .expectNext("request-42/request-42")
                .verifyComplete();
        assertTrue(firstWasRead.get());
    }
}
```

This is a pure Reactor test; placing `contextWrite` at the end ensures upstream operators receive the marker. Moving `contextWrite` elsewhere can make the test fail even though schedulers work fine—that is a **Context flow direction bug**, not a scheduler bug.

## 12. Testing Per-Subscription Observation Start/Stop

The next test uses `ObservationRegistry.create()` with an `ObservationHandler` counting starts and stops. It verifies that completion, cancellation, and error **never leave dangling observations**, even when callbacks run on another scheduler, without calling a real provider.

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationHandler;
import io.micrometer.observation.ObservationRegistry;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class ReactorObservationBoundaryTest {

    @Test
    void completedStreamStartsAndStopsOneObservation() throws Exception {
        var started = new AtomicInteger();
        var stopped = new AtomicInteger();
        var latch = new CountDownLatch(1);

        ObservationRegistry registry =
                recordingRegistry(started, stopped, latch);
        Flux<String> stream = ReactorObservationBoundary
                .observeSubscription("test.model.stream",
                        () -> Flux.just("a", "b")
                                .publishOn(Schedulers.parallel()),
                        registry);

        // Before subscribing: observation has not started.
        assertEquals(0, started.get());
        StepVerifier.create(stream)
                .expectNext("a", "b")
                .verifyComplete();

        assertTrue(latch.await(1, TimeUnit.SECONDS));
        assertEquals(1, started.get());
        assertEquals(1, stopped.get());
    }

    @Test
    void cancelledStreamStillStops() throws Exception {
        var started = new AtomicInteger();
        var stopped = new AtomicInteger();
        var latch = new CountDownLatch(1);
        var registry = recordingRegistry(started, stopped, latch);

        Flux<String> stream = ReactorObservationBoundary
                .observeSubscription(
                        "test.model.stream", Flux::never, registry);

        StepVerifier.create(stream)
                .thenCancel()
                .verify();

        assertTrue(latch.await(1, TimeUnit.SECONDS));
        assertEquals(1, started.get());
        assertEquals(1, stopped.get());
    }

    @Test
    void failedStreamStillStops() throws Exception {
        var started = new AtomicInteger();
        var stopped = new AtomicInteger();
        var latch = new CountDownLatch(1);
        var registry = recordingRegistry(started, stopped, latch);

        Flux<String> stream = ReactorObservationBoundary
                .observeSubscription(
                        "test.model.stream",
                        () -> Flux.error(
                                new IllegalStateException("provider")),
                        registry);

        StepVerifier.create(stream)
                .expectError(IllegalStateException.class)
                .verify();

        assertTrue(latch.await(1, TimeUnit.SECONDS));
        assertEquals(1, started.get());
        assertEquals(1, stopped.get());
    }

    private static ObservationRegistry recordingRegistry(
            AtomicInteger started,
            AtomicInteger stopped,
            CountDownLatch stopLatch) {

        ObservationRegistry registry = ObservationRegistry.create();
        registry.observationConfig().observationHandler(
                new ObservationHandler<Observation.Context>() {
                    @Override
                    public boolean supportsContext(
                            Observation.Context context) {
                        return true;
                    }

                    @Override
                    public void onStart(Observation.Context context) {
                        started.incrementAndGet();
                    }

                    @Override
                    public void onStop(Observation.Context context) {
                        stopped.incrementAndGet();
                        stopLatch.countDown();
                    }
                });
        return registry;
    }
}
```

`doFinally` can run after the terminal signal is delivered downstream and `StepVerifier` finishes; `CountDownLatch` avoids races when inspecting the callback. This test **does not validate parent spans in a real tracing exporter**; it only verifies the boundary class's lifecycle.

### Testing Real Parent–Child Linkage

With a compatible Spring Boot/Micrometer Tracing setup and a test registry:

1. Start the request parent observation at the **exact entrypoint**.
2. Put the parent into Reactor Context or use the configured bridge.
3. Run a model stream with `publishOn/subscribeOn`.
4. Collect exported/test spans and assert the **child span belongs to the parent's trace with the right `parentSpanId`**.
5. Cancel the stream and assert the child span closes with no orphan spans.
6. Repeat with two interleaved requests; ensure request A never picks up request B's observation.

Seeing matching `trace_id` values in logs is not enough: the child span might not have been created, or it might share the trace ID with the wrong parent link.

## 13. Retry, Timeout, Cancellation, and Multiple Subscriptions

Attach observations at the **exact boundary you want to measure**, because Reactor operators can transform terminal signals:

```text
modelFlux -- [observation A] -- timeout -- retry -- [observation B] -- UI

Attempt A:
  timeout cancels upstream -> observation A may record CANCEL
  timeout emits TimeoutException -> downstream may receive ON_ERROR
  retry re-subscribes upstream -> a new attempt A

Request B:
  after attempts, UI may receive ON_COMPLETE or ON_ERROR
```

If you measure only `observation B`, you may see a completed request while missing earlier failed provider attempts. If you measure only A, you do not know whether the user-facing request ultimately succeeded.

### Additional Tests Worth Having

| Test Case | Expectation |
| --- | --- |
| Cold publisher with no subscriber | Observation never starts or stops |
| Two subscribers to a cold publisher | Two separate observations, potentially two model calls |
| `share()/cache()` | Distinguish one upstream subscription from multiple downstream subscribers |
| `Flux.never()` + cancel | `doFinally(CANCEL)` stops the observation |
| `timeout` outside observer | Upstream cancels while downstream may error |
| `retry(2)` | Multiple attempt observations, separate request-level outcome |
| `onErrorResume` | Provider error is not masked by fallback completion |
| `flatMap` handling concurrent requests | No cross-subscription mixing of parents/correlations |
| Multiple `publishOn` switches | Reactor Context stays intact; active observation matches config |
| External non-Reactor executor | Context restored properly in task and cleaned up on the same thread |

In Spring AI tool calling, each model call and tool call can also be a separate attempt; tool outputs serve as evidence only for model calls **after** the tool result enters messages. Never collapse evidence or token usage from all calls into a single model span when diagnosing issues.

## 14. Which Metrics and Traces Should Attach to an Observation?

A well-designed observation carries **low-cardinality labels**, while request-specific details live in access-controlled spans/logs/audits.

| Data | Appropriate Location | Caution |
| --- | --- | --- |
| `stage=vector_search/model_stream/tool` | Low-cardinality tag | Makes grouping latency by stage easy |
| `outcome=completed/error/cancelled` | Low-cardinality tag | Captures all three termination paths |
| `pipeline_version`, model group | Tag if values are bounded | Avoid creating thousands of series |
| `request_id`, `call_id`, `attempt_number` | Trace/audit correlation | Never use unique IDs as metric labels |
| `trace_id`, `span_id`, parent link | Tracing | Verify both linkage and start/stop |
| `retrieval_recall@K`, fact coverage | Labeled evaluation record | Specify K and source/chunk unit |
| `input/output tokens`, estimated cost | Per-attempt usage/billing record | Streaming cancellations may lack usage |
| `final_context_manifest_ref` | Audit store reference | Do not put raw documents into standard spans |
| `p50/p95 latency`, error/cancel rates | Metrics/dashboard | Split by outcome with sufficient sample size |

### A Hypothetical Trace

```text
trace_id = tr-stream-context-005
  http.request                request_id=req-005
    rag.pipeline              pipeline_version=v3
      vector.search           corpus_version=policy-v4
      rerank                  selected=4
      model.subscription      observation=app.ai.answer.content
        model.provider.call   attempt=1
        stream.first_content  elapsed_ms=220
        stream.terminal       outcome=cancelled
      evaluation              partial_claims=2, full_answer=N/A
```

These span names and fields are **illustrative application telemetry**, not a guarantee of what Spring AI emits by default across all versions. A trace showing `model.subscription` as a child of `rag.pipeline` is trustworthy only when the parent was propagated properly and verified in the tracing backend.

### Do Not Confuse Observation with Evaluation

A stream with proper parent–child traces and a completed outcome **does not mean the answer is right**. For RAG, continue verifying:

- Did candidate retrieval return the authoritative sources?
- Did the final prompt actually contain the passages proving the facts?
- Are claims in the answer grounded and factually accurate?
- Do citation links point to the exact supporting passages?
- Are tool calls linked to their corresponding model calls?

Observations help explain **why and where** quality regressed; they do not replace golden labels, rubrics, or content evaluation.

## 15. Diagnosing Regressions After Changing Schedulers or Upgrading

Example of two **hypothetical** Spring AI pipeline versions:

| Metric | Version A | Version B |
| --- | ---: | ---: |
| Complete parent–child traces | 98% | 64% |
| Stream observations properly stopped | 99.8% | 92% |
| p95 stream subscription duration (completed) | 2.1 s | 2.0 s |
| p95 retrieval + rerank duration | 360 ms | 350 ms |
| Model call errors linked to request trace | 97% | 58% |
| Grounded answer rate on completed | 0.90 | 0.89 |

Version B's duration looks slightly better, yet trace coverage and observation stop rate dropped sharply. You cannot be sure B runs better: failed observations may be missing from the sample, or context may be dropping across scheduler/executor switches.

### Investigation Procedure

1. Lock `dataset`, corpus, and prompt/model/pipeline versions where possible.
2. Identify what changed: added `publishOn`, `subscribeOn`, `flatMap`, executor, or upgraded Reactor/Micrometer/Spring Boot.
3. Compare counts of requests, subscriptions, attempts, observation starts/stops, and exported spans.
4. Run a Reactor Context marker test to confirm the carrier still holds data.
5. Run a Micrometer/Tracing test to verify **active Observation and parent links**, not just markers.
6. Inspect default/automatic context propagation mode, ThreadLocal accessors, scopes, and `contextCapture` placement.
7. Test error/cancel/retry paths instead of completed streams alone.
8. Re-compare latency/usage/cost and quality on requests with reliable telemetry; report missing-data rates.

If the issue occurs only when calling a tool SDK with its own executor, fixing the context bridge at that **executor boundary** is far more effective than adding `publishOn` arbitrarily at every step.

## 16. Security and Performance of Context Propagation

Carrying rich data in context introduces risks:

- **Data leakage:** Never put raw prompts, RAG sources, API keys, or personal data into baggage, span attributes, or metric tags.
- **Cardinality:** Never use `request_id`, `source_id`, or `trace_id` as metric labels.
- **Memory lifetime:** Avoid keeping large request payloads in Reactor Context on long-lived/hot publishers; carry only strictly needed references/IDs.
- **ThreadLocal leaks:** Accessors/scopes must restore previous values or clear cleanly at callback exit, especially on reused thread pools.
- **Overhead:** Automatic context propagation incurs capture/restore cost; benchmark under realistic load rather than enabling everything and assuming zero latency impact.
- **Multiple subscriptions:** A cold publisher subscribed twice can invoke the model twice, doubling tokens and cost; `share/cache` alters lifecycles and must be tested.
- **Sampling:** When tracing uses sampling, do not assume every missing span is a propagation bug; verify sampling policy and sampled request counts first.

If you need raw context text for groundedness evaluation, store it in an encrypted, access-controlled audit store with retention rules and reference it from the trace. Quality evaluation data can contain sensitive info even when metric labels are only IDs.

## 17. Practice Exercise: Isolating Broken Spans

A streaming RAG application is configured as follows:

```text
HTTP request on thread A
  HTTP observation is active
  service builds Flux<ChatResponse>
  .publishOn(Schedulers.parallel())
  .flatMap(... queries tool via external executor ...)
  .doFinally(... stops observation ...)
```

Operations observed:

| Case | Symptom | Observed Facts |
| --- | --- | --- |
| **A** | After `publishOn`, `deferContextual` still sees `requestMarker`, yet a synchronous library reading current observation sees null | Reactor Context holds the marker |
| **B** | `doFinally` closes a Scope opened on the HTTP thread | Scope closed on a different thread |
| **C** | Client cancels before the first chunk; observation never stops | Cleanup only uses `doOnComplete` |
| **D** | After adding `retry(2)`, 3 model spans appear for one request | Two attempts failed before the third succeeded |
| **E** | Retrieval trace is right, yet model span becomes a root span after using a `CompletableFuture` SDK | Execution moved to an executor outside Reactor |

**Questions:**

1. For A, distinguish carrying data in Reactor Context from restoring an active Observation. Which settings should you inspect?
2. For B, why is closing a Scope across threads risky? State an alternative.
3. For C, which hook should stop the observation on complete/error/cancel?
4. For D, how should attempts and cost be recorded so 3 spans are not mistaken for 3 user submissions?
5. For E, at which boundary should propagation be placed instead of assuming `publishOn` fixes it?
6. Name two independent checks needed to prove a request has both a valid trace **and** valid RAG content.
7. If `ReactorContextPropagationTest` PASSES while the tracing test FAILS, can you conclude Reactor Context was lost?

### Suggested Answers

1. The Reactor Context marker survived, so suspect the **bridge/ThreadLocal restoration**: check the observation `ThreadLocalAccessor`, Reactor/Micrometer context-propagation setup, mode, `contextCapture`, and where the library reads the current observation.
2. A Scope is bound to the current thread; opening on A and closing on B can corrupt or leak state. Use propagation that restores/cleans up per callback, or `try-with-resources` to open and close the Scope **within the same callback/thread**.
3. Use `doFinally(signal)` at the **exact boundary** to record complete/error/cancel and stop; use `doOnError` if exception details are needed.
4. One request had three **model attempts**; record shared `request_id`, distinct `call_id/attempt_number`, per-attempt usage/cost where available, and one request-level outcome. Never sum cumulative snapshots within the same attempt.
5. At the boundary where **tasks are submitted to the external executor** and when callbacks return; pass explicit context/references or capture/restore ThreadLocals via Micrometer Context Propagation.
6. (i) A tracing test verifying **trace ID, `parentSpanId`, and properly closed spans** across schedulers. (ii) A RAG evaluation checking gold facts, **final prompt evidence**, grounded claims, and citation support—never treating span existence as proof of answer correctness.
7. No. The passing test proves the **Reactor Context carrier** held the marker; the failing tracing test could be caused by accessors/active scope, parent observation lifecycle, sampling, exporter, or instrumentation. Inspect the exact failing boundary.

## Takeaways

- **Reactor Context differs from ThreadLocal:** `contextWrite/deferContextual` carries data with the subscriber; an active Micrometer Observation requires the right scope/bridge.
- **Switching schedulers does not drop Reactor Context**, yet `ThreadLocal` or MDC may no longer be active in the new callback without propagation.
- **Observations have their own lifecycle:** start per subscription, record errors on failure, stop in `doFinally` for complete/error/cancel; never keep a Scope open across threads.
- **Attach parent explicitly or configure version-compatible Context Propagation:** do not assume a request ID string or `Hooks.enableAutomaticContextPropagation()` automatically fixes every boundary.
- **Test both layers independently:** Reactor Context markers across schedulers and Micrometer Tracing parent–child spans in integration tests, including cancel/retry/tool executors.
- **Pair observability with quality:** link traces, metrics, tokens/cost, and latency to RAG provenance, final context, groundedness, citations, and prompt/model/pipeline versions.

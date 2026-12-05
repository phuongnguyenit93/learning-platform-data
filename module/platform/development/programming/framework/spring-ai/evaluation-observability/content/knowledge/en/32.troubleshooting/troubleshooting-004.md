# Traces Split When Switching Threads, Using Executors, or Streaming SDKs

> **Chapter:** Troubleshooting  
> **Module:** SPRING_AI_EVALUATION_OBSERVABILITY — evaluating Spring AI application quality with datasets, relevance criteria, fact checking, and RAG or tool-calling flow testing; while measuring metrics, traces, cost, and latency to detect regression causes across prompt, model, and pipeline versions.

## Learning Objectives

After this lesson, you will be able to:

1. Explain why trace context is tied to execution context and can be lost when code switches threads.
2. Distinguish Reactor Context, ThreadLocal, Observation scope, and distributed trace context.
3. Configure Micrometer Context Propagation and Spring `TaskDecorator` for executors.
4. Propagate context across `CompletableFuture`, `@Async`, Reactor, and SDK callbacks/streaming.
5. Manage Observation/span lifecycles according to the actual completion time of asynchronous tasks.
6. Diagnose changing Trace IDs, child spans becoming root spans, or missing spans in streaming branches.
7. Write tests to verify Trace ID, parent span, error, completion, and cancellation across asynchronous boundaries.

## 1. Symptom: One Request Turns Into Multiple Traces

A RAG API receives a question, calls embedding, queries VectorStore, and streams the answer. In the trace backend, operators see:

- The HTTP request has trace A.
- The VectorStore retrieval span has trace B.
- Model streaming callbacks appear as trace C or have no trace.
- Some chunks have spans while others do not.
- The root span finishes before the stream completes.
- Traces are only partially active after using `CompletableFuture` or `@Async`.

These symptoms typically occur when execution moves to another thread, an SDK invokes callbacks on an internal thread, or a reactive publisher emits signals after the method creating the publisher has already returned.

The root cause is usually context propagation or an Observation lifecycle mismatched with the task lifecycle.

**Trace context does not automatically follow across threads.** Many tracing integrations store the current span in `ThreadLocal`; when code runs on another thread, the new thread's `ThreadLocal` may be empty or hold a different context.

### 1.1. Where the Path Can Break

~~~mermaid
flowchart TD
  A["HTTP request: Trace A"] --> B["RAG service / Observation"]
  B --> C["Thread T1"]
  C --> D["Submit task"]
  D --> E["Executor thread T2"]
  E --> F{"Context restored?"}
  F -->|Yes| G["Child span in Trace A"]
  F -->|No| H["New root / no parent"]
  G --> I["VectorStore / Embedding"]
  H --> I
  B --> J["SDK streaming call"]
  J --> K["SDK callback thread T3"]
  K --> L{"Snapshot / Reactor context?"}
  L -->|Yes| M["Callback stays in Trace A"]
  L -->|No| N["Detached callback"]
  M --> O["Chunk / completion"]
  N --> O
~~~

If context is propagated properly, spans created on threads T2/T3 keep the same Trace ID and proper parent relationship. If context is lost, the tracing library may create a new root span or only write logs without a parent span.

### 1.2. Identifying Signs

| Sign | Likely Area to Check |
|---|---|
| Trace ID changes right after executor submit | Context not captured/restored at the executor |
| Child span has the right Trace ID, yet lacks the expected parent | Parent scope closed, span created at the wrong time, or using link instead of parent |
| Spans lost only inside `CompletableFuture` | Using common pool or an async stage without an instrumented executor |
| `@Async` splits traces | `@Async` executor lacks `TaskDecorator`/context propagation |
| Reactor switches threads, yet trace stays continuous in some operators | Reactor Context is preserved, but ThreadLocal accessor or automatic propagation may be missing |
| Spring AI stream has root span, missing chunk callbacks | SDK callback runs outside context or span ended too early |
| Root span finishes immediately upon returning `Flux`/`CompletableFuture` | Using synchronous Observation around creating the publisher/future |
| Callback error is not attached to the original trace | Error handler runs on another thread or context snapshot is unused |

## 2. Understanding the Types of Context Properly

### 2.1. `ThreadLocal`

`ThreadLocal` stores a separate value per thread. It is useful for synchronous code because the current observation/span can be accessed from the current thread.

However, `ThreadLocal` is not a mechanism for passing data across threads:

~~~text
Thread T1:
  currentTrace = Trace A
  executor.submit(task)

Thread T2:
  currentTrace = null
~~~

Thread pools make the problem harder to spot: threads are reused, so if context is not restored/cleared properly, a task can see stale context from a previous task. Context propagation must both restore the right context and clean up state after the callback finishes.

### 2.2. `Observation` and `Observation.Scope`

An `Observation` describes an operation. When a scope is opened, the `Observation` becomes the current context on the current thread:

~~~java
Observation observation =
        Observation.createNotStarted("app.rag.retrieve", registry);

observation.start();
try (Observation.Scope scope = observation.openScope()) {
    // Synchronous code running within the observation scope.
    retrieve();
}
finally {
    observation.stop();
}
~~~

A scope is bound to the thread that opens it. Never open a scope on T1 and close that scope on T2. Never keep a scope open while waiting for callbacks or across async boundaries without a proper context propagation mechanism.

An `Observation` can outlive a single scope block: an operation can start, close the scope on the initiating thread, and later callbacks can reopen the captured context when handling signals. Starting/stopping the `Observation` must match the actual lifecycle of the operation.

### 2.3. Reactor Context

Reactor Context is an immutable context attached to a reactive subscription, not `ThreadLocal`. It can persist as a publisher switches across schedulers/threads.

A pipeline may retain Reactor Context while legacy library code that only reads `ThreadLocal` still fails to see the context without a bridge. Micrometer Context Propagation provides accessors to capture/restore values between `ThreadLocal` and Reactor Context.

### 2.4. Distributed Trace Context

When a request travels over HTTP/gRPC or a message broker to another process, context must be injected/extracted via a carrier, such as W3C Trace Context with `traceparent`/`tracestate`. Passing `ThreadLocal` inside one process does not replace distributed propagation across services.

Do not pass a Trace ID string manually as a business attribute and treat that as full tracing. You must preserve Trace ID, Span ID, sampled flag, and parent/span relationships through a standard propagator.

## 3. Crucial Rules for Asynchronous Tasks

There are two common mistakes when wrapping async code with `Observation`.

### 3.1. Do Not Use Synchronous `Observation` Around Creating a `Future`

Incorrect lifecycle example:

~~~java
return observation.observe(() ->
        CompletableFuture.supplyAsync(this::retrieve, executor));
~~~

`Observation.observe()` finishes as soon as the lambda returns the `CompletableFuture` object. The `retrieve` work may not have started or completed yet. As a result, the parent span closes prematurely while child work runs outside the scope.

The right approach is to use an executor with context propagation and manage the Observation/span around `Future` completion, or use framework-supported reactive/async instrumentation. Do not conclude that merely adding a `TaskDecorator` automatically extends the lifecycle of every `Observation`; the decorator propagates context to the task, while your code must still manage start/stop at the right moments.

### 3.2. Do Not Keep `Observation.Scope` Open on the Initiating Thread

Incorrect example:

~~~java
Observation.Scope scope = observation.openScope();
executor.execute(() -> {
    try {
        retrieve();
    }
    finally {
        scope.close(); // Scope was opened on a different thread.
    }
});
~~~

A scope must be opened/closed on the same thread. Use a context snapshot or `TaskDecorator` so the callback restores scope on the execution thread; never transfer a `Scope` object across threads.

### 3.3. Managing Three Distinct Milestones

| Milestone | Meaning |
|---|---|
| Submit | Task is submitted to the executor/SDK |
| Execute | Task starts on the execution thread |
| Terminal | Task completes, errors, or is cancelled |

A parent `Observation` typically needs to span the entire operation per application semantics. Child `Observation`s must open on the execution thread. If a task is rejected before running, handle submit/rejection errors; if a task is cancelled, end the lifecycle according to your chosen convention.

## 4. Propagating Context Across Executors with Spring `TaskDecorator`

With Spring Framework supporting Micrometer Context Propagation, you can use `ContextPropagatingTaskDecorator` for Spring-managed executors.

### 4.1. Configuring `ThreadPoolTaskExecutor`

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class RagAsyncConfiguration {
    @Bean("ragExecutor")
    ThreadPoolTaskExecutor ragExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("rag-worker-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator());
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        return executor;
    }
}
~~~

`TaskDecorator` captures/restores context via the Micrometer Context Propagation mechanism integrated by Spring. This class is available in Spring Framework versions aligned with modern Spring Boot ecosystems; check your actual Spring Framework/Spring Boot version and `context-propagation` dependency.

Do not create unbounded executors. Core/max sizes, queue capacity, and shutdown policies must fit load; oversized queues cause long request waits and higher memory usage.

### 4.2. Using an Explicit Executor in `CompletableFuture`

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.core.task.TaskExecutor;
import org.springframework.stereotype.Service;

@Service
class AsyncRetrievalService {
    private final TaskExecutor ragExecutor;

    AsyncRetrievalService(
            @Qualifier("ragExecutor") TaskExecutor ragExecutor) {
        this.ragExecutor = ragExecutor;
    }

    CompletableFuture<RetrievalResult> retrieveAsync(String question) {
        return CompletableFuture.supplyAsync(
                () -> retrieveSynchronously(question),
                ragExecutor);
    }

    private RetrievalResult retrieveSynchronously(String question) {
        // Call EmbeddingModel / VectorStore synchronously.
        return new RetrievalResult(List.of());
    }
}
~~~

This snippet illustrates an executor configured with a `TaskDecorator`. In a real application, you need to define `RetrievalResult`.

Key points:

- Always pass the configured executor into `supplyAsync`/`thenApplyAsync`/`thenComposeAsync`.
- Avoid overloads without an executor because they default to `ForkJoinPool.commonPool()`.
- Each async stage can run on a different thread; stages using `*Async` variants need an appropriate executor.
- Non-async stages often run on the thread completing the previous stage; do not rely on that to assume a fixed thread.
- `TaskDecorator` only applies to tasks routed through the decorated executor.

### 4.3. Using `@Async`

~~~java
import java.util.List;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class AsyncVectorStoreService {
    @Async("ragExecutor")
    public CompletableFuture<RetrievalResult> retrieve(String question) {
        return CompletableFuture.completedFuture(
                performRetrieval(question));
    }

    private RetrievalResult performRetrieval(String question) {
        return new RetrievalResult(List.of());
    }
}
~~~

The application must enable async support according to the corresponding Spring configuration. Methods must be invoked through a Spring proxy to be intercepted by `@Async`; self-invocation within the same bean bypasses the proxy. The `ragExecutor` must be the executor configured with `TaskDecorator`.

### 4.4. Mistakes When Using `TaskDecorator`

- Attaching the decorator to a different executor than the one actually used.
- Code still calling `commonPool`.
- Custom executor created outside Spring without the decorator.
- Context accessors not registered or Micrometer `context-propagation` dependency missing.
- Task submitted before the `Observation` scope opens.
- Scope closed before context is captured.
- Callback spawns another thread after the executor; that new thread needs its own propagation mechanism.

## 5. Micrometer Context Propagation API

When Spring `TaskDecorator` cannot be used or an SDK has its own callbacks, you can capture context and wrap tasks with Micrometer Context Propagation.

### 5.1. Capture and Restore

Illustrative example:

~~~java
import java.util.concurrent.Executor;
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

public final class ContextAwareSubmitter {
    private final ContextSnapshotFactory snapshots =
            ContextSnapshotFactory.builder()
                    .contextRegistry(ContextRegistry.getInstance())
                    .build();

    public void submit(Executor executor, Runnable task) {
        ContextSnapshot snapshot = snapshots.captureAll();
        executor.execute(snapshot.wrap(task));
    }
}
~~~

Capture must occur while the source context is still current on the calling thread. `snapshot.wrap(task)` creates a task that restores context when running and cleans up context per library contract. APIs and accessor registration may vary by Micrometer Context Propagation version; check the Javadoc/dependency in use.

### 5.2. Capture Only Necessary Context

Context may include observation, tracing, security, or request data. Do not propagate all `ThreadLocal`s indiscriminately:

- Register accessors only for contexts with a clear purpose.
- Do not put raw prompts, documents, or credentials into baggage.
- Do not use a `ThreadLocal` holding a mutable request object across parallel tasks.
- Do not retain a `ContextSnapshot` longer than its needed lifecycle.
- Ensure context is restored and cleaned up on task success, error, or cancellation.

### 5.3. Do Not Copy Trace ID Manually

The following does not replace context propagation:

~~~java
executor.execute(() -> {
    log.info("traceId={}", capturedTraceId);
    retrieve();
});
~~~

Logs may print the right Trace ID, yet `retrieve()` still has no current span/parent context. As a result, the trace backend still splits the trace. Use a propagator/snapshot to restore the real trace context, not just attach an ID to logs.

## 6. Reactor and Spring AI Streaming

Reactor handles asynchrony via subscriptions and Reactor Context. Pipelines can switch threads via `publishOn`/`subscribeOn` while keeping Reactor Context, yet `ThreadLocal`-based instrumentation requires a proper bridge.

### 6.1. Reactor Context Differs from `ThreadLocal`

~~~mermaid
flowchart TD
  A["Subscriber / request"] --> B["Reactor Context"]
  B --> C["map / flatMap"]
  C --> D["publishOn scheduler"]
  D --> E["Worker thread changes"]
  E --> F["Context restored for operator"]
  F --> G["Micrometer / tracing instrumentation"]
~~~

Reactor Context travels with the subscription. `ThreadLocal` belongs only to a thread. An operator can run on another thread and still access Reactor Context; code reading only `ThreadLocal` needs a context propagation bridge to see the current observation/span.

### 6.2. Automatic Context Propagation

In supported Reactor/Micrometer versions, automatic context propagation can be enabled:

~~~java
import jakarta.annotation.PostConstruct;
import org.springframework.context.annotation.Configuration;
import reactor.core.publisher.Hooks;

@Configuration
class ReactorContextConfiguration {
    @PostConstruct
    void enableContextPropagation() {
        Hooks.enableAutomaticContextPropagation();
    }
}
~~~

This is a global Reactor hook within the JVM and must be enabled early before creating subscriptions that need propagation. Check your Reactor version, Micrometer Context Propagation, and framework auto-configuration; if Spring Boot already configures this mode, do not add the hook redundantly without checking.

Automatic propagation can add operator overhead. Benchmark performance and only use with versions verified to be compatible.

### 6.3. Spring AI `ChatClient` Streaming

Content streaming example:

~~~java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.scheduler.Scheduler;

@Service
class StreamingAnswerService {
    private final ChatClient chatClient;
    private final Scheduler ragScheduler;

    StreamingAnswerService(ChatClient chatClient, Scheduler ragScheduler) {
        this.chatClient = chatClient;
        this.ragScheduler = ragScheduler;
    }

    Flux<String> answerStream(String question) {
        return chatClient.prompt()
                .user(question)
                .stream()
                .content()
                .publishOn(ragScheduler)
                .doOnNext(this::processChunk)
                .doOnError(this::recordSafeFailure)
                .doFinally(signal -> recordTerminalSignal(signal.name()));
    }

    private void processChunk(String chunk) {
        // Process chunk per policy; avoid logging sensitive content.
    }

    private void recordSafeFailure(Throwable error) {
        // Record error category; do not log raw prompt/response.
    }

    private void recordTerminalSignal(String signal) {
        // Record complete/error/cancel using bounded values.
    }
}
~~~

This example assumes the `ChatClient` streaming API returns `Flux` and the application has configured `ChatClient`/`Scheduler`. Spring AI may instrument `ChatClient`/`ChatModel` automatically depending on version. Context propagation across `publishOn` requires compatible Reactor/Micrometer integration.

**Return the `Flux` to the web layer/subscriber instead of calling `subscribe()` inside the service.** When a service subscribes itself, it detaches the lifecycle from the caller, complicating cancellation, error propagation, and trace parent relationships.

### 6.4. Do Not End the Span Immediately Upon Creating the `Flux`

A `Flux` describes a publisher; work may only run upon subscription and continue emitting signals afterward. Wrapping `Flux` creation in synchronous `Observation.observe()` may stop the `Observation` as soon as the publisher is returned.

Prefer framework reactive-aware instrumentation. If a custom `Observation` is needed for a stream, tie its lifecycle to subscription and terminal signals:

- Start when subscription begins.
- Propagate context across operators.
- Record errors if the stream errors.
- Stop on complete, error, or cancel.
- Guarantee stop runs exactly once.

Do not hold an `Observation.Scope` open on one thread for the duration of a stream; streams can execute across multiple threads and run for a long time.

### 6.5. `subscribeOn` and `publishOn`

| Operator | Impact |
|---|---|
| `subscribeOn(scheduler)` | Shifts where subscription/source executes |
| `publishOn(scheduler)` | Shifts where downstream operators process signals |
| `flatMap(async publisher)` | Can run multiple branches concurrently |
| `parallel`/`runOn` | Distributes processing across multiple workers |

When adding schedulers/operators, inspect Trace IDs before and after boundaries. Do not assume a single thread processes the entire stream.

## 7. SDK Streaming Callbacks Running on Internal Threads

Some model/provider SDKs do not return a `Flux` directly. Instead, an SDK may accept callbacks:

- `onChunk` when a token/chunk arrives.
- `onError` when the stream errors.
- `onComplete` when finished.
- `onCancel` when the caller cancels or the connection closes.

The SDK may invoke these callbacks on threads managed by the SDK itself. The original request context is not automatically present on those threads.

### 7.1. Capture Context Before Registering Callbacks

Conceptual example with Micrometer Context Propagation:

~~~java
ContextSnapshot snapshot = snapshotFactory.captureAll();

Consumer<Chunk> onChunk = chunk ->
        snapshot.wrap(() -> processChunk(chunk)).run();

Consumer<Throwable> onError = error ->
        snapshot.wrap(() -> recordSafeFailure(error)).run();

Runnable onComplete = snapshot.wrap(this::finishStream);

vendorSdk.startStream(request, onChunk, onError, onComplete);
~~~

This is an illustrative adapter pattern; callback types and `startStream` signatures depend on the actual SDK. Capture the snapshot while the parent Observation/trace context is still current. Each callback is wrapped to restore context on the thread the SDK uses.

### 7.2. Stream Lifecycle

If creating a dedicated parent `Observation` for an SDK stream, you must:

1. Create and start the `Observation` before starting the SDK stream.
2. Open scope on the initiating thread to capture the right parent context.
3. Capture `ContextSnapshot` before invoking the SDK.
4. Wrap chunk/error/complete/cancel callbacks with the snapshot.
5. Record errors/status per policy without putting sensitive exception messages into spans.
6. Stop the `Observation` exactly once in the terminal callback.
7. Handle the case where the SDK rejects the request synchronously before the stream starts.
8. Handle timeouts/cancellation so the `Observation` never hangs indefinitely.

If callbacks can execute concurrently, synchronize state updates and ensure terminal events end the span only once. An `AtomicBoolean` or a proper state machine can be used.

### 7.3. Safe Lifecycle Pseudocode

~~~java
Observation streamObservation =
        Observation.createNotStarted("app.model.stream", registry);

streamObservation.start();

try (Observation.Scope scope = streamObservation.openScope()) {
    ContextSnapshot callbackContext = snapshotFactory.captureAll();
    AtomicBoolean terminated = new AtomicBoolean();

    vendorSdk.startStream(
        request,
        chunk -> callbackContext.wrap(() -> {
            if (!terminated.get()) {
                processChunk(chunk);
            }
        }).run(),
        error -> callbackContext.wrap(() -> {
            if (terminated.compareAndSet(false, true)) {
                streamObservation.lowCardinalityKeyValue(
                        "outcome", "error");
                streamObservation.stop();
            }
            recordSafeFailure(error);
        }).run(),
        () -> callbackContext.wrap(() -> {
            if (terminated.compareAndSet(false, true)) {
                streamObservation.lowCardinalityKeyValue(
                        "outcome", "success");
                streamObservation.stop();
            }
        }).run()
    );
}
catch (RuntimeException startFailure) {
    // End Observation if SDK rejects the request before terminal callback.
    streamObservation.lowCardinalityKeyValue(
            "outcome", "start_error");
    streamObservation.stop();
    throw startFailure;
}
~~~

This is pseudocode to explain lifecycle management; replace callback APIs and state handling with your actual SDK. In production, terminal state must be shared across start/error/complete/cancel. An SDK may invoke callbacks synchronously inside `startStream`, run callbacks concurrently, or fire multiple terminal signals; guard against duplicate stops and handle cancellation per the SDK contract.

### 7.4. Cancellation Is Not Success

Streaming can be cancelled when:

- The user closes the connection.
- The client times out.
- The server cancels the subscription.
- The model SDK is cancelled.
- Backpressure or downstream consumer stops requesting.

If cancellation is ignored, a span may hang until timeout or stop as `success` even though the stream did not complete. Define bounded outcomes such as `success`/`error`/`cancelled` and ensure terminal callbacks/cancel handlers are wired to the `Observation` lifecycle.

## 8. Message Queues and Time-Decoupled Tasks

Not every async task should keep a parent span open until the worker completes.

For example, a RAG request enqueues an indexing job that runs minutes or hours later. In that case:

- The request trace can finish once the job is enqueued.
- The worker processes the job at a later time.
- A long-lived parent-child relationship may not fit tracing backend retention/timeouts.

In this case, inject trace context into message metadata using a standard propagator. When the consumer receives the message, it can start a new consumer span and use a span link to the producer context when semantics represent decoupled/asynchronous work. W3C trace context should not be stuffed into raw business payloads.

### 8.1. Parent-Child or Span Link?

| Scenario | Typically Appropriate Relationship |
|---|---|
| Short task submitted inside the request as part of handling the request | Child span with propagated parent context |
| Message processed independently much later | New consumer span with a link to producer context |
| Batch aggregating messages from many traces | Batch span linking to multiple producer contexts |
| Scheduled job not originating from a specific request | New root span with safe job identity |

Span links are a capability of the tracing API/SDK; how they are expressed through Micrometer Observation depends on the bridge and version. If links are needed, use a supported tracing implementation API rather than assigning a misleading parent.

## 9. Diagnosing by Trace ID, Parent ID, and Thread

### 9.1. Checking Before/After Boundaries

Create a fixture request and observe:

| Checkpoint | Fields to Compare |
|---|---|
| HTTP entry | Trace ID, Span ID |
| Before submit | Current Trace ID, Current Span ID |
| Executor task start | Trace ID, Parent Span ID |
| VectorStore call | Trace ID, Span ID, Parent Span |
| Streaming callback | Trace ID, Parent Span, callback thread |
| Terminal signal | Trace ID, span status, duration |

Do not log raw prompts or documents. You may log opaque trace references, operation names, and thread names in a controlled environment.

### 9.2. Using W3C `traceparent` at Service Boundaries

The header has the general form:

~~~text
traceparent: 00-<trace-id>-<parent-id>-<trace-flags>
~~~

Trace ID and Parent ID must be injected/extracted by the propagator. Do not build header strings manually via string manipulation when HTTP client/server tracing instrumentation already exists.

If the downstream Trace ID differs, check:

- Was the header sent?
- Did a reverse proxy strip the header?
- Do client/server propagators agree on W3C/B3?
- Did downstream receive and extract the context?
- Did a sampler or instrumentation intentionally start a new root?

### 9.3. Thread Names Are Only a Clue

Thread names show that code switched executors, but they do not prove context was lost. A trace can remain continuous across thread switches if propagation works; context can be lost even when the thread name stays the same if a scope was closed too early.

## 10. Lifecycle Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Scope opened on T1, closed on T2 | Context corruption or invalid close | Open/close scope on the same thread |
| Using `commonPool` without propagation | Child span becomes root/loses parent | Pass an executor with `TaskDecorator` |
| Capturing snapshot after parent scope closed | Snapshot lacks parent context | Capture while source context is still current |
| Wrapping `Future` creation in `Observation.observe()` | Span ends too early | Stop on `Future` completion/error/cancel |
| Wrapping `Flux` creation in `Observation.observe()` | Span ends before subscription | Use reactive-aware instrumentation/lifecycle |
| SDK callback runs on its own thread | Cannot see current span | Wrap callback with `ContextSnapshot` |
| Ignoring cancel | Span hangs or gets wrong status | Connect cancellation to terminal lifecycle |
| Terminal callback executes twice | Duplicate stop/outcome recorded | State machine/`AtomicBoolean` |
| Using Trace ID as a metric tag | Cardinality explosion | Use Trace ID only for trace/log correlation |
| Long-delayed async message forced as child | Unreasonably stretched parent trace | Consider consumer span and span link |

## 11. Testing Context Propagation

Tests must prove trace relationships, not merely that a `Runnable` executed.

### 11.1. Test Matrix

| Test Case | Expectation |
|---|---|
| Synchronous on same thread | Child span has same Trace ID and right parent |
| `ThreadPoolTaskExecutor` with `TaskDecorator` | Task sees parent context |
| `CompletableFuture` with explicit executor | Async stage preserves trace context |
| `CompletableFuture` `commonPool` | Test can detect lost context if uninstrumented |
| `@Async` with `ragExecutor` | Method runs async while trace stays connected |
| Reactor `publishOn` | Reactor Context and tracing context restored |
| Spring AI `ChatClient` stream | Span covers subscription/terminal lifecycle |
| SDK callback thread | Chunk/error/complete belong to the right trace |
| Cancellation | Observation ends once with `cancelled` outcome |
| Error callback | Error span attaches to right trace without leaking messages |
| Message consumer | Parent or span link matches semantics |

### 11.2. Required Assertions

- Root and child share the same Trace ID when parent-child relationship is expected.
- Child span has Parent Span ID pointing to the parent span.
- Child span does not accidentally become a root span.
- Span ends after the terminal signal, not immediately on submit.
- Errors and cancellations are represented accurately.
- No duplicate terminal stops occur.
- No raw prompts, documents, tokens, or user data leak into attributes.
- Context from a previous request does not leak to the next task on a thread pool thread.

### 11.3. Integration Testing with an In-Memory Exporter

A practical tracing test can use the OpenTelemetry SDK testing exporter or a test Collector:

1. Initialize the tracing bridge and test SDK/exporter.
2. Configure the sampler to keep traces during tests.
3. Send a fixture request through the RAG endpoint.
4. Run retrieval on the executor and model streaming via callback/`Flux`.
5. Wait for the terminal signal and flush the exporter.
6. Collect spans from the in-memory exporter.
7. Locate root and child spans by Trace ID.
8. Assert Parent Span ID, span names, and end timestamps.
9. Repeat with error and cancellation cases.
10. Verify context does not leak across two consecutive requests running on the same worker thread.

The in-memory exporter API depends on the OpenTelemetry SDK testing version. Keep the artifact/version in `test` scope and never ship test exporters to production.

## 12. Runbook When Traces Split

1. **Create a fixture:** a RAG request with a random trace reference and synthetic data.
2. **Confirm the root:** locate the root span at HTTP entry and record Trace ID/Span ID.
3. **Mark boundaries:** before submit, after executor start, before VectorStore, before stream, inside callbacks, and at terminal signal.
4. **Check executors:** identify the actual thread pool, `TaskDecorator`, and whether any stages fall back to `commonPool`.
5. **Check source context:** confirm whether the snapshot was captured while the parent scope was still current.
6. **Check async lifecycle:** verify the Observation is not stopped right when the `Future`/`Flux` is created.
7. **Check Reactor:** distinguish Reactor Context from `ThreadLocal`; verify automatic propagation/hooks per version.
8. **Check SDK callbacks:** identify which thread callbacks run on, whether snapshots wrap them, and whether terminal/cancel signals are wired.
9. **Check distributed boundaries:** verify W3C/B3 headers are injected/extracted.
10. **Check span relationships:** same Trace ID? Parent ID? For decoupled tasks, is a span link needed?
11. **Check errors and cleanup:** callback error/cancel, rejection, timeout, duplicate completion, and context cleanup.
12. **Add regression tests:** cover sync, executor, reactive, stream callbacks, cancellation, and thread reuse.

### 12.1. Quick Diagnosis by Symptom

| Symptom | Starting Point |
|---|---|
| Trace ID changes right upon entering executor | `TaskDecorator`/context snapshot |
| Trace ID right, root finishes too early | `Future`/`Flux` lifecycle |
| Trace lost only after `publishOn` | Reactor Context/`ThreadLocal` bridge |
| Trace lost only in model stream callbacks | SDK callback context snapshot |
| Trace connected, callback lacks expected parent | `Observation` scope at callback time |
| Callback traced, stream missing terminal span | Completion/error/cancel lifecycle |
| Second request inherits first request's context | `ThreadLocal`/context snapshot cleanup |
| Message consumer creates a new trace | Propagator/message metadata and span links |

## 13. Security and Performance

Context propagation can carry more than just a Trace ID:

- Security context.
- Request metadata.
- Baggage.
- Tenant/user identifiers.
- Observation attributes.

Propagate only permitted data. Never store prompts, retrieved documents, credentials, or tokens in `ThreadLocal`/baggage for "easy debugging."

Snapshots and tracing scopes also carry overhead. You should:

- Use executors with bounded concurrency/queues.
- Avoid capturing unnecessary full contexts.
- Avoid creating a span for every token/chunk if counts are large; use events/aggregates or operation-level spans.
- Avoid logging payloads on every callback.
- Ensure cancellation frees resources.
- Benchmark overhead when enabling automatic Reactor context propagation.

## 14. Common Mistakes

1. **Assuming `ThreadLocal` automatically follows executors.** Thread pools use different threads and reuse threads.
2. **Passing only a Trace ID variable.** That fails to restore the current span or parent relationship.
3. **Using `CompletableFuture` `commonPool`.** The default executor may not be configured with propagation.
4. **Wrapping a `Future` in synchronous `Observation.observe()`.** The span may finish before the `Future` completes.
5. **Wrapping `Flux` creation in synchronous `Observation`.** The publisher may run after the scope has closed.
6. **Keeping `Observation.Scope` open across a thread switch.** Scopes must be opened/closed on the same thread.
7. **Capturing a snapshot after leaving the parent scope.** The snapshot no longer holds the desired parent context.
8. **Assuming Reactor Context is `ThreadLocal`.** They have different semantics and propagation mechanisms.
9. **Calling `subscribe()` inside a service and returning `void`.** Lifecycle/cancellation become detached from the caller.
10. **Ignoring error/complete/cancel callbacks.** Spans may hang or stop with the wrong status.
11. **Failing to guard terminal callbacks from running twice.** Leads to duplicate stops/outcomes.
12. **Creating a child span for an independent job running hours later.** A consumer span/link may be more appropriate.
13. **Failing to test thread reuse.** Stale context can leak into subsequent requests.
14. **Creating unbounded per-chunk/per-token spans.** Trace payloads and storage grow rapidly.
15. **Putting sensitive baggage into context.** Data can spread across many services.

## 15. Self-Practice Exercise

**Scenario:** A Spring AI application answers RAG queries via streaming. When running synchronously, traces include `ChatClient`, `EmbeddingModel`, and `VectorStore` spans. After moving retrieval to `CompletableFuture` and processing streams on a dedicated scheduler, traces split into multiple Trace IDs.

Tasks:

1. Record Trace ID and Parent Span ID at HTTP entry.
2. Inspect the actual executor used by `CompletableFuture`; remove `commonPool` from paths needing propagation.
3. Configure `ThreadPoolTaskExecutor` with `ContextPropagatingTaskDecorator`.
4. Add a test proving the async stage keeps the same Trace ID and parent relationship.
5. Enable Reactor automatic context propagation in the test environment if supported by your version.
6. Test `publishOn`/`subscribeOn` and verify context before/after the scheduler.
7. Return `Flux` from the service instead of subscribing internally.
8. Create an SDK callback fixture emitting chunks, errors, completion, and cancellation on another thread.
9. Capture `ContextSnapshot` while the parent scope is current and wrap callbacks.
10. Ensure the stream `Observation` stops on terminal events rather than when `Future`/`Flux` is created.
11. Run two consecutive requests on the same worker thread to detect context leaks.
12. If using a message queue, decide between parent-child and span links based on processing delay.
13. Verify trace payloads contain no raw prompts/documents/tokens.
14. Write integration tests with an in-memory exporter for sync, executor, Reactor, and callbacks.

**Self-Check Questions:**

- Why does `ThreadLocal` not automatically transfer to executor threads?
- How does `Observation.Scope` differ from the `Observation` lifecycle?
- Why cannot a `Scope` be transferred from the submitting thread to the execution thread?
- What does `TaskDecorator` do, and what are its limitations?
- Why can `CompletableFuture` without an explicit executor split traces?
- How does Reactor Context differ from `ThreadLocal`?
- Why can `Observation.observe()` around `Flux` creation finish too early?
- How must SDK callbacks running on internal threads be handled?
- When should you use a span link instead of keeping a parent span open?
- Which assertions prove context does not leak between two requests?

## 16. Deployment Checklist

- [ ] Every thread switch, executor, Reactor scheduler, and SDK callback boundary is identified.
- [ ] `ThreadLocal`, `Observation` scope, Reactor Context, and distributed trace context are clearly distinguished.
- [ ] `Observation.Scope` is never transferred across threads.
- [ ] Context is captured while the parent scope is still current.
- [ ] Executors use an appropriate `TaskDecorator` or `ContextSnapshot`.
- [ ] `CompletableFuture` and `@Async` use propagation-configured executors.
- [ ] Critical traced paths do not rely on uninstrumented `commonPool`.
- [ ] Reactor Context Propagation is configured per version and tested across `publishOn`/`subscribeOn`.
- [ ] Spring AI streaming holds lifecycle until complete/error/cancel.
- [ ] SDK callbacks are wrapped with context snapshots when running on dedicated threads.
- [ ] Terminal callbacks stop the `Observation` exactly once.
- [ ] Error/rejection/timeout/cancel paths all perform cleanup.
- [ ] Message queues use parent or span links according to semantics.
- [ ] Context contains no raw prompts, documents, credentials, or sensitive baggage.
- [ ] Thread-reuse tests exist to detect context leaks.
- [ ] Integration tests verify Trace ID, Parent Span ID, and span lifecycle.

## Summary

Split traces across thread switches or streaming usually stem from `ThreadLocal`-bound context not being captured/restored, or an `Observation` ending when a method returns instead of when the async task completes. Reactor Context, `ThreadLocal`, and distributed trace context serve different roles and cannot be substituted for one another by copying a Trace ID string.

For executors, use `TaskDecorator` or Micrometer `ContextSnapshot` to restore context on execution threads. For `CompletableFuture`, specify a propagation-configured executor. For Reactor/Spring AI streaming, preserve publisher lifecycle, configure compatible context propagation, and return `Flux` to the caller. For SDK callbacks, capture context before registering callbacks, wrap chunk/error/complete/cancel handlers, and stop the `Observation` exactly once at the terminal event. For time-decoupled messages, consider consumer spans and span links. Finally, test Trace ID, Parent Span ID, cancellation, and thread reuse to catch propagation bugs before release.

## References

- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): `ContextRegistry`, `ContextSnapshot`, and context propagation.
- [Micrometer — Observation](https://docs.micrometer.io/micrometer/reference/observation.html): Observation lifecycle and scope.
- [Micrometer Tracing](https://docs.micrometer.io/tracing/reference/): tracing bridges, spans, and propagation.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `@Async`, and task decoration.
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): propagating context across task execution.
- [Project Reactor — Context](https://projectreactor.io/docs/core/release/reference/advancedFeatures/context.html): Reactor Context and subscriber context.
- [Project Reactor — Context Propagation](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html): integrating `ThreadLocal` with Reactor Context.
- [Spring AI — Observability](https://docs.spring.io/spring-ai/reference/observability/): Observations for `ChatClient`, `ChatModel`, `EmbeddingModel`, and `VectorStore`.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): propagating trace context between services.
- [OpenTelemetry — Span Links](https://opentelemetry.io/docs/concepts/signals/traces/#span-links): linking spans for asynchronous/decoupled work.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): `traceparent` and `tracestate`.

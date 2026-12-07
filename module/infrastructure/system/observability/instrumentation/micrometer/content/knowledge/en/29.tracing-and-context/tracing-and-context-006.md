# Thread-Bound Current Context and Boundaries Where Context Is Lost During Asynchronous Execution

Micrometer Observation typically places the current Observation inside a scope bound to the executing thread. This is convenient for synchronous code: components deep in the call stack can retrieve the current Observation without passing it as a parameter everywhere. However, when work moves to another thread—such as via an Executor, @Async, CompletableFuture, or a Reactor scheduler—the new thread does not automatically inherit the caller thread's ThreadLocal values.

Without propagating context across asynchronous boundaries, logs can lose request IDs, child Observations can lose their relationship to the parent Observation, and spans can become detached from the original trace. Micrometer Context Propagation provides a mechanism to capture and restore context across ThreadLocals, Reactor Context, and other context types. This lesson explains where context gets lost, how to restore it safely, and how to test to prevent context leaks between tasks sharing a thread pool.

This lesson belongs to the OBSERVABILITY_INSTRUMENTATION_MICROMETER module. This module teaches how to instrument Java applications with Micrometer using counters, gauges, timers, distribution summaries, and controlled tags; integrate with Spring Boot, export metrics to monitoring systems, control cardinality, test instrumentation, and interpret operational measurements.

## Learning Objectives

After this lesson, you will be able to:

- Explain why ThreadLocal is bound only to the current thread and does not automatically follow async tasks.
- Identify boundaries where the current Observation or tracing context is lost.
- Distinguish in-process context propagation from cross-network trace propagation.
- Use ThreadLocalAccessor, ContextRegistry, and ContextSnapshot.
- Wrap an ExecutorService with ContextExecutorService.
- Configure ContextPropagatingTaskDecorator for a Spring TaskExecutor.
- Use Reactor Context, contextCapture, and automatic context propagation.
- Understand context restoration and ThreadLocal cleanup on thread pools.
- Test context propagation, restoration of previous values, and prevention of context leaks.

## 1. Current Context Is Typically Thread-Bound

An Observation has its own lifecycle, while Observation.Scope sets an Observation as current within the current execution scope. In imperative applications, the current Observation is usually managed through a ThreadLocal.

Example of a service opening a scope:

~~~java
Observation observation = Observation.start(
        "checkout.process",
        observationRegistry
);

try (Observation.Scope scope = observation.openScope()) {
    processPayment();
    createOrder();
} finally {
    observation.stop();
}
~~~

While the scope is open, code on the same thread can call:

~~~java
Observation current = observationRegistry.getCurrentObservation();
~~~

and receive the active Observation. When the scope closes, the previous current Observation is restored.

ThreadLocal solves sharing data across methods running on the same thread. It is not automatically a request-bound or task-bound context. When a task is handed off to another thread, the new thread has its own ThreadLocal state.

~~~mermaid
flowchart TD
    A["Thread A: receives HTTP request"] --> B["Open Observation scope"]
    B --> C["ThreadLocal = parent Observation"]
    C --> D["Submit task to Executor"]
    D --> E["Thread B runs task"]
    E --> F{"Context propagation present?"}
    F -->|"No"| G["Thread B's ThreadLocal lacks parent Observation"]
    F -->|"Yes"| H["Restore snapshot on B"]
    H --> I["Parent current Observation is accessible"]
    G --> J["Lost parent context / log correlation"]
    I --> K["Creates child Observation with proper relationship"]
~~~

Some frameworks can manage context automatically for certain task types. However, never assume every Executor, callback, or async library propagates ThreadLocals by default.

## 2. Why Is Context Lost During Asynchronous Execution?

Consider the call flow:

1. An HTTP server receives a request on thread A.
2. Tracing instrumentation creates an Observation and sets it as current.
3. The application submits work to an Executor.
4. The Executor runs the task on thread B.
5. Code on thread B calls getCurrentObservation().

Relying solely on ThreadLocal, step 5 usually returns null because thread B does not have the value set on thread A.

Common boundaries:

| Boundary | Why context can be lost |
| --- | --- |
| ExecutorService.submit() | Runnable executes on a different thread pool thread |
| CompletableFuture.*Async() | Callback may run on the common pool or another executor |
| Spring @Async | Method is executed by an AsyncTaskExecutor |
| ScheduledExecutorService | Task runs on a scheduler thread |
| Reactor publishOn/subscribeOn | Operators may run on a different thread |
| HTTP client callbacks | Callback is invoked on an event-loop or callback thread |
| Message listener | Message is processed by a different consumer thread |
| Async event listener | Event handler runs on a separate executor |

Context can be lost in two ways:

- Code can no longer see the current Observation or ThreadLocal values.
- Code creates a new Observation without finding the parent context, breaking the trace's parent-child hierarchy.

In addition, thread pools reuse threads. If a task sets a ThreadLocal and fails to clean it up, the next task may see data from the previous task. This is a context leak and can corrupt logs, traces, or tenant information.

### InheritableThreadLocal Does Not Properly Solve the Thread Pool Problem

InheritableThreadLocal copies values when a child thread is created. Thread pools normally create threads before requests arrive and reuse them across many tasks. Consequently, values are not copied at submission time and can become stale or wrong.

Do not use InheritableThreadLocal as the default propagation mechanism for an Executor. You must capture context at submission time and restore it around task execution.

## 3. Distinguishing In-Process Context Propagation from Network Trace Propagation

The two concepts are related but handle different boundaries.

**In-process context propagation** transfers context across internal mechanisms such as ThreadLocal, Reactor Context, and executor tasks. Micrometer Context Propagation supports this via accessors and snapshots.

**Cross-network trace propagation** transmits trace context over HTTP, messaging, or RPC between processes. Micrometer Tracing uses a propagator to inject and extract headers such as W3C traceparent or B3.

| Criterion | In-process context propagation | Cross-process trace propagation |
| --- | --- | --- |
| Boundary | Threads, executors, reactive operators | HTTP, RPC, message brokers |
| Typical data | Current Observation, MDC, request context | Trace ID, span ID, permitted baggage |
| Mechanism | ThreadLocalAccessor, ContextSnapshot, Reactor Context | Propagator, SenderContext, ReceiverContext, headers |
| Primary library | micrometer-context-propagation | Micrometer Tracing bridge and propagator |
| Typical failure | Async task cannot see parent Observation | Receiving service starts a new trace instead of joining the parent trace |

Context Propagation does not automatically send trace headers over HTTP. Conversely, an HTTP client injecting traceparent does not guarantee a callback running on another thread still has the current Observation. Configure both boundaries appropriately when your application crosses them.

## 4. Components of Micrometer Context Propagation

The `io.micrometer:context-propagation` library provides the following abstractions:

| Component | Responsibility |
| --- | --- |
| ThreadLocalAccessor | Reads, sets, and clears a ThreadLocal value |
| ContextAccessor | Reads and writes data from a map-like context |
| ContextRegistry | Manages supported accessors |
| ContextSnapshot | Holds captured context values and restores them |
| ContextSnapshotFactory | Creates snapshots from registered accessors and contexts |
| ContextSnapshot.Scope | Restores the previous state when the scope closes |

General flow:

~~~mermaid
flowchart LR
    A["ThreadLocal / Reactor Context"] --> B["ThreadLocalAccessor / ContextAccessor"]
    B --> C["ContextRegistry"]
    C --> D["ContextSnapshotFactory"]
    D --> E["ContextSnapshot"]
    E --> F["Executor / callback / operator"]
    F --> G["Restore context within scope"]
    G --> H["Run task"]
    H --> I["Close snapshot scope"]
    I --> J["Restore pre-task state"]
~~~

A snapshot only contains values that accessors can read at capture time. If a ThreadLocal has no corresponding accessor, Context Propagation does not know how to read or restore it.

When the task finishes, the snapshot scope restores the previous values on the target thread. If the target thread previously had no value, the accessor is invoked to clear the restored value. This prevents the current task's data from leaking to the next task.

## 5. Registering a ThreadLocalAccessor for Custom Context

Frameworks may provide accessors for Observation, tracing, or logging. For application-defined ThreadLocals, implement ThreadLocalAccessor.

Example of a simple request context:

~~~java
public final class RequestContextHolder {

    private static final ThreadLocal<String> REQUEST_ID =
            new ThreadLocal<>();

    private RequestContextHolder() {
    }

    public static String get() {
        return REQUEST_ID.get();
    }

    public static void set(String requestId) {
        REQUEST_ID.set(requestId);
    }

    public static void clear() {
        REQUEST_ID.remove();
    }
}
~~~

Corresponding accessor:

~~~java
import io.micrometer.context.ThreadLocalAccessor;

public final class RequestIdThreadLocalAccessor
        implements ThreadLocalAccessor<String> {

    public static final String KEY = "app.requestId";

    @Override
    public Object key() {
        return KEY;
    }

    @Override
    public String getValue() {
        return RequestContextHolder.get();
    }

    @Override
    public void setValue(String value) {
        RequestContextHolder.set(value);
    }

    @Override
    public void setValue() {
        RequestContextHolder.clear();
    }
}
~~~

The operations have clear semantics:

- `key()` returns the key identifying the context.
- `getValue()` reads the value on the current thread.
- `setValue(value)` restores the captured value.
- No-arg `setValue()` clears the ThreadLocal when the snapshot has no corresponding value or when resetting to empty state is required.

The key must be stable and must not collide with other accessors. The accessor must handle both setting and clearing values; having only set without clear risks retaining stale data on thread pools.

Do not register ThreadLocals holding passwords, access tokens, session secrets, or personal data without an explicit requirement and proper protection policy. Context propagation can carry data to more threads and callbacks than anticipated.

## 6. Capturing and Restoring Context with ContextSnapshot

After registering accessors, you can create a ContextSnapshotFactory and capture current values:

~~~java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

ContextRegistry contextRegistry = new ContextRegistry();
contextRegistry.registerThreadLocalAccessor(
        new RequestIdThreadLocalAccessor()
);

ContextSnapshotFactory snapshotFactory =
        ContextSnapshotFactory.builder()
                .contextRegistry(contextRegistry)
                .clearMissing(true)
                .build();
~~~

In this example, `clearMissing(true)` instructs the snapshot to clear registered ThreadLocals that have no value in the snapshot when opening a scope. When the scope closes, the worker thread's previous value is restored. Depending on application policy, you can leave the default `false` if ThreadLocals absent from the snapshot should remain untouched; for request or tenant context on thread pools, consider this behavior carefully.

On the calling thread, set the request ID and capture a snapshot:

~~~java
RequestContextHolder.set("req-42");

ContextSnapshot snapshot = snapshotFactory.captureAll();
~~~

Restore the snapshot around a block of code:

~~~java
try (ContextSnapshot.Scope scope = snapshot.setThreadLocals()) {
    System.out.println(RequestContextHolder.get()); // req-42
}
~~~

When the scope closes, the previous value on the current thread is restored. If the thread had no prior request ID, the ThreadLocal is cleared.

A snapshot is a point-in-time capture at the moment of capture. If the request ID changes after capture, the snapshot does not automatically update. Capture right at the submission or execution boundary where context needs to cross.

You can wrap a Runnable directly:

~~~java
ContextSnapshot snapshot = snapshotFactory.captureAll();

executor.execute(snapshot.wrap(() -> {
    processRequest();
}));
~~~

`snapshot.wrap(...)` creates a Runnable with a scope that restores context before running and cleans up after the Runnable finishes, even if the code throws an exception.

## 7. Wrapping an ExecutorService with ContextExecutorService

If many tasks share the same ExecutorService, you can wrap the executor once:

~~~java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

import io.micrometer.context.ContextExecutorService;

ExecutorService delegate = Executors.newFixedThreadPool(4);

ExecutorService contextAwareExecutor =
        ContextExecutorService.wrap(delegate, snapshotFactory);
~~~

ContextExecutorService captures ThreadLocal values when a task is submitted and restores them when the task runs. Example:

The overload taking `ContextSnapshotFactory` above captures ThreadLocal values. If you also need to capture data from another context object, use the overload taking `Supplier<ContextSnapshot>` and call `snapshotFactory.captureAll(contextObject)` inside the supplier.

~~~java
RequestContextHolder.set("req-42");

Future<String> future = contextAwareExecutor.submit(
        RequestContextHolder::get
);

String requestId = future.get(); // req-42
~~~

After the task finishes, the snapshot scope restores the worker thread's previous ThreadLocal state. When the next submission has no request context, the subsequent task cannot see the previous task's request ID.

You can use the same executor for CompletableFuture:

~~~java
RequestContextHolder.set("req-42");

CompletableFuture<String> result =
        CompletableFuture.supplyAsync(
                RequestContextHolder::get,
                contextAwareExecutor
        );
~~~

Always pass the wrapped executor to async methods that require propagation. Methods like `supplyAsync(supplier)` or `thenApplyAsync(function)` without an explicit executor can run on ForkJoinPool.commonPool(), outside the configured wrapper.

### Executor Lifecycle

The wrapped executor shares the lifecycle of the underlying executor. When the application shuts down, shut down the executor using your application's resource management mechanism. Do not create a new thread pool per request.

Capture and restore overhead grows with the number of accessors and tasks. For very small tasks or high throughput, measure actual cost and propagate only necessary contexts.

## 8. Using ContextPropagatingTaskDecorator in Spring

Spring Framework provides `ContextPropagatingTaskDecorator` starting in Spring Framework 6.1. This decorator captures context when a task is scheduled and restores it while the task runs.

With a manually configured ThreadPoolTaskExecutor:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
public class AsyncConfiguration {

    @Bean
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("application-");
        executor.setTaskDecorator(
                new ContextPropagatingTaskDecorator()
        );
        return executor;
    }
}
~~~

TaskDecorator wraps the Runnable before execution by the executor. When the task completes, the snapshot scope restores the previous context on the worker thread.

When using Spring Boot with the auto-configured AsyncTaskExecutor, current Boot versions provide the property:

~~~properties
spring.task.execution.propagate-context=true
~~~

This property enables propagation for task execution managed by the auto-configured executor. If the application creates its own executor, attach ContextPropagatingTaskDecorator to that executor directly; merely declaring a TaskDecorator bean does not guarantee every custom executor automatically uses it.

For Spring Boot 3.x, check the documentation for your specific version. Versions prior to that property typically require configuring TaskDecorator directly. ContextPropagatingTaskDecorator requires Spring Framework 6.1 or later.

### When Using @Async

Example:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class NotificationService {

    @Async("applicationTaskExecutor")
    public CompletableFuture<Void> sendNotification() {
        // Current Observation and context have been restored by the executor.
        sendEmail();
        return CompletableFuture.completedFuture(null);
    }

    private void sendEmail() {
        // Send email
    }
}
~~~

An @Async method only receives propagation if the selected executor has the decorator or matching configuration enabled. If the method uses a different executor, inspect that executor separately.

## 9. Observation Context and Micrometer Tracing

Observation.Scope typically makes the current Observation accessible on the thread. For the current Observation to be restored across an executor, a corresponding accessor is required in ContextRegistry.

In Spring Boot applications, supported observability integrations can configure context propagation for Observation automatically. In applications assembling registries manually, confirm that the Observation accessor is registered and points to the ObservationRegistry used by the application.

In Micrometer versions requiring binding the registry to the singleton accessor, configure it as follows before capturing context:

~~~java
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;

ObservationThreadLocalAccessor.getInstance()
        .setObservationRegistry(observationRegistry);
~~~

API and accessor initialization requirements depend on the Micrometer version and integration setup. Spring Boot may already configure this; do not register duplicates or create a new accessor if the framework manages it.

Micrometer Tracing also has separate contexts for spans and baggage. Observation-managed spans and manually created spans can have different accessor requirements. If creating spans or baggage manually, refer to your tracing bridge to register the appropriate accessors, such as ObservationAwareSpanThreadLocalAccessor or ObservationAwareBaggageThreadLocalAccessor.

Do not assume that registering a request ID accessor automatically propagates Observation, Span, Baggage, and MDC. Each context type requires its own accessor or integration.

### Do Not Keep the Caller Thread's Scope Open While a Worker Runs

Do not do the following:

~~~java
Observation.Scope scope = observation.openScope();

executor.submit(() -> {
    // Do not close the caller thread's scope from the worker thread.
    process();
});
~~~

A scope opened on the caller thread must be closed on that thread. ContextSnapshot or TaskDecorator creates a separate restoration scope on the worker thread. The two scopes have independent lifecycles.

The proper approach is:

~~~java
try (Observation.Scope scope = observation.openScope()) {
    contextAwareExecutor.submit(() -> process());
}
~~~

The scope on the caller thread closes immediately after submission finishes. The executor wrapper captures context at submission time and opens a corresponding scope on the worker thread.

## 10. Reactor Context Is the Context Source for Reactive Pipelines

Reactive pipelines are not bound to a fixed thread. An operator can run on a different thread after publishOn(), subscribeOn(), or an async boundary.

Reactor provides a Context tied to the subscription. Context is an immutable structure read via ContextView and propagated across operators according to Reactor's rules. In reactive code, use Reactor Context to store per-subscription data instead of relying on ThreadLocal as the primary context source.

Example:

~~~java
private static final String REQUEST_ID = "requestId";

Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.get(REQUEST_ID))
).contextWrite(context ->
        context.put(REQUEST_ID, "req-42")
);
~~~

Even when the pipeline switches threads, values in Reactor Context stay with the subscription and can be read via deferContextual().

Micrometer Context Propagation helps convert between Reactor Context and ThreadLocal. When both `reactor-core` and `io.micrometer:context-propagation` are present, Reactor automatically registers ReactorContextAccessor via ServiceLoader.

## 11. Reactor Has Two ThreadLocal Restoration Modes

Reactor supports two integration modes with Micrometer Context Propagation:

| Mode | Behavior |
| --- | --- |
| Limited/default mode | Restores ThreadLocals in selected operators such as handle and tap once context is captured |
| Automatic mode | Restores ThreadLocals across operators and thread boundaries based on Reactor Context |

### Limited Mode and contextCapture()

If you need to capture ThreadLocals at subscription time and put their values into Reactor Context, use contextCapture():

~~~java
Mono<String> result = Mono.deferContextual(context ->
        Mono.just(context.getOrDefault("requestId", "missing"))
).contextCapture();
~~~

In limited mode, Reactor restores ThreadLocals in supported operators such as handle and tap. Other callbacks do not automatically see captured ThreadLocals. Therefore, reactive code should read Reactor Context directly whenever possible.

### Automatic Mode

You can enable automatic context propagation at application startup:

~~~java
Hooks.enableAutomaticContextPropagation();
~~~

In Spring Boot, you can configure:

~~~properties
spring.reactor.context-propagation=auto
~~~

Automatic mode applies to new subscriptions created after the hook is enabled. Enable it during application startup before creating subscriptions that need propagation.

Automatic mode restores ThreadLocals from Reactor Context when callbacks execute. When a key is absent from Context, the corresponding accessor can be invoked to clear that ThreadLocal on the current thread. This cleanup prevents a prior subscription's value from leaking into subsequent subscriptions when threads are reused.

Automatic mode carries overhead. It can affect performance depending on the number of operators, accessors, and pipeline characteristics. Benchmark under production-like load before enabling it application-wide.

### Writing Directly to Reactor Context

If a value originates inside a reactive pipeline, use contextWrite() to put it into Context:

~~~java
Mono<String> result = Mono.deferContextual(context ->
        Mono.just("request=" + context.get("requestId"))
).contextWrite(context ->
        context.put("requestId", "req-42")
);
~~~

If a value starts in a ThreadLocal in imperative code and must be available in Reactor Context at subscription time, contextCapture() can capture ThreadLocals that have registered accessors. When using automatic mode with blocking terminal operators, Reactor may capture context automatically depending on the version; do not add contextCapture() mechanically if it is not needed.

## 12. Callback Boundaries and CompletableFuture

CompletableFuture has synchronous and asynchronous callbacks:

- thenApply() normally runs on the thread that completed the previous stage or the thread registering the callback, depending on stage state.
- thenApplyAsync() runs the callback on a specified executor or the default common pool.
- whenComplete() can run on the thread that completed the stage.
- whenCompleteAsync() dispatches the callback to an executor.

If a callback needs the current Observation or ThreadLocal context, specify the wrapped executor:

~~~java
CompletableFuture.supplyAsync(
        this::loadOrder,
        contextAwareExecutor
).thenApplyAsync(
        this::calculateTotal,
        contextAwareExecutor
).thenApplyAsync(
        this::createInvoice,
        contextAwareExecutor
);
~~~

Never assume a synchronous callback always runs on the original thread. A stage can complete before the callback is registered, in which case the callback can run immediately on the registering thread. Sound design relies on explicit context or executor wrappers, not thread guesswork.

For callbacks invoked by external libraries, check the library's threading and executor contract. If you do not control the executor, capture a ContextSnapshot when registering the callback and wrap the callback with the snapshot.

## 13. Context Propagation Does Not Replace Creating Child Observations

Propagation transfers the current context to the target thread to maintain the parent relationship. It does not automatically create an Observation for every task.

Example:

~~~java
contextAwareExecutor.submit(() ->
        Observation.createNotStarted(
                "order.persist",
                observationRegistry
        ).observe(this::persistOrder)
);
~~~

The executor wrapper restores the parent context. The child Observation created inside the worker can then pick up the active parent Observation and establish the proper relationship.

If you restore only request ID or MDC without restoring Observation/Span, logs can have the request ID while the trace still breaks. If you restore only Observation without registering an accessor for an application-specific MDC key, logs can miss the request ID. Identify every context type that needs propagation.

## 14. Testing Context Propagation and Leak Prevention

A good test should verify three states:

1. The task receives the captured context.
2. When the task finishes, the worker thread returns to its previous state.
3. A subsequent task without context does not see the previous task's data.

Example with JUnit and a single-thread executor:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import io.micrometer.context.ContextExecutorService;
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshotFactory;
import org.junit.jupiter.api.Test;

class ContextPropagationTest {

    @Test
    void propagatesContextAndClearsItAfterTask() throws Exception {
        ContextRegistry registry = new ContextRegistry();
        registry.registerThreadLocalAccessor(
                new RequestIdThreadLocalAccessor()
        );

        ContextSnapshotFactory factory =
                ContextSnapshotFactory.builder()
                        .contextRegistry(registry)
                        .clearMissing(true)
                        .build();

        ExecutorService delegate = Executors.newSingleThreadExecutor();
        ExecutorService executor =
                ContextExecutorService.wrap(delegate, factory);

        try {
            RequestContextHolder.set("req-42");

            String propagated = executor.submit(
                    RequestContextHolder::get
            ).get(5, TimeUnit.SECONDS);

            assertThat(propagated).isEqualTo("req-42");

            RequestContextHolder.clear();

            String nextTaskValue = executor.submit(
                    RequestContextHolder::get
            ).get(5, TimeUnit.SECONDS);

            assertThat(nextTaskValue).isNull();
        } finally {
            RequestContextHolder.clear();
            executor.shutdown();
            executor.awaitTermination(5, TimeUnit.SECONDS);
        }
    }
}
~~~

A single-thread executor guarantees both tasks reuse the same worker thread. The second task is submitted when the calling thread no longer has a request ID; a null result confirms the first task left no context behind on the worker.

### Testing Current Observation

With a Spring context configured for Observation propagation, you can create a parent Observation, open a scope on the calling thread, and submit a task through the propagating executor. Inside the worker, assert:

~~~java
Observation current = observationRegistry.getCurrentObservation();
assertThat(current).isSameAs(parentObservation);
~~~

After the task finishes, check that the calling thread still retains the parent within its scope. After closing the scope, the current Observation on the calling thread must return to its previous value.

This test requires the Observation ThreadLocalAccessor to be registered on the active ContextRegistry. If the application has a tracing bridge, also check the current span and parent span ID using a test tracer or test exporter.

### Testing Reactor

Use StepVerifier to check values in Reactor Context and ThreadLocals restored in appropriate operators. Test both limited mode and automatic mode matching production configuration. If enabling the global hook, ensure tests do not depend on execution order and do not leak hooks across tests; use appropriate hook cleanup after tests if supported by your Reactor version.

## 15. Diagnosing Lost Context

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| getCurrentObservation() returns null in worker | Observation ThreadLocal not propagated | Check accessor and executor wrapper |
| Logs lose request ID after @Async | Executor lacks TaskDecorator | Check AsyncTaskExecutor and TaskDecorator |
| Task B sees task A's request ID | ThreadLocal not cleared or restored | Check no-arg ThreadLocalAccessor.setValue() |
| Trace loses parent-child link after CompletableFuture | Callback ran on an unwrapped executor | Pass context-aware executor to every async stage |
| Reactor operator sees Context but ThreadLocal is null | Running in limited mode or operator does not restore | Use deferContextual or configure automatic mode |
| Reactor automatic propagation does not work | Hook enabled after subscriptions were created | Enable hook at startup |
| Context present on caller thread but not in task | Snapshot captured at the wrong time | Capture at submission time |
| Custom ThreadLocal not propagated | ThreadLocalAccessor not registered | Register accessor on the right ContextRegistry |
| Observation present but baggage lost | Missing appropriate baggage accessor | Check Micrometer Tracing configuration |
| Performance drops after enabling automatic mode | Capture/restore cost across many operators | Benchmark and limit propagated contexts |

## 16. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming ThreadLocal follows tasks across a thread pool | Worker does not see context | Use Context Propagation |
| Using InheritableThreadLocal with a pool | Threads retain stale context or miss new context | Capture at submission time |
| Capturing snapshot too early | Task receives stale values | Capture right at submission |
| Implementing accessor without registering it | Context Propagation does not know how to read values | Register accessor with ContextRegistry |
| Accessor missing clear operation | Previous task's context leaks into next task | Implement no-arg setValue() |
| Closing Observation.Scope from a worker | Violates thread ownership | Caller thread scope and worker snapshot scope are independent |
| Using the default common pool | Callback runs outside the wrapped executor | Pass a context-aware executor |
| Propagating only request ID | Trace can still lose parent | Propagate appropriate Observation/Span accessors |
| Using ThreadLocal as main context source in Reactor | Context disappears when scheduler switches threads | Use Reactor Context |
| Enabling automatic propagation without benchmarking | Adds overhead on operator-heavy pipelines | Benchmark and enable only when needed |
| Confusing in-process context propagation with distributed tracing propagation | Traces do not connect across processes | Configure tracing propagators separately |

## 17. Implementation Checklist

Before deploying async context propagation to production, verify:

1. Have you identified which contexts need propagation: Observation, Span, baggage, MDC, or request metadata?
2. Does every ThreadLocal needing propagation have a corresponding ThreadLocalAccessor?
3. Is each accessor registered on the right ContextRegistry?
4. Are snapshots captured at the right submission time?
5. Does the ExecutorService or TaskExecutor have a wrapper/decorator?
6. Do all key CompletableFuture async stages use the wrapped executor?
7. Does Spring @Async use the right AsyncTaskExecutor with propagation?
8. Do reactive pipelines use Reactor Context as the primary context source?
9. Is automatic context propagation enabled before new subscriptions if selected?
10. Is context restored and cleaned up after every task?
11. Do tests verify a subsequent task does not see the previous task's data?
12. Is trace propagation over HTTP/RPC configured separately?
13. Has propagation overhead been measured under expected load?

## Conclusion

The current Observation and many other observability contexts are typically bound to the current thread. When work crosses an Executor, @Async, CompletableFuture, or a Reactor scheduler, ThreadLocals do not automatically follow the task. Micrometer Context Propagation addresses this boundary with ThreadLocalAccessor, ContextRegistry, and ContextSnapshot; executor wrappers or TaskDecorators capture context on submit and restore it around task execution.

In reactive code, use Reactor Context as the subscription-scoped context source and restore ThreadLocals only for compatibility where needed. Always close scopes to restore previous state, register accessors with clear operations, and test thread reuse. In-process context propagation must also be configured separately from cross-network trace propagation. When these boundaries are handled cleanly, logs, Observations, and spans stay correlated across both synchronous and asynchronous flows.

## References

- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html) — ThreadLocalAccessor, ContextAccessor, ContextRegistry, and ContextSnapshot.
- [Micrometer Context Propagation — Usage](https://docs.micrometer.io/context-propagation/reference/usage.html) — registering accessors, capturing snapshots, and restoring ThreadLocals.
- [Micrometer Observation — Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html) — propagating Observations across Executors and reactive boundaries.
- [Project Reactor — Context Propagation](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html) — Reactor Context, contextCapture, limited mode, and automatic mode.
- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — configuring propagation for @Async, AsyncTaskExecutor, and Reactor.
- [Spring Framework — ContextPropagatingTaskDecorator](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html) — TaskDecorator restoring Observation and logging context for tasks.
- [Micrometer Tracing — Context Propagation](https://docs.micrometer.io/tracing/reference/configuring.html) — accessors for spans and baggage.

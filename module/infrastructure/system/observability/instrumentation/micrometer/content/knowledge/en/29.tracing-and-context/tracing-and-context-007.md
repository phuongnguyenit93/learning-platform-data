# Role of Micrometer Context Propagation with ThreadLocal and Reactor Context

## Objectives

In a Java application, request information often needs to pass through multiple processing layers: controllers, services, executors, asynchronous callbacks, or reactive chains. That information may include the current tenant, a correlation ID, an active Observation, or tracing data.

ThreadLocal binds data to the currently running thread. Reactor Context binds data to a reactive chain's subscriber and subscription. The two mechanisms have different lifecycles. When a task switches to another thread, ThreadLocal does not follow automatically; when Reactor switches threads via publishOn or subscribeOn, Reactor Context follows the chain, whereas ThreadLocal is not automatically updated in every operator.

Micrometer Context Propagation provides a bridge between context mechanisms. The library uses ThreadLocalAccessor to read/write ThreadLocals, ContextAccessor to work with map-like contexts, ContextRegistry to manage accessors, and ContextSnapshot to capture/restore values.

After this lesson, you will be able to:

- Distinguish ThreadLocal from Reactor Context.
- Register a ThreadLocalAccessor for application data.
- Use ContextSnapshot to capture and restore values within a scope.
- Wrap an ExecutorService to propagate context on task submission.
- Use Reactor Context, contextCapture, and contextWrite in the right places.
- Distinguish Reactor's default mode from automatic context propagation.
- Prevent context leaks between requests when threads are reused.

## Two Different Context Storage Models

### ThreadLocal Is Bound to a Thread

ThreadLocal stores a separate value per thread. When the same thread invokes multiple synchronous methods, those methods can read the same value without passing parameters through every layer.

Example:

~~~java
public final class TenantContext {
    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    private TenantContext() {
    }

    public static String get() {
        return CURRENT.get();
    }

    public static void set(String tenant) {
        CURRENT.set(tenant);
    }

    public static void clear() {
        CURRENT.remove();
    }
}
~~~

ThreadLocal is convenient in imperative code, but it does not represent a request or task. It is bound strictly to a thread. If request A finishes without clearing the value, a thread pool can reuse that thread for request B and expose A's data to B.

### Reactor Context Is Bound to a Subscriber

Reactor Context is an immutable key-value structure bound to a subscription. Operators can read Context via deferContextual or transformDeferredContextual. Data stays with the reactive chain even when operators run across multiple threads.

Example:

~~~java
Mono<String> tenantName = Mono.deferContextual(context ->
        Mono.just(context.get("app.tenant"))
).contextWrite(context -> context.put("app.tenant", "tenant-a"));
~~~

Reactor Context does not depend on the current thread. It is well suited for storing per-subscription data such as tenant, security context, request metadata, or Observation.

### Comparison

| Characteristic | ThreadLocal | Reactor Context |
|---|---|---|
| Bound to | Thread | Subscriber/subscription |
| How to read | ThreadLocal.get() | deferContextual or ContextView |
| Across thread switch | Does not propagate automatically | Follows the reactive chain |
| Best suited for | Imperative code and ThreadLocal-based libraries | Reactive code |
| Main risk | Stale values left on thread pool | Writing at the wrong position in the chain or losing Context when integrating external publishers |
| Cleanup | Cleared or restored when scope ends | Follows the subscription lifecycle |

Do not replace Reactor Context with ThreadLocal in a reactive application. Context Propagation exists to connect the two models when an imperative library needs a ThreadLocal or an imperative flow calls into Reactor.

## What Does Micrometer Context Propagation Provide?

The library has four main abstractions:

| Component | Responsibility |
|---|---|
| ThreadLocalAccessor | Reads, sets, and clears a ThreadLocal value |
| ContextAccessor | Reads/writes a map-like context such as Reactor Context |
| ContextRegistry | Registers and looks up accessors by key |
| ContextSnapshot | Captures context values and restores them in a scope or task |

ContextSnapshotFactory creates snapshots and restores ThreadLocals from registered contexts. ContextSnapshot.Scope ensures the previous value is restored or the new value is cleared when the scope closes.

The library does not create Observations, Spans, or traces on its own. It only transfers context values between storage mechanisms. To propagate traces over HTTP or a message broker, the application still needs Micrometer Tracing and propagation handlers to inject/extract trace headers.

## Installation

When a project uses Spring Boot or the Micrometer BOM, add the Context Propagation dependency without pinning a separate version:

~~~kotlin
dependencies {
    implementation("io.micrometer:context-propagation")
}
~~~

Reactor Core integrates the Micrometer Context Propagation SPI starting in Reactor 3.5.0. For Reactor to recognize Reactor Context automatically, both reactor-core and micrometer context-propagation must be on the classpath. ReactorContextAccessor is loaded via ServiceLoader; you do not normally need to create or register this accessor manually.

Let the Spring Boot BOM or Micrometer BOM manage compatible versions. When verifying a specific API, check the actual context-propagation and Reactor versions in your application's dependency tree.

## Registering ThreadLocalAccessor

Each ThreadLocal must be described by an accessor. The accessor provides a stable key so ContextRegistry and ContextSnapshot know which value is being propagated.

Example accessor for TenantContext:

~~~java
import io.micrometer.context.ThreadLocalAccessor;

public final class TenantThreadLocalAccessor
        implements ThreadLocalAccessor<String> {

    public static final String KEY = "app.tenant";

    @Override
    public Object key() {
        return KEY;
    }

    @Override
    public String getValue() {
        return TenantContext.get();
    }

    @Override
    public void setValue(String value) {
        TenantContext.set(value);
    }

    @Override
    public void setValue() {
        TenantContext.clear();
    }
}
~~~

The no-arg setValue() method is responsible for clearing the ThreadLocal when propagation requires clearing a missing key. This is critical so worker threads do not retain values from a previous task.

Register the accessor once at application startup:

~~~java
ContextRegistry.getInstance()
        .registerThreadLocalAccessor(new TenantThreadLocalAccessor());
~~~

ContextRegistry.getInstance() is the global registry. Register only one accessor per key. In tests or modules requiring isolation, create a dedicated ContextRegistry and pass it to ContextSnapshotFactory.

Do not register a new accessor per request. An accessor describes how to read/write a context type, not data for a specific request.

## Capturing and Restoring with ContextSnapshot

ContextSnapshot captures values from registered ThreadLocals. Calling setThreadLocals() puts those values onto the current thread and returns a Scope. Closing the Scope restores the values present before opening the scope.

Example:

~~~java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

ContextRegistry registry = new ContextRegistry();
registry.registerThreadLocalAccessor(new TenantThreadLocalAccessor());

ContextSnapshotFactory snapshotFactory = ContextSnapshotFactory.builder()
        .contextRegistry(registry)
        .clearMissing(true)
        .build();

TenantContext.set("tenant-a");
ContextSnapshot snapshot = snapshotFactory.captureAll();

TenantContext.set("tenant-b");
try (ContextSnapshot.Scope scope = snapshot.setThreadLocals()) {
    // Inside this scope, TenantContext.get() returns tenant-a.
    processCurrentTenant();
}

// After the scope closes, the previous tenant-b value is restored.
TenantContext.clear();
~~~

Capture takes a snapshot at the moment captureAll() is called. If the ThreadLocal changes afterward, the snapshot does not update automatically. The scope only applies between opening and closing; do not keep restored ThreadLocals after the scope ends.

By default, clearMissing is false. When a snapshot or source context lacks a key, the factory will not proactively clear the corresponding ThreadLocal. For executor thread pools, if missing keys should be cleared within the scope, configure clearMissing(true). When Scope closes, the worker's previous value is still restored.

Always use try-with-resources for ContextSnapshot.Scope. Omitting close() can leave worker threads carrying stale context values.

## Propagating Context Across ExecutorService

### Wrapping Individual Tasks

If you only need to propagate context for one task, capture a snapshot before submitting and wrap the Runnable or Callable:

~~~java
TenantContext.set("tenant-a");
ContextSnapshot snapshot = snapshotFactory.captureAll();

executor.submit(snapshot.wrap(() -> {
    // Worker thread sees tenant-a.
    processCurrentTenant();
}));
~~~

snapshot.wrap(...) creates a new task. When the task runs, the snapshot restores ThreadLocals; when the task finishes, the scope closes to restore the worker's state.

### Wrapping the Entire ExecutorService

If many tasks need context propagation, use ContextExecutorService:

~~~java
import io.micrometer.context.ContextExecutorService;
import io.micrometer.context.ContextSnapshotFactory;

ExecutorService delegate = Executors.newFixedThreadPool(4);
ExecutorService contextAwareExecutor =
        ContextExecutorService.wrap(delegate, snapshotFactory);

TenantContext.set("tenant-a");
try {
    Future<String> result = contextAwareExecutor.submit(TenantContext::get);
    String tenant = result.get();
    // tenant is tenant-a
} finally {
    TenantContext.clear();
    contextAwareExecutor.shutdown();
}
~~~

ContextExecutorService captures context when a task is submitted and restores it when the task runs. Create the wrapper once and reuse it rather than creating a new executor for each request.

For ScheduledExecutorService, ContextScheduledExecutorService applies the same principle to scheduled tasks. Check the exact overloads and API version in use.

### Why Capture at Submission Time?

Suppose request A sets TenantContext to tenant-a and submits a task. Request B may set tenant-b on another thread. A's snapshot must be captured when A submits; A's task will see tenant-a even if the worker runs later.

If captured after the task has been queued, the submitting thread might already be processing another request or have cleared its context. The snapshot would no longer represent the original request.

## Reactor Context and Context Propagation

### Writing and Reading Reactor Context Directly

For reactive code, the clearest approach is to use Reactor Context directly:

~~~java
Mono<String> result = Mono.deferContextual(context ->
        Mono.just("tenant=" + context.get("app.tenant"))
).contextWrite(context -> context.put("app.tenant", "tenant-a"));
~~~

contextWrite writes data into Context for upstream operators. deferContextual reads the current subscription's Context. Data does not need to pass through ThreadLocal if all code can use Reactor APIs.

Reactor Context is immutable. put/remove operations create a new Context instead of mutating the old object. Place contextWrite at the right position in the chain; operator position determines which operators see the value.

### contextCapture: Moving ThreadLocal into Reactor Context

When imperative code creates or subscribes to a reactive chain, it may need to capture current ThreadLocals into Reactor Context:

~~~java
TenantContext.set("tenant-a");
try {
    String result = Mono.just("payload")
            .publishOn(Schedulers.boundedElastic())
            .handle((value, sink) ->
                    sink.next(TenantContext.get() + ":" + value))
            .contextCapture()
            .block();
} finally {
    TenantContext.clear();
}
~~~

contextCapture() captures ThreadLocals at subscription time and writes values with accessors into Reactor Context. In default mode, handle is one of the operators that supports restoring ThreadLocals inside the operator callback.

Do not confuse assembly time with subscription time. Reactor is typically lazy: creating a Mono does not execute the chain yet. contextCapture() reads ThreadLocals when subscription happens, not when the Mono variable is declared.

If code is already inside a reactive chain, such as a WebFlux controller returning a Mono, prefer writing data directly into Reactor Context with contextWrite or using framework-provided context. contextCapture() is primarily useful at the imperative-to-Reactor boundary when ThreadLocals are already set at subscription time.

### Restoring ThreadLocal Inside a Specific Operator

If automatic mode is not enabled, you can explicitly restore ThreadLocals from Reactor Context using ContextSnapshotFactory:

~~~java
ContextSnapshotFactory snapshotFactory = ContextSnapshotFactory.builder()
        .clearMissing(true)
        .build();

Mono<String> result = Mono.just("payload")
        .publishOn(Schedulers.boundedElastic())
        .transformDeferredContextual((source, contextView) ->
                source.map(value -> {
                    try (ContextSnapshot.Scope scope =
                                 snapshotFactory.setThreadLocalsFrom(contextView)) {
                        return TenantContext.get() + ":" + value;
                    }
                })
        )
        .contextWrite(context -> context.put(
                TenantThreadLocalAccessor.KEY, "tenant-a"));
~~~

Scope restores ThreadLocals from ContextView before calling imperative code and restores the worker's state after the callback finishes. This explicitly controls the scope in which ThreadLocals are used.

## Two Reactor Modes

Reactor integrates Context Propagation in two modes.

### Default Mode

Starting in Reactor 3.5.0, if context-propagation is on the classpath, Reactor supports restoring ThreadLocals in selected operators, primarily handle() and tap().

In default mode:

- Reactor Context can still be read anywhere appropriate via deferContextual.
- contextCapture() can capture ThreadLocals at subscription.
- handle() and tap() restore ThreadLocals for their operator callbacks when Context is suitable.
- Other operators do not automatically restore ThreadLocals.
- Keys absent from Context may leave existing values on the current thread untouched; pay attention to pre-existing ThreadLocal state.

Example:

~~~java
Mono<String> result = Mono.just("payload")
        .publishOn(Schedulers.boundedElastic())
        .handle((value, sink) ->
                sink.next(TenantContext.get() + ":" + value))
        .contextWrite(context -> context.put(
                TenantThreadLocalAccessor.KEY, "tenant-a"));
~~~

The callback inside handle() can read tenant-a when the accessor is registered. If you replace handle() with doOnNext() in default mode, do not assume TenantContext.get() has been restored.

### Automatic Mode

Starting in Reactor 3.5.3, you can enable automatic context propagation:

~~~java
import reactor.core.publisher.Hooks;

public static void main(String[] args) {
    Hooks.enableAutomaticContextPropagation();
    SpringApplication.run(Application.class, args);
}
~~~

Automatic mode restores ThreadLocals across operators in the reactive chain according to Reactor Context. The hook applies only to new subscriptions, so enable it at application startup before generating load.

Example:

~~~java
Hooks.enableAutomaticContextPropagation();

Mono<String> result = Mono.just("payload")
        .publishOn(Schedulers.boundedElastic())
        .map(value -> TenantContext.get() + ":" + value)
        .contextWrite(context -> context.put(
                TenantThreadLocalAccessor.KEY, "tenant-a"));
~~~

In automatic mode, the map() callback can also see tenant-a after switching threads. When Context lacks a key, Reactor needs to clear the registered ThreadLocal to avoid leaking a previous task's value into a new task. Therefore, ThreadLocalAccessor must properly implement the no-arg setValue() method to clear state.

### Which Mode to Choose?

| Criterion | Default mode | Automatic mode |
|---|---|---|
| ThreadLocal restoration scope | Callbacks of handle/tap and supported points | Operators across the reactive chain |
| Explicitness | Higher; easy to see where ThreadLocal is used | More convenient for imperative libraries |
| Cleanup when key is absent | Must watch existing state | Automatically clears registered keys per Context |
| Cost | Typically fewer restoration points | Can add overhead across many operators |
| Suitable for | Only a few callbacks need ThreadLocal | Applications depending on many ThreadLocal-based libraries |

Automatic mode is not always faster or slower. Cost depends on operator count, accessor count, schedulers, and how the application uses context. Measure under production-like load before choosing.

## Propagating Observation and Tracing Context

Micrometer Observation can be stored in ThreadLocal when an Observation scope is opened. For that context to cross an executor or Reactor, a matching accessor and a properly configured registry are required.

In Micrometer, ObservationThreadLocalAccessor provides the bridge for the current Observation. For some manual integrations, you must bind ObservationRegistry to the accessor:

~~~java
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;

ObservationThreadLocalAccessor.getInstance()
        .setObservationRegistry(observationRegistry);
~~~

Check your Micrometer version and Spring Boot configuration before calling this manually. Some integrations may already configure this accessor.

ObservationThreadLocalAccessor is provided via ServiceLoader in Micrometer Observation. Micrometer documentation notes setting the registry on the singleton accessor starting in Micrometer 1.10.8 for manual Hook usage scenarios. With Spring Boot, check auto-configuration first to avoid duplicate registration or configuration.

When propagating Observation across an executor, ContextExecutorService can capture the current Observation and restore it inside the task. As a result, a child Observation created inside the task can receive the right parent.

With Reactor, Observation can be stored in Reactor Context. Automatic mode can restore the current Observation into ThreadLocal for libraries that need to read it. However, reactive code should prefer Reactor Context or the Observation API instead of reading ThreadLocal directly in every operator.

Context Propagation only transfers context within a process. When making HTTP calls or sending messages to another process, trace context must be injected into carriers such as HTTP headers or message headers by Micrometer Tracing propagation handlers; the receiving service must extract those headers to continue the trace.

## Cleanup and Avoiding Context Leaks

Thread pools reuse threads across many tasks. If ThreadLocals are not restored or cleared, the next task can see data from the previous task.

Principles to follow:

1. Every ThreadLocalAccessor must provide a way to clear its value.
2. Use ContextSnapshot.Scope inside try-with-resources.
3. Capture at the submit or subscribe boundary, not after context has changed.
4. Do not retain a ContextSnapshot longer than the task lifecycle unless needed.
5. Do not store per-request context in static fields or mutable singletons.
6. Do not manually set a ThreadLocal inside an operator without restoring state after the callback.
7. With automatic mode, treat Reactor Context as the source of truth; absent keys must be allowed to clear the corresponding ThreadLocal.

Do not use a single shared ThreadLocal to store multiple unrelated kinds of data. Separate keys and accessors by responsibility to avoid overwriting or accidentally clearing another component's context.

## Testing Context Propagation

### Testing Capture and Restore

~~~java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;
import org.junit.jupiter.api.Test;

import static org.assertj.core.api.Assertions.assertThat;

class ContextSnapshotTest {

    @Test
    void restoresCapturedValueAndThenRestoresPreviousThreadLocal() {
        ContextRegistry registry = new ContextRegistry();
        registry.registerThreadLocalAccessor(new TenantThreadLocalAccessor());
        ContextSnapshotFactory factory = ContextSnapshotFactory.builder()
                .contextRegistry(registry)
                .clearMissing(true)
                .build();

        TenantContext.set("tenant-a");
        ContextSnapshot snapshot = factory.captureAll();
        TenantContext.set("worker-before");

        try (ContextSnapshot.Scope scope = snapshot.setThreadLocals()) {
            assertThat(TenantContext.get()).isEqualTo("tenant-a");
        }

        assertThat(TenantContext.get()).isEqualTo("worker-before");
        TenantContext.clear();
    }
}
~~~

The test verifies that the snapshot restores the captured value and Scope returns the thread to its previous state.

### Testing ExecutorService

Create a single-thread executor so the same worker is reused:

~~~java
import io.micrometer.context.ContextExecutorService;
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshotFactory;
import org.junit.jupiter.api.Test;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

import static org.assertj.core.api.Assertions.assertThat;

class ExecutorContextPropagationTest {

    @Test
    void propagatesContextWhenTaskIsSubmitted() throws Exception {
        ContextRegistry registry = new ContextRegistry();
        registry.registerThreadLocalAccessor(new TenantThreadLocalAccessor());
        ContextSnapshotFactory factory = ContextSnapshotFactory.builder()
                .contextRegistry(registry)
                .clearMissing(true)
                .build();

        ExecutorService delegate = Executors.newSingleThreadExecutor();
        ExecutorService executor = ContextExecutorService.wrap(delegate, factory);
        try {
            TenantContext.set("tenant-a");
            Future<String> first = executor.submit(TenantContext::get);
            assertThat(first.get()).isEqualTo("tenant-a");

            delegate.submit(() -> TenantContext.set("stale-tenant")).get();
            TenantContext.clear();
            Future<String> second = executor.submit(TenantContext::get);
            assertThat(second.get()).isNull();
        } finally {
            TenantContext.clear();
            executor.shutdown();
            assertThat(executor.awaitTermination(5, TimeUnit.SECONDS)).isTrue();
        }
    }
}
~~~

Beyond return values, integration tests should submit multiple tasks with different tenants on the same worker to confirm later tasks do not receive earlier tasks' values.

In the test above, a task submitted directly via delegate intentionally sets a stale value to verify that clearMissing(true) clears that value inside the wrapped task's scope. In production, route all work needing propagation through the wrapper; tasks sent directly to the delegate are unprotected.

### Testing Reactor Context

For reactive code, first check values directly in Reactor Context:

~~~java
StepVerifier.create(
        Mono.deferContextual(context ->
                Mono.just(context.get(TenantThreadLocalAccessor.KEY)))
            .contextWrite(context -> context.put(
                    TenantThreadLocalAccessor.KEY, "tenant-a"))
)
.expectNext("tenant-a")
.verifyComplete();
~~~

Then, if the application needs ThreadLocals inside callbacks, separately test default mode with handle/tap or automatic mode with Hooks.enableAutomaticContextPropagation(). Tests should include publishOn to verify context across a thread switch and verify ThreadLocals are cleaned up after the callback completes.

## Common Pitfalls

**Assuming ThreadLocal automatically follows tasks.** ThreadLocal belongs to a thread, not a request. Use snapshots or an executor wrapper when tasks switch threads.

**Using ThreadLocal as the primary context source in Reactor.** ThreadLocal does not follow subscriptions. Use Reactor Context to store request-specific state.

**Confusing ContextSnapshot with Observation.** A snapshot only captures/restores values; it does not create Observations or Spans.

**Failing to register ThreadLocalAccessor.** A snapshot cannot capture a ThreadLocal that the registry does not know how to read.

**Failing to implement the clear operation.** Worker threads can retain stale values when Context lacks a key.

**Capturing too late.** The original request's context may already be cleared or modified before the task actually runs.

**Forgetting to close Scope.** ThreadLocals are not restored after the callback, causing leaks between tasks.

**Assuming contextWrite automatically sets ThreadLocals in all operators.** contextWrite writes Reactor Context; only a propagation mechanism restores ThreadLocals.

**Enabling automatic mode after subscriptions already exist.** The hook applies only to new subscriptions. Enable it at startup.

**Enabling automatic mode without benchmarking.** Every restoration point has a cost. Measure under realistic load and propagate only required keys.

**Confusing internal context propagation with distributed tracing propagation.** Passing context between threads does not automatically inject trace headers into HTTP or messages.

## Implementation Checklist

1. Identify which data is thread-bound and which data is bound to a reactive subscription.
2. Prefer Reactor Context in reactive code.
3. Create a ThreadLocalAccessor for each ThreadLocal needing propagation.
4. Register each accessor once in ContextRegistry.
5. Use ContextSnapshotFactory to capture/restore.
6. Use ContextSnapshot.Scope inside try-with-resources.
7. Wrap ExecutorService when multiple tasks need propagation.
8. Use contextWrite to write and deferContextual to read Reactor Context.
9. Use contextCapture when ThreadLocals must be captured at subscription time.
10. Choose default or automatic mode based on the callback restoration scope needed.
11. Enable automatic mode before the first subscriptions if selecting that mode.
12. Verify cleanup on thread pools and cardinality of context keys.
13. Test across thread switches and multiple tasks on the same worker.
14. Configure distributed tracing propagation separately for HTTP/message carriers.

## Conclusion

ThreadLocal stores data per thread, whereas Reactor Context stores data per subscriber. Micrometer Context Propagation connects both models using ThreadLocalAccessor, ContextAccessor, ContextRegistry, and ContextSnapshot. In imperative code, use snapshots or ContextExecutorService to transfer values to workers; in Reactor, prefer Context directly and restore ThreadLocals only where needed. Default mode restores only in selected operators, while automatic mode extends restoration across the reactive chain and applies only to new subscriptions. Whichever approach you choose, cleanup must be performed properly so thread pools do not carry stale request context to new tasks.

## References

- [Micrometer Context Propagation - Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): abstractions and scenarios for transferring context between ThreadLocal, Reactor Context, and executors.
- [Micrometer Context Propagation - Examples](https://docs.micrometer.io/context-propagation/reference/usage.html): ThreadLocalAccessor, ContextRegistry, ContextSnapshot, and Scope.
- [Micrometer Context Propagation - ContextSnapshot API](https://www.javadoc.io/doc/io.micrometer/context-propagation/1.2.1/io/micrometer/context/ContextSnapshot.html): wrapping Runnable, Callable, Consumer, and Executor.
- [Micrometer Context Propagation - ContextSnapshotFactory.Builder](https://www.javadoc.io/doc/io.micrometer/context-propagation/1.2.1/io/micrometer/context/ContextSnapshotFactory.Builder.html): clearMissing, ContextRegistry, and filtering captured keys.
- [Micrometer Context Propagation - ContextExecutorService](https://www.javadoc.io/doc/io.micrometer/context-propagation/1.2.1/io/micrometer/context/ContextExecutorService.html): wrapping ExecutorService and capturing context on task submission.
- [Micrometer - Instrumentation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html): propagation across Executor, Reactor Context, and Observation.
- [Project Reactor - Context Propagation](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html): contextWrite, contextCapture, default mode, and automatic mode.

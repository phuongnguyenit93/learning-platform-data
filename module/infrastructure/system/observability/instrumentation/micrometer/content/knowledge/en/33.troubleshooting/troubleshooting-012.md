# Lost observation context across thread switches or reactive subscriptions

When an operation switches to another thread or flows through a Reactor pipeline, traces may split into a new trace, logs may lose their trace ID, or `ObservationRegistry.getCurrentObservation()` calls may return null. The cause is usually that the application relies on `ThreadLocal` as if it were shared context across the entire task. `ThreadLocal` is bound only to the current thread; executors and Reactor can run subsequent steps on a different thread.

Micrometer Context Propagation transfers context across storage mechanisms. For imperative code, the library captures and restores `ThreadLocal` around tasks. For Reactor, `Context` stores context per subscription; `ThreadLocal` is restored only when operators or propagation mode require it. To preserve parent–child relationships, propagate the right parent Observation and manage the Observation lifecycle across asynchronous execution duration.

## 1. Common symptoms and causes

Typical symptoms:

- Logs before submitting a task have a trace ID, yet logs inside the executor lack a trace ID or span ID.
- One request produces multiple root traces instead of one trace with child spans.
- `ObservationRegistry.getCurrentObservation()` has a value in the controller, yet returns null after `publishOn`, `subscribeOn`, or `CompletableFuture`.
- Metrics are still recorded, yet spans lack the right parent or baggage disappears on another thread.
- The Observation ends right after a method returns `Mono`/`Flux`, before the publisher emits data.
- Under high load, one request's logs show another request's context because `ThreadLocal` was not properly restored or cleared.

Not every case is a propagation bug. An Observation might not be created at all because the registry is no-op, a predicate rejects the Observation, handlers are not registered, or instrumentation is not enabled. Check both Observation creation and context propagation.

## 2. Distinguishing Observation, Scope, ThreadLocal, and Reactor Context

These four concepts relate to each other, yet do not replace one another:

| Component | Lifetime scope | Role |
| --- | --- | --- |
| Observation | From start to stop. | Represents a measured operation; holds context, metadata, errors, and parent–child relationships. |
| Observation.Scope | During a synchronous execution segment on the current thread. | Sets the Observation as current so handlers can attach spans, MDC, or context to `ThreadLocal`. |
| ThreadLocal | One specific thread. | Lets libraries read the current context without passing arguments through every call. |
| Reactor Context | One subscription. | Stores data attached to the subscriber, independent of execution thread. |

The key distinction is that an Observation can outlive a single thread, whereas a Scope is open only on the thread where it was created. Opening a scope and then submitting a task does not automatically carry the scope onto the worker thread.

~~~mermaid
flowchart TD
    A[Parent Observation] --> B[Scope on request thread]
    B --> C[ThreadLocal current Observation]
    C --> D[Capture ContextSnapshot]
    D --> E[Executor worker thread]
    E --> F[Restore ThreadLocal in task]
    A --> G[Subscription Reactor Context]
    G --> H[Scheduler switches thread]
    H --> I[Restore ThreadLocal via accessor]
    F --> J[Child Observation has right parent]
    I --> J
~~~

When code runs synchronously, `Observation.observe(...)` or `Observation.scoped(...)` is usually enough. When code crosses an executor or reactive chain, use a propagation mechanism suited to that context carrier.

## 3. Why does switching threads lose context?

Simple example:

~~~java
Observation parent = Observation.start("checkout", registry);

try (Observation.Scope scope = parent.openScope()) {
    executor.submit(() -> {
        // Cannot assume current Observation is still parent.
        log.info("Current Observation on worker: {}",
                registry.getCurrentObservation());
        processPayment();
    });
}
finally {
    parent.stop();
}
~~~

`openScope()` places `parent` into the submitting thread's `ThreadLocal`. `executor.submit()` only hands a `Runnable`/`Callable` to a worker. The worker has its own `ThreadLocal`; it does not automatically inherit values from the submitting thread.

This snippet also has a lifecycle bug: `parent` can be stopped right after submit, before the worker finishes. Even with propagation configured, a child task should not keep using an already-ended parent Observation. Keep the parent alive until the asynchronous work completes, or establish a new trace link matching business boundaries.

## 4. What does Context Propagation provide?

Micrometer Context Propagation provides four components:

| API | Responsibility |
| --- | --- |
| ThreadLocalAccessor | Reads, restores, and clears a `ThreadLocal` value under a stable key. |
| ContextAccessor | Reads and writes data from a map-like context mechanism. |
| ContextRegistry | Registers accessors so the library knows which contexts can be propagated. |
| ContextSnapshot / ContextSnapshotFactory | Captures context values at a point in time and restores them around an execution block. |

Reactor integrates this SPI starting in Reactor Core 3.5.0. When both `reactor-core` and `io.micrometer:context-propagation` are present, `ReactorContextAccessor` is loaded via `ServiceLoader`; the application does not need to manually register an accessor for Reactor Context.

If dependencies are not already provided via a Spring Boot starter or BOM, typically needed artifacts include:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>context-propagation</artifactId>
</dependency>
<dependency>
    <groupId>io.projectreactor</groupId>
    <artifactId>reactor-core-micrometer</artifactId>
</dependency>
~~~

Reactor Context Propagation SPI arrived in Reactor Core 3.5.0; automatic mode arrived in Reactor 3.5.3. Use the Spring Boot/Reactor BOM to select compatible versions rather than upgrading individual artifacts separately.

For Micrometer Observation, `ObservationThreadLocalAccessor` is the built-in accessor to propagate the current Observation. If the application has custom `ThreadLocal`s such as tenant context or custom correlation IDs, register corresponding accessors. `ObservationThreadLocalAccessor` is provided via `ServiceLoader` in compatible Micrometer Observation releases. When using a manually created `ObservationRegistry`, call `setObservationRegistry(...)` so the accessor uses the right registry. Spring Boot typically configures the registry and accessors in its observability infrastructure; avoid registering a duplicate accessor with the same key.

## 5. Propagating context through ExecutorService

For imperative code, use `ContextExecutorService` to capture context at submit time and restore it when the task executes:

~~~java
import io.micrometer.context.ContextExecutorService;
import io.micrometer.context.ContextSnapshotFactory;
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class CheckoutAsyncService {

    private final ObservationRegistry registry;
    private final ExecutorService executor;

    public CheckoutAsyncService(ObservationRegistry registry) {
        this.registry = registry;
        ObservationThreadLocalAccessor.getInstance()
                .setObservationRegistry(registry);

        ExecutorService delegate = Executors.newFixedThreadPool(4);
        ContextSnapshotFactory snapshotFactory =
                ContextSnapshotFactory.builder().build();
        this.executor = ContextExecutorService.wrap(
                delegate, snapshotFactory);
    }

    public CompletableFuture<Void> processAsync() {
        Observation parent = Observation.start("checkout", registry);

        CompletableFuture<Void> future;
        try (Observation.Scope scope = parent.openScope()) {
            future = CompletableFuture.runAsync(() -> {
                if (registry.getCurrentObservation() != parent) {
                    throw new IllegalStateException(
                            "Parent Observation was not propagated");
                }

                Observation.createNotStarted("payment.authorize", registry)
                        .observe(this::authorizePayment);
            }, executor);
        }
        catch (RuntimeException exception) {
            parent.error(exception);
            parent.stop();
            throw exception;
        }

        return future.whenComplete((result, error) -> {
            if (error != null) {
                parent.error(error);
            }
            parent.stop();
        });
    }

    private void authorizePayment() {
        // Execute the work measured by the child Observation.
    }
}
~~~

Here, `executor` must be the wrapped `ContextExecutorService`. The snapshot is captured when the task is submitted inside `parent`'s scope. The `whenComplete` callback is responsible for stopping `parent` after the task completes.

The code above illustrates the principle; in a real application, manage the executor as an application-lifecycle resource, shut it down on application stop, and avoid creating a new executor per request. If a task spawns multiple async branches, `parent` should stop only once all branches belonging to that operation have finished.

## 6. Propagating context with Spring @Async

Spring Framework provides `ContextPropagatingTaskDecorator` starting in Spring Framework 6.1. The decorator captures context when a task is submitted and restores `ThreadLocal` around the task on the worker thread.

Example with a manually configured executor:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncConfiguration {

    @Bean
    TaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("checkout-async-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        executor.initialize();
        return executor;
    }
}
~~~

The `@Async` method must use the right executor:

~~~java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import java.util.concurrent.CompletableFuture;

@Service
class NotificationService {

    @Async("applicationTaskExecutor")
    public CompletableFuture<Void> sendReceipt() {
        deliverReceipt();
        return CompletableFuture.completedFuture(null);
    }

    private void deliverReceipt() {
        // Send or queue the receipt.
    }
}
~~~

With Spring Boot 4.x, Boot's auto-configured executor can enable propagation with:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

With manually configured executors, attach `ContextPropagatingTaskDecorator` directly to that executor. Configuration properties and auto-configuration can vary across Spring Boot lines; check the documentation for your exact version. Spring Boot 3.x may require configuring the decorator manually on the executor used by `@Async`.

`ContextPropagatingTaskDecorator` incurs capture and restoration overhead. If an executor runs millions of tiny tasks, measure overhead under realistic load and propagate only necessary values.

## 7. Registering accessors for custom ThreadLocals

Context Propagation only propagates values that have registered accessors. Example where an application has a tenant context:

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

Registering the accessor:

~~~java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ThreadLocalAccessor;

public final class TenantThreadLocalAccessor
        implements ThreadLocalAccessor<String> {

    public static final String KEY = "application.tenant";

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

Register once at startup:

~~~java
ContextRegistry.getInstance()
        .registerThreadLocalAccessor(new TenantThreadLocalAccessor());
~~~

The zero-argument `setValue()` must clear the current value. Omitting this step can leave the worker thread holding the old tenant after the task ends and reuse that thread for another request.

Do not re-register the same accessor on every request. Keys must be stable and not conflict with other libraries' keys. Do not propagate passwords, access tokens, or sensitive payloads simply because they happen to reside in `ThreadLocal`.

## 8. Which accessors do Observation and Tracing use?

For the current Observation, Micrometer provides:

~~~java
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;

ObservationThreadLocalAccessor.getInstance()
        .setObservationRegistry(observationRegistry);
~~~

This accessor helps Context Propagation restore the current Observation from Reactor Context or snapshots. In Spring Boot applications, use the Boot-managed `ObservationRegistry` and avoid creating a second registry lacking configured handlers.

Micrometer Tracing also provides dedicated accessors for certain cases:

- `ObservationAwareSpanThreadLocalAccessor` for propagating manually created spans outside an Observation's lifecycle.
- `ObservationAwareBaggageThreadLocalAccessor` for propagating application-created baggage.

These two tracing accessors do not replace `ObservationThreadLocalAccessor`. Only register them when the application genuinely uses manual spans/baggage, following the guide for your Micrometer Tracing version.

## 9. Reactor Context is the per-subscription context source

Reactor Context is attached to the subscriber, not to a thread. Schedulers can switch signals to another thread while values in Context travel with the subscription.

`contextWrite` writes a value into Context:

~~~java
Mono<String> pipeline =
        Mono.deferContextual(contextView ->
                Mono.just(contextView.get("request.id")))
            .publishOn(Schedulers.parallel())
            .contextWrite(context -> context.put("request.id", "req-42"));

String requestId = pipeline.block();
~~~

`contextWrite` propagates upward toward upstream operators: operators positioned above `contextWrite` in the chain can read the written value. It is not a shared mutable variable for downstream operators.

Example:

~~~java
Mono.deferContextual(contextView ->
        Mono.just(contextView.getOrDefault("tenant", "missing")))
    .contextWrite(context -> context.put("tenant", "shop-a"));
~~~

The `deferContextual` operator sits upstream of `contextWrite`, so it reads `shop-a`. If placing `contextWrite` elsewhere, sketch out operator order and trace where subscriber context flows.

## 10. How do contextWrite and contextCapture differ?

| Operator | Data source | Purpose |
| --- | --- | --- |
| contextWrite | Values supplied directly by code. | Places Observation, tenant, or correlation data into Reactor Context. |
| contextCapture | `ThreadLocal` at subscription time. | Captures values with registered accessors and writes them into Reactor Context. |

`contextCapture` captures values at subscribe time, not at publisher assembly time. This makes it useful when an external imperative caller constructs a reactive pipeline and subscribes while the scope is still open.

When already inside a WebFlux reactive chain, it is usually better to put the Observation directly into Reactor Context rather than opening a `ThreadLocal` scope and calling `contextCapture`. A publisher can be assembled earlier and subscribed later; clearly distinguish assembly time from subscription time.

## 11. Reactor's two propagation modes

Reactor has two modes when Micrometer Context Propagation is present:

| Mode | Operators restoring ThreadLocal | How to enable |
| --- | --- | --- |
| Limited/default | Primarily inside `handle` and `tap`, if Context holds captured or directly written data. | Default in Reactor. |
| Automatic | Across operators in the reactive chain on thread switches. | `Hooks.enableAutomaticContextPropagation()` or Spring Boot config. |

Limited mode has lower overhead and a narrower restoration scope. If only one section needs to read `ThreadLocal`, using `handle` or an appropriate `tap` may suffice. Operators such as `map` and `doOnNext` are not automatically guaranteed to have `ThreadLocal` populated in limited mode.

Automatic mode restores `ThreadLocal` across thread boundaries in the chain. It must be enabled before creating subscriptions; enabling the hook after a publisher is already subscribed does not affect existing subscriptions.

In automatic mode, Reactor must clear `ThreadLocal` when Context lacks the corresponding key. This cleanup prevents reused threads from leaking the previous subscriber's context to the next subscriber. Do not write code manually setting `ThreadLocal` inside an operator and leaving it behind after the callback.

## 12. Enabling automatic propagation directly in Reactor

For applications not using Spring Boot:

~~~java
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import reactor.core.publisher.Hooks;

public final class ReactorContextConfiguration {

    public static void enable(ObservationRegistry registry) {
        ObservationThreadLocalAccessor.getInstance()
                .setObservationRegistry(registry);
        Hooks.enableAutomaticContextPropagation();
    }
}
~~~

Invoke this configuration once during startup, before the application creates subscriptions. `io.micrometer:context-propagation` must be on the runtime classpath alongside compatible Reactor/Micrometer versions.

Do not call `Hooks.enableAutomaticContextPropagation()` per request. It is a global hook for Reactor, not a per-publisher setting.

## 13. Enabling propagation in Spring Boot

Spring Boot provides a property to select Reactor mode:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

The default is usually `limited`. Set `auto` if the application needs `ThreadLocal` restored throughout reactive chains. Check your Spring Boot version's docs because properties and auto-configuration can vary across release lines.

For `@Async` using the auto-configured executor, Spring Boot 4.x supports opt-in via:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

For manually configured executors, attach `ContextPropagatingTaskDecorator` to that executor itself. Reactor automatic mode does not automatically configure every imperative executor in the application.

## 14. Reading ThreadLocal in limited mode

When automatic mode is not enabled, `handle` and `tap` can restore `ThreadLocal` from Reactor Context if context propagation is present and the value was captured/written into Context:

~~~java
Mono<String> pipeline =
        Mono.delay(Duration.ofMillis(10))
            .handle((value, sink) -> {
                Observation current = registry.getCurrentObservation();
                log.info("Current observation in handle: {}", current);
                sink.next("done");
            })
            .contextWrite(context ->
                    context.put(ObservationThreadLocalAccessor.KEY, parent));
~~~

If you need to read values inside `map` or `doOnNext` in limited mode, read directly from `ContextView` via `deferContextual` or `transformDeferredContextual`, or switch to automatic mode after evaluating overhead.

Do not assume `registry.getCurrentObservation()` is always non-null in every reactive callback. Whenever code needs context, make explicit whether it reads from Reactor Context or a restored `ThreadLocal`.

## 15. Creating an Observation for a reactive pipeline

If the goal is observing the full lifecycle of a `Mono`/`Flux`, use the `reactor-core-micrometer` integration:

~~~java
import io.micrometer.observation.ObservationRegistry;
import reactor.core.observability.micrometer.Micrometer;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Order> observedOrder =
        orderRepository.findById(orderId)
            .name("orders.lookup")
            .tag("source", "repository")
            .publishOn(Schedulers.parallel())
            .map(this::enrich)
            .tap(Micrometer.observation(observationRegistry));
~~~

`Micrometer.observation(registry)` creates an Observation for the reactive sequence lifecycle. `name(...)` names the sequence; `tag(...)` adds low-cardinality tags. Requires `io.projectreactor:reactor-core-micrometer` compatible with Reactor Core.

`Micrometer.observation(...)` and `Micrometer.metrics(...)` serve different purposes. Observation fits when you need an observation lifecycle capable of producing Timers, spans, or other handler behaviors. The metrics tap provides meters for sequence signals and states.

If the publisher is already instrumented by a framework, check before adding another tap to avoid duplicate observations.

## 16. Putting a parent Observation into Reactor Context

When a publisher is created inside a parent Observation and must keep the parent–child relationship, put `parent` into Context using the accessor key:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> childWork(Observation parent) {
    return Mono.fromCallable(() -> "payment-authorized")
            .subscribeOn(Schedulers.boundedElastic())
            .contextWrite(context ->
                    context.put(ObservationThreadLocalAccessor.KEY, parent));
}
~~~

If automatic propagation is enabled, operators upstream of `contextWrite` can see `parent` via `ThreadLocal`. In limited mode, only operators supporting `ThreadLocal` restoration are guaranteed to see it. Regardless of mode, code can still read `parent` directly via `deferContextual`.

Do not use `ThreadLocal` to store `parent` instead of Reactor Context. Reactor Context follows the subscriber and avoids depending on whichever thread runs the signal.

## 17. Creating a child Observation from parent inside a reactive chain

If you need to create a child Observation manually, read `parent` from `ContextView` and attach the parent explicitly:

~~~java
import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> authorize(
        ObservationRegistry registry,
        Mono<String> paymentCall) {

    return Mono.deferContextual(contextView -> {
        Observation parent = contextView.getOrDefault(
                ObservationThreadLocalAccessor.KEY, null);

        Observation child = Observation.createNotStarted(
                "payment.authorize", registry);

        if (parent != null) {
            child.parentObservation(parent);
        }

        child.start();

        return paymentCall
                .subscribeOn(Schedulers.boundedElastic())
                .doOnError(error -> child.error(error))
                .doFinally(signalType -> child.stop())
                .contextWrite(context ->
                        context.put(ObservationThreadLocalAccessor.KEY, child));
    });
}
~~~

`deferContextual` defers creating `child` until subscribe time, when the subscriber's parent context is available. `parentObservation(parent)` creates an explicit parent–child link even when `child` is created inside a callback whose `ThreadLocal` lacks `parent`.

`doFinally` executes on publisher complete, error, or cancel, so `child` stops on every exit path. When using `doOnError`, report the error to the Observation before stopping. Do not call `stop()` immediately after the method returns `Mono`; reactive work has not finished yet.

This example uses `Mono` to focus on a single operation's lifecycle. With `Flux`, clearly decide whether the Observation covers the entire stream or each item. Creating an Observation per element can make span and meter counts grow rapidly.

## 18. Do not wrap a publisher in Observation.observe() and return it

This is a common lifecycle bug:

~~~java
public Mono<Order> findOrder(String id) {
    return Observation.createNotStarted("order.lookup", registry)
            .observe(() -> orderRepository.findById(id));
}
~~~

`observe(...)` starts, opens scope, invokes the supplier, closes scope, and stops as soon as the supplier returns. The supplier above only returns a `Mono` object; it does not wait for the publisher's signals. Thus, the Observation finishes before the reactive query actually runs.

For publishers, use `tap(Micrometer.observation(registry))`, or create the Observation inside `defer`/`deferContextual` and stop it inside `doFinally`.

## 19. Testing context across schedulers

A test should verify both context inside the callback and cleanup after the pipeline finishes:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.publisher.Hooks;
import reactor.core.scheduler.Schedulers;

class ReactorObservationPropagationTest {

    @Test
    void restoresObservationAcrossSchedulerBoundary() {
        ObservationRegistry registry = ObservationRegistry.create();
        ObservationThreadLocalAccessor.getInstance()
                .setObservationRegistry(registry);
        Hooks.enableAutomaticContextPropagation();

        Observation parent = Observation.start("request", registry);
        AtomicReference<Observation> seen = new AtomicReference<>();

        try {
            Mono.just("value")
                    .publishOn(Schedulers.parallel())
                    .doOnNext(value ->
                            seen.set(registry.getCurrentObservation()))
                    .contextWrite(context ->
                            context.put(
                                    ObservationThreadLocalAccessor.KEY,
                                    parent))
                    .block();

            assertThat(seen.get()).isSameAs(parent);
            assertThat(registry.getCurrentObservation()).isNull();
        }
        finally {
            parent.stop();
            Hooks.disableAutomaticContextPropagation();
        }
    }
}
~~~

Reactor's hook is global configuration, so in large test suites enable it once in shared test setup instead of toggling it competitively across parallel tests. The illustrative test above suits standalone execution; if other suites also rely on the hook, share the test environment lifecycle.

## 20. Testing limited mode with handle

If the application keeps limited mode, test whether `handle` callbacks have context restored:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Test
void restoresObservationInsideHandleInLimitedMode() {
    ObservationRegistry registry = ObservationRegistry.create();
    ObservationThreadLocalAccessor.getInstance()
            .setObservationRegistry(registry);

    Observation parent = Observation.start("request", registry);
    AtomicReference<Observation> seen = new AtomicReference<>();

    try {
        Mono.just("value")
                .publishOn(Schedulers.parallel())
                .handle((value, sink) -> {
                    seen.set(registry.getCurrentObservation());
                    sink.next(value);
                })
                .contextWrite(context ->
                        context.put(
                                ObservationThreadLocalAccessor.KEY,
                                parent))
                .block();

        assertThat(seen.get()).isSameAs(parent);
        assertThat(registry.getCurrentObservation()).isNull();
    }
    finally {
        parent.stop();
    }
}
~~~

This test assumes automatic mode is not enabled in the test process. If another test already enabled the automatic hook, isolate the test context or verify the active mode explicitly.

## 21. Testing contextCapture from an imperative caller

When an imperative caller opens a scope and then subscribes to a publisher, `contextCapture()` can capture the current Observation into Reactor Context:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.observation.contextpropagation.ObservationThreadLocalAccessor;
import java.util.concurrent.atomic.AtomicReference;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

@Test
void capturesCurrentObservationAtSubscriptionTime() {
    ObservationRegistry registry = ObservationRegistry.create();
    ObservationThreadLocalAccessor.getInstance()
            .setObservationRegistry(registry);

    Observation parent = Observation.start("request", registry);
    AtomicReference<Observation> seen = new AtomicReference<>();

    try (Observation.Scope scope = parent.openScope()) {
        Mono.just("value")
                .publishOn(Schedulers.parallel())
                .handle((value, sink) -> {
                    seen.set(registry.getCurrentObservation());
                    sink.next(value);
                })
                .contextCapture()
                .block();

        assertThat(seen.get()).isSameAs(parent);
    }
    finally {
        parent.stop();
    }
}
~~~

`contextCapture()` captures at subscription time, so the scope must still be open when `block()` or `subscribe()` performs the subscription. Do not assemble the publisher inside a scope, close the scope before subscription begins, and expect the old value to still be captured.

## 22. Reading context with deferContextual instead of ThreadLocal

If code only needs to read data from a reactive chain, reading Reactor Context directly is usually clearer:

~~~java
Mono<String> tenantAwareCall =
        Mono.deferContextual(contextView -> {
            String tenant = contextView.get("tenant");
            return customerRepository.findByTenant(tenant);
        })
        .contextWrite(context -> context.put("tenant", "shop-a"));
~~~

There is no need to enable automatic propagation just to read a value already in Context. Use `ThreadLocal` restoration when an existing imperative library must access current context via a `ThreadLocal` API.

## 23. Checking parent–child relationships, not just trace IDs

A trace ID appearing in logs does not prove the parent–child relationship is right. Also check:

- Child spans have a parent span ID pointing to the expected parent span.
- The parent span has not ended before child work finishes if the design requires nested spans.
- Child spans are created inside the right Observation/trace context.
- Baggage is present on worker threads when the accessor is registered.
- No unexpected new spans are created at scheduler or executor boundaries.

Seeing the same trace ID with a different span ID can be a valid child relationship. If the trace ID changes and a new trace begins, parent context may have been lost or an instrumentation component may be starting a root span.

## 24. Checking baggage and manually created spans

Observations and spans are not strictly identical. A span can be created manually with `Tracer` without a corresponding Observation. In that case, `ObservationThreadLocalAccessor` alone may not be enough to propagate spans or baggage.

With Micrometer Tracing, register the appropriate accessors:

~~~java
import io.micrometer.context.ContextRegistry;
import io.micrometer.observation.ObservationRegistry;
import io.micrometer.tracing.Tracer;
import io.micrometer.tracing.contextpropagation.ObservationAwareBaggageThreadLocalAccessor;
import io.micrometer.tracing.contextpropagation.ObservationAwareSpanThreadLocalAccessor;

ContextRegistry contextRegistry = ContextRegistry.getInstance();

contextRegistry.registerThreadLocalAccessor(
        new ObservationAwareSpanThreadLocalAccessor(observationRegistry, tracer));

contextRegistry.registerThreadLocalAccessor(
        new ObservationAwareBaggageThreadLocalAccessor(observationRegistry, tracer));
~~~

Exact constructors and initialization depend on the Micrometer Tracing version. Use the accessors supplied by the Brave or OpenTelemetry bridge and do not copy trace IDs into a custom `ThreadLocal` yourself.

Boot configuring Observation propagation does not mean every baggage item created manually via the `Tracer` API is registered too. If baggage disappears after a thread switch, check `ObservationAwareBaggageThreadLocalAccessor` separately and register it per your Micrometer Tracing version's docs.

## 25. Common mistakes when using Reactor Context

| Mistake | Symptom | Resolution |
| --- | --- | --- |
| Only opening Observation.Scope before publishOn | Thread after scheduler has no current Observation. | Put Observation in Reactor Context and enable the appropriate propagation mode. |
| Assuming subscribeOn/publishOn propagate ThreadLocal | Context disappears after thread switch. | Use Context Propagation; schedulers only decide where code runs. |
| Placing contextWrite in the wrong position | `deferContextual` cannot find the key. | Remember `contextWrite` takes effect upward (upstream). |
| Using contextCapture without an open scope | Context snapshot lacks Observation. | Open scope at subscription time or use `contextWrite` directly. |
| Enabling hook after publisher has subscribed | Existing subscriptions lack automatic propagation. | Enable the hook at startup before subscriptions are created. |
| Using limited mode while reading ThreadLocal in map | Callback has no current Observation. | Read `ContextView`, use `handle`/`tap`, or choose `auto` mode. |
| Creating child before reading parent context | Child becomes a root span. | Use `deferContextual` and `parentObservation(parent)`. |
| Stopping Observation right when returning Mono | Timer/span ends too early. | Stop in `doFinally` or use `Micrometer.observation`. |
| Keeping scope open across a reactive pipeline | Scope closes on the wrong thread or `ThreadLocal` leaks. | Scopes only wrap synchronous callbacks; use Reactor Context across signals. |
| Propagating Observation while forgetting baggage accessor | Trace ID exists, yet baggage is lost. | Register required span/baggage accessors. |
| Accessor fails to clear ThreadLocal | Later requests inherit stale context. | Implement zero-arg `setValue()` to clear/remove. |
| Creating an Observation per item | Span count and overhead spike. | Choose measurement boundary: whole stream vs. per item. |

## 26. Step-by-step diagnostic workflow

When Observation relationships are lost, check in order:

1. **Verify the Observation is created.** Check whether the registry is no-op, predicates reject it, and handlers are registered.
2. **Identify context-switching boundaries.** Find `Executor`, `@Async`, `CompletableFuture`, `subscribeOn`, `publishOn`, `flatMap`, callbacks, or message listeners.
3. **Identify context carriers.** Is code using `ThreadLocal`, Reactor Context, or a framework-specific context?
4. **Check accessors.** Do Observation, span, baggage, and custom `ThreadLocal`s have corresponding accessors?
5. **Check propagation mode.** Is Reactor in `limited` or `auto`? Is the Spring Boot property right? Was the hook enabled before subscription?
6. **Check capture/write placement.** Does `contextCapture()` run while the scope is still open? Is `contextWrite()` positioned where upstream operators read it?
7. **Check parent–child linking.** Is the child Observation created while `parent` is active or linked explicitly via `parentObservation(parent)`?
8. **Check lifecycle.** Are parent and child stopped too early or forgotten on cancel/error?
9. **Check cleanup.** Is `ThreadLocal` restored to its previous value and cleared when Context lacks the key?
10. **Check load and performance.** When automatic propagation is enabled, measure CPU/latency/throughput and allocations under representative load.

## 27. Choosing a propagation approach by scenario

| Scenario | Appropriate approach |
| --- | --- |
| Synchronous code on a single thread | `Observation.observe(...)` or `Observation.scoped(...)`. |
| ExecutorService / CompletableFuture | `ContextExecutorService.wrap(...)` or `ContextSnapshot.wrap(...)`. |
| Spring `@Async` | `ContextPropagatingTaskDecorator` on executor; use property if Boot auto-config supports it. |
| Reactive code only needing to pass data | Reactor Context and `contextWrite`. |
| Imperative caller starting a reactive subscription | `contextCapture()` while scope is open, or write Context explicitly. |
| Reactive chain needing ThreadLocal across many operators | Automatic context propagation. |
| Only needing ThreadLocal in `handle`/`tap` | Limited/default mode may be enough. |
| Measuring a whole reactive sequence | `tap(Micrometer.observation(registry))`. |
| Creating a child Observation inside a reactive chain | `deferContextual` + `parentObservation(parent)` + `doFinally`. |

## 28. Performance and security considerations

Context propagation has a cost. Every thread switch or operator invocation may need to capture, read, restore, and clear context. Automatic mode is convenient, yet is not automatically the fastest for every pipeline.

Do:

- Register accessors only for contexts that actually need propagation.
- Measure overhead with production-like load and operator counts.
- Use Reactor Context directly when possible, avoiding unnecessary `ThreadLocal` reads.
- Keep tasks and callbacks short; do not put blocking I/O on the event loop.
- Ensure accessors clear `ThreadLocal` when no value is present.
- Keep parent/child lifecycles clear and stop Observations on the right signals.

Avoid:

- Using `InheritableThreadLocal` as a substitute for context propagation in thread pools.
- Copying all MDC or every `ThreadLocal` indiscriminately without key control.
- Placing access tokens, session secrets, or personal data into contexts used for logging/tracing.
- Enabling global hooks from per-request code.
- Opening an Observation scope on one thread and closing it on another thread.
- Calling `block()` on a WebFlux event loop to inspect or "hold" context.

## 29. Pre-release checklist

- [ ] Accurately identified thread-switch or subscription boundaries.
- [ ] Distinguished Observation, Scope, `ThreadLocal`, and Reactor Context.
- [ ] Registered accessors for Observation and required custom `ThreadLocal`s.
- [ ] Imperative executors are wrapped or configured with a `TaskDecorator`.
- [ ] Reactor Context holds the Observation key when reactive chains need a parent.
- [ ] Selected `limited` or `auto` mode based on real requirements.
- [ ] Hook or Spring Boot property is enabled prior to subscription.
- [ ] `contextCapture` is used only when subscription needs to capture an active `ThreadLocal`.
- [ ] `contextWrite` is placed appropriately upstream of operators that read it.
- [ ] Child Observations are properly linked to their parent.
- [ ] Publishers are not wrapped with `Observation.observe()` in a way that stops before the stream completes.
- [ ] Observations are stopped on complete, error, and cancel.
- [ ] `ThreadLocal` is restored and cleared so it does not leak across requests.
- [ ] Verified trace ID, span ID, parent span ID, and baggage.
- [ ] Measured propagation overhead under production-like load.

Losing observation relationships on thread switches usually stems from using `ThreadLocal` beyond a single thread's scope. For executors, use snapshots/decorators to restore context around tasks. For Reactor, store data in Reactor Context and restore `ThreadLocal` only where needed. When creating child Observations, preserve parent links explicitly and tie `stop` to the asynchronous lifecycle. Those three practices keep traces, logs, and metrics describing the exact same operation across threads and operators.

## References

- [Micrometer Observation - Instrumentation and Context Propagation](https://docs.micrometer.io/micrometer/reference/observation/instrumenting.html)
- [Micrometer Context Propagation - Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html)
- [Micrometer Context Propagation - Examples](https://docs.micrometer.io/context-propagation/reference/usage.html)
- [Micrometer Tracing - Configuring with Micrometer Observation](https://docs.micrometer.io/tracing/reference/configuring.html)
- [Project Reactor - Context-Propagation Support](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html)
- [Project Reactor - Exposing Reactor Metrics and Observations](https://projectreactor.io/docs/core/release/reference/metrics.html)
- [Spring Boot - Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html)
- [Spring Framework - ContextPropagatingTaskDecorator Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html)

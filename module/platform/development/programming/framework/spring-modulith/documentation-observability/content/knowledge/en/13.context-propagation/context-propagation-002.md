# Propagating Observations Across Threads

> **Chapter:** Context propagation  
> **Context:** Spring Modulith Documentation & Observability — preserving correlation between observations, module entry spans, and log context when a request offloads work to an executor or asynchronous task in a Spring Boot application.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why the current observation is typically accessed via `ThreadLocal` and why it does not automatically follow a task onto another thread.
2. Distinguish context propagation from passing business parameters, cloning objects, and distributed tracing over the network.
3. Describe the roles of `ThreadLocalAccessor`, `ContextRegistry`, `ContextSnapshot`, and `ContextSnapshotFactory` in Micrometer Context Propagation.
4. Configure `ContextPropagatingTaskDecorator` on `ThreadPoolTaskExecutor` and use the right executor for `@Async`/`CompletableFuture`.
5. Proactively capture and restore context when you must use a plain Java `Executor`.
6. Inspect the current observation in a worker thread and diagnose cases where traces break or context leaks between tasks.
7. Distinguish imperative thread boundaries from Reactor Context and message/network boundaries.

## 2. Why Are Observations Lost When Switching Threads?

In a Spring Boot application, a request usually starts on the HTTP handler thread. Spring MVC, Micrometer Tracing, and logging integrations can attach the current observation/span to the thread via a `ThreadLocal`-based scope.

When code runs synchronously, calls to another module stay on the same thread:

~~~text
HTTP request thread
  └── orders.placeOrder()
        └── payments.authorize()
~~~

The current observation can be read directly by interceptors and instrumentation. But when dispatching work to an executor:

~~~text
HTTP request thread                    Worker thread
  orders.placeOrder()                     |
       |                                  |
       +---- executor.execute(task) ----> |
                                          +-- payments.authorize()
~~~

The worker thread has its own `ThreadLocal` storage. Java does not automatically copy values attached to the submitting thread over to the receiving thread. Therefore, if you only call:

~~~java
executor.execute(() -> paymentApi.authorize(orderId));
~~~

business code may run fine, yet the current observation, trace context, or MDC may no longer be present in the worker. Common consequences:

- The worker's module entry span lacks the expected parent/child relationship.
- The trace splits into two trees or the worker fails to create a linked span.
- Worker logs are missing `traceId`/`spanId` even though request logs have them.
- Metadata such as tenant or correlation context disappears.

This is a **context propagation** problem. It does not necessarily break business logic; it degrades observability and correlation across processing steps.

## 3. Observation Scope and ThreadLocal

Micrometer Observation has a lifecycle consisting of creating an observation, starting it, opening a scope, running code, closing the scope, and stopping the observation. When a scope is opened, the current observation is placed in thread-local context so inner instrumentation can access it:

~~~java
Observation observation =
    Observation.start("orders.place", observationRegistry);

try (Observation.Scope scope = observation.openScope()) {
    // Within this block, observation is the current observation
    orderService.placeOrder(orderId);
}
finally {
    observation.stop();
}
~~~

In regular application code, you can use `observation.observe(...)` to manage the lifecycle more concisely. The example above makes it clear that **a scope only exists on the thread that opened it**.

Each thread has its own `ThreadLocal` values; thread pools also reuse workers for many different tasks. If one task sets a `ThreadLocal` value and fails to clean it up, a subsequent task can see stale data.

~~~mermaid
flowchart TB
    A["Request thread<br/>ThreadLocal = Observation A"] --> B["Submit task"]
    B --> C["Worker thread<br/>Separate ThreadLocal"]
    C --> D{"Context propagation?"}
    D -->|"No"| E["Current observation missing<br/>or incorrect"]
    D -->|"Yes"| F["Restore snapshot onto worker"]
    F --> G["Create child span / logs with trace context"]
    G --> H["Close scope and restore previous state"]
~~~

**Key point:** opening a scope on the request thread does not automatically make that observation visible to other threads. You need a capture-and-restore mechanism at the task handoff boundary.

## 4. What Does Micrometer Context Propagation Include?

The `io.micrometer:context-propagation` library provides an intermediary layer across different context types:

| Component | Role | Question it answers |
| --- | --- | --- |
| `ThreadLocalAccessor<T>` | Reads, sets, and clears a specific `ThreadLocal` value | How do we retrieve/restore this value? |
| `ContextAccessor` | Reads/writes map-like or equivalent context structures | How do we interact with non-`ThreadLocal` contexts? |
| `ContextRegistry` | Registers accessors so the library knows which context types can be propagated | Which values are allowed to be captured? |
| `ContextSnapshot` | Holds a snapshot of captured values and provides restore/wrap operations | Which values need to travel to the execution site? |
| `ContextSnapshotFactory` | Creates snapshots according to the registry and capture rules | Which configuration governs context capture? |

A snapshot only captures values that **registered accessors** know how to read. It does not scan and copy every `ThreadLocal` in the JVM.

For example, suppose an application has:

- Observation/tracing context integrated by Micrometer libraries.
- MDC/logging context supported by a logging bridge.
- A custom tenant context built by the application.

To propagate the custom tenant context, the application must provide a corresponding `ThreadLocalAccessor`. Without an accessor, `ContextSnapshot` does not know how to read and restore that value.

## 5. The Capture → Submit → Restore → Cleanup Lifecycle

Propagating context across an executor consists of four steps:

1. **Capture:** retrieve the current context values on the submitting thread while the observation is still in scope.
2. **Submit:** submit the wrapped task or submit the task through a decorated executor.
3. **Restore:** before running the task, place the captured values into the worker's local context.
4. **Cleanup:** when the task completes, close the scope to restore or remove the values that were set, avoiding impact on the next task.

~~~mermaid
sequenceDiagram
    participant Request as Request thread
    participant Snapshot as ContextSnapshot
    participant Executor as TaskExecutor
    participant Worker as Worker thread
    Request->>Snapshot: captureAll() inside observation scope
    Request->>Executor: submit wrapped task
    Executor->>Worker: run decorated Runnable
    Worker->>Snapshot: setThreadLocals()
    Note over Worker: Current observation/trace context is restored
    Worker->>Worker: Execute business code
    Worker->>Snapshot: close Scope
    Note over Worker: Restore pre-task ThreadLocal state
~~~

Capture timing matters. If you capture after the request scope has closed, the snapshot may no longer contain the observation to propagate. Therefore, capture must happen **on the submitting side and before submission**.

## 6. The Simple Spring Way: ContextPropagatingTaskDecorator

Spring Framework has provided `ContextPropagatingTaskDecorator` since **Spring Framework 6.1**. This decorator wraps tasks and uses Micrometer Context Propagation to restore registered context values when the task executes on another thread.

For an executor configured by your application, attach the decorator directly:

~~~java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
public class AsyncConfiguration {

    @Bean("contextAwareExecutor")
    ThreadPoolTaskExecutor contextAwareExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("context-aware-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
~~~

Here:

- `ThreadPoolTaskExecutor` is an executor whose lifecycle is managed by Spring.
- `setTaskDecorator(...)` applies the wrapper to tasks submitted through **this executor**.
- `ContextPropagatingTaskDecorator` uses the default factory to capture/restore registered contexts.
- `threadNamePrefix` only helps with log reading and diagnostics; the thread name does not propagate observations by itself.

The decorator incurs overhead because it must capture and restore context. For tiny, very high-volume tasks, measure actual performance before applying it universally.

### 6.1. Using the Configured Executor with `@Async`

Enable async support and specify the right executor:

~~~java
package com.example.shop.payments;

import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class PaymentWorker {

    @Async("contextAwareExecutor")
    public CompletableFuture<String> authorize(String orderId) {
        // Executed on an executor with ContextPropagatingTaskDecorator.
        // Module instrumentation and tracing can read the restored context.
        String result = "AUTHORIZED:" + orderId;
        return CompletableFuture.completedFuture(result);
    }
}
~~~

The configuration class must enable `@EnableAsync`:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncMethodConfiguration {
}
~~~

The `@Async` call must go through the Spring proxy, for instance from another bean. Calling `this.authorize(...)` directly inside the same bean typically bypasses the async interceptor, so the task does not run through the executor as expected.

### 6.2. With Spring Boot's Auto-Configured AsyncTaskExecutor

In Spring Boot versions that expose the `spring.task.execution.propagate-context` property (documented in Spring Boot 4.x), you can enable propagation for the **auto-configured AsyncTaskExecutor**:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

This property defaults to `false`. It applies to Boot's auto-configured executor; do not assume that a custom executor or an `ExecutorService` created by another library is automatically wrapped.

For Spring Boot 3.x lines, check the exact reference guide for your version. The explicit approach for custom executors is attaching `ContextPropagatingTaskDecorator` directly as shown in section 6. Do not copy Boot 4.x properties into a 3.x application if that version's configuration metadata does not support them.

## 7. Propagating Context with a Plain Java Executor

Not every executor is a `ThreadPoolTaskExecutor`. When you must use `java.util.concurrent.Executor` or a library that creates its own pool, you can explicitly use `ContextSnapshotFactory` and `ContextSnapshot`.

First, create the factory:

~~~java
import io.micrometer.context.ContextSnapshotFactory;

ContextSnapshotFactory snapshotFactory =
    ContextSnapshotFactory.builder().build();
~~~

On the submitting side, capture a snapshot while the observation is active:

~~~java
import io.micrometer.context.ContextSnapshot;
import java.util.concurrent.Executor;

void submitPayment(Executor executor, String orderId) {
    ContextSnapshot snapshot = snapshotFactory.captureAll();

    executor.execute(snapshot.wrap(() -> {
        paymentApi.authorize(orderId);
    }));
}
~~~

`snapshot.wrap(Runnable)` returns a wrapped `Runnable`: when executed, the snapshot sets the `ThreadLocal` values on the worker, invokes the task, and automatically closes the scope after the task finishes. You can use it directly:

~~~java
executor.execute(snapshot.wrap(() -> performBackgroundWork()));
~~~

Or with a `Callable`:

~~~java
Future<String> result = executorService.submit(
    snapshot.wrap(() -> calculateResult())
);
~~~

**Do not create a snapshot once at application startup and reuse it for every request.** A snapshot must be captured separately at submission time for each task; otherwise, you may propagate the wrong context from an earlier request.

### 7.1. Using `wrapExecutor(...)`

Micrometer also lets you create an executor wrapper:

~~~java
ContextSnapshot snapshot = snapshotFactory.captureAll();
Executor contextAware = snapshot.wrapExecutor(delegateExecutor);

contextAware.execute(() -> paymentApi.authorize(orderId));
~~~

In this example, the wrapper carries **the snapshot just captured** for tasks submitted through it. If context changes between requests, create the wrapper/snapshot at each request boundary or use a task decorator that captures per submission. Do not keep a wrapper holding request A's snapshot and reuse it for request B.

## 8. When the Application Defines Custom ThreadLocals

Library-supported contexts may already have accessors registered. For custom `ThreadLocal`s, you need to define how to read, write, and clear them.

Example of a simple tenant context:

~~~java
package com.example.shop.context;

public final class TenantContext {

    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();

    private TenantContext() {
    }

    public static String get() {
        return CURRENT.get();
    }

    public static void set(String tenantId) {
        CURRENT.set(tenantId);
    }

    public static void clear() {
        CURRENT.remove();
    }
}
~~~

Corresponding accessor:

~~~java
package com.example.shop.context;

import io.micrometer.context.ThreadLocalAccessor;

public final class TenantThreadLocalAccessor
        implements ThreadLocalAccessor<String> {

    public static final String KEY = "shop.tenant";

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

Register the accessor once during startup:

~~~java
import io.micrometer.context.ContextRegistry;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class TenantContextPropagationConfiguration {

    TenantContextPropagationConfiguration() {
        ContextRegistry.getInstance()
            .registerThreadLocalAccessor(new TenantThreadLocalAccessor());
    }
}
~~~

Once the accessor is registered, `ContextSnapshotFactory.captureAll()` can capture the `shop.tenant` value alongside other contexts that have accessors. The zero-argument `setValue()` method must clear the value so that when the scope closes, the worker thread is returned to a clean state.

**Note:** the global registry outlives individual test/application contexts within the same JVM. In test environments, avoid repeatedly registering multiple accessors with the same key; have a cleanup strategy or use a dedicated registry if test isolation requires it.

## 9. End-to-End Example: orders Offloading to payments

Suppose the `orders` module handles a request and offloads the payment step to an executor:

~~~java
package com.example.shop.orders;

import com.example.shop.payments.PaymentWorker;
import java.util.concurrent.CompletableFuture;
import org.springframework.stereotype.Service;

@Service
public class OrderService {

    private final PaymentWorker paymentWorker;

    public OrderService(PaymentWorker paymentWorker) {
        this.paymentWorker = paymentWorker;
    }

    public CompletableFuture<String> placeOrder(String orderId) {
        // Perform validation and save the order within an appropriate transaction.
        return paymentWorker.authorize(orderId);
    }
}
~~~

Expected processing flow:

~~~mermaid
sequenceDiagram
    participant HTTP as HTTP request thread
    participant Orders as orders module
    participant Executor as contextAwareExecutor
    participant Payments as payments worker
    HTTP->>Orders: placeOrder(orderId)
    Note over HTTP,Orders: Current observation / trace context
    Orders->>Executor: @Async authorize(orderId)
    Note over Executor: Capture context on submit
    Executor->>Payments: Restore context, run task
    Note over Payments: payments module entry span has parent context
    Payments-->>HTTP: CompletableFuture completion
~~~

If `PaymentWorker` is a Spring bean, the `@Async` method is invoked through its proxy, and the executor has the decorator attached, the observation/tracing context can be restored on the worker. When the `payments` module has appropriate instrumentation, the module entry span can connect to the active trace.

**Do not treat propagation as extending the request lifecycle.** The worker may start after the HTTP response has been sent or after the parent span has ended. For long-running background work, retries, or durably persisted jobs, consider starting a new trace with correlation/links rather than forcing an independent task to live inside the old request scope.

## 10. CompletableFuture and Multiple Executors

Calling `CompletableFuture.supplyAsync(...)` without specifying an executor uses the default common pool. The common pool does not automatically use the decorator you configured on `contextAwareExecutor`.

Explicitly pass the context-propagating executor:

~~~java
CompletableFuture
    .supplyAsync(() -> loadOrder(orderId), contextAwareExecutor)
    .thenApplyAsync(this::calculateTotal, contextAwareExecutor)
    .thenAcceptAsync(this::saveResult, contextAwareExecutor);
~~~

Every stage with an `Async` suffix must be checked for the actual executor it uses. If a stage falls back to the common pool or another undecorated pool, context can be lost right at that boundary.

A stage without an `Async` suffix may run on the thread that completed the previous stage or the thread attaching the callback; do not rely on a specific thread to preserve `ThreadLocal`. If logic requires a consistent context at each stage, use a decorated executor for async stages and verify the actual traces.

### 10.1. Do Not Blindly Share One Executor for Everything

In a large application, there may be:

- An executor for HTTP async handling.
- An executor for business `@Async` methods.
- An executor for the event multicaster.
- An executor for scheduled tasks.
- Dedicated executors created by clients or libraries.

A decorator applies only to **the executor it is attached to**. Document clearly which executor handles which tasks, and avoid assuming that a single decorator bean automatically wraps every thread in the JVM.

## 11. Async Event Listeners and Spring Modulith

Spring Modulith can publish events between application modules. Listeners can run asynchronously or after transaction commit. If an event listener uses a dedicated executor, inspect propagation on **the listener's actual executor**.

For an `@EventListener` using `@Async`:

~~~java
@Component
class NotificationListener {

    @Async("contextAwareExecutor")
    @EventListener
    void on(OrderPlaced event) {
        notificationService.send(event.orderId());
    }
}
~~~

Requirements for context propagation to work:

1. Async support is enabled and the listener invocation is handled by a decorated executor.
2. The observation/trace context is still capturable at the moment the task is submitted.
3. The contexts to propagate have appropriate accessors.
4. Event handling, transaction behavior, and listener invocation timing align with your trace-correlation goals.

**The Event Publication Registry is not a context snapshot.** The registry tracks publications and listener completion state; a snapshot holds in-memory context to cross an execution boundary. If a publication is retried after a restart or processed by another instance, an in-memory snapshot from the original JVM cannot survive restarts or cross the network by itself.

For durable events or message brokers, propagate trace context via protocol metadata/headers (such as W3C Trace Context), then extract it on the consumer side. For tasks replayed after a long delay, a new trace with correlation or a span link usually represents causality more clearly.

## 12. Distinguishing Executor Threads from Reactor Pipelines

Reactor has a different context model. `Reactor Context` is attached to a subscription/subscriber, not pinned to a single thread. Operators like `publishOn` or `subscribeOn` can switch threads while `Reactor Context` stays with the subscription.

Spring Boot lets you choose the mode for propagating `ThreadLocal` into Reactor operators via:

~~~yaml
spring:
  reactor:
    context-propagation: auto
~~~

Common modes:

| Mode | Behavior |
| --- | --- |
| `limited` (Reactor's default in many current configurations) | Restores `ThreadLocal` at selected supported operators like `handle` and `tap`, when context has been captured |
| `auto` | Restores `ThreadLocal` from Reactor Context across operators and thread boundaries of the reactive chain |

In the default mode, `contextCapture()` can capture `ThreadLocal`s with registered accessors into Reactor Context upon subscription. When you need to read business metadata inside a pipeline, prefer reading from Reactor Context via `deferContextual(...)` instead of assuming `ThreadLocal` is always populated.

Reactor's automatic mode applies only to **subscriptions created after the mode is enabled**. It also carries restore/cleanup overhead; benchmark it with realistic workloads. Reactor configuration does not replace `ContextPropagatingTaskDecorator` for a standalone imperative executor.

## 13. What Context Propagation Does Not Do

| Misconception | Reality |
| --- | --- |
| "Copies every ThreadLocal from the submitting thread" | Only values with registered accessors are captured |
| "Deep-copies every object in context" | A snapshot is not a serialization/cloning mechanism for business objects |
| "Propagating orderId removes the need for method parameters" | Business data must still be passed via parameters/event payloads/explicit contracts |
| "One executor's decorator applies to all executors" | Only tasks submitted through the decorated executor are wrapped |
| "Context snapshots cross Kafka/HTTP or restarts" | Snapshots are in-memory data; cross-process requires headers/metadata and protocol propagation |
| "Every async job must be a child span of the HTTP request" | Background work may need a new trace, correlation, or span link |
| "Having the same traceId guarantees a direct parent–child relationship" | You must inspect span parents/links and execution timing |
| "Having a ThreadLocal value on a worker is safe" | Context must be properly restored and cleaned up to avoid leaking data between tasks |

### 13.1. Snapshots Do Not Replace Business Data

Do not use Observation, MDC, or custom `ThreadLocal`s as the sole source of truth for `orderId`, `tenantId`, or business permissions. Values required for correct processing must be passed explicitly via method parameters, commands, event payloads, or storage mechanisms with clear contracts.

Context propagation is a vehicle for **execution/observability context**; it is not a data store or an authorization mechanism.

### 13.2. Preventing Context Leakage Between Requests

Thread pools reuse workers. If a task sets a `ThreadLocal` value and does not remove it, the next task can see the previous task's value. `ContextSnapshot.setThreadLocals()` and `ContextPropagatingTaskDecorator` create a scope with cleanup that restores the previous state.

Avoid this manual anti-pattern:

~~~java
// Avoid: does not guarantee ThreadLocal cleanup if the task fails.
executor.execute(() -> {
    TENANT.set(tenantId);
    performWork();
});
~~~

If you must manage a `ThreadLocal` manually, use `try/finally` to restore/remove it. However, for contexts that already have an accessor, use snapshots/decorators instead of reimplementing this lifecycle yourself.

## 14. Verifying Propagation with Tests

An integration test can verify the current observation inside a worker:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.concurrent.Future;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@SpringBootTest
class ContextPropagationIntegrationTest {

    @Autowired ObservationRegistry registry;
    @Autowired ThreadPoolTaskExecutor contextAwareExecutor;

    @Test
    void currentObservationIsRestoredOnWorkerThread() throws Exception {
        Observation parent = Observation.start("test.request", registry);

        try (Observation.Scope scope = parent.openScope()) {
            Future<Observation> current = contextAwareExecutor.submit(
                registry::getCurrentObservation
            );

            assertThat(current.get()).isSameAs(parent);
        }
        finally {
            parent.stop();
        }
    }
}
~~~

The test assumes `contextAwareExecutor` is the exact bean equipped with `ContextPropagatingTaskDecorator`. It tests **observation context** on the worker; it does not yet prove that an exporter sent the span to a backend.

A stronger test suite can also cover:

1. Comparing the same task when the executor has no decorator versus when it has the decorator.
2. Verifying that a custom tenant `ThreadLocal` with an accessor is restored and reverts to its prior state after the task.
3. Creating a child observation in the worker and verifying trace context/parent relationships with a test tracer.
4. Running multiple consecutive tasks on the same pool to detect leaked context from earlier requests.
5. For async event listeners, verifying the actual executor and submission timing—not just that the listener was invoked.

**Note:** auto-configuration in tests can differ from production. If tests lack a `MeterRegistry` or tracer, enable test observability appropriate for your Spring Boot version; do not treat the absence of an exporter in tests as proof that the decorator failed to work.

## 15. Diagnosing Lost Observations

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Worker does not see current observation | Executor is undecorated or task runs on a different pool | Check the actual bean/executor used |
| Request log has `traceId` but worker log does not | MDC/tracing context is not captured/restored | Check accessors, decorator, and scope |
| `@Async` does not run on configured executor | Wrong qualifier, missing `@EnableAsync`, self-invocation bypassing proxy | Check call path and bean name |
| `CompletableFuture` loses trace at a later stage | A stage uses common pool or another executor | Pass the context-propagating executor to async stages |
| Custom `ThreadLocal` is not propagated | Missing `ThreadLocalAccessor` registration or mismatched key | Check `ContextRegistry` and accessor |
| Later task sees previous task's tenant/trace | Custom `ThreadLocal` not cleaned up, wrapper did not close scope | Use snapshot scope, verify zero-arg `setValue()` clears properly |
| Captured observation is empty | Captured after parent scope closed or submitted outside scope | Capture right before submit while context is active |
| Span exists without expected parent | Trace context not propagated, or task needs a new trace/link | Check `traceparent`, executor, async lifecycle |
| Background job span outlives the request | Task executes after request completion | Review trace model: parent context, new trace, or span link |
| Reactor operator does not see `ThreadLocal` | `limited` mode, missing `contextCapture`, or unsupported operator | Use Reactor Context; check `spring.reactor.context-propagation` |
| Context has values but no span in backend | Sampling, exporter, collector, or tracing handler | Check tracing pipeline independently |
| Tiny tasks slow down after adding decorator | Capture/restore overhead dominates short task duration | Benchmark, consider batching or explicit parameters |

When investigating, follow the chain: **capture point → target executor → decorator/wrapper → accessor → scope restore → instrumentation/tracing backend**. This isolates propagation issues from observation creation or trace export issues.

## 16. Hands-On Exercise: Connecting Traces Across an Executor

**Scenario:** a Spring Boot application has `orders` and `payments` modules. An HTTP request calls `OrderService.placeOrder()`; the service dispatches work to `PaymentWorker.authorize()` using `@Async`. The goal is to verify that the `payments` module entry span still has trace context linked to the request.

Steps:

1. Configure Spring Modulith observability and a tracing pipeline in a test environment.
2. Create a `ThreadPoolTaskExecutor` with `ContextPropagatingTaskDecorator`, named `contextAwareExecutor`.
3. Enable `@EnableAsync` and apply `@Async("contextAwareExecutor")` on the `payments` bean.
4. Send an order-creation request and inspect the trace backend first with an undecorated executor to establish a baseline.
5. Enable the decorator and send an equivalent request; locate the `payments` module entry span and inspect `traceId`, parent relationship, timing, and thread name if logged.
6. Add a custom `ThreadLocalAccessor` for tenant ID with two values `TENANT_A` and `TENANT_B`; interleave tasks to verify there is no cross-task mixing.
7. Try `CompletableFuture.supplyAsync(...)` without specifying an executor and observe the difference; then pass the decorated executor.
8. Create an `@Async` event listener using the same executor and inspect when the listener is submitted relative to the transaction/request.
9. Test a job that runs significantly longer than the request; explain when to use a new trace or span link instead of treating the parent HTTP scope as still alive.

Sample results table:

| Test | Observed result | Conclusion |
| --- | --- | --- |
| Undecorated executor | Worker may not see current observation | `ThreadLocal` does not propagate automatically |
| Decorated executor | Worker sees captured context | `TaskDecorator` restores context |
| Two tenants interleaved | Each task sees its corresponding tenant, no mixing | Accessor and cleanup are correct |
| `CompletableFuture` using common pool | Context can be lost at that stage | Must specify the appropriate executor |
| Trace backend | `payments` module span has related context when propagation is configured properly | Module operations can be linked in one trace |
| Durable/retried event | Parent request scope is not present by default | Requires appropriate trace metadata/links |

**Completion criteria:** ability to explain why observations are lost across threads, configure the decorator, verify current observation on a worker, prove cleanup using consecutive tasks, and distinguish thread propagation from distributed trace propagation.

## 17. Key Takeaways

To propagate observations across threads, think in terms of this cycle:

~~~text
Capture on the submitting thread
        ↓
Submit via a decorated/wrapped executor
        ↓
Restore context on the worker
        ↓
Run operation and instrumentation
        ↓
Close scope, restore thread state
~~~

Spring Framework provides `ContextPropagatingTaskDecorator`; Micrometer Context Propagation provides accessors, registries, and snapshots; Spring Boot integrates them with observation, logging, and tracing. With Spring Modulith, this mechanism helps keep module entry spans correlated when a call is offloaded to an executor. For tasks crossing a message broker or another process, protocol-level propagation and separate metadata are required.

### References

- [Spring Boot — Observability: Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html) — propagation properties for the auto-configured executor and Reactor.
- [Spring Framework — ContextPropagatingTaskDecorator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html) — decorator for observation/logging context, available since Spring Framework 6.1.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html) — `TaskExecutor`, `TaskDecorator`, and `@Async`.
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html) — `ThreadLocalAccessor`, `ContextAccessor`, `ContextRegistry`, and `ContextSnapshot`.
- [Micrometer Context Propagation — Usage Examples](https://docs.micrometer.io/context-propagation/reference/usage.html) — capture/restore and scope cleanup.
- [Project Reactor — Context-Propagation Support](https://projectreactor.io/docs/core/release/reference/advanced-contextPropagation.html) — limited/automatic modes, `contextCapture`, and `ThreadLocal` restoration.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html) — module entry spans and observability in application modules.

> **Version note:** `ContextPropagatingTaskDecorator` requires Spring Framework 6.1 or later. The `spring.task.execution.propagate-context` property is documented in Spring Boot 4.x for the auto-configured `AsyncTaskExecutor`; Spring Boot 3.x lines should consult their corresponding version reference guide and configure the decorator appropriately. Written in STEP 4; specialist Content QA belongs to a separate step.

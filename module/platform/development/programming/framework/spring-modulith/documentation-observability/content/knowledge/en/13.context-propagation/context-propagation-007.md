# ContextPropagatingTaskDecorator

In a Spring Boot application, a request usually starts on an HTTP-handling thread and may later offload work to a thread pool to run asynchronously. Observability information such as **current Observation, trace/span context, and log correlation** is typically kept in a `ThreadLocal` or thread-bound context mechanism. When a task switches to another thread, that information does not automatically travel with it. As a result, logs lose the trace ID, child spans split from the parent trace, or the system struggles to correlate an async operation with the request that initiated it.

Spring Framework provides **`ContextPropagatingTaskDecorator`** to solve this for tasks executed through a `TaskExecutor`: the decorator captures context when a task is submitted, restores context when the task runs, and returns the thread to its previous state after the task finishes.

This lesson belongs to the **Context propagation** chapter of the **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY** module. We use the decorator to understand how to connect observations/tracing across executors, especially for async flows involving application modules and event listeners.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `ThreadLocal` and thread-bound context do not automatically propagate through thread pools.
2. Describe the capture, restore, and cleanup lifecycle of `ContextPropagatingTaskDecorator`.
3. Configure the decorator on `ThreadPoolTaskExecutor` or use Spring Boot's auto-configured setting when appropriate.
4. Distinguish `Observation.Context`, active `Observation.Scope`, trace context, and other context types.
5. Explain the role of Micrometer Context Propagation and `ThreadLocalAccessor`s.
6. Apply the decorator to `@Async` and identify the actual executor used by asynchronous listeners.
7. Recognize the limits: the decorator does not automatically propagate every `ThreadLocal`, does not transfer transactions across threads, and does not replace instrumentation/exporters.
8. Verify context propagation via trace IDs, parent spans, log correlation, and synchronized tests.

## 2. The Problem: Thread Pools Do Not Automatically Carry Caller Context

Suppose a request creates an order in the `orders` module, then offloads notification sending to an executor:

~~~text
HTTP request thread
  traceId = abc...
  current span = orders.placeOrder
  MDC.traceId = abc...
        |
        | executor.execute(task)
        v
Thread pool worker
  traceId = ?
  current span = ?
  MDC.traceId = ?
~~~

A `ThreadLocal` belongs to **the current thread**, not to the `Runnable` object or the request. A thread pool may run the task on a worker that has already been used by many different requests. Without a context-propagation mechanism, the task cannot see the caller's values; worse, an uncleaned `ThreadLocal` can expose stale context from a prior task.

### 2.1. Why Does This Affect Tracing?

A distributed trace typically has relationships like:

~~~text
Trace abc...
└── HTTP POST /orders
    └── orders.placeOrder
        └── notification task
            └── notification.send
~~~

For the `notification.send` span to be a child span or properly linked to the work that spawned it, tracing needs the **current trace context** at the moment the task starts. If context is lost, the tracing library may start a new trace, create a span without the expected parent, or miss expected correlation.

In Spring Modulith, a module entry span can carry metadata such as:

- `module.identifier`: technical ID of the module, e.g., `notification`.
- `module.name`: display name.
- `module.invocation-type`: entry mechanism, e.g., `bean` or `event listener`.
- `module.method`: entry method invoked.

This metadata describes **which module is being observed**. Preserving trace context across the executor determines **which parent trace that span connects to**. The two concerns are related yet distinct.

## 3. What Does `ContextPropagatingTaskDecorator` Do?

`ContextPropagatingTaskDecorator` is an implementation of Spring's `TaskDecorator`. It uses Micrometer Context Propagation to capture context registered via accessors, then wraps the task with a `ContextSnapshot` so context is restored during execution.

~~~mermaid
sequenceDiagram
    participant C as Caller thread
    participant D as TaskDecorator
    participant Q as Executor queue
    participant W as Worker thread
    C->>D: submit Runnable
    Note over C: Observation / trace / MDC context active
    D->>D: capture ContextSnapshot
    D->>Q: enqueue wrapped Runnable
    Q->>W: execute wrapped Runnable
    W->>W: restore snapshot into worker context
    W->>W: run original task
    W->>W: close scope / restore previous worker context
~~~

There are three key moments to remember:

1. **Capture when the task is decorated/submitted:** the decorator takes a snapshot of the active context on the caller side.
2. **Restore when the task runs:** the snapshot is opened on the worker thread so accessors restore their corresponding values.
3. **Cleanup when the task ends:** the scope is closed to restore the worker's prior context state, preventing the previous request's context from leaking into the next task.

The decorator does not create threads, does not decide whether a task runs synchronously or asynchronously, and does not create observations on its own. It solely adds context-propagation behavior for tasks executed by the executor.

### 3.1. API and Package

The fully qualified class name is:

~~~java
org.springframework.core.task.support.ContextPropagatingTaskDecorator
~~~

It belongs to Spring Framework (since version **6.1**). Import example:

~~~java
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
~~~

`TaskDecorator` is the abstraction that wraps a `Runnable`; `ContextPropagatingTaskDecorator` is the implementation using Micrometer's context snapshot. The project needs compatible Spring/Micrometer dependencies; in Spring Boot applications, the corresponding starters typically manage these underlying dependencies.

## 4. Manual Configuration with `ThreadPoolTaskExecutor`

When the application declares its own thread pool, attach the decorator to the exact executor that handles the tasks:

~~~java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncExecutorConfiguration {

    @Bean("applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("shop-async-");

        // Capture/restore context for every Runnable run by the executor.
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());

        // No need to call initialize() manually when the bean is managed by Spring.
        return executor;
    }
}
~~~

Spring manages `ThreadPoolTaskExecutor`'s lifecycle and invokes the appropriate initialization callbacks on the bean. If you instantiate an executor outside the Spring container, you must manage initialization and shutdown manually per the executor's API.

### 4.1. Choosing the Right Executor for `@Async`

Example:

~~~java
package com.example.shop.notification;

import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class NotificationService {

    @Async("applicationTaskExecutor")
    public void sendOrderConfirmation(String orderNumber) {
        // Send notification asynchronously.
    }
}
~~~

And enable async processing:

~~~java
package com.example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
class AsyncMethodConfiguration {
}
~~~

The qualifier name in `@Async` must match the executor bean. If a method uses a different executor, the decorator attached to `applicationTaskExecutor` will **not** automatically apply to that other executor.

**Note:** `@Async` works only through a Spring proxy; calling an async method via self-invocation such as `this.sendOrderConfirmation(...)` typically bypasses the proxy and does not dispatch a task as intended. When testing propagation, invoke through the actual Spring bean/proxy.

### 4.2. Spring Boot Auto-Configured Executor Settings

When using Spring Boot's auto-configured `TaskExecutor`, Spring Boot versions that support it provide the following property for task execution:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

This property instructs default task execution configuration to enable context propagation with the corresponding decorator. Check the documentation for your exact Spring Boot version.

If your application **declares its own custom `ThreadPoolTaskExecutor`**, do not assume the property above automatically attaches the decorator to that executor. Configure `setTaskDecorator(...)` directly and verify that the infrastructure actually picks that executor.

## 5. Which Contexts Are Propagated?

The decorator does not copy every global variable in the JVM. Micrometer Context Propagation works with contexts that have **registered accessors** in `ContextRegistry` or are provided by framework integrations.

Common context types of interest:

| Context | Examples | Requirement to be restored |
| --- | --- | --- |
| Micrometer Observation | Current `Observation` / scope | Observation accessor is registered and registry is compatible |
| Micrometer Tracing | Current span/trace context | Tracer/bridge integration and matching accessor |
| Logging correlation | MDC fields such as trace ID | Appropriate MDC accessor is registered |
| Custom context | Tenant classification or correlation metadata | Register a `ThreadLocalAccessor` for that `ThreadLocal` |
| Spring Security context | Authentication/authorization | Use the appropriate Security integration; do not assume every setup is handled automatically by the decorator |
| Transaction context | Thread-bound JDBC transaction | Should not be treated as worker-transferable context; transactions must be designed separately |

### 5.1. Micrometer Context Propagation and Accessors

Micrometer Context Propagation provides abstractions such as:

- `ContextRegistry`: where accessors are registered to read/write context.
- `ThreadLocalAccessor`: describes how to get, set, and reset a thread-bound value.
- `ContextSnapshot`: snapshot of registered context values.
- `ContextSnapshotFactory`: creates snapshots according to the registry/configuration.
- `ContextPropagatingTaskDecorator`: uses snapshots to wrap `Runnable`s.

Visually:

~~~text
Caller's ThreadLocal
      |
      | ThreadLocalAccessor.getValue()
      v
ContextSnapshot
      |
      | TaskDecorator wraps Runnable
      v
Worker thread
      |
      | ThreadLocalAccessor.setValue(snapshot value)
      v
Task sees restored context
      |
      | reset/restore when task completes
      v
Worker thread returns to original context
~~~

### 5.2. Registering a Custom `ThreadLocalAccessor`

If your application has its own context that must travel across an executor, you must register an accessor. The example below illustrates only an internal **region label**; never use sensitive data or unvalidated values:

~~~java
package com.example.shop.context;

import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ThreadLocalAccessor;

public final class RegionContext {

    private static final ThreadLocal<String> CURRENT = new ThreadLocal<>();
    private static final Object KEY = RegionContext.class.getName();

    private RegionContext() {
    }

    public static String get() {
        return CURRENT.get();
    }

    public static void set(String value) {
        CURRENT.set(value);
    }

    public static void clear() {
        CURRENT.remove();
    }

    public static void registerAccessor() {
        ContextRegistry.getInstance().registerThreadLocalAccessor(
                new ThreadLocalAccessor<String>() {
                    @Override
                    public Object key() {
                        return KEY;
                    }

                    @Override
                    public String getValue() {
                        return RegionContext.get();
                    }

                    @Override
                    public void setValue(String value) {
                        RegionContext.set(value);
                    }

                    @Override
                    public void reset() {
                        RegionContext.clear();
                    }
                });
    }
}
~~~

Register the accessor once during application initialization, not repeatedly per request. Avoid key collisions or registering multiple conflicting accessors for the same context.

**Takeaway:** the decorator only knows how to propagate a value if the context has a corresponding accessor. A custom `ThreadLocal` without an accessor will not automatically appear in the snapshot.

## 6. Distinguishing Observation.Context, Scope, and ThreadLocal

Three concepts often conflated:

| Component | Role |
| --- | --- |
| `Observation.Context` | Data and state belonging to a specific observation |
| `Observation.Scope` | Sets an observation as the current observation for the enclosed code block and closes the scope when done |
| Thread-local context / trace context | How certain libraries store current state per thread |

When code opens a scope:

~~~java
Observation observation =
        Observation.start("shop.orders.place", observationRegistry);

try (Observation.Scope scope = observation.openScope()) {
    // Current observation is attached to the current thread.
    processOrder();
} finally {
    observation.stop();
}
~~~

If `processOrder()` submits a task inside the block, `ContextPropagatingTaskDecorator` can capture the current context (when accessors are registered) and restore it on the worker thread. While the task runs, code can continue using the observation/tracing context per the configured integration.

**`Observation.Context` is not itself a `ThreadLocal`.** Context is the object holding data; scope and accessors are the mechanisms that make current state visible on the right thread/handlers.

## 7. Applying to Spring Modulith and Event Listeners

Spring Modulith supports module interactions via bean calls and application events. `@ApplicationModuleListener` is commonly used for transactional listeners that execute asynchronously. When a listener runs via an executor, context propagation can help preserve tracing/logging info from the event-publishing flow, depending on listener and executor configuration.

~~~mermaid
sequenceDiagram
    participant H as HTTP thread
    participant O as orders module
    participant E as Event publication
    participant X as Async executor
    participant I as inventory listener
    H->>O: placeOrder()
    Note over H,O: Trace context = abc...
    O->>E: publish OrderPlaced
    O-->>H: response
    E->>X: submit listener task
    Note over X: ContextPropagatingTaskDecorator<br/>capture / restore
    X->>I: on(OrderPlaced)
    Note over I: inventory module metadata<br/>and trace context if propagated
~~~

There are two independent concerns:

1. **Module metadata:** when the listener enters the `inventory` module, Spring Modulith identifies the module and can attach attributes such as `module.identifier=inventory`, `module.invocation-type=event listener`, and `module.method=on`.
2. **Trace context:** for the listener span to connect to the publisher's trace, the executor/transport must propagate or restore context properly.

The decorator helps with the second concern **within the scope of the executor it is attached to**. It does not create module entry spans without Modulith instrumentation, nor does it turn event publication into synchronous execution.

### 7.1. Confirming the Decorator Is Attached to the Right Executor

Not all async tasks in an application necessarily share the same executor. Verify:

- Which bean does `@Async("...")` specify?
- Which executor does Spring Modulith's event listener configuration actually use?
- Are there separate executors for schedulers, messaging, or integration clients?
- Are tasks routed through the `ThreadPoolTaskExecutor` configured with the decorator?

If a listener uses a different executor, attach the decorator to that executor or configure the right propagation mechanism for that pipeline. Never look at an `applicationTaskExecutor` bean and assume the entire application is covered.

## 8. ContextPropagatingTaskDecorator Does Not Propagate Everything

The decorator has a specific scope: capturing and restoring **integrated, registered contexts**. The following are not automatically guaranteed:

- **Does not transfer JDBC/JPA transactions to the worker thread.** Imperative transactions are typically thread-bound. An async task should open its own transaction on the worker when business logic requires it, such as placing `@Transactional` on the appropriate listener method.
- **Does not propagate arbitrary custom `ThreadLocal` variables** lacking accessors.
- **Does not copy the full request object or HTTP body** to the worker.
- **Does not automatically guarantee `SecurityContext`** in Spring Security applications without proper security integration.
- **Does not automatically export traces to a backend.** You still need Micrometer Tracing, exporters, collectors, sampling, and network connectivity.
- **Does not automatically link messages across a broker or another service** if transport propagation headers/instrumentation are unconfigured.
- **Does not alter task error semantics.** Exceptions are still governed by executor APIs, `Future`, `CompletableFuture`, or `AsyncUncaughtExceptionHandler`.

### 8.1. Transactions Are a Separate Boundary

Example:

~~~java
@Service
class InventoryListener {

    @ApplicationModuleListener
    @Transactional
    void on(OrderPlaced event) {
        // Worker thread opens an appropriate transaction for reserving stock.
        reserveStock(event.orderId());
    }
}
~~~

This snippet simply illustrates the listener processing inside its own transaction per Spring Modulith/Spring configuration. Do not treat `ContextPropagatingTaskDecorator` as a way to carry the publisher's transaction across threads. With transactional event listeners, publish, commit, and dispatch timing must follow Event Publication Registry semantics.

### 8.2. Security Context Needs Its Own Decision

If authentication state must be transferred to async tasks, use Spring Security integrations designed for `SecurityContext`, such as `DelegatingSecurityContext...` executors/wrappers for your version. Do not assume `ContextPropagatingTaskDecorator` automatically replaces security wrappers in every application.

The rule is **propagate only the context needed**. Sometimes background tasks should run under a dedicated service identity rather than inheriting the request caller's permissions.

## 9. Configuration and Verification in Spring Boot

### 9.1. Dependencies

`ContextPropagatingTaskDecorator` belongs to Spring Framework. In Spring Boot applications, compatible web/task and observability starters normally bring the required foundational modules into the dependency graph. If managing dependencies manually, verify you have:

- Spring Framework 6.1 or later for `ContextPropagatingTaskDecorator`.
- Compatible Micrometer Context Propagation.
- Micrometer Observation/Tracing if propagating observation or trace context.
- Appropriate tracer bridge/exporter if sending traces to a backend.

Do not add an arbitrary Micrometer Context Propagation version when the Spring Boot BOM already manages it; version mismatches can cause API compatibility errors.

### 9.2. Verifying Context Across an Executor

A realistic test should verify **the value observed inside the worker** and that thread context is reset after the task. General shape:

~~~java
@Test
void propagatesObservationContextToWorker() throws Exception {
    // 1. Create ObservationRegistry with context propagation accessors.
    // 2. Create ThreadPoolTaskExecutor with ContextPropagatingTaskDecorator.
    // 3. Open Observation.Scope on the caller thread.
    // 4. Submit task; inside the worker read current observation/trace context.
    // 5. Synchronize results using CompletableFuture or CountDownLatch.
    // 6. Verify the worker sees the caller's context.
    // 7. Submit a new task without context and verify no stale context leaks.
}
~~~

This is a **test design checklist**, not copy-paste-ready runnable test code. Tests must use the same `ObservationRegistry`, accessors, and executor as application configuration. Never verify context using `Thread.sleep()`, which causes flakiness; use `CompletableFuture`, `CountDownLatch`, or synchronous assertions.

### 9.3. Verifying in the Trace Backend

1. Enable tracing and configure an exporter/collector.
2. Temporarily increase sampling in a lab environment to locate traces easily.
3. Send a request through the `orders` module that spawns an async task or event listener.
4. Search for the worker span by trace ID.
5. Inspect parent/trace relationships and module attributes.
6. Compare runs with the decorator attached versus unattached.
7. If traces still split, verify the actual executor, accessors, async dispatch, and transport propagation.

Conceptual view:

~~~text
With propagation:
traceId = abc...
orders.placeOrder
└── inventory.on(OrderPlaced)

Without propagation:
traceId = abc...
orders.placeOrder

traceId = xyz... or missing expected parent
inventory.on(OrderPlaced)
~~~

This is an illustrative outcome. In practice, span links or new traces may appear depending on the integration; read trace IDs, span IDs, and parents/links rather than relying purely on how a UI draws trees.

## 10. Performance Cost and Limits

Context propagation has overhead: the snapshot must capture registered accessors, the worker must restore them, and cleanup must run afterward. For coarse-grained tasks like calling external services or processing events, this overhead is usually small relative to the main work. For **very large volumes of tiny tasks**, capture/restore cost can become significant.

Spring Framework recommends applying this decorator selectively when context propagation is truly needed; not every application should enable every context on every task. You can:

- Attach the decorator only to executors that need tracing/log correlation.
- Keep the number of registered accessors modest.
- Avoid capturing large payloads or heavy object graphs.
- Avoid spawning tiny async tasks just to bypass synchronous work.
- Measure overhead and throughput under representative load before enabling broadly.

The decorator is also not a replacement for **structured concurrency**, queues, durable messaging, or workflow design. It only solves preserving context when handing off execution across a task executor.

## 11. Common Issues and Diagnostics

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Trace ID lost in async task | Executor lacks decorator or tracing accessor is inactive | Check actual executor bean, tracer bridge, and context registry |
| Logs lack MDC correlation | MDC accessor unregistered or logging pattern omits field | Check MDC accessor, logging config, and worker task |
| Task runs yet trace splits into a new root | Context not restored or task crosses broker/client without header propagation | Inspect trace/span IDs and handoff path |
| Task A sees Task B's context | `ThreadLocal` not reset or custom accessor lacks `reset()` | Check cleanup, accessor, and consecutive tasks on the same worker |
| `spring.task.execution.propagate-context=true` has no effect | Application uses custom executor outside auto-configuration | Attach `ContextPropagatingTaskDecorator` directly to the actual executor |
| Listener has module metadata yet trace lacks publisher parent | Module instrumentation works, but trace context was not propagated | Check async executor and parent/span context |
| Transaction does not see caller's data | Transactions do not automatically cross threads | Design a new transaction on the worker or use proper event/outbox semantics |
| Security principal is lost | Security context requires separate integration | Use corresponding Spring Security mechanisms |
| Exceptions never surface in caller | Async tasks have separate error channels | Observe `Future`/`CompletableFuture` or `AsyncUncaughtExceptionHandler` |
| Small tasks slow down after adding decorator | Capture/restore/accessor overhead | Benchmark and narrow executors/accessors |

### 11.1. Distinguishing Propagation Failures from Export Failures

A task may have **received the exact right context**, yet no trace appears in the UI due to exporter/collector errors, sampling drops, or backend ingestion delays. Conversely, traces may export fine while the listener span starts a new trace because propagation failed.

Investigate layer by layer:

1. Did the task run on the intended executor?
2. Did the worker read the expected context?
3. Was the span created with the right trace/parent?
4. Did the exporter send the data?
5. Did the backend receive and index it?

Never change business logic merely because a dashboard failed to show a span.

## 12. Practice Exercises

### Exercise 1 — Observing ThreadLocal Across a Thread Pool

Create a simple `ThreadLocal<String>`. Set a value on the caller, submit a `Runnable` to `ThreadPoolTaskExecutor`, and read it in the worker. Repeat after configuring the decorator and accessor. Record the difference.

### Exercise 2 — Attaching the Decorator to `@Async`

Create `applicationTaskExecutor` with `ContextPropagatingTaskDecorator`, enable `@EnableAsync`, and invoke an `@Async("applicationTaskExecutor")` method inside an Observation scope. Inspect the current observation inside the worker.

### Exercise 3 — Comparing Trace IDs

Enable Micrometer Tracing and an exporter. Call an HTTP endpoint that spawns an async task. Run two passes: with and without the decorator. Compare trace IDs, parent spans, and worker log correlation.

### Exercise 4 — Applying to a Spring Modulith Listener

Create an `@ApplicationModuleListener` in the `inventory` module to handle `OrderPlaced`. Identify which executor the listener uses; configure the decorator on that executor. Verify:

- Does the listener's module span carry `module.identifier=inventory`?
- Does `module.invocation-type` identify it as an event listener?
- Are the trace ID and parent relationship linked to the publisher?
- Does the Event Publication Registry track completion/failure independently of tracing?

### Exercise 5 — Testing Against Context Leakage Between Tasks

Use a single-worker pool to guarantee two tasks run on the same thread:

1. Task A is submitted while the caller has context `region=west`.
2. Task B is submitted while the caller has no region context.
3. Confirm Task B does not see Task A's `region=west`.
4. Temporarily remove `reset()` from the custom accessor in a test branch to observe leakage risk, then restore the proper implementation.

### Exercise 6 — Separating Transaction and Tracing Context

Create a request with an originating transaction and submit an async task. Verify that trace context can propagate, while the JDBC transaction is not treated as the caller's transaction. Design a new transaction on the listener and explain why these are two separate decisions.

## 13. Review Questions

1. Is `ThreadLocal` automatically shared between threads in a thread pool?
2. At which stage does `ContextPropagatingTaskDecorator` capture context?
3. What are the roles of `ContextSnapshot` and `ThreadLocalAccessor`?
4. Why does a custom `ThreadLocal` require an accessor to be propagated?
5. When a task finishes, why must the worker's context be restored/reset?
6. Does `ContextPropagatingTaskDecorator` create executors or threads itself?
7. When should you use `spring.task.execution.propagate-context`?
8. Why is an auto-config property not guaranteed to affect a custom executor?
9. Does the decorator propagate the caller's JDBC/JPA transaction to the worker?
10. Is `SecurityContext` always propagated automatically?
11. How does `module.identifier` metadata differ from a trace ID?
12. Why can a listener's module entry span carry accurate metadata yet lack the expected parent trace?
13. When troubleshooting propagation errors, which layers from executor to backend should be separated?
14. Why should you not enable context propagation for huge numbers of tiny tasks without measuring overhead?

## 14. Key Takeaways

**`ContextPropagatingTaskDecorator` transfers registered contexts from the task-submitting thread to the task-executing thread.** It captures context, restores context on the worker, and cleans up/restores state once the task finishes. In Spring Boot, you can attach the decorator directly to `ThreadPoolTaskExecutor` or use the auto-configuration property on supported versions.

In Spring Modulith, the decorator is particularly helpful when a flow transitions from synchronous requests/modules to an executor processing events or background tasks: **module metadata** identifies which module the listener belongs to, while **trace context propagation** links the listener span to the initiating activity when the dispatch mechanism supports it. Verify the actual executor and registered accessors.

The decorator **does not propagate every `ThreadLocal`, does not transfer transactions across threads, and does not replace Security configuration, instrumentation, sampling, or exporters**. Choose only the contexts you actually need, verify cleanup, and measure overhead before broad rollout.

### References

- [Spring Framework — `ContextPropagatingTaskDecorator` JavaDoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html).
- [Spring Framework — `TaskDecorator` JavaDoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/TaskDecorator.html).
- [Micrometer Context Propagation — Reference](https://docs.micrometer.io/context-propagation/reference/).
- [Micrometer Context Propagation — `ThreadLocalAccessor` API](https://docs.micrometer.io/context-propagation/api/io/micrometer/context/ThreadLocalAccessor.html).
- [Spring Boot — Task Execution and Scheduling](https://docs.spring.io/spring-boot/reference/features/task-execution-and-scheduling.html).
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Modulith — Application Events and `@ApplicationModuleListener`](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Modulith — Observing Application Modules](https://docs.spring.io/spring-modulith/reference/production-ready.html).

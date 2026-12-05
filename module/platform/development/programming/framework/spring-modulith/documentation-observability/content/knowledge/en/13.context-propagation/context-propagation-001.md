# What Is Context Propagation?

## 1. Context: A Single Request Can Cross Multiple Threads and Modules

In a Spring Boot application organized with **Spring Modulith**, a business request can start in the `orders` module, call into `inventory`, and then publish an event for `notifications` to handle. When all steps run synchronously on the same thread, much of the contextual information can be read from the current execution environment. However, when the application offloads work to a thread pool, `@Async`, a reactive pipeline, or a message listener, that information may no longer be present in the subsequent step.

For example, an HTTP request has `traceId=abc123`, an authenticated user, and locale `vi-VN`. `orders` dispatches an asynchronous task to `inventory`. Without propagating the appropriate context, logs in `inventory` may lack `traceId`, the tracing backend cannot link the two execution segments, or the task no longer knows which locale to use. If a thread pool is reused without properly restoring/clearing the context, another task also risks picking up stale information from the previous task.

**Context propagation** is the mechanism of carrying necessary execution information from the point where work is initiated to where it is resumed, restoring it within the proper scope, and cleaning it up after completion. Within the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` topic, this ensures that traces and logs continue to correlate interactions across application modules, even when execution switches threads or becomes asynchronous.

```mermaid
flowchart LR
    HTTP[HTTP request] --> Orders[orders module]
    Orders --> Capture[Capture context]
    Capture --> Queue[Executor / async queue]
    Queue --> Restore[Restore context]
    Restore --> Inventory[inventory module]
    Inventory --> Trace[Trace and logs]
```

Context propagation does not mean copying everything from the request to every thread. You must choose the right data, at the right time, across the right boundary, and with the right lifecycle. Some contexts can be propagated; others, such as thread-bound transactions or persistence contexts, must be created anew at the execution site.

## 2. What Does Execution Context Include?

**Execution context** is the set of information that helps a piece of code understand what work it is performing, in which journey, and under what conditions. Common types include:

| Context type | Examples | Purpose |
| --- | --- | --- |
| **Tracing context** | `traceId`, `spanId`, trace flags, baggage | Link operations within a trace or relationships between traces |
| **Logging context** | MDC: `traceId`, `spanId`, correlation ID | Include correlation information in logs for each step |
| **Security context** | Principal, authentication, authorities | Identify the executor's identity and permissions |
| **Locale context** | `vi-VN`, `en-US`, timezone | Format messages, dates, times, and content per user |
| **Tenant context** | Authenticated tenant ID | Scope data access to the right tenant |
| **Request context** | Certain request-scoped metadata | Access request-bound information while still within a valid lifecycle |
| **Deadline / cancellation** | Processing deadline, cancellation signal | Avoid continuing work that has timed out or is no longer needed |

Not every type has the same propagation mechanism. Tracing context is typically integrated with Micrometer Tracing/OpenTelemetry; security context has its own mechanism in Spring Security; Reactor has `Context`; tenant context may be an application-managed abstraction.

### 2.1. Business Context vs. Technical Context

In an `OrderPlaced` event, `orderId`, total amount, and currency are **business data** required for consumers to process the event. `traceId`, correlation ID, locale, or authentication details are **technical or operational context**. The two groups have different lifecycles and storage policies.

For example:

```text
OrderPlaced event payload:
  orderId = 7b...
  currency = VND
  total = 1250000

Execution / correlation context:
  traceId = 4f...
  correlationId = checkout-...
  locale = vi-VN
```

You should not stuff all technical information into the domain event payload. With a message broker, tracing context is typically propagated via **message headers** following a tracing standard; a business correlation ID can be separate metadata. If a consumer needs locale to perform business logic correctly or send notifications, clarify whether that is required event data or metadata passed under a versioned contract.

## 3. Why Doesn't `ThreadLocal` Automatically Propagate Across Threads?

Many Java libraries store context in a `ThreadLocal`. Each thread has its own isolated value slot; when a task is handed off to another thread, values from the originating thread do not automatically appear on the new thread.

A simple example:

```java
public final class RequestContext {

    private static final ThreadLocal<String> TRACE_ID = new ThreadLocal<>();

    private RequestContext() { }

    public static void setTraceId(String traceId) {
        TRACE_ID.set(traceId);
    }

    public static String getTraceId() {
        return TRACE_ID.get();
    }

    public static void clear() {
        TRACE_ID.remove();
    }
}
```

If the request thread calls `RequestContext.setTraceId("abc123")` and then submits a `Runnable` to an executor, `RequestContext.getTraceId()` on the worker thread typically returns `null`, because it is a different thread.

```mermaid
flowchart TD
    A[Request thread: ThreadLocal = abc123] --> B[Submit Runnable]
    B --> C[Worker thread]
    C --> D{Is context propagated?}
    D -->|No| E[ThreadLocal is typically null]
    D -->|Captured and restored| F[ThreadLocal = abc123 in task]
```

### 3.1. Thread Pools Make the Problem Harder

Thread pools reuse a finite number of threads. If task A sets a context on a thread and finishes without clearing it, a subsequent task B can read the stale value when running on that same worker thread. This is a **context leakage** bug.

A safe rule of thumb:

1. Capture context at the time the work is submitted.
2. Restore context before or when the task runs.
3. Run the task within a controlled scope.
4. Restore the previous state or clear the context when the scope closes, even if the task throws an exception.

You should not simply call `ThreadLocal.set()` at the beginning of a task and hope the thread pool cleans up after itself. A thread pool does not know which data belongs to the application and does not automatically clear all `ThreadLocal`s after each task.

## 4. Capture, Propagate, and Restore

A context propagation mechanism typically has three steps:

| Step | Action | Meaning |
| --- | --- | --- |
| **Capture** | Read the current context where the task is initiated | Save a snapshot of the registered values |
| **Propagate** | Carry the snapshot along with the task to the executor/consumer | Ensure information travels with the work rather than depending on the source thread |
| **Restore** | Set the context on the executing thread within a scope | Code inside the task reads the expected values |
| **Cleanup / restore previous** | Close the scope after the task | Return the worker thread to its previous state, preventing leakage |

```mermaid
sequenceDiagram
    participant R as Request thread
    participant S as Context snapshot
    participant E as Executor
    participant W as Worker thread
    R->>S: Capture current context
    R->>E: Submit task + snapshot
    E->>W: Execute task
    W->>S: Restore context in scope
    W->>W: Run business operation
    W->>W: Close scope / restore previous state
```

A snapshot is typically a point-in-time capture of values. If the context on the request thread changes after the task has already been submitted, the task will not necessarily see the new value. This is why you should capture at the right time and avoid sharing a single mutable map across multiple tasks.

## 5. What Does Micrometer Context Propagation Solve?

**Micrometer Context Propagation** provides abstractions to carry context across different execution boundaries, especially when an application combines `ThreadLocal` in imperative code with Reactor `Context` or asynchronous executors.

Core concepts:

| Component | Role |
| --- | --- |
| `ThreadLocalAccessor` | Describes how to read, set, and clear a type of context stored in a `ThreadLocal` |
| `ContextRegistry` | Registers accessors so the library knows which contexts to capture/restore |
| `ContextSnapshot` | Snapshot of context values present at capture time |
| `ContextSnapshotFactory` | Creates snapshots according to the selected registry and configuration |
| `ContextSnapshot.Scope` | Restoration scope; closing the scope restores the previous state |
| `ContextSnapshot` capture/restore | Bridge between `ThreadLocal` and supported context carriers |

Micrometer does not automatically know about every `ThreadLocal` in your application. To propagate a custom context, you must register a `ThreadLocalAccessor` for it. Integration libraries such as tracing bridges may register accessors for their own contexts; therefore, check your actual dependencies and configuration before registering duplicates yourself.

In Maven, this API belongs to the `io.micrometer:context-propagation` artifact:

```xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>context-propagation</artifactId>
</dependency>
```

If you use Spring Boot dependency management, let the BOM manage the compatible Micrometer version instead of manually pinning a version that differs from the rest of the Micrometer libraries.

## 6. Registering a Custom ThreadLocal Context

Suppose the application has a `TenantContext` that uses a `ThreadLocal` to store the authenticated tenant ID:

```java
package com.example.shop.context;

public final class TenantContext {

    private static final ThreadLocal<String> TENANT_ID = new ThreadLocal<>();

    private TenantContext() { }

    public static String get() {
        return TENANT_ID.get();
    }

    public static void set(String tenantId) {
        TENANT_ID.set(tenantId);
    }

    public static void clear() {
        TENANT_ID.remove();
    }
}
```

Register an accessor so Micrometer can capture and restore the value:

```java
package com.example.shop.context;

import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ThreadLocalAccessor;

public final class TenantContextAccessor implements ThreadLocalAccessor<String> {

    public static final String KEY = "shop.tenantId";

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
```

Register it once in the application configuration:

```java
package com.example.shop.config;

import com.example.shop.context.TenantContextAccessor;
import io.micrometer.context.ContextRegistry;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
class ContextPropagationConfiguration {

    @Bean
    TenantContextAccessor tenantContextAccessor() {
        var accessor = new TenantContextAccessor();
        ContextRegistry.getInstance().registerThreadLocalAccessor(accessor);
        return accessor;
    }
}
```

The specific `ThreadLocalAccessor` API and how the registry is managed must match the `io.micrometer:context-propagation` version in dependency management. If the application has multiple application contexts or needs registry isolation, you can use a dedicated `ContextRegistry` and pass it into `ContextSnapshotFactory` instead of mutating the global registry. Avoid registering an accessor multiple times when creating multiple contexts.

**Security:** the tenant ID must come from an authenticated identity/tenant—never trust an arbitrary header sent directly by a client. Context propagation only carries values; it does not authenticate, authorize, or replace tenant checks at the data access layer.

## 7. Using ContextSnapshot Manually

When you need to capture/restore at a boundary without automatic integration, you can create a `ContextSnapshotFactory`, capture a snapshot, and open a scope on the worker thread:

```java
import io.micrometer.context.ContextRegistry;
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;

class SnapshotExample {

    private final ContextSnapshotFactory snapshotFactory =
        ContextSnapshotFactory.builder()
            .contextRegistry(ContextRegistry.getInstance())
            .build();

    Runnable wrap(Runnable task) {
        ContextSnapshot snapshot = snapshotFactory.captureAll();

        return () -> {
            try (ContextSnapshot.Scope scope = snapshot.setThreadLocals()) {
                task.run();
            }
        };
    }
}
```

`wrap(task)` must be called on the thread that holds the context to be propagated. The snapshot is captured at that moment; when the `Runnable` executes on another thread, `setThreadLocals()` opens a scope to restore the registered values. Closing the scope in `try-with-resources` ensures the previous state is restored even if the task throws an exception.

This is an imperative example. If a task is submitted multiple times, create an appropriate snapshot for each submission; do not keep a stale snapshot to reuse across unrelated requests. Also do not capture all contexts indiscriminately if there is unnecessary or sensitive data.

## 8. Propagating Through a Spring Executor with TaskDecorator

For `ThreadPoolTaskExecutor`, Spring provides `TaskDecorator` to wrap a task before execution. `ContextPropagatingTaskDecorator` was introduced in Spring Framework 6.1 and integrates with Micrometer Context Propagation:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class AsyncExecutorConfiguration {

    @Bean(name = "applicationTaskExecutor")
    ThreadPoolTaskExecutor applicationTaskExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("shop-async-");
        TaskDecorator decorator = new ContextPropagatingTaskDecorator();
        executor.setTaskDecorator(decorator);
        executor.initialize();
        return executor;
    }
}
```

When a task is submitted, the decorator uses Micrometer Context Propagation to capture/restore registered contexts. This example assumes `applicationTaskExecutor` is actually the executor used by the asynchronous component. With `@Async`, you can explicitly specify the executor:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class InventoryAsyncService {

    @Async("applicationTaskExecutor")
    public void refreshInventory() {
        // Trace/MDC/tenant context is propagated if the corresponding accessor is registered.
    }
}
```

To enable `@Async`, the application must configure `@EnableAsync` on an appropriate configuration class. `ContextPropagatingTaskDecorator` does not automatically make methods run asynchronously; it only wraps tasks processed by that executor.

### 8.1. Which Contexts Will Be Propagated?

The decorator only propagates contexts that Micrometer can capture through the active registry/accessors. For example:

- Tracing context can be integrated by a Micrometer Tracing bridge.
- Some logging context/MDC may be integrated depending on logging/tracing configuration.
- `TenantContext` in section 6 is only propagated after its accessor has been registered.
- `SecurityContext` requires checking Spring Security's integration mechanism; do not assume the decorator replaces Security's executor wrappers.
- Custom contexts without a registered accessor will not automatically appear on the worker thread.

If a task needs user permissions, explicitly decide **whether identity/authorities need to be propagated** and use the appropriate Spring Security mechanism, such as `DelegatingSecurityContextExecutor`/`DelegatingSecurityContextAsyncTaskExecutor` when appropriate. Do not propagate security context to long-running background tasks if permissions should be re-evaluated using a service identity or business policy.

## 9. Propagation in Reactive Pipelines

Reactive code should not rely on the assumption that "a request always runs on a single thread." Reactor has **`Context`** attached to a subscription, allowing metadata to flow across operators without keeping everything in a `ThreadLocal`.

Illustrative example:

```java
import reactor.core.publisher.Mono;

Mono<String> result = Mono.deferContextual(contextView -> {
        String correlationId = contextView.get("correlationId");
        return Mono.just("processed: " + correlationId);
    })
    .contextWrite(context -> context.put("correlationId", "checkout-123"));
```

`contextWrite` adds data to the Reactor Context for the subscription; `deferContextual` reads the value when the pipeline is subscribed to. In a real application, do not hardcode the correlation ID as in this example—obtain it from the request/message context.

Micrometer Context Propagation provides a bridge between Reactor Context and `ThreadLocal` for integrated imperative/reactive libraries. You can use the appropriate Reactor and Micrometer propagation mode for your version. Keep in mind:

- Reactor Context is per-subscription context, not a global `ThreadLocal`.
- The `ThreadLocal` bridge only works for registered accessors and supported boundaries.
- Enabling automatic context propagation can have overhead; measure and verify it on the Reactor version you use.
- Avoid putting large data or mutable objects into Reactor Context; prefer small, immutable metadata.

## 10. Context Propagation Across Spring Modulith Events

In Spring Modulith, one module can publish a domain event for another module to handle. With `@ApplicationModuleListener`, the listener integrates with Modulith's event model; execution may occur asynchronously and/or transactionally depending on annotations, configuration, and version.

Example:

```java
package com.example.shop.orders;

import java.util.UUID;

public record OrderPlaced(UUID orderId) { }
```

```java
package com.example.shop.orders;

import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderService {

    private final ApplicationEventPublisher events;

    OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    void placeOrder(UUID orderId) {
        // Save order within the current transaction.
        events.publishEvent(new OrderPlaced(orderId));
    }
}
```

```java
package com.example.shop.inventory;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReserveStockListener {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Process inventory; must be idempotent by orderId.
    }
}
```

This is a condensed example of a producer and consumer. You should not assume `traceId` or MDC is automatically preserved in every listener configuration. Verify the executor the listener uses, the registered Micrometer context accessors, and the active tracing instrumentation. If a listener runs after commit or is reprocessed, the original request thread may have already finished; in that case, use proper correlation/trace links rather than trying to reuse a closed span.

### 10.1. In-JVM Internal Events vs. Broker Messages

| Boundary | How context is propagated | Notes |
| --- | --- | --- |
| Synchronous between Spring beans | Typically uses the thread's current context | Module spans can nest within the same trace if instrumented |
| Executor / async listener in the JVM | Capture/restore via `TaskDecorator` or equivalent mechanism | Must use the right executor and accessors |
| Persisted event processed after commit | Store required metadata or create appropriate correlation relationships | Do not keep request-scoped objects in the queue |
| Message via broker / another process | Propagate trace context via message headers using a supported standard | Check producer/consumer instrumentation and trust boundaries |
| Retry or dead-letter | Preserve event/correlation identity; trace may be a new trace or have a span link | Do not assume retries always belong to the original trace |

For broker-based systems, the W3C Trace Context standard typically uses `traceparent` and optionally `tracestate`; baggage should only carry small, non-sensitive, controlled attributes. Never dump all HTTP headers or security tokens into message metadata.

## 11. Which Contexts Should Not Be Propagated As-Is?

Not all state is safe or meaningful when running on another thread:

| Context | Should it be propagated? | How to handle |
| --- | --- | --- |
| Trace/correlation context | Usually yes, if steps belong to the same journey | Use standard tracing integration or message propagation |
| MDC/logging fields | Can be, within the task scope | Capture/restore and clear within the proper scope |
| Locale/timezone | Can be, if the task needs user-specific formatting | Pass immutable values, avoid depending on the request object |
| Tenant ID | Can be, if authenticated and required by the task | Verify permissions/tenant in the consumer; clear after task |
| SecurityContext | Only when policy requires | Use Spring Security mechanisms; consider service identity for background jobs |
| HTTP request/response objects | Should not be retained across long-running background tasks | Convert needed data into an immutable command/event |
| Active transaction | Do not propagate to another thread | Start a new transaction on the worker along business boundaries |
| JPA `EntityManager`/Hibernate Session | Do not share across threads | Pass ID/DTO; worker opens its own persistence context |
| Large mutable request DTO | Avoid direct sharing | Copy required fields into an immutable command |

**Transaction context and persistence context are special cases.** Spring transactions are typically bound to the current thread. Handing a `Runnable` off to an executor does not safely transfer an open transaction; the worker should start its own transaction via `@Transactional` on a proxied bean or via a transaction template. Similarly, never share an `EntityManager`/Hibernate Session across threads.

## 12. Context Propagation and Security Boundaries

Context can contain sensitive data: user identity, tenant, permissions, tokens, customer details. Therefore:

- Capture only the keys needed for the task.
- Do not put access tokens, cookies, passwords, or personal data into MDC, baggage, or span attributes.
- Do not trust a tenant/user ID merely because it was propagated from the source thread; the consumer must still check authorization at its own boundary.
- When messages cross a broker or external system, define which headers are trusted and which must be authenticated/normalized.
- Set timeouts/deadlines for tasks; a request context is not a license for unbounded execution.
- Clean up context after completion or when a task is cancelled, fails, and retries.

Context propagation **only carries data**; it does not replace authentication, authorization, validation, transaction management, or tenant access control.

## 13. Verifying Propagation with Tracing and Logs

A good test scenario includes a producer, an executor, and a consumer:

```mermaid
sequenceDiagram
    participant H as HTTP handler
    participant O as orders
    participant E as Executor
    participant I as inventory
    H->>O: POST /orders (traceId=T1)
    O->>E: Submit reserve-stock task
    Note over O,E: Capture context T1
    E->>I: Run task on worker thread
    Note over E,I: Restore context in scope
    I-->>E: Complete
    E-->>O: Task result
```

Verify with the following steps:

1. Create a repeatable request and record `traceId` in the HTTP handler.
2. Log `traceId` before submitting the task and inside the worker thread.
3. Confirm that the `inventory` span relates properly to the trace or has the designed correlation/span link.
4. Run multiple consecutive tasks on the same pool with different trace IDs.
5. Confirm the second task does not mistakenly read the first task's trace ID or tenant.
6. Make a task throw an exception and confirm the scope still closes and the worker thread does not retain stale context.
7. Test timeout/cancellation and retry cases if the business flow supports them.

### 13.1. Signs That Propagation Is Working Correctly

| Check | Expected result |
| --- | --- |
| Trace ID on producer and worker | Correlated according to the designed trace model |
| Module ID on module entry span | Reflects the executing module at the entry point, not mistakenly copied from the source module |
| MDC in worker | Contains required fields while the task runs and is restored afterward |
| Tenant context | Only matches the current task's tenant, no cross-task leakage |
| Task throws an exception | Context scope is still cleaned up |
| Multiple concurrent requests | No mixing of trace/user/tenant contexts |

If the trace ID is preserved but `module.name` is missing, the issue may be module instrumentation rather than context propagation. If `module.name` is correct but the trace is split, the issue may be trace/context linking across the async boundary. Diagnose each layer separately.

## 14. Common Pitfalls

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `traceId` disappears in `@Async` | `ThreadLocal` is not captured/restored | Use context propagation and the right executor |
| Worker sees the previous request's trace ID | Context is not cleaned up on pooled thread | Use a scope and an accessor whose `setValue()` clears/restores |
| `ContextPropagatingTaskDecorator` has no effect | Task runs on a different executor or accessor is missing | Verify the actual bean/executor and `ContextRegistry` |
| MDC has values but trace backend does not link spans | Logging context does not equal tracing context | Check Micrometer Tracing bridge and span propagation |
| Trace ID exists but module tag is missing | Span is not a module entry span or Modulith instrumentation is off | Check module APIs, dependencies, and the right span |
| SecurityContext is lost | Appropriate Spring Security mechanism is not used | Use a security-aware executor if policy requires |
| Task A's tenant appears in task B | Tenant `ThreadLocal` is not restored/cleared | Use accessor + scope cleanup, test with multiple tasks |
| No transaction on worker | Transaction is bound to source thread | Open a new transaction on the worker |
| Reactor pipeline loses context | Relies on `ThreadLocal` instead of Reactor Context/bridge | Use `Context`, `deferContextual`, and proper integration |
| Listener retries but new trace is disconnected | Retry after a long delay or message context not preserved | Use correlation ID/span link; design a new trace if appropriate |
| Propagating too much information | Indiscriminately capturing all request/security data | Whitelist needed context and exclude sensitive data |

## 15. Hands-On Exercise: Preserving Trace Context in Async Module Calls

**Scenario:** the `orders` module receives an HTTP request and submits a stock-reservation task to `inventory` using `ThreadPoolTaskExecutor`. You need to preserve trace/correlation context across the executor and ensure no tenant context leaks between tasks.

| Step | Action | Completion criteria |
| --- | --- | --- |
| 1 | Enable Micrometer Observation/Tracing and an appropriate exporter | HTTP request trace appears in the backend |
| 2 | Create `TenantContext` and `ThreadLocalAccessor` | Tenant context is recognized by the registry |
| 3 | Configure `ContextPropagatingTaskDecorator` on the executor | Tasks submitted via that executor receive snapshots |
| 4 | Call `orders` module, submit task to `inventory` | Worker reads trace/correlation context as configured |
| 5 | Inspect module entry span | Module ID reflects `inventory` at the handler |
| 6 | Submit two tasks from two different tenants | Neither task's tenant appears in the other |
| 7 | Make a task throw an exception | Context scope is cleaned up despite task failure |
| 8 | Test an event listener or retry | Correlation/tracing follows the chosen async policy |
| 9 | Check transaction handling | Worker uses its own transaction when needed, never sharing `EntityManager` |

### 15.1. Self-Check Questions

1. **What is context propagation?** Capturing, propagating, and restoring necessary execution information across thread/async/reactive/message boundaries.
2. **Why doesn't `ThreadLocal` automatically propagate through an executor?** Because each thread has its own `ThreadLocal` value map; a worker thread cannot automatically read values from the request thread.
3. **What are the roles of `ContextRegistry` and `ThreadLocalAccessor`?** The registry stores registered accessors; an accessor defines how to read, set, and clear a specific type of `ThreadLocal` context.
4. **Why must `ContextSnapshot.Scope` be closed?** To restore the previous state and prevent context leakage on reused worker threads.
5. **Does `ContextPropagatingTaskDecorator` make every task in the application propagate context automatically?** No; only tasks routed through the configured executor and registered contexts are handled.
6. **Should an active transaction be propagated to a worker thread?** No; transaction/persistence contexts are typically thread-bound. The worker needs its own transaction boundary.
7. **Is the producer's context always preserved when `@ApplicationModuleListener` retries?** No; retries may happen after the original request/trace has ended. Proper correlation or span links are needed.
8. **Does preserving trace ID mean module attribution is correct?** No; the module ID must reflect the executing module at its entry point.

## 16. Key Takeaways

**Context propagation carries the right execution context across thread, executor, reactive pipeline, and event/message boundaries** so that logs, traces, and essential metadata remain correlated with the originating work. A safe mechanism typically consists of capturing at submission time, restoring within a scope, and then cleaning up/restoring the previous state after the task completes.

Micrometer Context Propagation provides `ThreadLocalAccessor`, `ContextRegistry`, `ContextSnapshot`, and `ContextSnapshotFactory`; Spring provides `ContextPropagatingTaskDecorator` for executor integration. Reactor uses subscription-scoped `Context`. Spring Security has its own mechanisms for security context. With Spring Modulith, verify the actual executor/listener and context bridges in use; delayed or broker-routed events may require a correlation ID or span link rather than keeping the original request span open.

Never propagate transactions, `EntityManager`, request objects, or sensitive data as-is to another thread. **Context propagation is a data-transport mechanism, not an authorization or transaction-guarantee mechanism.** Combined with the module graph, Actuator, event metrics, and tracing, it gives clearer visibility into how a business flow traverses application modules at runtime.

### References

- [Micrometer Context Propagation](https://docs.micrometer.io/context-propagation/reference/): `ThreadLocalAccessor`, `ContextRegistry`, `ContextSnapshot`, and Reactor integration.
- [Spring Framework — Context Propagation](https://docs.spring.io/spring-framework/reference/integration/observability.html): observation and context propagation in Spring.
- [Spring Framework — `ContextPropagatingTaskDecorator` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): propagation for task executors.
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/servlet/integrations/concurrency.html): propagating `SecurityContext` across executors.
- [Spring Modulith — Application Events](https://docs.spring.io/spring-modulith/reference/events.html): event publication, listeners, and Event Publication Registry.
- [OpenTelemetry — Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/): trace context across service/message boundaries.

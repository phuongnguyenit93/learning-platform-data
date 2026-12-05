# Propagating Trace Context Across Custom Executors

## 1. The Problem: Traces Break When Work Switches Threads

In a Spring Boot application using **Spring Modulith**, a request may pass through the `order` module and then submit a task to an executor so the `payment` module handles it on another thread. On the request thread, Micrometer Tracing holds an active span; when the work executes on a worker thread, that context is typically stored in the originating thread's `ThreadLocal` and **does not automatically move to the new thread**.

The consequences can include:

- The request span and the `payment` module span get two different trace IDs.
- The new span becomes a root span instead of having the expected parent–child relationship.
- Logs on the worker thread lack trace/span IDs to correlate with the request.
- With a thread pool, stale context data risks leaking into the next task if restoration/cleanup is done improperly.

**Context propagation** solves carrying active context across execution boundaries. This lesson focuses on application-configured custom executors, using **Micrometer Context Propagation** and Spring Framework's `ContextPropagatingTaskDecorator`. This is an essential skill in the **Context propagation** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**: combining the module graph, Actuator, event metrics, tracing, and context propagation to verify interactions across application modules at runtime.

After this lesson, you will be able to:

1. Explain why `ThreadLocal`-based trace context does not automatically follow a task into a thread pool.
2. Configure a `ThreadPoolTaskExecutor` with `ContextPropagatingTaskDecorator`.
3. Use that executor with `CompletableFuture` or `@Async` to preserve trace context.
4. Understand the capture, restore, and cleanup mechanics of `ContextSnapshot`.
5. Verify parent–child span relationships and diagnose why a custom executor still splits traces.

## 2. What Does Trace Context Contain?

A trace typically contains:

| Component | Meaning |
| --- | --- |
| `traceId` | Trace identifier across an end-to-end processing journey |
| `spanId` | Identifier for a single unit of work |
| `parentSpanId` | Identifies the parent span, if any |
| Baggage | Contextual data propagated with the trace according to configuration policy |
| Observation scope | Active observation/span context inside the currently executing code |

Micrometer Tracing integrates with Micrometer Observation. When a span is opened on a thread, the tracing bridge keeps the active span info in the appropriate context (usually backed by a `ThreadLocal` accessor). Subsequent synchronous calls can create child spans from that context.

However, `ThreadLocal` is **per thread**:

```mermaid
flowchart LR
    subgraph T1["Request thread"]
      A["HTTP span active"] --> B["Submit task"]
      B --> C["ThreadLocal holds trace context"]
    end
    subgraph T2["Worker thread"]
      D["Receives Runnable"] --> E["No context if not propagated"]
      E --> F["New span may become root"]
    end
    B -.-> D
```

A thread pool reuses worker threads across many tasks. Simply copying a few ID values into global variables or ad-hoc `ThreadLocal`s is not enough: context must be restored right when the task runs and cleaned up once the task finishes.

## 3. How Does Micrometer Context Propagation Work?

The **Micrometer Context Propagation** library provides these components:

| Component | Role |
| --- | --- |
| `ThreadLocalAccessor` | Describes how to read, set, and clear one type of `ThreadLocal` context |
| `ContextRegistry` | Registers accessors so the library knows which contexts can be captured/restored |
| `ContextSnapshotFactory` | Creates snapshots from registered contexts |
| `ContextSnapshot` | Stores a snapshot of context at capture time and can apply it to another thread |
| `ContextPropagatingTaskDecorator` | Spring decorator using context propagation to wrap submitted tasks |

Workflow:

1. **Capture:** on the submitting thread, the snapshot reads the active context via registered accessors.
2. **Schedule:** the task is placed into the executor.
3. **Restore:** before the task runs on the worker, the snapshot sets captured contexts onto the worker thread.
4. **Execute:** code runs with the restored trace/observation context.
5. **Cleanup:** when the task finishes, the scope closes and the worker's previous context state is restored/cleared per the accessors.

```mermaid
sequenceDiagram
    participant R as Request thread
    participant D as TaskDecorator
    participant Q as Executor queue
    participant W as Worker thread
    R->>D: submit Runnable
    D->>D: Capture ContextSnapshot
    D->>Q: Enqueue wrapped task
    Q->>W: Worker picks up task
    W->>W: Restore snapshot into scope
    W->>W: Run task and create child span
    W->>W: Close scope, clean up context
    W-->>R: Future completes (if any)
```

**Not every `ThreadLocal` is propagated automatically.** Only contexts with a `ThreadLocalAccessor` registered in `ContextRegistry` (or contexts propagated through an equivalent mechanism) are included in the snapshot. Tracing integrations normally register the accessors required for trace context; application-defined contexts must be registered explicitly. Propagating `SecurityContext`, locale, or MDC also depends on their respective integrations/accessors.

## 4. Configuring a Custom Executor with Spring Framework

`ContextPropagatingTaskDecorator` is available in **Spring Framework 6.1 and later**. With Spring Boot 3.2+ (using Framework 6.1+), you can configure a dedicated `ThreadPoolTaskExecutor`:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class AsyncExecutorConfiguration {

    @Bean("traceAwareExecutor")
    ThreadPoolTaskExecutor traceAwareExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("trace-aware-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
```

Spring manages the bean lifecycle and initializes `ThreadPoolTaskExecutor` after configuration. You do not need to call `initialize()` manually inside the `@Bean` method.

Explanation:

- `traceAwareExecutor` is the bean name so services can select the exact executor.
- `corePoolSize`, `maxPoolSize`, and `queueCapacity` are pool sizing parameters; tune them for load and downstream capacity.
- `threadNamePrefix` helps identify worker threads in logs.
- `ContextPropagatingTaskDecorator` wraps tasks to capture context on submission and restore it during execution.

**Only tasks that actually run through this executor receive the decorator.** If your application also uses another executor, `ForkJoinPool.commonPool()`, `new Thread(...)`, or library-managed threads, those are not automatically covered by this bean.

### 4.1. Using with CompletableFuture

Suppose the `order` module needs to run an operation in the `payment` module on a worker thread:

```java
package com.example.shop.order;

import com.example.shop.payment.PaymentService;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.Executor;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;

@Service
public class OrderWorkflow {

    private final PaymentService payment;
    private final Executor traceAwareExecutor;

    public OrderWorkflow(
            PaymentService payment,
            @Qualifier("traceAwareExecutor") Executor traceAwareExecutor) {
        this.payment = payment;
        this.traceAwareExecutor = traceAwareExecutor;
    }

    public CompletableFuture<Void> authorizeAsync(UUID orderId) {
        return CompletableFuture.runAsync(
            () -> payment.authorize(orderId),
            traceAwareExecutor
        );
    }
}
```

Because `CompletableFuture.runAsync(..., traceAwareExecutor)` targets the decorated executor, context is captured at submission and restored before the lambda executes. The `payment.authorize(...)` call still passes through the injected Spring bean, so Spring Modulith's module instrumentation can create the corresponding span under the propagated context.

Do not omit the executor argument:

```java
// Does not use trace-aware executor: task runs on common pool by default.
CompletableFuture.runAsync(() -> payment.authorize(orderId));
```

If the chain has subsequent async steps, pass the executor explicitly as well:

```java
return CompletableFuture
    .runAsync(() -> payment.authorize(orderId), traceAwareExecutor)
    .thenRunAsync(() -> inventory.reserve(orderId), traceAwareExecutor);
```

Here the two tasks may run on two different workers. The second task must capture/restore context from where it is scheduled according to how `CompletableFuture` executes continuations and the specified executor; verify the actual trace rather than assuming every continuation carries context automatically.

### 4.2. Using with @Async

If you want the Spring proxy to dispatch asynchronous methods:

```java
package com.example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncConfiguration {
}
```

Async method:

```java
package com.example.shop.payment;

import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class PaymentAsyncService {

    @Async("traceAwareExecutor")
    public CompletableFuture<Void> authorize(UUID orderId) {
        // Process payment on traceAwareExecutor.
        return CompletableFuture.completedFuture(null);
    }
}
```

Key requirements:

- The method must be invoked through the Spring proxy (typically a public method on another bean).
- The executor specified in `@Async("traceAwareExecutor")` must be the decorated executor.
- Do not call `this.authorize(...)` inside the same bean and expect `@Async`/proxy interception to apply.
- If using `@Async` without an executor name, Spring picks an executor according to configuration rules; verify whether it is equipped with the decorator.

## 5. Explicit Context Propagation with ContextSnapshot

When not using `ThreadPoolTaskExecutor` or when wrapping a specific task, you can use the Micrometer Context Propagation API directly:

```java
import io.micrometer.context.ContextSnapshot;
import io.micrometer.context.ContextSnapshotFactory;
import java.util.concurrent.Executor;

public void submitWithContext(Executor executor, Runnable task) {
    ContextSnapshotFactory snapshotFactory =
        ContextSnapshotFactory.builder().build();

    ContextSnapshot snapshot = snapshotFactory.captureAll();
    executor.execute(snapshot.wrap(task));
}
```

This code:

1. Creates a factory using registered accessors.
2. Captures context **on the current thread**, before submission.
3. `snapshot.wrap(task)` returns a wrapped task; when executed, it applies context to the executing thread and closes the scope upon completion.

The factory can be created once and reused rather than constructed per task. In Spring Boot, prefer framework-managed registry/context infrastructure and build factories with settings compatible with the application. Do not create a blank standalone `ContextRegistry` and expect it to know Micrometer Tracing's trace context.

### 5.1. ContextSnapshot Does Not Automatically Discover All ThreadLocals

If the application has its own context:

```java
private static final ThreadLocal<String> TENANT =
    new ThreadLocal<>();
```

calling `captureAll()` alone does not guarantee `TENANT` is recorded. You must define and register a `ThreadLocalAccessor<String>` with the `ContextRegistry` used by the snapshot factory. The accessor must accurately define how to get, set, and **clear** the value; cleanup is critical when worker threads are reused.

Do not register `ThreadLocal`s holding secret tokens, personal data, or full request objects unless truly necessary. Context propagation can extend data lifetime and exposure further than intended.

## 6. Verifying That Trace Context Was Propagated

### 6.1. Configuring Tracing for Visibility

Context propagation only carries context; viewing traces requires a tracer, exporter, and backend. Development configuration example with Spring Boot 3.2+ using Micrometer Tracing and OTLP:

```groovy
dependencies {
    implementation "org.springframework.boot:spring-boot-starter-actuator"
    implementation "io.micrometer:micrometer-tracing-bridge-otel"
    runtimeOnly "io.opentelemetry:opentelemetry-exporter-otlp"
}
```

Example `application.yml`:

```yaml
spring:
  application:
    name: shop-modulith

management:
  tracing:
    sampling:
      probability: 1.0
  otlp:
    tracing:
      endpoint: http://localhost:4318/v1/traces
```

This is a sample configuration for a local environment with OTLP/HTTP and a compatible backend listening on port 4318. Endpoint/transport settings depend on the exporter and backend; if using Zipkin or another Boot setup, adjust dependencies/properties per that version's docs. Sampling `1.0` should only be used during testing; production requires sampling tuned for traffic and cost.

If the application already includes tracing via an organization starter/observability stack, do not add a duplicate second bridge/exporter. Spring Modulith Insight can add module instrumentation, while the Micrometer Tracing exporter remains separate configuration.

### 6.2. Traces Before and After Adding the Decorator

An **illustrative** outcome without context propagation:

```text
Trace A: HTTP POST /orders
└── module order: OrderWorkflow.authorizeAsync

Trace B: (new root on worker)
└── module payment: PaymentService.authorize
```

After using an executor with `ContextPropagatingTaskDecorator`:

```text
Trace A: HTTP POST /orders
└── module order: OrderWorkflow.authorizeAsync
    └── module payment: PaymentService.authorize
```

In the expected outcome:

- The `payment` module span shares the same `traceId` as the original trace.
- `parentSpanId` points to the active span captured when the task was submitted (or an intermediate task span if the application explicitly created a separate observation).
- The `payment` span has its own `spanId`.
- The worker thread has a name like `trace-aware-1`, though thread name alone is not proof of successful propagation.

If the task starts after the request/parent span has already finished, the child span may **start after the parent span's end timestamp**. Trace ID and parent relationship can still be preserved, though parent duration will not encompass the task; do not interpret parent duration as total async processing time. For long-running, temporally independent jobs, consider separate traces with span links rather than forcing parent–child relationships that misrepresent business lifecycles.

### 6.3. A Systematic Verification Procedure

1. Call an API that creates a root span, then submit a task to `traceAwareExecutor`.
2. From the worker, invoke a Spring bean belonging to a Modulith-instrumented module API.
3. Find the trace in the backend by service and timestamp.
4. Check whether `traceId` matches between the request and the module span.
5. Check `spanId`/`parentSpanId`, start/end timestamps, and error status.
6. Submit a task **without** going through the decorated executor to compare outcomes.
7. Run multiple consecutive tasks on the same pool to confirm context from the previous task does not leak into the next.

A diagnostic log test can print active trace info at the start of a task to aid investigation, but logs do not replace inspecting the span tree in the backend.

## 7. Thread Pools, Context Cleanup, and Common Pitfalls

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Worker span becomes a new trace | Task runs on an undecorated executor | Check qualifier, executor name, `CompletableFuture` overload |
| Same `traceId` yet missing expected parent | Captured at wrong time or context changed during scheduling | Capture on submitting thread, inspect active span at submit |
| First task has trace, next task inherits old trace | Accessor/decorator fails to restore or clean up | Check accessor, scope close, and reuse of the same worker |
| `@Async` does not propagate context | Spring selects another executor or self-invocation bypasses proxy | Check executor resolution and bean call path |
| One continuation loses trace | Uses `thenApplyAsync`/`thenRunAsync` with common pool or another executor | Pass decorated executor to every async continuation |
| Custom `ThreadLocal` is not propagated | Missing `ThreadLocalAccessor` registration | Register accessor with the right `ContextRegistry` |
| Traces still missing in backend | Sampling, exporter endpoint, backend, or instrumentation issue | Check exporter logs and tracing config |
| Async span extends beyond parent span | Task completes after request already finished | Analyze actual timing and consider span links / separate traces |

### 7.1. Do Not Manually Copy Trace ID via ThreadLocal

A common mistake:

```java
// AVOID: copies only the ID string without restoring the full tracing scope.
String traceId = currentTraceId();
executor.execute(() -> {
    TRACE_ID.set(traceId);
    payment.authorize();
});
```

This does not preserve the active span, parent span, baggage, sampling state, or cleanup. It can also leave stale values on the worker after the task completes. Use Micrometer Context Propagation to transfer **structured context**, rather than rolling a custom trace mechanism around an ID string.

### 7.2. Context Propagation Does Not Mean Transaction Propagation

Propagating trace context does not carry database transactions onto worker threads. A Spring transaction is typically bound to a thread/transaction manager; async tasks need their own transaction if required. With Spring Modulith's `@ApplicationModuleListener`, listeners execute with their own transactional semantics after the event-publishing transaction commits. Never assume having the same trace ID means sharing the same transaction, `EntityManager`, or security context.

Similarly, propagating trace context does not automatically propagate the entire request scope, MDC, security principal, or locale. Each context type requires its own accessor/integration and policy.

## 8. Combining with Spring Modulith and Event Listeners

Spring Modulith instruments calls into Spring components that belong to module APIs. When a module dispatches work through a custom executor, the decorator keeps trace context present when the worker calls another module's API.

For async listeners, such as `@ApplicationModuleListener`:

```java
package com.example.shop.inventory;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryOnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Process stock reservation after the event-publishing transaction commits.
    }
}
```

To preserve trace context for the listener, identify the **actual executor** used by the listener's async mechanism and ensure that executor has propagation configured. Simply declaring `traceAwareExecutor` does not mean every Spring Modulith listener automatically switches to it. Executor selection and configuration hooks depend on the Spring Modulith/Spring Framework version; inspect current event publication/async settings before making changes.

If publisher and listener are separated in time, a publication is resubmitted after restart, or it runs on another instance, context may be restored via transport/registry trace propagation or start a new trace. Do not assume a retry occurring minutes later will always be a synchronous child span of the original HTTP request. Controlled event IDs in logs/traces can correlate attempts.

### 8.1. Which Executor Is Decorated?

| Where the task runs | Protected by the example `traceAwareExecutor` bean? | What to do |
| --- | --- | --- |
| `CompletableFuture.runAsync(task, traceAwareExecutor)` | Yes | Confirm the task actually uses that bean |
| `@Async("traceAwareExecutor")` | Yes | Enable async and invoke through Spring proxy |
| `CompletableFuture.runAsync(task)` | No | Pass the decorated executor |
| `@Async` without specifying an executor | Uncertain | Verify which executor Spring selects |
| `new Thread(task).start()` | No | Avoid raw thread creation; use a managed executor |
| `ForkJoinPool.commonPool()` | No | Supply a decorated executor to async continuations |
| Spring Modulith async event listener | Depends on actual configuration | Configure the executor the listener actually uses |

## 9. Security, Performance, and Operations

- **Sampling:** propagation may be working while traces are still absent if sampling drops them. Sampling is not a propagation failure.
- **Overhead:** context snapshotting and restoration carry small per-task overhead; avoid unnecessarily creating new executors or snapshot factories per request.
- **Thread pools:** size queues and pools according to processing time, dependency latency, and graceful shutdown needs; oversized queues can hold tasks/contexts too long.
- **Minimal context:** propagate only data needed for tracing/diagnostics; do not propagate full requests, large payloads, or credentials.
- **Cleanup:** always use auto-closing scopes/wrappers; never manually set a `ThreadLocal` and forget to remove it.
- **Log correlation:** trace ID/span ID are helpful for correlating logs and traces, but should not be used as Prometheus tags.
- **Transactions:** manage separately; propagation does not transfer transactions to workers.

## 10. Practice Checklist

- [ ] Identify the exact thread/executor where tasks are submitted and where they execute.
- [ ] Use Spring Framework 6.1+ providing `ContextPropagatingTaskDecorator`.
- [ ] Configure `ThreadPoolTaskExecutor` and attach the decorator before executor initialization.
- [ ] Use the exact executor bean via `@Qualifier`, `@Async`, or the executor parameter of `CompletableFuture`.
- [ ] Understand that capture happens at submit time and restore/cleanup wraps task execution on the worker.
- [ ] Do not assume every `ThreadLocal` propagates automatically; custom contexts require a `ThreadLocalAccessor`.
- [ ] Ensure tracing bridge, exporter, and backend are configured, with appropriate sampling during testing.
- [ ] Verify matching `traceId`, distinct `spanId`, and sensible `parentSpanId` on traces.
- [ ] Run multiple tasks on the same worker pool to ensure context does not leak to subsequent tasks.
- [ ] Distinguish trace propagation from transactions, security context, and event publication lifecycles.
- [ ] Verify the actual executor used by Spring Modulith async listeners before concluding propagation is active.

## References

- [Micrometer Context Propagation — Reference](https://docs.micrometer.io/context-propagation/reference/): `ContextRegistry`, `ThreadLocalAccessor`, `ContextSnapshot`, and capture/restore.
- [Spring Framework — ContextPropagatingTaskDecorator Javadoc](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): decorator for task execution.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `TaskExecutor`, `TaskDecorator`, `@Async`, and executor configuration.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): Micrometer Tracing, sampling, propagation, and exporters.
- [Spring Modulith — Production-ready Features](https://docs.spring.io/spring-modulith/reference/production-ready.html): module invocation spans and observability.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, async processing, and the publication registry.

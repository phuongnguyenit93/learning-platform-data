# @Async and propagate-context

> **Chapter:** Context propagation  
> **Context:** Spring Modulith helps observe application module boundaries and interactions in a Spring Boot application. This lesson focuses on preserving **observation/tracing context** when a call moves from a request thread to an executor via `@Async`, configuring `ContextPropagatingTaskDecorator` or `spring.task.execution.propagate-context`, and understanding the limits of context propagation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how `@Async` delegates work to a `TaskExecutor` and why proxies/self-invocation affect asynchronous execution.
2. Distinguish `ThreadLocal`, Micrometer Observation Context, trace context, MDC, transaction context, and security context.
3. Configure `ContextPropagatingTaskDecorator` for a custom executor, or enable `spring.task.execution.propagate-context` for Spring Boot's auto-configured executor on supported versions.
4. Build an async worker that logs with the same trace ID and creates an appropriate child observation/span.
5. Verify parent–child traces, handle exceptions, and diagnose issues caused by choosing the wrong executor or missing context propagation.

## 1. The Problem That Appears When Switching Threads

An HTTP request enters the application. Spring Boot/Micrometer can place the current observation or tracing context into a `ThreadLocal` on the request thread. Subsequent synchronous calls on that thread can see the active context.

When code calls an `@Async` method, Spring submits the task to a `TaskExecutor`. The task may execute on **another thread**, reused across many requests. The submitting thread's `ThreadLocal` does not automatically appear on the receiving thread.

Example:

```text
Thread: http-nio-8080-exec-3
  traceId = T1
  spanId  = S1
  |
  +-- call invoiceWorker.sendAsync()
         |
         +-- submit task to executor

Thread: async-2
  traceId = ?       <- Initial ThreadLocal may be empty
  spanId  = ?
  |
  +-- run sendAsync()
```

If context is not propagated, logs from the async task may lack `traceId`/`spanId`; spans created in the task may become a new trace or fail to connect to the originating request. This makes it difficult to investigate a business flow across modules.

**Context propagation** solves capturing context at task submission, restoring it while the task runs, and then restoring thread state before returning the thread to the pool.

## 2. How Does `@Async` Work?

`@Async` marks a method so Spring executes the call through a `TaskExecutor`. The caller usually does not wait for the method body to finish; receiving a result depends on the return type.

### 2.1. Enabling Async Processing

In a Spring application:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncConfiguration {
}
```

`@EnableAsync` activates processing of the `@Async` annotation. If using Spring Boot, inspect the auto-configuration and actual executor before declaring yet another pool.

### 2.2. Placing `@Async` on a Spring Bean

```java
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
class ReceiptSender {

    @Async
    public CompletableFuture<Void> send(UUID orderId) {
        // Send receipt asynchronously.
        return CompletableFuture.completedFuture(null);
    }
}
```

Common return types:

| Return type | Meaning |
| --- | --- |
| `void` | Caller receives no result; exceptions must be handled by `AsyncUncaughtExceptionHandler` or dedicated logging/monitoring. |
| `Future<T>` | Caller can retrieve the result later via `get()`. |
| `CompletableFuture<T>` | Supports composition, callbacks, and asynchronous error handling. |

If the method returns `Future`/`CompletableFuture`, exceptions inside the task are propagated to the async result and typically observed when the caller invokes `get()` or attaches callbacks. With `void`, exceptions cannot be returned to the caller that way; Spring logs them by default unless an appropriate handler is configured.

### 2.3. `@Async` Relies on Proxies

In default proxy mode, the call must pass **through the Spring proxy** so the interceptor routes the method to the executor.

Example that does not run asynchronously as expected:

```java
@Service
class OrderService {

    public void checkout() {
        sendReceipt(); // self-invocation: direct call on this
    }

    @Async
    public void sendReceipt() {
        // Not intercepted by the proxy along this internal call path.
    }
}
```

Extract the worker into a separate bean:

```java
@Service
class OrderService {

    private final ReceiptSender receiptSender;

    OrderService(ReceiptSender receiptSender) {
        this.receiptSender = receiptSender;
    }

    public void checkout(UUID orderId) {
        receiptSender.send(orderId); // called through Spring proxy
    }
}
```

Beyond self-invocation, an object instantiated manually with `new` is also not managed by a Spring proxy. When verifying `@Async`, confirm the method is invoked on a Spring-managed bean and the call path actually goes through the proxy.

### 2.4. Choosing the Executor

`@Async` can specify an executor:

```java
@Async("contextAwareExecutor")
public CompletableFuture<Void> send(UUID orderId) {
    // ...
    return CompletableFuture.completedFuture(null);
}
```

If no qualifier is specified, Spring uses the executor configured for async support; in Spring Boot, the auto-configured executor may be used unless a custom `Executor`/`AsyncConfigurer` overrides the selection. Do not configure one executor and assume every `@Async` method runs on it: verify the qualifier and actual configuration.

## 3. Types of Context to Distinguish

The word "context" is used for many kinds of data. Each has a different lifecycle and propagation mechanism.

| Context | Examples | Automatically follows thread on `@Async`? | Role |
| --- | --- | --- | --- |
| Observation context | Current Micrometer observation | Not by default | Attaches metadata and scope for an observed activity |
| Tracing context | `traceId`, `spanId`, current span | Not by default without propagation | Links spans into a trace |
| Logging MDC | `traceId`, `spanId`, request correlation fields | Not by default | Gives logs on the receiving thread matching correlation fields |
| Security context | Principal, authorities | Must not be assumed | Controls identity/permissions of an operation |
| Transaction context | Thread-bound transaction, JDBC connection | Not transferred to the async thread as a shared transaction | Manages commit/rollback |
| Business context | `orderId`, tenant key, locale | Only when explicitly passed/configured by the application | Business information for the task |

`ContextPropagatingTaskDecorator` integrates with Micrometer Context Propagation to capture/restore contexts that have registered accessors. It does not turn every `ThreadLocal` in the application into automatically propagated data.

**Specifically:** propagating trace context does not mean propagating transaction or security context. An async task typically runs in its own transaction if it starts one; it does not continue the JDBC transaction running on the request thread. If `SecurityContext` must be propagated, use Spring Security's dedicated mechanism, such as `DelegatingSecurityContextAsyncTaskExecutor`, per application policy.

## 4. Micrometer Context Propagation and `ContextPropagatingTaskDecorator`

### 4.1. Capture/Restore Mechanism

Micrometer Context Propagation provides a mechanism to capture context from the current thread and restore the corresponding context when a task executes on another thread. Spring Framework provides:

```java
org.springframework.core.task.support.ContextPropagatingTaskDecorator
```

This decorator wraps a `Runnable`/task so context is captured at submission time and restored during task execution. When the task completes, the scope is closed so the previous request's context does not leak into the next task on the thread pool.

Logical flow:

```mermaid
sequenceDiagram
    participant R as Request thread
    participant D as Task decorator
    participant E as Executor thread
    R->>D: submit task with current context
    D->>D: capture context snapshot
    D->>E: dispatch wrapped task
    E->>D: start wrapped task
    D->>E: restore observation / tracing context
    E->>E: run async method
    E->>D: finish task
    D->>E: close scope, restore previous context
```

The decorator does not make the task synchronous. It only ensures the appropriate context is present during task execution.

### 4.2. What Gets Propagated Depends on Accessors

Context Propagation operates through registered `ThreadLocalAccessor`s or matching accessors. Micrometer/Spring provide integrations for common observability contexts, but a custom `ThreadLocal` defined in your application is not automatically known for capture/restore.

If your application has custom context:

1. Determine whether the data truly needs to cross thread boundaries.
2. Choose an accessor or pass the data explicitly as a task parameter.
3. Define its lifecycle, cleanup, and access controls.
4. Verify old context is not retained when the executor reuses threads.

Do not copy all `ThreadLocal`s indiscriminately. Some data is tied to thread-bound resources, such as transaction resources, which cannot safely move to another thread.

## 5. Configuration by Spring Boot Version

This is an area where configuration mistakes are common. Distinguish **Boot's auto-configured executor** from **application-created executors**, and verify the minor version in use.

### 5.1. Spring Boot 3.5: Using `ContextPropagatingTaskDecorator`

Spring Boot 3.5 observability documentation shows registering the decorator:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;

@Configuration(proxyBeanMethods = false)
class ContextPropagationConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }
}
```

For Boot's auto-configured executor, a `TaskDecorator` bean can be picked up in auto-configuration. If your application declares its own executor, attach the decorator to **the executor actually running the tasks**; merely having a decorator bean is not enough if a custom executor does not use it.

Example custom executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class CustomAsyncExecutorConfiguration {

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
```

The `@Bean` method returns the executor so Spring manages its lifecycle. `@Async("contextAwareExecutor")` selects this exact executor. If you configure an executor via `AsyncConfigurer` or another default bean name, verify that async methods actually run on the decorated executor.

### 5.2. Spring Boot 4.x: Opt-In for Auto-Configured Executor on Supported Versions

Recent Spring Boot documentation includes the property:

```yaml
spring:
  task:
    execution:
      propagate-context: true
```

This property enables context propagation for Spring Boot's auto-configured `AsyncTaskExecutor` on supported versions. Its default value is `false`.

If your application defines its own `AsyncTaskExecutor`/`ThreadPoolTaskExecutor`, you still need to attach `ContextPropagatingTaskDecorator` to the custom executor:

```java
executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
```

Do not assume this property applies mechanically to every executor in the context. Executors created by other libraries, qualified executors, or custom task schedulers may require separate configuration.

### 5.3. Choosing Configuration by Situation

| Executor in use | Configuration approach |
| --- | --- |
| Boot auto-configured `AsyncTaskExecutor` on a version supporting `spring.task.execution.propagate-context` | Set the property to `true` |
| Boot auto-configured executor on documentation lines guiding a `ContextPropagatingTaskDecorator` bean | Register the decorator bean per your version's docs |
| Application-created `ThreadPoolTaskExecutor` | Call `setTaskDecorator(new ContextPropagatingTaskDecorator())` on that executor |
| Executor with a custom name/qualifier for `@Async("...")` | Attach the decorator directly to the executor selected by the qualifier |
| Reactor pipeline | Check `spring.reactor.context-propagation`; separate from `@Async` configuration |
| Library or messaging binder executor | Follow that integration's executor configuration; do not assume Boot's property applies |

**Minor version note:** Boot 3.5 documentation describes registering `ContextPropagatingTaskDecorator`; newer Boot documentation describes the opt-in property for the auto-configured `AsyncTaskExecutor`. Always consult the documentation for your exact minor version and verify the actual executor before deploying.

## 6. Complete Example: Async Worker Still Logs the Same Trace

Suppose we have an order-placement request. The `orders` module needs to send a receipt asynchronously after saving the order.

### 6.1. Context-Propagating Executor

Assuming a custom executor:

```java
@Bean("contextAwareExecutor")
ThreadPoolTaskExecutor contextAwareExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(100);
    executor.setThreadNamePrefix("receipt-");
    executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
    return executor;
}
```

### 6.2. Async Worker

```java
package com.example.shop.notifications;

import io.micrometer.observation.Observation;
import io.micrometer.observation.ObservationRegistry;
import java.util.UUID;
import java.util.concurrent.CompletableFuture;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;

@Service
public class ReceiptWorker {

    private final ObservationRegistry observationRegistry;

    public ReceiptWorker(ObservationRegistry observationRegistry) {
        this.observationRegistry = observationRegistry;
    }

    @Async("contextAwareExecutor")
    public CompletableFuture<Void> send(UUID orderId) {
        Observation.createNotStarted("notifications.receipt.send", observationRegistry)
                .lowCardinalityKeyValue("notification.type", "receipt")
                .observe(() -> {
                    // Send receipt or call notification gateway.
                    // Do not write raw tokens/emails into span attributes.
                });

        return CompletableFuture.completedFuture(null);
    }
}
```

`ContextPropagatingTaskDecorator` captures the current observation/tracing context from the caller and restores it on the async thread. The `notifications.receipt.send` observation is created **inside** that context, so when the tracing handler is active, the new span can become a child of the captured span.

Adding `@Async` alone does not automatically create a child span for the whole method. `@Async` dispatches the task to an executor; the decorator propagates context; a dedicated span for the work only appears when proper instrumentation/observation is present, such as the `Observation` created in this example.

### 6.3. Caller in Another Bean

```java
package com.example.shop.orders;

import com.example.shop.notifications.ReceiptWorker;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CheckoutService {

    private final ReceiptWorker receiptWorker;

    public CheckoutService(ReceiptWorker receiptWorker) {
        this.receiptWorker = receiptWorker;
    }

    public UUID checkout() {
        UUID orderId = UUID.randomUUID();
        // Save order here.
        receiptWorker.send(orderId);
        return orderId;
    }
}
```

Because `ReceiptWorker` is a separate Spring bean, the call goes through the `@Async` proxy. This example omits the repository and `CompletableFuture` result handling; a real application must explicitly decide when to await the task, how to handle errors, and whether the task should be retried.

### 6.4. Illustrative Trace Tree

```text
HTTP POST /orders
└── orders.CheckoutService.checkout
    └── notifications.receipt.send
        notification.type = receipt
        thread = receipt-1
```

If context propagation is working, the spans can share the same `traceId`; the receipt span has its parent set from the captured context. A different thread name does not turn it into a new trace.

Without context propagation:

```text
Trace T1
└── HTTP POST /orders
    └── orders.CheckoutService.checkout

Trace T2
└── notifications.receipt.send
```

These are two illustrative visualizations. Tracing backends, parent-based sampling, span links, and capture timing can alter the detailed tree display. Always inspect `traceId`, `spanId`, and `parentSpanId` to confirm—not just waterfall position.

## 7. Context Propagation Is Not Transaction Propagation

Suppose:

```java
@Transactional
public UUID checkout() {
    Order order = repository.save(new Order());
    receiptWorker.send(order.getId());
    return order.getId();
}
```

`checkout()` runs inside the request thread's transaction. `receiptWorker.send()` runs on another executor thread. Context propagation can preserve tracing/observation context, but **it does not transfer an active JDBC transaction to the async thread**.

Consequences:

- The async worker may run before or after the caller's transaction commits, depending on submission timing and the executor.
- If the worker reads newly written data before the transaction commits, it may not see that record yet.
- If the receipt must only be sent after the order commits, use a transactional event listener or an appropriate after-commit mechanism.
- If the worker needs to write to the database, open a dedicated transaction for the worker when needed.
- Worker failures do not automatically roll back the caller's already-committed transaction.

### 7.1. Coordinating with Spring Modulith Event Listeners

Spring Modulith provides `@ApplicationModuleListener` for transactional event listeners that run asynchronously in a new transaction per the annotation's semantics. Example:

```java
@Component
class OnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Reserve inventory or send notification request.
    }
}
```

This is a different mechanism from putting `@Async` on an arbitrary method:

| Mechanism | When it runs | Transaction |
| --- | --- | --- |
| Standard `@Async` | When caller invokes method through proxy/executor | Does not transfer caller's transaction |
| `@TransactionalEventListener` | Per configured transaction phase, typically `AFTER_COMMIT` | Listener invoked per transaction phase |
| `@ApplicationModuleListener` | Spring Modulith's asynchronous transactional event listener | Runs in a new transaction per the annotation's semantics |

Context propagation is an orthogonal axis. If you want the listener's span to continue the event publisher's trace context, the executor running the listener must also have propagation configured. Do not infer from the fact that a listener runs after commit that trace context was definitely propagated.

## 8. Tracing Context, MDC, and Correlation IDs

When tracing is enabled, logs can include `traceId` and `spanId` through MDC. If an async task runs with context propagation, the corresponding correlation values can appear in logs on the executor thread.

Separate three types of IDs:

| Value | Scope |
| --- | --- |
| `traceId` | Links spans belonging to the same trace |
| `spanId` | Identifies a specific span |
| `orderId` | Identifies an order, potentially spanning multiple requests/tasks/retries |

A single order can span multiple traces—for instance, the order-creation request, a retry job, and a payment-gateway callback. Thus `orderId` is a **business correlation ID**, not a replacement for `traceId`.

If baggage or a business correlation field is needed:

- Choose a non-sensitive field with bounded length.
- Configure propagation across required transports.
- Put it into MDC/span attributes only where lookup is needed.
- Do not use high-cardinality IDs as metric tags.
- Verify the field is cleared/restored within the proper scope after the task ends.

`ContextPropagatingTaskDecorator` handles only contexts with registered accessors. If an application sets a custom MDC key that is not registered in the propagation mechanism, it may not propagate as expected.

## 9. Distinguishing `@Async` from Reactive Context Propagation

Spring Boot supports context propagation across multiple execution models:

| Execution model | Where context is managed | Typical configuration |
| --- | --- | --- |
| `@Async`/`AsyncTaskExecutor` | Task moves across executor/thread | `ContextPropagatingTaskDecorator` or property for auto-configured executor on supported versions |
| Reactor | Reactor `Context` across operators; sometimes bridged with `ThreadLocal` | `spring.reactor.context-propagation=auto` when appropriate |
| HTTP client to another service | Trace context via HTTP headers | Use auto-configured `RestClient`/`WebClient` builders or clients to inject/extract context |
| Custom executor | Context on task-executing thread | Attach decorator to the right executor |

The property:

```yaml
spring:
  reactor:
    context-propagation: auto
```

primarily controls context propagation for Reactor operators. It **does not replace** `TaskDecorator` configuration for a custom `ThreadPoolTaskExecutor`.

## 10. Verifying Propagation with Logs and Traces

### Step 1: Confirm `@Async` Actually Applies

- `@EnableAsync` or equivalent mechanism is enabled.
- Caller invokes the bean through a Spring proxy.
- Method uses the right executor qualifier.
- Task actually executes on an executor thread, not synchronously due to self-invocation.

### Step 2: Confirm the Decorator Is Attached to the Right Executor

If the executor is application-created, check `setTaskDecorator(...)` on the exact executor used by `@Async`. If using the auto-configured executor, verify property/bean customization matching your Boot version.

### Step 3: Trigger a Traced Request

Enable the tracing bridge/exporter, use appropriate lab sampling, and send a request through the async call path. Record the `traceId` on the request thread.

### Step 4: Log `traceId` in the Worker

Log inside the async method and inspect MDC/trace context. Do not use `Thread.currentThread().getName()` as sole proof; a different thread name is expected.

### Step 5: Create an Observation in the Async Worker

If you want a dedicated span for the async work, create an observation or use appropriate instrumentation inside the method. Then verify:

1. Does the worker span appear?
2. Does `traceId` match the request?
3. Does `parentSpanId` point to the parent span from the captured context?
4. Does the span have the expected status/error attributes?

### Step 6: Verify Context Cleanup

Send multiple consecutive requests through the same executor. Confirm later request tasks never carry `traceId`, tenant, or MDC from earlier requests. Context must be restored within the scope and cleaned up when the task finishes.

### Step 7: Verify Business Outcome

A properly linked trace still does not prove the receipt was sent successfully. Check task status, error logs, gateway responses, and business data.

## 11. Handling Exceptions in Async Tasks

### 11.1. With `CompletableFuture`

```java
CompletableFuture<Void> future = receiptWorker.send(orderId);

future.whenComplete((ignored, error) -> {
    if (error != null) {
        // Record failure or hand off to retry mechanism.
    }
});
```

Task exceptions are surfaced through the future. If the caller depends on the result, handle completion, timeouts, and cancellation according to policy.

### 11.2. With `void`

```java
@Async("contextAwareExecutor")
public void send(UUID orderId) {
    // ...
}
```

The caller receives no future. To handle uncaught exceptions from the method, configure `AsyncUncaughtExceptionHandler` via `AsyncConfigurer` or the corresponding async mechanism. Do not assume errors automatically propagate back to the HTTP request that submitted the task.

### 11.3. Decorator Does Not Replace Error Handling

`ContextPropagatingTaskDecorator` only manages context around task execution. It does not:

- Retry failed tasks.
- Guarantee durable delivery if the process crashes.
- Record publications in the Event Publication Registry.
- Automatically roll back the caller's transaction.
- Propagate `void` exceptions back to the request thread.

If work must be reliably delivered after commit, consider Spring Modulith's Event Publication Registry, a transactional outbox, or an appropriate durable queue.

## 12. Common Pitfalls

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `@Async` still runs on request thread | Async not enabled, self-invocation, calling non-Spring-managed object | Check `@EnableAsync`, proxy, and bean boundaries |
| Worker runs on another thread but logs lose `traceId` | Executor lacks context decorator/property | Check actual executor, `TaskDecorator`, and Boot version |
| Only some `@Async` methods have context | Methods use different executor qualifiers | Attach decorator to every executor needing propagation |
| Decorator bean exists but context is missing | Custom executor does not use that bean | Call `setTaskDecorator` directly or configure builder/executor |
| `spring.task.execution.propagate-context=true` has no effect | Boot version unsupported or executor is not auto-configured | Consult exact minor version docs; custom executors need decorator |
| Worker gets a new trace instead of request trace | Tracing context not captured/restored or worker triggered from another source | Check task submit point, decorator, and parent context |
| Worker has trace ID but no dedicated span | Context propagated but method lacks instrumentation | Add observation/span for the work to measure |
| MDC contains stale data from previous request | Context not restored/cleared in scope or buggy custom `ThreadLocal` accessor | Check decorator/accessor and run multiple tasks on the same pool |
| Async listener does not run after rollback | `AFTER_COMMIT` listener is skipped when transaction rolls back | Check transaction outcome and event publication |
| Worker does not see newly saved data | Runs before commit or uses separate transaction | Wait for after-commit/event listener or adjust transaction design |
| Exception in `void @Async` never reaches caller | No `Future` to carry error | Use `AsyncUncaughtExceptionHandler`, log/monitor, or change return type |
| Same trace ID yet task processes wrong tenant data | Trace propagation does not guarantee custom tenant context propagation | Pass tenant ID explicitly and configure a dedicated accessor if needed |

## 13. Limitations and Operational Notes

1. **Context propagation has overhead.** Capture/restore adds per-task work; enable it only on executors that need observability or context.
2. **Do not propagate thread-bound resources arbitrarily.** JDBC connections and transaction synchronizations must not be copied to async threads.
3. **Do not treat context as durable data.** Process crashes or broker-routed tasks do not preserve `ThreadLocal`; for messaging, use headers/metadata and transport propagation mechanisms.
4. **Do not rely on thread names.** Pools reuse threads; thread names aid diagnostics but do not prove trace relationships.
5. **Do not log secrets/PII.** Traces, MDC, and baggage are typically shipped to centralized backends.
6. **Sampling can hide traces.** In labs you may increase sampling; in production choose rates based on traffic and cost.
7. **Context does not automatically create spans for every method.** The decorator propagates context; observing a specific activity requires instrumentation.
8. **Do not confuse traces with transactions.** Parent–child spans are tracing relationships; transaction boundaries are still governed by the transaction manager and execution model.

## 14. Self-Check Exercises

### Question 1 — Why Was the Trace ID Lost?

A request has trace ID `T1` and calls `receiptWorker.send()` with `@Async`. The worker runs on thread `receipt-2`, yet logs have no trace ID. List three things to check first.

### Question 2 — Boot Auto-Configured or Custom Executor?

An application sets `spring.task.execution.propagate-context=true`, yet an `@Async("mailExecutor")` method still loses context. What is the likely cause and where should you fix it?

### Question 3 — Self-Invocation

`checkout()` and `sendReceipt()` live in the same class. `checkout()` directly calls `sendReceipt()`, which is annotated with `@Async`. Why might the method fail to run asynchronously? Propose how to structure the beans.

### Question 4 — Transactions

`@Transactional checkout()` saves an order and immediately calls an async worker to read the order. The worker occasionally fails to find the record. Can context propagation fix this?

### Question 5 — Spans and Context

After adding `ContextPropagatingTaskDecorator`, worker logs show the right trace ID, yet the trace UI has no dedicated span for `sendReceipt()`. Can you conclude the decorator is broken?

### Question 6 — Security Context

An application uses `SecurityContextHolder` on the request thread and wants the async worker to read the same principal. Can you assume `ContextPropagatingTaskDecorator` propagates all security context?

### Suggested Answers

1. Verify `@EnableAsync`/proxy, the actual executor, and the decorator/property for your Boot version; then check tracing handlers/exporter.
2. `mailExecutor` may be a custom executor, so Boot's property for the auto-configured executor does not apply. Attach `ContextPropagatingTaskDecorator` directly to `mailExecutor`.
3. Proxy mode does not intercept self-invocation. Extract the worker into a separate Spring bean and inject it into `OrderService`.
4. **No.** Context propagation does not wait for transaction commit and does not move a JDBC transaction to another thread. Use an after-commit/event listener or appropriate data synchronization.
5. **No.** The decorator propagates context; it does not automatically create spans for every method. Add an observation/instrumentation for the work you want to measure.
6. **No.** Security context has its own mechanism. Use a Spring Security-integrated executor such as `DelegatingSecurityContextAsyncTaskExecutor` when appropriate and verify security policies.

## 15. Implementation Checklist

- [ ] Async processing is enabled and calls go through a Spring proxy.
- [ ] The actual executor used by each `@Async` method is identified.
- [ ] Property or `ContextPropagatingTaskDecorator` is chosen according to your Spring Boot version.
- [ ] For custom executors, the decorator is attached directly to that executor.
- [ ] `traceId`/`spanId` logs are verified on both request and worker.
- [ ] Child spans are verified via `traceId`, `spanId`, and `parentSpanId` when observations exist.
- [ ] Context is verified to be restored/cleared across two tasks running on the same pool.
- [ ] Transaction context and security context are separated from tracing context.
- [ ] Exception handling, timeouts, retries, and durable task policies are defined.
- [ ] Secrets/PII are excluded from logs, span attributes, and baggage.

## 16. Key Takeaways

`@Async` offloads a method to a `TaskExecutor`; switching threads means `ThreadLocal` observation/tracing context is not restored automatically. `ContextPropagatingTaskDecorator` captures context at submission time and restores it during task execution. For the auto-configured executor, newer Spring Boot versions may offer `spring.task.execution.propagate-context`; for custom executors, configure the decorator on **the exact executor**.

Context propagation correlates async task logs and spans with the originating request, but it does not create spans for every method, does not transfer JDBC transactions, and does not replace security mechanisms. Check proxies, executors, parent traces, transaction boundaries, and business outcomes as distinct concerns.

### References

- [Spring Boot 3.5 — Observability / Context Propagation](https://docs.spring.io/spring-boot/3.5/reference/actuator/observability.html): `ContextPropagatingTaskDecorator` for `@Async` and `AsyncTaskExecutor`.
- [Spring Boot — Observability / Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html): `spring.task.execution.propagate-context` property for the auto-configured executor in current docs and decorator for custom executors.
- [Spring Boot 3.5 — Task Execution and Scheduling](https://docs.spring.io/spring-boot/3.5/reference/features/task-execution-and-scheduling.html): auto-configured `AsyncTaskExecutor` and how Spring Boot uses executors.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, executor qualifiers, return types, and exception handling.
- [Spring Framework — Observability Support](https://docs.spring.io/spring-framework/reference/integration/observability.html): `ContextPropagatingTaskDecorator` and async event listeners.
- [Micrometer — Context Propagation](https://docs.micrometer.io/context-propagation/reference/): capturing/restoring context across threads and accessors.
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html): `@ApplicationModuleListener`, transaction phases, and event publication.

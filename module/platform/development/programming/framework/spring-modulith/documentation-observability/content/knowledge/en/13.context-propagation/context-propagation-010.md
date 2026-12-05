# Lost Context and Disconnected Traces

## 1. The Problem in Spring Modulith Applications

In a Spring Boot application using **Spring Modulith**, a business request can traverse multiple application modules. For instance, an order-creation request enters the `orders` module, publishes an `OrderPlaced` domain event, and then the `inventory` module reserves stock while `notifications` sends a notification. When all operations run synchronously on the same thread, tracing can typically link the spans into a single trace. However, if a listener moves onto another executor, runs via `@Async`, Reactor, or a message broker, **context may fail to travel with the work**.

Common symptoms:

- Publisher logs contain `traceId`, while listener logs do not.
- The HTTP trace ends after publishing the event; the listener appears as a brand-new trace or has no linked span.
- Spans for `inventory`/`notifications` lack the expected parent–child relationship or span link.
- You cannot trace a single request from the publishing module to the receiving module even though business logic succeeds.

This is a **context propagation** problem. Context contains state attached to the ongoing execution, such as active trace/span info, baggage, and MDC. When execution switches threads or crosses a process boundary, an intentional context-transfer mechanism is required.

This lesson belongs to the **Context propagation** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. The goal is to understand why losing context splits traces, how to propagate context across executors and async mechanisms, how to verify using module spans, logging, and tracing backends, and how to separate observability context from transaction/security contexts.

After this lesson, you will be able to:

- Explain the differences among trace context, MDC, Reactor Context, and `ThreadLocal`.
- Identify boundaries prone to losing context: `@Async`, executors, event multicasters, `CompletableFuture`, Reactor, and message brokers.
- Configure `ContextPropagatingTaskDecorator` on the right executor and verify calls actually use it.
- Understand trace context inject/extract via message headers and the boundaries of cross-process propagation.
- Diagnose split traces, spans missing `traceId`, and uncorrelated logs.
- Cross-check traces against the module graph and event metrics to avoid false conclusions about business behavior.

## 2. What Do Context and Trace Context Contain?

**Context** is the set of information accompanying an execution unit. In observability, context can contain:

| Component | Meaning | Example |
| --- | --- | --- |
| `traceId` | Identifier for the entire correlated tracing journey. | An order request along with its linked child operations. |
| `spanId` | Identifier for a specific span inside a trace. | The span processing `inventory.reserve(...)`. |
| Parent/span relationship | Shows the relationship between the current operation and its caller. | Listener span is a child of or linked to the publisher span per the tracing model. |
| Baggage | Contextual values forwarded across boundaries per propagator settings. | A region code or permitted tenant key. |
| MDC | Key-value pairs bound to the logging framework for log output. | `traceId`, `spanId` in the log pattern. |
| Observation context | Micrometer Observation context holding metadata for observation handlers. | Module identifier, operation name. |

These components are related yet not identical. `traceId`/`spanId` belong to tracing; MDC is a logging-support mechanism; Micrometer Observation has its own context and handlers. An integrated system may map trace context into MDC, but whether MDC is present or missing is not the sole proof of whether trace context was propagated properly.

### 2.1. Why Does ThreadLocal Cause Trouble When Switching Threads?

Many libraries store current context in **`ThreadLocal`**. A `ThreadLocal` binds a value to one specific thread:

```text
Thread A:
  current trace = traceId 7ab...
  MDC:
    traceId = 7ab...

Thread B:
  current trace = (no context propagated)
  MDC:
    (empty or holds a different value)
```

When work moves from Thread A to Thread B, A's `ThreadLocal` does not automatically appear on B. Thread B may also be a reused worker from a thread pool; if the application sets `ThreadLocal` manually without proper cleanup, data from an earlier task can even leak into the next task.

**Do not manually copy a few MDC keys and treat that as complete trace context propagation.** Trace context also carries sampling state, parent/span relationships, baggage, and tracer-managed internals. Use Micrometer Tracing/Context Propagation integrations to capture, restore, and clean up context.

### 2.2. What Does a Disconnected Trace Look Like?

```mermaid
flowchart TD
    A["HTTP request<br/>traceId = T1"] --> B["orders: placeOrder"]
    B --> C["publish OrderPlaced"]
    C --> D["Dispatch listener to executor"]
    D --> E["inventory listener<br/>no context"]
    E --> F["New trace T2 or span not exported"]
    style F stroke-dasharray: 5 5
```

When context is propagated properly, the listener can continue the original trace:

```mermaid
flowchart TD
    A["HTTP request<br/>traceId = T1"] --> B["orders: placeOrder"]
    B --> C["publish OrderPlaced"]
    C --> D["Capture context and dispatch"]
    D --> E["inventory listener<br/>traceId = T1"]
    E --> F["notifications listener<br/>traceId = T1 or designed link relationship"]
```

This is a conceptual diagram. With asynchronous processing, modeling the relationship as a child span or a span link depends on semantics, instrumentation, and transport; not every listener has to be a direct child span of the HTTP span. The goal is preserving **meaningful trace correlation**, not forcing every async job into an artificial span tree.

## 3. Boundaries Where Context Is Commonly Lost

| Boundary | Why context is easily lost | Symptom |
| --- | --- | --- |
| `@Async` | Method executes on another executor thread. | Listener logs miss correlation ID or span gets a new trace ID. |
| `ExecutorService.submit(...)` | `Runnable`/`Callable` submitted to a pool does not auto-capture `ThreadLocal`. | Child task fails to link to the request trace. |
| `CompletableFuture.*Async(...)` | Default overload may use the common pool, not necessarily your configured executor. | Trace breaks across async stages. |
| `SimpleApplicationEventMulticaster` with executor | Listeners are dispatched to an executor rather than running on the publisher thread. | Publisher has a trace, listener does not. |
| Reactor scheduler/operator | Reactor uses Reactor Context; thread switching differs from pure `ThreadLocal`. | Context exists in one operator but disappears across imperative/reactive boundaries. |
| Message broker / HTTP to another service | `ThreadLocal` cannot cross network/process boundaries automatically. | Consumer starts a new trace or lacks parent/link to producer. |
| Scheduled/background job | No originating request context or job runs independently. | No request trace ID to inherit; needs its own root trace or separate correlation. |

**Not every async break is a bug.** An independent background job may legitimately need its own root trace. A message processed minutes later may be better modeled with a span link instead of keeping a request trace artificially open. What matters is designing clear correlation and observing relationships between units of work.

## 4. What Does Micrometer Context Propagation Solve?

**Micrometer Context Propagation** provides mechanisms to capture, store, and restore context across execution boundaries. The library can work with:

- **`ThreadLocal` values** via `ThreadLocalAccessor`.
- **Reactor Context** via the corresponding Reactor integration.
- **`ContextSnapshot`** to capture active context and restore it while running another task.
- **`ContextRegistry`** to register accessors allowed to propagate.

Spring Framework provides `ContextPropagatingTaskDecorator` to combine this mechanism with task execution. The decorator captures context when a task is submitted and restores context while the task runs, then returns thread state to its proper scope.

```mermaid
sequenceDiagram
    participant P as Publisher thread
    participant E as Executor
    participant W as Worker thread
    P->>P: Trace context T1 is active
    P->>E: Submit task
    E->>E: TaskDecorator captures snapshot
    E->>W: Run decorated task
    W->>W: Restore snapshot (T1)
    W->>W: Listener creates observation/span
    W-->>E: Task finishes
    E->>W: Scope closes, context restored/cleaned up
```

The decorator **does not create a tracing backend** and does not instrument every library automatically. It only propagates contexts for which Micrometer has registered accessors. To get traces, your application still needs Micrometer Tracing, a tracer bridge, an exporter, and appropriate sampling configuration.

## 5. Propagating Context Through @Async and Executors

### 5.1. Configuring an Executor with ContextPropagatingTaskDecorator

Example of a Spring Boot servlet application using Spring Framework's `ContextPropagatingTaskDecorator`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskDecorator;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncExecutionConfiguration {

    @Bean("contextAwareExecutor")
    ThreadPoolTaskExecutor contextAwareExecutor() {
        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("module-async-");
        executor.setTaskDecorator(new ContextPropagatingTaskDecorator());
        return executor;
    }
}
```

The bean's lifecycle is managed by Spring; `ThreadPoolTaskExecutor` is initialized and shut down with the context lifecycle. `ContextPropagatingTaskDecorator` captures/restores context when the executor runs tasks.

### 5.2. Using the Right Executor in the Listener

Spring listener example:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class InventoryListener {

    @Async("contextAwareExecutor")
    @EventListener
    public void on(OrderPlaced event) {
        // Reserve stock asynchronously.
        // Trace/log context is propagated by the decorator if present at submit time.
    }
}
```

Points to verify:

1. The method is called through a Spring proxy; self-invocation within the same bean does not trigger `@Async` in standard proxy mode.
2. The executor name in `@Async("contextAwareExecutor")` matches the declared bean.
3. The executor is actually used by the listener; merely declaring a decorator bean while the listener uses a different executor will not help.
4. The application has Micrometer Tracing/context accessors registered; the decorator cannot propagate a context without a matching accessor.
5. Verify cleanup when the task completes so context does not leak to the next task in the pool.

With Spring Modulith, listeners can use `@ApplicationModuleListener` to express an application module listener with version-specific transaction/async semantics. When using this annotation, configure the decorator on **the executor actually selected by the listener's `@Async` mechanism** (usually the default executor or an application-supplied executor). Do not assume the `contextAwareExecutor` bean in this example is selected automatically if the annotation does not specify an executor name.

### 5.3. Using an Executor for the Event Multicaster

An application may configure `SimpleApplicationEventMulticaster` to dispatch listeners via an executor. In that case, the task decorator must be attached to the multicaster's executor:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.event.SimpleApplicationEventMulticaster;
import org.springframework.context.support.AbstractApplicationContext;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
class EventMulticasterConfiguration {

    @Bean(name = AbstractApplicationContext.APPLICATION_EVENT_MULTICASTER_BEAN_NAME)
    SimpleApplicationEventMulticaster applicationEventMulticaster(
            ThreadPoolTaskExecutor contextAwareExecutor) {
        var multicaster = new SimpleApplicationEventMulticaster();
        multicaster.setTaskExecutor(contextAwareExecutor);
        return multicaster;
    }
}
```

This is an alternative configuration when you want to dispatch application events through an executor; do not add a custom multicaster if your application has no need for it. When replacing the default multicaster, check error handling, transactional event listener semantics, execution order, and shutdown behavior. A task decorator does not make events durable or guarantee listener success.

## 6. CompletableFuture and Background Tasks

`CompletableFuture.supplyAsync(...)` without a specified executor can use the common `ForkJoinPool`. If context propagation is configured only on an application `ThreadPoolTaskExecutor`, tasks running on the common pool **do not benefit from that decorator**.

Pass the configured executor explicitly:

```java
CompletableFuture.supplyAsync(
    () -> inventoryService.reserve(orderId),
    contextAwareExecutor
);
```

Here `contextAwareExecutor` is the executor equipped with `ContextPropagatingTaskDecorator`. If you use another API to spawn tasks manually, you can use `ContextSnapshotFactory` / Micrometer Context Propagation's snapshot mechanism to capture and wrap `Runnable`/`Callable`, making sure the scope is closed properly.

Do not manually store a `traceId` String and set it into an ad-hoc `ThreadLocal`. That can make logs appear correlated while the tracer lacks parent spans, sampling state, or baggage—and easily leaves stale values on pooled threads. Propagate the **tracer's context** using a supported integration.

## 7. Reactor: Context Is More Than ThreadLocal

Reactor uses **Reactor Context** to carry data across reactive chains. A pipeline can run on multiple threads due to `publishOn` or `subscribeOn`, yet Reactor Context follows the subscription instead of relying directly on a single thread.

Therefore:

- `ContextPropagatingTaskDecorator` is for task executors, not the sole solution for every Reactor operator.
- Micrometer Context Propagation integration can bridge between Reactor Context and `ThreadLocal` when configured in an appropriate mode.
- Spring Boot supports configuring Reactor context propagation depending on version; check the property and default of your Boot line.
- Do not rely on one operator's log having MDC to conclude that all operators and non-Reactor callbacks retain context.

Conceptual example:

```java
Mono.deferContextual(contextView ->
    Mono.just("trace context is available through Reactor Context")
);
```

This illustrates reading Reactor Context; it does not create or propagate trace headers on its own. For reactive applications, use Micrometer/Boot instrumentation and configure Reactor Context Propagation per your version's documentation.

## 8. Message Brokers and Cross-Process Boundaries

`ThreadLocal` or an executor decorator only works within **the same process**. When an event goes over Kafka, RabbitMQ, or another broker, producer and consumer may run in two separate JVMs. A Java `ThreadLocal` cannot cross the network.

The right mechanism is **injecting/extracting** trace context into message headers:

```mermaid
sequenceDiagram
    participant P as Producer / orders
    participant B as Message broker
    participant C as Consumer / inventory
    P->>P: Trace context T1 active
    P->>B: Publish message + trace headers
    Note over P,B: Inject traceparent (W3C) or configured format
    B->>C: Deliver message + headers
    C->>C: Extract context
    C->>C: Start consumer span in appropriate trace
```

Principles:

1. Choose a compatible propagator across producer, broker instrumentation, and consumer—such as **W3C Trace Context** with `traceparent` and optionally `tracestate`.
2. The producer must inject active context into message headers.
3. The consumer must extract headers before creating the processing observation/span.
4. Check whether the messaging/instrumentation library already handles this automatically; avoid manual injection colliding with auto-instrumentation.
5. Never put `userId`, tokens, emails, or sensitive payloads into baggage just for debugging convenience.

For messages processed long after the producer finishes, a tracing backend may represent the relationship better with a **span link** instead of keeping a request trace open and building an unreasonably stretched parent–child tree. How to model it depends on system semantics and instrumentation.

## 9. Why Might Logs and Traces Disagree?

When investigating, distinguish these situations:

| Symptom | Possibility | Interpretation |
| --- | --- | --- |
| Listener log lacks `traceId`, no listener span | Context not propagated, tracer unconfigured, or listener uninstrumented. | Not enough evidence to conclude the listener failed to run. |
| Logs share publisher's `traceId` yet trace backend has no span | Only MDC was copied manually, sampling/exporter failed, or span was not created. | Log correlation does not replace trace context. |
| Listener has a new trace ID | Consumer failed to extract parent context, or job intentionally creates a root trace. | Check headers and desired tracing model. |
| Same trace ID yet spans lack clear parent–child relationship | Parent context/span not propagated properly, or backend renders link/async relationship differently. | Inspect span IDs, parent IDs, links, and propagation state. |
| Thread pool task inherits previous request's trace ID | `ThreadLocal`/MDC set manually without cleanup. | Risk of context leakage between requests. |
| Publisher metric increases yet no listener trace appears | Metric counts publication; listener may run async, be sampled out, or lack propagation. | Check consumer metrics/logs and inspect transport. |

### 9.1. Inspect Evidence in Order

1. Confirm the incoming request has a trace/span and log correlation.
2. Inspect the publisher span and task/message dispatch timing.
3. Identify the **actual** executor or transport used by the listener.
4. Check whether decorator/accessors or inject/extract instrumentation are applied at the right boundary.
5. Check whether the consumer span has the expected trace ID, span ID, parent ID, or span link.
6. Check sampling/exporter/backend before concluding a span was lost.
7. Cross-check logs, listener processing metrics, and business state.

## 10. Practice with Spring Modulith: Publisher and Listener

Suppose the `orders` module publishes `OrderPlaced` and the `inventory` module consumes it. An experimental setup:

```java
// Event published by the orders module.
public record OrderPlaced(UUID orderId) {}
```

```java
// Listener in the inventory module.
@Component
class InventoryListener {

    @Async("contextAwareExecutor")
    @EventListener
    public void on(OrderPlaced event) {
        // Execute stock reservation logic.
    }
}
```

Run verification:

1. Configure `spring-modulith-observability-core` or the Insight starter along with Spring Boot's tracing pipeline.
2. Create an executor with `ContextPropagatingTaskDecorator`; verify the listener uses it.
3. Call the order-creation endpoint and record the publisher's `traceId`.
4. Locate the `inventory` listener's module entry span; check `module.identifier=inventory`, `module.invocation-type`, and `module.method` if your version's instrumentation emits these tags.
5. Compare `traceId`/parent relationships between publisher and listener per your design; verify listener logs carry matching correlation.
6. Temporarily remove the decorator in a test environment to compare behavior, then re-enable it and verify the difference. Never disable context propagation in production to test.
7. Trigger a listener failure; inspect the exception, outcome metrics, and event publication counter. Never conclude an event was processed successfully simply because a publication counter incremented.

**Note:** `@Async("contextAwareExecutor")` + `@EventListener` is a standard Spring async listener. If your project uses Spring Modulith's `@ApplicationModuleListener`, that annotation carries version-specific async/transaction semantics; attach the decorator to the executor that listener actually uses. Do not assume both configurations select the same executor.

## 11. What ContextPropagatingTaskDecorator Does Not Do

Context propagation is often over-interpreted. The decorator:

- **Does not create a tracer or exporter.** Micrometer Tracing, a bridge, an exporter, and a backend are still needed separately.
- **Does not automatically send context over a message broker or HTTP.** Header inject/extract and transport instrumentation are required.
- **Does not guarantee every `ThreadLocal` propagates.** Only contexts/accessors registered per the integration are captured/restored.
- **Does not propagate transactions, JPA `EntityManager`, or security context by default.** Those have separate lifecycles and safety rules; use explicit supported mechanisms rather than copying arbitrarily.
- **Does not guarantee listener success or exactly-once event delivery.** Those belong to event delivery, transactions, retries, and idempotency.
- **Does not turn every async span into a child span of the request.** Model trace relationships according to the work's lifecycle.

Indiscriminately propagating all data can leak sensitive info or create misleading links. Propagate only truly required context, bound its lifetime, and clean up when tasks finish.

## 12. Pre-Deployment Checklist

| Check | Passing criteria |
| --- | --- |
| Tracing pipeline | Micrometer Tracing, tracer/exporter, and backend are configured. |
| Executor | Listener uses the exact executor equipped with `TaskDecorator`. |
| Proxy | Async method is invoked through a Spring proxy, not self-invocation. |
| Accessor | Required contexts are registered and supported by integrations. |
| Thread cleanup | Context is restored/cleaned up after each task; no leakage to the next worker. |
| Event multicaster | If dispatching async, decorator is attached to the multicaster's executor. |
| Reactor | Appropriate Reactor Context propagation is used rather than relying solely on `ThreadLocal`. |
| Broker/HTTP | Trace context is injected/extracted via headers using an agreed propagator. |
| Async relationship | Parent/child or span links accurately reflect work semantics. |
| Security | Unnecessary tokens/PII/baggage are not propagated. |
| Verification | Traces, logs, and listener metrics are verified in a production-like environment. |

## 13. Key Takeaways

Disconnected traces usually appear when **active context on the publisher thread is not transferred to an executor, Reactor pipeline, or message-receiving process**. Because tracing relies on current context, listeners can lose correlation, spawn new traces, or emit no spans. This alone does not prove business logic failed.

In Spring Boot/Spring Modulith, choose the solution matching the boundary: use `ContextPropagatingTaskDecorator` for in-JVM executors; use Reactor Context Propagation for reactive chains; use trace header inject/extract for cross-process brokers or HTTP. Then inspect module entry spans, logs, event metrics, and the module graph to understand both **structure** and **runtime journeys**. Intentional propagation and proper cleanup keep traces continuous without leaking data across tasks.

## References

- [Spring Boot — Observability](https://docs.spring.io/spring-boot/reference/actuator/observability.html): Micrometer Observation, context propagation, and integration points.
- [Spring Boot — Tracing](https://docs.spring.io/spring-boot/reference/actuator/tracing.html): trace context, sampling, propagation, and exporters.
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): executors, `@Async`, and task decoration.
- [Spring Framework — ContextPropagatingTaskDecorator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html): capturing/restoring context during task execution.
- [Micrometer Context Propagation — Purpose](https://docs.micrometer.io/context-propagation/reference/purpose.html): bridging context between `ThreadLocal` and Reactor Context.
- [Micrometer Context Propagation — Usage](https://docs.micrometer.io/context-propagation/reference/usage.html): `ContextRegistry`, `ContextSnapshot`, and accessors.
- [Spring Modulith — Events](https://docs.spring.io/spring-modulith/reference/events.html): domain events, module listeners, and event handling.
- [W3C Trace Context](https://www.w3.org/TR/trace-context/): standard format for propagating trace context over HTTP/message headers.

> **Version limit:** examples use Spring Framework 6.1+ APIs with `ContextPropagatingTaskDecorator` and compatible Micrometer Context Propagation. How Spring Boot configures executors, Reactor, and Spring Modulith listeners can differ across versions; confirm your application's actual executor/transport before concluding propagation is active.

# Context in Asynchronous Application Event Processing

In a Spring Boot application organized with **Spring Modulith**, one application module often publishes events for another module to handle without calling each other's implementations directly. This keeps module boundaries intact, yet introduces an operational challenge: the listener may run **after the original transaction commits and on a different thread**. Information attached to the request thread—such as tracing context, observation context, or logging MDC—may no longer be present inside the listener.

If context breaks, the tracing backend might display the HTTP request in the `order` module without linking it to the stock-reservation work in `inventory`. Listener logs missing `traceId` make investigation harder. Conversely, passing the entire request/security context blindly into background tasks can retain unnecessary data or create incorrect access boundaries.

This lesson belongs to the **Context propagation** chapter of the `SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY` module. We explore how context propagates during asynchronous application event processing, how Spring Modulith implements `@ApplicationModuleListener`, how to configure Micrometer Context Propagation for executors, and how to distinguish **trace context**, **tenant/business context**, and **security context** from **transaction context**.

> **Version scope:** main examples use Spring Boot 3.x and compatible Spring Modulith. `ContextPropagatingTaskDecorator` has been available since Spring Framework 6.1. The `spring.task.execution.propagate-context` property exists in Spring Boot versions supporting that executor configuration (e.g., Boot 3.4 docs). Check the documentation matching your project's BOM; do not assume every older version has the same property.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why current-thread-bound context can be lost when a listener runs asynchronously.
2. Describe the lifecycle of `@ApplicationModuleListener`: transactional, asynchronous, and running in its own transaction after commit.
3. Distinguish in-JVM context propagation from trace context propagation over message brokers or HTTP.
4. Configure `ContextPropagatingTaskDecorator` on the executor actually running listeners.
5. Use Spring Boot settings to propagate context when using the auto-configured executor.
6. Distinguish trace/observation context from transaction, tenant, and security contexts.
7. Design event payloads with explicit correlation/business metadata instead of relying on the request's `ThreadLocal`.
8. Verify listener traces/logs and recognize limits when events are retried or replayed after an application restart.

## 2. What Is Context and Why Must It Be Propagated?

**Context** is the set of information bound to a unit of work in execution. Depending on the application layer, context can contain:

| Context type | Examples | Question supported |
| --- | --- | --- |
| **Observation context** | Active observation, info about the current operation | Which work is being measured? |
| **Tracing context** | `traceId`, `spanId`, parent/span relationship | Which trace do these steps belong to? |
| **Logging context (MDC)** | `traceId`, `spanId`, or correlation keys in logs | Which logs belong to the same operation? |
| **Security context** | Principal, authorities, authentication | Who is authenticated for this operation? |
| **Tenant/business context** | Authenticated tenant, correlation ID, locale | Which tenant/business flow does this background task belong to? |
| **Transaction context** | Current transaction, connection, and commit state | Which transaction is the data inside? |

In synchronous applications, libraries often put part of the context into `ThreadLocal`. As calls continue on the same thread, downstream code can read that context. However, thread pools reuse threads and async tasks may run on a different thread:

~~~mermaid
flowchart LR
    Request["HTTP request thread"] --> ThreadLocal["ThreadLocal / observation scope"]
    Request --> Submit["Submit task to executor"]
    Submit --> Worker["Worker thread"]
    ThreadLocal -. "Does not automatically transfer to another thread" .-> Worker
    Worker --> Listener["Application event listener"]
~~~

**Do not treat `ThreadLocal` as data that travels automatically.** Without a capture/restore mechanism, the worker thread may lack the request's context, or retain stale context if a library mismanaged `ThreadLocal`. This is one reason to use a lifecycle-managed propagation mechanism.

### What Does Context Propagation Do?

A propagation mechanism typically has three steps:

1. **Capture:** snapshot registered context values at task submission time.
2. **Restore:** set those values into the execution context of the task-running thread.
3. **Cleanup/restore previous state:** after the task finishes, restore the thread's previous state to prevent context leakage to the next task.

Micrometer Context Propagation provides components such as `ThreadLocalAccessor`, `ContextSnapshot`, and registries to bridge context carriers. Spring Framework provides `ContextPropagatingTaskDecorator` to wrap executor tasks with proper capture/restore operations.

**Only contexts with matching accessors are propagated by this mechanism.** Putting an arbitrary variable into `ThreadLocal` does not automatically teach Micrometer how to read, write, and restore it.

## 3. Why Do Asynchronous Application Events Break Context?

Suppose an e-commerce application has three modules:

- `order` receives requests and saves orders.
- `inventory` reserves stock upon receiving `OrderPlaced`.
- `notification` sends notifications after an order is created.

Business flow:

~~~mermaid
sequenceDiagram
    participant Client
    participant Order as order module
    participant DB as Database
    participant Inventory as inventory listener
    participant Notify as notification listener

    Client->>Order: POST /orders
    Order->>DB: Save order + publish OrderPlaced
    Order->>DB: Commit transaction
    Order-->>Client: 201 Created
    Note over Order,Inventory: Listeners process asynchronously after commit
    Order-->>Inventory: OrderPlaced
    Order-->>Notify: OrderPlaced
    Inventory->>DB: Reserve stock
    Notify->>Notify: Send notification
~~~

With Spring Modulith, `@ApplicationModuleListener` is an integrated way to declare listeners between application modules. This annotation combines:

- `@Async`: asynchronous processing.
- `@TransactionalEventListener`: listens by default in the post-commit phase (`AFTER_COMMIT`).
- `@Transactional(propagation = REQUIRES_NEW)`: runs the listener in its own transaction.

Thus, the originating request may complete and return an HTTP response before listeners finish. Listeners run on other threads, so `ThreadLocal`-based context does not naturally exist there. **The listener's transaction is also a new transaction**, not the original transaction carried across threads.

Listener example:

~~~java
package com.example.shop.inventory;

import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ReserveInventoryOnOrderPlaced {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Reserve stock inside the listener's own transaction.
    }
}
~~~

The current annotation lives in `org.springframework.modulith.events`. Older projects may encounter legacy APIs in another package; use the API matching your managed Spring Modulith version. If reliability is needed when the app or listener fails, combine listeners with the **Event Publication Registry** and proper persistence settings. Context propagation does not replace the registry, retries, or idempotency.

### What Happens Without Context Propagation?

Suppose the original request has:

~~~text
HTTP request:
  traceId = A
  spanId  = H1
  thread  = http-nio-8080-exec-3
~~~

The listener might log:

~~~text
inventory listener:
  traceId = (none) or B
  spanId  = I1
  thread  = task-2
~~~

In that case, the tracing backend may not display the listener span under trace `A`. Listener logs may also lack a trace ID if MDC is not restored. This **does not prove the listener failed to run**; check business logs, consumer metrics, and publication state separately.

## 4. Context Types That Must Not Be Equated

A common design mistake is saying "context was propagated" without specifying which context. Distinguish:

| Type | Proper propagation approach | What is not guaranteed |
| --- | --- | --- |
| **Observation/tracing** | Micrometer Context Propagation, tracing instrumentation, and executor decorator | That the listener succeeds or shares a transaction |
| **Logging MDC** | Registered MDC accessor/bridge and proper propagation | That arbitrary log fields are safe or present |
| **Tenant/business** | Include required metadata in the event payload or look up a trusted server-side source | That a tenant `ThreadLocal` survives past commit |
| **Security** | Decide whether the listener runs under a service identity or intentionally uses security context; configure Spring Security accordingly | That observation context propagation automatically forwards every `Authentication` |
| **Transaction** | Listener opens its own transaction per annotation and transaction manager | That the original transaction moves to the listener thread |
| **HTTP request attributes** | Retain only when truly needed and with explicit supporting mechanisms | That request/response objects are safe to use after the request ends |

**Trace context is operational metadata, not authorization.** A successfully propagated trace ID does not mean the listener is authorized to access a tenant's data. Likewise, having a tenant ID in an event does not replace tenant-ownership and authorization checks on the consumer side.

## 5. Propagating Observation/Tracing Context Within the Same JVM

### Micrometer Context Propagation

Micrometer Context Propagation provides an abstraction to read/write context across multiple carriers. Common examples:

- `ThreadLocal`: thread-bound context.
- Reactor `Context`: reactive-subscription-bound context.
- `ContextSnapshot`: snapshot of registered values, restorable in another execution scope.
- `ThreadLocalAccessor`: defines how to get, set, and clear a value for a context carrier.

In Spring Boot, observation and tracing integrations can register the necessary accessors. Therefore, when a task switches threads, the application needs an executor configured with a matching propagation mechanism.

### Spring Framework: ContextPropagatingTaskDecorator

Since Spring Framework 6.1, you can use:

~~~java
org.springframework.core.task.support.ContextPropagatingTaskDecorator
~~~

The decorator wraps executor `Runnable`s to capture and restore registered contexts around task execution. It is particularly useful when tasks are offloaded to another thread and observation/logging context must be preserved.

**Cost note:** capture/restore has overhead. For tiny, very high-frequency tasks, benchmark it; not every task needs every context.

## 6. Approach 1 — Using Spring Boot's Auto-Configured Executor

If your application uses Spring Boot's auto-configured `AsyncTaskExecutor` for `@Async` methods, Boot versions supporting this property can enable propagation via:

~~~yaml
spring:
  task:
    execution:
      propagate-context: true
~~~

This property requires an **auto-configured** executor managed by Spring Boot. If the application supplies its own custom executor, do not assume the property automatically attaches the decorator to that custom executor.

With `@ApplicationModuleListener` (which is meta-annotated with `@Async`), verify that listeners actually use Boot's auto-configured executor. If the project has multiple executors, an `AsyncConfigurer`, or custom async setup, inspect executor selection before concluding the property takes effect.

### When Should You Choose This Approach?

- The application uses Spring Boot's default executor for async work.
- No separate pool with different queue/thread policies is needed.
- Your Spring Boot version supports `spring.task.execution.propagate-context`.
- You want consistent context propagation across tasks running on the auto-configured executor.

## 7. Approach 2 — Attaching TaskDecorator to a Custom Executor

If the application defines its own `ThreadPoolTaskExecutor`, register the decorator directly on **the exact executor running listeners**.

Example:

~~~java
package com.example.shop.config;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.support.ContextPropagatingTaskDecorator;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration(proxyBeanMethods = false)
@EnableAsync
class AsyncExecutionConfiguration {

    @Bean
    ContextPropagatingTaskDecorator contextPropagatingTaskDecorator() {
        return new ContextPropagatingTaskDecorator();
    }

    @Bean(name = "taskExecutor")
    ThreadPoolTaskExecutor taskExecutor(
            ContextPropagatingTaskDecorator contextPropagatingTaskDecorator) {

        var executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("module-events-");
        executor.setTaskDecorator(contextPropagatingTaskDecorator);
        return executor;
    }
}
~~~

Explanation:

1. `@EnableAsync` enables `@Async` processing if not already enabled elsewhere.
2. The `ContextPropagatingTaskDecorator` bean provides the context-snapshot wrapper.
3. `ThreadPoolTaskExecutor` is the pool executing async work.
4. `setTaskDecorator(...)` attaches propagation to the pool.
5. Naming the bean `taskExecutor` helps Spring `@Async` find the default executor per executor-selection rules. If the project defines multiple executors, `AsyncConfigurer` or explicit executor selection may be required.

**Do not create a decorated executor and assume every listener uses it.** Verify which executor bean `@ApplicationModuleListener`/Spring `@Async` actually chooses. When an application has a custom `AsyncConfigurer`, separate executor beans, or library configurations, selection can differ.

### Dependencies

Spring Framework 6.1+ includes `ContextPropagatingTaskDecorator`. The snapshot mechanism relies on Micrometer Context Propagation; in some dependency graphs it is already pulled in transitively, but if missing from the classpath, declare the compatible dependency:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>context-propagation</artifactId>
</dependency>
~~~

Its version should be managed by the Spring Boot BOM. If the application also exports traces, add the appropriate tracing bridge/exporter; the decorator does not set up a backend by itself.

## 8. Approach 3 — Managing Your Own Executor and Context Accessor

Sometimes an application has custom context beyond observation/tracing, such as a `ThreadLocal`-based `TenantContextHolder`. Context Propagation does not automatically understand that custom `ThreadLocal` structure. You must register an accessor to define capture, restore, and clear behavior.

Conceptual example:

~~~java
// Pseudocode illustrating the contract; not a complete copyable API.
class TenantContextAccessor {

    Object key() {
        return "tenant";
    }

    Object getValue() {
        return TenantContextHolder.getCurrentTenant();
    }

    void setValue(Object value) {
        TenantContextHolder.setCurrentTenant((String) value);
    }

    void setValue() {
        TenantContextHolder.clear();
    }
}
~~~

In production code, implement `io.micrometer.context.ThreadLocalAccessor<T>` for your version, register it with the `ContextRegistry` used by the snapshot factory, and write tests proving:

- Value is captured from the task-submitting thread.
- Value is restored on the worker thread while the task runs.
- The worker thread's previous value is restored or context is cleared after the task.
- No tenant/user context from a previous task leaks into the next task.

**Do not register accessors just to pass every `ThreadLocal`.** Include only truly necessary contexts with clear lifecycles. For tenant/business metadata, the event payload is usually a far more transparent source than an implicit `ThreadLocal`.

## 9. Event Payloads Should Carry Needed Business Context

Context propagation serves to correlate **execution context**. An event must still carry the business data consumers need to process it independently, even when:

- The listener runs after the original request has finished.
- The event is retried.
- The publication is recovered after an application restart.
- The consumer runs in another process or service.

Example record:

~~~java
package com.example.shop.order;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        String tenantId,
        String correlationId,
        Instant occurredAt) {
}
~~~

In this example:

- `eventId` identifies the publication/event per business conventions.
- `orderId` identifies the order to process.
- `tenantId` is the server-authenticated tenant attached if the listener needs per-tenant processing.
- `correlationId` links business steps across multiple events.
- `occurredAt` records when the business event occurred.

Do not put unnecessary sensitive data into events. Consumers must still verify permissions and tenant validity per your security model; having a tenant ID in an event does not prove the sender was authorized for that tenant.

### Publisher and Listener

The publisher emits the event inside a business transaction:

~~~java
package com.example.shop.order;

import java.time.Instant;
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
    public void placeOrder(
            UUID orderId,
            String trustedTenantId,
            String correlationId) {

        // Save order in this transaction.
        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                trustedTenantId,
                correlationId,
                Instant.now()));
    }
}
~~~

The listener in another module processes after commit:

~~~java
package com.example.shop.inventory;

import com.example.shop.order.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryManagement {

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        // Use validated orderId/tenantId/correlationId from the event.
        // Execute stock reservation logic within the listener's transaction.
    }
}
~~~

These examples are skeletons explaining the event boundary; real applications need proper public module APIs, persistence, validation, idempotency, and error handling.

**Do not rely on the request `ThreadLocal` to find the tenant inside a listener.** If a consumer needs the tenant for data access, take it from the event or re-query a trusted server-side source.

## 10. Trace Context Propagation Within the Same JVM vs. Across a Message Broker

Two scenarios are often conflated:

### A. Async Task Within the Same JVM

When Spring submits a task to an executor, `ContextPropagatingTaskDecorator` can capture/restore registered contexts within the same process. This is the right mechanism for `@Async` and the executor used by `@ApplicationModuleListener`.

~~~text
HTTP thread
  traceId=A, spanId=H
       |
       | submit task + capture context
       v
Executor worker
  restore traceId=A
  listener spanId=L
~~~

The listener span can be linked to trace A when tracing integration and capture timing align. The HTTP parent span may already have ended before the listener finishes; listener duration **is not added to HTTP response time**. Some tracing setups may use span links for async work with an independent lifecycle.

### B. Events Crossing a Broker or Process Boundary

`TaskDecorator` only wraps tasks inside **one process's** executor. It does not send context over Kafka, RabbitMQ, HTTP, or to another process.

With messaging, tracing instrumentation must:

1. **Inject** trace context into message headers when the producer sends.
2. **Extract** trace context from headers when the consumer receives.
3. Create spans for message handling and link relationships per a propagation standard (e.g., W3C Trace Context) supported by your stack.

~~~mermaid
sequenceDiagram
    participant P as Producer / order
    participant B as Message broker
    participant C as Consumer / inventory
    P->>P: Create publish span
    P->>B: Message + trace headers
    B-->>C: Message + trace headers
    C->>C: Extract context
    C->>C: Create consumer/process span
~~~

Do not put tokens, passwords, or sensitive data into tracing baggage/message headers. Trace context is operational correlation info; it is not user authentication data.

## 11. Security Context and Tenant Context Need Dedicated Policies

### Security Context

A post-commit listener usually runs in a new transaction and can be designed to run under the application's **service identity**. Do not propagate the user request's entire `SecurityContext` to listeners by default.

If a business flow genuinely needs the initiator's identity for auditing, include minimal, trusted actor information in the event per security policy. If a listener must enforce authorization, validate against consumer/service permissions and business data. Spring Security has dedicated executor wrappers such as `DelegatingSecurityContextAsyncTaskExecutor` for intentional security context propagation; that is a separate decision from Micrometer observation propagation.

### Tenant Context

If an application uses a `ThreadLocal` to hold the current tenant, a listener running on another thread may not read it. Two clearer options usually apply:

- Include the authenticated `tenantId` in the event payload when the consumer needs it.
- Register an accessor and propagate tenant context if you genuinely must preserve it within the same JVM; still verify the captured value came from a trusted source.

Never treat a client-sent `X-Tenant-Id` as trustworthy merely because the decorator successfully forwarded it to the listener.

### Transaction Context

With `@ApplicationModuleListener`, the listener's transaction has its own boundary (`REQUIRES_NEW` by default). **Do not propagate the request's transaction** to make an async listener part of a committed transaction. If the listener fails, handle retries/compensation and idempotency by business design.

## 12. Event Publication Registry Is Not Context Propagation

These two features solve two different problems:

| Mechanism | Question answered |
| --- | --- |
| **Event Publication Registry** | Which publications are pending, completed, or need reprocessing after failure? |
| **Context propagation** | Which observation/tracing/logging context is restored when a task runs on another thread? |
| **Event payload metadata** | Which business/correlation data does the consumer need to process independently? |
| **Idempotency** | If the same event is redelivered, how do we avoid applying business changes multiple times? |

Spring Modulith recommends using the Event Publication Registry to safeguard event delivery to transactional listeners against application/listener failures. However, the registry does not preserve arbitrary request `ThreadLocal`s. When a publication is recovered after an application restart, you cannot assume the original thread-local trace context still exists. A new trace can be started for reprocessing while using event/correlation IDs to link back to the original business operation.

~~~mermaid
flowchart TB
    Publish["Publish OrderPlaced"] --> Registry["Event Publication Registry"]
    Registry --> Delivery["Deliver to listener"]
    Delivery --> Context["Context propagation (if same executor/JVM)"]
    Delivery --> Business["Business processing / transaction"]
    Business --> Success["Mark publication complete"]
    Business --> Failure["Failure / retry / recovery"]
    Failure --> Delivery
~~~

**Retries do not mean exactly-once.** Consumers must tolerate receiving the same event multiple times. Context propagation does not replace deduplication or business idempotency.

## 13. Verifying Propagation After Application Startup

A clean startup does not prove context is being propagated. Verify along the actual runtime path.

### Step 1 — Confirm the Listener Is Truly Async

Ensure the method is annotated with `@ApplicationModuleListener` and the event is published inside a transaction visible to the listener. Check thread names on publisher and listener:

~~~java
log.info("Publishing eventId={} thread={}",
        event.eventId(), Thread.currentThread().getName());
~~~

In the listener:

~~~java
log.info("Handling eventId={} thread={}",
        event.eventId(), Thread.currentThread().getName());
~~~

Different thread names are useful evidence that a thread switch occurred, but **say nothing about trace context**.

### Step 2 — Confirm the Executor Has a Decorator

If using Boot's auto-configured executor, verify `spring.task.execution.propagate-context=true` is supported in your version and actually used by the executor. If using a custom executor, verify the selected `TaskExecutor` bean has `ContextPropagatingTaskDecorator`.

### Step 3 — Generate a Controlled Trace

Call the order-creation endpoint and publish `OrderPlaced`. Inspect the trace in the backend:

~~~text
HTTP POST /orders
  traceId = A
  spanId  = H

inventory listener
  traceId = A  (expected when context is captured/restored)
  spanId  = I
~~~

Outcomes may differ if the trace was not sampled, the listener entry point is uninstrumented, capture happened after the scope closed, or another executor was used. If the listener retried after a restart, a new trace ID can also be reasonable.

### Step 4 — Verify Logs and Cleanup

Ensure listener logs contain required trace/correlation fields and none from an earlier task. With reused thread pools, after a task completes:

- The thread does not retain stale trace/tenant IDs.
- The next task does not see the previous task's MDC or tenant context.
- When a task has no source context, the listener runs under default policy rather than reading stale data.

### Step 5 — Cross-Check Business Outcomes

Inspect stock-reservation state, publication state (if using the registry), retry count, and idempotency. A matching trace ID proves only **telemetry correlation**; it does not prove the event was processed correctly.

## 14. Common Failure Scenarios

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| HTTP span exists, listener span is in a different trace | Executor lacks propagation or listener ran after original context was uncapturable | Check actual executor, decorator/property, submit timing, and trace backend |
| Listener logs lack `traceId` | MDC/observation accessor unregistered or executor failed to restore context | Check Micrometer Context Propagation and logging integration |
| Decorator bean exists but has no effect | Listener uses a different executor | Identify the executor chosen by Spring `@Async` |
| Custom `ThreadLocal` does not reach worker | Missing corresponding `ThreadLocalAccessor` | Register accessor, test capture/restore/cleanup |
| Previous task's tenant appears in next task | Context not cleared or custom accessor fails to clear/restore properly | Check cleanup and test with a reused thread pool |
| Listener gets a new trace instead of original trace | No propagation or consumer crosses a process/message boundary | Check headers, producer/consumer instrumentation, and lifecycle |
| Retried event no longer links to initial request trace | Publication recovered after restart, original context is gone | Use correlation/event ID and a new trace for reprocessing |
| HTTP succeeds yet listener fails | Listener executes asynchronously after commit | Check listener logs/metrics, publication registry, and business data |
| Enabling decorator increases latency of tiny tasks | Context capture/restore overhead | Benchmark; propagate only necessary context |
| Event has tenant ID yet consumer touches wrong tenant data | Untrusted metadata or missing re-authorization | Verify server-side tenant origin and consumer policy |

## 15. Practice: Connecting a Request Trace to an Application Event

Perform this on a Spring Boot application with `order` and `inventory` modules. Enable Actuator, a tracing bridge/exporter, and a trace backend in a local/test environment.

1. **Establish a baseline:** send `POST /orders` triggering `@ApplicationModuleListener`; find the HTTP span and listener span. Record trace ID, span ID, thread name, and timestamps.
2. **Disable propagation in a controlled way:** use a test executor without a decorator (or set the property to false if using the auto-configured executor); resend the request and compare traces/logs.
3. **Enable propagation:** enable the property for the auto-configured executor or attach `ContextPropagatingTaskDecorator` to the custom executor actually in use.
4. **Re-verify:** does the listener have a trace ID correlated with the request? Is there a dedicated span for the listener? Do parent/child relationships match processing timing?
5. **Check MDC:** do listener logs include trace ID/span ID; run an additional task without context to verify cleanup.
6. **Add business context:** include event ID, authenticated tenant ID, and correlation ID in the payload; verify the listener processes cleanly even without HTTP request context.
7. **Simulate consumer failure:** force the listener to fail in tests; inspect publication registry/retries, logs, and business state. Distinguish an event being published from a consumer attempt succeeding.
8. **Test replay:** recover or replay a publication in tests; verify the system uses correlation IDs for traceability and idempotency to avoid duplicate processing without relying on the original `ThreadLocal`.

Sample result log:

| State | HTTP trace ID | Listener trace ID | Executor decorated? | Business result |
| --- | --- | --- | --- | --- |
| Without propagation | … | … | No | … |
| With propagation | … | … | Yes | … |
| Listener retry after restart | … | … | Per configuration | … |

Do not mark PASS simply because two log lines share an ID string: verify that the ID is the trace ID produced by the tracing integration, the listener span is recorded, and the business outcome is right.

## 16. Implementation Checklist

- [ ] Listeners are declared properly with `@ApplicationModuleListener`, with post-commit timing and separate transactions understood.
- [ ] The actual executor used for asynchronous listeners is identified.
- [ ] If using Boot's auto-configured executor, the propagation property is verified for the exact Boot version.
- [ ] If using a custom executor, `ContextPropagatingTaskDecorator` is attached directly to that executor.
- [ ] Micrometer Context Propagation and required accessors are on the classpath.
- [ ] Do not assume custom `ThreadLocal`s propagate automatically.
- [ ] Event payloads carry required business metadata derived from trusted sources.
- [ ] Security/tenant authorization has its own policy; trace context is never treated as authorization.
- [ ] Original transactions are never propagated across async boundaries; listeners use transactions as designed.
- [ ] Event Publication Registry, retries, and idempotency are designed independently of tracing.
- [ ] Trace ID, spans, MDC, and post-task cleanup are verified in a test environment.
- [ ] Overhead is evaluated when propagating across large volumes of very small tasks.

## 17. Self-Check Questions

1. Why does a `ThreadLocal` on an HTTP thread not automatically appear on a worker thread?
2. How does `@ApplicationModuleListener` differ from a synchronous `@EventListener`?
3. How does `ContextPropagatingTaskDecorator` perform capture/restore/cleanup?
4. Why can a listener still lose context even when a decorator bean exists?
5. Which executor type does `spring.task.execution.propagate-context=true` apply to?
6. Does context propagation transfer the request's transaction to the listener?
7. Why should tenant ID reside in the event payload or a trusted data source rather than relying solely on the request `ThreadLocal`?
8. When a listener runs after commit and the HTTP span has already closed, how can traces still correlate the listener with the request?
9. What must be done differently when events travel over Kafka/RabbitMQ instead of an in-JVM executor?
10. Why do Event Publication Registry, context propagation, and idempotency solve three distinct problems?
11. When a publication is retried after an application restart, should you expect the original `ThreadLocal` trace context to still exist?
12. If listener logs lack a trace ID, which checkpoints should you verify before concluding the listener never ran?

## 18. Summary

When application events are processed asynchronously, Spring Modulith listeners can run after commit and on another thread. **Context propagation** transfers registered observability contexts—such as observation, tracing, and logging contexts—to the executor so listener telemetry can be linked to the event-publishing flow. For Spring Boot's auto-configured executor, you can use `spring.task.execution.propagate-context` on supported versions; for custom executors, attach `ContextPropagatingTaskDecorator` to the exact pool running listeners.

Context propagation does not replace event payloads, authorization, transactions, the Event Publication Registry, or idempotency. Tenant/business metadata needs trusted sources and transparent propagation; listener transactions have their own boundaries; message brokers require injecting/extracting trace headers rather than `TaskDecorator`. Inspecting threads, trace IDs, spans, MDC, cleanup, and business state shows **which context was propagated**, **which path was observed**, and **whether the consumer actually succeeded**.

## References

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html).
- [Spring Modulith — ApplicationModuleListener API](https://docs.spring.io/spring-modulith/docs/current/api/org/springframework/modulith/events/ApplicationModuleListener.html).
- [Spring Boot — Observability and Context Propagation](https://docs.spring.io/spring-boot/reference/actuator/observability.html).
- [Spring Framework — ContextPropagatingTaskDecorator API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/task/support/ContextPropagatingTaskDecorator.html).
- [Micrometer — Context Propagation](https://docs.micrometer.io/context-propagation/reference/).

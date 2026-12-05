# `@Async` for Events in Spring Modulith

Suppose a customer places an order. The `ordering` module saves the order, then the `notification` module sends an email, the `analytics` module updates statistics, and the `loyalty` module calculates reward points. If all three listeners execute on the HTTP request thread and sending the email is slow, the order placement response time increases. Spring allows using **`@Async` so that a listener executes its work on an executor thread**, rather than forcing the event-publishing thread to wait for all of that work to finish.

However, three distinct concepts must be kept separate:

- **Asynchronous (`@Async`):** execution moves to another thread and the publisher typically does not wait for the listener to finish.
- **After commit (`AFTER_COMMIT`):** the listener is triggered only when the transaction that published the event commits successfully.
- **Reliable event delivery:** if the application stops or a listener fails, there is still a way to detect and recover incomplete work; this requires appropriate publication persistence, retries, and idempotency infrastructure.

`@Async` **does not automatically imply** the other two. That distinction is the focal point of this lesson in the **Synchronous and Asynchronous** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` learning module: organizing communication between Spring Modulith modules via application events, reducing coupling and protecting business boundaries, while practicing publishers, listeners, post-commit processing, the event publication registry, retries, testing, and observability for event delivery.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Compare synchronous `@EventListener` with `@Async @EventListener` in terms of execution thread, response time, and error propagation.
2. Configure `@EnableAsync` and a dedicated `ThreadPoolTaskExecutor` for event listeners.
3. Distinguish **switching threads** from **switching transactions**; explain why an async listener does not share the publisher's transaction.
4. Combine `@Async` with `@TransactionalEventListener(phase = AFTER_COMMIT)` to fit business requirements.
5. Use Spring Modulith's `@ApplicationModuleListener` and understand its transaction/async semantics.
6. Identify the failure window of async events and choose appropriate retries and idempotency.
7. Design tests and metrics to verify that listeners run on the executor, execute after commit, and do not lose critical work on failure.

## 2. Default synchronous events: publisher and listener share a thread

Spring application events do not run asynchronously by default. With the standard event publisher and default multicaster commonly encountered, `@EventListener` is invoked **synchronously on the thread calling `publishEvent(...)`**.

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final ConfirmationSender sender;

    OrderNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @EventListener
    public void on(OrderPlaced event) {
        sender.send(event.orderId());
    }
}
~~~

Suppose `OrderingService` calls:

~~~java
events.publishEvent(new OrderPlaced(
        UUID.randomUUID(),
        orderId,
        clock.instant()
));
~~~

With the synchronous dispatcher, the calling thread may have to wait for `sender.send(...)` to finish before proceeding. If the handler throws an unhandled exception, that exception can propagate back to the publisher and affect the active execution flow; when a transaction is still open, this can affect the commit/rollback decision.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant O as ordering
    participant P as Spring event publisher
    participant N as notification listener
    C->>O: placeOrder()
    O->>P: publish OrderPlaced
    P->>N: on(event)
    N->>N: Send email (slow)
    N-->>P: Complete
    P-->>O: publishEvent() returns
    O-->>C: Order result
~~~

The diagram reflects the **synchronous listener case**. Application multicaster, listener, and executor configurations can alter actual runtime behavior; do not infer from the word "event" that an event is always processed later or off the main thread.

## 3. Adding `@Async`: what changes?

If the listener method is annotated with `@Async`, Spring can schedule its execution onto an executor:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class AsyncOrderNotificationListener {

    private final ConfirmationSender sender;

    AsyncOrderNotificationListener(ConfirmationSender sender) {
        this.sender = sender;
    }

    @Async("eventExecutor")
    @EventListener
    public void on(OrderPlaced event) {
        sender.send(event.orderId());
    }
}
~~~

When async support is enabled and `eventExecutor` exists, publishing typically only needs to **schedule** the handler; it does not have to wait for `sender.send(...)` to finish. The `on(...)` method in this example returns no value needed by the publisher.

~~~mermaid
sequenceDiagram
    participant C as HTTP client
    participant O as ordering
    participant P as Spring event publisher
    participant X as eventExecutor
    participant N as async listener
    C->>O: placeOrder()
    O->>P: publish OrderPlaced
    P->>X: Submit task
    X-->>P: Task accepted
    P-->>O: publishEvent() returns
    O-->>C: Order result
    X->>N: on(event) on worker thread
    N->>N: Send email
~~~

**Note:** this illustrates possible interleaving, not a guarantee that the email always runs after the HTTP response is sent. The worker thread can start very early, even before the publisher finishes its transaction.

| Property | Typical synchronous `@EventListener` | `@Async @EventListener` |
| --- | --- | --- |
| Execution thread | Usually publisher thread | Executor thread |
| Publisher waits for listener to finish? | Usually yes | Usually no |
| Exception in handler | Can propagate back to publish thread | Does not propagate synchronously; requires separate monitoring/handling |
| Publisher's transaction context | Sync handler may run while source transaction is active | Does not propagate automatically to worker thread |
| Timing relative to commit | Can be before commit | **Can still be before commit** |
| Work preserved after crash? | Architecture-dependent | In-memory tasks can be lost without durable infrastructure |
| Ordering across events | Depends on dispatcher and logic | Do not assume ordering across multiple workers |

### Distinguishing an async listener from an async multicaster

There are two ways to enable asynchronous processing in Spring: annotating individual listeners with `@Async` or configuring an executor on `ApplicationEventMulticaster`. This lesson focuses on **`@Async` on the listener**, because it makes explicit which handlers run asynchronously.

Avoid changing the global multicaster just to fix one slow listener without examining other listeners—especially transactional listeners that must run in the right transaction context. Spring also provides mechanisms for certain listeners to indicate they **do not support** asynchronous execution chosen by a multicaster; forcing global async can lead to unexpected behavior.

## 4. Enabling async and providing a dedicated executor

`@Async` requires Spring's asynchronous execution infrastructure. In a typical setup, declare `@EnableAsync` and a named executor for events:

~~~java
package com.example.shop.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class EventAsyncConfiguration {

    @Bean(name = "eventExecutor")
    Executor eventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(100);
        executor.setThreadNamePrefix("modulith-events-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(15);
        executor.initialize();
        return executor;
    }
}
~~~

When `@Async("eventExecutor")` is used, Spring selects the executor declared with the matching qualifier. The numbers above are **examples**, not recommended defaults for every system. Tune them according to I/O latency, CPU, event volume, memory, load capacity, and external service limits.

### Why have a dedicated executor?

- **Resource isolation:** slow emails or reports do not exhaust the pool used by other work.
- **Explicit bounds:** configure worker counts and queue capacity instead of letting work grow without limit.
- **Easier observability:** thread names, queued tasks, and pool utilization can be tracked separately.
- **Intentional operations:** choose how to react when the queue is full and during shutdown.

### Do not overlook queue saturation

When active tasks reach capacity and the queue is full, the executor can **reject new tasks**. Depending on the executor and rejection policy, a scheduling error may surface immediately on the publishing thread or the task may be handled by another policy. `@Async` does not guarantee that any given task will always be accepted.

Therefore, determine:

1. The maximum concurrency the database and external services can sustain.
2. The maximum queue depth and acceptable wait time.
3. The rejection policy, alerting, and recovery capability.
4. During shutdown, which tasks must finish and which must be persisted for later processing.

`setWaitForTasksToCompleteOnShutdown(true)` helps drain tasks already in the executor during a graceful shutdown, but **does not protect against process crashes, power loss, or forced kills**.

## 5. Module package example: publisher and async subscriber

In Spring Modulith, distinguish **the module publishing the contract** from **the modules owning async tasks**:

~~~text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderFacade.java
│   ├── events/
│   │   ├── package-info.java      # Named interface "events"
│   │   └── OrderPlaced.java
│   └── internal/
│       ├── OrderingService.java   # Publisher
│       └── OrderRepository.java
├── notification/
│   ├── package-info.java
│   └── internal/
│       ├── AsyncOrderNotificationListener.java
│       └── ConfirmationSender.java
└── analytics/
    └── internal/
        └── OrderAnalyticsListener.java
~~~

Event contract:

~~~java
// com/example/shop/ordering/events/OrderPlaced.java
package com.example.shop.ordering.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderPlaced {
        Objects.requireNonNull(eventId);
        Objects.requireNonNull(orderId);
        Objects.requireNonNull(occurredAt);
    }
}
~~~

If the contract lives in the `ordering.events` subpackage, expose it as a named interface:

~~~java
// com/example/shop/ordering/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.ordering.events;
~~~

A `notification` module that only needs the events API can restrict its dependencies:

~~~java
// com/example/shop/notification/package-info.java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "ordering::events"
)
package com.example.shop.notification;
~~~

Publisher:

~~~java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.events.OrderPlaced;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderingService {

    private final OrderRepository repository;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderingService(
            OrderRepository repository,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.repository = repository;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID placeOrder(OrderDraft draft) {
        UUID orderId = repository.create(draft);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                orderId,
                clock.instant()
        ));

        return orderId;
    }
}
~~~

`OrderDraft`, `OrderRepository`, and the `Clock` bean are assumed components of the illustrative application. The example shows that the publisher **does not know** about listeners in `notification` and `analytics`; consumers import only the published contract.

However, if `notification` uses `@Async @EventListener` as in Section 3, it may begin processing `OrderPlaced` **before the order-creation transaction commits**. If sending the email depends on the order having been saved successfully, change the trigger mechanism as shown in the next section.

## 6. `@Async` does not wait for commit: an important race condition

Consider this timeline:

~~~text
T0  HTTP thread opens order-creation transaction
T1  Writes OrderEntity (not yet committed)
T2  Publishes OrderPlaced
T3  @Async @EventListener task accepted by executor
T4  Async thread runs, queries orderId on another DB connection
T5  Source transaction commits or rolls back
~~~

T4 can occur **before** T5. If the async listener queries the database, it may not see the uncommitted order under standard isolation levels. Worse, if it sends the email at T4 and the transaction rolls back at T5, the user may receive confirmation for an order that was never accepted.

~~~mermaid
sequenceDiagram
    participant O as ordering transaction
    participant DB as Database
    participant X as Executor
    participant N as notification
    O->>DB: INSERT Order (uncommitted)
    O->>X: publish -> schedule async listener
    par Two threads run independently
        X->>N: on(OrderPlaced)
        N->>DB: SELECT Order
    and
        O->>DB: Commit or rollback
    end
    Note over N,DB: Listener may read before commit
~~~

**Correct business-ordering solution:** if a consumer must react only to committed orders, use a listener bound to the `AFTER_COMMIT` transaction phase, optionally combined with `@Async`. Never try to work around this with `Thread.sleep(...)`; sleeping provides neither ordering guarantees nor durability.

## 7. Combining `@Async` with `@TransactionalEventListener(AFTER_COMMIT)`

For sending email only after the order is saved successfully, the listener can be written as:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderCommittedNotificationListener {

    private final ConfirmationService confirmations;

    OrderCommittedNotificationListener(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @Async("eventExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderPlaced event) {
        confirmations.processCommittedOrder(event);
    }
}
~~~

Meaning:

1. `@TransactionalEventListener` ties execution to the **commit of the event-publishing transaction**.
2. `@Async("eventExecutor")` offloads execution to a worker thread.
3. `ConfirmationService` owns the notification business logic and its processing state.

`@TransactionalEventListener` defaults to `AFTER_COMMIT`; it is written explicitly here for clarity. If the publisher emits an event **outside an active transaction**, this type of listener will **not run by default** unless `fallbackExecution = true` is explicitly enabled.

### 7.1. The async thread does not have the source transaction

Standard Spring transactions rely on **thread-bound context**. When switching to a worker thread, the publisher's transaction context **does not propagate automatically**. This is desirable for independent processing, but it also means a consumer that needs to write to the database requires its own transaction.

Example using a separate service bean to open a transaction:

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class ConfirmationService {

    private final NotificationRepository notifications;

    ConfirmationService(NotificationRepository notifications) {
        this.notifications = notifications;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void processCommittedOrder(OrderPlaced event) {
        notifications.createPendingConfirmationIfAbsent(
                event.eventId(),
                event.orderId()
        );
    }
}
~~~

`NotificationRepository` and `createPendingConfirmationIfAbsent(...)` are illustrative abstractions. A method name alone does not guarantee idempotency; a real project needs appropriate unique constraints and transactions.

Placing `@Transactional` on **a separate bean** ensures the call goes through the Spring transaction proxy, avoiding self-invocation (`this.someTransactionalMethod()`) pitfalls inside the same class. Sending the external email beyond the database can be a subsequent step with its own retry policy.

### 7.2. When async is not needed

Not every post-commit listener needs `@Async`. If the reaction is tiny, requires deterministic ordering, or aims to keep operations simple, a synchronous `@TransactionalEventListener(AFTER_COMMIT)` may be appropriate. Choose async based on latency, resource usage, failure isolation, and tolerance for deferred processing.

## 8. Spring Modulith's `@ApplicationModuleListener`

Spring Modulith provides `@ApplicationModuleListener` to simplify the **independent module listener** pattern. By its annotation semantics, it combines a post-commit transactional listener, `@Async`, and a new transaction (`REQUIRES_NEW`):

~~~java
package com.example.shop.notification.internal;

import com.example.shop.ordering.events.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationModuleListener {

    private final ConfirmationService confirmations;

    OrderNotificationModuleListener(ConfirmationService confirmations) {
        this.confirmations = confirmations;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        confirmations.processCommittedOrder(event);
    }
}
~~~

`@ApplicationModuleListener` expresses clear intent: the `notification` module reacts to a committed fact in the `ordering` module without tying itself to the source transaction. In this example, if `ConfirmationService` already opens a `REQUIRES_NEW` transaction, evaluate whether transactional annotations are really needed on both the handler layer and the listener layer; real applications should choose simple, consistent transaction boundaries.

**Do not enable both the Section 7 and Section 8 listeners simultaneously for the same side effect** unless you intentionally want double execution. They are **two alternative approaches** for illustration, not configurations to deploy side by side.

### Distinguishing Spring `@Async` from Spring Modulith

| Component | Role |
| --- | --- |
| `@Async` | Offloads method execution to a Spring executor as configured |
| `@EventListener` | Registers a method to react to an application event |
| `@TransactionalEventListener` | Registers a reaction tied to the event's transaction phase |
| `@ApplicationModuleListener` | Combines appropriate semantics for reactions between application modules |
| **Event Publication Registry** | Tracks completed/incomplete publications based on configured persistence infrastructure |

Do not assume that merely annotating `@ApplicationModuleListener` brings in all publication-persistence dependencies, retry policies, or exactly-once guarantees. Those capabilities must be configured and verified in your application.

## 9. Event contracts and ownership still matter with async

When offloading to an executor, the listener may execute **after the publisher code has exited its method**, or even after the request context has ended. Therefore the payload must be **sufficiently immutable and independent of live resources on the source thread**.

Do:

- Use a record/DTO or value object that does not mutate after publishing.
- Include `eventId`, `orderId`, and a meaningful timestamp to support deduplication and tracing.
- Keep the event contract in the public API or a named interface of the publishing module.
- Let the receiving module own how side effects are handled rather than putting listener implementations inside the publishing module's packages.

Avoid:

~~~java
// Do not pass a JPA entity with lazy relationships directly
// or references to request/thread-specific state:
public record OrderPlaced(OrderEntity entity, HttpServletRequest request) {}
~~~

This is an example of **a design to avoid**, not a real event contract. An async listener should never expect the source persistence context to remain open or the request thread state to still exist. If extra data is needed, use an appropriate contract snapshot or query via a published API after commit.

### Thread-local context does not automatically "follow" `@Async`

`SecurityContextHolder`, MDC logging, request context, and many transaction contexts rely on `ThreadLocal`. When switching threads:

- You do not automatically get the HTTP thread's identity, trace ID, or MDC.
- Do not blindly copy the entire security context if the worker does not need it.
- If correlation is needed, put a safe identifier in the event or configure controlled task decorators/context propagation.
- For authorization checks in a listener, fetch and verify data/identity under an appropriate policy; do not treat a `userId` string in a payload as authorization proof.

**Async is not a security boundary.** Modules in the same JVM still share the runtime environment; `@Async` only changes scheduling and execution threads.

## 10. Errors in async listeners: who sees them?

With synchronous listeners, an exception can be thrown on the publisher's thread. With an async listener returning `void`, an error on a worker thread generally **cannot be thrown straight back to the `publishEvent(...)` caller** in the same way.

~~~java
@Async("eventExecutor")
@EventListener
public void on(OrderPlaced event) {
    emailClient.send(event.orderId()); // May throw an exception.
}
~~~

If `emailClient.send(...)` throws an exception after the task has been scheduled, the order request may already have returned normally. That does not mean the email was sent successfully.

### 10.1. Handling exceptions

- Log with `eventId` and listener name; do not log payloads containing sensitive data.
- For `@Async` methods returning `void`, configure an `AsyncUncaughtExceptionHandler` if you want uncaught errors handled intentionally.
- Distinguish **transient errors** (timeouts, overloaded target service) from **non-retryable errors** (business violations, invalid schema).
- Do not swallow exceptions and pretend work succeeded when publication/retry infrastructure relies on the listener signaling failure.

Example handler configuration for `void` async methods:

~~~java
package com.example.shop.config;

import java.lang.reflect.Method;
import java.util.concurrent.Executor;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.AsyncConfigurer;
import org.springframework.aop.interceptor.AsyncUncaughtExceptionHandler;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
class EventAsyncErrorHandling implements AsyncConfigurer {

    private static final Logger log =
            LoggerFactory.getLogger(EventAsyncErrorHandling.class);

    @Override
    public AsyncUncaughtExceptionHandler getAsyncUncaughtExceptionHandler() {
        return (Throwable error, Method method, Object... parameters) ->
                log.error("Async listener failed: {}", method.getName(), error);
    }
}
~~~

This is an **optional error-observability example**; it does not create automatic retries. If the project has multiple `AsyncConfigurer` beans or another default executor configuration, merge them into one consistent configuration. Avoid automatically logging all `parameters`, as they may contain personal information.

### 10.2. Scheduling errors differ from processing errors

If `eventExecutor` rejects a task due to overload, the error can occur **at submission time**, before the handler starts. If the task is accepted but the handler fails, the error occurs on the worker thread. These two error types differ in timing and observability and must not be treated identically.

An application with high durability requirements should not rely solely on an in-memory executor queue to hold critical work. `@Async` is a concurrency mechanism, not a durable event queue.

## 11. Retries, Event Publication Registry, and idempotency

The goal of async is often to decouple a slow reaction from the main path. For critical tasks, add the question: **if a listener does not finish, what detects and reruns it?**

Spring Modulith provides the **Event Publication Registry** to track publications to supported listeners when appropriate persistence and integration are configured. The registry helps record unfinished publications and supports recovery or replay strategies. This is a different layer of responsibility from `@Async`.

~~~mermaid
flowchart TD
    O["ordering<br/>Commit order"] --> E["OrderPlaced"]
    E --> R["Registry publication<br/>when configured"]
    R --> N["Async module listener"]
    N --> Q{"Processing succeeded?"}
    Q -->|Yes| C["Record completion"]
    Q -->|No| F["Incomplete publication"]
    F --> T["Recovery / retry per policy"]
    T --> N
~~~

The diagram illustrates an architecture using the registry; **it does not describe behavior that appears automatically just from `@Async`**. Delivery semantics and publication write timing depend on the specific Spring Modulith setup, transactions, and storage backend.

### 11.1. Why can retries cause duplicate processing?

Suppose a listener sends an email successfully, but the application stops before the "completed" status is recorded. When the publication is reprocessed, the email may be sent a second time.

Therefore, consumers need **idempotency**:

- Use the same `eventId` when retrying **the same event**.
- With a local database, record `(consumer, eventId)` and update business data within the same appropriate transaction.
- With external services, prefer an idempotency key supported by the target API; if none exists, acknowledge the failure window that can produce duplicate side effects.
- Do not equate `orderId` with `eventId`: a single order can have multiple valid events.

### 11.2. Not every error should be retried

| Error type | Example | Recommended policy |
| --- | --- | --- |
| Transient | Email provider returns overload error | Retry with cap, backoff, and jitter |
| Executor overload | Queue full, task rejected | Alert, apply backpressure, and use durable recovery if needed |
| Invalid contract | Missing required field | Do not retry infinitely; inspect and fix the data source |
| Permission violation | Not allowed to send to this address | Reject, audit, and enforce security rules |
| Already-processed event | Duplicate event ID | Safely ignore per consumer policy |

**Never** assume `@Async` or `@ApplicationModuleListener` provides an automatic exactly-once guarantee. Reliable systems require persistence, failure recovery, idempotency, and evidence-backed observability.

## 12. Scalability and load pressure

Async improves publisher response times, but it does not make work vanish: the listener's CPU/I/O cost still has to be paid on worker threads. When event arrival rate exceeds sustained processing rate, queues grow, latency accumulates, and tasks can eventually be rejected.

Hypothetical example:

| Parameter | Illustrative value |
| --- | --- |
| Average incoming event rate | 100 events/second |
| Average processing time per event | 200 ms |
| Worker thread count | 8 |
| Ideal max throughput with each worker running sequentially | About 40 events/second |

Assuming no other bottlenecks or batching, processing throughput is only around `8 / 0.2 = 40` events/second, below the 100 events/second arrival rate. The queue will keep growing; `@Async` cannot save a system from overload without throttling or throughput scaling.

These numbers are only to **illustrate capacity-planning thinking**. Actual capacity also depends on I/O wait times, thread scheduling, database connection limits, email providers, and workload variance.

### Monitoring the executor

Recommended metrics:

1. Active worker count and pool size.
2. Queue depth, wait time before task start, and rejected task count.
3. Processing duration by event/listener type.
4. Success/failure rates; retry counts and outstanding publications.
5. Time from `occurredAt`/commit to completion per consumer.

Do not use "HTTP responded faster" as the sole measure of success. If responses are fast while thousands of emails pile up or silently fail, the design fails its business goal.

## 13. Ordering, contention, and consistency

When multiple workers can process concurrently, `OrderPlaced` and `OrderCancelled` for the same order may be picked up or completed **out of order**. For example:

~~~text
T0: publish OrderPlaced(orderId=O1)
T1: publish OrderCancelled(orderId=O1)
T2: worker B finishes OrderCancelled
T3: worker A finally finishes OrderPlaced
~~~

If a consumer blindly updates state to "whichever event finishes last" without checking business ordering, it can revert a cancelled order back to placed.

Ways to handle this:

- Design valid states and transitions inside the consumer.
- Carry an aggregate version, sequence number, or meaningful timestamp when ordering must be controlled.
- Arrange partitioning/serial execution per aggregate where technology permits.
- Do not put strictly order-dependent invariants across multiple independent async listeners without coordination.

**A multi-threaded executor does not guarantee processing or completion order**, and publish order does not automatically guarantee ordering for post-commit side effects. This is an architectural decision to clarify before scaling concurrency.

## 14. Testing `@Async` for events

Split tests by **what needs to be proved**, avoiding a single test to conclude everything works.

| Goal | How to test | Limitation |
| --- | --- | --- |
| Publisher emits the right event | `@ApplicationModuleTest` and `PublishedEvents` | Does not prove listeners finished |
| Listener delegates work properly | Unit test calling `on(event)` directly with mock services | Does not test Spring's async proxy |
| Method genuinely runs on executor | Integration test with Spring context inspecting threads/tasks | Does not prove durable delivery |
| Side effect only after commit | Separate tests for transaction commit and rollback | Must ensure the transaction actually commits |
| Errors are observable | Simulate exception and inspect logs/handler/registry | Requires testing with configured infrastructure |
| Retries do not duplicate side effects | Reprocess the same `eventId` and check state | Insufficient if external side effects lack idempotency |
| System handles overload | Load-test executor/queue and observe rejected tasks | Depends on real configuration and resources |

### 14.1. Testing event publication with `PublishedEvents`

~~~java
package com.example.shop.ordering;

import static org.assertj.core.api.Assertions.assertThat;

import com.example.shop.ordering.events.OrderPlaced;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderingEventTest {

    @Autowired
    OrderFacade orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID orderId = orders.placeOrder(validRequest());

        assertThat(events.ofType(OrderPlaced.class))
                .extracting(OrderPlaced::orderId)
                .contains(orderId);
    }

    private PlaceOrderRequest validRequest() {
        // Provide a fixture matching business logic and test data.
        throw new UnsupportedOperationException("Implement project fixture");
    }
}
~~~

`OrderFacade`, `PlaceOrderRequest`, and `validRequest()` are illustrative components to implement in an actual project. The test above proves **publication**, not that the email was sent or that the listener ran on an executor.

### 14.2. Integration testing async side effects

One way to test async execution is to invoke the business flow via a Spring-managed bean and then wait on a **result condition** with a bounded timeout instead of a fixed `Thread.sleep(...)`.

~~~java
// Pseudocode using the Awaitility library and an appropriate mock/stub.
UUID orderId = orderFacade.placeOrder(validOrderRequest());

await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        verify(confirmationSender).send(orderId)
    );
~~~

This is a **test-idea example**; it requires the Awaitility dependency, fixtures, and appropriate mocks/spies in the application's Spring test context. If the send method also receives the event ID, the assertion should check the matching event ID as well.

To test `AFTER_COMMIT` transactions, note:

- A test annotated with `@Transactional` may **roll back at the end of the test**, preventing post-commit listeners from running.
- Use a real transactional service, `TransactionTemplate`, or appropriate test transaction setup to trigger a **commit** when testing after-commit behavior.
- To test rollback, intentionally trigger an error that rolls back the source transaction and verify the side effect does not happen.
- For async listeners, wait for results/evidence with a timeout; never assume the listener finished the instant `placeOrder()` returned.

### 14.3. Checking module boundaries

~~~java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ArchitectureTest {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

This test protects the dependency direction between `ordering` and `notification`. It does not prove the executor has enough threads, that the transaction committed before the handler ran, or that the event registry is configured properly.

## 15. When should you use `@Async`?

**Consider it** for reactions that can be processed later and do not directly decide the business result being returned:

| Scenario | Can use async? | Prerequisites |
| --- | --- | --- |
| Send email after order commit | Yes | Post-commit listener, idempotency, and failure detection |
| Update non-real-time analytics | Yes | Tolerance for lag, duplicate/ordering handling |
| Emit integration message to third party | Yes, but not enough alone | Adapter, broker infrastructure, publication persistence/retry as needed |
| Mandatory credit-limit check before accepting order | Usually should not be fire-and-forget | Must know the result before deciding |
| Mandatory stock reservation before confirming sale | Cannot rely on uncoordinated async listener alone | Design a workflow/state machine or synchronous call |
| Persist data tightly consistent with source transaction | Consider carefully | Needs proven transaction boundaries and invariants |

A pragmatic rule: **if the main business operation cannot be considered successful while the auxiliary task has not finished**, do not simply move that task to `@Async` and return success. Use a contract, state, or coordination mechanism matching the business conditions.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming `@Async` runs after commit by default | Consumer may read uncommitted data or react to a rolled-back transaction | Use `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` appropriately |
| Not enabling async infrastructure | Handler may not run asynchronously as expected | Configure `@EnableAsync`/executor and test at runtime |
| Sharing one executor across all slow tasks | Email tasks starve threads needed by other flows | Isolate pools and set clear bounds |
| Ignoring rejected tasks | Work is silently dropped under overload | Monitor queues/rejections and build recovery |
| Passing JPA entities or request objects in events | Lazy-loading errors, mutating data, or closed contexts | Use immutable event contracts with required data |
| Expecting publisher's transaction in worker thread | Worker does not inherit source transaction automatically | Open a new transaction in the consumer service |
| Swallowing listener exceptions | Registry/monitoring may falsely mark success | Surface errors clearly and track failures |
| Treating async as a durable message queue | Work lost on process crash | Use publication persistence/outbox/broker as appropriate |
| Assuming an event is processed only once | Retries may resend emails or double-count metrics | Stable event ID and idempotency |
| Assuming thread pool preserves event order | State gets overwritten backwards | Versioning/state machine/ordering strategy |
| Using `Thread.sleep` to "wait for commit" | Race conditions can still happen | Trigger based on transaction phase |
| Testing only with `PublishedEvents` | Fails to catch non-running listeners or async errors | Add integration tests and metrics |

## 17. Hands-on exercise: moving safely from synchronous listener to async

**Context:** the application has `ordering`, `notification`, and `analytics`. When an order succeeds, `ordering` publishes `OrderPlaced`; the other two modules react after commit.

### Part A — Inspect initial behavior

1. Write a synchronous `@EventListener` simulating a slow email send.
2. Record how long `placeOrder()` takes to return when the email is slow or throws an exception.
3. Identify which thread sends the email and what state the order transaction may be in.
4. Explain why increased email latency degrades HTTP response time in the synchronous setup.

### Part B — Switch to `@Async`

1. Enable `@EnableAsync` and define `eventExecutor` with a bounded pool/queue.
2. Add `@Async("eventExecutor")` to the `@EventListener` in `notification`.
3. Observe the thread name and when the listener starts relative to transaction commit.
4. Create a transaction that intentionally rolls back after publish. Document the risk if the async listener already sent the confirmation.

### Part C — Fix the post-commit condition

1. Replace the listener with `@Async @TransactionalEventListener(AFTER_COMMIT)` **or** `@ApplicationModuleListener`; do not register both listeners to send the same email.
2. Ensure the consumer persists state using an appropriate separate transaction.
3. Repeat the rollback scenario and verify no email is sent.
4. Have the email sender throw an error after commit; record the failure without treating the committed order as reversible via rollback.

### Part D — Evaluate reliability

1. Configure the Event Publication Registry and required storage for your project's Spring Modulith version if the task needs recoverability.
2. Simulate a listener failure; inspect the publication status and replay policy.
3. Replay the same `eventId` to verify idempotency.
4. Increase publish rate near or beyond processing capacity, monitoring queue depth and rejected tasks.
5. Run `ApplicationModules.verify()` to confirm `notification` depends only on `ordering`'s published event API.

### Acceptance checklist

| Requirement | Evidence |
| --- | --- |
| Async truly uses the configured executor | `eventExecutor` thread/metrics or integration test |
| Publisher does not depend on consumer implementation | Module boundary test PASS |
| Listener does not send email when order rolls back | Transaction rollback test PASS |
| Post-commit listener writes data in a valid transaction | Database state verification after processing |
| Listener failures are observable | Appropriate logs/metrics/publication state |
| Safe reprocessing is possible | Same `eventId` causes no duplicate side effects |
| System has a policy when queue is full | Load test observing rejections/backpressure |

## 18. Self-check questions

**Q1. Is simply adding `@Async` to an `@EventListener` enough to guarantee email runs only after the order commits?**

No. `@Async` only changes the thread and scheduling; the listener can still start before commit. To react after commit, use `@TransactionalEventListener(AFTER_COMMIT)` or an equivalent mechanism.

**Q2. Why do async listeners normally not share the publisher's transaction?**

Because Spring's transaction context is typically bound to the current thread. A worker thread does not automatically inherit the source transaction; if database updates are needed, the consumer should open an appropriate new transaction.

**Q3. What is a key difference between `@ApplicationModuleListener` and `@Async @EventListener`?**

`@ApplicationModuleListener` expresses a module listener bound to the post-commit phase and a new transaction, while also executing asynchronously as configured. A standard `@Async @EventListener` has no guarantee of waiting for commit.

**Q4. If a `void` handler annotated with `@Async` throws an exception, does the `publishEvent(...)` caller directly receive that exception?**

Not via standard synchronous propagation if the exception occurs inside the worker. Monitor the exception handler, logs, publication state, and recovery mechanisms. Errors **scheduling** the task are a separate case that can surface immediately at publish time.

**Q5. A pool has eight workers and each event takes around 200 ms; can it keep up with 100 events/second?**

Under simple ideal math, throughput is about 40 events/second. If input sustains 100 events/second, backlog will grow. Measure in practice and tune capacity/backpressure rather than expanding queues indefinitely.

**Q6. With the Event Publication Registry, must consumers still be idempotent?**

Yes. A publication can be re-executed after a failure window where the side effect already happened before completion was recorded. Idempotency prevents duplicating business outcomes.

**Q7. Does adding `@Async` automatically turn `OrderPlaced` into a Kafka or RabbitMQ message?**

No. Spring application events and `@Async` can operate entirely within the same JVM. Externalization and brokers are separate responsibilities.

## 19. Conclusion

**`@Async` for events is a tool for decoupling listener execution time and resources from the event-publishing thread**, not an automatic guarantee of transactions, durability, or exactly-once delivery. When the publisher must respond quickly while consumers can finish later, async reduces latency and supports separation of concerns across Spring Modulith modules.

To apply it safely, clearly establish **when the event is published**, **whether the listener must wait for commit**, **how much capacity the executor has**, **how errors and rejected tasks are detected**, and **whether retries can cause duplicates**. For post-commit cross-module reactions, `@TransactionalEventListener` combined with `@Async`, or `@ApplicationModuleListener`, are suitable implementation paths once properly configured and tested.

In systems requiring reliable event delivery, add the **Event Publication Registry/persistence**, recovery, idempotency, and observability as needed. This approach protects business boundaries while avoiding trading away consistency and recoverability merely for faster response times.

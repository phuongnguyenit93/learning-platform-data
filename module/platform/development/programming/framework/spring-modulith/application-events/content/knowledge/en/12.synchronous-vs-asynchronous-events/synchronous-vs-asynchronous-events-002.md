# Asynchronous Processing in Spring Modulith Application Events

When a module publishes an application event, the critical question is not only **who receives the event**, but also **on which thread, at what moment, and in which transaction the receiver processes it**. If a listener takes several seconds to send an email, calls a flaky payment API, or updates a large read model, letting that listener run synchronously on the order-placement thread can inflate response times and allow auxiliary failures to disrupt the core business flow.

**Asynchronous processing** allows the publisher to avoid waiting for handlers to finish. In Spring Modulith, this is especially useful for decoupling responsibilities across modules: `orders` publishes `OrderPlaced`, while `billing` and `notifications` react independently after the order transaction commits. However, asynchronous execution **does not automatically guarantee** durability, exactly-once processing, or an appropriate transaction.

This lesson belongs to the **Synchronous and Asynchronous** chapter of the `SPRING_MODULITH_APPLICATION_EVENTS` learning service. We will implement listener patterns, understand thread and transaction boundaries, configure executors, handle errors, use the Event Publication Registry to recover incomplete publications, design idempotency, test, and observe reliable event delivery.

## 1. What does asynchronous actually change?

In the default synchronous mode, publishing an application event can invoke listeners directly on the publisher's thread:

```text
HTTP thread
  -> orders.place()
       -> save(Order)
       -> publishEvent(OrderPlaced)
            -> billing listener (returns only after completion)
            -> notifications listener (returns only after completion)
       -> return orderId
```

When listeners execute asynchronously, the publisher typically only **schedules** or **hands off** work to an executor; the listener may start, finish, or fail at a different time:

```text
HTTP thread                     Worker threads
  -> orders.place()
     -> save(Order)
     -> publishEvent(...)
     -> commit
     -> return orderId           -> billing listener
                                  -> notifications listener
```

The second diagram is conceptual only; a listener might start before the HTTP response is sent, and exact timing depends on the transaction phase as well as how async execution is configured.

| Aspect | Default synchronous | Asynchronous |
| --- | --- | --- |
| Thread running the listener | Usually the publisher's thread | Usually provided by a `TaskExecutor` |
| Publisher waits for handler | Yes, for synchronous listeners | Does not wait for processing to finish |
| Response time | Can add listener duration | Usually does not wait for secondary work |
| Exceptions from handler | Can propagate back to the publisher | Usually reported via async infrastructure/logging/registry; not propagated directly on the original call stack |
| Transaction | Can share the transaction if executed immediately | Does not automatically inherit the source thread's transaction |
| Completion ordering | Sequential within a given call chain | Global ordering should not be assumed |
| Resource limits | Request threads may be held longer | Requires managing thread pools, queues, rejection, and load |
| Durability across crashes | Not durable by default | Also **not** durable by default |

**Synchronous and asynchronous are execution styles, not delivery guarantees.** Work queued on a thread pool can still be lost when the JVM stops unless publication persistence and recovery mechanisms are in place.

## 2. Protect module boundaries before discussing threads

Suppose we have the following modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── OrderPlaced.java
│   └── internal
│       ├── PlaceOrderService.java
│       └── OrderRepository.java
├── billing
│   └── internal
│       ├── IssueInvoiceOnOrderPlaced.java
│       ├── InvoiceService.java
│       └── InvoiceRepository.java
└── notifications
    └── internal
        ├── SendOrderConfirmation.java
        └── NotificationService.java
```

In Spring Modulith's default package model:

- `orders` owns order-creation rules and defines the public event `OrderPlaced`.
- `billing` only imports the public event from `orders`; it does not import repositories or entities under `orders.internal`.
- `notifications` consumes the same public event and decides how to send emails.
- The publisher does not directly inject `InvoiceService`, `EmailSender`, or listeners from other modules.

Asynchronous processing **cannot compensate** for broken module boundaries. If `billing` updates the orders table directly or calls an internal implementation of `orders`, moving it to another thread only makes the problem harder to trace.

### When is a synchronous command still needed?

If an order **may only be confirmed when inventory reservation succeeds**, `orders` may need to call a public command/API on `inventory` and receive the result before completing. Do not publish an async `ReserveStockRequested` event and immediately return "order placed successfully" if the business requires stock to be reserved right away.

Conversely, sending a confirmation email or creating analytics records after an order is valid is usually well suited to reacting to `OrderPlaced`.

## 3. The event and source-module publisher

We use an immutable record as the contract:

```java
// com.example.shop.orders.OrderPlaced
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The event should capture the business fact confirmed by the `orders` module, rather than carrying a mutable JPA entity. `eventId` can serve tracing and deduplication, while `orderId` acts as the business key for downstream operations such as issuing an invoice.

Example application service publishing the event:

```java
// com.example.shop.orders.internal.PlaceOrderService
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class PlaceOrderService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    PlaceOrderService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public UUID place(UUID customerId, String sku, int quantity) {
        // Order and OrderRepository are internal models to be implemented
        // according to actual business rules and persistence configuration.
        Order order = Order.place(customerId, sku, quantity);
        orders.save(order);

        events.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                Instant.now(clock)
        ));

        return order.id();
    }
}
```

The example assumes a `Clock` bean such as `Clock.systemUTC()` and an appropriate repository/domain model exist. It illustrates the event publication site, **not a standalone runnable project**.

**Critical timing:** `publishEvent(...)` is inside a `@Transactional` method, yet at the moment it is called the source transaction **has not necessarily committed**. If consumers must operate only on committed state, you must select a phase-aware listener, not merely add `@Async`.

## 4. Three ways to configure listeners: do not confuse async with after-commit

### 4.1. `@EventListener`: synchronous by default

```java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class OrderAuditListener {

    @EventListener
    void on(OrderPlaced event) {
        // Illustrative fast internal behavior.
        System.out.println("Published event " + event.eventId());
    }
}
```

With the default event multicaster, the handler runs immediately when the publisher emits the event. If the listener throws a runtime exception, that exception can propagate to the caller and affect the open transaction.

Avoid placing slow network operations in synchronous listeners unless they are mandatory conditions of the main business operation.

### 4.2. `@Async` on `@EventListener`: async, but does not wait for commit

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.context.event.EventListener;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;

@Component
class AsyncLogListener {

    @Async("orderEventExecutor")
    @EventListener
    void on(OrderPlaced event) {
        // May run on a worker thread before the order commits.
        // Do not use for sending notifications that depend on committed data.
        System.out.println(event.orderId());
    }
}
```

Adding `@Async` dispatches execution through the configured executor. **However, `@Async` has no awareness of whether the source transaction has committed.** A handler can run on another thread while the `orders` transaction is still active; database queries in the handler may not see uncommitted data or may read unexpected state.

Therefore, use `@Async @EventListener` only when processing **does not require** a committed fact, or when you have designed an explicit synchronization mechanism.

### 4.3. `@TransactionalEventListener`: waits for a transaction phase

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AfterCommitListener {

    private final NotificationService notifications;

    AfterCommitListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notifications.scheduleConfirmation(event.orderId());
    }
}
```

`@TransactionalEventListener` defaults to `AFTER_COMMIT`. It is **not automatically asynchronous**; without `@Async` or another async mechanism, the callback can still run on the thread bound to the transaction at commit time.

Events published **outside a transaction** normally do not trigger a transactional listener unless `fallbackExecution = true` is configured. This is why you should check the transaction in the source use case before concluding a listener "is not working."

### 4.4. `@ApplicationModuleListener`: the idiomatic choice in Spring Modulith

```java
// com.example.shop.billing.internal.IssueInvoiceOnOrderPlaced
package com.example.shop.billing.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class IssueInvoiceOnOrderPlaced {

    private final InvoiceService invoices;

    IssueInvoiceOnOrderPlaced(InvoiceService invoices) {
        this.invoices = invoices;
    }

    @ApplicationModuleListener
    void on(OrderPlaced event) {
        invoices.issueOnce(event.orderId(), event.eventId());
    }
}
```

In Spring Modulith, `@ApplicationModuleListener` combines **post-commit** execution, **asynchronous** execution, and a **separate transaction** (with semantics corresponding to `@TransactionalEventListener`, `@Async`, and `@Transactional(propagation = REQUIRES_NEW)`). This is typically the right choice for cross-module reactions such as invoicing, read-model updates, and notification handling after an order is persisted.

`InvoiceService.issueOnce(...)` is an example internal API in `billing`, not a framework-provided class. The receiving module must implement idempotency and business rules itself.

### Quick comparison

| Annotation | Runs after commit? | Runs async? | New transaction on execution? |
| --- | --- | --- | --- |
| `@EventListener` | No by default | No by default | Not by default |
| `@Async + @EventListener` | No by default | Yes if async is enabled/configured | Not by default |
| `@TransactionalEventListener` | Yes by default | No by default | Does not open a new transaction automatically |
| `@Async + @TransactionalEventListener` | Yes, if published in a committing transaction | Yes | Not by default; requires an appropriate transactional service |
| `@ApplicationModuleListener` | Yes | Yes | Yes, via its composed annotation configuration |

This distinction matters more than "whether a thread pool is used." For invoicing, we need to know the source data has committed and that `billing`'s transaction can commit independently.

## 5. Asynchronous execution and transaction boundaries

Spring's thread-local transaction context **does not propagate automatically** from the publisher thread to an async worker thread. When an `@Async @EventListener` runs on an executor, it is not considered to be in the same JDBC/JPA transaction as `orders`.

```mermaid
sequenceDiagram
    actor U as User
    participant O as orders (request thread)
    participant D as Database
    participant P as Event Publisher
    participant B as billing (worker thread)
    participant N as notifications (worker thread)

    U->>O: PlaceOrder
    O->>D: Save Order in transaction
    O->>P: publishEvent(OrderPlaced)
    alt orders transaction commits
        O->>D: Commit
        P-->>B: Post-commit listener
        P-->>N: Post-commit listener
        par Independent work
            B->>D: billing transaction creates invoice
        and
            N->>N: Send notification
        end
    else orders transaction rolls back
        O->>D: Rollback
        Note over P,N: AFTER_COMMIT listeners not invoked
    end
```

The diagram depicts intent, not absolute timing guarantees for worker threads or the HTTP response.

### Why separating transactions is beneficial

If `billing` fails while creating the invoice after commit:

- The order in `orders` is still committed; there is no longer a source transaction to roll back.
- Invoice creation can fail and be retried without altering the fact of `OrderPlaced`.
- `notifications` can complete independently without waiting for `billing`.
- The application must represent eventual consistency and provide recovery capability for critical tasks.

If the business **requires** the invoice to be finalized within the same API call for it to count as a success, do not silently move everything to async and keep returning a completed status. Consider a synchronous command, a stateful workflow, or an explicit wait/timeout policy.

### Note on writing to the DB in `AFTER_COMMIT`

A `@TransactionalEventListener(AFTER_COMMIT)` does not automatically open a new transaction. To write data safely, delegate to another service annotated with `@Transactional(propagation = REQUIRES_NEW)` (called via a Spring proxy) or use `@ApplicationModuleListener`.

Do not try to "stretch" the source transaction across threads for fake synchronous behavior. Thread pools must not be used to share the source thread's `EntityManager`, JDBC connection, or managed JPA entities.

## 6. Configuring your own executor for async listeners

Asynchronous processing has finite resources. If requests produce thousands of events per second while an email listener is slow, the queue can grow rapidly, consume memory, or trigger task rejections.

You can configure a dedicated `ThreadPoolTaskExecutor` for listeners using `@Async("orderEventExecutor")`:

```java
// com.example.shop.config.AsyncEventsConfig
package com.example.shop.config;

import java.util.concurrent.Executor;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
@EnableAsync
class AsyncEventsConfig {

    @Bean(name = "orderEventExecutor")
    Executor orderEventExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(12);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("order-event-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        executor.initialize();
        return executor;
    }
}
```

These are **illustrative values only**, not an optimal performance configuration. Core size, max size, queue capacity, and shutdown policy should be tuned based on load, downstream latency, task characteristics, and the system's loss tolerance.

The snippet below uses the named executor for an **after-commit and async** listener:

```java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionalEventListener;
import org.springframework.transaction.event.TransactionPhase;

@Component
class EmailAfterCommitAsyncListener {

    private final NotificationService notifications;

    EmailAfterCommitAsyncListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @Async("orderEventExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notifications.sendConfirmationOnce(event.orderId(), event.eventId());
    }
}
```

A `@TransactionalEventListener` combined with `@Async` waits for the source transaction to commit before executing the work asynchronously. However, this annotation **does not automatically provide** a new DB write transaction; if `sendConfirmationOnce(...)` updates state, that service must declare an appropriate transaction.

**Do not register multiple equivalent listeners simultaneously for the same task.** The code snippets in this lesson illustrate separate options, not instructions to enable `AfterCommitListener`, `EmailAfterCommitAsyncListener`, and `@ApplicationModuleListener` all at once for the same email.

### Which executor does `@ApplicationModuleListener` use?

Because `@ApplicationModuleListener` includes async execution, the async executor infrastructure configured by Spring/the application governs how it runs. Do not assume that the `orderEventExecutor` bean in the example above **automatically** applies specifically to every `@ApplicationModuleListener`. To determine the executor, check the application's async configuration and the Spring Modulith/Spring Framework API of the version in use; verify thread names and metrics with an integration test.

## 7. Thread pools, queues, backpressure, and rejection

Operational risks when moving to async:

| Risk | Symptom | Mitigation |
| --- | --- | --- |
| Saturated worker threads | Events wait longer, delay increases | Bound concurrency, measure p95/p99 latency |
| Unbounded or oversized queue | High RAM usage, unpredictable wait times | Bounded queue, alert on backlog |
| Queue full | Executor rejects tasks | Choose an intentional rejection policy and recovery path |
| Slow downstream | Pool threads blocked waiting on I/O | Timeouts, appropriate circuit breakers, load shedding |
| Retry storms | Extra load on an already failing system | Backoff, retry budgets, and jitter |
| Shutdown with remaining tasks | Unfinished work | Graceful drain where possible **plus** durable publication persistence if needed |
| One event type starves workers | Other tasks are delayed | Consider isolating pools or quotas by task group |

### Do not "fix" a full queue just by increasing thread count

Resource limits are a **business and operational decision**. If emails can be delivered late, tasks can go into a durable queue and be processed at capacity. If events must never be lost, handing them only to an in-memory queue is insufficient; you need the Event Publication Registry or an equivalent durable work-storage mechanism to recover after an app crash.

Have an explicit policy when the executor rejects tasks: record the error, emit metrics, leave the publication incomplete, and recover later. Never silently drop tasks or catch the exception and pretend it succeeded.

**Warning on `CallerRunsPolicy`:** with some executors, this policy can execute the task on the calling thread when the pool is full. As a result, a listener assumed to be "async" can stall the committing/request thread, even breaking load-isolation assumptions. Choose your rejection policy deliberately and test under saturation.

### More threads do not mean infinite throughput

For I/O-bound work, adding threads increases concurrency up to a point, yet upstream/downstream systems still have connection limits, API rate limits, or finite database pools. For CPU-bound work, excessive threads cause context-switching overhead. Measure real load before tuning.

## 8. Where do async listener exceptions go?

With synchronous listeners, an exception can unwind into the publisher's stack. With `@Async`, execution happens on another thread; the publisher does not automatically receive exceptions as in a normal method call.

Cases to distinguish:

- **Async method returning `void`:** exceptions are usually handled by the `AsyncUncaughtExceptionHandler` infrastructure or logging, depending on configuration.
- **Async method returning `Future`/`CompletableFuture`:** the caller can observe failures via the future if the application actually retains and awaits it; that is not the default dispatch path for typical event listeners.
- **Transactional event listener tracked by the registry:** the publication remains incomplete when the handler fails under the configured Spring Modulith mechanism; it can be recovered.
- **Sending external email/HTTP:** a timeout does not prove the recipient did not process the request; retrying risks duplicate side effects.

**Do not swallow exceptions** in a handler if critical responsibilities have not completed. Anti-pattern example:

```java
@ApplicationModuleListener
void on(OrderPlaced event) {
    try {
        invoices.issueOnce(event.orderId(), event.eventId());
    } catch (Exception error) {
        // WRONG: merely logs and returns normally,
        // allowing the publication to be marked complete without an invoice.
        log.warn("Could not issue invoice", error);
    }
}
```

Instead, understand the retry/recovery policy; let failures be reflected as incomplete publications or routed to a designed failure-handling flow. When an invalid event must be permanently skipped, log the reason and record the business state **intentionally**, rather than defaulting to "success" by swallowing the error.

### Classify errors before retrying

| Category | Example | Strategy |
| --- | --- | --- |
| Transient | DB timeout, network unavailable, rate limit | Retry with backoff and cap |
| Permanent | Invalid payload schema, revoked permissions | Investigate and fix root cause; do not retry endlessly |
| Unknown outcome | SMTP/API timeout after sending request | Query recipient state or use an idempotency key |
| Stale business state | Order was cancelled while order-placed event arrived late | State machine, versioning, or compensation |

## 9. What does the Event Publication Registry do for async processing?

Spring Modulith's **Event Publication Registry** tracks publications to transactional event listeners when the application configures a suitable storage backend, such as JDBC/JPA/MongoDB depending on the version. Its purpose is to know which publications have not yet been marked complete, enabling recovery when a handler fails or the application is interrupted.

With `@ApplicationModuleListener`, the registry is especially valuable: the order has committed, while the asynchronous `billing` work may need to finish later or be re-dispatched.

```mermaid
sequenceDiagram
    participant O as orders
    participant R as Publication Registry
    participant D as Database
    participant B as billing listener
    O->>D: Save order in transaction
    O->>R: Record publication per configuration
    O->>D: Commit
    R-->>B: Trigger listener after commit
    alt Handler completes
        B->>D: Commit invoice
        B-->>R: Mark publication completed
    else Handler fails
        B--xR: Not completed
        Note over R,B: Publication needs observation/recovery
    end
```

The diagram illustrates publication management conceptually. Exact persistence behavior, transaction boundaries, and concrete states must be checked against your chosen backend and framework version.

What the registry does **not** guarantee by itself:

1. Putting `@Async` on any arbitrary method does not automatically give you a durable publication registry; you must use the proper listener/integration model and configure persistence.
2. The registry does not turn sending an email into an **exactly-once** side effect.
3. The registry does not automatically enable infinite replays or fix schema incompatibilities.
4. The registry does not automatically externalize events to a message broker.
5. The registry does not replace queue policies, executor sizing, observability, or data constraints in the receiving module.

### Incomplete publications and resubmission

A publication can remain incomplete if a handler throws an exception, the JVM stops before execution, or an error occurs before completion is recorded. Your recovery policy must define how to find outstanding publications, when to resubmit them, and who is authorized to trigger recovery.

Crucial point: **resubmit the publication**, do not re-invoke the `PlaceOrder` command to emit a brand-new event. Re-running the command may create duplicate orders/events and make recovery much harder.

## 10. Idempotency: async + retry = possible duplicate processing

In an asynchronous world, a handler may perform its side effect and then crash **before the registry records completion**. After restart, the event is redelivered: the exact same `OrderPlaced` can be processed twice.

For `billing`, the rule should be **one valid invoice per order by business key**, not "create an invoice every time an event arrives."

Implementation pseudocode:

```java
// Internal billing service, illustrating business logic:
@Transactional
public void issueOnce(UUID orderId, UUID eventId) {
    if (invoices.existsByOrderId(orderId)) {
        return;
    }

    Invoice invoice = Invoice.forOrder(orderId, eventId);
    invoices.save(invoice);
}
```

This is an illustrative snippet, not a complete implementation. **There must be a UNIQUE constraint on the appropriate business key** (for example `order_id`) to protect against two workers executing concurrently. Simply checking `existsByOrderId()` before inserting still leaves a race condition. Handle duplicate-key exceptions transactionally and safely—do not swallow the exception if the transaction is already marked rollback-only.

Other idempotency patterns:

- **Processed event inbox:** persist the processed `eventId` together with the side effect in a single transaction.
- **Business key idempotency:** unique constraint on `orderId`/`reservationId`.
- **External idempotency key:** pass a stable key to an external API if supported.
- **State machine:** allow only valid state transitions and ignore stale or already-completed events.

Detecting duplicate events and protecting business side effects are related but distinct concerns. For instance, two different `eventId` values could still correspond to the same order if a publisher or command was invoked twice.

### Do not keep idempotency state only in RAM

If you store `Set<UUID> processedEventIds` in a singleton bean, state is lost on application restart and is not shared across instances. Critical work needs durable tracking in a database or equivalent store with proper concurrency control.

## 11. Async changes ordering and consistency

Suppose `orders` publishes:

```text
OrderPlaced(orderId=O-42, version=1)
OrderCancelled(orderId=O-42, version=2)
```

Two async listeners can run out of order. Never assume `OrderPlaced` will finish before `OrderCancelled`, even when the publisher emitted them in sequence.

For order-sensitive business logic:

- Carry an **aggregate version/sequence** when the domain provides one.
- Validate the state machine and invariants in the receiving module.
- When you must react only after another business step finishes, listen to that step's **outcome event** rather than relying on callback order.
- Use optimistic locking, unique constraints, or per-aggregate serialization when required.
- With an external broker, choose an appropriate partition key, remembering that end-to-end ordering still depends on producer, retry, and consumer concurrency.

For example, `notifications` should send an "invoice issued" email only upon receiving `InvoiceIssued` from `billing`. It should not listen to the same `OrderPlaced` event and assume `billing` will finish before the notification runs.

## 12. Propagating context across threads

A request may carry a correlation ID, MDC logging fields, trace information, and a security context. These values are commonly tied to **ThreadLocal**, so async workers do not automatically inherit the full thread context from the caller.

Typical failures:

- Publisher logs contain `correlationId`, while listener logs do not.
- A listener relies on the request's `SecurityContextHolder` and finds no user.
- A handler tries to access a request-scoped bean or HTTP session on a worker thread.
- A JPA entity passed from the publisher has unloaded lazy fields, and the worker throws when accessing them.
- Distributed tracing loses the link between the publish span and the processing span.

Good design practices:

1. Include necessary, non-sensitive, stable metadata in the event, such as `eventId`, `orderId`, and `correlationId`.
2. Use properly configured context-propagation/tracing integration if technical context must cross threads; verify with real tests.
3. Do not rely solely on the request thread's user authority for sensitive post-commit listener actions.
4. Never pass an `EntityManager`, session/transaction object, request object, or mutable JPA entity through an event.
5. Clear propagated context on thread-pool workers to prevent leaks into subsequent tasks.

**Security remains a business responsibility.** If a worker needs authorization to perform an action, apply a service identity policy and proper permission checks rather than trying to cling to the original request user's state across deferred tasks.

## 13. Testing asynchronous processing

Async tests differ from synchronous tests in that **you must not assert results immediately after calling publish** while work is still pending on an executor.

### 13.1. Verify that the publisher emits the event

Spring Modulith provides `@ApplicationModuleTest` and `PublishedEvents` to verify events published by a module's use case:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrdersEventTest {

    @Autowired Orders orders;

    @Test
    void publishesOrderPlaced(PublishedEvents events) {
        UUID orderId = orders.place(
                new PlaceOrder(UUID.randomUUID(), "BOOK-01", 2)
        );

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
    }
}
```

`Orders`, `PlaceOrder`, and persistence configuration in this example are assumed application components. The test only verifies **that the event was published**; it does not prove that async listeners finished or that the publication was marked completed.

### 13.2. Verify that the listener processed after commit

An integration test should use a real test database and a transaction that genuinely commits—for instance, opening a transaction with `TransactionTemplate` and awaiting the expected output:

```java
// Illustrative snippet in an integration test with injected beans:
transactionTemplate.executeWithoutResult(status -> {
    orders.place(customerId, "BOOK-01", 2);
});

// TransactionTemplate has finished; wait conditionally with a timeout,
// e.g., using Awaitility or an appropriate polling mechanism:
// await().atMost(Duration.ofSeconds(10))
//        .untilAsserted(() -> assertThat(invoices.countByOrderId(orderId))
//                .isEqualTo(1));
```

This snippet illustrates the idea rather than being a complete test: obtaining `orderId` must be wired up in the actual test. When `orders.place(...)` manages its own transaction, check outer transaction propagation and make sure the test **actually commits**. Tests annotated with `@Transactional` roll back by default at the end, which can prevent `AFTER_COMMIT` listeners from running.

Do not replace conditional waiting with `Thread.sleep(1000)` and hope the handler always finishes in time. Bounded timeouts make tests both reliable and able to pinpoint failures.

### 13.3. Essential integration test cases

| Test case | Expected behavior |
| --- | --- |
| Source transaction commits | After-commit listener is triggered and the final side effect appears |
| Source transaction rolls back | `AFTER_COMMIT` listener produces no side effect |
| Event published outside transaction | Transactional listener does not run by default |
| Listener throws an error | Order remains committed; publication/handler error is recorded per configuration |
| Listener creates invoice then crashes before completion | Safe redelivery without duplicate invoices |
| Executor queue full | Rejection is handled and task is not falsely marked complete |
| App restarts with pending publications | Recovery/resubmission runs according to configured policy |
| Duplicate event with same `orderId` | Business uniqueness holds |
| Two events for one aggregate arrive out of order | State machine does not make an invalid transition |
| External API timeout | Does not create uncontrolled duplicate side effects |

### 13.4. Guarding module boundaries

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModularityTests {

    @Test
    void verifyModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This test catches module structural violations supported by Spring Modulith, such as referencing `orders.internal` or dependency cycles. It does not measure retry behavior, thread pool saturation, or idempotency; behavioral and operational tests are still required separately.

## 14. Observability for async processing systems

When a user reports "I placed an order, but no invoice arrived," the questions to answer are:

1. Did `orders` commit the order?
2. Which `OrderPlaced` event corresponds to this order? Does it have an `eventId`?
3. Was the `billing` listener scheduled, started, completed, or failed?
4. Is the publication in the registry marked completed or still pending/incomplete?
5. Is the worker pool experiencing queue backlog or task rejections?
6. Did the invoice-creation side effect occur while the publication status remained incomplete?
7. Were there errors due to repeated retries, duplicate events, or out-of-order delivery?

Illustrative structured log, **not a default Spring Modulith schema**:

```json
{
  "eventType": "OrderPlaced",
  "eventId": "310994f1-550f-444e-9b1c-e6d3375e40db",
  "aggregateId": "935ab7b5-1344-44fa-a2e7-32c5cfe49efe",
  "sourceModule": "orders",
  "listener": "billing.IssueInvoiceOnOrderPlaced",
  "correlationId": "d9ca1c25-4b19-4712-9730-332b602a843d",
  "publicationStatus": "INCOMPLETE",
  "attempt": 3,
  "workerThread": "order-event-7",
  "lastFailureCategory": "DATABASE_TIMEOUT"
}
```

Useful metrics:

| Group | Suggested signals |
| --- | --- |
| Executor | Active threads, queue depth, rejected tasks, wait time |
| Listener | Processing latency, invocation count, success/failure rate |
| Registry | Incomplete publication count, max age, resubmission count |
| Business | Orders without invoices past threshold, pending emails |
| Downstream | External API timeout/rate-limit/error rates |

Do not log full customer payloads or secrets. Distinguish the states **event published**, **transaction committed**, **listener completed**, and **external system processed**; these are four distinct observation points.

## 15. Asynchronous event anti-patterns

| Anti-pattern | Why it is problematic | Solution |
| --- | --- | --- |
| Only adding `@Async` and assuming data is committed | Handler may run before commit | Use a post-commit transactional listener |
| Assuming `@ApplicationModuleListener` gives durable delivery by itself | Without a registry store/recovery, tasks can be lost on crash | Configure persistence, observability, and resubmission |
| One unbounded thread pool for all events | Memory/resources can be exhausted | Bounded executor, quotas, backpressure |
| Ignoring task rejections | Tasks are dropped or outcomes become unknown | Clear rejection policy and recovery |
| `CallerRunsPolicy` while assuming requests are never blocked | Tasks can run on the caller thread | Test under saturation and pick policy intentionally |
| Swallowing exceptions in a handler | Publication may be falsely marked complete | Record failure and use controlled retries |
| Retrying without idempotency | Duplicate invoices/emails created | Unique constraint, inbox, idempotency key |
| Relying on order between async listeners | Race conditions | State machine or outcome events |
| Passing JPA entities from the publisher thread | Lazy-loading and session errors | Immutable event DTOs and public query APIs |
| Unmanaged MDC/SecurityContext propagation | Missing traces or leaked context | Proper propagation and ThreadLocal cleanup |
| Treating `PublishedEvents` as proof that all handlers finished | Confuses publish with completion | Real integration tests with awaiting/registry checks |
| Re-running the place-order command when a listener fails | Creates unnecessary duplicate orders/events | Resubmit the incomplete publication |

## 16. Hands-on exercise

An application has `orders`, `billing`, and `notifications`. Requirements:

- The order must be saved successfully before the billing listener runs.
- Creating an invoice can take several seconds and occasionally hits database errors.
- The user receives `orderId` without waiting for invoicing to finish.
- Each order must produce only one valid invoice, even under retries.
- After an application restart, unfinished invoice publications must be recoverable.

Answer the following:

1. Is a synchronous `@EventListener` suitable for invoice creation in this scenario? Why?
2. Does `@Async @EventListener` automatically guarantee execution only after the `orders` transaction commits?
3. Compare `@Async @TransactionalEventListener(AFTER_COMMIT)` with `@ApplicationModuleListener` regarding transactions and executor selection.
4. What must be configured to improve recoverability if the JVM stops between order commit and invoice completion?
5. Why is a UNIQUE constraint on `orderId` still needed if the Event Publication Registry is already used?
6. When the executor queue is full, what behavior must be verified?
7. Which test verifies that an event was published, and which test verifies that invoicing completed?
8. If the confirmation email must be sent **only after the invoice is issued**, which event should the notification listener subscribe to?

<details>
<summary>Answer hints</summary>

1. Usually unsuitable because slow invoice creation and auxiliary failures can impact the order-placement flow.
2. No. `@Async` only changes how it runs; it does not wait for transaction commit.
3. Both can run post-commit and asynchronously; `@ApplicationModuleListener` also opens a new transaction via its composed configuration. With the explicit form, you can specify `@Async("orderEventExecutor")` and open a new transaction in the target service.
4. Use the Event Publication Registry with a durable backend along with a resubmission/recovery policy and appropriate monitoring; test crash/restart scenarios.
5. Because an event can be redelivered if the side effect succeeded before the publication was marked completed. The registry cannot prevent creating two invoices on its own.
6. The executor may reject the task or run it on the caller depending on policy; the publication must not be marked successful while unfinished, and alerting/recovery must exist.
7. `PublishedEvents` tests the publisher; an integration test that commits and waits on the side effect/registry tests handler completion.
8. Listen to `InvoiceIssued` published by `billing` once the invoice is actually issued, rather than relying on ordering between two `OrderPlaced` listeners.

</details>

## 17. Summary

- **Asynchronous** decouples listener execution timing from the publisher; it does not automatically create a well-timed transaction or guarantee durability.
- Clearly distinguish `@Async @EventListener` (**may run before commit**), `@TransactionalEventListener(AFTER_COMMIT)` (**waits for commit but is not async by default**), and `@ApplicationModuleListener` (**post-commit, async, new transaction**).
- Use public event DTOs to preserve module boundaries; listeners only mutate data and enforce rules owned by their own module.
- Async infrastructure requires an executor with bounded threads/queues, rejection policies, timeouts, and observability.
- An Event Publication Registry with persistence and recovery helps manage incomplete publications; listeners still require **idempotency and business uniqueness** because retries can redeliver events.
- Testing should cover commit/rollback, async completion, listener errors, crashes, restarts, overload, duplicate events, and ordering; distinguish **published** from **processing completed**.

**Official references:**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)
- [Spring Modulith — Application Modules and Boundaries](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Framework — Annotation-based Async Execution](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)

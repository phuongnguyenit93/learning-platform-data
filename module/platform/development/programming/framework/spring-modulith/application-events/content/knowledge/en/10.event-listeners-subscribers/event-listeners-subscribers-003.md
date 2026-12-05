# @ApplicationModuleListener in Spring Modulith

## 1. Why do we need a specialized listener for cross-module communication?

In a Spring Boot application built with a **modular monolith** architecture, multiple application modules run in the same process while owning distinct business responsibilities. For example, the `ordering` module manages orders; `notification` creates email-sending requests; `loyalty` calculates membership points. Once an order is paid successfully, `ordering` can publish an `OrderPaid` event so the remaining modules can decide how to react on their own.

A simple approach is calling `NotificationService` and `LoyaltyService` directly from `OrderingService`. However, `ordering` then has to know about services from other modules, easily introducing cross-dependencies and forcing payment processing to wait on secondary tasks. If notification handling fails, the question "should we roll back the payment transaction?" also becomes difficult to answer.

**`@ApplicationModuleListener`** is a **Spring Modulith** annotation for declaring an application event listener method suited to cross-module communication: **processing events after commit, asynchronously, and in a dedicated transaction**.

Within the `SPRING_MODULITH_APPLICATION_EVENTS` learning module, it is a key tool for protecting business boundaries, organizing publishers and listeners, coordinating post-commit reactions, and integrating with the Event Publication Registry, retries, idempotency, testing, and observability.

> Core idea: the publishing module announces a **business fact that has occurred**; listeners in receiving modules do their own work after the publisher's transaction completes successfully. A listener must not automatically be assumed to participate in the publisher's transaction.

## 2. Which mechanisms does `@ApplicationModuleListener` actually combine?

`@ApplicationModuleListener` lives in the `org.springframework.modulith.events` package. Semantically, this annotation combines capabilities that in plain Spring Framework can be expressed as:

```java
@Async
@TransactionalEventListener
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void on(OrderPaid event) {
    // Handle the event in the receiving module.
}
```

The annotations above describe **the equivalent semantics**, not a requirement to add those three annotations when already using `@ApplicationModuleListener`. The `@TransactionalEventListener` part uses the default `AFTER_COMMIT` phase; `@Async` enables asynchronous execution; `REQUIRES_NEW` requires a dedicated transaction for the listener's work.

| Property | Meaning for `@ApplicationModuleListener` | Practical consequence |
| --- | --- | --- |
| Transactional event listener | Reacts in the post-commit phase of the event-publishing transaction | If the publisher transaction rolls back, this listener does not process the event |
| Asynchronous listener | The listener is scheduled via the async infrastructure | The publisher does not wait for the listener to finish; completion order is not guaranteed by default |
| Dedicated transaction | Listener work joins a new transaction, independent of the publisher's committed transaction | A failing listener cannot automatically roll back the publisher's data |
| Spring application event | Receives event objects published by `ApplicationEventPublisher` inside the application | Does not automatically become Kafka/RabbitMQ or cross-process RPC |
| Modulith event infrastructure integration | Can integrate with the Event Publication Registry for transactional listeners | The registry must be configured and needs an appropriate recovery mechanism |

`@ApplicationModuleListener` is not a message broker, a distributed transaction coordinator, or an **exactly-once** processing guarantee. It is a convenient way to declare listeners aligned with module and transaction boundaries.

## 3. Comparison with other Spring listeners

Do not confuse these three choices:

| Annotation | Default execution behavior | When it fits |
| --- | --- | --- |
| `@EventListener` | With the default event multicaster, listener invocation is usually synchronous at publish time, even before commit | Simple reactions in the same call or reactions independent of commit |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT`; **not async by default**, and does not automatically open a new transaction for listener logic | When you want explicit control over phases like `BEFORE_COMMIT`, `AFTER_COMMIT`, or `AFTER_ROLLBACK` |
| `@ApplicationModuleListener` | Post-commit, asynchronous, dedicated-transaction listener per Spring Modulith conventions | Another module reacting to a committed business event |

Example when you need a listener that only records an outcome after rollback:

```java
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@TransactionalEventListener(phase = TransactionPhase.AFTER_ROLLBACK)
public void onFailedTransaction(PaymentAttempted event) {
    // Specific example of AFTER_ROLLBACK phase, not the behavior of
    // @ApplicationModuleListener.
}
```

This is just an example of a different phase. With `@ApplicationModuleListener`, the typical intent is to react **after the source transaction has committed**. If the business flow needs a result immediately in the same transaction to decide commit/rollback, calling a synchronous public API is usually clearer.

## 4. End-to-end example: paying an order and sending a notification

Suppose the application has three modules:

- `ordering` owns order state and publishes `OrderPaid` after recording a valid payment.
- `notification` receives `OrderPaid` and creates a receipt-sending request.
- `loyalty` receives the same event to award membership points under its own rules.

A default Spring Modulith package layout could look like:

```text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderPaid.java                   # Public event contract
│   └── internal/
│       ├── OrderPaymentService.java
│       └── OrderRepository.java
├── notification/
│   └── internal/
│       ├── PaidOrderNotificationListener.java
│       └── NotificationRequestRepository.java
└── loyalty/
    └── internal/
        ├── PaidOrderPointsListener.java
        └── LoyaltyPointsService.java
```

Under Spring Modulith's default module conventions, the `ordering`, `notification`, and `loyalty` packages are three direct child application modules under the application package. Consumers are allowed to depend on `ordering.OrderPaid` in the **public API**; they do not import `ordering.internal.OrderRepository`.

### 4.1. Event contract owned by the publishing module

```java
// com/example/shop/ordering/OrderPaid.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID customerId,
        Instant occurredAt) {

    public OrderPaid {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(customerId, "customerId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

`OrderPaid` is the fact that payment succeeded according to `ordering` rules; it does not carry commands like "send email" or "award 20 points". `eventId` identifies **a single occurrence** of the event, while `orderId` identifies the order. When the same event is redelivered, `eventId` must remain unchanged so consumers recognize it.

The contract must not contain JPA entities, repositories, Spring beans, or mutable internal objects. If a listener genuinely needs additional data, add meaningful fields or expose an appropriate public query API, avoiding breaking module boundaries.

### 4.2. Publisher persisting changes in a transaction

```java
// com/example/shop/ordering/internal/OrderPaymentService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderPaid;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderPaymentService(OrderRepository orders,
                        ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void recordSuccessfulPayment(UUID orderId) {
        PaymentRecording result = orders.markPaidIfEligible(orderId);

        if (result == PaymentRecording.ALREADY_PAID) {
            return; // Retrying the command does not emit a new OrderPaid.
        }
        if (result != PaymentRecording.CHANGED_TO_PAID) {
            throw new IllegalStateException("Order cannot be marked paid");
        }

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                orderId,
                orders.customerIdOf(orderId),
                Instant.now()));
    }
}
```

`OrderRepository` and `PaymentRecording` are illustrative internal types, omitting database persistence or payment gateway integration details. `markPaidIfEligible()` must perform a conditional, concurrency-safe state transition: only the transition that actually moves to `PAID` emits the event. Do not treat this method as a complete example of external payment verification.

The method is invoked through a Spring-managed bean so `@Transactional` actually takes effect. `publishEvent()` executes **inside the publisher's transaction**; calling it does not mean the transaction has already committed. A post-commit transactional listener only starts after that transaction completes successfully.

### 4.3. Listener in the `notification` module

```java
// com/example/shop/notification/internal/PaidOrderNotificationListener.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaidOrderNotificationListener {

    private final NotificationRequestRepository requests;

    PaidOrderNotificationListener(NotificationRequestRepository requests) {
        this.requests = requests;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        requests.schedulePaidReceiptOnce(event.orderId(), event.eventId());
    }
}
```

The listener is placed **in the receiving module**, annotated with `@Component` so Spring registers the bean, and the method takes the published event payload. Its job is only to create a receipt request in `notification` data, without modifying order tables or requiring `ordering` to know about this listener.

`schedulePaidReceiptOnce(...)` is a business operation that must be implemented with idempotency constraints on `orderId` and notification type. Because a listener may be re-invoked after a failure, do not write `requests.insert(...)` without duplicate protection.

### 4.4. Multiple listeners can receive the same event

The `loyalty` module can have its own listener:

```java
// com/example/shop/loyalty/internal/PaidOrderPointsListener.java
package com.example.shop.loyalty.internal;

import com.example.shop.ordering.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class PaidOrderPointsListener {

    private final LoyaltyPointsService points;

    PaidOrderPointsListener(LoyaltyPointsService points) {
        this.points = points;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        points.awardOnce(event.customerId(), event.orderId(), event.eventId());
    }
}
```

`LoyaltyPointsService` is an internal component to be implemented. A transient failure while awarding points must not be treated as a reason to automatically roll back a paid order. Each consumer is responsible for its own transactions, idempotency, and recovery.

## 5. Timeline: when do the publisher and listeners run?

```mermaid
sequenceDiagram
    autonumber
    actor C as Client
    participant O as ordering
    participant DB as Database
    participant N as notification
    participant L as loyalty
    C->>O: Confirm valid payment
    O->>DB: Update status to PAID (TX-A)
    O->>O: publishEvent(OrderPaid)
    O->>DB: Commit TX-A
    O-->>C: Complete payment recording step
    par notification listener
        O-->>N: OrderPaid (after commit)
        N->>DB: Save receipt request (TX-B)
    and loyalty listener
        O-->>L: OrderPaid (after commit)
        L->>DB: Award points once (TX-C)
    end
```

The diagram shows **causal relationships**; because listeners are asynchronous, there is **no universal guarantee** that the HTTP response always reaches the client before a listener starts. Both `notification` and `loyalty` wait for the publisher's transaction to commit, while their start and completion order depends on the async infrastructure.

If TX-B rolls back due to a `notification` database error, TX-A has still committed; the order remains `PAID`. TX-C can succeed independently. This produces **eventual consistency** across modules: at a given moment, an order may be paid while its receipt or reward points are not yet finalized.

Never treat "the publisher returned success" as proof that all listeners succeeded.

## 6. Conditions for the listener to actually execute

### 6.1. The publisher must publish inside an active transaction

`@ApplicationModuleListener` inherits the behavior of a transactional event listener; by default, if an event is published **outside a transaction**, transactional listeners are not triggered. With Spring's `@TransactionalEventListener`, that changes only when `fallbackExecution` is explicitly enabled.

Therefore, verify:

1. Does the publisher have an active transaction at the `publishEvent()` call?
2. Is `@Transactional` on a method managed by Spring AOP; avoid intra-bean self-invocation (*self-invocation*) where the proxy does not apply.
3. Does the publisher transaction avoid rolling back due to exceptions or other rollback rules?
4. Is the listener discovered and registered by Spring in the right application context?

Incorrect example:

```java
// Conceptual example: no transaction is opened.
void publishOutsideTransaction(OrderPaid event) {
    publisher.publishEvent(event);
    // @ApplicationModuleListener may not be invoked.
}
```

Avoid working around this by forcing the listener to run under a dummy transaction. If an event must be processed after commit, the publisher must have a real transaction boundary and tests verifying both commit and rollback.

### 6.2. Async infrastructure must be enabled and configured

`@ApplicationModuleListener` relies on Spring's async mechanism. The application needs asynchronous method execution infrastructure enabled via the corresponding configuration/auto-configuration. When configuring manually, you can use:

```java
// com/example/shop/config/AsyncConfiguration.java
package com.example.shop.config;

import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;

@Configuration
@EnableAsync
class AsyncConfiguration {}
```

This example shows how to enable Spring `@Async` processing when a project needs manual configuration. In a real application, check existing Spring Boot/Spring Modulith configuration before adding duplicate configuration. Also choose an executor suited to load, resource bounds, monitoring, and queue-full rejection policies.

**Do not assume** every async listener runs on an unbounded dedicated thread. Executor policies determine concurrency, queuing, and rejection under overload.

### 6.3. The listener transaction differs from the publisher transaction

With `REQUIRES_NEW` semantics, the listener performs local changes in its own transaction. Do not rely on the publisher's `EntityManager`, persistence context, or transaction resources still being open when the listener runs.

If an event carries a JPA entity or Hibernate lazy proxy, consumers may fail when accessing unmanaged data. Publish events with immutable payloads, IDs, and required facts; if information is missing, call the publishing module's public query API under a clear contract.

## 7. When to use it and when to choose another mechanism

| Need | Recommended choice | Reason |
| --- | --- | --- |
| Send a receipt after an order is paid | `@ApplicationModuleListener` | Post-commit reaction that can run independently |
| Award loyalty points after payment | `@ApplicationModuleListener`, with idempotency | Independent points transaction that can be retried |
| Check pricing to decide immediately whether to accept an order | Synchronous public API | Caller needs the result before deciding |
| Roll back together with the main operation | Synchronous call within a designed transaction boundary | Post-commit listeners do not share rollback with the publisher |
| Need behavior at `AFTER_ROLLBACK` or `BEFORE_COMMIT` | `@TransactionalEventListener` with appropriate phase | Explicit phase instead of post-commit shortcut |
| Send data to an independent service over the network | Appropriate integration event/messaging adapter | Internal application events do not automatically become broker messaging |
| Synchronize a read/state view asynchronously | Listener plus versioning/idempotency | Events can arrive late, duplicated, or out of order |

You do not need to replace **every** service call with an application event. Good module boundaries follow business responsibilities and transactional needs, and events are just one valid communication option among others.

## 8. How does the Event Publication Registry help listeners?

A real risk is that the publisher commits successfully, yet the process stops before a listener finishes or the listener throws an exception. Spring Modulith provides the **Event Publication Registry** to track event publications to transactional listeners when a storage mechanism is configured.

In a setup with two listeners `notification` and `loyalty`, the registry can track two publications for the same event:

```text
OrderPaid(eventId = E-100)
    |
    +-- notification.on(...)  --> publication P-1
    |
    +-- loyalty.on(...)       --> publication P-2

P-1: still incomplete because the listener failed
P-2: completed
```

**`eventId` in the payload** is the business ID assigned by the application for the event occurrence; **publication ID** is managed by the registry to track delivery to each listener. Do not assume these two IDs are the same.

```mermaid
flowchart TD
    A[Publisher writes business state and publishes event] --> B[Registry tracks publication]
    B --> C{Publisher commits?}
    C -->|No| D[Do not run AFTER_COMMIT listener]
    C -->|Yes| E[Listener executes asynchronously]
    E --> F{Listener completes?}
    F -->|Yes| G[Publication marked complete]
    F -->|No| H[Publication remains incomplete]
    H --> I[Inspect, retry, or resubmit per policy]
    I --> E
```

The diagram illustrates the **conceptual** lifecycle. For publication records to survive restarts, choose an appropriate storage module/adapter and configure a database. Specific discovery, reprocessing, automatic resubmission, APIs, or retry policies depend on the Spring Modulith version and application configuration.

**Simply adding `@ApplicationModuleListener` does not mean the system has infinite retries, an appropriate persistent store, or exactly-once guarantees.** Verify how the registry is enabled, how records are stored, when completion is marked, and how incomplete publications are operated.

### 8.1. How do listener errors affect publications?

A listener that returns normally is typically treated by the infrastructure as a successful execution. Therefore, writing the following is dangerous:

```java
@ApplicationModuleListener
public void on(OrderPaid event) {
    try {
        sendReceipt(event);
    } catch (Exception ex) {
        log.warn("Sending receipt failed", ex);
        // No exception thrown: infrastructure may mark the listener as succeeded.
    }
}
```

If sending a receipt is mandatory and no other recovery mechanism exists, **swallowing exceptions** can cause the publication to be marked complete even though the business work failed. Let unhandled technical errors propagate, or persist durable work state with its own continuation mechanism before returning success.

Conversely, failing a business eligibility check is a **domain outcome**, not necessarily a technical error that should be retried forever. Distinguish valid business rejections from exceptions caused by databases, networks, or broken contracts.

## 9. Safe retries require idempotent listeners

Even with a registry, a listener may reprocess an event whose side effect already succeeded. For instance, the listener wrote the email request to the database, then crashed before the publication was marked complete. On retry, a second email request could be created without business constraints.

**Idempotency** means applying the same effect multiple times does not alter the business outcome compared to applying it once.

Two layers of deduplication often need to work together:

| Layer | Example key | Purpose |
| --- | --- | --- |
| Event-level dedup | `(consumerName, eventId)` | Recognizes the same publication/event being reprocessed |
| Business invariant | `(orderId, notificationType)` | Prevents two events with different IDs from creating two receipts of the same type |

### 9.1. Example: recording a notification request once

With PostgreSQL, the `notification` module can store receipt requests:

```sql
CREATE TABLE notification_request (
    id UUID PRIMARY KEY,
    order_id UUID NOT NULL,
    kind VARCHAR(40) NOT NULL,
    source_event_id UUID NOT NULL,
    status VARCHAR(20) NOT NULL,
    UNIQUE (order_id, kind)
);
```

The repository can use an atomic insert operation:

```java
// com/example/shop/notification/internal/NotificationRequestRepository.java
package com.example.shop.notification.internal;

import java.util.UUID;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Repository;

@Repository
class NotificationRequestRepository {

    private final JdbcTemplate jdbc;

    NotificationRequestRepository(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    void schedulePaidReceiptOnce(UUID orderId, UUID eventId) {
        jdbc.update("""
                INSERT INTO notification_request
                    (id, order_id, kind, source_event_id, status)
                VALUES (?, ?, 'ORDER_PAID_RECEIPT', ?, 'PENDING')
                ON CONFLICT (order_id, kind) DO NOTHING
                """, UUID.randomUUID(), orderId, eventId);
    }
}
```

`ON CONFLICT` is PostgreSQL syntax; other databases need equivalent upsert or unique-constraint handling. Within `@ApplicationModuleListener`'s transaction, inserting the request is committed or rolled back as a single local unit of work. If the listener is called again, the unique constraint prevents creating a duplicate request.

Actual email sending should be handled by a separate job/worker reading `notification_request`, with retry policies, provider-side idempotency (if available), and reconciliation when delivery is uncertain. Saving the request does not itself guarantee **sending the email exactly once**.

### 9.2. Marking processed in the same transaction

In listeners handling complex business logic, an inbox table can be used:

```sql
CREATE TABLE consumed_event (
    consumer_name VARCHAR(100) NOT NULL,
    event_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
```

Updating the inbox and local business data must occur in **the same transaction**. If the inbox write succeeds and the business write fails in another transaction, retries may mistakenly treat the event as already processed. If the business write succeeds while the inbox does not persist, the event needs a business-level guard to prevent duplicate effects.

Do not replace the event's ID with a fresh UUID on each listener invocation; `event.eventId()` must be the stable ID emitted by the publisher. If a listener publishes **a new outcome event**, that new event has its own ID and can carry a `causationId` pointing back to the source event.

## 10. Asynchrony: ordering, load, and contextual data

### 10.1. Do not assume listeners run in publish order

With an asynchronous executor, processing order depends on worker count, queues, execution duration, and retry mechanisms. For example:

```text
T0: ordering publishes OrderPaid(orderId=O1, version=5).
T1: ordering publishes OrderCancelled(orderId=O1, version=6).
T2: consumer receives version 6 first.
T3: consumer receives version 5 later.
```

If a consumer uses events to build a current-state projection, enforce `incomingVersion > storedVersion`. If a consumer must audit all events, it cannot ignore a lower version merely because it arrived late; model processing according to actual responsibilities.

`@ApplicationModuleListener` does not by itself provide end-to-end total ordering across multiple events, listeners, or retries.

### 10.2. Avoid assuming thread-locals remain intact

An async listener may run on a different thread, so it does not automatically carry all `ThreadLocal` values, MDC, security context, or persistence context from the publisher. When business tracing is needed:

- Include `eventId`, `orderId`, `correlationId` in the payload or contract metadata.
- Use configured context propagation for tracing if spans/threads must be linked.
- Avoid relying on the original request's `SecurityContextHolder` inside deferred listeners.

Putting sensitive data such as access tokens, payment card details, or personal data into events just to avoid querying is risky. Pass only IDs and values with a clear business justification.

### 10.3. Slow tasks require a load policy

A listener calling an external API that takes several seconds ties up threads and prolongs publication completion. If event volume spikes, design a bounded executor and monitor backlog and processing time. For long tasks or multi-attempt retries, let the listener **persist durable work** and use another worker to process it rather than holding a transaction open during network calls.

Moving listeners to another thread only prevents blocking the publisher's path; it **does not eliminate overload, database contention, or the need for throttling**.

## 11. Avoiding circular dependencies between modules

Suppose `notification` imports `ordering.OrderPaid` to listen for the event. This is a dependency from the receiving module to the **public contract** of the publishing module.

```mermaid
flowchart LR
    N[notification] -->|uses OrderPaid| O[ordering]
    L[loyalty] -->|uses OrderPaid| O
```

This graph shows **Java type dependencies**, not runtime event flow direction. The `ordering` module does not import listeners in `notification` or `loyalty`, so it does not need to know how many consumers exist.

If `ordering` in turn imports an event residing in `notification` to receive feedback, a circular dependency can arise. When a workflow requires bidirectional feedback, consider coordinating via a separate module or redesigning contracts and business ownership to keep the dependency graph acyclic.

Spring Modulith helps verify boundaries via:

```java
// Example architecture test when the project has JUnit and Spring Modulith.
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void modulesRespectBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` detects circular dependencies and illegal access to internal module parts. Place public event types in the module's root package or an exposed named interface, avoiding forcing consumers to import `internal` packages.

## 12. How to test `@ApplicationModuleListener`?

Good tests distinguish **event published**, **source transaction committed**, **listener triggered**, and **final effect in the receiving module**. Verifying only that `publishEvent()` was called does not prove the remaining steps completed.

| Test level | What is tested | Outcome to prove |
| --- | --- | --- |
| Architecture | `ApplicationModules.verify()` | Listeners do not expose internal dependencies or create module cycles |
| Publisher | Save valid order and publish `OrderPaid` | Event is published only on a genuine state transition |
| Commit | Publisher transaction commits | Post-commit listener processes the event |
| Rollback | Force an error rolling back publisher transaction | `@ApplicationModuleListener` does not execute |
| Multiple listeners | Both `notification` and `loyalty` listen to `OrderPaid` | Each module applies its own side effect once |
| Listener error | Consumer repository fails transiently | Publisher state remains committed; incomplete publication is tracked with an appropriate registry |
| Retry/replay | Same event processed again | Notification requests or points are not duplicated |
| Async | Wait on business condition, do not guess timing | Test is deterministic with a reasonable timeout |

### 12.1. Testing modules with Spring Modulith

Spring Modulith provides `@ApplicationModuleTest` to bootstrap an application-module test context; event scenario helpers such as `Scenario` or `PublishedEvents` help assert published events and processing outcomes depending on library version.

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.test.ApplicationModuleTest;

@ApplicationModuleTest
class OrderingModuleTests {

    @Test
    void publishesOrderPaidForFirstSuccessfulTransition() {
        // Arrange: order in an eligible state.
        // Act: record successful payment via the public API.
        // Assert: order is PAID and OrderPaid exists with the expected orderId.
        // Repeat the same command: no new event is published.
    }
}
```

This is an **exercise skeleton**, not yet a runnable test because fixtures, business beans, and assertions are omitted. When writing real tests, choose the testing APIs available in your Spring Modulith version.

### 12.2. Be careful with `@Transactional` on tests

A test annotated with `@Transactional` typically rolls back when finished. If an event is published inside that test transaction, `AFTER_COMMIT` listeners will **not be invoked**. Do not alter production code just to make tests pass in this situation.

To test post-commit behavior, let the business service open and commit a real transaction, or use test transaction utilities to explicitly complete the transaction before waiting on listener conditions. Tests must mirror the exact commit boundaries used in production.

### 12.3. Waiting for asynchronous outcomes

Avoid:

```java
Thread.sleep(500);
assertThat(notificationCount()).isEqualTo(1);
```

CI machines run at varying speeds; fixed sleeps do not prove event processing finished. Use a conditional wait utility with a timeout (such as Spring Modulith's scenario test tools or an await condition in integration tests):

```text
Trigger publisher commit
    → wait until notification_request table has the expected row
    → assert orderId, notification type, and uniqueness
    → fail with a clear timeout if the listener does not finish
```

Also test rollback and exception cases to verify listeners do not fire arbitrarily when the publisher's transaction is invalid.

## 13. Observing listeners in production

Because publisher and consumer operate decoupled in time, an HTTP success response is not enough to know the entire workflow finished. Measure and log:

| Information | Meaning |
| --- | --- |
| `eventId`, `eventType`, `orderId`, `correlationId` | Correlates steps of the same event and workflow |
| Target listener/module | Identifies which consumer is processing |
| Time from event to listener | Post-commit latency and backlog status |
| Incomplete publication count | Identifies errors or work awaiting recovery |
| Retry count and terminal errors | Distinguishes transient failures from persistent incidents |
| Duplicate receipt requests prevented | Tracks idempotency effectiveness |
| Orders already `PAID` without a notification request | Detects stalled business workflows |

Example consumer log with sensitive data stripped:

```json
{
  "module": "notification",
  "listener": "PaidOrderNotificationListener",
  "eventType": "OrderPaid",
  "eventId": "e738149f-87e0-4b4f-8c94-3aee696d616a",
  "orderId": "d05f3607-004a-43d0-93f4-7d41be785d34",
  "result": "REQUEST_SCHEDULED"
}
```

Logs can be combined with Spring Boot Actuator, Micrometer/Tracing, or other observability tools when configured. Do not assume Spring Modulith automatically emits all of these fields and metrics. Avoid logging payment details or personal payload data unless genuinely required.

## 14. Common mistakes when using `@ApplicationModuleListener`

| Design mistake | Consequence | Fix |
| --- | --- | --- |
| Publishing outside a transaction while expecting post-commit listener execution | Listener may never be triggered | Establish a real transaction boundary in the publisher |
| Treating `@ApplicationModuleListener` as a synchronous listener | Caller does not receive consumer errors/results as expected | Model asynchronous processing states |
| Expecting the listener to roll back an already-committed publisher transaction | Source data is already persisted and cannot be rolled back | Retry or design explicit compensation |
| Putting mutable JPA entities in the payload | Persistence coupling, lazy-loading and replay errors | Keep events immutable with IDs or essential data |
| Swallowing exceptions and returning normally | Publication may be marked processed despite business failure | Propagate error or persist durable work with separate recovery |
| Skipping a persistent registry adapter while expecting crash recovery | Missing publication tracking data | Configure persistence and test stop/restart |
| Treating the registry as an exactly-once guarantee | Consumers process duplicates on replay | Deduplicate by event and business keys |
| Awarding points without a per-order unique constraint | Retries may award points multiple times | `awardOnce(orderId)` with transaction protection |
| Using `Thread.sleep()` to verify async behavior | Flaky tests | Wait on conditions/events with timeouts |
| Listener importing `internal` classes of the publishing module | Breaks boundaries, increases coupling | Use public events/APIs and verify architecture |
| Assuming all events keep the same order | Projections may be overwritten with stale state | Use versions, state checks, and out-of-order rules |
| Unbounded or unmonitored executor | Thread exhaustion, rising latency | Bound the executor and monitor backlog |

## 15. Practice exercise

**Scenario:** an application has `ordering`, `notification`, and `loyalty` modules. When an order is marked `PAID`, `ordering` publishes `OrderPaid`. `notification` creates a receipt-sending request; `loyalty` awards points for that order. The two downstream modules must complete independently without rolling back the payment transaction.

**Tasks:**

1. Create record `OrderPaid(eventId, orderId, customerId, occurredAt)` in `ordering`'s public API.
2. Write a service handling the `UNPAID → PAID` transition with `@Transactional` and `publishEvent()`; do not emit a new event when the same operation is retried after succeeding.
3. Create `@ApplicationModuleListener` listeners in `notification.internal` and `loyalty.internal`, each updating only its own module's data.
4. Verify listeners are registered and async infrastructure works properly under your Spring Boot/Spring Modulith setup.
5. Use unique keys on `(orderId, notificationType)` and `orderId` in points-awarding logic to prevent duplicate effects.
6. Test publisher commit: eventually there is exactly one receipt request and one points award; use an event/condition waiter with a timeout.
7. Test publisher rollback: neither post-commit listener runs.
8. Force the `notification` repository to fail once; observe the incomplete publication in a persistent registry and test replay using the mechanism supported by your version.
9. Re-run with the same event ID: receipt request count and loyalty points remain unchanged.
10. Run `ApplicationModules.of(ShopApplication.class).verify()` to catch invalid cross-module dependencies.

**Self-assessment questions:**

- Why can a default synchronous `@EventListener` observe uncommitted data, whereas `@ApplicationModuleListener` reacts after commit?
- Why cannot the listener's transaction roll back a publisher transaction that has already succeeded?
- Why can a single `OrderPaid` have two independent publications in the Event Publication Registry?
- If sending an email succeeds but marking the publication complete fails, what operation guard is needed for safe retries?
- Why can a test annotated with `@Transactional` and rolled back cause post-commit listeners never to execute?

**Completion criteria:** explain the meaning of the constituent annotations; implement the publisher and two `@ApplicationModuleListener` handlers respecting boundaries, post-commit execution, async execution, and dedicated transactions; distinguish business state from publication state; demonstrate idempotency, retries, and commit/rollback testing.

## 16. Key takeaways

**`@ApplicationModuleListener`** is Spring Modulith's way to simplify listening to application events **after the publisher transaction commits**, running **asynchronously** and inside a **dedicated transaction**. This annotation is ideal when a receiving module executes its own work in response to a business event while keeping module boundaries clean. For reliable use, publishers must emit events inside valid transactions; listeners must avoid depending on internal publisher data, surface errors transparently, support idempotency, and be tested against real commits and rollbacks. The Event Publication Registry can track incomplete publications when configured appropriately, while retries, observability, and protecting business effects remain essential application responsibilities.

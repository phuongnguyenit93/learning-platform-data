# Publishing Events

## 1. Where does event publication fit in the publication lifecycle?

In a **modular monolith**, modules run together inside a single Spring Boot application while maintaining distinct business responsibilities. The `orders` module handles orders; `inventory` manages stock; `notifications` sends alerts; `reporting` builds reports. When an order is confirmed, other modules need to know **the event occurred** so they can perform their work.

Instead of having `orders` sequentially call services in every receiving module, it can **publish** an *application event*, such as `OrderConfirmed`. Interested modules declare their own listeners:

~~~mermaid
flowchart LR
    API["HTTP / Application service"] --> O["orders<br/>Confirm order"]
    O --> P["ApplicationEventPublisher<br/>publishEvent(OrderConfirmed)"]
    P --> N["notifications<br/>Send notification"]
    P --> R["reporting<br/>Update reports"]
    P --> L["loyalty<br/>Award points"]
~~~

**Publishing an event** is the action by which the source module **announces a business fact** through Spring's application event mechanism. Calling `publishEvent(...)` only initiates event distribution according to the configured mechanism; it **does not mean** source data has committed, every listener has finished processing, or the event has been durably persisted.

In the **SPRING_MODULITH_APPLICATION_EVENTS** module, event publication should be understood from two perspectives:

- **Architecture:** the publishing module only knows the event contract it exposes; it does not need to import listeners or services from receiving modules.
- **Technical lifecycle:** the event is created, passed to Spring's dispatcher, optionally recorded in the Event Publication Registry, waits for transaction commit, is delivered to listeners, and is marked completed or retained for recovery.

After this lesson, you can write your own publisher, explain exactly what happens on commit and rollback, choose the right listener type, and verify that events are delivered reliably when the application encounters failures.

## 2. An event is a fact that has happened, not a command

Before calling `publishEvent`, the source module must decide **which events are worth publishing**:

| Message type | Example | Meaning |
| --- | --- | --- |
| Domain/application event | `OrderConfirmed` | The order **has been confirmed** |
| Command | `ConfirmOrder` | Please perform order confirmation |
| Query | `FindOrderSummary` | Please return the current order information |

If `orders` needs the inventory system to answer **whether enough stock is available** before accepting an order, it usually needs a query or command API with an explicit result. If the order is already confirmed and sending an email is merely a side effect, `OrderConfirmed` is the right fit.

A well-designed event typically has these characteristics:

1. **Past-tense name:** `OrderConfirmed`, `PaymentCaptured`, `StockReserved`.
2. **Essential, immutable data:** entity ID, timestamp, core information for consumers; do not pass managed JPA entities or internal repositories.
3. **Exposed at the module boundary:** consumers only import the event type from the publishing module's allowed API.
4. **Identifiers for tracing:** `eventId` identifies the logical event; `correlationId` links events belonging to the same workflow when needed.
5. **Published only when business state actually transitions:** do not publish `OrderConfirmed` again when a confirmation command simply returns "already confirmed," unless the business contract specifies a different event.

Example of an immutable event in Java 17+:

~~~java
// com/example/shop/orders/OrderConfirmed.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID correlationId,
        UUID orderId,
        Instant occurredAt
) {
    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(correlationId, "correlationId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
~~~

`OrderConfirmed` does not hold an `OrderEntity` or Hibernate session state. The `notifications` module can use the event even after the source transaction has ended. `eventId` should remain unchanged if the **same event** is replayed; a new valid confirmation emits a new event with a new ID.

## 3. ApplicationEventPublisher in Spring

Spring Framework provides the `org.springframework.context.ApplicationEventPublisher` interface. This is the core API Spring Modulith builds on to organize inter-module communication:

~~~java
import org.springframework.context.ApplicationEventPublisher;

// Inside a Spring bean:
publisher.publishEvent(new OrderConfirmed(
        eventId, correlationId, orderId, occurredAt));
~~~

You do not need to extend `ApplicationEvent` for a record-based event. Spring supports publishing plain objects (POJO events). When published, Spring forwards the event to matching listeners via the configured `ApplicationEventMulticaster`.

By common default, `@EventListener` listeners execute **synchronously** on the publisher's thread. Therefore:

~~~java
publisher.publishEvent(event);
// By this point, synchronous @EventListener handlers have typically run.
// However, AFTER_COMMIT/async listeners may NOT have run yet.
~~~

**Do not assume `publishEvent` always returns immediately and never throws an exception.** A synchronous `@EventListener` can throw an exception right during the publish call; if the operation is inside a transaction, the error may cause the source transaction to roll back. When an `ApplicationEventMulticaster` is customized to dispatch asynchronously, delivery behavior differs from the default; check the actual configuration.

**Also do not assume `publishEvent` sends a message to Kafka or RabbitMQ.** Basic Spring application events run only within the same application. Sending events to external processes requires separate externalization or message broker integration.

## 4. Implementing a publisher in the module that owns the business logic

Suppose `orders` owns the order confirmation state. Confirmation runs inside a transaction and publishes the event after business logic transitions state in the persistence context:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderConfirmed.java             # Public event
│   └── internal/
│       ├── OrderEntity.java
│       ├── OrderRepository.java
│       └── OrderService.java           # Event publisher
├── notifications/
│   └── internal/
│       └── ConfirmationListener.java   # Consumer
└── reporting/
    └── internal/
        └── OrderProjectionListener.java
~~~

~~~java
// com/example/shop/orders/internal/OrderService.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher publisher,
                        Clock clock) {
        this.orders = orders;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId, UUID correlationId) {
        OrderEntity order = orders.findById(orderId).orElseThrow();

        if (order.isConfirmed()) {
            return; // Do not create a new event when there is no state transition.
        }

        order.confirm(); // Enforce orders business rules.

        publisher.publishEvent(new OrderConfirmed(
                UUID.randomUUID(),
                correlationId,
                order.getId(),
                Instant.now(clock)));
    }
}
~~~

`OrderRepository`, `OrderEntity`, and `Clock` are illustrative components that must be implemented or configured in the application. If two confirmation requests arrive concurrently, checking `isConfirmed()` is **not enough** to prevent race conditions: you need optimistic locking, database locks, or appropriate state constraints.

The publish call sits inside a Spring-managed transaction:

1. `orders` loads and validates the order.
2. `orders` updates the entity's state.
3. `orders` publishes `OrderConfirmed` describing that state transition.
4. The source transaction **commits or rolls back** when the method completes.

**Note:** Spring only applies transactions when calls pass through the appropriate proxy/transaction mechanism. Calling a `@Transactional` method directly from another method within the same bean (*self-invocation*) may fail to activate the intended transaction. In that case, default `AFTER_COMMIT` listeners may not receive the event because no transaction is active.

Do not use `publishEvent(...)` to "command" another module to directly modify state owned by `orders`. The source module must enforce its own business invariants before emitting the event.

## 5. Timeline: publish, commit, dispatch, completion

A common mistake is treating publish as synonymous with "delivered and fully processed." In reality, the lifecycle spans multiple milestones:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as orders
    participant S as Spring Events
    participant DB as Database
    participant R as Publication Registry
    participant N as notifications
    C->>O: confirm(orderId)
    O->>DB: Update order status (transaction A)
    O->>S: publishEvent(OrderConfirmed)
    S->>R: Register publication per listener (A)
    Note over O,R: At publish time, transaction A has not committed yet
    O->>DB: COMMIT A
    DB-->>S: After successful commit
    S-->>N: Deliver event to AFTER_COMMIT listener
    N->>DB: Persist processing (transaction B)
    N-->>R: Processing succeeds / record completion
~~~

This diagram is a **conceptual model** when a persistent registry and after-commit listeners are configured. The exact callback mechanics, publication storage, and completion recording depend on the Spring Modulith version, registry backend, and configuration. Without a suitable registry, the "register publication" step does not imply a durable record exists.

| Point in time | What is certain | What is not yet certain |
| --- | --- | --- |
| `new OrderConfirmed(...)` created | Event object exists in memory | Event has not been published |
| `publishEvent(event)` called | Spring begins dispatching per configuration; sync listeners may run | Source data may not commit; after-commit listeners may not run |
| Transaction A commits | Source module's state is committed | Async listeners may still be queued |
| Listener receives event after commit | Consumer is invoked with the event payload | Consumer's side effect may not succeed |
| Listener finishes | Publication can be marked completed | External side effects are not guaranteed once-only without idempotency |
| Listener fails | Observability and a recovery path are needed | Do not assume infinite automatic retries |

**"Successful event delivery"** must be defined per goal: the publisher called `publishEvent`, source data committed, the listener received it, or the business effect completed. Each level is distinct.

## 6. Synchronous vs. after-commit are choices with different consequences

### 6.1. Synchronous listener: `@EventListener`

~~~java
import com.example.shop.orders.OrderConfirmed;
import org.springframework.context.event.EventListener;
import org.springframework.stereotype.Component;

@Component
class SynchronousAuditListener {
    @EventListener
    void on(OrderConfirmed event) {
        // Typically runs immediately when the publisher calls publishEvent(...).
        // May execute inside the source transaction.
    }
}
~~~

By default, an exception from a synchronous listener propagates back to the publisher. If the listener performs an external side effect such as sending an email right now, and the source transaction later rolls back, the email may have already been sent **for an uncommitted order**. That is why work that only makes sense after business completion should generally not run in a synchronous listener inside the source transaction.

Synchronous listeners still have legitimate uses: checks or reactions that **must run within the current invocation**, with transaction semantics and error handling deliberately designed. Do not make every secondary task a synchronous listener merely out of convenience.

### 6.2. Transaction-bound listener: `@TransactionalEventListener`

~~~java
import com.example.shop.orders.OrderConfirmed;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class AfterCommitAuditListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderConfirmed event) {
        // Runs only after the source transaction has committed successfully.
    }
}
~~~

The default value of `phase` is also `AFTER_COMMIT`. When the source transaction rolls back, an `AFTER_COMMIT` listener **does not** run. When published outside a transaction, `@TransactionalEventListener` is skipped by default unless `fallbackExecution = true` is set.

**`AFTER_COMMIT` does not imply a new writable transaction.** The source transaction has completed, yet resources may still be bound during the callback; write operations need a new transaction if they must commit independently. Furthermore, `@TransactionalEventListener` by itself **does not make a listener asynchronous**.

### 6.3. Spring Modulith: `@ApplicationModuleListener`

~~~java
// com/example/shop/notifications/internal/ConfirmationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ConfirmationListener {
    private final NotificationService notifications;

    ConfirmationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    void on(OrderConfirmed event) {
        notifications.sendConfirmationOnce(event.orderId());
    }
}
~~~

Spring Modulith provides `@ApplicationModuleListener` as a combination of **after-commit**, **asynchronous** execution, and a **new transaction** (`REQUIRES_NEW`). You must enable and configure async support appropriately for the application (such as `@EnableAsync`, an executor, and queue bounds), along with the required Spring Modulith dependencies.

With this design, `orders` does not need to know about `notifications`. After the order commits, the receiving module manages its own notification delivery state. If sending fails, the order remains committed. Handling errors reliably requires a registry and an appropriate recovery strategy.

| Listener type | Typical execution point | Can errors roll back source? | Starts a new transaction? |
| --- | --- | --- | --- |
| `@EventListener` | Immediately on publish (synchronous by default) | Yes, if in the same transaction and exception propagates | No |
| `@TransactionalEventListener` | After commit by default | No, because source has already committed | No |
| `@ApplicationModuleListener` | After commit, asynchronous | No | Yes, via `REQUIRES_NEW` |

## 7. Rollback: event published, but business operation failed

Consider:

~~~java
@Transactional
public void confirmThenFail(UUID orderId, UUID correlationId) {
    confirmWithinSameTransaction(orderId, correlationId);
    throw new IllegalStateException("Unable to complete operation");
}
~~~

Suppose `confirmWithinSameTransaction(...)` updates the order and publishes the event inside the **active transaction**:

- The event may already have been **dispatched to synchronous `@EventListener` handlers**, because they run at publish time.
- Database changes roll back when the exception causes the transaction to roll back.
- `@TransactionalEventListener(AFTER_COMMIT)` and `@ApplicationModuleListener` handlers will **not execute for the after-commit phase**.
- With a properly configured Event Publication Registry written in the same transaction, this transaction's publication records also roll back, leaving no committed publication to recover.

Therefore, do not treat `publishEvent` as confirmation that "the order was successfully placed." With synchronous listeners, avoid non-rollbackable external side effects or design an alternative consistency mechanism.

Another case: a publisher method is invoked **outside a transaction**. Spring can still deliver events to regular `@EventListener` handlers, but after-commit listeners do not run by default. If business rules require consistency between source data changes and publication, ensure the transaction sits on the **application service** that owns the update.

## 8. When does the Event Publication Registry step in?

A system using only plain Spring application events has no durable guarantee that a listener will finish after the source commits. For example, the order transaction commits, then the JVM crashes before an asynchronous listener can run. In-memory events can be lost.

Spring Modulith's **Event Publication Registry** addresses a key part of this gap:

1. **Publication registration:** when an event is published, the registry records publications for matching transactional listeners. With a properly configured transaction-aware/durable implementation, registration participates in the **source transaction**.
2. **Source commit:** business changes and publication records commit consistently; if the transaction rolls back, they roll back together.
3. **After-commit dispatch:** listeners are invoked after commit according to their declared type/phase.
4. **Completion:** when a listener succeeds, the registry records the publication as completed per the implementation's completion mechanism and configuration.
5. **Incomplete / failed:** if a listener fails or the application stops, publication records remain available for inspection and resubmission/recovery via the configured mechanism.

A key prerequisite is **using an actually suitable registry backend**, such as a JDBC- or JPA-based implementation with configured database, schema, and transactions. Simply adding `@ApplicationModuleListener` **does not automatically create a durable event store**.

The registry tracks event delivery to listeners; it is not necessarily an **event store** retaining every event for event sourcing, nor does it replace long-term business auditing if required.

**Do not assume infinite automatic retries.** Depending on the Spring Modulith version and configuration, the application may need to enable resubmission on restart, invoke management recovery APIs, or build an operational job. You must monitor incomplete publications and establish a procedure for permanent data errors.

## 9. Failures at each stage and how to respond

| Stage | Failure example | Consequence | Mitigation |
| --- | --- | --- | --- |
| Before publish | Invalid order validation | `OrderConfirmed` must not be created | Return business error; do not emit a fact that never happened |
| During publish in transaction | Synchronous listener throws exception | May cause source transaction rollback | Evaluate if listener must be synchronous; handle exceptions properly |
| Before commit | Database rejects write, deadlock, constraint | Transaction rolls back | Do not run after-commit logic for uncommitted state |
| After commit, before dispatch | JVM crashes | Source data committed, listener never ran | Durable registry + publication recovery |
| During listener execution | Email/API call times out | Source remains committed; listener may remain incomplete | Controlled retries and idempotency |
| After side effect, before completion | Email sent, JVM crashes | Recovery may reprocess the same event | Deduplication or downstream idempotency key |
| Reading old events back | Payload fails to deserialize | Publication exists but cannot be processed | Schema/version compatibility strategy |

**Exactly-once external side effects do not come from the registry alone.** For example, the email is sent successfully, then the process crashes before the publication is marked completed. Upon recovery, the same event may be redelivered. The listener must detect duplicate processing, and if the downstream partner supports an idempotency key, pass a stable key.

Idempotency keys depend on business semantics:

- When an order should receive only one confirmation email: `(orderId, notificationType)`.
- When each event may trigger one independent side effect: `(eventId, consumerName)`.
- When one reward is granted per order: unique constraint on `(orderId, rewardType)`.

Do not use `correlationId` as a global deduplication key across all events: multiple valid events can share the same correlation ID.

## 10. Do not emit an event twice just because a listener failed to complete

Suppose the source confirmed an order, emitted `OrderConfirmed(E1)`, and the transaction committed. The email listener fails. If an operator **calls the order confirmation method again** to "retry the event," two problems arise:

1. The call might not emit an event because the order is already confirmed; the listener still remains unrecovered.
2. If the code is buggy and emits a new `OrderConfirmed(E2)`, the new event can create another publication, send a duplicate email, and corrupt business history.

The proper approach separates the two actions:

**Repeating a business operation** (`confirmOrder`) is a new command or retried command, which must check command idempotency and order state.

**Replaying a publication of an already-occurred event** (`OrderConfirmed(E1)`) recovers delivery for an incomplete listener. It must preserve the semantics and ID of the original event, using the registry or a designed recovery mechanism.

A valid new command that triggers a **new business occurrence** can generate a new event ID. However, a delivery failure for an old event **does not mean** the old business action happened a second time.

## 11. Testing publisher, transaction, and delivery

Multiple layers of testing are required because a test verifying only that `publishEvent` was called does not prove reliable delivery.

### 11.1. Unit test: publisher emits the expected event

Below is a unit test example using JUnit 5, Mockito, and AssertJ, assuming `OrderRepository` and `OrderEntity` are defined in the module:

~~~java
package com.example.shop.orders.internal;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.*;

import com.example.shop.orders.OrderConfirmed;
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneOffset;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.mockito.ArgumentCaptor;
import org.springframework.context.ApplicationEventPublisher;

class OrderServiceTest {

    @Test
    void publishesOrderConfirmedWithExpectedIds() {
        OrderRepository orders = mock(OrderRepository.class);
        OrderEntity order = mock(OrderEntity.class);
        ApplicationEventPublisher publisher =
                mock(ApplicationEventPublisher.class);
        Clock clock = Clock.fixed(
                Instant.parse("2026-01-10T08:30:00Z"), ZoneOffset.UTC);

        UUID orderId = UUID.randomUUID();
        UUID correlationId = UUID.randomUUID();
        when(orders.findById(orderId))
                .thenReturn(java.util.Optional.of(order));
        when(order.isConfirmed()).thenReturn(false);
        when(order.getId()).thenReturn(orderId);

        new OrderService(orders, publisher, clock)
                .confirm(orderId, correlationId);

        ArgumentCaptor<OrderConfirmed> captured =
                ArgumentCaptor.forClass(OrderConfirmed.class);
        verify(publisher).publishEvent(captured.capture());
        verify(order).confirm();

        OrderConfirmed event = captured.getValue();
        assertThat(event.orderId()).isEqualTo(orderId);
        assertThat(event.correlationId()).isEqualTo(correlationId);
        assertThat(event.eventId()).isNotNull();
        assertThat(event.occurredAt())
                .isEqualTo(Instant.parse("2026-01-10T08:30:00Z"));
    }
}
~~~

A unit test invokes the service object directly and **does not activate Spring's transaction proxy**; it only verifies that the publisher code emits the event under the intended business conditions. Another test should cover the `order.isConfirmed() == true` branch to confirm no new event is emitted when state does not change.

### 11.2. Integration test: process only after commit

With Spring Boot tests and a compatible test database, verify:

1. **Successful commit:** create an order, call `OrderService.confirm(...)` through the Spring bean so a transaction opens and commits; wait for the async listener with a timeout, then assert the receiver's state.
2. **Source rollback:** after publishing inside a transaction, throw an exception to force rollback; verify the `AFTER_COMMIT` listener produces no side effects.
3. **No transaction:** publish a test event outside a transaction and verify default transactional listeners do not run, whereas synchronous `@EventListener` handlers can run.
4. **Listener failure:** intentionally throw an exception in the listener; verify the incomplete publication in the active registry backend.
5. **Recovery:** trigger the configured recovery/resubmission path and verify the listener can reprocess **the same event**.
6. **Idempotency:** induce a failure after the side effect and retry; verify the business outcome is not duplicated.

Do not annotate the entire test with `@Transactional` if the test transaction rolls back by default and you need to verify `AFTER_COMMIT`: after-commit listeners may never fire. Structure the test so the source transaction genuinely commits, and use timeout-based waiting rather than asserting immediately after `publishEvent(...)` when listeners are asynchronous.

### 11.3. Verifying module boundaries

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundaryTest {
    @Test
    void moduleDependenciesAreValid() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` catches invalid module dependencies recognized by Spring Modulith, but **it does not replace** testing transactions, delivery, or direct SQL access to another module's data.

## 12. Observing the event publication lifecycle in production

A reliable system must be able to observe **which milestones have occurred and which are pending**. You can track:

| Metric/log | Meaning | Action when abnormal |
| --- | --- | --- |
| Events published by type | Rate of business event emission | Review publisher or request volume |
| Incomplete publications | Which listeners lack completion | Inspect errors and recovery workflow |
| Oldest publication age | How long an event has been waiting | Investigate failing listener or backed-up queue |
| Listener processing rate/latency | Whether consumers are fast or slow | Check executor, database, external dependencies |
| Resubmissions and failure counts | Repeated retry trends | Separate transient errors from permanent data bugs |
| IDs in logs | Link original event to processing and retries | Look up by `eventId`, `correlationId`, `orderId` |

Example logging at the publisher:

~~~java
log.info("Publishing OrderConfirmed eventId={} correlationId={} orderId={}",
        event.eventId(), event.correlationId(), event.orderId());
publisher.publishEvent(event);
~~~

Logging at this point only proves **publication has started**. Never interpret this log line as "committed and all listeners succeeded." Record completion logs or metrics at the listener or registry as appropriate.

With async listeners, `MDC` or `ThreadLocal` from the original HTTP thread is not guaranteed to propagate automatically. If you need end-to-end tracing across retries and restarts, store `correlationId` in the event and rebuild the log context in the listener. Avoid using high-cardinality event/correlation UUIDs as metric tags; keep detailed IDs in logs and traces.

## 13. Hands-on exercise: publishing a reliable event

Create two modules `orders` and `notifications` within the same Spring Boot application. `orders` exposes `confirm(orderId, correlationId)`, confirming only valid orders; `notifications` sends alerts after commit.

Exercise requirements:

1. Create a public `OrderConfirmed` record with `eventId`, `orderId`, `correlationId`, and `occurredAt`.
2. Inject `ApplicationEventPublisher` into an internal service of `orders`; call `publishEvent(...)` **once** after a valid state transition, inside the service's transaction.
3. Write an `@ApplicationModuleListener` in `notifications`; manage notification data and sending state internally without importing `OrderRepository`.
4. Configure a durable Event Publication Registry backend matching the application's persistence layer; verify how to inspect incomplete publications and trigger recovery for your Spring Modulith version.
5. Make the listener fail once, verify the order remains committed and the publication is still tracked; then run recovery.
6. Use an idempotency key to handle the scenario where the listener sends successfully but the publication has not yet been marked completed.
7. Write tests for three paths: successful commit, source rollback, and publication replay. Verify module structure with `ApplicationModules.verify()`.

**Self-assessment questions:**

- After `publishEvent(...)`, under what condition has `@EventListener` already run while `@ApplicationModuleListener` has not?
- When the source transaction rolls back, what is the state of `AFTER_COMMIT` listeners and the publication record if the registry writes within the same transaction?
- If the JVM crashes after commit but before dispatch, what mechanism reveals that the listener has not completed?
- If the email was sent but recording completion failed, is simply retrying the publication enough to avoid sending a second email?
- Why should you not call `confirmOrder` again to fix a listener failure?

## 14. Key takeaways

**Publishing an event** via `ApplicationEventPublisher.publishEvent(...)` is the act of **announcing a business fact** to Spring's application event mechanism; it **is not a guarantee of commit, durable delivery, or completed processing**. Event creation, publishing, publication registration, commit, listener execution, completion recording, and recovery must all be distinguished when designing.

In Spring Modulith, combine events in the public API, transactions placed in the module owning the business logic, after-commit `@ApplicationModuleListener` handlers, a **durably backed Event Publication Registry**, idempotency, and publication monitoring to keep modules loosely coupled while preserving a recovery path on failure. Each listener remains responsible for its own business side effects; a successful publish is only **one step** of a reliable event publication lifecycle.

**Official references:**

- [Spring Framework — Application Events](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html#context-functionality-events)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)

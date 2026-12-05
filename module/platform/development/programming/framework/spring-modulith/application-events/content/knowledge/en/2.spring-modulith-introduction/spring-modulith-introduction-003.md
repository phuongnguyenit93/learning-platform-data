# Events in a Modular Monolith

## 1. Why Does a Modular Monolith Need Events?

A **modular monolith** is an application deployed as a single cohesive runtime unit, yet its source code and business rules are divided into **modules with clear boundaries**. For instance, an e-commerce system may consist of `orders`, `inventory`, `payments`, and `notifications`. These modules share a JVM process, but each module must manage the data and behavior belonging to its own responsibility.

Suppose that when an order is confirmed, the system needs to update a report and send an email. Direct calls are easy to write at first:

~~~java
@Transactional
public void confirmOrder(UUID orderId) {
    orderRepository.confirm(orderId);
    notificationService.sendConfirmation(orderId);
    reportingService.recordConfirmedOrder(orderId);
}
~~~

If `notificationService` and `reportingService` live in other modules, `orders` has to know about and depend on each of those services. Whenever a new feature is added (loyalty points, behavior analytics), the `orders` code has to be modified again. Direct calls also make the processing flow longer, make it harder to isolate a module for testing, and easily introduce dependency cycles.

**Application events** solve the need to announce that **a business event has occurred**. The event-publishing module does not need to list the receiving modules; interested modules register their own listeners:

~~~mermaid
flowchart LR
    C["Order confirmation request"] --> O["orders<br/>Confirm and save order"]
    O --> E(["OrderConfirmed"])
    E --> N["notifications<br/>Send confirmation"]
    E --> R["reporting<br/>Update report"]
    E --> L["loyalty<br/>Award points"]
~~~

Here, `orders` simply states a business fact: "The order has been confirmed." How emails are sent, reports are updated, or points are awarded belongs to the event-consuming modules. Spring Modulith organizes this communication style on top of **Spring Application Events** and adds reliable event delivery capabilities.

After this lesson, you should be able to:

- Identify when inter-module communication should use events and when it requires direct calls.
- Design a public, stable event that does not leak internal details of the source module.
- Distinguish the execution timing of `@EventListener`, `@TransactionalEventListener`, and `@ApplicationModuleListener`.
- Understand why asynchronous processing requires additional tracking, retry, and duplicate-prevention mechanisms.

## 2. An Event Is Not Synonymous with an Asynchronous Function Call

A **command** expresses an intent asking the receiver to perform an action (for example, `ReserveStock`); an **event** describes a fact that has already happened (for example, `OrderConfirmed`). The two concepts differ in their communication contract:

| Aspect | Direct Service Call | Publishing an Application Event |
| --- | --- | --- |
| Meaning | Requests a specific action | Announces that an event has occurred |
| Receiver | Caller explicitly knows the receiver's API | Publisher does not need to know how many listeners exist |
| Return value | Can receive a result or error immediately | Not used as a synchronous result-returning API |
| Dependency | Usually depends directly on the target service/module | Depends on the public event type and delivery mechanism |
| Consistency | Can share the same call/transaction | Depends on listener type; can be eventually consistent |

An event **does not automatically** mean asynchronous: Spring's `ApplicationEventPublisher.publishEvent(...)` normally dispatches the event synchronously to `@EventListener` methods on the current thread. Nor is an event automatically a message on Kafka/RabbitMQ; when using only Spring application events, listeners run **within the same application**, not in a remote service.

**Use direct calls** when the source feature strictly needs an immediate result to decide whether to complete the business operation, such as verifying sufficient payment credit before accepting an order. **Consider events** when other parts react to a completed business outcome, such as issuing notifications, updating read tables, or recording metrics.

Do not turn every cross-module call into an event: a multi-step event chain replacing an operation that needs an immediate response makes error flows hard to follow and consistency difficult to guarantee.

## 3. Designing Events as Inter-Module Contracts

A good event should be:

1. **Named in the past tense:** `OrderConfirmed`, `PaymentCaptured`, `StockReserved`. Avoid imperative command-style names like `SendConfirmationEmail` if it is genuinely a business event.
2. **Minimal and immutable data:** pass IDs along with the values listeners truly need; do not pass managed JPA entities, repositories, or Spring beans.
3. **Part of the publishing module's public API:** other modules may only import allowed event types. With Spring Modulith, place the type in the module root/API package or an explicitly exposed *named interface*, avoiding imports into internal packages.
4. **Semantically stable:** renaming fields, removing fields, or changing event semantics affects all consumers; consider versioning if the contract is persisted durably or externalized to outside systems.

Example using a Java `record` (Java 17+):

~~~java
// com.example.shop.orders.OrderConfirmed
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderConfirmed(
        UUID orderId,
        Instant occurredAt
) {}
~~~

`OrderConfirmed` carries simple data and does not contain `OrderEntity`. As a result, other modules are decoupled from `orders`' ORM mappings and persistence lifecycle. In applications requiring detailed auditing, tracing, or idempotency, you can add `eventId`/`correlationId`; only add them with a clear purpose and keep the contract stable.

## 4. Example: `orders` Publishes an Event, `notifications` Listens

Suppose each top-level package directory corresponds to an application module:

~~~text
com.example.shop
├── ShopApplication.java
├── orders/
│   ├── OrderConfirmed.java       # Event in module API
│   ├── OrderService.java         # Order confirmation business logic
│   └── internal/                # Non-public repository/entity
└── notifications/
    ├── ConfirmationListener.java
    └── internal/                # Notification storage/sending business logic
~~~

The source module updates the order state and publishes the event within a transaction:

~~~java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderService(OrderRepository orders,
                        ApplicationEventPublisher events,
                        Clock clock) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirm(UUID orderId) {
        Order order = orders.findById(orderId).orElseThrow();
        order.confirm(); // Validate business rules and transition state
        events.publishEvent(new OrderConfirmed(
                order.getId(), Instant.now(clock)));
    }
}
~~~

`OrderRepository` and `Order` represent types internal to `orders`; the illustrative code assumes beans/repositories and `Clock` are configured. With JPA, entity changes are tracked and flushed/committed by the current transaction. **Calling `publishEvent` does not mean the database has committed**: depending on the listener type, consumption can occur immediately or wait for commit.

The `notifications` module only needs to know the `OrderConfirmed` type:

~~~java
package com.example.shop.notifications;

import com.example.shop.orders.OrderConfirmed;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class ConfirmationListener {
    private final NotificationService notifications;

    public ConfirmationListener(NotificationService notifications) {
        this.notifications = notifications;
    }

    @ApplicationModuleListener
    public void on(OrderConfirmed event) {
        notifications.sendConfirmationOnce(event.orderId());
    }
}
~~~

The `sendConfirmationOnce` method here is an **illustrative business contract** that must be implemented with an appropriate deduplication mechanism; Spring Modulith does not prevent sending the same email twice on its own. Internal types of `notifications` do not need to be exposed to `orders`.

Key structural outcome: `notifications` can depend on **`orders`' event API**, while `orders` does not need a reverse dependency on `notifications`. Avoid placing events in an internal package only to share them by arbitrarily opening up access.

## 5. When Does an Event Run Relative to the Transaction?

When a listener executes determines whether a failed request rolls back the order:

| Listener Type | Typical Timing and Execution Flow | Transaction and Failure Impact |
| --- | --- | --- |
| `@EventListener` | Immediately at publish time, synchronous by default | If running in the source transaction, an exception can propagate and roll back the source transaction. |
| `@TransactionalEventListener` | Default `AFTER_COMMIT`, after the source transaction commits successfully | Does not participate in the already-committed source transaction; does not automatically start a new transaction for the listener. |
| `@ApplicationModuleListener` | Post-commit transactional listener, asynchronous (`@Async`) | Runs in a new transaction (`REQUIRES_NEW`); failure cannot roll back the already-committed source transaction. |

Example when only post-commit execution is needed:

~~~java
@Component
class AuditListener {
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void on(OrderConfirmed event) {
        // Read the committed order state, or trigger a side task
    }
}
~~~

Common pitfalls:

- By default, `@TransactionalEventListener` **does not process** events published outside an active transaction (unless `fallbackExecution = true` is configured).
- `AFTER_COMMIT` does not mean "automatically has a new write transaction." When a listener needs to update the database, use an appropriate independent transaction; this is one reason to use `@ApplicationModuleListener`.
- `@ApplicationModuleListener` is an annotation provided by **Spring Modulith**, combining `@Async`, `@TransactionalEventListener`, and `@Transactional(propagation = REQUIRES_NEW)`. To execute asynchronously as expected, async support must be enabled/configured (`@EnableAsync` if not already enabled by application configuration) along with a suitable executor.
- When processing asynchronously, the completion order across multiple listeners is not guaranteed. Consumer code must not assume another listener has already finished.

Timeline diagram with `@ApplicationModuleListener`:

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders
    participant DB as Database
    participant Events as Spring Events
    participant Notifications as notifications
    Client->>Orders: confirm(orderId)
    Orders->>DB: Modify order in transaction A
    Orders->>Events: publish(OrderConfirmed)
    Orders->>DB: COMMIT A
    DB-->>Events: Commit succeeded
    Events-->>Notifications: Deliver event after commit
    Notifications->>DB: Transaction B (REQUIRES_NEW)
    Notifications->>DB: COMMIT B
~~~

If transaction A rolls back, the `AFTER_COMMIT` listener does not run. If transaction B or notification delivery fails, the confirmed order remains intact; a recovery mechanism is needed on the receiving side.

## 6. Reliability: Post-Commit Processing Can Still Lose Events

Simply combining `@Async` and `@TransactionalEventListener` does not guarantee successful event delivery. For example, the database might commit, and then the JVM crashes abruptly before the listener task runs. Or the listener encounters a network error while sending an email. In-memory events do not automatically become a durable queue.

Spring Modulith's **Event Publication Registry** records event publications intended for tracked transactional listeners:

1. When `orders` publishes an event within a transaction, the registry writes **one publication record per matching listener** in the same source transaction.
2. If the source transaction rolls back, both the order changes and the corresponding publications roll back.
3. After commit, the listener processes the event. The registry marks completion upon successful execution according to the mechanism of the version/configuration in use.
4. If processing fails or the process stops, incomplete/failed publications are retained so the system can monitor and **actively recover or resubmit** them.

For durable storage, the application must configure an appropriate registry implementation (such as a JDBC/JPA starter) alongside a supported database/transaction setup. Spring Modulith does not create durable storage merely because `@ApplicationModuleListener` is present in the project. Resubmission must be configured, enabled, or operated according to the version in use; **do not assume failures are automatically retried indefinitely**.

The registry reduces the risk of losing publications, yet **does not provide an exactly-once guarantee for external side effects**. An email might be sent successfully right before the application records listener completion; upon recovery, the listener may be invoked again. Therefore:

- **Idempotency:** for database side effects, enforce a unique key such as `(order_id, notification_type)` or store processed `eventId` values, checking and updating within an appropriate transaction.
- **External side effects:** supply an idempotency key to downstream services if supported, or manage dispatch state (outbox/dispatch record) alongside controlled retries.
- **Observability:** monitor unprocessed publications, failure counts, latency, and error causes; establish an incident recovery procedure.
- **Separate business errors:** distinguish transient retryable errors (network, timeout) from data errors that cannot recover via retries.

If communication with **services in other processes** is needed, you must add a message broker integration or suitable externalization. Application events in a modular monolith primarily serve **internal module** boundaries.

## 7. Common Design Mistakes

**Putting JPA entities into events.** Listeners can accidentally access lazy relationships outside the transaction or become coupled to the publisher's private structure. Publish independent IDs/value objects and load required data via valid APIs.

**Publishing an event to request a mandatory response.** For example, `orders` must wait to see whether stock is sufficient before confirming, yet publishes `CheckStock` expecting an immediate answer. That is a command/query requiring a synchronous contract or an explicitly designed long-running stateful workflow.

**Assuming publish means commit.** Synchronous listeners can run inside the still-open transaction, see uncommitted data, and throw exceptions that roll back the source transaction.

**Assuming after-commit listeners are never lost.** Without a durable publication registry or equivalent mechanism, a failure between commit and execution can still lose the task.

**Designing non-idempotent listeners.** Retries, restarts, or duplicate processing can result in sending emails, charging money, or awarding points multiple times.

**Hiding dependencies behind generic event names.** Names like `SomethingChanged` or `ProcessThisEvent` fail to reflect business facts; later consumers have to guess the meaning from the payload.

## 8. How to Test Inter-Module Communication

Testing should be split into three levels because each answers a different question:

| Level | What to Verify | Example |
| --- | --- | --- |
| Publisher unit test | Valid order confirmation publishes the expected `OrderConfirmed` with the matching ID | Mock `ApplicationEventPublisher` and assert the event |
| Module integration test | Listener receives event after commit, updates receiver data, does not run on rollback | Create an order in a test DB and await async result with a timeout |
| Failure and recovery test | Publications are persisted durably; failed listeners can be resubmitted; side effects are not duplicated | Induce a transient failure, trigger recovery, and verify the idempotency key |

Spring Modulith includes a module structure verification tool:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleArchitectureTest {
    @Test
    void modulesRespectTheirBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
~~~

`verify()` detects invalid module dependencies (such as dependency cycles or internal package access under Modulith rules). It **does not replace** testing events, transactions, retries, or idempotency. For asynchronous listeners, avoid asserting immediately after publishing: verify results using a bounded-timeout wait mechanism, and structure test transactions so the commit actually happens before awaiting `AFTER_COMMIT` listeners.

## 9. Practice Exercise: Add a `loyalty` Module Without Modifying `orders`

Create a `loyalty` module with a listener for `OrderConfirmed`. Each validly confirmed order awards 10 points **exactly once**, even if the same event is delivered twice.

1. Keep `OrderConfirmed` in `orders`' API and do not inject `LoyaltyService` into `OrderService`.
2. Use `@ApplicationModuleListener` to update points in `loyalty`'s transaction.
3. Design a table/log with a unique constraint on `orderId` for point awarding; perform checks and writes inside a concurrency-safe transaction.
4. Test successful order confirmation, pre-commit order rollback, event redelivery, and inducing a one-time listener failure followed by recovery.
5. Run the module boundary test and explain why `orders` does not need to know `loyalty` exists.

**Self-check:** If email delivery fails after an order has committed, should the order be rolled back? What happens if an event is processed twice? For secondary notification tasks, post-commit communication and idempotency are usually far better suited than coupling order placement to email delivery.

## 10. Key Takeaways to Apply

In Spring Modulith, events are **contracts expressing business facts between modules**, allowing the source module to stay focused on its responsibilities while letting other modules react independently. Spring Application Events provide the publish/subscribe mechanism; `@ApplicationModuleListener` provides an asynchronous post-commit pattern in a separate transaction; and the Event Publication Registry supports tracking and recovering event delivery. Design quality still depends on module boundaries, clear event semantics, consistency strategies, and duplicate-handling resilience in each consumer.

**Further reading (official documentation):**

- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Verifying Application Module Structure](https://docs.spring.io/spring-modulith/reference/verification.html)
- [Spring Framework — Task Execution and Scheduling (`@Async`)](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)

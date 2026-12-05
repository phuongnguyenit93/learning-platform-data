# Events After Commit in Spring Modulith

In a Spring Modulith application, a module may emit an `OrderPlaced` event right as it processes an order. However, if the transaction saving the order **has not yet committed**, should receiving modules be allowed to generate invoices, send emails, call webhooks, or update external systems right away?

The answer depends on **processing timing**. If a side effect executes before the source transaction finishes, it can announce an order that is later rolled back. Therefore, many cross-module tasks must execute **after the source transaction commits successfully**. Spring supports this mechanism via `@TransactionalEventListener`; Spring Modulith provides `@ApplicationModuleListener` to organize inter-module reactions with post-commit, asynchronous, and separate-transaction semantics.

This lesson belongs to the **Transactions and Events** chapter of `SPRING_MODULITH_APPLICATION_EVENTS`. It clarifies the boundary between **publishing an event** and **committing data**, compares listeners, provides Java code, analyzes lifecycles, handles errors, covers the Event Publication Registry, retries, idempotency, testing, and observability for reliable event delivery.

> **Core principle:** *Publishing inside a transaction* does not mean the event is committed; *handling after commit* does not mean the listener succeeded; and *running after commit* does not automatically bring a new transaction or crash durability.

## 1. Why Must We Wait for Commit?

Consider an order placement use case:

1. The customer invokes `PlaceOrder`.
2. The `orders` module validates and saves the `Order` aggregate in a transaction.
3. The module emits `OrderPlaced`.
4. The database begins or completes the commit operation.
5. The `billing` module creates an invoice; `notifications` sends a confirmation.

If step 5 happens **before step 4**, the system may generate an invoice or send an email for an uncommitted order. Typical failure scenarios include:

- The source transaction rolls back due to a database constraint or an exception occurring after publish.
- The listener sends the email successfully, yet saving the order in the database fails.
- A listener reads `Order` in a separate transaction before commit and **cannot find the data**, because the change is not yet visible under the isolation level.
- A listener error fails the main use case even though sending notifications is not a business prerequisite for placing an order.
- An asynchronous retry re-executes a side effect that already happened earlier.

A **post-commit** listener is invoked only once the source transaction has committed, avoiding reactions to non-durable facts. However, if that listener runs and fails, the committed order still exists: **eventual consistency** can arise across modules and must be explicitly operated.

### Illustrated with Two Timelines

```mermaid
sequenceDiagram
    actor U as User
    participant O as orders
    participant DB as Database
    participant E as Event Dispatcher
    participant N as notifications

    U->>O: PlaceOrder
    O->>DB: Write Order in transaction
    O->>E: publishEvent(OrderPlaced)
    E->>N: Synchronous @EventListener
    N->>N: Send email
    O->>DB: ROLLBACK
    Note over DB,N: Email was sent yet the order does not exist!
```

```mermaid
sequenceDiagram
    actor U as User
    participant O as orders
    participant DB as Database
    participant E as Event Dispatcher
    participant N as notifications

    U->>O: PlaceOrder
    O->>DB: Write Order in transaction
    O->>E: publishEvent(OrderPlaced)
    O->>DB: COMMIT
    E-->>N: AFTER_COMMIT listener
    N->>N: Send notification for persisted order
```

These two diagrams illustrate logical relationships without prescribing HTTP response timing or ordering among asynchronous listeners. The post-commit flow separates order persistence from auxiliary side effects.

## 2. Distinguishing Publishing Time from Processing Time

A single event passes through distinct milestones:

| Milestone | Meaning | What is guaranteed? |
| --- | --- | --- |
| **Event created** | Source module constructs the `OrderPlaced` object | Does not prove transaction commit |
| **`publishEvent(...)` called** | Application event enters Spring's dispatch mechanism | Synchronous listeners may run immediately; does not commit on its own |
| **Transaction committed** | Database confirms source business changes | Data is durable under database guarantees |
| **After-commit callback** | Listener registered for `AFTER_COMMIT` is triggered | Source event was emitted inside a committed transaction |
| **Listener finished** | Receiving module processed per its contract | Does not mean every other listener has finished |
| **Publication completed** | Registry infrastructure marks the corresponding listener complete | Does not prove external side effects can never repeat |

Keep firmly in mind:

- **Publishing is not committing.** In Spring, `ApplicationEventPublisher` does not open or commit transactions for events.
- **Committing is not listener processing.** Callbacks may run later, especially when asynchronous.
- **One listener completing is not the entire system completing.** Other subscribers may still be processing or failing.

This model explains why Spring Modulith uses application events to decouple modules while still requiring the Event Publication Registry, recovery, and idempotency for critical tasks.

## 3. Designing Module Boundaries and Public Events

Suppose we have these modules:

```text
com.example.shop
├── ShopApplication.java
├── orders
│   ├── Orders.java
│   ├── PlaceOrder.java
│   ├── OrderPlaced.java
│   └── internal
│       ├── Order.java
│       ├── OrderRepository.java
│       └── DefaultOrders.java
├── billing
│   └── internal
│       ├── IssueInvoiceOnOrderPlaced.java
│       └── InvoiceService.java
└── notifications
    └── internal
        └── OrderConfirmationListener.java
```

Under Spring Modulith's default layout, packages directly beneath the application root package form application modules. `orders` owns order state and the authority to publish `OrderPlaced`. `billing` owns invoices; `notifications` owns notification delivery. Receiving modules import the **public event** from `orders`, not repositories or entities under `orders.internal`.

Example public event:

```java
// com.example.shop.orders.OrderPlaced.java
package com.example.shop.orders;

import java.time.Instant;
import java.util.UUID;

public record OrderPlaced(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The event is immutable, carrying an event ID and an order ID, without mutable JPA entities or an `EntityManager`. This matters because after commit, the publisher's persistence context is no longer a reliable context for independent processing.

### Commands and Events Do Not Share the Same Role

- `PlaceOrder` is a **command**: a request to create an order, which can be rejected.
- `OrderPlaced` is an **event**: an announcement of the fact that an order was validly recorded.
- `IssueInvoice` (if needed) is a command targeting `billing`; `InvoiceIssued` is a fact confirmed by `billing` itself after issuing the invoice.

When an operation is a mandatory condition for returning "order placed successfully," do not automatically push it into asynchronous post-commit processing and return success prematurely. Design a flow with an immediate outcome, a pending state, or appropriate orchestration.

## 4. Publisher Emitting an Event Inside a Transaction

Public API of `orders`:

```java
// com.example.shop.orders.PlaceOrder.java
package com.example.shop.orders;

import java.util.UUID;

public record PlaceOrder(UUID customerId, String sku, int quantity) {
    public PlaceOrder {
        if (customerId == null || sku == null ||
            sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
    }
}
```

```java
// com.example.shop.orders.Orders.java
package com.example.shop.orders;

import java.util.UUID;

public interface Orders {
    UUID place(PlaceOrder command);
}
```

Implementation and publishing point:

```java
// com.example.shop.orders.internal.DefaultOrders.java
package com.example.shop.orders.internal;

import com.example.shop.orders.OrderPlaced;
import com.example.shop.orders.Orders;
import com.example.shop.orders.PlaceOrder;
import java.time.Clock;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class DefaultOrders implements Orders {

    private final OrderRepository repository;
    private final ApplicationEventPublisher publisher;
    private final Clock clock;

    DefaultOrders(
            OrderRepository repository,
            ApplicationEventPublisher publisher,
            Clock clock) {
        this.repository = repository;
        this.publisher = publisher;
        this.clock = clock;
    }

    @Override
    @Transactional
    public UUID place(PlaceOrder command) {
        // Hypothetical domain model; enforce invariants here.
        Order order = Order.place(
                command.customerId(),
                command.sku(),
                command.quantity()
        );

        repository.save(order);

        publisher.publishEvent(new OrderPlaced(
                UUID.randomUUID(),
                order.id(),
                Instant.now(clock)
        ));

        return order.id();
    }
}
```

`Order`, `OrderRepository`, and the `Clock` bean are example components that must be implemented/configured in a real application. `DefaultOrders` merely illustrates the exact publish point inside the use case and is not a complete project.

**Note:** the `publishEvent` call is **inside the `@Transactional` method**. In most Spring configurations using transaction proxies, commit happens after the method returns. Therefore, even though `repository.save(order)` has been called, the database can still roll back.

Constructing `OrderPlaced` before commit is completely normal when listeners use the `AFTER_COMMIT` phase. Do not "fix" it by invoking an external side effect directly in the publisher, because there is no way to automatically roll back an email or webhook if the database transaction fails.

## 5. Comparing Synchronous, Transactional, and Module Listeners

| Listener type | Default execution timing | Async? | Listener-side transaction |
| --- | --- | --- | --- |
| `@EventListener` | At publish time | No by default | May run on publisher's thread and transaction |
| `@Async @EventListener` | Scheduled at publish; worker may run before commit | Yes when async is enabled | Does not inherit source thread's transaction |
| `@TransactionalEventListener` | `AFTER_COMMIT` | No by default | Does not automatically open a new write transaction |
| `@Async @TransactionalEventListener` | After commit, via executor | Yes | Needs explicit transaction setup if handler writes |
| `@ApplicationModuleListener` | After commit, asynchronous | Yes | New transaction via Spring Modulith's combined mechanism |

Key points:

1. Synchronous `@EventListener` can increase latency or throw directly inside the source transaction.
2. `@Async` does not add an **after-commit** constraint.
3. `@TransactionalEventListener` defaults to `AFTER_COMMIT`, yet **does not enable async automatically**.
4. `@ApplicationModuleListener` is a convenient choice for inter-module reactions, combining a transactional listener, async execution, and `REQUIRES_NEW` per Spring Modulith semantics.
5. No annotation automatically creates business idempotency or guarantees that a non-database side effect occurs strictly once.

## 6. Using `@TransactionalEventListener(AFTER_COMMIT)`

Example where `notifications` processes only after the order commits:

```java
// com.example.shop.notifications.internal.OrderConfirmationListener.java
package com.example.shop.notifications.internal;

import com.example.shop.orders.OrderPlaced;
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
class OrderConfirmationListener {

    private final NotificationTasks notifications;

    OrderConfirmationListener(NotificationTasks notifications) {
        this.notifications = notifications;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notifications.enqueueOnce(event.eventId(), event.orderId());
    }
}
```

Here `NotificationTasks` is an internal service implemented by `notifications`. One way to open a separate transaction to persist the notification queue/status:

```java
// com.example.shop.notifications.internal.NotificationTasks.java
package com.example.shop.notifications.internal;

import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Propagation;
import org.springframework.transaction.annotation.Transactional;

@Service
class NotificationTasks {

    private final NotificationRepository notifications;

    NotificationTasks(NotificationRepository notifications) {
        this.notifications = notifications;
    }

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void enqueueOnce(UUID eventId, UUID orderId) {
        if (notifications.existsByEventId(eventId)) {
            return;
        }
        notifications.save(new NotificationJob(eventId, orderId));
        // Persistence needs UNIQUE(event_id) to guard against race conditions.
    }
}
```

`NotificationRepository` and `NotificationJob` are hypothetical components to be implemented. The crucial detail is that the listener calls **another service bean** whose method has `@Transactional(REQUIRES_NEW)` so a new transaction is genuinely opened through the Spring proxy.

### Why Is a New Transaction Still Needed After Commit?

Spring Framework notes that during the post-commit phase, previous transaction resources (such as connections or the persistence context) may still remain bound to the thread while callbacks run, even though that transaction has already completed. If a listener writes using those stale resources, the work may **not commit as you expect**.

Therefore:

- Reading committed source data through an appropriate API may work cleanly.
- When you need to **write data**, explicitly open a new transaction—typically `REQUIRES_NEW` via a Spring-managed bean.
- Avoid putting only default `@Transactional` and assuming it will commit independently.
- If using `@Async` or `@ApplicationModuleListener`, verify that a transaction genuinely opens and finishes properly on the worker.

**Do not place `REQUIRES_NEW` on a method in the same class and call it via `this.enqueueOnce(...)` expecting the Spring AOP proxy to work**. Self-invocation bypasses `@Transactional` advice under default proxy mode.

## 7. `@ApplicationModuleListener`: Cross-Module Reaction Pattern

With Spring Modulith, `@ApplicationModuleListener` is designed for post-commit reactions in another module, executing asynchronously in a new transaction.

```java
// com.example.shop.billing.internal.IssueInvoiceOnOrderPlaced.java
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

In this example, the listener lives in `billing` and imports only the public event `orders.OrderPlaced`. `InvoiceService` is an internal service of `billing`, responsible for checking whether an invoice already exists or whether business rules allow issuing one.

Benefits:

- The order-placement transaction is not prolonged by invoice creation.
- The listener triggers once the order data has committed.
- `billing` gets its own transaction to enforce invoice invariants.
- The publisher does not depend on `billing`'s implementation.
- If the listener fails, the publication can be tracked/recovered when the Event Publication Registry has suitable storage.

**Limitation:** because the listener runs separately, invoice creation may finish after the HTTP response. The source transaction cannot roll back automatically to compensate for a late invoice failure. If business rules require "invoice issued before confirming the order," change the contract or build a workflow with a pending state rather than treating `@ApplicationModuleListener` as a pre-response completion guarantee.

### Avoid Registering Two Handlers for the Same Side Effect

The `@TransactionalEventListener` and `@ApplicationModuleListener` examples are **two alternative implementations**. Do not enable both at once if both create an invoice or send the same email, unless you have an explicit reason and idempotency protecting against duplicate execution.

## 8. Phase Semantics: How `AFTER_COMMIT` Differs from Other Phases

`@TransactionalEventListener` supports these standard phases:

| Phase | When it fires | Use case |
| --- | --- | --- |
| `BEFORE_COMMIT` | Before the active transaction commits | Work tightly bound to the transaction, intentional internal checks/preparation |
| `AFTER_COMMIT` | After the transaction commits successfully | Consequences valid only once source data has committed |
| `AFTER_ROLLBACK` | After the transaction rolls back | Failure observation or cleanup that does not assert "succeeded" |
| `AFTER_COMPLETION` | After the transaction finishes, whether commit or rollback | Cleanup/metrics caring only that the transaction ended |

When designing `OrderPlaced`, use `AFTER_COMMIT` only for subscribers asserting that the order was saved successfully.

Example declaring the phase explicitly:

```java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
void onOrderPlaced(OrderPlaced event) {
    // Handle post-commit consequences of the committed order.
}
```

Conversely, if you want cleanup on rollback, an `AFTER_ROLLBACK` listener must be named and implemented to match its meaning—never treat `OrderPlaced` there as a business success.

### Does `@TransactionalEventListener` Default to `AFTER_COMMIT`?

Yes. Writing `phase = TransactionPhase.AFTER_COMMIT` explicitly signals intent to readers. However, **this annotation does not automatically make execution async**, nor does it persist completion status to a durable store unless the application configures the required event publication modules.

## 9. Publishing Outside a Transaction: `fallbackExecution` and Blind Spots

By default, a `@TransactionalEventListener` participates in the transaction lifecycle only when **an active transaction exists at publish time**. If an event is published outside a transaction, the listener **is not invoked** by default.

```java
// Example publishing outside a transaction:
publisher.publishEvent(new OrderPlaced(
        UUID.randomUUID(),
        orderId,
        Instant.now()
));
// Default @TransactionalEventListener does not run without a TX.
```

You can enable:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT,
    fallbackExecution = true
)
void on(OrderPlaced event) {
    // With a TX: waits for phase; without a TX: may run fallback.
}
```

Yet `fallbackExecution = true` **does not turn a non-transactional publish into a real commit**. It merely allows the listener to run when no transaction exists. For events asserting a durable data change, it is usually better to **fix the publisher so it has a real transaction** rather than enabling fallback to mask the mistake.

### Why Might a Transaction Not Be Active Despite Writing `@Transactional`?

- The transactional method was called from the same bean via `this.method()`, bypassing the proxy.
- The bean was instantiated outside Spring, so the annotation was never applied.
- The transaction manager does not match the data resource in use.
- Code switched to an async thread before calling the transactional method.
- The use case has multiple proxy layers or misconfigured transaction settings.

These situations must be verified with integration tests and transaction-state logging rather than assumed from the annotation's presence in source code.

## 10. Important Side Effects After Commit Can Still Fail

A post-commit listener cannot automatically make an already committed transaction "revert to its previous state."

Example:

```text
10:00:00  orders: Order O-42 committed
10:00:01  billing: begins creating Invoice for O-42
10:00:02  billing: database timeout
10:00:03  notifications: confirmation email sent
10:02:00  billing: publication still pending, preparing recovery
10:02:10  billing: retry succeeds, Invoice created
```

In the interval, order and invoice data are temporarily inconsistent. This is not a source transaction failure, but **cross-module processing latency**.

Appropriate business modeling:

- `orders` exposes accurate order status: placed/confirmed.
- `billing` independently manages invoicing.
- If the UI needs to know "has an invoice been issued yet?", it queries status or consumes an `InvoiceIssued` result event.
- If invoicing is critical, configure recovery and alerts for overdue publications.
- Never re-invoke `PlaceOrder` to force re-emitting the event: that could create a duplicate order or a brand-new event.

## 11. Event Publication Registry: Tracking Post-Commit Event Delivery

Spring Modulith provides the **Event Publication Registry** to track delivery of application events to transactional event listeners. With appropriate persistence implementations, the registry records incomplete publications, marks them complete when listeners succeed, and identifies publications needing recovery.

One event can have multiple target listeners. Tracking completion therefore operates **per publication/target**, not via a single global flag for the event:

| Event | Target listener | Logical status |
| --- | --- | --- |
| `OrderPlaced(E-01)` | `billing.IssueInvoiceOnOrderPlaced` | INCOMPLETE |
| `OrderPlaced(E-01)` | `notifications.OrderConfirmationListener` | COMPLETED |
| `OrderPlaced(E-02)` | `billing.IssueInvoiceOnOrderPlaced` | COMPLETED |

The table above shows logical status only; exact registry schemas and states depend on the Spring Modulith version and storage backend (e.g., JDBC, JPA, MongoDB).

### Flow Pattern with the Registry

```mermaid
sequenceDiagram
    participant O as orders
    participant DB as Database
    participant R as Event Publication Registry
    participant B as billing listener
    O->>DB: Save Order in transaction
    O->>R: Register publication via integration mechanism
    O->>DB: Commit
    R-->>B: Deliver OrderPlaced after commit
    alt Handler completes
        B->>DB: Create Invoice in own transaction
        B-->>R: Record completion
    else Handler fails
        B--xR: Not completed
        Note over R,B: Publication awaits recovery/resubmission
    end
```

This is a **conceptual** diagram. How publication persistence coordinates with the source transaction depends on the Spring Modulith modules, version, and persistence configuration. To ensure publications are not lost on crash, configure and test the transaction and storage properly; **do not merely attach an annotation** and assume total durability is solved.

### What Does the Registry Solve—and Not Solve?

The registry helps:

- Know which publications were dispatched to transactional listeners.
- Track incomplete publications.
- Support resubmission/recovery within version capabilities and operational policies.
- Isolate failures in listening modules from the publishing module.

The registry does **not** automatically guarantee:

- That every synchronous `@EventListener` also gets a durable publication record.
- That listeners automatically retry endlessly with your desired backoff schedule.
- That sending emails or calling external APIs happens strictly once.
- That a message reached Kafka/RabbitMQ merely via in-process `publishEvent`.
- That an event emitted outside a transaction gets the same transaction/registry guarantees as one published inside a source transaction.

### Crash Windows Still Require Attention

If the order transaction commits and the JVM stops right before the listener starts, durable publications give the system a basis for recovery. If the listener executes its side effect and the JVM stops **before marking completion**, resubmission may re-invoke the listener. Hence publication reliability and consumer idempotency **must go hand in hand**.

## 12. Retries, Resubmission, and Receiving-Module Idempotency

An `OrderPlaced` event can be reprocessed due to timeouts, crashes, resubmission, or recovery. Never treat event delivery as exactly-once merely because handlers run after commit.

### Idempotency by Business Key

Suppose `billing` must ensure each order gets at most one invoice:

```java
// Billing service pseudocode; repository/domain omitted.
@Transactional
public void issueOnce(UUID orderId, UUID eventId) {
    if (invoiceRepository.existsByOrderId(orderId)) {
        return;
    }

    Invoice invoice = Invoice.forOrder(orderId, eventId);
    invoiceRepository.save(invoice);
    // An appropriate UNIQUE(order_id) constraint is mandatory.
}
```

`existsByOrderId` is a helpful check, yet **not enough against race conditions** if two listeners execute concurrently. The database needs a unique constraint, optimistic locking, or another transactional coordination mechanism. When a duplicate insert is rejected, handle it with proper transaction semantics rather than merely swallowing exceptions inside a transaction marked rollback-only.

### Idempotency with External Non-Database Side Effects

If `notifications` sends emails after commit:

- Use a stable business key such as `(orderId, confirmationType)` to represent the send request.
- Persist notification request state in the database if recovery is needed.
- Pass an idempotency key to the email provider/API if supported.
- Recognize that if the provider accepted the email and the connection timed out, the system may **not know for certain** whether it was sent.
- Design workflows and monitoring to accept or handle the residual possibility of duplicate side effects.

An `eventId` alone does not prevent two requests for the same business action from producing two side effects. Distinguish **duplicate events** from **duplicate business actions**.

### Retrying Is Not Re-Invoking the Source Command

If invoicing fails, resubmit the listener's **incomplete publication** or rerun the idempotent task. Do not call `orders.place(...)` again just to re-emit `OrderPlaced`.

## 13. Asynchronous After-Commit: Threads and Ordering

`@TransactionalEventListener(AFTER_COMMIT)` does not run asynchronously by default. To decouple execution time, you can combine `@Async`:

```java
@Component
class AsyncAfterCommitListener {

    private final NotificationTasks notifications;

    AsyncAfterCommitListener(NotificationTasks notifications) {
        this.notifications = notifications;
    }

    @Async("eventExecutor")
    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    void on(OrderPlaced event) {
        notifications.enqueueOnce(event.eventId(), event.orderId());
    }
}
```

This snippet belongs in `notifications` with corresponding imports, assuming `@EnableAsync` and an executor bean named `eventExecutor`. The listener is scheduled only after the source transaction commits, yet **the worker thread does not inherit the source transaction**. `NotificationTasks` in this example opens a `REQUIRES_NEW` transaction as shown earlier.

Quick comparison:

- `@Async @EventListener`: async, may execute **before commit**.
- `@Async @TransactionalEventListener(AFTER_COMMIT)`: async, waits for commit; DB writes in the listener need proper transaction configuration.
- `@ApplicationModuleListener`: after-commit, async, own transaction via Spring Modulith's mechanism.

### Do Not Rely on Async Handler Ordering

Two listeners receiving the same event may complete in different orders. If `notifications` must send an email **after the invoice has been issued**, do not have both listen to `OrderPlaced` and assume `billing` finishes first.

Instead:

1. `billing` receives `OrderPlaced` and creates the invoice.
2. `billing` emits `InvoiceIssued` once the invoice fact is valid.
3. `notifications` listens to `InvoiceIssued` to send the invoice email.

For two events on the same aggregate such as `OrderPlaced` and `OrderCancelled`, design a state machine, versioning, or ordering strategy because async does not guarantee global sequential processing.

## 14. Clarifying Frequently Misunderstood Post-Commit Statements

| Statement | True or false? | Explanation |
| --- | --- | --- |
| "`publishEvent` was called, so the database committed." | False | Publish occurs inside the transaction; commit happens later |
| "`@EventListener` runs only after commit by default." | False | Defaults to synchronous execution at publish time |
| "Adding `@Async` makes the event wait for commit." | False | Async controls the thread, not the transaction phase |
| "`@TransactionalEventListener` defaults to `AFTER_COMMIT`." | True | Yet it is not async by default and does not open a new transaction |
| "An after-commit listener can roll back a committed order." | False | Source transaction already finished; handle failures separately |
| "DB writes inside `AFTER_COMMIT` should open a new transaction when needed." | True | Old resources may remain bound, yet commit has finished |
| "`@ApplicationModuleListener` suits cross-module post-commit tasks." | Usually true | Runs async with a new transaction; still needs config and idempotency |
| "Event Publication Registry guarantees exactly-once side effects." | False | Resubmission can run handlers again |
| "Events emitted outside a transaction always trigger transactional listeners." | False | Ignored by default unless fallback is enabled |
| "Once committed, all listeners have already finished." | False | Async listeners may still be queued or failing |

## 15. Testing Post-Commit Events Properly

Tests must prove the **right event, right transaction phase, right business outcome, and recovery behavior**. Testing only that the producer called `publishEvent` is insufficient.

### 15.1. Testing That the Publisher Emits Valid Events

Spring Modulith supports `@ApplicationModuleTest` and `PublishedEvents`:

```java
package com.example.shop.orders;

import static org.assertj.core.api.Assertions.assertThat;
import java.util.UUID;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.modulith.test.ApplicationModuleTest;
import org.springframework.modulith.test.PublishedEvents;

@ApplicationModuleTest
class OrderEventContractTest {

    @Autowired Orders orders;

    @Test
    void placingOrderPublishesEvent(PublishedEvents events) {
        UUID orderId = orders.place(
                new PlaceOrder(UUID.randomUUID(), "BOOK-01", 2)
        );

        assertThat(events.ofType(OrderPlaced.class)
                .matching(OrderPlaced::orderId, orderId))
            .hasSize(1);
    }
}
```

This example assumes test persistence and matching data setup. It tests that the event **was published**, not that post-commit subscribers finished. Specifically, if a test runs inside a transaction that automatically rolls back, `PublishedEvents` can observe the event even while `AFTER_COMMIT` listeners do not run.

### 15.2. Testing Commit and Rollback

An integration test approach using `TransactionTemplate` to control real transactions:

```java
// Example test logic with publisher and transactionTemplate beans.
// Event record must be a pre-defined public type.
OrderPlaced event = new OrderPlaced(
        UUID.randomUUID(), orderId, Instant.now());

transactionTemplate.executeWithoutResult(status -> {
    publisher.publishEvent(event);
});

// When the transaction commits, the AFTER_COMMIT handler is triggered;
// if the handler is async, await side effects with a timed assertion.
```

The rollback case can use:

```java
transactionTemplate.executeWithoutResult(status -> {
    publisher.publishEvent(event);
    status.setRollbackOnly();
});

// The AFTER_COMMIT handler must not execute side effects.
```

These snippets illustrate **dispatch timing** only. Full tests require real beans, source data, and observers, asserting database state after commit/rollback. Do not use a synchronous listener as proof for `AFTER_COMMIT`.

### 15.3. Testing Failures and Recovery

Key test cases:

1. Source transaction commits → listener runs and valid side effect is persisted.
2. Source transaction rolls back → no `AFTER_COMMIT` side effects occur.
3. Publish outside a transaction → default transactional listener does not run.
4. Post-commit handler throws an exception → committed source changes remain intact.
5. Async handler loses DB connectivity → critical publication remains incomplete in the configured registry.
6. Recovery/resubmission after restart → listener reprocesses successfully.
7. Handler creates invoice then crashes before completion → reprocessing does not create a second invoice.
8. Two workers process the same `orderId` → unique constraint preserves the invariant.
9. Events delivered out of order → receiving module validates state/version.
10. `billing` imports a type from `orders.internal` → boundary test catches the violation.

**Note:** async tests should poll or assert with a bounded timeout, not arbitrary `Thread.sleep(...)`. `@Transactional` tests that auto-roll back at the end must be adjusted to **actually commit** when observing `AFTER_COMMIT`.

### 15.4. Verifying Module Boundaries

```java
package com.example.shop;

import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleStructureTest {

    @Test
    void verifyModules() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

`verify()` enforces dependency boundaries such as internal package imports, dependency cycles, and configured `allowedDependencies`. However, `verify()` does **not** prove transaction phases or idempotency, so real integration tests remain necessary.

## 16. Observing Post-Commit Event Delivery

To diagnose "order placed yet no email sent or no invoice created," the system needs to know:

- Did `orders`'s transaction commit?
- Which `OrderPlaced` was emitted? What are its `eventId` and `orderId`?
- Which listeners registered for the event, in what phase, and did they run after commit?
- Does the publication registry have incomplete entries?
- Did the handler hit an exception, timeout, or lack an available worker?
- Did the side effect already happen without being marked completed?
- Was the event resubmitted or processed twice?
- Does work queued for reprocessing risk creating duplicate side effects?

Example **application-designed** log entry (not mandatory Spring Modulith output):

```json
{
  "eventType": "OrderPlaced",
  "eventId": "9750f86f-c6fb-4b17-aed3-850946681f41",
  "aggregateId": "04fbbe41-740e-470d-8df9-9d8990812bf9",
  "sourceModule": "orders",
  "listener": "billing.IssueInvoiceOnOrderPlaced",
  "phase": "AFTER_COMMIT",
  "publicationStatus": "INCOMPLETE",
  "attempt": 2,
  "lastFailureCategory": "DATABASE_TIMEOUT",
  "correlationId": "0ee2b965-8614-44d7-9f27-95d68b44593a"
}
```

Useful operational metrics:

| Metric | Operational meaning |
| --- | --- |
| Incomplete publications per listener | Unfinished post-processing tasks |
| Maximum age of incomplete publications | Detects tasks stuck for a long time |
| Listener failure/retry rate | Monitors reliability across modules |
| Latency from commit to completion | Measures eventual consistency |
| Deduplicated side effects count | Observes retries/duplicate deliveries |
| Async executor backlog | Detects resource starvation or slow downstream systems |
| Orders without invoices past SLA threshold | Direct business impact |

Do not log sensitive customer data or payment account details solely for tracing. Metadata such as `eventId`, `orderId`, and `correlationId` are usually sufficient for controlled investigation.

## 17. Common Mistakes and How to Avoid Them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `@EventListener` to send emails before commit | Emails may be sent for rolled-back orders | Use a post-commit listener |
| Assuming `@Async` guarantees source data committed | Worker can execute before commit | Use `@TransactionalEventListener(AFTER_COMMIT)` or `@ApplicationModuleListener` |
| Writing to DB in `AFTER_COMMIT` without opening a new transaction | Data does not commit reliably | Call a `REQUIRES_NEW` service via Spring proxy |
| Publishing outside a transaction while expecting transactional listeners to run | Listener is not invoked | Fix publisher transaction; use fallback only when genuinely needed |
| Using `fallbackExecution=true` to mask missing transactions | Listener runs even without a commit | Redesign transaction boundaries |
| Calling `@Transactional` methods via self-invocation | Spring proxy skips advice | Invoke via appropriate managed bean/proxy |
| Non-idempotent invoice creation listener | Retries can create multiple invoices | Unique business key and transaction |
| Enabling registry without proper storage/recovery | Cannot recover after crashes | Configure backend, test crashes, add monitoring |
| Swallowing exceptions and returning normally | Publication may be falsely marked completed | Record errors and retry per contract |
| Treating source + listener transactions as one transaction | Misjudges rollback/consistency | Distinguish commit and separate transactions |
| Receiving two async events and assuming ordering | Race conditions, invalid state | State machine, versioning, outcome events |
| Testing `PublishedEvents` and concluding side effects completed | Misses post-commit failures | Add integration tests for phase/recovery |

## 18. Self-Assessment Exercises

### Scenario A: Email Sent Then Order Rolls Back

In `OrderService.place()`, the code saves an order and calls `publishEvent(new OrderPlaced(...))`. An `@EventListener` sends an email immediately, yet the transaction later rolls back due to a database error.

**Question:** Where is the bug? Which annotation will you use to fix the listener so it sends only after commit?

### Scenario B: Post-Commit Listener Fails to Persist Database Updates Reliably

A `@TransactionalEventListener(AFTER_COMMIT)` directly calls a repository to create a notification record, yet the write does not commit reliably.

**Question:** Why is a new transaction still needed after commit? Where should `REQUIRES_NEW` be placed?

### Scenario C: Incomplete Publication After JVM Crash

Order `O-42` committed. `billing` created the invoice, yet the application crashed before the registry marked the publication complete. After restart, the system resubmits `OrderPlaced`.

**Question:** What must the listener do to avoid creating a second invoice? Why doesn't the registry prevent duplicates automatically?

<details>
<summary>Answer Hints</summary>

- **A:** The listener runs too early. For side effects valid only once the order has committed, use `@TransactionalEventListener(phase = AFTER_COMMIT)`; if async execution and a separate transaction across modules are needed, consider `@ApplicationModuleListener`.
- **B:** The post-commit callback may still hold resources from the old transaction even though the source transaction has ended. Call another service annotated with `@Transactional(propagation = REQUIRES_NEW)` through a Spring proxy to guarantee an independent write transaction/commit.
- **C:** `billing` must be idempotent by a business key such as `orderId`, using a unique constraint and safe duplicate handling. The registry tracks completion, yet a crash can happen **after the side effect and before completion**, so on redelivery the system cannot know whether the side effect already happened unless the consumer is idempotent.

</details>

### Follow-Up Questions

1. If `OrderPlaced` is published outside a transaction, is a default `@TransactionalEventListener` invoked?
2. How does `@Async @EventListener` differ critically from `@Async @TransactionalEventListener(AFTER_COMMIT)`?
3. When both invoicing and email run after commit, should you rely on them completing in a fixed order?
4. Can a user API return `orderId` before async listeners finish? What are the implications for business state?
5. If you must guarantee the invoice email is sent **after the invoice is issued**, should the subscriber listen to `OrderPlaced` or `InvoiceIssued`?

## 19. Summary

- **Events after commit** ensure listeners react to a source transaction that has successfully committed, rather than a fact that could still roll back.
- `ApplicationEventPublisher.publishEvent(...)` does not commit on its own; default synchronous `@EventListener` can run before commit.
- `@TransactionalEventListener` defaults to `AFTER_COMMIT`, yet **is not automatically asynchronous** and **does not automatically open a new DB write transaction**.
- `@ApplicationModuleListener` is the typical Spring Modulith mechanism for cross-module reactions that are **after-commit, asynchronous, and in a new transaction**.
- After commit, the source transaction cannot roll back automatically because another listener failed. Design **eventual consistency**, retries, recovery, and observable states.
- The Event Publication Registry requires appropriate storage and resubmission policies; idempotency remains necessary because reprocessing can occur after a side effect but before completion.
- Tests must distinguish **publish, commit, dispatch, handler completion**, and **publication status**. Per-listener observability keeps the system reliable when real failures occur.

**References:**

- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — TransactionalEventListener API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/transaction/event/TransactionalEventListener.html)
- [Spring Modulith — Working with Application Events](https://docs.spring.io/spring-modulith/reference/events.html)
- [Spring Modulith — Application Module Fundamentals](https://docs.spring.io/spring-modulith/reference/fundamentals.html)
- [Spring Modulith — Testing Application Modules](https://docs.spring.io/spring-modulith/reference/testing.html)

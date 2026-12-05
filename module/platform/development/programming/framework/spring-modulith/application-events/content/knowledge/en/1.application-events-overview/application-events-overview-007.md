# Events and State in Spring Modulith

## 1. Learning Objectives

In a system divided into business modules, a state change often triggers work in other modules: once an order is paid, the fulfillment module starts processing, the invoicing module records the document, and the notifications module messages the customer. **Spring Modulith Application Events** allow a module to publish an event about what happened without directly calling each receiving module.

After this lesson, you will be able to:

- Distinguish **state** (current condition) from **event** (a record of a fact that occurred), as well as from **command** (a request to perform an action).
- Identify the timing of state transitions, event publishing, and transaction commits.
- Understand why each module owns its own state; events merely convey information so receiving modules decide how to update their own state.
- Design informative, stable events capable of handling duplicates or late arrival.
- Choose listener mechanisms and testing strategies aligned with business consistency requirements.

> Scope: this lesson focuses on the relationship between events and state in a modular monolith using Spring Modulith. Techniques like event sourcing, message brokers, or distributed sagas are mentioned for contrast, not as prerequisites for using application events.

## 2. Events and State Are Two Different Perspectives

**State** answers the question: *What condition is the object or module currently in?* For instance, an order record has `status = PAID`, total amount, and payment details. State can change many times across a business lifecycle.

**Event** answers the question: *What happened at a point in time?* For example, `OrderPaid` records that an order payment was confirmed. A historically accurate event remains true even after current state moves on.

**Command** answers the question: *What is the system being asked to do?* For instance, `ConfirmOrderPayment` requests payment confirmation; the request may be rejected if business preconditions fail. Only when the operation succeeds is there grounds to publish `OrderPaid`.

| Concept | Nature | Example | Usage |
| --- | --- | --- | --- |
| Command | Intent to perform an action; may succeed or fail | `ConfirmOrderPayment(orderId, paymentRef)` | Enters a use case or application service |
| State | Data describing current condition, owned by one module | `Order.status = PAID` | Check rules, query, and update inside transactions |
| Domain/application event | Business fact that has occurred | `OrderPaid(eventId, orderId, occurredAt)` | Notify other parts to handle consequences on their own |
| Receiving module's state | Independent state created or updated from an event | `FulfillmentRequest.status = OPEN` | Stored according to the receiving module's rules |

Do not name an event like an imperative such as `UpdateOrderStatus` or `SendEmail` when the real meaning is "the order was paid." Operation-oriented names let the publisher dictate how consumers react and increase coupling between modules.

### An order's history

Suppose an order is created, paid, and later refunded:

| Time | Order state after operation | Event recorded when operation succeeds |
| --- | --- | --- |
| T1 | `CREATED` | `OrderCreated` |
| T2 | `PAID` | `OrderPaid` |
| T3 | `REFUNDED` | `OrderRefunded` |

At T3, querying the current state returns `REFUNDED`. The `OrderPaid` event at T2 does not become "false": it describes a historical fact. Therefore, a listener processing `OrderPaid` late must not assume the order is *still* in `PAID` state right now.

An event can carry data captured at **occurrence time** (such as the paid amount), but that data is not a live, always-synchronized copy of the entity. If a consumer needs the latest current state, query through an appropriate API or use versioning/business checks rather than treating an old event as the current snapshot.

## 3. Where Does State Ownership Belong?

In Spring Modulith, each module should retain ownership of its data and business rules.

Examples:

- **Orders** owns `Order` and order state transitions.
- **Fulfillment** owns `FulfillmentRequest` and the shipping lifecycle.
- **Notifications** owns notification history or delivery status.

Orders publishes `OrderPaid` after confirming payment. Fulfillment listens for the event and opens a processing request. Orders does not need to import internal services, repositories, or entities from Fulfillment. Conversely, Fulfillment should never directly modify the `orders` table in response to an event.

~~~mermaid
flowchart LR
    O["Orders\nOrder: PAID"] -->|"OrderPaid"| E(("Application event"))
    E --> F["Fulfillment\nRequest: OPEN"]
    E --> N["Notifications\nMessage: PENDING"]
~~~

Each arrow represents a business announcement, not sharing a mutable object across modules. One consumer might ignore the event; another might require multiple events to advance an entire workflow.

**Key rule:** state belongs to the owning module; the event is a contract describing what happened. A receiving module's listener must apply that module's own rules before updating its state.

## 4. State Transitions Must Be Valid Before Publishing Events

Consider a simple state machine for orders:

~~~mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: confirm payment
    CREATED --> CANCELLED: cancel before payment
    PAID --> FULFILLING: start fulfillment
    FULFILLING --> COMPLETED: complete
    PAID --> REFUNDED: valid refund
~~~

This diagram only illustrates one rule set. In a real system, refund or cancellation rules may be richer and must be enforced inside the domain.

Confirming a payment typically involves:

1. Load the `Order` aggregate; validate the request and transition preconditions.
2. Transition state according to business rules, e.g., `CREATED -> PAID`.
3. Persist the change and publish an event describing the successful state transition, within the same business transaction.
4. Commit the transaction; transactional listeners can begin processing after commit.

If the order's payment is rejected, do not publish `OrderPaid`. If an event is emitted before knowing the operation succeeded, consumers risk acting on an unconfirmed fact.

**Business invariants** such as "payment must not be confirmed twice" must be protected inside the Orders module, even when no listeners are running. Events do not replace domain validation, concurrency locks, unique constraints, or transactions.

## 5. Java Example: Transition State Then Publish Event

Suppose the application has module packages `com.example.shop.orders` and `com.example.shop.fulfillment`. The event contract is placed in the API that receiving modules are permitted to depend on; repositories and entities remain internal to Orders.

### 5.1. Define an immutable event

~~~java
package com.example.shop.orders;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        Instant occurredAt,
        BigDecimal amount
) {}
~~~

Here:

- `eventId` identifies **a single event occurrence**; when retrying the same event, keep the same ID to support deduplication.
- `orderId` identifies the aggregate whose state changed.
- `occurredAt` is when the event occurred according to the publisher; not sufficient to guarantee cross-thread processing order.
- `amount` is business data at payment confirmation time, needed when consumers depend on the exact confirmed amount.

Java `record` gives a shallowly immutable DTO; prefer fields of immutable value types. Do not pass JPA entities, lazy proxies, or mutable stateful objects in events. Event contracts should minimize personal data, payment secrets, and unnecessary internal details.

### 5.2. Application service updates state

~~~java
package com.example.shop.orders;

import java.time.Clock;
import java.time.Instant;
import java.util.UUID;

import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderPaymentService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    public OrderPaymentService(
            OrderRepository orders,
            ApplicationEventPublisher events,
            Clock clock
    ) {
        this.orders = orders;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void confirmPayment(UUID orderId, String paymentReference) {
        Order order = orders.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException("Order not found"));

        if (order.isPaid()) {
            return; // Simple example: repeated callback produces no new event.
        }

        order.markPaid(paymentReference); // Domain validates state transition.
        orders.save(order);

        events.publishEvent(new OrderPaid(
                UUID.randomUUID(),
                order.getId(),
                Instant.now(clock),
                order.getTotal()
        ));
    }
}
~~~

This snippet assumes `Order`, `OrderRepository`, and a `Clock` bean are defined; the intent is to illustrate operation ordering. `order.markPaid(...)` must check disallowed states and reject invalid transitions. In JPA, managed entities may be flushed via dirty checking at commit; calling `save` here makes persistence intent explicit.

**Concurrency note:** `if (order.isPaid())` is not enough to stop two concurrent transactions from processing payment simultaneously. A real system needs a proper mechanism such as optimistic locking with `@Version`, pessimistic locking, or a unique constraint on transaction reference; only emit the event when that confirmation is truly accepted.

### 5.3. Listener updates state in another module

~~~java
package com.example.shop.fulfillment;

import com.example.shop.orders.OrderPaid;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
public class OrderPaidListener {

    private final FulfillmentService fulfillment;

    public OrderPaidListener(FulfillmentService fulfillment) {
        this.fulfillment = fulfillment;
    }

    @ApplicationModuleListener
    public void on(OrderPaid event) {
        fulfillment.openRequestIfAbsent(
                event.orderId(),
                event.eventId()
        );
    }
}
~~~

`FulfillmentService.openRequestIfAbsent(...)` is an illustrative business method: check whether a fulfillment request already exists, apply rules, and create independent state if needed. At the database layer, add a unique constraint on the appropriate business key—for example, at most one fulfillment request per order for the workflow under consideration. Recording the event ID in an event-processing table helps detect redelivered events.

In Spring Modulith, `@ApplicationModuleListener` is a convenient way to declare an asynchronous transactional event listener with its own processing transaction. The listener does not control Orders's already-committed transaction; when the listener fails, Orders's state remains saved.

Place the event in Orders's public API according to your actual module layout. If the event is placed in an unexposed internal package, Fulfillment will violate Spring Modulith module boundaries.

## 6. Publish Inside a Transaction, Consume After Commit

You must distinguish **when `publishEvent(...)` is called** from **when a listener performs its work**.

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders
    participant D as Orders DB
    participant P as Spring event publisher
    participant F as Fulfillment
    C->>O: confirmPayment(orderId)
    O->>D: Update Order = PAID (in TX)
    O->>P: publishEvent(OrderPaid)
    Note over O,P: The publish call is still inside Orders's TX
    O->>D: COMMIT
    P-->>F: AFTER_COMMIT listener
    F->>F: Open fulfillment request (own TX)
~~~

In Spring, listeners behave differently:

| Listening mechanism | Timing / characteristics | Meaning for state |
| --- | --- | --- |
| Plain `@EventListener` | Typically called synchronously at publish time, even before publisher transaction commits | Can observe uncommitted data; side effects do not auto-roll back with publisher transaction |
| Default `@TransactionalEventListener` | Default phase is `AFTER_COMMIT`; listener triggers after commit when a transaction exists | Suitable when consumers should react only to committed changes |
| `@ApplicationModuleListener` | Combines post-commit listening, async execution, and a separate processing transaction | Suitable for inter-module communication that can process independently |

`@TransactionalEventListener` is not called by default if no transaction is active at publish time (unless `fallbackExecution` is configured). This annotation **does not make the listener asynchronous on its own**; for async execution, use `@Async` or choose Spring Modulith's `@ApplicationModuleListener`. For post-commit database writes, ensure the listener runs inside an appropriate new transaction.

### How do commit and rollback affect state?

- **Orders rolls back before commit:** `PAID` state is never confirmed. `AFTER_COMMIT` listeners do not treat `OrderPaid` as a successful payment.
- **Orders commits, Fulfillment succeeds:** Orders state is `PAID`; fulfillment request state is persisted in Fulfillment's transaction.
- **Orders commits, Fulfillment fails:** Orders state remains `PAID`, while Fulfillment may not have opened its request yet. This is **eventual consistency** between the two modules, requiring error handling and controlled retries.
- **Listener receives duplicates:** state updates must be idempotent; a single payment must not spawn unintended duplicate fulfillment requests.

Never view a chain of listener callbacks as a distributed transaction: publishing and post-commit consumption have separate transaction lifecycles.

## 7. Event Publication Registry and Reliability of Derived State

An in-memory event listener can fail due to an exception, process termination, or application restart. Once Orders has committed, you cannot "roll back the Order" just because Fulfillment failed to process the event.

Spring Modulith provides the **Event Publication Registry** to track event publications to transactional listeners when an appropriate publication storage mechanism is configured. The registry records incomplete publications, marks them complete upon listener success, and supports reprocessing unfinished ones according to your configured operational mechanism.

This improves state convergence across modules, yet **does not turn consumers into exactly-once processors**. A listener may commit its own changes and then fail before its publication is marked complete; the system may redeliver that event. Consequently:

1. Publishers need proper transactions and registry/persistence configuration matching durability goals.
2. Consumers must handle events **idempotently** using `eventId` or a business key.
3. The system needs visibility into incomplete publications, errors, and wait times, along with a retry/republication workflow.
4. External side effects (email, shipping API calls) need idempotency keys or an appropriate outbox/queue mechanism; in-memory state checks alone are insufficient.

The registry tracks events within a Spring Modulith application; it does not automatically replace a message broker when events must cross into external systems. Storage, retry, and resubmission scheduling mechanisms must be verified against your actual Spring Modulith version and configuration.

## 8. Consumer State May Lag or Reflect a Different Moment

When using post-commit listeners, there is a legitimate time window where:

~~~text
Orders:        PAID
Fulfillment:   no request yet
Notifications: notification not sent yet
~~~

That is inherent to asynchronous communication, not corrupted data. Therefore, APIs or UIs showing progress should use accurate states such as `PAID`, `PREPARING_FULFILLMENT`, or `FULFILLMENT_PENDING` instead of assuming all modules finish simultaneously.

Questions to answer during design:

| Question | How to handle |
| --- | --- |
| Must stock be deducted before confirming an Order as successful? | This rule may require a synchronous step or explicit reservation flow before commit; do not delegate solely to async events if it is an immediate invariant. |
| Is a 30-second Fulfillment delay acceptable? | If yes, eventual consistency and a pending state are an appropriate fit. |
| What if `OrderPaid` arrives after `OrderRefunded`? | Receiving module needs state-transition rules, per-aggregate version/ordering, or current-state checks; never blindly overwrite with the last-arriving event. |
| Same event arrives twice? | Use unique keys or processed-event records; ensure idempotent updates in the consumer transaction. |
| A listener fails continuously? | Monitor incomplete publications, apply bounded retries, or trigger operational intervention based on severity. |

### Event ordering and versioning

`occurredAt` helps tracing, but clocks across nodes do not guarantee strict ordering. If a consumer builds an order-sensitive read model, you can include an Orders-managed `aggregateVersion`:

~~~java
public record OrderStateChanged(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        String newState
) {}
~~~

A consumer can ignore events with versions older than already applied, or detect version gaps and resynchronize. This is merely one design pattern; there is no need to adopt a generic `OrderStateChanged` event if specific events like `OrderPaid` and `OrderRefunded` express domain meaning more clearly. Any versioning scheme must align with how Orders updates aggregates and enforces per-order uniqueness.

Specifically, an event is *a notification that may be processed late*. If a consumer only needs to know "payment occurred at some point," the event suffices; if it must decide "is this currently eligible to ship?", add appropriate business checks and/or state queries.

## 9. Designing Durable Event Contracts

A useful event expresses **a stable business fact**. Do not turn it into a copy of every entity field or a remote control commanding all consumers.

**Include when needed:**

- Past-tense names reflecting real outcomes: `OrderPaid`, `InvoiceIssued`, `StockReserved`.
- Event and aggregate identifiers; meaningful timestamps; finalized business values so listeners don't have to read mutable state.
- Clear data types independent of the publishing module's persistence entities.
- Schema/version evolution conventions when multiple consumers share the contract.
- Definitions for duplicates, failures, and late-arriving events.

**Avoid:**

- Publishing `OrderPaid` just because the app *started* calling a payment gateway; distinguish `PaymentRequested` from `PaymentConfirmed`/`OrderPaid`.
- Passing raw JPA `Order` entities through events, coupling consumers to table structure, lazy loading, and mutating state.
- Letting consumers directly edit Orders's state or return events as mandatory results to finish Orders's transaction.
- Naming events after consumer actions like `CreateShipmentNow` when the publisher only knows "the order is eligible for processing"; the receiving module must decide how to act.
- Assuming delivery order, exactly-once semantics, or instantaneous execution are always guaranteed by the framework.

Event sourcing is a different architecture: an event history serves as the primary data source to rebuild state. In a typical Spring Modulith application, state can still live in a database via JPA while events simply announce business changes. **Using application events does not mean you must use event sourcing.**

## 10. Testing Events and State

A thorough test suite verifies **both emitted facts and final state**, including failure scenarios. You can use `@ApplicationModuleTest` and `Scenario` in Spring Modulith module tests to trigger a use case and wait for events or async conditions; for persistence, inspect actual database state.

| Scenario | Outcome to verify |
| --- | --- |
| Order in `CREATED`, payment confirmed successfully | Orders becomes `PAID`; one `OrderPaid` with matching `orderId` and amount; Fulfillment eventually has a valid request. |
| Payment rejected / invalid transition | Orders keeps valid state; no successful `OrderPaid` event emitted. |
| Orders transaction rolls back | `PAID` state is not committed; `AFTER_COMMIT` listener does not act as if paid. |
| Fulfillment listener fails after commit | Orders stays `PAID`; failed publication is observed/handled per reliability configuration. |
| Same `eventId` is reprocessed | No extra fulfillment request or unintended side effect is created. |
| `OrderPaid` arrives late after refund state | Consumer upholds state-transition rules; does not revert workflow to an invalid state. |

When testing async listeners, avoid fixed `Thread.sleep(...)`. Wait for the final condition with a finite timeout and inspect committed results. When testing transaction timing, ensure the test actually commits the publisher's work: wrapping an entire test in a rolling-back transaction can prevent post-commit listeners from ever running.

### Hands-on exercise

1. Implement the `confirmPayment` use case, the `OrderPaid` event, and the Fulfillment listener. Write tests verifying Orders state after commit and Fulfillment state after listener execution.
2. Make the listener throw an exception once. Inspect the incomplete publication using the configured mechanism; reprocess it and verify only one fulfillment request exists.
3. Resend the same `OrderPaid` event and verify idempotency. Next, replay an old event after Orders transitioned to `REFUNDED` and define the rule Fulfillment needs.
4. Explain why an operation that must complete **before returning payment success** should not rely solely on an async listener.

## 11. Key Points to Remember

- **State** is current condition owned by a module; an **event** is a fact about a change that happened; a **command** is a request that can be rejected.
- Transitioning state and publishing an event must reflect the same business outcome; post-commit listeners operate only on confirmed changes.
- Receiving modules manage their own state and idempotency. After commit, state across modules can temporarily diverge.
- Events can arrive multiple times or late; the registry and retries support reliability but do not eliminate the need to enforce state rules, ordering, and business invariants.
- Application events reduce coupling between Spring Modulith modules while keeping data ownership boundaries clear.

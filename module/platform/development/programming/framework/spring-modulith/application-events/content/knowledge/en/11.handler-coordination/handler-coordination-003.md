# Handler Dependencies in Spring Modulith Application Events Coordination

## 1. One event, multiple handlers: what is truly independent?

In the **SPRING_MODULITH_APPLICATION_EVENTS** learning module, application events enable Spring Modulith modules to communicate without the publisher directly calling the implementations of receiving modules. For example, when the `orders` module publishes `OrderPlaced`, the `notifications` module can send an email, `reporting` can update reports, and `search` can refresh its index.

This model works well when **each handler can process the event independently**. Problems begin when handler B can run properly only **after handler A has completed successfully**, or when B needs to read a result produced by A.

For example, all listening to `OrderPlaced`:

- `InventoryReservationHandler` is responsible for reserving stock.
- `ShipmentHandler` may create a shipment **only if stock reservation succeeded**.
- `ConfirmationHandler` may send the "order ready for shipping" notice **only after shipment creation succeeds**.

If all three handlers simply listen to `OrderPlaced`, no business rule automatically enforces "reserve stock → create shipment → send confirmation." That is a **handler dependency** that must be modeled explicitly.

**Objective:** distinguish invocation order from business dependencies; identify when handlers should run in parallel, when to build an outcome-driven event chain, and when a coordinator/workflow is needed to manage state, retries, errors, and recovery.

## 2. Classifying types of dependencies

Handlers can depend on one another in different ways:

| Dependency type | Example | Actual requirement |
| --- | --- | --- |
| **Timing** | Send email after the order is committed | Choose the right transaction boundary, usually `AFTER_COMMIT` |
| **Order** | Create shipment after reserving stock | Have a completion-reporting step or order coordination |
| **Data** | Creating a shipment needs `reservationId` from stock reservation | Pass the result via a contract or public API |
| **Success** | Record "ready for shipping" only when prior steps succeeded | Do not treat *starting* a handler as completion |
| **Shared resource** | Two handlers update stock quantities concurrently | Appropriate locking, transactions, versions, or idempotency |
| **Time and recoverability** | Handler B may run after an application restart | Durable state and restart/recovery mechanism |
| **Implicit projection dependency** | Handler B reads data only if A updated the read model in time | Accept eventual consistency or change the contract |

Not every dependency needs a dedicated orchestrator. The key is choosing a mechanism **suited to the true nature of the relationship**.

## 3. Why multiple listeners on the same event do not form a pipeline

The following code illustrates an error-prone design:

```java
@Component
class InventoryHandler {
    @ApplicationModuleListener
    void on(OrderPlaced event) {
        inventory.reserve(event.orderId());
    }
}

@Component
class ShippingHandler {
    @ApplicationModuleListener
    void on(OrderPlaced event) {
        shipping.createShipment(event.orderId());
        // Assumes inventory reservation is already done: no guarantee!
    }
}
```

The two methods are **two separate listeners** receiving the same event. `@ApplicationModuleListener` supports asynchronous, post-commit processing in each listener's own transaction. Therefore:

1. Both may be triggered by the same `OrderPlaced`, but **no completion order is guaranteed**.
2. `ShippingHandler` may start **first**, or run while the inventory reservation handler is still partway through.
3. The inventory handler may fail while the shipping handler still completes.
4. Retrying or recovering one publication applies only to processing that publication; it **does not automatically wait** for publications of other handlers to succeed.
5. If both handlers update shared data, race conditions, lost updates, or invalid intermediate states can occur.

The diagram shows the flaw in treating listeners as a sequential chain:

```mermaid
sequenceDiagram
    participant P as orders
    participant E as Spring Events
    participant I as InventoryHandler
    participant S as ShippingHandler
    P->>E: publish OrderPlaced
    par Inventory handler
        E-->>I: on(OrderPlaced)
        I->>I: reserve()
    and Shipping handler
        E-->>S: on(OrderPlaced)
        S->>S: createShipment()
    end
    Note over I,S: No guarantee I finishes before S
```

**Design conclusion:** if A's outcome is a precondition for B, express that condition in the event contract or in a coordinator. Two independent listeners subscribing to one event are suitable only when they do not depend on each other's outcomes.

## 4. Limitations of `@Order`, `@DependsOn`, and `@Async`

A common quick fix is adding ordering:

```java
@Order(10)
@EventListener
void reserve(OrderPlaced event) { /* ... */ }

@Order(20)
@EventListener
void createShipment(OrderPlaced event) { /* ... */ }
```

In the default configuration, `@EventListener` is normally called synchronously by the event multicaster. `@Order` can influence **listener invocation order during that dispatch**. However, distinguish carefully:

- **Invocation order** does not mean **a separate transaction committed**, an HTTP call succeeded, or an external system recorded side effects.
- If listeners execute asynchronously, the order in which the multicaster triggers tasks does not guarantee their **completion** order.
- `@TransactionalEventListener` listeners are triggered by **transaction phase**; `@Order` does not merge multiple separate transactions into one shared transaction.
- When a listener fails, exception propagation depends on the listener/multicaster type; you cannot rely on it as a durable business coordination contract across multiple handlers.
- `@DependsOn` controls **Spring bean initialization order**, not runtime event-processing order.
- `@Async` delegates execution to an executor when configured appropriately; it does not wait for the publisher transaction to commit and does not solve an A → B dependency.

| Tool | Useful for | Should not be used as a guarantee for |
| --- | --- | --- |
| `@Order` | Ordering several listeners within the same dispatch operation | Multi-step workflows with retries, restarts, and independent transactions |
| `@DependsOn` | Bean initialization relationships | Handler A finishing before handler B |
| Synchronous `@EventListener` | Simple processing with error control in the same call | Committed side effects in external systems alongside the business transaction |
| `@TransactionalEventListener(AFTER_COMMIT)` | Triggering only when the publisher commits | Retries, asynchrony, durability, or ordering among listeners |
| `@ApplicationModuleListener` | Asynchronous post-commit module listener execution in a separate transaction | Completion order among listeners receiving the same event |

If there is a business requirement "A must complete before B," use **a genuine completion signal** or **a coordinator**. `@Order` should only be used when dispatch order itself suffices and the application accepts that mechanism's limitations.

## 5. Proper design when handlers are independent

In some cases, handlers do not need to wait for each other at all:

```text
OrderPlaced
  ├── NotificationHandler: send order confirmation email
  ├── ReportingHandler: record order report
  └── SearchHandler: sync search index
```

The three side effects are allowed to complete at different times. One failing listener does not necessarily block the remaining two. This is the natural **fan-out** model of application events.

Conditions for safe fan-out:

1. No handler uses **another handler's not-yet-available result** as a precondition.
2. Each handler has a clear enough input contract; if it needs the latest state, it queries via the module's public API.
3. Each handler has its own idempotency, retry, and error-observability policy if events can be redelivered.
4. State updates across handlers do not form an invariant requiring atomic commit together.
5. Users or APIs accept **eventual consistency** for projections/notifications.

For instance, sending an "order received" notification can be independent of creating a shipment. However, an "order shipped / shipment created" notification must be tied to the event that **actually succeeded in creating the shipment**, rather than inferred from `OrderPlaced`.

## 6. When A → B dependency exists: publish an event describing A's outcome

A clear way to express relationships between handlers is an **event chain aligned with business milestones**:

```mermaid
flowchart LR
    A["OrderSubmitted"] --> H1["InventoryHandler"]
    H1 -->|"inventory reserved"| B["InventoryReserved"]
    B --> H2["ShipmentHandler"]
    H2 -->|"shipment created"| C["ShipmentCreated"]
    C --> H3["ConfirmationHandler"]
```

Key differences:

- `ShipmentHandler` **does not** listen to `OrderSubmitted`; it listens to `InventoryReserved`.
- `ConfirmationHandler` **does not** assume the previous step succeeded; it listens to `ShipmentCreated`.
- If stock reservation fails, **`InventoryReserved` is not published**. A business rejection branch can publish `InventoryReservationRejected` or transition the workflow to an explicit failure state.

Names do not have to match the example verbatim, but every event must reflect **a fact that actually happened**. Using `OrderSubmitted` for a newly accepted order when stock reservation is not yet guaranteed is clearer than calling it `OrderConfirmed`.

### 6.1. Publishing module-owned event contracts

Following the default Spring Modulith structure, each module should expose events needed across modules in its **base package** or an appropriate **named interface**.

```java
// com.example.shop.orders.OrderSubmitted
package com.example.shop.orders;

import java.util.UUID;

public record OrderSubmitted(UUID eventId, UUID orderId) {}
```

```java
// com.example.shop.inventory.InventoryReserved
package com.example.shop.inventory;

import java.util.UUID;

public record InventoryReserved(
        UUID eventId,
        UUID orderId,
        UUID reservationId
) {}
```

The example uses `eventId` for tracing and duplicate-processing prevention, while `reservationId` is the business result needed by the next step. In a real application, add validation for required fields and define a stable ID policy across retries.

### 6.2. Reservation handler publishes the outcome event

```java
// com.example.shop.inventory.internal.InventoryReservationHandler
package com.example.shop.inventory.internal;

import com.example.shop.inventory.InventoryReserved;
import com.example.shop.orders.OrderSubmitted;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class InventoryReservationHandler {
    private final ReservationService reservations;
    private final ApplicationEventPublisher events;

    InventoryReservationHandler(
            ReservationService reservations,
            ApplicationEventPublisher events
    ) {
        this.reservations = reservations;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(OrderSubmitted event) {
        // reserveOnce must produce the same result when reprocessing the same event.
        UUID reservationId =
                reservations.reserveOnce(event.eventId(), event.orderId());

        events.publishEvent(new InventoryReserved(
                UUID.nameUUIDFromBytes(
                        ("inventory-reserved:" + reservationId).getBytes(
                                java.nio.charset.StandardCharsets.UTF_8)),
                event.orderId(),
                reservationId));
    }
}
```

`ReservationService.reserveOnce(...)` is an illustrative abstraction. It must be **truly idempotent**, for example by using a unique business key and recording the reservation in an appropriate transaction. In the example, `InventoryReserved.eventId` is deterministically derived from `reservationId` to illustrate that **retrying with the same outcome does not create a new event identity**. In a real system, you can persist the outcome event ID alongside the reservation in one transaction and reuse it verbatim; do not generate a fresh UUID every time the listener reruns.

`@ApplicationModuleListener` uses Spring Modulith's post-commit, asynchronous, dedicated-transaction listener mechanism. When `InventoryReserved` is published inside the listener's transaction, downstream transactional listeners are triggered upon **this transaction's commit** when properly configured.

This does not automatically guarantee that dependent listeners execute exactly once. You must configure the **Event Publication Registry** with appropriate storage if you want to track incomplete publications, enable recovery, and handle duplicate deliveries safely.

### 6.3. Downstream handler reacts only when the precondition has occurred

```java
// com.example.shop.shipping.internal.ShipmentHandler
package com.example.shop.shipping.internal;

import com.example.shop.inventory.InventoryReserved;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class ShipmentHandler {
    private final ShipmentService shipments;

    ShipmentHandler(ShipmentService shipments) {
        this.shipments = shipments;
    }

    @ApplicationModuleListener
    void on(InventoryReserved event) {
        shipments.createOnce(event.reservationId(), event.orderId());
    }
}
```

Here, `ShipmentHandler` is triggered only when `InventoryReserved` **has been published**; if another step is needed after shipment creation succeeds, `createOnce(...)` must return its result and a publisher must emit `ShipmentCreated` under the same rules. The sample code focuses on the **starting condition** of the next handler.

What must be verified is that the outcome event is published **only after A's outcome is genuinely durable within A's transactional boundary**. If `reserveOnce(...)` only makes an HTTP call to an external warehouse system, the listener's JPA transaction cannot roll back that HTTP operation: idempotency keys, reconciliation, or an appropriate Saga process are required.

## 7. Distinguishing "event published" from "outcome committed"

A common mistake is publishing `InventoryReserved` too early:

```java
void reserveAndPublish(OrderSubmitted event) {
    events.publishEvent(new InventoryReserved(/* ... */));
    reservations.reserve(event.orderId()); // May fail after already publishing.
}
```

If the next handler processes `InventoryReserved` before the reservation has actually succeeded, the event states a falsehood. With synchronous listeners, it can run immediately upon publish; with post-commit listeners, you must still verify which logic the transaction encloses.

When the reservation lives within the same database and the same transaction, a sensible sequence is:

1. Check invariants and perform the reservation.
2. Publish `InventoryReserved` from the confirmed business state within **that transaction**.
3. Let downstream listeners use `AFTER_COMMIT`/`@ApplicationModuleListener`, reacting only after a successful commit.

If the reservation resides in an **external service**, there is no single shared database transaction making "HTTP call succeeds" and "outcome event saved" atomic. You must model intermediate states or use an outbox/reconciliation appropriately, rather than implying a single Spring annotation suffices to guarantee the entire process.

## 8. When should you use a coordinator or state machine?

Event chaining based on business facts (**choreography**) is easy to follow for a few independent steps. However, when a process has multiple branches, timeouts, or compensation, handlers begin depending on each other across many events, obscuring the overall state.

Ordering example:

```text
OrderSubmitted
    |
    +-- reserve stock -- InventoryReserved / ReservationRejected
    |
    +-- capture payment -- PaymentCaptured / PaymentFailed
    |
    +-- if both inventory and payment succeed
            --> OrderReadyForFulfillment
    |
    +-- if failure or timeout
            --> compensation / cancellation / manual review
```

If you must wait for **both conditions**, do not let both `InventoryHandler` and `PaymentHandler` independently publish `OrderReadyForFulfillment`. That could produce a "ready" event when only one step succeeded, or publish it twice.

A **coordinator/process manager** is a component that owns the workflow state, records each step's result, and emits the next event only once the conditions are satisfied.

| Criterion | Event chaining (choreography) | Coordinator / orchestration |
| --- | --- | --- |
| Relationship | One completed milestone triggers the next | One component decides the next step and join conditions |
| Steps and branches | Fits short chains with few branches | Fits multiple branches, timeouts, and compensation |
| Overall observability | Requires aggregating logs/events | Centralized workflow state |
| Module coupling | Modules listen to public contracts | Coordinator depends on required public contracts |
| Recovery | Every handler and event chain must be idempotent | Requires persisting state, event/command IDs, and restart handling |

A coordinator **does not have to** be a complex workflow engine. It can be a small module with a durable state table, result-handling methods, and testable state-transition logic.

## 9. Coordinator pattern waiting for two outcomes

Suppose a coordinator processes `InventoryReserved` and `PaymentCaptured`. This is **structural Java pseudocode** in which repositories, services, and workflow state are defined by the application:

```java
@Component
class OrderReadinessCoordinator {
    private final WorkflowRepository workflows;
    private final ApplicationEventPublisher events;

    OrderReadinessCoordinator(
            WorkflowRepository workflows,
            ApplicationEventPublisher events
    ) {
        this.workflows = workflows;
        this.events = events;
    }

    @ApplicationModuleListener
    void on(InventoryReserved event) {
        Workflow state = workflows.lockByOrderId(event.orderId());
        state.markStockReserved(event.eventId());
        publishReadyOnce(state);
    }

    @ApplicationModuleListener
    void on(PaymentCaptured event) {
        Workflow state = workflows.lockByOrderId(event.orderId());
        state.markPaymentCaptured(event.eventId());
        publishReadyOnce(state);
    }

    private void publishReadyOnce(Workflow state) {
        if (state.hasStock() && state.hasPayment()
                && state.markReadyIfNotAlready()) {
            events.publishEvent(new OrderReadyForFulfillment(
                    state.readyEventId(), state.orderId()));
        }
    }
}
```

Types like `Workflow`, `WorkflowRepository`, `PaymentCaptured`, and `OrderReadyForFulfillment` are **illustrative abstractions**, not built-in Spring Modulith APIs. Their contracts must be exposed by the owning module when used across module boundaries.

Requirements for correct implementation:

- `lockByOrderId` must use appropriate locking/optimistic locking so two concurrent events do not both observe an incomplete state.
- `markStockReserved` and `markPaymentCaptured` must prevent duplicate processing of the same `eventId`.
- `markReadyIfNotAlready` must be a **one-time state transition**, protected inside a transaction, preventing two listeners from issuing the same decision.
- `readyEventId()` must remain stable if the READY transition needs reprocessing.
- Publishing `OrderReadyForFulfillment` must be persisted/recoverable properly, rather than relying solely on an in-memory callback.
- If an event permanently fails or times out, the coordinator must persist and publish rejection/cancellation/compensation states according to business rules.

Without an explicit state machine, a solution using only two in-memory booleans will **lose progress on restart**. A reliable coordinator must persist state to durable storage and handle redelivered events.

## 10. Handler dependencies and transaction boundaries

One handler may run first, yet **its outcome is not necessarily committed**. When coordinating across modules, distinguish the following cases:

| Need | Design suggestion | Risk to control |
| --- | --- | --- |
| A and B must succeed together in one business transaction | Call synchronously through an appropriate module API, if the same transaction source and architecture allow | Avoid non-DB side effects that cannot roll back |
| B is secondary work that can run after A commits | Post-commit event; separate listener | Eventual consistency, retries, idempotency |
| B may execute only after A finishes | A emits an *outcome* event; B listens to that event | A must publish after a real result and persist the publication properly |
| B needs results from multiple handlers | Coordinator/state machine storing the conditions | Update contention, deadlocks, timeouts |
| A or B calls another system | Saga, outbox, idempotency keys, compensation state | No atomic transaction across DB and external API |

With `@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)`, resources from the just-committed transaction may remain bound to the thread until cleanup. If a synchronous listener needs to write to the database **independently**, it needs a new transaction, such as `@Transactional(propagation = REQUIRES_NEW)` on an appropriate service; do not rely on the already-committed transaction to persist a new change.

Spring Modulith's `@ApplicationModuleListener` combines post-commit execution, asynchrony, and the listener's own transaction. However, **separate transactions for A and B do not equal a single atomic transaction for A+B**.

## 11. Failures, retries, and the Event Publication Registry with dependent handlers

Spring Modulith provides the **Event Publication Registry** to track publications to supported transactional listeners when the application configures appropriate storage. The registry helps identify incomplete publications, while recovery guarantees depend on the storage backend, transactions, and enabled/operated resubmission mechanisms.

Consider the chain:

```text
OrderSubmitted
    ↓
InventoryHandler (publication A)
    ↓ InventoryReserved
ShipmentHandler (publication B)
    ↓ ShipmentCreated
ConfirmationHandler (publication C)
```

Each publication can fail independently:

- **A fails before reserving stock:** `InventoryReserved` must not be published; A must be retried or a rejection state recorded.
- **A reserves stock but crashes before completion is recorded:** A may be redelivered, so both stock reservation and the outcome event must be duplicate-safe.
- **B fails:** A should not be treated as "never succeeded" merely because B failed; B needs independent recovery and backlog monitoring.
- **C fails after the email was sent:** C may be redelivered; email sending requires idempotency or reconciliation.
- **Schema/event type changes:** older publications may fail to deserialize; a compatibility or migration plan is needed.

**A completed publication does not prove every external side effect succeeded exactly once.** If a listener swallows an exception and returns normally, the registry may mark that publication completed even though the workflow did not achieve the intended outcome.

Therefore, when handlers have dependencies, maintain **durable business state** for critical steps, along with stable event IDs and precondition checks before emitting the next step.

## 12. Designing idempotency and out-of-order protection

Suppose `InventoryReserved` is delivered twice because the listener crashed after performing its side effect. `ShipmentHandler` must avoid creating two shipments.

One approach is defining a unique key for the business action:

```sql
-- PostgreSQL example: one reservation has only one shipment.
CREATE TABLE shipment (
    shipment_id UUID PRIMARY KEY,
    reservation_id UUID NOT NULL UNIQUE,
    order_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

When `createOnce(reservationId, orderId)` is invoked again, it should locate the existing shipment and return the **same result** without creating a second shipment. If a handler records processed event markers, the marker write and business update should share the same transaction.

Conversely, if multiple valid reservations can occur for the same order, do not use `orderId` alone as a global unique key: choose `reservationId` or an equivalent business key.

Out-of-order scenario:

```text
Source: OrderSubmitted(v1) → OrderCancelled(v2)
Consumer: OrderCancelled(v2) → retry OrderSubmitted(v1)
```

If the handler reads a snapshot and overwrites state, retrying the older event can overwrite the cancelled state. Handle this with a monotonically increasing **aggregate version** guaranteed by the source, current-state checks, or a workflow state machine that rejects invalid backward transitions. `occurredAt` does not inherently guarantee order across multiple instances and retries.

## 13. Observing dependencies between handlers

When a workflow spans multiple steps, logs saying merely "listener received event" are insufficient to see **which handler is blocking which step**.

You should track:

| Signal | Meaning |
| --- | --- |
| `eventId`, `orderId`, `correlationId` | Correlates input events and outcome events across steps |
| Workflow state: `PENDING/RESERVED/PAID/READY/FAILED` | Shows which condition is currently awaited |
| Per-handler processing duration | Identifies slow steps or timeouts |
| Incomplete publication count per listener | Identifies steps needing retry/recovery |
| Age of oldest incomplete publication | Alerts when events are stuck past SLA |
| Retry count and latest error | Distinguishes transient errors from business errors |
| Compensation/reconciliation count | Identifies unresolved distributed side effects |

Keep IDs and step names stable so you can answer: "Has order 123 reserved stock yet?", "Why is there no shipment yet?", "Which publication is pending?", "Did the retry send a duplicate email?".

If events are used purely in-JVM, traces can be linked using explicit business metadata carried in payloads or workflow tables. Do not rely exclusively on thread-local request context, because async listeners and post-restart retries no longer run on the same request/thread.

## 14. Testing handler dependencies

Tests must prove **step-transition preconditions**, not merely that listeners can be invoked.

| Scenario | Outcome to verify |
| --- | --- |
| Multiple independent listeners on `OrderSubmitted` | Each listener processes properly without assuming completion order |
| No `InventoryReserved` yet | `ShipmentHandler` must not create a shipment |
| Reservation succeeds and commits | Next-step publication is emitted exactly once in business terms |
| Reservation fails/rolls back | No false `InventoryReserved` success event is published |
| Redelivery of `OrderSubmitted` | No duplicate reservation or new outcome event with a different ID for the same result |
| Redelivery of `InventoryReserved` | No second shipment created for the same reservation |
| Payment and reservation arrive concurrently | Coordinator transitions to READY only once |
| Payment fails or times out | Workflow remains in an explicit state and never emits READY |
| Crash after A but before B | Recovery path exists for B from durable publications/state |
| Event version changes while publications exist | Old events remain readable or are migrated |
| Old event arrives after new event | Newer state is not overwritten by older state |

Architecturally, you can verify inter-module dependency boundaries:

```java
import com.example.shop.ShopApplication;
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModuleBoundariesTest {
    @Test
    void verifiesDependencies() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

This check catches one module referencing another module's internal packages or invalid dependencies; **it does not replace integration tests** for transactions, processing order, the registry, and retries. For restart scenarios, test against actual storage and configuration; calling a listener method directly in a unit test does not prove recoverability.

## 15. Practice: choosing the right coordination approach

Consider an ordering platform with three requirements:

**Scenario A — Send email and update the search index after placing an order.** Neither task uses the other's result. Have both listen to `OrderPlaced` via appropriate transactional listeners. Design idempotency for each consumer and accept that they may finish in any order.

**Scenario B — Create a shipment only after stock is reserved.** Do not make two handlers listen to `OrderPlaced` and hope `@Order` creates a pipeline. Change to `OrderSubmitted → InventoryReserved → ShipmentCreated`, with each outcome event published by the owning module after the corresponding business step succeeds and commits as designed.

**Scenario C — Transition an order to READY only when both payment and stock reservation succeed.** Use a coordinator/state machine persisting each condition's state, handling concurrent arrivals, retries, timeouts, and failure/compensation branches. Ensure the READY transition happens only once even if events arrive repeatedly or out of order.

A practical question for every handler: **"If every other handler were disabled, would this handler still process its input event correctly?"** If the answer is "no, it must wait for X," define an explicit outcome event or coordination condition rather than treating listeners as an implicit command queue.

## 16. Checklist for designing handler dependencies

1. Is the handler genuinely **independent**, or does it rely on data/results from another handler?
2. If B needs A to succeed, is there an outcome event or coordinator confirming A **actually completed**?
3. Are events named after business facts rather than vague commands?
4. Do contracts provide the needed IDs, outcomes, and versions without exposing internal entities/repositories?
5. Are transaction boundaries defined for each step, with listeners running post-commit when appropriate?
6. Have you avoided using `@Order` or `@DependsOn` as a substitute for durable workflow coordination?
7. If a step has side effects outside the database, are idempotency/reconciliation and compensation in place?
8. Across publication failures, retries, or restarts, can completed step outcomes be recovered without creating duplicates?
9. When waiting on multiple branches, does the coordinator have durable state, concurrency handling, and timeouts?
10. Can you observe per-step status and test failures, rollbacks, duplicates, out-of-order delivery, and restarts?

**Remember:** Application events in Spring Modulith keep handlers **loosely coupled in source code**, but they do not automatically coordinate completion order or business preconditions. When handlers are truly independent, let them react to the same event. When B needs A's outcome, use a **committed outcome event**; when multiple outcomes must converge or handle failures/compensation, use a **coordinator with durable state**. Combine transactions, the Event Publication Registry, retries, idempotency, and tests so the pipeline can recover while preserving module boundaries.

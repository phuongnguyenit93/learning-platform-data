# Required State in Spring Modulith Event Contracts

## 1. Understanding "Required State" Properly

In a modular system, a **domain event** conveys a business fact that has already happened. When the `ordering` module publishes `OrderConfirmed`, the `notification` module can send a confirmation email without directly reading the orders table. This is safe only if `OrderConfirmed` always carries the same meaning: **the order has been successfully confirmed**.

In the **Event Contracts** chapter, "required state" is the set of **conditions on business state and state data that publishers and consumers must respect** for an event to have valid meaning. Four questions must be answered:

1. **Precondition:** what state must the business entity be in before the action can execute?
2. **Postcondition:** after the action succeeds, what state is established?
3. **Data contract:** is status a required payload field? Which values are accepted?
4. **Consumer application conditions:** if an event arrives late, duplicated, or out of order, how does the consumer still protect its local state?

**Not every event is required to have a `status` field.** A dedicated event `OrderConfirmed` already implies the confirmed state; a generic event `OrderStatusChanged` needs a `newStatus` field to state the new status explicitly. The requirement here belongs to **the business semantics of the contract**, not merely validation annotations on a Java field.

Within the **SPRING_MODULITH_APPLICATION_EVENTS** learning scope, aligning on state is the foundation for organizing communication among Spring Modulith application modules via publishers/listeners, after-commit processing, the Event Publication Registry, retries, testing, and observability. Application events reduce coupling to other modules' implementations, yet do not automatically verify that an event describes a real business state.

## 2. The State Model Must Be Defined Before the Event

Consider an ordering system consisting of `ordering`, `inventory`, and `notification`. The `ordering` module owns the order lifecycle with these states:

- `DRAFT`: newly created order, not yet submitted for processing.
- `PENDING_STOCK`: order accepted, awaiting stock reservation outcome.
- `CONFIRMED`: order confirmed after meeting business conditions.
- `REJECTED`: order cannot be accepted, such as insufficient stock.

In this simplified example, `CONFIRMED` and `REJECTED` are terminal states; real systems may also have `CANCELLED`, `PAID`, or `SHIPPED`, along with their own transition rules.

```mermaid
stateDiagram-v2
    [*] --> DRAFT: Create draft
    DRAFT --> PENDING_STOCK: Submit order
    PENDING_STOCK --> CONFIRMED: Stock reserved successfully
    PENDING_STOCK --> REJECTED: Stock reservation rejected
    CONFIRMED --> [*]
    REJECTED --> [*]
```

For every change, define **the required prior state, post state, and permitted event**:

| Action | Required Prior State | Post State | Emitted Event |
| --- | --- | --- | --- |
| Submit | `DRAFT` | `PENDING_STOCK` | `OrderSubmitted` |
| Confirm | `PENDING_STOCK` | `CONFIRMED` | `OrderConfirmed` |
| Reject | `PENDING_STOCK` | `REJECTED` | `OrderRejected` |
| Retry confirming an already-confirmed order | `CONFIRMED` | Unchanged | Do not emit a new event |
| Confirm a rejected order | `REJECTED` | Disallowed | Report violation, do not emit `OrderConfirmed` |

Invoking a command is **not synonymous** with a business fact having happened. Only emit an event after checking preconditions and successfully executing the corresponding state transition.

### 2.1. Four State Layers to Distinguish

| Layer | Example | What to Verify |
| --- | --- | --- |
| Prior state | Order is in `PENDING_STOCK` | Transition conditions are satisfied |
| Established state | Order transitions to `CONFIRMED` | Change actually succeeded |
| State committed by the event | `OrderConfirmed` | Event is consistent with the transition |
| State at consumer processing time | Order may have continued changing | Do not implicitly treat historical events as current data |

The final layer is especially critical for asynchronous events: a listener might process `OrderSubmitted` after the order has already reached `CONFIRMED`. The `OrderSubmitted` event remains historically accurate, yet **does not describe the latest state**.

## 3. Implicit State in Dedicated Events

A clearly named event typically does not need to repeat the status value. Example:

```java
// com/example/shop/ordering/OrderConfirmed.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        Instant occurredAt) {

    public OrderConfirmed {
        Objects.requireNonNull(eventId, "eventId is required");
        Objects.requireNonNull(orderId, "orderId is required");
        Objects.requireNonNull(occurredAt, "occurredAt is required");
        if (aggregateVersion <= 0) {
            throw new IllegalArgumentException("Version must be positive");
        }
    }
}
```

This record publishes one fact: **the order was confirmed**. Thus adding `status = CONFIRMED` is not mandatory. Having `OrderConfirmed` alongside `status = PENDING_STOCK` would even create two contradicting sources of truth.

The fields in the example carry distinct meanings: `eventId` identifies a single event occurrence; `orderId` identifies the business entity; `aggregateVersion` is the order's state version at the transition; `occurredAt` is when the event was created, **not identical to the transaction commit time**.

Fields only need to be present when they serve a contract purpose. For example, if consumers do not need a version, a minimal event might carry only `orderId` and `eventId`. Conversely, when consumers build a state projection or reconcile late events, the version is valuable information.

An event named after a business milestone is usually clearer than a generic event when consumers only care about a specific milestone. For instance, `notification` listens to `OrderConfirmed` and does not need to know about `DRAFT`, `PENDING_STOCK`, or `REJECTED`.

## 4. Explicit State in Generic Events

When publishing a generic contract like `OrderStatusChanged`, the event needs enough information to say **what changed from where to where**.

```java
// com/example/shop/ordering/OrderStatus.java
package com.example.shop.ordering;

public enum OrderStatus {
    DRAFT, PENDING_STOCK, CONFIRMED, REJECTED
}
```

```java
// com/example/shop/ordering/OrderStatusChanged.java
package com.example.shop.ordering;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record OrderStatusChanged(
        UUID eventId,
        UUID orderId,
        OrderStatus previousStatus,
        OrderStatus newStatus,
        long aggregateVersion,
        Instant occurredAt) {

    public OrderStatusChanged {
        Objects.requireNonNull(eventId, "eventId is required");
        Objects.requireNonNull(orderId, "orderId is required");
        Objects.requireNonNull(previousStatus, "previousStatus is required");
        Objects.requireNonNull(newStatus, "newStatus is required");
        Objects.requireNonNull(occurredAt, "occurredAt is required");

        if (previousStatus == newStatus) {
            throw new IllegalArgumentException("Status must actually change");
        }
        if (aggregateVersion <= 0) {
            throw new IllegalArgumentException("Version must be positive");
        }
    }
}
```

For this contract, `previousStatus`, `newStatus`, and `aggregateVersion` are **specified as required**. The constructor checks non-nullness, an actual change, and a valid version. Yet it does not prove that a `REJECTED → CONFIRMED` transition is legal: that rule must live inside **the `ordering` module owning the domain**, within a domain service or aggregate.

"`newStatus` differs from `previousStatus`" cannot be treated as a sufficient condition to publish an event. The contract needs both structural data checks and domain invariants.

### 4.1. Semantically Required, Not Required for Every Event Type

| Field | When Needed | Notes |
| --- | --- | --- |
| `newStatus` | Generic event needs to describe the newly reached status | May be redundant on dedicated events |
| `previousStatus` | Consumers need the transition context or reason | May be unnecessary if the event already has clear meaning |
| `aggregateVersion` | Consumers need to reject stale events and protect projections | Do not infer from UUID or timestamp |
| `eventId` | Need event-level identity, tracing, or deduplication | Distinct from `orderId` and publication ID |
| `orderId` | Need to locate the business entity | One entity may have multiple events |
| `occurredAt` | Need business timestamp | Not a processing-order guarantee |
| `correlationId` | Need to link workflows across multiple modules | Distinct from `causationId` and trace ID |

For a consumer that only cares about confirmation, `OrderConfirmed` is a simpler contract. For a consumer synchronizing every order state, `OrderStatusChanged` carrying previous/new status and version can be more useful. Both designs should have a clear purpose; avoid emitting **both** indiscriminately and causing consumers to process the same transition twice.

## 5. The Publisher Must Establish State Before Emitting the Event

A common mistake is publishing `OrderConfirmed` immediately upon receiving the confirmation command, then attempting to update data afterward. If the update fails without the transaction failing loudly, the event announces something that never happened.

```java
// Semantically wrong if tryConfirm() does not guarantee the update succeeded.
events.publishEvent(new OrderConfirmed(eventId, orderId, version, now));
orders.tryConfirm(orderId);
```

A well-designed publisher performs these steps **inside the transaction**: check preconditions, atomically update state, verify the update outcome, and then publish the corresponding event.

### 5.1. Conditional Update Service

```java
// com/example/shop/ordering/internal/OrderConfirmationService.java
package com.example.shop.ordering.internal;

import com.example.shop.ordering.OrderConfirmed;
import java.time.Instant;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderConfirmationService {

    private final OrderRepository orders;
    private final ApplicationEventPublisher events;

    OrderConfirmationService(OrderRepository orders,
                             ApplicationEventPublisher events) {
        this.orders = orders;
        this.events = events;
    }

    @Transactional
    public void confirmAfterStockReserved(UUID orderId) {
        ConfirmationResult result = orders.confirmIfPending(orderId);

        switch (result.outcome()) {
            case CHANGED -> events.publishEvent(new OrderConfirmed(
                    UUID.randomUUID(),
                    orderId,
                    result.newVersion(),
                    Instant.now()));
            case ALREADY_CONFIRMED -> {
                // Retry with same result: do not emit a new event.
            }
            case UNEXPECTED_STATE -> throw new IllegalStateException(
                    "Cannot confirm order from its current state");
        }
    }
}
```

`OrderRepository`, `ConfirmationResult`, and the values `CHANGED`, `ALREADY_CONFIRMED`, `UNEXPECTED_STATE` are **illustrative internal types** that must be declared/implemented in a real project. The code demonstrates the order of state checks and event emission timing.

With a relational database, `confirmIfPending()` can use a conditional update:

```sql
UPDATE orders
SET status = 'CONFIRMED',
    version = version + 1
WHERE id = :order_id
  AND status = 'PENDING_STOCK';
```

An updated row count of 1 means one successful transition. The repository should read/return the new version and preserve consistency across competing transactions. If 0 rows are updated, distinguish between **already confirmed**, **already rejected**, and **not found**; never treat all three as idempotent success.

Only upon a genuine `PENDING_STOCK → CONFIRMED` transition does the publisher emit `OrderConfirmed`. If a client or listener re-sends the confirmation command after prior success, do not generate another event for the same milestone.

## 6. Commit and Guaranteed State for Listeners

Spring Framework and Spring Modulith offer different listener mechanisms:

| Mechanism | Default Processing Timing | Relationship to Publisher State |
| --- | --- | --- |
| `@EventListener` | With the default multicaster, usually synchronous on publish | May run before the source transaction commits |
| `@TransactionalEventListener` | Defaults to `AFTER_COMMIT` phase | Suitable when committed transaction data is required |
| `@ApplicationModuleListener` | Spring Modulith shortcut for asynchronous transactional listener with its own transaction | Suitable for post-commit reactions across modules |

Example of transaction boundaries:

```mermaid
sequenceDiagram
    participant O as ordering
    participant DB as Database
    participant P as Event publisher
    participant N as notification
    O->>DB: PENDING_STOCK → CONFIRMED (TX-A)
    O->>P: publish(OrderConfirmed)
    O->>DB: Commit TX-A
    Note over P,N: @ApplicationModuleListener runs after commit
    P-->>N: OrderConfirmed
    N->>DB: Record notification request (TX-B)
```

An after-commit listener can trust that **the source transaction committed successfully** before receiving the event. However, data may change further after commit; the event still describes **state at the transition**, not a guarantee of the latest state at the moment the listener executes.

If the publisher runs **without a transaction**, a `@TransactionalEventListener` is not triggered by default unless `fallbackExecution` is enabled. Therefore, verify that `@Transactional` actually wraps the action and the `publishEvent` call (for instance, called from outside the Spring proxy rather than an unproxied self-invocation).

**Crucial distinction:** the publisher's business state and the listener's delivery state belong to **two separate transactions**. If TX-B fails, TX-A does not automatically roll back; `OrderConfirmed` remains valid once TX-A has committed.

## 7. Consumers Must Rely on Public Contracts

The `notification` module can listen to `OrderStatusChanged` to choose notifications by new status, without directly accessing `ordering.internal.OrderRepository`.

```java
// com/example/shop/notification/internal/OrderNotificationListener.java
package com.example.shop.notification.internal;

import com.example.shop.ordering.OrderStatusChanged;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderNotificationListener {

    private final NotificationRequests requests;

    OrderNotificationListener(NotificationRequests requests) {
        this.requests = requests;
    }

    @ApplicationModuleListener
    void on(OrderStatusChanged event) {
        switch (event.newStatus()) {
            case CONFIRMED -> requests.scheduleOnce(
                    event.orderId(), "ORDER_CONFIRMED", event.eventId());
            case REJECTED -> requests.scheduleOnce(
                    event.orderId(), "ORDER_REJECTED", event.eventId());
            case DRAFT, PENDING_STOCK -> {
                // No final notification needed yet.
            }
        }
    }
}
```

`NotificationRequests` is an **internal service to be implemented**. `scheduleOnce()` is assumed to persist a notification request keyed by a unique business constraint `(orderId, notificationType)`. Actual email sending still requires its own retry/idempotency policy when calling an external service.

Design principles:

1. The publishing module **owns** the state and transition rules.
2. Receiving modules read only the public contract to decide behaviors under their responsibility.
3. If current state is needed, the consumer calls the owner's **public query API** or uses a versioned projection instead of reading `internal` repositories.
4. Never treat seeing an event in a log as authorization for a consumer to directly mutate the publisher's aggregate state.

If you only need to react on confirmation, a listener on `OrderConfirmed` can be simpler than switching across every status.

## 8. Asynchrony: Events Received Late or Out of Order

When listeners execute asynchronously, the same order may emit multiple events before consumers process all of them:

```text
T1: ordering emits OrderStatusChanged(new=PENDING_STOCK, version=2).
T2: ordering emits OrderStatusChanged(new=CONFIRMED, version=3).
T3: analytics receives version=3 first, projection → CONFIRMED.
T4: analytics receives version=2 afterward.
```

If `analytics` blindly writes the newly received `newStatus` into its projection at T4, the state regresses to `PENDING_STOCK`. The event at T4 is still **valid**, yet it represents an **older** fact.

### 8.1. Aggregate Version Protects Projections

When a consumer stores **current order state** in its own table, it can apply an event only if the incoming version exceeds the recorded version:

```sql
UPDATE order_projection
SET status = :incoming_status,
    aggregate_version = :incoming_version
WHERE order_id = :order_id
  AND aggregate_version < :incoming_version;
```

For orders not yet in the projection, support concurrency-safe insert/upsert. The version must be generated and monotonically incremented by **the module owning the aggregate** upon each state change. Never infer business order from UUIDs, enum ordinals, or timestamps.

**Limitation:** skipping lower-version events is only appropriate for consumers maintaining **the latest state snapshot**. An audit log or a consumer counting every transition may need to process each event (with appropriate ordering/reconciliation) rather than discarding older events.

### 8.2. Event State Is a Historical Fact

Upon receiving `OrderStatusChanged(new=CONFIRMED, version=3)`, the consumer knows the order **was confirmed at transition version 3**. The consumer must not assume the current state is *definitely* still `CONFIRMED` if business rules permit subsequent transitions.

If an action requires the latest state, query an appropriate public API and decide how to handle race conditions between query time and execution time. No event contract eliminates all concurrency races on its own.

## 9. Missing State, Invalid State, and Contract Changes

When `newStatus` is a required field, consumers should never guess a default value just to "keep going."

| Scenario | Behavior to Consider |
| --- | --- |
| `newStatus == null` | Reject the contract-violating event and record the error for handling |
| `previousStatus == newStatus` in a "Changed" event | Reject a transition that did not actually happen |
| `aggregateVersion <= 0` | Reject if the contract requires positive versions |
| New status value unknown to consumer | Controlled compatibility handling: alert, adjust versions, or update consumer |
| Valid event already processed | Idempotently ignore duplicate effects |
| Valid event older than current projection | Preserve the newer projection per version policy |

Java records with `Objects.requireNonNull()` help reject malformed payloads at construction time. However, constructor validation does not replace **the aggregate's state machine**. A payload could still pass `REJECTED → CONFIRMED` past a "two statuses differ" check; the publisher must block illegal transitions before emitting.

### 9.1. When Adding a New Status

Suppose `ordering` adds `ON_HOLD`. With a public contract carrying a Java enum:

- Consumers with exhaustive switches over the enum may need new logic.
- Previously persisted incomplete publications may need deserialization after the application upgrades.
- If events traverse a broker to independently deployed systems, older consumers may not support the new value.
- Status additions may require business changes in `notification` and `analytics`.

In a modular monolith, most modules build together so Java incompatibilities surface early; nevertheless, durably persisted events **can outlive deployments**. Plan serialization compatibility and handling for legacy events.

Do not default unknown values to `UNKNOWN` and fall into a branch that sends a success email. When handling unknown statuses for compatibility, explicitly specify whether to **skip, hold pending, alert, or require migration**, depending on each consumer's responsibility.

## 10. Business State Differs from Event Publication Registry State

Spring Modulith provides the **Event Publication Registry** to track publications to transactional event listeners. One event can have multiple listeners, and delivery to each listener has its own completion state.

Example:

```text
Order:
    status = CONFIRMED

OrderConfirmed(eventId=E1, orderId=O1):
    publication to analytics      = COMPLETED
    publication to notification   = INCOMPLETE
```

An incomplete publication **does not revert the order's status back to `PENDING_STOCK`**. It merely indicates that delivery/execution for that listener has not yet been recorded as successful.

```mermaid
flowchart TD
    A["TX ordering commit: CONFIRMED"] --> B["OrderConfirmed event E1"]
    B --> C["Registry publication P1 for analytics"]
    B --> D["Registry publication P2 for notification"]
    C --> E["P1 completed"]
    D --> F{"Notification sent successfully?"}
    F -->|No| G["P2 incomplete: reprocess per policy"]
    F -->|Yes| H["P2 completed"]
    G --> F
```

With an appropriately configured persistent registry, information about incomplete publications supports recovery after failures. Specific resubmission mechanisms, automatic retries, storage, and handling APIs **depend on version and configuration**; do not infer that merely adding `@ApplicationModuleListener` automatically yields exactly-once event delivery.

### 10.1. Business State and Idempotency

When a publication is reprocessed:

- Reuse **the same `eventId`** from the source event.
- A business effect must not repeat simply because the listener re-ran.
- If the order is already confirmed, the publisher does not emit a new `OrderConfirmed` for the same transition.
- If a confirmation email has already been sent or scheduled, the consumer must detect it via a key such as `(orderId, notificationType)`.

There are two distinct levels of deduplication:

| Key | Identifies | Example |
| --- | --- | --- |
| `(consumerName, eventId)` | A consumer already processed the same event | Avoid reapplying `E1` |
| `(orderId, notificationType)` | A business effect must not be duplicated | Two events with different IDs do not create two emails of the same type |

For local updates, the "processed" marker and business change should share **the same transaction** whenever possible. When sending emails or calling external APIs, the database transaction does not cover external effects; you may need an outbox, provider-side idempotency keys, and reconciliation.

## 11. Required State When an After-Commit Step Fails

Consider the flow:

```text
TX-A (ordering):
    PENDING_STOCK → CONFIRMED
    publish OrderConfirmed
    commit succeeds

TX-B (notification):
    receive OrderConfirmed after commit
    send confirmation email
    encounter technical error
```

TX-B failing does not roll back TX-A: **the order remains `CONFIRMED`**. The remedy is retrying notification delivery or raising an operational alert, not altering order status just to hide delivery errors.

For a core business step such as stock reservation, the system can hold the order in `PENDING_STOCK` while waiting. When `inventory` detects out-of-stock, an outcome event like `StockReservationRejected` expresses a **valid business result**, from which an orchestrating module asks `ordering` to transition to `REJECTED` via a public API.

Conversely, a database timeout while checking inventory is a **technical error**; it does not prove insufficient stock and must not be turned into `StockReservationRejected` merely to let the listener finish. Distinguish business outcomes from infrastructure errors when defining "required" workflow states.

## 12. Controlling State Ownership Across Modules

Example package structure:

```text
com.example.shop
├── ShopApplication.java
├── ordering/
│   ├── OrderStatus.java                 # Public contract
│   ├── OrderConfirmed.java              # Public event
│   ├── OrderStatusChanged.java          # Public event
│   └── internal/
│       ├── OrderConfirmationService.java
│       └── OrderRepository.java
├── notification/
│   └── internal/
│       ├── OrderNotificationListener.java
│       └── NotificationRequests.java
└── analytics/
    └── internal/
        └── OrderProjectionListener.java
```

`ordering` governs the `PENDING_STOCK → CONFIRMED` rule. `notification` and `analytics` use only the public contracts exposed by `ordering` to update data belonging to their own modules.

Boundary verification with Spring Modulith:

```java
import org.junit.jupiter.api.Test;
import org.springframework.modulith.core.ApplicationModules;

class ModulithArchitectureTest {

    @Test
    void verifiesBoundaries() {
        ApplicationModules.of(ShopApplication.class).verify();
    }
}
```

Architecture tests detect dependencies on internal classes and module dependency cycles. If consumers need access to the latest order data, expose a public query API rather than letting consumers directly import `ordering.internal.OrderRepository`.

## 13. Testing Required State Contracts

A thorough test suite should verify **preconditions, post state, emission timing, payload, and redelivery**:

| Scenario | Expected Outcome |
| --- | --- |
| Confirm a `PENDING_STOCK` order | Transitions to `CONFIRMED`, emits one `OrderConfirmed` |
| Re-confirm an already `CONFIRMED` order | Emits no new event for the same transition |
| Confirm a `REJECTED` order | Does not change state, emits no `OrderConfirmed` |
| Construct `OrderStatusChanged` missing `newStatus` | Rejected by constructor/validation |
| Publisher transaction rolls back | `AFTER_COMMIT` listener does not execute |
| Consumer receives version 3 then version 2 | Projection does not regress to older state |
| Consumer receives the same `eventId` again | Produces no duplicate side effects |
| Publication remains incomplete | Order status stays intact; can be inspected and replayed |
| A consumer imports an `internal` repository | Caught by architecture test |

### 13.1. Unit Testing Payload Constraints

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import java.time.Instant;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderStatusChangedContractTest {

    @Test
    void rejectsMissingRequiredStatus() {
        assertThatThrownBy(() -> new OrderStatusChanged(
                UUID.randomUUID(),
                UUID.randomUUID(),
                OrderStatus.PENDING_STOCK,
                null,
                2L,
                Instant.now()))
            .isInstanceOf(NullPointerException.class);
    }
}
```

This test assumes public contracts are imported from the `ordering` module. It only proves a **required field cannot be omitted**; to verify business rules, test the service executing the transition and actual event publication.

### 13.2. Integration Tests for After-Commit and Retries

Spring Modulith supports `@ApplicationModuleTest` and event testing utilities such as `Scenario` in supported versions. A complete test suite should:

1. Create an order in `PENDING_STOCK` and confirm it via the public API.
2. Await the event/condition with an **explicit timeout**; assert `CONFIRMED` status and valid payload.
3. Retry confirmation; assert no new event is emitted for the same transition.
4. Intentionally roll back the publisher transaction; assert transactional listeners do not run.
5. Simulate listener failure followed by replay when using a persistent registry; assert no duplicate notifications are created.
6. Intentionally deliver status events out of order; assert the projection retains the latest version.

Do not rely on fixed `Thread.sleep()` calls as the primary synchronization mechanism in asynchronous tests. With persistent event publications, test using the actual storage adapter and retry configuration selected for the project.

## 14. Observing Both Business State and Event Processing State

Asynchronous communication requires two operational perspectives:

| Information | Operational Question |
| --- | --- |
| Count of overdue `PENDING_STOCK` orders | Which workflows are stuck? |
| Count of `CONFIRMED` orders without sent notifications | Which listeners still have pending work? |
| Count of incomplete publications | Which events require investigation or reprocessing? |
| Count of payloads missing required fields | Are consumers receiving contract-violating events? |
| Count of stale or duplicate events | Are races or frequent retries occurring? |
| Time from event emission to listener completion | What is cross-module coordination latency? |

Example log:

```json
{
  "eventType": "OrderStatusChanged",
  "eventId": "52c9a2c6-50d1-4a5a-9ca3-71c5ca7ca1a7",
  "orderId": "049e0f63-14ce-4c02-957e-952e0bb979bb",
  "previousStatus": "PENDING_STOCK",
  "newStatus": "CONFIRMED",
  "aggregateVersion": 3,
  "listener": "notification.OrderNotificationListener",
  "result": "PROCESSED"
}
```

You can correlate `correlationId`, trace/span IDs, and Spring Boot Actuator or Micrometer metrics if configured. Do not assume Spring Modulith outputs all of this information automatically. Avoid logging personal data or payment details unnecessarily.

## 15. Common Pitfalls

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Forcing every event to include `status` | Redundant contract, potentially conflicting with event name | Choose dedicated or generic events intentionally |
| Emitting `OrderConfirmed` before state transition succeeds | Sends false confirmation notices | Enforce state machine; emit after update succeeds |
| Allowing `newStatus = null` | Forces consumers to guess state | Enforce constructor checks and contract error handling |
| Placing enums in `ordering.internal` | Leaks implementation dependencies | Put public types in API/named interface |
| Using `enum.ordinal()` as business ordering | Breaks when adding/reordering enums | Use transition rules and aggregate versions |
| Treating received event as latest state | Projections may regress on late events | Use versions and clear handling rules |
| Retrying commands always emits a new event | Duplicates consumer actions | Deduplicate commands and check current state |
| Retrying non-idempotent listeners | Emails or stock updates execute twice | Deduplicate by event ID and guard business effects |
| Treating incomplete publication as `REJECTED` order | Confuses delivery state with business state | Track both state sources separately |
| Testing only the happy path | Misses rollback, duplicates, and out-of-order bugs | Test failure states and replay |

## 16. Hands-On Exercise

**Context:** A system has three application modules: `ordering` owns orders, `notification` sends notifications, and `analytics` stores order state for reporting. The lifecycle is `DRAFT → PENDING_STOCK → CONFIRMED/REJECTED`.

**Requirements:**

1. Draw the state machine and list required prior/post states for each action.
2. Define `OrderConfirmed` without a `status` field and `OrderStatusChanged` with `previousStatus`, `newStatus`, and `aggregateVersion`.
3. Write constructor validation for all required fields of `OrderStatusChanged`.
4. Build a service using conditional updates to confirm orders; emit events only when the transition succeeds.
5. Write an `@ApplicationModuleListener` in `notification` that sends confirmations only when the contract permits, guarding against duplicate effects.
6. In `analytics`, simulate receiving `OrderStatusChanged(version=3, CONFIRMED)` before `OrderStatusChanged(version=2, PENDING_STOCK)`; the projection must retain the latest version.
7. Trigger a failure in an after-commit listener and resubmit the publication; demonstrate that the publisher's `CONFIRMED` status does not roll back automatically.
8. Run `ApplicationModules.of(ShopApplication.class).verify()` to ensure consumers do not depend on `internal` repositories.

**Check Questions:** If an event named `OrderConfirmed` has payload status `PENDING_STOCK`, whose bug is it? If a listener sends an email successfully but fails to mark the publication complete, what state must retries protect? If `analytics` must audit every transition, may it skip all events carrying a lower version than the latest processed version?

**Completion Criteria:** Learners can explain preconditions, postconditions, and required payload state; know when a status field is mandatory; implement invariant-enforcing publishers, idempotent listeners, and versioned projections; and clearly separate business state from publication status.

## 17. Key Takeaways

"Required state" in an event contract is **an exact commitment about a single business change**. Dedicated events such as `OrderConfirmed` can imply status without a `status` field; generic events such as `OrderStatusChanged` must transmit the necessary state for consumers to interpret correctly. With Spring Modulith, publishers must establish valid transitions inside a transaction, after-commit listeners must treat events as point-in-time facts, and modules must protect state against retries, duplicates, and out-of-order delivery using versions, idempotency, the Event Publication Registry, testing, and observability.

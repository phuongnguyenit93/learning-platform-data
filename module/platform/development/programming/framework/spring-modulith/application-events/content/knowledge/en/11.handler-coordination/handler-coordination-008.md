# Fan-in Events: Converging Multiple Signals into One Business Process

## 1. What is a fan-in event?

In event-driven architecture, **fan-out** is the pattern where **one event triggers multiple consumers**. Conversely, **fan-in** is the pattern where **multiple events or multiple event sources converge on one coordinating component** to make the next decision. That converging component may be called an *aggregator*, *process manager*, or *coordinator*, depending on workflow responsibilities and complexity.

Example in an ordering application:

- The `inventory` module confirms stock reservation and publishes `InventoryReserved`.
- The `payments` module confirms payment authorization and publishes `PaymentAuthorized`.
- The `fulfillment` module moves an order to shipment preparation only when **both signals for the same order** have been recorded.

```mermaid
flowchart LR
    I["inventory<br/>InventoryReserved"] --> F["fulfillment<br/>Fan-in coordinator"]
    P["payments<br/>PaymentAuthorized"] --> F
    F -->|"Both conditions met"| R["FulfillmentReady"]
    R --> S["Prepare shipment"]
```

Fan-in **does not mean** Spring automatically waits for all events, or that listeners execute in a deterministic order. It is an **application-designed coordination rule**, implemented by handlers updating a shared, verifiable business state.

Within `SPRING_MODULITH_APPLICATION_EVENTS`, fan-in demonstrates how to use application events to reduce direct coupling between modules while raising practical requirements around publishers, post-commit listeners, the Event Publication Registry, retries, idempotency, testing, and observability.

> **Core idea:** Each event announces "one piece of work is done"; the coordinator records finished pieces, determines whether they belong to **the same workflow**, and emits the outcome event only when the join condition is satisfied.

## 2. How do fan-in, fan-out, and event chains differ?

| Interaction pattern | Structure | Example | Key concerns to manage |
| --- | --- | --- | --- |
| **Fan-out** | One publisher → many listeners | `OrderPlaced` to inventory, payments, notifications | Each consumer has its own responsibility and completion status |
| **Fan-in** | Many signals → one coordinator | `InventoryReserved` and `PaymentAuthorized` both contribute to order state | Correlation, aggregated state, duplicates, and missing signals |
| **Event chain** | Event A → processing → event B | `OrderPlaced` → `PaymentRequested` → `PaymentAuthorized` | Workflow dependencies, mid-chain failures, and end-to-end latency |
| **Request/response** | One request → one immediate result | Order placement calls credit-limit API before confirming | Synchronous outcome and explicit transaction boundary |

A single workflow can combine several patterns. `OrderPlaced` initially **fans out** to inventory and payments. Then `InventoryReserved` and `PaymentAuthorized` **fan in** at `fulfillment`. Finally, `FulfillmentReady` can **fan out** again to shipment-preparation or notification listeners.

```mermaid
flowchart LR
    O(("OrderPlaced")) --> I["inventory"]
    O --> P["payments"]
    I --> IR(("InventoryReserved"))
    P --> PA(("PaymentAuthorized"))
    IR --> F["fulfillment coordinator"]
    PA --> F
    F --> FR(("FulfillmentReady"))
    FR --> D["shipping"]
    FR --> N["notifications"]
```

What distinguishes fan-in is the **join condition**. If any arriving event suffices to proceed, that is an OR condition; if all expected events are needed, that is an AND condition; more complex cases may require a minimum count, success threshold, or time-window aggregation.

## 3. Expressing the convergence condition in business terms

For the shipment-preparation workflow, an illustrative condition is:

```text
ReadyForFulfillment(orderId)
    = InventoryReserved(orderId)
      AND PaymentAuthorized(orderId)
      AND NOT Cancelled(orderId)
```

The two signals are **necessary conditions**; checking for order cancellation is an additional workflow constraint. Receiving both events does not unconditionally permit shipping: cases such as voided payments, expired stock reservations, or cancelled orders must be designed according to real business rules.

Minimal state table before considering cancellation or expiration:

| Inventory reserved? | Payment authorized? | Coordinator state | Action |
| --- | --- | --- | --- |
| No | No | `WAITING` | Do not emit readiness event yet |
| Yes | No | `WAITING_PAYMENT` | Wait for payment signal |
| No | Yes | `WAITING_INVENTORY` | Wait for inventory signal |
| Yes | Yes | `READY` | Emit `FulfillmentReady` **once** for this convergence |

Do not let either handler independently emit `FulfillmentReady` upon seeing "my signal arrived," because that does not prove the other signal arrived. Both handlers must operate against **the same aggregated state keyed by business identity**.

### 3.1. Correlation keys matter more than event order

Two events belong to the same workflow when they can be matched via a meaningful key—here `orderId`. `eventId` identifies **a single event occurrence** and helps deduplicate; it cannot replace `orderId` when joining two different event types from two different modules.

| Field | Role in fan-in | What NOT to infer |
| --- | --- | --- |
| `orderId` | Grouping key and lookup key for aggregated state | Does not prove the event wasn't redelivered |
| `eventId` | Identifies one event for deduplication and log inspection | Not a shared ID for the whole workflow |
| `occurredAt` | Timestamp when the publisher recorded the business event | Not strict arrival order or commit order |
| `correlationId` (if present) | Links steps of a broader workflow | Not automatically `orderId` or trace ID |
| `aggregateVersion` (if present) | Helps detect stale state or out-of-order events for one aggregate | Does not replace concurrency control in the coordinator |

In multi-tenant systems, the convergence key may actually need `(tenantId, orderId)` rather than `orderId` alone. Multiple reservation attempts or payment retries for **the same order** may also require `attemptId` or `reservationId`; omitting them can accidentally pair a stale-attempt signal with a new-attempt signal.

## 4. Designing stable event contracts between modules

Suppose `inventory` and `payments` are two application modules in Spring Modulith. They publish facts **that happened** rather than passing internal services or entities to the coordinator.

Inventory module contract:

```java
// inventory/events/InventoryReserved.java
package com.example.shop.inventory.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record InventoryReserved(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public InventoryReserved {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

Payments module contract:

```java
// payments/events/PaymentAuthorized.java
package com.example.shop.payments.events;

import java.time.Instant;
import java.util.Objects;
import java.util.UUID;

public record PaymentAuthorized(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {

    public PaymentAuthorized {
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(orderId, "orderId");
        Objects.requireNonNull(occurredAt, "occurredAt");
    }
}
```

These `record`s carry only immutable IDs and timestamps. This minimal contract fits when the coordinator only needs **completion signals**. If business logic must distinguish multiple payment or reservation attempts, add the attempt ID to both the data model and correlation key instead of silently merging every attempt under `orderId`.

If events reside in an `events` subpackage, expose them as a named interface in each module:

```java
// inventory/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.inventory.events;
```

```java
// payments/events/package-info.java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.payments.events;
```

The `fulfillment` module only needs permission to depend on those event contracts:

```java
// fulfillment/package-info.java
@org.springframework.modulith.ApplicationModule(
    allowedDependencies = {
        "inventory::events",
        "payments::events"
    }
)
package com.example.shop.fulfillment;
```

Thus `fulfillment` cannot directly import `inventory.internal.StockRepository` or `payments.internal.PaymentEntity`. Dependencies can be verified via `ApplicationModules.of(ShopApplication.class).verify()`. **Allowed dependencies** enforce source-code boundaries; they do not define AND conditions, store state, or automatically deduplicate events.

## 5. Publishers are responsible for emitting facts after business changes

A publisher can persist its own module's data and emit the event in the same transaction:

```java
// Excerpt in inventory.internal.StockReservationService.
@Transactional
public void reserveForOrder(UUID orderId) {
    stockRepository.reserve(orderId);

    events.publishEvent(new InventoryReserved(
        UUID.randomUUID(),
        orderId,
        clock.instant()
    ));
}
```

Similarly, the payments module publishes `PaymentAuthorized` only after establishing **successful payment authorization**:

```java
// Excerpt in payments.internal.PaymentService.
@Transactional
public void markAuthorized(UUID orderId) {
    paymentsRepository.markAuthorized(orderId);

    events.publishEvent(new PaymentAuthorized(
        UUID.randomUUID(),
        orderId,
        clock.instant()
    ));
}
```

In both excerpts, `events` is `ApplicationEventPublisher` and `clock` is an injected `java.time.Clock`; repositories are assumed module-internal components. This code focuses on **event-publishing semantics**, not a complete runnable application.

Neither publisher **needs to know how many handlers `fulfillment` has** or call the coordinator's API. Static dependencies exist on the consumer side because the coordinator imports the publishers' event types.

**Transaction note:** Calling `publishEvent(...)` inside a `@Transactional` method does not automatically wait for commit. A plain `@EventListener` may run before the transaction commits; a listener configured with `AFTER_COMMIT` processes only after a successful commit. Fan-in design must choose appropriate semantics to avoid recording signals from transactions that ultimately roll back.

## 6. Two handlers forwarding signals to one coordinator

Spring Modulith provides `@ApplicationModuleListener` for writing cross-module handlers with **post-commit, asynchronous, dedicated-transaction** semantics when transaction infrastructure is properly configured. We place two distinct handlers inside `fulfillment`, both delegating to the same component that manages convergence state.

```java
// fulfillment/internal/FanInListeners.java
package com.example.shop.fulfillment.internal;

import com.example.shop.inventory.events.InventoryReserved;
import com.example.shop.payments.events.PaymentAuthorized;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class FanInListeners {

    private final OrderReadinessCoordinator coordinator;

    FanInListeners(OrderReadinessCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @ApplicationModuleListener
    void onInventoryReserved(InventoryReserved event) {
        coordinator.inventoryReserved(event.eventId(), event.orderId());
    }

    @ApplicationModuleListener
    void onPaymentAuthorized(PaymentAuthorized event) {
        coordinator.paymentAuthorized(event.eventId(), event.orderId());
    }
}
```

`OrderReadinessCoordinator` is an **application-built internal service**, not a built-in Spring Modulith class. Both handlers merely **translate events into signals** and hand off state updates to the same coordinator without assuming one event suffices to complete the workflow.

Do not use listener registration order or method names as a coordination tool. Both callbacks can run on different threads; `PaymentAuthorized` can easily arrive **before** `InventoryReserved`. When retries occur, one handler can also be invoked multiple times with the same `eventId`.

Sequence diagram when the two events arrive in arbitrary order:

```mermaid
sequenceDiagram
    participant I as inventory
    participant P as payments
    participant F as fulfillment coordinator
    participant D as Persistent readiness state
    P-->>F: PaymentAuthorized(orderId=O1)
    F->>D: Mark paymentReady
    D-->>F: Conditions not yet met
    I-->>F: InventoryReserved(orderId=O1)
    F->>D: Mark inventoryReady
    D-->>F: Both signals received
    F-->>F: Publish FulfillmentReady(O1) once
```

The transactions of `inventory`, `payments`, and `fulfillment` are separate business transactions. Fan-in does not create an atomic transaction spanning all three modules.

## 7. Persist convergence state durably, not just in memory

A common design mistake is keeping two flag fields inside a singleton Spring bean:

```java
// DO NOT use in an application with multiple orders or recovery needs:
private boolean inventoryReady;
private boolean paymentReady;
```

This design has at least three flaws: **mixing state across orders**, **losing state on application restart**, and **race conditions under concurrent listener execution**. Even using `ConcurrentHashMap<UUID, State>` fails to solve crash recovery or coordination across multiple application instances.

Instead, the coordinator should persist a **projection state** per order in durable storage. This records "which signals have been received," **not a full copy of the tables** owned by inventory or payments.

Illustrative SQL schema:

```sql
CREATE TABLE fulfillment_readiness (
    order_id UUID PRIMARY KEY,
    inventory_ready BOOLEAN NOT NULL DEFAULT FALSE,
    payment_ready BOOLEAN NOT NULL DEFAULT FALSE,
    status VARCHAR(24) NOT NULL DEFAULT 'WAITING',
    readiness_event_id UUID,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE fulfillment_consumed_signal (
    consumer_name VARCHAR(80) NOT NULL,
    signal_type VARCHAR(80) NOT NULL,
    event_id UUID NOT NULL,
    order_id UUID NOT NULL,
    PRIMARY KEY (consumer_name, signal_type, event_id)
);
```

This schema uses PostgreSQL-style `UUID` and `TIMESTAMP WITH TIME ZONE` types; adjust syntax for other databases. The **owner** of both tables is `fulfillment`. Neither `inventory` nor `payments` should import the corresponding repositories or write to these tables.

Each `fulfillment_readiness` row represents:

- `order_id`: convergence key for one order workflow.
- `inventory_ready`, `payment_ready`: signals confirmed to the coordinator.
- `status`: aggregated state such as `WAITING`, `READY`, `CANCELLED`, or `EXPIRED` when the domain has those branches.
- `readiness_event_id`: ID of the **outcome event** `FulfillmentReady` created upon first transitioning to READY; preserved to aid recovery and reconciliation.
- `updated_at`: timestamp when coordinator state was updated, **not** when source signals were emitted.

`fulfillment_consumed_signal` detects whether **a source event has already been processed by the coordinator**. Its key combines consumer, signal type, and event ID so processing contexts never collide. Simpler implementations might use `orderId` as a per-step deduplication key, though you must distinguish receiving the same event again from receiving a **new event** for the same order.

### 7.1. A transition must be recorded atomically

Processing a signal consists of these steps, which logically belong in **the same coordinator transaction**:

1. Look up or create the state row keyed by `orderId`, using appropriate locking/concurrency control.
2. Check whether the source event has already been recorded. If so, exit **without emitting an extra outcome event**.
3. Mark the arrived signal (`inventoryReady` or `paymentReady`).
4. If all conditions are met and READY has not been reached before, record READY state and generate a stable `readinessEventId`.
5. Publish `FulfillmentReady` within the coordinator's transaction, with downstream listeners designed to run post-commit.
6. Commit the state, deduplication record, and related publication within the configured transaction boundary.

If the transaction fails, the state updates and deduplication row inside that transaction must roll back as well. When the source event is redelivered, the coordinator can retry without getting stuck marked "received" despite unfinished writes.

**Important point:** There is no end-to-end exactly-once guarantee from these steps alone. Publishing `FulfillmentReady` inside the transaction can only be recovered reliably for transactional listeners when the Event Publication Registry and matching persistence are configured properly; if an external broker is involved, evaluate delivery mechanisms at the integration boundary as well.

## 8. Implementing the coordinator idempotently

A small domain class can encapsulate the two-signal convergence rule. The following intentionally separates state logic from persistence:

```java
// fulfillment/internal/ReadinessState.java
package com.example.shop.fulfillment.internal;

import java.util.Objects;
import java.util.UUID;

enum Signal {
    INVENTORY_RESERVED,
    PAYMENT_AUTHORIZED
}

final class ReadinessState {
    private boolean inventoryReady;
    private boolean paymentReady;
    private boolean readyEmitted;
    private UUID readinessEventId;

    // Returns true exactly once when both conditions are met.
    boolean apply(Signal signal) {
        switch (signal) {
            case INVENTORY_RESERVED -> inventoryReady = true;
            case PAYMENT_AUTHORIZED -> paymentReady = true;
        }

        if (inventoryReady && paymentReady && !readyEmitted) {
            readyEmitted = true;
            return true;
        }
        return false;
    }

    void storeReadinessEventId(UUID eventId) {
        if (!readyEmitted || readinessEventId != null) {
            throw new IllegalStateException("Invalid readiness transition");
        }
        readinessEventId = Objects.requireNonNull(eventId, "eventId");
    }
}
```

This is **minimal logic for a single convergence**, without cancellation, expiration, or payment reauthorization. In a real application, this state must map to a persisted entity locked by `orderId`; a transient in-memory `ReadinessState` instance is insufficient for durability.

The coordinating service might have an illustrative shape like this:

```java
// fulfillment/internal/OrderReadinessCoordinator.java (sketch)
package com.example.shop.fulfillment.internal;

import com.example.shop.fulfillment.events.FulfillmentReady;
import java.time.Clock;
import java.util.UUID;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
class OrderReadinessCoordinator {

    private final ReadinessStore states;
    private final ProcessedSignalStore processed;
    private final ApplicationEventPublisher events;
    private final Clock clock;

    OrderReadinessCoordinator(
            ReadinessStore states,
            ProcessedSignalStore processed,
            ApplicationEventPublisher events,
            Clock clock) {
        this.states = states;
        this.processed = processed;
        this.events = events;
        this.clock = clock;
    }

    @Transactional
    public void inventoryReserved(UUID eventId, UUID orderId) {
        accept(eventId, orderId, "INVENTORY_RESERVED",
                Signal.INVENTORY_RESERVED);
    }

    @Transactional
    public void paymentAuthorized(UUID eventId, UUID orderId) {
        accept(eventId, orderId, "PAYMENT_AUTHORIZED",
                Signal.PAYMENT_AUTHORIZED);
    }

    private void accept(
            UUID eventId, UUID orderId, String source, Signal signal) {
        // Create if missing and acquire synchronized lock on state by orderId.
        var state = states.getOrCreateAndLock(orderId);

        // Insert into DB with unique key; returns false if already processed.
        if (!processed.recordIfAbsent(
                "FULFILLMENT", source, eventId, orderId)) {
            return;
        }

        if (state.apply(signal)) {
            UUID readinessEventId = UUID.randomUUID();
            state.storeReadinessEventId(readinessEventId);
            events.publishEvent(new FulfillmentReady(
                    readinessEventId, orderId, clock.instant()));
        }
    }
}
```

**This is an architectural sketch, not a standalone compilable/runnable sample:** `ReadinessStore`, `ProcessedSignalStore`, and persistence mapping for `ReadinessState` must be implemented by the application. Methods like `getOrCreateAndLock` and `recordIfAbsent` represent **mandatory contracts for atomicity and locking**, not built-in Spring Modulith APIs. The `readinessEventId` field must also be persisted in the same transaction.

Outcome event owned by `fulfillment`:

```java
// fulfillment/events/FulfillmentReady.java
package com.example.shop.fulfillment.events;

import java.time.Instant;
import java.util.UUID;

public record FulfillmentReady(
        UUID eventId,
        UUID orderId,
        Instant occurredAt) {
}
```

If other modules need to listen to `FulfillmentReady`, expose it via `fulfillment`'s root API or a named interface. Generating `readinessEventId` must happen only on the first transition; if an old publication is replayed, reuse **that exact created event ID** rather than minting a new event because of a retry.

### 8.1. Why is concurrency locking mandatory?

Suppose `InventoryReserved` and `PaymentAuthorized` for the same `orderId` arrive nearly simultaneously:

```text
Thread A reads inventoryReady=false, paymentReady=false
Thread B reads inventoryReady=false, paymentReady=false
Thread A updates inventoryReady=true
Thread B updates paymentReady=true from stale record
Result: lost update or missed READY transition.
```

Another scenario: both threads read a record where both flags are already `true` yet `readyEmitted=false`, and both emit `FulfillmentReady`. A heap boolean or simple `if` check **does not guarantee** a one-time state transition under concurrency.

Choose and test one strategy:

- **Pessimistic locking:** lock the coordinator row for `orderId` inside the transaction before mutating; ensure initial row creation uses an *atomic upsert* or equivalent lock.
- **Optimistic locking:** use a version (`@Version` or equivalent), detect conflicts, and retry **the entire transaction** per policy.
- **Atomic conditional update:** update state and flip `readyEmitted` from false to true using an atomic SQL condition.

For new orders that do not yet have a readiness row, `SELECT ... FOR UPDATE` alone is insufficient because **there is no row to lock**. Resolve the race when two handlers create the row concurrently—for example via a unique key combined with upsert or repository retry logic. Without handling this case, fan-in can still fail even if subsequent steps lock the row.

### 8.2. Distinguishing two layers of idempotency

| Layer | What it guards against | Suggested key |
| --- | --- | --- |
| **Signal receipt** | Same `InventoryReserved` or `PaymentAuthorized` being redelivered | `(consumer, signalType, eventId)` |
| **Outcome transition** | Multiple handlers simultaneously observing "conditions met" and emitting duplicate outcomes | `orderId` lock plus atomic READY flag/transition |

You cannot rely solely on `eventId` to avoid emitting `FulfillmentReady` twice: `InventoryReserved` and `PaymentAuthorized` are **two different events** with different IDs, and both can run concurrently. Nor can you rely on an in-memory `readyEmitted` flag for deduplication across application restarts.

## 9. Arrival order, error handling, and time windows

Fan-in must treat **arrival order as unguaranteed**, unless the application has additional design enforcing it. Even if `InventoryReserved` is emitted first, `PaymentAuthorized` can still reach the coordinator first due to transaction timing, async scheduling, retries, or multiple application instances.

Correct rules in our example do not depend on which event arrives first:

```text
InventoryReserved(O1) -> PaymentAuthorized(O1) => READY(O1)
PaymentAuthorized(O1) -> InventoryReserved(O1) => READY(O1)
PaymentAuthorized(O1) -> PaymentAuthorized(O1) -> InventoryReserved(O1)
    => READY(O1) exactly once
```

### 9.1. Missing signals must not be treated as immediate failure

If inventory reserved stock but payment has not finished, the coordinator should remain in a waiting state and enforce a **deadline** per business policy. For example:

- `WAITING_PAYMENT`: neither success nor failure concluded yet.
- `PAYMENT_REJECTED`: an explicit business-failure event arrived; reserved stock must be released.
- `EXPIRED`: allowed window elapsed without all signals arriving; may require cancelling requests, releasing resources, or alerting.
- `CANCELLED`: order was cancelled; late signals must not automatically resurrect READY state.

"Not seeing an event for 15 minutes" **does not automatically generate a timeout event**. You need a deadline checker or an appropriate scheduler/timeout mechanism that persists transitions idempotently. Deadlines must reflect business needs rather than arbitrarily treating all late events as errors.

### 9.2. Failure, withdrawal, and replacement signals

Events like `PaymentDeclined` and `InventoryReservationFailed` are **separate business events** from `PaymentAuthorized` and `InventoryReserved`. If payment is declined, the system can:

1. Transition the workflow to a failed state or bounded retry state.
2. Request compensation: release reserved stock, void any active payment authorization.
3. Mint a new `attemptId` if retrying; never mix failure or success signals from an old attempt into a new attempt.

If `FulfillmentReady` already triggered shipping, cancelling the order afterward cannot be handled by **deleting an already-published event**. You need reversal/compensation policies or a follow-up state transition (such as `FulfillmentCancellationRequested`) that inspects the actual execution stage.

### 9.3. Do not use raw event counts as a condition

An anti-pattern is "received two messages for this order, so mark READY." Those two messages might be **two deliveries of the same `InventoryReserved`**, while `PaymentAuthorized` never arrived. The coordinator must identify **distinct signal types and validated states**, not merely count callback invocations.

## 10. Event Publication Registry, retries, and multi-stage fan-in

In Spring Modulith, `@ApplicationModuleListener` is designed for cross-module handlers running post-commit in a dedicated transaction when properly configured. This prevents the coordinator from acting on a source transaction that ultimately rolls back.

However, there are **two independent event hops** to track:

1. `inventory` or `payments` emits source events to `fulfillment`.
2. Once conditions are met, `fulfillment` emits `FulfillmentReady` to shipping or notifications.

If a first-hop handler fails, fan-in state may lack a signal even though the publisher committed. If the second hop fails, coordinator state may have moved to READY while downstream has not yet processed `FulfillmentReady`.

```mermaid
sequenceDiagram
    participant I as inventory
    participant P as payments
    participant R as Publication Registry
    participant F as fulfillment
    participant S as shipping
    I->>R: InventoryReserved(O1)
    P->>R: PaymentAuthorized(O1)
    R-->>F: Both post-commit signals
    F->>F: Persist readiness and dedup in transaction
    F->>R: publish FulfillmentReady(O1)
    F-->>F: Commit coordinator transaction
    R-->>S: Deliver FulfillmentReady post-commit
    alt Shipping succeeds
        S-->>R: Publication completed
    else Shipping fails
        Note over R,S: Must monitor and reprocess publication
    end
```

The diagram **assumes** the Event Publication Registry is integrated with an appropriate store and listeners are tracked by the registry. In practice, registering publications, marking completion, and republishing are handled by framework/infrastructure mechanisms rather than modules manually calling a registry API for every arrow.

The registry tracks incomplete publications and supports recovery policies. Nevertheless:

- Do not assume every synchronous `ApplicationListener` gets durable publications in the registry.
- Do not assume merely adding `@ApplicationModuleListener` provides scheduled automatic retries out of the box. Storage, reprocessing triggers, and Spring Modulith version behavior must be verified.
- The registry does not understand that "received one event" differs from "received **both** events." Fan-in conditions belong to the **coordinator and its dedicated state store**.
- The registry does not resolve **business** failures like declined payments or out-of-stock errors. Those require failure events, timeouts, and compensation workflows.

**Commit/publish failure note:** When the coordinator updates `READY` and publishes `FulfillmentReady`, publication tracking must participate in the transaction properly to close crash windows between state persistence and downstream execution. If publishing to an external broker or service, also evaluate integration events, outbox/externalization, and send/receive acknowledgments. End-to-end exactly-once guarantees cannot be inferred from a `readyEmitted` flag alone.

### 10.1. A source event retry can happen after READY

Suppose both events already produced `FulfillmentReady(O1)`, and then an `InventoryReserved(O1)` publication is redelivered because completion tracking failed. With proper design:

1. `ProcessedSignalStore` recognizes that `eventId` was already recorded; the handler exits without mutating state.
2. If for some reason there is a **new event ID representing the same business signal**, `inventoryReady` is already true and the `READY` transition is already marked, so `FulfillmentReady` is not emitted again.
3. Never mint a new `readinessEventId` simply because a source event was replayed.

That is why **both event deduplication and a durable state transition** are needed. Transport-level deduplication does not replace business-level idempotency.

## 11. Observing a converging workflow

Fan-in is harder to diagnose than a single listener because source events may have succeeded in both upstream modules while the coordinator is still waiting due to delivery errors, correlation mismatches, or an incomplete business branch.

Observability data to capture:

| Subject | Data to observe | Question answered |
| --- | --- | --- |
| Each source event | `eventId`, `orderId`, `eventType`, `occurredAt` | Which event was emitted, for which order? |
| Fan-in handler | Receiving module, signal name, processing time, dedup outcome | Was a new signal received or an old event replayed? |
| Readiness record | `orderId`, received flags, status, deadline, updated timestamp | Which condition is still missing? |
| Outcome event | `readinessEventId`, `orderId`, READY transition timestamp | Has the outcome event been emitted? |
| Publication registry | Incomplete publication count, wait duration, retry count | Which event is stuck at which delivery hop? |
| Operational workflow | READY transition rate, latency from first signal to READY, timeout/cancel counts | Is the workflow bottlenecked? |

Use structured logs, Micrometer metrics, and distributed tracing where needed. Domain `correlationId` should be propagated under an explicit policy; do not assume a trace ID can serve as a fan-in key or deduplication key when listeners rerun in another execution session.

In operations, alert on stale `WAITING_PAYMENT`/`WAITING_INVENTORY` records or long-incomplete publications. Do not log full entities or sensitive payment data for diagnostics; record only genuinely needed IDs, states, and failure reasons.

## 12. Testing fan-in: state, transactions, and concurrency

### 12.1. Unit testing pure convergence logic

With `ReadinessState` from Section 8, you can verify that events arriving in either order produce only one READY transition:

```java
package com.example.shop.fulfillment.internal;

import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class ReadinessStateTest {

    @Test
    void paymentThenInventoryBecomesReadyExactlyOnce() {
        var state = new ReadinessState();

        assertFalse(state.apply(Signal.PAYMENT_AUTHORIZED));
        assertTrue(state.apply(Signal.INVENTORY_RESERVED));
        assertFalse(state.apply(Signal.INVENTORY_RESERVED));
        assertFalse(state.apply(Signal.PAYMENT_AUTHORIZED));
    }

    @Test
    void inventoryThenPaymentAlsoBecomesReadyExactlyOnce() {
        var state = new ReadinessState();

        assertFalse(state.apply(Signal.INVENTORY_RESERVED));
        assertTrue(state.apply(Signal.PAYMENT_AUTHORIZED));
        assertFalse(state.apply(Signal.PAYMENT_AUTHORIZED));
    }
}
```

This test verifies only **the AND rule inside one state object**. It does not prove database persistence is safe against concurrency or crashes. Harder parts must be verified at the integration level.

### 12.2. Test matrix for the full fan-in flow

| Scenario | Expected outcome |
| --- | --- |
| `InventoryReserved` arrives, then `PaymentAuthorized` | Transitions READY and emits one `FulfillmentReady` |
| `PaymentAuthorized` arrives before `InventoryReserved` | Identical outcome to the reverse order |
| Only one event type arrives | Stays waiting; does not emit READY |
| Same source `eventId` is redelivered | Does not alter business outcome; dedup works |
| Two different events represent the same completion step | Does not emit READY multiple times |
| Interleaved orders, e.g., O1 and O2 | Joins events strictly by `orderId` without mixing signals |
| Source transaction rolls back | `AFTER_COMMIT` listener does not record the source signal |
| Fan-in listener fails then retries | Failed transaction rolls back; reprocessing applies signal accurately |
| Two listeners run concurrently for the same `orderId` | No lost updates, no double emission; tests locking/optimistic retries |
| Same event hits two application instances | Storage/unique keys prevent duplicates without relying on JVM locks |
| One signal fails or arrives past deadline | Applies failure/timeout state and compensation per policy |
| Downstream `FulfillmentReady` fails | Incomplete publication can be tracked/recovered via configured infrastructure |

Spring Modulith provides `@ApplicationModuleTest` for module testing. Combine `ApplicationModules.verify()` boundary checks, publisher/listener tests, and real transaction tests.

When testing async listeners, do not rely on a fixed `Thread.sleep(...)` and assume listeners have finished. Use await conditions or event-testing utilities suited to your version, and ensure publisher transactions **genuinely commit** when testing `AFTER_COMMIT`. A test method with default rollback may prevent listeners from firing.

### 12.3. Concurrency tests must use real storage

Sequential unit tests for `ReadinessState.apply(...)` do **not** test two threads writing the same row simultaneously. Test concurrency against a real database/store with:

- Two concurrent transactions updating readiness for the same `orderId`.
- Two concurrent transactions creating a readiness row **when it does not yet exist**.
- Two writes of the same `(consumerName, signalType, eventId)` from different workers.
- Optimistic lock or unique constraint conflicts and transaction retry logic.
- Simulated crashes between state persistence and publication processing under safely reproducible conditions.

Fan-in can be declared reliable only when **durable state, concurrency locking, and publication reliability** are tested together—not merely when two isolated handlers run successfully.

## 13. Design mistakes to avoid

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| One bean holding two shared booleans for all orders | Mixes state across orders; loses data on restart | Persist readiness keyed by business key |
| Incrementing a counter after two callbacks | Duplicate events satisfy threshold falsely | Store **signal types** and deduplicate by ID |
| Using `eventId` as the join key across two event types | Two valid source events never share an ID | Use `orderId` or business correlation key |
| Assuming `InventoryReserved` always arrives first | Reordering causes failures or dropped signals | Design order-independent transitions |
| Relying on `synchronized` for uniqueness | Does not protect multiple instances or restarts | Unique constraints, DB locks, or atomic updates in storage |
| Both handlers emitting READY upon seeing both flags | Race causes double emission | Enforce **atomic** READY transition |
| Treating late events as success after cancellation | Ships cancelled orders | State machine with terminal states and late-signal policy |
| No timeouts or alerts | Workflows hang forever when one branch is missing | Persisted deadlines, periodic checks, and compensation |
| Relying on the registry to evaluate AND conditions | Registry tracks publications, not business conditions | Coordinator persists dedicated fan-in state |
| Publishing outcomes to a broker with no failure plan | Crashes or lost acks cause missing/duplicate messages | Design publication/outbox, acks, retries, and idempotency |

## 14. When should you use fan-in?

**Consider fan-in** when multiple modules execute independent steps, a downstream step needs their combined result, and the workflow allows steps to finish at different times. It fits preparing shipment after payment and inventory reservation, generating reports from multiple sources, or triggering an action once enough confirmations arrive.

**Do not use fan-in merely to avoid a synchronous API** if the user needs an immediate answer, an atomic transaction is required for the whole decision, or a single component truly owns the entire workflow. When recovery, timeouts, compensation, and ordering become complex, an explicit stateful process manager/saga is preferable to scattered listeners and booleans.

### Implementation checklist

1. Define the convergence condition in business language: AND, OR, N-of-M, or time-windowed.
2. Choose the **business correlation key** (`orderId`, plus `attemptId`/`tenantId` when needed) to join signals accurately.
3. Publish immutable events with stable IDs and valid module APIs/named interfaces.
4. Place handlers in the module owning the combined decision, never letting them call publishers' internal repositories.
5. Persist convergence state and deduplication durably; design atomic transitions, transactions, and locking.
6. Tolerate duplicate, reordered, late, and missing events; design timeouts, failures, and compensation.
7. Emit outcome events at the right transition; configure transactional listeners, the registry, and publication recovery if needed.
8. Test state transitions, rollbacks, concurrency, retries, and observability with realistic scenarios.

### Practice exercise

The application has `OrderPlaced(O42)`, `InventoryReserved(O42)`, `PaymentAuthorized(O42)`, and `PaymentAuthorized(O43)`. Events reach the coordinator in this order:

```text
1. PaymentAuthorized(O43)
2. PaymentAuthorized(O42)
3. PaymentAuthorized(O42)  // redelivered with same eventId
4. InventoryReserved(O42)
5. InventoryReserved(O42)   // different eventId with same meaning
```

Determine the state of O42 and O43 after each step, when `FulfillmentReady(O42)` is emitted, and why it must not be emitted a second time. Then extend the exercise with O42 payment declined or order cancelled right before step 4; describe the state transitions, late-event policy, and compensation requirements.

**Remember:** Fan-in events **combine independent business facts into a new business decision**. In Spring Modulith, handlers receive events through clean module contracts, while convergence logic belongs to a coordinator with **durable state, idempotency, and concurrency control**. Choosing post-commit processing, the Event Publication Registry, retries, testing, and observability properly keeps multi-step flows from losing track when failures happen.

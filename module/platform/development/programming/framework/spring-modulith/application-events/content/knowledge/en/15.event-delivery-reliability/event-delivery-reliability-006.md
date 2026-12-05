# Out-of-Order Processing

## Lesson Objectives

In a Spring Modulith application, a producer may publish `OrderPaid` before `OrderRefunded`, yet the `reporting` or `loyalty` module **must never assume by default that it will finish processing `OrderPaid` before `OrderRefunded`**. Asynchronous listeners, separate transactions, concurrent execution, and resubmitting a failed publication can cause an older event to be processed later than a newer one.

This lesson belongs to the **Event Delivery Reliability** chapter of **SPRING_MODULITH_APPLICATION_EVENTS**, aimed at organizing inter-module communication via application events, reducing coupling, and protecting business boundaries. The direct topic is **out-of-order event processing**. Alongside publishers and listeners, this lesson connects after-commit processing, the Event Publication Registry, retries, idempotency, testing, and observability of event delivery.

After this lesson, you should distinguish **publish order**, **commit order**, **receive order**, and **completion order**; recognize what an older redelivered event looks like; choose among **additive ledgers**, **version + conditional updates**, **buffering for missing events**, **state machine guards**, and **reconciliation**; and design tests proving consumers never regress state backward.

## 1. What Is Out-of-Order Event Processing?

Consider the lifecycle of an order:

1. `OrderPlaced` — order created, `aggregateVersion = 1`.
2. `OrderPaid` — payment confirmed, `aggregateVersion = 2`.
3. `OrderRefunded` — refund confirmed, `aggregateVersion = 3`.

This is the **intended business state transition order**. The source module `orders` owns the semantics of these transitions and must enforce their preconditions. However, another module, such as `reporting`, may receive or complete reactions in the order `3 → 2`, especially when event 2 fails and gets retried.

~~~mermaid
sequenceDiagram
    participant Orders as orders / Producer
    participant Registry as Event publication
    participant Reporting as reporting / Consumer

    Orders->>Registry: OrderPaid (v2)
    Orders->>Registry: OrderRefunded (v3)
    Registry-->>Reporting: Deliver OrderPaid (v2)
    Reporting--xRegistry: Transient error, incomplete
    Registry-->>Reporting: Deliver OrderRefunded (v3)
    Reporting->>Reporting: Process v3
    Registry-->>Reporting: Resubmit OrderPaid (v2)
    Note over Reporting: V2 arrives after V3
~~~

This diagram illustrates a **possible occurrence**, not claiming Spring Modulith always reverses order. Even when events are emitted sequentially, asynchronous listener execution and retries do not necessarily preserve that sequential order.

If a consumer merely writes:

~~~java
// Wrong without ordering protection rules:
void on(OrderPaid event) {
    projection.setStatus("PAID");
}

void on(OrderRefunded event) {
    projection.setStatus("REFUNDED");
}
~~~

then after processing `OrderRefunded(v3)`, a late delivery of `OrderPaid(v2)` can regress the projection status back to `PAID`. Users will see the order as “paid” even though the source recorded a refund.

### Why Is This Bug Severe?

- Revenue dashboards can miscalculate because stale state updates overwrite newer ones.
- The `loyalty` module might credit points after points were already revoked.
- The `tickets` module might reissue a cancelled ticket.
- The `notifications` module might send a “payment succeeded” email very late, after the “refunded” email.
- A consumer re-receiving an event can cause **non-rollbackable external effects**, even if its database holds the right state.

Therefore, handling out-of-order is not simply sorting a list by time. It is the problem of **ensuring correctness of consumer effects** when delivery and processing schedules diverge from business order.

## 2. Four Orders to Distinguish

An event passes through multiple distinct points. Do not lump them all into “event order”.

| Order type | Determined by | Can it be reversed or differ? |
| --- | --- | --- |
| **Business / aggregate order** | State transition rules of the source module, usually with version or sequence | Must be protected by the producer under concurrent writes |
| **Publish order** | When `ApplicationEventPublisher.publishEvent(...)` is called | Can differ from commit order across competing transactions |
| **Transaction commit order** | Transaction manager / database confirming commit | Two concurrent transactions do not necessarily commit in start order |
| **Consumer receive / completion order** | Schedulers, executors, listeners, failures, retries, and consumer transactions | Can differ from publish and commit; each listener has its own timeline |

In a multi-consumer flow, `reporting` might finish `v3` before `v2`, while `notifications` finishes `v2` before `v3`. **There is no single shared completion clock across all modules.**

~~~mermaid
flowchart LR
    Source["orders: source history<br/>v1 → v2 → v3"] --> Dispatch["Spring application events<br/>After commit"]
    Dispatch --> Loyalty["loyalty<br/>v2 → v3"]
    Dispatch --> Reporting["reporting<br/>v3 → v2 (retry)"]
    Dispatch --> Notifications["notifications<br/>v2, v3 with independent latency"]
~~~

**`occurredAt` is not an ordering guarantee.** Timestamps only reflect when the producer or external source recorded the event; two events can share timestamp resolution, clocks can skew across machines, and one transaction can commit after a transaction that started later. If order is a business invariant, use a **sequence/version consistently maintained by the producer** rather than just `Instant.now()`.

## 3. Why Can Spring Modulith Encounter Out-of-Order Events?

Spring application events are an in-application mechanism, not a globally ordered queue by default. Common causes include:

### 3.1 Asynchronous Listeners

`@ApplicationModuleListener` is a Spring Modulith convenience for organizing after-commit, asynchronous reactions in dedicated transactions. When two events are published close together, they can execute on different threads or concurrently. Runtime duration, database contention, and executor scheduling can cause the later event to finish first.

~~~text
T1 commits OrderPaid(v2)     → executor starts handler v2: takes 800 ms
T2 commits OrderRefunded(v3) → executor starts handler v3: takes 20 ms

Result: handler v3 finishes before handler v2.
~~~

Never rely on listener method names, Java import order, or consumer transaction commit order to assume everything runs in strict business order.

### 3.2 Retrying or Resubmitting Old Publications

After the source transaction commits, a consumer may encounter an error. When the **Event Publication Registry** is configured with durable storage and resubmission, an incomplete publication can be redelivered while newer publications continue processing normally.

~~~text
10:00:00  OrderPaid(v2) committed, reporting failed
10:00:02  OrderRefunded(v3) committed, reporting succeeded
10:01:00  OrderPaid(v2) resubmitted
~~~

If the consumer updates projections on a “last arriving event wins” basis, `v2` overwrites `v3`. Retries **improve redelivery reliability**, but do not preserve business order by themselves.

### 3.3 Concurrent Writes at the Producer

Two requests can read an aggregate in the same old state, emit events, and race to commit. Without **optimistic locking**, **pessimistic locking**, constraints, or per-aggregate serialization at the producer, even source state order becomes ambiguous.

Assigning `aggregateVersion = 2` by incrementing a local variable is **insufficient** when two transactions can both write version 2. Versions must be allocated and persisted **in the same transaction** as the business transition, with concurrency checks and conflict retries.

### 3.4 Multiple Distribution Paths

In a real application, a consumer may receive events from an in-JVM listener, an integration adapter, or a replay pipeline. If multiple paths bring the same event to a consumer, or messages pass through external brokers/queues, delivery order depends on each path’s configuration and partitioning. Do not infer that internal Spring Modulith events are ordered like a Kafka partition or a strict FIFO queue.

### 3.5 Differences in Task Duration

An event triggering a complex report update may take longer than a subsequent event that merely flips a status. Even if listeners are invoked in order, **effect commit order** can diverge when each reaction runs in an independent transaction.

## 4. Out-of-Order Does Not Mean Duplicate

These two issues are related but require two distinct layers of defense.

| Situation | Example | Question to resolve |
| --- | --- | --- |
| **Duplicate** | `OrderPaid(E2, v2)` delivered twice | Will the effect of the same event be applied more than once? |
| **Out-of-order** | `OrderRefunded(E3, v3)` processed before `OrderPaid(E2, v2)` | Will the consumer apply a wrong transition or miss a required effect? |
| **Gap** | Consumer processed `v1`, receives `v3` without seeing `v2` | Is it allowed to apply `v3` while missing `v2`? |
| **Concurrent handling** | Two workers simultaneously receive `v2` or `v3` | Are database race conditions guarded against? |
| **Stale event** | Consumer is at `v3`, receives `v2` late | Is it ignored or investigated without regressing state? |
| **Conflicting events** | Two events with same `orderId` and `version` but different payloads | Did the producer/contract violate consistency? |

**Idempotency on `eventId` solves duplicates**, but does not solve out-of-order delivery. Conversely, a “only accept increasing version” rule prevents state regression, yet can **miss a monetary amount or side effect** if an event is skipped solely for arriving late.

You must decide clearly whether the consumer builds a **latest-state snapshot projection** or processes **individual independent effects**.

## 5. Choosing a Strategy by Business Characteristics

No single solution fits every event.

| Reaction type | Example | Design direction |
| --- | --- | --- |
| **Snapshot projection** | Sync current status, cumulative refunded total | Conditional update on newer version, if snapshot holds full info |
| **Unmissable delta** | Add/subtract revenue per transaction | Idempotent ledger per event or contiguous sequence application |
| **State machine** | `PAID → REFUNDED`, `ISSUED → CANCELLED` | Validate transition and version; never regress |
| **Irreversible effect** | Issue ticket, send email, call external provider | Check current state, idempotency, and compensation/reconciliation workflow |
| **Strict sequential processing** | Each event is a mandatory step before the next | Serialize per aggregate or explicit orchestration |
| **Rebuildable reports** | Dashboard derived from source data | Track cursor/version and provide reconciliation/rebuild jobs |

The first question should be: **If event version 3 arrives before version 2, is there enough information to produce the right result without version 2?** If yes, a newer snapshot can supersede an older one. If not, you must retain early arrivals or process them as independent effect units—never silently drop them.

## 6. Designing Versioned Contracts to Protect Ordering

A contract can include a **monotonically increasing per-aggregate version**. In the `orders` example, two public events could be:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderPaid(
        UUID eventId,
        UUID orderId,
        UUID paymentId,
        long aggregateVersion,
        BigDecimal paidAmount,
        String currency,
        Instant occurredAt
) {}
~~~

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderRefunded(
        UUID eventId,
        UUID orderId,
        UUID refundId,
        long aggregateVersion,
        BigDecimal refundedAmount,
        String currency,
        Instant occurredAt
) {}
~~~

These contracts are owned by the `orders` module. Field roles:

| Field | Meaning | What error does it prevent? |
| --- | --- | --- |
| `eventId` | Identifies one business occurrence | Detects redelivery of the same event |
| `orderId` | Source aggregate key | Isolates processing and versions per order |
| `paymentId` / `refundId` | Actual transaction identifier | Business reconciliation, handling repeated callbacks |
| `aggregateVersion` | Consistent aggregate state transition sequence | Identifies stale events, newer events, and gaps |
| `paidAmount` / `refundedAmount` | Snapshot value of the business effect | Building ledgers or financial entries |
| `currency` | Currency unit | Prevents mixing amounts across currencies |
| `occurredAt` | Source creation time per contract | Tracing and latency measurement, **not** an ordering key |

### Is the Version Truly Reliable?

Versions must be **sequentially allocated per aggregate** by the producer, guarded within the source transaction. One approach is locking the aggregate on read, updating state and version, and publishing the event **in the same transaction**. Another is optimistic locking with failed transaction retries, emitting events only for the ultimately committed transition.

Illustrative producer algorithm (not a Spring Modulith API):

~~~text
BEGIN T1
  lock Order(orderId) or check optimistic version
  validate legal business transition
  new version = stored version + 1
  save new state and version in T1
  publish Event(orderId, new version, ...)
COMMIT T1
~~~

If the transaction rolls back, both state/version and durable publications in T1 (when the registry is properly configured) must roll back. **Do not read a JPA `@Version` before Hibernate actually flushes/updates as a post-commit version guarantee** without verifying your provider’s version-increment timing. Maintain an explicit version allocation rule and run integration tests against a real database.

### Versions Are Per-Aggregate, Not System-Wide

`OrderPaid(orderId=A, v2)` and `OrderPaid(orderId=B, v2)` can perfectly well share version 2. Consumers must compare versions scoped by **`orderId`**. Never compare against a global counter missing from the contract, nor use `eventId` UUIDs to infer sequence.

If only a subset of an aggregate’s events are published to a consumer, versions may **skip numbers** due to unrelated transitions. When sequential application is needed, either publish a **dedicated sequence for that event stream** or expose a public snapshot query for the consumer; never assume every missing version number is an event the consumer must receive.

## 7. Strategy A — Latest Snapshot Wins, Using Version

When a consumer only needs the **latest state** of an aggregate and each event carries a **complete snapshot**, the consumer can apply the highest version. For example, `OrderStateSnapshotChanged` contains:

~~~java
package com.example.shop.orders.events;

import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

public record OrderStateSnapshotChanged(
        UUID eventId,
        UUID orderId,
        long aggregateVersion,
        String currentStatus,
        BigDecimal paidTotal,
        BigDecimal refundedTotal,
        String currency,
        Instant occurredAt
) {}
~~~

This example assumes `currentStatus`, `paidTotal`, and `refundedTotal` are computed and placed into the event at the **exact same source state version**, not fetched piecemeal through non-atomic APIs.

When `OrderStateSnapshotChanged(v3)` arrives before `v2`, `reporting` can immediately update to the v3 snapshot. When v2 arrives late, the consumer sees a **lower version** and skips the update to avoid regressing state.

Illustrative SQL for an existing row:

~~~sql
UPDATE reporting_order_state
SET status = :status,
    paid_total = :paid_total,
    refunded_total = :refunded_total,
    currency = :currency,
    last_version = :incoming_version
WHERE order_id = :order_id
  AND last_version < :incoming_version;
~~~

The condition `last_version < :incoming_version` must execute **atomically in the database**, never split into an unlocked `SELECT` followed by an `UPDATE`. For non-existent rows, use conflict-safe upsert/insert preserving the same version rule, such as database-specific `ON CONFLICT` syntax.

### Why Version Matters More Than Timestamp

Suppose v3 runs at 11:00:05 and v2 retries at 11:01:00. With **latest arrival time wins**, v2 would wrongly look “newer”. Comparing versions shows `2 < 3`, proving v2 is stale so it does not overwrite.

### Conditions for Latest-Wins to Be Safe

- Events contain a **full snapshot** sufficient to reconstruct the consumer’s state, not merely a delta.
- Versions are reliably assigned per aggregate reflecting source state order.
- The consumer needs only **final state**, with no requirement to execute each intermediate side effect individually.
- Version-conditional updates are atomic under concurrent consumer threads.
- A repair path (such as reconciliation) exists if the newest event is lost or unapplicable.

**Counter-example:** if `v2` means “add 100,000 VND revenue” and `v3` means “subtract 30,000 VND refund”, **keeping only v3** loses the +100,000 VND. That is not a snapshot projection; use a delta strategy instead.

## 8. Strategy B — Independent Ledger with Commutative Additive Effects

For loyalty points or transaction-derived revenue, **arrival order sometimes does not dictate the final sum** if each effect can be represented as an independent ledger entry applied with proper additive rules.

For example, payment +100 points and refund -30 points:

~~~text
Apply paid(+100) then refund(-30) = +70
Apply refund(-30) then paid(+100) = +70
~~~

Addition is **arithmetically commutative**, but business preconditions are not automatically commutative. If “cannot deduct points before points exist”, “no negative balance”, or “refund cannot exceed paid” are invariants enforced at write time, order still matters. You must design a hold/pending policy or a ledger permitting temporary negative entries backed by reconciliation.

~~~sql
CREATE TABLE loyalty_event_ledger (
    source_event_id VARCHAR(36) PRIMARY KEY,
    order_id VARCHAR(36) NOT NULL,
    event_type VARCHAR(60) NOT NULL,
    points_delta INTEGER NOT NULL,
    source_version BIGINT NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL
);
~~~

Idea:

~~~text
on OrderPaid(E2):
    write ledger(E2, +100) if E2 does not exist yet

on OrderRefunded(E3):
    write ledger(E3, -30) if E3 does not exist yet

accrued points = SUM(points_delta) per policy
~~~

`source_event_id` guards against **duplicate events**, while `refundId` or another business key may require an extra constraint to stop the producer from emitting **multiple eventIds for the same refund**.

When using a ledger, a late older event must never overwrite a newer status snapshot back to “paid”. It merely appends **a justified business entry** per accounting/point rules.

### When a Ledger Must Not Arbitrarily Ignore Order

For tickets, “issue ticket” and “cancel ticket” cannot be treated like independent arithmetic additions. If a cancel event arrives before issuance, the consumer must avoid issuing the ticket afterward. Likewise, a sent email cannot be undone via “email -1”. When side effects are **non-commutative** or **irreversible**, use state machines, version/fencing, or wait/reconciliation workflows.

## 9. Strategy C — Sequential Application by Version and Buffering Gaps

A consumer may require **never skipping any transition**. For instance, a process manager must observe `OrderPaid(v2)` before processing `OrderRefunded(v3)`.

The consumer maintains `lastAppliedVersion` **per aggregate**:

- If `incomingVersion == lastAppliedVersion + 1`: eligible to apply as the next event.
- If `incomingVersion <= lastAppliedVersion`: check duplicate/stale and handle safely without regressing.
- If `incomingVersion > lastAppliedVersion + 1`: there is a **gap**; do not apply immediately if predecessors are required.

~~~mermaid
flowchart TD
    Start["Receive event E with aggregateVersion = v"] --> Lock["Lock state of orderId"]
    Lock --> Compare{"Compare with lastAppliedVersion"}
    Compare -->|"v = last + 1"| Apply["Apply event in transaction"]
    Apply --> Update["Save lastAppliedVersion = v"]
    Update --> Drain["Check pending event for next version"]
    Compare -->|"v <= last"| Old["Verify duplicate/stale, do not regress"]
    Compare -->|"v > last + 1"| Pending["Save pending or fail for retry"]
    Pending --> Wait["Detect gap, reconcile, await missing event"]
    Drain --> Lock
~~~

A state table and pending table might look like:

~~~sql
CREATE TABLE consumer_order_cursor (
    order_id VARCHAR(36) PRIMARY KEY,
    last_applied_version BIGINT NOT NULL
);

CREATE TABLE pending_order_event (
    event_id VARCHAR(36) PRIMARY KEY,
    order_id VARCHAR(36) NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type VARCHAR(80) NOT NULL,
    payload TEXT NOT NULL,
    first_seen_at TIMESTAMP WITH TIME ZONE NOT NULL,
    status VARCHAR(30) NOT NULL,
    UNIQUE (order_id, aggregate_version)
);
~~~

This is an **illustrative** schema. In production, consider schema versioning, payload encoding, retention, indexing, security, and **avoiding unnecessary storage of sensitive data**.

### When a Missing Version Is Detected

Suppose the cursor is at `v1` and the consumer receives `v3`. Two valid handling approaches exist with different responsibilities:

**Option 1 — Leave publication incomplete:** throw a classified `MissingPredecessor` error or fail so the listener publication stays incomplete, then retry once `v2` finishes. Use retries with **backoff** to avoid hot-looping and bound wait durations. If `v2` never arrives, alert and investigate rather than spinning forever.

**Option 2 — Accept ownership into a durable inbox/pending store:** the consumer **writes `v3` into the pending table in its own transaction**, then returns success to the listener. From this moment, **the consumer application must guarantee a worker/recovery job drains pending items**; the registry may view the publication as completed. If pending lives only in memory or lacks a drain worker, “ACK and forget” loses processing capability.

Crucially, `pending` must be persisted **before** the consumer reports acceptance. Never log “event cached” and return without durable storage.

### Locked Sequential Application Algorithm

~~~text
BEGIN consumer transaction T2
  lock consumer_order_cursor(orderId)

  if eventId already APPLIED:
      COMMIT, exit idempotently

  if incomingVersion = lastAppliedVersion + 1:
      validate business transition
      write effect + APPLIED marker for eventId
      increment lastAppliedVersion
      attempt to drain contiguous pending versions
  if incomingVersion > lastAppliedVersion + 1:
      write durable PENDING or fail intentionally to retry
  if incomingVersion <= lastAppliedVersion:
      verify event was actually processed;
      if no trace exists, raise data inconsistency alert

COMMIT consumer transaction T2
~~~

This is pseudocode, not a built-in Spring Modulith API. Transaction locks and unique constraints are critical when two listener threads handle **the same `orderId`**. Checking versions in memory before writing on two threads allows both to pass validation and corrupt state.

### A Gap Detection Trap

If the event stream only emits `OrderPaid(v2)` and `OrderRefunded(v5)`, versions v3/v4 might belong to transitions **that emit no event for this consumer**. A consumer rigidly enforcing `last + 1` will hang forever. Use a **dedicated sequence for the stream that consumer needs**, publish all relevant events, or switch to snapshots/reconciliation.

## 10. Strategy D — State Machine Guard, Never Regressing State

For a projection or ticket-issuance flow, valid transitions can be constrained:

~~~text
CREATED → PAID → REFUNDED
   |
   └────→ CANCELLED
~~~

When receiving `OrderPaid(v2)` after `OrderRefunded(v3)`, the consumer must not transition `REFUNDED → PAID` just because a handler received an older event. A state machine guard verifies **current state** and **valid version**.

Illustrative Java example for a projection that **only reflects state**, without emitting external side effects:

~~~java
enum OrderState {
    CREATED, PAID, REFUNDED, CANCELLED
}

final class OrderProjection {
    private OrderState state;
    private long lastVersion;

    // Method assumes row is already locked in consumer transaction.
    void applyPaid(long incomingVersion) {
        if (incomingVersion <= lastVersion) {
            return;
        }
        if (state != OrderState.CREATED
                || incomingVersion != lastVersion + 1) {
            throw new IllegalStateException("Missing or invalid transition");
        }
        state = OrderState.PAID;
        lastVersion = incomingVersion;
    }

    void applyRefunded(long incomingVersion) {
        if (incomingVersion <= lastVersion) {
            return;
        }
        if (state != OrderState.PAID
                || incomingVersion != lastVersion + 1) {
            throw new IllegalStateException("Missing or invalid transition");
        }
        state = OrderState.REFUNDED;
        lastVersion = incomingVersion;
    }
}
~~~

This illustrative class is **not sufficient alone for concurrent processing**: you need locking/optimistic concurrency and transactions around reading/writing `OrderProjection`, plus classification of duplicates, gaps, bad data, and retry eligibility. It also deliberately assumes **every contiguous version has a corresponding event**. Without that assumption, adjust the sequencing design.

Do not turn every invalid transition into infinite retries. For example, `OrderRefunded` arriving for a `CANCELLED` order due to a producer rule violation requires investigation or data repair rather than blind repetition.

### Irreversible Side Effects

In a `tickets` module, `TicketIssued` arriving after `TicketCancelled` does more than corrupt a status column: it could generate a ticket code and send it to the customer. Persist an **effect key** (`reservationId` or `eventId`), re-check business status immediately prior to the side effect, enforce fencing/versions, and define policies for external actions already taken. If “never issue after cancel” is a strict invariant, synchronous coordination or a dedicated workflow may be needed instead of two independent async listeners.

## 11. Strategy E — Serialize by Aggregate, With Clear Scope

One way to reduce out-of-order execution is permitting only **one processing thread** to update consumer state for **the same `orderId`** at a time.

Infrastructure options:

- **Database lock on `orderId`** or optimistic concurrency when applying events.
- **Keyed executor/queue**: events sharing an aggregate key route to the same worker or ordered partition.
- **Broker partitioned by aggregate key** when events are externalized; verify actual semantics during retries and consumer rebalances.
- **Workflow/process manager** coordinating tightly coupled steps.

Crucially: **serialized execution does not restore order if `v2` is missing or resubmitted after `v3`**. A single-threaded worker can still receive `v3, v2` and apply them wrongly without version/transition guards. Thus serialization usually needs to pair with **version control, idempotency, and gap/recovery handling**.

Never configure the entire application to use a single global thread to “solve ordering”, as that creates a bottleneck. The goal is **per-aggregate serialization where protection is needed**, allowing independent `orderId`s to run in parallel.

## 12. Spring Modulith: Publish, After-Commit, and the Registry in Ordering Problems

The producer publishes events via `ApplicationEventPublisher` inside an active source transaction. Consumers typically use `@ApplicationModuleListener` to react after commit, asynchronously, in dedicated transactions.

### Producer and Public Contracts

Illustrative package layout:

~~~text
com.example.shop
├── orders
│   ├── events
│   │   ├── package-info.java
│   │   ├── OrderPaid.java
│   │   └── OrderRefunded.java
│   └── internal
│       └── OrderLifecycleService.java
├── loyalty
│   └── internal
│       └── LoyaltyEventListener.java
└── reporting
    └── internal
        └── OrderProjectionListener.java
~~~

In `orders/events/package-info.java`:

~~~java
@org.springframework.modulith.NamedInterface("events")
package com.example.shop.orders.events;
~~~

In `reporting/package-info.java`:

~~~java
@org.springframework.modulith.ApplicationModule(
        allowedDependencies = "orders::events"
)
package com.example.shop.reporting;
~~~

This protects **source-code dependencies**. `@NamedInterface` or `allowedDependencies` does not order event delivery, create queues, or replace idempotency.

### Consumer with Two Handlers and a Shared Processing Policy

~~~java
package com.example.shop.reporting.internal;

import com.example.shop.orders.events.OrderPaid;
import com.example.shop.orders.events.OrderRefunded;
import org.springframework.modulith.events.ApplicationModuleListener;
import org.springframework.stereotype.Component;

@Component
class OrderProjectionListener {

    private final OrderProjectionProcessor processor;

    OrderProjectionListener(OrderProjectionProcessor processor) {
        this.processor = processor;
    }

    @ApplicationModuleListener
    void on(OrderPaid event) {
        processor.applyPaid(
                event.eventId(),
                event.orderId(),
                event.aggregateVersion(),
                event.paidAmount(),
                event.currency()
        );
    }

    @ApplicationModuleListener
    void on(OrderRefunded event) {
        processor.applyRefunded(
                event.eventId(),
                event.orderId(),
                event.aggregateVersion(),
                event.refundedAmount(),
                event.currency()
        );
    }
}
~~~

`OrderProjectionProcessor` is an **illustrative** service inside `reporting`, not a Spring Modulith API. Both methods must implement one of the strategies presented: versioned snapshot, ledger, or ordered state machine. Because this example passes **per-event delta amounts**, **do not skip an older event purely by version if its monetary amount still needs to be recorded**.

With `@ApplicationModuleListener`, each handler reacts in a separate consumer transaction per standard annotation mechanics. One failing handler cannot roll back the already committed source transaction. If the consumer persists pending items or ledger entries, lock reads, deduplication checks, and effect writes must be atomic within the processing transaction.

### The Registry Assists Redelivery, Not Business Ordering

Spring Modulith’s **Event Publication Registry** tracks publications for supported transactional listeners. With a configured durable repository and proper source-transaction publishing, publications can be saved atomically with source data. If a listener does not finish, the system can detect and **resubmit** per operational strategy.

~~~mermaid
flowchart TD
    T1["T1 commits OrderPaid v2"] --> Pub2["Publication v2 for reporting"]
    T2["T2 commits OrderRefunded v3"] --> Pub3["Publication v3 for reporting"]
    Pub2 --> Fail2["Handler v2 fails, publication incomplete"]
    Pub3 --> Success3["Handler v3 invoked"]
    Fail2 --> Retry2["Resubmit v2 later"]
    Success3 --> Policy["Consumer ordering policy"]
    Retry2 --> Policy
    Policy --> Correct["No state regression or missed effects"]
~~~

The registry helps recover **incomplete deliveries**, yet provides no universal contract that events for the same aggregate always deliver in version order or commit in desired order. When retries happen, **v2 may be processed later than v3**. Consumers still must implement version guards, gap handling, idempotency, or ledgers.

Furthermore, the registry **does not guarantee exactly-once side effects**. A consumer can commit an effect and crash before publication completion is saved. Resubmitting **the same eventId** must not duplicate effects.

### Two Recovery Paths Must Be Monitored Separately

| Case | Who owns responsibility? | What to monitor? |
| --- | --- | --- |
| Listener throws before accepting ownership | Registry if configured/persisted | Incomplete publications, retries/errors |
| Consumer writes event to durable inbox/pending then returns success | Consumer itself | Pending age, gaps, drain worker, dead-letter/reconciliation |
| Consumer commits effect before registry saves completion | Both registry and consumer | Resubmission + idempotency |
| Contract invalid and unapplicable | Controlled error handling workflow | Poison events, alerts, manual repair |

Never **ACK the registry** while holding the event only in an in-memory `ConcurrentHashMap`: if the JVM stops, pending state vanishes while the registry no longer has an incomplete publication to replay.

## 13. Transaction and Idempotency Design to Prevent Race Conditions

A conceptually sound out-of-order implementation can still fail when two threads handle the same `orderId`.

Suppose `lastAppliedVersion = 1`; two threads concurrently receive `v2` and `v3`:

~~~text
Thread A reads last = 1, intends to apply v2
Thread B reads last = 1, sees gap at v3
Thread A writes v2 and commits
Thread B must re-check or persist v3 pending and drain timely
~~~

If thread B checks before thread A commits and simply discards `v3` without pending/retry, `v3` can **lose its effect** even though the event was “received”.

### Atomic Write Pattern

For an ordered delta consumer, a processing transaction may include:

1. Lock the `orderId` cursor row or use optimistic CAS.
2. Check the idempotency key for `(consumerName, eventId)`.
3. Compare version against the cursor **while holding the lock**.
4. If predecessors exist and transition is valid, write effect and advance cursor in the same transaction.
5. If missing, persist durable `PENDING` **or** fail deliberately so the registry keeps the publication incomplete.
6. Commit; a drain/reconciliation worker tracks pending items afterward.

Handle concurrency with **unique constraints** and transaction retries on conflicts. `synchronized` in a single JVM instance is insufficient across multiple app instances or rolling deployments.

### Do Not Mix Duplicate Keys with Order Keys

`eventId` prevents **reprocessing the same occurrence**. `aggregateVersion` determines **state sequence**. `paymentId`/`refundId` guards against **source business duplicates**. Each key solves a distinct problem; never use `orderId` as a unique key for a lifecycle ledger, because one order legitimately emits many events.

## 14. Error-Prone Strategies

### Pitfall 1 — “Last Arriving Event Is Latest”

~~~java
void on(OrderPaid event) {
    projection.setStatus("PAID");
}
~~~

Without a version/guard, a retried older event can overwrite newer state. Always define **per-aggregate staleness detection**, or ensure each delta records as an independent ledger entry.

### Pitfall 2 — “We Have a Timestamp, Just Sort by occurredAt”

`occurredAt` does not necessarily reflect transaction commit order, can collide, suffer clock skew, or vary in meaning across sources. Use a reliable sequence/version; use timestamps for tracing and latency measurement.

### Pitfall 3 — “Skip Everything With a Lower Version”

For **full snapshots**, skipping older versions can be right. For **deltas**, skipping v2 after v3 ran can lose revenue, points, or mandatory entries. Classify your consumer before picking a policy.

### Pitfall 4 — “Idempotency Is Enough”

Unique `eventId` only prevents duplicate delivery processing. It does not ensure `OrderRefunded` runs after `OrderPaid`, detect gaps, or guard state machines when distinct events arrive out of order.

### Pitfall 5 — “The Registry Preserves Order”

The registry tracks incomplete publications and supports recovery. Retries of older events can run after newer events finish. Never assume the registry acts as a globally ordered durable queue.

### Pitfall 6 — “Return Success on Gap and Figure It Out Later”

If a consumer keeps an event only in memory and returns success, a JVM crash loses the event while the registry stops retrying. Only ACK when the consumer **has transferred ownership to durable storage with a drain path** or actually completed the effect.

### Pitfall 7 — “Single-Thread Serialization Solves Everything”

A single-threaded worker can still receive v3 before v2. Version/gap/reconciliation and deduplication remain necessary even with one thread.

### Pitfall 8 — “Recording a Refund Entry Before Payment Is Always Wrong”

For **commutatively additive** ledgers, recording a negative refund entry before payment can still converge accurately, **if business invariants allow that temporary state**. Under rules forbidding negative points or irreversible effects, you must wait/coordinate. No single rule governs every domain.

### Pitfall 9 — “Consumer Queries Producer’s Internal Repository Directly for Speed”

This breaks Spring Modulith boundaries and may read a state inconsistent with the snapshot described by the event. For resynchronization, use a **public query API** or intentionally published snapshot events—never touch `orders.internal`.

## 15. Testing Out-of-Order: Never Depend on Random Timing

Test **pure handling logic**, **transaction/data concurrency**, and **actual delivery** in separate layers. A test that merely publishes `v2` and awaits `v3` in a happy path may never trigger the race condition you need to catch.

### Test Matrix

| Scenario | Input | Expectation |
| --- | --- | --- |
| **In order** | v1 → v2 → v3 | Final projection/ledger is accurate |
| **Reversed order** | v1 → v3 → v2 | No state regression, no missed effects |
| **Duplicate delivery** | v1 → v2 → v2 → v3 | v2 produces only one effect |
| **Permanent gap** | v1 → v3 | Pending trace remains, alert/reconciliation triggers |
| **Stale event retry** | Complete v3 then resubmit v2 | No status regression, ledger remains accurate |
| **Two events same version, different payload** | `v2-A` and `v2-B` | Version/contract violation detected, no blind overwrite |
| **Two threads, same eventId** | v2 handled concurrently | Unique constraint prevents double effects |
| **Two threads, different versions** | v2 and v3 contend for lock | Locking/CAS protects cursor and data |
| **Consumer rollback** | Failure between inbox insert and projection update | No false “processed” marker without committed effect |
| **Source rollback** | Producer publishes in T1 then rolls back | `AFTER_COMMIT` listener ignores uncommitted transition |
| **Crash before registry completion** | Effect committed, publication incomplete | Resubmit is idempotent, no duplication |
| **Forgotten pending** | Gap ages past SLA | Metrics and alerts fire |

### Unit-Testing Core Ordering Independently of Spring

Version-guard logic in a consumer can be tested directly with JUnit without depending on executors.

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;

class OrderProjectionOrderingTest {

    @Test
    void rejectsRefundWhenPaidVersionIsMissing() {
        OrderProjection projection = new OrderProjection(
                OrderState.CREATED, 1
        );

        assertThatThrownBy(() -> projection.applyRefunded(3))
                .isInstanceOf(IllegalStateException.class);

        assertThat(projection.version()).isEqualTo(1);
    }

    @Test
    void stalePaidDoesNotOverwriteRefunded() {
        OrderProjection projection = new OrderProjection(
                OrderState.CREATED, 1
        );

        projection.applyPaid(2);
        projection.applyRefunded(3);
        projection.applyPaid(2); // Retry of old event.

        assertThat(projection.status())
                .isEqualTo(OrderState.REFUNDED);
        assertThat(projection.version()).isEqualTo(3);
    }
}
~~~

`OrderProjection`, `OrderState`, `version()`, and `status()` are illustrative domain test fixtures implemented per consumer policy, not Spring Modulith classes. In the section 10 example, add necessary getters or create a dedicated fixture. The goal is **deterministically forcing out-of-order execution**, independent of thread scheduling.

### Spring Modulith Integration Testing

Use `@ApplicationModuleTest`, `PublishedEvents`, `Scenario`, and `ApplicationModules.verify()` according to your project’s versions/dependencies.

Verify at minimum:

1. Producer emits events with the right contract and version inside a source transaction that **actually commits**.
2. `@ApplicationModuleListener` runs after commit; consumer writes in its own transaction.
3. A post-commit consumer error leaves an incomplete publication when a durable registry is configured.
4. A newer event completes first; the older publication is resubmitted and the ordering policy handles it properly.
5. Duplicate `eventId` and concurrent execution are guarded by database constraints.
6. No internal packages of `orders` are accessed, verified via `ApplicationModules.verify()`.

**Avoid two traps:** `@Transactional` tests auto-roll back so `AFTER_COMMIT` listeners do not run; fixed `Thread.sleep(100)` does not prove async completion. Use real committed transactions and await business conditions with timeouts.

### Concurrency Testing Against a Real Database

An in-memory repository mock rarely catches a `SELECT exists` then insert race across two transactions. Use a production-equivalent database running multiple concurrent transactions for the same `orderId` to verify locks, unique constraints, optimistic conflicts, deadlock retries, and final state. Never conclude “concurrently safe” merely because sequential tests pass.

## 16. Observing and Troubleshooting Out-of-Order Incidents

A system with retries but no visibility into versions/gaps struggles to distinguish **a normally slow consumer** from **lost or out-of-order events**.

| Signal | Purpose |
| --- | --- |
| `eventId`, `eventType`, `orderId` | Look up individual occurrences and aggregates |
| `aggregateVersion` or `streamSequence` | Compare against consumer cursor |
| `lastAppliedVersion` | See where the consumer currently stands |
| `receivedAt`, `processedAt`, `occurredAt` | Analyze latency and redelivery timeline |
| `outOfOrderDetected` | Count of arrivals not matching the next expected version |
| `gapPendingCount`, `oldestGapAge` | Work awaiting predecessors and backlog age |
| `staleIgnored` | Count of older events blocked from regressing state |
| `duplicateSuppressed` | Count of repeated `eventId` deliveries skipped |
| `publicationIncomplete` | Incomplete publications in the registry |
| `resubmitAttempt`, `errorCategory` | Retry attempts and failure reasons |
| `reconciliationRun`, `reconciliationMismatch` | Self-healing discrepancies detected against source |

`eventId` belongs in logs or traces, **not in unbounded-cardinality metric labels**. For large aggregate volumes, apply sampling/retention rules and PII protection to detailed logs; aggregate metrics by module, handler, event type, and outcome.

### Example Investigation Runbook

A user reports that order `O-100` was refunded, yet the report still shows `PAID`:

1. Confirm the source state via `orders`’s public API, along with the committed version.
2. Look up `OrderRefunded` and `OrderPaid` by `orderId`, `eventId`, and `aggregateVersion`.
3. Inspect the registry specifically for **`reporting`’s publication**, not just `loyalty`’s publication status.
4. Check `reporting`’s `lastAppliedVersion` cursor, inbox/pending rows, and actual execution timeline.
5. Determine whether it was a stale overwrite, unfilled gap, duplicate, data error, or an unexecuted consumer.
6. Before resubmitting, confirm idempotency and inspect which effects already committed.
7. When necessary, reconcile/rebuild the projection from a public snapshot or authoritative event history.
8. Verify final state, closing pending records and alerts only after data is accurate.

Never “patch” by manually updating the status column while ignoring the ledger/cursor: the next retry can re-corrupt the projection if the ordering policy remains broken.

## 17. Reconciliation When Received Order Cannot Be Trusted

Even with versioning and a registry, a consumer still needs a way to **recover from long-missing events**, schema changes, or past bugs that skewed projections. Reconciliation compares consumer state against the authoritative source and repairs discrepancies under an explicit policy.

An illustrative workflow:

~~~mermaid
flowchart TD
    A["Periodic or on gap alert"] --> B["Fetch public snapshot from orders"]
    B --> C["Compare source version with consumer cursor"]
    C --> D{"Any discrepancy?"}
    D -->|"No"| E["Record converged state"]
    D -->|"Yes"| F{"Snapshot or ledger consumer?"}
    F -->|"Snapshot"| G["Update with version guard, never regress"]
    F -->|"Ledger"| H["Find missing entries and reconcile per transaction"]
    G --> I["Re-verify after update"]
    H --> I
~~~

**Snapshot projections** can be refreshed using latest state and source version under concurrency control. **Financial/loyalty ledgers** usually must not simply “reset total” without an audit trail; compare transaction by transaction, append audited adjustment entries, or replay from the authoritative source. Never assume “force-matching the sum in orders” suffices for accounting history.

Reconciliation should use a **public query contract** published by the producer, or authoritative event records—never break modular boundaries by importing `orders.internal.OrderRepository`. Also avoid introducing circular module dependencies when structuring reconciliation adapters.

## 18. Hands-On Exercise: Refund Arrives Before Payment

### Context

A ticketing application has four modules:

- `payments`: confirms payments and refunds, emits `PaymentCompleted`, `PaymentRefunded`.
- `tickets`: issues or cancels tickets based on payment status.
- `loyalty`: awards points or records refund adjustments.
- `reporting`: builds revenue and transaction status projections.

`payments` owns the version sequence per `paymentId` or `reservationId` as appropriate for the domain. Assume `v2` is payment completion and `v3` is refund.

### Requirements

1. **Contract:** design events with `eventId`, aggregate ID, version/sequence, payment/refund ID, amount, currency, and `occurredAt`. Clearly define which aggregate assigns versions.
2. **Producer:** publish inside the source transaction after a valid transition, allocating version atomically with data updates; never re-emit new occurrences for the same callback.
3. **Snapshot consumer:** test sending `PaymentRefunded(v3)` before `PaymentCompleted(v2)`. If payloads carry full snapshots, `reporting` retains only the newer version and never regresses.
4. **Delta consumer:** implement the revenue/points ledger with idempotency keys, deliver v3 before v2, and verify the final total is accurate per policy.
5. **Stateful consumer:** in `tickets`, build a state machine or pending gap mechanism to avoid reissuing tickets after cancellation.
6. **Gap:** consumer at v1 receives v3; persist durable pending or leave publication incomplete, then deliver v2 and drain in order.
7. **Retry:** simulate an error processing v2, let v3 run first or buffer pending; resubmit v2 and verify no duplicate effects.
8. **Concurrency:** run two transactions concurrently for the same aggregate, verifying unique constraints, row locks, or optimistic CAS.
9. **Registry:** configure a durable publication store suitable for your Spring Modulith version; inspect pending and completed listener branches.
10. **Observability:** expose `lastAppliedVersion`, gap age, stale ignored, duplicate suppressed, and incomplete publications.
11. **Reconciliation:** intentionally corrupt the projection, then read the public snapshot to repair it without regressing state.
12. **Boundary test:** use `ApplicationModules.verify()` to ensure consumers never import source module internals.

### Experimental Matrix

| Order fed to consumer | Expected snapshot projection | Expected delta ledger |
| --- | --- | --- |
| v2 → v3 | Keeps v3 state | Holds both valid entries |
| v3 → v2 | Does not regress from v3 to v2 | Holds both entries when both are valid |
| v3 → v2 → v2 | No regression, no duplicate processing | No second v2 entry |
| v3, v2 permanently missing | Requires full snapshot/version check | Must not be treated as complete; alert gap or reconcile |
| v2 succeeded, registry missing completion | Resubmit causes no wrong state change | No extra entry written |
| v2/v3 processed concurrently | DB/version guard prevents invalid overwrite | Unique constraint and transaction ensure exact entry count |

### Self-Assessment Questions

**1. Why can `OrderPaid(v2)` be processed after `OrderRefunded(v3)`?**

Because listeners run asynchronously, consumer transactions take varying times, or publication v2 fails and gets resubmitted after v3 already completed. Spring Modulith does not provide global completion ordering across listeners by itself.

**2. Should events with versions lower than `lastAppliedVersion` always be ignored?**

No. For full snapshots, ignoring older versions can be right. For deltas, each event carries an independent effect that must enter the ledger; skipping solely on low version can drop effects.

**3. Why can `occurredAt` not replace version numbers?**

Because timestamps do not necessarily reflect commit order, can collide or suffer clock skew, and do not provide a reliable per-aggregate business sequence.

**4. If v3 arrives when cursor is v1, why not return success after saving to an in-memory `Map`?**

Because the JVM can crash and lose the `Map`, while the registry already considers the handler done. If transferring responsibility to the consumer, pending storage must be durable and backed by a drain/recovery mechanism.

**5. Does the Registry guarantee v2 is processed before v3?**

No. The registry persists markers and assists reprocessing incomplete publications per config, but consumers must handle versioning, gaps, idempotency, and business state themselves.

**6. Can you reach the right total points when a refund is recorded before payment?**

Yes, if entries are commutative deltas and policy permits intermediate states; under a rule forbidding deductions before credits exist, you must buffer or coordinate ordering.

**7. What is a safe solution for irreversible side effects?**

Define business invariants, enforce idempotency and state guards/fencing prior to the side effect, control concurrency, persist requests durably, and provide reconciliation/compensation workflows when needed. Never just serialize on a single thread and assume that suffices.

## 19. Out-of-Order Processing Design Checklist

- [ ] Distinguish business, publish, commit, consumer receive, and completion orders.
- [ ] Do not assume `@ApplicationModuleListener` guarantees completion order.
- [ ] Producer owns transition rules and reliable per-aggregate version/sequence allocation inside transactions.
- [ ] Concurrency control exists when updating the same aggregate.
- [ ] Separate event ID, aggregate ID, business reference, and aggregate version.
- [ ] Never use `occurredAt` as the sole ordering key.
- [ ] Identify whether the consumer is a snapshot, delta ledger, or stateful process manager.
- [ ] Use latest-version-wins only when snapshots are complete and applied via atomic updates.
- [ ] Never drop required deltas merely due to a lower version.
- [ ] Have durable idempotency per event/handler or effect key.
- [ ] For ordered handlers, handle version gaps and missing predecessors.
- [ ] Never ACK while keeping pending items only in memory.
- [ ] Have a drain worker, timeouts, retry/backoff, and alerts for durable pending items.
- [ ] Have state machine guards or fencing for non-commutative side effects.
- [ ] Do not treat single-thread serialization as sufficient for all ordering issues.
- [ ] Understand the Event Publication Registry assists recovery, not strict ordering or exactly-once.
- [ ] Have tests for reversed order, duplicates, gaps, concurrency, and crashes before completion.
- [ ] Have telemetry for versions, gap age, stale/duplicates, and incomplete publications.
- [ ] Have a reconciliation workflow backed by the source module’s public contract.
- [ ] Preserve Spring Modulith boundaries; never call source module internal repositories.

## Key Takeaways

**Out-of-order processing** is the possibility that a consumer receives or completes an older event **after** a newer event, even when the source module emitted transitions sequentially. In Spring Modulith, asynchronous after-commit listeners and Event Publication Registry retries/resubmissions are practical reasons this must be designed for from day one.

No “sort by timestamp” trick or single annotation solves every case. **Full snapshots** can use *latest-version-wins* with atomic updates. **Business deltas** need idempotent ledgers or full predecessor processing. **State machines and irreversible side effects** need transition guards, versioning/fencing, orchestration, or reconciliation. For gaps, persist pending state durably or keep publications incomplete for controlled retries.

A reliable system is not one that “never receives events out of order”, but one that **detects anomalies, never regresses state, never duplicates effects, never loses pending work, and converges back to business truth**. Those properties come from clear contracts, transactions, versioning, idempotency, adversarial testing, and per-module observability.

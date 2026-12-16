# Late Events, Out-of-Order Events, and State Changes

In a distributed system, `OrderPaid` can be observed by a consumer **before** `OrderCreated`; `ShipmentDelivered` can arrive before a replay of `ShipmentInTransit`; or an old refund event can be re-emitted after an order already reached a newer outcome. When a consumer updates state strictly on a “whichever event arrives last overwrites” basis, a projection can regress backward, reactivate a closed workflow, or trigger invalid business side effects.

**Late events, out-of-order events, and state changes** center on deciding **whether an event is valid relative to the current version and state**, rather than merely sorting JSON records by a timestamp. Proper integration tests must manufacture different arrival orders, verify both database commit paths and consumer progress, and confirm final states and side effects uphold business invariants.

This lesson belongs to the **Distributed Consistency** chapter of module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. The module focuses on integration testing real interactions across APIs, services, databases, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation in CI. Examples use Java, Spring Boot, Kafka, and PostgreSQL; the principles apply similarly to RabbitMQ, CDC, HTTP callbacks, or Redis Streams, though exact delivery/ordering behaviors must be tested per transport.

**Learning outcomes:** after this lesson, learners can:

- Distinguish when an event occurred, was durably persisted, was published, and was applied by a consumer.
- Identify ordering boundaries in Kafka partitions/consumer groups, retry topics, DLQs, and across services.
- Design event envelopes carrying `eventId`, `aggregateId`, `aggregateVersion`, and `occurredAt` with explicit semantics.
- Define state machines with valid transitions and clear rules for stale events, duplicates, and version gaps.
- Use PostgreSQL unique constraints, inboxes, conditional updates/optimistic locking, and transactions to protect projections.
- Know when to defer/buffer, query the source of truth, replay/backfill, or emit corrections/compensations instead of dropping events.
- Write integration tests inducing deliberate reordering with Kafka/PostgreSQL Testcontainers, JUnit, and bounded polling.
- Test eventual consistency, timeouts, recovery, DLQs, idempotency, and CI resources without relying on sleeps or test order.

## 1. Arriving Later Does Not Mean Newer

Suppose an order's events have the business sequence:

```text
OrderCreated(orderId=O, version=1)
OrderPaid(orderId=O, version=2)
OrderShipped(orderId=O, version=3)
OrderDelivered(orderId=O, version=4)
```

A consumer building `order_projection` might observe:

```text
1st received: OrderCreated(v1)
2nd received: OrderShipped(v3)
3rd received: OrderPaid(v2)
4th received: OrderDelivered(v4)
5th received: OrderShipped(v3)  // replay/duplicate
```

If the handler blindly executes:

```sql
UPDATE order_projection
SET status = :incoming_status
WHERE order_id = :order_id;
```

the final state can revert to `SHIPPED` despite already being `DELIVERED`. The most recently written row in a database does not necessarily reflect **the latest business reality**.

```mermaid
sequenceDiagram
    participant S as Order service
    participant K as Broker / retry / replay
    participant P as Projection consumer
    participant DB as PostgreSQL
    S->>K: v1 CREATED
    S->>K: v2 PAID
    S->>K: v3 SHIPPED
    S->>K: v4 DELIVERED
    K->>P: v1 CREATED
    P->>DB: state=CREATED, lastVersion=1
    K->>P: v3 SHIPPED
    Note over P: Missing v2: must apply gap policy
    K->>P: v2 PAID
    K->>P: v4 DELIVERED
    K->>P: v3 SHIPPED (replay)
    Note over P,DB: Must never revert to SHIPPED
```

There are at least three distinct problems:

1. **Late event:** an event with an older occurrence time or version observed after newer facts.
2. **Out-of-order delivery:** arrival order differs from causal or expected aggregate sequence.
3. **Invalid state transition:** an event arrives in a state where domain rules forbid applying it.

They are related yet distinct: a late event may still be valid; an in-version event may still violate transition rules; a duplicate carries the same version and payload yet must not trigger a second side effect.

## 2. Four Timestamps to Distinguish

A message routinely passes through multiple clocks and queues:

| Milestone | Meaning | Who supplies it? |
|---|---|---|
| `occurredAt` / event time | When the event occurred at the domain source | Producer/domain service |
| `committedAt` | When the source transaction made the change durable | Source database |
| `publishedAt` | When the relay/broker recorded publication | Publisher/broker |
| `receivedAt` / processing time | When a consumer received or applied the event | Consumer |

In practice there may also be `ingestedAt`, broker record timestamps, retry times, deadlines, and `appliedAt`. Host clocks drift; event times from offline devices can lag by hours; sources may publish after transaction commit. Hence **sorting by `occurredAt` does not guarantee causal order**.

### 2.1. Event Time and Processing Time Play Different Roles

Example of an offline delivery device reporting status:

```text
10:00 Device records DELIVERED while offline.
10:05 Support service opens an investigation case.
11:30 Device reconnects and uploads DELIVERED(eventTime=10:00).
11:31 Consumer receives event.
```

The event arrives late yet holds the true fact about when delivery occurred. Systems need **bitemporal semantics** when both occurrence time and observation time matter, rather than overwriting current state blindly.

### 2.2. Timestamp-Based “Last Write Wins” Is Error-Prone

```sql
UPDATE order_projection
SET status = :status, occurred_at = :occurred_at
WHERE order_id = :id
  AND occurred_at < :occurred_at;
```

This looks like it solves stale events, yet:

- Two producers can suffer clock skew.
- A later-occurring event is not automatically a valid state transition.
- A correction event may be published later to fix a past fact.
- A physical timestamp does not represent the sequential version of an aggregate.
- Two events with identical timestamps can still be causally ordered.
- Business events and audit events may carry different clocks and semantics.

Use last-write-wins only when the domain genuinely admits **a consistent total order** with defined timestamp/source priorities, such as telemetry snapshots with explicit tie-breakers. Orders, payments, and inventory typically require versions, state machines, and transaction invariants.

## 3. Causes of Late or Out-of-Order Events

| Source | Situation | Consequence |
|---|---|---|
| Producer concurrency | Two instances emit events for one aggregate close together | Publish order can differ from business commit order |
| Transactional outbox relay | Outbox rows claimed in parallel batches/workers | Publish order must be coordinated if domain requires |
| Broker partitions | Events of the same aggregate land on different partitions | No total order across partitions |
| Multiple topics | `orders`, `payments`, `shipping` run separate pipelines | No total order across topics |
| Retry topic / DLQ | Event v2 fails and delays while v3 proceeds | Gaps and out-of-order arrivals |
| Consumer rebalance | In-flight unacked records get redelivered | Duplicates/redeliveries |
| Network outage | Mobile/IoT/webhook clients flush after reconnecting | Event time far behind arrival time |
| Backfill/replay | Historical records reprocessed after recovery | Stale events and heavy duplicates |
| CDC | Captures/publishes changes across tables | Cross-table order depends on CDC/transaction design |
| Parallel consumer execution | App dispatches work off the poll thread asynchronously | Completion order diverges from poll order |
| Batch processing | Batches face varying latencies/retries | Older batch commits after newer batch |
| External callbacks | Payment provider sends delayed or retried callbacks | State machine must check attempt/payment identity |

A broker claiming “ordered delivery” guarantees it only within **a narrow scope**. Once events cross retry queues, multiple topics, databases, and external providers, consumers must never rely on accidental arrival order to protect invariants.

## 4. Ordering Scopes in Kafka, RabbitMQ, and Other Protocols

### 4.1. Kafka: Ordering Per Topic-Partition

Within a single Kafka topic-partition, log records have monotonically increasing offsets. Consumers read in offset order; however, that gives no total order **across partitions**, **across topics**, or across two operations committed in separate databases.

To route an order's events to one partition, producers typically send:

```java
kafkaTemplate.send(
    "orders.events.v1",
    orderId.toString(), // partition key
    payload
);
```

With stable topic config and partitioner, identical keys map to the same partition; consider partition-count changes and producer partitioner settings. **Sharing a partition does not solve everything**:

- Event v2 can be published after v3 by concurrent relay workers.
- Event v2 can divert to a retry topic/DLT and redrive after v3.
- Producers can emit duplicate v2 after v4.
- Applications can hand records to async executors, committing DB transactions out of poll order.
- Consumers in two **different services** progress at different speeds; one sees v4 before the other finishes v2.

Hence routing by aggregate key is **one layer of defense**, not proof consumers always see clean sequence.

### 4.2. RabbitMQ: Queues, Acks, Requeues, and Concurrency

RabbitMQ queues maintain delivery ordering under specific topologies, yet consumer concurrency, redeliveries, priorities, and requeues can make **successful processing order** differ from publish order. Never treat delivery tags as logical event versions; delivery tags belong to channels, not aggregate sequences.

### 4.3. Redis Streams and HTTP Callbacks

Redis Streams maintain ordered stream IDs within a stream, yet consumer groups involve pending entries, redeliveries/reclaims, and concurrent consumers; business effects gain no automatic total order. Provider HTTP callbacks can retry, arrive out of order, and lack broker-managed offsets. In both cases, event identity, versioning, and state transitions must be explicitly modeled.

### 4.4. Transport Ordering Differs from Domain Ordering

| Ordering | What is ordered | Enough to protect order state? |
|---|---|---|
| Kafka partition offset | Records inside one partition log | No, if producers publish out of domain sequence |
| RabbitMQ queue delivery | Deliveries under restricted topologies | No, under requeues/multiple consumers |
| Event timestamp | Time reported by source | No, due to clock skew and semantics |
| Aggregate version | Mutations of the same aggregate | Helpful when incremented atomically at source |
| Causal dependency | Event B depends on A | Requires checking dependency/operation identity |
| Domain transition | Permitted state paths | Mandatory for correctness |

## 5. Event Envelopes Need Trustworthy Identity and Version

Illustrative event envelope:

```json
{
  "eventId": "31749725-ade4-4f82-888c-c047076cc8d4",
  "eventType": "OrderPaid",
  "schemaVersion": 1,
  "aggregateType": "Order",
  "aggregateId": "a8b3463a-4fdc-4b17-89f5-d83aa4e23165",
  "aggregateVersion": 2,
  "tenantId": "ad1cae5b-44a3-45d1-b58a-4c23f33c9490",
  "correlationId": "a6c0407a-3a40-4df9-a2e8-750e3c62d01a",
  "causationId": "77820915-7c43-4285-a9a4-a2548db35a92",
  "occurredAt": "2026-12-12T03:00:00Z",
  "payload": {
    "orderId": "a8b3463a-4fdc-4b17-89f5-d83aa4e23165",
    "paymentId": "pay-982",
    "amountMinor": 125000,
    "currency": "VND"
  }
}
```

| Field | Meaning | What to verify |
|---|---|---|
| `eventId` | Identity of a logical event | Preserved across retries/republishes |
| `aggregateId` | Mutated entity/aggregate | Proper routing and tenant-scoped lookup |
| `aggregateVersion` | Committed sequence of aggregate | No unexplained duplicates or gaps |
| `eventType` | Kind of mutation | Dispatched to matching state machine handler |
| `schemaVersion` | Envelope/payload version | Producer/consumer compatibility |
| `tenantId` | Data ownership boundary | Authorization never bypassed |
| `correlationId` | Flow linking multiple events | Never used as sole dedup key |
| `causationId` | Command/event that triggered this event | Tracing and causal analysis |
| `occurredAt` | Domain event time | Never treated alone as total order |
| `paymentId`/`commandId` | Business operation identity | Blocks logical duplicate intents |

**Important:** `eventId` and `aggregateVersion` must never be regenerated arbitrarily when an outbox relay retries. When source state updates in PostgreSQL, the new version and outbox row should be created in **the same transaction** as the state mutation.

### 5.1. Versions Must Have a Clear Scope

Some designs increment versions **per aggregate**: Order A has `v1, v2, v3`; Order B also has `v1, v2`. Never compare versions across different orders. You may need composite identities `(tenantId, aggregateId, version)`.

Version is not a **per-topic** counter, not a Kafka offset, and not necessarily system-wide. When multiple independent streams mutate an aggregate, designate a single authoritative version issuer; two services incrementing locally will not form a trustworthy sequence.

### 5.2. Missing Event ID or Version Is a Contract Error

Consumers must define explicit policies:

- Missing `eventId` when dedup is required → reject/quarantine; never invent a random ID at consume time.
- Version 0 or null when contract requires >= 1 → schema/validation error.
- Same `eventId` with different payload → integrity incident; never silently overwrite.
- Same aggregate/version with different event IDs and conflicting meanings → source conflict; investigate.
- Unsupported newer schema version → route compatibility failure/DLT; never fall back into corrupt default state.

## 6. Aggregate Versions Must Be Issued Atomically

If two concurrent HTTP requests update an order from version 7, both must not emit `aggregateVersion=8`. The source of truth needs optimistic locking, serialization, row locking, or another atomic mechanism.

PostgreSQL example:

```sql
UPDATE orders
SET state = :new_state,
    version = version + 1
WHERE id = :order_id
  AND tenant_id = :tenant_id
  AND version = :expected_version
RETURNING version;
```

One row returned → request won the compare-and-swap and received the new version. Zero rows → missing entity, tenant mismatch, or concurrent update; callers must distinguish per privacy/consistency contracts instead of assuming success.

Source transaction:

```text
BEGIN
  UPDATE orders ... WHERE version = expected RETURNING version
  INSERT outbox_events(event_id, aggregate_id,
                       aggregate_version, event_type, payload)
COMMIT
```

If outbox insertion fails, the order update rolls back in the same transaction. When the relay republishes, it uses **the committed version and event ID**, never recomputing a new version at send time.

### 6.1. Unique Constraint on Outbox Version

When each aggregate version corresponds to one logical state-change event, you can enforce:

```sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    aggregate_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    published_at TIMESTAMPTZ,
    UNIQUE (tenant_id, aggregate_id, aggregate_version)
);
```

**Do not force this constraint on every event model** if one state transition may emit multiple events at the same aggregate version (e.g., `OrderUpdated` and `InventoryAllocationRequested`). In that case, use an event-stream sequence or unique tuple including `eventType`/`eventOrdinal` per contract. Let the data model dictate constraints, not vice versa.

## 7. State Machines Must Not Be Reduced to Naive Comparisons

Illustrative Order state machine:

```mermaid
stateDiagram-v2
    [*] --> CREATED
    CREATED --> PAID: PaymentConfirmed
    CREATED --> CANCELLED: CancelBeforePayment
    PAID --> SHIPPED: ShipmentDispatched
    PAID --> REFUND_PENDING: RefundRequested
    SHIPPED --> DELIVERED: DeliveryConfirmed
    SHIPPED --> RETURN_PENDING: ReturnRequested
    DELIVERED --> RETURN_PENDING: ReturnRequested
    REFUND_PENDING --> REFUNDED: RefundCompleted
    RETURN_PENDING --> RETURNED: ReturnCompleted
    CANCELLED --> [*]
    REFUNDED --> [*]
    RETURNED --> [*]
```

This diagram is **illustrative**; not every store shares the same states. A `Paid` payment callback can arrive late after `Cancelled`; the system must decide whether to trigger a compensation refund, store separate payment evidence, or launch a recovery workflow. **Never flip `CANCELLED` to `PAID` merely because the callback arrived last.**

### 7.1. “Higher-Rank Status” Fails Across Branches

An enum ordered `CREATED=1`, `PAID=2`, `CANCELLED=3`, `REFUNDED=4` does not define a valid total business order. `CANCELLED` and `PAID` sit on incomparable branches; `RETURNED` is not merely “higher” than `DELIVERED`. Comparing `incomingStatus.ordinal() > currentStatus.ordinal()` invites invalid transitions.

State-change decisions must check:

- Current state.
- Event type and operation identity.
- Aggregate version/sequence.
- Business prerequisites (payment, inventory, authorization).
- Whether the event already applied.
- Source authority and conflict policies.
- Domains needing **compensating transitions** rather than reversing backward.

### 7.2. Explicit Transition Table

| Current state | Incoming event | Expected next state | If mismatched |
|---|---|---|---|
| CREATED | PaymentConfirmed | PAID | Requires payment identity and policy |
| CREATED | ShipmentDispatched | Prerequisites unmet | Buffer/reconcile on gap; do not ship prematurely |
| PAID | ShipmentDispatched | SHIPPED | Apply if version matches |
| SHIPPED | DeliveryConfirmed | DELIVERED | Apply if version matches |
| DELIVERED | Old ShipmentDispatched | DELIVERED | Stale/duplicate; never revert |
| CANCELLED | Late PaymentConfirmed | Stay CANCELLED, compensate | Never overwrite |
| PAID | Repeated PaymentConfirmed | PAID | Idempotent if same payment operation |
| RETURNED | Old DeliveryConfirmed | RETURNED | Never reopen delivery |
| CREATED | RefundCompleted | Invalid/gap | Quarantine/reconcile per contract |

**A row in this table can only be decided cleanly with version/causal context.** For instance, `ShipmentDispatched` arriving at `CREATED` might be v3 waiting for v2 rather than corrupt data.

## 8. Version-Handling Matrix: New, Duplicate, Stale, Gap, Conflict

Suppose a projection sits at `lastAppliedVersion = k` for an aggregate:

| Incoming version | Situation | Recommended policy |
|---|---|---|
| `k + 1` | Exact next version | Validate transition + apply atomically |
| `k` | Likely duplicate of just-applied version | Check event identity/payload; no-op if matching |
| Less than `k` | Stale/replay | Do not overwrite; record metrics/audit per policy |
| Greater than `k + 1` | Gap | Buffer/retry/fetch missing/snapshot; do not advance progress early |
| Any, `eventId` already processed | Redelivery | Business no-op; verify mismatch if required |
| Same version, conflicting payload | Integrity conflict | Quarantine/alert; never pick winner blindly |
| Right version, invalid transition | Business rule violation | Reject/compensate/reconcile per policy |

**Checking version alone does not make a state machine sound.** Conversely, checking transitions alone could accept a stale `PAID` if missing data replayed. Combine sequences, identities, and domain rules.

### 8.1. Why `incomingVersion > currentVersion` Is Insufficient

Suppose current version = 1 and incoming version = 4. Updating whenever `4 > 1` skips v2–v3 transitions and can omit side effects such as `PaymentCaptured` or `InventoryReserved`. Projections needing only the **latest snapshot** may jump versions when events carry full state; with **delta events**, jumping gaps is generally invalid.

**Classify event contracts explicitly:**

- **Full snapshot/upsert:** carries complete state at a version; may apply latest snapshot after verifying source/permissions and monotonic version.
- **Delta/command-like event:** carries relative changes like `increment balance by 5` or `reserve 2 items`; usually must apply in exact sequence or use defined idempotent algebra.
- **Notification event:** signals a fact so another service decides business logic; may need causal dependencies rather than a single version number.

## 9. Choosing a Policy When Detecting a Version Gap

Four primary strategies exist; none fits every service.

### 9.1. Per-Aggregate Deferral / Buffering

Consumer receives v5 while projection is at v3; persist v5 in a durable pending store and wait for v4. Once v4 arrives, apply v4 and then v5.

Pros: preserves all transitions. Risks: unbounded buffers, stuck aggregates if v4 is lost, worker contention, and v5 being replayed repeatedly. Requires TTLs/backlogs, deadlines, metrics, and recovery paths.

### 9.2. Retrying Delivery of Event v5

If the broker/error handler can retry **without stalling unrelated work**, the consumer throws a retryable gap exception. In Kafka, retrying in-place stalls later records on that partition; routing v5 to a retry topic lets v6 overtake it and worsen gaps. Evaluate latency and ordering contracts carefully.

### 9.3. Querying Source of Truth or Snapshot

On detecting a gap, the consumer calls the authoritative service/read model or snapshot/version endpoint to catch the projection up to the latest version, then decides whether the incoming event still applies. Good for final-state projections; protect snapshot consistency and verify version/ETag so delayed responses never overwrite newer state.

### 9.4. Quarantine/DLT + Reconciliation

If a gap persists beyond the retry budget, move the event to a durable retry/DLT/quarantine store and trigger reconciliation. **Never ack and forget** when business effects are required. When replaying after repairing the gap, preserve identity/version for accurate semantics.

| Policy | Fits well when | Poor fit when |
|---|---|---|
| Buffer | Missing events usually arrive shortly later and all transitions matter | No storage/timeouts/monitoring |
| Retry | Transient gaps and order effects tolerate delay | Poison events block entire partitions long-term |
| Fetch snapshot | Only final state needed and source holds reliable versions | Every delta must trigger a distinct side effect |
| DLT/reconcile | Abnormal gaps requiring controlled operations | DLT becomes a black hole for forgotten data |
| Skip stale | Version truly already applied or irrelevant | Causal/business implications remain unverified |

## 10. Persisting Projection State and Progress Durably

A read model consuming events needs to track **which version has been applied**, not just `status`:

```sql
CREATE TABLE order_projection (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    status VARCHAR(40) NOT NULL,
    last_version BIGINT NOT NULL DEFAULT 0,
    last_event_id UUID,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id),
    CONSTRAINT ck_order_projection_version
        CHECK (last_version >= 0)
);

CREATE TABLE consumer_inbox (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    event_version BIGINT NOT NULL,
    payload_hash TEXT,
    result VARCHAR(30) NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);

CREATE INDEX idx_order_projection_state
    ON order_projection (tenant_id, status);
```

`last_version` tracks **sequentially applied version**, not necessarily the highest version ever seen. If the projection sits at v2 and receives v5, never set `last_version=5` merely for receiving v5; doing so would permanently discard v3–v4.

### 10.1. Inbox and Projection Have Different Responsibilities

- `consumer_inbox` proves an event ID reached a **durable** outcome for this consumer.
- `order_projection.last_version` proves a **state sequence** was applied through the recorded version.
- Unique `(consumer_name, event_id)` blocks redelivery of the same event.
- Version checks / unique `(tenant, order, version)` protect against replays with distinct event IDs at the same aggregate version.
- Business state machines block invalid transitions even on newer events.
- Outbox/operation tables control side effects outside the projection.

### 10.2. Should You Keep Applied Event History?

To detect duplicates sharing a version with different event IDs, keep a table:

```sql
CREATE TABLE applied_order_versions (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    version BIGINT NOT NULL,
    event_id UUID NOT NULL,
    payload_hash TEXT NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id, version),
    UNIQUE (event_id)
);
```

This table proves which event **actually** produced each version. Seeing the same version with a different payload hash/ID triggers conflict detection rather than silent dismissal; for long-lived replays, align history retention with domain audit/rebuild policies. Never purge the ledger early and still claim permanent dedup guarantees.

### 10.3. Multi-Tenant Identity Must Be Protected

If `orderId` is unique only within a tenant, primary keys/lookups must include tenant ID. Even when `orderId` is a globally unique UUID, enforce tenant authorization and isolation; never let a spoofed `tenantId` in an event mutate another tenant's order.

## 11. Applying Versions with Transactions and Compare-and-Swap

A straightforward pattern locks the row and applies only the **exact next** version:

```sql
-- Row exists with last_version = :expected.
UPDATE order_projection
SET status = :new_status,
    last_version = :incoming_version,
    last_event_id = :event_id,
    updated_at = now()
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND last_version = :incoming_version - 1;
```

If 1 row is affected, compare-and-swap succeeded. If 0, re-read to distinguish:

- Another worker applied it first → likely duplicate/stale.
- Projection lacks the row → missing bootstrap.
- Missing prior version → gap.
- Tenant mismatch → policy/security issue.
- Same version, different event → integrity violation.

**Never equate 0 affected rows with “duplicate OK” unconditionally.**

### 11.1. JUnit/Spring Service Skeleton with Real Transactions

The snippet below illustrates claiming the inbox and updating the projection in the same PostgreSQL transaction while deliberately rolling back the marker on a gap. Domain types `OrderEvent`, `OrderState`, `ApplyOutcome`, `GapPendingException`, and repository helpers must be defined by the application.

```java
@Service
public class OrderProjectionHandler {

    private static final String CONSUMER = "order-read-model-v1";

    private final JdbcTemplate jdbc;
    private final OrderTransitionPolicy transitions;

    public OrderProjectionHandler(
            JdbcTemplate jdbc,
            OrderTransitionPolicy transitions) {
        this.jdbc = jdbc;
        this.transitions = transitions;
    }

    @Transactional
    public ApplyOutcome apply(OrderEvent event) {
        validateEnvelope(event);

        int claimed = jdbc.update(
            """
            INSERT INTO consumer_inbox
                (consumer_name, event_id, tenant_id,
                 order_id, event_version, result)
            VALUES (?, ?, ?, ?, ?, 'APPLIED')
            ON CONFLICT (consumer_name, event_id)
            DO NOTHING
            """,
            CONSUMER,
            event.eventId(),
            event.tenantId(),
            event.orderId(),
            event.aggregateVersion()
        );

        if (claimed == 0) {
            return ApplyOutcome.DUPLICATE;
        }

        jdbc.update(
            """
            INSERT INTO order_projection
                (tenant_id, order_id, status, last_version)
            VALUES (?, ?, 'NONE', 0)
            ON CONFLICT (tenant_id, order_id) DO NOTHING
            """,
            event.tenantId(),
            event.orderId()
        );

        ProjectionRow current = jdbc.queryForObject(
            """
            SELECT status, last_version
              FROM order_projection
             WHERE tenant_id = ? AND order_id = ?
             FOR UPDATE
            """,
            (rs, rowNo) -> new ProjectionRow(
                OrderState.valueOf(
                    rs.getString("status")
                ),
                rs.getLong("last_version")
            ),
            event.tenantId(),
            event.orderId()
        );

        if (event.aggregateVersion()
                <= current.lastVersion()) {
            return ApplyOutcome.STALE;
        }

        if (event.aggregateVersion()
                != current.lastVersion() + 1) {
            throw new GapPendingException(
                event.orderId(),
                current.lastVersion(),
                event.aggregateVersion()
            );
        }

        OrderState next = transitions.nextState(
            current.status(),
            event
        );

        int changed = jdbc.update(
            """
            UPDATE order_projection
               SET status = ?,
                   last_version = ?,
                   last_event_id = ?,
                   updated_at = now()
             WHERE tenant_id = ?
               AND order_id = ?
               AND last_version = ?
            """,
            next.name(),
            event.aggregateVersion(),
            event.eventId(),
            event.tenantId(),
            event.orderId(),
            current.lastVersion()
        );

        if (changed != 1) {
            throw new ConcurrentModificationException(
                "Version changed while applying event"
            );
        }

        return ApplyOutcome.APPLIED;
    }

    private void validateEnvelope(OrderEvent e) {
        if (e.eventId() == null
                || e.aggregateVersion() <= 0
                || e.tenantId() == null
                || e.orderId() == null) {
            throw new IllegalArgumentException(
                "Invalid order event envelope"
            );
        }
    }
}
```

The example assumes `GapPendingException` is an unchecked exception; Spring `@Transactional` rolls back on unchecked exceptions by default. `OrderProjectionHandler` must be invoked via its **Spring-managed proxy**. Never instantiate with `new` in tests and assume `@Transactional` still applies.

### 11.2. Limitations of This Code Skeleton

For readability, the snippet inserts inbox `result='APPLIED'` before branching to `STALE` and committing. In production systems:

- Update `consumer_inbox.result = 'STALE'` when deciding stale cleanly so audit records stay truthful.
- Check duplicate `eventId`s against tenant/order/version/payload rather than returning `DUPLICATE` blindly on mismatch.
- Persist `applied_order_versions` when detecting same-version/different-event conflicts.
- Put transition outcomes and any resulting outbox events in the same DB transaction.
- Separate permanent validation errors from retryable gaps; never infinitely retry invalid transitions.
- Enforce policies preventing one aggregate/tenant from spoofing another; trust boundaries and authz must be solid.
- When gaps use a **durable pending store**, avoid throwing exceptions that cause error handlers to drop records.

### 11.3. Why Use Row Locks or CAS?

Suppose two threads both observe `last_version=3` and receive v4. Without locks, CAS, or unique constraints, both can execute side effects concurrently. `SELECT ... FOR UPDATE` serializes updates on one row; `UPDATE ... WHERE last_version=3` enforces concurrency at the database level. Some systems use JPA `@Version` optimistic locking instead of JDBC CAS; **test concurrency against real PostgreSQL** to verify driver and isolation behavior.

## 12. Storing Early-Arriving Events: Durable Gap Buffer

When business logic must apply v2 before v3 rather than buffering solely in memory, persist v3 in a durable pending table:

```sql
CREATE TABLE pending_order_events (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    aggregate_version BIGINT NOT NULL,
    event_id UUID NOT NULL,
    payload JSONB NOT NULL,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    retry_after TIMESTAMPTZ NOT NULL DEFAULT now(),
    attempt_count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, order_id, aggregate_version),
    UNIQUE (event_id)
);

CREATE INDEX idx_pending_order_retry
    ON pending_order_events (retry_after, first_seen_at);
```

**Both uniqueness constraints matter** when `eventId` and version carry distinct meanings: one `eventId` must not create two pending rows, and one aggregate/version must not store two conflicting events picked arbitrarily.

### 12.1. Flow When Receiving v3 While Current Is v1

```text
1. Receive OrderShipped(v3), read projection last_version=1.
2. Do not update state; trigger no InventoryReserved/Email/Payment effects.
3. Persist pending event v3 and gap metadata needing v2 in a DB transaction.
4. ACK broker after pending row commits (per policy).
5. When OrderPaid(v2) arrives, apply v2 then drain v3
   in transactions properly locked on the aggregate.
6. If v2 does not arrive within SLA, reconciliation queries the source.
7. Once projection reaches v3, delete/mark resolved the pending row.
```

**Key point:** when ACKing the broker at step 4, **the pending store becomes the durable persistence replacing the broker**, requiring retry schedulers, owner leases, metrics, and restart recovery. Never ACK and hold v3 only in a Java `HashMap`; process crashes will lose the event.

### 12.2. Two Transaction Strategies

**Strategy A — Do not ACK, rely on broker retries:** handler throws `RetryableGapException`, rolling back the transaction (including inbox marker); broker/error handler holds or routes the event to durable retry topology. Fits some workloads, yet can block partitions and needs attempt caps.

**Strategy B — ACK after committing the buffer:** persist to the pending store and let the broker advance; a separate worker drains once prerequisites arrive. Useful to prevent v3 from blocking independent orders. In return, the application assumes full responsibility for durability, leases, backlog, dedup, and failure recovery of the pending queue.

Never pick “ACK and discard v3” when v3 carries mandatory unprocessed side effects.

### 12.3. Draining Pending Must Not Race Blindly

Two workers seeing v2 arrive may both try draining v3:

- Lock the projection row or use CAS versioning.
- Claim pending records with row locks/bounded leases if needed.
- Apply transition + mark resolved/delete pending in the same transaction when feasible.
- Handle crashes between commit and pending deletion idempotently.
- Never hold DB transactions/locks while making slow HTTP calls.
- Prevent hot aggregates from creating unbounded queues; enforce backpressure/size limits.

## 13. Stale Events Can Still Carry Valuable Information

Suppose a projection already reached `DELIVERED(v4)` when `OrderPaid(v2)` arrives. For **order status**, v2 is stale and must not overwrite. Yet it may carry `paymentId` needed for auditing/settlement, and another consumer may still need to process it.

Distinguish accordingly:

- **Stale for projection A:** skip mutating projection state.
- **New for consumer B:** Billing ledger may not have processed the payment event yet.
- **Audit event:** retain if the contract requires complete history.
- **Business correction:** a new event fixing older data under a higher version must not be dropped because its `occurredAt` is old.

Never use a single global “seen events” table blocking all services from processing an event. Deduplication keys typically belong to `(consumerName, eventId)`; one event may validly feed order projections, billing ledgers, and analytics independently.

### 13.1. Never Treat `eventVersion <= currentVersion` as a Global Business No-Op

A `PaymentRefunded` event referencing an earlier payment event time may carry a freshly issued `aggregateVersion=5`; it must pass through transition policies rather than timestamp filtering. When emitting correction events, attach `correctionOfEventId`/causation and a new version so consumers know what changed without mutating immutable history.

### 13.2. Bind Side Effects to Committed Transitions

Never send an “order shipped” email **before** the transaction confirms transition v3 is valid. If a handler receives a stale or duplicate v3 and fires an email first, the projection stays clean while the customer receives duplicate/wrong notifications. Write side-effect intents to the outbox **in the same transaction** as the transition, or enforce idempotent provider keys externally.

## 14. Transactional Outbox and Publish Ordering

An outbox atomically persists domain state and event rows in PostgreSQL:

```text
BEGIN
  UPDATE orders SET status=?, version=version+1 WHERE ...
  INSERT INTO outbox_events(eventId, aggregateId, version, payload)
COMMIT

OUTBOX RELAY:
  read committed rows -> publish Kafka -> mark published
```

Outbox guarantees the event row exists upon source commit, yet **does not automatically guarantee concurrent relay workers publish in version order**.

### 14.1. How Publish Ordering Gets Inverted

```mermaid
sequenceDiagram
    participant DB as Outbox PostgreSQL
    participant R1 as Relay Worker 1
    participant R2 as Relay Worker 2
    participant K as Kafka
    DB-->>R1: Select Order O version 2
    DB-->>R2: Select Order O version 3
    Note over R1: Publish v2 delayed by retry
    R2->>K: Publish v3
    R1->>K: Publish v2
    Note over K: Same partition, yet v3 precedes v2 in the log
```

If the domain requires version ordering in the Kafka topic:

- Ensure one ordered stream/relay per aggregate.
- Route by `aggregateId` to the same partition with matching producer settings.
- Use CDC reading the outbox in commit order while still checking mapping.
- Avoid letting concurrent relays publish different versions of the same aggregate unsequenced.
- Use downstream version/gap checks when retries/replays break order.

**Never place `ORDER BY created_at` on one SQL query and assume strict publish order** across multiple workers, row locks, equal timestamps, or failures.

### 14.2. Outbox Replays Can Produce Duplicates

Relay publishes v3 successfully then crashes before marking `published_at`, so v3 republishes. Consumers need **the same `eventId`/`aggregateVersion`** to deduplicate and avoid double side effects. If the relay mints a new version on retry, consumers cannot recognize it as the same logical event.

## 15. Cross-Aggregate Consistency Requires Causal Dependencies

Aggregate versions hold meaning **only within a single aggregate stream**. A workflow with `PaymentConfirmed` on Payment and `OrderShipped` on Shipment has no automatic global total order.

Example:

```text
Payment P-1 v7: CAPTURED
Order O-1 v3: PAID
Shipment S-1 v4: DISPATCHED
Order O-1 v4: SHIPPED
```

Required ordering may be **causal**:

```text
PaymentCaptured(P-1)
    -> OrderPaymentRecorded(O-1)
        -> ShippingAuthorized(O-1)
            -> ShipmentDispatched(S-1)
```

A consumer receiving `ShipmentDispatched` before `OrderPaymentRecorded` cannot compare `Payment.version=7` against `Shipment.version=4` because those sequences belong to separate domains.

### 15.1. Use Operation Identity, Correlation, and Prerequisite State

- `correlationId` links steps in one business flow, not total order.
- `causationId` identifies which event triggered a new event.
- Saga/Process Manager persists workflow state and enforces prerequisites.
- When a dependency has not arrived, persist pending steps/retry/reconcile rather than assuming “unseen” means “never happened.”
- Give every step an idempotency key to survive duplicate callbacks and command retries.
- Enforce business invariants at the authoritative source rather than relying solely on message ordering.

### 15.2. Saga Compensation Is Not “Adjusting Timestamps”

If shipping started before a late payment failure is detected, the system may need `ReturnRequested`, `PaymentDisputeOpened`, or a compensating command. Never rewrite historical state to “never shipped” merely to discard an out-of-order event; that destroys audit trails and leaves other services unable to explain committed side effects.

## 16. CRDTs, Commutative Updates, and When Ordering Matters Less

Not every event stream needs total order. When operations are **commutative**, applying them in different orders yields the same result—for instance, adding unique elements to a set converges identically after deduplication.

Verify all algebraic properties carefully:

- **Commutativity:** `a ∘ b = b ∘ a`, order does not change the result.
- **Idempotency:** applying the same operation twice leaves the result unchanged after the first.
- **Associativity:** grouping operations does not change the result.
- **Monotonicity:** new states only advance knowledge along a partial order without regressing.

`INCR balance by 5` commutes with `INCR balance by 3` under certain assumptions, yet **is not idempotent on duplicates**; `SET status=SHIPPED` may be idempotent for the same value yet does not commute with `SET status=CANCELLED`.

CRDTs/snapshot merges suit specific replicated states, not payments, inventory reservations, or refunds by default. Base tests on domain invariants rather than picking operators merely because they say “eventual consistency.”

## 17. Late Corrections, Replays, and Schema Versioning

When an older event turns out to carry wrong content, options include:

1. Emit a new **`CorrectionEvent`** with a fresh `eventId`, causal reference to the old event, and incremented `aggregateVersion`.
2. Emit compensating events if external side effects already executed.
3. Rebuild projections from corrected event history under an audited, versioned procedure.
4. When an authoritative snapshot provides full state, update projections to that snapshot version and record reconciliation evidence.

**Never silently mutate the bytes of an already-published event under the same `eventId`** if consumers may already have processed it; different copies of “the same event” would contradict each other.

### 17.1. Schema Compatibility During Historical Replays

Replaying v1 payloads from older serializers into a newer consumer:

- May omit fields now required.
- May use older enum values or naming conventions.
- May carry an older `schemaVersion` that remains historically valid.
- May differ in timestamp zones/precision.
- Current validation rules may not apply verbatim to historical facts.

Use schema upcasters/compatibility adapters **before applying state transitions**, backed by golden message fixtures from older versions. Parsing cleanly is not enough: bad defaults in mapping can silently corrupt state transitions.

### 17.2. Rebuilds Must Never Re-Trigger External Side Effects

Replaying millions of events to rebuild a read model **must never resend emails or recharge payments**. Separate pure projection updates from external side-effect emitters using explicit replay modes or idempotency boundaries. Rebuild tests should assert final projection accuracy and zero unintended outbox notifications.

## 18. Testing Ordering at the Consumer: Verify the Real Boundary

A test sending v1, v2, v3 and asserting `SHIPPED` checks only the happy path. To prove out-of-order handling, **deliberately invert delivery order relative to business order**:

```text
Order domain sequence: v1 CREATED → v2 PAID → v3 SHIPPED

Test delivery sequence:
  E(v1) → E(v3) → E(v2) → E(v3 duplicate)
```

Depending on policy, expected results:

- After v1: projection = `CREATED`, version = 1.
- When v3 arrives: **never** jump to `SHIPPED`; record pending/retry/gap.
- When v2 arrives: projection = `PAID`, version = 2.
- When v3 replays/drains: projection = `SHIPPED`, version = 3.
- When duplicate v3 arrives: version and side effects stay unchanged.
- When stale v2 replays after v3: never revert to `PAID`.

### 18.1. Test Two Kinds of Ordering Separately

**Handler-level ordering:** call `handler.apply(event)` directly in a predetermined sequence. Tests state/version/transaction rules quickly and deterministically without exercising broker serialization or consumer offsets.

**Broker-level ordering:** send v1, v3, v2 on the same partition (or across retry topics matching topology), wait for the consumer, and assert committed state. Tests broker/listener/ACK/retry wiring, with more moving failure modes. Never assume both test kinds prove the exact same boundary.

### 18.2. Observe Per-Event Outcomes, Not Just Final State

Suppose a test sends E1 and E3 rapidly, queries the DB, sees version 1, and passes claiming “state didn't jump to 3.” Yet E3 might simply not have been delivered yet. To prevent false positives:

1. Maintain a test-only probe/ledger for **received events** and **durable outcomes** (`APPLIED`, `PENDING`, `STALE`, `DUPLICATE`).
2. Await a signal confirming E3 passed through the gap branch before asserting state stayed at v1.
3. Await E2 applied and E3 drained before asserting v3.
4. Verify the pending queue is empty and side effects match exact counts.
5. Never use a fixed sleep and read a snapshot that may simply be premature.

## 19. Organizing JUnit, Spring TestContext, and PostgreSQL Testcontainers

With Spring Boot 3.x and PostgreSQL, a handler test suite may need only a database container and narrowed application context. Example Gradle Kotlin DSL with compatible dependency management:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Coordinates reflect Testcontainers Java 1.x and compatible releases; check your BOM and Java/JUnit versions for newer majors. PostgreSQL migrations (Flyway/Liquibase) must create real `order_projection`, `consumer_inbox`, and required tables. Never use H2 and claim PostgreSQL row locking/`ON CONFLICT`/transaction isolation was tested.

### 19.1. Spring TestContext + Dynamic PostgreSQL Connection

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@SpringBootTest(classes = OrderProjectionApplication.class)
class OrderProjectionPostgresIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("projection_it");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry props) {
        props.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        props.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        props.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired
    OrderProjectionHandler handler;

    @Autowired
    JdbcTemplate jdbc;

    @Test
    void gapDoesNotSkipMissingVersion() {
        UUID tenant = UUID.randomUUID();
        UUID order = UUID.randomUUID();

        OrderEvent v1 = event(
            tenant, order, 1, EventType.ORDER_CREATED
        );
        OrderEvent v2 = event(
            tenant, order, 2, EventType.PAYMENT_CONFIRMED
        );
        OrderEvent v3 = event(
            tenant, order, 3, EventType.SHIPMENT_DISPATCHED
        );

        assertThat(handler.apply(v1))
            .isEqualTo(ApplyOutcome.APPLIED);

        assertThrows(
            GapPendingException.class,
            () -> handler.apply(v3)
        );

        assertState(tenant, order, "CREATED", 1L);

        assertThat(handler.apply(v2))
            .isEqualTo(ApplyOutcome.APPLIED);
        assertState(tenant, order, "PAID", 2L);

        assertThat(handler.apply(v3))
            .isEqualTo(ApplyOutcome.APPLIED);
        assertState(tenant, order, "SHIPPED", 3L);

        assertThat(handler.apply(v2))
            .isIn(
                ApplyOutcome.DUPLICATE,
                ApplyOutcome.STALE
            );
        assertState(tenant, order, "SHIPPED", 3L);
    }

    private OrderEvent event(
            UUID tenant,
            UUID order,
            long version,
            EventType type) {

        return new OrderEvent(
            UUID.randomUUID(),
            tenant,
            order,
            version,
            type,
            java.time.Instant.now()
        );
    }

    private void assertState(
            UUID tenant,
            UUID order,
            String state,
            long version) {

        String actualState = jdbc.queryForObject(
            """
            SELECT status
              FROM order_projection
             WHERE tenant_id = ? AND order_id = ?
            """,
            String.class,
            tenant,
            order
        );

        Long actualVersion = jdbc.queryForObject(
            """
            SELECT last_version
              FROM order_projection
             WHERE tenant_id = ? AND order_id = ?
            """,
            Long.class,
            tenant,
            order
        );

        assertThat(actualState).isEqualTo(state);
        assertThat(actualVersion).isEqualTo(version);
    }
}
```

**This is an integration test skeleton**, relying on `OrderProjectionHandler` from section 11, `OrderProjectionApplication`/migrations, and domain records/enums in the real project. `event(...)` generates a new `eventId` each call unless reusing v1/v2/v3 instances to test redelivery. Modify `event(...)` to accept an explicit ID when testing payload conflicts. `OrderTransitionPolicy` must permit `NONE → CREATED → PAID → SHIPPED`.

### 19.2. What the Test Proves

- Real PostgreSQL executes inbox claiming, `ON CONFLICT`, transaction rollback on gaps, and projection updates.
- E3 never jumps state v1 → v3 before E2 arrives.
- Once E2 arrives, E3 applies cleanly and replays never regress state.
- `JdbcTemplate` queries after the Spring service call observe committed state **provided no outer test-managed transaction wraps the test**.

**Not proven by itself:** that a real Kafka broker delivered v3 before v2, consumer groups committed offsets properly, or a durable pending queue scheduler ran. Test those boundaries separately.

### 19.3. Avoiding False Positives from Test `@Transactional`

Never put `@Transactional` on JUnit methods proving a service **committed** and then reading rows inside the same test-managed transaction. Spring test transactions auto-roll back, preventing after-commit listeners from running and letting intra-transaction reads see uncommitted rows. To test committed state, call the handler through its Spring proxy, let it finish, and read via an independent transaction/connection. When event processors run on separate threads, test transactions are even less appropriate.

## 20. Verifying Inbox Rollback on Version Gaps

The example in section 11 inserts into the inbox before checking version; `GapPendingException` must roll back that marker. If the marker survived the exception, retrying v3 would be misclassified as duplicate and **lose transition v3**.

Mandatory test:

```java
@Test
void gapRollsBackInboxMarker() {
    UUID tenant = UUID.randomUUID();
    UUID order = UUID.randomUUID();

    OrderEvent v1 = event(
        tenant, order, 1, EventType.ORDER_CREATED
    );
    OrderEvent v3 = event(
        tenant, order, 3, EventType.SHIPMENT_DISPATCHED
    );

    handler.apply(v1);

    assertThrows(
        GapPendingException.class,
        () -> handler.apply(v3)
    );

    Long markerCount = jdbc.queryForObject(
        """
        SELECT COUNT(*)
          FROM consumer_inbox
         WHERE consumer_name = ?
           AND event_id = ?
        """,
        Long.class,
        "order-read-model-v1",
        v3.eventId()
    );

    assertThat(markerCount).isZero();
}
```

This tests the **retry-without-ACK strategy**. With a **durable pending queue + ACK** design, the test expects a committed pending row for v3 and **must not** expect an empty inbox the same way; define clear semantics for `RECEIVED`/`PENDING`/`APPLIED`.

### 20.1. If Pending Events Are Persisted, What Does the Marker Mean?

An inbox row with `result='PENDING'` indicates the consumer **received** the event without yet **applying** it. Returning immediately on `exists(eventId)` would permanently strand the pending event. Track processing state explicitly:

```text
RECEIVED -> PENDING_MISSING_VERSION -> APPLYING -> APPLIED
                        |                  |
                        +-> QUARANTINED     +-> FAILED_RETRYABLE
```

Applying a pending event must inspect its `processing status`, not merely `exists(eventId)`. Unique constraints still guard concurrent inserts without conflating pending markers with “business work complete.”

## 21. Testing Duplicate, Stale, and Conflicting Events Separately

Three distinct cases, all necessary:

### 21.1. Exact `eventId` Duplicate

- Send E2 twice with **identical `eventId`, `aggregateVersion`, and payload**.
- Assert E2 applies once and `lastVersion` increments once.
- If the transition creates an outbox side effect, verify only one logical downstream outbox row.
- When testing through a broker, wait for both deliveries to finish processing rather than stopping after the first state update.

### 21.2. Stale Event with Different `eventId`

- Apply E1, E2, E3.
- Send a legacy/replayed E2b with a new `eventId` at version 2.
- Expect projection to stay at v3 with zero extra side effects.
- Use `applied_order_versions` to distinguish wrong-identity records from valid historical events per contract.

### 21.3. Same Version, Conflicting Payload

- Apply E2 with `paymentId=A`.
- Send E2b with `aggregateVersion=2` yet `paymentId=B` or a different event type.
- Expect an integrity conflict to be detected, never just `return STALE`.
- Assert conflict diagnostics/metrics/DLT or audit records per policy.
- Never update state or emit side effect B.
- Never record both as independently “applied” versions.

**Important:** the sample `OrderProjectionHandler` in section 11 needs `applied_order_versions` or event-history lookup to pass this conflict test. Failing here is a **signal to strengthen the design**, not a reason to weaken the assertion.

## 22. Verifying Concurrency and Optimistic Locking Against Real PostgreSQL

Two independent consumers can invoke the handler with **the same event** or two racing events for the same aggregate. Never use mock repositories to claim database locks/CAS work.

Example of two threads concurrently calling E2:

```java
@Test
void concurrentDuplicateDoesNotApplyTwice()
        throws Exception {

    UUID tenant = UUID.randomUUID();
    UUID order = UUID.randomUUID();
    OrderEvent created = event(
        tenant, order, 1, EventType.ORDER_CREATED
    );
    OrderEvent paid = event(
        tenant, order, 2, EventType.PAYMENT_CONFIRMED
    );

    handler.apply(created);

    ExecutorService executor =
        Executors.newFixedThreadPool(2);

    CountDownLatch start = new CountDownLatch(1);

    try {
        Future<ApplyOutcome> first =
            executor.submit(() -> {
                start.await();
                return handler.apply(paid);
            });

        Future<ApplyOutcome> second =
            executor.submit(() -> {
                start.await();
                return handler.apply(paid);
            });

        start.countDown();

        ApplyOutcome a = first.get(10, TimeUnit.SECONDS);
        ApplyOutcome b = second.get(10, TimeUnit.SECONDS);

        assertThat(java.util.List.of(a, b))
            .containsExactlyInAnyOrder(
                ApplyOutcome.APPLIED,
                ApplyOutcome.DUPLICATE
            );

        assertState(tenant, order, "PAID", 2L);

    } finally {
        executor.shutdownNow();
    }
}
```

Expecting `APPLIED` and `DUPLICATE` assumes `apply` enforces the inbox unique constraint cleanly with no transient DB pool/timeout exceptions. Under load-induced lock timeouts or deadlocks, a retry policy may be needed; tests must still assert **one logical effect** and never pass silently if one thread threw an exception ignored by the test.

A start latch raises collision probability without guaranteeing both threads pause right before the SQL statement. To reproduce exact SQL races deterministically, use test-only barriers/hooks or PostgreSQL advisory-lock orchestration inside an **isolated DB container** with finite timeouts. Never use `Thread.sleep(20)`.

### 22.1. Concurrent v2 and v3 Transitions

Send v2 and v3 concurrently while at v1:

- If v3 arrives first, it must become pending/retry without jumping state.
- If v2 arrives first, v3 can apply right after.
- Under either interleaving, both must converge to v3 once events are delivered/durable and retries/reconciliation complete.
- Never assert only final state while ignoring invalid transient side effects mid-execution.

This **convergence property** matters more than thread-scheduling luck on a single run.

## 23. Kafka Testcontainers: Verifying Listeners and Broker Progress

To test the real Kafka path, add Spring Kafka and compatible Testcontainers modules:

```kotlin
dependencies {
    implementation("org.springframework.kafka:spring-kafka")
    testImplementation("org.springframework.kafka:spring-kafka-test")
    testImplementation("org.testcontainers:kafka")
}
```

Below is illustrative Testcontainers Java 1.x setup; package/class names and image support vary in newer major releases, so match your BOM:

```java
@Testcontainers
@SpringBootTest(classes = OrderProjectionApplication.class)
class OrderProjectionKafkaIT {

    @Container
    static final PostgreSQLContainer<?> db =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("projection_kafka_it");

    @Container
    static final KafkaContainer kafka =
        new KafkaContainer(
            DockerImageName.parse(
                "confluentinc/cp-kafka:7.6.1"
            )
        );

    @DynamicPropertySource
    static void infra(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", db::getJdbcUrl);
        registry.add("spring.datasource.username", db::getUsername);
        registry.add("spring.datasource.password", db::getPassword);
        registry.add(
            "spring.kafka.bootstrap-servers",
            kafka::getBootstrapServers
        );
    }

    @Autowired
    KafkaTemplate<String, String> kafkaTemplate;

    @Autowired
    JdbcTemplate jdbc;

    // Application must provide KafkaAdmin/topic, listener,
    // decoder, projection handler, and real migrations.
}
```

Domain classes, `KafkaAdmin`/topics, and test lifecycles must exist; a bare skeleton will not compile or run without them. Kafka listeners need an explicit **gap handling** policy:

- **Retry model:** prevent offset commits on unresolved gaps, noting that sending v3 before v2 on the same partition may block; use a retry topology capable of receiving v2 or alternate reconciliation.
- **Durable-buffer model:** listener saves E3 into `pending_order_events` and returns success so the offset advances. Applying E2 triggers draining E3.
- **Full-snapshot model:** jump gaps only when snapshots carry full state and business rules permit.

### 23.1. Testing v1, v3, v2 via Broker with Durable Pending

Illustrative logic for a listener implementing `acceptOrBuffer(event)`:

```java
String topic = "orders.events.v1";
String key = orderId.toString();

kafkaTemplate.send(topic, key, json(v1))
    .get(10, TimeUnit.SECONDS);

kafkaTemplate.send(topic, key, json(v3))
    .get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(10))
    .untilAsserted(() -> {
        assertThat(pendingCount(v3.eventId()))
            .isEqualTo(1);
        assertState(tenantId, orderId, "CREATED", 1L);
    });

kafkaTemplate.send(topic, key, json(v2))
    .get(10, TimeUnit.SECONDS);

await().atMost(Duration.ofSeconds(20))
    .untilAsserted(() -> {
        assertState(tenantId, orderId, "SHIPPED", 3L);
        assertThat(pendingCount(v3.eventId()))
            .isZero();
        assertThat(outboxCount(orderId, "OrderShipped"))
            .isEqualTo(1);
    });
```

`json(...)`, `pendingCount(...)`, and `outboxCount(...)` are **assumed test helpers**, and the listener must implement the buffer strategy from section 12. This test is meaningful only because it explicitly verifies E3 entered the pending path before sending E2; otherwise timing luck could cause a false pass.

### 23.2. Never Treat “DB State = v1” as Proof v3 Was Received

If a test sends v3 and observes v1, the consumer may simply not have polled v3 yet. Require a pending row/probe for E3 or a marker confirming a **durable outcome**. Likewise, observing v3 after E2 applies does not prove a subsequent duplicate v3 was processed: await completion of the specific delivery under test.

### 23.3. Startup, Assignment, and Offsets in CI

A ready Kafka container does not guarantee consumer groups have partition assignments yet. Wait for listener readiness/assignment using Spring Kafka test utilities. `auto-offset-reset=earliest` applies only when a group lacks committed offsets; never rewind shared groups per test. With test-owned brokers/topics, fixed group IDs within a suite can work; on shared CI brokers, isolate topics/groups by namespace and ownership.

## 24. Retries, DLTs, and Recovery Steps

Event v4 arriving at projection v1 may be a transient gap; an invalid `PaymentConfirmed` after `REFUNDED` may be a domain conflict requiring investigation. Never dump both into the same infinite retry loop.

| Classification | Example | Handling path |
|---|---|---|
| Gap likely to fill soon | v3 arrives before v2 | Buffer/retry with budget and metrics |
| Transient dependency | Database briefly unavailable | Bounded backoff/retry |
| Valid duplicate | Same event ID/payload | No-op + commit progress |
| Stale snapshot | Event version older than current | Do not overwrite; audit if needed |
| Integrity conflict | Same version, different payload | Quarantine/alert; never auto-pick winner |
| Invalid transition | `CANCELLED → PAID` lacking compensation rule | Reconciliation/compensating flow |
| Unsupported schema | Unknown required field/enum | DLT/compatibility handling |
| Prolonged missing source event | v2 never published | Fetch source truth/backfill/incident |
| Replay past inbox retention | Old event seen as new | Business uniqueness/version guard |

### 24.1. DLT Does Not Mean “Finished Processing”

When an event lands in a dead-letter topic/queue, operational follow-up is required. Preserve identity, aggregate/version, original topic/offset where useful, exception category, schema version, and correlation ID. DLTs need retention, access controls, and redrive policies. Redrives must retain logical `eventId`/version if representing the same event.

If a consumer commits the main-topic offset after DLT publishing **fails**, events can be lost. Test recoverer/ack semantics on your exact Spring Kafka version rather than assuming DLT sends always succeed.

### 24.2. Do Not Let One Broken Aggregate Block All Aggregates

If order A's v3 hits a gap, the consumer need not stall order B's events indefinitely. Options include:

- Per-aggregate partitioning/routing if scale permits.
- Durable per-aggregate pending storage.
- Retry topics with backoff and correlation/sequence tracking.
- Quarantine + reconciliation workers.
- Alerts when an aggregate stays pending too long.

In exchange, handling out-of-order via retry topics demands stronger **version guards** because retry paths typically break relative order with the main topic.

## 25. Eventual Consistency Must Be Measurable

A projection receiving async events does not have to reflect updates **instantly** when the source API commits. Yet “eventual” never means waiting indefinitely or ignoring SLAs.

Systems must define:

- **Consistency boundary:** after source DB commit, where is read-model staleness allowed?
- **Convergence condition:** once required events arrive, is the final projection exact?
- **Staleness budget:** maximum acceptable lag per contract/SLO?
- **Gap detection deadline:** how long before a missing version triggers retry/fetch/quarantine?
- **Recovery:** do consumer restarts, replays, and reconciliations restore consistency?
- **User-facing semantics:** how do APIs expose `202 Accepted`, `PENDING`, read-model versions, or retry hints?

### 25.1. Testing Convergence Instead of Waiting for an Arbitrary Timestamp

With Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        ProjectionRow current =
            projectionRepository.find(tenantId, orderId);

        assertThat(current.lastVersion())
            .isEqualTo(4L);
        assertThat(current.status())
            .isEqualTo(OrderState.DELIVERED);
    });
```

This checks final state within a bounded deadline and fails if the projection does not converge. Yet it **does not by itself prove no illegal intermediate state occurred**. If the contract forbids `DELIVERED → SHIPPED` at any moment, add audit/transition history or database invariant enforcement and assert no forbidden update ran; polling final state alone misses transient regressions.

### 25.2. Never Fix Flakiness by Raising Timeouts Indefinitely

If a suite intermittently needs 60 seconds because a consumer restarted, bumping timeouts from 5s to 120s hides assignment bugs, retry storms, or deadlocks. Log event IDs, received/applied versions, pending queue age, consumer lag, transaction errors, and DLT outcomes to diagnose why convergence stalled.

**Never treat an arbitrary number as a universal SLA.** `20 seconds` in code snippets is purely a test timeout; production SLOs derive from business requirements and capacity.

## 26. Proving “No Regression” via Transition History

A current-state projection keeps only the latest snapshot; a handler could erroneously overwrite `DELIVERED` with `PAID` and then quickly repair it back to `DELIVERED`. Polling only the final row misses that bug.

Use an audit table or test observer:

```sql
CREATE TABLE projection_transitions (
    tenant_id UUID NOT NULL,
    order_id UUID NOT NULL,
    from_version BIGINT NOT NULL,
    to_version BIGINT NOT NULL,
    from_status VARCHAR(40) NOT NULL,
    to_status VARCHAR(40) NOT NULL,
    event_id UUID NOT NULL,
    applied_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, order_id, to_version)
);
```

When production needs auditing, insert the transition row **in the same transaction** as the projection update. When tests send v1, v3, v2, and replays:

```text
Expected committed transitions:
  NONE(v0) -> CREATED(v1)
  CREATED(v1) -> PAID(v2)
  PAID(v2) -> SHIPPED(v3)

Not allowed:
  CREATED(v1) -> SHIPPED(v3)
  SHIPPED(v3) -> PAID(v2)
  SHIPPED(v3) -> SHIPPED(v3) with a second side effect
```

Tests can query `projection_transitions` to assert the **exact sequence**. If production needs no audit table, use a test-only transition probe inside the handler while noting probes do not survive process crashes; for post-crash bugs, DB audit rows are superior.

## 27. Event-Time Windows and Late Data in Stream Processing

Another class of problems also called **late events** involves time-window aggregations—for example, counting orders created in 10:00–10:05 by event time even if a message arrives at 10:12.

```text
Event A: occurredAt=10:01, arrivedAt=10:02
Event B: occurredAt=10:04, arrivedAt=10:12
Event C: occurredAt=10:06, arrivedAt=10:07

Window [10:00,10:05):
  A and B both belong to this window by event time,
  even though B arrived after C.
```

A stream processor must define **grace / allowed lateness** and what happens once a window closes:

- Within grace period: accept late records and update window results.
- Beyond grace: drop/quarantine or emit corrections/recalculations per policy.
- When “final” reports are required: define when finalization happens and how late corrections amend them.

### 27.1. Kafka Streams Stream-Time Differs from Wall-Clock Time

Kafka Streams tracks stream time from task/record timestamps; never equate it with wall-clock time or an immutable global watermark across partitions. When testing windows/grace, set **record timestamps** aligned with the timestamp extractor/topology rather than changing only `occurredAt` in JSON and guessing Kafka Streams reads it.

`TopologyTestDriver` works well for controlled topology and timestamp tests; Kafka Testcontainers is needed for real runtime/broker checks. Never treat a passing test driver alone as proof Kafka groups/rebalancing/TLS work.

### 27.2. Never Mix Window Lateness with Aggregate State Transitions

An older `OrderShipped` may still update historical reporting windows while never reverting an order projection from `DELIVERED` back to `SHIPPED`. Analytics consumers and state-machine consumers follow **two different policies**:

| Consumer | Late-event policy |
|---|---|
| Order projection | Version + state transition; never roll back status |
| Analytics window | Grace, correction, and event time |
| Billing ledger | Event/payment identity + consistency invariants |
| Notification | Newly committed transitions + idempotent delivery |
| Audit | Retain historical facts, reconcile occurred vs. received times |

Never apply one global timestamp cutoff to drop events across all consumers.

## 28. Metrics and Observability for Distributed Consistency

A consumer group can show zero Kafka lag while projections stay wrong because pending gaps sit in the database or records landed in a DLT.

| Metric/observation | Question answered |
|---|---|
| `events_received_total` | Is the consumer receiving deliveries? |
| `events_applied_total` | How many state transitions actually committed? |
| `events_duplicate_total` | How frequent are redeliveries/replays? |
| `events_stale_total` | How many older versions arrived after newer state? |
| `events_gap_total` | How many missing-sequence conditions occurred? |
| `events_conflict_total` | Same ID/version with mismatched payload? |
| `pending_event_count` | How many events are buffered waiting? |
| `oldest_pending_age_seconds` | Is any aggregate stuck beyond SLA? |
| `projection_version_lag` | How far behind source version is applied version? |
| `outbox_pending_age_seconds` | Are producers/relays publishing slowly? |
| `reconciliation_failures_total` | Are recovery lookups failing repeatedly? |
| `transition_rejections_total` | Which events are blocked by domain rules? |
| `convergence_duration_seconds` | After source commit, how long until read model converges? |

Never use `orderId` or `eventId` as metric labels due to cardinality explosion; keep them in structured logs/traces with appropriate retention and redaction. Log incoming version, expected version, current version, event type, outcome, retry attempt, Kafka topic/partition/offset, and correlation ID for diagnosis.

### 28.1. Critical Alerts

- Gaps persisting longer than allowed by business SLAs.
- Rising pending queues or DLTs despite low Kafka group lag.
- Spikes in same-version/different-payload conflicts.
- Consumer retry storms blocking unrelated aggregates.
- Replays emitting unauthorized outbox side effects.
- Sustained divergence between source and projection versions.
- Customer-visible backward state regressions (if forbidden by invariants).

Do not page on every stale event as a production outage: intentional replays/backfills generate many legitimate stale events; classify by operational context.

## 29. Isolating Fixtures and Infrastructure Under Parallel CI

Consistency tests maintain state in PostgreSQL projections/inboxes/pending tables/outboxes, Kafka topics/groups/offsets, background reconciliation workers, and cached Spring contexts. Every scope needs an **owner**.

| Resource | Fixture rule | Cleanup |
|---|---|---|
| `tenantId`/`orderId` | Unique UUID per scenario | Delete rows matching owned IDs |
| `eventId` | Fresh ID per logical event, kept fixed on retry | Delete inbox/audit rows by owned IDs |
| `aggregateVersion` | Sequence per unique aggregate | Never use a global version |
| Kafka topic | Test-owned on shared brokers | Delete only test-owned topics |
| Kafka group | Separate per independent consumer | Never reset another group's offsets |
| PostgreSQL database | Isolated container or schema/test rows | Teardown / owner-scoped deletes |
| Reconciliation scheduler | Pausable/controllable per test scope | Stop before cleanup |
| Probe/fault hook | Keyed by `eventId` | Reset after terminal outcome |
| Outbox relay | Test-owned process/container | Stop before deleting rows |
| Redis/HTTP fake | Dynamic namespace/port | Teardown per invocation |
| Spring context | Bound to live containers | Close/cache per matching lifecycle |

### 29.1. Do Not Share Fixed Topics/Groups Unintentionally

If four CI workers share a broker with `orders.events.v1` and `order-read-model-v1`, partition assignment lets worker A consume B's records. Distinct UUIDs help identify records yet do not stop one listener from touching another worker's data before filtering. Prefer dedicated broker containers or isolated topics/groups via test properties.

### 29.2. Clean Up Only After Writers Stop

1. Wait for expected applied/pending/terminal states.
2. Stop test-owned listeners, relays, and retry/drain schedulers.
3. Delete PostgreSQL rows by `tenantId`/`orderId`/`eventIds` in FK order.
4. Reset fault probes and metrics per invocation.
5. Destroy test-owned topics/containers if applicable.
6. Never `TRUNCATE` shared tables or delete offsets of another worker's group.

`@Transactional` on a test method never rolls back transactions committed on separate listener threads. `@DirtiesContext` only manages Spring context caching, never deleting committed messages or DB rows.

### 29.3. Container Lifecycles and Spring Context Caching

A `static @Container` normally follows the JUnit class lifecycle, while Spring TestContext caches `ApplicationContext` across classes. If a cached `DataSource`/Kafka client still points to the mapped port of a stopped container, running a class alone passes while running the full suite fails. Keep container lifecycles at least as long as the cached context, or prevent context reuse after containers stop. Never band-aid this with sleeps or larger timeouts.

## 30. Late / Out-of-Order Event Test Matrix

| ID | Scenario | Required evidence |
|---|---|---|
| D01 | v1 → v2 → v3 in order | Projection version 3, valid state |
| D02 | v3 arrives before v2 | Does not jump gap or fire premature side effects |
| D03 | v2 arrives while v3 pending | Drains v3, converges to final state |
| D04 | Replay v2 after state v3 | Does not revert to `PAID` |
| D05 | Duplicate with same `eventId` | Inbox dedup, side effect runs once |
| D06 | Same version, different `eventId` | Explicit integrity policy, never random winner |
| D07 | Same `eventId`, different payload | Conflict detected, no overwrite |
| D08 | Event missing version/ID | Validation/quarantine |
| D09 | Very old timestamp, newer version | Handled by version/domain policy |
| D10 | Newer timestamp, older version | Not overwritten via last-write-wins |
| D11 | Gap exception in transaction | Inbox marker rolls back |
| D12 | ACK after buffer commit | Durable pending row exists |
| D13 | Consumer restarts while pending | Resumes draining without losing events |
| D14 | Two drain workers | Only one transition commits |
| D15 | Two concurrent handlers on same event | Unique constraint + CAS succeed cleanly |
| D16 | Concurrent v2/v3 | All interleavings converge without dropping v2 |
| D17 | Outbox publishes v3 before v2 | Consumer gap detection catches it |
| D18 | Outbox relay republishes v3 | Stable IDs, zero duplicates |
| D19 | Retry topic lags behind main topic | Stale/gap policy holds |
| D20 | DB rolls back between inbox and projection | No partial effects survive |
| D21 | Commit succeeds then offset ack fails | Idempotent redelivery |
| D22 | Gap exceeds time budget | Reconcile/DLT and alert |
| D23 | Full history replay | Projection accurate, no re-sent payments/emails |
| D24 | Schema v1 event replayed into newer consumer | Upcaster/compatibility works |
| D25 | New correction event | Accurate version, audit, causation |
| D26 | Late payment callback after cancellation | Valid compensating flow |
| D27 | Two-aggregate causal dependencies | Saga waits for prerequisites |
| D28 | Stream window late within grace | Window updates properly |
| D29 | Stream window past grace | Dropped/quarantined/corrected per contract |
| D30 | Kafka lag zero while pending high | Caught by observability |
| D31 | Stale transition quickly overwritten | Audit catches transient regression |
| D32 | 4 parallel CI workers | Zero unintended fixture sharing |
| D33 | Cached context pointing at stopped container | Lifecycle mismatch prevented |
| D34 | DLQ/replay with business uniqueness | No duplicate second effect |
| D35 | Duplicate/out-of-order HTTP webhooks | Version/business idempotency holds |

Start with D01–D08 and D11–D16; add Kafka/outbox D17–D21; add operational/replay D22–D35 according to risk and available infrastructure. Not every pure state-machine variation requires a full heavy end-to-end test.

## 31. Quick Troubleshooting Guide for Distributed Consistency Bugs

| Symptom | Suspect | How to verify |
|---|---|---|
| Order reverts from DELIVERED to SHIPPED | Handler writes by arrival order | Transition audit + `last_version` |
| v3 dropped even though v2 arrived later | Gap ACKed without durable pending store | Inbox/pending/error handler |
| Kafka offsets ordered yet DB commits inverted | Async executor / separate transactions | Process completion order |
| Same Kafka key yet business order inverted | Concurrent outbox publish / retry topic | Source versions vs. broker offsets |
| Projection table jumps versions 1 → 4 | Checked only `incoming > current` | Delta vs. snapshot contract |
| Stale event re-sent notification | Side effect fired before version check/commit | Outbox rows, provider keys |
| Same version, different payload silent | Stale branch ignored conflicts | Applied version history / hashes |
| Kafka lag 0 yet UI stale | Pending/DLT/relay lag | Oldest pending age, source version |
| Consumer stuck forever on one event | Unbounded retry loop | Error handler / DLT policy |
| Replay triggers payments again | Rebuild did not isolate external effects | Idempotency / replay mode |
| Late correction ignored | Filtered by timestamp | New aggregate version / causation |
| Order A gap stalls Order B | Retries blocking partition | Buffer / retry topology |
| Suite fails only in parallel | Topic/group/fixture/context collisions | Per-worker ownership |
| Context reuse throws Connection refused | Container already stopped | Context/container lifetimes |
| Old event after 90 days treated as new | Inbox retention too short | Business uniqueness / version guards |
| Two aggregates compare raw version numbers | Wrong sequence scope | Saga / correlation / prerequisites |

**Debugging sequence:** get aggregate ID/tenant, inspect source version, projection version, and transition audit, correlate event IDs/versions/timestamps, inspect outbox/topic/partition/offset, check inbox/pending/DLT, verify transaction outcomes and business side effects, and only then adjust retry/timeout settings. Never mask source bugs with longer timeouts.

## 32. Practice: v3 Arriving Before v2 While Building the Order Read Model

**Context:** source emits `OrderCreated(v1)`, `OrderPaid(v2)`, and `OrderShipped(v3)`. A Kafka consumer builds the PostgreSQL read model and inserts an email outbox row on valid transitions. A pending store and per-aggregate drain reconciler are present.

### 32.1. Given–When–Then

```text
Given:
  Kafka/PostgreSQL Testcontainers running and migrations applied.
  Order O, tenant T, event IDs E1/E2/E3 are isolated fixtures.
  Initial projection is NONE(version 0).
  Source/version authority committed v1, v2, v3 in order.

When:
  Send E1 and await APPLIED(v1).
  Send E3 before E2 and await PENDING(v3).
  Verify projection remains CREATED(v1).
  Send E2 and await v2 APPLIED + v3 drained.
  Replay E3 and E2 again.

Then:
  Final projection is SHIPPED(version 3).
  Transition history contains exactly 3 transitions in version order.
  No CREATED→SHIPPED or SHIPPED→PAID transitions occurred.
  Zero duplicate outbox/email effects.
  Inbox/pending show accurate terminal outcomes.
  Consumer did not block unrelated orders indefinitely.
```

### 32.2. Exercise Variations

**A. Same-version conflict:** create E2b at version 2 with a different `paymentId` and new `eventId`; assert conflict alert/quarantine without overwriting.

**B. Cancel and late payment:** while order is `CANCELLED`, Payment emits a late callback; use Saga logic to trigger refund/compensation rather than unconditionally setting `PAID`.

**C. Rebuild:** delete **only** the test-owned projection, replay E1–E3, and assert final state matches without issuing external payment/email calls.

**D. Crash while pending:** after E3 is durably buffered, restart the consumer and drain E2 then E3; verify pending was not lost.

**E. Permanently missing v2:** exceed the gap deadline; assert reconciliation query / source fetch or DLT instead of hanging the test.

**F. Concurrent:** send v2 and v3 nearly simultaneously; assert convergence across observed interleavings.

### 32.3. Acceptance Criteria

- E3 genuinely reached the **gap branch** before E2 was sent—never inferred solely from state still being v1.
- Assertions read committed DB state after transaction boundaries.
- Audit checks prove **absence of forbidden transient transitions**.
- Broker tests have explicit readiness, timeouts, logging, and cleanup.
- UUIDs/`eventId`s are reused faithfully on replay without accidentally minting distinct logical events.
- Other workers' data and test topics remain untouched.
- Tests are repeatable and parallel-safe with zero method-order dependency.

## 33. Self-Check Questions

1. Why does receiving an event later not imply it is newer?
2. How do `occurredAt`, `committedAt`, and `receivedAt` differ?
3. Within what scope does Kafka guarantee ordering, and why is sharing a partition key not enough?
4. When v3 arrives at state v1, why is `incomingVersion > currentVersion` insufficient?
5. How do full-state snapshots differ from delta events across version gaps?
6. Why cannot enum ordinals or last-write-wins work for every domain?
7. What distinct problems do `aggregateVersion` and `eventId` solve?
8. How must a source issue aggregate versions atomically?
9. Why can an outbox relay publish v3 before v2 even when the DB committed cleanly?
10. When buffering an event and ACKing early, what guarantees prevent event loss on crash?
11. Why does committing an inbox marker before gap processing risk losing events?
12. How do `SELECT FOR UPDATE` and optimistic CAS protect concurrency?
13. What different root causes can produce 0 affected rows in a conditional `UPDATE`?
14. How should same-version/different-payload conflicts be handled?
15. Why might a stale event still matter to another consumer?
16. When a late correction arrives, should you issue a new version or overwrite historical bytes?
17. Why must read-model replays suppress external side effects?
18. Do event-time windows and state machines follow the same lateness policy?
19. Is Kafka Streams stream time equal to a global wall clock?
20. Can two distinct aggregates compare raw version numbers directly?
21. What prerequisites/causal metadata must a Saga persist?
22. Does commutativity imply idempotency?
23. Why does Kafka consumer lag = 0 not prove a read model converged?
24. Why can polling only final state miss transient regressions?
25. How do you prove E3 entered the pending branch before sending E2?
26. Does `@Transactional` on a JUnit test prove a listener thread committed?
27. Why are shared topics/groups across CI workers still dangerous even with UUID event IDs?
28. Which background processes must stop before test cleanup?
29. How can IdPs, Redis, and payment providers complicate distributed consistency?
30. What recovery policy should exist when a missing event never arrives?

## 34. Final Testing Checklist

- [ ] Source authority and aggregate version semantics are explicitly defined.
- [ ] `eventId` stays unchanged across retries, replays, and outbox publishing.
- [ ] Aggregate versions are never compared across different aggregates.
- [ ] Event time, processing time, and commit/publish time are distinguished.
- [ ] Timestamps/LWW never replace state machines where domain rules forbid it.
- [ ] Explicit transition tables exist and invalid branches are tested.
- [ ] Source DB version updates and outbox inserts share one transaction.
- [ ] Gaps are never skipped blindly for delta events.
- [ ] Inbox deduplicates per consumer and event identity.
- [ ] Same-version/different-payload conflicts are detected.
- [ ] Clear gap strategy exists: retry, durable buffer, snapshot fetch, or reconcile.
- [ ] If ACKing after buffering, the pending store is durable with recovery paths.
- [ ] On gap exceptions, inbox markers roll back.
- [ ] Unique constraints, row locks, or CAS guard against concurrent misapplication.
- [ ] Side effects attach to committed transitions rather than running before version guards.
- [ ] Outbox relays never mint fresh `eventId`/versions when retrying the same logical event.
- [ ] Rebuild replays suppress payments/emails unless explicitly allowed by contract.
- [ ] Late corrections carry audit trails and causal identities.
- [ ] Sagas track prerequisites/idempotency for cross-aggregate changes.
- [ ] Event-time windows have dedicated grace/lateness tests.
- [ ] Metrics cover oldest pending age, gaps, stale events, conflicts, and convergence.
- [ ] Tests confirm E3 entered the gap branch rather than reading a snapshot before consumption.
- [ ] DB rollback tests verify both inbox markers and outbox rows.
- [ ] Concurrency tests run against a real PostgreSQL engine.
- [ ] At least one broker integration test forces out-of-order delivery.
- [ ] Assertions read committed state rather than uncommitted test transactions.
- [ ] Polling/async waits use timeouts and diagnostics, never fixed sleeps.
- [ ] Tenant/order/event ID fixtures are isolated per invocation.
- [ ] Kafka topics/groups have clear ownership and never touch other CI workers' data.
- [ ] Listeners/relays/reconcilers stop before cleanup.
- [ ] Spring TestContext caching aligns with container lifecycles.
- [ ] Logs/metrics omit unnecessary secrets and PII.
- [ ] Tests run independently, in suites, repeatedly, and in parallel without method-order dependency.
- [ ] Reports clearly scope claims to handler/DB, Kafka broker, replay, or deployment coverage.

## Conclusion

**A late or out-of-order event is not itself a bug; bugs happen when applications equate arrival order with business order and mutate state in violation of contracts.** Safe handling requires durable aggregate identity/versions, explicit state machines, duplicate–stale–gap–conflict classification, strong DB transactions and constraints, and recovery policies for missing versions.

Kafka partition ordering reduces certain reorderings yet never replaces idempotency, outboxes, reconciliation, or cross-service causal dependencies. Timestamps serve event-time analytics well, yet cannot by themselves guard order/payment/inventory state machines.

In **integration tests**, deliberately deliver v3 before v2, replay older events, simulate post-commit crashes, test concurrent application, and audit forbidden transitions. Combine **JUnit, Spring TestContext, Kafka/PostgreSQL Testcontainers**, ownership-scoped fixtures, and bounded polling to verify both final states and side effects—catching genuine distributed-consistency defects without creating interference across parallel CI workers.

# Per-Entity Versioning and Sequence Gap Detection

In an event-streaming system, multiple events often affect the same business entity, such as an order, account, or customer profile. An order may be created, paid, packed, shipped, and completed in succession. A read model or consumer must know which events have already been applied so stale state never overwrites newer state, while also detecting when an intermediate change is missing.

Kafka guarantees record order within each partition. However, partition order alone does not prove a consumer has received every change for an entity. Events can be emitted out of order across multiple publishers, retries, or parallel outbox streams; consumers can also filter out certain event types. Applications therefore often require a per-entity sequence number and rules to detect sequence gaps (*sequence gaps*).

This lesson focuses on defining versions/sequences, distinguishing them from Kafka offsets and schema versions, detecting duplicate, stale, or ahead-of-sequence events, and handling them safely in Java/Spring Kafka.

After this lesson, learners can:

- Design monotonically increasing sequence numbers for an entity's events.
- Distinguish `eventSequence`, `aggregateVersion`, `eventId`, `schemaVersion`, and Kafka `offset`.
- Build an algorithm to identify the next expected event, duplicates, and sequence gaps.
- Persist projection state and buffered pending events safely across consumer retries or restarts.
- Choose among partition-level retries, per-entity buffering, replay, or snapshot loading to recover from gaps.
- Monitor and test out-of-order delivery, missing events, and concurrent processing scenarios.

## 1. Why Per-Entity Versioning Is Needed

Suppose order `order-8472` emits three events:

| Sequence | Event | Expected Status |
|---:|---|---|
| 1 | `OrderPlaced` | `CREATED` |
| 2 | `OrderPaid` | `PAID` |
| 3 | `OrderShipped` | `SHIPPED` |

If the projection receives sequences 1, 2, 3, it updates status cleanly in order. Yet if it receives 1, 3, 2 and blindly overwrites status with whichever arrived last, `OrderPaid` can revert status from `SHIPPED` back to `PAID`. If sequence 2 is lost completely, the projection may not know how the order jumped from `CREATED` to `SHIPPED` or why a critical change is missing.

Each event should therefore carry entity-scoped identity and ordering metadata:

- `eventId`: unique identifier for one event emission.
- `aggregateId` or `entityId`: identifier of the affected entity.
- `eventSequence`: monotonically increasing number for the event within that entity's stream.
- `aggregateVersion`: revision of aggregate state at emission time, if the domain uses this concept.
- `schemaVersion`: payload structure version.
- `occurredAt`: business timestamp, useful for tracing though not a substitute for sequence numbers.

An event envelope might look like:

```json
{
  "eventId": "e6cba0dd-7a34-4f8f-9f25-9c73a40c1d62",
  "eventType": "OrderPaid",
  "schemaVersion": 2,
  "aggregateId": "order-8472",
  "aggregateVersion": 7,
  "eventSequence": 12,
  "occurredAt": "2026-11-20T10:22:00Z",
  "payload": {
    "paymentId": "payment-991",
    "amount": 1250000,
    "currency": "VND"
  }
}
```

`eventSequence` is the event's position in a defined stream; `aggregateVersion` is the aggregate's state revision; `schemaVersion` describes the data format. These three numbers might coincide in a simple design, but they solve three distinct problems and should not be conflated by default.

In particular, if one aggregate update emits two events, both can share the same `aggregateVersion` yet require distinct `eventSequence` values if consumers process each event in order. Conversely, if an aggregate increments its version on internal changes that emit no public events, using `aggregateVersion` as a sequence creates legitimate gaps that consumers cannot distinguish from lost events.

## 2. Defining Sequences So Gap Detection Is Meaningful

A sequence detects missing events only when its incrementing rule is well-defined. In the simplest model, every published event in a stream receives the next integer: 1, 2, 3, 4... per `aggregateId`.

For example, the emitter maintains `next_event_sequence` inside the same transaction that persists business changes and writes to the outbox. When generating an event, the service allocates the next sequence, saves the envelope to the outbox, and commits. The publisher emits only committed outbox records. This guarantees sequences reflect the authoritative source's committed order.

When an aggregate emits multiple event types, decide which set of events the sequence covers. Two common models exist:

1. **Sequence across the aggregate's entire event stream.** Consumers must receive every event to keep the cursor contiguous. If a particular event does not change a read model, the consumer still processes it as a no-op to advance the cursor.
2. **Dedicated sequence for a specific projection or filtered stream.** Use only when the producer or emission layer explicitly assigns sequences for that filtered subset.

Never filter out an event type on the consumer side while expecting the aggregate-wide sequence to remain contiguous. For example, if a projection subscribes only to `OrderPaid` and `OrderShipped` while skipping `OrderAddressChanged`, receiving sequence 9 followed by 11 looks like a missing 10 even though 10 was intentionally filtered out. That produces false gaps caused by mismatching sequence contracts and subscription scope.

### Allocating Sequences at the Source

Sequences must be allocated in a concurrency-safe way. If two concurrent requests modify the same order, neither may read the same current value and emit duplicate next sequences. Use optimistic locking, row locks, or per-aggregate serialization.

In a relational database, the aggregate table can store `event_sequence`:

```sql
BEGIN;

SELECT event_sequence
FROM orders
WHERE order_id = :orderId
FOR UPDATE;

UPDATE orders
SET status = :newStatus,
    event_sequence = event_sequence + 1
WHERE order_id = :orderId;

INSERT INTO outbox_event (
    event_id,
    aggregate_id,
    event_sequence,
    event_type,
    payload,
    created_at
) VALUES (
    :eventId,
    :orderId,
    :nextSequence,
    :eventType,
    :payload,
    CURRENT_TIMESTAMP
);

COMMIT;
```

This illustrates allocating a sequence and writing to the outbox atomically; actual SQL should fetch or return the updated sequence per your database dialect. What matters is that updating business state, allocating the sequence, and writing the outbox happen in one transaction. If it rolls back, both the sequence increment and outbox row roll back.

The Outbox Publisher must also preserve per-aggregate order. If multiple workers poll outbox rows in parallel, a worker handling sequence 12 could publish before another worker finishes sequence 11. Partition worker assignments by aggregate key, fetch only the next pending sequence per aggregate, or ensure consumers detect and buffer gaps. An outbox solves dual-writes between database and Kafka; by itself, it does not guarantee parallel publishers emit in order.

## 3. Distinguishing Entity Order from Kafka Order

Kafka assigns monotonically increasing offsets within each partition. For a given topic and partition, offsets indicate log append order. Kafka does not assign a global offset across partitions, nor are offsets entity versions.

| Concept | Scope | Used For |
|---|---|---|
| `eventId` | Single event | Identifying the same event across redeliveries or retries. |
| `eventSequence` | One entity in an event stream | Detecting the next event, duplicates, stale deliveries, or gaps. |
| `aggregateVersion` | Aggregate state | Identifying the business revision of an aggregate. |
| `schemaVersion` | Payload contract | Selecting deserialization and schema compatibility rules. |
| Kafka `offset` | One partition of one topic | Tracking read position, commits, and replay in a partition. |
| `occurredAt` | Timestamp | Time-based auditing; unreliable for establishing strict order. |

Using `aggregateId` as the Kafka message key normally routes an entity's events to the same partition. Consumers in a group read each partition in log order, providing a helpful layer of ordering protection. However, keys cannot repair events a producer already emitted out of order. If an outbox publisher sends sequence 12 before 11, Kafka faithfully stores them as received: 12 then 11.

Ordering can also break when:

- Multiple producers or multiple outbox workers emit events concurrently for one aggregate.
- Retrying an ambiguous send occurs after a newer event was already sent.
- A consumer dispatches work to an async thread pool and updates the database concurrently.
- Increasing partition counts changes key-to-partition mappings while older records are still in flight.
- A replay or backfill emits records in an order different from the live stream.

Producer idempotence and careful retry configuration curb duplicate writes or reordering from a single producer, but cannot replace domain-managed sequences. When per-entity ordering must hold across producers, serialize sequence allocation and emission at the source or use an ordered distribution pipeline.

## 4. Algorithm for Detecting Duplicates, Stale Events, and Gaps

Each projection stores `lastAppliedSequence` per entity. When an event arrives with `incomingSequence`, compare it with the expected next sequence:

| Condition | Interpretation | Typical Action |
|---|---|---|
| `incomingSequence <= lastAppliedSequence` | Event was already applied or is older than cursor. | Safely ignore after checking `eventId`/sequence consistency. |
| `incomingSequence == lastAppliedSequence + 1` | Exact next expected event. | Apply to projection and advance cursor. |
| `incomingSequence > lastAppliedSequence + 1` | Sequence gap; one or more prior sequences are missing. | Buffer as pending, retry, or recover missing events. |

For example, if the current cursor for `order-8472` is 20:

- Receive 20: duplicate or stale delivery; do not reapply.
- Receive 21: exact next event; apply and advance cursor to 21.
- Receive 24: 22 and 23 are missing; do not update the read model as though 24 were contiguous.

```mermaid
flowchart TD
    A[Receive event] --> B{eventSequence vs lastApplied}
    B -->|<= lastApplied| C[Duplicate or stale: do not reapply]
    B -->|= lastApplied + 1| D[Apply in transaction]
    D --> E[Advance cursor]
    E --> F[Drain next waiting pending events]
    B -->|> lastApplied + 1| G[Store pending or trigger retry]
    G --> H[Recover missing sequences]
    H --> D
```

Never replace these rules with timestamps alone. Two events can share identical timestamps, clocks drift across hosts, and publish time can differ from business occurrence time.

## 5. Persisting Cursors and Deduplicating in the Read Model

A projection can store the last applied sequence directly on the read-model table:

```sql
CREATE TABLE order_summary (
    order_id             VARCHAR(64) PRIMARY KEY,
    status               VARCHAR(24) NOT NULL,
    total_amount         DECIMAL(19, 2) NOT NULL,
    last_event_sequence  BIGINT NOT NULL
);
```

For auditing and redelivery protection, maintain an inbox table of applied events:

```sql
CREATE TABLE projection_inbox (
    event_id        UUID PRIMARY KEY,
    aggregate_id    VARCHAR(64) NOT NULL,
    event_sequence  BIGINT NOT NULL,
    processed_at    TIMESTAMP NOT NULL,
    UNIQUE (aggregate_id, event_sequence)
);
```

The `event_id` primary key prevents applying the same event twice. The `(aggregate_id, event_sequence)` unique constraint detects two distinct events claiming the same sequence slot—typically a severe emitter or contract bug. If your stream intentionally permits multiple record types to share a sequence, adjust the uniqueness constraint to match that design.

To buffer ahead-of-sequence events, use a separate pending table:

```sql
CREATE TABLE pending_projection_event (
    event_id        UUID PRIMARY KEY,
    aggregate_id    VARCHAR(64) NOT NULL,
    event_sequence  BIGINT NOT NULL,
    event_type      VARCHAR(128) NOT NULL,
    payload         TEXT NOT NULL,
    received_at     TIMESTAMP NOT NULL,
    UNIQUE (aggregate_id, event_sequence)
);
```

Pending storage must retain the full envelope and payload so processing can resume after restarts. Never mark an event as applied in the inbox while it is merely buffered in pending. If using a single combined inbox table, clearly separate `PENDING` and `APPLIED` states, transitioning to `APPLIED` only inside the transaction that updates the read model.

A transaction applying an event should:

1. Lock or conditionally update the aggregate's projection state.
2. Check whether `eventId` and sequence already exist.
3. Apply only the exact next sequence.
4. Write the inbox entry and update the read model in the same transaction.
5. Check pending for contiguous next sequences and apply them in order.

In SQL, compare-and-set ensures the cursor advances strictly from the prior sequence:

```sql
UPDATE order_summary
SET status = :newStatus,
    total_amount = :newTotal,
    last_event_sequence = :incomingSequence
WHERE order_id = :orderId
  AND last_event_sequence = :incomingSequence - 1;
```

If 0 rows are updated, never assume it is a transient failure. Read the current cursor to classify why: stale event, gap, uninitialized aggregate, or a concurrent update by another consumer. For brand-new aggregates, safely initialize a state row with cursor 0 before applying sequence 1, or load a snapshot at a confirmed watermark sequence.

## 6. Processing Example in Java/Spring Kafka

Example DTO definition:

```java
public record OrderEvent(
    UUID eventId,
    String aggregateId,
    long eventSequence,
    String eventType,
    Instant occurredAt,
    JsonNode payload
) {}
```

The code below illustrates projector logic. `ProjectionStateRepository`, `PendingEventRepository`, and `ProjectionInboxRepository` are application abstractions whose locking, buffering, and inbox writes must use appropriate database statements and constraints.

```java
public enum ApplyResult {
    APPLIED,
    DUPLICATE_OR_STALE,
    GAP_BUFFERED
}

@Service
public class OrderProjectionService {
    private final ProjectionStateRepository states;
    private final ProjectionInboxRepository inbox;
    private final PendingEventRepository pending;
    private final OrderSummaryRepository summaries;

    public OrderProjectionService(
            ProjectionStateRepository states,
            ProjectionInboxRepository inbox,
            PendingEventRepository pending,
            OrderSummaryRepository summaries) {
        this.states = states;
        this.inbox = inbox;
        this.pending = pending;
        this.summaries = summaries;
    }

    @Transactional
    public ApplyResult accept(OrderEvent event) {
        if (inbox.existsByEventId(event.eventId())) {
            return ApplyResult.DUPLICATE_OR_STALE;
        }

        // lockOrCreate locks the aggregate state row inside the transaction.
        ProjectionState state = states.lockOrCreate(event.aggregateId());
        long last = state.lastEventSequence();

        if (event.eventSequence() <= last) {
            return ApplyResult.DUPLICATE_OR_STALE;
        }

        if (event.eventSequence() > last + 1) {
            pending.insertIfAbsent(event);
            return ApplyResult.GAP_BUFFERED;
        }

        applyNext(event, state);
        drainContiguousPending(state);
        return ApplyResult.APPLIED;
    }

    private void applyNext(OrderEvent event, ProjectionState state) {
        summaries.apply(event);
        inbox.insertApplied(event.eventId(), event.aggregateId(),
                            event.eventSequence());
        states.advance(state, event.eventSequence());
        pending.deleteIfPresent(event.aggregateId(), event.eventSequence());
    }

    private void drainContiguousPending(ProjectionState state) {
        while (true) {
            long next = state.lastEventSequence() + 1;
            OrderEvent waiting = pending.find(state.aggregateId(), next)
                .orElse(null);
            if (waiting == null) {
                return;
            }
            applyNext(waiting, state);
        }
    }
}
```

This example assumes `lockOrCreate` locks a state row per aggregate even if none exists yet—which may require insert-if-absent followed by `SELECT ... FOR UPDATE` or equivalent locking. `applyNext` must update the read model, inbox, cursor, and remove the pending entry in one transaction. Any failure rolls back the entire transaction so no half-applied state persists.

The listener delegates to the service:

```java
@Component
public class OrderEventListener {
    private final OrderProjectionService projection;

    public OrderEventListener(OrderProjectionService projection) {
        this.projection = projection;
    }

    @KafkaListener(
        topics = "orders.events",
        groupId = "order-summary-projection-v2"
    )
    public void onMessage(OrderEvent event) {
        ApplyResult result = projection.accept(event);
        // GAP_BUFFERED is acknowledged only after pending commits durably.
        // If persisting pending fails, let the exception propagate for retry.
    }
}
```

If the service commits to the database and the consumer crashes before committing the Kafka offset, Kafka redelivers the record. The inbox and cursor ensure redelivery does not apply changes twice. When a gap is buffered in pending and the transaction commits, the listener can acknowledge the Kafka record because pending work is durably stored; subsequent events or recovery will drain it once the missing sequence arrives.

`@Transactional` here manages the database transaction, not a distributed transaction across DB and Kafka. When updating external databases, rely on inbox, sequence checks, and idempotent operations to handle redeliveries safely.

## 7. Choosing a Gap Handling Strategy

No single gap strategy fits every system. Choose based on ordering requirements, replay capabilities, acceptable latency, and blast radius when an aggregate stalls.

### Partition-Level Retry

The consumer withholds offset acknowledgement on a gap record and retries after a backoff. This prevents later records in the same partition from bypassing a failing record when processing sequentially. However, one entity missing an event stalls all other entities sharing that partition (*head-of-line blocking*). Bound retries, pause/resume partitions properly, and alert when wait durations exceed thresholds.

### Per-Entity Pending Buffer

The consumer persists ahead-of-sequence events in a database pending table and commits the Kafka offset once saved. When missing events arrive, the projector applies them and drains contiguous buffered events. Other entities in the partition continue progressing, though pending buffer size, wait timeouts, sequence collisions, and recovery sweeps must be managed.

### Replaying Missing Events

When an event store or full history log exists, the system can request replay of missing sequences for that aggregate. Verify whether the replay source can query by `aggregateId` and sequence. A Kafka offset identifies log position in a partition; it does not directly answer "where is sequence 22 of order-8472?" unless the application maintains an index or mapping.

### Loading a Snapshot and Continuing

If history is too long or expired from retention, fetch a trusted snapshot of the aggregate or read model at sequence `N`, set the cursor to `N`, and process events from `N+1` onward. The snapshot must include every field the projection needs, and its watermark sequence must be captured consistently with the data. Updating snapshot data and cursor separately risks skipping or duplicating boundary events.

### Escalating to Error Remediation

If a sequence is missing because the producer never emitted it, data violated the contract, or retention expired the source record, infinite retries will never self-heal. Emit alerts, preserve evidence, identify the authoritative source, and perform controlled repair. A dead-letter topic can hold unprocessable records, yet moving a gap event to a DLT and continuing as though sequences were intact does not constitute recovery.

## 8. Example of Recovering from a Gap

Suppose `order-8472`'s projection is at sequence 40, and the consumer receives sequence 43 first:

1. Compare 43 against expected next sequence 41; detect 41 and 42 are missing.
2. Save the full event 43 into `pending_projection_event` under unique key `(aggregate_id, event_sequence)`.
3. Commit the pending transaction and acknowledge event 43's Kafka offset.
4. When event 41 arrives, the projector applies 41 and advances the cursor to 41.
5. The projector checks pending, finds 42 (once 42 arrives, or when draining after 42), applies 42, and advances cursor to 42.
6. The projector next finds pending 43, applies 43, and advances cursor to 43.
7. Delete applied pending rows and insert matching inbox records inside each update's transaction.

If event 41 does not arrive within the allowed SLA window, record the open gap, missing sequence numbers, detection time, and related Kafka coordinates. A recovery job can query the event source for 41 and 42. If the source confirms 41 or 42 was never emitted, operators must repair from the authoritative source or load a snapshot—never bump the cursor manually to skip over unknown gaps.

## 9. Synchronizing Multiple Consumers or Threads

Kafka consumer groups assign partitions exclusively per member, yet that alone does not protect the database if an application fans out tasks concurrently for the same aggregate. Two handlers could both read cursor 40, with one applying 41 while the other applies 42 before 41 commits.

Protect against races with one of these mechanisms:

- Process records sequentially within each partition and avoid dispatching records from the same partition to uncontrolled parallel workers.
- Lock the aggregate's projection row via `SELECT ... FOR UPDATE` inside the transaction.
- Use optimistic locking or compare-and-set requiring the current cursor to equal `incomingSequence - 1`.
- Enforce a unique constraint on `(aggregate_id, event_sequence)` so two events cannot occupy one sequence slot.

During consumer rebalances, a partition may move to another consumer while an earlier request is still finishing. Database constraints and transactions must still enforce correctness without relying solely on consumer lifecycle exclusivity.

Never hold a database transaction open while waiting for a missing event to arrive on Kafka. Commit the pending state, release connections, and resume when data or recovery runs. Long transactions hold locks and exhaust connection pools across unrelated aggregates.

## 10. Rebuilds, Snapshots, and Contract Changes

When launching a new projection or updating projection logic, establish its initial cursor. Replaying from the start initializes the cursor at the stream's first sequence. Loading a snapshot requires publishing its sequence watermark so the consumer applies only subsequent events and handles boundary events cleanly.

`schemaVersion` does not alter `eventSequence` semantics. A payload at schema version 3 can still be aggregate sequence 18. When evolving schemas, keep the ability to deserialize events still in retention or upcast them during replay. Never bump `eventSequence` simply because a schema changed, and never reuse an old sequence for a new event.

If a projection consumes only a subset of an event stream, decide clearly how the cursor advances:

- Consume all event types and advance the cursor even on events that do not modify the read model.
- Maintain a dedicated sequence specific to the subset of events that projection receives.
- Seed checkpoints or snapshots from a process that observes the complete stream.

Never advance a cursor mechanically to the end of a topic if unapplied events or pending gaps remain. Kafka offsets and entity sequences are separate coordinate systems; projection checkpoints should preserve enough context to correlate them during replays.

## 11. Monitoring Sequence Gaps in Production

Consumer lag measures distance between the consumer offset and a partition's log end offset. Low lag does not prove every entity is contiguous: a consumer may have committed the offset of a gap event into `pending` while that pending entry sits stalled for hours.

Track these metrics:

- Total open gaps and number of entities with open gaps.
- Age of the oldest open gap and time from detection to resolution.
- Pending event count, pending insertion/drain rates, and storage size.
- Duplicate, stale, sequence-collision, and schema-error event counts.
- Latest applied sequence and update latency for critical projections.
- Consumer lag, throughput, processing duration, retries, rebalances, and DLT rates.

Structured logs should capture `aggregateId`, `eventId`, `eventSequence`, `lastAppliedSequence`, topic, partition, offset, and processing outcome. Avoid putting `aggregateId` into high-cardinality metric labels; use logs, traces, or diagnostic queries per entity.

Effective alerting distinguishes transient gaps, long-lived gaps, growing pending backlogs, and sequence collisions. Brief gaps often stem from publisher ordering or retries; prolonged gaps point to lost events, misconfigured filters, or source bugs.

## 12. Scenarios to Test

Before deployment, verify at least these cases:

| Scenario | Expected Result |
|---|---|
| Receive contiguous sequences 1, 2, 3 | All applied cleanly; cursor equals 3. |
| Receive duplicate `eventId` | No second state mutation occurs. |
| Receive sequence lower than cursor | Read model does not regress to stale state. |
| Receive sequence 5 while cursor is 2 | Detect missing 3, 4; buffer pending or retry per policy. |
| Receive 3, then 4 while 5 is pending | Apply 3, 4, then drain 5 in strict order. |
| Two events with different IDs sharing one sequence | Detect collision rather than silently picking one. |
| Two threads updating the same aggregate concurrently | Only one valid next update commits; the other re-evaluates. |
| Database commits while Kafka offset fails to commit | Redelivered event produces no duplicate update. |
| Consumer crashes after persisting pending | Pending survives restart and drains later. |
| Projection filters out an event type | No false gap raised; cursor follows sequence contract. |
| Load snapshot at sequence N | Apply N+1 onward without missing boundary events. |
| Partition increase or parallel replay | Sequences still detect and block out-of-order updates. |

## 13. Design Rules to Agree Upon

Before implementing per-entity versioning, align on:

1. Is the ordering unit an aggregate, an entity, or a substream? Is the identifier stable across its full lifecycle?
2. Does `eventSequence` increment for every published event or only one event type? Does the consumer receive that entire set?
3. How is the sequence allocated atomically with the business transaction and outbox?
4. Can emitters or publishers reorder events during retries or parallel execution?
5. On a gap, does the consumer stall the partition, buffer pending, replay, or load a snapshot? Who owns stale gaps?
6. How are cursor, inbox, pending state, and read model committed atomically?
7. Can historical sources be queried by aggregate and sequence? Is retention long enough for recovery?
8. Which metrics and alerts verify projections are caught up and gap-free?

Per-entity versioning establishes an explicit ordering contract for Kafka applications. When sequences are allocated reliably at the source, compared against persisted cursors by consumers, and backed by gap recovery, systems catch duplicates, stale events, and missing updates instead of silently corrupting read models.

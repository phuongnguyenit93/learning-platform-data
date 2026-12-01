# Idempotent Consumers and Tracking Processed Events

In a NoSQL architecture using **events and Change Data Capture (CDC)**, a committed change at the source can flow through an outbox, change stream, message broker, workers, and multiple read models. This flow decouples writes from read/integration systems, yet raises a critical question: **if the same event is delivered twice, does the consumer perform the same action twice?**

Example event:

```json
{
  "eventId": "evt-order-501-paid-v18",
  "type": "OrderPaid",
  "aggregateId": "O-501",
  "aggregateRevision": 18,
  "amountMinor": 299800,
  "currency": "VND"
}
```

A consumer receives the event to add revenue:

```text
revenueByDay[2026-11-14] += 299800
```

On the first attempt, the addition commits. Immediately afterward, the worker crashes **before ACKing the message**. The broker redelivers the same event; if the consumer adds it again, revenue jumps to **599600 VND**, even though there was only **one** payment transaction.

The solution is designing an **idempotent consumer**: reprocessing the same event within a defined scope produces no additional business effect, even when messages are redelivered, workers move across machines, ACKs are lost, or systems recover from older checkpoints. This requires a **stable event identity**, **reliable processed-event state**, and an **atomic or recoverable mechanism** linking event marking to effect application.

This lesson belongs to **NoSQL Database → Events and CDC**, progressing from definitions to designs for MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, Java consumers, common pitfalls, testing, and operations.

> Transaction capabilities, consistency, retention, transaction/CDC APIs, and “exactly-once” features differ across products, versions, topologies, and configurations. Code snippets are design patterns; verify your system's exact protocols and documentation before production deployment.

## 1. What Is an Idempotent Consumer?

A consumer receives an event \(e\) and transforms state \(s\) via a function \(F(s,e)\).

For the **same event** \(e\), we desire:

\[
F(F(s,e),e)=F(s,e)
\]

within the scope of the business effect being protected.

Example:

```text
Event e18 = OrderPaid(O-501, 299800 VND)

First delivery:
    create revenue contribution for e18.

Second delivery:
    detect e18 already applied.
    no second contribution.

Third delivery:
    still no second contribution.
```

The word “idempotent” does not mean a message is sent only once. It means **redelivery does not corrupt the effect**.

Distinguish:

- **Idempotent state update:** the same snapshot written multiple times yields the same final data result.
- **Idempotent business processing:** other effects—emails, payments, counter increments, API calls, and downstream events—are not duplicated.
- **Scoped idempotency:** an event ID is processed once **per projection/consumer purpose**; it does not mean only one consumer across the entire system can process the event.

For example, two legitimate consumers both read `OrderPaid`: one builds an order card, and one computes revenue. Never use a single “system-wide processed” marker that causes the second consumer to skip a needed event.

## 2. Why Can Events Appear Multiple Times?

Common causes:

1. The broker uses **at-least-once delivery**, redelivering messages lacking an ACK.
2. The consumer writes to the target successfully and crashes before committing its offset/checkpoint.
3. The ACK is sent, yet the broker never receives it due to a network partition.
4. A consumer group rebalances, shifting partition ownership.
5. A CDC connector restarts from an older checkpoint.
6. An outbox publisher publishes successfully and crashes before marking the row published.
7. Retries from throttling/timeouts; the target request committed while the client never received the response.
8. A dead-letter queue (DLQ) is replayed manually or automatically.
9. A snapshot backfill runs concurrently with a CDC stream.
10. A migration replays history or rebuilds projections.
11. An external webhook is resent with the same event ID.
12. A producer emits two copies due to a bug or creates events with different IDs for the same business transition.

Any architecture supporting recovery via retries/replays must expect **duplicate deliveries**.

## 3. At-Most-Once, At-Least-Once, and Exactly-Once

| Model | Characteristics | Trade-offs |
| --- | --- | --- |
| **At-most-once delivery** | Does not retry after the decision point | Processing can be lost |
| **At-least-once delivery** | Retries until acknowledged per policy | Can deliver duplicates |
| **Exactly-once within a transaction scope** | Effect applied once within a supported protocol boundary | Requires coordinated transaction/dedup/commit |
| **End-to-end exactly-once** | One business effect across all external systems occurs once | Impossible automatically if DB, broker, HTTP, and providers share no protocol |

A broker advertising exactly-once semantics **does not automatically make** `UPDATE revenue += amount` in a separate NoSQL store exactly-once. If the broker's transaction does not cover the target database, consumers still require idempotency.

A practical, provable target:

```text
At-least-once event delivery
    +
Atomic deduplication and effect
    =
At-most-once application of each recognized event
within the target's defined authority and retention window.
```

For **liveness** (eventually applying successfully), you also need retries, error handling, recovery, and monitoring; deduplication alone does not prevent missed events.

## 4. IDs That Must Not Be Confused

A system may carry many identifiers:

| ID | Example | Used to |
| --- | --- | --- |
| `businessOperationId` | `pay-O-501-1` | Identify a single business intent |
| `eventId` | `evt-O-501-r18` | Identify an emitted domain event |
| `aggregateId` | `O-501` | Identify the source entity |
| `aggregateRevision` | `18` | Order changes of one aggregate |
| `transactionId` | `tx-781` | Identify a transaction within its defined scope |
| `sourceLogPosition` | `partition/P0/offset42` | Track read progress in the source stream |
| `brokerMessageId` | Broker-assigned ID | Identify a message/delivery per broker |
| `deliveryAttempt` | `3` | Observe delivery attempt count |
| `consumerName` | `revenue-v2` | Identify a processing purpose |
| `projectionVersion` | `2` | Distinguish read-model logic/schema |

**No single ID can always substitute for all the others.**

A single `OrderPaid` transition can emit **multiple** distinct valid domain events for different tasks, while the same event can undergo multiple broker deliveries.

## 5. Distinguishing Event Identity from Business Identity

Suppose a producer bug occurs:

```text
evt-100: OrderPaid(O-501, paymentIntent PAY-501, 299800)
evt-101: OrderPaid(O-501, paymentIntent PAY-501, 299800)
```

Two different `eventId`s, yet both represent the **same payment intent** and the same state transition.

Deduplicating solely by `eventId` allows the consumer to add revenue twice. This calls for two layers of protection:

- **Delivery deduplication:** the same `eventId` is not applied twice.
- **Business deduplication:** the same `paymentIntentId`/`chargeId`/`orderRevision` does not create two effects violating the same invariant.

Conversely, the same `aggregateId=O-501` can have multiple valid events:

```text
OrderCreated r1
OrderPaid r18
OrderRefunded r22
```

Deduplicating solely by `aggregateId` wrongly drops distinct events. **The right key must match the identity and semantics of what is being applied.**

## 6. Minimum Fields an Event Should Carry

An illustrative envelope:

```json
{
  "eventId": "evt-O-501-r18",
  "eventType": "OrderPaid",
  "eventSchemaVersion": 2,
  "tenantId": "T1",
  "aggregateType": "Order",
  "aggregateId": "O-501",
  "aggregateGeneration": 1,
  "aggregateRevision": 18,
  "businessOperationId": "pay-O-501-1",
  "occurredAt": "2026-11-14T08:00:00Z",
  "payload": {
    "paymentIntentId": "PAY-501",
    "amountMinor": 299800,
    "currency": "VND"
  }
}
```

Meaning:

- `eventId` stays stable across every publish/retry/replay.
- `tenantId` scopes data isolation and access permissions.
- `aggregateGeneration` guards against delete/recreate of an identity if permitted by the domain.
- `aggregateRevision` represents per-aggregate order when reliably issued by the source.
- `businessOperationId` supports business-level deduplication.
- `eventSchemaVersion` enables interpreting historical payloads.
- `occurredAt` serves audits; **never assume it gives global ordering**.

**The producer must never generate a new event ID each time it retries the same committed event.** The ID should be generated/persisted alongside the authoritative source event or outbox record.

## 7. Consumer Identity Must Be Scoped

An `OrderPaid` event needs to be processed by:

```text
Consumer A: orders-by-customer
Consumer B: daily-revenue
Consumer C: fraud-evaluation
Consumer D: notification-outbox
```

Each consumer has its **own destination and effect**.

If sharing a common `processed_events` table:

```text
PK = (consumerId, eventId)
```

where `consumerId` must identify a durable **logical consumer purpose**, not a random pod name:

```text
("orders-by-customer-v2", "evt-O-501-r18")
("daily-revenue-v1", "evt-O-501-r18")
```

When `daily-revenue-v1` scales from one to ten pods, `consumerId` must not change per pod; all pods must share one consistent deduplication store.

A migration from `daily-revenue-v1` to `v2` must decide explicitly whether to **replay and recompute everything** for v2—never merely delete old markers and let the consumer re-apply onto the same live production revenue aggregate.

## 8. Inbox / Processed-Events Ledger

One record:

```json
{
  "consumerId": "daily-revenue-v1",
  "eventId": "evt-O-501-r18",
  "tenantId": "T1",
  "eventFingerprint": "sha256:...",
  "status": "APPLIED",
  "sourceStream": "orders",
  "sourcePartition": "P3",
  "sourceOffset": 98172,
  "aggregateId": "O-501",
  "aggregateRevision": 18,
  "effectReference": "revenue-contribution-O-501-PAY-501",
  "processedAt": "2026-11-14T08:00:01Z"
}
```

`APPLIED` should mean **the effect within the consumer's scope has committed**, not merely “the worker received the message.”

This table/collection is commonly called:

- Inbox.
- Processed event ledger.
- Deduplication store.
- Consumer receipt table.
- Message handling journal.

You do not always need a separate record for every event if the target can store the **event identity directly as a unique contribution key**, provided equivalent proof exists that the effect was applied.

## 9. Fundamental Conditions for Reliable Deduplication

A ledger works when:

1. The `(consumerId, eventId)` key is protected by **atomic uniqueness/conditional insert**.
2. Reads and writes to the ledger use strong enough consistency to recognize a committed application.
3. The ledger is written **in the same atomic scope as the protected effect**, or backed by an explicit recovery protocol.
4. Same `eventId` with a different payload is detected via fingerprint/payload semantics.
5. Markers live long enough to cover the practical replay window.
6. Concurrent workers cannot both apply one event due to read-before-write races.
7. The target supports resume/recovery when a commit ACK is lost.
8. The ledger also records permanent business rejections when needed so they are not reprocessed as new events.
9. Tenant and consumer scopes never collide.
10. Auditing/reconciliation exists to catch discrepancies between markers and business effects.

An in-memory `HashSet<String>` inside one Java pod loses all safety after a restart or with multiple pods.

## 10. Mistake: Check, Then Apply, Then Mark

Dangerous pseudocode:

```java
if (!processedEvents.exists(event.eventId())) {
    revenueRepository.increment(event.amountMinor());
    processedEvents.insert(event.eventId());
}
```

Race:

```text
Worker A: EXISTS e18 -> false
Worker B: EXISTS e18 -> false

Worker A: INCREMENT revenue
Worker B: INCREMENT revenue

Worker A: INSERT marker e18
Worker B: INSERT marker e18 -> duplicate
```

Even with a unique constraint on the marker, **B already added the money before its insert was rejected**.

The fix is placing the **condition and effect inside one atomic commit**, or redesigning effect storage to be idempotent by business key.

## 11. Opposite Mistake: Mark First, Then Apply

Seemingly safe code:

```java
if (processedEvents.insertIfAbsent(eventId)) {
    revenue.increment(amount);
}
```

If the two operations do not share a commit boundary:

```text
T0: INSERT marker e18 -> success.
T1: Process crash.
T2: Revenue not incremented.
T3: Broker redelivers e18.
T4: Marker exists -> consumer skips.
```

Outcome: the event **permanently loses its effect** even though the ledger claims it was processed.

“Inserting the marker succeeded” only proves it was **claimed**, not that the effect completed. Distinguish `CLAIMED/PENDING` from `APPLIED` in two-stage workflows.

## 12. Atomic Effect + Marker: The Easiest Model to Prove

Within the target database's transaction scope:

```text
BEGIN TRANSACTION

    INSERT processed_events(
        consumerId,
        eventId,
        fingerprint,
        status=APPLIED
    )
    IF ABSENT

    APPLY business effect:
        insert revenue contribution
        or update projection

COMMIT TRANSACTION
```

When the transaction commits:

```text
marker exists AND effect applied
```

When the transaction aborts:

```text
marker absent AND effect not applied
```

If the commit response is lost, the consumer must not assume the transaction failed; it must **inspect the ledger/read source or retry per transaction protocol**. When the broker redelivers, `insert-if-absent` allows only one processing path to succeed.

This assumes the database **genuinely supports atomic transactions across the records written**. If the store lacks cross-partition transactions, redesign storage/identity or the workflow.

## 13. Diagram of a Consumer with Atomic Deduplication

```mermaid
flowchart TD
    A[Receive event e] --> B[Parse + validate schema/tenant]
    B --> C{Valid event identity?}
    C -->|No| Q[Quarantine / DLQ with audit]
    C -->|Yes| D[Begin atomic target transaction]
    D --> E{Insert inbox marker IF ABSENT}
    E -->|Exists with same fingerprint| F[Skip effect, verify receipt]
    E -->|Same ID, different fingerprint| Q
    E -->|New| G[Apply business effect in transaction]
    G --> H{Commit succeeded?}
    H -->|Yes| I[ACK/checkpoint]
    H -->|Unknown| J[Authoritative lookup/recovery]
    H -->|Explicit abort| K[Bounded retry or DLQ]
    F --> I
    J --> L{Already applied?}
    L -->|Yes| I
    L -->|Unclear| K
    L -->|Definitely not applied| D
```

A consumer can be called **effect-idempotent** when duplicate deliveries, unknown commit outcomes, and worker crashes never produce a second application.

## 14. Crash Window: Commit Target Before Broker ACK

Typical timeline:

```text
T0 Broker delivers e18.
T1 Worker starts processing.
T2 Target transaction commits:
      inbox[e18] = APPLIED
      revenue += 299800
T3 Worker crashes before ACK.
T4 Broker redelivers e18.
T5 Worker finds inbox[e18] = APPLIED.
T6 Worker ACKs; no revenue increment.
```

This is the **desired** behavior.

If the offset commits **before** T2:

```text
T1 Commit broker offset.
T2 Process crash.
T3 Target lacks effect.
T4 Broker assumes message processed.
```

The event can lose its effect. Therefore, under at-least-once processing, **never ACK/checkpoint before the target effect and marker are durably confirmed**.

## 15. ACKs/Checkpoints Track Read Progress, Not Business Receipts

Distinct concepts:

```text
ACK:
    Broker may stop sending a specific delivery.

OFFSET:
    How far the consumer has progressed in a stream partition.

PROCESSED MARKER:
    Consumer/target records that an event produced its effect.

BUSINESS RECEIPT:
    A business operation committed per contract.
```

You might observe:

```text
Offset P0=500 committed.
Inbox e18=APPLIED.
Read projection revision=18.
```

All three traces are useful, yet none replaces the others.

Offsets change during:

- Repartitioning.
- Rebalances.
- Consumer group resets.
- Topic/stream recreation.
- DLQ replays.
- Snapshot bootstraps/backfills.
- Data exports/imports.

**Using offsets alone for lifecycle-wide deduplication is often insufficient**, especially when events are republished or switch sources/partitions.

## 16. Offsets Must Commit Within Partition Scope

Suppose a consumer processes concurrently:

```text
Partition P1:
    offset 100 processing slow
    offset 101 completed
    offset 102 completed
```

If it commits checkpoint `103` (the next offset) while `100` has not finished, a crash can prevent `100` from ever being redelivered.

A mechanism is needed to ensure:

```text
Only advance contiguous committed offsets.
```

Or enforce sequential processing per partition if workload/ordering permits.

Never maintain a `lastSeenOffset=max(...)` variable during parallel processing that skips unfinished messages. Across multiple partitions, offsets have no global order.

## 17. Consumer Group Rebalances and Lease Ownership

A partition shifts from Worker A to Worker B:

```text
A is processing e18.
Group rebalance happens.
B receives e18.
A resumes late.
```

Without atomic deduplication, both A and B can write the business effect.

Broker partition assignment limits normal concurrency, yet **cannot replace target-side idempotency** because in-flight attempts can still overlap.

When using leases/epochs:

```text
workerEpoch=21
workerEpoch=22
```

write destinations should enforce fencing/version checks when stale workers must be blocked. Lease expiration **does not automatically make all in-flight requests from A vanish**.

## 18. Two Deduplication Keys May Be Necessary

Example:

```text
Delivery ID:
    eventId = evt-100

Business ID:
    paymentIntentId = PAY-501
```

A revenue projection might require:

```text
processed_events:
    (consumerId, eventId) unique

revenue_contributions:
    (tenantId, providerChargeId) unique
```

Why:

- Broker duplicates same `eventId`: blocked by inbox.
- Producer emits two events with different `eventId`s for the same charge: blocked by unique contribution.
- A valid subsequent event has a separate refund: uses its own refund transaction ID rather than deduplicating by shared `orderId`.

**Business deduplication keys must follow invariants.** Never use `orderId` to block all order events if an order can legitimately have multiple payments/refunds.

## 19. Distinguishing Idempotent Upserts from Idempotent Increments

### Snapshot Projection

```json
{
  "orderId": "O-501",
  "sourceRevision": 18,
  "status": "PAID"
}
```

If the payload describes the **complete required state**, the projection can:

```text
replace if incoming revision > current revision
```

within the proper generation and via atomic compare-and-write.

### Delta Projection

```json
{
  "eventId": "evt-O-501-r18",
  "type": "RevenueCaptured",
  "deltaMinor": 299800
}
```

With:

```text
totalRevenue += deltaMinor
```

retries are not idempotent. You need unique event/business identities or per-event contribution records.

A `lastRevision` guard scoped to one order **does not always protect** a revenue aggregate combining events across many orders.

## 20. Strong Pattern: Contribution Rows by Business Identity

Instead of directly doing:

```text
dailyRevenue[T1,2026-11-14] += 299800
```

persist an identifiable record:

```json
{
  "contributionId": "charge-CH-781",
  "tenantId": "T1",
  "businessDay": "2026-11-14",
  "amountMinor": 299800,
  "currency": "VND",
  "kind": "CAPTURE"
}
```

With a unique key:

```text
(tenantId, contributionId)
```

When the same charge arrives via two events:

```text
INSERT contribution if absent
    -> only one row.
```

Summary tables can be recomputed from contributions or updated by a separate deduplicated pipeline. This approach is typically far easier to reconcile than a historyless running counter.

Still evaluate volume, partitioning, query capacity, and retention; not every use case needs a long-lived ledger.

## 21. Same eventId, Changed Payload

Two messages:

```json
{
  "eventId": "evt-18",
  "amountMinor": 299800
}
```

and:

```json
{
  "eventId": "evt-18",
  "amountMinor": 399800
}
```

If the consumer sees the marker and skips blindly, it can mask a producer/schema/corruption incident.

Store a **fingerprint or semantic payload signature**:

```text
same eventId + same meaning:
    ALREADY_PROCESSED

same eventId + different meaning:
    IDENTITY_COLLISION / CONFLICTING_PAYLOAD
    quarantine + incident
```

Fingerprints should be computed from a **canonical semantic representation** per schema version and policy, not merely hashing arbitrary JSON bytes if field order, defaults, or delivery metadata vary.

Never automatically treat the same `eventId` with a different payload as a brand-new event, as that breaks deduplication.

## 22. Consumer States: RECEIVED, CLAIMED, APPLIED, FAILED

A system may use:

```text
UNSEEN
CLAIMED
PROCESSING
APPLIED
REJECTED
NEEDS_REVIEW
```

With explicit definitions:

- `CLAIMED`: processing lease acquired, **effect not yet proven**.
- `PROCESSING`: in progress; governed by lease/expiry/recovery.
- `APPLIED`: proof of committed effect exists.
- `REJECTED`: event processed and business rules permanently decline application; terminal semantics must be defined.
- `NEEDS_REVIEW`: insufficient automated proof, awaiting investigation.

Diagram:

```mermaid
stateDiagram-v2
    [*] --> UNSEEN
    UNSEEN --> CLAIMED: Acquire processing lease
    CLAIMED --> PROCESSING: Begin work
    PROCESSING --> APPLIED: Verified effect commit
    PROCESSING --> REJECTED: Verified permanent business rejection
    CLAIMED --> UNSEEN: Lease expires / retry protocol
    PROCESSING --> NEEDS_REVIEW: Unknown external outcome
    NEEDS_REVIEW --> APPLIED: Reconciliation confirms
    NEEDS_REVIEW --> REJECTED: Reconciliation rejects
```

If `CLAIMED` commits separately before the effect, workers must implement a **resume/reclaim protocol**. Never treat `CLAIMED` as `APPLIED` when encountering a duplicate.

## 23. For Long-Running Work, Do Not Hold DB Transactions Open

A consumer might call a payment gateway taking several seconds or await approval. Never hold a NoSQL transaction open across external network calls:

```text
BEGIN DB TRANSACTION
    write inbox marker
    call external provider (may timeout)
    write effect
COMMIT
```

Risks:

- Transaction timeouts/locks/conflicts.
- Provider charge succeeds, then DB rolls back.
- Transaction callbacks get retried.
- Worker crashes after external effect.
- DB cannot atomically commit with the provider.

Instead:

```text
Phase 1:
    durably register command/intent with stable operationId

Phase 2:
    call external provider idempotently

Phase 3:
    reconcile provider outcome

Phase 4:
    commit local effect and terminal receipt
```

Enforce leases/fencing, stable provider idempotency keys, and **never ACK as business-complete** when only claimed without a durable workflow continuing the work.

## 24. Idempotency Across Outbox and Inbox

An architecture:

```mermaid
flowchart LR
    CMD[Command] --> SOURCE[(NoSQL source + outbox)]
    SOURCE --> PUB[Outbox publisher]
    PUB --> BROKER[(Broker)]
    BROKER --> C1[Consumer A]
    BROKER --> C2[Consumer B]
    C1 --> DB1[(Projection A + inbox A)]
    C2 --> DB2[(Projection B + inbox B)]
```

Properties to prove:

1. Source commit and outbox event intent share an atomic boundary or recovery protocol.
2. Publishers may publish duplicates; **`eventId` does not change**.
3. Consumers A and B have separate inboxes per purpose.
4. Each consumer writes its inbox marker alongside its effect in a target transaction or idempotent replacement.
5. Consumers ACK only after a durable processing result.
6. During broker/topic replays, consumers preserve accurate business effects.
7. Reconciliation exists if an event is lost or a target diverges from the source.

Outbox solves **source→broker dual-writes**; inbox solves **broker→consumer duplicate delivery**. The two patterns usually work together.

## 25. Why Kafka “Exactly-Once” Does Not Automatically Solve NoSQL

A Kafka transaction can provide atomicity over **Kafka output records and consumer offsets within Kafka's protocol scope**. However, a consumer doing:

```text
Read Kafka event
Update MongoDB revenue
Commit Kafka offset
```

does not automatically have an atomic transaction spanning MongoDB and Kafka.

Crash windows:

```text
MongoDB commits -> Kafka offset not committed:
    event is redelivered.

Kafka offset commits -> MongoDB not committed:
    event can be skipped.
```

Target-side idempotency or a proven integration protocol is required. Kafka Streams and certain connectors have specific semantics; confine claims strictly to **covered systems**, never extrapolating to email, Redis, DynamoDB, or payment providers.

## 26. CDC Connectors Can Emit Records Different from Domain Events

CDC from a database log typically reports:

```json
{
  "table": "orders",
  "operation": "UPDATE",
  "key": "O-501",
  "before": { "status": "PENDING" },
  "after": { "status": "PAID" }
}
```

A storage mutation **is not necessarily** equivalent to a single domain event:

- One transaction can touch many records.
- One domain transition can produce many mutations.
- An update might only bump `lastSeenAt` with no business event.
- Debezium/change streams/update events carry connector-specific metadata.
- Re-snapshots can emit “current” records after CDC updates were already processed.
- Before images are not always available depending on configuration.

Consumers must know whether they are handling:

1. A **domain event** with a stable business identity.
2. A **storage change event** carrying source position/transaction identity.
3. A **snapshot row** for materializing current state.
4. A **tombstone/delete** to remove a projection.
5. An **operational metadata event** with no business effect.

Never apply a blanket rule “every message is a payment” when the stream is just CDC on an orders table.

## 27. Generating Event IDs for CDC When the Source Lacks eventId

Some CDC sources expose:

```text
sourcePartition
logSequence
transactionId
table
primaryKey
operationIndex
```

You can build a deduplication key from a **documented set of metadata guaranteed unique and stable within the stream's scope**.

Questions to ask:

- Is the log position unique within a source generation?
- After a connector restart, does the identity remain identical?
- After a resnapshot/topic recreation, does the identity stay stable?
- Can one transaction contain multiple row events sharing a log position?
- Does `sourcePartition` change on resharding?
- Can events be republished to another topic with new metadata?
- Does the consumer need deduplication by *business operation* rather than storage mutation?

**Never assume `(topic,partition,offset)` is a permanent business event ID.** It may suffice to identify deliveries within one log generation, yet does not survive every migration/replay.

When long-lived business deduplication is needed, it is usually best for the **producer/source to persist a durable domain `eventId` or `businessOperationId` at commit time**.

## 28. Event Identity Must Survive Publisher Retries

A producer bug:

```text
Source commit OrderPaid.
Publisher attempt 1:
    eventId = random-101
    send -> broker ACK lost.

Publisher attempt 2:
    eventId = random-102
    send -> success.
```

Consumers see two event IDs and cannot tell they represent the same committed transition without a business key.

Good design:

```text
Outbox row:
    eventId = evt-O-501-r18

Publisher attempt 1:
    send same eventId.

Publisher attempt 2:
    send same eventId.
```

An `eventId` should be **created upfront and persisted durably with the event intent**; never allocate a new ID per `publish()` call.

## 29. Event Ordering Is Not Guaranteed Globally

One aggregate:

```text
O-501:
    rev18 PAID
    rev19 REFUND_REQUESTED
    rev20 REFUNDED
```

A consumer may receive:

```text
rev20, rev18, rev19
```

due to routing, retries, DLQs, or reprocessing.

If events are **full-state snapshots** with authority-issued revisions, a projection can use `replace-if-newer` within the same `(aggregateId,generation)`.

If events carry **deltas**:

```text
rev18: paidMinor += 299800
rev20: refundedMinor += 299800
```

dropping rev18 simply because rev20 was seen corrupts totals. Preserve every required event, deduplicate, and enforce **gap detection**.

**Idempotency prevents duplicates; ordering/gap handling prevents lost or inverted transitions. Neither replaces the other.**

## 30. Is `lastProcessedRevision` Enough?

A simplification:

```text
state[O-501].lastProcessedRevision = 20

if incoming.revision <= 20:
    skip
```

Works best when:

- Every event is a full replacement snapshot.
- Revisions have reliable ordering within the same aggregate/generation.
- No intermediate delta needs applying.
- Compare-and-replace is atomic.
- Deletes/tombstones are guarded.
- There are no source identity collisions.

Unsuitable when:

- Events carry deltas that must all be summed.
- One aggregate emits multiple event types with independent side effects.
- Multiple payment/refund events share one revision.
- Source revisions do not increment monotonically as assumed.
- Snapshot/bootstrap runs alongside CDC.
- One consumer aggregates across multiple source partitions.

**Never use `lastRevision` as an all-purpose deduplication key unless event semantics prove it valid.**

## 31. Concurrent Snapshot and CDC: One Source of Legitimate Duplicates

When bootstrapping a read model from existing data:

```text
T0: Take/identify source snapshot.
T1: Backfill O-501 state rev17.
T2: Live CDC event O-501 rev18 arrives.
T3: Snapshot rev17 is applied late.
```

If the snapshot performs blind upserts, the read model regresses from rev18 back to rev17.

You need:

- Compatible boundary milestones between snapshot and stream.
- Idempotent writes to the target.
- Version/generation guards.
- Replay from an appropriate source position.
- Gap detection when stream retention expires.
- Distinguishing snapshot rows from domain events.
- Avoiding double-counting aggregates across the snapshot and matching change events.

A bootstrap plan may need a **catch-up phase** before traffic cutover. “Backfill read all rows” does not prove CDC changes were not lost.

## 32. Deletes, Tombstones, and Resurrection

Timeline:

```text
rev7:  Profile ACTIVE
rev8:  Profile DELETED
replay: rev7 arrives after delete
```

If the target merely deletes the key without saving metadata:

```text
consumer receives rev7:
    target key absent
    insert ACTIVE
```

Deleted data **reappears**.

You need:

- Tombstones or deletion generations/revisions.
- Conditional application so older events cannot overwrite deletes.
- Retention sufficient for late replays/rebuilds.
- Never treating `NOT_FOUND` from an eventual cache as proof an entity never existed.
- Privacy/retention constraints on read models and logs.
- Tests rebuilding from older snapshots after deletions.

Deduplicating by `eventId` does not stop resurrection when rev7 and rev8 are **two distinct events**. This is a **version/ordering/delete** problem beyond idempotency.

## 33. Processed Marker TTL Is a Safety Boundary

Example:

```text
Dedup marker TTL = 24 hours
Broker retention = 7 days
DLQ replay = 30 days
Manual backfill = anytime
```

An older event can reappear after its marker expires; the consumer will apply it again.

Base retention on:

- Broker/message retention.
- DLQ retention and replay policies.
- Webhook provider redelivery windows.
- Maximum consumer outage duration.
- Restoring older backups/checkpoints.
- Migration/rebuild replays.
- Business identity lifetime.
- Ability to reconcile from an authoritative ledger.
- Security, privacy, and storage cost.

Never pick a TTL purely to shrink the `processed_events` table. Financial domains typically need **business transaction identities/ledgers** outliving short-term cache markers.

## 34. Preventing the Deduplication Ledger from Becoming a Hot Spot

A poor design:

```text
processed_events:
    partitionKey = "ALL_EVENTS"
```

Millions of writes hit one partition, creating a hot key and throttling throughput.

Better choices:

```text
partition = hash(consumerId, eventId) / sharded key
logicalKey = (consumerId, eventId)
```

matched to the engine's uniqueness/conditional-write capabilities.

Or use:

- Per-aggregate idempotent state in the same partition.
- Per-event contribution rows with naturally distributed primary keys.
- Tenant/consumer and time bucketing if identity/lookups support it.
- Archival/compaction past a proven protection window.
- Separating projection state from audit history.

**Partitioning must never break uniqueness.** If the same logical event can land on two different shards due to an unstable routing function, duplicates slip through.

## 35. How Should an Idempotent Consumer ACK Duplicates?

Incoming e18:

```text
Inbox e18 = APPLIED, fingerprint matches.
```

The consumer can:

```text
skip business effect
ACK message
```

because the target already holds proof of completion.

However, if:

```text
Inbox e18 = PROCESSING
```

do not ACK as terminal **unless a separate durable workflow is guaranteed to finish processing and ACK semantics permit it**.

If:

```text
Inbox e18 = APPLIED but payload has a different fingerprint
```

do not ignore silently; quarantine and investigate because event identity is compromised.

If:

```text
Inbox lookup timeout
```

never treat it as `NOT_FOUND`. Let the broker redeliver per policy or execute an authoritative retry within budget.

## 36. Java: Event Structure with Clear Identity

Java 17 example:

```java
public record DomainEvent(
        String eventId,
        String tenantId,
        String aggregateId,
        long aggregateGeneration,
        long aggregateRevision,
        String eventType,
        int schemaVersion,
        String canonicalFingerprint,
        String payloadJson) {
}
```

Input validation:

- `eventId` and `tenantId` non-blank.
- `schemaVersion` supported or upcastable.
- Payload passes format and schema validation.
- Event type processed by this consumer only if mapped.
- Fingerprint verified against canonical payload.
- Valid aggregate identity and generation.
- Never log payloads containing PII or payment secrets.

Do not trust arbitrary fields from external producers; authentication/signatures, source-topic authorization, and validation may be required.

## 37. Java: Repository Abstraction for Atomic Inbox + Effect

An interface expressing the contract:

```java
public interface EventTransactionRepository {
    ProcessResult applyOnce(
            String consumerId,
            DomainEvent event,
            DomainEffect effect);
}

@FunctionalInterface
public interface DomainEffect {
    void apply(TxContext transaction, DomainEvent event);
}

public sealed interface ProcessResult
        permits NewlyApplied, AlreadyApplied, EventConflict {
}

public record NewlyApplied(String eventId)
        implements ProcessResult {}

public record AlreadyApplied(String eventId)
        implements ProcessResult {}

public record EventConflict(String eventId, String reason)
        implements ProcessResult {}
```

`TxContext` is an abstraction requiring a concrete adapter, not a built-in API of MongoDB/DynamoDB/Cassandra/Redis.

**Critical contract of `applyOnce`:**

```text
Marker unique insert + effect:
    one atomic transaction or proven equivalent.

If duplicate same fingerprint:
    no effect and ALREADY_APPLIED.

If same ID different meaning:
    EVENT_CONFLICT.

If commit outcome UNKNOWN:
    do not claim newly applied or safely absent.
```

Method names do not prove atomicity; integration tests and database transaction semantics are the proof.

## 38. Java: Consumer Processing and ACKing in the Right Order

Pseudocode close to real design:

```java
public final class RevenueConsumer {
    private final EventTransactionRepository repository;
    private final MessageAcknowledger acknowledger;

    public void onMessage(BrokerMessage message) {
        DomainEvent event = parseAndValidate(message.payload());

        ProcessResult result =
                repository.applyOnce(
                    "revenue-v1",
                    event,
                    (tx, e) -> tx.insertRevenueContribution(
                        e.tenantId(),
                        e.eventId(),
                        e.payloadJson()
                    )
                );

        if (result instanceof EventConflict) {
            quarantineWithEvidence(message, result);
            return;
        }

        // NewlyApplied / AlreadyApplied only after confirmed commit.
        acknowledger.ack(message);
    }
}
```

This is a structural example omitting `BrokerMessage`, `TxContext`, parsing, exception handling, and provider adapters. In production:

- `repository.applyOnce` must handle transaction conflicts.
- If the commit outcome is unknown, do not ACK until verified via receipt per policy.
- On transient errors, apply bounded retry/backoff or let the broker redeliver.
- On unparseable messages, apply a DLQ/quarantine policy before ACKing.
- If processing concurrently on a partition, commit contiguous offsets only.
- `quarantineWithEvidence` must also be durable; never let a poison event block a partition indefinitely without an operational path.

## 39. Runnable Java Demo: Crash After Apply Before ACK

This Java 17 example **runs inside a single JVM** to demonstrate the principle. It simulates a target protecting effect and marker inside a `synchronized` method, then intentionally delivers the event twice.

```java
import java.util.HashMap;
import java.util.Map;

public class IdempotentConsumerDemo {
    record Event(String id, long amountMinor) {}
    record Receipt(String eventId, long amountMinor) {}

    static final class ToyTarget {
        private final Map<String, Receipt> processed =
                new HashMap<>();
        private long revenueMinor;

        synchronized String applyOnce(Event event) {
            Receipt previous = processed.get(event.id());

            if (previous != null) {
                if (previous.amountMinor() != event.amountMinor()) {
                    throw new IllegalArgumentException(
                            "Same event ID, different payload");
                }
                return "DUPLICATE";
            }

            // Same critical section in demo:
            // production needs durable atomic DB operation.
            revenueMinor += event.amountMinor();
            processed.put(event.id(),
                    new Receipt(event.id(), event.amountMinor()));
            return "APPLIED";
        }

        synchronized long revenueMinor() {
            return revenueMinor;
        }
    }

    public static void main(String[] args) {
        ToyTarget target = new ToyTarget();
        Event event = new Event("e18", 299800L);

        System.out.println(target.applyOnce(event));

        // Simulate worker crash before broker ACK.
        System.out.println("Broker redelivers e18");

        System.out.println(target.applyOnce(event));
        System.out.println("Revenue = "
                + target.revenueMinor());
    }
}
```

Output:

```text
APPLIED
Broker redelivers e18
DUPLICATE
Revenue = 299800
```

**Important limitations:** `synchronized` and `HashMap` are not durable and do not protect across multiple Java pods, replica failovers, or external payments. The example illustrates algorithmic atomicity; real NoSQL adapters must use appropriate conditions/transactions.

## 40. Java and UNKNOWN Transaction Commits

Scenario:

```text
Java calls target transaction.
Target commits marker + effect.
Network drops commit response.
Java receives timeout.
```

Java must never do:

```text
catch(timeout):
    assume transaction rollback
    increment revenue again
```

Instead:

1. Preserve `eventId`/`consumerId`.
2. Use the driver's transaction recovery/retry protocol if available.
3. Look up the processed-event receipt via an authoritative read path.
4. If `APPLIED` and the fingerprint matches, ACK.
5. If inconclusive, keep UNKNOWN or let the message redeliver within budget.
6. Never treat `NOT_FOUND` from an eventual replica as proof of non-commit.
7. Alert when UNKNOWN remains unresolved too long.

An idempotent consumer must remain safe **even if checking the outcome also times out**.

## 41. MongoDB: Inbox and Projection in a Transaction

MongoDB supports multi-document transactions when topology and version allow. One design:

```text
db.processed_events:
    unique (consumerId, eventId)

db.revenue_contributions:
    unique (tenantId, providerChargeId)

Transaction:
    INSERT processed_events marker.
    INSERT contribution or update projection.
COMMIT
```

Ensure unique indexes match sharding/tenant scope; never assume all unique indexes across shards share identical semantics.

### MongoDB Java Driver Pseudocode

```java
try (ClientSession session = client.startSession()) {
    session.withTransaction(() -> {
        Document marker = new Document()
            .append("consumerId", "revenue-v1")
            .append("eventId", event.eventId())
            .append("fingerprint", event.canonicalFingerprint())
            .append("status", "APPLIED");

        processedEvents.insertOne(session, marker);

        Document contribution = new Document()
            .append("tenantId", event.tenantId())
            .append("contributionId", businessChargeId)
            .append("amountMinor", amountMinor);

        revenueContributions.insertOne(
            session, contribution);

        return null;
    });
}
```

This is a conceptual skeleton missing objects/imports/exception policies. Catching duplicate-key errors must verify **the marker belongs to the same payload** or **the contribution already carries the exact business meaning**; never treat every duplicate key blindly as success. Unknown transaction commit outcomes require the proper driver protocol.

**Never call email/payment providers inside a transaction callback** if the driver may retry that callback.

## 42. MongoDB: Using Aggregate Revision for Snapshot Projections

A consumer updates `orders_by_customer` with full-state events:

```javascript
db.orders_by_customer.updateOne(
  {
    tenantId: "T1",
    orderId: "O-501",
    generation: 1,
    revision: { $lt: 18 }
  },
  {
    $set: {
      status: "PAID",
      revision: 18
    }
  }
);
```

This is an illustrative condition; it **does not insert when the record is absent** and does not handle generations/deletes on its own. A proper upsert requires carefully designed predicates/indexes/duplicate-key conflict handling, especially under concurrent inserts and sharded targets.

Principles:

- Atomic conditional replace/upsert.
- Never decrease revision.
- Distinguish full snapshots from deltas.
- Retain tombstones/generations.
- Maintain a bootstrap/reconciliation path for missing events.
- Never use optimistic projection state to confirm payments at the authority.

## 43. DynamoDB: `TransactWriteItems` for Marker and Effect

One model:

```text
ProcessedEvents table:
    PK = CONSUMER#revenue-v1#EVENT#e18

RevenueContributions table:
    PK = TENANT#T1#CHARGE#CH-781
```

A `TransactWriteItems` call within supported API limits can contain:

```text
Put marker with condition attribute_not_exists(PK).
Put contribution with condition attribute_not_exists(PK).
```

Both puts commit together or fail together per contract, assuming no conflicts or limit violations.

When the transaction condition fails:

- `eventId` may already be processed.
- The business contribution for `chargeId` may already exist from another event.
- Same ID with a different payload.
- Another writer is concurrently processing.

Therefore, inspect authoritative items and compare fingerprints/identities before deciding to ACK.

### DynamoDB Notes

- Transaction client tokens have a service-defined idempotency window, **not a substitute for a long-lived business ledger**.
- Strongly consistent `GetItem` on the base table differs from eventual GSI reads.
- DynamoDB Streams has its own retention and consumer checkpoint semantics.
- Global Tables / multi-region uniqueness and transaction semantics must be evaluated under the exact active mode.
- A hot partition keyed solely by `consumerId` cannot handle millions of events; design distributed yet deterministic keys.

## 44. Cassandra/ScyllaDB: Conditional Guards Do Not Automatically Span Partitions

In Cassandra/ScyllaDB, a consumer can use LWT/CAS to claim a marker in one partition:

```sql
INSERT INTO processed_events (
  consumer_id, event_id, fingerprint, status
)
VALUES (?, ?, ?, 'CLAIMED')
IF NOT EXISTS;
```

However, note:

```text
LWT insert marker in partition A
+
UPDATE revenue in partition B
```

**does not automatically become an atomic serializable transaction** just because the first step uses LWT. If the worker crashes in between, the `CLAIMED` marker exists while revenue was never updated.

Approaches:

- Co-locate effect and marker inside the **same logical aggregate/partition** using engine-supported primitives and verifiable semantics.
- Store unique contribution records keyed by event/business key, then materialize aggregates.
- Build a durable inbox state machine `CLAIMED → APPLIED` with recovery/fencing.
- Use outbox/reconciliation to repair partial effects.
- If strict cross-partition atomicity is required and unsupported by the engine, reconsider source authority or transaction design.

Never treat CQL `BATCH` as an arbitrary multi-partition SQL transaction. LWT timeouts can leave the caller with UNKNOWN, requiring lookup/retries per driver version and consistency semantics.

## 45. Cassandra Counters, TTL, and Timestamps

Specific hazards:

- Counter mutations are not idempotent when executed twice.
- TTL can drop deduplication markers before the replay window closes.
- A retry using a different timestamp can alter mutation precedence.
- Tombstones and delete history affect resurrection.
- Replica/consistency levels affect marker lookups and reads.
- LWT/CAS incurs latency and contention costs.
- Overly wide partitions slow down queries and checkpoints.
- CDC formats/retention and tooling vary by system/version.

If an event contributes 299800 VND to revenue, **do not use counter increments without proven deduplication**. Prefer a contribution table summed in batches/windows to simplify recovery.

## 46. Redis: Lua for Effect and Marker in the Same Slot

A Redis example updating a counter and deduplication marker inside one Lua script:

```lua
-- KEYS[1] = revenue counter key
-- KEYS[2] = processed marker key for eventId
-- ARGV[1] = amount in minor units
-- ARGV[2] = canonical event fingerprint
-- ARGV[3] = dedup TTL seconds

local prior = redis.call("GET", KEYS[2])
if prior then
    if prior ~= ARGV[2] then
        return { "CONFLICT" }
    end
    return { "DUPLICATE" }
end

local amount = tonumber(ARGV[1])
local ttl = tonumber(ARGV[3])

if not amount or amount <= 0 or not ttl or ttl <= 0 then
    return { "INVALID" }
end

redis.call("INCRBY", KEYS[1], amount)
redis.call("SET", KEYS[2], ARGV[2], "EX", ttl)

return { "APPLIED" }
```

On a single Redis instance, the script executes atomically with respect to supported Redis operations. However:

- In Redis Cluster, multi-key scripts must obey same-hash-slot constraints.
- Once marker TTL expires, late replays can increment again.
- Replication/persistence/failover carry durability caveats.
- Financial data needs a stronger source of truth/ledger than a pure cache counter.
- Event IDs must be stable and fingerprints exact.
- If Redis is only a cache, revenue authority lives in another DB/ledger; never treat Redis markers as the final guarantee.

## 47. Redis Stream IDs and Consumer Groups

Redis Streams offers stream entry IDs and consumer group pending entries. This aids replay/claiming, yet does not remove the need for deduplication if a consumer:

```text
XREADGROUP event
APPLY external/NoSQL effect
Crash before XACK
Another consumer XCLAIM/XAUTOCLAIM and handles again
```

To stay safe:

- Use stream entry IDs or domain `eventId`s within the appropriate scope.
- Persist target-side processing receipts alongside effects.
- Only `XACK` after processing meets durability criteria.
- Implement recovery for pending entries.
- Never equate a stream entry ID with business operation identity when republishing to another stream.
- Monitor stream trimming/retention and pending messages.
- Account for operations with UNKNOWN commit outcomes.

## 48. External Events: Webhooks and Payment Providers

A webhook:

```json
{
  "providerEventId": "evt-provider-781",
  "paymentIntentId": "PAY-501",
  "providerChargeId": "CH-781",
  "type": "PaymentCaptured"
}
```

Providers can deliver webhooks multiple times; some providers may even emit **multiple event IDs** for the same business state per contract.

Required steps:

1. Verify webhook signature/authorization.
2. Deduplicate `providerEventId` when event IDs are stable.
3. Deduplicate business effects by `providerChargeId`/payment intent if required by invariants.
4. Validate amount, currency, merchant, and tenant.
5. Query provider authority when events conflict or arrive out of order.
6. Update order/payment ledgers along valid state machine transitions.
7. Never treat `AUTHORIZED` as identical to `CAPTURED` if the business distinguishes them.
8. When refunds occur, handle them as new events/operations with distinct IDs.
9. Audit callbacks, acknowledgments, and reconciliation.

Never let duplicate webhooks inflate revenue or ship goods twice.

## 49. Consumers That Emit Follow-Up Events Also Need an Outbox

A consumer that not only updates a target but emits a downstream event:

```text
OrderPaid event
    -> update order view
    -> publish IssueTicket command
```

If publishing succeeds and the consumer crashes before ACKing the message, redelivery can emit `IssueTicket` again.

One solution:

```text
Atomic consumer transaction:
    insert processed event marker
    update local effect
    insert outbox IssueTicket with stable commandId
COMMIT
```

The outbox publisher may publish duplicates, yet the `IssueTicket` consumer is also idempotent by `commandId`. This is a **chain of boundaries each with its own idempotency**, not a magic exactly-once flag.

## 50. Poison Events and DLQs: Never Mark APPLIED to Suppress Errors

An unparseable or schema-violating event:

```json
{
  "eventId": "e18",
  "type": "OrderPaid",
  "amountMinor": "not-a-number"
}
```

Options:

- Reject/quarantine with reason.
- DLQ containing original payload, event ID, source position, schema version, and safe metadata.
- Alert if the event is critical.
- Pause the partition or use a controlled skip policy preserving ordering.
- Fix consumer/schema and replay.
- If the business event is truly invalid, trigger upstream correction per business workflow.

Never write:

```text
processed_events[e18] = APPLIED
```

merely to let the consumer group advance its offset when the revenue effect was never processed. You may record **REJECTED/QUARANTINED** with distinct semantics, which is not equivalent to business completion.

## 51. Retry Budgets, Backoff, and Dead-Letter Queues

Never do:

```text
Event e18 fails -> retry instantly forever.
```

A transient failure can trigger a hot loop and stall the entire partition.

Include:

- Max concurrent processing per key/partition.
- Exponential backoff with jitter.
- Retry budgets per dependency/tenant.
- Distinguishing transient errors from permanent schema/business errors.
- Overall processing deadlines or escalation thresholds.
- DLQ/quarantine with audit trail, owner, and replay policy.
- Circuit breakers when target databases/providers are unavailable.
- Never silently violate ordering when sending a delta event to a DLQ.
- Durable checkpoints and rollback/replay plans.

Exhausting a retry budget **proves neither that the event was APPLIED nor business REJECTED**. Its status may be `NEEDS_REVIEW` with insufficient proof.

## 52. An Idempotent Read Model Can Still Be Stale

A consumer stores full snapshots:

```text
Order O-501 revision 18 = PAID.
```

If updates are idempotent and an event arrives twice, the target creates no duplicates. Yet if rev19 already committed at the source while CDC lags, the view remains at rev18.

Distinguish:

- **Idempotency:** never duplicating event effects.
- **Freshness:** is the target keeping up with the source?
- **Ordering:** does the target apply in proper order/causality?
- **Completeness:** were all required events received?
- **Authorization:** does the view leak data across tenants/permissions?

A projection that achieves idempotency yet drops events is **still wrong**. Metrics must measure multiple properties, not only blocked duplicates.

## 53. Source and Target States Can Conflict

Example:

```text
Source:
    O-501 status PAID, rev18.

Read model:
    O-501 status PENDING, rev17.

Processed ledger:
    evt-r18 = APPLIED.
```

If the marker says APPLIED while the view does not reflect rev18, possible causes include:

- Marker and effect did not commit atomically.
- A stale rev17 event overwrote the view afterward.
- The view was rebuilt from an older snapshot.
- A worker wrote to the wrong tenant/partition.
- Data was deleted or expired by TTL.
- Queries are reading from a lagging replica.
- Event schema transformers dropped or mis-mapped fields.
- Markers were copied while effects were omitted during snapshot restore.

**Reconcile source, marker, effect, and target revision**; never assume an event was properly applied solely because the ledger says APPLIED.

## 54. Reconciliation and Rebuilds

A periodic reconciliation mechanism can:

```text
For a window/tenant:
    scan authoritative source states / domain ledger
    compare target keyset
    compare generation, revision, canonical hashes
    verify deleted/tombstoned entities absent where needed
    repair conditional state
```

For aggregate deltas:

```text
Recompute expected revenue from unique payment ledger.
Compare with projection daily revenue.
Repair through a controlled rebuild, not blind increment.
```

When rebuilding:

- Target a new projection version or reset state in a controlled manner.
- Take a snapshot and start the change stream from a compatible boundary.
- Replay with the same event IDs/identities.
- Never duplicate effects already reflected in live production targets.
- Block stale snapshots from overwriting newer events.
- Check for gaps/retention expiration.
- Shadow-query or compare source vs. target.
- Cut over traffic only after correctness/freshness gates pass.

**Replaying history into a live revenue aggregate without deduplication** is a fast way to introduce severe drift.

## 55. Schema Evolution and Processed Fingerprints

Event v1:

```json
{
  "eventId": "e18",
  "type": "OrderPaid",
  "amount": 299800
}
```

Event v2:

```json
{
  "eventId": "e18",
  "type": "OrderPaid",
  "amountMinor": 299800,
  "currency": "VND",
  "schemaVersion": 2
}
```

If v1 and v2 carry the same **semantic meaning**, raw JSON hashes differ without representing a conflict. You need:

- Schema-versioned decoders/upcasters.
- A canonical semantic representation.
- Clear definitions of which fields carry business meaning.
- A migration strategy for older ledger fingerprints.
- Never default a missing amount to 0.
- Never drop critical business events just because a consumer lacks the new schema.
- Test replaying events across multiple schema versions.

However, if amount genuinely changed from 299800 to 399800 under the same `eventId`, that is a conflict requiring audit, not a schema migration.

## 56. Event Timestamps and Causal Ordering

A consumer might see:

```text
Event A occurredAt=10:00:02
Event B occurredAt=10:00:01
```

Two machines have clock skew; `occurredAt` does not reflect commit order by default.

Useful orderings depending on scope:

- Source aggregate revision.
- Source transaction sequence/log position.
- Per-partition broker order.
- Explicit causal dependency IDs.
- Database cluster/session commit tokens.
- Provider authoritative sequences/statuses.

Never apply “latest timestamp wins” to payment statuses or deletes/tombstones when correctness matters.

## 57. Multiple Event Types from One Aggregate

Example:

```text
Order O-501 rev18:
    OrderPaid

Order O-501 rev19:
    OrderAddressUpdated

Order O-501 rev20:
    OrderCancelled
```

The revenue consumer may only care about `OrderPaid` and `OrderRefunded`.

The shipping consumer may need `OrderAddressUpdated`, but only before a shipment is created.

The search consumer needs all three to keep current state fresh.

Therefore each consumer must define:

```text
Which event types?
What business effect?
What stable dedup key?
What ordering requirement?
What conflict behavior?
What retention/replay policy?
```

A shared “base consumer” can standardize envelope parsing, yet **must not enforce an identical idempotency policy across all domain effects**.

## 58. Metrics for Consumer Idempotency

```text
consumer_events_received_total
consumer_events_applied_total
consumer_events_already_applied_total
consumer_events_identity_conflict_total
consumer_events_rejected_total
consumer_events_quarantined_total

consumer_transaction_commits_total
consumer_transaction_aborts_total
consumer_unknown_commit_total
consumer_inbox_lookup_failures_total
consumer_processing_latency_seconds

consumer_retry_attempts_total
consumer_rebalance_inflight_total
consumer_lease_fencing_rejections_total
consumer_dlq_size
consumer_oldest_unprocessed_age_seconds

consumer_offset_lag_by_partition
consumer_gap_detected_total
consumer_out_of_order_events_total
consumer_duplicate_business_effect_total

projection_source_revision_lag
projection_missing_entities_total
projection_content_mismatch_total
projection_deleted_entity_mismatch_total
reconciliation_cases_open
reconciliation_time_to_terminal_seconds
```

These are suggested metric names, not product defaults.

Do not use `eventId`, `orderId`, or `userId` as metric labels due to high cardinality and data exposure risks; keep details in access-controlled logs/traces/audits.

## 59. Calculating the Duplicate Rate

Over a measurement window:

- \(N_{\mathrm{received}}\): deliveries received by the consumer.
- \(N_{\mathrm{duplicate}}\): deliveries matching an existing receipt with the same `eventId`/fingerprint.

Rate:

\[
D = \frac{N_{\mathrm{duplicate}}}{N_{\mathrm{received}}}
\]

Example:

```text
100,000 deliveries.
8,000 recognized duplicates.

D = 8%.
```

A high rate does not automatically mean corrupt data; it could be a post-outage replay. Still, it helps:

- Detect publisher retry storms.
- Detect failing consumer offset commits.
- Estimate write amplification.
- Track spikes after rebalances/recoveries.
- Evaluate deduplication lookup costs.

A more critical indicator is **duplicate business effects**—how often money/state was applied twice—which must equal 0 per the invariant.

## 60. Sizing the Processed-Events Ledger

Suppose:

```text
Events/s:             5,000
Marker size average:  220 bytes
Retention:            7 days
```

Estimated marker count:

\[
5{,}000 \times 86{,}400 \times 7 = 3{,}024{,}000{,}000
\]

Roughly **3.024 billion records** over seven days; equivalent raw payload:

\[
3{,}024{,}000{,}000 \times 220
 \approx 665{,}280{,}000{,}000 \text{ bytes}
\]

approximately **665 GB raw**, before indexes, replication, storage overhead, compaction, or backups.

These are illustrative numbers showing how large a dedup ledger can grow. You should:

- Choose minimal dedup keys/indexes.
- Align retention with actual replay risk.
- Use contribution identities where fitting.
- Archive/partition per engine capabilities.
- Apply compaction/storage tiering.
- Use idempotent full-state applies instead of per-snapshot markers where proven valid.
- Never arbitrarily delete markers before the replay window closes solely to cut costs.

## 61. Test 1: Crash After Target Commit Before ACK

```text
Given:
    revenue total = 0
    event e18 amount 299800

When:
    consume e18
    target marker+effect commit
    kill consumer before broker ACK
    restart consumer
    broker redelivers e18

Then:
    revenue total = 299800
    marker e18 = APPLIED
    no extra contribution
    broker eventually ACK/checkpoint
```

This test must inject the failure **after target commit**, not merely throw a mocked exception before writing.

## 62. Test 2: Two Workers Receive the Same Event

```text
Worker A and Worker B:
    same consumerId=revenue-v1
    same eventId=e18
    start simultaneously
```

Expected:

- One transaction/conditional insert wins.
- The other worker confirms a duplicate with matching fingerprint.
- One business effect.
- Zero lost updates or double increments.
- Does not rely on a single-JVM mutex to guard two pods.

Use a concurrency barrier and a real target database or production-like environment.

## 63. Test 3: Marker Written Separately Before Effect

Inject a fault into an **intentionally flawed design**:

```text
1. Insert processed event marker.
2. Crash before updating target.
3. Redeliver.
```

If the system skips the event, the test catches a **missing effect**. The design must switch to an atomic transaction or a claim-state/recovery protocol with clear liveness.

Never mark `APPLIED` before the effect commits.

## 64. Test 4: Effect Written Separately Before Marker

```text
1. Increment revenue.
2. Crash before insert marker.
3. Redeliver.
```

If revenue increments a second time, the test catches a **duplicate effect**.

This is the inverse of Test 3. Both prove that swapping the order of two separate writes **is not enough**; atomicity or a different idempotent model is required.

## 65. Test 5: Duplicate IDs with Different Payloads

```text
First:
    e18 amount=299800 -> APPLIED

Second:
    e18 amount=399800
```

Expected:

- Do not increase revenue.
- Do not silently return `ALREADY_APPLIED` as if the payload were valid.
- Record conflict/quarantine/incident.
- Retain enough metadata to investigate the producer/source.
- Do not expose sensitive data in logs.

## 66. Test 6: Two Events with Different IDs, Same Business Operation

```text
evt-100:
    PaymentCaptured charge=CH-781 amount=299800

evt-101:
    PaymentCaptured charge=CH-781 amount=299800
```

Expected:

- The inbox may treat them as two distinct events.
- The business contribution unique to `CH-781` applies **once**.
- Consumer distinguishes duplicate business effects from identity conflicts.
- Audits warn about producer duplication if needed.
- Does not suppress a legitimate refund carrying a different `refundId`.

## 67. Test 7: Out-of-Order Events

```text
rev19 = OrderCancelled
rev18 = OrderPaid
```

Expected per domain:

- Snapshot view does not regress from CANCELLED to PAID.
- Revenue consumer still records captures/refunds by unique business IDs.
- If delta event rev18 is required and arrives after rev19, never skip blindly.
- Gap detection/replay or source reconciliation runs.
- Terminal payment/order transitions have dedicated guards.

## 68. Test 8: Bootstrap Snapshot Alongside CDC

```text
Snapshot: O-501 rev17
Live CDC: O-501 rev18
Apply CDC rev18 first
Apply snapshot rev17 later
```

Expected:

- Final projection does not drop back to rev17.
- Does not double-count contributions from snapshot and CDC.
- Snapshot/stream milestones are recorded.
- Consumer detects retention gaps before cutover.
- Re-running the rebuild yields the same business state.

## 69. Test 9: Marker TTL Expires and Old Event Replays

```text
e18 processed and marker stored.
Advance time past marker TTL.
Redeliver e18 from DLQ.
```

Expected:

- Design still has a business-level unique guard or required archive lookup; **or** the test explicitly documents the expired guarantee boundary and policy forbids blind replays.
- No double charges/revenue within the committed business lifecycle.
- Alert if a replay exceeds the deduplication window.

## 70. Test 10: Premature Broker Offset Commit

```text
Partition offsets:
    100 processing slow
    101 completed
    102 completed
```

Inject a crash right after the system attempts to commit offset 103.

Expected: event 100 is not lost; checkpoints advance only across **contiguously processed offsets** or the consumer has another reliable recovery protocol.

## 71. Fault Injection Matrix

| Code | Scenario | Mandatory verification |
| --- | --- | --- |
| F01 | Target commits, ACK lost | Redelivery does not double-apply |
| F02 | Worker crashes before target commit | Event processed after restart |
| F03 | Marker commits before effect | No lost effect via recovery/atomicity |
| F04 | Effect commits before marker | No duplicate effect |
| F05 | Two workers handle same event | Unique/conditional guard succeeds |
| F06 | Consumer rebalances while in-flight | Stale owner does not corrupt state |
| F07 | Premature offset commit | Unprocessed events not skipped |
| F08 | Publisher retries same `eventId` | Consumer detects duplicate |
| F09 | Producer emits new `eventId` for same charge | Business deduplication blocks |
| F10 | `eventId` reused with different payload | Conflict quarantined |
| F11 | Poison schema event | Not falsely marked APPLIED |
| F12 | Older event arrives after newer event | Snapshot does not regress |
| F13 | Delta event has gap | Gap detected |
| F14 | Source snapshot mixed with live CDC | Backfill/replay does not overwrite |
| F15 | Marker TTL expires | Replay policy stays safe |
| F16 | Redis failover | Does not promise durability beyond contract |
| F17 | Stale GSI/secondary read | Does not misread absence |
| F18 | Delete followed by late replay | Entity not resurrected |
| F19 | Downstream provider timeout | Same operation ID + reconciliation |
| F20 | Inbox lookup timeout | Not treated as not-found |
| F21 | Consumer DLQ replay | Same identity + expected outcome |
| F22 | Cross-tenant same `eventId` | Composite key scopes properly |
| F23 | Schema v1→v2 replay | Canonical semantic fingerprint matches |
| F24 | Stream retention expires | Gap detected/rebuilt or fails safe |
| F25 | Multiple consumer purposes | Global marker never blocks other consumers |
| F26 | Target transaction commit unknown | Receipt readback/driver recovery |

## 72. Acceptance Criteria

| Code | Criterion | Evidence |
| --- | --- | --- |
| AC-01 | `eventId` stable across publisher retries | Outbox publish/replay test |
| AC-02 | Consumer ID stable per logical purpose | Multi-pod deployment test |
| AC-03 | Duplicate same event produces no second effect | Redelivery test |
| AC-04 | Different event IDs with same business intent do not double-effect | Business uniqueness test |
| AC-05 | Same ID / different semantic payload detected | Fingerprint conflict test |
| AC-06 | Marker and effect share atomic commit or recovery | Crash-window test |
| AC-07 | `CLAIMED` marker never confused with `APPLIED` | Lease/restart test |
| AC-08 | Consumer ACKs after durable outcome | Fail-after-commit test |
| AC-09 | Per-partition checkpoints never skip pending events | Parallel offset test |
| AC-10 | UNKNOWN transaction not treated as abort | Commit ACK-loss test |
| AC-11 | Concurrent workers never double-apply | Race/concurrency test |
| AC-12 | Stale workers fenced on ownership transfer | Rebalance/lease test |
| AC-13 | Full snapshot projections never regress revisions | Reorder test |
| AC-14 | Delta projections never skip required events | Gap test |
| AC-15 | CDC bootstrap/backfill neither drops nor multiplies changes | Snapshot+stream test |
| AC-16 | Deletes/tombstones prevent resurrection | Late-event test |
| AC-17 | Dedup retention satisfies replay contract | Delayed DLQ replay test |
| AC-18 | Source/target reconciliation detects drift | Key/revision/hash test |
| AC-19 | Poison events have DLQ and owner | Schema corruption test |
| AC-20 | External API effects use provider idempotency | Gateway timeout test |
| AC-21 | NoSQL read consistency suffices to verify receipts | Stale replica test |
| AC-22 | Multi-tenant IDs never collide or leak data | Authorization isolation test |
| AC-23 | Logs/traces carry `eventId` and business keys | Observability drill |
| AC-24 | Retries/backoff avoid dependency storms | Load/outage test |
| AC-25 | Replays into new projection versions are controlled | Blue-green rebuild test |
| AC-26 | Scope of “exactly-once” documented accurately | Architecture review |
| AC-27 | Target capacity handles inbox write overhead | Benchmark |
| AC-28 | Zero duplicate business effects per invariant | Source/ledger audit |

Specific thresholds (throughput, retention, time-to-terminal, and lag) must be determined by workload and business requirements.

## 73. Exercise 1: Distinguishing IDs

Given:

```text
OrderId:             O-501
PaymentIntentId:     PAY-501
ChargeId:            CH-781
OutboxEventId:       evt-100
BrokerPartition:     3
BrokerOffset:        901
DeliveryAttempt:     2
ConsumerId:          daily-revenue-v1
```

Tasks:

1. Choose the key to block redelivery of the same message.
2. Choose the key to block recording the same charge twice despite different `eventId`s.
3. Explain why `orderId` is insufficient when partial payments/refunds exist.
4. Explain why the broker offset is not a global business key.
5. Propose processed-events and contribution records.
6. Specify retention and replay policies.

**Hint:** `(consumerId,eventId)` and `(tenantId,chargeId)` protect two distinct scopes.

## 74. Exercise 2: Fixing a Dangerous Java Consumer

Code:

```java
void onEvent(Event e) {
    if (!inbox.exists(e.eventId())) {
        revenue.increment(e.amountMinor());
        inbox.insert(e.eventId());
    }
    broker.ack(e);
}
```

Fix it so that:

- There is no check-then-act race across two pods.
- Marker and effect sit in the same atomic transaction if supported by the engine.
- Same ID / different fingerprint is blocked.
- Never ACK if the commit outcome is UNKNOWN.
- Transient errors have backoff.
- Poison events go to a DLQ.
- No double application if the broker redelivers after a process crash.

**Hint:** `transaction(insert marker IF ABSENT + apply effect)`; ACK only after commit.

## 75. Exercise 3: Snapshot vs. Delta

Two event types:

```json
{
  "type": "OrderSnapshot",
  "orderId": "O-501",
  "revision": 18,
  "status": "PAID"
}
```

and:

```json
{
  "type": "RevenueDelta",
  "eventId": "e18",
  "deltaMinor": 299800
}
```

Tasks:

1. For snapshots, when does `replace-if-newer` suffice?
2. For deltas, which IDs are needed for deduplication?
3. If rev19 arrives before rev18, can rev18 be discarded?
4. If snapshot rev17 arrives after rev18, how should it be handled?
5. If the source record was DELETEd at rev20, how do you stop rev18 from resurrecting it?

## 76. Exercise 4: CQL/LWT and Cross-Partition

A consumer performs:

```text
INSERT processed_events IF NOT EXISTS
UPDATE revenue_by_day += amount
```

The two records sit in different partitions.

Tasks:

- Identify the two crash windows.
- Explain why an LWT on the marker does not create a cross-partition transaction.
- Design an inbox state machine or contribution ledger.
- Choose consistency/readback behavior on LWT timeouts.
- Test concurrent workers and marker TTL expiry.
- Explain how to reconcile revenue against the authoritative source.

## 77. Exercise 5: Payment Webhooks

Gateway sends:

```text
evt-100 PaymentCaptured CH-781
evt-100 PaymentCaptured CH-781 (duplicate)
evt-101 PaymentCaptured CH-781 (different eventId)
evt-102 PaymentRefunded RF-51 for CH-781
```

Tasks:

1. Define delivery deduplication IDs.
2. Define business unique keys for captures/refunds.
3. Distinguish `CAPTURED` and `REFUNDED` in the ledger.
4. Enforce amount/currency/merchant/tenant validation.
5. Propose a state machine preventing stale events from downgrading newer state.
6. Design provider reconciliation when evidence conflicts.
7. Specify tests proving zero double counting.

## 78. Exercise 6: CDC Migration and Replay

Read model `orders_by_customer_v1` is running; build `v2` from a snapshot and stream.

Tasks:

- Choose the snapshot/CDC boundary.
- Assign a distinct `consumerId` for v2.
- Preserve event IDs during republishing.
- Design idempotent snapshot upserts.
- Prevent stale backfill revisions from overwriting live updates.
- Detect retention gaps.
- Compare source-target keys/revisions/tombstones.
- Set cutover/rollback gates.
- Do not re-apply revenue deltas into the same production aggregate already calculated from v1.

## 79. Runbook When Duplicate Rates Spike Suddenly

### Phase 1 — Confirm Symptoms

1. Which consumer has an elevated duplicate delivery rate?
2. Are events sharing the same `eventId`, or different IDs with the same business key?
3. Are there broker rebalances, consumer restarts, or outbox publisher retries?
4. Is one source partition lagging much more than others?
5. Was a DLQ replay or CDC snapshot restarted?
6. Are marker lookups timing out or reading inconsistently?

### Phase 2 — Protect Correctness

7. Verify business uniqueness and atomic deduplication remain active.
8. If duplicate effects occurred, throttle sensitive downstream actions.
9. Never delete ledger rows to “clean up.”
10. Never commit offsets before effects just to reduce lag.
11. Never falsely mark poison events as APPLIED.
12. Preserve operation IDs and receipts for reconciliation.

### Phase 3 — Investigate Commit Boundaries

13. Do target markers and effects share a transaction?
14. Were there crashes between marker and effect?
15. Were there commit ACK losses causing UNKNOWN outcomes?
16. Were there consumer group rebalances with in-flight overlap?
17. Did checkpoints advance past unprocessed offsets?
18. Did the producer change `eventId` across retries?

### Phase 4 — Recover

19. Use the authoritative ledger to determine committed effects.
20. Replay from a safe checkpoint while preserving event IDs.
21. Use version-aware applies and deduplication.
22. Quarantine event ID conflicts.
23. Recompute projections/aggregates if markers and effects diverged.
24. Remediate missing events caused by gaps via rebuilds/repairs.
25. Monitor backlog and time-to-terminal.

### Phase 5 — Postmortem

26. Add deterministic crash-window tests.
27. Re-evaluate dedup retention against replay windows.
28. Audit consumer identities and schema evolution.
29. Measure duplicate suppression and business drift.
30. Reduce retry amplification and hot partitions.
31. Update runbooks and cutover policies.
32. Declare recovery only after reconciliation proves source-target parity.

## 80. Common Misconceptions

**“Kafka delivers once, so the consumer runs once.”** False; ACK losses, rebalances, and retries cause redeliveries.

**“Enabling broker exactly-once makes MongoDB/Redis automatically exactly-once.”** False; examine transaction boundaries.

**“Storing `eventId` in a `HashSet` is enough.”** Not across restarts or multiple pods.

**“Checking `eventId` first and inserting afterward stops duplicates.”** False; two workers can both check and see false.

**“Inserting the marker before the effect is always safe.”** Crashing between the two drops the effect.

**“Applying the effect before the marker is always safe.”** Crashing between the two duplicates the effect.

**“An ACKed offset proves the side effect committed.”** Not unless the checkpoint protocol enforces it.

**“One consumer processing an event means every other consumer skips it.”** Each logical consumer purpose has its own effect.

**“EventId is orderId.”** An order undergoes many events and many transitions.

**“Keeping the latest timestamp is enough to deduplicate.”** Clock skew and same-timestamp events break identity.

**“`INSERT IF NOT EXISTS` on a marker protects a counter in another partition.”** Cross-partition atomicity is not automatic.

**“Redis Lua scripts guarantee durability across failovers.”** Atomic execution is not synonymous with durable global commit.

**“Having `lastRevision` means `eventId` is unnecessary.”** Insufficient for deltas, multi-event revisions, and gaps.

**“A snapshot with a higher revision can discard all prior deltas.”** Only when semantics are strictly full replacement and intermediate effects are unneeded.

**“Events with the same ID but different amounts are normal duplicates.”** That is an identity conflict requiring investigation.

**“A 1-hour TTL suffices because brokers retry immediately.”** DLQ/manual replays can arrive days later.

**“Zero consumer exceptions means the projection is accurate.”** Mapping bugs, dropped events, or stale overwrites can still happen.

**“Wiping the target on rebuild and replaying old events restores accurately.”** Deletes/tombstones, retention, and event ordering can trigger resurrection.

**“When a target times out, assume the effect failed and apply again.”** Commit may have succeeded; inspect receipts first.

**“Calling a payment API is ordinary event processing.”** Providers require dedicated idempotency and reconciliation.

## 81. Implementation Checklist

```text
[ ] Every event carries a stable identity across publish/replay.
[ ] Consumer purposes/IDs are durably defined.
[ ] EventId and businessOperationId are not conflated.
[ ] Same ID / different payload is detected.
[ ] Atomic unique/conditional guard protects the dedup key.
[ ] Marker and effect share an atomic boundary or recovery protocol.
[ ] CLAIMED/PENDING is never treated as APPLIED.
[ ] ACKs/checkpoints occur after durable results.
[ ] Offsets never commit past unprocessed messages.
[ ] Rebalances/stale workers cannot create duplicate effects.
[ ] Snapshots vs. deltas have distinct ordering policies.
[ ] Aggregate revisions/generations are checked in proper scope.
[ ] Gap detection and out-of-order handling work properly.
[ ] CDC source identities/retention are explicitly documented.
[ ] EventIds stay unchanged across outbox publisher retries.
[ ] Marker TTL covers the realistic replay window.
[ ] Deletes/tombstones cannot be resurrected.
[ ] Full rebuilds and DLQ replays do not duplicate business effects.
[ ] External payment/email/webhook side effects have dedicated idempotency.
[ ] Tenant isolation, event authorization, and privacy are verified.
[ ] Metrics track duplicates, conflicts, gaps, drift, and lag.
[ ] Fault tests cover commit-before-ACK and both crash windows.
[ ] Reconciliation compares source and target.
[ ] “Exactly-once” claims always state their actual guarantee scope.
```

## Conclusion

**Idempotent consumers and processed-event tracking** are the foundation allowing NoSQL event pipelines and CDC to **retry, redeliver, rebalance, and replay safely**. When an event is delivered twice, what must be protected is not the network message count, but ensuring the **business effect applies only once within its committed scope**.

Reliable design starts with a **stable `eventId`, properly scoped consumer identity, and business operation keys where needed**, then protects `processed_events` via **conditional uniqueness** and **atomic commits alongside target effects**, or a state machine/recovery protocol when multiple systems cannot share a transaction. Consumers ACK only with durable processing proof. Commit timeouts must be treated as **UNKNOWN** until a receipt confirms otherwise, never assumed failed. Broker offsets track read progress, not business ledgers.

Finally, **idempotency does not replace ordering, completeness, or freshness**. In CDC and event sourcing, distinguish snapshots from deltas, handle duplicates/out-of-order/gaps, retain tombstones against entity resurrection, align deduplication retention with replay windows, and build reconciliation/rebuilds. Designs on MongoDB, DynamoDB, Cassandra/ScyllaDB, or Redis must respect the true atomicity and consistency boundaries of each engine.

A solid consumer is not one that “never sees duplicate events.” It is one that can **observe, recognize, record, and safely ignore already-applied events**, resume safely after crashes, and provide enough evidence to prove the system never inflated balances, never duplicated orders/notifications, and never lost business data when streams replay.

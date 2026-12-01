# Transactions with Derived Data, Indexes, or External Events in NoSQL

## 1. One Business Operation, Many Places to Update

Suppose a user submits an order. The application needs to:

1. Change `orders.status` from `DRAFT` to `SUBMITTED` in MongoDB.
2. Make the order appear in the Elasticsearch search index.
3. Invalidate or update the order-status cache in Redis.
4. Emit an `OrderSubmitted` event for the inventory and notification services.

If you write four sequential commands:

```text
1. MongoDB update order        OK
2. Elasticsearch index         OK
3. Redis invalidate cache      ERROR
4. Broker publish event        Not yet executed
```

then the order is already submitted in MongoDB, yet the cache retains stale status and the inventory service never receives the event. Reversing the order—emitting the event before committing the source—lets consumers act on state that never actually committed.

This is the **cross-boundary transaction problem**. A NoSQL database may offer strong atomicity **within a document, a partition, or a supported transaction**, yet that transaction does not automatically cover search engines, caches, event brokers, and independent services.

This lesson focuses on **defining atomic boundaries**, designing **transactional outbox/CDC**, handling **duplicates, ordering, and idempotency**, structuring **sagas/compensation**, and building **reconciliation/rebuilds** so derived data eventually converges with the source.

## 2. Source Data, Derived Data, and Side Effects

Before designing transactions, classify everything the business operation modifies:

| Category | Examples | Primary Responsibility |
|---|---|---|
| **Authoritative source** (*source of truth*) | Orders, payment ledgers, access permissions | Uphold invariants and make business decisions |
| **Derived indexes / read models** | Search documents, dashboards, status lookup tables | Optimize reads; rebuildable if the source is complete |
| **Caches** | Redis keys caching order status | Speed up reads; governed by TTL/invalidation policies |
| **Events** | `OrderSubmitted`, `PaymentConfirmed` | Communicate state changes or intents to consumers |
| **External side effects** | Sending emails, holding warehouse stock, charging cards, creating shipments | Often cannot be undone atomically via rollback |

Diagram:

```text
                       +------------------+
Request -------------->| Order database   | Source of truth
                       +------------------+
                                |
                    Change stream / outbox
                                |
                      +---------+---------+
                      |         |         |
                      v         v         v
                    Search     Cache     Broker
                                            |
                                     +------+------+
                                     v             v
                                  Inventory    Notification
```

**Core question:** which data **must be accurate right at commit** for the business to remain safe, and which data **may converge after commit**, with explicit lag bounds and repair mechanisms?

For example, a search index may lag by a few seconds if the UI tolerates it. By contrast, deducting stock must never rely solely on a search index saying “in stock” when authoritative stock is exhausted, and revoking document access cannot let a stale cache keep leaking content.

## 3. Boundaries of Atomicity

**Atomicity** states that changes inside **the protected scope** commit wholly or not at all.

### 3.1. Single Document

MongoDB executes single-document updates atomically:

```javascript
db.orders.updateOne(
  {
    _id: "ORD-1001",
    tenantId: "T01",
    status: "DRAFT",
    version: 7
  },
  {
    $set: { status: "SUBMITTED" },
    $inc: { version: 1 }
  }
);
```

If `matchedCount=1`, status and version change together in the same update. If `matchedCount=0`, the document's version changed, its status differed, it does not exist, or it belongs to another tenant; **never drop the filter to force the write**.

That operation does **not** simultaneously send a message or update Redis.

### 3.2. Multiple Documents in the Same Database

In a MongoDB deployment supporting multi-document transactions, we can do:

```text
BEGIN TRANSACTION
    orders: status = SUBMITTED, version = 8
    outbox: insert OrderSubmitted v8
COMMIT
```

After commit, **both the source change and the pending event exist together**. On abort, neither may be treated as having committed separately. This is the foundation of the transactional outbox.

### 3.3. Multiple Independent Systems

```text
MongoDB COMMIT     Kafka publish ACK     Redis DEL
        |                  |                 |
        +------------------+-----------------+
                No shared atomic commit
```

A Kafka transaction or a Redis `MULTI/EXEC` block provides guarantees **only within that system**, never covering MongoDB. Atomic commits across multiple resource managers require a coordination protocol supported by all parties, such as 2PC or specialized engines. NoSQL databases, search engines, Redis, brokers, and payment APIs generally **do not share an easy universal transaction protocol**; locking, waiting, and operational costs are also substantial.

**Never call an `async` function running three sequential commands a distributed transaction.**

## 4. “Index” Has Multiple Meanings: Internal or External?

| Object | Managed By | Relationship to Source Transaction |
|---|---|---|
| MongoDB secondary index on a collection | MongoDB storage engine | Maintained by the database under its own write/commit mechanics |
| DynamoDB GSI | DynamoDB service | Synchronized under its own semantics; can lag behind the base table |
| System materialized views | Respective DBMS | Depends on engine, version, and view type; not automatically atomic |
| Redis set storing `PAID` order IDs | Application code | Does not update automatically when MongoDB updates |
| Elasticsearch / OpenSearch index | Search engine or projector | Has independent commits, refreshes, and replication |
| Application-maintained Cassandra `orders_by_status` table | Writer / consumer | Separate denormalized table requiring explicit sync |
| Aggregation dashboard | Consumer / pipeline | Typically updated asynchronously |

### Internal Indexes Are Not External Dual Writes

```javascript
db.orders.createIndex({ tenantId: 1, status: 1 });

db.orders.updateOne(
  { _id: "ORD-1001", tenantId: "T01" },
  { $set: { status: "SUBMITTED" } }
);
```

The application **never manually updates internal MongoDB indexes**. The database maintains those structures under its own rules.

By contrast:

```redis
SADD orders:status:T01:SUBMITTED ORD-1001
```

is an **independent** Redis operation. If MongoDB commits and the app crashes before `SADD`, the Redis set misses the order; if Redis commits and MongoDB aborts, the set contains an invalid order.

### Watch Out for Materialized Views and GSIs

Never assume “because the database manages it, every index read sees new writes immediately.” DynamoDB GSIs are eventually consistent; materialized views in other systems carry their own update and durability rules. Always verify **the exact system, version, and index/view type**.

## 5. The Dual-Write Problem and Failure Matrix

Common buggy code:

```javascript
// Pseudocode: no atomicity across MongoDB and broker.
await orders.updateOne(
  { _id: orderId },
  { $set: { status: "SUBMITTED" } }
);
await broker.publish("orders", {
  type: "OrderSubmitted",
  orderId
});
```

| Source Write | Broker Publish | Outcome |
|---|---|---|
| Succeeds | Succeeds | Both may match |
| Succeeds | Fails before send | Source changed, event missing |
| Succeeds | Broker received, ACK lost | Retry may emit duplicate event |
| Fails | Not sent | No event, though source error must be handled |
| Broker sent first | Source fails | Event describes a change that never committed |

**`try/catch` does not turn two commits into one commit.** Retries alone are insufficient too, because clients sometimes do not know whether an operation succeeded.

```text
update source -- ACK -- [CRASH] -- publish event -- ACK
                      ^
               Window where event can be lost
```

The fix: **durably record the intent to emit the event alongside the source change**, then emit it asynchronously via a retryable relay.

## 6. Transactional Outbox: Recording Source and Event Intent in One Commit

A **transactional outbox** works as follows:

1. The writer updates the aggregate and inserts an outbox event in the same database transaction.
2. A relay reads committed events and sends them to the broker/consumers.
3. Consumers apply events while handling duplicates and ordering.

```text
              Same transaction in source database
          +--------------------------------------------+
Request ->| Update Order  +  Insert Outbox Event       |
          +--------------------+-----------------------+
                               |
                            COMMIT
                               |
                               v
                      Outbox PENDING
                               |
                        Poller or CDC
                               |
                               v
                             Broker
                           /    |     \
                          v     v      v
                        Search Cache  Inventory
```

**Invariant guaranteed within the source transaction boundary:**

\[
\mathrm{OrderChanged} \Longleftrightarrow \mathrm{OutboxRecorded}
\]

Conceptually, the business state change and the event-emission intent **either commit together or neither commits**. **Broker delivery sits outside the source transaction** and completes asynchronously.

### What Does an Outbox Solve?

- Writer crashes **after commit** and **before publish**: the pending event remains safely in the database.
- Relay worker crashes: it can resume from the outbox.
- Temporary connector outage: it catches up on stored events.
- Pending event age and backlog size become observable.

### What Does an Outbox Not Promise?

- Does not guarantee events reach the broker **immediately**.
- Does not guarantee once-only publishing.
- Does not guarantee consumers processed the event before the HTTP response returns.
- Does not create a joint transaction across MongoDB, Kafka, Redis, and Elasticsearch.
- Does not automatically fix out-of-order events, schema mismatches, or non-idempotent handlers.

## 7. Designing Outbox Event Structure

Example:

```json
{
  "_id": "Order:ORD-1001:v8:submitted",
  "eventType": "OrderSubmitted",
  "aggregateType": "Order",
  "aggregateId": "ORD-1001",
  "tenantId": "T01",
  "aggregateVersion": 8,
  "schemaVersion": 1,
  "occurredAt": "2026-11-14T09:00:00Z",
  "payload": {
    "orderId": "ORD-1001",
    "status": "SUBMITTED"
  },
  "deliveryState": "PENDING",
  "attempts": 0
}
```

| Field | Purpose |
|---|---|
| `_id` / `eventId` | Stable identifier across retries/dedup |
| `eventType` | Business change type |
| `aggregateId` | Entity-level ordering and partitioning |
| `aggregateVersion` | Blocks stale events from regressing state; detects gaps |
| `schemaVersion` | Producer–consumer compatibility |
| `occurredAt` | Lag tracking; does not replace version |
| `tenantId` | Routing and authorization scope |
| `payload` | Data needed by consumers |
| `deliveryState` / `attempts` | Relay tracking when using polling |

**Event IDs must stay stable** across all republishes of **the same event**. If one version emits multiple distinct events, include event type/sequence or separate unique IDs; never assume one version always emits only one event.

Avoid putting secrets, tokens, or unnecessary full PII inside events: brokers, DLQs, logs, and backups can retain payloads for a very long time.

## 8. MongoDB + Node.js Example: Transaction Writing Order and Outbox

Source record:

```javascript
{
  _id: "ORD-1001",
  tenantId: "T01",
  status: "DRAFT",
  version: 7,
  totalVnd: 520000
}
```

Node.js driver example on a MongoDB deployment **supporting multi-document transactions**:

```javascript
// mongoClient and db are connected; inputs have been validated.
const orders = db.collection("orders");
const outbox = db.collection("outbox");

async function submitOrder({
  mongoClient, orderId, tenantId, expectedVersion
}) {
  const nextVersion = expectedVersion + 1;
  const eventId = "Order:" + orderId + ":v" + nextVersion + ":submitted";
  const session = mongoClient.startSession();

  try {
    await session.withTransaction(async () => {
      const result = await orders.updateOne(
        {
          _id: orderId,
          tenantId: tenantId,  // Must come from authenticated principal.
          status: "DRAFT",
          version: expectedVersion
        },
        {
          $set: { status: "SUBMITTED" },
          $inc: { version: 1 }
        },
        { session }
      );

      if (result.matchedCount !== 1) {
        throw new Error("CONFLICT_OR_NOT_ALLOWED");
      }

      await outbox.insertOne(
        {
          _id: eventId,
          eventType: "OrderSubmitted",
          aggregateType: "Order",
          aggregateId: orderId,
          tenantId: tenantId,
          aggregateVersion: nextVersion,
          schemaVersion: 1,
          occurredAt: new Date(),
          payload: { orderId, status: "SUBMITTED" },
          deliveryState: "PENDING",
          attempts: 0
        },
        { session }
      );
    }, {
      readConcern: { level: "snapshot" },
      writeConcern: { w: "majority" }
    });

    return { orderId, version: nextVersion, eventId };
  } finally {
    await session.endSession();
  }
}
```

In a valid transaction, if inserting the outbox record fails, the order update also aborts. The relay sees only events **that committed** under source semantics.

### Conditions for Correct Usage

1. `tenantId` must derive from **authenticated identity/permissions**, never trusting unverified client query strings/bodies.
2. `expectedVersion` and `status` block invalid concurrent edits; `matchedCount=0` signals a conflict or unmet precondition, never a reason to drop the filter.
3. `withTransaction` may re-run the callback on transient errors. Never call brokers, email, or payment APIs **inside the callback**.
4. Compute the event ID before the callback so it remains identical across retries.
5. If commit returns an ambiguous outcome due to timeout/connection loss, follow the driver retry contract and check **business request idempotency**—never generate a new event ID and write again.
6. `w: "majority"` depends on MongoDB topology. Understand real journal/durability behavior across failover; an outbox does not rescue an insufficiently durable source commit.
7. This illustrates **`DRAFT -> SUBMITTED`** only; it does not replace payment, inventory, or per-order authorization checks.

### HTTP Request Idempotency Differs from Event Idempotency

If a client times out after the transaction committed and retries, the update returns `matchedCount=0` because the order is already `SUBMITTED`. To return **the exact same response for the same request**, store `requestId` / an idempotency ledger inside the transaction or query the source to verify that exact prior request completed.

Merely seeing the order is `SUBMITTED` **does not prove the current request created that state**.

## 9. Relay and Crash Matrix: Why Events Can Duplicate

A relay might execute:

```text
claimPendingOutboxBatch()
for each event:
    publishToBroker(event)
    waitForBrokerAck()
    markOutboxDelivered(event.id)
```

This is **pseudocode**, lacking leases, fencing, and retries.

| Where Does Crash Happen? | Actual State | Behavior on Restart |
|---|---|---|
| Before publish | Event still pending | Publishes afterward |
| Broker never received | Event still pending | Retries |
| Broker received, ACK lost | Relay unsure if sent | Retry can publish duplicate |
| Broker ACKed, relay dies before marking | Event still pending | Republishes |
| Marked delivered | Broker confirmed per policy | Relay work finished |

**Marking delivered before publishing** is not a fix:

```text
1. Mark DELIVERED
2. Crash before publishing
3. No worker ever sees the event as needing delivery
```

Accepting **at-least-once + idempotent consumers** is far safer than trying to eliminate duplicates in ways that risk silently dropping events.

### Multiple Relays Running in Parallel

Use atomic claims/leases so workers do not all pick up the same record:

- `leaseOwner`, `leaseUntil`, `attempts`, or an equivalent queue mechanism.
- Fencing tokens / claim versions when marking completion.
- Retries with exponential backoff and jitter.
- Bounded worker concurrency and backlog alerts.
- Remember an old worker resuming after lease expiry can still republish duplicates.

**Leases do not prove exactly-once delivery.** Consumer deduplication still requires stable event IDs.

## 10. Polling Outboxes vs. CDC

### 10.1. Polling

Worker query:

```javascript
db.outbox.createIndex({ deliveryState: 1, occurredAt: 1 });

db.outbox
  .find({ deliveryState: "PENDING" })
  .sort({ occurredAt: 1, _id: 1 })
  .limit(100);
```

This query only **reads candidate rows** without claiming them atomically. Production requires multi-worker coordination, leases, in-flight state, retries, and cleanup.

Pros: simple mechanism, backlog visible directly in the outbox table. Cons: polling load, scheduled lag, explicit ordering care.

### 10.2. Change Data Capture

CDC tails committed changes from logs/change streams:

```text
MongoDB commit
     |
     v
Change stream / CDC connector
     |
     v
Broker
     |
     v
Consumers
```

CDC can stream **direct source changes** or **outbox records written inside the source transaction**. The two differ:

- **Source CDC:** observes raw document mutations, often needing reconstruction of business intent and before/after snapshots.
- **Outbox + CDC:** the writer explicitly emits `OrderSubmitted` with an event ID, version, and schema, and CDC transports that event.

CDC requires **offsets / resume tokens, checkpoints, schema contracts, retries, and lag monitoring**. If a connector stalls too long, logs/oplogs needed to resume can roll off, forcing a resnapshot/rebuild. Never treat CDC logs as infinite retention unless configured for it.

### 10.3. Ordering Is Not Automatically Global

A broker may preserve ordering **within a partition**, which does not give all aggregates across all partitions a single total order. Multiple competing producers/relays can also publish events for the same aggregate out of order unless guarded.

Partition by aggregate key (e.g., `Order#ORD-1001`), emit **monotonic `aggregateVersion`** at the source, and enforce version guards and gap handling at consumers.

## 11. At-Most-Once, At-Least-Once, and Properly Scoped Exactly-Once

| Semantics | Meaning | What Can Happen |
|---|---|---|
| **At-most-once delivery** | Avoids retrying certain ambiguous outcomes | Events can be lost |
| **At-least-once delivery** | Retries until delivery/processing is confirmed | Events can arrive multiple times |
| **Exactly-once processing within one transactional system** | Prevents duplicate effects inside that system's boundary | Does not extend across external datastores/APIs |
| **Exactly-once business effect** | One logical business intent produces its effect once | Requires idempotency at the authoritative target |

A broker may support transactions for stream processing **within the broker's scope**. Yet a consumer running `updateOne` in MongoDB and ACKing an offset on the broker still performs two independent commits.

Example:

```text
Event E arrives at worker
Worker writes to MongoDB successfully
Worker crashes before broker ACK
Broker redelivers E
```

If the worker increments revenue a second time, data corrupts even though both the broker and MongoDB worked flawlessly. To achieve **one business effect**, the worker must detect already-applied events or guard updates with unique request/event keys.

## 12. Inbox: Durable Deduplication at Consumers

An **inbox** records processed event IDs for a logical consumer:

```javascript
{
  _id: "revenue-projector:payment-PAY-1001-confirmed",
  consumer: "revenue-projector",
  eventId: "payment-PAY-1001-confirmed",
  processedAt: ISODate("2026-11-14T10:00:00Z")
}
```

If inbox and projection live in the same transactional database, the flow is:

```text
BEGIN TRANSACTION
    if inbox already contains eventId:
        NO_OP
    else:
        update projection
        insert inbox eventId
COMMIT
ACK broker
```

Statement ordering can vary; what matters is that **projection and inbox commit atomically together**. Keeping event IDs only in RAM is insufficient: restarting the worker loses history and causes duplicate effects.

### No Shared Transaction with Email / Payment Providers

```text
1. Email provider sends successfully
2. Worker crashes before writing inbox
3. Broker redelivers event
4. Email may be sent a second time
```

For external systems:

- Use **provider idempotency keys** whenever supported.
- Persist a durable job/request ID and query real status on ambiguous responses.
- For payments, never retry with a new transaction ID without verifying whether the prior attempt charged.
- If a provider lacks dedup or lookup, document explicitly that **exactly-once cannot be guaranteed** and establish duplicate/compensation procedures.

## 13. Event Ordering and Source Versions

Source order history:

```text
v7: DRAFT
v8: SUBMITTED
v9: CANCELLED
```

Consumer receives v9 before v8. Applying unconditionally can leave the projection at `SUBMITTED` even though the source is `CANCELLED`.

### 13.1. Full-State Events

For events carrying **the entire state needed by the projection**:

```text
apply(event):
    atomically:
        if event.aggregateVersion <= projection.sourceVersion:
            return NO_OP
        projection.fields = event.fullState
        projection.sourceVersion = event.aggregateVersion
```

**Comparing the version and writing must be atomic.** Reading the version in request A and writing unconditionally in request B creates races between workers.

```text
Worker A reads projection v7, prepares to write v8
Worker B writes projection v9
Worker A writes v8 late
=> projection regresses
```

MongoDB targets can use transactions, CAS, or conditional updates; search engines offer supported versioning mechanisms. Handle duplicate inserts/upserts and ensure **source versions** increase monotonically per aggregate.

### 13.2. Delta Events

An event describing only:

```json
{
  "eventId": "stock:P10:v12",
  "aggregateVersion": 12,
  "operation": "DECREMENT",
  "quantity": 2
}
```

is a **delta**. If a consumer at v10 skips v11 and applies v12, inventory drifts. For deltas:

- Require the next event to match the contiguous next version/sequence.
- When a gap is detected, buffer, retry, or replay from an appropriate offset.
- Deduplicate by event ID to avoid applying any delta twice.
- When full replay is impossible, rebuild from an authoritative snapshot/ledger.

**Never apply the “newer version wins” rule of full-state events blindly to deltas.**

### 13.3. Timestamps Are Not Strictly Reliable Ordering Keys

Services can have clock skew or delayed events. `occurredAt` helps measure lag, yet should never be the sole authority for deciding latest state. Use **source-assigned sequences/versions** per aggregate.

## 14. Deletes, Tombstones, and Preventing Data Resurrection

A product is deleted at v12. The projector deletes the search document, then receives `ProductUpdated v11`:

```text
Delete v12 -> search document disappears
Late Update v11 -> projector re-indexes P10
=> deleted data resurrects
```

One safeguard is keeping a **logical tombstone**:

```json
{
  "_id": "P10",
  "sourceVersion": 12,
  "deleted": true
}
```

A late v11 event is rejected; APIs/search must filter out `deleted=true` records. Logical tombstones in read models differ from storage-level tombstones in LSM/Cassandra engines, though both mark deleted data.

Never purge tombstones while older events can still replay without version comparison. When sensitive data must be purged, separate non-sensitive ID/version metadata from deleted payloads per policy.

**Access revocation is strict:** if an ACL just changed while search lags, check current permissions on the read/delivery path or fail closed. Never treat “converges in a few seconds” as an excuse to keep exposing restricted documents.

## 15. Cache Invalidation and Stale-Write Races

Cache-aside typically runs:

```text
READ:  Redis miss -> read MongoDB -> populate Redis
WRITE: commit MongoDB -> DEL cache
```

Crashing after MongoDB commits and before `DEL` leaves stale cache entries. Outbox/CDC can emit invalidation intents with retries, and TTLs bound staleness, yet **TTLs never replace strict checks for permissions or payments**.

### Subtle Race Even When `DEL` Runs

```text
T0 Reader A cache miss, reads source v7
T1 Writer commits v8, invalidates Redis
T2 Reader B reads source v8, populates cache v8
T3 Reader A populates cache v7 last
```

Final cache holds v7, even though invalidation at T1 succeeded. To prevent this, store:

```json
{
  "sourceVersion": 8,
  "status": "SUBMITTED"
}
```

and write to cache only if the incoming version is **not lower** than the cached version using an atomic cache CAS operation. Reading version then calling a separate `SET` does not prevent the race.

Other options include versioned cache keys, read-through/source fallback, short TTLs, or generation barriers, chosen by business SLA and technical constraints.

## 16. Aggregation Projections: Duplicate Events Corrupt Revenue

Suppose a dashboard uses a Redis counter:

```text
revenue:T01:2026-11-14 = 0
```

A consumer receives `PaymentConfirmed` for `PAY-1001`, amount 520,000 VND. If the handler naively executes:

```redis
INCRBY revenue:T01:2026-11-14 520000
```

a redelivered event bumps the counter to 1,040,000. `INCRBY` is atomic in Redis, yet **“count each payment only once” is unprotected**.

Options:

- Use inbox + counter **inside one target transaction** if supported by the same datastore.
- Store event ID alongside the counter in an atomic Redis script/transaction if durability meets requirements.
- Recompute revenue from the **authoritative payment ledger**.
- Emit full-state events carrying the pre-computed total + version if the source produces reliable totals.

With refunds, voided transactions, adjustments, or currencies, define explicitly which states count toward revenue. **Never treat a cache counter as a financial ledger.**

### Inbox Retention Matters

If the inbox purges event IDs after 1 day while the broker can replay after 7 days, old events can be reapplied. Dedup retention must match the replay window or fall back to authoritative ledger/snapshot reconciliation.

## 17. Sagas Across Multiple Independent Business Transactions

Real checkout flows often execute:

```text
Create order -> ReserveInventory -> ChargePayment -> ScheduleShipping
```

Each step owns its own database and transaction. A **Saga** coordinates local transactions and **compensating actions**, rather than turning the whole flow into one shared ACID transaction.

```text
OrderCreated
      |
      v
ReserveInventory
      |
      +-- FAIL ---> CancelOrder
      |
      v
ChargePayment
      |
      +-- FAIL ---> ReleaseInventory + CancelOrder
      |
      v
ScheduleShipping
      |
      +-- FAIL ---> Refund/ManualReview per policy
      |
      v
OrderConfirmed
```

### Compensation Is Not Time-Travel Rollback

A captured charge is reversed via a **new refund transaction**, without erasing the original charge record. Refunds can be slow, incur fees, or fail. Releasing inventory holds may also require reconciliation if fulfillment already progressed.

Every saga step needs:

- Stable IDs / request keys.
- Local transactions + outboxes so step transitions are never lost.
- Durable workflow state resumable after crashes.
- Retry policies and timeouts.
- Explicit compensating actions.
- Quarantine / manual handling when automatic compensation fails.

### Orchestration vs. Choreography

| Pattern | Coordination Style | Trade-Off |
|---|---|---|
| **Orchestration** | Durable coordinator drives next steps | Clear central state; coordinator needs HA/recovery |
| **Choreography** | Services react to each other's events | Less central coupling; complex flows harder to trace |

If you only need to update a **search index**, a saga is overkill; outbox + projector suffices. When multiple systems execute **business actions requiring compensation**, a saga is worth considering.

## 18. Choosing Strong vs. Eventual Consistency by Invariant

| Need | Is Eventual Consistency Appropriate? | Primary Mechanism |
|---|---|---|
| Search page for newly submitted orders | Usually yes, if UI tolerates lag | Outbox + search projection |
| Product description cache | Yes, time-bounded | Invalidation, versions, TTL |
| Summary dashboard | Yes, with watermarks and reconciliation | Stream projector + dedup/rebuild |
| Deducting stock to avoid overselling | Never allow errors at commit | Atomic conditional update / transaction at stock source |
| Preventing duplicate payments | Never allow duplicate effects | Idempotency / ledger / provider contract |
| Revoking document view permissions | Never let stale reads leak content | Authoritative ACL / fail-closed |
| Sending emails | Async OK, duplicates must be controlled | Durable job/outbox + provider dedup |
| Syncing catalog to search | Yes | Version guard + rebuild |

An architecture can combine **strong consistency inside aggregates** with **eventual consistency across read models**. The task is not picking one label for the entire system, but defining invariants along each decision path.

## 19. Rebuilding Indexes and Backfilling After Lost Events

A CDC connector may stay down too long, resume tokens may expire, a search index may be wiped, or a mapper bug may corrupt documents. You must be able to **rebuild projections** from source data.

The hard part: the source keeps accepting writes while the snapshot job scans.

```text
T0 Backfill reads Order v7
T1 Source updates to v8
T2 CDC projector writes Search v8
T3 Backfill writes Search v7 late
=> Search regresses
```

A conceptual procedure:

1. Establish the CDC checkpoint / resume position at or before the snapshot cut.
2. Snapshot/backfill the source within a verifiable scope.
3. Apply backfill writes with a **`sourceVersion` guard**.
4. Replay CDC/outbox from the captured offset, deduplicating by ID/version.
5. Wait for the pipeline to catch up to the target **watermark**.
6. Reconcile counts, IDs, versions, and critical fields.
7. Cut traffic over to the new projection (e.g., blue/green index + alias) using search-engine features.

Exact snapshot/CDC sequencing depends on your tools. The invariant to prove is **zero missed changes across the overlap**, with older events unable to regress newer versions.

### Do Not Compare Record Counts Alone

Two indexes can both hold 100,000 documents yet contain different IDs. Compare:

- Missing IDs and extra IDs.
- Deleted documents still visible.
- Versions lagging behind the source.
- Mis-mapped fields.
- Checksums of canonicalized representations where appropriate.
- Slices by tenant, date, and entity type.

If source and search are read at slightly different instants, small differences may simply be **in-flight convergence**. Use versions/watermarks and grace periods to cut false alerts.

## 20. Reconciliation: Continuously Detecting and Repairing Drift

A reconciliation job:

```text
Source (authoritative)
          |
      batch scan
          |
          v
Compare with projection by ID/version
       /               \
      OK             Difference
                        |
               Check CDC watermark
                  /          \
             In flight      Confirmed gap
                |               |
              Recheck       Replay/rebuild
                                |
                                v
                        Verify + audit
```

Illustrative finding:

```json
{
  "ruleId": "ORDER_SEARCH_VERSION_MATCH",
  "entityId": "ORD-1001",
  "sourceVersion": 8,
  "projectionVersion": 6,
  "detectedAt": "2026-11-14T10:00:00Z",
  "state": "PENDING_RECHECK"
}
```

Scan by ID/tenant with checkpoints, throttle load, re-read the source before repairing, and write projections with version guards. Never use a broken search index to **overwrite the authoritative source** without verification.

### A Note on SLAs

“99% of events converge within 10 seconds” is an **assumed SLO**, not a guarantee granted by a technology's name. For access control, a 10-second exposure window may be unacceptable; read paths must uphold invariants even while projections lag.

## 21. Schema Evolution: Producers and Consumers Rarely Upgrade Together

Event v1:

```json
{
  "schemaVersion": 1,
  "eventType": "OrderSubmitted",
  "orderId": "ORD-1001",
  "totalVnd": 520000
}
```

Event v2:

```json
{
  "schemaVersion": 2,
  "eventType": "OrderSubmitted",
  "orderId": "ORD-1001",
  "money": {
    "amountMinor": 520000,
    "currency": "VND"
  }
}
```

If an older consumer only knows `totalVnd`, abruptly dropping that field causes rejections and pipeline stalls.

Safeguards:

- Add fields in a **backward-compatible** way whenever possible.
- Include `schemaVersion` and transform events by version.
- Run contract tests between producers and consumers.
- Roll out with canaries and watch deserialization failures.
- Backfill/rebuild when data semantics change, not just field names.

Unparseable events belong in a DLQ/quarantine per policy. Never silently ACK away a critical event and pretend the pipeline succeeded.

Metadata like `correlationId`, `causationId`, `occurredAt`, and `publishedAt` aid tracing, yet never replace event IDs, aggregate versions, or authorization.

## 22. Retries, Backoff, and Poison Messages

**Transient errors** include timeouts, throttling, and brief search cluster outages. Apply exponential backoff with jitter, bounded concurrency, and backlog alerts.

**Non-recoverable errors** include malformed payloads, unsupported event schemas, index mapping rejections, and invalid business transitions. Retrying these infinitely can block an entire partition.

Design requirements:

1. Cap retry attempts and record the final failure reason.
2. Provide a DLQ/quarantine with proper access controls and retention.
3. Document procedures to fix data or deploy updated consumers.
4. Support safe replay after fixes.
5. Preserve ordering/dependencies for delta events.

**Never send a failed delta to a DLQ and blindly apply newer deltas without checking the gap.** For versioned full-state projections, you can often recover from a newer snapshot; for delta counters, skipping one event permanently skews totals.

## 23. Monitoring Performance and Correctness

| Metric | Question |
|---|---|
| `outbox_pending_count` | How many events await delivery? |
| `outbox_oldest_pending_age_seconds` | How old is the oldest pending event? |
| `outbox_publish_failure_total` | How many relay failures occurred? |
| `broker_consumer_lag` | How far behind are consumers? |
| `duplicate_event_total` | How many events were redelivered? |
| `stale_event_rejected_total` | How many older-version updates were rejected? |
| `version_gap_detected_total` | How many sequence gaps appeared? |
| `projection_source_version_gap` | How many versions does the read model lag? |
| `reconciliation_mismatch_count` | How many drifts remain past the grace period? |
| `dead_letter_queue_size` | How many events require manual intervention? |
| `saga_compensation_failure_total` | Have any compensations failed? |
| `rebuild_duration_seconds` | How long does projection recovery take? |

Never put `orderId`, `email`, or raw payloads into metric labels, which explodes cardinality and leaks data. Keep investigation details in access-controlled audit logs.

Illustrative SLOs:

```text
99% of OrderSubmitted appear in search within 10 seconds
Outbox pending > 60 seconds -> alert
Duplicate payment business effect -> unacceptable
Search completely lost -> tested rebuild procedure ready
ACL revoked -> never serve restricted content while search lags
```

## 24. End-to-End Failure Matrix

| Scenario | Risk Under Naive Implementation | Mechanism |
|---|---|---|
| Writer crashes after source commit, before publish | Lost event | Transactional outbox |
| Broker ACKed, relay crashes | Republished event | Event ID + consumer dedup |
| Consumer writes, crashes before broker ACK | Duplicate effect | Inbox / CAS / idempotency |
| Event v9 arrives before v8 | Projection regresses | `aggregateVersion` guard |
| Delta misses v11 | Skewed counter | Gap detection + replay |
| Delete v12, then late update v11 arrives | Resurrected document | Tombstone + version |
| Cache `DEL` missed | Stale cached state | Outbox invalidation + TTL |
| Stale reader populates cache after new writer | Cache regresses | Versioned CAS |
| Search index lost | Unsearchable data | Rebuild from source + CDC |
| Payment provider times out | May have charged, client unsure | Provider idempotency / reconciliation |
| Incompatible event schema change | Consumer stalls | Schema versioning, DLQ, replay |
| ACL update reaches search late | Data exposure | Authoritative ACL / fail-closed |
| Source edited invalidly inside valid transaction | All projections replicate bad data | Validation, audits, repair/compensation |

These failures can happen **even when every individual datastore has zero bugs**. Workflows must be guarded at the application level and across system contracts.

## 25. Design and Implementation Workflow

**Step 1 — Identify sources of truth.** For each field/aggregate, who owns authoritative state? From where can search indexes be rebuilt?

**Step 2 — Define invariants.** What must hold immediately (stock holds, no double charges, no leaked permissions) versus what may be eventual?

**Step 3 — Determine true transaction boundaries.** Single document, multiple documents in one database, or multiple services?

**Step 4 — Commit source and outbox together.** Use stable event IDs, monotonic versions, tenant scopes, and schema contracts.

**Step 5 — Choose the relay.** Polling or CDC; add checkpoints, retries, leases/fencing, and monitoring.

**Step 6 — Design consumers.** Inbox/dedup, version guards, gap handling, tombstones, and error policies.

**Step 7 — Define rebuild procedures.** Snapshot + CDC with gapless checkpoints and watermark reconciliation.

**Step 8 — Set retention.** How long must outbox/inbox tables, broker topics, DLQs, payloads, and backups be kept?

**Step 9 — Fault testing.** Inject crashes and timeouts at every step in isolated test environments with synthetic data.

**Step 10 — Write runbooks.** Cover everything from replaying one event to rebuilding whole read models and resolving failed compensations.

## 26. Practice Exercises

### Exercise 1 — Distinguishing Transactions

A handler sequentially calls MongoDB update, Redis `DEL`, and Kafka publish. Identify three crash points that cause divergence across systems. Why doesn't wrapping all three in a `try/catch` make them atomic?

### Exercise 2 — Outbox

`ORD-1001` transitions from version 7 to 8 and status `SUBMITTED`. Design the outbox document with event ID, aggregate version, schema version, and payload. Why must the event ID remain stable across relay retries?

### Exercise 3 — Multi-Document Transaction

Write pseudocode using a MongoDB transaction to commit both updating `orders` and inserting into `outbox`. What happens if inserting into `outbox` fails? Should you send the Kafka message directly inside a retryable transaction callback?

### Exercise 4 — Lost ACK

The broker received `E1`, yet the relay crashed before marking it delivered. On restart, `E1` is resent. Describe how the consumer uses an inbox and unique event ID to avoid applying business logic twice.

### Exercise 5 — Out-of-Order Events

A projection receives `v9=CANCELLED` and then `v8=SUBMITTED`. For a **full-state event**, write the version guard. Why do checking version and writing in two separate requests still race?

### Exercise 6 — Delta Gaps

A counter has events `v10=-2`, `v11=+5`, `v12=-1`. The consumer is at `v10` and receives `v12`. Can it apply `v12` immediately? Propose buffering, replay, or snapshot rebuilds.

### Exercise 7 — Stale Cache Race

Reader A fetches source v7; writer commits v8 and `DEL`s cache; reader B writes cache v8; reader A writes v7 last. Why is invalidation alone insufficient, and how does versioned CAS stop cache regression?

### Exercise 8 — Tombstones

A product was deleted at v12, yet the projector receives `ProductUpdated v11`. If `sourceVersion` was removed completely from the projection, what happens? Design a tombstone containing no sensitive content.

### Exercise 9 — Sagas

An order succeeds in reserving stock and charging payment, yet creating the shipment fails. Which compensating steps might be needed? Why is a refund not an ACID rollback of the charge?

### Exercise 10 — Rebuilding Search

A CDC connector stalled until its resume token expired. Describe backfill + checkpoint + replay + version guard + watermark to rebuild the index without dropping recently updated orders.

### Exercise 11 — Access Permissions

An ACL revoked access at 10:00, and search receives the event at 10:00:20. May search return that document during those 20 seconds? Describe how to enforce protection on the read path.

### Exercise 12 — Counters and Replay

The ledger holds 1,000 distinct payment IDs, while the dashboard reports 1,002 due to duplicate events. Explain how to reconcile, deduplicate, recompute the aggregate, and handle refunds.

## 27. Common Mistakes

| Mistake | Consequence | Replacement |
|---|---|---|
| Calling source + broker sequentially and treating it as a transaction | Crashes drop events | Transactional outbox |
| Publishing inside a transaction callback | Events leak from aborted/retried transactions | Publish post-commit via relay |
| Marking outbox delivered before publishing | Crashes lose events permanently | Publish then mark; dedup at consumers |
| Assuming broker exactly-once covers email/Redis/MongoDB | Duplicate business effects | Idempotency at each authoritative target |
| Deduplicating only in RAM | Restarts wipe history | Durable inbox |
| Applying events without checking versions | State regressions | CAS / version guards |
| Ignoring delta gaps | Corrupted counters | Replay / sequence checks |
| Purging tombstones too early | Deleted data resurrects | Durable deletion versions |
| Relying solely on cache `DEL` | Stale values from crashes/races | Outbox / TTL / CAS |
| Using GSIs or search to finalize payments | Decisions on stale state | Verify at authoritative source |
| Ignoring `schemaVersion` | Consumers crash or stall | Contract tests + migrations |
| No DLQs or lag alerts | Pipelines fail silently | Monitoring + replay runbooks |
| Purging inbox before replay window ends | Replayed events reapply | Matching retention / dedup windows |
| Rebuilding snapshots without CDC checkpoints | Concurrent changes lost | Snapshot + CDC + watermark |
| Treating Sagas as global ACID rollback | Compensations can fail mid-way | Durable workflows + idempotency |
| Testing only happy paths | Bugs surface only on crashes | Fault injection + reconciliation |

## 28. Conclusion

**Transactions with derived data, indexes, or external events in NoSQL** begin with clarifying **the boundaries of atomicity**:

- **Internal indexes** are maintained by the database per its semantics, whereas **search indexes, caches, brokers, and external services** generally sit outside the source transaction.
- **Transactional outboxes** commit source changes and event-emission intents **together**, preventing crashes from dropping synchronization intents.
- **At-least-once delivery** brings duplicate events; **inboxes, idempotency, and version guards** protect business effects.
- **Ordering, gap handling, and tombstones** prevent projections from regressing or deleted data from resurrecting.
- **CDC, checkpoints, rebuilds, and reconciliation** provide recovery when pipelines stall, indexes vanish, or mappers break.
- **Sagas and compensating actions** coordinate multiple local transactions across services—they are not shared ACID transactions.
- **Monitoring and crash testing** prove post-failure convergence rather than trusting normal-run happy paths.

A reliable architecture never demands every system commit together instantaneously. It defines explicitly **what must hold at the source transaction**, **what may converge eventually**, and **how to replay, reconcile, or compensate whenever any step fails**.

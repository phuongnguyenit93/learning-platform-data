# Change Events, Periodic Reconciliation, and Repair Strategies

## 1. Why Does Duplicated Data Need Self-Healing Mechanisms?

In NoSQL systems, a single entity is often stored in multiple locations to serve different read paths. An order may appear in a by-ID lookup table, a customer order-history table, and a seller queue table. A product may appear in a document database, a search index, and a cache.

Example:

~~~text
                      Order O100
                    status = PAID
                          |
             Changes to status = SHIPPED
                          |
               +----------+------------+
               |          |            |
               v          v            v
          orders_by_id  orders_by_user  orders_by_seller
            SHIPPED       SHIPPED         SHIPPED
~~~

That is the desired state. Yet a timed-out update can leave:

~~~text
Primary source:       SHIPPED
Customer list:        SHIPPED
Seller queue:         PAID       <-- Drift
~~~

Data synchronization is more than firing write calls after each change. Reliable operations require answering:

1. Which record defines the **correct state**?
2. How do changes propagate from the source to every copy?
3. What happens if events are lost, duplicated, or arrive out of order?
4. How is silent drift detected?
5. Once detected, how do you repair it without overwriting newer data?
6. How do you verify the system has converged to the right state?

Three components must work together:

- **Change events:** keep copies updated continuously or in near real time.
- **Periodic reconciliation:** compare derived data against the canonical source to find missing, extra, or wrong entries.
- **Repair:** restore copies to valid state via retries, replays, per-ID fixes, backfills, or rebuilds.

These three mechanisms complement one another. Event streams provide freshness; reconciliation catches missed failures; repair restores correctness.

## 2. Before Syncing: Identify the Source of Truth

The **source of truth** is the authoritative location governing the business state of a field or entity. Query-optimized copies are called **read models**, **projections**, or denormalized tables.

| Data Location | Role | Example |
|---|---|---|
| Business source | Decides current data and invariants | `orders_by_id` |
| Derived table | Fast lookup by another key | `orders_by_customer` |
| Search index | Keyword search, filtering, and ranking | `products_search` |
| Cache | Cuts latency of repeated reads | `product:P100` |
| Analytics warehouse | Facts, dimensions, aggregates | `daily_sales` |
| Internal DB replicas | Infrastructure fault tolerance / consistency | Replicas of the same partition |

**Infrastructure replication is not query-path duplication.** A database may manage multiple replicas for a single partition; yet two tables keyed by `orderId` and `customerId` are two distinct logical structures. A replica acknowledging a write does not prove every other read model has updated.

### 2.1. One Document Can Combine Multiple Authoritative Sources

Example search document:

~~~json
{
  "productId": "P100",
  "name": "Wireless Headphones",
  "priceCents": 149900,
  "available": true,
  "categoryName": "Audio"
}
~~~

Fields may come from multiple services:

- `name` is managed by Product Service.
- `priceCents` is managed by Pricing Service.
- `available` is managed by Inventory Service.
- `categoryName` is managed by Category Service.

A reconciler fixing price must query Pricing, not trust another copy that may also be lagging. When a projection combines multiple sources, maintain **per-field ownership rules** and per-component versions where needed.

### 2.2. Different Values Are Not Always Wrong

For example, `priceAtPurchase` in an order is a snapshot of the price at purchase time. A current product price rising from 100 to 120 does not mean old orders should update to 120.

Derived fields can carry distinct semantics:

- **Current state:** reflects the source's current value.
- **Historical snapshot:** the true value when the business action occurred.
- **Calculated value:** totals, ratios, counts computed by rule.
- **Cached value:** allowed to lag within defined bounds.

Reconciliation must compare **with the right semantics**. Overwriting historical snapshots with the latest live value turns the repair tool into a source of data corruption.

## 3. What Information Does a Change Event Carry?

A change event describes a mutation that occurred. It can be a **business event** like `OrderShipped`, or a **data-change event** like a CDC `UPDATE`.

Example:

~~~json
{
  "eventId": "2fd58b6e-0710-4a2a-b74d-8c6f4a6c0e61",
  "eventType": "OrderStatusChanged",
  "schemaVersion": 1,
  "aggregateId": "O100",
  "aggregateVersion": 8,
  "occurredAt": "2026-11-14T08:30:00Z",
  "data": {
    "orderId": "O100",
    "customerId": "U42",
    "sellerId": "S9",
    "oldStatus": "PAID",
    "newStatus": "SHIPPED",
    "createdAt": "2026-11-13T10:00:00Z",
    "totalCents": 25990
  }
}
~~~

Each consumer applies it differently:

~~~text
                   OrderStatusChanged v8
                             |
                 +-----------+-----------+
                 |                       |
                 v                       v
        Customer-order view      Seller-status view
        SET status=SHIPPED       DELETE key status=PAID
                                 INSERT key status=SHIPPED
~~~

One event does not always map to one write statement. If a modified field is part of a **partition key**, the read model may have to delete the old-key row and insert a new-key row.

### 3.1. Fields to Consider

| Field | Purpose |
|---|---|
| `eventId` | Identifies the specific event for tracking/deduplication |
| `aggregateId` | Identifies the modified entity |
| `aggregateVersion` | Compares older vs. newer updates within the same entity |
| `eventType` | Describes the action or mutation type |
| `schemaVersion` | Parses payload under contract |
| `occurredAt` | Timestamp per source convention |
| `oldValue` | Identifies old keys to delete when needed |
| `newValue` | Builds the new state |
| `sourcePosition` | Log/CDC position for resume and auditing |

Not every event needs every field. However, if a table keys on `status` while events only carry `newStatus`, consumers need another way to determine `oldStatus` to delete the stale row.

### 3.2. Full-State Events vs. Delta Events

**Full-state events** carry the complete state needed by projections:

~~~json
{
  "aggregateId": "O100",
  "aggregateVersion": 8,
  "operation": "UPSERT",
  "state": {
    "orderId": "O100",
    "customerId": "U42",
    "sellerId": "S9",
    "status": "SHIPPED",
    "totalCents": 25990
  }
}
~~~

Easy to rebuild current-state views from, though they may lack old keys. **Delta events** carry only modified fields:

~~~json
{
  "aggregateId": "O100",
  "aggregateVersion": 8,
  "operation": "PATCH",
  "changes": {
    "status": {
      "before": "PAID",
      "after": "SHIPPED"
    }
  }
}
~~~

Deltas are more compact yet require strict ordering, zero lost events, and consumers holding prior state. Full-state events recover current-state views more easily, at higher payload cost and still needing rules for key deletes/moves.

## 4. Capturing Changes Without Losing Events

### 4.1. The Dual-Write Problem

Naive approach:

~~~text
1. Write to source database.
2. Send event to broker.
~~~

If step 1 succeeds and the process crashes before step 2, the source advances while read models remain unaware. Reversing the order fails too: publishing the event succeeds while the source transaction rolls back.

Two independent systems do not form one transaction merely because code invokes them sequentially.

### 4.2. Transactional Outbox

When the source supports suitable transactions, write both the business change and an outbox record in **the same transaction**:

~~~text
               Single transaction
        +---------------------------+
        | UPDATE orders             |
        | INSERT outbox_event       |
        | COMMIT                    |
        +---------------------------+
                    |
                    v
               Outbox relay
                    |
                    v
                 Broker
                    |
                    v
                Consumers
~~~

Illustrative SQL example:

~~~sql
BEGIN;

UPDATE orders
SET status = 'SHIPPED',
    version = version + 1
WHERE order_id = :order_id
RETURNING order_id, version, status;

-- Application captures new version from RETURNING and binds payload.
INSERT INTO outbox_events (
    event_id, aggregate_id, aggregate_version,
    event_type, payload
)
VALUES (
    :event_id, :order_id, :new_version,
    'OrderStatusChanged', :payload_json
);

COMMIT;
~~~

Placeholders must be supplied by the application; this illustrates transaction ordering and boundaries, not a standalone script.

A relay publishes outbox rows to the broker. If the relay crashes after the broker receives the message but before marking it sent, the event may be republished. An outbox solves **event loss between source write and outbox write**, yet does not automatically guarantee exactly-once delivery at every sink.

### 4.3. Change Data Capture (CDC)

CDC reads committed changes from a source-supported mechanism such as a transaction log, change stream, or event feed:

~~~text
Application
   |
   v
Source database
   |
   v
Change log / CDC connector
   |
   v
Broker or consumer
   |
   v
Read model
~~~

Depending on the database, CDC events may carry full documents, before/after images, or only changed fields. Deletes may carry only the key. Verify:

- Does it capture all committed changes?
- How long is the log retained if a consumer stops?
- How do resume tokens/offsets work?
- Within what scope is ordering guaranteed?
- Does an event provide enough data to delete old projection keys?
- How do source schema changes affect consumers?

MongoDB Node.js driver illustrative syntax:

~~~javascript
const changeStream = db.collection("orders").watch([
  {
    $match: {
      operationType: {
        $in: ["insert", "update", "replace", "delete"]
      }
    }
  }
]);

for await (const change of changeStream) {
  console.log(change.operationType, change.documentKey);
  // Transform and write to sink, persisting resume token/checkpoint
  // only after successful apply or durable retry handoff.
}
~~~

Connectivity, permissions, topology, and error/resume handling depend on your product version. Not every NoSQL database shares the same CDC API or capabilities.

### 4.4. Use Durable Event Sources

If the event log retains only seven days and a consumer is down for 10 days, it cannot simply resume from its old offset. You need **snapshot/backfill from the source**, plus a handoff mechanism across newer changes.

When events carry critical business meaning, consider long-term retention policies or dedicated logs suited to historical replay.

## 5. Ordering, Versioning, and Duplicate Handling

### 5.1. Event ID Differs From Entity Version

Suppose:

~~~text
E8: O100 v8 status=SHIPPED
E9: O100 v9 status=DELIVERED
~~~

If E9 arrives before E8, deduplicating by `eventId` does not help because they are two distinct events. Compare **`aggregateVersion`** or an equivalently guaranteed sequence.

A sink already at version 9 must never apply version 8 and revert to `SHIPPED`.

### 5.2. Partition-Key Ordering in a Broker Is Not Enough

A broker may preserve order within a partition for events sharing a key. Yet after receipt, asynchronous tasks can complete out of order:

~~~text
E8 -> worker A -> slow DB call
E9 -> worker B -> fast DB write
E9 writes first; E8 finishes later
~~~

Enforce protection at **the copy write point**, such as version-conditioned writes / CAS, or ensure per-key sequential execution with no other writers breaking order.

### 5.3. Idempotent Consumers

With at-least-once delivery, events can be processed multiple times. An idempotent consumer aims for:

- **Stable projection keys** derived from source IDs, never random IDs per retry.
- Upserting the same event creates no extra rows.
- Stale versions or duplicate events are safely ignored.
- Deletes never erase newer records.
- Additive effects use deduplication by event/business key.

Pseudocode:

~~~text
function apply(event):
    key = projectionKey(event.aggregateId)
    currentVersion = sink.getVersion(key)

    if currentVersion >= event.aggregateVersion:
        return ACK_OLD_OR_DUPLICATE

    projected = transform(event)

    sink.atomicWriteIfNewer(
        key,
        projected,
        event.aggregateVersion
    )

    return ACK
~~~

**Note:** separate `getVersion` and `write` calls still race across workers. Version checking and writing must execute as one atomically guarded operation or under an equivalent serialization protocol. This pseudocode states requirements, not a built-in API across all databases.

### 5.4. Additive Events Need Extra Care

If a consumer receives `OrderPaid(O100)` and executes:

~~~text
dailyRevenue = dailyRevenue + 25990
~~~

replaying twice adds twice. You typically need a keyed fact like `paid_order_facts[orderId]`, or a deduplicated transaction before aggregating.

Never assume every event is safe to "replay" if sink operations are non-idempotent increments/decrements.

## 6. How Relationships and Duplication Complicate Drift

### 6.1. Tables Keyed by Status

Wide-column design:

~~~text
orders_by_id:
    PK = orderId

orders_by_customer_month:
    PK = (customerId, month)
    clustering = (createdAt, orderId)

orders_by_seller_status_month:
    PK = (sellerId, status, month)
    clustering = (createdAt, orderId)
~~~

When O100 transitions `PAID -> SHIPPED`:

1. Write `status=SHIPPED` in the primary table.
2. Update the status column in the customer history table.
3. Delete row keyed by `sellerId, PAID, month, createdAt, orderId`.
4. Insert row keyed by `sellerId, SHIPPED, month, createdAt, orderId`.

If step 3 fails, the same order appears in both seller queues:

~~~text
seller=S9/status=PAID       -> O100 (wrong)
seller=S9/status=SHIPPED    -> O100 (right)
~~~

This is **logical replica drift**, not internal database replication failure.

### 6.2. Bidirectional Relationships

A membership between user U1 and device D7 may be stored as:

~~~text
devices_by_user:  (U1, D7)
users_by_device:  (D7, U1)
~~~

Deleting one direction while forgetting the other causes two questions to disagree:

- "Which devices does U1 use?"
- "Who uses D7?"

Reconciliation must compare **sets of relationship edges** against the authoritative membership source, not just inspect isolated documents.

### 6.3. Modifying Key Fields Requires Cleaning Up Old Keys

Changing `customerId` or `status` moves a record's logical position in read models. Simply inserting the new position leaves the old position **orphaned**.

To repair it, you must know the old key. Options include:

- Events carrying `oldStatus`, `oldCustomerId`;
- Maintaining a manifest `orderId -> active projection keys`;
- Retaining key-change history for replay;
- Rebuilding by partition/bucket when direct by-ID lookup is unavailable;
- Designing a reverse index solely for repair if justified by cost.

Never assume Cassandra can efficiently query by `orderId` on a table where `orderId` is only a clustering column behind unknown partition keys.

## 7. Why Periodic Reconciliation Is Still Necessary Even With Events

A sync pipeline can lose accuracy because of:

- Dual-write crashes between steps.
- CDC log expiration while a connector was paused.
- Consumers ACKing before sink writes succeed.
- Silent mapping or transformation bugs raising no exceptions.
- Newer events overwritten by older events.
- Missed old-key deletions.
- Schema updates deployed without backfilling legacy records.
- Import/backfill jobs writing stale snapshots over newer updates.
- Events stranded in DLQs without anyone replaying them.
- Ad-hoc admin writes/deletes executed directly against a sink.

Relying solely on events lets **silent drift** persist indefinitely. Reconciliation adds an independent verification loop:

~~~text
              Source of truth
                   |
           +-------+-------+
           |               |
           v               v
       Event pipeline   Reconciliation job
           |               |
           v               v
       Read model     Compare expected/actual
           ^               |
           |               v
           +----------- Repair
~~~

Reconciliation **does not replace** the continuous pipeline; it detects and recovers when the pipeline misses the target state.

## 8. What Do You Compare During Reconciliation?

Reconciliation computes **expected projection state** from the authoritative source and compares it against actual projection state.

~~~text
expected = project(authoritativeRecord, projectionSchema)
actual   = loadProjection(authoritativeRecord.id)
compare(expected, actual)
~~~

### 8.1. Verification Levels

| Level | Method | What It Catches | Limitation |
|---|---|---|---|
| Count | Compare counts per scope | Large record discrepancies | Does not pinpoint specific IDs |
| Key set | Compare source IDs vs. sink IDs | Missing/extra records | Misses wrong field values |
| Version | Compare `sourceVersion` | Stale or ahead copies | Same version can still hold wrong content |
| Content | Compare normalized fields | Transform bugs, wrong values | Requires exact projection definition |
| Relationships | Compare edge sets / reverse keys | Missing or dangling edges | May require authoritative edge source |
| Aggregates | Reconcile facts and totals by rule | Under- or over-counted reports | Must know exact cutoff time and formula |

Example:

| ID | Canonical Source | Customer View | Seller View | Finding |
|---|---|---|---|---|
| O100 | SHIPPED/v8 | SHIPPED/v8 | SHIPPED/v8 | Match |
| O101 | PAID/v6 | CREATED/v5 | PAID/v6 | Customer view lagging |
| O102 | CANCELLED/v9 | CANCELLED/v9 | stale PAID/v8 row | Old key not deleted |
| O103 | DELETED/v12 | still has O103/v10 | absent | Customer view retained stale copy |
| O104 | PAID/v3, total=200 | PAID/v3, total=100 | PAID/v3 | Content wrong despite version match |

**Equal counts do not prove both systems hold the same records.** If source has IDs A, B, C and view has A, B, D, both have count 3 yet C is missing and D is extra.

### 8.2. Same Version Does Not Guarantee Same Content

If a projector bug miscomputed `totalCents` while still saving `sourceVersion = 3`, a version-only check reports green. Critical projections therefore require comparing fields or a hash of **expected normalized values**.

### 8.3. The Projection Function Must Know Semantics

If an order stores a purchase-price snapshot, do not compare it against today's product price. If a view stores only totals and status, do not flag missing fields it intentionally omits.

The projection contract must define:

- Which fields are copied;
- Which fields are computed or aggregated;
- Which fields are historical snapshots;
- Decimal and rounding rules;
- Null vs. missing field semantics;
- Array ordering significance;
- Deleted-state rules;
- Projection schema version.

Reconciling without this contract easily turns correct data into wrong data.

## 9. Comparison Timing: Avoiding False Positives While Data Mutates

Example:

~~~text
T1: Reconciler reads source O100 = PAID/v7
T2: Source commits SHIPPED/v8
T3: Event updates view to SHIPPED/v8
T4: Reconciler reads view SHIPPED/v8
~~~

If the reconciler overwrites view v8 with source snapshot v7, it creates drift. Define **comparison checkpoints and safe write conditions**.

### 9.1. Version-Aware Reconciliation

When finding view v7 and source v8:

1. Check whether this falls within normal lag tolerance.
2. If beyond threshold, re-read source and view state.
3. Apply only newer versions using an atomic condition.
4. Verify the post-repair result.

If the view shows v9 while the source read returned v8, never force the view back to v8. The source may have been read from a lagging replica or older snapshot. Investigate and re-read from an authoritative primary.

### 9.2. Watermarks and Offsets

When syncing via CDC/brokers, track processed positions. Many brokers guarantee order only **within a partition**, so a watermark is a vector of offsets:

~~~text
partition-0: applied through 1200
partition-1: applied through  850
partition-2: applied through 2100
~~~

Never grab offset 2100 and assume the entire pipeline has synced every partition up to that point.

Checkpoint-based reconciliation requires clear definitions of **which events are definitely applied** and whether queries already reflect them.

### 9.3. Grace Periods

If the SLO allows 30 seconds of lag, a view trailing by one version for 2 seconds is normal.

One classification scheme:

- **Expected lag:** drift within convergence window.
- **Stale beyond SLO:** view remains outdated past threshold.
- **Missing:** record expected yet absent.
- **Orphan:** record in view no longer belongs to source.
- **Corrupt:** content mismatches despite matching versions.
- **Conflict:** multiple sources/states appear equally authoritative.

Measure staleness duration using proper checkpoints rather than arbitrary worker clocks when the source offers explicit sequences/versions.

## 10. Periodic Reconciliation at Large Scale

With 100 million documents, you cannot scan the entire source and sink every minute without overwhelming the cluster.

### 10.1. Scoping Work

Common scoping strategies:

- By tenant;
- By creation date/month;
- By shard or partition;
- By ID hash bucket;
- By high-criticality business groups;
- By IDs involved in error events;
- By version range or CDC position.

~~~text
Reconciliation scheduler
      |
      +--> bucket 00, tenant T1
      +--> bucket 01, tenant T1
      +--> bucket 00, tenant T2
      +--> recently changed IDs
      +--> failed/retry IDs
~~~

Each job keeps a checkpoint/cursor to resume after crashes.

### 10.2. Incremental vs. Full Scans

**Incremental scans** inspect recently modified records or suspect IDs. They save resources and repair fast, yet can miss historical drift if the "changed" list is incomplete.

**Full scans** verify the entire scope, catching long-standing drift. Because they are I/O-heavy, rotate them across buckets during off-peak windows.

A combined strategy:

1. Continuously reconcile IDs with errors/retries.
2. Frequently check recently modified records.
3. Daily rotate bucket scans.
4. Periodically cover the entire dataset.
5. After pipeline incidents, prioritize scanning affected event ranges.

### 10.3. Stable Pagination

Scanning live data with offset pagination duplicates or skips records as inserts/deletes shift positions. Prefer cursor/keyset pagination or database snapshot reads where available.

If using `updatedAt` as a watermark, handle ties with equal timestamps and late-committing transactions; never set `lastSyncTime = now()` without confirming all prior mutations have been processed.

### 10.4. Throttling Load

Reconcilers must never starve user-facing traffic. Bound:

- Concurrent partitions or IDs scanned;
- Batch sizes;
- Requests/sec to source and sink;
- Network bandwidth, CPU, and I/O;
- Run windows and priority;
- Backoff/pause when clusters face heavy load.

When severe drift appears, prioritize critical IDs first rather than launching an unthrottled full scan.

## 11. Hashes and Checksums to Narrow Down Drift

When comparing many fields consumes too much bandwidth, compute a hash of the **canonicalized** projection:

~~~text
Source record
     |
     v
projectForCustomerView(source)
     |
     v
canonical serialization
     |
     v
SHA-256 expectedHash
~~~

The sink uses the exact same rules to compute `actualHash`. Differing hashes flag records for deeper inspection.

### 11.1. Canonicalization Is Mandatory

Two JSON objects:

~~~json
{"a": 1, "b": 2}
~~~

and:

~~~json
{"b": 2, "a": 1}
~~~

represent identical content, yet hashing raw text yields different hashes. Standardize:

- Field key ordering;
- Number formatting such as `1` vs. `1.0`;
- Unicode normalization;
- Date/time formats and timezones;
- Null vs. missing fields;
- Whether array order matters;
- Which technical metadata fields are excluded;
- Projection schema version.

Hashes must cover **the exact same field set and semantics**. Never compare a schema-v1 hash directly against a schema-v2 hash.

### 11.2. Bucket Hashes or Merkle Trees

One strategy:

~~~text
64 total buckets
   |
   +--> bucket 00: source hash vs. view hash
   +--> bucket 01: source hash vs. view hash
   ...
   +--> bucket 63: source hash vs. view hash
~~~

Drill down only into mismatched buckets, then compare IDs and fields. Hierarchical hash structures like Merkle trees pinpoint drift across huge datasets.

Still, live sources and sinks mutate continuously. Hashing both sides at unaligned instants reports lag as hash diffs. Align via snapshots or watermarks.

## 12. Classifying Drift and Matching Repairs

| Drift Type | Symptom | Repair Direction |
|---|---|---|
| Missing projection | In source, absent from view | Build projection from source |
| Stale projection | View version lower than source | Replay or conditional upsert newer state |
| Orphan | In view, deleted/moved in source | Delete/hide excess copy with version guard |
| Wrong key | Row sits in old partition/status | Delete old key, insert right key |
| Wrong field | Version matches, content differs | Recompute transformation |
| Duplicate records | One ID appears in unwanted rows | Stabilize keys, remove extra rows |
| Broken relationship | Edge exists in one direction only | Reconcile membership source, update both views |
| Missing history | Aggregate lacks past facts | Replay authoritative log/facts if available |
| Unknown schema | Consumer rejects newer events | Fix mapping, backfill/reindex |
| Source conflict | Two systems claim ownership of same field | Resolve ownership and merge rules |

**Not all drift is recoverable from current state.** If a historical projection needs events purged from both logs and source, current state alone cannot reconstruct them.

## 13. Repair Strategies

### 13.1. Retry a Single Event

Fits transient network errors, sink rate limits, or timeouts when updates are idempotent.

Apply backoff, jitter, retry caps, and observability. Infinitely retrying a schema-invalid event just clogs the queue.

### 13.2. Replay From Logs

Fits when a consumer failed across a known offset/time window and the broker still retains the events.

Prerequisites:

- Reapplication causes no duplicate side effects;
- Older events never overwrite newer views;
- Checkpoints and completion verification exist;
- Events carry enough information to rebuild projections.

### 13.3. Per-ID Read-Repair

When a few records drift:

~~~text
Mismatch O100
     |
     v
Read authoritative O100
     |
     v
Transform expected projection
     |
     v
Conditional upsert / delete
     |
     v
Verify actual view
~~~

Pros: avoids replaying history when views represent only current state. However, for historical aggregates or unknown old keys, logs or manifests may still be needed.

### 13.4. Batch Backfill

When thousands or millions of records are missing due to pipeline downtime:

1. Shard scope by tenant/partition/date/bucket.
2. Read source via checkpointed cursors.
3. Compute projections under current schema.
4. Write with version guards.
5. Keep applying live events during backfill.
6. Reconcile the repaired scope afterward.

Prevent snapshot v7 from overwriting event v8 just applied by live consumers.

### 13.5. Full Read-Model Rebuild

When mapping bugs affect widespread records or schema/indexes change, build a new view in parallel:

~~~text
Source + events
     |
     +----> view_v1 (currently serving)
     |
     +----> view_v2 (snapshot + catch-up)
                        |
                        v
                   Reconciliation
                        |
                        v
                     Cutover
~~~

Cut traffic over only after the new view is complete, meets freshness SLOs, and passes reconciliation checks. Maintain rollback aliases or engine-supported cutover mechanisms.

### 13.6. Manual Repair

Some cases demand business verification: two accounts merged by mistake, disputed payment histories, or missing source provenance. Manual repairs need audit trails, authorization, evidence, and post-repair verification. Never use "take latest timestamp" as a blanket rule when two sources conflict.

## 14. Repairs Must Be Idempotent and Version-Aware

A sound repair job must avoid introducing new drift while running concurrently with the event pipeline.

### 14.1. Race Between Repair and Live Updates

~~~text
T0: Reconciler reads source O100 version 8
T1: Consumer writes view version 9
T2: Reconciler attempts to write view version 8
~~~

Unconditional repair writes regress state. **Version checks at the sink must be atomic**, or writes per key must be serialized.

### 14.2. Pseudocode

~~~text
function reconcile(orderId):
    source = authoritativeStore.read(orderId)
    actual = projection.lookupBySourceId(orderId)

    if source is deleted:
        removeAllProjectionKeysSafely(orderId, source.deleteVersion)
        verifyDelete(orderId)
        return

    expected = project(source)

    if actual is missing:
        conditionalUpsertIfNewer(expected, source.version)
        verify(orderId)
        return

    if actual.sourceVersion < source.version:
        conditionalUpsertIfNewer(expected, source.version)
        verify(orderId)
        return

    if actual.sourceVersion == source.version:
        if canonicalHash(actual) != canonicalHash(expected):
            repairSameVersionWithConcurrencyGuard(expected)
            verify(orderId)
        return

    if actual.sourceVersion > source.version:
        investigateOrRetryWithFreshSourceRead(orderId)
~~~

This is **pseudocode**, omitting engine-specific old-key resolution and transaction details. In particular, repairing **equal versions with differing content** requires concurrency guards so it does not collide with a writer advancing to the next version.

### 14.3. Desired Properties

- **Idempotent:** running twice produces the same outcome as running once.
- **Version-safe:** never overwrites newer data with stale snapshots.
- **Scoped:** fixes only targeted IDs/scopes.
- **Rate-limited:** avoids overloading source and sink.
- **Observable:** emits logs, metrics, and change audit trails.
- **Verifiable:** reads back and confirms convergence.
- **Resumable:** resumes from checkpoints after worker crashes.
- **Auditable:** explains why the system modified the record.

## 15. Manifests for Finding Rows to Delete

A challenge in wide-column stores is that read models query efficiently only by their designed partition key. If `orderId` is not a partition key, finding every auxiliary row for an order can be costly.

You can store a **projection manifest**:

~~~json
{
  "orderId": "O100",
  "sourceVersion": 8,
  "keys": {
    "customerView": ["U42/2026-11/O100"],
    "sellerStatusView": ["S9/SHIPPED/2026-11/O100"]
  }
}
~~~

When state changes, the worker compares new keys against stored keys to delete old entries and insert new ones.

However, a manifest is **itself data that must stay accurate**. If writing the manifest succeeds while writing the view fails (or vice versa), reconciliation must catch it. Pair manifests with event logs, step checkpoints, or bounded periodic scans.

If the system lacks many reverse views, manifest overhead may not pay off. Base the design on relationship fan-out and recovery requirements.

## 16. Deleting Data and Preventing Record "Resurrection"

### 16.1. `DELETE` Events

If the source deletes O100 while consumers handle only inserts/updates, copies survive indefinitely.

~~~json
{
  "eventId": "e4185032-f025-4649-b81a-1ac82bfd975f",
  "eventType": "OrderDeleted",
  "aggregateId": "O100",
  "aggregateVersion": 12,
  "operation": "DELETE"
}
~~~

Consumers must delete/hide scoped projections, including rows under old keys—using old keys, manifests, or history to locate them.

### 16.2. Tombstones and Version Markers

Suppose:

~~~text
T1: DELETE O100 version 12
T2: Stale snapshot UPSERT O100 version 10 arrives late
~~~

If the sink wiped both data and version markers, snapshot v10 recreates O100. Use **tombstones / version guards**, or snapshot/replay workflows ensuring stale data never applies post-delete.

Tombstone retention must exceed the maximum age of replayable events/snapshots. Short TTLs do not protect against long-delayed workers.

### 16.3. Deletes Carry Distinct Business Meanings

- **Soft delete:** source marks `INACTIVE`/`DELETED`; projections may hide items.
- **Hard delete:** source removes record completely; requires delete events or log detection.
- **Retention:** historical data may persist aggregated/anonymized per policy.
- **Right to erasure:** must cover copies, caches, indexes, vector stores, reports, and exports.

Never claim deletion is complete merely because the canonical source document is gone.

## 17. Reconciling Multiple Sources and Aggregates

### 17.1. Each Source Has Its Own Version

A search document may combine Product v18, Price v46, and Inventory v207:

~~~json
{
  "productId": "P100",
  "versions": {
    "product": 18,
    "price": 46,
    "inventory": 207
  }
}
~~~

A single `sourceVersion=18` cannot capture price change v46. Track **component versions** or use consistent snapshot rules.

Never compare version numbers from **different systems** as if they shared one global timeline.

### 17.2. Aggregate Tables and Late Events

An order may record revenue at payment time and later refund. Adding every raw event blindly to `dailyRevenue` without idempotent facts or adjustment rules corrupts totals.

Likewise, yesterday's events can arrive today. OLAP pipelines must define **event time** vs. **processing time**, watermarks, late-event handling, and affected-day backfills.

Aggregate reconciliation should verify against **normalized facts or historical logs**, not solely current order status if transaction history was overwritten.

### 17.3. Related Records Changing Independently

If a seller renames their store, hundreds of thousands of product search documents copying `sellerName` go stale. Choose among:

- Emitting `SellerChanged` events and fanning out updates;
- Referencing instead of copying certain fields;
- Using event-joined read models;
- Tolerating bounded stale names if business rules allow.

More denormalization speeds up reads while enlarging propagation and reconciliation costs.

## 18. Retries, DLQs, and Unrecoverable Failures

### 18.1. Classify Errors

- **Transient:** timeouts, rate limits, network blips.
- **Data:** schema mismatch, missing fields, invalid types.
- **Dependency:** event references a record not yet created in sink.
- **Semantic:** stale event, inapplicable state transition, deleted source.
- **Infrastructure:** sink unavailable or mapping changed.

Transient errors retry with backoff and jitter. Schema-invalid events usually need consumer/data fixes followed by replay; unconditional retries only cause congestion.

### 18.2. Dead Letter Queue

~~~text
Event -> Consumer -> Sink
              |
              +--> OK: ACK
              |
              +--> Retryable: backoff + retry
              |
              +--> Permanent: DLQ + alert
                                   |
                                   v
                               Fix cause
                                   |
                                   v
                                 Replay
                                   |
                                   v
                             Reconciliation
~~~

DLQs should record event ID, aggregate ID/version, source, consumer, error, attempt count, and timestamps. For sensitive data, store protected payload references rather than copying raw secrets widely.

**Routing an event to a DLQ does not mean copies are healthy.** Monitor DLQ depth, oldest message age, and verified replays.

### 18.3. Bind ACKs to Durable Responsibility

A consumer should ACK only when:

- Sink write succeeded under required durability guarantees; or
- Processing responsibility was durably handed off to a retry queue; or
- The event was validly confirmed as stale/duplicate.

Writing to the sink and crashing before ACK causes duplicate processing. ACKing before writing loses changes. Designs must tolerate and handle both.

## 19. Measuring Copy Freshness and Correctness

A pipeline spans:

~~~text
T0 source commits
   |
T1 event enters broker
   |
T2 consumer receives
   |
T3 sink confirms write
   |
T4 application query sees new data
~~~

**End-to-end freshness = T4 - T0**, not merely consumer lag.

### 19.1. Key Metrics

| Group | Metric | Purpose |
|---|---|---|
| Capture | CDC/outbox backlog, capture lag | Detect events stuck leaving source |
| Broker | Oldest event age, per-partition lag | Detect queued backlogs |
| Consumer | Success/s, retry/s, schema failures/s | Track processing progress |
| Sink | Write errors, version conflicts, visibility lag | Verify query-visible state |
| Reconciler | Scanned IDs, mismatch rate, mismatch age | Measure real drift |
| Repair | Repaired IDs, retries, verify failures | Track self-healing effectiveness |
| DLQ | Count, oldest age, root causes | Surface unresolved failures |
| Deletes | Pending deletes, overdue deletes | Track erasure obligations |
| Resources | CPU, I/O, bandwidth, storage | Control background costs |

Break metrics down by tenant, entity type, sink, and projection version where relevant. Global averages hide failing partitions or tenants.

### 19.2. Freshness SLOs

Example:

> Over 30 days, 99.9% of committed order status changes must appear accurately in customer lists within 15 seconds.

Measuring this requires verifying **actual versions and query results at the sink**, not merely consumer ACKs.

Another SLO:

> Drift lasting over 10 minutes must be detected; auto-repairable drift must resolve within 30 minutes.

These are illustrative examples, not universal thresholds. Define target entities, counted failures, evaluation windows, and measurement methods.

### 19.3. Freshness and Correctness Differ

A consumer writing wrong prices **very fast** has great freshness and terrible correctness. A view updating accurate prices after 45 seconds has good correctness yet may miss its freshness SLO. Measure **both**.

## 20. Operational Workflow From Detection to Recovery

A workflow might include:

1. **Detect:** alert, reconciler mismatch, or user report.
2. **Scope:** entity type, tenant, time range, partition, failing consumer.
3. **Protect business invariants:** if drifted views affect permissions, money, or order confirmations, route to the authoritative source or block unsafe actions.
4. **Confirm authoritative truth:** which owner governs the drifted field/relationship?
5. **Choose repair strategy:** replay, per-ID, batch backfill, or rebuild.
6. **Throttle and scope writes:** avoid overload and out-of-scope edits.
7. **Apply with version guards:** block stale regressions.
8. **Verify:** post-repair reconciliation and SLO confirmation.
9. **Fix root cause:** missing ACK handling, transform bug, missed old-key delete, etc.
10. **Prevent recurrence:** add metrics, alerts, fault-injection tests, and backfill playbooks.

### 20.1. Prioritization

| Drift | Illustrative Priority | Action |
|---|---|---|
| Display name lags a few seconds | Low | Monitor convergence |
| Product search stale for a few minutes | Medium | Retry/backfill, alert |
| Canceled order remains in fulfillment queue | High | Verify source before acting, priority repair |
| Revoked permission still active in view | Critical | Bypass lagging view, urgent repair |
| Millions of docs corrupted by mapping bug | Wide incident | Stop broken writer, rebuild/backfill |
| Deleted user data lingering in cache/index | Per security policy | Propagate deletes and verify |

## 21. End-to-End Example: Stale Order in Seller Table

### 21.1. Initial State

~~~text
Source orders_by_id:
    O100 / status=SHIPPED / version=8

Customer view:
    U42/O100 / status=SHIPPED / version=8

Seller-status view:
    S9/PAID/O100     <-- wrong
    S9/SHIPPED/O100  <-- right
~~~

The consumer inserted the `SHIPPED` row but failed to delete the `PAID` row.

### 21.2. Reconciler Detection

The job reads authoritative O100 v8 and computes expected keys:

~~~text
Expected:
    seller-status-key = S9/SHIPPED/O100

Actual:
    S9/PAID/O100
    S9/SHIPPED/O100
~~~

To find actual keys for O100, the system uses a manifest, a suitable reverse index, or a designed range scan. Never assume every wide-column table supports efficient lookups by `orderId` without a partition key.

### 21.3. Executing Repair

1. Re-read O100 from source.
2. Confirm whether it is still v8 or has advanced to v9.
3. Compute expected keys from current state.
4. Delete stale keys safely with version/owner guards.
5. Upsert missing valid keys.
6. Re-verify keys and payload.
7. Log repair outcome.

If O100 moved to `DELIVERED v9` mid-flight, repair from the `SHIPPED v8` snapshot must abort or re-read to compute the newer state.

### 21.4. Fixing the Root Cause

Deleting the stale row is recovery, not a permanent fix. Check:

- Did the consumer ACK before delete succeeded?
- Did the event carry `oldStatus`?
- Were delete retries durably persisted?
- Are key-move operations version-guarded?
- Do tests cover crashes between `DELETE` and `INSERT`?

Without fixing root causes, the same drift will recur.

## 22. Common Mistakes

**"With an event stream, data is guaranteed accurate."** No. Events can be dropped, mis-transformed, or prematurely ACKed.

**"Consumer lag = 0 means the sink is synced accurately."** No. The sink might write wrong fields or not yet expose new commits to queries.

**"Matching record counts are enough."** No. Two sets can hold different IDs with identical counts.

**"Equal versions guarantee identical content."** Not if projector logic had a bug, or projections combine differently versioned sources.

**"Replay just means re-running every event."** Not if operations are non-idempotent or stale events overwrite newer data.

**"Repair copies latest source state onto every field."** Wrong for historical snapshots and aggregate tables with distinct rules.

**"Status-keyed tables only need inserting into the new status."** No. Old keys must be cleaned up so one ID does not sit in multiple partitions.

**"Run full-scan reconciliation as often as possible."** No if scan load starves production sources. Bucket work and throttle load.

**"Deleting the source deletes all copies."** No. Caches, indexes, denormalized tables, and other stores can retain data.

**"The DLQ is where error handling ends."** No. DLQ events must still be fixed, replayed, and reconciled.

**"Repair can write unconditionally because it read the authoritative source."** No. Source and views mutate concurrently; use version guards.

## 23. Self-Practice Exercises

### Exercise 1: Why Dual Writes Are Insufficient

An API writes `Order.status=SHIPPED` successfully and crashes before publishing the event. The seller view still shows `PAID`.

**Question:** Which mechanisms reduce event loss? What role does reconciliation play?

**Hint:** Transactional outboxes or CDC from committed changes reliably capture updates. Reconciliation catches lagging views if pipelines still miss events.

### Exercise 2: Out-of-Order Events

A consumer receives `O100 v9 DELIVERED` followed by `O100 v8 SHIPPED`.

**Question:** Is deduplicating by `eventId` alone enough?

**Hint:** No—they are two different events. You need versioning/ordering and conditional updates at the sink.

### Exercise 3: Equal Counts

Source has `A, B, C`; view has `A, B, D`. Both have count = 3.

**Question:** What should you compare next?

**Hint:** Compare ID sets to spot missing C and extra D; then compare versions and contents.

### Exercise 4: Historical Snapshots

An order stores `priceAtPurchase=100`. Current product price is 120.

**Question:** Should a reconciler update the order price to 120?

**Hint:** No if the field is a purchase-time snapshot. Compare against transaction evidence/history from that moment.

### Exercise 5: Stale Status Rows

The seller table holds both `S9/PAID/O100` and `S9/SHIPPED/O100`, while the source is only `SHIPPED`.

**Question:** What does repair need to know?

**Hint:** Expected key set, actual key set (via manifest/`oldStatus`), version, and old-key cleanup rules.

### Exercise 6: Racy Repair

Repair reads v8; consumer updates view to v9; repair writes v8.

**Question:** Which mechanism prevents state regression?

**Hint:** Conditional writes on `sourceVersion` or equivalently serialized per-key processing.

### Exercise 7: Overloading Full Scans

Source has 50 million records. Every full reconciliation spikes I/O.

**Question:** How should the job be restructured?

**Hint:** Partition by hash bucket/tenant/date, cap concurrency, prioritize errored/recently changed IDs, rotate bucketed full scans, and persist checkpoints.

### Exercise 8: Failures in the DLQ

A consumer does not understand `schemaVersion=3`, routes 3,000 events to the DLQ, and keeps processing other events.

**Question:** Is synchronization complete?

**Hint:** No. Upgrade the consumer, replay with idempotency/version guards, and reconcile affected IDs.

### Exercise 9: End-to-End Freshness

Source commits at 10:00:00; broker receives at 10:00:02; consumer ACKs at 10:00:05; search query observes change at 10:00:11.

**Question:** What is end-to-end freshness? Why not measure to ACK time?

**Hint:** 11 seconds. ACK time omits sink-side indexing/visibility latency.

### Exercise 10: Bidirectional Relationships

Authoritative source says U1 no longer uses D7. `devices_by_user` deleted the edge, while `users_by_device` still lists U1–D7.

**Question:** What must be reconciled?

**Hint:** Authoritative edge sets, both reverse tables, versions, and missing deletes—not just node counts.

## 24. Conclusion

In NoSQL architectures with **relationships and duplicated data**, each read path optimizes a query while preserving source semantics. **Change events** keep copies up to date, **periodic reconciliation** uncovers remaining drift, and **repair** recovers when events are lost, duplicated, delayed, or mis-transformed.

A dependable system tracks **per-field sources of truth, projection contracts, stable keys and versions, idempotency, update ordering, tombstones, checkpointed comparisons, DLQs, and rebuild strategies**. Especially in tables keyed by relationship/status, proper repair sometimes means **deleting old-key rows and inserting new-key rows**, not just updating a column.

Design the ability to **detect, explain, and repair drift** alongside the decision to duplicate data. That way, multi-read-model architectures achieve strong query performance while staying operable, reconcilable, and recoverable after failures.

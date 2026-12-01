# Initial Snapshots and Transitioning to Continuous Change Streams

When deploying **Change Data Capture (CDC)** for a live NoSQL system, the problem rarely begins with reading the latest event. A downstream consumer such as a search index, cache, analytics warehouse, read model, or data synchronization service needs **all existing state** before applying future mutations. Reading existing data is called **initial snapshot / bootstrap / backfill**; tracking subsequent committed mutations is **continuous change streaming**.

The hard problem lies at the **boundary between the two phases**. If a snapshot takes two hours to scan one billion documents, the database continues receiving writes during those two hours. A record may be captured before being updated, deleted during the scan, or created after a snapshot segment has already passed. A consumer that stitches a snapshot and CDC together incorrectly can:

- **Miss** an update that occurred between taking the snapshot and starting to read the stream.
- **Resurrect** a deleted record because the snapshot row arrived after the delete event.
- **Overwrite newer state** with an older version due to out-of-order events.
- Apply a mutation **twice** when the snapshot and CDC overlap.
- Treat offsets from **two unrelated shards** as a global total order.
- Fail to recover when stream retention expires during a long-running snapshot.

This lesson belongs to the **Events and CDC** chapter of the **NoSQL Database** module, focusing on designing a **consistent cut**, **snapshot boundary / watermark**, **log position / resume token**, **idempotency**, **checkpointing**, and the handoff mechanism from full load to streaming without data gaps.

> **Core principle:** A snapshot and a change stream only combine into accurate state when there is a **protocol bridging the two sources**: establishing a product-meaningful boundary, missing no writes, handling overlap, and applying data in the appropriate order/version. Never assume `scan table; then subscribe to changes` is always safe.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **current-state snapshot**, **consistent snapshot**, **incremental snapshot**, and **CDC stream**.
2. Explain the three major cutover hazards: **gap, overlap, and reordering**.
3. Sketch a **consistent cut** between snapshotted state and replayed change history.
4. Understand the scope of **LSN, log offset, change-stream resume token, shard sequence, and high/low watermark**.
5. Design two solution families: **snapshot at a fixed log position** and **pre-capture stream, buffer/merge with snapshot**.
6. Use **primary keys, source versions, tombstones, transaction metadata, and idempotent upserts** to prevent state regression.
7. Understand the preconditions for **chunked snapshots** and **incremental snapshots with low/high watermarks**.
8. Analyze edge cases: **log retention, schema changes, partition moves, replica failovers, and connector restarts**.
9. Distinguish ordering scopes: **single key, partition, transaction**, and across shards.
10. Build **runbooks, metrics, and fault-injection tests** for long-running bootstrap-to-stream pipelines.

## 2. Running Scenario: Building Order Search from NoSQL

An Order Service stores roughly 80 million orders in a document database. The Search Service needs an Elasticsearch/OpenSearch index for filtering by status, customer, and time:

~~~text
Source NoSQL orders
  key = (tenantId, orderId)
  status, total, updatedAt, version, ...
         |
         | initial snapshot + continuous CDC
         v
Order Search Index
  one search document per order
~~~

During bootstrap, the source continues receiving writes:

~~~text
10:00:00   Order O101 = CREATED, version 3
10:00:03   O101 becomes PAID, version 4
10:00:05   O102 is created, version 1
10:00:10   O101 is deleted
10:00:12   O103 is shipped
~~~

A snapshot may scan millions of rows over several hours. Users cannot be blocked from placing, paying for, or canceling orders during this time.

A realistic goal is not “the target matches the source at every single millisecond,” but rather:

> Once bootstrap successfully transitions to streaming, and once the consumer has caught up to every mutation published by the source up to a verified milestone, **the target accurately reflects source state as of that milestone**, under the chosen consistency model and transaction scope.

As the source keeps accepting writes, the target may experience **replication lag**; the system must set a latency SLO and clarify which paths are eventual versus which require read-your-writes or stronger consistency.

### 2.1. Pipeline Components

~~~mermaid
flowchart LR
    DB["NoSQL Source"] --> SNAP["Snapshot Scanner"]
    DB --> CDC["CDC / Change Stream Reader"]
    SNAP --> N["Normalization + Schema Mapping"]
    CDC --> N
    N --> APPLY["Ordered / Idempotent Applier"]
    APPLY --> IDX["Target Read Model"]
    CDC --> POS["Source Position Checkpoint"]
    SNAP --> CUR["Snapshot Chunk Progress"]
    POS --> REC["Recovery Controller"]
    CUR --> REC
~~~

**Snapshot scanner:** Scans initial data by key range, token range, partition, or checkpointed chunks.

**CDC reader:** Reads the log/change feed, maintains source positions, and manages stream/shard lifecycles.

**Normalization:** Converts full-state records, delta events, delete markers, and schema versions into a format the target understands.

**Applier:** Executes upserts/deletes while preserving ordering, versions, and idempotency.

**Coordinator/checkpoint:** Persists bootstrap/stream progress so crashes/restarts do not introduce gaps.

### 2.2. Snapshots and CDC Carry Different Information

| Characteristic | Snapshot | Continuous CDC |
| --- | --- | --- |
| Typical unit | Existing record | Mutation, transaction, event/change record |
| Goal | Load initial state | Track subsequent changes |
| Coverage | Rows visible under snapshot semantics | Changes still within log/stream retention |
| Ordering | Scan order is not commit order | Within supported log/shard/transaction scope |
| Deletes before snapshot | Usually no record remains | May already be outside the stream window |
| Deletes during scan | Subject to races | Needs delete event/tombstone |
| Restartability | Chunk cursor/checkpoint | Offset/resume token/shard cursor |
| Recoverability | Re-scan or resume chunk | Replay from retained offset |
| Specific risks | Non-point-in-time inconsistency, page duplicates/misses | Retention expiry, log reordering, retries, schema mismatch |

## 3. Failure Mode #1: Snapshot First, Then Enable CDC

An intuitive design:

~~~text
10:00:00   Start scanning orders.
10:40:00   Finish scanning all orders.
10:40:01   Create change-stream subscription at "now".
~~~

Between **10:00:00 and 10:40:01**, millions of writes can occur. If the change stream only emits events **after subscription time**, writes in this interval have **neither source guaranteeing they are applied at the target**.

### 3.1. Timeline of a Lost Update

~~~text
Time       Source Order O101      Snapshot      CDC
----       -----------------      --------      ---
t0         version=3              starts
t1         version=3              reads O101 v3
t2         version=4              already passed O101
t3         version=4              finishes
t4         version=4                            subscribes NOW
~~~

The target holds O101 v3, while the v3→v4 transition at t2 is **neither in the snapshot nor in the stream starting at t4**.

### 3.2. A New Record Can Also Be Missed

Suppose the scanner has already passed key range `K1000-K2000`, and then the source inserts a new record with key `K1500`. If the scan does not hold a consistent snapshot and CDC only starts after the scan finishes, the record may be absent from both sources.

### 3.3. Deletes Are Even More Dangerous

The scanner reads O101, and then the source deletes O101 before the CDC subscription becomes active. The target keeps O101 **forever**, because another full scan may never run.

### 3.4. “Re-Scanning Records with a Newer updatedAt” Is Not Always Enough

Some teams try to patch the gap by querying `updatedAt >= snapshotStart`:

- If timestamps come from clients, clock skew can attach older times to newer events.
- Deleted rows no longer exist to query.
- Overwrites/restores/schema transformations may not update `updatedAt` as expected.
- Indexes/timestamp updates may not be transactional with the main mutation.
- It may catch many current-state changes but **cannot recover the full event sequence** if consumers need deltas/transaction history.

It can serve as an **auxiliary reconciliation strategy**, not a substitute for a proven CDC cutover protocol.

## 4. Failure Mode #2: Enable CDC Early, Apply Data Out of Order

Operations fixes the gap by subscribing to the stream at 10:00:00 and scanning the snapshot, but lets both the stream worker and snapshot worker **write straight to the target without a version guard**.

~~~text
t0  Start CDC reader.
t1  Source O101 version=3.
t2  Update O101 to version=4; CDC event arrives at target.
t3  Target upserts O101 version=4.
t4  Slow snapshot worker finally writes old O101 version=3.
~~~

As a result, the target **regresses from v4 back to v3** even though zero events were missed.

### 4.1. Deletes Can Be Resurrected

~~~text
t1 Snapshot scanner reads O101 v3 into a buffered page.
t2 Source deletes O101.
t3 CDC delete reaches target -> remove O101.
t4 Snapshot buffered page flushes O101 v3 -> resurrects O101.
~~~

Without retaining a delete tombstone or enforcing causal/commit-ordered application, the target can remain corrupted permanently.

### 4.2. Overlap Is Not Inherently Bad

A safe procedure may **intentionally capture duplicates** across both the snapshot and CDC to avoid gaps. However, **overlap must be paired with idempotency, stable event identity, and proper ordering**. A pipeline can tolerate “at-least-once” transport, but must never apply a business delta twice.

### 4.3. Three Distinct Failure Classes

| Failure | Example | Defense |
| --- | --- | --- |
| **Gap** | Update occurs after snapshot read but before stream start | Consistent cut / capture-before-snapshot / replay |
| **Overlap** | Same state appears in both snapshot and CDC | Idempotency/version guard/dedup |
| **Reordering** | CDC v4 arrives before snapshot v3; delete before stale upsert | Ordered apply, compare source versions, barrier/buffering |

## 5. Formal Goal: A Consistent Cut

Suppose the source log has a sequence of committed mutations:

\[
C_1,C_2,\ldots,C_n,C_{n+1},\ldots
\]

For a cut point \(L_0\), we want snapshot \(S(L_0)\) to represent **the source state after all changes in the committed prefix up to \(L_0\)**, and **contain zero effects from changes after \(L_0\)**, within the engine's ordering scope and transaction semantics.

In theory, the target is:

\[
T = \operatorname{apply}(S(L_0), C_{n+1},C_{n+2},\ldots)
\]

where \(L_0\) sits after \(C_n\), and the stream starts from **the next position or an inclusive position at \(L_0\)** per the API contract so there is no gap.

### 5.1. The Cut Point Must Match the Snapshot's Scope

If a DB is multi-sharded and lacks a global transactional snapshot, **a single log offset does not automatically describe a cluster-wide consistent state**.

You may need:

- An engine-supported transactionally consistent snapshot.
- A **vector of positions** per shard/partition/stream.
- Per-partition snapshots with checkpoints and a merge protocol.
- A connector managing barriers/watermarks across sources.
- A write-quiesce window if the business permits it and no better mechanism exists.

### 5.2. The Concept of a Consistent Cut

A set of events forms a **consistent cut** if every causal predecessor of an event in the set is also in the set. If a snapshot “already sees shipment created” without seeing the order confirmation that the shipment depends on, that state may violate desired causal consistency.

A transactional snapshot must also preserve **atomic visibility** of transactions within the database's guarantees. You cannot snapshot half of a two-record transaction and call it “at the same point in time.”

### 5.3. Snapshot Completion Time Is Not the Cutover Timestamp

~~~text
Snapshot began:  10:00
Snapshot ended:  11:30
Position L0:     source commit position with documented meaning
~~~

Never treat `11:30` as a log offset, and never convert the scanner's wall-clock finish time into a stream position unless the engine explicitly supports it.

## 6. Source Positions: LSN, Offsets, Resume Tokens, Sequence Numbers

| Position/metadata | Conceptual example | Scope and caveats |
| --- | --- | --- |
| **Log Sequence Number (LSN)** | Log position in WAL/oplog | May be scoped to stream/instance or transaction; check engine |
| **Change stream resume token** | Opaque token | Must be stored verbatim, never computed from timestamps |
| **Partition offset** | `(topic, partition, offset)` | No global order across partitions |
| **DynamoDB Streams sequence** | Sequence within one stream shard | Shard lifecycle/lineage; not a global table counter |
| **Commit timestamp** | Engine-assigned time | Scope, granularity, and causal rules vary by engine |
| **Aggregate version** | `Order O101: 4` | Mutation order within one authoritative aggregate |
| **Snapshot chunk cursor** | Last key/range completed | Tracks scan progress, **not** a CDC position on its own |
| **Watermark/barrier** | Position marking a stream interval | Needs a protocol defining low/high semantics |

### 6.1. Do Not Compare Things from Different Domains

~~~text
Kafka partition 0 offset 900
Kafka partition 1 offset 800
~~~

You cannot conclude that the event at offset 900 occurred **after** the event at offset 800 on another partition. Likewise, a DynamoDB stream shard sequence is not a shared order across all shards.

### 6.2. Stable Source Identity

If a connector reads multiple clusters/collections/tables, checkpoints must store full identity:

~~~json
{
  "sourceCluster": "orders-primary",
  "namespace": "app.orders",
  "sourcePartition": "shard-7",
  "position": "opaque-engine-position",
  "connectorGeneration": 12
}
~~~

If you only store `offset=1000` without partition/source identity, a restart might resume on the wrong source or mistakenly think different data was already processed.

### 6.3. Resume Tokens Are Usually Opaque

Do not parse a resume token into an integer to **add 1**, and do not synthesize an “approximate” token from the current time. Use the proper APIs—`resumeAfter`, `startAfter`, `startAtOperationTime`, or equivalent—**only under product-supported conditions**.

### 6.4. Aggregate Versions Do Not Replace Log Positions

`Order O101 version=4` indicates an ordering for **Order O101** when issued by a single authority. It does not help resume CDC from the exact mutation across all Orders in a shard. The two fields serve two different purposes.

## 7. Properties to Assert Before Building the Pipeline

The design should explicitly state:

**Completeness**

> Every committed change within the sync scope after the final bootstrap milestone will be reflected, or there is a mechanism to detect and recover if not yet reflected.

**No stale overwrite**

> An older snapshot row or CDC event cannot overwrite a newer version already accepted by the target within the same source/ordering scope.

**Delete correctness**

> A committed deletion is not resurrected later by a stale snapshot/upsert.

**Idempotent replay**

> Replaying the same source event or snapshot chunk does not alter business outcomes beyond once per target semantics.

**Recoverability**

> After a crash, the pipeline has checkpoints and retained logs/a rebuild plan sufficient to resume without skipping unapplied changes.

**Transaction consistency**

> If the target must observe multiple records modified in the same transaction, the apply protocol preserves visibility/atomic grouping to the required level.

**Convergence**

> When the source stops changing and downstream plus its dependencies recover, the target eventually reaches the same defined data state.

These properties are only meaningful when **scope and assumptions** are stated clearly: single key, single partition, single collection, cross-shard, single-writer, or multi-region concurrent writers.

## 8. Algorithm A: Consistent Snapshot at a Defined Log Position

This is the easiest conceptual model to reason about **if the source supports** taking a snapshot reflecting state at the exact log position usable for resuming CDC.

### 8.1. Workflow

1. **Establish cut point \(L_0\)** via the source protocol; pin/read a consistent snapshot at that same boundary.
2. Durably persist \(L_0\) in bootstrap metadata.
3. Scan records from **snapshot \(S(L_0)\)** in chunks.
4. Write to the target using idempotent upserts and checkpoint chunk progress.
5. After the snapshot finishes at the target, read CDC changes **after \(L_0\)** or from the valid contract start position, deduplicating if overlap exists.
6. Replay until caught up to the live stream, then transition state to `STREAMING`.
7. Continue applying and checkpointing by source positions.

~~~mermaid
sequenceDiagram
    participant DB as Source DB
    participant Scan as Snapshot Scanner
    participant CDC as Change Reader
    participant Target as Target
    DB-->>Scan: Consistent snapshot S(L0)
    DB-->>CDC: Durable position L0
    Scan->>Target: Upsert rows from S(L0) in chunks
    Scan->>Target: Commit snapshot-complete barrier
    CDC->>DB: Read log after L0 (documented position rule)
    DB-->>CDC: Changes C after L0
    CDC->>Target: Apply changes in source order
    CDC->>CDC: Checkpoint applied position
~~~

### 8.2. Why Is There No Gap?

If \(S(L_0)\) **genuinely** contains all changes up to \(L_0\), and the stream delivers **every committed change after \(L_0\)**, then any mutation belongs to either the snapshot or the stream (or both if the API overlaps, handled by deduplication).

This argument **relies on the protocol's preconditions**; without those preconditions, the conclusion no longer holds.

### 8.3. Why a Snapshot Must Not “Drift Page by Page”

If the scanner reads page 1 at 10:00 and page 2 at 10:20 using **live reads without a shared snapshot boundary**, the two pages may reflect states from different points in time. Calling that \(S(L_0)\) is wrong.

For systems that do not support long-lived consistent snapshots or fixed-version scans, use another strategy: **capture-then-merge**, **incremental snapshots**, or a protocol-backed reconciliation step.

### 8.4. Log Retention Must Cover the Snapshot Duration

Suppose the snapshot runs for 3 hours and the CDC reader **does not consume the log** until the snapshot finishes; the system must guarantee log changes from \(L_0\) stay retained long enough. If the stream retains at most 1 hour, \(L_0\) will expire before cutover.

An alternative is **reading and persisting/buffering the stream in parallel during the snapshot**, or extending product retention. You cannot recover a truncated position solely from a saved resume token.

### 8.5. Do Not Hold Transaction Snapshots Indefinitely

A database may allow snapshot reads, yet keeping a transaction/snapshot open for hours puts pressure on MVCC history, the oplog, compaction, or transaction lifetime limits. Check operational costs and use incremental snapshots when pinning long snapshots is infeasible.

## 9. Algorithm B: Capture Stream First, Then Snapshot and Reconcile

When a table-wide consistent snapshot tied to a log position cannot be taken, many connectors use a variant:

1. Establish the CDC subscription/checkpoint **before the scanner could possibly miss any mutation**.
2. Ensure change records arriving during the scan **are not lost due to retention or buffer overflow**.
3. Snapshot data in ranges/chunks while collecting relevant change events.
4. Use source versions, event positions, low/high watermarks, or a proven deduplication protocol to reconcile **changes overlapping with the snapshot**.
5. Once chunk/snapshot coverage is complete and CDC has caught up sufficiently, transition to continuous streaming.

### 9.1. Key Point: Capturing Early Alone Is Not Enough

If the snapshot is inconsistent and the target is allowed to **blindly apply all buffered events afterward**, an older event can still overwrite a newer snapshot state:

~~~text
t0  Stream subscribes.
t1  Source O101 v4 -> v5; event E5 buffered.
t2  Snapshot scanner reads O101 v5.
t3  Target writes snapshot v5.
t4  Relay applies E5 as a "set v5" -> same state, harmless if idempotent.
~~~

In this case we got lucky. However, if E5 is `INCREMENT balance by 10` and the snapshot already included the increment, applying the delta again is **wrong**. If the source also reached version v6 before the scanner read it, applying E5 after snapshot v6 can **regress state**.

**Correctness guarantees** must tie to event kind (full state vs. delta), snapshot row versions, and event ordering, or a low/high watermark algorithm actually supported by the product/connector.

### 9.2. Solution 1: Snapshot Rows Carry Ordered Source Versions

If every entity has a monotonically increasing version **issued atomically by a single authority**, the scanner writes:

~~~json
{
  "key": "tenant-a/O101",
  "sourceVersion": 6,
  "snapshotValue": {"status": "SHIPPED"}
}
~~~

A CDC event E5 arriving after snapshot v6 **cannot overwrite v6**, even if the event reaches the target late.

Preconditions:

- `sourceVersion` is a **per-key commit order**, not a client-side timestamp.
- The snapshot row and version are read atomically together.
- Deletes are persisted as tombstones with an appropriate version.
- All updates flow uniformly through the version-guarded path.
- Delta events must not be unconditionally skipped if the target depends on a continuous chain of deltas.

### 9.3. Solution 2: Per-Chunk Low/High Watermarks

A connector can bracket a snapshot chunk with **two markers/barriers** in the stream or equivalent commit milestones:

~~~text
Stream ---- Low watermark L ---- [chunk scan] ---- High watermark H ---->
                          \          |
                           \         +-- snapshot rows for key range R
                            \-- CDC events in interval (L,H]
~~~

Keys modified by CDC within the chunk's open window must be **reconciled algorithmically**: keeping the latest CDC record, invalidating colliding snapshot rows, or updating snapshot state by version/position. Only when the chunk is finalized per protocol are valid snapshot records emitted.

**Warning:** Tools like Debezium have their own incremental snapshot/watermark algorithms; do not assume all low/high markers share the exact same definition. Read the exact connector version and algorithm before applying.

### 9.4. Buffers Must Be Durable or Replayable

If the CDC buffer lives only in RAM and the process crashes, bootstrap loses changes that occurred during the snapshot. If you cannot resume from the log because retention expired, you must **restart the snapshot or reconcile from the authoritative source**.

Options include:

- A durable log/broker topic as an intermediate buffer.
- A CDC reader with proper offsets/checkpoints.
- Snapshot chunk metadata with replay from a matching position.
- Controlled pause/resume when the buffer approaches capacity.

### 9.5. One CRUD Operation May Appear Twice

Overlap can produce:

~~~text
Snapshot O101 version 6
CDC event O101 version 6
~~~

For versioned **full-state upserts**, idempotent application is acceptable. For **deltas/counters**, you must use event IDs and target-transactional exactly-once effects or a proven merge mechanism, rather than simply “dropping equal versions” if event and snapshot semantics are incompatible.

## 10. Chunked Snapshots: You Cannot Treat an Entire Table as One Page

A 500-million-row table cannot be scanned in a single request and held in RAM. Real systems scan **by chunk/page/range**:

~~~text
Range 1: [K0000, K1000)
Range 2: [K1000, K2000)
Range 3: [K2000, K3000)
...
~~~

Or use:

- Partition-key/token ranges.
- Shard/chunk metadata.
- Keyset pagination by primary key.
- Driver paging state/continuation tokens.
- Scan segments if supported by the API.

### 10.1. Chunk Identifiers Must Be Stable

Example metadata:

~~~json
{
  "bootstrapRunId": "bootstrap-2026-11-14-01",
  "source": "orders-cluster/app.orders",
  "rangeStartInclusive": "tenant-a/O1000",
  "rangeEndExclusive": "tenant-a/O2000",
  "chunkId": "chunk-017",
  "status": "IN_PROGRESS",
  "snapshotLowWatermark": "opaque-source-position-L",
  "snapshotHighWatermark": null,
  "lastCommittedKey": "tenant-a/O1468",
  "readRows": 468,
  "appliedRows": 468
}
~~~

These values illustrate a state model; many databases use an **opaque paging token** instead of key strings. Do not manually edit a paging token unless the API permits it.

### 10.2. Offset Pagination Can Be Unstable

On a collection undergoing continuous inserts/deletes:

~~~text
SELECT ... SKIP 10000 LIMIT 1000
~~~

a deletion among earlier records shifts positions; subsequent pages can **skip or duplicate rows**. Keyset/range paging is usually better, though you still must account for **consistent read semantics** and mutations during the scan.

### 10.3. Reading the Same Key Twice Is Not Necessarily Dangerous

If a snapshot chunk retries:

~~~text
First attempt writes O101 v6.
Process crashes before recording chunk COMPLETE.
Second attempt writes O101 v6 again.
~~~

With **idempotent upserts** and a proper version guard at the target, the second attempt leaves the result unchanged. Conversely, if snapshot rows trigger `incrementTotal()` or `sendEmail()`, replays cause duplicate side effects.

**Snapshots should reconstruct state, never accidentally fire side effects just because a record is read for the first time.**

### 10.4. Checkpoint Chunks After Durable Target Application

Do not do:

~~~text
Mark chunk COMPLETE.
Then write its rows to target.
~~~

If a crash occurs between the two steps, the connector thinks the chunk is done while the target is missing data.

Safer for at-least-once semantics:

~~~text
Write snapshot rows idempotently.
Confirm target persistence at required level.
Mark chunk COMPLETE.
~~~

If a crash happens after writing and before marking, the chunk replays; idempotency handles the duplicates. If source+target+checkpoint share a supported transaction, you can use it to shrink the duplicate window, but never assume they share a transaction by default.

### 10.5. In-Progress Chunks and Partial Checkpoints

If a chunk holds 50,000 rows and checkpoints save `lastKey` every 5,000 rows, ensure `lastKey` only **advances past rows already durable at the target**. Otherwise, a restart can skip a slice.

### 10.6. Chunks and Schema Changes

One chunk might read under schema v3 and the next under v4. If transforms rely on a schema registry/canonical target fields, checkpoints must record the needed source schema/version for replay; do not parse older raw JSON with newer code assumptions and silently drop fields.

## 11. Low/High Watermarks and the Collision Window

An incremental snapshot can use a **watermark window** per chunk or key range.

Suppose snapshot chunk R = orders `O100–O199`:

~~~text
Time          CDC stream                Snapshot scanner
----          ----------                ----------------
t0            low watermark L recorded
t1            update O120 -> v6         reads O100...O140
t2            delete O135              reads O141...O199
t3            update O190 -> v4
t4            high watermark H recorded
t5            reconcile snapshot rows with (L,H] changes
~~~

Events in `(L,H]` are **collision candidates** with snapshot rows. If the connector reads a snapshot value for O120 at a different time than the CDC update, a **winner rule** must be defined by commit metadata/algorithm.

### 11.1. Never Just Use “Last Timestamp Wins”

If the source is multi-sharded with clock skew, a CDC event with a larger wall-clock timestamp is not necessarily a causal descendant of the snapshot value.

A proper watermark is a **source-protocol barrier** identifying which changes fall inside the window; deciding between a snapshot row and a CDC event must rely on **snapshot isolation guarantees, per-key versions, or commit ordering**.

### 11.2. A Conceptual Collision Rule

In an algorithm where CDC changes inside the window carry full **row-level after-images and delete markers**, the connector can:

1. Read snapshot rows for chunk R.
2. Buffer CDC changes for keys in R within the watermark window.
3. For any key modified in the window, **suppress the stale snapshot row**; let the appropriate CDC event establish state.
4. For keys with no collision, emit the snapshot row.
5. Advance chunk progress only after data safely passes apply/checkpoint.

This is an illustrative principle. If CDC carries only deltas without full after-images, or if the snapshot scan can observe changes after the high watermark, a different algorithm or stronger source guarantees are required. Do not blindly apply step 3 to every engine and claim it is proven correct.

### 11.3. Where Does the Low Watermark Come From?

Some systems allow writing/reading markers in the **same ordered change stream**. Others only expose per-shard stream positions, requiring a **set of positions** and lineage tracking. Some engines support transactionally consistent read snapshots paired with a simultaneously issued position.

**A marker written to a separate queue does not automatically act as a barrier for the database log.** If the marker is not ordered relative to the source mutations being guarded, it does not eliminate the race.

### 11.4. The High Watermark Must Follow the Scan in Supported Ordering

If the connector emits the high watermark before finishing the chunk scan, or if the high position has no relationship to source ordering, mutations in the scan window can be misclassified.

### 11.5. One High Watermark Does Not Automatically Represent the Whole Cluster

If shards have independent streams:

~~~text
Shard A: low_A ... high_A
Shard B: low_B ... high_B
~~~

Using `high=A:500` to declare shard B finished scanning is wrong. The snapshot coordinator must determine cutover **per stream/partition**, or use a product-supported global protocol.

## 12. Do Not Synthesize Fake Business Events from Snapshots

A snapshot describes **existing state**, not necessarily the history of **why** that state came to be.

For example, an Order is currently `SHIPPED`:

~~~json
{
  "orderId": "O101",
  "status": "SHIPPED",
  "version": 11
}
~~~

The snapshot does not prove:

- Whether payment was captured once or multiple times.
- Whether the shipment was created by a user or back-office staff.
- Whether inventory needs to be reserved again.
- When `OrderCreated`, `OrderPaid`, or `OrderShipped` events were originally emitted.

### 12.1. Distinguish Two Types of Downstream Consumers

**State projection bootstrap:**

~~~text
SNAPSHOT_ROW(Order O101=SHIPPED) -> UPSERT search document.
~~~

This is an appropriate use case for snapshots.

**Business event handler:**

~~~text
OrderPaid event -> capture payment / send receipt.
~~~

Never convert a snapshot row `status=PAID` into an `OrderPaid` business event and send a receipt/capture payment as if it were a new mutation. Use a **distinct event/record type**:

~~~json
{
  "recordKind": "SNAPSHOT",
  "aggregateId": "tenant-a/O101",
  "value": {"status": "SHIPPED"}
}
~~~

Consumers can use snapshots to **rebuild state** without executing non-idempotent side effects of historical events.

### 12.2. Rehydration vs. Replay

**Rehydration**: Setting target state to the committed value as of a defined milestone.

**Event replay**: Re-running stored mutation/event sequences to compute state. Replay requires preserving ordering, deduplication, and historical logic/schema compatibility.

An initial snapshot **does not replace event history** if downstream consumers need deltas/events over time.

## 13. Deletes, Tombstones, and Preventing Record Resurrection

In full-state replication, deletion is not “row absent from a page” as sufficient proof to delete from the target.

### 13.1. Why Not Seeing a Row Does Not Prove Deletion

An inconsistent scan can miss a record due to:

- Shifting partition/page boundaries.
- Read timeouts and failed retries.
- Incorrect filters.
- Differing TTL/visibility rules.
- Shard splits/rebalances.

Never run `DELETE target where key not seen in scan` until **complete snapshot coverage is proven** and deletion/sync policies allow it.

### 13.2. Delete Events with Source Ordering

~~~json
{
  "recordKind": "CDC_DELETE",
  "sourceKey": "tenant-a/O101",
  "sourceVersion": 12,
  "sourcePartition": "shard-3",
  "sourcePosition": "opaque-position",
  "deletedAt": "2026-11-14T09:12:00Z"
}
~~~

If the target has already applied delete v12, a late-arriving snapshot for O101 v11 must be **rejected**.

### 13.3. Physical Deletion at the Target Can Lose Metadata

If the target simply deletes the document:

~~~text
DELETE O101
~~~

without keeping any `lastAppliedVersion`/tombstone, a retried snapshot v11 can upsert O101 back into existence.

One approach:

~~~json
{
  "key": "tenant-a/O101",
  "lastAppliedSourceVersion": 12,
  "deleted": true,
  "payload": null
}
~~~

Target queries can hide tombstones; physical cleanup happens only when you are sure no old data/CDC replay will be accepted without passing an equivalent guard.

### 13.4. Deletes with Unreliable Version Numbers

If the source lacks a monotonically increasing per-key version, do not fabricate `deletedAt` from a client clock and treat it as a fencing token. You need:

- A source commit position with sufficient per-key ordering.
- An appropriate snapshot barrier/consistency guarantee.
- A dedicated key generation/identity.
- A tombstone stream with a clear lifecycle/retention policy.

### 13.5. Recreating the Same Primary Key

~~~text
O101 version 10 -> DELETE version 11
O101 recreated as "new order" version 1
~~~

If the business allows key reuse and version resets, a `max(sourceVersion)` rule will **permanently drop the new record**. You need **generation/epoch + version**, disallowing key reuse, or an ordered source mutation sequence spanning delete and recreate.

### 13.6. TTL and CDC

A TTL expiration may or may not emit a delete event depending on engine and stream mode. Physical removal is typically **asynchronous**, and the event may differ from a user-initiated delete. A snapshot+CDC design must account for:

- Can a record still be scanned after logical expiry?
- Do TTL deletes appear in the change feed?
- Can the event arrive late?
- How does retention/tombstone compaction affect recovery?

Do not treat TTL as an absolute substitute for a delivered delete event.

## 14. Source Version, CDC Position, and Target Version Guards

A target upsert may carry:

~~~json
{
  "targetKey": "tenant-a/O101",
  "value": {"status": "PAID"},
  "sourceGeneration": 3,
  "sourceVersion": 8,
  "sourcePartition": "shard-1",
  "sourcePosition": "log-offset-opaque",
  "lastApplyKind": "CDC_UPSERT"
}
~~~

Distinguish:

- `sourceGeneration`: Identifies the creation/authority epoch if keys can reset versions.
- `sourceVersion`: When issued monotonically **per key** by the source, used to reject stale records.
- `sourcePosition`: Used for **resume/checkpointing**, possibly ordered only per partition/log.
- `eventId`: Used for **logical event deduplication**, even when the same record undergoes multiple mutations.

### 14.1. Conditions for Applying the Version Guard

~~~text
if incoming.generation < current.generation:
    reject
else if incoming.generation == current.generation
     and incoming.sourceVersion < current.sourceVersion:
    reject
else:
    apply according to operation semantics
~~~

This is a model. The `sourceVersion == current.sourceVersion` case must be defined:

- Same event/payload → duplicate no-op.
- Same version but different payload → conflict/integrity problem.
- Multiple events in one transaction sharing a version → requires `eventOrdinal` or distinct identity.

### 14.2. Guards Must Be Enforced at Target Commit

Wrong:

~~~text
Worker A reads target v7.
Worker B writes target v9.
Worker A writes snapshot v8 unconditionally.
~~~

Even if Worker A checked `v8 > v7` locally, the outcome is still wrong because the target changed between the check and the write.

For a target database, you need a **conditional update/CAS/transaction** or a single serialized applier per key within an acceptable fault model. A Java `if` before a network write is not enough.

### 14.3. For Search Indexes That Are Not NoSQL Sources

Elasticsearch/OpenSearch offer version / external version / seqNo-primaryTerm controls depending on API/version. When using one as a target, carefully read its supported versioning mechanism, delete behavior, and version conflict handling; never assume every document delete preserves tombstones/versions forever.

### 14.4. Multi-Writer Conflicts Cannot Be Solved with a Scalar Version

If regions A and B independently issue `version=10` for two concurrent writes, a `max(version)` rule cannot distinguish them. You need an authoritative commit order, vector/causal metadata, CRDTs, or domain conflict resolution depending on the architecture.

## 15. Ordering Across Multiple Partitions and Transactions

A CDC connector may read streams:

~~~text
Shard A: A1 -> A2 -> A3
Shard B: B1 -> B2 -> B3
~~~

In most designs, we know **ordering within each shard**, but there is no total order between A2 and B2 without another protocol.

### 15.1. What Guarantee Usually Suffices for Read Models?

If each Order lives in a single shard/authority and events for the **same Order** flow through one ordered path, **per-key order** may suffice. Different Orders can be applied in parallel.

### 15.2. When a Transaction Modifies Multiple Keys

Suppose transaction T updates:

~~~text
Order O101 -> PAID
Payment P55 -> CAPTURED
~~~

If a downstream dashboard requires seeing both changes **atomically**, the connector/target must know:

- Transaction boundary/ID.
- Set of changes belonging to T.
- Commit marker or equivalent.
- Target transaction scope or how to publish a consistent materialized snapshot.

If the target applies each event asynchronously, it may temporarily show O101 as PAID while P55 is not yet CAPTURED, even though the source committed both together. That may be acceptable for an eventual read model, but **must not be called atomic visibility**.

### 15.3. Cross-Collection Snapshots

Scanning `orders` and then scanning `payments` 30 minutes later does not produce a consistent snapshot across both collections unless supported by snapshot isolation/transaction boundaries. If the read model requires accurate joins, use a shared cut or eventual compensation/reconciliation.

### 15.4. Multi-Region Active-Active

Two regions may accept concurrent writes during a partition. CDC from the two regions does not automatically produce accurate conflict resolution:

~~~text
Region A: Order O101 = CANCELLED
Region B: Order O101 = CONFIRMED
~~~

Designers must define **authority/convergence rules** before feeding changes into a target. Timestamps or arrival order do not guarantee business invariants on their own.

### 15.5. Shard Splits and Merges

In some streaming services, shard A splits into A1/A2. Consumers must not merely keep the old offset and ignore child shards. Track **shard lineage, parent completion, resharding semantics, sequences/leases/checkpoints** per source.

## 16. Checkpointing So Crashes Do Not Drop Applies

A CDC consumer typically performs:

~~~text
1. Read event at source position P.
2. Apply event to target.
3. Persist checkpoint = P.
~~~

The hazard is **checkpoints advancing ahead of durably persisted target data**.

### 16.1. Wrong: Checkpoint Before Apply

~~~text
Read E18 at P18.
Persist checkpoint P18.
Crash before applying E18.
Restart after P18.
E18 is skipped.
~~~

This causes **data loss at the target** even though the source log lost nothing.

### 16.2. Safe At-Least-Once: Apply Then Checkpoint

~~~text
Read E18 at P18.
Apply E18 idempotently; confirm durable target write.
Crash before checkpoint P18.
Restart and re-read E18.
Duplicate E18 is ignored/merged safely.
~~~

### 16.3. Same Target Transaction When Possible

If the target supports transactions spanning **target state + consumer checkpoint/dedup marker**, you can commit:

~~~text
BEGIN target transaction
  apply mutation E18
  record lastAppliedSourcePosition=P18
COMMIT
~~~

This prevents the checkpoint from advancing ahead of target data within that atomic scope. However, it does not place the source stream, target, and broker inside a single distributed transaction.

### 16.4. Checkpoints Across Multiple Sources

If CDC has four shards:

~~~json
{
  "positions": {
    "shard-A": "opaque-A-101",
    "shard-B": "opaque-B-985",
    "shard-C": "opaque-C-220",
    "shard-D": "opaque-D-77"
  }
}
~~~

Treat the checkpoint as a **vector of progress per stream scope**. Never use `max(P)` to assume the whole cluster has caught up when P values belong to different domains.

### 16.5. Separate Snapshot Progress and CDC Progress

A bootstrap checkpoint might contain:

~~~yaml
bootstrapRunId: "bootstrap-2026-11-14-01"
phase: "SNAPSHOTTING"
sourceSnapshotBoundary: "opaque-consistent-boundary"
completedChunks:
  - "range-000"
  - "range-001"
inProgressChunk: "range-002"
streamProgress:
  shard-a: "opaque-position-a"
  shard-b: "opaque-position-b"
targetApplyCheckpoint:
  shard-a: "opaque-position-a-applied"
schemaVersion: 4
~~~

If a read-ahead stream is buffering, the **stream read position** and the **last durably applied position** are not necessarily identical. Resume only from a position whose preceding events are safely stored in the buffer or target.

### 16.6. Checkpoint Generations to Defend Against Zombie Workers

Two connector instances might both believe they are owners after a failover/lease expiry. If they write to checkpoints differently, the stale writer can regress checkpoints or publish out-of-order events.

Use consumer-group partition assignment/leases/fencing or conditional checkpoint updates keyed by **generation/epoch**, matching the coordinator's contract.

## 17. State Machine of a Bootstrap Run

Do not rely on a single boolean `snapshotDone` and immediately start streaming. An explicit state machine makes recovery possible:

~~~mermaid
flowchart TD
    A["NEW"] --> B["CAPTURING_CHANGE_POSITION"]
    B --> C["SNAPSHOTTING"]
    C --> D["SNAPSHOT_APPLY_COMPLETE"]
    D --> E["STREAM_CATCHING_UP"]
    E --> F["STREAMING"]
    C --> G["PAUSED / RECOVERABLE"]
    E --> G
    F --> G
    G --> C
    G --> E
    G --> F
    G --> H["REBOOTSTRAP_REQUIRED"]
    H --> A
~~~

### 17.1. Meaning of Each Phase

| Phase | Guarantees / work in progress | Transition condition |
| --- | --- | --- |
| `NEW` | Source boundary not yet established | Permissions to read snapshot and log verified |
| `CAPTURING_CHANGE_POSITION` | Preparing resume positions / subscriptions | Positions durably persisted with coverage |
| `SNAPSHOTTING` | Scanning chunks, applying state or buffering | All chunks durably applied/finalized |
| `SNAPSHOT_APPLY_COMPLETE` | Target holds snapshot with clear scope | Apply stream from appropriate boundary |
| `STREAM_CATCHING_UP` | Replaying backlog accumulated during snapshot | Stream caught up near live with zero gaps |
| `STREAMING` | Consuming CDC continuously | Checkpoints advance steadily, no missing positions |
| `PAUSED/RECOVERABLE` | Stopped, but logs/checkpoints intact | Resume from durable progress |
| `REBOOTSTRAP_REQUIRED` | Cannot resume position due to retention/corruption | Pick new boundary and start fresh bootstrap |

### 17.2. Never Transition to STREAMING Without Checking the Backlog

The snapshot scanner reporting `done` does not prove the CDC reader has emitted every change that occurred during the scan. You need an appropriate **catch-up checkpoint/watermark** and a no-gap invariant.

### 17.3. Rebootstrap Does Not Mean Deleting Every Target Immediately

If the target serves live traffic, deleting the index and rebuilding causes downtime. Instead:

1. Create a **shadow target/index** for the new bootstrap.
2. Load the snapshot, capture CDC, and catch up.
3. Verify completeness, lag, and consistency.
4. Switch the read alias/routing in a controlled step.
5. Clean up the old target per retention/rollback policy.

How aliases/indexes/traffic switch depends on the target engine. Only call it an “atomic swap” if the target natively supports that operation.

## 18. Java: Shared Record Model for Snapshot and CDC

A normalized record can preserve full provenance:

~~~java
import java.util.Map;

public enum RecordKind {
    SNAPSHOT_UPSERT,
    CDC_UPSERT,
    CDC_DELETE,
    SNAPSHOT_CHUNK_BARRIER
}

public record ReplicationRecord(
    RecordKind kind,
    String sourceId,
    String namespace,
    String sourceKey,
    String sourceGeneration,
    long sourceVersion,
    String sourcePartition,
    String sourcePosition,
    String eventId,
    int schemaVersion,
    Map<String, Object> value
) {}
~~~

**Limitations of this illustrative model:**

- `sourceVersion` here is a `long`, yet many engines **do not provide a scalar per-key version**. When unavailable, use another protocol-proven comparator/metadata.
- `sourcePosition` may be an opaque token/structured data; representing it as a string here is purely illustrative.
- `SNAPSHOT_CHUNK_BARRIER` is not a business mutation; it manages scan state.
- The record does not yet include transaction metadata, source timestamp uncertainty, namespace renames, or primary-key migrations.

### 18.1. Source Keys Must Be Stable

Do not use `updatedAt` or a mutable field as the primary identity of a replication record. If a business key changes, the connector may need to represent **delete old key + insert new key** or a key migration event.

### 18.2. Payloads Are Not Always Full Images

CDC may contain:

~~~json
{
  "operation": "update",
  "key": "tenant-a/O101",
  "changedFields": {"status": "PAID"},
  "removedFields": ["discountCode"]
}
~~~

If the target only stores `status`, a delta may suffice; if the target rebuilds a full document, you need **before/after images, race-protected read-after-write, or source-ordered delta merging**. Never assume every CDC event is full state.

### 18.3. Event IDs Must Be Stable Across Replays

A logical source mutation re-read after a restart should carry a compatible event identity/dedup key derived from source log identity/transaction/position/event ordinal per the contract.

Do not generate a new UUID on every consume attempt and hope the target can deduplicate.

## 19. Java: Target Apply with Versions and Tombstones

To prevent stale snapshot overwrites, an **atomic conditional mutation at the target** is required.

Illustrative interface pattern:

~~~java
public interface VersionedTargetStore {
    enum ApplyOutcome {
        APPLIED,
        DUPLICATE,
        STALE_IGNORED,
        CONFLICT
    }

    ApplyOutcome applyIfNewer(ReplicationRecord record);
}
~~~

Intended semantics:

~~~text
applyIfNewer(record):
    in one atomic target operation:
      read last accepted (generation, version, event identity)

      if record older:
         return STALE_IGNORED

      if same version and same event identity:
         return DUPLICATE

      if same version but payload/event semantics conflict:
         return CONFLICT

      if newer:
         if record kind CDC_DELETE:
            persist tombstone with version
         else:
            persist source payload and version
         return APPLIED
~~~

### 19.1. Do Not Use Java `synchronized` in Place of Target Transactions

Two different connector pods can apply the same key concurrently:

~~~text
Pod A checked target v6
Pod B committed target v8
Pod A writes target v7
~~~

A `synchronized` block inside Pod A does not protect Pod B. The condition must be **enforced at target commit**, or all writers must pass through a single-authority per-key ordering path with full fault recovery.

### 19.2. Deletes and Explicit Tombstones

If `CDC_DELETE` arrives at sourceVersion=9, the target must keep sufficient metadata to reject a snapshot upsert at sourceVersion=8. Hiding the record from queries differs from immediately erasing ordering metadata.

### 19.3. Multi-Region and Generations

Instead of just `long sourceVersion`, you may need a tuple:

~~~text
(sourceEpoch, sourceVersion, transactionOrdinal)
~~~

or an engine-defined version/commit position. Tuples may only be compared when the **protocol defines component ordering and scope**; never assign epochs from client clocks.

## 20. Java: CDC Loop with Post-Apply Checkpointing

Java pseudocode example:

~~~java
public final class ChangeStreamProcessor {
    private final SourceChangeReader reader;
    private final VersionedTargetStore target;
    private final CheckpointStore checkpoints;

    public ChangeStreamProcessor(
        SourceChangeReader reader,
        VersionedTargetStore target,
        CheckpointStore checkpoints
    ) {
        this.reader = reader;
        this.target = target;
        this.checkpoints = checkpoints;
    }

    public void runPartition(String partitionId) {
        String lastApplied = checkpoints.loadAppliedPosition(partitionId);
        reader.resume(partitionId, lastApplied);

        while (!Thread.currentThread().isInterrupted()) {
            ReplicationRecord event = reader.next(partitionId);
            if (event == null) {
                continue;
            }

            VersionedTargetStore.ApplyOutcome result =
                target.applyIfNewer(event);

            if (result ==
                VersionedTargetStore.ApplyOutcome.CONFLICT) {
                throw new IllegalStateException(
                    "Replication integrity conflict: " + event.eventId()
                );
            }

            // Only after target confirms durable apply/no-op.
            checkpoints.saveAppliedPositionConditionally(
                partitionId,
                event.sourcePosition()
            );
        }
    }
}
~~~

§SourceChangeReader§ and §CheckpointStore§ are assumed abstractions. §saveAppliedPositionConditionally§ must ensure **checkpoints do not advance incorrectly or regress** when multiple workers process concurrently, and must respect engine token ordering.

### 20.1. Do Not Mistake This for a Production Connector

The code lacks:

- Bounded queues/flow control.
- Lease/partition ownership.
- Schema change/catch-up barriers.
- Transaction grouping.
- Offset validation/resume error classification.
- Target-side idempotency marker transactions.
- Backoff/retries, error isolation, and DLQs.
- Graceful shutdown, metrics, and tracing.

This model illustrates the **apply → durable ack → checkpoint** sequence.

### 20.2. When Target Apply Returns DUPLICATE

You may still advance the checkpoint, **provided** the target already guarantees accurate state and the event is purely a replay. Do not re-apply business effects.

### 20.3. When Target Apply Returns STALE_IGNORED

Checkpointing the older event is permissible if the protocol confirms the target already holds a compatible newer version and **no deltas/business effects are missing**. If the event is a sequence-dependent delta, dropping it because of a lower version can be wrong.

### 20.4. When Apply Times Out

The target write may have committed while the response was lost. Do not advance the checkpoint when the outcome is unknown; retry using the stable event ID/conditional operation. If the target maintains version/idempotency markers, replay becomes a no-op.

### 20.5. Resuming After Restart

If the checkpoint is at P100 while the target already applied P101 before crashing prior to checkpointing, restart re-reads P101. The target guard returns DUPLICATE/STABLE; the checkpoint moves forward. This is why **at-least-once delivery + idempotent apply** is usually simpler and more reliable than expecting exactly-once transport across independent systems.

## 21. Java: Snapshot Scanner with Bounded Batches

Never load all rows into a List:

~~~java
List<Order> all = database.findAll(); // Danger on huge datasets
all.forEach(target::save);
~~~

A paginated scanner:

~~~java
public final class SnapshotLoader {
    private final SnapshotSource source;
    private final VersionedTargetStore target;
    private final BootstrapCheckpointStore checkpoints;

    public void loadChunk(String chunkId) {
        String cursor = checkpoints.lastCommittedCursor(chunkId);

        while (true) {
            SnapshotPage page = source.nextPage(chunkId, cursor, 500);

            for (ReplicationRecord row : page.rows()) {
                target.applyIfNewer(row); // idempotent, version-aware
            }

            // Record progress only after rows are durable in target.
            checkpoints.markCursorApplied(
                chunkId, page.nextCursor()
            );
            cursor = page.nextCursor();

            if (page.isLast()) {
                checkpoints.markChunkComplete(chunkId);
                break;
            }
        }
    }
}
~~~

§SnapshotSource§/§SnapshotPage§ are assumed interfaces. **Do not use this code if the source provides neither a consistent snapshot boundary nor a collision-resolution protocol**: pagination and a version guard alone cannot prove every row was seen when keys are inserted/deleted between pages.

### 21.1. Page Cursors Can Expire

Some paging state/continuation tokens are only valid for a limited duration or topology. If a restart encounters an expired cursor:

- Re-scan the chunk/range from a safe point.
- Use keyset pagination if permitted by the protocol.
- Start a new bootstrap if the consistent snapshot is no longer valid.
- Never silently skip a chunk just because a cursor expired.

### 21.2. Every Batch Must Bound Memory and Time

If each row averages 8 KiB, a page of 10,000 rows requires **80 MiB of raw payload** before Java object overhead, network buffers, and serialization. Batching should be governed by **bytes, elapsed time, and downstream capacity**, not row counts alone.

### 21.3. Cancellation

When a worker is canceled, a page may be partially applied. Checkpoints must reflect a **durably applied prefix** or be safely replayable via idempotency. Close cursors/sessions/connections cleanly so connector cancellation does not leak resources.

## 22. Incremental Snapshots on a Live Streaming System

A major advantage of incremental snapshots is **continuing CDC streaming** while capturing additional chunks without halting the entire connector.

Scenario:

~~~text
Connector has been streaming Orders since yesterday.
Today the team adds the Customers collection to the connector.
They cannot pause Orders streaming for 2 hours to scan Customers.
~~~

If the connector supports source-backed incremental snapshots:

1. Register the chunk/range to snapshot.
2. Establish watermark(s) for the chunk.
3. Scan the chunk while streaming continues.
4. Reconcile CDC collisions.
5. Finalize the chunk once durably applied.
6. Continue streaming without starving chunks of other datasets.

### 22.1. Incremental Snapshots Differ from Full Restarts

An incremental snapshot can be a **chunk-by-chunk scanning strategy interleaved with streaming**, which is not synonymous with scanning only “rows changed since last time” like an incremental backup. Exact terminology varies by product/connector.

### 22.2. Debezium as a Connector Algorithm Example

Several Debezium connectors support incremental snapshots using **watermarking/windowing** and source-specific signals/coordination. When studying or deploying, carefully check:

- Which connectors support it.
- How signals are triggered and snapshot modes work.
- The low/high watermark algorithm.
- Collision detection between snapshot records and streamed changes.
- Transaction/log position semantics.
- Resumption, schema changes, and limits.

Do not assume a mechanism designed for traditional database transaction logs applies verbatim to every NoSQL change feed or every Debezium connector.

### 22.3. Snapshot Rate and Streaming Need Separate Budgets

If snapshots monopolize source read capacity, live CDC backlogs grow. Configure:

~~~text
snapshotReadBudget = controlled
streamApplyPriority = higher when lag grows
maxConcurrentSnapshotChunks = bounded
memoryBufferLimit = bounded
~~~

Backpressure may slow the snapshot down, yet prevents exceeding stream retention.

## 23. What Data Does a Snapshot Contain? Filters, Transforms, and Consistency

A scanner might load only:

~~~text
WHERE tenantStatus = ACTIVE
~~~

If a tenant later flips from INACTIVE to ACTIVE, how does CDC ensure the target receives that tenant's full Order history/state?

### 23.1. Filtering Must Account for Lifecycle

A predicate true only at snapshot time can change later. If CDC filters differ from snapshot filters, the target can keep stale rows or miss records.

Example:

~~~text
Snapshot ignores INACTIVE tenant T1.
T1 becomes ACTIVE.
CDC only emits tenant metadata update, not all T1 orders.
~~~

The target is missing T1's Orders. You need per-tenant rebootstrap, dynamic inclusion semantics, or storing complete data in the target and filtering at read time.

### 23.2. Data Transformations Must Be Deterministic

If snapshot transformer v1 computes:

~~~text
totalText = formatCurrency(total)
~~~

while CDC transformer v2 computes under a different schema, identical source values produce inconsistent target values.

Version your transforms/schemas, define when full reindexing is required, and keep **upserts/deltas consistent**.

### 23.3. Never Reconstruct Event History Solely from State

If the source currently shows `balance=100`, the snapshot cannot tell which `+20, -10, +5` operations occurred earlier. A consumer needing a financial ledger must read an **event/transaction ledger** or separate authoritative source—not take a balance snapshot plus CDC deltas starting from “now” and pretend the history is complete.

### 23.4. Target and Source Schemas Can Evolve Independently

When adding a `couponCode` field, handle:

- Existing snapshot rows lacking the field.
- CDC updates with or without before/after images.
- Null vs. absent vs. field deletion.
- Schema evolution within retained logs.
- Reconciliation/backfilling of older records.

Do not equate `null` with “field absent” if the domain distinguishes them.

## 24. Retention: Keeping Change Logs Long Enough for Bootstrap and Recovery

A CDC stream has a **retention window**. If the connector stays stopped longer than the window, it may be unable to resume from its saved position.

### 24.1. A Time-Budget Formula

Suppose:

~~~text
Expected snapshot duration          = 6 hours
Possible outage during snapshot     = 2 hours
Catch-up and processing recovery    = 1 hour
Operational safety margin           = 3 hours
~~~

If the log only retains 4 hours, it is clearly insufficient for **waiting until the snapshot finishes before reading the log from the initial cut**. A rough budget:

\[
R_{\min} > T_{\text{snapshot}} +
T_{\text{outage}} + T_{\text{catchup}} + T_{\text{margin}}
\]

For this example:

\[
R_{\min} > 6+2+1+3=12\text{ hours}
\]

This is a **conservative** time bound for one specific design. If the connector durably spools the stream in parallel, source retention requirements differ; in that case, size the **durable buffer** and recovery time separately.

### 24.2. Log Volume in Bytes/s

If the source emits 10,000 mutations/s and each change record averages 1 KiB:

\[
10\,000\times1024 = 10\,240\,000\text{ bytes/s}
\]

Over 12 hours:

\[
10\,240\,000\times12\times3600
=442\,368\,000\,000\text{ bytes}
\]

Roughly **442 GB of raw change payload** (decimal), before accounting for replication, headers, compression, indexes, and storage overhead.

### 24.3. Retention Is a Constraint, Not a Throughput Rate

A stream with 24-hour retention where live CDC consumption runs at only 80% of the producer rate will **accumulate lag until it exceeds retention**. Measure **source mutations/s, consumer applied/s, backlog bytes, and oldest unprocessed age**.

### 24.4. When Resume Tokens Expire

Never do:

~~~text
Resume fails -> subscribe NOW -> continue.
~~~

That creates an unannounced gap. Instead:

- Mark bootstrap/replication **DEGRADED or REBOOTSTRAP_REQUIRED**.
- Stop claiming the target is complete.
- Establish a new consistent snapshot/cutover or run a proven reconciliation.
- Use a shadow target/alias if zero downtime is required.
- Record the cause and the scope of data requiring repair.

### 24.5. Log Cleanup and Compaction

A key-compacted log can preserve final state without preserving **every mutation/delta**. If downstream needs to replay full event history, key compaction is insufficient by default. Conversely, if only latest state is needed, a compacted changelog can help provided delete/tombstone and replay semantics are properly designed.

## 25. MongoDB: Collection Snapshots and Change Streams

MongoDB is a clear example of a document store offering **change streams** for supported deployments, often combined with collection reads to bootstrap downstream systems.

### 25.1. Do Not Equate `find()` with a Snapshot at a Stream Position

~~~javascript
const docs = db.collection("orders").find({});
// scan all docs ...
~~~

A cursor scanning pages across a collection undergoing writes **must not be assumed to capture the entire collection at a single log point**. Understand read concerns, snapshot sessions/transactions, cursor lifetimes, and the exact consistent-read scope supported by your MongoDB/driver version and topology.

### 25.2. Change Streams with Resume Tokens

Conceptual JavaScript:

~~~javascript
const stream = db.collection("orders").watch([], {
  fullDocument: "updateLookup"
});

for await (const change of stream) {
  // change._id is a resume token. Persist safely as opaque data.
  // Handle insert/update/replace/delete/invalidate operations.
  // Apply to target, then checkpoint.
}
~~~

This is an **illustrative stream-reading snippet**, not a complete bootstrap algorithm. In production:

- Persist the resume token **intact**, not merely a timestamp.
- Read docs distinguishing `resumeAfter`, `startAfter`, and `startAtOperationTime` and their supported cases.
- Account for oplog/stream retention, failovers, and collection drop/rename/invalidate behavior.
- Checkpoint after target application per driver semantics.
- Define how the snapshot scan and stream bridge **without gaps**.

### 25.3. `updateLookup` Can Be Misleading

Looking up the full document at change-stream processing time **does not always equal the exact post-image of a historical mutation** if the document changed again before the lookup, depending on API/semantics.

Example:

~~~text
Event E8: status=PAID
Event E9: status=SHIPPED
Connector processes E8 later and looks up latest document.
Result may reflect SHIPPED instead of the historical E8 state.
~~~

When exact before/after images are needed, inspect your version and configuration's **change stream pre-/post-images** features and image retention, instead of assuming a `fullDocument` lookup always reproduces transaction state at E8.

### 25.4. Snapshot Transactions and Resource Cost

A long-running snapshot transaction can hit time limits, MVCC history pressure, and transaction conflicts. Never open a multi-hour transaction just to hold a consistent view without verifying engine support. For large datasets, use a snapshot-aware/incremental connector or a backup/snapshot source with a **joinable CDC position**.

### 25.5. Sharded Clusters

MongoDB sharded changes span multiple shards/routers, and change streams have specific ordering/resume semantics. Never take a client `updatedAt` or manually tail individual shard oplogs and call it a consistent global cut. Use supported source APIs/connectors with appropriate guarantees and test shard migration behavior.

### 25.6. Deletes and Targets

Change stream deletes typically provide keys/metadata per API, but **must not be assumed to carry the full document payload** unless modes/features enable it. Targets need record keys and tombstone/version/ordering policies.

### 25.7. Minimal Runbook for MongoDB

~~~text
Driver + server version?
Replica set or sharded deployment supported for streams?
Snapshot/read concern and boundary?
Which stream resume mode/token?
How long can oplog retain the initial token?
Pre/post images configured and retained?
How are updateLookup races handled?
How are invalidate events and resharding handled?
How are target apply + checkpoint made recoverable?
~~~

## 26. DynamoDB: Scan Alone Does Not Create a Consistent Snapshot + Streams

DynamoDB provides **Scan** to list items and **DynamoDB Streams** to read change records on stream-enabled tables. Combining the two APIs does not automatically produce a consistent snapshot.

### 26.1. What Does Strongly Consistent Scan Mean?

A Scan with strong read consistency (where supported) still **does not provide snapshot isolation across the entire Scan**. Items are read at different times as the scan progresses.

Therefore:

~~~text
Scan with ConsistentRead=true
then subscribe to stream LATEST
~~~

is not a proven gap-free bootstrap.

### 26.2. TRIM_HORIZON and LATEST

The Streams API supports starting positions per shard such as:

- `TRIM_HORIZON`: From the oldest record still retained in the shard per API semantics.
- `LATEST`: Near the newest records at the moment the iterator is created.
- `AT_SEQUENCE_NUMBER`/`AFTER_SEQUENCE_NUMBER`: At/after an appropriate sequence.

Choosing `LATEST` **after** the Scan finishes risks missing mutations during the scan. Choosing `TRIM_HORIZON` creates overlap, yet you still must handle snapshot items drifting over time and stream retention limits.

### 26.3. Retention and Bootstrap Duration

DynamoDB Streams has a finite change-record retention window (typically 24 hours). For large tables, a Scan approaching or exceeding that window requires parallel stream consumption/spooling or an alternative design.

Check your service documentation to confirm the window, expired iterator/sequence behavior, and stream consumer throughput limits.

### 26.4. StreamViewType Determines Event Contents

Depending on stream view configuration:

- Keys only.
- New image.
- Old image.
- New and old images.

If the source emits keys only, a target needing full latest state must **re-read the item**, inviting lookup races and extra read capacity usage. If it emits after images, ordering/dedup and payload/schema policies are still required.

### 26.5. Parallel Scan and Stream Shard Ordering

Parallel Scans speed up bootstrap but give neither a global scan order nor a global snapshot cut. DynamoDB Streams partitions into shards; sequence numbers are scoped and have shard lineage. Consumers must track **parent/child shards**, checkpoint per shard, and protect per-item ordering per contract.

### 26.6. Multi-Region Global Tables

One region's change feed does not automatically establish a global transaction order for concurrent writers across regions. If the target expects a single converged state, understand Global Tables conflict policies and write authority.

### 26.7. TTL Deletes

TTL deletions can be recorded in streams per service/region behavior with metadata identifying service deletions where applicable. Do not assume TTL deletes at the exact configured second or that every replica/region emits an identical delete record.

### 26.8. Safer Implementation Approach

If using DynamoDB Scan + Streams for bootstrap:

1. Pick a connector/protocol with explicitly defined **overlap, dedup, and merge semantics**.
2. Ensure stream consumption/spooling starts before the scan can create gaps.
3. Use per-item versions/conditional writes if the domain permits, or a watermark collision protocol.
4. Maintain separate checkpoints for scan segments and stream shards.
5. Account for stream retention and resharding.
6. Without the needed source guarantees, design **reconciliation or rebootstrap** instead of claiming a strongly consistent mirror.

## 27. Azure Cosmos DB for NoSQL: Change Feed and Data Modes

Azure Cosmos DB exposes a change feed for container data with modes and guarantees dependent on product/version.

### 27.1. Distinguish Feed Modes

Some modes optimize for the **latest version** of items; other capabilities support **all versions and deletes** subject to specific service requirements/limits.

If reading only a latest-version feed:

- Do not assume every intermediate update remains in the stream.
- Verify the mode's delete behavior.
- Do not use that feed as a **complete audit log** unless guaranteed by contract.

If every mutation/delete is needed to restore state/history, choose the mode with matching semantics and verify retention/permission/region constraints in the docs.

### 27.2. Continuation Tokens and Ranges

Change feed processors use continuation/checkpoint tokens to resume. Tokens may be scoped to feed ranges/partition behavior and are **opaque** to the application.

### 27.3. Container-Wide Snapshots

A query scanning items does not necessarily deliver a transactionally consistent container-wide snapshot during ongoing writes. Review consistency levels, session tokens, transactional batch scope, and change feed start positions.

### 27.4. Logical Partitions and Transactions

A transactional batch within the same logical partition has its own atomicity; this does not create a global transaction across all partitions in an initial snapshot. When a cross-partition consistent cut is needed, define another mechanism or accept eventual-state replay with reconciliation.

### 27.5. Partition Splits/Merges and Processor Leases

When partition topology changes, the processor must track feed ranges/leases/checkpoints per SDK/service. Do not assume an old range's continuation token works forever for all new ranges.

### 27.6. A Checklist for Cosmos DB

~~~text
Change feed mode and delete support?
Consistency level and session tokens?
Start position/continuation-token contract?
Transaction scope per logical partition?
Retention limitations for required mode?
Partition split/lease checkpoint behavior?
How is initial query reconciled with feed?
Are full item images or deltas available?
~~~

## 28. Cassandra/ScyllaDB: Table Scans and CDC Do Not Yield a Global Snapshot

In wide-column NoSQL stores, initial loads can scan data by **token ranges** while CDC/tombstones represent changes per the product's protocol.

### 28.1. Token-Range Scans

A scanner can divide ranges:

~~~text
Token range R1 -> worker A
Token range R2 -> worker B
Token range R3 -> worker C
~~~

However, token order is neither business-key order nor transaction commit order. Adding nodes/rebalancing affects ownership/range distribution. Plan snapshots/chunks independently of current topology or reconcile when topology changes.

### 28.2. Regular Reads Can Observe Different Replicas

Read consistency levels govern quorum/replica behavior, yet a series of queries does not create **table-wide snapshot isolation**. Never assume `QUORUM` means the entire scan reflects a single point in time.

### 28.3. CDC Mechanisms and Operational Constraints

Cassandra/ScyllaDB have different CDC mechanisms/configurations across versions. Review:

- CDC log production/retention/disk space management.
- Log segmentation/ordering.
- Replica ownership and node failures.
- Supported backfill/snapshot tools.
- Tombstones/deletes/TTL behavior.
- Presence/absence of valid source versions to block stale upserts.

If the CDC log fills up or connectors stay offline too long, the source itself can be impacted per configuration—not just downstream lag.

### 28.4. LWT Does Not Replace a Global Snapshot

Lightweight transactions/CAS on one row/partition have their own scope. They do not give a multi-partition table scan a shared consistent cut.

### 28.5. Do Not Misapply R+W>N Assumptions

Quorum overlap supports specific read/write properties under the protocol, yet **does not automatically provide a global commit position or transactional snapshot**. A concrete bootstrap/CDC protocol is required.

## 29. Debezium and Kafka Connect: The Connector Is Part of the Protocol

In practice, many projects do not read raw WAL/streams themselves, using **Debezium, Kafka Connect, cloud CDC services, or vendor connectors** instead. A good connector implements many details applications easily miss:

- Snapshot modes.
- Source offset management.
- Transaction metadata.
- Schema history.
- Event keying.
- Incremental snapshots and watermarking where supported.
- Error/retry behavior.

### 29.1. Snapshot Markers and Stream Markers

Some connectors emit snapshot records carrying metadata like `snapshot=true`/`last` or equivalent, followed by stream changes. Targets must recognize that **snapshot records differ from live mutations** so business side effects like emails/payments are not triggered.

### 29.2. Kafka Offsets Track Consumer Progress, Not Source Commit Boundaries

Connectors can write events to a Kafka topic. There are at least two position types:

~~~text
Database source position:
  WAL LSN / oplog resume token / stream sequence

Kafka topic position:
  (topic, partition, offset)
~~~

A Kafka offset **is not an LSN**. Connectors must persist offset mappings/state properly so restarts neither drop records nor replay uncontrollably.

### 29.3. Partitions and Ordering

If a topic uses `key=aggregateId`, events for the same aggregate generally route to one partition per broker partitioner policy. However, this **cannot fix** cases where the connector published events out of order or the source lacks per-key total order.

### 29.4. Connector Defaults Change Across Versions

When upgrading a connector, inspect:

- Default snapshot mode and signal semantics.
- Kafka Connect offset storage.
- Topic naming/partitioning.
- Schema history/DDL handling.
- Delete tombstone events.
- Stream resume behavior.

Do not assume a MySQL/PostgreSQL recipe transfers verbatim to MongoDB/DynamoDB/Cosmos because **source contracts differ**.

## 30. Consistency SLO: What Does “Caught Up” Mean?

A connector reporting `STREAMING` while the target lags 30 minutes behind fails near-real-time requirements.

Define at least:

**Snapshot completeness**

> 100% of chunks in the defined scope have been durably scanned/finalized; zero unresolved gaps exist.

**Stream catch-up**

> The last **applied and durable** CDC source position stays within an acceptable lag threshold relative to source progress measured in the same scope.

**State correctness**

> For sampled keys, once the source quiesces or using a consistent read boundary, the target holds identical state, including deletes.

**End-to-end latency**

> Time from source commit of a mutation until the read model serves the corresponding state meets the p95/p99 SLO.

### 30.1. An Example SLO

~~~yaml
bootstrap:
  targetCompletionHours: 8
  noUndetectedGaps: true

streaming:
  p95CommitToVisibleSeconds: 5
  p99CommitToVisibleSeconds: 30
  maximumSustainedLagMinutes: 2

recoverability:
  resumeFromCheckpoint: required
  rebootstrapOnExpiredSourcePosition: required
  tombstoneProtection: required
~~~

This is an **SLO template** for discussion, not a universal product guarantee.

### 30.2. Do Not Use Client Wall Clocks to Measure All Lag

An event from a node whose clock is 10 minutes fast yields negative or wildly skewed `now - event.createdAt`. Prefer **source commit timestamps with known uncertainty/semantics**, monotonic broker/connector durations, and progress watermarks; account for clock skew in metrics.

### 30.3. Per-Shard Lag

If 9 of 10 shards are caught up while shard 10 lags 3 hours, the average can look healthy. Use **per-shard max/percentiles or oldest unprocessed event age** to catch a stuck partition.

### 30.4. “Exactly Once” Must Specify Scope

A connector may advertise exactly-once within **Kafka transaction/offset handling** scope, yet cannot make a NoSQL source and a target search index commit in a single shared transaction.

End-to-end requires defining:

~~~text
At-least-once delivery from source to connector.
Idempotent state mutation at target.
Atomic checkpoint with target state when possible.
Explicit recovery/rebuild when source position expires.
~~~

Do not count a record delivered once and treat that as proof of target state accuracy.

## 31. Operational Monitoring: Which Metrics Are Needed?

### 31.1. Snapshot Phase

| Metric | Meaning |
| --- | --- |
| `snapshot_chunks_total` | Total chunks defined for the run |
| `snapshot_chunks_completed` | Chunks durably written + finalized |
| `snapshot_chunks_in_progress` | Chunks currently scanning |
| `snapshot_rows_read_total` | Rows read by scanner |
| `snapshot_rows_applied_total` | Rows accepted by target |
| `snapshot_rows_skipped_stale_total` | Snapshot rows skipped by version guard as stale |
| `snapshot_retry_count` | Chunk/page retries |
| `snapshot_read_bytes_total` | Payload bytes read |
| `snapshot_apply_bytes_total` | Payload bytes written to target |
| `snapshot_page_latency_ms` | Page read latency |
| `snapshot_chunk_duration_ms` | Chunk processing duration |
| `snapshot_chunk_size_bytes` | Chunk size |
| `snapshot_estimated_remaining_seconds` | Estimated ETA, subject to error |

### 31.2. CDC Phase

| Metric | Meaning |
| --- | --- |
| `cdc_records_read_total` | Change records read |
| `cdc_records_applied_total` | Changes accepted by target |
| `cdc_records_duplicate_total` | Replays/deduplicated records |
| `cdc_records_stale_ignored_total` | Older events ignored |
| `cdc_records_deleted_total` | Deletes/tombstones applied |
| `cdc_records_conflicted_total` | Same version with payload/integrity mismatch |
| `cdc_buffer_bytes` | Changes buffered waiting to apply |
| `cdc_oldest_unapplied_age_seconds` | Age of oldest unapplied event |
| `cdc_position_gap_total` | Position/retention/sequence errors |
| `cdc_resume_failures_total` | Resume token/iterator failures |
| `cdc_checkpoint_lag_seconds` | Checkpoint behind source high-water |
| `cdc_apply_latency_ms` | Target apply latency |
| `cdc_backpressure_rejections_total` | Reads throttled due to full buffer |
| `cdc_shard_assignment_changes_total` | Rebalances/lease moves |

### 31.3. Correctness/Quality Metrics

- Number of mismatched keys between source and target at **consistent sample boundaries**.
- Number of tombstones at target and stale upserts blocked after deletes.
- Row count deltas per chunk/partition, when meaningful under filters/TTL.
- Number of source-committed events lacking a target apply position past the SLO threshold.
- Number of rebootstraps caused by retention expiry.
- Number of times a chunk marked complete was later found missing target rows.
- Number of partially applied transaction groups (if target promises atomic projections).

### 31.4. Cardinality and PII

Do not add metric labels for individual `orderId` or `eventId` values when there are tens of millions. Specific IDs belong in traces/logs or a restricted-access reconciliation store. Metric labels should cover source, partition bucket, phase, error class, and operation type.

## 32. Load and Backpressure: Snapshots Must Not Kill Live Streams

A connector has two load sources:

~~~text
Snapshot:
  bulk scans -> source read IO, network, target writes

CDC:
  live mutations -> log read, transform, target writes
~~~

If the snapshot saturates target write capacity, the CDC buffer grows. With finite source retention, falling past the window can force a full rebootstrap.

### 32.1. Throttling by Bytes and Operations

Conceptual configuration:

~~~yaml
snapshot:
  maxConcurrentChunks: 4
  targetBytesPerSecond: 40000000
  maxPageBytes: 4000000

stream:
  maxBufferedBytes: 2000000000
  highPriorityWhenLagSecondsAbove: 60

target:
  maxInFlightWrites: 100
  perKeyOrdering: required
~~~

This is a **load-control pattern**, not runnable YAML for a specific connector.

### 32.2. Memory Buffers vs. Durable Buffers

A 2 GB RAM buffer is lost on process crash. If the source still retains changes and the checkpoint has not advanced past unapplied entries, replay works. If the source has already truncated logs, losing the buffer means a gap.

With long snapshots and short source logs, a **durable spool** may be needed to store changes. A durable spool also requires:

- Offset mapping.
- Ordering per source partition.
- Retention/cleanup.
- Checksums/integrity.
- Backpressure when disk nears capacity.
- Checkpoints so newly spooled but unapplied records are not lost.

### 32.3. Do Not Fire Unbounded HTTP Requests to Scan

A Java async scanner might spawn 100,000 futures to read 100,000 pages, overwhelming source capacity. Bound in-flight reads, batching, page size, and response processing per source quotas.

### 32.4. Prioritizing When CDC Lag Grows

A policy might do:

~~~text
if CDC lag > 60 seconds:
    reduce snapshot concurrency from 4 to 1
    reserve target write capacity for CDC
else:
    allow snapshot to use spare capacity
~~~

Never pause the snapshot indefinitely while log retention keeps advancing and bootstrap never finishes. Optimize total duration and guarantee recovery rather than reacting blindly to one metric.

### 32.5. Source Rate Limits Differ from Target Limits

The NoSQL source has scan capacity, CDC has stream read limits, and the target has bulk indexing/write quotas. A single limiter does not necessarily protect all three. Monitor each side and throttle at whichever component drives queue growth first.

## 33. Fault Injection: Testing No-Gap and No-Resurrection

Run experiments in a test environment with synthetic data and complete mutation logs to compare against **source truth**. Never disable production CDC or corrupt live data to test.

### 33.1. Initial Dataset

~~~text
O100: {status:CREATED, version:1}
O101: {status:PAID,    version:3}
O102: {status:NEW,     version:1}
O103: {status:HELD,    version:4}
O104: absent
~~~

### 33.2. Mutation Schedule

~~~text
t0: Open CDC from a documented safe position.
t1: Start snapshot chunks.
t2: Update O100 version 2.
t3: Delete O101 version 4.
t4: Insert O104 version 1.
t5: Update O103 version 5.
t6: Crash snapshot scanner after target writes, before chunk checkpoint.
t7: Restart scanner; replay last chunk.
t8: Crash CDC reader after target apply E5, before checkpoint.
t9: Restart CDC; replay E5.
t10: Wait until target catches up to a verified source boundary.
~~~

### 33.3. Invariants

~~~text
At verified boundary:
  O100 reflects version 2
  O101 is absent/tombstoned at version 4
  O104 exists at version 1
  O103 reflects version 5

No duplicate business side effects from snapshot/replay.
No snapshot v3 resurrects deleted O101.
No older CDC event overwrites newer source state.
~~~

### 33.4. Case A — Gap Between Scan and Subscription

1. Build the flawed implementation `snapshot; subscribe LATEST`.
2. Write an O100 update in between.
3. Verify the target misses the update.
4. Fix using a safe boundary / capture-before-snapshot protocol.

### 33.5. Case B — CDC Event Arrives Before Snapshot Page

1. Buffer a snapshot page containing O101 v3.
2. Source deletes O101 v4; CDC applier processes the delete.
3. Flush the buffered snapshot page v3 afterward.
4. Verify the target **does not resurrect O101**.

### 33.6. Case C — Snapshot Ahead of Older CDC Event

1. Stream captures E4 when the scan starts.
2. Snapshot reads O100 v5.
3. Relay applies E4 after the snapshot.
4. Under full-state/versioned semantics, the target must **not regress**.

### 33.7. Case D — Duplicate CDC Replay

1. Read event E7.
2. Target applies E7 successfully.
3. Crash before checkpointing E7.
4. Restart re-reads E7.
5. Verify event identity/version makes the second application a no-op.

### 33.8. Case E — Delete/Recreate Same Key

1. O102 is at version 9.
2. Delete version 10.
3. Recreate O102 with a new generation/version 1.
4. Verify the comparator does not treat the new record as stale just because `1 < 10`; enforce generation/authority rules.

### 33.9. Case F — Stream Retention Exhausted

1. Establish safe boundary L0.
2. Stop the connector long enough in the lab that L0 is no longer retained.
3. Resume and observe the error.
4. System must report `REBOOTSTRAP_REQUIRED` or a repair plan.
5. Verify it does not subscribe at `LATEST` and report success.

### 33.10. Case G — Shard Split

1. Actively streaming parent shard P.
2. Per test setup, source splits P into children C1/C2.
3. Verify reader follows source shard-lineage API without dropping child records.
4. Checkpoint per shard.
5. Verify no-gap and per-key ordering.

### 33.11. Case H — DDL/Schema Change

1. First snapshot chunk contains schema v1.
2. Source adds/renames a field.
3. Stream emits mutations under schema v2.
4. Verify transformer handles both or fails explicitly.
5. Never silently drop fields at the target.

### 33.12. Case I — Async Target Apply and Checkpoints

1. CDC reader receives E10, E11.
2. E11 target write completes early; E10 is still pending.
3. Reader tries to checkpoint E11.
4. Verify it only advances to the **contiguous durably applied prefix** in source order or matching metadata; never skip E10.

### 33.13. Case J — Cross-Key Transaction

1. Source transaction updates Order and Payment.
2. Snapshot observes only one part because the scan lacks transactional snapshots.
3. Verify pipeline uses transaction grouping/consistent cut or a declared **eventual projection contract**.
4. If the target promises atomic visibility, the test must fail when only one record commits.

### 33.14. Case K — Resume Token Failure and Failover

1. Save token, trigger lab primary/leader failover.
2. Reconnect via driver/SDK.
3. Verify token semantics are respected.
4. Classify errors into retryable, invalidated, and permanently expired.

### 33.15. Case L — Multi-Region Conflict

1. Regions A and B concurrently update the same key.
2. CDC arrives from both streams.
3. Verify target conflict resolution follows authority/domain rules.
4. Never silently pick winners by wall-clock timestamp if business invariants forbid it.

## 34. Reconciliation: Proving Target State Matches Source

After the pipeline catches up, do not merely check `snapshotRowsRead=sourceRowCount` because:

- Row counts change during the scan.
- Targets may apply filters/transforms.
- Deletes do not show up in row counts.
- Two wrong values can yield the same total count.

### 34.1. Snapshot-Consistent Sampling

For a chosen set of keys, read the source at a **meaningful consistency milestone** and compare against the target once it has caught up to the corresponding milestone.

Compare:

~~~text
key
existence vs tombstone
canonical projected fields
source version / generation
target last applied version
schema version
~~~

Do not compare a source read at t=12:00 with the target at t=12:01 and declare a mismatch if the source changed in between; use a causal/checkpoint boundary to rule out races.

### 34.2. Range-Based Hashing

For large datasets, compute **canonical hashes** per chunk/range:

~~~text
hash(R) = hash(sorted key + normalized value + version for keys in R)
~~~

Both sides need identical normalization/filters and a consistent boundary. A hash mismatch signals an error; a match raises confidence though is not an absolute formal proof with finite hashes, and does not pinpoint which row is wrong until drilling down.

### 34.3. Reconciliation Jobs

A periodic job can:

1. Select samples/ranges.
2. Capture source state with a boundary.
3. Wait for target applied positions to pass the matching boundary.
4. Compare values/existence.
5. Enqueue repairs for mismatches.
6. Record audit/provenance for repairs.

Never let a repair job upsert stale data without a version guard, or the repair job itself can regress the target.

### 34.4. Rebuilding Indexes Using a Shadow Target

When no-gap cannot be proven because stream retention expired:

~~~text
Live target A serving requests.
Build shadow target B from new safe snapshot boundary.
Apply CDC to B until caught up.
Validate B against source.
Switch read routing/alias to B.
Keep A for rollback until policy allows cleanup.
~~~

If source/target does not support atomic alias switching, perform cutover via an application protocol that tolerates the read transition; do not claim an atomic operation without a product guarantee.

## 35. Diagnosing Symptoms in Production

| Symptom | Likely cause | What to check |
| --- | --- | --- |
| Some Orders missing at target after bootstrap | Scan→stream gap, cursor/pagination bug | Boundaries, chunk coverage, resume positions |
| Deleted record reappears | Stale snapshot upsert or old CDC replay | Tombstones/version comparisons |
| Status regresses from SHIPPED to PAID | Reordering, stale overwrite | Per-key order, target CAS |
| Consumer applies a counter delta twice | Snapshot/delta overlap or replay | Operation IDs, dedup/checkpoints |
| Connector reports STREAMING but lag is huge | Apply bottleneck/hot partition | Oldest event age, throughput, backpressure |
| CDC reader fails to resume after restart | Invalid/expired token | Stream retention, API mode, lineage |
| Target row count exceeds source | Missing deletes, differing filters | Delete CDC and reconciliation |
| Row count matches but values differ | Lost updates, schema mapping | Version/hash comparisons |
| One shard stops advancing | Lease assignment, resharding | Per-shard checkpoints, parent-child graph |
| CDC buffer fills up | Snapshot too fast or target too slow | Rate budgets, buffer storage |
| Snapshot never finishes | Hot ranges, pagination loop, dead chunk owner | Chunk state/timeouts |
| Schema fields disappear | Old/new schema transform mismatch | Schema registry/upcasters |
| Duplicate event IDs with different payloads | Mutable transforms or event identity bug | Payload hashes, source identity |
| Read index shows brief multi-record inconsistency | No atomic target transaction | Transaction grouping expectations |
| Old source token skipped after outage | Silent `LATEST` fallback | Gap detection/rebootstrap status |
| Source latency spikes during bootstrap | Scan overload/compaction | Read budgets, query shapes, capacity |
| Failover writes target twice | Multiple connector owners/checkpoint races | Generation fencing, idempotency |

### 35.1. Priority Debugging Sequence

1. Pinpoint **one specific wrong key**, its source version, and target version.
2. Record the source commit event/time/position from the authoritative log.
3. Locate the snapshot chunk and boundary covering that key.
4. Check for a gap between the chunk scan and stream subscription.
5. Check whether the CDC event was read, spooled, applied, and checkpointed.
6. Look for stale upsert/delete replays overwriting newer versions.
7. Inspect schema transforms, filters, key mappings, and key reuse.
8. Inspect shard assignments/lineage and retention.
9. Reconcile the target; fix via guarded repair.
10. Classify root cause and add a fault test/recovery rule.

## 36. Case Study: Rebuilding the Order Search Index Without Stopping Orders

Suppose the source holds 80 million Orders across four shards, a read model has a broken schema, and it needs rebuilding into a new index.

**Requirements:**

- Do not stop the Order Service.
- The new search index must contain all existing Orders under projection schema v4.
- Orders deleted during bootstrap must no longer appear.
- Never let a stale snapshot overwrite newer CDC.
- If the connector crashes, it must restart from checkpoints.
- If a source token expires, it must detect and rebuild safely.

### 36.1. Step 1 — Define Required Consistency Level

The search index is an eventual read model that tolerates **a few seconds of lag**, yet must never permanently drop or resurrect an Order. Multi-order atomic visibility is typically unnecessary for search. If search feeds strongly constrained decisions (e.g., inventory/payments), do not use an eventual projection as the source of truth.

### 36.2. Step 2 — Create a Shadow Index

~~~text
orders_search_v3  -> live index, currently serving traffic
orders_search_v4  -> shadow index, empty
~~~

All v4 bootstrap/CDC writes go to the shadow index without causing temporary missing data in v3.

### 36.3. Step 3 — Establish Source Positions and Protocol

If a consistent snapshot boundary is available, capture \(L_0\) per source API and snapshot \(S(L_0)\). Otherwise, capture the stream **before scanning**, spool changes, and use supported connector chunk watermarks/version guards.

Example:

~~~yaml
runId: "orders-rebuild-v4"
sourceScope:
  cluster: "orders-cluster"
  collection: "orders"
target: "orders_search_v4"
phase: "SNAPSHOTTING"
sourceBoundary:
  shardA: "opaque-A"
  shardB: "opaque-B"
  shardC: "opaque-C"
  shardD: "opaque-D"
snapshotChunks: 640
completedChunks: 0
streamBuffer: "durable-spool-orders-v4"
~~~

**This is a state model**, not a configuration for MongoDB/DynamoDB or a specific connector. Per-shard source positions are only valid if the API/protocol provides matching ordering/boundaries.

### 36.4. Step 4 — Scan Bounded Chunks

A worker pool picks up chunks, each worker enforcing:

- Source read concurrency quota.
- Byte-bounded page sizes.
- Durably applied checkpoints.
- Target bulk write capacity.
- Retry budget and immutable run ID.

If a cursor fails, the worker re-reads the chunk per protocol; target upserts must be idempotent.

### 36.5. Step 5 — Apply Overlapping CDC Safely

~~~text
Snapshot: O101 version 11
CDC:      O101 version 12 DELETE
~~~

After both, v4 has no O101; target keeps metadata/tombstone so replaying snapshot v11 does not resurrect it.

~~~text
Snapshot: O102 version 5
CDC:      O102 version 6 PAID
~~~

After both, v4 displays O102 version 6. If CDC v6 arrives before snapshot v5, the version guard prevents regression.

### 36.6. Step 6 — Catch Up and Validate

Once all 640 chunks are scanned:

1. Verify chunk completion checkpoints are durable.
2. Replay the buffered CDC backlog.
3. Wait for target applied positions to reach a verified source boundary.
4. Run per-range sampling/hashing.
5. Check tombstone/delete coverage.
6. Observe per-shard lag below SLO over a stable window.

### 36.7. Step 7 — Switch Traffic

Once the new index meets conditions, switch the alias/routing from v3 to v4 via the search engine's supported mechanism. Keep CDC v4 running after cutover. If rollback is needed, retain v3 or maintain a plan to resync back from a verified boundary.

### 36.8. Step 8 — Clean Up Old Data

Delete v3 only after the observation/rollback window passes. Clean up snapshot spools/checkpoints per retention; do not delete stream positions or tombstones while stale event replays remain possible.

### 36.9. If the Source Stream Expires Retention Before Cutover

**Do not** promote v4 to live because it has an unknown gap. Mark the run failed and rebuild from a new boundary, or perform a reconciliation with adequate coverage proof. Keep serving v3 if still acceptable; apply read fallbacks or maintenance policies per business needs.

## 37. Decision Matrix for Choosing a Bootstrap Technique

| Source condition | Option to consider | What must be proven |
| --- | --- | --- |
| Consistent snapshot tied to a source position available | Snapshot at boundary + replay after boundary | Transaction/read scope, resume semantics |
| No global snapshot, but CDC log retains long enough | Subscribe first + durable spool + version-aware merge | No-gap, per-key order, deletes |
| Long scan while stream must keep running | Incremental snapshot with chunk watermarks | Collision algorithm and checkpoints |
| Every record has a monotonic version from a single authority | Versioned upsert/tombstone target | Atomic source version + target CAS |
| Snapshot only has unversioned live reads | Connector-assisted reconciliation/backfill | Completeness under concurrent mutations |
| CDC log already exceeded retention | Rebootstrap/new boundary | No silent skip |
| Active-active multi-writer source | Causal conflict resolution or single authority | Concurrent writers and delete policy |
| Target needs complete event history | Replay event/transaction ledger | Snapshots only hold current state, insufficient |
| Source lacks required delete events | Reconciliation/hard-delete coverage protocol | No resurrection of stale data |
| Scan takes longer than stream retention | Durable spool or increase retention/bounded chunks | No buffer overflow or lost resume |

### 37.1. When Can Writes Be Quiesced?

A small internal system might pause writes for 5 minutes:

~~~text
Pause writes.
Take snapshot.
Establish next log position.
Resume writes and stream.
~~~

This is conceptually straightforward **if the pause is genuinely enforced** and the snapshot/position belong to the same boundary. For 24/7 or multi-region apps, quiescing is usually infeasible; never claim “pause succeeded” just because the UI shows a maintenance banner.

### 37.2. Snapshots from Backups

A database backup/snapshot may include a **recovery log position** allowing CDC to resume from the backup. When product-supported, this can reduce production snapshot read load. However, verify:

- The backup is transactionally consistent for the required scope.
- Log history from the backup position is still retained.
- Source identity/generation has not changed.
- Restoring does not alter source epochs/IDs or schemas.
- Delete/tombstone/TTL behavior during restore.

A backup file cannot serve as a stream-joinable source snapshot without cutover metadata.

### 37.3. When Continuous Streaming Is Unnecessary

A daily batch report may tolerate periodic **full snapshot replacement** instead of continuous CDC. Do not choose complex CDC when requirements only call for data fresh every 24 hours and the target can be atomically/replaceably rebuilt via snapshot.

## 38. Hands-on Exercises

### Exercise 1 — Identify the Gap

A pipeline:

~~~text
09:00 Start scan.
09:10 Read O101 v3.
09:20 Source updates O101 v4.
10:00 Finish scan.
10:01 Subscribe CDC starting at LATEST.
~~~

1. What version will target O101 end up at without extra steps?
2. Why does CDC not emit v4 to a subscriber starting at 10:01?
3. Propose how to obtain a consistent cut or capture-before-snapshot.
4. If O101 was deleted at 09:20, why is the symptom even more dangerous?

### Exercise 2 — Late Snapshot Arrival

The CDC applier has already applied O202 v9. A stale snapshot page containing O202 v7 arrives afterward.

1. Why is a blind upsert wrong?
2. Where must the version guard be enforced?
3. If v7 is a delta `+5 points`, can it be discarded like a full-state snapshot?
4. If the source has two regions concurrently issuing v9, is a scalar version enough?

### Exercise 3 — Consistent Cut

A source log has mutations `C1..C100`. Snapshot `S(100)` is verified by the source to reflect all changes up to 100 and none after 100.

1. From what position must CDC start per contract?
2. If the subscription only allows inclusive resume at 100, how are dedup/overlap handled?
3. If the scanner read some pages at state 102 while still labeling it S(100), what defect occurs?
4. If the stream truncated the log up to position 110 before replay, what happens?

### Exercise 4 — Source Positions with Different Scopes

~~~text
Shard A offset=1500
Shard B offset=1200
~~~

1. Can we say A has progressed further than B in real time?
2. How should checkpoints for the two shards be stored?
3. If B splits into B1/B2, what must be read in the stream contract?
4. Why can a shared `max(offset)` cause data loss?

### Exercise 5 — Incremental Chunk Watermark

Scanner scans range `O100–O199` between low watermark L and high watermark H. During that interval the source performs:

~~~text
Update O120
Delete O135
Insert O175
~~~

1. Which keys are collision candidates?
2. Why could snapshot row O135 resurrect the record?
3. What metadata is needed (before/after images, version, position, tombstone)?
4. Why must the high watermark be meaningful within the same source stream?

### Exercise 6 — Snapshots Are Not Event History

Snapshot reads `Order O101 status=SHIPPED`.

1. Should `OrderPaid` be emitted to the payment consumer as a new event?
2. What historical information cannot be inferred from SHIPPED status?
3. Which event/record type should be used to rebuild the search index?
4. If downstream needs a financial ledger, where must the data come from?

### Exercise 7 — Tombstones and Deletes

~~~text
Snapshot O101 v11 buffered.
CDC DELETE O101 v12 applied.
Snapshot v11 arrives.
~~~

1. What condition blocks v11?
2. Why might simply physically deleting the document at the target be insufficient?
3. When can the tombstone be purged?
4. If O101 is recreated with a new generation/version 1, how must the comparator handle it?

### Exercise 8 — Chunk Checkpoints

Scanner applies 500 rows and crashes before writing `chunk COMPLETE`.

1. On restart, should the chunk be retried or skipped?
2. How must target upserts be idempotent?
3. If `lastKey` was saved before applying the final rows, what bug occurs?
4. Why should page sizes be bounded by bytes/latency?

### Exercise 9 — CDC Checkpoints

~~~text
Read event E18.
Write checkpoint E18.
Crash before target apply.
~~~

1. Can E18 be lost?
2. Switching the order to apply→checkpoint solves which class of risk?
3. Why can duplicates still occur on a crash after apply?
4. When can target state and checkpoint commit in the same transaction?

### Exercise 10 — Source Log Retention

Snapshot takes 8 hours, stream retains 4 hours.

1. Without reading the stream during the scan, can you resume from the start of the scan?
2. If reading in parallel to a durable spool, what must be sized?
3. If the resume token expired, is falling back to `LATEST` valid?
4. Propose a rebootstrap/repair strategy.

### Exercise 11 — MongoDB Change Streams

A connector calls `watch()` after `find()` finishes scanning the entire collection.

1. Why is there a gap?
2. Under what conditions should `resumeAfter`/`startAfter`/`startAtOperationTime` be chosen?
3. Why might `fullDocument: updateLookup` not be the exact historical post-image?
4. Are delete events guaranteed to include every field of the old document?

### Exercise 12 — DynamoDB Scan/Streams

A team enables `ConsistentRead` on `Scan` and starts the stream from `LATEST` after the scan finishes.

1. Why does Scan not guarantee table-wide snapshot isolation?
2. Why does `LATEST` after scan create a gap?
3. If Scan takes longer than stream retention, what strategy should be chosen?
4. How does `StreamViewType` affect building full target documents?

### Exercise 13 — Cosmos DB Feed

A consumer needs **every intermediate update and delete**, not just the latest state.

1. Which feed mode must be examined and why?
2. Are continuation tokens scoped to feed ranges/partitions?
3. Does a single-partition transactional batch create a container-wide snapshot?
4. When a partition splits, what must checkpoints/rebalancing handle?

### Exercise 14 — Cassandra Token Ranges

Scanner splits a table into 100 token ranges and scans with QUORUM reads.

1. Does QUORUM automatically create a table-wide consistent cut?
2. What happens when a node joins and token ownership shifts?
3. How must CDC/tombstones/TTL be tracked?
4. Without a verified cutover protocol, can the connector claim an exact mirror?

### Exercise 15 — Full State vs. Delta

Events received:

~~~text
E11: points += 5
E12: points -= 2
~~~

The snapshot already contains `points=103` after E12, yet E11/E12 replay again.

1. Why can the result be wrong?
2. If events carry full-state snapshots per version, how does the rule differ?
3. When is event ID dedup sufficient, and when is a baseline/cutover version needed?
4. Suggest a replay ledger keyed by source prefix.

### Exercise 16 — Multi-Record Transactions

Transaction T1 updates Order and Payment, while the scanner scans the two collections at different times.

1. Can a half-transaction state be observed?
2. When is that acceptable for an eventual read model?
3. When are transactional snapshots or grouped target commits required?
4. If event streams span two different shards, what metadata is needed?

### Exercise 17 — Schema Evolution

Between snapshot and CDC, the schema renames `total` to `totalMinorUnits` and adds `currency`.

1. What should a versioned transformer do?
2. Why does an event record need a schema version?
3. On deployment rollback, how can new events break older consumers?
4. How should rebootstrap/index migration be organized?

### Exercise 18 — Multi-Region Concurrent Writers

Region A updates O101 to CANCELLED while Region B updates O101 to CONFIRMED during a network partition.

1. Why does a global CDC reader need conflict resolution?
2. What business intent can wall-clock LWW lose?
3. If the business requires no double charging, where must authority live?
4. Can outbox/CDC decide business outcomes on its own?

### Exercise 19 — Load Sizing

Snapshot 500 million rows, average row 2 KiB, source change rate 15,000 events/s, change record 800 bytes.

1. Calculate raw snapshot bytes.
2. Calculate change bytes generated during a 6-hour scan.
3. If the buffer is capped at 100 GB, is it enough to spool all 6 hours of changes?
4. If scan throughput needs increasing, which resource budgets must be monitored?

### Exercise 20 — Rebootstrap Runbook

A connector runs for 10 days and then its stream token expires after a 48-hour outage. The target is still serving users.

Design a plan covering:

1. How to detect and declare `DEGRADED` status.
2. How to create a shadow target.
3. How to pick a new source boundary.
4. Snapshot chunks, buffering, and delete correctness.
5. Reconciliation/checkpointing.
6. Read traffic cutover.
7. Retention, rollback, and observability.

### Exercise 21 — End-to-End Verification Flow

Given the schedule:

~~~text
t0 Start CDC safely.
t1 Start snapshot.
t2 O101 updates v4.
t3 O102 deletes v5.
t4 Scanner crashes.
t5 Source shard splits.
t6 Scanner resumes; CDC reader rebalances.
t7 Target catches up.
~~~

Sketch:

- Per-chunk snapshot progress.
- Per-shard CDC positions.
- Source versions/tombstones of O101 and O102.
- Crash windows requiring idempotency.
- Assertions proving no-gap/no-resurrection.

### Exercise 22 — Critiquing an Architecture

A proposal states:

> “Scan the whole database with 20 threads, then start a MongoDB Change Stream from the completion time. If records are missing, rerun the job monthly. Use `updatedAt` as the target version. On deletes, just `DELETE` the document. Save stream checkpoints immediately upon receiving an event.”

Identify **at least eight correctness flaws** and propose a supported protocol covering gaps, overlap, deletes, commit outcomes, and checkpoints.

## 39. Hints for Selected Exercises

### 39.1. Exercise 1 — Missing an Update in the Handoff Window

The snapshot read O101 v3 at 09:10, the v4 update committed at 09:20, and the stream only started at 10:01, so the target **can remain at v3**. If the mutation was a DELETE, the target keeps a record that no longer exists at the source. You need a cut point allowing CDC replay from before the update or a capture-before-snapshot/chunk watermark protocol.

### 39.2. Exercise 2 — CDC v9 Before Snapshot v7

`applyIfNewer` at the **target commit boundary** must reject v7 once v9 has been accepted. For delta operations, skipping an event by version can corrupt sums if the target never applied that effect; you need an explicit baseline/cutover with sequences or an idempotent operation ledger.

### 39.3. Exercise 3 — Replay Rule from the Cut

If `S(100)` is strictly the state after C100, replay mutations **after C100** in source order. If the API only supports inclusive starts at C100, re-read C100 and **deduplicate safely**, without skipping any event absent from the snapshot. If the log only starts at C110, you must not jump to C110 and still claim no gaps.

### 39.4. Exercise 4 — Do Not Compare Across Shard Positions

Shard A offset 1500 and Shard B offset 1200 belong to **two different ordering domains**. Checkpoints must persist each shard's position, track parent-child lineage on shard splits, and advance only after durable applies. `max(1500,1200)` is not a valid global checkpoint.

### 39.5. Exercise 7 — Delete Guard

A v12 tombstone preserves metadata that O101 was deleted. When snapshot v11 arrives later, the target rejects the stale upsert. Physically deleting without keeping a version/order guard allows old data to resurrect. When keys are reused, generation/epoch or a source sequence incrementing across delete/recreate is needed.

### 39.6. Exercise 9 — Apply Before Checkpoint

Checkpointing before applying can skip E18 after a crash. Applying first and then checkpointing can cause duplicate replays, which is safe if applies are idempotent. Target state and checkpoints can be combined in **one target transaction** when they genuinely share an atomic scope; there is no automatic transaction with the source stream.

### 39.7. Exercise 19 — Capacity Estimates

Raw snapshot:

\[
500\,000\,000\times2048 =
1\,024\,000\,000\,000\text{ bytes}
\]

Approximately **1.024 TB decimal raw payload**; excluding indexes, compression, object overhead, and replication.

Raw changes over 6 hours:

\[
15\,000\times800\times6\times3600 =
259\,200\,000\,000\text{ bytes}
\]

Approximately **259.2 GB decimal**, exceeding a 100 GB buffer even before overhead. Increase spool capacity, apply CDC concurrently, or shorten snapshot/catch-up duration, while accounting for source retention.

### 39.8. Exercise 22 — Flaws to Spot

The proposal fails because:

1. Starting the stream too late creates a gap.
2. Multi-threaded scanning does not produce a consistent snapshot.
3. `updatedAt` is vulnerable to clock skew/client timestamps.
4. Target upserts lack an atomic version guard.
5. Not keeping tombstones enables resurrection.
6. Checkpointing upon receiving an event can skip uncommitted applies.
7. No recovery exists when resume tokens exceed retention.
8. No chunk coverage/idempotent retry protocol exists.
9. No distinction between snapshot rows and mutations/deltas.
10. No reconciliation before declaring the target complete.

Better direction: use a connector/snapshot protocol with a **consistent cut or capture-before-snapshot with watermarks/merging**, source-specific positions, durable checkpoints after target application, and repair/rebootstrap when gaps cannot be recovered.

## 40. Snapshot → Streaming Implementation Checklist

### Source and Protocol

1. Is the **source of truth** clearly identified?
2. Is the data scope a table, collection, namespace, partition, or multiple clusters?
3. Does the source support a **consistent snapshot tied to a CDC position**?
4. If not, is a capture-before-snapshot/collision-window protocol supported?
5. What is the scope of source positions: LSN, shard offset, resume token?
6. Are **source identity, generation, and topology metadata** stored with tokens?
7. Are read concern/consistency and multi-region conflict semantics understood?
8. Is source log retention confirmed sufficient for snapshot/recovery?
9. How does the source emit deletes, TTL deletes, key changes, and transaction metadata?
10. Are required features supported on the **exact version, SDK, and deployment**?

### Snapshot

11. Is there a plan to scan in **bounded chunks/ranges**?
12. Are paging cursors stable and resumable across restarts?
13. Are checkpoints written only after durable target application?
14. Are chunk retries idempotent?
15. Are memory, page bytes, and concurrent scans bounded?
16. Are snapshot records distinguished from business events?
17. Do snapshot rows carry needed source versions/metadata to prevent stale overwrites?
18. Is there a policy for schema transforms/filter changes during scans?
19. Is there a fallback if snapshot transactions run too long or snapshot tokens expire?
20. Is complete coverage verified rather than merely counting rows read?

### Change Stream

21. Does CDC start early enough to ensure **zero gaps**?
22. If snapshot/CDC overlap, are dedup/version/collision rules in place?
23. Is the stream buffer durable or recoverable from retained logs?
24. Is **read offset** separated from **durably applied offset**?
25. Are per-key/per-partition ordering and transaction grouping handled where needed?
26. Are effects of source shard splits/rebalances accounted for?
27. Are expired resume positions detected with **no silent skipping**?
28. Are bounded retries, backpressure, and lag alerts in place?
29. Are full-state events handled differently from delta events?
30. Are event IDs/schemaVersions stable across replays/upgrades?

### Target and Correctness

31. Do target upserts/deletes enforce an **atomic conditional guard** at commit?
32. Are tombstones/version metadata retained to prevent resurrection?
33. Does key reuse have a generation/epoch strategy?
34. Does the target avoid duplicate business effects during snapshots/replays?
35. Are checkpoints committed in the target transaction where supported?
36. Does the target serve eventual-state projections or require multi-record atomic visibility?
37. Are there tests for **gaps, overlap, deletes, rollbacks, retries, timeouts, and partition moves**?
38. Is there per-key/per-range reconciliation at verified boundaries?
39. Is there a shadow target/cutover/rollback plan for rebootstraps?
40. Are SLOs for snapshot completion, commit-to-visible lag, and recoverability measurable?

### Operations

41. Is there a dashboard showing `SNAPSHOTTING`, `CATCHING_UP`, `STREAMING`, and `DEGRADED` phases?
42. Are per-shard lag metrics tracked instead of averages alone?
43. Are alerts set for oldest unprocessed age approaching retention?
44. Is scan load throttled so production sources are not overloaded?
45. Is there a backfill procedure after schema changes or lost gaps?
46. Are retention policies set for durable spools, checkpoints, tombstones, and old target indexes?
47. Is there audit/source provenance for repair operations?
48. Are PII/high-cardinality IDs kept out of metric labels?
49. When changing connector versions or topologies, are cutover guarantees re-reviewed?
50. Is there an owner/team responsible for signing off that the **target is fit to serve**?

## Conclusion

**Initial snapshots and continuous CDC are not two steps mechanically chained together.** They form a synchronization protocol that must protect state correctness while the source continues accepting writes.

Key takeaways:

- **`Scan; then subscribe LATEST` can miss updates/inserts/deletes** occurring between the two steps.
- **Subscribing early without ordering/guards is still wrong**: stale snapshots can overwrite newer CDC or resurrect deleted records.
- A **consistent cut** is a shared meaningful boundary between a snapshot and source change history; log positions are only meaningful within the engine's **scope**.
- When supported by the source, take a **snapshot at a defined log position and replay from the matching position**. Otherwise, use **capture-before-snapshot, buffering, and proven collision/watermark/merge algorithms**.
- **Incremental snapshots** allow chunked scanning while live streams keep running, yet require careful bookkeeping and source-specific semantics.
- **Source versions, event IDs, and CDC positions serve different purposes**. Never treat wall-clock `updatedAt` as an arbitrary global commit sequence.
- **Tombstones and version guards** protect delete correctness; purging physical metadata too early lets stale snapshots resurrect records.
- **Checkpoints must advance only after events are durably applied to the target** or stored in a durable replayable buffer. Duplicate delivery requires idempotent application.
- **Per-partition/shard positions do not create a global total order**; multi-key transaction consistency needs dedicated metadata/commit protocols.
- **Retention and backpressure are correctness requirements**. If a connector loses its source position and cannot replay, detect the gap and rebootstrap/reconcile.
- **Snapshots carry state, not domain event history**. Never trigger payments/emails or non-idempotent side effects from snapshot records.
- **MongoDB, DynamoDB, Cosmos DB, Cassandra, and different connectors offer different guarantees**; always read the exact API/version/topology docs rather than copying algorithms verbatim across sources.
- **Verification is still required after catch-up**: chunk coverage, per-shard progress, sample/source-target consistency, deletes, event ordering, replication lag, and recovery.

The most important question before enabling a pipeline is not “Has the snapshot finished?”, but rather: **“By what mechanism do we prove that every change at the boundary reached the target at least once, no older record overwrote a newer one, and upon crashes or retention gaps the system knows how to halt, recover, or rebootstrap verifiably?”**

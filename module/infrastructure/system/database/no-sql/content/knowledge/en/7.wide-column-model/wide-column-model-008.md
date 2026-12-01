# TTL, Timestamps, Tombstones, and Their Relationship to Storage Mechanics

In **wide-column** NoSQL databases, writing, updating, expiring, and deleting data are directly tied to how the database engine stores multiple versions of a value. In distributed systems using an **LSM-tree** structure such as Apache Cassandra or ScyllaDB, an update does not necessarily overwrite old data on disk immediately; a new version is written, older versions may still remain in immutable files, and the system reconciles them on read or during compaction.

Four key concepts form a chain of mechanisms:

- **TTL (Time To Live)** governs how long a value remains valid.
- **Write timestamp** determines which written version takes precedence when updates to the same key arrive from multiple places or out of order.
- **Tombstone** represents that old data has been deleted, preventing stale copies on replicas or SSTables from accidentally reappearing.
- **Compaction and physical reclamation** merge versions and purge expired data and tombstones when doing so is safe.

Therefore, distinguish three separate events: **data expires and is no longer returned**, **data is marked deleted**, and **old data bytes are actually reclaimed from storage media**. They can occur at very different times.

> **Technical scope:** CQL examples, `ttl`/`writetime` functions, SSTables, and `gc_grace_seconds` options primarily illustrate mechanics in the Cassandra/ScyllaDB family. The label wide-column is not a single standard for TTL, transactions, replication, or compaction. When implementing, verify exact syntax and guarantees for the specific product, version, configuration, and environment in use.

## 1. Context: Wide-Column Data and Types of Time

A Cassandra-style table is commonly designed around a **partition key** and **clustering columns**:

~~~sql
CREATE TABLE device_events (
    tenant_id text,
    device_id text,
    event_time timestamp,
    event_id timeuuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, device_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC);
~~~

The **partition key** groups data by device and tenant. **Clustering columns** order rows within the partition. Fields `event_type` and `payload` are regular data columns that can be updated and assigned TTLs according to engine mechanics.

An easy point of confusion is that **`event_time` in the primary key is not the internal write timestamp**. A device records a measurement at 10:00, loses connectivity, and uploads it at 11:00. The data needs to be sorted at the 10:00 mark, while the database write occurs at 11:00.

| Type of Time | Question Answered | Example |
|---|---|---|
| **Event time / business time** | When did the business event occur? | Temperature was measured at 10:00 |
| **Ingestion time** | When did the system receive the data? | Gateway received it at 11:00 |
| **Write timestamp** | Which version wins when reconciling writes? | Version B has a higher timestamp than A |
| **TTL / expiration time** | From what time is a value no longer live? | A value expires after 24 hours |
| **Physical reclamation time** | When is old data reclaimed from SSTables? | After expiration, compaction, and safety conditions |

Do not use one time field for all meanings. Specifically, in Cassandra-compatible systems, **write timestamp** is metadata for version reconciliation; `event_time` is simply business data and may be chosen as a clustering key.

### 1.1. One Logical Row Can Have Multiple Physical Versions

Suppose device status is written three times:

~~~text
Write 1: status = "OFFLINE", write timestamp = 100
Write 2: status = "ONLINE",  write timestamp = 200
Write 3: status = "BUSY",    write timestamp = 300
~~~

An LSM storage engine may hold all three versions across different SSTables. On read, the engine reconciles versions sharing the same key using timestamps, tombstones, and TTLs to yield the active value. The physical existence of multiple versions **does not mean the API returns three values**.

## 2. TTL: Limiting the Lifetime of Values

**TTL** is the duration a value is considered live starting from when it is written under the DBMS's semantics. Once expired, a normal query no longer returns that value as live data, even though old bytes may remain on disk longer.

Common use cases:

- Session state, temporary tokens, and caches.
- Telemetry, logs, or events with bounded retention.
- Regenerable intermediate data.
- Time-series tables serving only a recent window.

TTL typically **does not by itself satisfy** all retention, account-deletion, or contractual data-erasure requirements, because replicas, backups, caches, exports, indexes, and secondary events also exist.

### 2.1. Setting TTL on INSERT

CQL example for user activity data:

~~~sql
CREATE TABLE recent_activity (
    tenant_id text,
    user_id text,
    activity_id timeuuid,
    action text,
    details text,
    PRIMARY KEY ((tenant_id, user_id), activity_id)
);

INSERT INTO recent_activity
    (tenant_id, user_id, activity_id, action, details)
VALUES
    ('T-1', 'U-42', now(), 'VIEW_PRODUCT', 'SKU-9')
USING TTL 3600;
~~~

In many Cassandra-compatible CQL engines, TTL here is measured in **seconds**, meaning the written values have a lifetime of roughly one hour. The primary key identifies data location; do not imagine each primary-key component carries an independent TTL like a regular data cell.

### 2.2. TTL on UPDATE Can Apply Per Cell

An example:

~~~sql
UPDATE recent_activity
USING TTL 900
SET details = 'SKU-9, source: search page'
WHERE tenant_id = 'T-1'
  AND user_id = 'U-42'
  AND activity_id = 11111111-1111-1111-1111-111111111111;
~~~

This operation writes only the column listed in `SET`. In a cell-level TTL model, **details** may expire after 15 minutes while **action** lives longer or has no TTL. Account for this if the application assumes every field of a row always coexists.

Design notes:

- Rewriting a value generally gives it a new timestamp and a new TTL schedule from that write.
- Omitting TTL on an `UPDATE` can assign a different expiration than the old value, depending on the table's default TTL.
- Never assume an old TTL is inherited across every update.
- Overwriting one column in a row does not automatically extend all other columns.
- A row can become hidden when no live cells remain, even though structural elements or older versions still exist physically.

### 2.3. Table Default TTL

Cassandra provides options such as **default_time_to_live**, allowing a default lifetime to be configured:

~~~sql
CREATE TABLE short_lived_events (
    tenant_id text,
    event_id timeuuid,
    payload text,
    PRIMARY KEY (tenant_id, event_id)
) WITH default_time_to_live = 86400;
~~~

This example picks a one-day default TTL for data with a uniform lifecycle. Before using table-level TTL, verify whether any columns must live longer and whether `UPDATE` operations alter the expected lifetime. Semantics for overriding, clearing TTL, collections/counters, and TTL value limits vary by product.

### 2.4. Observing Remaining Lifetime

In systems supporting the corresponding CQL functions:

~~~sql
SELECT activity_id,
       action,
       ttl(action),
       writetime(action)
FROM recent_activity
WHERE tenant_id = 'T-1'
  AND user_id = 'U-42';
~~~

For an eligible column, **`ttl(action)`** reports remaining lifetime, typically in seconds; **`writetime(action)`** returns the value's write timestamp. In Cassandra, write timestamps typically have **microsecond resolution since the epoch**, though storage precision does not guarantee distributed clocks are accurate to the microsecond.

Do not treat these as returning a single unified TTL for the whole row: different columns can have different expirations, and these functions have restrictions on primary keys or special types.

### 2.5. TTL Expiration Differs from Physical Deletion

~~~text
10:00                       11:00                   Later
  |---------------------------|------------------------>
  Write value with 1-hour TTL Value expires on         Physical reclamation
                              queries                  when conditions met
~~~

There is no universal promise that disk usage drops right at 11:00. SSTables can still hold expired values and associated metadata. Compaction, replica state, and deletion safety rules govern when reclamation occurs.

**TTL determines logical liveness/expiration; compaction determines the opportunity for physical reclamation.**

## 3. Write Timestamp: Which Record Wins When Multiple Versions Exist?

Many distributed wide-column systems allow updates to the same key from different nodes. A common reconciliation rule in Cassandra/ScyllaDB relies on a value's **write timestamp**, often simplified as *last-write-wins by timestamp*.

### 3.1. Reconciliation Example

Suppose two replicas receive updates in opposite orders:

~~~text
Replica A receives:
  status = "PAID"    @200
  status = "PENDING" @100

Replica B receives:
  status = "PENDING" @100
  status = "PAID"    @200
~~~

Under the higher-timestamp-wins rule, version `@200` takes effect even though the two replicas received requests in different orders.

~~~mermaid
flowchart LR
    A["Replica A: PENDING @100"] --> R["Reconcile by version"]
    B["Replica B: PAID @200"] --> R
    R --> C["Logical outcome: PAID @200"]
~~~

The diagram simplifies the rule; real engines also weigh tombstones, TTLs, equal-timestamp tie-breaking, and read consistency levels.

### 3.2. Timestamps Do Not Necessarily Reflect Real-Time Request Order

In CQL, some statements can supply a timestamp explicitly:

~~~sql
-- Illustration only: a small hypothetical timestamp misaligned
-- with real timestamps can cause the update to have no effect.
UPDATE device_state
USING TIMESTAMP 2000000
SET status = 'ONLINE'
WHERE tenant_id = 'T-1' AND device_id = 'D-9';
~~~

If unspecified, the system uses its default timestamp mechanism. If the application supplies client-side timestamps, **skewed clocks or untrusted sources** can produce huge timestamps and confusing outcomes.

Example:

~~~text
Write A: status = "ACTIVE" @1000
Write B: status = "PAUSED" @999999999999 (clock skewed into future)
Write C: status = "ACTIVE" @2000 (request arrived after B)
~~~

Version B can still beat C even though C arrived later in wall-clock time. This is a **version-ordering bug**, not necessarily a replication bug.

### 3.3. Do Not Arbitrarily Use Event Time as the Write Timestamp

A sensor sends an old event after losing connectivity. If the system uses historical event time as the write timestamp when updating the same cell, the late record can lose to a higher-timestamp version; that might be right or wrong depending on business rules.

You must:

- Separate **event time** for querying by occurrence time.
- Define what assigns **write timestamps** and clock synchronization policy.
- Distinguish replays and backfills from current-state updates.
- Use idempotency and conditional update mechanisms when business rules forbid silent overwrites.

### 3.4. Last-Write-Wins Does Not Replace Transactions

Two customers simultaneously buy an item with only 1 unit left in stock. If both read stock as 1 and both write stock = 0, timestamp-based last-write-wins still **does not guarantee only one customer gets the item**.

Invariants like "never reserve more than available stock" require atomic conditional operations, CAS/LWT, transactions, or proper quota-allocation mechanisms. Write timestamps resolve **which version is visible**; they do not verify that an update is valid under concurrent contention.

## 4. Tombstones: Why Must DELETE Leave a Deletion Marker?

In a distributed database, an old copy may live on an offline replica or inside an immutable SSTable. If a `DELETE` command simply removed the record on the local node without leaving a marker, the system could not tell "data does not exist" apart from "this replica missed the update."

A **tombstone** is metadata representing a delete operation that supersedes older versions. It propagates deletion intent across replicas and across reconciliation cycles.

### 4.1. Example: A Replica Misses a Delete

~~~text
Initially:
  A: email = "old@example.test" @100
  B: email = "old@example.test" @100
  C: email = "old@example.test" @100

Replica C goes offline.
Client sends DELETE @200:
  A: tombstone @200
  B: tombstone @200
  C: email = "old@example.test" @100 (unaware of delete)
~~~

When C reconnects, as long as the deletion marker is still retained and repair/reconciliation runs properly, tombstone `@200` overrides value `@100`.

~~~mermaid
sequenceDiagram
    participant User
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C
    Note over A,C: All store data @100
    Note over C: C offline
    User->>A: DELETE @200
    A->>B: Sync deletion marker
    Note over A,B: Tombstone @200
    Note over C: C still holds data @100
    Note over A,C: C comes back, needs repair/reconciliation
    A-->>C: Deletion marker @200
    Note over A,C: Version @100 must be shadowed
~~~

This is a conceptual model. Exact behavior of write consistency, hinted handoff, read repair, and anti-entropy repair depends on the DBMS, configuration, and version.

### 4.2. Different Deletion Scopes

| Scope | Logical Meaning | Example |
|---|---|---|
| **Cell tombstone** | One column/value deleted | Deleting just the `details` field |
| **Row tombstone** | One row deleted | Deleting a specific event |
| **Range tombstone** | A range in clustering order deleted | Deleting events in a valid slice |
| **Partition tombstone** | Data in a partition deleted | Deleting data by partition key |
| **Expired cell / TTL marker** | Value no longer live due to TTL | Expired session |

Exact physical deletion structures vary across versions and products. What matters is that a deletion marker carries a **scope** and **version precedence**, preventing stale records from appearing current.

### 4.3. Logical DELETE Does Not Mean Bytes Are Erased Immediately

~~~sql
DELETE FROM recent_activity
WHERE tenant_id = 'T-1'
  AND user_id = 'U-42'
  AND activity_id = 11111111-1111-1111-1111-111111111111;
~~~

A `DELETE` statement may be considered complete per the request's consistency level and acknowledgment, yet that does not prove:

- Every previously offline replica has received the delete.
- Every old SSTable has been rewritten.
- Disk usage dropped immediately.
- Backups, snapshots, external indexes, and exports no longer hold the data.

### 4.4. Tombstones Can Make Reads Expensive

Suppose a partition once held one million events, most of which were deleted via `DELETE` or expired by TTL. A query seeking 20 live events may have to scan past huge numbers of shadowed or expired entries to identify valid records.

Impacts can include:

- Elevated p95/p99 read latency.
- Higher CPU and I/O even when few rows are returned.
- Warnings on high tombstone reads, or timeouts per system thresholds.
- Increased compaction work and temporary disk footprint.

Not every query scans every tombstone: indexes, partition keys, clustering ranges, SSTable metadata, and engine optimizations can narrow the scope. Measure against actual queries to determine real impact.

## 5. LSM-Tree: How Writes, Deletes, Expirations, and Compaction Connect

In a **Log-Structured Merge-Tree** storage architecture, the system accepts new mutations without necessarily overwriting old on-disk files in place. Conceptual diagram:

~~~mermaid
flowchart TD
    W["WRITE / UPDATE / DELETE"] --> L["Commit log"]
    W --> M["Memtable"]
    M --> F["Flush"]
    F --> S1["New SSTable"]
    S1 --> C["Compaction"]
    S2["Old SSTables"] --> C
    C --> S3["Merged SSTable"]
~~~

Write paths, acknowledgment ordering, and replica distribution are more intricate than the diagram; its purpose is highlighting that **SSTables are typically immutable and merged later**.

### 5.1. Commit Log and Memtable

A write operation can be recorded in a recovery log and a memtable. When the memtable flushes, a new SSTable is created. `UPDATE` writes a newer version; `DELETE` writes deletion metadata.

### 5.2. Immutable SSTables Keep Old Data Around

Example for the same column:

~~~text
SSTable A: status = "PENDING"  @100
SSTable B: status = "PAID"     @200
Memtable:   tombstone          @300
~~~

Physically, the system may simultaneously hold value `@100`, `@200`, and tombstone `@300`. Logically, reads must honor tombstone `@300` so deleted data is not returned.

### 5.3. Read Path

Read model:

~~~text
1. Locate relevant data by partition/clustering key.
2. Inspect versions from memtable and relevant SSTables.
3. Reconcile write timestamps, tombstones, and TTLs.
4. Discard values that are no longer live.
5. Return valid data per consistency level and query.
~~~

Bloom filters, partition indexes, caches, and other optimizations can reduce how many files actually need reading. Thus, a **logical merge** does not mean scanning every SSTable of the table every time.

### 5.4. Compaction and Physical Reclamation

Compaction reads input SSTables, merges data, and writes new files. It can:

- Drop overwritten older versions when safe.
- Reclaim tombstones and expired values once conditions are satisfied.
- Reduce file counts or improve data layout, depending on strategy.
- Consume CPU, I/O, and temporary disk space.

**Compaction does not guarantee all tombstones are purged immediately**, because other SSTables may still contain older versions or replicas may not have received the delete yet. Reclamation decisions must preserve distributed data safety.

## 6. Expired TTLs Can Behave Like Deletion Markers

When a TTL-bearing value expires, the engine must keep older versions from resurfacing. Accordingly, in the Cassandra family, expired cells are logically handled similarly to tombstones during reads and cleanup.

### 6.1. Example: Updating a Value with TTL

~~~text
10:00: status = "PENDING" @100, TTL 60 minutes
10:10: status = "ACTIVE"  @200, TTL 10 minutes
10:20: ACTIVE version expires
~~~

After 10:20, the engine **must not revert to PENDING** simply because `PENDING` had a longer original lifetime. The newer write superseded the older version; the expiration marker prevents the older version from reappearing.

### 6.2. TTL, Write Timestamp, and Expiration Time Are Distinct Values

Do not apply a simplistic formula universally:

~~~text
expireAt = writeTimestamp + TTL
~~~

across every engine and scenario. Write timestamps reconcile versions. Expiration timestamps may be calculated from write receipt time and stored as separate metadata with specific resolution and clock rules. When clients supply historical or future write timestamps, **effective lifetime is not necessarily simple addition onto that timestamp**.

If policy mandates "delete 30 days after event occurrence," compute the **business deadline** and derive the remaining TTL from current wall time during writing, while also handling late-arriving events.

### 6.3. A Higher-Timestamp DELETE Can Shadow a Later-Arriving Write

~~~text
WRITE value="A" @100
DELETE          @300
WRITE value="B" @200   (request arrived after DELETE)
~~~

Under timestamp reconciliation, B can still be shadowed by tombstone `@300`. Request arrival order **cannot substitute for write timestamps** when reasoning about final state.

### 6.4. TTL Does Not Automatically Trigger Compensating Business Actions

Suppose a `Reservation` record has a 15-minute TTL. When it expires, that **does not automatically restock inventory**, call a refund API, or emit a reliable business event unless a dedicated mechanism is built.

A reservation workflow requires state, timeouts, idempotency, reconciliation, and explicit release actions. TTL can help clean up ephemeral records, but does not replace system orchestration.

## 7. gc_grace_seconds, Repair, and the Risk of Zombie Data Resurrection

In Cassandra, **`gc_grace_seconds`** relates to the safety window giving tombstones an opportunity to reach replicas that missed a `DELETE`. It is not a countdown guaranteed to erase physical bytes the moment those seconds elapse.

### 7.1. Zombie Resurrection Mechanics

State:

~~~text
Replica A: tombstone @200
Replica B: tombstone @200
Replica C: old data @100 (offline during delete)
~~~

If tombstones on A and B are purged too early, before C receives the delete, replica C can re-introduce value `@100`. This reappearance of deleted records is commonly called **zombie data**.

~~~mermaid
flowchart TD
    D["Data deleted: tombstone created"] --> O["Replica C misses delete"]
    O --> Q{"Does tombstone still exist when C returns?"}
    Q -->|Yes| R["Repair/reconciliation purges old version"]
    Q -->|Reclaimed too early| Z["Risk of old record resurrecting"]
~~~

### 7.2. What Role Does Repair Play?

**Repair** detects and synchronizes divergence across replicas. For deleted data, it propagates tombstones to replicas that missed updates while the tombstones are still retained.

When designing and operating:

- Determine how long a replica can stay offline.
- Schedule repairs aligned with the system's grace mechanism.
- Monitor whether repairs actually complete.
- Prepare runbooks for long-offline nodes and backup restores.
- Do not blindly lower grace solely to cut tombstone counts while ignoring replicas holding stale data.

Specific topologies, releases, or managed services may provide extra mechanisms for special situations; consult product documentation to pick safe settings.

### 7.3. Passing Grace Does Not Guarantee Tombstones Disappear

A tombstone past its grace window may still need to stay if other SSTables contain older data that dropping the tombstone would uncover. Compaction and SSTable overlap rules matter greatly here.

~~~text
Grace period elapsed
        +
Safe compaction and overlap conditions
        +
Properly managed replicas and repair schedule
        ↓
Tombstones/shadowed data can now be reclaimed
~~~

Do not interpret `gc_grace_seconds` as a deadline when disk usage drops. It is part of anti-resurrection safety and must be viewed in whole-system operational context.

## 8. Compaction Strategies Affect TTL and Tombstones

In LSM engines, the **compaction strategy** dictates which SSTables merge and when, affecting read amplification, write amplification, space amplification, and expiration cleanup.

| Common Strategy in Cassandra Family | Core Idea | Implications for TTL Data |
|---|---|---|
| **STCS – Size-Tiered** | Merges similarly sized SSTables | When old data merges and cleans up depends on compaction tiers |
| **LCS – Leveled** | Organizes levels with overlap bounds | Can improve some read paths, but write/compaction cost must be weighed |
| **TWCS – Time-Window** | Groups SSTables into time windows | Convenient for time-ordered append workloads with uniform TTL and rare old-record updates |

### 8.1. Why Is TWCS Useful for Time-Series Data with TTL?

If data is:

1. Written close to current time.
2. Assigned identical or fairly uniform TTLs.
3. Primarily append-only.
4. Rarely updating/deleting very old records.

then SSTables belonging to the same window can become **fully expired** after the retention period. Once safety conditions hold, reclamation can be much simpler than in SSTables mixing data of vastly different lifetimes.

### 8.2. When Do TWCS Benefits Diminish?

- The application continuously updates old records.
- Backfilling data from many past timestamps.
- Some columns have 1-hour TTL, others 1-year TTL, others no TTL.
- Late-arriving data using mismatched write timestamps.
- `DELETE` on old ranges or state mutations across many windows.

These cases mix data ages and versions inside SSTables, complicating cleanup. Do not choose TWCS **merely because a table has a timestamp column**; evaluate the actual write pattern.

### 8.3. Mixed TTLs Complicate Window-Based Reclamation

Suppose one SSTable holds:

~~~text
Record A: TTL 1 hour
Record B: TTL 30 days
Record C: no TTL
~~~

The SSTable cannot be treated as fully expired after one hour. One long-lived record can pin an entire SSTable filled with expired records, depending on compaction mechanics.

One option is separating **short-lived events** and **long-lived states** into distinct tables with tailored retention and compaction. That adds schema/index overhead and occasionally read-time merging, so base the choice on workload and benchmarks.

## 9. Partition Keys and TTL Must Be Designed Together

TTL does not by itself keep a partition small or evenly distributed. If years of events for one device sit under a single partition key, the combined live/expired/tombstone volume can grow huge and wide-range queries remain expensive.

### 9.1. Design Prone to Oversized Partitions

~~~text
partition key = deviceId
sort key      = eventTime
TTL           = 7 days
~~~

A device sends hundreds of thousands of events per day. TTL only defines logical expiration, while the partition can still accumulate huge cell counts and uncompacted SSTable versions.

### 9.2. Adding a Time Bucket to the Partition Key

~~~text
partition key = (tenantId, deviceId, dayBucket)
sort key      = (eventTime, eventId)
TTL           = 7 days
~~~

Advantages:

- Event counts per daily partition can be estimated.
- Single-day queries have clear boundaries.
- Separates historical slices and usually aligns better with time-series workloads.
- Combined with TTL, suitable compaction can reclaim space more cleanly.

Trade-offs:

- Multi-day queries must read multiple partitions and merge results.
- An ultra-hot device can still overload a single day's partition.
- Late events complicate some queries and retention policies.
- Cross-day pagination needs cursors carrying bucket information.

### 9.3. Time Buckets Are Not Automatic Shards

If one device emits 50,000 events/sec, adding `dayBucket` alone may not spread write load within the day. You may need sharding inside the partition key, such as:

~~~text
(tenantId, deviceId, dayBucket, shardNo)
~~~

Yet when reading chronologically, the application must fan out and merge multiple shards by sort key. **Write-dispersion** designs carry **merge-query** costs, so verify both sides.

## 10. Retention from Write Time or Event Time?

A requirement to "retain logs for 30 days" is underspecified without stating when the clock starts.

Suppose:

~~~text
Day 1: device generates event
Day 10: backend finally receives event due to offline device
Day 31: 30-day retention limit based on event time
~~~

If the backend sets a 30-day TTL on day 10, the record can remain live until day 40—longer than the event-time policy allows.

A design may define:

~~~text
deadline = eventTime + retentionDuration
remainingTTL ≈ deadline - currentServerTime
~~~

On day 10, remaining business lifetime is only about 21 days. When computing TTL, handle:

- Devices with wrong clocks or untrusted `eventTime`.
- Events arriving after the deadline has already passed.
- Database TTL units, resolution, rounding, and limits.
- Clock skew across application servers, coordinators, and replicas.
- Retention of backups and projections.

If data arrives already expired, the application can decline writing it to the detail table or route it to a policy-defined handling path. Do not try passing negative TTLs or arbitrarily assigning a large TTL.

### 10.1. TTL Does Not Replace System-Wide Deletion Management

Deletion policies sometimes mandate:

- Immediate profile erasure upon user request.
- Purging sensitive data across multiple tables, indexes, caches, and analytics systems.
- Revoking access once authorization ends.
- Managing backups, snapshots, and exports under retention rules.
- Audit logs and deletion reconciliation.

TTL only governs lifecycle where it is applied. It does not emit guaranteed events to synchronize all downstream systems.

## 11. Case Study: Storing Device Telemetry for 7 Days

Suppose a system has:

- 50,000 devices.
- Each device emits one event every 10 seconds at average load.
- UI queries the last 24 hours of history for a single device.
- Detailed logs have 7-day retention.
- Daily summaries must be kept for 2 years.
- Some devices send data hours late.

### 11.1. Load Estimation

One device generates:

~~~text
6 events/minute × 60 minutes × 24 hours = 8,640 events/day
8,640 events/day × 7 days = 60,480 events in 7 days
~~~

Fleet-wide:

~~~text
50,000 × 8,640 = 432,000,000 events/day
432,000,000 × 7 = 3,024,000,000 events in a 7-day window
~~~

These are **logical event counts**, before payload size, replica count, SSTables, compaction, tombstones, indexes, or late arrivals. You cannot deduce disk capacity solely from live event counts and TTL.

### 11.2. Daily Table Design

~~~sql
CREATE TABLE device_log_by_day (
    tenant_id text,
    device_id text,
    log_day date,
    event_time timestamp,
    event_id timeuuid,
    event_type text,
    message text,
    PRIMARY KEY (
        (tenant_id, device_id, log_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
~~~

Each day and each device gets its own partition. To fetch the last 24 hours across a day boundary, the application queries one or two partitions and merges them in order.

### 11.3. Example INSERT with TTL

~~~sql
INSERT INTO device_log_by_day (
    tenant_id, device_id, log_day,
    event_time, event_id, event_type, message
)
VALUES (
    'T-1', 'D-99', '2026-11-14',
    '2026-11-14T08:10:00Z', now(),
    'TEMPERATURE', '24.3 C'
)
USING TTL 604800;
~~~

`604,800 seconds` equals 7 days. The statement illustrates write-time TTL; if retention must be anchored to `event_time`, the ingestion service must compute remaining TTL.

### 11.4. Querying by Partition and Clustering Range

~~~sql
SELECT event_time, event_id, event_type, message
FROM device_log_by_day
WHERE tenant_id = 'T-1'
  AND device_id = 'D-99'
  AND log_day = '2026-11-14'
  AND event_time >= '2026-11-14T00:00:00Z'
  AND event_time <  '2026-11-15T00:00:00Z';
~~~

Ideally the query follows the partition key and clustering key. If the application needs a full week, it must read multiple daily partitions. Pagination must not load every event and slice 50 items in application memory.

### 11.5. Compaction and Late-Arriving Data

If events are primarily appended near real time with uniform TTLs, a time-window compaction setup is a candidate to benchmark. However, if devices frequently backfill old events or update old row states, TWCS benefits shrink.

A system can split:

~~~text
Device
  |
  v
Ingest with eventTime validation and idempotency
  |                                   |
  v                                   v
DeviceLogByDay (7-day TTL)     DailySummary (long retention)
  |
  v
Compaction + monitoring + repair
~~~

Aggregation must handle duplicates/late events, checkpoints, and reconciliation. If the aggregation pipeline stops for longer than 7 days and detailed logs expire via TTL, rebuild capability may be lost; hence retention must balance against recovery needs of dependent pipelines.

## 12. Tombstone Scans: Queries Returning Few Results Can Still Be Slow

A partition holds 2 million historical events, yet 99% have expired via TTL. An API needs the 20 newest live events. If live values sit behind huge numbers of expired entries in the queried range, the engine may have to inspect many tombstones before returning 20 rows.

Indicators include:

- Read p95/p99 latency rising with data age.
- Queries returning few rows while consuming high CPU, disk I/O, or bytes read.
- Excessive-tombstone warnings if the system emits them.
- Growing SSTable counts and compaction backlog.
- Disk usage not shrinking even though live data decreases.
- Specific partitions timing out while others remain normal.

**Do not jump to conclusions from a single symptom.** Broad queries, cache misses, hot partitions, replica skew, or poor index design can also cause slowness. Inspect metrics and profile specific access patterns before choosing a fix.

### 12.1. Improvement Options

| Situation | Potential Approach | Trade-off |
|---|---|---|
| Partition grows too large over years | Add day/hour bucket to partition key | Increases partitions read for long ranges |
| Time-ordered append, uniform TTL | Evaluate TWCS on real workload | Sensitive to old updates/backfills |
| Heavy granular `DELETE`s | Revisit lifecycle, retention, data model | May require changing access paths |
| One ultra-hot device | Sharding/queuing or rate limiting | Fan-out and merging on read |
| Long-lingering tombstones | Inspect compaction, overlap, grace, repair | Uncontrolled changes risk data resurrection |
| Query reads overly wide time range | Bound ranges, paginate, add read models | Changes API or business UX |

Forcing manual compaction or arbitrarily altering `gc_grace_seconds` can cause heavy load or data-safety risks; never treat them as free garbage collection.

## 13. Cost and Capacity Planning with TTL

Suppose you ingest **100 GB of logical data/day** with a **7-day TTL**. Do not size disk at exactly 700 GB and stop there. Account for:

- **Replication factor** and format overhead.
- **SSTables holding expired data** not yet purged.
- **Tombstones and old versions** left by `UPDATE`s.
- **Compaction space amplification** and temporary workspace.
- Commit logs, indexes, caches, or metadata files.
- Snapshots, repairs, streaming, backups, and data with different TTLs.

A rule-of-thumb mental formula:

~~~text
Provisioned capacity
  ≈ live data × replication factor
   + unreclaimed old data/tombstones
   + indexes and metadata
   + temporary compaction/repair headroom
   + policy-mandated backups/snapshots
~~~

This is not a universal billing formula for every provider. Capacity planning requires real measurements across multiple TTL and compaction cycles, leaving headroom for spikes or node/replica loss.

### 13.1. Read and Write Costs Span Multiple Stages

LSM engines offer an attractive initial write path for high throughput, yet work continues after acknowledgment:

~~~text
One logical mutation:
  write data
  + replicate across replicas
  + flush to SSTables
  + compact versions
  + handle TTL/tombstones
  + repair and backup when needed
~~~

Therefore, a benchmark that only writes fresh data for a few minutes cannot prove the system stays stable after weeks of TTL expirations and compactions.

## 14. Mistakes to Avoid

### "When TTL expires, the record vanishes from disk at that exact instant"

TTL controls **logical liveness**, while physical bytes are reclaimed when storage mechanics satisfy safety conditions. Disk usage does not drop immediately.

### "Use DELETE instead of TTL to erase faster"

`DELETE` creates tombstones and requires replica synchronization. It does not erase physical bytes instantly; large tombstone volumes can slow reads down further.

### "When a newer TTL expires, the older version reappears"

In reconciliation models like Cassandra's, an expired newer version must still shadow older versions to prevent resurrected stale values.

### "Write timestamp is the `event_time` column"

Time columns in the primary key or payload express business time. Write timestamp is version metadata assigned by the engine or provided by the client per product rules.

### "A client with a higher timestamp always represents valid state"

Higher timestamps can stem from skewed clocks or faulty replays. Version reconciliation does not replace business invariants, write authorization, or concurrency control.

### "Just set `gc_grace_seconds` to 0 to reduce garbage"

Lowering grace shrinks the protection window against replicas that missed deletes. If repairs and topology do not meet safety prerequisites, deleted data can resurrect. Never use arbitrary sample settings in production.

### "Once grace passes, tombstones must be gone"

Compaction also checks overlapping SSTables and related versions. Grace is not an absolute deadline for dropping disk usage.

### "Time-series with TTL should always use TWCS"

TWCS can fit append-only workloads with uniform retention. With old updates, late writes, or mixed TTLs, effectiveness must be verified.

### "TTL on a reservation automatically returns inventory"

TTL does not execute business actions on other records. You need timeout workflows, idempotent retries, reservation states, and reconciliation.

### "Partition keys do not matter because old data expires automatically"

Large or hot partitions still hinder scaling reads and writes. TTL and partitioning solve separate questions and must be designed together.

## 15. Checklist Before Designing a TTL-Enabled Table

| Question | Required Evidence |
|---|---|
| At what level does TTL apply? | Cells/tables and how `UPDATE` alters lifetimes |
| From what point is TTL measured? | Write, ingest, or event time; how late events are handled |
| What assigns write timestamps? | Coordinator/client, clock sync, replays, and future timestamps |
| At what scope is data deleted? | Cell, row, range, partition, and secondary projections |
| How long can a replica stay offline? | Grace period, repair schedule, node recovery runbook |
| How are live/expired rows distributed? | p50/p95/p99 rows/partition, tombstone ratio |
| Which compaction strategy fits? | Append-only vs. old updates, uniform vs. mixed TTLs |
| Are query paths explicit? | Partition key, clustering range, page size, and latency SLO |
| Are hot keys controlled? | Load/partition, quotas, sharding, and read fan-out |
| Does capacity planning include overhead? | Replicas, old SSTables, compaction, snapshots, backups |
| How is system-wide deletion managed? | Indexes, caches, analytics, exports, retention, and audits |
| Can data or reports be recovered? | Replay, backfill, checkpoints, restore, and reconciliation |

## 16. Testing TTL and Tombstones Under Realistic Load

A useful proof of concept must simulate the **full data lifecycle**, not just insert speed.

1. **Generate skewed workloads:** many normal devices, a few ultra-hot devices or tenants, large p99 payloads.
2. **Measure the write phase:** throughput, write p95/p99 latency, disk usage, SSTable counts, pending compactions.
3. **Wait through a TTL cycle in the test environment:** measure read latency and tombstone counts once data begins expiring.
4. **Observe compaction:** disk usage, file counts, write amplification, post-compaction read latency.
5. **Simulate late events, backfills, and retries:** verify remaining TTL calculation and absence of duplicates.
6. **Simulate controlled replica failures:** verify repair workflows and tombstones; never bypass safety rules in production.
7. **Compare candidates:** daily/hourly buckets, compaction strategies, retention classes, and query ranges on the same representative dataset.

Results must document when the system slows down, how expired data is reclaimed, which load regions run hot, and required incident runbooks. A benchmark showing fast initial inserts alone is insufficient to pick a model.

## 17. Practice Exercises

### Exercise 1 — Distinguishing Clocks

A device measures temperature at 08:00, loses connectivity, and sends it at 09:30. The backend finishes writing at 09:31. Policy requires deleting granular data 24 hours after measurement time.

Identify **event time**, **ingestion time**, **write timestamp**, **retention deadline**, and approximate remaining TTL at write time. Analyze handling if data arrives past the deadline or the device clock is wrong.

### Exercise 2 — Timestamps and Deletes

~~~text
WRITE value="A" @100
WRITE value="B" @300
DELETE           @400
WRITE value="C" @250
~~~

Under timestamp-based reconciliation, explain why C can still be shadowed even though the request arrived after `DELETE`. If one replica holds only B `@300` and never received the tombstone, what can happen if the tombstone is reclaimed too early?

### Exercise 3 — Slow Queries After TTL

A table has a 48-hour TTL, yet one partition once held millions of events. After several days, an API fetching 20 live events becomes several times slower while disk usage has not dropped. Explain the roles of **expired cells**, **tombstone scans**, **SSTables**, **compaction**, and **partition design**. Propose two improvements and state the trade-offs when reading across multiple days.

### Exercise 4 — Offline Replica and Repair

A cluster has three replicas; one replica stays offline for several days. Meanwhile, the other two replicas receive `DELETE`s. Describe the roles of **tombstones**, **`gc_grace_seconds`**, and **repair**. Analyze why setting grace too low risks data resurrection.

### Exercise 5 — Choosing Retention and Compaction

A system ingests two record types:

- Type A: append-only, 7-day TTL, rarely modified.
- Type B: frequently updates old data, 2-year retention.

Compare storing them in one table versus splitting tables; explain when TWCS fits and why backfills/old updates diminish its benefits.

### Exercise 6 — TTL Is Not a Workflow

A booking system stores a reservation record with a 10-minute TTL. When the hold expires, available capacity must be restored, yet clients may resend requests and jobs may retry.

Describe how to build an **idempotent expiration workflow**, capacity update conditions, and reconciliation mechanisms. Explain why setting a 600-second TTL on the reservation alone does not solve the business requirement.

## 18. Summary Table of Mechanisms

| Mechanism | Primary Function | Does NOT Automatically Guarantee |
|---|---|---|
| **TTL** | Value expires after duration | Instant disk reclamation or executing business actions |
| **Write timestamp** | Version precedence during reconciliation | Real-world chronological order or invariant-safe transactions |
| **Tombstone** | Records deletion to shadow old copies | Every replica received the delete or backups are gone |
| **Replication/repair** | Helps replicas receive and reconcile changes | Safety if repairs are skipped too long |
| **Compaction** | Merges SSTables, reclaims data when eligible | All tombstones vanish right when grace ends |
| **Partition/clustering key** | Organizes read paths and data distribution | Suitable TTL, consistency, or throughput automatically |
| **Retention workflow** | Controls data lifecycle system-wide | Replaceable by a single TTL setting |

The core takeaway is that **write timestamps govern version reconciliation; TTL defines when values expire; tombstones preserve deletion intent against stale copies; and the LSM-tree and compaction determine when physical bytes can be safely reclaimed**. Sound design must consider partition keys, late-arriving data, replication, repairs, and retention together to avoid zombie data, tombstone-slowed queries, or misestimated storage capacity.

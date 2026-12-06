# TTL, Tombstones, and Their Impact on Read and Delete Behavior

## 1. Why Is Deleting a Record in Cassandra Not Just Erasing Bytes?

In a Java application using Apache Cassandra, an operation like:

```sql
DELETE FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

may return success, and subsequent queries will no longer see that event. However, old data **has not necessarily been removed from all SSTables on disk**. Instead of erasing bytes in place immediately, Cassandra writes a **tombstone**: a deletion marker carrying a timestamp so other replicas know the old value must not reappear.

Similarly, TTL (time to live) makes a value **logically expire** after a duration, without immediately reclaiming disk space from old data. Once TTL expires, Cassandra treats the expired value like deleted data; compaction and safety rules determine when space can actually be reclaimed.

This leads to three distinct questions:

1. **When does a value stop appearing in read results?**
2. **When can a deletion marker be collected without resurrecting old data?**
3. **When is memory/disk space actually freed?**

These three points in time can be separated by wide intervals.

This lesson belongs to the **Cassandra Foundations** chapter of the `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` module: learning how Java accesses document, key–value, wide-column, and graph NoSQL models via MongoDB, Redis, Cassandra, and Neo4j while addressing consistency, transactions, indexing, scaling, and error handling. The focus here is **TTLs, tombstones, and read/delete behavior in Cassandra's distributed LSM/SSTable storage model**.

After studying this lesson, you will be able to explain and apply:

- `USING TTL`, `default_time_to_live`, `TTL(column)`, and when a value expires.
- Differences between **cell tombstones**, **row deletions**, **partition deletions**, and **range tombstones**.
- Why writing `null` or deleting a single column also creates tombstones.
- How the read path reconciles stale values and deletion markers across SSTables and replicas.
- The role of `gc_grace_seconds`, repair, and compaction against **zombie resurrection**.
- Designing time-series/TTL models, conditionally choosing TWCS, and minimizing tombstone scanning.
- Using Cassandra Java Driver 4.x to write/read TTLs, classify results, and test failures.

## 2. Core Mental Model: Cassandra Uses an LSM, Memtable, and Immutable SSTables

A typical Cassandra write path:

```mermaid
flowchart TD
    J["Java Driver"] --> C["Coordinator"]
    C --> R["Replica write path"]
    R --> L["Commit log"]
    R --> M["Memtable"]
    M -->|Flush| S1["SSTable A - immutable"]
    S1 --> COMP["Compaction"]
    S2["SSTable B - immutable"] --> COMP
    COMP --> S3["New SSTable"]
```

SSTables are immutable files in the storage engine. When data is updated or deleted, Cassandra does not edit bytes in place across every old SSTable. Versions of values and deletion markers with timestamps may reside across separate SSTables.

Example:

```text
SSTable A: name = "Lan"   @ timestamp 100
SSTable B: name = "Minh"  @ timestamp 150
SSTable C: tombstone(name) @ timestamp 200
```

A valid read must reconcile versions and deletion markers so it never returns `Lan` or `Minh` when a newer tombstone exists.

This is the foundation of **timestamp-based last-write-wins and deletion reconciliation**. It differs from a `DELETE` in a database holding a single mutable copy on disk, and differs from Redis `DEL` with its own in-memory lifecycle and freeing behavior.

### 2.1. A Tombstone Is an Informational Record

A tombstone is not a "bug" or "junk" that can simply be discarded immediately. It records that a specific scope of data was deleted at a given timestamp.

In a multi-replica cluster, tombstones must also be propagated and reconciled so a temporarily offline replica cannot bring old data back.

### 2.2. An Empty SELECT Result Does Not Mean Empty Disk

A partition might return zero rows while multiple SSTables still hold stale data and tombstones. Disk usage, tombstones scanned, and compaction pressure can grow even as the count of "live" rows drops.

Therefore, **logical visibility**, **garbage-collection eligibility**, and **physical space reclamation** must be monitored separately.

## 3. What Is TTL and at What Level Does It Apply?

TTL is a lifetime in **seconds** attached to written data. In Cassandra CQL, TTL applies to **written non-primary-key values**—it is not an independent "physical timer" attached per row that guarantees purging the whole record at an exact millisecond.

Example:

```sql
INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES (
    'U-101', 'Lan', '0900000001'
) USING TTL 3600;
```

Here, the written values carry a 3,600-second TTL under Cassandra rules. After that lifetime, the values are considered expired and are not returned as live values.

### 3.1. TTL Is Not a Delay Before Writing

`INSERT ... USING TTL 3600` still writes immediately along the normal write path. TTL only sets the **expiration time** of the values—it is not a delayed job or scheduled message emitted an hour later.

### 3.2. Partition Keys and Clustering Keys Do Not Carry TTL Like Regular Cells

Primary key columns identify partitions and clustering rows; you do not attach TTL directly to a key column like a regular column. Once all live data in a logical row expires, the row stops appearing in SELECTs, though metadata, deletion markers, and physical history may linger.

### 3.3. Counters Do Not Support TTL the Same Way

Counter tables/columns in Cassandra follow special rules and do not support `USING TTL` on counter mutations like regular data. If you need time-windowed counters, design **time-bucketed partitions** and table/partition retention instead of expecting TTL on counters.

### 3.4. TTL Uses Seconds, Not Milliseconds

```sql
USING TTL 60      -- 60 seconds
USING TTL 3600    -- 1 hour
USING TTL 86400   -- 1 day
```

A Java API accepting `Duration.ofMillis(500)` must never silently pass 500 as TTL, as that becomes 500 seconds. Validate resolution and rounding rules.

## 4. Creating an Illustrative Table and Inspecting TTL

Example event table by account and bucket:

```sql
-- Assumes keyspace nosql_lab has been created for the environment.
CREATE TABLE IF NOT EXISTS nosql_lab.events_by_account (
    account_id text,
    bucket text,
    event_id bigint,
    event_type text,
    payload text,
    created_at timestamp,
    PRIMARY KEY ((account_id, bucket), event_id)
) WITH default_time_to_live = 0
  AND gc_grace_seconds = 864000;
```

Access model:

- Partition key combines `account_id` and `bucket` to distribute data.
- Clustering key is `event_id` to identify rows within a partition.
- `event_type`, `payload`, and `created_at` are values subject to TTL.
- `default_time_to_live = 0` indicates the table has no default TTL.
- `gc_grace_seconds = 864000` equals **10 days**; a common default used for illustration, **not an automatic recommendation for every table**.

Write an event with TTL:

```sql
INSERT INTO nosql_lab.events_by_account (
    account_id, bucket, event_id,
    event_type, payload, created_at
) VALUES (
    'A-101', '2026-11', 1001,
    'LOGIN', '{"device":"mobile"}',
    '2026-11-29T08:00:00Z'
) USING TTL 7200;
```

Query the value and remaining TTL:

```sql
SELECT event_type,
       TTL(event_type) AS event_type_ttl,
       WRITETIME(event_type) AS event_type_writetime
FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

`TTL(event_type)` returns **remaining seconds** when the value has a TTL, not an ISO-8601 expiration timestamp. For live values with no TTL, `TTL` usually returns `null`. `WRITETIME(event_type)` reflects the write timestamp used in reconciliation in microseconds; it is **not a guaranteed business createdAt**.

For queries right near TTL expiration, a value may still be live during request A and expired before request B. Never treat a `TTL()` reading as a hard schedule substitute for explicit business deadlines.

## 5. Per-Write TTL vs. Table `default_time_to_live`

Cassandra allows specifying TTL per write statement or as a table-level default.

### 5.1. INSERT with Explicit TTL

```sql
INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES (
    'U-202', 'Minh', '0911111111'
) USING TTL 600;
```

The regular values in this mutation receive expiration per the chosen TTL; do not treat this as a backup/restore policy or an exact-second disk wipe job.

### 5.2. UPDATE Writing Only One Column with a New TTL

```sql
UPDATE nosql_lab.user_profiles
USING TTL 120
SET phone = '0922222222'
WHERE user_id = 'U-202';
```

This rewrites `phone` with roughly a 120-second TTL. It **does not automatically extend** the TTL of `display_name` since that column is absent from the mutation.

If `display_name` stays live after `phone` expires, the logical row still exists with `display_name`. Once all live values expire, reads of that row return nothing.

### 5.3. Table Default TTL

```sql
ALTER TABLE nosql_lab.events_by_account
WITH default_time_to_live = 604800;
```

Once enabled, writes omitting an explicit TTL use the table default per Cassandra rules. **Do not think ALTER backfills TTL onto all existing data**: pre-existing rows must be evaluated separately.

Notably, a write specifying `USING TTL 0` **omits TTL for those newly written values**, even when the table defines a default TTL under modern CQL semantics. Include this in writer policies; a writer forgetting TTL or explicitly passing TTL 0 can leave records alive longer than intended.

### 5.4. Distinguishing Table Default TTL from Business Retention

Having `default_time_to_live = 604800` does not prove the entire system purged all personal data after exactly 7 days: snapshots/backups and SSTables may retain older copies longer, and writes with custom TTLs, TTL 0, or non-expiring keys must all be inventoried.

For legal retention compliance, supplement with backup, tombstone, audit, and physical-erasure verification policies.

## 6. Overwriting a Column Can Change Only That Column's TTL

Suppose a row contains:

```text
event_type    = LOGIN, 50 seconds TTL remaining
payload       = {...}, 50 seconds TTL remaining
created_at    = timestamp, 50 seconds TTL remaining
```

The application executes:

```sql
UPDATE nosql_lab.events_by_account
USING TTL 300
SET payload = '{"device":"desktop"}'
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

Only the newly written `payload` receives the new TTL from this statement. After ~50 seconds, `event_type` and `created_at` expire while `payload` remains live. A domain event can degrade into a **row missing required attributes**.

Lessons:

1. If the **entire aggregate must expire together**, structure writes so no single column accidentally outlives others.
2. Never assume a "row-level TTL" behaves like a single atomic object if the app updates individual columns on separate schedules.
3. When Cassandra acts as a projection, consider storing an **absolute expires_at** and checking it on reads alongside physical TTL.
4. When records share a uniform lifetime by event time, model with matching buckets and compaction strategies.

### 6.1. Rewriting the Same Value Is Still a Mutation

`UPDATE SET payload = oldPayload` does not preserve the old TTL. A new write alters both the write timestamp and TTL of that value; "touch to refresh" logic must be designed deliberately rather than confused with reading.

### 6.2. Why Cache Refresh Logic Should Not Be Applied Blindly to Authoritative Tables

A service might execute:

```text
READ session state
UPDATE last_seen USING TTL 1800
```

If other columns carry their own unrefreshed TTLs, the row can retain `last_seen` while losing `ownerId` or `permissions`, breaking business logic. Either rewrite the whole aggregate or separate ephemeral session expiration metadata from durable profiles.

## 7. TTL = 0, Missing Values, and Null Fields

Three frequently confused cases:

| Mutation | Approximate semantics | Risk |
| --- | --- | --- |
| `USING TTL 0` | Writes new values **with no TTL** | Data may outlive retention limits |
| Omitting a column in UPDATE | Leaves that column untouched | Its existing TTL keeps counting down |
| `SET column = null` or `DELETE column` | Marks the column value deleted in CQL | Generates a tombstone instead of "leaving unchanged" |

Example:

```sql
UPDATE nosql_lab.user_profiles
SET phone = null
WHERE user_id = 'U-202';
```

In Cassandra, assigning `null` to a regular column typically **deletes that column's value**, producing a deletion marker; it is not like storing a `null` field in MongoDB BSON.

### 7.1. Java Driver Distinguishes NULL from UNSET

In Cassandra Java Driver 4.x, binding **NULL** vs. **UNSET** has different mutation semantics:

- `setToNull(index)`: sends CQL null, creating a tombstone for that column.
- `unset(index)`: omits updating that parameter in supported statements, leaving the column unchanged.

Do not apply `UNSET` arbitrarily to primary keys or required predicates: server/driver rules constrain where it is valid.

Example profile update:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.user_profiles " +
    "SET display_name = ?, phone = ? " +
    "WHERE user_id = ?"
);

BoundStatementBuilder b = ps.boundStatementBuilder();
b.setString(0, "New Lan");
b.unset(1);              // Do NOT touch phone.
b.setString(2, "U-202");

session.execute(b.build());
```

Replacing `unset(1)` with `setToNull(1)` deletes `phone` and emits a tombstone. A PATCH DTO omitting `phone` must never be blindly mapped to `null`.

### 7.2. MISSING/NULL in REST Does Not Map Directly to Cassandra

A JSON API might treat "omitted field" as keep unchanged and "`null`" as clear. The Cassandra adapter must translate cleanly to **UNSET** vs. explicit deletion—never letting a serializer convert default null fields into storms of tombstones that degrade reads.

## 8. Does TTL Expiration Issue a New DELETE When Time Runs Out?

No periodic job fires a fresh `DELETE` statement per value. TTL/expiration metadata is stored alongside the data; once expiration passes, the cell is treated as **no longer live** and handled equivalently to a deletion marker during reconciliation and compaction.

This has three consequences:

1. SELECT does not return expired values per TTL semantics, even before old SSTables are compacted.
2. Expired data continues occupying disk and adding scan/compaction cost.
3. Tombstones/expired cells must still be retained long enough under safety rules so stale replicas do not resurrect old data.

### 8.1. Conceptual Timeline

```text
t0          t0 + TTL                 + gc_grace + compaction
|----------------|-----------------------------|
   live value       TTL expired, not live        eligible for cleanup
                    marker/old bytes remain      when safety rules pass
```

This is a conceptual timeline, **not a precise physical deletion schedule**. Passing the grace period is only **one prerequisite**, not a trigger forcing immediate disk shrinkage.

### 8.2. TTL and DELETE Both Lead to Tombstones from Different Causes

- TTL: a value is **scheduled to expire at write time**.
- DELETE: the application/operator **explicitly issues a delete mutation**.
- Null update: normally a **cell-deletion mutation**.
- Range/partition deletion: deletes across a **selected key scope** rather than individual cells one by one.

Maintain audit logs/operation IDs if you need to know **why** a row disappeared. An empty SELECT alone does not distinguish the cause.

## 9. Tombstone Types and Scopes of Impact

In Cassandra, tombstones can mark data at several granularities:

| Kind / Scope | Example | Meaning |
| --- | --- | --- |
| **Cell tombstone** | `DELETE phone` or `SET phone = null` | Deletes one column value |
| **Row tombstone** | `DELETE` a row by full primary key | Deletes cells belonging to the row |
| **Partition tombstone** | `DELETE` entire partition by partition key | Deletes all data in the partition |
| **Range tombstone** | Delete a slice of clustering rows under supported conditions | Marks a clustering range deleted |
| **Expired cell / tombstone** | TTL-expired value | Value no longer live; requires safe GC |
| **Collection element tombstone** | Deleting a list/map/set item via supported mutation | Deletion marker for element or collection representation |

Different cases produce different tombstone counts and read penalties. Partition size, SSTable spread, collection type, and compaction govern actual impact.

### 9.1. Example: Deleting One Column

```sql
DELETE payload
FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

`event_type` can still be live. A SELECT reading only `event_type` sees the row, while `payload` is null/absent. This **does not delete the entire event**.

### 9.2. Deleting an Entire Row

```sql
DELETE FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
  AND event_id = 1001;
```

A row deletion enters the write path without forcing Cassandra to immediately rewrite every SSTable containing old cells.

### 9.3. Deleting an Entire Partition

```sql
DELETE FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11';
```

When the CQL table/primary key permits partition deletion as above, all clustering rows in that partition are affected. Never use this command intending to "delete a single event," as it wipes an entire month of account history.

### 9.4. Range Tombstones

DELETE statements specifying clustering ranges allowed by CQL/primary key constraints generate range tombstones. In a wide partition with many deleted ranges, reading a slice may have to reconcile numerous markers. Do not expect the cost of a small single-point DELETE.

## 10. Why Must Cassandra Retain Tombstones Across Replicas?

Assume replication factor **RF=3**:

```text
Initially:
Replica A: value X @ timestamp 100
Replica B: value X @ timestamp 100
Replica C: value X @ timestamp 100

Deleted while C is unreachable:
Replica A: tombstone X @ timestamp 200
Replica B: tombstone X @ timestamp 200
Replica C: value X @ timestamp 100 (stale)
```

If A and B physically purge the tombstone too early and C comes back holding X, the system has lost proof that X was deleted. During reconciliation, stale X risks **coming back to life** (*zombie resurrection*).

The newer tombstone timestamp prevents the old value from winning reconciliation—as long as the marker remains alive and reaches all relevant replicas.

### 10.1. Business Cases Where Zombies Matter

- Revoked access permissions accidentally restored.
- Deleted tokens reappearing.
- Cancelled orders showing up again.
- Events deleted by user request returning after repair/failover.
- Purged personal data resurfacing.

Thus, "purging tombstones to speed things up" can escalate a performance tuning hack into a **correctness and privacy breach**.

## 11. `gc_grace_seconds`: Protection Window for Deletion Propagation

`gc_grace_seconds` is a table-level setting, typically defaulting to **864000 seconds = 10 days** in Cassandra.

```sql
ALTER TABLE nosql_lab.events_by_account
WITH gc_grace_seconds = 864000;
```

It sets the grace period before a tombstone becomes eligible for garbage collection. It does **not** mean:

- Deletion markers remain for exactly 10 days and **definitely** vanish on day 10.
- Record TTL gets an extra 10 days before logical expiration.
- Repair is unnecessary because grace exists.
- Setting it to 0 is always safe.
- Old data is wiped from every replica right after a write ACK.

### 11.1. Grace Is Necessary, Not Sufficient, for Purging

A tombstone can be dropped only when:

1. It has aged past `gc_grace_seconds`.
2. Compaction processes the relevant SSTable.
3. Dropping the marker will not resurrect older data hiding in another SSTable.
4. Repaired/unrepaired SSTable rules and related compaction options are satisfied.

Consequently, a tombstone older than 10 days can linger much longer. **Never use grace expiration as a deterministic disk-reclamation forecast.**

### 11.2. Grace Must Align with Repair Schedules and Max Downtime

If a replica stays offline longer than grace, markers may already be purged elsewhere; when that node rejoins with stale data, zombie risk arises.

Operational rule:

> Repairs and offline-node handling must complete frequently enough, with safety margin, so every relevant replica receives deletions before markers become eligible for eviction.

Never schedule repair intervals equal to `gc_grace_seconds` expecting every job to finish on the dot; leave **buffer for failures, repair duration, multi-DC latency, node replacements, and backlogs**.

### 11.3. Do Not Slash `gc_grace_seconds` Just Because One Query Scans Many Tombstones

Lowering grace makes markers eligible for earlier purge, yet:

- It does not fix whatever is creating excessive tombstones.
- It does not guarantee compaction runs right away.
- It strips protection from offline replicas.
- It can cause zombies if repair and consistency operations fail to keep up.

Especially avoid internet "tips" recommending `gc_grace_seconds = 0` on multi-replica tables with explicit deletes and node-failure risk. Certain TTL-only, immutable time-series cases can consider shorter grace, only after auditing the **entire failure model, repair cadence, and compaction behavior**.

## 12. Repair and Hinted Handoff Are Not Unconditionally Interchangeable

Cassandra has synchronization recovery mechanisms such as hinted handoff and anti-entropy repair depending on version/topology.

- **Hints:** help briefly disconnected replicas catch missed mutations within configured windows/limits.
- **Repair:** reconciles replica divergence via repair protocols, vital to operational schedules and preserving deletions.
- **Read reconciliation / read repair:** can help fix inconsistencies observed on reads per version semantics and consistency level, **never replacing** scheduled repair for unread data.
- **Replica replacement / bootstrap:** must follow safe ops procedures so stale data is not reintroduced.

Never claim "hints are on, so tombstones never need grace" or "high read traffic repairs the whole cluster automatically."

### 12.1. Consequences When a Replica Is Absent Too Long

```text
Day 0:   X written to A, B, C
Day 1:   C goes offline
Day 2:   DELETE X -> tombstone on A, B
Day 13:  Marker passes grace and may be dropped by compaction
Day 15:  C returns with stale X, without safe repair/rebuild
```

This illustrates **zombie** risk; whether data actually resurrects depends on remaining markers, purge timing, repair, and reconciliation. The lesson is never to let a node remain down past grace and simply rejoin the cluster as if nothing happened.

## 13. Read Path: Why Can Reads Be Expensive Even When Few Rows Return?

A Cassandra query does not just open a file containing the latest value. It may have to:

1. Locate partitions/clustering ranges via primary key or valid plan.
2. Read from memtables and all relevant SSTables.
3. Reconcile multiple value versions and tombstones by timestamp.
4. Filter out TTL-expired values.
5. Merge replica responses per consistency level if needed.
6. Return **only live data** matching query projection and predicates.

If a partition holds thousands of TTL-expired events, a SELECT returning only 10 live events may still scan through large numbers of tombstones to find those 10 rows.

### 13.1. Partition-Key Queries Are Not Immune to Tombstone Scans

```sql
SELECT event_id, event_type
FROM nosql_lab.events_by_account
WHERE account_id = 'A-101'
  AND bucket = '2026-11'
LIMIT 10;
```

`LIMIT 10` caps **output rows**, not Cassandra's physical cell processing. If many deleted or expired rows sit ahead of live rows in clustering order, the read scans past lots of discarded entries.

### 13.2. Wide Partitions + TTL Are a Classic Bottleneck

```text
Partition A-101 / 2026-11:
  1,000,000 old events, mostly TTL expired
  50 live events
Query: SELECT ... LIMIT 20
```

Cassandra may process vast numbers of deletion markers/versions before gathering 20 live events. Read latency and disk I/O spike even for tiny payloads.

Cap partition size, select appropriate buckets, retention, and compaction—do not simply crank up read timeouts to hide the issue.

### 13.3. Tombstones Do Not Make Weak Consistency Levels Safe

A `LOCAL_ONE` read can hit a replica that has not received the latest deletion under replication/repair lag. `LOCAL_QUORUM` improves reconciliation odds given suitable RF, yet **cannot rescue unsafely purged markers or zombies**.

Consistency level, write CL, timestamps, and repair all work together; never assume "setting QUORUM guarantees 100% physical deletion and safety."

## 14. Practical CQL: Reading, Writing, Deleting, and Indirectly Observing Tombstones

To try the `user_profiles` examples, create a test table:

```sql
CREATE TABLE IF NOT EXISTS nosql_lab.user_profiles (
    user_id text PRIMARY KEY,
    display_name text,
    phone text,
    updated_at timestamp
) WITH default_time_to_live = 0
  AND gc_grace_seconds = 864000;
```

Seed rows **with and without TTL**:

```sql
INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES ('U-301', 'Lan', '0900000000')
USING TTL 120;

INSERT INTO nosql_lab.user_profiles (
    user_id, display_name, phone
) VALUES ('U-302', 'Minh', '0911111111');
```

Inspect:

```sql
SELECT user_id, display_name, phone,
       TTL(display_name) AS name_ttl,
       TTL(phone) AS phone_ttl
FROM nosql_lab.user_profiles
WHERE user_id IN ('U-301', 'U-302');
```

Observations:

- U-301 shows remaining TTL for written values.
- U-302 has no TTL; `TTL(...)` generally returns null for non-expiring live values.
- Once TTL passes, U-301 disappears if no live regular/static values remain.
- U-301 disappearing from SELECT must not be mistaken for "all disk space freed."

### 14.1. Comparing Column Update vs. Deletion

```sql
UPDATE nosql_lab.user_profiles
USING TTL 300
SET phone = '0922222222'
WHERE user_id = 'U-301';

DELETE phone
FROM nosql_lab.user_profiles
WHERE user_id = 'U-302';
```

One operation **rewrites phone with a new TTL**, while the other **writes a deletion marker for phone**. Later queries might see missing phone values at different times, yet intent and metadata timelines differ completely.

### 14.2. Queries Do Not Return Tombstones as Ordinary Rows

CQL SELECT returns reconciled logical data; there is no universal system table where `SELECT *` displays individual cell tombstones like app rows.

Investigating tombstones requires combining **logs, metrics, tracing, and version-appropriate sstable/nodetool utilities**, never guessing solely from `cqlsh` output.

## 15. How Does Compaction Reclaim Disk Space?

**Compaction** merges SSTables to collapse overlapping versions, apply timestamp reconciliation, and discard obsolete data and markers when safe.

```mermaid
flowchart LR
    A["SSTable A - old value"] --> C["Compaction"]
    B["SSTable B - newer tombstone"] --> C
    C --> E{"Past grace + safe to drop?"}
    E -->|No| K["Retain needed marker"]
    E -->|Yes| D["Drop obsolete data/marker"]
```

Compaction does not simply see a tombstone "older than 10 days" and wipe everything with matching timestamps. A marker may be **shadowing an older value sitting in another SSTable not included in that compaction task**.

### 15.1. Key Conditions for Purging Tombstones

- The tombstone has passed the table's `gc_grace_seconds`.
- An eligible compaction inspects the marker alongside the obsolete data.
- Dropping the marker poses no risk of resurrecting stale data from other SSTables.
- Repaired/unrepaired SSTable rules and compaction options (e.g., only purging repaired tombstones if enabled) are satisfied.

Thus **passing grace does not equal physical deletion**.

### 15.2. Do Not Blindly Trigger Major Compaction Whenever Tombstones Appear

Major compaction causes heavy, prolonged I/O, increases write amplification, creates huge SSTables, and disrupts compaction strategies. Never run `nodetool compact` across all nodes automatically just to "clear tombstones now."

Diagnose the partitions/queries creating markers, check compaction backlogs, strategy choices, repair status, and disk headroom before intervening.

### 15.3. Distinguishing Disk Used from Live Data

A table's live row count can plummet after TTL expiration while disk usage stays flat because old SSTables await compaction. Snapshots and backups can also retain old files. Capacity SLOs must track **disk usage curves, compaction output, and backup retention**, not just `count(*)`.

## 16. Choosing a Compaction Strategy by Workload

Cassandra supports several compaction strategies whose suitability depends on deployment version.

| Strategy | Workloads typically considered | TTL / tombstone notes |
| --- | --- | --- |
| **STCS** (Size-Tiered) | Write-heavy / non-time-partitioned workloads | Large/small SSTables and markers can linger until similarly sized tiers merge |
| **LCS** (Leveled) | Read-heavy, update/delete workloads | Write amplification trade-off; benchmark under tombstone load |
| **TWCS** (TimeWindow) | Nearly immutable time-series with uniform TTL | Can drop entire expired SSTables cleanly when windows and data align |
| **UCS** (Unified, where supported) | Diverse workloads, recommended for many cases in modern Cassandra | Review version/options and benchmark; never assume TWCS always wins |

No strategy turns deleted data into instant disk reclamation. Choose based on **partition model, update/delete ratio, TTL, read patterns, disk, and I/O**.

### 16.1. Why Does TWCS Suit Time-Series with TTL?

Suppose events arrive chronologically with a uniform 30-day TTL. Grouping writes generated in the same time window into the same SSTables lets values expire together, enabling compaction to **drop entire SSTables** safely.

```text
Day 01 window: all data TTL ~30 days
Day 02 window: all data TTL ~30 days
...
Day 31: window 01 is fully expired and eligible to drop
```

The ideal pattern is **append-only/immutable**: avoid updating old events repeatedly or mixing wildly different TTLs inside the same partition.

### 16.2. Illustrative TWCS Configuration

```sql
ALTER TABLE nosql_lab.events_by_account
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
```

**Never copy a 1-day window blindly to every workload.** Choose window sizes based on TTL, ingestion rate, SSTable counts, file sizes, and Cassandra version guidelines. Changing strategy on an existing table may leave existing SSTables organized differently than expected.

### 16.3. When Does TWCS Perform Poorly?

- Late writes / backfilling historical data into current memtables.
- Injecting old write timestamps via uncontrolled `USING TIMESTAMP`.
- Repeatedly updating older events.
- Mixing non-expiring values with 30-day TTL data.
- Varying TTLs preventing an entire SSTable from expiring together.
- Read repair / replica sync pulling old data into SSTables of a newer window.
- Wide partitions spanning multiple windows with tombstones shadowing values in older SSTables.

TWCS is strong for expiring time-series data, **not universal advice for every table with TTL**.

### 16.4. Avoid `unsafe_aggressive_sstable_expiration` Tuning Tricks

Some TWCS options relax safety checks when dropping expired SSTables. Flags like `unsafe_aggressive_sstable_expiration` are named "unsafe" because they can drop data/tombstones even when still needed relative to other SSTables.

Never enable it solely to relieve disk pressure without rigorous analysis, backup/rollback plans, and operational sign-off. It introduces a **correctness/data-loss risk**, not merely a speed tweak.

## 17. TTL, Write Timestamps, and Clocks: Three Concepts to Separate

Cassandra reconciles data versions using **write timestamps**, usually in microseconds. TTL defines the **lifetime** attached to a written value, and expiration relies on metadata/time across replicas.

Three common fields:

| Value | Function | Does not prove |
| --- | --- | --- |
| `WRITETIME(column)` | Mutation timestamp for reconciling values | Not an absolute business timestamp or multi-node commit time |
| `TTL(column)` | Remaining lifetime seconds of the value | Not a millisecond-accurate legal deadline |
| Domain-stored `created_at` | Event creation time per app contract | Does not guarantee Cassandra commits in that order |

### 17.1. What Can Clock Skew Cause?

If nodes or clients have skewed clocks or writers supply bad timestamps:

- A write with an older timestamp loses to newer values/tombstones.
- A delete mutation with an unexpected timestamp can hide newer data or be overwritten by newer writes.
- Expiration/TTL metadata can produce baffling boundary behavior.
- Event time diverges from mutation order.

Clock synchronization, restricting custom timestamps, and failover tests are vital. **Never use `USING TIMESTAMP` pretending you can safely backdate deletes** without understanding reconciliation.

### 17.2. Very Long TTLs and the Year-2038 Boundary

Cassandra versions and storage formats have expiration timestamp representation limits documented around the **2038** boundary and TTL overflow options.

Never configure multi-decade TTLs assuming they are universally accepted; verify **server version, maximum expiration time, and overflow policy**. Long-retention data belongs under explicit retention contracts and storage models rather than huge TTLs on hot tables.

## 18. Java Driver 4.x: Connecting and Preparing Statements with TTL

Example using Cassandra Java Driver 4.x, `com.datastax.oss.driver.api` package. Assumes an existing `CqlSession` configured with contact points, local datacenter, credentials/TLS, and keyspace.

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.consistency.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.time.Duration;
```

INSERT using TTL as a **query parameter**:

```java
PreparedStatement ps = session.prepare(
    "INSERT INTO nosql_lab.user_profiles " +
    "(user_id, display_name, phone) " +
    "VALUES (?, ?, ?) USING TTL ?"
);

int ttlSeconds = Math.toIntExact(
    Duration.ofMinutes(15).getSeconds()
);

BoundStatement bound = ps.bind(
    "U-401",
    "Lan",
    "0900000000",
    ttlSeconds
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
);

session.execute(bound);
```

Notes:

- Share one open `session` across the application lifecycle rather than creating it per HTTP request.
- Convert `Duration` to **seconds** and validate int/TTL bounds.
- `LOCAL_QUORUM` makes sense when replication/datacenter are configured; it does not replace repair or durability contracts.
- `execute` returning without exception **does not prove all replicas persisted permanently**.
- For writes whose TTL is relative to execution time, avoid marking statements idempotent when retries would **extend TTL / shift timestamps** against business intent.

### 18.1. Validating TTL in Java APIs

```java
static int validateTtlSeconds(Duration ttl) {
    if (ttl == null || ttl.isNegative() || ttl.isZero()) {
        throw new IllegalArgumentException(
            "TTL must be positive"
        );
    }

    long seconds = ttl.getSeconds();
    if (seconds <= 0 || seconds > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
            "TTL out of supported range"
        );
    }

    if (ttl.getNano() != 0) {
        throw new IllegalArgumentException(
            "TTL must be whole seconds"
        );
    }

    return Math.toIntExact(seconds);
}
```

This check only ensures **whole-second Duration within Java int range**; it does not prove every Cassandra version accepts the resulting expiration timestamp. The adapter also needs domain max-TTL limits and server error handling.

## 19. Java Driver: Reading `TTL(column)` Safely Without Confusing No-TTL and 0

```java
PreparedStatement ps = session.prepare(
    "SELECT display_name, " +
    "TTL(display_name) AS ttl_seconds, " +
    "WRITETIME(display_name) AS write_time " +
    "FROM nosql_lab.user_profiles " +
    "WHERE user_id = ?"
);

Row row = session.execute(
    ps.bind("U-401").setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    )
).one();

if (row == null) {
    // No live row returned by this read.
} else {
    String name = row.getString("display_name");

    Integer remaining = row.isNull("ttl_seconds")
        ? null
        : row.getInt("ttl_seconds");

    Long writeTimeMicros = row.isNull("write_time")
        ? null
        : row.getLong("write_time");

    // remaining==null: no TTL returned for this value.
    // Do not treat writeTimeMicros as a business createdAt.
}
```

Distinguish:

- **Null row:** no live row at read time (never written, deleted, or TTL expired).
- **Null column:** no live value in that column or never stored.
- **Null TTL value:** live value without TTL, or function returns null for null column; inspect the **column value** too.
- **TTL > 0:** remaining seconds; not a nanosecond SLA guarantee.
- **WRITETIME:** reconciliation metadata, not server ACK time.

### 19.1. Avoid Returning `NOT_FOUND` on Server Timeouts

If `session.execute` throws timeout or unavailable, never map it to `Optional.empty()`. That is an **unknown read outcome**, not proof the row does not exist.

Likewise, an empty read at low CL during replica lag cannot substitute for consistent/versioned read contracts.

### 19.2. Paging and Tombstones

The Cassandra driver supports paging over result sets. Paging bounds how many live rows are fetched per hop; it **does not eliminate server-side tombstone scans**. Never crank page size unboundedly or permit full scans of huge partitions just because an API wants "everything."

## 20. Java Driver: Updating One Field with TTL While Keeping Others

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.user_profiles " +
    "USING TTL ? SET phone = ? " +
    "WHERE user_id = ?"
);

BoundStatement statement = ps.bind(
    120, "0933333333", "U-401"
);

session.execute(statement);
```

This rewrites only `phone` and its TTL. Never assume `display_name` was refreshed.

### 20.1. Three-State PATCH Semantics

Suppose an HTTP API supports:

```json
{}
```

→ leave phone unchanged.

```json
{"phone": null}
```

→ delete phone per business contract.

```json
{"phone": "0944444444"}
```

→ set phone.

Build targeted CQL per intent or bind **UNSET** appropriately:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.user_profiles " +
    "SET phone = ? WHERE user_id = ?"
);

// Keep unchanged: ideally skip sending an unnecessary UPDATE when no fields changed.
BoundStatementBuilder keep = ps.boundStatementBuilder();
keep.unset(0);
keep.setString(1, "U-401");

// Clear: null mutation creates a tombstone.
BoundStatementBuilder clear = ps.boundStatementBuilder();
clear.setToNull(0);
clear.setString(1, "U-401");

// Set: write new value.
BoundStatementBuilder set = ps.boundStatementBuilder();
set.setString(0, "0944444444");
set.setString(1, "U-401");
```

If no fields need updating, **skip sending an UPDATE** to avoid write overhead and unintended side effects. `UNSET` clarifies semantics; never use it on primary keys or CQL positions that disallow it.

### 20.2. Importance of Error Classification

A serialization error before sending differs from a timeout after the coordinator may have accepted a mutation. For DELETE/UPDATE/TTL, classify unverified outcomes as `UNKNOWN`, especially when retries occur or operations are non-idempotent in intent.

## 21. Designing Expiration Around an Absolute Deadline

CQL TTL is **seconds from the mutation's write time**. If business logic states "this event must expire at 12:00 UTC on day X," retrying `USING TTL 3600` at 11:30 pushes expiration from 12:00 to 12:30.

The fix typically computes from a domain **absolute expiresAt**:

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;

static int ttlForDeadline(
    Instant expiresAt,
    Clock clock
) {
    Instant now = clock.instant();
    Duration remaining = Duration.between(now, expiresAt);

    if (remaining.isNegative() || remaining.isZero()) {
        throw new IllegalArgumentException("Already expired");
    }

    // Example rounding-up policy to whole seconds, then range check.
    long secs = remaining.getSeconds();
    if (remaining.getNano() > 0) {
        secs = Math.addExact(secs, 1);
    }

    if (secs > Integer.MAX_VALUE) {
        throw new IllegalArgumentException("TTL too large");
    }
    return Math.toIntExact(secs);
}
```

This calculates remaining TTL from a stable deadline; pair it with clock-skew guards, rounding rules, and server TTL bounds.

### 21.1. TTL Still Does Not Replace Business Deadline Checks

If the system must strictly stop serving events past `expires_at`, the reader should also validate the **domain-stored deadline** after reading rather than trusting relative TTL alone.

Example:

```java
if (event.expiresAt().isBefore(clock.instant())
    || event.expiresAt().equals(clock.instant())) {
    return Optional.empty();
}
```

This is a **business validity check**, not proof Cassandra physically deleted the row. Never slap on `ALLOW FILTERING` to scan the whole table by `expiresAt` if the data model does not index it efficiently.

### 21.2. TTL Is Not a Job Scheduler

A requirement to "send a notification at exactly 12:00" cannot rely on Cassandra TTL expecting a deletion trigger at that moment. TTL never guarantees emitting notifications or callbacks on schedule. Use a dedicated scheduler or queue with proper durability and delivery guarantees.

## 22. Deleting a Row and Reconciling State After DELETE

Example profile deletion:

```java
PreparedStatement deleteProfile = session.prepare(
    "DELETE FROM nosql_lab.user_profiles WHERE user_id = ?"
);

session.execute(
    deleteProfile.bind("U-401")
);
```

From the application's view, a subsequent SELECT returning nothing does not prove:

- The row definitely existed beforehand.
- The tombstone reached all replicas.
- All SSTables/backups scrubbed physical bytes.
- No offline replica still holds stale data.
- This specific DELETE won rather than TTL or another request.

### 22.1. DELETE Does Not Automatically Check Existence First

Cassandra writes deletion markers for valid key/CQL scopes even if no prior row existed from the caller's perspective. Reading **to check existence before DELETE** introduces races and does not guarantee "deleted exactly one row."

If business rules mandate existence checks, consider LWT `IF EXISTS` with appropriate cost/consistency, understanding it does not replace auditing and adds contention.

### 22.2. Timeout After DELETE

```text
Java sends DELETE X
Coordinator applies tombstone
ACK is lost
Java retries DELETE X with a newer timestamp
```

A repeated DELETE preserves the simple logical outcome "X is absent," yet is **not automatically business-idempotent** if the same ID could be recreated between attempts or custom timestamps shift winner precedence.

For critical records, use operation IDs/generations, CAS/LWT where needed, and key lifecycle protections. Never invent giant timestamps "just to make sure it wins," as that can shadow valid later writes.

## 23. Minimizing Tombstones at the Data-Model Layer

Optimization starts **before tweaking Cassandra server settings**.

### 23.1. Design Bounded Partitions

If one account accumulates millions of events in a single partition, DELETE/TTL generates huge marker counts and reads scan massive volumes.

Instead of:

```sql
PRIMARY KEY ((account_id), event_id)
```

consider appropriate bucketing:

```sql
PRIMARY KEY ((account_id, bucket), event_id)
```

Pick daily/weekly/monthly buckets based on volume and query SLAs. **Never pick calendar buckets mechanically**: an account with 10 events/month differs vastly from one with 10 million events/day.

### 23.2. Avoid Mass Null Updates

An ETL pipeline mapping missing payload fields to CQL `NULL` writes:

```text
100,000 profiles × 8 missing fields
-> can create huge numbers of deletion markers
```

If missing means **leave unchanged**, use `UNSET` or omit the field from the mutation. If deletion is truly intended, budget for the cost and plan retention/compaction.

### 23.3. Keep TTLs Consistent

In immutable time-series workloads, nearby values with matching TTLs allow entire SSTables to expire together. Mixing permanent values and short TTLs inside one partition/SSTable prevents clean drops.

If one attribute needs long retention, consider **splitting tables** or separating lifecycles instead of keeping one 10-year column alongside thousands of 1-day-TTL columns expecting cheap disk cleanup.

### 23.4. Do Not Treat Multi-Row DELETE as Instant Disk Savings

A DELETE on a wide partition generates range/partition tombstones, forcing queries to reconcile new markers against stale data in other SSTables. When most data is time-bounded, bucketing, TTL, and TWCS usually reduce bulk-delete overhead.

### 23.5. Avoid CQL Collections for Unbounded Growing Lists

A large `list<...>` undergoing constant additions/removals creates unwanted markers and read amplification. For millions of events, use clustered rows rather than an unbounded CQL collection inside one cell.

## 24. Operations: Observing Tombstones and Diagnosing Properly

Queries slowed by tombstones exhibit **different symptoms** from network or Java CPU bottlenecks.

Track:

| Signal | Question to answer |
| --- | --- |
| Tombstone scan histograms/metrics | How many tombstones is each read scanning? |
| Tombstone warning/failure logs | Which queries/partitions cross warning thresholds? |
| P95/P99 read latency | Does it correlate with retention/TTL expiration? |
| SSTable count/size | Are many files/versions awaiting reconciliation? |
| Pending compaction tasks | Is a backlog keeping markers alive too long? |
| Disk used vs. free | Has data expired logically without reclaiming bytes? |
| Repair progress/success | Which replicas lag behind on deletions? |
| Unrepaired data / last repair | Is zombie resurrection a risk if grace lapses? |
| Table TTL distribution | Are mixed TTLs or non-TTL values present? |
| Partition sizes | Are oversized hot/wide partitions forming? |
| Application DELETE/NULL rate | Is an adapter emitting unintended tombstones? |

Exact metrics, logs, and thresholds vary by Cassandra version, configuration, and observability tooling. Never lower grace based solely on **one** tombstone count.

### 24.1. Operational Reference Commands (Never Run Ad-Hoc on Production)

```bash
nodetool tablestats nosql_lab.events_by_account
nodetool compactionstats
nodetool tpstats
```

Depending on version, SSTable tools like `sstableexpiredblockers` help investigate why expired SSTables cannot drop. Always follow authorized runbooks, understand workload impact, and never kick off repairs/compactions on production purely from a tutorial snippet.

### 24.2. Tombstone Warnings Do Not Mean Data Corruption

High tombstone warnings indicate **rising scan cost** or risk of hitting read thresholds—not data corruption. Conversely, zero warnings do not prove grace and repair are safely configured.

Evaluate read correctness, latency impact, and deletion recovery independently.

## 25. Repair, Grace, and Handling Long-Offline Nodes

A safe runbook for an offline node:

1. Check when the node last participated in replication/repair and total downtime.
2. Identify tables with explicit DELETEs/TTLs and their `gc_grace_seconds`.
3. Assess whether tombstones could already have been purged on surviving replicas.
4. **Do not blindly bring the old node back** if zombie risk exists; follow the validated recovery/rebuild/replace/repair runbook for your version and topology.
5. Verify consistency/read behavior and business invariants post-recovery.
6. Schedule repairs with **margin inside grace** and alert on missed windows.

### 25.1. Do Not Confuse Repair with Backup

Repair synchronizes replicas per Cassandra semantics; it **cannot** roll back to a historical state if the cluster deleted data by mistake. Snapshots, backups, and restores address a different failure model.

### 25.2. Fast-Synced Accidental Deletes Are Still Accidental Deletes

If an operator deletes an entire partition instead of one row, repair propagates that tombstone efficiently across all replicas. That preserves consistency, not the mistakenly deleted data. Enforce backups, strict permissions, and operation audits.

### 25.3. Lowering Grace Can Increase Privacy Risk

Deleted personal data must **stay deleted** rather than resurrecting from stale replicas. Reckless grace tuning defeats that goal. Align retention/deletion policies with replication/repair plans across security and operations teams.

## 26. Retention and Right to Erasure: TTL Does Not Prove Complete Erasure

When applications handle personal-data privacy rules:

- TTL expires data logically per TTL metadata.
- Tombstones can remain in SSTables after SELECT returns empty.
- Snapshots/backups can hold old records until backup retention expires them.
- Offline replicas may still contain un-deleted records.
- Projections/caches in Redis, MongoDB, or Neo4j maintain separate lifecycles.
- Event logs may also retain historical payloads.

### 26.1. An Auditable Deletion Workflow

```mermaid
flowchart TD
    API["Delete request with operationId"] --> C["Cassandra DELETE / TTL contract"]
    C --> L["Record outcome/audit per policy"]
    L --> P["Propagate delete/tombstone to projections"]
    P --> R["Repair + compaction + backup retention"]
    R --> V["Verify data hidden + deletion not resurrected"]
```

Proving **logical deletion** differs from proving **bytes were purged across every physical copy**. When regulations mandate physical erasure or strict privacy controls, govern backups/snapshots, encryption key destruction, or retention workflows matching specific compliance standards.

### 26.2. Do Not Let Backup Restores Resurrect Deleted Data

A snapshot taken before a DELETE holds old records. When restoring a snapshot, ensure post-snapshot deletions/tombstones/ledgers replay and reconcile downstream rather than opening reads prematurely.

## 27. Common Design Mistakes and Fixes

| Anti-pattern | Impact | Fix |
| --- | --- | --- |
| Treating TTL as instant disk wipe | Wrong capacity forecasts | Monitor compaction and SSTables |
| Treating `gc_grace_seconds` as TTL | Wrong lifetimes | Separate expiration from deletion grace |
| Setting `gc_grace_seconds=0` for quick cleanup | Zombie risk | Align repair/downtime windows properly |
| Bulk DELETEs on wide partitions | Heavy tombstone scans | Proper bucketing/retention/compaction |
| Java PATCH missing field → bind NULL | Unintended tombstones | Use UNSET or mutate only present fields |
| Updating one field with new TTL | Aggregate missing columns | Align TTL across entity policy |
| `USING TTL 0` on table with default TTL | Data lives forever | Validate writer/retention contracts |
| Marking TTL writes unconditionally idempotent | Retries shift deadlines/timestamps | Absolute expiry / operation IDs |
| Blindly retrying DELETE after timeout | Shifts timestamps, may shadow newer writes | Reconcile / generation / expected version |
| Mixing TTL and no-TTL in time-series | SSTables cannot drop cleanly | Separate lifecycles/tables |
| TWCS on heavily updated rows | Loses SSTable-drop benefit | Match compaction to real workload |
| Enabling aggressive SSTable expiration | Data-loss/resurrection risk | Avoid unsafe flags |
| `SELECT ... LIMIT 10` assuming 10 cells scanned | Underestimates read cost | Measure tombstones scanned |
| Relying solely on read repair | Unread replicas stay stale | Scheduled repair and node recovery |
| Treating empty SELECT as all replicas clean | Stale data in replicas/snapshots | Verify repair, backups, consistency |
| Treating `WRITETIME` as business createdAt | Wrong ordering/timestamps | Store domain timestamps explicitly |

## 28. Cassandra Integration Testing Matrix

TTL/tombstone behavior must be verified against **real Cassandra** or a test cluster matching target version and topology. Mocked driver unit tests cannot prove compaction, expiration, or zombie risks.

| Scenario | Expected verification |
| --- | --- |
| INSERT 5-second TTL | `TTL(col)` counts down, then value stops being live |
| INSERT without TTL | `TTL(col)` returns null per semantics |
| Table with default TTL | Writer omitting TTL inherits default |
| `USING TTL 0` | New value does not expire by default |
| UPDATE single field with TTL | Sibling fields do not refresh |
| UPDATE null value | Field deleted/tombstoned, unlike BSON Null |
| Bind UNSET | Field not overwritten |
| Bind NULL | Field deleted per CQL |
| DELETE single cell | Other regular values remain |
| DELETE single row | Row absent from valid reads |
| DELETE partition | Clustering rows logically deleted |
| LWT `IF EXISTS` | Distinguishes condition-not-met from exception |
| Replica offline during DELETE | Repair/failover preserves deletion |
| Offline past grace | Recovery runbook prevents zombies |
| Many expired cells | Measures tombstone scan/latency growth |
| Compaction post-grace | Disk drops when safe, not at fixed instant |
| Append-only TWCS time-series | Expired SSTables drop safely |
| TWCS with late writes | Measures impact on SSTable drops |
| TTL near 2038 limit | Server handles overflow per config |
| Timeout after DELETE | App never falsely asserts guaranteed rollback |
| Retention/restore | Old snapshot does not resurrect deleted data |

### 28.1. Core JUnit Example for TTL

```java
@Test
void ttlCanBeObservedThenDataExpires() {
    PreparedStatement insert = session.prepare(
        "INSERT INTO nosql_lab.user_profiles " +
        "(user_id, display_name) VALUES (?, ?) USING TTL ?"
    );
    session.execute(insert.bind("U-TTL-TEST", "Lan", 5));

    PreparedStatement select = session.prepare(
        "SELECT display_name, TTL(display_name) AS remaining " +
        "FROM nosql_lab.user_profiles WHERE user_id = ?"
    );

    Row before = session.execute(
        select.bind("U-TTL-TEST")
    ).one();

    assertNotNull(before);
    assertEquals("Lan", before.getString("display_name"));
    assertFalse(before.isNull("remaining"));

    // Real tests use Awaitility/polling with sufficient timeout.
    // Never use fixed sleeps to guess compaction/disk cleanup.
}
```

This is a **core test fragment**; wire it with Spring/JUnit or Testcontainers/local Cassandra, session lifecycle, and cleanup. To verify expiration, poll with timeouts and assert the row is no longer live—never treat expiration as proof tombstones were purged.

### 28.2. Never Run Concurrency/Repair Chaos Tests on Production

Node-offline fault injection, heavy repair, compaction, or disk-full tests require isolated environments and runbooks. Never set `gc_grace_seconds=0` on a production table just to see "faster cleanup" and assume it is safe.

## 29. Scenario Exercises

### Exercise A: Why Can a Row Persist After One Column's TTL Expires?

U-301 has `display_name` and `phone` both written with a 60-second TTL. After 30 seconds, the app updates `phone` with a 300-second TTL.

**Question:** 70 seconds after the initial insert, what does the row look like?

**Hint:** `display_name` has expired, while `phone` remains live because it was rewritten. There is no rule saying "the whole row vanishes based on the first insert's TTL."

### Exercise B: Why Doesn't Disk Usage Drop After Deleting?

An application runs DELETE on 100,000 events; queries return fewer rows, yet disk usage barely moves.

**Hint:** DELETE writes tombstones while old SSTables remain; compaction needs time, grace, and safety across other SSTables. Never blindly drop grace or run blanket major compactions.

### Exercise C: Node Returns After 14 Days

RF=3; C goes offline day 1; DELETE happens day 2; `gc_grace_seconds` = 10 days. On day 15, C rejoins.

**Question:** What is the risk and operational fix?

**Hint:** Tombstones may already have been purged on A/B before C saw the deletion, risking stale data resurrection. Follow safe node replacement/rebuild/repair procedures rather than re-admitting C as a normal replica unchecked.

### Exercise D: Java PATCH Generating Excessive Tombstones

A DTO carries only `display_name`, yet the mapper binds `phone=null` into `UPDATE SET phone=?`.

**Hint:** Null acts as a cell deletion; separate absent payload fields from explicit nulls, using UNSET or skipping `phone` in the update.

### Exercise E: TTL and Retries

An order expires at exactly 10:00. At 09:00, the client sends `USING TTL 3600` and times out. At 09:30, the client retries the same TTL.

**Hint:** The retry pushes expiration to 10:30. Compute TTL from fixed `expiresAt=10:00`, enforce operation IDs, and handle retries after ambiguous commits carefully.

### Exercise F: TWCS Table Still Bloating

An event table uses TWCS with mostly 30-day TTL, but each event gets daily `tags`/metadata updates and some fields have no TTL.

**Hint:** Late updates, mixed TTL/no-TTL, and cross-window writes keep SSTables from expiring cleanly. Consider immutable time-series, splitting long-lived metadata, and evaluating another compaction strategy.

### Exercise G: `LIMIT 10` Still Times Out

A partition contains one million rows, 99% TTL-expired. Java queries with `LIMIT 10`.

**Hint:** Cassandra may scan and reconcile huge numbers of tombstones to locate 10 live rows. Use smaller buckets, proper retention/modeling, and measure tombstone scans instead of just raising timeouts.

### Exercise H: Erasing Personal Data via TTL

Security demands immediate deletion of an account and its data; the app sets TTL=1 day and reports "deleted."

**Hint:** TTL has not even expired yet and does not delete immediately; even after expiry, old bytes linger in SSTables, snapshots, and backups. Implement explicit deletion, replica repair, backup retention, and policy-compliant verification.

## 30. Code & Design Review Checklist for Cassandra TTL

1. Which fields carry TTL, and is TTL measured in seconds vs. milliseconds?
2. Is TTL set **per write/cell** or by table default? Does any writer pass TTL 0?
3. Do any columns outlive sibling columns inside the same aggregate?
4. Does Java distinguish **omitted fields** from **explicit null/deletes**?
5. Are mutations generating unnecessary tombstones?
6. Does the table contain counters or types that handle TTL differently?
7. Are `TTL(column)` and `WRITETIME(column)` interpreted accurately?
8. Does CQL DELETE target a cell, row, range, or whole partition?
9. Do partitions have bounded sizes and clear clustering access patterns?
10. Are TTL and non-TTL values—or widely varying TTLs—mixed in the same workload?
11. Does the compaction strategy fit the Cassandra version and real workload?
12. Is TWCS reserved for nearly immutable time-series rather than heavily updated tables?
13. Are any "unsafe" compaction options enabled without full risk review?
14. Is `gc_grace_seconds` aligned with repair cadence, downtime, and failure models?
15. Are repairs scheduled, monitored, and buffered to finish inside grace?
16. Is there a rebuild/recovery runbook for nodes offline past grace to prevent zombies?
17. Are tombstone warnings, scan histograms, and read P99 monitored?
18. Is `LIMIT`/paging mistakenly assumed to cap tombstone scans?
19. Are logical deletion, physical cleanup, and backup retention clearly separated?
20. Are timeouts after DELETE/UPDATE classified as UNKNOWN and reconciled?
21. Can TTL write retries shift business deadlines?
22. Are clocks and custom write timestamps controlled?
23. Could expired data live longer in Redis, MongoDB, or Neo4j projections?
24. Do integration tests cover TTLs, field deletes, compaction, and replica failures?
25. Is it documented what may be lost and when deletion must be proven across all copies?

## 31. Key Takeaways

- **TTL is logical value expiration**, not immediate disk erasure; expired values behave like deletion-marked data.
- **Tombstones record deletions with timestamps**, preventing stale data in SSTables or replicas from reappearing.
- **DELETE and null updates generate tombstones**; Java Driver `NULL` differs from `UNSET`.
- **TTL applies per written value**, not as one immutable row-wide lifetime; column-level updates can desynchronize TTLs.
- **`TTL(column)` returns remaining seconds**; `WRITETIME(column)` is write-timestamp reconciliation metadata, not business createdAt.
- **`gc_grace_seconds` is the deletion-propagation safety window** before tombstones become eligible for GC—not extra TTL or a fixed disk-freeing timer.
- **Compaction purges only when safe**, depending on older SSTables, repaired state, and policies; passing grace does not force immediate disk shrinkage.
- **Long-absent replicas risk zombie resurrection** if tombstones are purged beforehand. Repair/downtime plans and recovery runbooks are critical.
- **Heavy tombstones make reads expensive** even with small `LIMIT` or few live rows; track partition sizes, tombstone scans, and P99.
- **TWCS fits nearly immutable time-series with uniform TTL**, not every table by default; late updates and mixed TTLs block SSTable drops.
- **Retries after timeouts are not always safe**: DELETE timestamps, relative TTLs, and data versions shift; use operation IDs and absolute deadlines when needed.
- **Privacy and retention require workflows spanning replicas, snapshots, backups, and projections**, not just a single DELETE or TTL.

## 32. Reference Documentation

Version-sensitive behaviors should be verified directly against Apache Cassandra documentation for your running cluster version:

- [Apache Cassandra — Tombstones and Zombie Resurrection](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/tombstones.html)
- [Apache Cassandra — Compaction Overview](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/overview.html)
- [Apache Cassandra — Time Window Compaction Strategy](https://cassandra.apache.org/doc/latest/cassandra/managing/operating/compaction/twcs.html)
- [Apache Cassandra — CQL Data Manipulation, TTL, and TIMESTAMP](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html)
- [Apache Cassandra — CREATE TABLE Options](https://cassandra.apache.org/doc/stable/cassandra/reference/cql-commands/create-table.html)

This guide emphasizes semantics and verification; defaults, APIs, metric names, and compaction options may vary across Cassandra versions, drivers, and managed services.

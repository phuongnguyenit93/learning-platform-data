# Tombstones, Retention Windows, and the Risk of Data Resurrection

## 1. Why Can Deleted Data Come Back?

When executing a delete in a distributed NoSQL database, intuition usually says:

> "Once DELETE succeeds, the record is gone, and no other machine will see it again."

Reality is more complex. A record can be replicated across multiple **replicas**, stored inside multiple immutable files on disk, or cached in read models. Some replicas may be disconnected right when the delete runs.

Consider a shopping cart application:

~~~text
Business key: (userId=U42, itemId=P100)
Value: quantity=2
Replication factor: 3

Replica A: quantity=2
Replica B: quantity=2
Replica C: quantity=2
~~~

When the user removes P100 from the cart, the system may write a **tombstone** indicating the old value is no longer valid:

~~~text
T0: A, B, and C all have quantity=2
T1: C disconnects
T2: DELETE arrives at A and B
T3: A and B hold a tombstone; C still holds old quantity=2
~~~

If cleanup **purges the tombstone too early**, C can come back carrying the old value. The remaining replicas no longer have evidence that `quantity=2` was deleted. Under certain data-merging conditions, the old value can be accepted again. This phenomenon is commonly called **zombie data**, **data resurrection**, or **stale data reappearing**.

This lesson explains tombstones, why they must be retained for a period, how they interact with compaction and repair, the limits of `gc_grace_seconds` in Apache Cassandra, and how to design and operate NoSQL systems to avoid accidentally resurrecting deleted records.

> **Key takeaway:** A tombstone is not just "trash waiting for cleanup." In distributed databases, it can be **essential evidence enabling replicas to arbitrate between an old value and a newer delete**. Purging a tombstone before every place that might still hold the old value has been handled is a correctness risk, not merely a disk-saving question.

## 2. Concepts to Distinguish

### 2.1. Logical Deletion vs. Physical Deletion

**Logical deletion** prevents a value from being treated as current under read and conflict-resolution rules. It may be represented by a tombstone, a `deleted=true` field, or another marker.

**Physical deletion / reclamation** actually removes stored bytes from database-managed structures, typically via compaction, garbage collection, or dedicated cleanup jobs.

~~~text
Write data
    |
    v
Active value
    |
    v
DELETE or TTL expiration
    |
    v
Data no longer read as live value
    |
    v
Tombstone must still exist to shadow old data
    |
    v
Eligible for GC per policy and cluster state
    |
    v
Compaction/garbage collection reclaims space
~~~

These steps do not necessarily happen together. A query returning "not found" **does not prove** every replica, disk file, backup, and log is free of that data.

### 2.2. What Is a Tombstone?

A **tombstone** is a record/marker meaning "this value or range has been deleted," usually accompanied by a timestamp or version metadata for comparison against older records.

Conceptual example:

~~~text
Old value:
  key = U42#P100
  quantity = 2
  writeTimestamp = 100

Tombstone:
  key = U42#P100
  deleted = true
  deleteTimestamp = 200
~~~

If merging uses version timestamps, the tombstone at `200` overrides the old value at `100`, preventing the old value from being returned.

This example is an **explanatory model**, not the literal byte format of every NoSQL engine. Cassandra has its own tombstone types and liveness/timestamp rules; MongoDB, DynamoDB, Redis, and RocksDB do not share one deletion API or the same tombstone-retention parameters.

### 2.3. A Tombstone Is Not a Soft Delete

An application might store:

~~~json
{
  "userId": "U42",
  "state": "DELETED",
  "deletedAt": "2026-11-14T08:00:00Z"
}
~~~

This is an **application-layer soft delete**. The document still exists, and the application decides whether to hide or show it. A storage-engine tombstone is usually not a document you `SELECT` like above; it is internal metadata helping the engine represent deletions and reconcile state.

| Criterion | Application soft delete | Storage-engine tombstone |
|---|---|---|
| Created by | Business logic | Delete/TTL command or engine mechanism |
| Form | Status/field inside record | Marker inside storage engine |
| Queryable like normal record? | Usually yes, unless filtered | Usually not on normal read paths |
| Primary purpose | Lifecycle management, undo, audit | Shadow old values and propagate deletion state |
| Physical cleanup | Needs separate job/process | Engine handles when eligible |
| Can both be used? | Yes | Yes, as two separate layers |

A system may use **soft delete at the source** for business meaning, followed by **hard delete** and tombstones in downstream copies per retention schedule. Never conflate the two layers.

### 2.4. TTL and Tombstones

**TTL (Time To Live)** defines a record's lifespan. When TTL expires, some engines such as Cassandra represent the expired value using tombstone mechanics so stale copies are not treated as live.

Therefore TTL is not a "free delete." Many short-TTL values can accumulate large tombstone counts and incur read/compaction overhead.

Other systems implement item-level or key-level TTL with different cleanup processes; do not assume Redis or DynamoDB TTL shares Cassandra's `gc_grace_seconds` semantics.

## 3. Storage Context: Why Do LSM-Trees Often Need Tombstones?

Many NoSQL engines write via a **Log-Structured Merge-tree (LSM-tree)** or variant: new writes land in memory/append logs and flush to sorted files (**SSTables** in Cassandra).

A conceptual model:

~~~text
Client WRITE/DELETE
       |
       v
Commit log / WAL (per engine)
       |
       v
Memtable
       |
       v  Flush
SSTable A   SSTable B   SSTable C
       \       |       /
        \      |      /
             Compaction
                |
                v
        New merged SSTable
~~~

### 3.1. Why Not Immediately Edit Every File?

An already-written SSTable is generally not patched byte-by-byte on every update or delete. New values or tombstones are written as **newer versions**, and reads/merges decide which version wins.

Example:

~~~text
Old SSTable:
  U42#P100 -> quantity=2, timestamp=100

Memtable or newer SSTable:
  U42#P100 -> TOMBSTONE, timestamp=200
~~~

On read, the engine must know the tombstone at `200` shadows the value at `100`. If it dropped the marker in the newer file without also removing the value in the older file, `quantity=2` would reappear even on the very same node. That is why compaction cannot purge a tombstone solely because "it is older than 10 days"; it must also account for older data files it might shadow.

### 3.2. Two Distinct Risks

There are at least two risk categories:

1. **Within a single node:** a tombstone is purged while an older file still contains the value it shadowed.
2. **Across replicas:** a replica missed the delete, and after other replicas purge the tombstone, the stale replica returns.

The storage engine must handle both through compaction and repair mechanisms. A tombstone retention window reduces stale-replica risk, yet cannot substitute for all compaction safety checks.

### 3.3. Tombstones Have a Cost Too

Reading a partition crowded with tombstones can force the engine to scan many markers just to find live rows. Costs show up as:

- More SSTables read;
- More cells/rows examined;
- Higher CPU/I/O and latency;
- Compaction resource consumption;
- Disk usage shrinking slower than expected;
- Queries hitting engine tombstone warnings or failure thresholds.

**Keeping tombstones forever is not always good**, yet shrinking retention arbitrarily risks data corruption. Balance deletion safety against operational cost.

## 4. Cassandra: Replicas, Write Timestamps, and Tombstones

Apache Cassandra is a classic case study for **tombstones – retention windows – data resurrection**, because data is distributed across replicas and timestamps arbitrate values in many scenarios.

### 4.1. Replication Factor and Consistency Level

Suppose a keyspace has replication factor (**RF**) 3 in one data center:

~~~text
Partition U42 -> replicas A, B, C
~~~

An operation with consistency level `QUORUM` succeeds once a quorum of replicas responds (with RF=3, typically 2 replicas in this simple case).

Distinguish:

- **Replica count:** how many places hold the data.
- **Consistency level:** how many responses are required for an operation to meet its consistency contract.
- **Replica availability:** which replicas are reachable at that moment.
- **Anti-entropy repair:** synchronization bringing diverging replicas back into convergence.

A `QUORUM` `DELETE` **does not mean every replica received the tombstone**. The third replica may be offline.

### 4.2. Timestamps in Conflict Resolution

In Cassandra, mutations carry **timestamps** (typically microseconds under CQL semantics) to arbitrate versions. A mutation with a higher timestamp generally wins over older mutations for the same value under Cassandra's reconciliation rules.

Conceptual example:

~~~text
WRITE quantity=2   timestamp=100
DELETE quantity    timestamp=200

=> Tombstone(200) shadows value(100)
~~~

If another write arrives later with timestamp 300:

~~~text
WRITE quantity=5   timestamp=300
~~~

it becomes the valid current state because its timestamp beats the tombstone. That is **re-creating data with a newer write**, distinct from zombie data caused by an old replica unaware of the delete.

**Important:** Cassandra timestamps do not automatically form a flawless business sequence. Clock skew or client-supplied timestamps can misorder mutations. Never assume "a request hitting the API later" always receives a higher write timestamp in all cases.

### 4.3. `DELETE` Is More Than Dropping One Cell

Cassandra can generate tombstones at multiple granularities:

- A cell/column;
- A row;
- A range of clustering rows (**range tombstone**);
- A partition;
- Elements inside collection types per their semantics;
- TTL-expired values.

Each affects reads and compaction differently. A broad delete can write range markers covering many records instead of one marker per cell.

### 4.4. Table Example

Suppose an app stores cart items:

```sql
CREATE TABLE cart_items_by_user (
    user_id text,
    item_id text,
    quantity int,
    updated_at timestamp,
    PRIMARY KEY ((user_id), item_id)
) WITH gc_grace_seconds = 864000;
```

`864000` seconds equals **10 days**, commonly used to illustrate a Cassandra tombstone grace window. It is not optimal for every system. Tuning it in practice depends on topology, repair cadence, downtime policy, and product version.

Write:

```sql
INSERT INTO cart_items_by_user (
    user_id, item_id, quantity, updated_at
)
VALUES (
    'U42', 'P100', 2, toTimestamp(now())
);
```

Delete:

```sql
DELETE FROM cart_items_by_user
WHERE user_id = 'U42'
  AND item_id = 'P100';
```

After deletion succeeds, a query:

```sql
SELECT *
FROM cart_items_by_user
WHERE user_id = 'U42';
```

will no longer return row `P100`. Yet that **does not prove all tombstones are purged or every replica received the delete**.

## 5. Timeline of Zombie Data When a Replica Stays Offline Too Long

This is the core scenario to master.

### 5.1. Initial State

~~~text
Replication factor = 3

           Key U42#P100, quantity=2, timestamp=100

             Replica A     Replica B     Replica C
             ---------     ---------     ---------
                v100          v100          v100
~~~

### 5.2. C Goes Down

C loses connectivity while A and B keep serving requests.

~~~text
T1:
  A online
  B online
  C offline (still has v100 on disk)
~~~

### 5.3. `DELETE` Arrives at A and B

The application deletes P100. Under the chosen consistency level, A and B record a tombstone at timestamp 200 and acknowledge the operation.

~~~text
T2: DELETE U42#P100 (timestamp=200)

             Replica A     Replica B     Replica C
             ---------     ---------     ---------
             tombstone200  tombstone200     v100
                                             ^
                                         still offline
~~~

If C returns **while the tombstone is still retained** and repair/sync propagates the delete, C learns that `v100` was deleted.

### 5.4. A and B Purge the Tombstone

Suppose C stays offline past the tombstone retention window, and A and B run compaction under full purge eligibility. Marker 200 and the older values it shadowed are purged from active storage.

~~~text
T3: Past retention window and after tombstone actually purges

             Replica A     Replica B     Replica C
             ---------     ---------     ---------
              no live       no live         v100
               data          data            ^
                                             |
                                      missed DELETE
~~~

**Passing `gc_grace_seconds` alone does not guarantee the tombstone is gone.** Actual purging depends on compaction and engine safety checks. This scenario assumes the purge occurred.

### 5.5. C Returns

C still holds `v100`. When the cluster reconciles replicas, A and B no longer carry tombstone 200 to enforce deletion. Under suitable conditions, the stale value from C can propagate back or be returned as live data.

~~~text
T4: Replica C returns

             A               B               C
          missing         missing          v100
              \              |              /
               \             |             /
                    Anti-entropy / read
                             |
                             v
              v100 risks being accepted again
~~~

That is **zombie data**. The user deleted the item, and later the item reappears as if the delete never happened.

### 5.6. Conditions Required for This Scenario

Not every replica outage past 10 days guarantees resurrection. The risk requires a combination of conditions, such as:

1. Replica C holds an old value and missed the delete.
2. Tombstones on the other replicas were purged.
3. No other mechanism delivered the delete to C before it rejoined data reconciliation.
4. C is brought back and its data can influence outcomes.

If tombstones remain or C is rebuilt from healthy sources rather than reintroducing stale local data, the incident is avoided. Operations should prevent **risky conditions**, not hope the cluster magically converges.

## 6. What `gc_grace_seconds` Is and Is Not

In Cassandra, `gc_grace_seconds` is a per-table setting controlling how long **tombstones must be retained before becoming eligible for garbage collection**, in the context of distributed replicas and compaction rules.

Example:

```sql
ALTER TABLE cart_items_by_user
WITH gc_grace_seconds = 864000;
```

This illustrates altering an existing table. Never run it directly in production without evaluating risks and operational procedures.

### 6.1. What the Parameter Represents

- A duration in seconds.
- Governs when a tombstone becomes eligible for cleanup.
- Keeps deletion evidence around long enough for missed replicas to synchronize.
- Affects tombstone volume and space reclamation.
- Is especially meaningful alongside **repair cadence**, node downtime, and topology.

### 6.2. What the Parameter Does **Not** Guarantee

**Not a business row TTL.** A record is logically deleted as soon as the delete mutation takes effect; `gc_grace_seconds` does not mean "users still see the row for 10 days."

**Not an exact-time cleanup schedule.** After the grace period passes, tombstones may linger much longer until compaction conditions trigger.

**Not an automatic replica fixer.** Setting 10 days does not run repair by itself or push deletes to offline replicas.

**Not an unconditional anti-zombie guarantee.** If a replica is down too long, repair misses ranges, or clock/timestamp anomalies occur, 10 days alone is insufficient.

**Not a backup-deletion SLA.** Snapshots, backups, and exports follow separate retention policies.

**Not universal across all NoSQL databases.** Redis, MongoDB, DynamoDB, and others have different deletion and TTL mechanics.

### 6.3. Why "Weekly Repair, 10-Day Grace" Is an Example, Not a Guarantee

An operations team might plan:

~~~text
gc_grace_seconds: 10 days
Full data repair: once every 7 days
~~~

The intent is to repair every record before its tombstone ages into purge eligibility.

However, a schedule saying **"runs on Saturday"** does not prove repair completed: a job can run overtime, fail partway, skip a keyspace/table/token range/replica, or be postponed during an incident. Moreover, a node might stay offline beyond the safety window.

Ensure **repairs complete successfully across all required scopes** at a cadence and method matching your Cassandra version; alert on last successful repair completion, not just last job start.

### 6.4. Version and Configuration Caveats

Across Cassandra releases, repair, compaction, tracking of repaired vs. unrepaired SSTables, and tombstone purge optimizations have evolved. ScyllaDB and CQL-compatible services may behave differently as well.

Optimizations such as only-repaired tombstone purging or newer grace/repair interactions must be verified against **your exact product and version**—never apply old blog "tricks" as universal rules.

The invariant remains: **never discard deletion evidence until you have solid grounds to know stale data cannot be merged back into live state**.

## 7. How Anti-Entropy Repair Keeps Replicas Synchronized

**Anti-entropy repair** detects and resolves divergence between replicas so data converges under storage rules.

### 7.1. Conceptual View of Repair

~~~text
Replica A                 Replica B                 Replica C
   |                         |                         |
   |---- Compare state / hashes / token ranges --------|
   |                         |                         |
   |              Identify differences                 |
   |                         |                         |
   |<----- Stream mutations needed to converge ------->|
   |                         |                         |
   +--------------- Synchronized state ----------------+
~~~

Cassandra implementations may use Merkle trees, token-range comparisons, data streaming, and repair metadata. What matters is fixing divergence **while the evidence needed to arbitrate still exists**.

### 7.2. Repair Differs from Read Repair

Do not lump every synchronization mechanism together:

- **Read repair:** under certain read conditions, the coordinator may converge involved replicas per version/consistency semantics.
- **Anti-entropy repair:** deliberate maintenance inspecting and synchronizing broad data scopes, independent of whether users happen to read a key.
- **Hinted handoff:** temporarily stores hints for mutations an unavailable replica missed, bounded by time and storage limits.
- **Replica rebuild/replacement:** reconstructs a node's data from healthy authoritative peers via formal procedures.

Never assume "users read data often enough so read repair handles everything." Rarely read partitions can still harbor stale divergence.

### 7.3. Hinted Handoff Does Not Replace Repair

In Cassandra, hints have bounded retention windows and specific preconditions. If a replica stays offline longer than hint retention, missed mutations are not guaranteed to replay via hinted handoff.

Even when hints exist, verify whether they delivered cleanly across all disconnect scenarios. Therefore, **hinted handoff is a short-term recovery aid, not a substitute for periodic anti-entropy repair**.

### 7.4. Which Scope Should Repair Cover?

Ask:

- Which keyspaces/tables hold critical data?
- Which data centers?
- Which token ranges?
- Which replicas?
- Is repair full or incremental per supported mechanics?
- Are any nodes offline and omitted from scope?
- Did repair finish cleanly, or merely start?
- How are new writes and TTL tombstones handled during repair?

A repair command returning exit code 0 is insufficient if orchestration targeted the wrong scope or topology requires extra steps.

### 7.5. Illustrative Command Example

In a controlled Cassandra environment, an administrator might run a command in the family of:

```bash
nodetool repair app_data cart_items_by_user
```

This is **not a recipe to run blindly in production**. Syntax varies by version and flags; real repair scope depends on nodes, data centers, token ranges, and cluster procedures. Repair consumes substantial network, disk, and CPU—schedule, monitor, and verify completion carefully.

## 8. Why Lowering `gc_grace_seconds` to 0 Can Be Dangerous

Seeing many tombstones and slow queries, a team may feel tempted to run:

```sql
ALTER TABLE cart_items_by_user
WITH gc_grace_seconds = 0;
```

Zero removes almost the entire grace window in this parameter, though **it does not mean every tombstone vanishes immediately**. It opens the door to premature purging depending on compaction and other rules.

### 8.1. Flaws in Common Rationalizations

> "Replication factor is 3 so tombstones don't need to stay long."

RF=3 means three replicas are configured, not that all three received every `DELETE` if a node was disconnected.

> "`DELETE` at `QUORUM` is enough."

`QUORUM` can be acknowledged by A and B while C still holds the old value.

> "Hints will resend when C comes back."

Hints are bounded and may expire or miss edge cases.

> "Nobody reads deleted data anyway."

Zombies surface in later queries or when apps reuse keys; infrequent reads do not make stale data safe.

### 8.2. When Might Shortening Be Considered?

Some workloads permit tighter tombstone policies—such as fully regenerable data, immutable partitioned tables, very tight repair workflows, or engines/topologies offering additional guarantees.

Base the decision on:

1. Data type and business impact.
2. Maximum tolerated replica downtime.
3. Proven ability to complete repairs.
4. Engine compaction and tombstone-purge rules.
5. Whether old snapshots/backups could be restored.
6. Impact if a stale value reappears.
7. Node replacement/rebuild procedures when thresholds are exceeded.
8. Official documentation for your **exact product version**.

Cutting `gc_grace_seconds` to fix latency without investigating query patterns and TTL/delete design is **optimizing at the wrong layer**.

## 9. When a Node Has Been Offline Too Long, What Should You Do?

Suppose operations discovers node C has been disconnected for 16 days while tables use a 10-day grace window with `DELETE`/TTL traffic.

Returning C to service must be treated as a **potentially unsafe event**, not a routine service restart.

### 9.1. Do Not Blindly Boot and Reopen Traffic

If C still holds data predating deletes, letting C serve reads or participate in repair can inject stale values under certain conditions. Check affected tables/keyspaces and exact engine guarantees.

### 9.2. Inspect Cluster State and Repair History

Gather:

- When the node stopped receiving mutations;
- Which tables have tombstones and their grace settings;
- When repairs last completed cleanly;
- Recent compactions and relevant settings;
- Which healthy replicas hold authoritative state;
- Whether hints covered the window;
- Whether snapshots/backups were used or restored.

Involve DBAs/operations specialists, as a single misstep can affect the whole cluster.

### 9.3. Rebuilding or Replacing the Node Is Often Safer Than Merging Stale Disks

A safer approach in many situations is **rebuilding or replacing** the node from verified healthy replicas using your Cassandra/ScyllaDB version's official procedure, rather than letting stale local data merge into the ring.

Even then, do not blindly assume any running replica is automatically right: check consistency, repair history, possible earlier resurrection, and deletion state across surviving replicas.

### 9.4. Follow a Rehearsed Runbook

Because consequences can be hard to reverse, a runbook should distinguish:

- Brief disconnects shorter than grace with no anomalies;
- Disconnects longer than grace where tombstones might still remain;
- A node already replaced that unexpectedly comes back;
- Restores from multi-day-old snapshots;
- Whole-cluster or data-center outages.

Execution steps vary by topology. Never apply one blanket command to all scenarios.

## 10. TTL Also Creates Tombstones and Similar Risks

In Cassandra, a cell written with TTL:

```sql
INSERT INTO session_events (
    session_id, event_time, event_id, payload
)
VALUES (?, ?, ?, ?)
USING TTL 604800;
```

is designed to expire after 7 days under Cassandra semantics. Once expired, it is no longer live and participates in tombstone/compaction cleanup.

### 10.1. TTL Is Not Metadata-Free Deletion

An expired value still sitting in older files or peers must be handled properly during merges. Cassandra does not simply "erase bytes from every SSTable at the exact last second."

Tables with lots of short-TTL cells can accumulate huge tombstone counts during the grace window even if the app **never issues manual `DELETE`s**.

### 10.2. Per-Cell TTL Can Leave Partial Records

Example:

~~~text
row (U42, E100)
  event_type = "CLICK"  (TTL 30 days)
  payload    = "{...}"  (TTL 7 days)
~~~

After 10 days, `payload` has expired while `event_type` remains. The application must handle missing fields or redesign so fields share the same lifecycle.

### 10.3. Table-Level Default TTL

Example:

```sql
CREATE TABLE short_lived_events (
    stream_id text,
    occurred_at timestamp,
    event_id uuid,
    payload text,
    PRIMARY KEY ((stream_id), occurred_at, event_id)
) WITH default_time_to_live = 604800;
```

`default_time_to_live` sets a default expiration for newly written data—**it does not `DROP` the entire table after 7 days**.

### 10.4. TTL and Zombie Data Are Not One Single Phenomenon

A record "coming back to life" can happen because:

1. An old replica missed the delete/tombstone.
2. An old snapshot was restored and replayed.
3. An event consumer reprocessed an older version via upsert.
4. The application miscalculated TTL or timestamps.
5. A valid new mutation arrived with a higher timestamp than the tombstone.

Each root cause demands a different fix. Never blame every reappearing record on a "compaction bug."

## 11. Compaction and Tombstone Collection

**Compaction** merges storage files, reducing version counts and reclaiming shadowed or expired data when safe.

### 11.1. An SSTable Example

~~~text
SSTable A:
  item P100 = quantity 2 (timestamp 100)

SSTable B:
  item P100 = tombstone (timestamp 200)

Compaction combining A and B:
  If safe to purge:
      drop both old value and tombstone
  If not yet safe:
      keep the required marker
~~~

If another uncompacted SSTable still holds `v100`, the engine must avoid dropping the marker early under its safety rules.

### 11.2. Passing Grace Does Not Mean Instant Purge

Tombstones may linger because:

- No eligible compaction has run yet;
- Another SSTable still holds data shadowed by the tombstone;
- The compaction strategy hasn't selected those files;
- Extra engine safety checks block purging;
- Differences exist between repaired and unrepaired SSTables per version/config.

Thus both absolute claims below are false:

> "At exactly 10 days, all tombstones disappear."

> "As long as tombstones are still on disk, repair isn't needed."

The second is false because tombstones could purge on the very next compaction while replicas remain diverged.

### 11.3. Compaction Strategy Matters Heavily

In Cassandra, compaction strategies include families such as:

- `SizeTieredCompactionStrategy` (STCS);
- `LeveledCompactionStrategy` (LCS);
- `TimeWindowCompactionStrategy` (TWCS).

Each differs in file counts, write amplification, read amplification, and file selection.

**TWCS** is often worth considering for time-series data with uniform TTLs and mostly time-ordered writes; it can drop whole expired windows cleanly under right conditions.

However, with **out-of-order/late writes**, widely varying TTLs, or updates spanning multiple windows, TWCS loses its edge and can still leave stubborn tombstones. Never treat TWCS as an automatic cure-all for zombie data.

### 11.4. Major Compaction Is Not "Unconditionally Safe Cleanup"

A major compaction creates heavy CPU/I/O load, consumes temporary disk space, and reshapes file sizes. When replicas are out of sync, forcing major compaction to purge tombstones **is not a safe first move**.

Instead of "disk is full, force compaction," investigate:

- Actual live data volume;
- Tombstone ratio;
- TTL and delete patterns;
- Whether repairs are completing;
- Compaction strategy and SSTable overlap;
- Free headroom for compaction;
- Adding capacity or revising schema design.

## 12. Why Partition, Row, and Cell Deletes Differ

Cassandra does not have just one kind of `DELETE`.

Suppose the table is:

```sql
CREATE TABLE readings_by_device_day (
    device_id text,
    day date,
    occurred_at timestamp,
    reading_id uuid,
    temperature decimal,
    humidity decimal,
    PRIMARY KEY ((device_id, day), occurred_at, reading_id)
);
```

### 12.1. Deleting a Cell

```sql
DELETE humidity
FROM readings_by_device_day
WHERE device_id = 'D1'
  AND day = '2026-11-14'
  AND occurred_at = '2026-11-14T08:30:00Z'
  AND reading_id = 11111111-1111-1111-1111-111111111111;
```

Removes one column value for the full row key.

### 12.2. Deleting a Row

```sql
DELETE FROM readings_by_device_day
WHERE device_id = 'D1'
  AND day = '2026-11-14'
  AND occurred_at = '2026-11-14T08:30:00Z'
  AND reading_id = 11111111-1111-1111-1111-111111111111;
```

Deletes one row identified by its full primary key.

### 12.3. Deleting a Partition

```sql
DELETE FROM readings_by_device_day
WHERE device_id = 'D1'
  AND day = '2026-11-14';
```

Deleting a partition writes a broad-scope tombstone. Here `(device_id, day)` is a composite partition key in Cassandra.

### 12.4. Deleting a Clustering Range

Where schema/query rules permit, a `DELETE` over a clustering-key range creates a **range tombstone** covering rows in that span. Valid syntax and restrictions depend on CQL version.

Notice the shadowed scope:

~~~text
Cell tombstone   -> one value
Row tombstone    -> one row
Range tombstone  -> a span of clustering rows
Partition delete -> an entire partition
~~~

On read, the engine must evaluate markers covering candidate values. A wide partition filled with range tombstones can make scans expensive.

### 12.5. Never Treat Broad Deletes as Free

Deleting a whole partition is fast at write time because it avoids writing one tombstone per row. Yet physical storage, read, and compaction costs still arrive later.

When designing time-partitioned tables, weigh **partition width**, per-row lifecycle, delete frequency, and post-delete read patterns.

## 13. Bad Timestamps and New Writes Losing to Tombstones

Zombie data from stale replicas is one class of failure. Another is **timestamp skew**.

Suppose:

~~~text
DELETE key K: timestamp = 500

Later the application wants to recreate K:
WRITE K=v2: timestamp = 450
~~~

If the system arbitrates by timestamp, the chronologically newer write gets shadowed by the tombstone at timestamp 500. The app observes "write succeeded, yet reading returns nothing."

Possible causes:

- Writers supply inconsistent manual timestamps;
- Clock skew across nodes;
- A node wrote a timestamp in the future;
- Event replay reused an old timestamp;
- A backfill import applied wrong timestamps.

### 13.1. Don't Supply Manual Write Timestamps Without Need

In Cassandra, `USING TIMESTAMP` must be handled carefully. Supplying timestamps from an unreliable business time field can break mutation ordering.

Example **never to copy into production**:

```sql
UPDATE cart_items_by_user
USING TIMESTAMP 100
SET quantity = 5
WHERE user_id = 'U42'
  AND item_id = 'P100';
```

Timestamp `100` is intentionally tiny to illustrate arbitration, not a realistic modern timestamp. If a tombstone on the key has a higher timestamp, this write fails to become current state.

### 13.2. "Business Event Time" Differs from "Mutation Order"

An order created yesterday and imported today should not necessarily receive yesterday's storage timestamp. If it competes with a `DELETE` issued today, using `eventTime` as the storage timestamp can yield unintended results.

Separate:

- `eventTime`: when the event happened in the business domain.
- `updatedAt`: when the application persisted the change.
- Storage write timestamp/sequence: ordering used for conflict resolution.
- `aggregateVersion`: monotonically increasing business version managed by the app.

These values relate to each other, yet must not be collapsed into one.

## 14. Backups and Restores Can Also Resurrect Data

Suppose the cluster runs fine until an incident requires a restore.

~~~text
T1: Backup contains key K = v1
T2: User executes DELETE K
T3: Active replicas record the deletion
T4: Restore from backup T1
~~~

Backup `T1` holding `K=v1` is a **historical snapshot prior to the delete**. Restoring it over a live environment or replaying snapshots improperly brings deleted data back, even if `gc_grace_seconds` on the cluster worked flawlessly before.

### 14.1. Distinguish Two Situations

**Restoring into an isolated environment for investigation:** viewing history may be allowed under permissions and policy, yet never treat it as live production state without reconciliation.

**Restoring production:** determine the exact recovery point, commit logs/journals, and valid post-snapshot mutations—especially `DELETE`s and TTLs.

### 14.2. Restoring Is More Than Copying Files

A recovery plan must answer:

- When was the backup taken?
- Does it capture tombstones/deletion metadata?
- Where are `DELETE`s that happened after the backup stored?
- Can commit logs/event logs replay to a safe point?
- Which schema/topology/version does the snapshot match?
- How do we prevent stale nodes from rejoining with wrong data?
- Does it contain sensitive data subject to verified erasure requests?
- How do we reconcile post-restore?

Never assume "restore succeeded and queries return rows" means post-restore state is correct.

### 14.3. Normal `DELETE` Commands Do Not Edit Past Backups

Running `DELETE` on the live database does not modify static snapshots or backups stored elsewhere. Backup retention and secure disposal follow separate policies, including legal and security obligations.

**Data deleted in production can legitimately remain in valid backups within retention**; that is a data-governance lifecycle issue, not live resurrection.

## 15. Event Replay, CDC, and Read Models: Another Form of Resurrection

In many NoSQL architectures, source data syncs to derived tables, search indexes, or vector stores.

~~~text
Source database
     |
     v
CDC / Outbox / Event stream
     |
     v
Read model / Search / Cache
~~~

Suppose:

~~~text
E10: UPSERT Product P100, version=10
E11: DELETE Product P100, version=11

Consumer receives:
  E11 first
  E10 arrives late
~~~

If the consumer applies events unconditionally, `E10` **recreates P100** after `E11` deleted it.

This is **application-level resurrection**, unrelated to Cassandra compaction. Yet to users, the product still "came back after being deleted."

### 15.1. Version Guards

A consumer can enforce:

~~~text
if event.aggregateVersion <= projection.lastAppliedVersion:
    ignore event
else:
    apply event atomically and store new version
~~~

When handling `DELETE v11`, the sink should retain enough metadata to remember version 11 was applied. If it wipes the record including `lastAppliedVersion`, a late `UPSERT v10` cannot be recognized as stale.

### 15.2. Projection-Layer Tombstones

You can store a marker:

```json
{
  "entityId": "P100",
  "deleted": true,
  "sourceVersion": 11,
  "deletedAt": "2026-11-14T08:00:00Z"
}
```

This is an **application-defined tombstone**, distinct from a Cassandra SSTable tombstone. It helps projectors block stale events.

Marker retention must account for:

- Broker event retention;
- Maximum consumer lag;
- Historical backfills and snapshots;
- Data recovery needs;
- Idempotency and version ordering;
- Risk of any old upsert arriving after marker cleanup.

### 15.3. Source Deletes Do Not Propagate Automatically Everywhere

If TTL deletes an item at the source without CDC or the service emitting an event, read models can retain stale objects. Build pipelines or reconciliation jobs to catch orphans.

Example:

~~~text
Orders source: O100 deleted
orders_by_user: still has O100
Search index: still has O100
Analytics facts: may need retaining per historical policy
~~~

Never treat a derived read model as the source of truth. Each copy has its own purpose and retention rules.

## 16. A Safety Rule: "Delete" Needs Identity and Versioning

A resilient deletion workflow typically needs:

1. Identifier of the target object.
2. Timestamp/version of the delete command.
3. Deletion scope: cell, row, partition, document, or entire aggregate.
4. Evidence so other writers/replicas know the delete supersedes old data.
5. Propagation mechanism.
6. Completion verification.
7. Safe cleanup rules for deletion evidence.
8. Detection and recovery if old data resurfaces.

### 16.1. Two-Version Example

~~~text
Version 20: Order O100 status=CREATED
Version 21: Order O100 status=CANCELLED
Version 22: Order O100 deleted
~~~

If an index holds a version-22 marker, neither a version-20 snapshot nor a version-21 event may reactivate O100.

If a new order may be created **with the same business key** after deletion, define whether it is the same aggregate reactivated or a new aggregate with a fresh generation/version. Never let a stale event from the prior aggregate write into the new object merely because their display IDs match.

### 16.2. Generation / Fencing Tokens

A model can store:

~~~json
{
  "businessKey": "USER#U42#CART#P100",
  "generation": 5,
  "version": 22,
  "deleted": true
}
```

When the business key is reused, generation increments. Stale workers carrying generation 4 cannot overwrite generation-5 state.

Enforce this atomically at the authoritative source to prevent races. Checking version in app code before an unconditional write still suffers from TOCTOU.

## 17. Reading Many Tombstones Slows Queries Down

Cassandra may scan through deleted markers to locate live records. This hurts especially with:

- Very large partitions;
- Short TTLs;
- Heavy `DELETE`s;
- Range scans crossing lots of expired data;
- Collection updates generating markers;
- Queries fetching very few live rows out of a graveyard of dead cells.

### 17.1. Log Table Example

Suppose a table receives 30 million events/day with a 24-hour TTL. As data constantly writes and expires, the volume of expired cells the engine manages can be huge.

A query:

```sql
SELECT *
FROM events_by_device
WHERE device_id = 'D1'
LIMIT 100;
```

without proper partition/time bucketing and clustering design, may scan huge quantities of expired cells before finding 100 live rows. CQL `LIMIT 100` **does not guarantee the engine reads only 100 physical cells**.

### 17.2. Operational Warning Signs

- Rising p95/p99 read latency;
- Tombstone warning logs on queries;
- Queries aborted by engine tombstone thresholds;
- Growing SSTable counts / compaction backlogs;
- Disk usage dropping slowly despite TTL expiration;
- CPU/I/O spikes during partition scans;
- Longer repair durations;
- Particularly hot partitions carrying many stale versions.

### 17.3. Never Fix This Simply by Raising Warning Thresholds

When the database warns about excessive tombstones, raising warning/failure thresholds does not eliminate the cause. It often just lets heavy queries run longer and push the cluster into deeper overload.

Revisit schema, partitioning, TTL patterns, query paths, compaction, and historical data.

## 18. Designing Time-Series Schemas to Reduce Tombstone Pressure

Time-ordered data offers a lifecycle optimization via **bucketing**.

### 18.1. Unbounded Partitions Are a Risk

Never put years of events for device D1 into one massive partition:

~~~text
Partition key = deviceId
Rows = every event ever recorded
~~~

With millions of events, historical reads, compaction, and TTL cleanup all degrade.

### 18.2. Daily or Monthly Buckets

A schema might look like:

```sql
CREATE TABLE events_by_device_day (
    device_id text,
    event_day date,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((device_id, event_day), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id ASC)
  AND default_time_to_live = 2592000;
```

`2592000` seconds equals 30 days. Data is partitioned by `(device_id, event_day)`, bounding partition size and enabling daily reads. This is a design illustration; ideal bucket width depends on event rate.

### 18.3. Uniform TTL and TWCS

When events in a window share similar lifespans, `TimeWindowCompactionStrategy` can organize SSTables by time and reduce expired-data cleanup cost under suitable conditions.

Still check:

- Late-arriving events;
- Overwrites of older data;
- Varying retention across columns;
- Time-window size;
- Read/write amplification;
- TTL uniformity;
- Tombstone purge conditions.

A daily bucket does not automatically delete the whole partition instantly after 30 days; TTL still follows engine cell and compaction rules.

### 18.4. Group-Level Retention When Appropriate

If every event in a month shares the same retention policy, consider storing partitions/indexes/tables that the application can drop as a unit. This differs from per-cell TTL and requires safe workflows, backup handling, and protection against deleting late-arriving data by mistake.

## 19. Periodic Reconciliation to Detect Resurrected Data

A trustworthy strategy not only retains tombstones long enough, it also **detects divergence** when it occurs.

### 19.1. Checking Against a Deletion Ledger

If the application keeps a deletion ledger at the authoritative source:

~~~json
{
  "entityId": "P100",
  "deletedAt": "2026-11-14T08:00:00Z",
  "deleteVersion": 22,
  "scope": "PRODUCT",
  "operationId": "DEL-100"
}
```

a reconciler can check:

- Does the Product source still show deleted?
- Does a P100 record exist in the per-tenant view?
- Does a P100 document exist in search?
- Do P100 vector chunks exist?
- Did an old event recreate P100?
- Did a replica or backup restore reintroduce a pre-delete version?

### 19.2. Classifying Mismatches

| Type | Symptom | Remediation direction |
|---|---|---|
| Replica lag | Replica holds old value while tombstones still exist elsewhere | Run engine repair |
| Post-purge zombie | Stale replica carries old data after tombstones purged | Isolate scope, restore from authoritative source, investigate |
| Stale read model | Source deleted, index still holds document | Replay delete / version-aware repair |
| Replay resurrection | Old event recreated object after delete | Add version/tombstone guard and fix consumer |
| Backup resurrection | Old snapshot restored without delete replay | Restore right milestone, reconcile deletion log |
| Timestamp anomaly | New write shadowed or old value preferred | Investigate timestamps, clocks, and write path |
| Business re-create | User intentionally recreated same key | Track generation and ownership |
| TTL policy mismatch | Copy remains even after source expired | Synchronize expiration/cleanup and enforce deadlines |

### 19.3. Why Counts Alone Are Insufficient

If the source has 100 live products and the index also reports 100, there could still be 1 zombie product and 1 missing valid product. Compare **ID sets, versions, and states**, not totals alone.

### 19.4. Protecting Repairs from Regressing Newer State

While a reconciler reads that P100 was deleted at version 22, a valid operation may create generation 6 with a new version. Repair must never delete the new generation merely because the old business key appears in the deletion ledger.

Match keys including **entity identity/generation** and apply appropriate atomic conditions.

## 20. Resurrection Risks from TTL Usage

An application specifies a 7-day TTL, yet after 7 days data still shows up in some copies. Pinpoint which layer is wrong.

### 20.1. Logical Expiration

If a token expires at 10:30, APIs must reject it from 10:30 per system clock rules. The token still occupying disk until 11:00 may be normal async cleanup, not an authentication contract violation.

### 20.2. Physical Cleanup

Some databases remove items or keys via background sweeps; bytes may linger in files, SSTables, or backups. That does not mean APIs treat the token as valid.

### 20.3. Post-Expiration Resurrection

If, after a token expired, a replica or read model **returns the token as valid** because stale data was accepted back, that is an unambiguous business bug.

Separate metrics:

- Rate of requests accepted past deadline;
- Expired records still visible to queries;
- Unreclaimed physical storage;
- Orphan/zombie records caught by reconciliation.

Each metric carries a different meaning and SLA.

## 21. How Tombstone Retention Differs from Backup Retention

Suppose:

~~~text
Cassandra tombstone grace: 10 days
Snapshot retention:        30 days
Event log retention:       14 days
Read model tombstones:      7 days
~~~

These are four independent policies. They **do not form one unified guarantee** just because all are durations.

- Tombstone grace: safe replica merging within one table.
- Snapshot retention: historical copies eligible for restore.
- Event log retention: events replayable while retained.
- Read model tombstones: application markers blocking stale events.

A 30-day-old snapshot can contain pre-`DELETE` data. Restoring it improperly into the cluster bypasses the 10-day grace window completely.

A projector with 7-day deletion markers fed by a 14-day event log can receive a stale `UPSERT` after its marker expires. Without another version/generation check, the read model resurrects the record.

### 21.1. Build an End-to-End Deletion Policy Matrix

| Data layer | Storage location | Expiration/retention | Anti-resurrection guard | Verification |
|---|---|---|---|---|
| Cassandra source | Replicas/SSTables | `gc_grace` + repair policy | Tombstones, anti-entropy, rebuild stale nodes | Repair status, data audit |
| Event stream | Broker | Configured retention | Consumer versions/tombstones | Lag, replay tests |
| Search index | Search service | Independent lifecycle | Delete events + `sourceVersion` | Reconciliation |
| Vector index | Vector store | Content/ACL retention | Delete all chunks + version | Orphan scans |
| Cache | Redis or equivalent | Key TTL | Check deadline/source when needed | Cache invalidation checks |
| Backups | Separate storage | Backup retention | Restore + replay delete ledger | Restore drills |

Sensitive data may impose stricter rules. Never assume one Cassandra tombstone parameter satisfies every data-erasure regulation.

## 22. Monitoring Cassandra Under Heavy Tombstones

### 22.1. Key Metric Groups

| Group | Metrics/observations | Question |
|---|---|---|
| Repair | Last successful repair, scope, failures, duration | Are replicas syncing well before grace expires? |
| Availability | Node downtime, unreachable replicas | Has any node exceeded the safety window? |
| Query | Tombstones scanned, warnings/failures, read latency | Are reads wading through too many markers? |
| Compaction | Pending tasks, throughput, duration | Is dead data getting cleaned up? |
| Storage | SSTable count, disk usage, live/total bytes | What is driving storage growth? |
| TTL/deletes | TTL writes, `DELETE` rate, data age | How many tombstones does the workload generate? |
| Clock | Clock skew, timestamp anomalies | Are there abnormal future/past mutations? |
| Data correctness | Old records reappearing post-delete | Any zombies or bad replays? |
| Backups | Snapshot age, restore drills | Does recovery introduce divergence? |

Depending on product version, metrics come from JMX/Prometheus, cluster tools, logs, or telemetry. Never assume metric names match identically between Cassandra and ScyllaDB.

### 22.2. Common Diagnostic Tools

The `nodetool` suite provides commands such as:

```text
nodetool status
nodetool tablestats
nodetool compactionstats
nodetool netstats
~~~

These offer distinct views into cluster, tables, compaction, and data streaming. Exact syntax, output fields, and metrics vary by version.

Add query tracing, tombstone warning logs, and offline SSTable tools per DBA procedures. Never run repair/compaction commands in production purely to "experiment" without a plan.

### 22.3. SLOs for Deletion Safety

Example operational objective:

> Every token range in tables with `DELETE`/TTL must finish scheduled repair successfully with a safe margin before `gc_grace_seconds`; any node carrying stale data past the safety window must never rejoin traffic automatically.

Measure **repair completion and node downtime**, not just job triggers.

Example business objective:

> Once the API confirms session deletion, all subsequent authentication requests past that point must be rejected regardless of delayed physical cleanup.

These two objectives do not replace each other: one protects distributed storage, the other protects application behavior.

## 23. Testing Disconnected-Replica Scenarios

Testing only `INSERT`/`SELECT`/`DELETE` when all nodes are healthy misses zombie scenarios entirely.

### 23.1. Testbed Experiment Model

With RF=3 and a test-appropriate grace window:

1. Write record `K=v1` and verify replicas receive it as required.
2. Isolate replica C so it cannot receive mutations.
3. Delete K via A and B.
4. Verify reads at the chosen consistency level no longer see K under test conditions.
5. In one run, verify normal repair/recovery converges C cleanly.
6. In another run, simulate tombstone purging before C receives the `DELETE`.
7. Evaluate whether K resurrects when C rejoins and data reconciles.

Step 6 **must never run in production**; use an isolated environment, synthetic data, and DBA-approved procedures.

### 23.2. Do Not Equate All Stale Reads

If read consistency is weak and one replica missed the delete, a read can return stale data **even while tombstones still exist on other replicas**. That is a stale read from replica lag, not necessarily permanent zombie resurrection after tombstone purge.

Distinguish:

- **Transient stale read:** a replica has not yet converged;
- **Post-purge zombie:** old data risks becoming current state because deletion evidence was lost;
- **New write:** a valid fresh write recreating the same key;
- **Restore/replay:** old data reintroduced from another pipeline.

### 23.3. Testing Anomalous Timestamps

Write a mutation with a future timestamp, then issue a `DELETE` or new write with a lower timestamp. Observe conflict resolution. The goal is understanding why client arrival order need not match storage timestamp order.

Never inject fake timestamps or alter real system clocks in production.

### 23.4. Testing Read Models After `DELETE`

Scenario:

~~~text
Source v10: UPSERT K
Source v11: DELETE K
Consumer receives v11 first
Consumer receives v10 second
~~~

Correct outcome: the read model must not recreate K from `v10`. Guard this with versions, tombstones, or manifests.

### 23.5. Testing Backup Restores

Restore a pre-`DELETE` snapshot in an isolated environment, then replay the deletion ledger/event log per runbook. Confirm zero deleted records re-enter live state.

## 24. Real-World Example: Shopping Cart and Stale Items

Suppose:

~~~text
T0  U42 adds P100 quantity 2.
T1  U42 deletes P100.
T2  One replica is offline and misses the delete.
T3  Other replicas purge the tombstone before the offline replica is repaired.
T4  Old replica returns; P100 quantity 2 appears in the API.
~~~

Business consequences:

- The user sees an item they already deleted.
- Checkout/pricing logic reading the cart may act on unintended items.
- If the user adds P100 again with a different quantity, corrupted merges cause conflicts.
- Read models and caches may propagate the zombie state.

### 24.1. Mitigating Risk at the Storage Layer

- Set grace windows suited to max downtime and repair cadence.
- Ensure repairs cover full scope on schedule.
- Never blindly reintroduce nodes offline past the safety window.
- Investigate compaction/tombstone pressure before shortening grace.
- Prevent clock/timestamp skew.

### 24.2. Mitigating Impact at the Application Layer

For critical data, also consider:

- Cart item version/generation tracking;
- Deletion ledger or operation log;
- Idempotent commands and replays;
- Authoritative source verification prior to payment;
- Post-incident reconciliation.

Never let the two layers contradict each other: keeping an application deletion ledger helps detect and repair zombies after a storage tombstone purged early, yet does not replace safe storage operations.

## 25. Real-World Example: Deleted User Profile

Suppose a system spans:

~~~text
Users Source DB
  |
  +--> users_by_email
  +--> search_profiles
  +--> vector_profiles
  +--> cache:user:U42
  +--> backup snapshots
~~~

A request to delete U42 may require:

1. Verifying authorization and request scope.
2. Marking/propagating authoritative deletion.
3. Blocking new requests from using the deleted profile.
4. Deleting or hiding entries in read models.
5. Deleting all vector chunks.
6. Invalidating caches.
7. Handling backups per retention/policy.
8. Recording completion proof without over-retaining sensitive data.
9. Reconciling to detect lingering copies.
10. Blocking old event replays from recreating U42.

A Cassandra table tombstone solves **only part of replica storage**, not the entire personal-data erasure workflow.

### 25.1. Especially Dangerous: Old Data Reappearing Under a New ID

If a service recreates a profile under a new ID with the same email, reconciling solely by `userId` misses it. For erasure obligations, map all relevant business keys and relationships per security policy.

At the same time, storing erased identifiers in a deletion ledger raises privacy/retention concerns. Use tokens, hashes, or compliant audit mechanisms rather than retaining raw PII indefinitely.

## 26. Investigation Runbook When Deleted Data Reappears

Suppose a user reports:

> "Yesterday I removed an item from my cart; today it's back."

Do not jump straight to blaming a Cassandra compaction bug. Follow an investigation sequence:

### Step 1 — Verify the Delete Operation

- Was the delete request received?
- Did it genuinely return success?
- Did it target the right key/partition?
- Was there an idempotency/operation ID?
- What was the mutation timestamp/version?

### Step 2 — Check the Authoritative Source

- What does a current query return?
- What read consistency was used?
- Do results differ across replicas or regions?
- Did any writer legitimately recreate the same key?

### Step 3 — Inspect Event History

- Was a `DELETE` event emitted?
- Did an upsert arrive after `DELETE`?
- Did a consumer replay stale events?
- Was there a recent restore or backfill near the incident time?

### Step 4 — Check Cluster Health

- Was any node offline?
- For how long relative to the table's grace window?
- When did the last repair **complete successfully**?
- Did compaction/purging happen during that period?
- Are there clock/timestamp anomalies?

### Step 5 — Bound the Blast Radius

- One key or many keys?
- One partition/tenant or cluster-wide?
- Source table only, or read models/caches?
- Do sensitive read/write paths need temporary guarding during investigation?

### Step 6 — Remediate and Verify

- Establish authoritative ground truth with evidence.
- Repair via proper mutation/version.
- Isolate stale-data nodes if needed.
- Reconcile projections.
- Monitor to confirm data stays gone.
- Update runbooks and improve alerting.

**Root-cause analysis must precede "just delete it again."** If the resurrection source persists, another `DELETE` only masks the bug temporarily.

## 27. When Are Tombstones an Acceptable Cost?

Tombstones do not automatically mean bad design. In distributed systems, tombstones can be a **necessary cost to protect correctness**.

### 27.1. Healthy Workloads

- Write-heavy data with controlled TTL/`DELETE` rates;
- Bounded partition sizes;
- Queries mostly reading live regions;
- Well-matched compaction;
- Healthy, complete repairs;
- Disk usage and latency within SLOs.

Here, tombstones are a normal part of engine operation.

### 27.2. Workloads That Cause Severe Pressure

- Multi-minute TTLs on billions of cells/hour inside the same partitions;
- Repeated range `DELETE`s over giant partitions;
- Scanning huge amounts of expired data to retrieve a few live rows;
- Many columns with mismatched TTLs inside one row;
- Long-running or failing repairs;
- Late-arriving data breaking time-window compaction cleanup.

In these cases, revisit the **data model and lifecycle**, not just one tuning knob.

## 28. Rules for Choosing Safe Retention by Business Need

High-value transactional tables require different policies than regenerable telemetry.

| Characteristic | Carts / orders | Sensor telemetry | Caches / read models |
|---|---|---|---|
| Impact of zombie | Can corrupt transactions | Can skew reports | Stale or broken UX |
| Recovery source | Operation log / business state | Raw sensor data if retained | Authoritative source |
| TTL | Business-dependent | Typically clear retention | Typically short |
| Tombstones / repair | Must protect strictly | Tune for throughput | Can rebuild completely |
| Reconciliation | Critical | Depends on reporting accuracy | Very helpful |
| Data-loss tolerance | Usually low | Product-dependent | Can be high if rebuildable |

No single `gc_grace_seconds` value fits every table, especially when downtime, repair, compaction, and risk differ widely.

### 28.1. Never Judge Deletion Safety by Per-Request Latency Alone

A `DELETE` API with 15 ms p99 latency does not prove data won't resurrect a week later. Distributed correctness also depends on replica state days afterward.

Measure **long-term operational health**: repair coverage, node downtime, tombstone age, and correctness audits.

### 28.2. Never Solve Capacity by Extending Grace Indefinitely

Retaining tombstones for 365 days reduces one purge risk while making reads, compaction, and disk usage painful to operate. If nodes regularly stay offline for months, the deeper problem is **failed-node handling or topology**, not needing a longer grace period.

## 29. Common Mistakes

**"If `DELETE` succeeded, every replica deleted it immediately."** No. Consistency levels can acknowledge before all replicas receive the mutation.

**"Tombstones are junk, so purge them ASAP."** No. They may be the sole proof that old data was deleted.

**"`gc_grace_seconds` is the record TTL."** No. It governs tombstone retention to protect convergence.

**"After 10 days tombstones vanish automatically."** No. Purging also depends on compaction and safety checks.

**"RF=3 guarantees zero zombies."** No. An offline replica can still miss `DELETE`s.

**"Using `QUORUM` prevents resurrection forever."** Not if tombstones purge before a stale replica is synchronized.

**"Hinted handoff replaces repair."** No. Hints expire and do not cover all prolonged divergence.

**"Scheduled repair is enough."** Not enough. Repairs must **complete successfully** across the required scope.

**"Just turn a node back on after 20 days offline."** Dangerous if grace is shorter and the node holds stale data.

**"Setting `gc_grace_seconds` to 0 to trim tombstones is safe."** Not unless topology, repair, and compaction rules prove it safe.

**"Compaction fixes zombies."** Compacting one replica does not ship `DELETE`s to other replicas; poorly timed compaction can purge needed markers.

**"Read repair fixes every partition."** No. Unread data and out-of-scope ranges still require anti-entropy repair.

**"TTL creates no tombstones."** False for Cassandra: expired data participates in tombstone and compaction mechanics.

**"If SSTables show no tombstones, no old values remain anywhere."** False—offline replicas, backups, or downstream pipelines may still hold them.

**"Pre-`DELETE` backups can be restored to production without replaying deletes."** That resurrects old data.

**"Once a read model deletes an item, old events cannot recreate it."** False unless version/tombstone guards or idempotency exist.

**"Every reappearing record is a Cassandra bug."** No. It can stem from new app writes, caches, CDC, restores, timestamps, or business retries.

**"Logical expiration means bytes vanished everywhere."** No. Physical cleanup and backup retention follow separate schedules.

## 30. Hands-On Exercises

### Exercise 1 — Quorum `DELETE` and Offline Replicas

RF=3, A and B online, C offline. `DELETE` is acknowledged by A and B.

**Question:** Does C necessarily know about the `DELETE`? What happens if C returns after A and B purge the tombstone?

**Hint:** C may be unaware of the `DELETE`. If the marker is gone while C holds the old value, zombie data can occur.

### Exercise 2 — Grace Expiration and Compaction

A table has `gc_grace_seconds=864000`. Exactly 10 days after a `DELETE`, no relevant compaction has run yet.

**Question:** Can you conclude the tombstone is gone?

**Hint:** No. Passing grace only satisfies the time condition; actual purging waits for compaction and safety checks.

### Exercise 3 — Repair Schedule

Grace is 10 days; a repair job runs every 7 days, yet one run fails after 10% of token ranges.

**Question:** Can the entire dataset be considered repaired within 7 days?

**Hint:** No. Track **successful completion** scope and rerun failed ranges before crossing the safety window.

### Exercise 4 — Hinted Handoff

A node is offline for 15 days. Operations says "no repair needed because hints will replay everything."

**Question:** Is that reasoning safe?

**Hint:** Never assume so. Hints have bounded retention/limits; check node state, grace, and official repair/rebuild procedures.

### Exercise 5 — Out-of-Order Timestamps

A `DELETE` carries timestamp 500. A new `INSERT` runs later in wall-clock time, yet the writer supplies timestamp 450.

**Question:** What can happen?

**Hint:** The tombstone at timestamp 500 can shadow mutation 450. Control timestamps/clocks rather than assuming wall-clock request order wins.

### Exercise 6 — TTL and Tombstones

A sessions table uses a 5-minute TTL on every cell and ingests millions of sessions per hour.

**Question:** Even with zero manual `DELETE`s, why can the cluster face heavy tombstone/compaction pressure?

**Hint:** TTL-expired cells carry deletion semantics; the engine must manage tombstones and clean them up safely.

### Exercise 7 — Cell Delete or Partition Delete?

In a table keyed by `(device_id, day)`, the app wants to remove all of yesterday's readings for D1.

**Question:** How does deleting each cell differ from deleting the partition? What caveats apply?

**Hint:** Marker scopes differ; deleting a partition writes a broad tombstone. Still account for replication, grace, compaction, and read costs.

### Exercise 8 — Scanning Tombstone-Heavy Partitions

A `LIMIT 100` query scans millions of expired cells.

**Question:** Why doesn't `LIMIT` guarantee reading only 100 cells?

**Hint:** The engine must skip dead values to collect 100 live rows. Review bucketing, TTL patterns, compaction, and query paths.

### Exercise 9 — Snapshot Restore

Backup at T1 contains P100. `DELETE` runs at T2. At T3, backup T1 is restored into live production.

**Question:** What is the risk, and what information is needed to restore cleanly?

**Hint:** Old P100 can resurrect; you need post-T1 mutation/delete history, recovery milestones, replay, data permissions, and reconciliation.

### Exercise 10 — Out-of-Order Event Replay

Source emits:

~~~text
v10 UPSERT P100
v11 DELETE P100
~~~

Projector receives `v11` first and `v10` second.

**Question:** If the sink completely erased the document without storing version metadata, what can happen?

**Hint:** `v10` can recreate P100. Keep projection-layer version markers/tombstones or another ordering guard.

### Exercise 11 — Read Consistency

One replica missed a `DELETE` and still returns the old value, while tombstones remain on two other replicas.

**Question:** Is this already a post-purge zombie, or could it just be a stale read?

**Hint:** It can be a stale read from unconverged replicas. Post-purge zombies occur when deletion evidence is lost and stale data gets accepted back.

### Exercise 12 — Choosing `gc_grace_seconds`

Table A holds hard-to-recover orders; Table B holds regenerable telemetry. Operations wants to set grace to 0 on both to save disk.

**Question:** What facts must be gathered before deciding?

**Hint:** Repair cadence/coverage, node downtime, topology, compaction, backups/restores, business risk, and rebuildability. Never pick a single value by gut feel.

### Exercise 13 — TWCS and Late Writes

An event table uses a 30-day TTL, yet daily imports add records whose `eventTime` is three months old.

**Question:** Why may TWCS/window-based retention fail to behave as expected?

**Hint:** Late/out-of-order data mixes data across time buckets; inspect write time, TTL, SSTable windows, compaction, and true retention goals.

### Exercise 14 — Privacy and Personal Data Erasure

The user source deleted U42, yet search and vector indexes still hold U42's profile.

**Question:** Does tuning Cassandra's `gc_grace_seconds` solve everything?

**Hint:** No. Propagate deletes to read models, delete chunks/caches, reconcile, handle backup retention per policy, and block replays.

### Exercise 15 — Node Returning After 16 Days

RF=3, grace 10 days. Node C holds old data and was offline for 16 days while A and B compacted repeatedly.

**Question:** Is the safer operational step restarting C immediately, or investigating and considering a rebuild?

**Hint:** Investigate before exposing old data to the ring; verify repair/grace/compaction and consider rebuilding or replacing per product runbook.

### Exercise 16 — Distinguishing Resurrection Sources

A cart shows P100 after it was deleted. Three hypotheses exist:

1. A stale replica missed the tombstone and rejoined.
2. A consumer replayed `UPSERT v3` after `DELETE v4`.
3. The user legitimately re-added P100.

**Question:** Which logs/metadata distinguish them?

**Hint:** Operation ID, writer identity, storage timestamp, aggregate version/generation, delete event, replica/repair history, source state, and request audit logs.

## 31. Design and Operations Checklist

Whenever a NoSQL table uses `DELETE` or TTL, verify:

- [ ] Which storage and deletion mechanism does the table use?
- [ ] Are tombstones generated at cell, row, range, or partition granularity?
- [ ] Across how many replicas and data centers is data replicated?
- [ ] What consistency levels are used for `DELETE` and `READ`?
- [ ] Can replicas stay disconnected for extended periods?
- [ ] What is the tombstone retention window or deletion policy?
- [ ] How are repairs scheduled and **verified complete**?
- [ ] If a node is offline past the safety window, what does the runbook dictate?
- [ ] Does the compaction strategy fit the TTL/delete pattern?
- [ ] Do tombstones slow down queries or compaction?
- [ ] Does the app supply manual write timestamps?
- [ ] Could backups/restores revert to pre-`DELETE` snapshots?
- [ ] Could event streams/read models replay stale `UPSERT`s?
- [ ] Do version/tombstone/generation guards block stale upserts?
- [ ] Is there cross-system reconciliation for deleted records?
- [ ] Are logical expiration, physical cleanup, and backup retention clearly separated?
- [ ] Have replica downtime, restores, and out-of-order replays been tested?

This is a design checklist; applying any configuration change requires documentation and runbooks for the **exact engine, version, and topology**.

## 32. Summary

In a distributed database, **a delete cannot always be understood as "immediately erasing bytes everywhere."** Replicas can retain stale versions, and storage engines keep data and deletion markers across SSTables until compaction. Tombstones act as **newer-version evidence**, ensuring a `DELETE` or expired TTL beats older values during reads and synchronization.

In Cassandra, `gc_grace_seconds` is critical for keeping tombstones alive long enough for repairs and recovering offline replicas. If a replica holds stale data too long while healthy replicas purge tombstones, deleted data can **resurrect** when that replica returns. Setting a grace period does not run repair by itself, and passing grace does not mean instant purging—compaction, replica state, and engine safety conditions all apply.

A resilient design combines **appropriate tombstone retention, completed anti-entropy repairs, safe handling of long-offline nodes, disciplined timestamps, fitting compaction, aligned backup/restore, and version-aware replay in read models**. Track tombstone pressure, read latency, repair coverage, and deletion reconciliation continuously.

**Core principle:** Never discard deletion evidence before you have solid grounds to know stale copies can no longer merge back into live state. And never treat a record's disappearance from query results as proof it has vanished from the entire system.

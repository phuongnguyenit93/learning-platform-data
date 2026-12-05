# Expired Data, Compaction, and When Disk Space Is Reclaimed

In **Apache Cassandra**, setting `TTL 3600` does not mean that one hour later, data immediately vanishes from every SSTable file and disk space is freed right away. **TTL (*Time To Live*)** determines when a value becomes invalid at the read layer. After expiration, Cassandra must still handle deletion information across multiple replicas, typically in the form of **tombstones**. Only when an eligible **compaction** runs—ensuring all safety conditions are satisfied—can expired data and its corresponding tombstones be removed from active SSTables.

Distinguishing these three milestones answers practical questions:

- "Why does `SELECT` no longer show the record yet disk usage hasn't dropped?"
- "Why does a table with TTL still generate many tombstones and slow down read queries?"
- "Is `gc_grace_seconds` how long data stays readable after TTL?"
- "Can we set `gc_grace_seconds` to 0 to reclaim disk space faster?"
- "When should `TimeWindowCompactionStrategy` (TWCS) be used, and why does it fit only certain write patterns?"
- "How does a **Spring Data Cassandra** application set TTL properly, test expirations, and measure cluster impact?"

This lesson belongs to the **TTL and tombstones** chapter of the **Spring Data Cassandra** module. Its content connects CQL, partition keys, entity mapping, repositories, `CassandraTemplate`, the Java Driver, consistency levels, and distributed database operations.

> **Core principle:** **Logical expiration does not equal immediate physical deletion.** TTL makes values invalid on reads after expiration; tombstones serve deletion reconciliation across replicas; compaction determines when expired data can be purged from SSTables under safety rules.

## 1. Three Time Milestones to Remember

Suppose an order note is created at 10:00 with a 60-minute TTL. For a simplified example, ignore clock skew and cluster jitter:

| Milestone | Logical State | Storage State to Understand |
| --- | --- | --- |
| 10:00 — data written | `delivery_note` is valid | Cell holds value and TTL/expiration metadata |
| 11:00 — TTL expires | Value is no longer returned as live data | Expired value is treated by Cassandra as deleted data / tombstone |
| After 11:00, before purge eligibility | Value not visible on reads | SSTables may still contain expired cell and deletion metadata |
| After required grace period elapses | Still not visible on reads | Tombstone **may become eligible** to be purged in a suitable compaction |
| After valid purging compaction | Still not visible on reads | Old SSTables are replaced by new SSTables without the purged data |

There is no single countdown timer guaranteeing that at 11:00 plus `gc_grace_seconds` disk usage will drop.

```mermaid
flowchart TD
    A["Write cell with TTL"]
    B["Live cell: SELECT returns value"]
    C["TTL expires: value no longer live"]
    D["Expired cell / tombstone"]
    E{"Safe to purge?"}
    F["No: keep deletion metadata"]
    G["Yes: wait for eligible compaction"]
    H["New SSTable omits removed data"]
    I["Active SSTable disk usage may drop"]
    A --> B --> C --> D --> E
    E -->|No| F
    E -->|Yes| G --> H --> I
    F --> E
```

This diagram shows only the general lifecycle. Tombstone retention, shadowed data in other SSTables, snapshots, compaction policies, and Cassandra version details all affect physical deletion timing.

### Two Different Meanings of "Deleted"

**Logical deletion:** A query with proper CL after TTL expiration does not return the expired value as live data.

**Physical reclamation:** Data/tombstones are no longer stored in active SSTables after safe compaction and removal of old SSTable files finish. Snapshots or off-cluster backups may still hold copies, so "reclaimed from active SSTables" **does not automatically mean erased from all storage/backup systems**.

## 2. Cassandra Stores Data by Partition and Cell

To understand TTL, first understand that Cassandra stores data **by partition**, with **clustering columns** locating rows inside each partition. Each regular cell can carry a timestamp and TTL metadata depending on the write operation.

A table for daily customer event logs:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.events_by_customer_day (
    tenant_id uuid,
    customer_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    summary text,
    payload text,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Explanation:

1. `(tenant_id, customer_id, bucket_day)` is the **composite partition key**.
2. `event_time` and `event_id` are **clustering columns**, ordering events within each partition.
3. `event_type`, `summary`, and `payload` are **regular columns**.
4. One customer can have many events in the same day/partition; partition size must be bounded against write rate and physical bytes.
5. Cassandra distributes partition replicas per RF and replication strategy—it does not auto-sync separate read-model tables.

**TTL is not a partitioning scheme.** If all data for one user lands in an oversized partition, adding TTL still won't fix a bad partition key. Design buckets/shards around read patterns and scale.

## 3. Cassandra TTL: Units and Scope

TTL is a data lifespan measured in **seconds** when using CQL `USING TTL`. Example:

```sql
INSERT INTO commerce_ks.events_by_customer_day (
    tenant_id, customer_id, bucket_day,
    event_time, event_id, event_type, summary, payload
)
VALUES (
    11111111-1111-1111-1111-111111111111,
    22222222-2222-2222-2222-222222222222,
    '2026-11-25',
    '2026-11-25T03:00:00Z',
    33333333-3333-3333-3333-333333333333,
    'VIEWED',
    'Viewed product',
    '{"source":"mobile"}'
)
USING TTL 3600;
```

The regular columns written in the mutation receive their corresponding expiration under Cassandra's TTL rules. **Primary key** columns needed to identify the partition/row are not treated as regular cells with independent TTLs. When all live data in a row expires, the row may no longer appear in read results.

### TTL Does Not Behave Identically Across All Data Types

- Regular `text`, `int`, or `timestamp` columns can carry TTL when written with suitable APIs.
- **Counter columns** follow separate rules and do not support TTL like regular columns.
- Collections, UDTs, static columns, row markers, and special mutations have version- and write-specific semantics.
- Never assume every element inside a collection automatically has an independent TTL like a regular column without checking your actual schema and CQL.
- TTL has representation/expiration bounds; for very long TTLs, check limits and overflow policies in your Cassandra version rather than assuming huge numbers always work.

### When Does TTL Start?

In the standard model, TTL counts from the write time / associated timestamp under Cassandra's clock mechanics. Node/coordinator clocks, supplied timestamps, and version limits can affect results. Do not treat TTL as a millisecond-accurate timer or scheduler replacing a workflow with explicit deadlines.

For example, `TTL 3600` means the value is designed to become invalid after roughly **3600 seconds** per Cassandra semantics—there is no background job waking up at exact second 3600 to delete files.

## 4. Column-Level TTL: Updating One Column Does Not Always Affect Others

Suppose a separate table stores order status and delivery notes:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.order_notes_by_id (
    tenant_id uuid,
    order_id uuid,
    status text,
    delivery_note text,
    updated_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Seed data:

```sql
INSERT INTO commerce_ks.order_notes_by_id (
    tenant_id, order_id, status, delivery_note
)
VALUES (
    11111111-1111-1111-1111-111111111111,
    44444444-4444-4444-4444-444444444444,
    'PENDING',
    'Leave package at front desk'
);
```

Update only `delivery_note` with a 600-second TTL:

```sql
UPDATE commerce_ks.order_notes_by_id
USING TTL 600
SET delivery_note = 'Call upon arrival'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 44444444-4444-4444-4444-444444444444;
```

Assuming no table `default_time_to_live` and no concurrent writes:

- The new `delivery_note` gets a 600-second TTL.
- `status = 'PENDING'` does not get a new TTL **just because it shares the same row**.
- `updated_at`, if not written, does not automatically receive a new timestamp as a regular column.
- When `delivery_note` expires, `status` can still remain.

**Do not confuse cell-level TTL with "delete the whole row after 10 minutes".** For a row to vanish from reads, look at all live cells/row markers and the TTL policies of all written data.

### Not All Update Methods Preserve TTL

If a column currently has a TTL and the application **rewrites that column's value**, the new write can alter the cell's TTL/timestamp per the statement and table defaults. Rewriting the identical string does not mean the data keeps its old expiration time.

Example:

```sql
UPDATE commerce_ks.order_notes_by_id
USING TTL 1200
SET delivery_note = 'Call upon arrival'
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 44444444-4444-4444-4444-444444444444;
```

This is a **new write**, giving a 1200-second TTL to the column updated in the statement. Never read an old cell and rewrite it to "keep it unchanged" when the application doesn't actually intend to refresh it.

## 5. How to Inspect TTL with CQL

CQL provides `TTL(column)` to observe the **remaining lifespan** of a corresponding cell when the column/data type supports it.

```sql
SELECT status,
       delivery_note,
       TTL(delivery_note) AS note_ttl,
       WRITETIME(delivery_note) AS note_write_time
FROM commerce_ks.order_notes_by_id
WHERE tenant_id = 11111111-1111-1111-1111-111111111111
  AND order_id = 44444444-4444-4444-4444-444444444444;
```

How to interpret:

| Result of `TTL(delivery_note)` | Possible Interpretation |
| --- | --- |
| Positive number | Remaining TTL at read time |
| `null` while column has a value | May be a cell without TTL |
| `null` when column has no value | May have expired, been deleted, or never been written |
| Query returns no row | No live row observed for this request; says nothing about physical bytes |

**`SELECT` does not let you see physical tombstones.** You cannot claim "compaction cleaned everything" merely because `TTL(column)` is `null` or a query returns empty results.

`WRITETIME(column)` reflects the column's write timestamp when queryable; it is not when Cassandra finally reclaims disk space. Both `TTL` and `WRITETIME` have limits on certain column types/collections/counters, so verify against your real schema.

### Practicing Short-TTL Testing

1. Use an isolated test keyspace/table.
2. Write a note with `USING TTL 20`.
3. Read immediately and verify `TTL(note)` is a reasonable positive number.
4. After TTL expires, read again and verify the note is no longer a live value.
5. Do not expect disk usage to drop immediately.
6. Avoid 1-second TTLs in integration tests vulnerable to clock/scheduling jitter; choose margins with comfortable headroom.

## 6. Table Default TTL

Cassandra has the **`default_time_to_live`** table property, applying a default TTL to written data unless overridden appropriately.

Example creating a history table that only needs about one day of retention:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.short_lived_events (
    tenant_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    message text,
    PRIMARY KEY ((tenant_id, bucket_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC)
  AND default_time_to_live = 86400;
```

`86400` seconds equals one day. A new table with this default policy subjects cells written without an explicit TTL to the table's expiration under Cassandra semantics.

Illustrative `ALTER TABLE`:

```sql
ALTER TABLE commerce_ks.short_lived_events
WITH default_time_to_live = 172800;
```

**Changing default TTL does not automatically rewrite history.** It does not retroactively grant a fresh 2-day lifespan to every existing cell; older cells retain TTL/timestamp metadata from prior writes.

### What Does TTL 0 Mean?

In supporting Cassandra versions, `USING TTL 0` is used when you want to **attach no TTL to a new write / remove TTL on a rewritten column** under current semantics, including overriding table default TTL. Never confuse "TTL 0" with "expire immediately". Verify exact behavior on your cluster version and with `default_time_to_live` before using it.

**Warning:** A statement rewriting a column to clear its TTL can also alter its timestamp/value under concurrency. Never run `USING TTL 0` as a table-wide maintenance operation without a plan.

### Default TTL Differs from `gc_grace_seconds`

| Property | Role |
| --- | --- |
| `default_time_to_live` | Default lifespan for newly written values |
| `USING TTL N` | TTL for values written by that specific mutation |
| `gc_grace_seconds` | A factor keeping deletion markers long enough to reduce risk of old data returning from unsynced replicas |
| Compaction strategy | Rules for merging/replacing SSTables and opportunities to purge unneeded data |

These two durations do not add together into a **guaranteed disk-reclamation deadline**.

## 7. What Are Tombstones and Where Do They Come From?

Cassandra maintains multiple replicas. If one replica receives a delete while another replica is temporarily offline, merely erasing bytes on the online replica is not enough. The offline replica can come back with the old value, and during reconciliation Cassandra must know that the value was deleted.

A **tombstone** is deletion marker metadata letting Cassandra resolve this using timestamps and distributed storage rules.

Common causes:

| Action | Situation Creating Tombstones |
| --- | --- |
| `DELETE col FROM ... WHERE key = ...` | Deleting one column |
| `DELETE FROM ... WHERE partition/clustering key ...` | Deleting a row or range of data |
| `UPDATE ... SET col = null` | Null mutation signifying deletion of a regular column |
| `USING TTL N` when N expires | Expired cell treated as deleted data |
| Deleting/modifying collections via CQL | Can generate collection/range/element tombstones depending on operation |
| Deleting a clustering range | Range tombstone shadowing rows within the interval |

Not all tombstones share the same structure. **Cell tombstones, row tombstones, range tombstones, partition deletions**, and collection deletions each carry distinct costs and behaviors.

### A Tombstone Is Not a Row "Marked as Live Data"

A tombstone **never materializes as a Java entity** when read by a repository. It lives in Cassandra's internal representation to enforce delete/write ordering. `repository.findById(...)` returning `Optional.empty()` does not distinguish whether the key never existed, hit its TTL, or was deleted.

### Null Differs from UNSET

In a prepared statement, three states can occur:

| Bound Value on a Regular Column | Logical Mutation Effect |
| --- | --- |
| Concrete value | Writes new value |
| `null` | Deletes corresponding value; can create tombstone |
| `UNSET` | Applies no write to that column |

A PATCH request omitting a field should map to **leave column untouched**; an explicit null can map to **delete column** per API contract. If a service conflates both cases, it can create mass tombstones whenever clients merely want to update a different field.

## 8. Why Can't Tombstones Be Deleted Immediately?

Suppose replicas A and B receive a delete at T1, while replica C is offline and still holds the older value written at T0.

```mermaid
sequenceDiagram
    participant App as Service
    participant A as Replica A
    participant B as Replica B
    participant C as Replica C (offline)
    App->>A: DELETE note at T1
    App->>B: DELETE note at T1
    Note over C: C still holds old note from T0
    Note over A,B: Keep tombstone with delete timestamp
    C-->>A: C returns with old data
    A->>C: Sync/reconciliation needs to know deletion T1
    Note over A,C: If deletion marker is purged too early, old data risks reappearing
```

The phenomenon where deleted data **reappears** because a stale replica returns after deletion markers were purged too early is called **zombie data** or **data resurrection**.

To mitigate this risk, Cassandra retains deletion information for an appropriate window and requires proper repair/availability practices. `gc_grace_seconds` is part of this mechanism, though it does not replace **anti-entropy repair**.

### Tombstones Can Also Shadow Data in Other SSTables

Even on the **same node**, a newer tombstone can shadow older data sitting in another SSTable:

```text
SSTable-01: note = "Deliver after 18:00"  (older timestamp)
SSTable-02: DELETE note                   (newer timestamp)
```

If `DELETE note` in SSTable-02 were dropped while the old value remained readable in SSTable-01, reads could resurrect the old data. **Compaction must account for overlapping/shadowed data and corresponding purge conditions**.

That is why compaction cannot simply drop every tombstone the instant `gc_grace_seconds` elapses without checking related files.

## 9. `gc_grace_seconds` Is Not an Auto-Free-Disk Timer

`gc_grace_seconds` is a table property governing tombstone retention safety under Cassandra semantics, commonly defaulting to **864000 seconds (10 days)** in many versions—though you **must inspect the real table config** instead of assuming that number always applies.

Example setting a table property in a vetted environment:

```sql
ALTER TABLE commerce_ks.order_notes_by_id
WITH gc_grace_seconds = 864000;
```

This is a schema configuration example, **not a recommendation to re-run** if the table is already managed via migrations.

### Timeline Illustration

Assumptions:

- Cell TTL: 1 hour.
- Cell expires at **11:00**.
- `gc_grace_seconds = 864000` (10 days).
- Replicas/repair and SSTable overlap are in normal state.

```text
10:00   Write note with TTL 3600
11:00   Note logically expires; reads stop seeing note
        |
        | Expiration/deletion info must still be retained safely
        |
+10 days from the relevant deletion/expiration milestone
        May satisfy grace, BUT not guaranteed purged yet
        |
        | Wait for suitable compaction and other safety checks
        v
        New SSTable may drop old data/tombstones
        |
        v
        Active SSTable disk usage may drop
```

**There is no fixed formula `TTL + gc_grace_seconds = exact disk-freed time`.** The grace period is only one condition. Compaction may run later, or data may stay pinned by SSTable overlap, snapshots, or other safety rules.

### Should You Set `gc_grace_seconds = 0`?

Never treat this as a default optimization. Dropping to 0 when replicas face long outages, incomplete repairs, or complex delete workloads increases **data resurrection** risk. Certain workloads with uniform TTLs, immutable writes, and specialized operations might consider different settings, but only after thoroughly analyzing **Cassandra version, repair mechanics, maximum downtime, backup/restore, compaction strategy**, and proving safety on a real cluster.

A statement like:

```sql
ALTER TABLE commerce_ks.order_notes_by_id
WITH gc_grace_seconds = 0;
```

is shown **solely to recognize a risky configuration**, not as an exercise to run in production.

## 10. How Do Repair and the Grace Period Relate?

In Cassandra, **anti-entropy repair** lets replicas exchange/reconcile data to prevent divergence. If a replica stays down longer than the deletion-marker retention policy without timely repair, stale records can pose resurrection risks when it rejoins.

Operational principles:

1. Know each table's `gc_grace_seconds`.
2. Know maximum tolerable node downtime and recovery time.
3. Schedule **repairs that safely finish** within version-recommended bounds, instead of scheduling blindly without tracking completion.
4. Alert on failed/stalled repairs and replica divergence.
5. Account for old snapshot restores and node bootstrap/rebuild workflows.
6. Never lower grace to "cure" low disk space without analyzing the full replica lifecycle.

### Does Hinted Handoff Replace Repair?

**No.** Hints help replay some missed mutations within the hint retention window, but have time/size caps and do not replace anti-entropy repair. Never conclude "because hints are enabled, `gc_grace_seconds` can be 0".

### Is TTL Less Risky Than `DELETE`?

TTL expiration uses expiration-timestamp metadata, but you should not assume **`grace = 0` is always safe** for every table or version. Repeatedly modified rows, varying TTLs, overlapping SSTables, snapshot restores, and downtime complicate purge conditions. Evaluate with a well-grounded operational strategy.

## 11. What Is Compaction?

Cassandra stores data on disk in SSTables. SSTables are largely **immutable**: on updates/deletes, the system writes new mutations rather than mutating bytes in place across old SSTables. **Compaction** merges/rewrites SSTables to organize data efficiently, resolve shadowed versions, and purge data/tombstones once eligible.

```mermaid
flowchart TD
    W["Write / delete / TTL"]
    M["Memtable"]
    S1["SSTable A: older data"]
    S2["SSTable B: newer data or tombstone"]
    C["Compaction reads eligible SSTables"]
    P{"Safe to purge?"}
    O["Output SSTable retains needed data"]
    K["Retain tombstone if not yet eligible"]
    W --> M --> S2
    S1 --> C
    S2 --> C
    C --> P
    P -->|Yes| O
    P -->|Not yet| K --> O
```

Compaction is not a CQL `DELETE`, nor does it trigger at the exact moment each TTL expires. It depends on the compaction strategy, SSTable counts/ages/sizes, write rates, available resources, and operational throttling.

### Why Can Disk Usage Rise Before It Falls?

When compaction writes a new SSTable, Cassandra requires **temporary disk headroom** to hold the output before the input SSTables are released. Consequently, forcing heavy compaction on a nearly full disk full of tombstones **can make things worse**.

Monitor available disk, pending compactions, and compaction throughput. Never force large compactions without disk headroom and a plan.

## 12. Compaction Strategies: STCS, LCS, and TWCS

Cassandra offers several strategies for organizing SSTables. Three common ones:

| Strategy | General Idea | Considerations for TTL/Tombstones |
| --- | --- | --- |
| **STCS — SizeTieredCompactionStrategy** | Groups SSTables of similar sizes | Fits some write-heavy workloads; merge timing doesn't align with TTL, so tombstones can linger |
| **LCS — LeveledCompactionStrategy** | Organizes SSTables into levels to bound overlap | Often bounds SSTables touched per read, at the cost of higher write/compaction amplification |
| **TWCS — TimeWindowCompactionStrategy** | Groups SSTables into time windows | Especially worth considering for time-series, write-once, uniform-TTL data with minimal old-row updates |

No strategy guarantees that **every newly expired cell is immediately physically deleted**. Suitability depends on query/read patterns, write timing, updates, tombstones, disk, and version.

### STCS

STCS groups SSTables of comparable size. If a workload keeps writing fresh data while certain large old SSTables sit uncompacted for a long time, tombstones or expired cells can remain in active storage far beyond their TTL.

Do not assume STCS "never cleans tombstones"; outcomes depend on actual compaction runs and safety checks.

### LCS

LCS organizes SSTables into levels to reduce overlap on applicable reads, trading off extra write/compaction work. When tables see many updates/deletes alongside read-heavy workloads, LCS may be worth testing—chosen for data patterns, not merely hoping disk drops after TTL.

### TWCS

TWCS separates SSTables into **time windows**. For **append-only, rarely edited event/log data with fairly uniform TTL**, the system can more easily identify SSTables or windows whose contents have entirely expired.

Example short-lived time-series table:

```sql
CREATE TABLE IF NOT EXISTS commerce_ks.ephemeral_metrics_by_device_day (
    device_id uuid,
    bucket_day date,
    event_time timestamp,
    event_id uuid,
    metric_value double,
    PRIMARY KEY ((device_id, bucket_day), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id DESC)
  AND default_time_to_live = 604800
  AND compaction = {
      'class': 'TimeWindowCompactionStrategy',
      'compaction_window_unit': 'DAYS',
      'compaction_window_size': '1'
  };
```

Choosing a 7-day TTL and 1-day compaction window here **is purely to illustrate syntax**. There is no universal rule that "7-day TTL requires a 1-day window"; window size should match ingest rate, SSTable size, active window count, and operational policy.

## 13. Why TWCS Is Not a Good Fit for Every TTL Table

TWCS typically excels when all of these traits hold:

- **Append-only** or nearly write-once event/log data.
- Write timestamps align closely with real wall-clock time.
- Relatively uniform TTL across the table or window.
- Minimal edits/deletes to older rows.
- Clear expiration boundaries so whole windows expire together.

Watch out if you have:

1. **Late/out-of-order writes:** Delayed events written into old partitions/times break the uniform-expiration assumption inside SSTables.
2. **Updates to old rows:** A fresh update to an old row lands in a different window's SSTable, increasing cross-window overlap between tombstones/timestamps and older data.
3. **Wildly varying TTLs:** One SSTable holds live data mixed with expired data, preventing clean whole-file drops.
4. **Frequent overwrites/deletes on the same key:** Tombstones and prior values scatter across different SSTables/windows.
5. **Clock skew or arbitrary custom timestamps:** Compaction window ordering gets distorted.
6. **Snapshots/backups pinning SSTables:** Physical disk remains consumed even after active SSTables compact.

**Never pick TWCS solely because a column has a TTL.** Choose based on **workload shape and lifecycle**, and benchmark read/write paths, compaction, and SSTable counts on realistic data.


## 14. Why Isn't Expired Data Reclaimed Even After Compaction?

A common scenario:

```text
Day 1:  Write event with TTL = 1 day
Day 2:  Event expires; queries no longer return it
Day 3:  Data still consumes disk
Day 12: Many days later, disk usage still hasn't dropped noticeably
```

That alone is **insufficient** to conclude TTL is broken. Possibilities to investigate:

1. **Grace period has not elapsed** for relevant deletion markers.
2. **No eligible compaction** has run on the SSTables needing merging.
3. **Shadowed data sits in other SSTables** and cannot yet be safely purged.
4. **Live cells remain** with longer TTLs or no TTL inside the same SSTable.
5. **Updates to old rows** cause SSTables from different times to overlap.
6. **Snapshots/backups retain files** no longer used by the active table.
7. **Continuous new writes** grow disk faster than expired data is reclaimed.
8. **Compaction is backlogged**, throttled, or starved of disk/resources.

### Conditions for Safe Purging

Conceptually:

```mermaid
flowchart TD
    A["Expired cell / deletion marker"]
    B{"Passed grace per rules?"}
    C{"No older values could resurrect?"}
    D{"Eligible compaction/cleanup ran?"}
    E["Can drop from output SSTable"]
    F["Not purged yet; retain metadata"]
    A --> B
    B -->|No| F
    B -->|Yes| C
    C -->|Uncertain| F
    C -->|Yes| D
    D -->|Not yet| F
    D -->|Yes| E
```

This diagram simplifies the internal algorithms of Cassandra and its compaction strategies. Real conditions also depend on version, timestamps, compaction scope, overlapping SSTables, tombstone policies, and safety guards. Never label data "safe to erase" solely via a timer calculation on the application server.

### Should You Force Major Compaction to Free Disk Space?

**Not by default.** Major compaction consumes heavy I/O, CPU, and temporary disk space, directly impacting latency. With strategies like TWCS, it can also merge data across multiple windows, destroying time-window isolation.

Before running any compaction maintenance command, evaluate with your Cassandra version's operational tools, ensure ample disk headroom, check backlogs, and plan carefully. Never run it on production merely because a table has many tombstones.

## 15. How Do Tombstones Affect Read Performance?

A query must read, compare timestamps, and skip deleted cells/rows before returning live rows. When a partition or range holds huge numbers of tombstones, Cassandra may scan large amounts of data **just to find a handful of live rows**.

Example time-series event table:

```text
One customer/day partition:
  20,000 TTL-expired events
  10 live events

UI requests the 10 latest events:
  Cassandra may have to process many deletion markers
  depending on clustering order, data layout, and SSTables.
```

Exact numbers depend on clustering order, SSTable layout, query bounds, and version optimizations. Not every query on a tombstone-heavy partition touches all 20,000 markers.

### Warning Signs

- Request p95/p99 latency climbs as expired row counts grow.
- Driver frequently hits read timeouts on queries returning only a few entities.
- Cassandra logs warnings or aborts queries when scanned tombstones exceed configured thresholds.
- Very wide partitions with interleaved TTLs/DELETEs make range reads traverse large amounts of dead data.
- Compaction backlog and SSTable disk usage climb despite short retention.

**Reducing page size does not cure tombstone-heavy reads.** Driver page size only caps the target live rows per fetch; if Cassandra must scan thousands of tombstones to find live rows, server cost remains high.

### Tombstone Thresholds Are Not Business SLAs

Cassandra provides warning and failure thresholds when reads encounter too many tombstones, depending on version and metrics. Never simply raise thresholds to silence logs. Fix the workload: partition size, query ranges, TTL distribution, update/delete rates, and compaction policy.

## 16. Distinguishing TTL Retention from Privacy-Mandated Deletion

A product may carry two distinct requirements:

1. **Retention:** Events are readable for seven days, then no longer exposed in the API.
2. **Deletion/compliance:** Purge user data from all storage locations under a specific regulation.

TTL helps satisfy the first requirement, yet **is insufficient on its own to prove the second**.

| Where Data Can Live | Does Cassandra Table TTL Handle All of It? |
| --- | --- |
| Live cell in main table | TTL invalidates the cell upon expiration |
| Tombstone/expired cell in active SSTables | Waits for safety checks and compaction to purge |
| Offline replica | Must consider convergence, repair, and deletion policies |
| Cassandra snapshots | Can preserve old SSTables; needs separate lifecycle |
| Off-cluster backups | Have separate retention and purge/restore processes |
| CDC, event buses, logs, caches, search indexes | Not automatically deleted when Cassandra TTL expires |
| Other Cassandra read models | Do not sync expiration automatically without matching TTLs/mutations |

Therefore, write clear requirements:

- **Logical retention SLA:** After which deadline the API must stop returning data.
- **Physical storage reclamation objective:** Target speed for reclaiming space in the active dataset, without treating TTL alone as a hard guarantee.
- **Compliance deletion workflow:** Copies, backups, logs, derived stores, key management, and audit proofs handled per organizational policy.
- **RPO/RTO and restores:** When restoring an old snapshot, prevent resurrecting policy-deleted data.

**Never promise "7-day TTL guarantees bytes are permanently wiped after 7 days."** That misrepresents both Cassandra and backup lifecycles.

## 17. Spring Data Cassandra: How to Set TTL on Writes?

Spring Data Cassandra provides entity mapping, repositories, and `CassandraTemplate`. For TTL, always verify **the write method, framework version, and final emitted statement**.

Some versions offer the **`@TimeToLive`** annotation on entity properties or write options carrying TTL. However, annotation details, supported types, builder methods, and how entity TTLs map differ across releases. **Never assume `repository.save(...)` picks your intended TTL just because a Java field is named `ttl`.**

### Entity Mapping Does Not Automatically Vanish Whole Rows

Example entity:

```java
import java.io.Serializable;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("order_notes_by_id")
public class OrderNoteEntity {

    @PrimaryKey
    private OrderNoteKey key;

    private String status;
    private String deliveryNote;

    // Constructor/getters/setters and actual @Column mappings.
}
```

`OrderNoteKey` is a composite primary-key class that must be fully annotated with `@PrimaryKeyClass` and `@PrimaryKeyColumn`s matching the schema. This is a simplified entity snippet, **not standalone compilable source**.

Calling:

```java
repository.save(entity);
```

does not tell you what TTL gets applied. You must verify:

- Does the table have `default_time_to_live`?
- Does `save` take an insert or update path, and with what write options?
- Is a framework-supported TTL annotation present and read by the mapper?
- Which regular columns are actually written in the statement?
- Are null properties skipped, UNSET, or written as deletion markers on that API path?
- Are TTLs on existing cells refreshed by re-saving?

### Use `CassandraTemplate` When Specific TTLs Are Needed

`CassandraTemplate` provides write APIs and write options in supported versions. The safe path is **checking the API of your exact release**, writing an integration test with TTL, and confirming via `SELECT TTL(column)`.

Never copy an `insert(entity, options)` or `update(entity, options)` signature from another release's docs without checking builder/overload differences. When an application requires exact per-field TTLs, a CQL prepared statement with `USING TTL ?` is a clear, testable option.

## 18. Java Driver 4: Explicit Per-Request TTL Example

One way to avoid TTL ambiguity is using a prepared statement and binding TTL explicitly by intent.

```java
import java.util.Objects;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;

public final class ExpiringNoteWriter {

    private final CqlSession session;
    private final PreparedStatement updateNote;

    public ExpiringNoteWriter(CqlSession session) {
        this.session = Objects.requireNonNull(session);
        this.updateNote = session.prepare("""
            UPDATE commerce_ks.order_notes_by_id
            USING TTL ?
            SET delivery_note = ?
            WHERE tenant_id = ? AND order_id = ?
            """);
    }

    public void setNoteWithExpiry(
            UUID tenantId,
            UUID orderId,
            String note,
            int ttlSeconds) {

        if (tenantId == null || orderId == null) {
            throw new IllegalArgumentException("Missing order key");
        }
        if (note == null) {
            throw new IllegalArgumentException(
                "Use a separate explicit deletion operation"
            );
        }
        if (ttlSeconds <= 0 || ttlSeconds > 86400) {
            throw new IllegalArgumentException(
                "TTL outside permitted business range"
            );
        }

        BoundStatement statement = updateNote.bind(
                ttlSeconds, note, tenantId, orderId)
            .setConsistencyLevel(
                DefaultConsistencyLevel.LOCAL_QUORUM
            );

        session.execute(statement);
    }
}
```

Here:

- `USING TTL ?` is the bind marker for the TTL of cells written by this mutation.
- `ttlSeconds` is in seconds, capped at 86,400 in this example as a **business rule**, not Cassandra's global ceiling.
- `delivery_note` is a regular column written with TTL; regular columns **omitted from `SET`** are untouched by this statement.
- `tenant_id` and `order_id` form the mandatory primary key; neither may be null/UNSET.
- `LOCAL_QUORUM` is a policy example requiring appropriate RF/topology.
- `CqlSession` must be shared/managed across the application lifecycle, never created per HTTP request.

### What If You Want to Delete the Note Immediately?

Do not use `USING TTL 1` as a substitute for intentional deletion. Use an explicit delete mutation:

```sql
DELETE delivery_note
FROM commerce_ks.order_notes_by_id
WHERE tenant_id = ?
  AND order_id = ?;
```

The CQL above uses bind markers as a prepared-statement template. It logically deletes the column under Cassandra semantics and can create a tombstone immediately; TTL is an expiration policy, not a tombstone-avoidance trick.

### What If You Want to Keep the Note Unchanged?

Do not bind `null` into `SET delivery_note = ?`. Use a query updating only other columns or **UNSET** for skipped columns where the prepared statement/mutation supports it. Reading and rewriting the old note can inadvertently refresh TTL and increase write amplification.

## 19. Interaction Between TTL and Consistency Level

An expired cell is no longer live under Cassandra's semantics, yet replica synchronization, tombstones, and concurrent writes still require properly designed CL and repair.

Suppose RF = 3 in one DC:

- A `LOCAL_ONE` read contacts only one replica; it may be faster but risks reading stale state if mutations have not converged.
- A `LOCAL_QUORUM` read requires two local replicas, intersecting properly with `LOCAL_QUORUM` writes.
- `ALL` requires all replicas of the partition and is sensitive to slow/down replicas.

**TTL does not replace consistency.** An expiring TTL does not create multi-replica or multi-partition transactions. Quorum also does not speed up compaction or clear active SSTables.

### New Writes Before/After TTL Expiration

A new update to the same column creates a new cell with a fresh timestamp and TTL. Under competing mutations, Cassandra uses write timestamps plus reconciliation and deletion rules; never assume HTTP request arrival order equals final stored order.

For fields like `status` or access permissions, if expiration alters business behavior, test concurrent writes, TTL refreshes, replica lag, and caching. If you need "update only when old state matches", use conditional mutations/LWT where appropriate—not TTL alone.

## 20. Tombstones Across Multiple Partitions and Paging

Suppose a service calls:

```java
repository.findAllByKey_TenantIdAndKey_CustomerIdAndKey_BucketDay(
    tenantId, customerId, day
);
```

This method is an **example of a property-derived method name**, not proof every parser version supports that exact key path. It requires a schema with the full composite key, and on large partitions needs a proper paging API.

Common mistakes:

1. **`SELECT *` on a huge partition:** Returns many rows and may traverse many expired cells and tombstones.
2. **`LIMIT 20` on a query missing the partition key:** Does not fix a broken read path.
3. **Driver page size 20:** Only caps target rows per fetch; Cassandra may still scan many tombstones to locate live rows.
4. **Returning a large `List<T>`:** Java materializes all entities on the heap even though the driver paged underneath.
5. **Changing CL to cure tombstone scans:** May affect latency, without fixing layout or query root causes.

When partial display is needed, use `Slice` or compatible paging state with exact partition keys and clustering ranges—never SQL-style offset pagination.

### Reading Across Multiple Buckets

If data is bucketed by `bucket_day`, reading 7 days requires coordinating multiple partitions. Cassandra has no global cluster-wide ordering just because each partition uses `event_time DESC`.

A timeline API can:

- Walk buckets from newest to oldest.
- Track cursor/paging state for the current bucket.
- Cap both the number of buckets and rows per request.
- Advance to the next bucket once live data ends.
- Skip buckets containing only expired rows, while still measuring scan cost.
- Never reuse an older bucket's paging state for a newer bucket.

TTL bounds how long data stays live; **it does not design composite cursors for you**.

## 21. TTL and Workloads: Query-Driven Schema First

An events table might ingest millions of records per hour. Simply adding TTL to a table partitioned only by `tenant_id` without bucketing still allows partitions to grow huge:

```sql
-- Pattern to avoid at high volume:
PRIMARY KEY ((tenant_id), event_time, event_id)
```

If one tenant drives heavy traffic, all events over a long span share one partition. Even after rows expire, storage metadata/tombstones inside SSTables can make reads very expensive.

Better design tailored to the use case:

```sql
PRIMARY KEY ((tenant_id, customer_id, bucket_day),
             event_time, event_id)
```

Or combine sharding/bucketing matched to actual throughput, rather than assuming daily buckets always suffice. Measure:

- Average rows and bytes per partition.
- Write rate into hot partitions.
- Time-range query spans.
- TTL distribution and live-data volume.
- Tombstone volume after expiration.
- Backfills/out-of-order writes into old buckets.
- Compaction strategy efficiency and disk limits.

**TTL governs value lifespan; partition keys govern read paths and placement.** Both must be designed together and cannot substitute for each other.

## 22. Monitoring Disk and Tombstones in Real Environments

Common Cassandra operational tools include:

```text
nodetool tablestats
nodetool compactionstats
nodetool status
```

Command names, output formats, and metrics vary across Cassandra 3.x, 4.x, 5.x, and distributions. Only run and interpret tools authorized by your environment's permissions and runbooks.

### What Should You Observe?

| Observation | Why It Matters |
| --- | --- |
| Active table/keyspace disk used | Size of active SSTables |
| Snapshot/backup disk usage | Old files retained outside active SSTables |
| Pending compactions | Backlogs delay purging of expired data |
| Completed/failed compactions | Whether compaction is running and succeeding |
| SSTable count / size distribution | Signals compaction health and overlap |
| Tombstone scans / read warnings | Queries traversing excessive deleted data |
| Read p95/p99 and timeouts | Direct API impact |
| Write rate, mutation size, TTL distribution | Forecasts upcoming expired cell volume |
| Repair progress/failures | Risk of diverged replicas |
| Partition size / hot partitions | High read cost not solely caused by TTL |

### Reading Real Table Metadata

```sql
SELECT keyspace_name, table_name,
       default_time_to_live, gc_grace_seconds, compaction
FROM system_schema.tables
WHERE keyspace_name = 'commerce_ks';
```

This query illustrates common schema fields; verify column names/results for your Cassandra version. In `cqlsh`, you can also run:

```text
DESCRIBE TABLE commerce_ks.events_by_customer_day;
```

`DESCRIBE` is a **`cqlsh` command**, not a repository query sent through the Java Driver.

**Never draw conclusions from a single metric.** Flat disk usage can stem from growing ingest, snapshots, or unpurged compaction; higher read latency can stem from hot partitions, I/O, GC, or tombstones. Correlate multiple signals.

## 23. Changing TTL or Compaction Strategy

### Changing Default TTL

```sql
ALTER TABLE commerce_ks.short_lived_events
WITH default_time_to_live = 259200;
```

This alters the default policy for eligible future writes. It **does not retroactively assign the new TTL to historical data**. To enforce a new retention policy on old records, design a dedicated migration/backfill or deletion workflow with checkpoints and impact checks.

### Changing Compaction Strategy

```sql
ALTER TABLE commerce_ks.short_lived_events
WITH compaction = {
    'class': 'TimeWindowCompactionStrategy',
    'compaction_window_unit': 'DAYS',
    'compaction_window_size': '1'
};
```

This shows **configuration change syntax** only—not an unconditional recommendation. A new compaction strategy heavily impacts I/O, SSTable layout, disk, and maintenance schedules. Evaluate write workloads, TTLs, update history, out-of-order data, window sizing, and a migration plan.

### Changing `gc_grace_seconds`

Lowering grace does not force compaction or immediately free disk space. Before altering it, verify:

1. Maximum possible replica downtime.
2. Repair cadence and actual repair completion.
3. Backup/restore, snapshot retention, hints, and node replacements.
4. Tombstones from TTL **and** from `DELETE`/collection mutations.
5. Overlapping SSTables and rate of writes/updates to old data.
6. Cassandra version, compaction strategy, and purge rules.
7. Rollback readiness and zombie-data detection plans.

Manage all changes through reviewed migrations and post-rollout monitoring; never tweak production directly to try to shrink disk.

## 24. Case Study: Data Only Needs 7 Days, Yet Disk Keeps Growing

**Context:** A service writes behavioral events to Cassandra with a 7-day TTL. The API reads only the last 7 days, yet after a month disk usage keeps growing and reads occasionally time out.

### Facts to Gather

| Question | Significance |
| --- | --- |
| Is TTL set per mutation or via table default? | Could some cells have no TTL? |
| Is TTL uniform or spread across many values? | Is dropping whole SSTables hindered? |
| What components form the partition key? | Are there hot/huge partitions? |
| Which compaction strategy, and how many pending compactions? | Are purges keeping up? |
| Are old events updated or backfilled late? | Does TWCS suffer cross-window overlap? |
| What is `gc_grace_seconds`? | Is grace blocking purges? |
| Are snapshots/backups pinning SSTables? | Is disk used outside active datasets? |
| How does today's ingest rate compare to last week? | Disk growth may simply reflect higher write throughput |
| Do queries hit exact partitions/ranges? | Timeouts may stem from tombstones or hot partitions |
| What is repair and replica health? | Is it safe to purge tombstones? |

### A Sensible Investigation Sequence

1. **Do not rush to lower `gc_grace_seconds`.** That raises resurrection risk without fixing root causes.
2. Verify TTL on fresh writes using `TTL(column)` on test/canary keys.
3. Separate active SSTables, snapshots, and backups to see where bytes reside.
4. Measure read latency, tombstone scanning, partition sizes, and compaction backlog.
5. Check whether the table fits TWCS: append-only, fairly uniform TTL, minimal old updates/backfills.
6. If the table is mis-partitioned, design a new bucketed/sharded table rather than hoping compaction rescues queries.
7. Build a checkpointed migration/dual-write/backfill/reconciliation if replacing the table.
8. Re-measure disk, read p95/p99, and expired-row ratios after changes.

**Case study takeaway:** "TTL isn't reclaiming disk right away" is rarely a single-parameter bug. It requires analyzing **schema + mutation semantics + replicas/repair + compaction + backups + workload**.

## 25. Integration Testing TTL and Tombstones

A unit test mocking a repository proves nothing about real Cassandra TTL behavior. Run integration tests on a cluster/test keyspace with matching schema and compaction strategy.

### Test A — TTL Takes Effect

1. Seed a record with regular column `delivery_note` and a testable TTL.
2. Read immediately and verify `TTL(delivery_note)` is positive.
3. Read before expiration and confirm the value exists.
4. After expiration with buffer time, read again and confirm the value is gone.
5. Do not assert "disk usage dropped" right after TTL expires.

### Test B — Updating One Column Does Not Expire Another

1. Seed `status = PENDING` without TTL.
2. Write `delivery_note = "A"` with a short TTL.
3. After `delivery_note` expires, verify `status` remains while `delivery_note` is gone.
4. Ensure the `UPDATE` sets only `delivery_note`.
5. Check `TTL(status)` if column type permits and explain the result.

### Test C — Rewriting the Same Value Can Change TTL

1. Seed note with a 30-second TTL.
2. Wait briefly.
3. Rewrite note using a statement with a 60-second TTL.
4. Read `TTL(note)` to observe the new lifespan.
5. Revisit semantics if the app wants to "keep old TTL" instead of refreshing it.

### Test D — Null Differs from UNSET

1. Seed `delivery_note = "A"`.
2. Bind `UNSET` when updating only `status`.
3. Verify the note remains.
4. Re-seed; bind `null` or run `DELETE delivery_note`.
5. Verify the note is no longer live, without **concluding tombstones were purged**.

### Test E — Compaction/Repair Under Replica Faults

On a test cluster with multiple replicas:

1. Seed data and trigger expiration/deletion.
2. Simulate one replica offline in a controlled window.
3. Recover and run repair per procedure.
4. Verify deleted values do not resurrect.
5. Measure compaction and disk impact for your version.

**Never kill nodes or run disruptive compaction operations on production just to test documentation.**

### Java Driver TTL Check Example

```java
PreparedStatement selectTtl = session.prepare("""
    SELECT delivery_note, TTL(delivery_note) AS remaining
    FROM commerce_ks.order_notes_by_id
    WHERE tenant_id = ? AND order_id = ?
    """);

Row row = session.execute(
    selectTtl.bind(tenantId, orderId)
).one();

if (row != null) {
    String note = row.getString("delivery_note");
    Integer secondsRemaining = row.isNull("remaining")
        ? null
        : row.getInt("remaining");
    // Assert within test time bounds; avoid exact second matching.
}
```

This Java snippet is a **test body** assuming imports, `session`, and keys are already defined. For small TTLs, assert within acceptable bounds rather than exact second counts that turn flaky under scheduler/clock variance.

## 26. Common Errors and Resolutions

| Symptom | Possible Cause | Investigation Path |
| --- | --- | --- |
| Row unreadable yet disk hasn't shrunk | TTL only expires logically; not purged yet | Check grace, compaction, snapshots, active SSTables |
| `TTL(column)` returns null | Column has no TTL, expired, or has no value | Seed/compare before-after; don't infer from null alone |
| Set 7-day TTL yet some columns live forever | Mutation set TTL only on written columns, or different default | Check generated CQL and per-cell metadata |
| Repository `save` shifts expiration | Rewrote columns with new TTL/timestamp | Check mapper/write options and emitted CQL |
| Reading very few rows times out | Large tombstone/range scan, hot partition, or slow replica | Check read metrics, tombstone warnings, partition schema |
| Recovered node brings old data back | Early tombstone purge, repair/downtime gap, or clock issue | Investigate resurrection, repair, grace, backup restore |
| Lowered `gc_grace_seconds` yet disk unchanged | Compaction hasn't run or other purge blockers exist | Inspect compaction state, SSTable overlap, snapshots |
| TWCS keeps expired SSTables for long | Old updates, out-of-order writes, mixed TTL, or window config | Inspect write patterns and SSTable/time windows |
| Compaction fills disk nearly to capacity | Needs temporary disk for output | Check capacity/headroom; avoid disruptive maintenance |
| Old rows stay live after ALTER default TTL | ALTER does not retroactively rewrite cells | Run a retention migration for historical data |
| Queries in another DC see different state | Unconverged replicas, CL, or concurrent writes | Check RF/CL, repair, replication, and timestamps |
| Data persists in backups after TTL | Backup/snapshot lifecycle is independent | Enforce separate retention/deletion policies |
| PATCH API accidentally wipes fields | Conflated absent with explicit null | Separate UNSET from null and test three states |
| TTL column loses expected expiry | Retries/upserts refreshed TTL, clock skew | Track operation IDs, store deadlines, audit mutations |
| Adding `LIMIT 25` is still slow | Overly wide partition or tombstone-heavy scan | Fix query/range/bucketing instead of just tuning LIMIT |

## 27. Practice Exercises

### Exercise 1 — Does Expiration Mean Instant Disk Reclamation?

A cell has a 60-second TTL. After 70 seconds, `SELECT` returns nothing, yet disk hasn't dropped. Is Cassandra malfunctioning?

<details>
<summary>Suggested Answer</summary>

Not enough evidence. TTL expires the cell logically, while deletion metadata/old data can stay in SSTables until grace, purge safety conditions, and eligible compaction complete. Snapshots or incoming writes can also prevent net disk reduction.

</details>

### Exercise 2 — Single-Column TTL

A row has `status = 'PENDING'` without TTL and `delivery_note = 'A'` with a 10-minute TTL. After 10 minutes, does `status` vanish automatically?

<details>
<summary>Suggested Answer</summary>

Not merely because the note expired. TTL applies to cells written with TTL; `status` is unaffected unless it has its own TTL, a table default TTL, or another mutation touching it.

</details>

### Exercise 3 — Default TTL After Migration

A new table has `default_time_to_live = 86400`. Later the DBA changes it to 172800. Do old cells automatically gain an extra 24 hours?

<details>
<summary>Suggested Answer</summary>

Not by default. Changing the table default affects eligible future writes; historical cells keep the TTL/timestamp metadata from prior writes unless rewritten. Changing retention on old data requires a separate migration/workflow.

</details>

### Exercise 4 — Grace and Repair

A replica can stay offline for 14 days while the table sets `gc_grace_seconds = 864000` (10 days), without guaranteed repair. What is the risk?

<details>
<summary>Suggested Answer</summary>

The stale replica may have missed deletion markers whose tombstones were already purged on other replicas before sync. When the node returns, zombie data / data resurrection can occur. Align repair, downtime, rebuild, and backup policies; never lower grace just to save disk.

</details>

### Exercise 5 — When Does TWCS Fit?

Table A receives append-only logs with a uniform 7-day TTL and few late writes. Table B frequently updates the same old keys with TTLs ranging from 1 day to 1 year. Which table is a better candidate for TWCS?

<details>
<summary>Suggested Answer</summary>

Table A fits TWCS much better because writes are largely write-once, expirations are uniform, and windows stay isolated. Table B updates old data and mixes TTLs, warranting a different strategy and benchmarking.

</details>

### Exercise 6 — Deleting with a Low TTL

A team wants to "delete immediately" by rewriting the note with `TTL = 1` instead of `DELETE note`. Is that completely equivalent?

<details>
<summary>Suggested Answer</summary>

Do not treat them as equivalent. TTL is an expiration policy on a new write, whereas DELETE is an explicit deletion mutation. Both lead to deletion metadata, but timestamps, effective times, and interactions with concurrent writes differ. Use deletion semantics matching the business contract.

</details>

### Exercise 7 — Null and UNSET

A PATCH request changes only `status` and omits `deliveryNote`. Code binds `null` for `deliveryNote`. What is the risk?

<details>
<summary>Suggested Answer</summary>

In supporting mutations, binding null deletes the regular column and can create a tombstone. If you do not want to alter the note, omit the assignment or use UNSET properly. Never collapse absent fields and explicit nulls during request parsing.

</details>

### Exercise 8 — Should You Force Major Compaction?

A TWCS table has many TTL-expired events and only 8% free disk left. A developer suggests running major compaction right away. Should you?

<details>
<summary>Suggested Answer</summary>

Not automatically. Compaction can consume extra temporary disk and I/O, especially dangerous when disk is nearly full. With TWCS it also risks merging windows together. Assess resources, pending compactions, snapshots, SSTables, and approved operational procedures before intervening.

</details>

### Exercise 9 — TTL and Compliance

The API stops returning data after seven days, yet backups in object storage are retained for one year. Can you claim data is completely physically deleted after seven days?

<details>
<summary>Suggested Answer</summary>

No. TTL governs only the Cassandra table's data lifecycle under its specific semantics. Backups, snapshots, CDC, logs, caches, and read models follow separate policies. Mandatory data erasure requires workflows covering all such copies.

</details>

### Exercise 10 — Why Doesn't `LIMIT` Cure Tombstone Scans?

A partition holds 30,000 TTL-expired events. The query only needs 10 live events, yet p99 stays high even with `LIMIT 10`. What should you check?

<details>
<summary>Suggested Answer</summary>

`LIMIT` caps returned rows, not the server's cost of skipping deletion markers to find live rows. Inspect clustering ranges, partition/bucket sizes, tombstone scan metrics, compaction backlog, and replica health; fix the query or schema as needed.

</details>

## 28. Checklist for Managing TTL, Tombstones, and Disk Space

- [ ] Clearly separate **logical retention** from **physical storage reclamation**.
- [ ] Know TTL is in **seconds**, with Cassandra-version limits and semantics.
- [ ] Know TTL attaches to written cells—not automatically to primary keys or untouched columns.
- [ ] Verify `USING TTL`, `default_time_to_live`, and framework overrides in practice.
- [ ] Never assume repository `save` applies the right TTL without checking emitted CQL/write options.
- [ ] Test `TTL(column)` before and after expiration with comfortable timing buffers.
- [ ] Never conclude from `SELECT` returning null that tombstones were purged from SSTables.
- [ ] Never confuse `USING TTL 0` with "expire immediately".
- [ ] Ensure PATCH distinguishes absent/UNSET from explicit null/deletion.
- [ ] Know TTL/DELETE creates deletion state that must reconcile across replicas.
- [ ] Understand **zombie data** risk when purging tombstones prematurely.
- [ ] Know each table's `gc_grace_seconds`, repair policy, and maximum replica downtime.
- [ ] Never drop `gc_grace_seconds` to 0 solely due to low disk.
- [ ] Account for how old data in overlapping SSTables affects tombstone purging.
- [ ] Never promise `TTL + gc_grace_seconds` as a guaranteed disk-release deadline.
- [ ] Monitor compaction backlog and keep sufficient disk headroom for compaction output.
- [ ] Pick STCS/LCS/TWCS based on **workload**, not just because a column has a TTL.
- [ ] For TWCS, verify write-once writes, uniform TTLs, late writes, and old-row updates.
- [ ] Measure tombstone scans, partition sizes, read p95/p99, and timeouts.
- [ ] Design partition keys/buckets/shards around real queries and traffic.
- [ ] Never expect driver page size or `LIMIT` to cure tombstone-heavy queries.
- [ ] Maintain clear lifecycles for snapshots, backups, CDC, caches, and read models.
- [ ] Evaluate TTL refreshes, concurrency, and timestamps when rewriting columns.
- [ ] Keep integration tests for TTL, expired reads, null/UNSET, and surviving columns.
- [ ] Have a migration plan when altering table default TTL or compaction strategy.
- [ ] Never run destructive compaction/chaos actions in production without approval and safety checks.

**Conclusion:** In Cassandra, **TTL expiration makes data no longer live at the query layer**, while **tombstones** remain essential for reconciling deletions across replicas. **`gc_grace_seconds`** establishes a safety boundary around deletion markers, and **compaction** is what removes expired data from SSTables once safety conditions are satisfied. Therefore, **the moment a value disappears from reads is not when disk space is guaranteed to be reclaimed**. With Spring Data Cassandra, control TTL per write, design query-driven partition/bucket schemas, monitor tombstones/repair/compaction, and manage retention alongside backup lifecycles as a true distributed system.

# Dead Tuples, Bloat, and Space Reclamation Mechanisms

## Lesson Objectives

In an MVCC-based database management system, an `UPDATE` operation typically creates a new row version, while `DELETE` marks a row as no longer visible to new snapshots. Old versions cannot be removed immediately because other transactions may still need to see them. Over time, unneeded versions accumulate as dead tuples, causing tables and indexes to occupy more pages, increasing I/O, and slowing down queries.

In the **Data Maintenance** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains dead tuples, data bloat, and space reclamation mechanisms. The **DATABASE_PERFORMANCE** module trains a database performance optimization methodology based on workload measurement, execution plans, statistics, and data access mechanisms; its content guides index design, SQL tuning, identifying transaction contention, I/O and memory bottlenecks, and verifying results after tuning. Therefore, data maintenance should be evaluated by dead tuple generation rate, page reusability, relation size, autovacuum activity, and impact on read/write workloads.

After this lesson, you can:

- Explain why MVCC creates multiple row versions and when an old version becomes a dead tuple.
- Distinguish dead tuples, bloat, reusable space, and space returned to the filesystem.
- Understand the roles of `VACUUM`, `ANALYZE`, autovacuum, and freezing.
- Identify long-running transactions or replication horizons preventing vacuum from cleaning up old data.
- Monitor dead tuples, vacuum progress, table/index sizes, and WAL volume.
- Choose the right remediation: regular vacuum, tuning autovacuum, batch deletes, partition retention, `VACUUM FULL`, or index rebuilds.
- Assess lock risks, I/O, temporary space, and recovery readiness before reclaiming space.

## 1. Why Does a Database Create Dead Tuples?

PostgreSQL uses MVCC (Multi-Version Concurrency Control) to allow transactions to read data versions consistent with their snapshots. When a row is updated, PostgreSQL normally creates a new tuple version. The old version remains until it is certain no active snapshot needs to see it.

Example:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 101;
```

Logically, the application sees only the new balance. However, inside the heap, PostgreSQL may retain the old tuple version and write a new version. Once every transaction that could see the old version has finished, that old version becomes eligible for vacuum reclamation.

With `DELETE`, the row is not physically removed immediately:

```sql
DELETE FROM sessions
WHERE expires_at < now();
```

This command marks the row version as deleted under MVCC rules. Transactions holding older snapshots may still need to see that version. Only when no snapshot needs it anymore can vacuum remove the old version and make the space reusable.

### 1.1. Lifecycle of a Tuple

```text
INSERT
  |
  v
Live tuple
  |
  +---- UPDATE ----> Create new tuple version
  |                     |
  |                     +--> Old version waits for related snapshots to end
  |
  +---- DELETE ----> Tuple marked as deleted
                        |
                        v
             No snapshot needs the old version
                        |
                        v
                   VACUUM
                        |
                        v
               Space becomes reusable
```

A tuple version that is no longer visible to the current transaction is not necessarily removable immediately. Vacuum must respect all transaction snapshots, replication horizons, and other old-version retention mechanisms.

### 1.2. A Dead Tuple Does Not Mean the Row Is Removed From the File

A dead tuple is a row version no longer needed for MVCC visibility. Vacuum can remove references to that version and mark the corresponding space as reusable. Pages and files are usually kept to serve future writes.

Therefore, a high dead tuple count is a signal to investigate, but you cannot rely on that number alone to conclude that disk space can be returned to the operating system. You need to inspect relation size, free-space distribution, incoming data rate, and space reusability.

## 2. What Is Bloat and How Does It Affect Performance?

**Bloat** is the portion of a relation or index's space that exceeds what is needed for the current useful data, often caused by old tuple versions, scattered free space, heavy updates/deletes, or an uncompact index structure. Not all free space is harmful bloat: some free space inside pages can be necessary for future updates.

### 2.1. Table Bloat

Table bloat occurs when a heap relation contains many pages with dead tuples or fragmented free space. Sequential queries may have to read more pages to retrieve the same number of live rows.

Impacts can include:

- More pages to read and greater buffer cache footprint required.
- Higher sequential or random I/O for the same result set.
- Causing index scans to visit the heap more often.
- Longer backups, restores, scans, vacuums, and maintenance jobs.
- Higher storage consumption and replication/backup overhead.

### 2.2. Index Bloat

Indexes also require maintenance when rows are updated or deleted. Old index entries can be removed during vacuum/index cleanup, yet index pages are not necessarily returned to the filesystem. In B-trees, page splits, churn, and key distribution can make the structure larger than necessary.

Index bloat can cause:

- More index pages to read.
- Reduced cache efficiency.
- Higher index maintenance cost on writes.
- Extra I/O for index scans and range scans.
- Longer backup times and index maintenance operations.

Do not rebuild every index simply because it is large. A large index may reflect the legitimate number of keys or real workload patterns. Evaluate size, row count, usage frequency, churn level, and query plans.

### 2.3. Bloat Is Not Just Dead Tuples

A table can have few dead tuples at measurement time yet still occupy many pages due to scattered free space. Conversely, another table may have many dead tuples that vacuum can quickly make reusable. Bloat also depends on `fillfactor`, row width, updates, page splits, and the ability to coalesce live rows.

Bloat estimates often depend on assumptions about row size and page fill levels. To confirm, you can use extensions like `pgstattuple` or `pgstattuple_approx` when permitted; exact measurements may scan large amounts of data and generate I/O, so evaluate the cost before running them on large tables.

## 3. What Does VACUUM Do?

`VACUUM` scans a relation to process unneeded tuple versions, updates space management structures, and helps the system reuse empty areas. It also coordinates cleaning up old index entries and updating the visibility map.

Basic command:

```sql
VACUUM public.orders;
```

To also update optimizer statistics at the same time:

```sql
VACUUM (ANALYZE) public.orders;
```

Standard `VACUUM` can run concurrently with most `SELECT`, `INSERT`, `UPDATE`, and `DELETE` operations. It still generates I/O, consumes CPU, and can affect latency if run too aggressively or while contending with workloads. Do not run `VACUUM` inside a regular transaction block.

### 3.1. Space Is Reused Internally Within the Relation

After vacuum processes dead tuples, the freed space can be reused by subsequent writes. This helps curb file growth when workloads continue inserting or updating data with similar characteristics.

Regular vacuum does not compact the entire table and does not guarantee shrinking the file. Under certain conditions, PostgreSQL can truncate empty pages at the end of a relation and return that tail to the filesystem; truncation may require a brief strong lock. Free space in the middle of pages is typically retained for reuse.

### 3.2. VACUUM and ANALYZE Are Two Distinct Tasks

`VACUUM` handles old tuple versions and space metadata. `ANALYZE` samples data to update statistics for the query planner, such as value distributions and distinct value counts.

A query can remain slow after vacuum if statistics do not yet reflect recent data. Conversely, `ANALYZE` can improve plan estimates without removing dead tuples.

Example:

```sql
ANALYZE public.orders;
```

When you need both data maintenance and statistics updates, use `VACUUM (ANALYZE)` or schedule both operations appropriately.

### 3.3. VACUUM and the Visibility Map

The visibility map tracks pages where all tuples are visible to all current transactions (`all-visible`), and in some cases where all tuples have been frozen (`all-frozen`). This allows PostgreSQL to skip certain pages during vacuum and enables index-only scans to avoid checking the heap for `all-visible` pages.

When a page is updated, its visibility flags can be cleared and must be re-verified by vacuum. Consequently, frequently updated tables may have fewer `all-visible` pages, forcing index-only scans to visit the heap more often.

Regular vacuuming both reclaims old versions and maintains the visibility map. This is another reason autovacuum directly affects read performance.

## 4. VACUUM FULL and Relation Rewriting Methods

If the goal is to return large amounts of disk space to the filesystem, `VACUUM FULL` behaves differently from regular vacuum.

```sql
VACUUM FULL public.orders;
```

`VACUUM FULL` rewrites the entire relation into a compact copy and then replaces the old file. It can return substantial space to the filesystem, but:

- It acquires an `ACCESS EXCLUSIVE` lock on the table during execution, blocking normal reads and writes.
- It requires extra disk space to build the rewritten copy before dropping the old one.
- It can generate heavy I/O, WAL, and significant runtime.
- It can impact replication, backups, and other workloads.
- It is unsuitable to run casually during peak hours or when volumes are nearly full.

`VACUUM FULL` is not a "light cleanup." Before running it, forecast peak space requirements, assess blocking duration, schedule a maintenance window, and prepare a recovery plan.

### 4.1. CLUSTER and Table Rewrites

`CLUSTER` rewrites a table ordered by a chosen index. It can improve data locality for certain query patterns, but also requires a strong lock, working disk space, and substantial I/O. Physical ordering is not automatically preserved by subsequent writes.

Certain forms of `ALTER TABLE` also rewrite the relation. Before using any rewrite operation, check lock requirements, temporary space needs, and completion times on your exact PostgreSQL version.

### 4.2. Choosing a Space Reclamation Strategy

| Goal | Commonly Considered Approach | Key Trade-off |
|---|---|---|
| Make dead tuples reusable | Regular `VACUUM`/autovacuum | Does not compact the whole table; still consumes I/O |
| Update planner statistics | `ANALYZE` | Does not reclaim dead tuples |
| Return empty pages at the end of a relation | Vacuum truncation when eligible | May require a brief strong lock; does not compact middle gaps |
| Compact entire heap and return disk space | `VACUUM FULL` | `ACCESS EXCLUSIVE` lock, requires extra disk and I/O |
| Reorder heap according to an index | `CLUSTER` | Rewrite, strong lock, ordering is not self-maintaining |
| Rebuild bloated indexes | `REINDEX` or `REINDEX CONCURRENTLY` when supported | Requires extra space and I/O; concurrent option takes more steps and time |
| Remove historical data in bulk | Batch `DELETE` or partition retention | `DELETE` creates dead tuples; partition drop/detach requires checking dependencies and locks |

## 5. Autovacuum Keeps Data Maintained Automatically

Autovacuum consists of background workers that monitor table activity statistics and automatically run vacuum or analyze when thresholds are crossed. If autovacuum cannot keep pace with write rates, dead tuples and bloat can grow rapidly.

### 5.1. Vacuum Trigger Thresholds

For a table, the traditional vacuum threshold is calculated from an absolute threshold plus a fraction of the estimated tuple count:

```text
vacuum threshold
  = autovacuum_vacuum_threshold
  + autovacuum_vacuum_scale_factor * estimated table tuples
```

This means a very large table can accumulate huge numbers of changes before hitting the threshold if the scale factor is too high. For example, a scale factor of 0.2 on a 100-million-tuple table can correspond to tens of millions of modifications before vacuum triggers, depending on statistics and version.

Newer PostgreSQL versions also include a separate vacuum threshold based on inserted rows, helping handle insert-heavy tables and maintain the visibility map/freezing. Common parameter names are `autovacuum_vacuum_insert_threshold` and `autovacuum_vacuum_insert_scale_factor`; verify your version before configuring them.

### 5.2. ANALYZE Thresholds

The autoanalyze threshold is also based on modification counts and a scale factor:

```text
analyze threshold
  = autovacuum_analyze_threshold
  + autovacuum_analyze_scale_factor * estimated table tuples
```

A table whose data distribution changes rapidly needs to be analyzed frequently enough for the planner to have fresh statistics. Vacuum and analyze may be driven by the same autovacuum subsystem yet serve different purposes.

### 5.3. Per-Table Autovacuum Configuration

Not all tables experience the same rate of change. You can set per-table storage parameters on write-heavy tables:

```sql
ALTER TABLE public.orders SET (
    autovacuum_vacuum_scale_factor = 0.02,
    autovacuum_vacuum_threshold = 1000,
    autovacuum_analyze_scale_factor = 0.01,
    autovacuum_analyze_threshold = 1000
);
```

These values are illustrative only. Measure hourly row modifications, table size, vacuum duration, and I/O capacity before selecting thresholds. A scale factor that is too low can cause vacuum to run excessively; too high can allow dead tuples to accumulate.

To inspect a table's storage parameters:

```sql
SELECT
    c.oid::regclass AS relation_name,
    c.reloptions
FROM pg_class AS c
WHERE c.oid = 'public.orders'::regclass;
```

### 5.4. Autovacuum Operational Parameters

Key parameters to monitor:

- `autovacuum`: enables/disables the autovacuum subsystem.
- `autovacuum_max_workers`: maximum number of concurrent autovacuum workers.
- `autovacuum_naptime`: sleep interval between worker launcher checks.
- `autovacuum_vacuum_cost_limit` and `autovacuum_vacuum_cost_delay`: throttle vacuum work based on cost.
- `autovacuum_work_mem`: memory allocated to autovacuum if configured separately.
- Database-level or per-table vacuum/analyze thresholds.

Increasing workers or the cost limit can clear backlogs faster, but also increases I/O and CPU contention with the application. Lowering them too much can prevent vacuum from keeping up. Tuning must reflect how many tables need concurrent vacuuming, runtimes, storage latency, and production load.

Do not disable autovacuum to avoid I/O over extended periods. Doing so causes dead tuples to pile up, stale visibility maps, and transaction IDs approaching the wraparound limit.

## 6. Long-Running Transactions and the Vacuum Horizon

A major reason vacuum fails to clean up dead tuples is that an old transaction or snapshot still needs to see those versions.

### 6.1. Long-Open Transactions

For example, an application opens a transaction and waits on user input or an external service call:

```sql
BEGIN;

SELECT *
FROM orders
WHERE order_id = 1001;

-- Application keeps the transaction open during external processing.
-- Old versions may still be needed for this snapshot.

COMMIT;
```

Long-running transactions hold back old snapshots, preventing vacuum from removing certain tuple versions. They can also hold row/table locks, increasing bloat and blocking other operations.

Check open transactions:

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    clock_timestamp() - xact_start AS xact_age,
    backend_xmin,
    wait_event_type,
    wait_event,
    left(query, 300) AS query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Watch for `idle in transaction` sessions, long-running transactions, and old `backend_xmin` values. Do not automatically terminate sessions based solely on age; identify the owning application and rollback impact first.

### 6.2. Replication Slots and Standby Feedback

Replication slots can retain WAL and preserve data versions needed for logical decoding or replicas. The `xmin` and `catalog_xmin` columns in `pg_replication_slots` can hold back the vacuum horizon for user data or system catalogs, respectively.

```sql
SELECT
    slot_name,
    slot_type,
    active,
    xmin,
    catalog_xmin,
    restart_lsn
FROM pg_replication_slots
ORDER BY slot_name;
```

A standby using `hot_standby_feedback` can send `xmin` feedback to the primary to avoid query conflicts on the standby, which may force the primary to keep old tuples longer. If a replica lags or a slot goes unconsumed, bloat and WAL retention can grow.

Do not drop an active slot solely to free disk space. First identify the consumer, whether replication can be reinitialized, and the impact of losing the read position.

### 6.3. Prepared Transactions

Prepared transactions in two-phase commit can linger and hold resources after the prepare phase. Check `pg_prepared_xacts` when suspecting old transactions:

```sql
SELECT
    transaction,
    gid,
    prepared,
    owner,
    database
FROM pg_prepared_xacts
ORDER BY prepared;
```

Only commit or roll back prepared transactions in accordance with the distributed transaction state and coordinator decision. Never resolve them arbitrarily just to let vacuum proceed.

## 7. Freezing and Preventing Transaction ID Wraparound

PostgreSQL uses a finite transaction ID (XID) space. To prevent wraparound from causing old data's visibility to be misinterpreted, vacuum must freeze sufficiently old tuples. This is a correctness safeguard, not merely a space optimization.

### 7.1. What Is Freezing?

Freezing marks an old tuple so PostgreSQL no longer needs to compare the tuple's original XID against future snapshots. Vacuum performs freezing according to configured thresholds and policies.

If vacuum is delayed too long, the database can approach the anti-wraparound threshold. PostgreSQL may launch emergency vacuums; if it cannot complete before the safety limit, the system may refuse certain write operations to protect data integrity.

### 7.2. Monitoring XID Age

```sql
SELECT
    datname,
    age(datfrozenxid) AS xid_age
FROM pg_database
ORDER BY xid_age DESC;
```

You can inspect tables with old `relfrozenxid`:

```sql
SELECT
    n.nspname,
    c.relname,
    age(c.relfrozenxid) AS xid_age
FROM pg_class AS c
JOIN pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'm')
ORDER BY xid_age DESC
LIMIT 20;
```

XID age values should be compared against the configured thresholds and alerts of your running version. Do not wait until the database nears the hard limit before acting.

### 7.3. Do Not Sacrifice Freezing to Reduce I/O

Raising vacuum freeze age or disabling autovacuum may defer immediate work, but it increases wraparound risk. When an anti-wraparound vacuum triggers, it can generate heavy I/O and disrupt workloads more severely. Maintain safe freeze policies, monitor XID age, and resolve transaction/replication horizons blocking vacuum.

## 8. Monitoring Dead Tuples and Vacuum Progress

### 8.1. Per-Table Statistics

```sql
SELECT
    schemaname,
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze,
    vacuum_count,
    autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 30;
```

`n_live_tup` and `n_dead_tup` are statistical estimates, not exact point-in-time counts at query execution. Observe trends across multiple snapshots and compare against table size, write rate, and most recent vacuum time.

### 8.2. Monitoring Active Vacuums

```sql
SELECT
    p.pid,
    p.relid::regclass AS relation_name,
    p.phase,
    p.heap_blks_total,
    p.heap_blks_scanned,
    p.heap_blks_vacuumed,
    p.index_vacuum_count,
    a.query_start,
    a.wait_event_type,
    a.wait_event
FROM pg_stat_progress_vacuum AS p
LEFT JOIN pg_stat_activity AS a
  ON a.pid = p.pid
ORDER BY p.pid;
```

The `pg_stat_progress_vacuum` view reports the phase and progress of active vacuums. Not all types of index maintenance or rewrites appear in this view; PostgreSQL provides separate progress views for operations such as `CREATE INDEX`.

### 8.3. Monitoring Relation Sizes

```sql
SELECT
    schemaname,
    relname,
    pg_size_pretty(pg_relation_size(relid)) AS heap_size,
    pg_size_pretty(pg_indexes_size(relid)) AS indexes_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_stat_user_tables
ORDER BY pg_total_relation_size(relid) DESC
LIMIT 30;
```

Track sizes over time to pinpoint rapidly growing tables or indexes. A single measurement cannot distinguish legitimate growth from bloat. Combine row counts, update/delete rates, dead tuple estimates, and reusable space.

### 8.4. Detailed Measurement When Needed

The `pgstattuple` extension can report live tuples, dead tuples, and free space within a relation. `pgstattuple_approx` can estimate faster by leveraging the visibility map, though results are approximate. For B-trees, `pgstatindex` helps inspect page density and structural properties.

Exact measurements may scan many pages, consume I/O, and affect workloads. Run them only with proper permissions, after assessing cost, and with a clear investigative purpose. Do not install extensions or run heavy scans periodically just to generate a bloat metric for every table.

## 9. Reducing Dead Tuple Generation and Bloat

### 9.1. Avoid Unnecessary Updates

An application may issue an `UPDATE` even when the new value matches the existing value. This creates extra tuple versions and WAL despite no logical data change.

For example, add a predicate to update only when values actually differ:

```sql
UPDATE customers
SET display_name = :new_name
WHERE customer_id = :customer_id
  AND display_name IS DISTINCT FROM :new_name;
```

`IS DISTINCT FROM` handles `NULL`s more safely than `<>` in this comparison. This condition prevents generating a new version when nothing changes. Measure how many rows are actually updated and check whether triggers or audit logs expect every `UPDATE` statement to fire.

### 9.2. Design for HOT Updates

HOT (Heap-Only Tuple) updates allow PostgreSQL to place a new tuple version on the same heap page without updating every index entry, provided required conditions are met. A key requirement is that updated columns must not belong to any maintained index, and the page must have enough free space for the new tuple version.

Lowering a heap table's `fillfactor` leaves free space on pages, increasing HOT update opportunities:

```sql
ALTER TABLE public.customer_profiles
SET (fillfactor = 80);
```

`80` is an example value. A lower `fillfactor` causes the relation to occupy more pages and can increase scan/cache costs. Choose it based on update rate, row width, HOT update ratio, and read workloads.

Monitor relevant statistics:

```sql
SELECT
    relname,
    n_tup_upd,
    n_tup_hot_upd,
    CASE
        WHEN n_tup_upd > 0
        THEN round(100.0 * n_tup_hot_upd / n_tup_upd, 2)
        ELSE 0
    END AS hot_update_percent
FROM pg_stat_user_tables
ORDER BY n_tup_upd DESC
LIMIT 20;
```

If the HOT ratio is low on a heavily updated table, review indexes on frequently changing columns, `fillfactor`, and index placement. Do not drop essential indexes just to boost HOT updates; balance read and write needs.

### 9.3. Keep Transactions Short

Do not keep transactions open while calling external APIs, waiting for users, or running long batches. Long transactions pin old snapshots and can block vacuum from cleaning tuple versions. Break work into short transactions when business logic allows and define atomicity boundaries clearly.

### 9.4. Use Retention and Partitioning for Historical Data

If old data is purged based on time, daily/monthly partitioning allows removing entire data ranges via `DROP TABLE` or detaching/dropping partitions instead of running `DELETE` on millions of rows. Partition operations still require checking locks, dependencies, foreign keys, replication, and retention policies.

For non-partitioned tables, batch deletion limits locked rows and WAL volume per transaction:

```sql
WITH batch AS (
    SELECT ctid
    FROM public.events
    WHERE created_at < TIMESTAMPTZ '2025-01-01 00:00:00+00'
    ORDER BY created_at
    LIMIT 5000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM public.events AS e
USING batch AS b
WHERE e.ctid = b.ctid;
```

Execute the statement in batches across separate transactions and stop when no matching rows remain. `ctid` is only a tuple's physical identifier within the relation at that moment; using it within the same statement as shown is appropriate, whereas storing `ctid` as a long-lived business key is not. `SKIP LOCKED` skips rows currently locked by other transactions; if using multiple workers, rerun batches to handle remaining rows.

Batch `DELETE` still produces dead tuples. Ensure autovacuum keeps pace after deletions and consider partitioning if retention runs periodically over large volumes.

## 10. Handling Rapidly Accumulating Dead Tuples

When a table's dead tuple estimate climbs continuously, do not merely run `VACUUM` repeatedly. Diagnose why vacuum cannot keep up or cannot remove old versions.

### 10.1. Check Generation Rate

- Rate of `UPDATE`/`DELETE` on the table.
- Periodic batch jobs or cleanup routines.
- Applications repeatedly updating unchanged values.
- Triggers creating extra updates or audit rows.
- Too many indexes adding work to every update.
- Wide rows or updates modifying large payloads.

### 10.2. Check Whether Vacuum Is Triggering

Inspect `last_autovacuum`, `autovacuum_count`, dead tuple estimates, and per-table thresholds. On very large tables, the default scale factor may yield an overly high absolute threshold. If workers are constantly busy, the table may be waiting in queue.

### 10.3. Check Whether Vacuum Is Blocked by a Horizon

Check long-running transactions, `idle in transaction` sessions, prepared transactions, replication slot `xmin`/`catalog_xmin`, and standby feedback. If an old snapshot persists, adding more workers or raising the cost limit will not make those tuples removable.

### 10.4. Check Whether Vacuum Has Enough Resources

Review vacuum phases and progress, I/O latency, CPU, index cleanup, storage throughput, and autovacuum logs. If vacuum is throttled too aggressively, adjust cost limit/delay or scheduling; if I/O is already saturated, accelerating vacuum may slow application queries.

### 10.5. Inspect Indexes Separately

If the heap has been vacuumed yet indexes remain oversized or show low page density, evaluate index bloat with appropriate tools. Rebuild indexes only with evidence of excess space or degraded performance. Consider `REINDEX CONCURRENTLY` when supported and write blocking must be minimized; this option requires extra space, time, and I/O, and involves brief locking phases.

## 11. Planning Safe Space Reclamation

Before selecting a tool, clarify the objective:

- **Reuse inside the database:** regular vacuum is usually the first choice.
- **Return space to the filesystem:** requires an operation that shrinks the relation or drops files/partitions; regular vacuum does not guarantee this.
- **Reduce index size:** consider index cleanup, reindexing, or removing unneeded indexes.
- **Curb future growth:** eliminate redundant updates, leverage HOT updates, and apply retention/partitioning.

### 11.1. Decision Matrix

| Symptom | Check First | Potentially Suitable Action |
|---|---|---|
| `n_dead_tup` rising fast | Update/delete rate, autovacuum thresholds, vacuum history | Tune autovacuum, reduce churn, clear blocking horizons |
| Vacuum runs slowly | Relation size, I/O, index cleanup, transaction horizon | Optimize schedule/resources, check indexes and blockers |
| Large table with few dead tuples | Live row count, row width, fillfactor, growth history | May be legitimate size; do not rewrite just because file is large |
| Heap has scattered free space | Bloat estimate, page density, update workload | Consider rewrite when benefits outweigh lock and disk costs |
| Unusually large index | Index usage, page density, churn, index count | Controlled reindex or drop unused indexes after analysis |
| Need to purge historical data by age | Retention, partition layout, dependencies | Drop/detach partitions instead of large deletes if model allows |
| High XID age | Transaction horizon, replication slots, vacuum progress | Prioritize safe freeze/anti-wraparound handling |

### 11.2. Preparing Before VACUUM FULL or REINDEX

Before a major rewrite/rebuild operation:

1. Measure heap size, index size, and available volume free space.
2. Estimate additional space needed while creating the new copy.
3. Verify the latest backup and restore capability.
4. Identify lock levels, blocking duration, and dependent queries.
5. Check WAL generation, replication lag, and archive capacity.
6. Choose a low-traffic time or maintenance window.
7. Monitor I/O, free space, and progress during execution.
8. Verify post-operation sizes, performance, and write health.

Do not run a rewrite when the volume barely holds the current file. The rewritten copy needs space to coexist alongside the old copy during part of the operation.

## 12. Practical Example: Write-Heavy Events Table

Suppose the `events` table receives millions of events daily. A cleanup job runs once a week with one large `DELETE`. Over time, table size grows, time-range queries slow down, and autovacuum runs constantly.

### Step 1 — Measure Current State

Collect `n_live_tup`, `n_dead_tup`, `last_autovacuum`, heap/index sizes, temp usage, and WAL generation rate. Use `EXPLAIN (ANALYZE, BUFFERS)` on critical read queries to determine how many pages are being read.

### Step 2 — Investigate Causes

Check whether the cleanup job opens an oversized transaction, whether autovacuum triggers after the batch, and whether long transactions or replication slots are holding back `xmin`. Inspect indexes on `created_at` and frequently updated columns.

### Step 3 — Improve Retention

If data is retained monthly and time partitioning is feasible, create new partitions on schedule and drop expired partitions per policy. If partitioning is not yet possible, delete in small batches, commit between batches, and monitor locks/WAL.

### Step 4 — Tune Autovacuum

Set table-specific thresholds/scale factors matching the rate of change. Monitor vacuum counts, runtimes, post-cycle dead tuples, and I/O. Do not add workers merely to clean faster if storage is already saturated.

### Step 5 — Evaluate Bloat and Reclaim

Once vacuum catches up, inspect internal free space and relation size. If space can be reused going forward, a rewrite may be unnecessary. If space must be returned to the filesystem and measured bloat is confirmed, plan a rewrite/repack compatible with lock, disk, and maintenance window constraints.

### Step 6 — Validate

Remeasure query latency, buffer reads, write throughput, dead tuple trends, vacuum duration, WAL, replication lag, and volume usage. Keep changes when workloads stabilize and the retention policy no longer builds a new backlog.

## 13. Common Misconceptions

- **“DELETE frees space immediately.”** `DELETE` creates MVCC-deleted row states; vacuum processes old versions only when no snapshot needs them.
- **“VACUUM always shrinks files.”** Regular vacuum primarily makes space reusable inside the relation; it only truncates trailing empty pages when eligible.
- **“VACUUM FULL is the same as VACUUM.”** `VACUUM FULL` rewrites the relation, requires `ACCESS EXCLUSIVE`, and consumes extra disk space.
- **“ANALYZE cleans up dead tuples.”** `ANALYZE` updates planner statistics; it does not replace vacuum.
- **“n_dead_tup is an exact count.”** It is a statistical estimate; track trends and perform deeper measurements when needed.
- **“More autovacuum workers is always better.”** More workers can increase I/O and CPU contention with the application.
- **“If vacuum can't keep up, just raise the cost limit.”** An old transaction horizon may block tuple removal; resolve snapshots/replication first.
- **“Disabling autovacuum reduces long-term load.”** Dead tuples, bloat, and XID wraparound risk will increase.
- **“A large table is definitely bloated.”** Large size may reflect live rows, wide payloads, or valid retention.
- **“Reindex compacts the whole table.”** Reindex rebuilds only indexes; the heap table requires its own strategy.
- **“Deleting old data in one big transaction is fastest.”** Large transactions generate massive dead tuples, WAL, locks, and vacuum pressure; batching or partitioning is often better.
- **“Replication slots don't affect vacuum.”** Slots and standby feedback can pin the horizon, blocking old tuple cleanup and retaining WAL.
- **“You can run VACUUM FULL when the disk is nearly full to free space.”** Rewriting requires extra space before the old file is released.

## 14. Checklist for Dead Tuples and Bloat Maintenance

- [ ] Identified tables/indexes with abnormal dead tuples or growth using metrics.
- [ ] Distinguished dead tuples, internal free space, and filesystem usage.
- [ ] Measured trends in `n_live_tup`, `n_dead_tup`, heap/index sizes, and write rates.
- [ ] Checked latest vacuum/analyze timestamps and autovacuum progress.
- [ ] Checked long-running transactions, `idle in transaction` sessions, prepared transactions, and replication horizons.
- [ ] Reviewed XID age and anti-wraparound status.
- [ ] Checked query churn, no-op updates, HOT updates, and `fillfactor`.
- [ ] Selected the right tool: `VACUUM`, `ANALYZE`, `VACUUM FULL`, `REINDEX`, or partition retention.
- [ ] Accounted for I/O, WAL, peak disk space, lock duration, and replication impact.
- [ ] Avoided oversized delete transactions; established appropriate batching/retention.
- [ ] Verified backups and restore readiness before rewrite operations.
- [ ] Remeasured latency, buffer reads, throughput, dead tuple trends, and storage after maintenance.

## Conclusion

Dead tuples arise naturally from MVCC during updates and deletes. Vacuum cleans up unneeded versions, makes space reusable, and maintains the visibility map; analyze refreshes planner statistics. Autovacuum must keep pace with modification rates, though long transactions, replication slots, or standby feedback can pin the horizon and block old-data cleanup.

Bloat must be confirmed through size trends and appropriate measurements. Regular vacuum does not compact an entire table or guarantee returning space to the filesystem; `VACUUM FULL`, `CLUSTER`, and reindexing carry distinct lock, I/O, and space costs. Prioritize reducing churn, keeping transactions short, tuning autovacuum per table, and applying sensible retention/partitioning. Execute rewrites only when benefits are measured and sufficient space, maintenance windows, and recovery plans are in place.

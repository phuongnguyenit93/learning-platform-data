# Partition Maintenance and Controlling Table or Index Size

Tables and indexes grow over time. When old data remains inside active regions serving hot queries, reads, backups, vacuums, statistics collection, and index rebuilds must process ever-increasing volumes. Partitioning divides a table into segments with clear boundaries; a sound maintenance workflow pre-creates new partitions, refreshes statistics, handles aging partitions, and archives or removes expired data per policy.

Within **DATABASE_PERFORMANCE**, database performance optimization is grounded in workload measurement, execution plans, statistics, and data access mechanisms. Partition maintenance and table/index size control must therefore address three goals simultaneously: keeping scan scope bounded, preserving statistics and index quality, and controlling storage footprint alongside operational cost. Creating many partitions or rebuilding every index on a schedule does not automatically make the system faster.

This lesson explains how to measure individual partition and index sizes, schedule data lifecycles, maintain statistics and dead tuples, handle bloated or rarely used indexes, operate retention safely, and verify impacts on PostgreSQL, MySQL InnoDB, and SQL Server.

## 1. Goals of Partition and Size Maintenance

Data maintenance is a planned set of operations keeping storage structures aligned with workloads and data policies. Common goals include:

- Limiting the volume of hot data that frequent queries must inspect.
- Keeping statistics fresh enough for the optimizer to produce accurate cardinality estimates.
- Reclaiming or reusing space after `UPDATE`/`DELETE` according to engine mechanics.
- Controlling heap/table and index sizes.
- Removing expired data per retention policy.
- Reducing backup, restore, analyze, and maintenance durations.
- Keeping partition and index counts operationally manageable.
- Preventing maintenance jobs from contending with online transactions.

Several concepts must be distinguished:

| Concept | Meaning |
|---|---|
| Logical data size | Amount of live business data currently stored |
| Allocated size | File/segment space allocated on storage |
| Free space inside object | Reusable empty space within a table/index |
| Bloat/fragmentation | Excess space or scattered layout increasing pages to read |
| Index size | Storage footprint of index structures |
| Retained history | Historical data required by policy |
| Backup footprint | Storage footprint of backups and archived logs per retention |

Deleting some rows does not immediately shrink files on the filesystem. Many engines retain freed pages for future writes. Therefore, clarify whether the goal is reducing pages read by queries, reusing space inside the database, or returning storage to the operating system.

## 2. Partitioning Enables Maintenance by Data Unit

Partitioning splits a logical table into physical segments by key and boundaries. For example, an `events` table partitioned by month:

~~~text
events
  |
  +-- events_2026_01
  +-- events_2026_02
  +-- events_2026_03
  +-- events_2026_04
  +-- events_2026_05
  +-- events_2026_06
~~~

Each partition can be monitored, analyzed, index-maintained, archived, or dropped on its own lifecycle, depending on DBMS capabilities.

### Time-Based Partitioning

Daily/monthly `RANGE` partitioning generally fits well when:

- Queries predominantly filter by time.
- Data is written continuously by timestamp.
- A policy keeps hot data online for a bounded duration.
- Older data can be archived or purged per interval.

For example, a system retains 13 months of online data. At each new month, the workflow creates future partitions and identifies the oldest partition eligible for archiving.

### Partitioning by Tenant or Business Group

`LIST` or `HASH` partitioning can work well when queries filter by tenant/group and data distribution is balanced. However, time-based maintenance becomes harder when the partition key does not align with retention. One massive tenant can also create a hot or imbalanced partition.

### Boundaries Must Be Non-Overlapping and Cover the Domain Properly

With `RANGE`, standardize lower/upper bounds, timezones, and boundary value handling. Many systems use half-open intervals: inclusive start timestamp up to exclusive end timestamp. This prevents any row from belonging to two adjacent intervals.

A default partition can catch values matching no explicit boundary if supported by the engine. Monitor it closely; if out-of-range rows accumulate there, adding proper partitions later may require moving data or re-validating constraints.

## 3. Measuring Table and Partition Sizes Before Maintenance

Never decide to archive, drop, vacuum, or rebuild indexes based solely on partition age. Collect metrics first.

Metrics to measure:

- Estimated row counts and actual counts if obtainable at acceptable cost.
- Heap/table size.
- Total index size and individual large indexes.
- Daily/weekly/monthly growth rate.
- Dead tuples or obsolete row versions.
- Read/write counts and critical queries hitting the partition.
- When statistics were last updated.
- Backup footprint and projected restore time.

### PostgreSQL: Inspecting Partition Sizes

The `pg_partition_tree` function is available on modern PostgreSQL versions supporting declarative partitioning. Example:

~~~sql
SELECT
    relid::regclass AS partition_name,
    level,
    pg_size_pretty(pg_relation_size(relid)) AS heap_size,
    pg_size_pretty(pg_indexes_size(relid)) AS index_size,
    pg_size_pretty(pg_total_relation_size(relid)) AS total_size
FROM pg_partition_tree('public.events')
WHERE isleaf
ORDER BY relid::regclass::text;
~~~

`pg_relation_size` measures the main relation fork; `pg_indexes_size` sums attached indexes; `pg_total_relation_size` includes the relation and dependent objects such as indexes and TOAST per PostgreSQL definitions. These are storage footprint metrics, not direct measurements of bloat or live row count.

Inspect table or partition activity statistics:

~~~sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE relname LIKE 'events_%'
ORDER BY relname;
~~~

`n_live_tup` and `n_dead_tup` are statistical estimates, not exact counts. Track deltas over time alongside sizes, workloads, vacuum progress, and execution plans.

### Measuring Index Sizes

~~~sql
SELECT
    indexrelid::regclass AS index_name,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_index
WHERE indrelid = 'public.events_2026_04'::regclass
ORDER BY pg_relation_size(indexrelid) DESC;
~~~

This query highlights indexes consuming the most space on a given partition. Large size alone does not mean an index is unnecessary; it may serve critical queries or enforce constraints.

### Sampling Over Time

Statistics views often hold cumulative counters or estimates. Capture snapshots at fixed intervals to compute growth rates, dead tuple generation, index usage, and vacuum/analyze activity. Record statistics reset timestamps so you never compare incomparable intervals.

## 4. Scheduling the Partition Lifecycle

A typical lifecycle workflow includes:

1. Pre-creating future partitions before the application writes to them.
2. Verifying boundaries, permissions, indexes, and constraints.
3. Monitoring size and growth rates of active partitions.
4. Updating statistics after bulk loads or distribution shifts.
5. Transitioning partitions past their hot window to read-only or archive status.
6. Verifying archive copies and dependencies.
7. Detaching, switching, or dropping per engine capabilities.
8. Updating metadata, monitoring, and retention checkpoints.
9. Recording reclaimed or reusable storage space.

### Pre-Creating Future Partitions

Do not wait until the first `INSERT` of a new month to create a partition. A scheduled job should pre-create one or more future partitions. The job must be idempotent: re-running it must not create duplicates or alter existing boundaries.

Alert when future partitions are missing, when a default partition begins receiving rows, or when new partitions lack required indexes/constraints.

### Handling Late-Arriving Data

Data can arrive late due to queues, retries, or backfills. Workflows must determine target partitions by event time versus ingestion time. When partitioning by event time, old data may land in historical partitions. If older partitions have already been archived or detached, a clear reload process is required.

Never change partition keys or boundaries just to accommodate a one-off backfill without assessing impact across the entire workload.

## 5. Retention: Archiving and Removing Expired Data

Retention defines what data stays online, what gets archived, and what may be deleted. These are business, legal, and operational decisions; the database team must faithfully enforce the approved policy.

### Why Dropping a Partition Can Outperform Deleting Millions of Rows

`DELETE` generates per-row or per-page work, writes logs, updates indexes, and leaves old row versions requiring vacuum/cleanup. Dropping or detaching a partition removes an entire storage unit with far less work, depending on the engine and dependencies.

However, DDL operations can still acquire locks, modify metadata, and affect replication and backups. Never treat dropping a partition as risk-free or always instantaneous.

### Safe Archiving Workflow

Before removing an old partition:

- Verify the partition's time range and row metrics.
- Verify retention policy, legal holds, and audit requirements.
- Check foreign keys, views, triggers, jobs, and referencing applications.
- Create an archive or backup per procedure.
- Verify checksums, row counts, or sample restore queries.
- Confirm the archive is accessible within RTO/RPO targets.
- Log the approver, timestamp, and partition identifier.
- Only then execute detach/drop per runbook.

### Do Not Confuse Archives With Backups

An archive stores historical data organized for retrieval per policy. A backup is a recovery copy for data loss or system failures. A single archive does not replace backups, and a backup does not satisfy ad-hoc querying of historical data.

## 6. PostgreSQL: Detaching, Archiving, and Dropping Partitions

PostgreSQL allows detaching a partition from its parent table. Once detached, it becomes a standalone table that can be dumped, moved, or archived per workflow.

Illustrative example:

~~~sql
ALTER TABLE public.events
DETACH PARTITION public.events_2025_01;
~~~

After confirming the partition detached cleanly, archive the standalone table using an appropriate backup/export tool. Drop the table only after the archive is verified and all dependencies are handled:

~~~sql
DROP TABLE public.events_2025_01;
~~~

The detach syntax offers a `CONCURRENTLY` option on supported PostgreSQL versions. This uses a multi-phase workflow with specific restrictions, including transaction block rules and partition structures. Check documentation for your exact version before selecting a detach mode.

### Locks and DDL Timing

Detaching/dropping may require locks on the parent table or partition. An operation waiting long for a lock can queue subsequent DDL/DML behind it. Best practices:

- Run within an appropriate maintenance window.
- Set a sensible `lock_timeout` if required by the runbook.
- Check sessions currently holding locks.
- Process one partition at a time to limit blast radius.
- Monitor replication and catalogs post-operation.

### Attaching Archived or Reloaded Partitions

When re-attaching a table as a partition, column layouts, data types, constraints, and boundaries must match. PostgreSQL may need to verify all rows in the table satisfy the partition bounds. A valid `CHECK` constraint can avoid redundant verification scans in supported cases.

Never attach a staging table based merely on its name or an assumption that data fits the range. Verify bounds and row counts before attaching.

## 7. PostgreSQL: VACUUM, ANALYZE, and Partition Maintenance

PostgreSQL uses MVCC. `UPDATE`/`DELETE` creates new row versions or marks old versions invisible to newer transactions. `VACUUM` reclaims dead tuples for space reuse and maintains the visibility map and freeze state per engine rules.

### VACUUM Does Not Mean Shrinking Files

Regular `VACUUM` primarily makes space reusable inside the relation; it does not necessarily return space to the filesystem. This is usually desirable because data can grow again and the database reuses empty pages.

`VACUUM FULL` rewrites the relation to reclaim space at the file level, requiring strong locks and extra temporary disk space. It can block access while running. Never schedule `VACUUM FULL` routinely across all tables.

### Vacuuming Individual Partitions

Child partitions are physical relations holding actual data, so monitor and maintain them according to their write/delete volume. Example:

~~~sql
VACUUM (ANALYZE) public.events_2026_04;
~~~

If a partition receives heavy `UPDATE`/`DELETE` traffic, monitor dead tuples, autovacuum activity, transaction age, and vacuum lag. A nearly read-only historical partition needs a different schedule from a heavily written current partition.

### Parent and Child Partition Statistics

The optimizer needs accurate statistics to estimate row counts. You can run:

~~~sql
ANALYZE public.events;
ANALYZE public.events_2026_04;
~~~

For partitioned tables, PostgreSQL autovacuum does not automatically gather statistics on the parent table the way it does for relations storing physical rows; when parent-level aggregate statistics are needed, schedule manual `ANALYZE` according to your version and workload. Child partitions can still be autovacuumed/autoanalyzed individually based on their activity.

After bulk loads, detach/attach operations, or major distribution shifts, update statistics before evaluating execution plans.

### Autovacuum and Hot Partitions

Autovacuum triggers based on thresholds and modification scale factors. A small partition and a massive partition may need different configurations. If a partition receives continuous updates, review autovacuum thresholds, scale factors, vacuum cost limits, and worker concurrency.

Never disable autovacuum on a hot table simply to avoid I/O. Identify why it runs too frequently or falls behind, then tune based on measurements.

## 8. Controlling Index Size

Indexes grow alongside data and included columns. Oversized indexes consume cache, inflate backup footprints, and add work to every `INSERT`/`UPDATE`/`DELETE`.

### Evaluating Indexes by Workload

For each index, examine:

- Which queries actually use the index?
- Index scan/seek frequency and rows read.
- Does the index enforce a constraint or back a foreign key?
- Does it share a leading prefix or duplicate functionality with another index?
- What is its write cost and storage size?
- Could a partial/filtered index or narrower index replace it?
- Is the partitioned data selective enough for the index to pay off?

An index showing low usage over a short window cannot automatically be deleted. It might serve month-end reports, emergency queries, constraints, or seasonal workloads.

### Avoiding Redundant Indexes

Two indexes sharing identical leading columns with minor differences create unnecessary write overhead and storage consumption. Still, an index with extra `INCLUDE` columns, sort directions, predicates, or collations may serve a distinct query.

Compare complete index definitions and execution plans of critical queries before merging or dropping indexes.

### Partial/Filtered Indexes

When only a subset of rows is accessed frequently, a partial index (PostgreSQL) or filtered index (SQL Server) shrinks size compared to a full-table index. For example, indexing only open orders:

~~~sql
CREATE INDEX idx_orders_open_tenant_created
ON orders (tenant_id, created_at DESC)
WHERE status = 'OPEN';
~~~

The snippet above uses PostgreSQL syntax. Queries leverage the index only when their predicates match the index filter. MySQL offers other indexing options and does not support partial indexes with this syntax.

### Indexes on Partitions

Some DBMSs create corresponding local indexes per partition; others support global indexes or different models. Know clearly whether indexes are created automatically when creating new partitions or attaching partitions.

A new partition missing a required index can cause queries to slow down abruptly. Partition creation checklists must verify indexes, constraints, permissions, and statistics.

## 9. Rebuild, Reorganize, and Bloat

Index maintenance may involve reorganizing, rebuilding, or reindexing. These operations differ across engines and carry I/O, CPU, log, lock, and temporary space costs.

### When to Consider Maintenance?

- The index exhibits substantial bloat/fragmentation per engine-appropriate metrics.
- Pages read rise abnormally relative to rows returned.
- Index size grows rapidly without proportional row growth.
- Index page density is low or page splits are high per engine metrics.
- Major data changes or structural shifts occurred.
- Benchmarks confirm rebuilding/reorganizing improves the workload.

Do not apply one fixed fragmentation threshold to all indexes. B-trees exhibit different sequential insert, random key, and update patterns. Fragmentation impacts vary by storage, cache, query pattern, and engine.

### PostgreSQL

`REINDEX` recreates an index. PostgreSQL supports `REINDEX ... CONCURRENTLY` on compatible versions, reducing write-blocking time compared to standard `REINDEX`, though requiring extra I/O, temporary space, and duration. It carries specific restrictions and cannot run inside a transaction block when using `CONCURRENTLY`.

Do not rebuild all indexes simultaneously during peak hours. Select indexes with proven bloat or access bottlenecks, and remeasure after completion.

### MySQL InnoDB

InnoDB organizes tables using a clustered index and secondary indexes. `UPDATE`/`DELETE`, page splits, and purge behavior affect space and structure. `OPTIMIZE TABLE` can reorganize or rebuild a table depending on table type, engine, and version, potentially generating heavy I/O and requiring significant temporary space.

Check online DDL support, metadata locks, copy/rebuild times, and replication impact before running. Never assume `OPTIMIZE` is always online or cheap.

### SQL Server

SQL Server offers `ALTER INDEX ... REORGANIZE` or `REBUILD`. `REORGANIZE` runs incrementally with different locking characteristics from `REBUILD`; `REBUILD` recreates the index structure and can demand extra disk space and log volume. Online rebuild support depends on edition, version, index type, and specific restrictions.

Examine page density, fragmentation, index usage, waits, and workloads. Low fragmentation will not speed up a query if the real issue is cardinality estimation, I/O, or query shape.

## 10. Maintaining by Partition Instead of the Whole Table

A major advantage of partitioning is scoping maintenance.

For instance, an `events` table has 36 monthly partitions. Only the current month receives writes; 35 historical partitions are essentially read-only. You can:

- Vacuum/analyze active write partitions more frequently.
- Run statistics updates on new partitions after bulk loads.
- Rebuild indexes strictly on partitions showing proven need.
- Archive/drop old partitions when retention expires.
- Place historical partitions on cheaper storage tiers if supported by the engine.
- Avoid running identical maintenance schedules across partitions with totally different activity profiles.

However, queries spanning multiple partitions still depend on accurate statistics and indexes across all queried partitions. Per-partition maintenance does not mean ignoring consistency across the logical table.

## 11. MySQL: Managing Partitions and Size

MySQL partitioning provides dedicated DDL commands. Verify engine and version support, particularly regarding foreign keys, unique keys, and partition types.

### DROP PARTITION and TRUNCATE PARTITION

For expired partitions, MySQL uses `ALTER TABLE ... DROP PARTITION` to remove that partition's data. `TRUNCATE PARTITION` empties partition data while preserving the partition structure. Both alter data permanently; verify archives and retention before running.

Never use `DROP PARTITION` as an archiving step. It removes the partition's data from the table.

### REORGANIZE PARTITION

`REORGANIZE PARTITION` can split or merge partitions, alter boundaries, and relocate data across segments. This can incur heavy I/O and metadata locks. Estimate data moved, DDL duration, and replication lag.

### Statistics and Indexes

InnoDB manages indexes per table/partition structure depending on version and partitioning layout. After bulk loads or distribution shifts, statistics may need updating via `ANALYZE TABLE`. Inspect optimizer statistics, persistent stats, and execution plans before and after.

Track sizes via `information_schema`, data/index length, and tablespace metadata; reported figures may be estimates or reflect file allocation depending on the engine.

## 12. SQL Server: Partition Switching and Index Maintenance

SQL Server uses partition functions and partition schemes to map data onto filegroups. On properly designed tables, partition switching moves a partition to a staging or archive table much faster than row-by-row `DELETE`s.

### Sliding Window

A common retention pattern:

1. Create a partition for the new time period.
2. Load data into the current partition.
3. Prepare a staging table with matching schema, indexes, and check constraints.
4. Switch the oldest partition out to staging.
5. Back up or archive the staging data.
6. Truncate/drop staging after verifying retention.
7. Update partition boundaries to reuse the range.

Partition switching imposes strict rules on schemas, index alignment, constraints, filegroups, and data state. You cannot arbitrarily switch between two tables merely because they share column names.

### Aligned vs. Nonaligned Indexes

Aligned indexes share a compatible partition scheme with the base table, keeping partition-level operations manageable. Nonaligned indexes complicate partition switching and maintenance because the index must maintain integrity across partitions.

When designing a sliding window, decide upfront how indexes are partitioned and verify SQL Server version requirements.

### Per-Partition Rebuilds

SQL Server supports per-partition index maintenance where eligible. This helps when fresh partitions change rapidly while historical partitions stay static. Rebuilding still generates logs, consumes I/O, and needs space headroom; verify online/offline support.

## 13. Controlling the Number of Partitions

Partition granularity directly determines how many objects must be managed.

Creating hourly partitions for 5 years yields an enormous partition count, multiplying metadata, index objects, query planning work, backup overhead, and monitoring complexity.

### Overly Small Partitions

- Many partitions with few rows.
- Higher catalog and planning overhead.
- Each partition maintains separate indexes and statistics.
- Complex creation, attaching, detaching, and backups.
- Queries failing to prune may touch countless partitions.

### Overly Large Partitions

- Small range queries may touch excessive data inside one partition.
- Vacuuming/analyzing or rebuilding a partition takes a long time.
- Retention archiving/dropping lacks granularity.
- Partition indexes may exceed buffer cache working sets.

### Sizing Based on Data and Operations

Factor in:

- Rows and bytes added per day/week/month.
- Common query time windows.
- Hot retention duration.
- Target heap and index sizes.
- Maintenance windows and restore durations.
- Maximum partitions operations teams can reliably monitor.
- Engine capabilities on the running version.

There is no universal partition count across databases. Benchmark with projected volumes and representative queries.

## 14. Capacity and Growth Planning

Capacity planning must account separately for data, indexes, logs, temp space, archives, and backups. Never track only the parent table size.

An estimation model:

~~~text
Projected capacity
  = new data per period × retention periods
  + index footprint
  + growth from updates/bloat
  + temp and maintenance headroom
  + backups/archives per policy
~~~

This is an estimation framework. Index ratios, bloat, and temp requirements must come from real workload data.

### Tracking Growth Rates

If a monthly partition grows from 80 GB to 110 GB in 10 days, project month-end size and verify remaining capacity. Also account for abnormal spikes from backfills or batch loads.

### Reserving Headroom for Rebuilds and Migrations

Index rebuilds or table recreations require extra disk space while old objects remain live. Partition migrations may temporarily hold both staging and source partitions. Provision storage headroom before starting.

### Controlling File Growth

Autogrowth keeps databases running but can trigger pauses or frequent expansions. Pre-size files to match expected growth and choose sensible growth increments. Avoid sizing files excessively huge just to prevent growth without weighing backup/restore times and storage costs.

## 15. Maintaining Statistics After Data Changes

The optimizer relies on statistics to estimate row counts, selectivity, and value distributions. When a new partition receives a bulk load or data skews, stale statistics produce poor plans.

Consider `ANALYZE`/`UPDATE STATISTICS` after:

- Large bulk loads or backfills.
- Creating a new partition and loading many rows.
- Archiving/dropping a large partition that shifts overall distribution.
- Modifying indexes or schemas.
- A column exhibiting sharp time-based skew.
- Estimated rows diverging widely from actual rows in execution plans.

Do not run `ANALYZE` aimlessly and continuously. Target tables and columns with substantial changes, then measure planning and execution plans.

## 16. Controlling Maintenance Windows and Resource Contention

Maintenance is itself a workload. Vacuuming, analyzing, index rebuilds, partition switching, backups, and archiving all consume CPU, memory, I/O, logs, and locks.

### Scheduling by Hotness

- Actively written partitions: vacuum/analyze based on activity and thresholds.
- Read-only historical partitions: inspect periodically, archive per retention.
- Index rebuilds: run only with evidence and sufficient headroom.
- Bulk loads: schedule or rate-limit to protect OLTP traffic.
- Backups: consider offloading to replicas or separate storage paths, while still measuring impact.

### Limiting Concurrency

Running multiple rebuilds or analyzes concurrently can saturate storage. A maintenance job that finishes quickly in isolation can degrade the entire system when combined with other jobs.

Use maintenance queues, cap worker counts, and watch I/O. Never repeatedly restart a job while an earlier run is blocked on locks or still finishing.

### Locks and DDL

DDL operations can acquire strong locks or metadata locks. Before running:

- Check for long transactions and lock-holding sessions.
- Set appropriate lock timeouts.
- Confirm safe cancellation if maintenance windows run long.
- Prepare retry and rollback runbooks.
- Dry-run on a production-sized copy.

## 17. Reading Execution Plans After Maintenance

The goal of maintenance is improving data access behavior or lowering operational cost. Verify via execution plans and runtime metrics.

Check:

- Does partition pruning trigger properly?
- Did the number of partitions accessed shrink to match filter conditions?
- Are estimated rows closer to actual rows?
- Do index scans/seeks pick the right indexes?
- How did logical reads and physical reads change?
- Did sort/hash spills decrease?
- Did planning time grow due to partition or index counts?
- How did query p50/p95/p99 change?
- Did insert/update latency worsen due to index maintenance?

### PostgreSQL

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT event_id, occurred_at
FROM public.events
WHERE occurred_at >= TIMESTAMPTZ '2026-04-01 00:00:00+00'
  AND occurred_at <  TIMESTAMPTZ '2026-05-01 00:00:00+00';
~~~

The plan may show `Append`/`Merge Append` and relevant partition scans. Confirm only the matching partitions are scanned; examine actual rows, loops, buffers, and execution time.

`EXPLAIN ANALYZE` actually executes the query. For write statements, it modifies data; use only in safe environments or rollback-wrapped transactions when appropriate.

## 18. Partition and Index Maintenance Runbook

A runbook can follow this sequence:

1. Capture baselines: partition/table/index sizes, row estimates, dead tuples, usage, and query latencies.
2. Confirm retention eligibility and approved partition list.
3. Verify backups/archives and data dependencies.
4. Check locks, long transactions, and replication lag.
5. Pre-create future partitions or prepare staging tables.
6. Refresh statistics after bulk loads if needed.
7. Run vacuum/analyze or engine-appropriate maintenance.
8. Rebuild/reorganize only indexes with proven need.
9. Detach/switch/drop expired partitions per runbook.
10. Verify post-operation space, metadata, constraints, and indexes.
11. Rerun representative queries and inspect execution plans.
12. Compare latency, logical/physical I/O, throughput, and maintenance duration against baseline.
13. Log results, timestamps, partition IDs, and errors.
14. Update schedules, alerts, and capacity forecasts.

Execute in small batches to limit blast radius. For hard-to-reverse steps like dropping partitions, archive and retention verification must finish beforehand.

## 19. Benchmarking and Verifying Effectiveness

Maintenance benchmarks must measure both post-operation outcomes and execution-time costs.

| Measurement Group | Metrics |
|---|---|
| Size | Heap/table size, index size, total size, growth rate |
| Partitions | Partition count, size skew, pruning, attach/detach/drop times |
| Statistics | Analyze timestamps, estimated vs. actual rows |
| Vacuum/cleanup | Dead tuples, vacuum duration, freeze progress, cleanup lag |
| Indexes | Page count, engine-specific density/fragmentation, usage, rebuild time |
| Queries | p50/p95/p99, logical reads, physical reads, buffers |
| Resources | CPU, memory, IOPS, throughput, storage latency |
| Operations | Lock waits, replication lag, backup duration, restore time |

### Designing the Test

1. Pick representative partitions: hot, historical, large, and skewed.
2. Record pre-maintenance sizes, indexes, stats, and execution plans.
3. Run a representative workload under controlled conditions.
4. Execute one specific maintenance operation.
5. Record duration, locks, I/O, and temporary space consumed.
6. Update statistics if needed.
7. Rerun the exact query mix and concurrency.
8. Compare latency, rows, buffers, I/O, and plans.
9. Check insert/update throughput after rebuilding or changing indexes.
10. Verify archive/restore on moved partitions.
11. Schedule the operation recurringly only when gains are repeatable and costs acceptable.

Never judge success solely by shrinking index size. If query latency does not improve or write costs climb, reconsider the action.

## 20. Common Mistakes

- **Dropping partitions based solely on month names:** risks deleting unexpired data.
- **Treating detach/drop as archiving:** removal does not produce a recoverable archive copy.
- **Skipping backup verification before deleting:** causes irreversible historical data loss.
- **Creating overly tiny partitions:** inflates metadata and planning/maintenance overhead.
- **Letting default partitions accumulate data:** masks partition creation bugs or out-of-range inputs.
- **Failing to create indexes on new partitions:** causes sudden query slowdowns across rollovers.
- **Scheduling VACUUM FULL routinely:** acquires heavy locks and demands large temporary space.
- **Assuming regular VACUUM returns files to the OS:** typically only enables internal space reuse within relations.
- **Rebuilding all indexes blindly:** generates heavy I/O/logs and heightens write contention.
- **Dropping indexes solely for low `idx_scan`:** overlooks seasonal queries, constraints, and rare workloads.
- **Skipping statistics updates after bulk loads:** leaves the optimizer choosing plans from stale distributions.
- **Ignoring partitioned parent-table statistics:** parent-level estimates may fail to reflect child data.
- **Running multiple maintenance jobs concurrently:** saturates storage and disrupts online transactions.
- **Monitoring only total size:** misses partition skew or bloated indexes dominating footprint.
- **Failing to reserve rebuild headroom:** operations fail when old and new indexes must coexist.
- **Applying one fragmentation threshold across all engines:** storage behavior and access paths differ.
- **Never testing archive restores:** leaves you with unverified copies that cannot be proven recoverable.

## 21. Pre-Maintenance Checklist

- Partitions selected accurately per retention and boundaries.
- Retained data identified; legal holds and dependencies verified.
- Backups/archives completed and restore capability verified.
- Baselines recorded for heap size, index size, and growth rates.
- Dead tuples, stats, index usage, and execution plans inspected.
- Future partitions pre-created with required indexes/constraints.
- Default partition checked.
- Locks and long transactions that could block DDL identified.
- I/O, CPU, log, and temporary space headroom reserved for vacuum/rebuild.
- Maintenance concurrency kept within bounds.
- Timeouts, retries, and safe abort procedures ready.
- Replication lag and backup windows checked.
- Post-operation checks planned for partition tree, indexes, stats, and capacity.
- Representative queries ready to rerun for plan and latency comparison.
- Results documented in runbooks and capacity forecasts.

## Conclusion

Partition maintenance and table/index size control are continuous practices tied closely to workloads and storage policies. Partitioning allows managing data by unit, yet pays off only when boundaries align with queries and retention. Statistics, vacuum/cleanup, and index maintenance should reflect the actual activity of each partition.

Measure heap and index sizes, track growth and data distributions, refresh statistics after large changes, rebuild indexes only with evidence, and archive/drop data via verified workflows. Weigh query benefits against I/O, locking, logging, backup, and restore costs. A well-designed maintenance schedule keeps hot data lean, manages historical data safely, and sustains predictable database performance as scale grows.

# Index Rebuilding: Benefits, Costs, and Conditions for Online Execution

## 1. Why Rebuild Indexes?

Indexes allow a database management system to locate rows without scanning an entire table. Over time, `INSERT`, `UPDATE`, and `DELETE` operations, row-size changes, and key distributions can make an index structure less compact: leaf pages are no longer laid out closely in key order, page density drops, gaps appear, or unneeded data versions accumulate. For some workloads, this increases the number of pages read, degrades read-ahead effectiveness, enlarges cache footprint, and slows down queries.

Index rebuilding recreates the index structure from existing data. It can reorder pages, remove unnecessary gaps, improve page density, and refresh some related statistics depending on the DBMS. However, rebuilding also consumes CPU, I/O, temporary space, and transaction logs; it can contend with online queries, acquire locks, or raise replica lag.

In database performance optimization, the decision to rebuild must rest on evidence from workloads and execution plans. An index showing high fragmentation in a report is not necessarily a bottleneck; a minimally fragmented index that is overly wide or poorly matched to queries can still drive heavy I/O. Determine which queries benefit, which type of I/O is expensive, how writes are impacted, and how to preserve availability throughout the operation.

This lesson explains fragmentation, bloat, and page density; distinguishes rebuilding from reorganizing/coalescing and updating statistics; evaluates benefits, costs, and risks; selects online, concurrent, in-place, or resumable modes per engine; and establishes a plan for execution, monitoring, and handling incomplete operations. Options and limits vary by version, edition, and index type. Always consult documentation for your exact DBMS before running in production.

## 2. Index Structure and Issues Accumulated Over Time

### 2.1. B-Trees and Leaf Pages

Many common relational indexes use a B-tree or variant structure. Root and branch pages lead to leaf pages holding index keys along with row locators or row data depending on storage organization. Key-lookup queries traverse tree levels; range queries scan a sequence of leaf pages in key order.

When data changes:

- `INSERT` may need to place a key into a full leaf page, triggering a page split.
- `UPDATE` on an indexed column can amount to deleting the old key and inserting a new key.
- `DELETE` marks entries or pages as no longer in use; cleanup and space reuse mechanisms vary by engine.
- Changes in row size or key distribution can alter page density over time.
- Newly allocated pages may sit physically far apart, reducing sequentiality for certain scans.

A page split is not always an error. It is the mechanism that preserves tree order and balance. Problems arise when splits happen frequently, page density drops, or physical layout forces read workloads to touch far too many pages.

### 2.2. Fragmentation — Index Fragmentation

Fragmentation generally describes the degree to which leaf pages are non-contiguous or out of expected physical order. For large range scans, reading scattered regions can increase I/O or diminish read-ahead efficiency, especially on storage with significant seek overhead.

Do not treat a single fragmentation percentage as a universal rebuild threshold. Impact depends on:

- Whether queries scan many consecutive pages or mainly perform point lookups.
- Page count and index size.
- Whether storage is HDD, SSD, NVMe, SAN, or cloud volumes.
- Whether buffer cache holds most of the index.
- Engine parallelism and read-ahead behavior.
- Page density and actual read counts.

A small index with high fragmentation may not warrant maintenance. A large index with frequent range scans and high physical reads may merit attention even with moderate fragmentation.

### 2.3. Page Density — Page Space Utilization

Page density indicates what fraction of page space is actively used. Low density spreads the same number of keys across more pages, increasing index size, buffer cache footprint, and pages read during scans. Rebuilding typically provides an opportunity to repack entries and achieve higher density, depending on fill factor and engine.

Maximum density is not always optimal. For frequent insert/update workloads, leaving room inside pages can reduce page splits. A lower fill factor makes the index larger and increases scan pages, yet can reduce split overhead in random-write workloads. Choose fill factor based on write patterns, page split rates, index size, and read performance.

### 2.4. Bloat and Reusable Space

Bloat is structural space larger than required for current useful data. Causes and measurement vary across engines. In PostgreSQL, dead tuples and MVCC mechanics can bloat tables and indexes; regular `VACUUM` makes space reusable inside the relation without necessarily returning all space to the filesystem. In InnoDB, undo/purge and tablespace structures have their own mechanics. In SQL Server, page density and fragmentation are commonly inspected metrics.

Rebuilding an index can yield a more compact structure, though it is not a cure for every kind of bloat. If long transactions pin old versions, fix the transactions and cleanup. If the base table is bloated, rebuilding an index alone may be insufficient. If queries read too many columns or pick the wrong access path, rebuilding cannot fix query design.

## 3. Achievable Benefits

Rebuilding can deliver one or more of the following benefits under the right conditions:

1. **Fewer pages:** removes empty gaps and repacks keys, allowing range scans to read fewer pages.
2. **Improved locality:** recreates leaf pages in logical key order, potentially enhancing sequential reads and read-ahead.
3. **Smaller cache footprint:** a smaller index allows more useful data to fit inside the buffer pool.
4. **Restored page density:** restores density according to the configured fill factor or engine policy.
5. **Resolving structural anomalies:** recreates logically/physically compromised indexes via supported repair procedures; corruption cases require dedicated recovery guidance.
6. **Refreshing some statistics:** some engines update index-bound statistics during rebuild, though this does not replace all `ANALYZE`/`UPDATE STATISTICS` tasks.

Benefits must be confirmed with representative queries: logical reads, physical reads, elapsed time, CPU, I/O latency, pages touched, and execution plans. If query times do not improve or the workload does not use that index, rebuilding may only waste resources.

## 4. When Does Rebuilding Fail to Solve the Real Problem?

Do not rebuild solely because a dashboard flags an index as "old" or fragmented. Rebuilding typically does not resolve:

- Missing or poorly designed indexes causing the optimizer to choose unnecessary scans.
- Non-sargable predicates, implicit type conversions, or expressions preventing index seeks.
- Stale statistics or wrong cardinality estimates when the engine does not refresh the relevant stats.
- Parameter skew, plan cache issues, or suboptimal execution plans.
- Lock contention from long transactions or update ordering.
- CPU bottlenecks, memory pressure, or temp spills unrelated to the rebuilt index.
- Storage saturation caused by other workloads.
- Oversized tables lacking proper historical partitioning or retention.
- Long-open transactions blocking cleanup.

For example, a query filtering on `DATE(created_at)` may fail to use an index on `created_at` effectively. Rebuilding the index does not change the predicate expression. Rewrite the predicate into a seekable date range or create an appropriate expression/computed-column index if business logic and the engine support it.

## 5. Rebuild, Reorganize, Coalesce, and Updating Statistics

### 5.1. Rebuild

Rebuilding recreates the index structure. Depending on the engine, it may:

- Read source data and sort keys.
- Build a brand-new index structure.
- Reconstruct pages and key distribution.
- Switch readers/writers to the new structure at a cutover point.
- Require extra disk space for the new structure, sort workspace, and logs.

Rebuilding generally restores more page density and reorders more pages than reorganizing, at the cost of higher I/O, CPU, and log overhead.

### 5.2. Reorganize or Coalesce

Reorganize/coalesce typically adjusts the existing structure incrementally or merges partially empty pages. Names and scope depend on the engine:

- SQL Server provides `ALTER INDEX ... REORGANIZE` for certain rowstore index types.
- Oracle provides `COALESCE` for index segments; rebuild and coalesce have different semantics.
- PostgreSQL has no core `REORGANIZE` command for B-trees; `VACUUM`, `REINDEX`, and extension tools serve distinct roles.
- MySQL/InnoDB uses online DDL forms, `OPTIMIZE TABLE`, or rebuild operations depending on goal and version; do not equate them with a generic reorganize command.

Reorganizing may use fewer resources and let workloads proceed, but rarely replaces rebuilding when full reconstruction is required or when changing fill factor or storage parameters.

### 5.3. ANALYZE or UPDATE STATISTICS

Statistics help the optimizer estimate row counts, value distributions, and access path costs. Stale statistics can cause poor plan choices even when physical index structures are healthy.

Rebuilding and updating statistics are distinct tasks:

- PostgreSQL `REINDEX` recreates the index without replacing `ANALYZE` for tables and columns.
- SQL Server index rebuild updates index-associated statistics per engine behavior, without guaranteeing all independent column statistics are refreshed.
- MySQL `ANALYZE TABLE` updates optimizer statistics; it is not a full structural rebuild.
- Oracle manages statistics separately via `DBMS_STATS`; index rebuilds and gathering statistics must be handled independently.

After maintenance, inspect execution plans and statistics to verify the optimizer has accurate inputs. Do not run database-wide `ANALYZE` or `UPDATE STATISTICS` out of habit when only a targeted set of objects needs refreshing.

## 6. Pre-Execution Assessment

### 6.1. Start From Queries and Workloads

Select critical queries using the index. Collect:

- Execution frequency and rows returned.
- Logical reads, physical reads, and pages touched.
- CPU time, elapsed time, and latency percentiles.
- Execution plans, seeks/scans, lookups, and actual vs. estimated rows.
- Read/write ratio of the index.
- Related page splits, lock waits, and I/O waits.
- Runtimes during peak hours and alongside batches/backups.

If queries do not use the index, rebuilding it is unlikely to help. If queries use the index yet read far more rows than expected, investigate selectivity, predicates, and statistics first.

### 6.2. Measure Index Health

There is no universal metric across all DBMSs. Combine:

- Index size and page count.
- Fragmentation or leaf-page non-contiguity.
- Page density or percentage of page space utilized.
- Seek, scan, lookup, and update counts.
- Page reads and cache hit ratios.
- Page split rate and write activity.
- Reclaimable space or bloat estimates.

Counters may accumulate since startup or last reset; compare deltas within a measurement window and note reset timestamps. Do not compare two systems directly if collection methods or metric definitions differ.

### 6.3. Check Operational Preconditions

Before selecting an online rebuild, verify:

- Whether your version and edition support online/concurrent/resumable mode for that index type.
- Whether the index is a special type such as columnstore, full-text, spatial, partitioned, or on computed/expression columns.
- Whether sufficient space exists for the new index, sort workspace, log/WAL/redo, and temp files.
- Whether the transaction log has capacity and can truncate/reuse during execution.
- Whether replicas, CDC, log shipping, backups, and downstream consumers can keep up.
- Whether other DDL, schema migrations, or maintenance tasks hold metadata locks.
- Whether a low-load window, CPU/I/O cap, and pause/abort plan are ready.
- Whether a fallback plan exists if online options are unsupported or fail.

### 6.4. Estimate Peak Space Requirements

Rebuilding often builds the new structure while the old one continues serving queries. Beyond current index size, you may need space for:

- The new index or temporary copy during the build phase.
- Sort runs and workspace in memory/tempdb/tablespace.
- Transaction logs, WAL, redo, or binary logs.
- Online change logs or journals capturing concurrent modifications.
- Headroom for ongoing database writes during the rebuild.

Do not use current index size as the full estimate. Check filesystem, tablespace, tempdb, transaction log, and cloud volume quota limits.

## 7. What Do Online, Concurrent, In-Place, and Resumable Mean?

These terms describe distinct properties; they are not synonymous.

| Term | General Meaning | What to Verify |
|---|---|---|
| Offline rebuild | May block reads/writes or hold strong locks for extended durations | Downtime window and lock mode |
| Online rebuild | Allows partial or most DML to continue while building the new index | Locks at start/end, supported index types, extra resources |
| Concurrent rebuild | Builds the new structure while permitting access via engine-specific mechanics | Scan phases, snapshot waits, transaction limits, invalid indexes |
| In-place DDL | Alters structure in place or avoids full table copying | Whether copy is truly avoided, temp/log needs, resulting locks |
| Resumable operation | Can pause and resume a long operation without restarting from scratch | Resume conditions, temporary state, disk usage, abort cleanup |

**Online does not mean lock-free.** Engines can still require short metadata or schema locks at the beginning and end; some operations need stronger locks during a phase. Concurrent DML may be recorded in an online change log, increasing I/O and disk usage. If a long transaction holds a metadata lock, an online operation may queue behind it and cause lock chains blocking new requests.

## 8. Costs and Risks of Rebuilding

### 8.1. CPU and I/O

Rebuilding reads source data, sorts keys, and writes the new structure. On large indexes, this consumes substantial CPU and I/O. It competes with read/write queries, checkpoints, backups, ETL, and replication.

If storage is already near saturation, rebuilding can elevate system-wide latency even if the rebuild itself finishes quickly. Capping `MAXDOP`, parallel workers, I/O throttling, or scheduling helps reduce impact, though it extends maintenance duration.

### 8.2. Transaction Logs and Replication

Index structural changes can generate heavy log volume. SQL Server can write large transaction logs; PostgreSQL generates WAL; MySQL/InnoDB uses redo/undo and may impact binary logs depending on operation; Oracle uses redo/undo.

Elevated logging can cause:

- Transaction logs filling up or failing to truncate/reuse.
- Delayed WAL archiving or log shipping to replicas.
- Growing replica lag and reduced failover readiness.
- Extra storage needed at backup log or archive destinations.
- Longer recovery times and more log replay required.

Monitor log generation rates, log usage, archive backlogs, replication send/flush/apply lag, and backup duration. Never start a rebuild when log volumes are nearly full or replicas are lagging far behind.

### 8.3. Locks and Metadata Contention

Online rebuilds reduce DML blocking duration but still require locks during certain phases. DDL may wait behind long-running transactions, metadata locks, or schema stability locks. Once a lock queue forms, incoming requests can pile up behind the DDL and create a blocking chain.

Before starting, check for long transactions, `idle in transaction` sessions, competing DDL, and lock waits. Enforce bounded wait policies; never let a maintenance command wait indefinitely in production.

### 8.4. Temp Space and Memory

Sorting index keys may require memory grants or temp workspace. If workspace is insufficient, the engine spills to tempdb/temp tablespace, driving up I/O. Running multiple index rebuilds in parallel multiplies temp space and memory usage.

Cap concurrency and track temp usage, spills, memory grants, and tempdb/tablespace growth. Avoid running rebuilds concurrently with heavy sort/hash reports sharing the same storage.

### 8.5. Cache Churn and Post-Rebuild Effects

Newly built indexes can flood the buffer cache with new pages, evicting other hot data. After rebuilding, workloads may go through a warm-up phase; initial queries can run slower until caches stabilize.

Rebuilding also alters page density and fill factor. Under heavy random-write workloads, an overly packed index can experience rapid page splits soon after maintenance. Evaluate performance over a meaningful window after rebuilding, not just immediately upon completion.

## 9. PostgreSQL: REINDEX CONCURRENTLY

### 9.1. When to Use It?

PostgreSQL supports `REINDEX` to recreate indexes. For tables actively serving applications, `REINDEX CONCURRENTLY` builds a new index while normal reads and writes proceed under PostgreSQL's concurrency model. It is usually the option to evaluate when minimizing DML blocking.

Example:

~~~sql
REINDEX INDEX CONCURRENTLY public.idx_orders_created_at;
~~~

Or rebuild all indexes on a table using version-supported syntax:

~~~sql
REINDEX TABLE CONCURRENTLY public.orders;
~~~

Check version-specific documentation for object scope, partitioned indexes, index types, and limitations. Do not assume every object supports concurrent reindexing.

### 9.2. Phases and Costs

Concurrent reindexing must build a new index while the old index continues serving queries. The engine tracks concurrent changes during the build and waits on older transactions/snapshots across required phases. Therefore:

- The operation can take longer than regular `REINDEX`.
- Extra space is needed for the new index and auxiliary structures.
- It may wait on long transactions or old snapshots.
- It generates additional WAL and I/O.
- It can impact replication lag and caching.

Online/concurrent reduces access blocking, yet does not eliminate all locks and is not free.

### 9.3. Limitations to Remember

`REINDEX CONCURRENTLY` cannot run inside an explicit transaction block. Certain reindex operations on databases, system catalogs, or special objects carry specific restrictions. If a phase fails, it can leave an `INVALID` index that must be inspected and cleaned up per PostgreSQL guidance.

Do not drop invalid indexes based solely on name similarity. Verify whether the index is a failed new build, whether the old index remains valid, whether constraints or replicas depend on it, and how it should be recreated. Track progress using version-appropriate progress views, transaction age, and lock waits.

### 9.4. Post-Rebuild Actions

`REINDEX` does not replace `ANALYZE`. If data distributions or statistics changed, run `ANALYZE` on relevant tables/columns and review execution plans. Compare index size, page counts, buffer hits, physical reads, and latency of target queries.

## 10. SQL Server: ONLINE and RESUMABLE

### 10.1. Online Rebuild

SQL Server supports online index operations for qualifying index types, versions, and editions. Illustrative example:

~~~sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD
WITH
(
    ONLINE = ON
);
~~~

Online rebuild lets most queries and DML proceed most of the time, yet still acquires locks at start/end phases and has restrictions based on index type, data types, edition, or enabled features. Check the support matrix for your exact version before adding it to a runbook.

### 10.2. Lock Waiting With WAIT_AT_LOW_PRIORITY

Supported versions allow configuring a low-priority lock wait policy for online operations:

~~~sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD
WITH
(
    ONLINE = ON
    (
        WAIT_AT_LOW_PRIORITY
        (
            MAX_DURATION = 5 MINUTES,
            ABORT_AFTER_WAIT = SELF
        )
    ),
    MAXDOP = 4
);
~~~

In this example, the operation waits up to five minutes at low priority; if the lock cannot be acquired under policy, it aborts itself rather than queuing user sessions behind it. Choose values based on SLOs and version. `WAIT_AT_LOW_PRIORITY` offers different wait actions; do not arbitrarily choose to kill blockers.

### 10.3. Resumable Index Rebuild

On supported versions and index types, resumable operations let you pause and resume a long rebuild:

~~~sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
REBUILD
WITH
(
    ONLINE = ON,
    RESUMABLE = ON,
    MAX_DURATION = 60 MINUTES,
    MAXDOP = 4
);
~~~

After pausing automatically or manually, you can resume:

~~~sql
ALTER INDEX IX_Orders_CreatedAt
ON dbo.Orders
RESUME
WITH
(
    MAXDOP = 4,
    MAX_DURATION = 30 MINUTES
);
~~~

Check status in `sys.index_resumable_operations`. If deciding not to continue, use `ABORT` per procedure; aborting releases resumable state rather than rolling back business data. Verify limits regarding explicit transactions, online flags, index types, and combined options for your version.

### 10.4. REORGANIZE and Statistics

`ALTER INDEX ... REORGANIZE` is generally online and incrementally adjusts the leaf level, with a different resource profile from rebuilding. It does not substitute for every rebuild scenario and does not refresh statistics like a rebuild. Afterward, inspect index and column statistics separately.

Do not enforce one fixed fragmentation threshold across all tables. Combine fragmentation, page density, page counts, scan workloads, storage performance, and index usage. For small indexes or point-lookup workloads, rebuild cost can exceed benefits.

## 11. MySQL/InnoDB: Online DDL and Rebuilding

### 11.1. Online DDL Is Not Lock-Free

InnoDB supports various forms of online DDL. Depending on operation and version, adding or rebuilding an index can use `ALGORITHM=INPLACE` and permit `LOCK=NONE` so DML continues for most of the operation.

Example of adding a secondary index:

~~~sql
ALTER TABLE orders
    ADD INDEX idx_orders_created_at (created_at),
    ALGORITHM=INPLACE,
    LOCK=NONE;
~~~

This illustrates online DDL for creating a new index, not a universal rebuild syntax for existing indexes. `INPLACE`/`LOCK=NONE` support depends on alteration type, engine, and version. If `LOCK=NONE` is unsupported, MySQL rejects the command; read the error and choose an appropriate plan rather than dropping the clause and inadvertently accepting a stronger lock.

### 11.2. Rebuilding Tables or Indexes

In InnoDB, operations like `OPTIMIZE TABLE` or `ALTER TABLE ... ENGINE=InnoDB` can rebuild the table and its associated indexes according to version mechanics. This has broader scope than rebuilding one secondary index and can demand considerable disk space.

Before running, check:

- Actual algorithm selected.
- Supported lock level.
- Metadata locks at start/finish.
- Online alter log and its size limit.
- Temporary space, redo/undo, and binlog volume.
- Replication lag and replica apply duration.

Online DDL may wait on metadata locks held by other transactions. If a long transaction uses the table, DDL can queue and block incoming queries. Check metadata locks and transaction ages before starting.

### 11.3. ANALYZE TABLE

`ANALYZE TABLE` updates optimizer statistics, whereas `OPTIMIZE`/`ALTER` rebuilds address physical structure. After maintenance, inspect cardinality estimates, execution plans, buffer pool reads, and query latencies. Do not use `ANALYZE TABLE` as a substitute for rebuilding when structure needs reconstruction, and do not rebuild merely because statistics are stale.

## 12. Oracle: REBUILD ONLINE and COALESCE

Oracle provides `ALTER INDEX ... REBUILD` and the `ONLINE` option for supported index types and conditions:

~~~sql
ALTER INDEX idx_orders_created_at REBUILD ONLINE;
~~~

Rebuilding recreates the index segment; `ONLINE` permits partial DML to proceed during the build, though synchronization stages and locks still apply. Verify index type, edition, tablespace, quotas, temporary segments, and logging mode per database policy.

`COALESCE` merges partially empty leaf blocks under certain conditions without recreating the whole structure like a rebuild. Choose between coalesce and rebuild based on page/leaf block utilization, workload, and goals. Optimizer statistics are managed via `DBMS_STATS`; do not assume rebuilding always updates all required statistics.

## 13. Choosing Online or Offline?

Base the decision on availability targets, costs, and engine support:

| Condition | Recommended Direction |
|---|---|
| Small table, clear maintenance window, brief blocking acceptable | Offline rebuild may be simpler and faster |
| OLTP requiring continuous DML, full engine support | Online/concurrent rebuild |
| Very large index, operation may exceed maintenance window | Resumable if supported by engine and index type |
| Moderate fragmentation, partial adjustment sufficient, engine offers reorganize | Reorganize/coalesce |
| Primary issue is optimizer estimation | Run `ANALYZE`/`UPDATE STATISTICS` first |
| Issue stems from predicates or index design | Fix SQL/index design first |
| Storage/logs/replicas already near limits | Defer or throttle maintenance until headroom exists |

Online modes generally consume extra disk space and synchronization overhead for concurrent changes. Offline modes may have lower overhead but cause downtime. Resumable adds flexibility at the cost of managing paused states and temporary space. No single choice is universally best.

## 14. Establishing Evidence-Based Maintenance Thresholds

### 14.1. Avoid Mechanical Fragmentation Thresholds

Policies like "rebuild everything above 30% fragmentation" trigger unnecessary maintenance. The exact same fragmentation percentage behaves very differently across:

- A few dozen pages versus millions of pages.
- Point lookups versus large range scans.
- HDDs versus NVMe.
- Read-only indexes versus continuously written indexes.
- Warm buffer caches versus frequent storage reads.

Thresholds should combine fragmentation, page density, page counts, read patterns, latencies, index usage, and maintenance windows. Use metrics to build a candidate list, then verify which queries actually benefit.

### 14.2. Weigh Read Benefits Against Write Costs

Heavily read indexes can benefit from high page density and fewer pages. Yet every index also adds `INSERT`/`UPDATE`/`DELETE` overhead, log generation, and storage footprint. Rebuilding does not make an index cheaper to write; it only reconstructs it. If write workloads cause constant page splits, examine fill factor, key design, and write patterns.

### 14.3. Set Priority Order

Prioritize candidates with:

1. Size large enough for fragmentation/page density to matter significantly.
2. Frequent range scans or leaf-level scans.
3. Measurable room to reduce physical reads or latency.
4. Low page density relative to workload needs.
5. High criticality to SLOs.
6. Safe headroom in disk capacity and operational windows.

Defer indexes that are rarely used, small, primarily point-lookup, or lack evidence of improvement.

## 15. Planning Production Rollouts

### 15.1. Capture a Baseline

Before starting, record:

- Table and index sizes, page counts, and fragmentation/page density.
- Relevant query plans and statistics.
- Logical reads, physical reads, CPU, elapsed time, and p95/p99.
- Read/write IOPS, throughput, latency, and queue depth.
- CPU, memory, temp usage, and transaction log/WAL usage.
- Lock waits, blocking, transaction ages, and deadlocks.
- Replica lag, archive backlogs, and backup status.

Baselines must cover representative workloads and meaningful durations. Measuring only during off-peak hours when the index is heavily used at peak does not represent reality.

### 15.2. Calculate Headroom and Load Limits

Estimate the new index size and temporary space. Define ceilings for CPU, I/O, temp space, log/WAL, replication, and maintenance duration. Set concurrency limits or `MAXDOP` to prevent maintenance from starving workloads.

When processing multiple indexes, go one index or small batch at a time. Running multiple rebuilds concurrently can compound I/O, log, and temp usage; parallelize only with metrics proving the infrastructure can sustain it.

### 15.3. Check Blockers and Long Transactions

Look for long transactions, `idle in transaction` sessions, metadata locks, other DDL, and queries holding schema locks. Define policies if locks cannot be acquired:

- Wait only for a bounded interval.
- Cancel maintenance if user requests risk queuing.
- Use low-priority wait if supported by the engine.
- Reschedule the window or coordinate with blocker owners.

Do not automatically kill user sessions solely to let a rebuild start.

### 15.4. Dry-Run in a Representative Environment

Test on a data copy with production-like scale and workload. Record duration, CPU, I/O, log growth, temp usage, lock waits, and replica lag. Results on tiny datasets or unrepresentative cache states cannot predict production runtimes.

### 15.5. Execute Object by Object

Process one index or small group while monitoring metrics continuously. Do not queue hundreds of DDL rebuilds without pause/abort controls and resource limits. Stop accepting new jobs if logs, temp space, or replica lag near warning thresholds.

## 16. Monitoring During Rebuilds

Watch across a single correlated timeline:

| Category | Metrics | Signals to React |
|---|---|---|
| Progress | Percent complete, phase, elapsed time | Stalled progress, waiting too long on transactions or locks |
| CPU | Utilization, workers, scheduler queues | CPU saturation raising query latency |
| Storage | Read/write IOPS, throughput, p95/p99 latency, queue depth | Rising queue and latency while throughput flattens |
| Log | WAL/redo/log usage, archive backlog | Log nearly full or archiver/replica falling behind |
| Temp | Tempdb/temp tablespace, sort spills | Temp volume nearly full or sudden I/O spikes |
| Concurrency | Blocking, lock waits, deadlocks | User requests queuing behind DDL |
| Replication | Send/receive/redo/apply lag | Replica lag breaching SLO or failover window |
| Application | Query latency, error rate, pool wait | Request timeouts or abnormal p99 spikes |

Define stop thresholds before running. For example, pause or abort if log headroom shrinks dangerously, replica lag exceeds limits, critical transaction p99 breaches SLO, or temp volumes near capacity. Actual thresholds must fit your system rather than copying generic numbers.

## 17. Post-Rebuild: Confirming Benefits

### 17.1. Verify Index State

Confirm the index is valid, enabled/visible per engine rules, with no leftover `INVALID` indexes or unexpectedly paused resumable operations. Inspect page counts, size, fragmentation/page density, and index metadata.

### 17.2. Verify Execution Plans and Statistics

Rerun representative queries with matching parameters and comparable data. Compare:

- Index seeks/scans and lookup counts.
- Estimated rows versus actual rows.
- Logical reads and physical reads.
- CPU and elapsed time.
- I/O waits and latency percentiles.
- Plan hashes or key operators.

If plans change unexpectedly, inspect statistics and parameter sensitivity. Rebuilding can shift optimizer plan selection due to refreshed statistics or cache effects; verify the new plan performs well across multiple parameter values, not just one run.

### 17.3. Warm-Up and Observation Window

A newly built index may not reside in cache yet. Initial post-rebuild queries can read more from storage before caches warm up. Measure across a long enough window to separate cold-cache effects from sustained gains.

### 17.4. Monitor Write Workloads

Watch `INSERT`/`UPDATE`/`DELETE` behavior post-rebuild. Overly high page density can drive up page splits on subsequent writes; fill factor may need tuning. Track log bytes per transaction, write latency, and index growth over time.

### 17.5. Measure Net Effectiveness

True benefit means improved SLOs or lower resource cost for the target workload after accounting for maintenance overhead. If queries speed up negligibly while rebuilding triggers severe replica lag and long maintenance windows, revise the policy.

## 18. Handling Failed, Paused, or Aborted Rebuilds

### 18.1. Distinguish Fail, Pause, and Abort

- **Fail:** engine reports an error; may leave temporary state or structures needing inspection.
- **Pause:** resumable operation retains state to continue later; temporary space and metadata may stay allocated.
- **Abort/cancel:** explicit request to stop; engine needs time to clean up resources or roll back in-progress work.

Do not close sessions or kill processes recklessly while the engine is cleaning up. Check operation status and version documentation on cancellation behavior.

### 18.2. Verify Old and New Indexes

During online/concurrent builds, the engine may keep the old index while creating the new one. After an error, verify which index is valid, whether any `INVALID` index or temporary copy remains, whether constraints remain enforced, and which object the optimizer uses.

Do not drop old or invalid indexes based purely on similar names. Inspect catalogs, constraint dependencies, usage, and operation state before cleaning up.

### 18.3. Rollback Is Not Always Instant Layout Restoration

Index rebuilds usually do not alter logical data, yet a completed DDL does not necessarily offer a simple rollback to the prior byte layout. If the new structure causes issues, you may need another rebuild with a different fill factor or options; if an index is corrupted, recreate it from reliable source data.

Accordingly, recovery plans should include canceling/pausing in-flight jobs, verifying valid indexes, preserving space headroom, and keeping recreation scripts ready. Backups remain essential for data and databases; while indexes can usually be recreated from base tables, doing so consumes time and resources.

## 19. Decision Example: Should You Rebuild a Large Index?

Suppose the `Orders` table has an index on `CreatedAt`:

| Metric | Observed Value |
|---|---|
| Index size | 180 GB |
| Page count | 23 million |
| Page density | 62% |
| Fragmentation | 38% |
| Range scan workload share | High |
| Physical reads of target queries | Rising over time |
| Storage | Shared SSD/NVMe for data and logs |
| Current replica lag | Low, with limited headroom |

38% fragmentation alone does not justify an automatic rebuild. Verify whether range scans are genuinely slow, whether low page density inflates pages read, whether storage is saturated, and whether replicas can absorb the generated log volume.

Workflow:

1. Capture execution plans and logical/physical reads for range scan queries.
2. Compare page count, density, and index size historically.
3. Measure I/O latency, queue depth, and log/data load on the shared backend.
4. Estimate peak space for the new index, temp workspace, and logs.
5. Inspect replica apply rates and headroom.
6. Test online/concurrent rebuild on a production-like copy.
7. Set CPU/I/O caps and abort conditions for p99, log usage, temp, and replica lag.
8. Rebuild one index at a time under continuous monitoring.
9. Afterward, run appropriate `ANALYZE`/`UPDATE STATISTICS` and remeasure the same queries.
10. Monitor page splits and write latency once write traffic resumes.

If range scans improve clearly and replicas stay within limits, maintenance may be worthwhile. If physical reads are not the bottleneck or queries do not actually use the index, prioritize fixing access paths or SQL first.

## 20. Common Mistakes

- **Rebuilding every index on a fixed schedule:** burns I/O, CPU, and logs without measurable benefit.
- **Using fragmentation as the sole criterion:** ignores index size, page density, query patterns, and storage.
- **Assuming online means lock-free:** metadata locks and start/end locks can still block requests.
- **Confusing in-place with zero resource cost:** in-place operations can still consume heavy logs, temp, and I/O.
- **Running many rebuilds in parallel:** saturates storage, temp space, and transaction logs.
- **Ignoring peak space requirements:** old and new indexes may coexist during the build.
- **Ignoring long transactions:** DDL may wait on locks or old snapshots.
- **Ignoring replica lag:** logs generated faster than apply rates degrade failover readiness.
- **Using REORGANIZE in place of every REBUILD:** the two have different semantics and reconstruction scope.
- **Assuming rebuilds always update all statistics:** verify and run `ANALYZE`/`UPDATE STATISTICS` separately as needed.
- **Setting 100% fill factor for every workload:** random writes can rapidly reintroduce page splits.
- **Drawing conclusions immediately post-rebuild:** caches may still be cold or workloads unrepresentative.
- **Killing sessions to clear locks without considering rollback:** rollback cleanup can drag on and generate I/O.
- **Lacking pause/abort plans:** long operations can overrun maintenance windows and leave temporary state.
- **Skipping post-failure index checks:** leftover invalid indexes or stalled resumable jobs cause future trouble.

## 21. Standard Workflow for Index Maintenance

1. **Select candidates:** based on query workloads, page counts, page density, fragmentation, and usage.
2. **Define goals:** reduce scan pages, cut physical reads, speed up range scans, or restore structure.
3. **Verify design:** confirm predicates, selectivity, statistics, and execution plans; fix logical issues first.
4. **Verify online feasibility:** check version, edition, index type, partitioning, and DDL limits.
5. **Estimate resources:** new index, temp space, log/WAL/redo, CPU, I/O, and replicas.
6. **Check concurrency:** long transactions, `idle in transaction`, blockers, metadata locks, and other maintenance.
7. **Set guardrails:** lock wait limits, `MAXDOP`/concurrency, I/O caps, log/temp thresholds, and SLO abort criteria.
8. **Dry-run:** validate runtime and impact in an equivalent environment.
9. **Execute incrementally:** rebuild/reorganize/concurrent/resumable per plan; log operation IDs and states.
10. **Monitor:** CPU, I/O, logs, temp, locks, replicas, request latency, and progress.
11. **Verify outcomes:** valid index state, fresh statistics, execution plans, and query metrics.
12. **Monitor post-maintenance:** cache warm-up, page splits, write amplification, logs, and replica lag.
13. **Refine policy:** retain thresholds that deliver value; drop maintenance that yields no improvement.

## 22. Self-Check Exercises

**Exercise 1.** An index has 45% fragmentation across only 80 pages and primarily serves point lookups. Should you rebuild it immediately?

*Hint:* Insufficient justification. Small page count and point-lookup patterns often minimize fragmentation impact. Check latency, page density, workload, and cost before deciding.

**Exercise 2.** A large index has low page density and serves frequent range scans. What can rebuilding improve?

*Hint:* It can reduce page count, improve locality, reduce physical reads, and shrink cache footprint. Remeasure the same queries to confirm.

**Exercise 3.** Why can an online rebuild still cause request timeouts?

*Hint:* It may require metadata/schema locks at start/finish, wait on long transactions, contend for CPU/I/O/log/temp, or create a lock queue.

**Exercise 4.** PostgreSQL `REINDEX CONCURRENTLY` finishes, yet the query still uses a poor plan. What do you check next?

*Hint:* Execution plan, `ANALYZE`/statistics, predicates, parameter sensitivity, buffer cache, logical/physical reads, and access path. `REINDEX` does not replace `ANALYZE`.

**Exercise 5.** A SQL Server resumable rebuild was paused, yet disk space remains consumed. Why?

*Hint:* The operation retains resumable state and may hold temporary structures/resources to allow resuming. Inspect `sys.index_resumable_operations` and proceed with `RESUME` or `ABORT` per procedure.

**Exercise 6.** MySQL reports `LOCK=NONE` is unsupported for a DDL operation. What should you do?

*Hint:* Do not strip the clause and run blindly. Check supported `ALGORITHM`/`LOCK` combinations for your version and change type, assess metadata locks, and choose an appropriate approach or maintenance window.

**Exercise 7.** After a rebuild, range scans run faster, yet `INSERT`s slow down and page splits rise. What factors should you examine?

*Hint:* Fill factor, key insertion patterns, page density, index width, write amplification, and write ratios. Tune settings for a balanced read/write workload.

## 23. Optimization Takeaways

Rebuilding recreates index structures and can reduce fragmentation, raise page density, improve locality, and cut pages read. Benefits depend on index size, query patterns, storage, buffer cache, and actual workloads. Fragmentation is not the sole criterion; evaluate page density, page count, range scans, physical reads, latency, and index usage together.

Rebuilding incurs CPU, I/O, temp, transaction log/WAL/redo, peak disk space, locking, and replication costs. Online/concurrent reduces DML blocking without being lock-free; in-place does not mean resource-free; resumable requires managing paused/aborted states. PostgreSQL, SQL Server, MySQL/InnoDB, and Oracle differ in mechanisms and constraints.

Select candidates from workloads, verify execution plans and statistics, check headroom and transaction blockers, cap concurrency, monitor logs/temp/replicas, and confirm results after caches stabilize. Keep a rebuild policy only when measurable improvements align with target queries and SLOs.

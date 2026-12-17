# Data, Index, and Statistics Maintenance: An Overview

## Learning Objectives

After this lesson, learners can:

1. Explain why a database management system needs periodic maintenance after insert, update, and delete operations.
2. Describe the roles of MVCC, VACUUM, autovacuum, and preventing transactions from holding old row versions too long in PostgreSQL.
3. Distinguish VACUUM, ANALYZE, VACUUM ANALYZE, and REINDEX.
4. Explain how planner statistics influence query execution plan selection.
5. Recognize signs indicating tables, indexes, and statistics need inspection via monitoring views.
6. Build a maintenance workflow with pre/post observation, evaluating load, locks, storage, and recoverability.

This lesson belongs to the **Basic Operations** chapter of the `DATABASE_FUNDAMENTALS` module. A database does not only need proper schema design and well-written queries; it also needs ongoing maintenance as data continuously changes. Skipping maintenance allows tables to accumulate obsolete row versions, statistics to grow stale, and indexes to bloat or stop serving the workload effectively.

Commands and examples focus on PostgreSQL. Other DBMSs also have cleanup, statistics update, and index maintenance mechanisms, though command names, automatic schedules, and implementations differ.

## 1. What Problems Does Database Maintenance Solve?

In live operations, data constantly changes:

- `INSERT` adds new rows.
- `UPDATE` creates new versions of rows.
- `DELETE` marks rows no longer visible to newer transactions.
- DDL operations create, drop, or modify table and index structures.

Those changes create maintenance work across three main areas:

| Maintenance Area | Goal | PostgreSQL Examples |
| --- | --- | --- |
| **Data/table maintenance** | Handle obsolete row versions, maintain space reusability, and support MVCC mechanics. | `VACUUM`, `autovacuum` |
| **Statistics maintenance** | Supply data distribution info so the planner estimates query costs accurately. | `ANALYZE`, `autoanalyze` |
| **Index maintenance** | Rebuild or adjust indexes showing degradation or workload shifts. | `REINDEX`, controlled index creation/removal |

These three areas are related but not interchangeable. `ANALYZE` does not clean obsolete row versions; `VACUUM` does not automatically rebuild every index; `REINDEX` does not update data distribution statistics for the planner.

## 2. MVCC and Why Tables Need VACUUM

PostgreSQL uses **MVCC (Multi-Version Concurrency Control)** so multiple transactions can operate concurrently while seeing a consistent version of data matching their snapshots.

When a row is updated, PostgreSQL normally creates a new row version. The old version may still be needed by transactions reading older snapshots. Once no transaction needs the old version, it becomes a dead tuple and can be cleaned up.

Example:

```mermaid
flowchart TD
    A["Initial row: value = A"] --> B["UPDATE value = B"]
    B --> C["Old version A and new version B coexist"]
    C --> D{"Any transaction still needs version A?"}
    D -->|"Yes"| E["Keep old version"]
    E --> D
    D -->|"No"| F["Version A can be cleaned by VACUUM"]
    F --> G["Space becomes reusable"]
```

`DELETE` likewise does not immediately remove bytes from the table file. Rows are marked deleted under MVCC rules; physical cleanup occurs once the version is no longer needed.

### 2.1. What Is a Dead Tuple?

A **dead tuple** is a row version no longer needed by any valid snapshot. Dead tuples occupy space in the heap and relate to index entries until vacuum processes them.

Dead tuples appear naturally in workloads with frequent `UPDATE` and `DELETE` statements. Having dead tuples does not automatically mean a database is broken. Problems arise when dead tuple generation outpaces cleanup or when vacuum cannot reclaim old versions because transactions hold snapshots open too long.

### 2.2. What Does VACUUM Do?

Standard `VACUUM`:

- Identifies row versions no longer needed under MVCC rules.
- Makes the corresponding space available for reuse by future writes.
- Updates space-management metadata and the visibility map.
- Supports freezing to prevent transaction ID wraparound.
- Cleans index entries as part of PostgreSQL's vacuum process.

Example command:

```sql
VACUUM su_kien;
```

`VACUUM` cannot run inside an explicit transaction block. When running manually in a client, ensure autocommit is enabled or execute outside application-managed `BEGIN`/`COMMIT` blocks.

Or run vacuum and update statistics together:

```sql
VACUUM (ANALYZE) su_kien;
```

Standard `VACUUM` does not require an exclusive whole-table lock like `VACUUM FULL`, making it suitable for routine maintenance. Even so, it consumes I/O and CPU; monitor load on large systems.

### 2.3. VACUUM Does Not Mean the Table File Shrinks

Space freed by vacuum is normally retained inside the relation for reuse by PostgreSQL. Therefore:

- Dead tuple counts can drop.
- Subsequent writes can reuse internal space.
- OS file size does not necessarily shrink immediately.

When physical space must be returned to the OS, PostgreSQL offers `VACUUM FULL`:

```sql
VACUUM FULL su_kien;
```

`VACUUM FULL` rewrites the entire table and acquires an `ACCESS EXCLUSIVE` lock, blocking reads and writes while running and requiring extra temporary disk space. It is not a replacement for autovacuum and should not be scheduled blindly. Consider it only after measuring bloat, planning disk space, scheduling a maintenance window, and assessing service impact.

## 3. Autovacuum: Automatic Maintenance

PostgreSQL includes **autovacuum** to automatically run vacuum and analyze when configured thresholds are crossed. This keeps the database healthy without operators running `VACUUM` manually after every write batch.

Autovacuum workers perform two tasks:

- **Autovacuum:** cleans dead tuples, updates metadata, and assists freezing.
- **Autoanalyze:** updates planner statistics once data changes sufficiently.

Commonly tuned parameters:

| Parameter | Role |
| --- | --- |
| `autovacuum` | Globally enables/disables autovacuum. |
| `autovacuum_vacuum_threshold` | Minimum changed-tuple count before considering vacuum. |
| `autovacuum_vacuum_scale_factor` | Proportional threshold component based on table size. |
| `autovacuum_analyze_threshold` | Minimum changed-tuple count before considering analyze. |
| `autovacuum_analyze_scale_factor` | Proportional threshold component for autoanalyze. |
| `autovacuum_max_workers` | Maximum concurrent autovacuum workers. |
| `autovacuum_naptime` | Interval between launcher checks for work. |

Actual trigger points depend on configuration and table state; do not treat a single parameter alone as an exact execution schedule.

### 3.1. Why Not Disable Autovacuum Arbitrarily?

Disabling autovacuum can lead to:

- Rapid accumulation of dead tuples.
- Table and index bloat.
- Stale planner statistics.
- Delayed freezing, increasing transaction ID wraparound risk.
- Slower reads and writes due to unmaintained data and metadata.

Autovacuum may need tuning for high-write tables, massive tables, or special workloads. Tune based on metrics and testing. Disabling automatic maintenance without an equivalent vacuum/freeze/analyze schedule creates operational risk.

### 3.2. Long Transactions Can Block Vacuum

A long-open transaction or an `idle in transaction` session retains an old snapshot. While that snapshot exists, vacuum cannot remove row versions the transaction might still read.

Thus, diagnosing vacuum is not just checking dead tuple counts. Also inspect:

- Long-running transactions.
- `idle in transaction` sessions.
- Replication slots holding back WAL or `xmin`.
- Lagging replicas.
- Whether autovacuum workers are saturated or repeatedly canceled.

Resolution usually starts by addressing what is holding the snapshot open, then re-evaluating vacuum throughput.

## 4. Freezing and Transaction ID Wraparound

PostgreSQL assigns transaction IDs (XIDs) to order transactions. Because XID space is finite, the database must freeze sufficiently old row versions to avoid ambiguous XID comparisons over long uptimes.

`VACUUM` performs freezing. Autovacuum has dedicated thresholds and mechanisms to prioritize tables needing freeze before approaching dangerous limits.

Key takeaways:

- Vacuum is not only about reclaiming dead tuples; it is essential for long-term correctness.
- Never ignore transaction ID age warnings.
- Never turn off autovacuum on large tables without an alternative freezing plan.
- Monitor rarely updated tables with high XID age, as they still need vacuuming to freeze tuples.

Inspect estimated table XID ages:

```sql
SELECT
    n.nspname AS schema_name,
    c.relname AS table_name,
    age(c.relfrozenxid) AS xid_age
FROM pg_class AS c
JOIN pg_namespace AS n
  ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'm')
ORDER BY xid_age DESC
LIMIT 20;
```

This monitoring query identifies tables needing attention, not a universal alert threshold. Operational thresholds depend on PostgreSQL version, config, cluster scale, and alerting policies.

## 5. ANALYZE and Query Planner Statistics

PostgreSQL uses a query planner to choose execution strategies. The planner estimates row counts, predicate selectivity, value distributions, and table/index access costs.

For example, consider:

```sql
SELECT *
FROM don_hang
WHERE trang_thai = 'CHO_XU_LY';
```

The planner must estimate how many rows have `trang_thai = 'CHO_XU_LY'`. If very few rows match, an index scan may win. If most of the table matches, a sequential scan may be cheaper.

These estimates rely on data statistics. `ANALYZE` samples table data and refreshes statistics for the planner.

### 5.1. Running ANALYZE

```sql
ANALYZE don_hang;
```

Or update statistics for specific columns:

```sql
ANALYZE don_hang (trang_thai, ngay_dat);
```

`ANALYZE` does not remove dead tuples and does not rebuild indexes. It updates statistical metadata.

### 5.2. Important Statistics Types

PostgreSQL stores statistics including:

- Estimated row count in the table.
- Most common values (MCVs).
- Histograms for value distribution.
- Fraction of `NULL` values.
- Estimated distinct value count.
- Physical correlation with value order.

Inspect statistics via `pg_stats`:

```sql
SELECT
    tablename,
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'don_hang';
```

These values are sample-based estimates, not exact counts of every value. Access and detail visibility may depend on table privileges.

### 5.3. When Do Statistics Become Stale?

- A table just received a large bulk load.
- A column's distribution shifted sharply, such as a new status becoming common.
- A large delete or update batch just finished.
- Data grew rapidly before autoanalyze triggered.
- Queries filter on correlated columns that single-column stats cannot capture.

After bulk loads or major data shifts, consider running `ANALYZE` so the planner has fresh stats before evaluating performance.

### 5.4. Increasing Statistics Target When Justified

For columns with complex distributions or many frequent values, raise the statistics target:

```sql
ALTER TABLE don_hang
ALTER COLUMN trang_thai
SET STATISTICS 500;

ANALYZE don_hang (trang_thai);
```

Higher values yield finer-grained stats at the expense of analyze runtime and catalog size. Never bump targets across every column arbitrarily; base adjustments on estimation mismatches and query plans.

### 5.5. Multi-Column Statistics

When two columns correlate, single-column stats can mislead planner estimates. PostgreSQL supports extended statistics:

```sql
CREATE STATISTICS don_hang_status_khuvuc_stats
    (dependencies, mcv)
ON trang_thai, khu_vuc
FROM don_hang;

ANALYZE don_hang;
```

Extended statistics help the planner model inter-column relationships. They do not automatically solve every correlation pattern and should be created only when specific queries show misestimates.

## 6. How VACUUM, ANALYZE, and VACUUM ANALYZE Differ

| Command | Primary Action | Does Not Perform |
| --- | --- | --- |
| `VACUUM table_name` | Cleans obsolete row versions, supports space reuse and freezing. | Does not refresh full planner statistics like `ANALYZE`. |
| `ANALYZE table_name` | Refreshes data distribution statistics for the planner. | Does not clean dead tuples. |
| `VACUUM (ANALYZE) table_name` | Performs both vacuum and analyze. | Not equivalent to `VACUUM FULL`. |
| `VACUUM FULL table_name` | Rewrites table to reclaim physical OS space. | Not a routine task; requires heavy locks and extra disk space. |

Example maintaining a table after a large deletion:

```sql
VACUUM (ANALYZE, VERBOSE) don_hang;
```

`VERBOSE` outputs detailed progress info. Watch how clients/jobs capture output and avoid writing sensitive data into operational logs.

## 7. The Role of Indexes and When Maintenance Is Needed

Indexes are auxiliary structures speeding up lookups for specific filters and joins. Indexes also carry costs:

- Consume storage space.
- Add write overhead to `INSERT`, `UPDATE`, `DELETE`.
- Can become fragmented or bloated depending on workload.
- Can lose usefulness as queries or data distributions evolve.

A large index is not automatically broken. Distinguish:

- **Reasonable size:** the index legitimately holds many keys to serve queries.
- **Index bloat:** inefficient space usage from change history, page splits, and workload patterns.
- **Unused index:** current workload rarely or never uses the index.
- **Invalid index:** an index left invalid after a failed or interrupted build/maintenance operation.

Standard stat views show index sizes and scan counts, yet do not offer one universal exact bloat metric for all index types. Estimating bloat often requires dedicated tools or page-level inspection; check tool methodology, privileges, and overhead before running on production.

### 7.1. Inspecting Indexes

List a table's indexes:

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = 'public'
  AND tablename = 'don_hang';
```

Check index sizes:

```sql
SELECT
    indexrelid::regclass AS index_name,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
WHERE relname = 'don_hang'
ORDER BY pg_relation_size(indexrelid) DESC;
```

Check usage statistics:

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE relname = 'don_hang'
ORDER BY idx_scan DESC;
```

`idx_scan` tracks how many times the index was scanned since the last stats reset or during the tracked window. A low count alone does not prove an index is useless: it may serve monthly reports, enforce uniqueness, or support rare yet vital queries. Consider observation duration, stats resets, constraints, and real queries before dropping any index.

### 7.2. What Does REINDEX Do?

`REINDEX` rebuilds an index from existing table data. Consider it when:

- Evidence shows index corruption or an invalid state.
- Index bloat has been measured and causes real impact.
- Changes or incidents require reconstructing the index structure.

Example:

```sql
REINDEX INDEX idx_don_hang_ngay_dat;
```

This command can take locks that block concurrent operations on the object. On live systems, assess locking impact and schedule a maintenance window.

### 7.3. REINDEX CONCURRENTLY

PostgreSQL supports concurrent index rebuilds in versions providing this feature:

```sql
REINDEX INDEX CONCURRENTLY idx_don_hang_ngay_dat;
```

`CONCURRENTLY` reduces blocking on normal reads/writes compared to standard reindex, yet takes longer, uses more resources, executes across build/validation phases, and can leave an invalid index if it fails. It cannot run inside a transaction block; verify version limits and index types before using.

Never run bulk reindexes purely on a calendar schedule without justification. Rebuilding indexes consumes extra I/O, CPU, and temporary disk space; measure size, usage, and pre/post impact.

### 7.4. Never Drop an Index Simply Because Usage Looks Zero

Before dropping an index:

1. Verify statistics cover a long enough workload cycle.
2. Account for seasonal queries, reports, and background jobs.
3. Check whether the index enforces `PRIMARY KEY`, `UNIQUE`, or other constraints.
4. Assess impact on `JOIN`, `ORDER BY`, filters, and foreign-key deletes/updates.
5. Test dropping the index in staging and run representative queries before considering production.

Constraint-backing indexes must never be treated as redundant just because `idx_scan` is low. Index drops must go through reviewed schema changes.

## 8. How Index and Data Maintenance Relate

`VACUUM` and `REINDEX` address different layers:

- Vacuum cleans obsolete row versions and performs related index cleanup along the way.
- Reindex rebuilds the index structure itself.
- Analyze refreshes planner statistics.

After a massive update/delete, do not assume a full reindex is mandatory. First:

1. Inspect dead tuples and autovacuum activity.
2. Run or confirm vacuum completed if needed.
3. Update statistics.
4. Re-measure execution plans and query latency.
5. Consider reindex only if evidence points to bloat, corruption, or a specific index problem.

This sequence avoids expensive rebuilds when the true culprit is stale statistics or lock blocking.

## 9. Monitoring Table Health and Autovacuum

PostgreSQL provides statistics views to observe table activity.

### 9.1. Inspecting Dead Tuples and Maintenance History

```sql
SELECT
    schemaname,
    relname AS table_name,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

`n_live_tup` and `n_dead_tup` are statistical estimates, not exact point-in-time counts. Compare trends over time, dead-tuple ratios, write rates, and vacuum history rather than deciding from a single snapshot.

### 9.2. Inspecting Running Vacuums

```sql
SELECT
    pid,
    relid::regclass AS table_name,
    phase,
    heap_blks_total,
    heap_blks_scanned,
    heap_blks_vacuumed,
    index_vacuum_count
FROM pg_stat_progress_vacuum;
```

This view tracks progress of currently running vacuum operations. Not every maintenance job appears here; for instance, `ANALYZE` and `REINDEX` have separate progress views or tracking methods.

### 9.3. Warning Signs to Investigate

- `n_dead_tup` rising steadily over multiple cycles.
- `last_autovacuum` or `last_autoanalyze` not updating on frequently modified tables.
- Autovacuum running constantly yet falling behind write volume.
- Numerous long-open or `idle in transaction` sessions.
- Rising `relfrozenxid` age.
- Index sizes growing faster than table data with evidence of query regression.
- Planner row estimates diverging wildly from actual rows.

No single threshold fits every table. An append-only table behaves differently from a heavily updated table; assess by size, churn rate, snapshot duration, and SLA needs.

## 10. Reading Execution Plans to Verify Statistics Impact

`EXPLAIN` displays the plan the planner expects to run:

```sql
EXPLAIN
SELECT *
FROM don_hang
WHERE trang_thai = 'CHO_XU_LY';
```

`EXPLAIN ANALYZE` runs the query and shows actual runtime figures:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM don_hang
WHERE trang_thai = 'CHO_XU_LY';
```

Compare estimated rows with actual rows to spot misestimates. `BUFFERS` reveals buffer cache/disk activity for the plan.

**Warning:** `EXPLAIN ANALYZE` actually executes the statement. Even for `SELECT`, it consumes resources; for `INSERT`, `UPDATE`, `DELETE`, or side-effecting calls, it modifies data or triggers unintended actions. Use only on safe queries, test data, or inside environments with proper transaction/rollback protections. Rollback cannot undo external side effects outside the database.

If statistics are stale, run `ANALYZE` and compare plans again. If estimates stay inaccurate, examine data distribution, column correlations, filter expressions, data types, and index coverage.

## 11. Periodic Maintenance Workflow

A sound workflow starts with observation, root-cause diagnosis, choosing the right action, and verifying results.

### 11.1. Before Maintenance

- Identify databases, schemas, tables, or indexes in scope.
- Check table/index sizes and data churn rates.
- Check autovacuum status, long transactions, and replication lag.
- Confirm recent backups and verified recoverability.
- Assess free disk space, I/O, CPU, and maintenance window.
- Determine lock levels and service impact of planned commands.
- Capture baseline metrics for post-action comparison.

### 11.2. During Maintenance

- Run commands on a narrow scope first where appropriate.
- Monitor progress, locks, I/O, CPU, and disk space.
- Avoid running multiple heavy storage operations simultaneously.
- Do not abort an operation mid-flight without understanding its state and recovery path.
- Log start/end times, outcomes, errors, and operator identity.

### 11.3. After Maintenance

- Confirm commands finished with no stray processes remaining.
- Inspect dead tuples, vacuum/analyze timestamps, and index states.
- Compare query plans and latency against baseline.
- Check replication lag, WAL volume, and disk capacity.
- Record results and schedule follow-up if targets were missed.

## 12. Example Post-Bulk-Load Workflow

Suppose a table receives a major data load. Before main query workloads hit the table:

**Step 1 — Check row counts and data**

```sql
SELECT COUNT(*) FROM don_hang_moi;
```

**Step 2 — Refresh statistics**

```sql
ANALYZE don_hang_moi;
```

**Step 3 — Inspect representative query plan**

```sql
EXPLAIN
SELECT *
FROM don_hang_moi
WHERE trang_thai = 'CHO_XU_LY';
```

**Step 4 — Evaluate indexes**

Verify whether existing indexes fit filter predicates, sort orders, and workload. Do not add an index for one isolated query without weighing write overhead and storage cost.

**Step 5 — Monitor in production use**

Observe latency, scan counts, buffer hits/reads, dead tuples, and autovacuum behavior. If performance lags, diagnose root cause before altering indexes or parameters.

## 13. Scheduling and Dividing Maintenance Responsibilities

Not all tasks share the same schedule:

| Task | Typical Operational Practice |
| --- | --- |
| Vacuum and freezing | Rely on autovacuum; monitor high-churn tables and rising XID ages. |
| Analyze | Rely on autoanalyze; run manually after bulk loads or major shifts when needed. |
| Reindex | Perform when measurable evidence, index corruption, or maintenance plans justify it. |
| Index audit | Review periodically alongside workload, constraints, and stats age. |
| Backup/restore checks | Follow a dedicated recovery test schedule; does not replace vacuum/analyze. |
| Capacity checks | Track growth trends across databases, tables, indexes, WAL, and storage. |

Responsibilities can be divided as:

- DBAs or platform teams manage configs, backups, autovacuum, and maintenance execution.
- Development teams ensure short transactions, clean connection closing, safe migrations, and efficient queries.
- Operations monitors alerts, load, replication, and maintenance windows.
- Data owners confirm retention mandates, availability expectations, and change scope.

In smaller teams, one person may wear multiple hats; what matters is clear ownership and documented procedures.

## 14. Common Mistakes

**Mistake 1 — "VACUUM shrinks the table file immediately."**  
No. Standard vacuum primarily makes space reusable internally; it does not necessarily return space to the OS.

**Mistake 2 — "VACUUM FULL is a better daily vacuum."**  
No. It rewrites the table, acquires heavy locks, and needs extra disk space; run it only when benefits and impact are clearly evaluated.

**Mistake 3 — "ANALYZE cleans dead tuples."**  
No. Analyze updates planner statistics; vacuum cleans obsolete row versions.

**Mistake 4 — "With autovacuum enabled, no monitoring is needed."**  
No. Autovacuum can fall behind heavy workloads or get blocked by long transactions; monitor and tune accordingly.

**Mistake 5 — "Every large index is bloated."**  
No. Size may reflect legitimate data. Measure and inspect workload before reindexing.

**Mistake 6 — "idx_scan = 0 means an index can be dropped."**  
No. The stats window may be short; the index may enforce a constraint or serve rare periodic jobs.

**Mistake 7 — "REINDEX CONCURRENTLY has zero resource cost."**  
No. It reduces locking yet still consumes I/O, CPU, time, and disk space; monitor and verify version prerequisites.

**Mistake 8 — "Bad planner choice? Just add another index."**  
No. The root cause may be stale stats, misestimates, column correlations, or query predicates.

**Mistake 9 — "Running EXPLAIN ANALYZE is always safe."**  
No. It executes real SQL; writes or side-effecting statements modify data.

**Mistake 10 — "Long-open transactions have nothing to do with vacuum."**  
No. Old snapshots can prevent vacuum from removing dead tuples, driving dead-tuple buildup and storage pressure.

## 15. Self-Check Exercises

**Question 1.** Why does PostgreSQL create multiple row versions when updating data?

*Suggested answer:* MVCC allows concurrent transactions to read consistent snapshots while data is being updated.

**Question 2.** What does standard `VACUUM` do with dead tuples?

*Suggested answer:* Identifies unneeded versions and marks their space reusable internally; does not necessarily shrink physical files.

**Question 3.** What are the two main types of work autovacuum performs?

*Suggested answer:* Autovacuum for cleaning data/freezing, and autoanalyze for updating planner statistics.

**Question 4.** Why can long-open transactions make vacuum ineffective?

*Suggested answer:* Old snapshots may still need old row versions, preventing vacuum from removing them.

**Question 5.** What information does `ANALYZE` supply to the query planner?

*Suggested answer:* Estimated row counts, value distributions, NULL fractions, most common values, and related stats for cost estimation.

**Question 6.** When should you consider running `ANALYZE` manually?

*Suggested answer:* After bulk loads or major data changes before autoanalyze catches up and when the planner needs current stats.

**Question 7.** How does `REINDEX`'s goal differ from `VACUUM`?

*Suggested answer:* Reindex rebuilds index structures; vacuum cleans obsolete row versions and enables space reuse.

**Question 8.** Why can you not drop an index solely because `idx_scan = 0`?

*Suggested answer:* Stats may have been reset or may not cover periodic workloads; the index may also enforce a constraint.

**Question 9.** What operational risks does `VACUUM FULL` carry?

*Suggested answer:* Rewrites the table, acquires heavy exclusive locks that block access, and requires extra temporary disk space.

**Question 10.** Why compare execution plans and metrics before and after maintenance?

*Suggested answer:* To confirm the operation achieved its goal, catch unintended side effects, and decide whether further action is required.

## Summary

Data, index, and statistics maintenance keeps a database running smoothly as data continuously evolves. In PostgreSQL, `VACUUM` handles obsolete row versions and assists freezing; autovacuum automates most of that work. `ANALYZE` refreshes statistics so the planner accurately estimates costs and picks plans. `REINDEX` rebuilds indexes when evidence shows corruption or degradation needing remediation.

Operators must monitor dead tuples, long transactions, XID age, autovacuum history, planner statistics, and index sizes/usage. Choose actions based on root cause, weigh locks and resource consumption, and verify results post-maintenance with metrics and query plans. No single maintenance command replaces monitoring, backups, and controlled operational procedures.

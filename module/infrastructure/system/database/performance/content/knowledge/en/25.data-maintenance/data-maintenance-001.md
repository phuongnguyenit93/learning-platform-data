# Updating Statistics After Large Changes and Tracking Effectiveness

The query optimizer must estimate how many rows will flow through each step of an execution plan before choosing the table access method, JOIN order, JOIN algorithm, and sorting and aggregation strategies. These estimates rely heavily on statistics. When data changes substantially in volume or distribution, stale statistics can cause the optimizer to misestimate cardinality, pick an unsuitable index, choose an inefficient JOIN order, or allocate inappropriate amounts of memory.

Updating statistics after a large data load, data deletion, distribution shift, or partition switch helps the optimizer see data closer to its current state. However, updating statistics does not automatically make every query faster. New statistics can lead to new plans; new plans must be verified and monitored to detect regressions.

In the **Data Maintenance** chapter, this lesson focuses on updating statistics after large changes and tracking their effectiveness. The content aligns with the objective of the **DATABASE_PERFORMANCE** module: developing a database performance optimization methodology based on workload measurement, execution plans, statistics, and data access mechanisms. We will examine how the optimizer uses statistics, recognize when `ANALYZE`/`UPDATE STATISTICS` is needed, distinguish statistics from index maintenance, apply mechanisms in PostgreSQL, MySQL, SQL Server, and Oracle, and then monitor actual plans and workloads after the update.

The goal is to maintain sufficiently reliable estimates for critical queries without incurring unnecessary maintenance overhead or unexpected plan changes.

## Learning Objectives

After this lesson, you can:

- Explain statistics, cardinality, selectivity, NDV, and histograms.
- Recognize why bulk inserts, deletes, updates, partition loads, or distribution shifts make statistics stale.
- Distinguish table/column/index statistics from index size, fragmentation, and physical state.
- Choose the timing and scope for updating statistics.
- Compare sampling with full scan and understand the cost of each approach.
- Use `ANALYZE` or `UPDATE STATISTICS` appropriately on PostgreSQL, MySQL, SQL Server, and Oracle.
- Understand the limitations of single-column histograms and the role of multi-column/correlation statistics.
- Compare estimated rows with actual rows in an execution plan.
- Monitor plans, latency, I/O, memory, spills, and throughput after maintenance.
- Build an update workflow with baselines, verification, and a plan regression handling strategy.

## 1. How Do Statistics Help the Optimizer Choose a Plan?

### 1.1. The Optimizer Needs Estimates Before Execution

Consider the query:

~~~sql
SELECT order_id, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00';
~~~

The optimizer needs to estimate how many rows satisfy the conditions. That estimate affects decisions such as:

- Whether to use an index seek/scan or a full table scan.
- Which predicate to filter on first.
- Which table to start the JOIN from.
- Whether to use a nested loop, hash join, or merge join.
- Whether a sort or hash aggregate is needed.
- How much memory is needed for hashing/sorting.
- Whether to execute in parallel.

If the optimizer predicts only 10 rows when there are actually 500,000 rows, the plan may perform hundreds of thousands of index lookups or build a much larger hash table than expected. Conversely, if it predicts too many rows when there are only a few, the optimizer may choose a large scan instead of index access.

### 1.2. Cardinality and Selectivity

**Cardinality** in the optimizer context usually refers to the expected number of rows at a plan node. It can be the row count after a scan, filter, JOIN, or aggregate.

**Selectivity** is the fraction of rows satisfying a condition relative to the input set. If a table has 1,000,000 rows and a predicate selects only 10,000 rows, the selectivity is approximately 1%.

Cardinality and selectivity do not depend solely on total row count. They also depend on value distribution, NULLs, the number of distinct values, uniqueness, correlation between columns, and JOIN conditions.

### 1.3. NDV, NULLs, and Histograms

Statistics typically contain information such as:

- Total row count or estimated row count.
- Number of Distinct Values (NDV).
- Fraction of NULLs.
- Most common values (MCV): values that appear frequently.
- Histograms: describing value distribution across ranges or buckets.
- Density/correlation or similar metrics depending on the DBMS.
- Information about uniqueness and index structure.

Histograms help the optimizer estimate predicates for specific values or value ranges. If one status accounts for 95% of the data while another accounts for only 0.1%, assuming a uniform distribution will lead to inaccurate estimates.

### 1.4. Statistics Are an Estimation Model, Not a Copy of the Data

Statistics are typically sampled or aggregated from the data. They do not store every value in the table and cannot guarantee exact row counts for arbitrary predicates.

Therefore:
- Statistics can be fresh enough yet still misestimate due to complex correlations.
- Sampling can miss a rare value or a hot key.
- Histograms have a finite number of buckets.
- Single-column statistics cannot describe multi-column correlations.
- The optimizer still relies on its own cost model and assumptions.

Updating statistics refreshes the inputs to the optimizer; it does not turn estimates into exact counts.

## 2. Why Do Large Changes Make Statistics Stale?

### 2.1. Bulk Insert or Initial Data Load

After loading a large number of rows into an empty table, prior statistics may reflect an empty or very small table. The optimizer may continue to predict low cardinality and choose nested loops or index lookups unsuitable for the new dataset.

After a bulk load, update statistics for the table and the columns used in important predicates, JOINs, GROUP BYs, or ORDER BYs.

### 2.2. Deleting or Archiving Large Amounts of Data

Range-based DELETEs, archiving old data, or purging expired data alter row counts and value distributions. An outdated histogram may still describe deleted values or misestimate the proportions of the remaining groups.

It is important to distinguish updating statistics from reclaiming physical space. `ANALYZE`/`UPDATE STATISTICS` updates information for the optimizer; `VACUUM`, compaction, purge, or rebuild/reorganize operations serve different physical purposes depending on the DBMS.

### 2.3. Updates That Shift Distribution

An UPDATE can change the status of millions of rows—for example, transitioning orders from `PENDING` to `EXPIRED`. The total row count remains unchanged, yet the `status` distribution shifts dramatically.

If the optimizer relies on an old histogram, queries with `status='EXPIRED'` may be misestimated. Therefore, looking only at insert/delete counts is insufficient to decide whether statistics are still useful.

### 2.4. Data Growing Over Time and New Values

Event or orders tables often grow continuously. New values such as new tenants, new region codes, or new dates may fall outside the previous histogram's range. The optimizer may apply out-of-bounds assumptions and produce poor estimates.

For time-series or time-partitioned data, each new partition can have a very different distribution from older partitions. Both partition-level and table/global-level statistics should be considered depending on the DBMS.

### 2.5. Partition Load, Exchange, or Switch

Adding a new partition or swapping a partition via metadata operations can significantly shift the overall distribution without generating normal DML volume on the parent table. Statistics at the partition level and table level may need to be updated separately.

How global/partition statistics are collected differs across PostgreSQL, Oracle, SQL Server, and MySQL. Check the semantics of your DBMS version and partition maintenance process; do not assume statistics are automatically synchronized just because a partition has been attached to the table.

### 2.6. Creating or Modifying Indexes

After creating a new index, the DBMS typically creates or updates statistics related to the index according to its own mechanism. However, statistics on other columns, multi-column statistics, or custom histograms may still need updating.

Do not use `ANALYZE` as a substitute for an index rebuild. Statistics describe data for optimizer estimation; rebuild/reorganize addresses the physical structure of the index.

## 3. Signs That Statistics Need Updating

There is no universal percentage threshold that applies to every DBMS and every workload. Combine these signals:

- A table was recently bulk-loaded or truncated and reloaded.
- A large DELETE/UPDATE modified many rows.
- A new partition was added, exchanged, or switched.
- Query plans changed unexpectedly after data growth.
- Estimated rows diverge significantly from actual rows.
- Queries that used to be fast now show different scans, JOIN orders, or memory grants.
- Hash/sort spills appear after data changes.
- The modification count since the last statistics update is high.
- Histograms no longer represent current common values.
- A group of queries experiences higher p95/p99 or logical reads even though the SQL has not changed.

### 3.1. Do Not Rely Solely on Statistics Age

Statistics updated yesterday may already be unsuitable if a large bulk load occurred today. Statistics that are weeks old may still be adequate for a nearly immutable table.

Evaluate based on:
- Number of changes since the last update.
- Ratio of changes relative to table size.
- Degree of distribution shift.
- Importance of the query workload.
- Cost of collecting statistics.
- DBMS auto-update capabilities and thresholds.

### 3.2. Discrepancy Between Estimated Rows and Actual Rows

This is a direct signal to investigate. For example:

| Node | Estimated rows | Actual rows | Notes |
|---|---:|---:|---|
| Filter status='PAID' | 5,000 | 450,000 | Severe underestimate |
| JOIN orders-customers | 6,000 | 470,000 | Error continues to propagate |
| Hash aggregate | 500 | 490 | Group estimate is relatively accurate |

Find the first node with a large discrepancy. If a scan/filter node is already off, upstream JOINs may simply be reflecting that error. Do not look only at the final node.

An intuitive metric is q-error, the ratio between estimated and actual cardinality defined as the larger value divided by the smaller value. A higher q-error indicates a larger discrepancy. When actual rows equal 0, special handling is needed since standard division is undefined.

### 3.3. Plan Regression After an Update

New statistics can cause the optimizer to choose a different plan. The new plan might be better for most parameters while performing worse for certain rare or common values.

If latency increases right after maintenance:
- Compare plans before and after.
- Compare estimated/actual rows.
- Check query parameters and cache state.
- Check index/access paths, join order, DOP, memory grants, and spills.
- Determine whether the regression occurs across all values or only for a subset of parameters.

Do not automatically roll back statistics just because a plan hash changed. Plan changes are normal; evaluate performance and correctness.

## 4. Choosing the Scope of Statistics to Update

### 4.1. Table-Level and Column-Level Statistics

A table may have many columns, yet only a subset affects critical workloads. Columns that typically need attention include:

- Columns in `WHERE` predicates.
- `JOIN` key columns.
- `GROUP BY` and `ORDER BY` columns.
- Columns with skewed distributions or many NULLs.
- Columns used in filtered/partial indexes.
- Columns frequently modified after ETL.

There is no need to increase the statistics target or create special histograms for every column. Focus on high-impact columns and query fingerprints.

### 4.2. Index Statistics Are Not Fragmentation

Index-related statistics help the optimizer estimate row counts and the cost of accessing data via the index. Fragmentation, page density, and physical size describe the storage state of the index.

These two are distinct:
- Updating statistics informs the optimizer about data distribution.
- Rebuild/reorganize can alter the physical structure and may trigger statistics updates depending on the DBMS/options.
- An index with low fragmentation can still have stale or unsuitable statistics.
- An index with fresh statistics can still be fragmented or have low page density.

Diagnose the right problem before choosing a maintenance operation.

### 4.3. Multi-Column Statistics and Correlation

Suppose almost all orders for tenant A have `status='PAID'` at a very high rate, while tenant B has a low rate. If the optimizer assumes `tenant_id` and `status` are independent, multiplying individual column selectivities can be wrong.

Single-column statistics do not adequately capture this correlation. Some DBMSs support:
- Multi-column statistics.
- Extended statistics on dependencies, distinct combinations, or most-common-value combinations.
- Filtered/filtered-index statistics.
- Column group statistics or expression histograms.

Use them when actual plans show estimation errors due to correlation, not merely because multiple columns appear in `WHERE`.

### 4.4. Histograms and Skewed Values

Histograms are useful when distributions are uneven. If most rows have `status='ACTIVE'` while some statuses are very rare, a histogram helps the optimizer estimate by value.

However, histograms have a limited number of buckets and may not represent every value. If the workload depends on hot keys or out-of-histogram values, measure with representative parameters and consider appropriate statistics targets or histogram options.

### 4.5. Sampling or Full Scan?

Sampling reads a subset of data to estimate statistics. It is generally faster and generates less I/O, though it may be less representative when data is skewed or contains rare values.

A full scan reads all necessary data to collect more accurate statistics per the DBMS mechanism, but can consume significant CPU, I/O, and time, especially on large tables.

Choose based on:
- Table size.
- Degree of distribution skew.
- Query criticality.
- Maintenance window.
- Cost of reading data.
- Current estimation error.

Do not default to `FULLSCAN` for every table. Neither should you assume a small sample is always sufficient.

## 5. Updating Statistics in PostgreSQL

### 5.1. ANALYZE

PostgreSQL uses `ANALYZE` to collect statistics on table and column contents. For example:

~~~sql
ANALYZE orders;
~~~

Specify important columns:

~~~sql
ANALYZE orders (tenant_id, status, created_at);
~~~

Updating statistics for multiple tables can be done within an appropriate maintenance window. `VACUUM (ANALYZE)` combines reclaiming/marking reusable space with collecting statistics; the two objectives remain distinct.

### 5.2. Autovacuum and Autoanalyze

PostgreSQL has an autovacuum daemon to automatically run `VACUUM` and `ANALYZE` based on configured thresholds. The autoanalyze threshold is typically based on a base value plus a fraction of the number of tuples in the table; specific parameters may vary by version and configuration.

A very large table can have many rows modified without reaching the default or custom threshold. For tables with critical workloads, monitor:
- `last_analyze` and `last_autoanalyze`.
- Number of tuples inserted/updated/deleted since the last analyze.
- Estimated rows versus actual rows.
- Query plans and latency.

You can inspect relevant fields in `pg_stat_user_tables`:

~~~sql
SELECT relname,
       n_live_tup,
       n_mod_since_analyze,
       last_analyze,
       last_autoanalyze
FROM pg_stat_user_tables
WHERE relname = 'orders';
~~~

Available columns and statistics update behavior depend on the PostgreSQL version. `n_live_tup` and modification counters are operational estimates/statistics, not exact point-in-time counts.

### 5.3. Increasing the Statistics Target for Skewed Columns

PostgreSQL allows adjusting the statistics target per column:

~~~sql
ALTER TABLE orders
ALTER COLUMN status SET STATISTICS 500;

ANALYZE orders (status);
~~~

A higher target can yield more detailed histograms/MCVs, but increases collection work and statistics storage size. Increase it only when there is evidence that the current histogram inadequately describes the distribution.

You can view details in the `pg_stats` view, such as `n_distinct`, `most_common_vals`, `most_common_freqs`, `histogram_bounds`, and `correlation`.

### 5.4. Extended Statistics

For correlation between `tenant_id` and `status`:

~~~sql
CREATE STATISTICS st_orders_tenant_status
    (dependencies, mcv)
ON tenant_id, status
FROM orders;

ANALYZE orders;
~~~

`dependencies` describes certain functional dependency relationships between columns; `mcv` stores common value combinations. `ndistinct` can be useful for estimating the number of distinct groups.

Extended statistics have limitations and do not replace every form of multidimensional statistics. Check the supported types in your PostgreSQL version and verify estimated/actual rows after creation.

### 5.5. Partitioned Tables

For partitioned tables, understand how partition-level and parent-level statistics are collected in your version. After loading a new partition or swapping a partition, check statistics at the scope used by the query planner; you may need to run `ANALYZE` on the parent and/or partitions depending on design and version.

Do not assume autoanalyze on a single partition always fully updates all global statistics needed for queries across the parent table.

## 6. Updating Statistics in MySQL/InnoDB

### 6.1. ANALYZE TABLE

MySQL supports:

~~~sql
ANALYZE TABLE orders;
~~~

For InnoDB, this updates key distribution/statistics used by the optimizer to estimate access paths. Persistent statistics and sampling pages affect collection; behavior can vary by version and configuration.

After a bulk load or major change, check `EXPLAIN`/`EXPLAIN ANALYZE` and compare estimated rows with actual rows if your version supports it.

### 6.2. Persistent Statistics and Sampling

InnoDB can store persistent statistics to avoid recollecting them on every server restart. Parameters such as `innodb_stats_persistent`, `innodb_stats_persistent_sample_pages`, and related settings govern storage and sampling.

Increasing sample pages can improve estimates in some cases but increases `ANALYZE` cost. Do not change settings globally just because one table has skew; check configuration scope and benchmark.

### 6.3. Column Histograms

MySQL supports histogram statistics for certain queries and columns. For example:

~~~sql
ANALYZE TABLE orders
UPDATE HISTOGRAM ON status, tenant_id
WITH 128 BUCKETS;
~~~

Histograms can help estimate predicates on non-indexed columns or improve distribution estimates. More buckets provide finer detail at the cost of additional metadata and collection overhead. Check your version, histogram types, and applicability to specific queries.

Histograms can be dropped when no longer needed:

~~~sql
ANALYZE TABLE orders
DROP HISTOGRAM ON status;
~~~

Do not create histograms on every column. Focus on columns with important predicates where estimates are inaccurate.

### 6.4. Verification

Use `EXPLAIN` to inspect the optimizer's estimated access paths and rows; use `EXPLAIN ANALYZE` in supported versions to observe actual iterators. `ANALYZE TABLE` does not replace checking query plans, and not every estimation error can be solved by histograms.

## 7. Updating Statistics in SQL Server

### 7.1. Auto Statistics

SQL Server includes mechanisms to automatically create and update statistics based on demand and database settings. Auto update statistics can trigger when statistics become sufficiently stale according to change thresholds that depend on version, compatibility level, and statistics type.

If a table undergoes massive changes, proactively update statistics before running critical workloads rather than waiting for the first query to trigger auto update. The asynchronous statistics update option alters whether the first session waits for the update; understand its impact on plans and latency.

### 7.2. UPDATE STATISTICS

Update statistics for a table:

~~~sql
UPDATE STATISTICS dbo.orders;
~~~

Specify a statistics object:

~~~sql
UPDATE STATISTICS dbo.orders IX_orders_tenant_status;
~~~

Use a full scan when high accuracy is justified:

~~~sql
UPDATE STATISTICS dbo.orders WITH FULLSCAN;
~~~

`FULLSCAN` reads all relevant data and can consume significant I/O/CPU. For large tables, sampling may be a reasonable choice if estimates are accurate enough. Do not run `FULLSCAN` in bulk during peak hours without assessing the cost.

### 7.3. sp_updatestats

`sp_updatestats` can update statistics across tables in a database according to SQL Server's rules. It is a broad utility and not necessarily optimal for every maintenance window. Understand its scope and update conditions, and measure its duration and impact.

### 7.4. Checking Modification Counters

You can check the update time, row count, and number of modifications since the last update:

~~~sql
SELECT
    OBJECT_NAME(s.object_id) AS table_name,
    s.name AS statistics_name,
    p.last_updated,
    p.rows,
    p.rows_sampled,
    p.modification_counter
FROM sys.stats AS s
CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) AS p
WHERE s.object_id = OBJECT_ID('dbo.orders');
~~~

DMVs and access rights depend on version and permissions. `modification_counter` is a signal to investigate, not a single threshold for all workloads.

### 7.5. Query Store and Plan Regression

Query Store can retain query history, plans, and runtime statistics. After updating statistics, compare:
- Before/after plans.
- Duration, CPU, and logical reads.
- Wait categories if available.
- Execution counts and parameter distributions.
- Per-query regressions.

If a plan regression occurs, first identify the cardinality/plan root cause. Plan forcing can serve as a controlled temporary measure, but it requires monitoring as data continues to change.

## 8. Updating Statistics in Oracle

### 8.1. DBMS_STATS

Oracle uses the `DBMS_STATS` package to gather and manage optimizer statistics. For example:

~~~sql
BEGIN
  DBMS_STATS.GATHER_TABLE_STATS(
    ownname          => 'APP',
    tabname          => 'ORDERS',
    estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
    method_opt       => 'FOR ALL COLUMNS SIZE AUTO',
    cascade          => TRUE
  );
END;
/
~~~

`AUTO_SAMPLE_SIZE` lets Oracle select an appropriate sample size; `method_opt` controls histograms; `cascade` requests gathering statistics for related indexes per package semantics.

Do not treat `SIZE AUTO` as a directive to create histograms on every column. Oracle decides based on workload and histogram policies; verify both the results and the cost.

### 8.2. Stale Statistics

Oracle tracks data modifications and can mark statistics as stale. The monitoring mechanism and staleness thresholds depend on configuration and version.

You can inspect dictionary views such as `DBA_TAB_STATISTICS`, `DBA_TAB_MODIFICATIONS`, and related views to check status and modification counts. Appropriate privileges are required, and modification information may be flushed/updated via internal mechanisms.

### 8.3. Partitions and Incremental Statistics

For large partitioned tables, gathering table-wide statistics can be expensive. Oracle supports incremental statistics in certain configurations to derive global statistics from partition statistics. Configuration should follow version documentation, partition types, and workload needs.

After a partition exchange/load, verify both partition-level and global statistics. If global statistics do not reflect the new partition, the optimizer may misestimate table-wide queries.

### 8.4. Pending Statistics and Verification

Oracle provides mechanisms to gather statistics in a pending state and test plans before publishing, depending on configuration. This helps evaluate impact before new statistics are widely used. Apply this within your change management process and verify exact version behavior.

## 9. Update Workflow After Large Data Changes

### Step 1: Record the Data Change

Identify the affected tables and partitions, change type (insert/update/delete/partition exchange), row count, change percentage, and columns whose distributions shifted.

Examples:
- Loaded 30 million new orders.
- Transitioned 20 million orders from `PENDING` to `EXPIRED`.
- Deleted data older than 5 years.
- Added a new monthly partition.
- Created an index for reporting queries.

### Step 2: Identify Affected Workloads

Collect query fingerprints, execution plans, and baselines for queries using those tables/columns. Prioritize queries with high p95/p99, heavy CPU/logical reads, or critical business impact.

### Step 3: Select Statistics Objects

Determine what needs updating:
- Table/column statistics.
- Index statistics.
- Histograms on skewed columns.
- Multi-column/extended statistics.
- Partition/global statistics.
- Statistics for expressions or generated columns if supported by the DBMS.

Do not update every statistics object if only part of the data changed and maintenance cost is prohibitive; at the same time, do not omit table/global-level statistics required by the optimizer.

### Step 4: Choose Sampling and Execution Window

Estimate I/O and CPU costs. Select auto-sampling or full scan based on the DBMS and the degree of error to fix. Schedule outside peak hours if tables are large and `ANALYZE` could contend for resources.

For latency-sensitive workloads, consider per-partition or critical-table maintenance. Avoid running multiple heavy statistics jobs concurrently against the same storage.

### Step 5: Collect Statistics

Run the appropriate command for your DBMS. Log the timestamp, scope, sampling mode, duration, and warnings. Confirm the operation completes successfully.

### Step 6: Verify Freshness and Contents

Verify last updated timestamps, rows sampled, modification counters, histograms, or equivalent metadata. For key columns, check whether NDV/MCV/histograms reflect the known changes.

### Step 7: Inspect Actual Plans

Run representative queries with both common and rare parameters. Compare estimated rows with actual rows, access paths, join order, DOP, memory grants, sort/hash spills, and buffer reads.

### Step 8: Remeasure the Workload

Measure latency, throughput, CPU, memory, I/O, temp usage, and waits. Include other critical queries sharing the same tables/indexes to catch side effects.

### Step 9: Monitor Plans Post-Maintenance

Monitor during peak hours and batch cycles. If a new plan causes a regression, identify the specific query/parameter, revisit the statistics target/sample, or apply DBMS-appropriate plan management measures.

## 10. Tracking Effectiveness After Updating

### 10.1. Track Freshness

Maintain an operational log/table recording:
- Table/partition name.
- Statistics object or key columns.
- Most recent update timestamp.
- Row count and sampled row count.
- Modifications since the last update, if available.
- Sampling method.
- Execution duration and resource consumption.
- Person or job that executed it.

There is no need to build a complex custom system if the DBMS already provides adequate monitoring; the goal is to know which statistics are stale and what maintenance just ran.

### 10.2. Track Estimation Quality

For critical query fingerprints, record:
- Estimated rows and actual rows at key nodes.
- Q-error or error ratio.
- Join order and join algorithm.
- Scan/index access.
- Memory grant and spills.
- Buffer/logical/physical reads.

Comparing plans over time helps reveal when cardinality estimates begin drifting as data grows or distributions shift.

### 10.3. Track Performance

Measure:
- p50/p95/p99 duration.
- CPU time.
- Logical reads/buffer hits.
- Physical reads.
- Rows examined and rows returned.
- Memory, temp I/O, and spills.
- Lock/latch waits.
- Throughput and concurrency.

A query that runs faster in an isolated benchmark but raises system-wide CPU or memory consumption may not be a net improvement. Evaluate at the workload level.

### 10.4. Track Plan Regressions

Plans can shift after updating statistics, changing indexes, or modifying data. Use DBMS query history/plan history to identify:
- Which new plans appeared.
- Which queries increased in duration or reads.
- Which parameters are affected.
- Whether the regression persists or is merely due to cache/warm-up.
- Whether it correlates with auto stats updates or maintenance windows.

If the DBMS supports plan baselines, Query Store, or SQL plan management, you can use them to manage changes—but avoid freezing plans permanently while data continues to evolve.

### 10.5. Track Maintenance Overhead

Updating statistics itself consumes resources:
- I/O reading tables/indexes.
- CPU for sampling and building histograms.
- Memory for sorting/sampling.
- Locks or latches depending on the engine.
- Plan invalidation/recompilation.
- Impact on caches and running workloads.

Record duration, I/O, CPU, and impact on concurrent queries. Updating too frequently can generate unnecessary background load.

## 11. Handling Cases Where New Statistics Do Not Improve a Query

### 11.1. Investigate Causes of Misestimation

If estimates remain inaccurate:
- Does the predicate contain expressions or implicit casts?
- Is there multi-column correlation?
- Is there skew or a hot key?
- Does the histogram have enough buckets?
- Are there values outside the histogram?
- Is the query using different parameters than the benchmark?
- Do join keys contain duplicates or NULLs?
- Do the statistics belong to the exact table/partition used by the optimizer?

### 11.2. Consider Extended/Multi-Column Statistics

If errors stem from correlation, use multi-column or filtered statistics supported by your DBMS. After creating them, re-collect statistics and inspect the actual plan.

Do not create multi-column statistics for every column combination. Select based on query workload and evidence.

### 11.3. Inspect the Query and Indexes

Good statistics cannot compensate for:
- Non-sargable predicates.
- Functions/casts preventing index usage.
- Missing indexes for needed access paths.
- JOINs causing unintended fan-out.
- Queries reading too many columns/rows.
- Partition pruning failing to trigger.

If the optimizer estimates accurately yet the query remains slow, the bottleneck likely lies in I/O, CPU, locking, memory, or network rather than statistics.

### 11.4. Check Parameter Sensitivity

A plan suitable for a large tenant may be poor for a small tenant. If the optimizer caches a plan based on one compilation, subsequent parameters may suffer from a suboptimal plan.

Evaluate across multiple representative parameters, review the DBMS's plan cache/parameter-sensitive features, and apply appropriate remedies. Do not apply hints or force plans based on a single test case.

### 11.5. Do Not Force Plans Simply Because Cost Estimates Changed

Estimated cost is an internal model, not wall-clock time. A higher cost number after a statistics update does not necessarily mean the query is slower. Compare actual elapsed time, CPU, reads, waits, and result correctness.

## 12. Maintenance Operations Not to Confuse With Statistics

| Operation | Primary Goal | Does It Replace Updating Statistics? |
|---|---|---|
| ANALYZE/UPDATE STATISTICS | Refresh optimizer estimates | This is the statistics operation |
| VACUUM (PostgreSQL) | Manage dead tuples and space reuse; optionally combined with ANALYZE | Does not replace all goals of ANALYZE |
| REINDEX/REBUILD | Rebuild index structure | Does not replace column/multi-column statistics |
| REORGANIZE/defragment | Reorganize physical structure depending on DBMS | Does not guarantee suitable histograms |
| Partition maintenance | Create, detach, exchange, switch, or drop partitions | May still require updating partition/global statistics |
| Purge/archive | Remove or move data | Can make statistics stale |
| Backup | Create a recovery copy | Does not update statistics for query optimization |

Some operations may partially update statistics automatically. Verify specific DBMS behavior and options used; never assume all relevant statistics were updated.

## 13. End-to-End Example: Large Order Data Load

Suppose the `orders` table has 100 million rows. The system loads 30 million additional rows in a batch. The new data primarily belongs to `tenant_id=42` with `status='PENDING'`. A dashboard runs:

~~~sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
GROUP BY customer_id;
~~~

Before the load, tenant 42 had few orders. Afterward, this tenant accounts for a large share of the table, even though most new orders are `PENDING`. Old statistics might underestimate `tenant_id=42` or assume `tenant_id` and `status` are independent.

Handling workflow:

1. Save the baseline plan, actual rows, reads, duration, and tenant parameters.
2. Complete the batch load and record the new row counts and distribution values.
3. Update statistics on `orders` and columns `tenant_id`, `status`, `created_at`.
4. If the actual plan shows tenant/status correlation, consider extended or multi-column statistics per the DBMS.
5. Rerun the query with tenant 42 and several small tenants to check parameter sensitivity.
6. Compare estimated/actual rows, join/aggregate strategies, memory, and spills.
7. Measure p95/p99 and CPU/I/O across both the dashboard workload and OLTP APIs.
8. Monitor plans after maintenance during peak hours.

Do not create indexes or force plans before checking whether fresh statistics improved cardinality estimates. If estimates are accurate yet the scan remains expensive, evaluate indexes, partition pruning, or data organization.

## 14. Common Mistakes

**Updating statistics on a fixed schedule without considering data changes.** Some tables are nearly immutable while others change by millions of rows every hour. One schedule does not fit both.

**Looking only at statistics age.** Fresh statistics may still fail to capture skew or correlation; older statistics may still suffice for stable tables.

**Running FULLSCAN on every table.** Full scans can consume heavy I/O/CPU. Choose sampling based on table size and required accuracy.

**Thinking ANALYZE reduces index fragmentation.** Statistics and index physical structure are two separate concerns.

**Updating only index statistics while ignoring predicate columns.** The optimizer may still lack column distribution and correlation information.

**Assuming new statistics always make plans faster.** Plans can change and cause regressions for certain parameters.

**Not checking actual rows.** A reasonable-looking plan or low estimated cost does not prove good execution performance.

**Benchmarking with only a single parameter.** Skew and parameter sensitivity can give different tenants/statuses vastly different costs.

**Increasing the statistics target on all columns.** More detailed statistics carry collection and storage overhead; increase only for columns with evidence.

**Confusing partition statistics with global statistics.** Queries across the whole table may require aggregated statistics distinct from individual partitions.

**Updating statistics during peak hours without impact assessment.** Maintenance can contend for I/O, CPU, and trigger recompiles.

**Forcing plans to mask a statistics problem.** Plan forcing can be a temporary measure, but it does not fix the root cause and can become obsolete as data changes.

## 15. Checklist for Updating Statistics and Tracking Effectiveness

- [ ] Recorded affected tables/partitions and volume of inserts/updates/deletes/loads?
- [ ] Identified columns used in `WHERE`, `JOIN`, `GROUP BY`, and `ORDER BY`?
- [ ] Saved baseline query plans and runtime metrics before maintenance?
- [ ] Compared estimated rows against actual rows at the first diverging node?
- [ ] Checked for skew, NULLs, NDV, and multi-column correlations?
- [ ] Identified which table, column, index, histogram, or partition statistics need updating?
- [ ] Chosen sampling or full scan based on cost and required accuracy?
- [ ] Executed `ANALYZE`/`UPDATE STATISTICS` with the right DBMS command and scope?
- [ ] Verified update timestamp, rows sampled, and modification counters?
- [ ] Inspected actual plans post-update with both common and rare parameters?
- [ ] Measured p50/p95/p99, CPU, reads, memory, spills, and waits?
- [ ] Checked for plan regressions across other query fingerprints?
- [ ] Evaluated maintenance cost and impact on active workloads?
- [ ] Distinguished statistics maintenance from `VACUUM`, `REBUILD`/`REINDEX`, and partition maintenance?
- [ ] Established a monitoring schedule and mitigation plan if plan regressions appear?

## Conclusion

Statistics are a critical input for the optimizer to estimate cardinality and choose execution plans. Bulk loads, large deletes/updates, distribution shifts, partition maintenance, and new values can make old statistics unrepresentative. Updating `ANALYZE`/`UPDATE STATISTICS` with the right scope gives the optimizer fresher information, though it does not guarantee every query will speed up; sampling, histograms, multi-column correlations, and parameter sensitivity can still introduce estimation errors.

Start from the workload and actual plans: pinpoint the first node where estimated rows diverge sharply from actual rows, check freshness and data distribution, select appropriate statistics objects and sampling, and then remeasure plans and p95/p99 across multiple parameters. Track both maintenance benefits and costs, while keeping statistics distinct from index structural maintenance and space reclamation. A workflow built on baselines, readback verification, and post-update monitoring helps preserve plan quality as data continues to evolve.

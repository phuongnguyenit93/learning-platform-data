# Slow Queries Caused by Execution Plan Changes After Data Growth

A query can run smoothly for months and then suddenly slow down after a table grows from a few hundred thousand to tens of millions of rows. A common cause is that the optimizer chooses a different execution plan because statistics, data distribution, or cardinality estimates have shifted. The old plan may have worked well at small scale; as data grows, the same access strategy may read too many pages, pick a poor join order, use nested loops over large sets, or spill sorts and hashes to storage.

In the **DATABASE_PERFORMANCE** module, tuning must be grounded in workload measurements, execution plans, statistics, and data access mechanics. The **Troubleshooting** chapter focuses on finding the root cause of performance regressions in live environments. This lesson walks through investigating slow queries caused by execution plan changes after data growth: confirming a plan regression, comparing estimated and actual rows, checking statistics and data skew, evaluating access paths/joins/memory, testing controlled changes, and verifying under representative load.

After this lesson, you will be able to:

- Distinguish a query slowdown caused by a plan regression from one where work volume increased while the plan stayed the same.
- Collect SQL text, bind parameters, execution plans, runtime metrics, and the exact time the plan changed.
- Compare estimated rows against actual rows at each operator.
- Explain the effects of statistics, histograms, data skew, correlation, and parameter sensitivity.
- Identify changes in index scans, table scans, join order, join algorithms, sorts, hashes, and parallelism.
- Evaluate memory grants, work areas, and spills when cardinality or row width is misestimated.
- Select appropriate fixes: updating statistics, adding multi-column statistics, adjusting indexes/queries, or managing plans.
- Follow a safe investigation workflow that preserves baselines and supports rollback.
- Measure before/after results using latency, CPU, I/O, logical reads, waits, and concurrency.
- Prevent recurrence with Query Store/plan history, alerts, and data growth monitoring.

## 1. Identify the Problem: Data Growth and Sudden Query Slowdown

### 1.1. Typical Symptoms

A plan regression typically manifests through one or more of these signs:

- p95 or p99 of a query fingerprint spikes even though application code did not change.
- Multiple different plans appear for the same SQL within a time window.
- Logical reads, physical reads, or CPU usage rise abnormally.
- Intermediate row counts grow far beyond expectations.
- A query switches from an index seek/range scan to a wide scan, or conversely picks an unsuitable index.
- Join order or join algorithm changes.
- Sort/hash operations begin spilling to temporary storage.
- Some bind values run fast while others are very slow.
- Query Store, plan history, or Performance Schema shows a new plan appearing at the same time latency spiked.

Seeing a table scan does not automatically mean there is a bug. When a table is small or a predicate returns most of the data, a scan can be cheaper than millions of index lookups. Always compare actual cost and returned row counts.

### 1.2. Distinguish Three Scenarios

**Scenario A: The plan changed and the new plan is worse.**  
The SQL and inputs are similar, yet the execution plan uses different operators or join order; runtime clearly increases. This is a plan regression in the direct sense.

**Scenario B: The plan barely changed, but the amount of work grew.**  
Matching row counts grew with the data, and runtime increased proportionally. The plan may still be reasonable; review requirements, partitioning, indexes, or result limits.

**Scenario C: The plan changed, but it is not the primary cause.**  
Latency increased due to slow storage, lock waits, network, CPU contention, or concurrency; the new plan merely coincided in time. Separate elapsed time from CPU time, wait time, and fetch time.

A sound diagnosis must prove the causal link between the plan change and execution cost. Timing coincidence alone is not enough.

### 1.3. Example of Growth Impact

Suppose the `orders` table grows from 500 thousand to 80 million rows. A query fetches a tenant's orders over the last 24 hours:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND created_at >= :from_time
  AND created_at < :to_time
  AND status = 'PAID';
~~~

When the data was small, the optimizer could pick an appropriate index and read a few thousand rows. After growth:

- Some tenants have far more orders than others.
- The ratio of `PAID` rows shifts.
- New data concentrates within a specific date range.
- Statistics do not yet reflect the new distribution.
- An existing index does not cover all required columns.
- The optimizer underestimates row count and picks a nested loop with millions of lookups.

The outcome can be a sharp jump in logical reads, CPU, and elapsed time. Inspect the actual plan and step-by-step cardinality to pinpoint which cause is occurring.

### 1.4. Start with Comparable Evidence

Before changing configuration, capture:

- SQL text and query fingerprint.
- Representative bind values, including common values and extremes.
- Current plan and prior plan if available.
- Estimated rows and actual rows.
- Elapsed time, CPU time, logical reads, and physical reads.
- Wait events or wait statistics.
- Execution count and concurrency.
- Timestamps of deployments, statistics refreshes, index maintenance, or configuration changes.
- Relevant table/index sizes and data distributions.

Do not store personal data or secrets in unprotected diagnostic logs. For sensitive bind values, use anonymized samples that preserve distribution characteristics.

## 2. How Does an Execution Plan Change?

### 2.1. The Optimizer Selects Plans Based on Estimates

An optimizer generally does not execute every plan to pick the fastest one. Instead, it generates alternatives and estimates cost from:

- Expected row counts (cardinality).
- Value distributions and predicate selectivity.
- Data and index page/block counts.
- CPU and I/O costs.
- In-memory sort/hash feasibility.
- Row transfer costs between operators.
- Parallelism and resource limits.
- Bind parameters or data type metadata.

Statistics are a critical input. As tables grow or distributions shift, stale statistics can cause the optimizer to misestimate and pick an inferior plan.

### 2.2. Cardinality Is the Row Count Predicted by the Optimizer

A cardinality estimate is the number of rows the optimizer expects an operator to receive or emit. Errors in one operator can propagate to upstream operators.

For example:

~~~text
Actual rows:      2,400,000
Estimated rows:      1,200
Estimation error:    2,000x
~~~

If the optimizer thinks an input has only 1,200 rows, it may choose a nested loop with row-by-row lookups. When there are actually 2.4 million rows, repeated lookup overhead becomes enormous.

Not every cardinality error causes slowness. Check which operator is affected, where the error first appears, and which alternative plans the optimizer had available.

### 2.3. Estimated Rows vs. Actual Rows

When you have an actual execution plan, compare estimated rows against actual rows at every node. One way to express relative error is:

\[
ErrorFactor =
\frac{\max(EstimatedRows, ActualRows)}
{\max(\min(EstimatedRows, ActualRows), 1)}
\]

For example, 10,000 estimated vs. 500,000 actual yields a 50x error factor. This factor is only an indicator; for parallel plans or operators executed multiple times, make sure you understand how the engine reports actual rows (per loop vs. total).

Find the **first point of divergence** reading bottom-up. If a scan node is already severely misestimated, upstream joins may just be downstream victims. Fixing the root node is usually more effective than forcing an upstream operator.

### 2.4. Read Plans Along the Data Flow

When reading a plan, trace:

1. Row source: table scan, index scan/seek, partition scan.
2. Filters: where predicates are applied, and whether they are pushed down.
3. Joins: which join order and join algorithms are used.
4. Sorts/aggregates: whether large intermediate sets are materialized.
5. Memory: whether hashes or sorts spill.
6. Output: final row count, column count, and result size.

Watch cardinality at each boundary. A plan using an index seek can still be slow if the seek returns too many rows or repeats millions of times inside a nested loop.

### 2.5. Plan Cost Is Not Real Time

Optimizer cost is an internal unit for comparing alternatives, not milliseconds. Do not conclude that a plan with cost 10,000 is twice as slow as one with cost 5,000.

Compare runtime on identical data, bind parameters, cache state, and concurrency. Cost helps reveal how the optimizer trades off I/O and CPU; runtime metrics show what users actually experience.

## 3. Why Does Data Growth Cause Plans to Change?

### 3.1. Scale Changes and Access Path Thresholds

On a small table, a table scan may read fewer pages than index lookups. As the table grows, an index becomes advantageous if the predicate is highly selective. Yet if the predicate returns most of the table, a sequential scan can still be cheaper.

The optimizer may switch between:

- Table scan and index scan.
- Index seek/range scan and wide scan.
- Index-only/covering access and table lookup.
- Partition pruning and multi-partition scan.
- Serial and parallel plans.

This switch may be justified or harmful depending on selectivity, row width, clustering/locality, and I/O cost.

### 3.2. Statistics Falling Behind Data

Statistics may have been collected when the table was small or before a bulk load. If row counts, distinct value counts, or distributions change without updating statistics, the optimizer keeps using the stale model.

Some engines auto-update statistics based on thresholds; thresholds and behavior depend on version, statistics type, partitions, and configuration. Bulk loads, ETL, large deletes, or rapid growth can leave statistics unrepresentative even with auto-update enabled.

### 3.3. Data Skew: Uneven Distributions

Data skew occurs when a small set of values accounts for a huge share of rows. For example:

- Tenant A owns 40% of all orders.
- One status accounts for 95% of rows.
- One geographic region holds most customers.
- A campaign day has many times normal transaction volume.

Statistics store only summarized metadata; if histograms or sampling fail to capture skewed values accurately, estimates for specific values can be wrong.

A query for a small tenant may run well with an index seek; the same query for a large tenant may need a scan or hash join. A single plan may not be optimal for every bind value.

### 3.4. Correlation Across Columns

Suppose `country_code` and `region_code` are dependent. If the optimizer assumes independence between predicates, it multiplies their individual selectivities and estimates far fewer rows than actually exist.

For example:

~~~sql
SELECT *
FROM customers
WHERE country_code = 'VN'
  AND region_code = 'HCM';
~~~

If nearly all customers in `HCM` also have `country_code = VN`, the two predicates are strongly correlated. Single-column statistics may be insufficient to capture this relationship.

Depending on the engine, you can use extended/multicolumn statistics, column group statistics, or appropriate histograms. Create them on the correlated column group and verify the optimizer actually uses them.

### 3.5. Row Width Changes

Growth is not just row count. Column values can grow longer, JSON/LOB payloads can expand, or schema changes can raise average row width.

This affects:

- Pages that must be read.
- Rows per page.
- Required memory grants/work areas.
- Sort/hash sizes.
- Network transfer volume.
- Batches sent to clients.

Even if the plan stays unchanged, increased row width can slow a query down. That is why payload size and page reads must be measured alongside cardinality.

### 3.6. Index and Partition Drift Over Time

Indexes can stop fitting a changing workload. An index that once supported a selective predicate may lose usefulness as distributions shift. Index fragmentation, bloat, or low page density can also raise read costs depending on the engine.

Partitioning can restrict scan scope when predicates match the partition key. However, if predicates omit the partition key or partition pruning fails, the query may still scan many partitions. Adding more partitions does not automatically make queries faster.

### 3.7. Bind Parameter Sensitivity

Some optimizers compile plans based on bind parameters or the first sniffed/peeked value. If the first value belongs to a small tenant, the plan may be tailored for small result sets. Reusing that same plan for a large tenant can become very slow.

Depending on the engine, this is known as parameter sniffing, bind peeking, or parameter-sensitive plans. Check the plan cache and runtime grouped by bind value before drawing conclusions.

### 3.8. Plan Cache and Invalidation

Plans can change after:

- Statistics refreshes.
- Index creation, drop, or rebuild.
- Schema changes.
- Engine upgrades or compatibility level changes.
- Plan cache eviction or recompilation.
- Different bind values prompting a new plan.
- Changes to optimizer or session settings.

Tracking these events over time helps pinpoint when a plan changed. Do not clear the entire plan cache as a first diagnostic step, as that can trigger a compile storm and alter behavior across many unrelated queries.

## 4. Read Execution Plans to Find the Root Cause

### 4.1. Collect the Actual Execution Plan

An estimated plan shows what the optimizer predicts. An actual plan adds runtime row counts and execution metrics. Depending on the engine, it can include operator call counts, timing, logical reads, memory grants, spills, and waits.

When collecting an actual plan:

- Use the exact SQL and bind types from failing requests.
- Capture representative bind values, not just a favorable case.
- Do not run extremely heavy queries on production solely to fetch a plan if it risks overload.
- Prefer Query Store, monitoring tools, or existing plan capture.
- If re-running is required, choose a safe time and limits; use a read-only transaction when appropriate.
- Note cache state, since cold cache and warm cache can yield very different timings.

An actual plan captured with a different bind value may not reproduce the issue. For parameter-sensitive queries, compare across multiple value groups.

### 4.2. Locate the First Point of Divergence

Read the plan from leaf operators upward. At each node, compare:

- Estimated rows vs. actual rows.
- Execution counts (loops/executions).
- Rows per execution and total rows.
- Logical reads or buffer accesses.
- CPU and elapsed time.
- Rows discarded by filters.
- Rows passed to the next operator.

For example:

| Operator | Estimated rows | Actual rows | Notes |
|---|---:|---:|---|
| Index range scan | 2,000 | 1,800,000 | First major divergence |
| Nested loop input | 2,000 | 1,800,000 | Error propagates upward |
| Lookup table | 1 | 1 per loop | Executed millions of times |
| Final output | 1,500 | 1,620,000 | Plan underestimates total work |

In this example, the nested loop may not be the root cause. It became expensive because its actual input was 900x larger than estimated. Investigate why the index range scan underestimated before forcing a different join algorithm.

### 4.3. Do Not Confuse Actual Rows with Rows per Loop

Some engines display average actual rows per operator invocation alongside the loop count. An operator showing 1 actual row with 2 million loops actually emitted 2 million total rows.

When reading a plan, verify whether the tool reports:

- Rows per call.
- Total rows across all calls.
- Average time per call.
- Cumulative total time.
- Whether operator time includes child operator time.

Do not mechanically sum timings across all nodes, because many plans report inclusive timings or run pipelined operators concurrently.

### 4.4. Spot Unsuitable Access Paths

Signs worth investigating:

- Index seek/range scan returning most of the table.
- Index lookup/key lookup invoked millions of times.
- Table scan reading a huge table despite a selective predicate.
- Index condition not pushed down, leaving filters applied late.
- Partition pruning not happening.
- Functions or implicit conversions on columns preventing index use.
- Index ordering misaligned with predicates and `ORDER BY`.
- Index-only scan prevented by missing columns or visibility requirements.

Predicate example:

~~~sql
WHERE CAST(created_at AS DATE) = :order_day
~~~

Depending on the engine, this can hinder an index range scan on `created_at`. A half-open range is usually friendlier:

~~~sql
WHERE created_at >= :day_start
  AND created_at < :next_day_start
~~~

Verify timezone handling, precision, and date semantics so query results remain identical.

### 4.5. Identify Join Order and Join Algorithms

Nested loops generally work well when one input is small and the other supports efficient index lookups. If the outer input is actually large, lookup count scales with row count.

Hash joins generally fit large inputs when the hash table fits within the memory budget. If estimates are wrong or memory grants are low, hash joins can spill.

Merge joins can be efficient when both inputs are already sorted or can be read in matching order; if large sorts are required, include sort cost in the assessment.

No join algorithm is universally fastest. Compare cardinality, lookup counts, memory, sorts, and I/O across plans.

### 4.6. Sorts, Hashes, and Memory Spills

When a sort or hash does not fit in allocated memory, the engine may write intermediate runs or partitions to temporary storage and read them back. Spills increase I/O and latency, especially for large queries or under high concurrency.

Symptoms:

- The plan reports spills or disk-based sorts/hashes.
- Tempdb/temp tablespace usage rises.
- Physical reads/writes increase.
- Query runtime degrades under concurrency.
- Memory grants or work areas differ between the old and new plans.

Spills can stem from low row estimates, wider rows, memory grant caps, memory contention, or work-area settings. Do not raise global memory right away; first identify the operator, query, and aggregate demand under concurrency.

### 4.7. Parallelism and Distribution Overhead

As tables grow, the optimizer may switch to a parallel plan. This can reduce elapsed time while increasing total CPU, memory, and I/O. Parallel plans can also slow down due to:

- Worker imbalance caused by data skew.
- Exchange/repartition overhead.
- Workers waiting on one another.
- Resource semaphores or worker limits.
- Certain partitions or key groups being much heavier than others.

Measure both elapsed time and total CPU. A query that finishes slightly faster while consuming several times more CPU can degrade the overall workload.

## 5. Statistics: Checking Quality and Updating Properly

### 5.1. What Do Statistics Typically Contain?

Depending on the DBMS, statistics may include:

- Total row count and page/block count.
- Number of distinct values.
- Null fraction.
- Minimum/maximum values.
- Histograms or frequency distributions.
- Average column width.
- Correlation or multi-column metadata.
- Sampling metadata and last updated timestamp.

The optimizer uses these metrics to estimate selectivity and cardinality. Statistics are not a full copy of the data; they are a summary model.

### 5.2. Check Whether Statistics Are Stale

Check:

- Last updated timestamp.
- Rows modified since the last update.
- Whether auto-statistics is enabled and succeeding.
- Whether bulk loads or ETL bypass refreshes.
- Whether partition and global table statistics are in sync.
- Whether histograms capture both frequent and rare values.
- Whether the sampling rate suffices for skewed distributions.

Do not declare statistics stale based solely on age. If data changes little or distributions remain stable, older statistics may still be accurate. Conversely, a small load introducing a very frequent value can shift distributions substantially.

### 5.3. Controlled Statistics Updates

Workflow:

1. Save the baseline plan and runtime metrics.
2. Identify the tables/columns with bad estimates.
3. Inspect current statistics and data modification volume.
4. Update statistics for the relevant objects using the engine's mechanism.
5. Let the optimizer generate a new plan or recompile affected queries.
6. Re-run with the same bind parameters and representative workload.
7. Compare plan, logical reads, CPU, elapsed time, spills, and concurrency.
8. Keep or roll back based on observed results.

Refreshing statistics can alter plans for many other queries sharing the same table. Assess the blast radius, especially on heavily shared tables.

### 5.4. Histograms and Sampling

Histograms describe uneven distributions. If a histogram is too coarse or sampling misses an important rare value, estimates can be off.

Increasing sample size or histogram buckets can improve estimates in some cases, at the cost of longer collection times and larger metadata. Check DBMS support and actual query workloads rather than maxing out settings on every column.

### 5.5. Multicolumn/Extended Statistics

When predicates on multiple columns are correlated, single-column statistics may fall short. A multi-column statistics object helps the optimizer model column dependencies or distinct combinations.

For example, a query filtering on `tenant_id`, `status`, and `region_id`. If `status` distribution varies by tenant, independent single-column estimates can be wrong. Identify correlated column groups and create extended statistics as supported by your engine.

Do not create statistics groups for every possible column combination. Base them on high-frequency queries with proven cardinality errors.

### 5.6. Partition Statistics

For partitioned tables, some engines maintain both partition-level and global statistics. A new partition may hold data very different from older partitions. Global statistics can mask per-partition skew; local statistics may be insufficient for multi-partition queries.

Check partition pruning, local/global statistics, incremental statistics, and optimizer behavior on your exact engine version. After attaching or loading a partition, verify statistics are updated or inherited as expected.

## 6. Parameter Sensitivity and Multiple Data Segments

### 6.1. Why Can One SQL Statement Need Multiple Plans?

A query filtering by tenant may return 10 rows for a small tenant and 10 million rows for a large tenant. A plan using nested loops and index lookups can be great for the small tenant yet terrible for the large one. A hash join or scan plan may fit the large tenant while wasting work for the small one.

If the engine reuses one plan across all bind values, performance can become erratic even when overall statistics are fairly accurate.

### 6.2. Sample Bind Values Deliberately

Group bind values by actual selectivity or distribution:

- Rare group: returns very few rows.
- Medium group: returns typical row counts.
- Common group: returns many rows.
- Boundary values: peak days, largest tenants, dominant statuses.

For each group, record the plan, estimated/actual rows, CPU, logical reads, elapsed time, and p95/p99. Do not test only the first bind value or an average case.

### 6.3. Approaches to Parameter Sensitivity

Depending on the engine, consider:

- Allowing the optimizer to maintain multiple plans tailored to parameter groups.
- Using parameter-sensitive plan optimization or adaptive cursor sharing where supported.
- Splitting query paths for data segments with sharply different selectivity.
- Selective recompilation when compile cost is lower than the penalty of a bad plan.
- Optimizing for an average value only when the workload truly fits that profile.
- Using hints or plan guides as a controlled, time-bounded measure with a baseline.

Do not mechanically mask bind values using local variables. Hiding values from the optimizer can worsen estimates and yield a mediocre plan that suits nobody.

### 6.4. Split Query Paths by Workload

If two parameter groups have vastly different profiles, you can separate them into two queries or procedure paths with identical semantics:

- Query A for small tenants, allowing index seeks and nested loops.
- Query B for large tenants, favoring scans/parallelism/hash joins.

The routing rule should be stable and grounded in measured data or statistics. Avoid hard-coding a static row threshold with no mechanism to adjust as data evolves.

### 6.5. Bind Types and Implicit Conversions

Bind parameter types must match column types. If a column is `bigint` but the application binds a string, or if charsets/collations differ, the DBMS may perform an implicit conversion on the column or alter its estimates.

Check:

- Bind types in the driver.
- Decimal precision and scale.
- String length and charset.
- Timestamp timezone and precision.
- Collation and case sensitivity.
- Whether the plan shows `CONVERT`/`CAST` on the column.

Matching bind types lets predicates use indexes and gives the optimizer accurate inputs.

## 7. DBMS-Specific Signals and Observability Tools

View names, syntax, and behavior vary across versions. Always check the documentation for your running engine version and verify permissions.

### 7.1. PostgreSQL

Areas to inspect:

- `EXPLAIN (ANALYZE, BUFFERS)` to compare estimated rows, actual rows, loops, and buffer activity.
- `pg_stat_statements` to find queries with rising total time, mean time, or calls.
- `pg_stats` to inspect `n_distinct`, `most_common_vals`, `histogram_bounds`, and `correlation`.
- Statistics target for skewed columns.
- Extended statistics for `dependencies`, `ndistinct`, or multivariate `mcv` when predicates are correlated.
- Whether `autoanalyze` runs after bulk loads and rapid growth.
- Generic vs. custom plans when prepared statements show parameter sensitivity.

Example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at < TIMESTAMP '2026-11-02 00:00:00'
  AND status = 'PAID';
~~~

`EXPLAIN ANALYZE` executes the query. For write queries or heavy queries, weigh the impact and use a transaction rollback or suitable test environment. `BUFFERS` exposes buffer hits/reads; actual time and rows validate estimates.

You can update statistics selectively using `ANALYZE` on a table or column. Before raising a statistics target, pinpoint the columns and queries with bad estimates; higher targets increase collection and storage overhead.

### 7.2. SQL Server

Areas to inspect:

- Actual execution plans with actual rows, estimated rows, executions, and warnings.
- Query Store for plan history, runtime statistics, and regression timestamps.
- `sys.dm_exec_query_stats`, `sys.dm_exec_query_plan`, and related DMVs for runtime/cached metrics.
- Statistics properties: last updated, rows sampled, and modification counter.
- Histograms via `DBCC SHOW_STATISTICS`.
- Auto-update statistics, async updates, and threshold behavior by compatibility level/version.
- Parameter sniffing and Parameter Sensitive Plan optimization on supported versions.
- Memory grants, spill warnings, tempdb usage, and wait statistics.

Query Store helps pinpoint which plan started slowing down and compare runtimes over time. Plan forcing can be a temporary mitigation if an older good plan still fits, but monitor closely because continued growth can make that old plan suboptimal.

Update statistics with `UPDATE STATISTICS` or `sp_updatestats` at an appropriate scope. Avoid unplanned database-wide updates that can trigger widespread recompiles and alter plans for other workloads.

### 7.3. MySQL

Areas to inspect:

- `EXPLAIN FORMAT=JSON` or `EXPLAIN ANALYZE` on supported versions.
- Estimated rows, actual rows, `filtered`, and chosen `key`.
- Performance Schema and `sys` schema to locate high-latency or high-call digests.
- `ANALYZE TABLE` and histograms where appropriate.
- InnoDB table/index statistics, persistent statistics, and sampling settings.
- Optimizer trace when needed to see why an access path was rejected.
- Index cardinality and actual data distribution.

`EXPLAIN ANALYZE` executes the analyzed statement to measure actual timings; check version support and impact. `ANALYZE TABLE` refreshes statistics, which can change plans for multiple queries. Run it at an appropriate time and compare before/after.

### 7.4. Oracle Database

Areas to inspect:

- Actual plans and row-source statistics via `DBMS_XPLAN.DISPLAY_CURSOR` with `ALLSTATS LAST` when statistics are collected.
- `V$SQL` and AWR/ASH (if licensed) for plan hash values, executions, elapsed time, buffer gets, and wait profiles.
- `DBA_TAB_STATISTICS`/`DBA_TAB_COL_STATISTICS` and histograms.
- Pending statistics to test before publishing where supported.
- Column group statistics for correlated predicates.
- Bind peeking, adaptive cursor sharing, and child cursors.
- SQL Plan Management/baselines for controlled plan governance.

Do not assume every environment has licensing or permissions for AWR/ASH. Use licensed tools and authorized access. `DBMS_XPLAN` needs proper row-source statistics; an estimated plan alone cannot replace runtime metrics.

### 7.5. Quick Tool Comparison

| Goal | PostgreSQL | SQL Server | MySQL | Oracle |
|---|---|---|---|---|
| Actual plan | EXPLAIN ANALYZE | Actual execution plan | EXPLAIN ANALYZE if supported | DISPLAY_CURSOR with row-source stats |
| Query history | pg_stat_statements | Query Store/DMV | Performance Schema | V$SQL, AWR/ASH if permitted/licensed |
| Statistics | pg_stats, ANALYZE | Statistics/UPDATE STATISTICS | Persistent stats, ANALYZE TABLE | Dictionary statistics, DBMS_STATS |
| Correlation | Extended statistics | Multi-column statistics | Histogram/cost model by version | Column group statistics |
| Plan control | Plan management via extension/process | Query Store forcing/guide | Hints by version | SQL Plan Management |

## 8. Fixes Mapped to Root Causes

### 8.1. Stale or Unrepresentative Statistics

When actual rows diverge sharply and data has changed:

1. Identify the first table/column causing the misestimate.
2. Check statistics age, sampling, and modification counts.
3. Run targeted statistics updates.
4. For skew, inspect histograms and statistics targets.
5. For correlation, consider extended/multicolumn statistics.
6. Re-run the query with the same bind values and re-measure.
7. Monitor other queries sharing those statistics.

Do not blindly refresh statistics every time a query is slow. If estimates already match actual rows closely, the issue likely lies in access paths, I/O, locks, or memory pressure.

### 8.2. Index No Longer Fits

Data growth can render an older index ineffective for predicates and ordering. Review:

- Placing equality predicate columns before range/order columns per engine rules.
- Selectivity and data distribution.
- Whether `INCLUDE`/covering columns are warranted.
- Whether table lookups repeat excessively.
- Whether indexes are redundant or impose excessive write overhead.
- Whether the partition key enables pruning.

Example composite index to evaluate:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at);
~~~

This is an analytical example, not an automatic recommendation to create the index immediately. Evaluate read/write workload, index size, selectivity, column order, and execution plans. New indexes add storage, write amplification, and maintenance cost.

### 8.3. Query Predicates Preventing Index Usage

Avoid wrapping indexed columns in functions unless the engine can use a matching expression index:

~~~sql
-- May restrict range access on created_at
WHERE DATE(created_at) = :day
~~~

Rewrite as:

~~~sql
WHERE created_at >= :day_start
  AND created_at < :next_day_start
~~~

If business logic requires an expression, consider a generated/computed column or expression index where supported. Verify NULL semantics, timezones, collations, and precision.

### 8.4. Unsuitable Join Algorithm

If a nested loop is expensive due to a large outer input, fix the cardinality estimate first. Then evaluate:

- Are the index lookups truly necessary?
- Is a hash join suitable and backed by sufficient memory?
- Does another join order shrink intermediate row counts?
- Can filtering happen earlier while preserving semantics?
- Do multi-column statistics improve the estimate?

Forcing a join hint can help in a proven case, but easily becomes technical debt as data keeps growing.

### 8.5. Spills and Memory Grants

If spills appear after data growth:

- Check estimates and row width.
- Identify the spilling operator and spilled bytes.
- Check query concurrency and memory grant queues.
- Check whether early filtering or projection can shrink sort/hash inputs.
- Evaluate memory/work-area configuration at query or workload scope.
- Measure total memory demand under concurrent execution.

Raising memory grants for one query can starve others. Prioritize fixing estimates and reducing intermediate rows before increasing global limits.

### 8.6. Partition Pruning and Query Scope

On very large tables, partitioning by time or tenant can narrow scanned data if predicates match the partition key. Verify in the plan that only required partitions are accessed. Wrapping the partition key in a function or type cast can disable pruning.

Partitioning does not replace indexes and does not speed up every query. It increases operational complexity, index maintenance, statistics overhead, and data lifecycle work. Adopt it only when workload and retention genuinely benefit.

## 9. Plan Baselines, Forcing, and Mitigations

### 9.1. When Should You Pin a Known-Good Plan?

If production is severely impacted and an older plan is proven good on a similar workload, restoring that plan can mitigate impact while investigation continues.

Mechanisms vary by engine:

- SQL Server Query Store can force a recorded plan.
- Oracle SQL Plan Management can use SQL plan baselines.
- Core PostgreSQL lacks an equivalent general plan-forcing feature; fixes usually involve statistics/queries/indexes or carefully vetted extensions/tools.
- MySQL offers optimizer hints and version-dependent plan controls; verify support and impact.

Plan forcing is a containment control, not a root-cause fix. An older plan may degrade as data continues to grow, bind values shift, or indexes change.

### 9.2. Rules for Forcing a Plan

Before forcing:

1. Have the prior plan and runtime evidence proving it performed well.
2. Compare that plan across key bind value groups.
3. Verify required indexes and statistics still exist.
4. Measure CPU, reads, elapsed time, memory, and waits under representative concurrency.
5. Assign an owner, review deadline, and removal criteria.
6. Document how to roll back if forcing causes side effects.

Keep monitoring after forcing. If the optimizer cannot apply the forced plan or forcing causes errors, be ready to revert immediately.

### 9.3. Do Not Flush the Plan Cache Wholesale

Clearing the entire plan cache forces every query to recompile, spiking CPU and risking a compile storm. It also destroys evidence of prior plans.

If recompilation is needed, target the specific query or object using engine tools, save plan history first, and act in an appropriate window. Remember that statistics updates or schema changes can trigger recompiles on their own; understand that impact before deploying.

### 9.4. Plan Management Needs History

Record:

- Query fingerprint.
- Plan identifier/hash.
- First-seen and last-seen timestamps.
- Runtime metrics per plan.
- Bind value group or selectivity class.
- Statistics version/timestamp.
- Index/schema version.
- Engine version and optimizer settings.
- Actions taken and observed outcomes.

This history separates regressions caused by data growth from those caused by deployments, statistics refreshes, or configuration changes.

## 10. A Controlled Investigation Workflow

Use the following workflow for a query that slowed down after data growth.

### Step 1: Confirm Scope and Impact

- Which query is slow: fingerprint, endpoint, or job?
- When did it start?
- How much did p50, p95, and p99 change?
- Does it affect one tenant, one bind value, or all requests?
- What are current execution frequency and concurrency?
- Are other queries on the same table affected?

### Step 2: Collect Baseline and Plan History

- Save SQL text, bind types, and bind value groups.
- Capture the current plan and any prior good plan.
- Record actual rows, estimated rows, loops, and operator warnings.
- Record elapsed time, CPU, reads, writes, waits, memory, and spills.
- Note timestamps of deployments, DDL, statistics refreshes, and engine upgrades.

### Step 3: Find the First Point of Divergence

- Read the plan from leaves to root.
- Locate the first node with a large estimated/actual row mismatch.
- Check for skew, correlation, or row width growth.
- Inspect operator loop counts and total actual rows.
- Identify which join or access path is affected.

### Step 4: Inspect Statistics and Data

- Have row counts and distinct value counts changed?
- Are statistics stale or sampled unrepresentatively?
- Do histograms capture common values?
- Are multi-column predicates correlated?
- Do new partitions have proper statistics?
- Do bind values have widely varying selectivity?

### Step 5: Check Resources and Waits

- Did CPU time rise, or did elapsed time rise due to waits?
- Do physical reads or logical reads dominate?
- Is there lock/blocking or latch contention?
- Are sorts/hashes spilling?
- Are memory grant queues or temp storage bottlenecked?
- Does network/fetch time account for most of the duration?

### Step 6: Form Falsifiable Hypotheses

For example:

- Stale statistics caused a 100x underestimate.
- A large tenant made the nested loop plan unsuitable.
- A predicate function prevented an index range scan.
- Hash join spilled due to wider rows and low memory grant.
- Lock waits rose because the query ran longer, not directly from plan shape.

Every hypothesis must specify the metric or plan evidence that confirms or refutes it.

### Step 7: Test One Small Change

Choose a change matching the identified cause: targeted statistics refresh, extended statistics, index tuning, predicate rewrite, split query paths, or temporary plan control.

Do not change statistics, indexes, SQL, and memory settings simultaneously unless necessary. Changing multiple variables at once prevents identifying what improved or regressed performance.

### Step 8: Re-Measure Under the Same Conditions

Run the same query, bind groups, and concurrency. Compare:

- Plan shape.
- Estimated/actual rows.
- Elapsed and CPU time.
- Logical/physical reads.
- Temp spills and memory.
- Waits.
- Overall workload throughput and p95/p99.

Do not rely on a single warm-cache run. Understand both cold and warm cache behavior as well as competing query load.

### Step 9: Roll Out Narrowly

Use a canary, tenant subset, or controlled window if the system allows. Monitor both the target query and other queries sharing the same table, indexes, and statistics. Keep clear rollback procedures for DDL, configuration, and plan forcing.

### Step 10: Document Root Cause and Prevention

Update runbooks, fingerprint alerts, plan history, statistics maintenance, and capacity models. Track daily row growth, data skew, and query latency to catch the next regression early.

## 11. Case Study: Order Query Slowdown After Table Growth

### 11.1. Phenomenon

A reporting service filters orders by tenant, status, and date range. When `orders` had 4 million rows, query p95 was around 180 ms. Nine months later, the table grew to 90 million rows; p95 climbed to 8.4 seconds and DBMS CPU spiked during reporting hours.

Query:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC;
~~~

### 11.2. Collected Evidence

Plan history showed the old plan used an index range scan on tenant/status/time to fetch matching rows. After a bulk load, statistics refreshed and the new plan chose a nested loop with repeated lookups. For large tenants, actual rows at the input node exceeded estimates by more than 300x.

Further findings:

- Large tenants accounted for a rapidly growing share of orders.
- Status distribution varied heavily by tenant.
- Single-column statistics failed to capture tenant/status correlation.
- Table lookups executed millions of times.
- Logical reads and CPU surged; physical I/O was only a fraction.
- Small tenants still ran fast under the new plan.

This evidence showed that a plan chosen for an average distribution did not fit large tenants.

### 11.3. Hypotheses Tested

1. Refresh statistics with an appropriate sample/target for skewed columns.
2. Create multi-column statistics on `tenant_id` and `status` where supported.
3. Evaluate a composite index on `(tenant_id, status, created_at)` and covering output columns.
4. Inspect plans separately for small, medium, and large tenants.
5. Compare nested loop against hash/scan plans at high row counts.
6. Evaluate sort and memory impact of `ORDER BY created_at DESC`.

### 11.4. Illustrative Results

| Metric | Before tuning | After testing |
|---|---:|---:|
| Large tenant p95 | 8,400 ms | 620 ms |
| CPU time/query | 5,900 ms | 410 ms |
| Logical reads/query | 1,850,000 | 92,000 |
| Cardinality error at first node | 300x | 1.8x |
| Spills | Present on some runs | None observed in test workload |
| Small tenant p95 | 150 ms | 165 ms |

These illustrative numbers show strong gains for large tenants, while small tenants became slightly slower due to the trade-off of the new plan/index. Define SLOs per tenant tier and consider multiple plans or split query paths if selectivity varies widely.

### 11.5. Acceptance Criteria

- Identical results returned across all bind value groups.
- No dropped or duplicated rows.
- Large tenant p95/p99 meets target.
- Small tenants remain within SLO.
- Overall CPU and logical reads decrease.
- Write overhead and index size stay within budget.
- Other queries on `orders` show no regressions.
- Rollback plan and post-deploy monitoring are in place.

## 12. Common Mistakes

**Looking only at the final operator.**  
The initial cardinality error usually occurs at a leaf or filter node; upstream joins are merely downstream effects.

**Assuming table scans are always bad.**  
A scan can be optimal when predicates match many rows or the table is small.

**Refreshing all statistics immediately.**  
This can flip plans for many queries and cause compile/recompile overhead.

**Forcing join hints before fixing estimates.**  
Hints can mask the root cause and break as data grows further.

**Testing only one bind value.**  
Small tenants and large tenants may require different plans.

**Clearing the entire plan cache.**  
This can trigger a compile storm and destroy old plan evidence.

**Increasing global memory upon seeing spills.**  
This can worsen memory contention across concurrent queries.

**Adding an index for one query without checking writes.**  
New indexes increase storage, write amplification, and maintenance, potentially slowing inserts and updates.

**Comparing runtimes under different conditions.**  
Differing cache states, bind values, concurrency, and data invalidate comparisons.

**Blaming a plan regression purely because latency rose.**  
Lock waits, storage, network, or application delays may be the true cause.

**Forcing an old plan indefinitely.**  
A previously good plan can become ineffective as data distributions keep shifting.

## 13. Prevent Regressions as Data Keeps Growing

### 13.1. Track Growth and Distribution

Do not track total row count alone. Also track:

- Rows per tenant, status, and time window.
- Distinct values and shares of dominant values.
- Row width and payload size.
- Partition counts and rows per partition.
- Index size, bloat/fragmentation, and page density.
- Insert/update/delete rates.
- Queries exhibiting large cardinality estimation errors.

Segmented metrics help spot skew before it flips plans.

### 13.2. Monitor Plans and Runtime by Query Fingerprint

Alert when:

- p95/p99 exceeds baseline.
- Logical reads or CPU/query spike.
- Plan identifier changes alongside a runtime regression.
- Estimated/actual row divergence crosses a threshold.
- Spills or temp usage increase.
- A specific bind value group shows abnormal latency.

A plan change is not always a fault. Combine plan-change alerts with runtime regression checks to avoid noise.

### 13.3. Tailor Statistics Maintenance to Data Characteristics

- Identify fast-growing or heavily skewed tables.
- Run analyze/update statistics after large bulk loads when needed.
- Verify incremental/partition statistics.
- Choose histograms or sampling rates for influential columns.
- Use extended statistics for correlated predicates.
- Monitor auto-statistics jobs and failures.
- Validate plans on critical queries after refreshes.

### 13.4. Capacity and Query Design

- Enforce time-range and row limits on reports.
- Use keyset/pagination when full data retrieval is unnecessary.
- Design indexes around actual predicates and sort orders.
- Consider partitioning aligned with retention and access patterns.
- Offload heavy analytical queries to replicas or dedicated workload groups if architecture allows.
- Separate workloads with sharply differing selectivity.
- Benchmark using data volumes and skew close to production.

### 13.5. Runbooks and Rollback

Every critical query should have:

- Query fingerprint and owner.
- SLO and baseline.
- Instructions to capture an actual plan.
- Bind groups to test.
- Related statistics and indexes.
- Plan history and rollback steps.
- Post-change metrics to watch.
- Criteria for removing temporary plan forcing or hints.

## 14. Conclusion

Data growth changes row counts, value distributions, row widths, page counts, and predicate selectivity. The optimizer relies on statistics and cardinality estimates to pick access paths, join orders, memory, and parallelism. When the estimation model no longer matches real data, plans can flip to costlier strategies—or a new plan may work for one bind group while hurting another.

Base every investigation on evidence: plan history, actual rows, estimated rows, loops, reads, CPU, waits, and bind values. Locate the first point of divergence, inspect statistics/skew/correlation, and pinpoint access path, join, spill, or parameter sensitivity issues. Test one controlled change, re-measure on the same workload, and keep it only when both the target query and the overall system improve.

No single hint, index, or statistics setting guarantees an optimal plan forever as data evolves. Tracking plans and runtime by query fingerprint, managing statistics after bulk loads, testing across bind groups, and maintaining rollback paths shorten both detection and recovery times when regressions occur.

## Self-Check Questions

1. How do you distinguish a plan regression from a case where the plan stayed the same while processed rows increased?
2. Why can a cardinality misestimate at a low-level node make upstream joins very expensive?
3. What must you understand about loops and actual rows when reading an execution plan?
4. How do data skew and column correlation affect the optimizer?
5. Why can the same SQL statement require different plans for a small tenant versus a large tenant?
6. Which queries beyond the one under investigation can be affected by a statistics refresh?
7. When can a table scan outperform an index seek?
8. Why can a nested loop with a large outer input trigger millions of lookups?
9. What can cause sort/hash spills besides low memory configuration?
10. Which tools track plan history in PostgreSQL, SQL Server, MySQL, and Oracle?
11. When is plan forcing a reasonable mitigation, and what removal criteria are needed?
12. Why should you avoid flushing the entire plan cache as a first diagnostic step?
13. Design a benchmark covering small, medium, and large tenants over the same time window.
14. Which metrics must you monitor to prove a change lowered DBMS load without regressing other workloads?
15. Write a runbook for a query p95 spike following a bulk load and statistics refresh.

When a query slows down after data growth, trace the questions: where did the plan change, how many rows did the optimizer expect, how many rows actually exist, which distribution shifted, and which operator is paying the price for that mismatch. Evidence at each step points to the right fix and prevents turning a single-query incident into a system-wide regression.

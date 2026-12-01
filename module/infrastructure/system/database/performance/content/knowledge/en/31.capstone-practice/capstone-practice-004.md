# Handling Misestimates Caused by Skewed Data or Stale Statistics

The optimizer chooses data access paths and execution order based on intermediate row count estimates. When estimates are wrong, a plan might choose a Nested Loop for a massive dataset, allocate too little memory to a Hash Join, sort far more rows than expected, or probe an index repeatedly. Queries can then slow down abruptly even though the SQL has not changed.

Two common causes are **stale statistics** and **data skew**. Stale statistics describe an outdated data state after many inserts, updates, deletes, or batch loads. Data skew occurs when a few values account for a large share while many other values are rare; an overly coarse histogram or statistics missing heavy hitters can cause the optimizer to misjudge selectivity. Additionally, column correlation and parameter sensitivity can cause misestimates even when single-column statistics are fresh.

In database performance optimization, you need to pinpoint the first operator with a divergence between estimated rows and actual rows, determine why statistics do not accurately describe the data, and then choose how to update or extend statistics, adjust the query, or address the plan based on evidence. This lesson presents the capstone workflow from detection, diagnosis, and remediation to benchmarking and correctness verification across PostgreSQL, MySQL, SQL Server, and Oracle.

## 1. How Do Cardinality Estimates Affect Execution Plans?

Cardinality is the number of rows returned by an operation or query expression. The optimizer estimates cardinality at each step to calculate the cost of execution alternatives.

Example:

~~~sql
SELECT order_id, customer_id, total_amount
FROM orders
WHERE status = 'PENDING'
  AND region_id = 7;
~~~

The optimizer needs to estimate:

- How many rows exist in the `orders` table.
- How many rows satisfy `status = 'PENDING'`.
- How many rows satisfy `region_id = 7`.
- How many rows remain when both conditions combine.
- Which index can be used and how many pages must be read.
- If the query continues into a JOIN, how many rows are on the inner and outer sides.

These estimates affect:

- Index seek/scan versus table scan.
- JOIN order.
- Nested Loop, Hash Join, or Merge Join.
- Sort or Aggregate strategy.
- Memory grants or work areas.
- Parallelism and worker count.
- Likelihood of spilling to temporary storage.

Errors in an early step can propagate through multiple operators. Therefore, when reading a plan, look for **the first operator with a large discrepancy between estimated rows and actual rows**, rather than looking only at the slowest final operator.

## 2. Identifying Cardinality Misestimation

In an execution plan, compare the rows the optimizer expected against actual rows. Pay attention to each tool's definitions: some plans display average rows per execution, some display total rows, and an operator may execute multiple times.

### 2.1. Ratio-based error

A simple quantitative measure:

\[
Q\text{-error}=\max\left(\frac{Actual}{Estimated},\frac{Estimated}{Actual}\right)
\]

If estimated is 100 and actual is 10,000, Q-error is 100. If estimated is 10,000 and actual is 100, Q-error is also 100. Cases where estimated or actual is 0 require a separate convention to avoid division by zero; in such cases, record the absolute discrepancy and note that the optimizer predicted zero rows when rows actually existed.

A large Q-error does not automatically prove a query is slow. Combine it with:

- Number of times the operator is invoked.
- CPU time and elapsed time.
- Logical/physical reads.
- Memory grant and spills.
- Join strategy and JOIN order.
- Wait events and wait duration.

A misestimate on an inexpensive operator may have negligible impact. A misestimate on the input to a Nested Loop repeated millions of times can escalate cost dramatically.

### 2.2. Estimated rows and actual rows require the same context

When reading a plan:

1. Identify the operator and predicate.
2. Record estimated rows.
3. Record actual rows.
4. Record how many times the operator executed.
5. Compare input rows and output rows.
6. Identify which operator the divergence starts at.

For operators executing multiple times, do not arbitrarily multiply or divide row counts. Read the plan annotations for your specific DBMS to know whether displayed values are per-execution or cumulative.

### 2.3. Signs a plan is affected

- A Nested Loop performs inner index lookups very many times.
- A Hash Join or Hash Aggregate spills to disk due to a low memory estimate.
- A Sort must process far more rows than expected.
- The optimizer chooses a large scan even though the predicate is usually very selective.
- The optimizer chooses an index lookup for a value that actually returns most of the table.
- Join order produces an enormous intermediate result set.
- Parallel workers receive uneven workloads due to skew.
- Runtime varies wildly across parameter values despite identical SQL.

## 3. What Information Do Optimizer Statistics Contain?

Statistics describe data so the optimizer can estimate selectivity and cardinality. Depending on the DBMS, statistics may include:

- Row counts and page/block counts.
- Number of distinct values (NDV).
- Number of NULL values.
- Minimum/maximum values.
- Histograms or bucket distributions.
- Most common values (MCVs) and frequencies.
- Density or average frequency.
- Correlation/ordering information.
- Extended statistics for column groups or expressions.
- Partition-level and table-level statistics.

Statistics are not a full copy of the data. They are an approximate model, often built from sampling, with limits on bucket counts or stored values.

### 3.1. NDV and selectivity

If a table has 10 million rows and the `status` column has 4 values, NDV is 4. A naive uniform estimate might assume each value accounts for about 25%.

Yet actual data might be:

| Status | Share |
|---|---:|
| COMPLETED | 78% |
| PENDING | 2% |
| CANCELLED | 15% |
| REFUNDED | 5% |

The predicate `status = 'PENDING'` returns only around 2%, while a uniform assumption predicts 25%. An error over 12x can cause the optimizer to choose an inappropriate plan.

### 3.2. Histograms and heavy hitters

Histograms divide the value domain into buckets to describe distribution. MCVs separately record the most frequently occurring values. If a few values make up most of the data, MCV information helps the optimizer estimate more accurately.

Histograms have resolution limits. If a distribution is heavily skewed or has many rare values, a coarse histogram may fail to capture key features. Sampling can also miss rare values or misestimate small groups.

### 3.3. Statistics do not automatically reflect all correlations

Separate statistics for `region_id` and `status` do not necessarily capture the relationship between the two columns. If `PENDING` is concentrated in a few regions, the selectivity of the combined conditions does not equal the product of their individual probabilities.

This is why a table with fresh statistics can still suffer cardinality misestimates.

## 4. Distinguishing Four Common Causes

A bad estimate can stem from several causes. Before running `ANALYZE` or altering plans, classify your hypotheses.

| Cause | Symptoms | Verification Check |
|---|---|---|
| Stale statistics | Row counts or distributions changed heavily since last stats update | Compare stats timestamp, modification count, and current data |
| Skew/heavy hitters | A few values occur far more often than the rest | Histograms, MCVs, top-N frequencies, and predicates on hot/rare values |
| Column correlation | Individual predicate estimates look plausible, but combined estimate is wrong | Cross-tabs, conditional frequencies, extended statistics |
| Parameter sensitivity | Same SQL, but plan or runtime varies by parameter | Run the same plan with common, rare, and boundary values |

Multiple causes can coexist. For instance, statistics may be both stale and lack histogram detail for skew, while parameter sniffing reuses a plan optimized for a rare value on a hot value.

## 5. Cause 1: Stale Statistics

Statistics lose representativeness when data changes significantly:

- Bulk inserts or ETL loading large volumes of rows.
- Batch deletes or retention purges.
- Updates altering filter column distributions.
- Onboarding a large tenant or campaign driving new traffic.
- Rapid growth of a new partition.
- Backfilling historical data.
- Status distributions shifting over the business lifecycle.

A table doubling in row count while statistics still reflect the old size can mislead the optimizer. Even when total row count barely changes, shifting proportions of `status` or `region` can break predicate estimates.

### 5.1. Checking update timestamps

Inspect:

- Last analyze/update time.
- Row counts or modification counters since the last update.
- Whether auto-statistics is enabled and running successfully.
- Whether statistics are locked, marked stale, or skipped from collection.
- Whether the table/partition was loaded outside normal pipelines.

Do not use statistics age as the sole criterion. A rarely modified table may remain accurate with old statistics; a table undergoing rapid churn over a few minutes may need prompt updates.

### 5.2. Modification thresholds

Some DBMSs auto-update statistics when modification counts cross a threshold. Thresholds and algorithms vary by version, table size, configuration, and statistics type. Never assume every DBMS uses the same percentage.

On large tables, a massive absolute number of changes may still be a small percentage. Conversely, a small change in a heavily skewed column can alter estimates for critical predicates significantly.

### 5.3. Remediation

- Update statistics on the relevant tables/columns.
- Verify auto-statistics and maintenance schedules.
- Consider appropriate statistics sampling.
- Update partition/global statistics according to DBMS behavior.
- Rerun query plans and compare estimated vs. actual rows.
- Monitor for plan regressions and impact on other workloads.

Do not blindly refresh all statistics on production during peak hours. Stats collection consumes CPU/I/O, can acquire metadata locks, or change plans for many queries at once.

## 6. Cause 2: Skewed Data and Heavy Hitters

Data skew occurs when values are unevenly distributed. A `tenant_id` column might have thousands of small tenants and one giant tenant holding 40% of rows. A `status` column might have `PENDING` at only 1%, spiking sharply during peak hours.

### 6.1. Why skew makes estimation hard for the optimizer

The optimizer must predict row counts for a predicate before execution. If statistics only store NDV and assume uniformity, hot values are underestimated and rare values may be overestimated.

Example:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = 42;
~~~

If tenant 42 accounts for 35% of the table, an index lookup may touch huge numbers of pages. A sequential scan or alternative strategy might be cheaper. Yet for a small tenant representing 0.001%, an index seek is effective.

The exact same SQL structure may need different plans depending on the parameter value.

### 6.2. Measuring actual distribution

~~~sql
SELECT tenant_id, COUNT(*) AS row_count
FROM orders
GROUP BY tenant_id
ORDER BY row_count DESC
FETCH FIRST 20 ROWS ONLY;
~~~

Adjust the row-limiting syntax to match your DBMS. Also calculate the top tenants' share of total rows, NDV, and percentiles of rows per tenant.

For the `status` column:

~~~sql
SELECT status, COUNT(*) AS row_count
FROM orders
GROUP BY status
ORDER BY row_count DESC;
~~~

If the table is very large, use DBMS statistics or controlled sampling to avoid unnecessary full scans.

### 6.3. Remediating skew

- Increase histogram or MCV granularity if supported by the DBMS.
- Create dedicated statistics for critical predicates.
- Use filtered/partial statistics or indexes tailored to data subsets if supported.
- Isolate workloads by tenant or hot values if architecture permits.
- Use appropriate queries/plans for different value groups when parameter sensitivity is proven.
- Refresh stats after major distribution shifts.

Do not create indexes for every hot value. Indexes increase write overhead and storage, while a value representing 35% of the table may still call for a scan.

## 7. Cause 3: Correlation Between Columns

Suppose the `orders` table has two columns:

- `region_id`.
- `currency_code`.

In real data, each region typically uses one or two primary currencies. The two columns are correlated. If the optimizer assumes independence, combined predicate estimates can be wrong.

Example:

~~~sql
SELECT COUNT(*)
FROM orders
WHERE region_id = 3
  AND currency_code = 'VND';
~~~

If `region_id = 3` almost always uses `'VND'`, the number of rows matching both conditions is close to the row count of region 3. An independence assumption multiplies region selectivity by VND selectivity and underestimates reality.

### 7.1. Distinguishing single-column skew from correlation

- If the estimate is already wrong for `region_id = 3` alone, inspect skew or stale stats on region.
- If individual estimates for region and currency are reasonable but the combined estimate is off, inspect correlation.
- If estimates vary by bind value despite identical predicates, inspect parameter sensitivity.

### 7.2. Extended/multicolumn statistics

Some DBMSs support statistics on column groups, dependencies, or multicolumn distributions. These statistics help the optimizer understand relationships across predicates.

PostgreSQL example:

~~~sql
CREATE STATISTICS orders_region_currency_stats
    (dependencies, mcv)
ON region_id, currency_code
FROM orders;

ANALYZE orders;
~~~

`dependencies` captures certain functional dependencies between columns; `mcv` records common value combinations. Depending on version, supported statistics types and query shapes have limits. Not every JOIN or expression automatically benefits from extended statistics.

SQL Server supports multi-column statistics, though the histogram is built primarily on the first column of the statistics object; density information assists some combined estimates. Column order must be chosen carefully and estimates verified in the actual plan.

Oracle supports column group statistics via `DBMS_STATS.CREATE_EXTENDED_STATS` for correlated columns. After creating them, gather statistics and confirm the optimizer uses them.

MySQL provides single-column histograms and version-specific statistics mechanisms; do not assume it offers the exact same semantics as PostgreSQL or Oracle extended statistics. If combined estimates remain inaccurate, consider query rewrites, schema/index adjustments, or testing optimizer behavior in your version.

## 8. Cause 4: Parameter Sensitivity and Plan Cache

An SQL statement can execute with many parameter values of differing selectivity. The optimizer may compile a plan upon first seeing a bind value, then cache and reuse that plan for other values.

Example:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status;
~~~

A large tenant with a common status may return millions of rows. A small tenant with a rare status may return a handful of rows. A plan optimal for the small tenant can be terrible for the large tenant, and vice versa.

### 8.1. Parameter sniffing/peeking

Some DBMSs inspect parameter values during compilation or hard parsing to estimate selectivity. The resulting plan can be cached and reused. If the initial compile saw a rare value, an index lookup plan might be reused for a hot value.

Not every execution reuses the same plan. Behavior depends on the DBMS, version, bind mode, plan cache, adaptive features, statistics, and how the application submits statements.

### 8.2. How to confirm

Run the same query shape with:

- The most common value.
- A typical/median value.
- A rare value.
- A new value or recently grown tenant.
- NULL or boundary values if permitted by the application.

Compare estimated/actual rows, plan hashes, CPU, reads, and elapsed time. Test in a staging environment or use safe compile/plan inspection methods.

### 8.3. Remediation

Depending on the DBMS, you can:

- Improve statistics/histograms so the optimizer understands skew.
- Leverage plan specialization/adaptive plan features if available.
- Use Query Store plan forcing or plan guides in SQL Server once verified.
- Use SQL Plan Management/baselines in Oracle following change procedures.
- Split queries by workload class or selectivity tier when justified.
- Use narrowly scoped recompile/hints if proven beneficial and compile overhead is acceptable.
- Restructure queries so one plan does not have to serve two vastly different distributions.

Do not reflexively disable parameterization or force literals on all queries. That can bloat the plan cache, spike compile CPU, and generate unnecessary plans.

## 9. Step-by-Step Diagnostic Workflow

### Step 1: Identify the query and incident window

Record the query fingerprint, start time, call count, p50/p95/p99 latencies, CPU, reads, errors, and related workloads. Use deltas within the exact window rather than cumulative counters alone.

### Step 2: Capture the actual execution plan

Capture the actual plan or runtime statistics if possible. Record:

- Estimated rows and actual rows.
- Operator execution counts.
- Join order and join algorithms.
- Predicates, residual filters, and implicit conversions.
- Memory grants, spills, and parallel workers.

Do not run actual plans for DML with side effects on production without strict controls.

### Step 3: Locate the first diverging operator

Read the plan from the input scan/filter nodes upward. Identify the first operator where estimated rows diverge significantly from actual rows. Divergence here is usually the starting point for locating statistics or predicate problems.

### Step 4: Inspect the actual data

Measure row counts, NDV, NULL ratio, top-N frequencies, histograms, and distributions across filter columns. For combined predicates, build cross-tabs or conditional frequencies.

### Step 5: Inspect statistics state

Check last update time, modification counts, sampling, histograms/MCVs, statistics targets, auto-update behavior, and partition-level stats. Determine whether data changed after the most recent collection.

### Step 6: Check parameter sensitivity

Compare plans and runtimes across common, rare, and typical values. Inspect plan cache, bind peeking/sniffing, child cursors, or parameter-sensitive plan features depending on the DBMS.

### Step 7: Pick the smallest verifiable change

This could be updating statistics, increasing histogram detail, creating extended stats, adjusting the query, or applying narrowly scoped plan control. Avoid changing multiple factors simultaneously.

### Step 8: Benchmark and verify

Compare under identical data, parameters, concurrency, and cache conditions. Check both the tuned query and other workloads, as statistics updates can alter plans across many SQL statements.

## 10. PostgreSQL: Inspecting and Updating Statistics

PostgreSQL collects statistics via `ANALYZE` or autovacuum/analyze. The `pg_stats` view provides estimated NDV, NULL fraction, MCVs, and histograms.

### 10.1. Inspecting statistics

~~~sql
SELECT
    schemaname,
    tablename,
    attname,
    null_frac,
    n_distinct,
    most_common_vals,
    most_common_freqs,
    histogram_bounds
FROM pg_stats
WHERE schemaname = 'public'
  AND tablename = 'orders'
  AND attname IN ('tenant_id', 'status', 'region_id');
~~~

`pg_stats` is a permission-aware view; contents may be restricted by privileges. Histogram/MCV values are statistical samples, not an exhaustive list of every value.

### 10.2. Checking analyze timestamps

~~~sql
SELECT
    relname,
    n_live_tup,
    n_mod_since_analyze,
    last_analyze,
    last_autoanalyze
FROM pg_stat_user_tables
WHERE relname = 'orders';
~~~

These counters are estimates and can be reset or lag behind real-time changes. Review alongside bulk load schedules, autovacuum logs, and system metrics.

### 10.3. Updating statistics

~~~sql
ANALYZE orders;
~~~

If a more detailed histogram is needed for a column:

~~~sql
ALTER TABLE orders
    ALTER COLUMN tenant_id SET STATISTICS 500;

ANALYZE orders (tenant_id);
~~~

A higher statistics target can produce finer histograms/MCVs, but increases analyze cost, statistics storage, and planning time. Do not set extremely high targets on every column; prioritize skewed columns and critical queries.

### 10.4. Extended statistics

~~~sql
CREATE STATISTICS orders_tenant_status_stats
    (dependencies, mcv, ndistinct)
ON tenant_id, status
FROM orders;

ANALYZE orders;
~~~

Choose statistics types by problem:

- `dependencies`: certain forms of functional dependency between columns.
- `mcv`: common value combinations.
- `ndistinct`: distinct group counts for combinations of columns.

Extended statistics have specific applicability scopes; inspect plans to confirm estimates change as intended. Do not create statistics for every column combination, as it increases analyze time and management overhead.

### 10.5. Verifying the plan

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT *
FROM orders
WHERE tenant_id = 42
  AND status = 'PENDING';
~~~

Compare estimated rows, actual rows, loops, buffers, and execution time. `EXPLAIN ANALYZE` executes the query; use only appropriate queries on test data or controlled production windows.

## 11. MySQL: Histograms and Persistent Statistics

MySQL/InnoDB maintains persistent statistics for tables/indexes when configured. Histograms can be collected on columns to describe distributions, particularly for predicates not directly backed by indexes.

### 11.1. Updating table statistics

~~~sql
ANALYZE TABLE orders;
~~~

This operation consumes resources and has lock/metadata behavior that depends on version and storage engine. Test on your running version first and schedule appropriately.

### 11.2. Creating histograms

Example:

~~~sql
ANALYZE TABLE orders
UPDATE HISTOGRAM ON status, region_id
WITH 100 BUCKETS;
~~~

Bucket count and histogram type should match NDV, skew, and query patterns. Histograms do not replace indexes and do not capture all multi-column correlations. Query `INFORMATION_SCHEMA.COLUMN_STATISTICS` to inspect histograms if permissions and version support it.

### 11.3. Reading EXPLAIN ANALYZE

~~~sql
EXPLAIN ANALYZE
SELECT order_id, total_amount
FROM orders
WHERE status = 'PENDING'
  AND region_id = 7;
~~~

MySQL displays iterator timings and actual rows in supported versions. Read row counts alongside loops; an iterator executing many times can generate high total work even if each iteration returns few rows.

### 11.4. Notes

MySQL histograms are generally single-column statistics; do not expect them to resolve all multi-column correlations. For combined predicates, review composite indexes, query rewrites, and optimizer capabilities in your specific version.

## 12. SQL Server: Statistics, Histograms, and Parameter-Sensitive Plans

SQL Server uses statistics for cardinality estimation. Statistics can be created automatically or manually; histograms are built on the first column of a statistics object, while density information aids certain combined estimates.

### 12.1. Inspecting statistics

~~~sql
SELECT
    s.name AS statistics_name,
    sp.last_updated,
    sp.rows,
    sp.rows_sampled,
    sp.modification_counter
FROM sys.stats AS s
CROSS APPLY sys.dm_db_stats_properties(s.object_id, s.stats_id) AS sp
WHERE s.object_id = OBJECT_ID('dbo.Orders');
~~~

Adjust schema/table names for your system. DMVs may require appropriate permissions. `modification_counter` and `rows_sampled` help assess churn and sampling, though they should be evaluated alongside data characteristics.

### 12.2. Viewing histograms

~~~sql
DBCC SHOW_STATISTICS ('dbo.Orders', 'IX_Orders_TenantId')
WITH HISTOGRAM;
~~~

Histograms reveal ranges, frequencies, and represented values. Verify which statistics object the optimizer actually used for the target predicate.

### 12.3. Updating statistics

~~~sql
UPDATE STATISTICS dbo.Orders IX_Orders_TenantId
WITH FULLSCAN;
~~~

`FULLSCAN` reads all rows to gather statistics, which can be I/O/CPU-intensive. Policy-based sampling can be used where appropriate; benchmark the choice.

### 12.4. Filtered statistics

If a subset of data is especially important, filtered statistics can describe that subset:

~~~sql
CREATE STATISTICS Stats_Orders_Pending
ON dbo.Orders (tenant_id)
WHERE status = 'PENDING';
~~~

The optimizer can only use filtered statistics when query predicates and conditions match the filter and parameterization requirements. Check the actual plan to confirm.

### 12.5. Parameter Sensitive Plan

SQL Server versions supporting Parameter Sensitive Plan optimization can maintain multiple plan variants for different selectivity ranges under qualifying conditions. Capabilities and eligibility depend on version, compatibility level, and configuration.

Before using hints such as `OPTION (RECOMPILE)`, Query Store plan forcing, or plan guides, examine Query Store, actual plans, parameter values, and compile costs. Plan forcing can guard against regressions, but can also pin an unsuitable plan as data continues evolving.

## 13. Oracle: Histograms, Column Groups, and Bind Peeking

The Oracle optimizer uses table, column, index, and extended statistics. `DBMS_STATS` manages statistics collection; histograms describe skew, while column group statistics describe correlation.

### 13.1. Inspecting statistics

~~~sql
SELECT
    table_name,
    num_rows,
    blocks,
    last_analyzed,
    stale_stats
FROM user_tab_statistics
WHERE table_name = 'ORDERS';
~~~

Viewing histograms:

~~~sql
SELECT
    column_name,
    num_distinct,
    num_nulls,
    histogram,
    num_buckets,
    last_analyzed
FROM user_tab_col_statistics
WHERE table_name = 'ORDERS';
~~~

`USER_` views show only objects in the current schema; `ALL_`/`DBA_` views can be used depending on privileges and scope.

### 13.2. Gathering statistics

~~~sql
BEGIN
  DBMS_STATS.GATHER_TABLE_STATS(
    ownname          => USER,
    tabname          => 'ORDERS',
    estimate_percent => DBMS_STATS.AUTO_SAMPLE_SIZE,
    method_opt       => 'FOR ALL COLUMNS SIZE AUTO',
    cascade          => TRUE
  );
END;
/
~~~

`SIZE AUTO` lets Oracle decide histograms based on workload and distribution according to the version's mechanisms. Specific column histograms may need to be specified after analysis. Gathering statistics can alter plans, so use controlled procedures and consider pending statistics or plan management mechanisms if the environment requires them.

### 13.3. Column group statistics

~~~sql
SELECT DBMS_STATS.CREATE_EXTENDED_STATS(
    ownname   => USER,
    tabname   => 'ORDERS',
    extension => '(TENANT_ID, STATUS)'
)
FROM dual;
~~~

After creating the extension, re-gather statistics. Inspect plans and cardinality estimates to confirm the optimizer utilizes the column group information.

### 13.4. Bind peeking and adaptive cursor sharing

Oracle can inspect bind values during hard parsing and use histograms for estimation. Adaptive Cursor Sharing can create or choose different child cursors for distinct bind value groups under qualifying conditions.

When investigating, inspect `SQL_ID`, child cursors, plan hashes, bind sensitivity/awareness, and runtime statistics. Do not assume all bind values share the same child cursor or plan.

## 14. Partitioned Tables and Large-Table Statistics

Partitioned tables can have both partition-level and global statistics. If only a new partition is updated while global statistics remain unaligned, the optimizer may misestimate when querying across multiple partitions or evaluating table-wide predicates.

Check:

- Has the new partition been analyzed?
- Are global stats updated or incrementally maintained properly?
- Does the query achieve partition pruning as expected?
- Is there data skew across partitions?
- Does the new partition have a different distribution from historical ones?
- Are statistics merged properly according to DBMS rules?

On time-growing tables, newer partitions may contain more `PENDING` rows than older historical data. A global histogram across the whole table can blur the local distribution of the newest partition. Inspect both single-partition plans and multi-partition scan plans.

## 15. Sampling and Statistics Granularity

Statistics sampling reduces collection cost on large tables, but can miss rare values or misrepresent heavy hitters.

Factors:

- Sample rate.
- Table size.
- Distribution skew.
- Concentration of hot keys.
- Bucket count / histogram target.
- Data mutation frequency.
- Time and resource budget allowed for analyze.

Increasing sample size or bucket counts can improve estimates, though it is not always necessary. Make targeted adjustments on relevant columns and measure:

- Statistics collection time.
- Statistics storage size.
- Estimated vs. actual rows.
- Plan changes.
- Query latency and overall workload.

If distributions shift continuously, a one-off full-scan statistics run can quickly become stale. In such cases, adjust refresh schedules, incremental stats, or workload design.

## 16. Query Rewrites When Statistics Alone Cannot Suffice

Not every misestimate can be solved by statistics. Query rewrites can give the optimizer clearer predicates or shrink intermediate sets prior to JOINs.

For example, avoid wrapping columns in functions if doing so prevents index or statistics usage:

~~~sql
-- May hinder index usage and estimation depending on the DBMS
WHERE DATE(created_at) = DATE '2026-11-19'

-- Range form is usually clearer
WHERE created_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-20 00:00:00'
~~~

Timestamp types and timezones must match the schema. Range predicates also allow the optimizer to infer clear interval bounds.

Other approaches:

- Eliminate implicit conversions on join/filter columns.
- Use bind types matching column types.
- Split queries for different selectivity groups if needed.
- Push filters down early when semantics allow.
- Remove unnecessary JOINs and check for duplicate row multiplication.
- Use temporary/staging results when doing so controls cardinality and is verified by measurement.

Do not rewrite queries solely to make estimated rows look nicer. Business results must remain identical and plans must improve under a representative workload.

## 17. Indexes Do Not Replace Statistics

Indexes provide data access paths and may carry their own distribution metadata, but adding an index does not automatically resolve every cardinality misestimation.

Before adding an index:

- Identify predicates and join keys.
- Inspect existing indexes and column ordering.
- Check selectivity per value.
- Check whether queries return a large proportion of the table.
- Measure write overhead and index size.
- Inspect statistics on the relevant indexes/columns.

On heavily skewed columns, an index may help rare values while hurting hot values. If the optimizer fails to recognize differing selectivities, address statistics or parameter sensitivity.

Filtered/partial indexes can help a small subset like `PENDING`, provided query predicates match the index condition and the DBMS can prove usability.

## 18. Capstone: Slow Orders Query After a Data Load

### 18.1. Context

A commerce platform has an `orders` table with 80 million rows. After a campaign, a new tenant generates massive order volume and the `PENDING` ratio spikes rapidly. The API looking up orders by tenant and status slows down.

SQL:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
ORDER BY created_at DESC
FETCH FIRST 50 ROWS ONLY;
~~~

Symptoms:

- p95 jumps from 90 ms to 1.4 seconds.
- Database CPU rises, though not yet fully saturated.
- Some small tenants remain fast.
- The new tenant with status `PENDING` is noticeably slow.
- The actual plan shows Nested Loop / Index access repeating many times.

### 18.2. Step 1: inspect the plan and estimates

Illustrative plan:

| Operator | Estimated rows | Actual rows |
|---|---:|---:|
| Index Scan orders_tenant_status | 120 | 480,000 |
| Sort/Top-N input | 120 | 480,000 |

Q-error at the scan step is approximately 4,000. This is an enormous discrepancy and can cause the optimizer to pick an unsuitable access path.

### 18.3. Step 2: inspect the data

Aggregate checks reveal:

- The new tenant accounts for 28% of total orders.
- `PENDING` accounts for only 4% across the entire table.
- Within the new tenant, `PENDING` accounts for 45%.
- Older tenants have a much lower `PENDING` ratio.

`tenant_id` and `status` are correlated. Single-column statistics may describe tenant and status individually, but fail to capture the combination of the large tenant with `PENDING`.

### 18.4. Step 3: inspect freshness

The data load added millions of orders after the last analyze. Statistics are stale relative to the new state. This is one factor, though it does not fully explain the tenant/status correlation.

### 18.5. Step 4: choose the change

Execute in a test environment first:

1. Update statistics on the table and relevant columns.
2. Inspect histograms/MCVs for `tenant_id` and `status`.
3. Add multicolumn/extended statistics if supported by the DBMS and usable by the query shape.
4. Review indexes on `(tenant_id, status, created_at)` or alternatives based on actual queries.
5. Test parameter sensitivity across small and large tenants.

Do not assume the index above is automatically correct. If `status` is skewed and queries always sort by `created_at`, index ordering and covering options must be evaluated via plans and write workloads.

### 18.6. Step 5: verify

Rerun with:

- New tenant and `PENDING`.
- New tenant and `COMPLETED`.
- Small tenant and `PENDING`.
- Small tenant and `COMPLETED`.
- A fresh tenant value not seen in prior compilation if a plan cache is involved.

Compare estimated/actual rows, plans, logical reads, CPU, elapsed time, and p95/p99. Also run the write workload to see if index and statistics maintenance noticeably increases DML cost.

### 18.7. Expected outcomes

- Estimates align more closely with actuals at the first operator.
- Plans fit both hot and rare tenant groups.
- Logical reads and CPU drop for the target query.
- p95/p99 improve.
- Small-tenant queries and write workloads suffer no significant regression.
- Statistics are refreshed on a schedule or triggered by data load events.

Outcome metrics must be measured directly; do not infer success merely because a plan changed or estimated rows moved closer to actuals.

## 19. Benchmarking Before and After Changes

A reliable benchmark procedure:

1. Record SQL, parameter sets, and query fingerprint.
2. Save execution plans and statistics state before changes.
3. Run common, rare, and boundary values.
4. Measure warm-cache and other cache conditions if required.
5. Record CPU, elapsed time, logical/physical reads, memory, spills, and waits.
6. Change one factor: stats, histograms, extended stats, query, or index.
7. Recollect plans and metrics under identical conditions.
8. Run concurrent workloads and related queries.
9. Verify data output and semantics.
10. Archive plans, configurations, timestamps, and conclusions.

### 19.1. Metrics to compare

| Metric | Why It Matters |
|---|---|
| Estimated/actual rows | Confirms cardinality estimation quality |
| Q-error at critical operators | Quantifies discrepancy |
| Logical reads | Measures pages processed |
| Physical reads | Evaluates storage I/O |
| CPU time | Measures processing work |
| Elapsed time | Measures user-facing wait time |
| Memory grant/spill | Detects memory under-allocation or waste |
| Locks/waits | Detects contention |
| Throughput and p95/p99 | Evaluates overall workload |
| DML latency/log bytes | Evaluates secondary overhead from indexes/statistics |

### 19.2. Do not test only one parameter

A change might speed up large tenants while slowing down small tenants. Use a representative parameter matrix and weight request shares per group when evaluating overall impact.

## 20. Managing Plan Regressions After Updating Statistics

Fresh statistics can cause the optimizer to choose new plans. That is often the intent, yet not every plan change is an improvement.

After updating:

- Monitor queries whose plan hashes changed.
- Compare before/after runtime statistics.
- Identify queries with increased latency or reads.
- Check existing plan forcing/baselines.
- Determine whether regressions stem from the stats change or shifting data/workloads.

If a new plan causes a regression:

1. Verify the regression is reproducible.
2. Identify affected queries and parameter values.
3. Check whether the old plan is still suitable for current distributions.
4. Use controlled plan management if temporary rollback is needed.
5. Pursue a sustainable fix in statistics, queries, indexes, or workload isolation.

Do not pin an old plan forever just because it used to be fast. As data continues growing, old plans can become unsuitable.

## 21. Safety When Updating Statistics in Production

Statistics updates carry less risk than schema changes, yet can still have major impact:

- Consumes CPU and I/O when scanning/sampling tables.
- Can contend with OLTP workloads.
- Can alter execution plans for many queries at once.
- Can trigger immediate plan regressions after update.
- Some operations acquire locks or consume resources depending on the DBMS.
- Partition/global statistics may update differently.

Safe procedure:

1. Identify the exact tables/columns/statistics needing updates.
2. Check capacity, workload, and maintenance windows.
3. Capture plans and runtime baselines for critical queries.
4. Test on staging or a representative data copy.
5. Choose appropriate sampling/targets.
6. Update in small scopes.
7. Monitor query plans and latencies post-update.
8. Use plan management or rollback strategies if regressions occur.

Never wipe old statistics or flush the entire plan cache as a first resort. Those actions can trigger compile storms or add heavy load.

## 22. When Should You Revisit Data Design?

If skew is a persistent trait creating severe workload disparity, increasing histogram resolution alone may be insufficient.

Architectural options:

- Isolate large tenants into separate partitions or databases when operationally justified.
- Partition by tenant/time if query patterns and data lifecycle align.
- Use partial/filtered indexes for high-value subsets.
- Use summary tables or materialized views for repeated read queries.
- Separate analytical workloads from OLTP.
- Design distinct APIs/queries for giant tenants versus regular tenants.

Each option introduces operational, write, storage, and consistency costs. Do not partition or shard because of a single misestimate; first verify it is a long-term workload constraint with sufficient payoff.

## 23. Common Mistakes

- **Looking only at the final plan node.** The first operator with a bad estimate usually points to the root cause.
- **Treating every table scan as bad.** A scan can be optimal when predicates return most of the table.
- **Running ANALYZE without re-checking.** Fresh stats do not guarantee resolving skew or correlation.
- **Confusing NDV with distribution.** The same NDV can have drastically different histograms.
- **Ignoring heavy hitters.** Uniform data does not represent hot tenants or keys.
- **Assuming columns are independent.** Correlation breaks combined predicate estimates.
- **Raising statistics targets for all columns.** Increases analyze and planning costs without clear benefit.
- **Creating extended statistics without verifying plans.** The optimizer might not apply those stats to the current query shape.
- **Using FULLSCAN or maximum histograms on every table.** Collection cost can outweigh benefits.
- **Forcing plans before understanding data.** Hints can mask root causes and cause future regressions.
- **Testing only one bind value.** Parameter-sensitive queries require testing multiple selectivity tiers.
- **Ignoring partition/global stats.** New data in a single partition can skew estimates.
- **Clearing the plan cache to fix slowness.** Can trigger compile storms and mass plan shifts.
- **Skipping write-workload benchmarks.** Index or statistics maintenance can raise DML costs.
- **Failing to save baselines and old plans.** Makes it hard to prove gains or recover from regressions.

## 24. Capstone Checklist

- [ ] Selected a clear query fingerprint and incident window.
- [ ] Saved actual execution plans and representative parameter values.
- [ ] Compared estimated rows against actual rows at each critical operator.
- [ ] Calculated or recorded Q-error and operator execution counts.
- [ ] Identified the first operator with substantial divergence.
- [ ] Measured row counts, NDV, NULL rates, histograms, and heavy hitters.
- [ ] Checked statistics freshness, modification counts, and auto-update behavior.
- [ ] Distinguished stale stats, skew, correlation, and parameter sensitivity.
- [ ] Checked partition/global statistics if the table is partitioned.
- [ ] Chose a small-scope change: analyze, histogram, extended stats, query/index, or plan management.
- [ ] Evaluated statistics collection cost and production impact.
- [ ] Reran with common, rare, and boundary values.
- [ ] Compared logical/physical reads, CPU, elapsed time, memory grants, spills, and waits.
- [ ] Benchmarked under representative concurrency and checked related queries.
- [ ] Verified business outcomes remained unchanged.
- [ ] Monitored for plan regressions post-update.
- [ ] Archived plans, statistics states, parameter matrices, and before/after results.
- [ ] Established a statistics refresh schedule or trigger aligned with data churn.

Misestimates from skewed data or stale statistics must be addressed using operator-level evidence. Compare estimated rows with actual rows, locate the first point of divergence, and distinguish among changed data, heavy hitters, column correlations, and parameter sensitivity. Update statistics, histograms, or extended statistics only when they address the actual root cause and are supported by the DBMS for that query shape. Finally, benchmark across multiple parameter values and concurrent workloads, monitoring plan regressions, write costs, and correctness. The goal is to help the optimizer select plans suited to current data distributions and keep performance stable as data continues to evolve.

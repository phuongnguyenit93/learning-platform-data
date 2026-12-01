# Comparing Execution Plans Across Multiple Parameter Values and Data Sizes

In the **Execution Plans** chapter of the **DATABASE_PERFORMANCE** module, reading an execution plan must be tied to how real data and workloads vary. A single SQL statement can receive vastly different parameter values: some values match a few rows, while others match hundreds of thousands; one date range spans a single hour, while another spans several years. As tables grow or data distributions shift, a plan that once ran well can become expensive.

Therefore, never evaluate a query based on a single execution with one parameter set on a small dataset. Build representative parameter groups, test across multiple data scales, inspect both estimated and actual plans, and compare execution time, I/O, CPU, memory, and stability under concurrency. The goal is to understand when the optimizer selects an appropriate plan, when estimates go wrong, and why a plan works well for one parameter group yet poorly for another.

## 1. Why the Same SQL Statement Can Have Multiple Valid Plans

The optimizer chooses a plan based on statement structure, indexes, data statistics, parameter values known at optimization time, and DBMS settings. No single plan has the lowest cost under every condition.

Suppose an order management application has an `orders` table with these columns:

| Column | Meaning | Potential Distribution Characteristics |
|---|---|---|
| `order_id` | Order ID | Unique key |
| `tenant_id` | Customer or owning tenant | A few massive tenants, many small tenants |
| `status` | Order status | One common status, one rare status |
| `created_at` | Creation timestamp | Data grows chronologically |
| `total_amount` | Total value | Skewed distribution with large outliers |

An order lookup query might look like:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = :tenant_id
  AND status = :status
  AND created_at >= :from_time
ORDER BY created_at DESC
LIMIT 50;
```

For a small tenant and a rare status, the predicate may match only a few rows. An index seek or narrow index range scan reads few pages and returns fast. For a tenant holding most of the table and a common status, the same predicate can match millions of rows. The optimizer may choose a sequential scan or broad range scan because probing an index and performing repeated table lookups would cost more.

This difference does not automatically mean the optimizer is wrong. **A good plan is one with low actual total cost under specific conditions**, not the plan whose operator names look prettiest. A sequential scan is sometimes rational; an index seek can still be slow if repeated too often or if it reads excessive data pages.

## 2. Three Dimensions to Vary During Testing

To evaluate plan robustness, vary three dimensions together: parameter values, data distribution, and data size.

### 2.1. Parameter Values and Selectivity

*Selectivity* describes the fraction of rows satisfying a predicate. If a predicate returns 10 rows out of a 10-million-row table, it has high selectivity; if it returns 7 million rows, it has low selectivity. In practice, physical row placement, clustering, columns needed, and sort order also affect cost—not just row count.

Do not pick only an "average" parameter value. Classify parameters into representative groups:

| Group | Example | What to Observe |
|---|---|---|
| Very rare values | Small tenant, rare status | Does the optimizer use an index to read minimal rows? |
| Common values | Large tenant, frequent status | Does an index scan read too many pages and perform excessive lookups? |
| Empty result values | Non-existent tenant ID or empty time window | Does the optimizer estimate empty cases reasonably? |
| Narrow range | One hour or one day | Does the range predicate bound row counts effectively? |
| Wide range | Several months or years | Does the plan switch appropriately to a scan or different strategy? |
| Heavily skewed values | One tenant holds most of the dataset | Do statistics reflect skew and most-common values? |

Combined selectivity across multiple predicates can differ sharply from the product of individual selectivities. For example, `tenant_id` and `status` may be correlated: a large tenant might have a higher share of `OPEN` orders than a small tenant. Single-column statistics alone may fail to capture that correlation.

### 2.2. Data Distribution and Skew

Two tables with identical row counts can still yield different plans. One table may be uniformly distributed across `tenant_id`; another has one tenant holding 70% of all rows. One status may cover nearly the entire table, while another appears in a tiny fraction.

Characteristics to inspect:

- Frequencies of common and rare values, and *skew* across groups.
- Correlations among columns frequently filtered together.
- Distinct value counts, `NULL` counts, min/max ranges, and temporal distribution.
- Physical clustering of data relative to index key order.
- Data growth rate and distribution shifts after large bulk loads or deletes.

Stale statistics can mislead optimizer row estimates. When data shifts significantly, check when statistics were updated and what sampling was used before blaming the optimizer.

### 2.3. Data Size

Test at least one scale near current production size alongside projected scales over the system's lifecycle. For instance, if a table currently holds one million rows and is expected to reach tens of millions, inspect plans at both scales. As data grows, these factors can shift:

- Whether the table and indexes fit in memory caches.
- Pages to read, index tree depth, and fragmentation levels.
- Intermediate row counts in joins, sorts, or aggregates.
- Memory required for hashes and sorts; whether operations spill to temp storage.
- Parallelism eligibility and CPU/I/O contention under concurrent queries.

Do not inflate row count merely by cloning identical rows. Test datasets must preserve production-like distributions, skew, correlations, and value widths. Cloning the same subset of values produces unrepresentative statistics.

## 3. Designing a Test Matrix

A test matrix avoids ad-hoc parameter choices. Start by crossing three parameter groups with data scales:

| Test Case | Parameters | Data Scale | Purpose |
|---|---|---|---|
| A | Small tenant, rare status, narrow range | Small | Verify high-selectivity access path |
| B | Large tenant, common status, wide range | Small | Check optimizer handling of skew at small scale |
| C | Small tenant, rare status, narrow range | Large | Verify plan remains efficient as table grows |
| D | Large tenant, common status, wide range | Large | Check high-row-count and broad scan behavior |
| E | Non-existent tenant or empty range | Small & Large | Verify estimates and cost on zero-row cases |
| F | Parameters representing median workload | Small & Large | Measure performance for typical cases |

You do not need the full Cartesian product of every value. Pick combinations meaningful to the business that are likely to alter selectivity or plan shape. For multi-tenant systems, include the largest tenant, median tenant, and a small tenant; for event tables, include short, typical, and long time windows.

Record the same metadata for every test run:

| Field | Details to Record |
|---|---|
| Query identity | Query name, query hash, or query ID if provided by the DBMS |
| Parameters | Values or parameter class, date range, status |
| Dataset | Table row count, row counts of key segments, table and index sizes |
| Statistics | Last update timestamp, sampling mode, and histograms if applicable |
| Environment | Engine version, configuration, concurrency level, cache state |
| Plan | Plan hash/ID, primary operators, estimated rows, and actual rows |
| Results | Elapsed time, CPU, logical/physical reads, waits, memory, spills, and rows returned |

## 4. How to Read and Compare Plans

When comparing two plans, move from overall tree structure down to high-cost nodes. Never conclude solely from the total `cost` displayed by the optimizer. Cost is an internal estimate used to rank alternatives in the same context; it is not actual wall-clock milliseconds.

### 4.1. Elements to Compare

1. **Access path:** table scan, sequential scan, index seek, index range scan, bitmap scan, or index scan. Check actual pages and rows read.
2. **Join strategy:** nested loop, hash join, or merge join. Nested loop generally fits a small outer input paired with efficient inner lookups; hash join handles larger datasets well but requires memory.
3. **Estimated rows vs. actual rows:** large discrepancies can cause poor join selection, join ordering, or memory grants.
4. **Loops and operator execution counts:** a node with low per-call time invoked hundreds of thousands of times can still dominate total cost.
5. **Sorts, aggregates, and temporary data:** check whether sorts leverage index order and whether hashes/sorts spill to disk.
6. **Parallelism:** check worker counts, synchronization waits, cumulative CPU, and speedup efficiency. More workers do not always make a query faster.
7. **Memory grant or work memory:** check whether granted memory is oversized, undersized, or causing contention across queries.
8. **Predicates and residual filters:** distinguish conditions used to seek an index range from conditions filtered after reading data.

### 4.2. Measuring Actual Execution Plans

An estimated plan reveals what the optimizer predicts. An actual plan reveals what the query actually did during a specific run. Cross-check both, noting that runtime plan collection adds measurement overhead and reflects only the measured run.

In PostgreSQL, for example:

```sql
EXPLAIN (ANALYZE, BUFFERS, SETTINGS)
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND status = 'OPEN'
  AND created_at >= TIMESTAMPTZ '2026-01-01 00:00:00+07'
ORDER BY created_at DESC
LIMIT 50;
```

Record `Planning Time`, `Execution Time`, `actual rows`, `loops`, `Buffers`, and related details. With `EXPLAIN ANALYZE`, the statement executes for real; use it only on safe read queries or in test environments for write statements. A single run does not represent every parameter value.

In MySQL 8.0.18+, `EXPLAIN ANALYZE` displays the execution tree with actual timings and row counts. Verify your engine version because syntax and support vary. You can use `EXPLAIN FORMAT=TREE` to inspect plan structure without executing the query as `EXPLAIN ANALYZE` does.

In SQL Server, enable Actual Execution Plan in your query tool and combine with:

```sql
SET STATISTICS IO ON;
SET STATISTICS TIME ON;

SELECT order_id, created_at, total_amount
FROM dbo.orders
WHERE tenant_id = @tenant_id
  AND status = @status
  AND created_at >= @from_time
ORDER BY created_at DESC;

SET STATISTICS IO OFF;
SET STATISTICS TIME OFF;
```

Read actual rows, estimated rows, logical reads, CPU time, elapsed time, memory grants, and any spill warnings. `SET STATISTICS TIME` and `SET STATISTICS IO` supplement execution metrics; they do not replace logging parameters and runtime context.

## 5. Testing Parameter Sensitivity and Plan Reuse Mechanisms

Some DBMSs reuse compiled plans. If a plan was generated for a parameter value with vastly different selectivity than subsequent calls, performance can fluctuate sharply. This phenomenon is commonly known as *parameter sensitivity* or *parameter sniffing*, depending on the DBMS.

### 5.1. PostgreSQL: Generic Plan vs. Custom Plan

PostgreSQL executes prepared statements using either a parameter-specific plan (*custom plan*) or a parameter-independent plan (*generic plan*). With `plan_cache_mode = auto`, PostgreSQL chooses based on estimated costs across initial executions. On heavily skewed data, a generic plan may be suboptimal for certain parameter classes.

Example creating a prepared statement:

```sql
PREPARE orders_by_tenant(bigint, text, timestamptz) AS
SELECT order_id, created_at, total_amount
FROM orders
WHERE tenant_id = $1
  AND status = $2
  AND created_at >= $3
ORDER BY created_at DESC
LIMIT 50;

EXPLAIN (ANALYZE, BUFFERS)
EXECUTE orders_by_tenant(
    42,
    'OPEN',
    TIMESTAMPTZ '2026-01-01 00:00:00+07'
);
```

For diagnostics, you can compare plans by forcing custom vs. generic within an isolated test session:

```sql
SET plan_cache_mode = force_custom_plan;
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE orders_by_tenant(
    42, 'OPEN', TIMESTAMPTZ '2026-01-01 00:00:00+07'
);

SET plan_cache_mode = force_generic_plan;
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE orders_by_tenant(
    42, 'OPEN', TIMESTAMPTZ '2026-01-01 00:00:00+07'
);

RESET plan_cache_mode;
```

This is a diagnostic test. Never set `force_custom_plan` or `force_generic_plan` globally based on one query. Custom plans add planning overhead; generic plans save planning time but may fail to adapt to skewed values. Measure both planning time and execution time across multiple parameter classes.

### 5.2. SQL Server: Parameter Sniffing and Parameter Sensitive Plan

SQL Server uses parameter values at compile time to estimate cardinality and generate a cached reusable plan. This helps when workloads are uniform, but can produce poor plans if initial compilation used a rare parameter while later calls pass common parameters, or vice versa.

When investigating:

- Record the parameter values used in both slow runs and fast runs.
- Compare the actual execution plan and estimated rows on key operators.
- Check the cached plan, related statistics, and data distribution shifts.
- Inspect Query Store to identify which plans correspond to good vs. degraded performance windows.
- Check the Parameter Sensitive Plan (PSP) optimization on SQL Server 2022 with an appropriate compatibility level. PSP can create a dispatcher plan and multiple query variants for different selectivity buckets; not all queries qualify.

Workarounds like `OPTION (RECOMPILE)`, `OPTIMIZE FOR`, parameterization changes, or plan forcing all carry trade-offs. `RECOMPILE` uses current parameter values to generate a fresh plan at the expense of compilation CPU. `OPTIMIZE FOR UNKNOWN` avoids anchoring on one specific value, yet the average-selectivity plan may fit skewed groups poorly. Apply only after measuring the full matrix and clarifying which workloads gain or regress.

### 5.3. MySQL: Statistics, Histograms, and Range Values

The MySQL optimizer relies on index statistics and distribution data to estimate row counts. With skewed data, stale statistics, or missing histograms, row estimates can be off. Parameter values in equality or range predicates can yield vastly different predicted row counts.

Index statistics can be refreshed with:

```sql
ANALYZE TABLE orders;
```

In MySQL 8.0, single-column histograms help the optimizer understand distributions of columns not sufficiently covered by index statistics:

```sql
ANALYZE TABLE orders
UPDATE HISTOGRAM ON status, tenant_id
WITH 100 BUCKETS;
```

Histograms describe per-column value frequencies or distributions, but they do not automatically capture multi-column correlations. If `tenant_id` and `status` are strongly correlated, check estimate accuracy with `EXPLAIN ANALYZE` and evaluate index design or data representation. Never create histograms or raise bucket counts mechanically; verify they improve estimates and plans on your target queries.

## 6. Comparing Across Multiple Data Scales

Plans can shift as tables grow, even when parameter values stay constant. An index that performs well on a 50,000-row table may stop working well at 100 million rows if predicates match a large fraction of rows or the index does not cover needed columns.

When comparing across scales, control these variables:

- **Distribution ratios:** keep large/small tenant ratios, common/rare status shares, and recent/historical splits realistic.
- **Statistics:** update statistics after loading data; record sampling settings, histograms, and update timestamps.
- **Caching:** separate warm-cache and cold-cache measurements if both matter in production. Do not flush caches on shared servers without controlled procedures.
- **Storage:** use the same storage tier and I/O configuration, or clearly document differences between environments.
- **Concurrency:** test both single-query runs and representative concurrency; a plan that looks good in isolation can cause CPU, memory, or I/O contention across concurrent sessions.
- **Background tasks:** account for vacuum, analyze, backups, batch loads, and background jobs that can skew measurements.

Store a baseline for each data scale. Save not just plan screenshots, but the SQL text, parameters, table row counts, statistics, configuration, runtime metrics, and test date. As data grows, re-run the same test suite to detect exactly when plans flip and performance begins degrading.

## 7. Example: Analyzing Plan Shifts Across Parameters

Suppose the `orders` table has 40 million rows with an index on `(tenant_id, status, created_at)`. A measurement matrix shows:

| Parameter Set | Estimated Rows | Actual Rows | Plan | Illustrative Elapsed |
|---|---:|---:|---|---:|
| Small tenant, `CANCELLED`, 1 day | 20 | 18 | Index range scan | 4 ms |
| Large tenant, `OPEN`, 1 day | 80,000 | 620,000 | Index range scan + lookup | 780 ms |
| Large tenant, `OPEN`, 2 years | 1,200,000 | 14,000,000 | Sequential/table scan | 1,900 ms |
| Non-existent tenant | 1 | 0 | Index lookup | 2 ms |

These are hypothetical numbers illustrating interpretation. In the second row, a large estimation error may cause the optimizer to underestimate table lookups after index access. In the third row, a full table scan can be completely rational because the predicate matches a huge portion of the table. You cannot conclude the index is broken merely because the optimizer chose a scan.

Investigation steps:

1. Inspect statistics on `tenant_id`, `status`, and `created_at`; check whether suitable histograms or extended statistics exist.
2. Compare actual rows against estimated rows at every operator, not just the final row count.
3. Check whether index lookups trigger heavy random page reads and whether selected columns could reasonably be covered by the index.
4. Evaluate data clustering, index width, and write overhead if considering reordering columns or adding covering columns.
5. Re-run the matrix covering small tenants, large tenants, rare/common statuses, and short/long date windows.
6. Measure under concurrent load to verify whether the plan spikes I/O, CPU, or memory pressure for other queries.

Potential solutions include updating statistics, adding histograms or multi-column correlation statistics, adjusting index column order, trimming selected columns, splitting queries by parameter class, or allowing the optimizer to choose distinct plans. Select a solution only after comparing the entire matrix and index maintenance overhead.

## 8. Evaluation Criteria and Recording Results

A comparison report should capture both plan-level metrics and actual runtime outcomes:

| Category | Metrics | How to Use |
|---|---|---|
| Estimate accuracy | Estimated rows vs. actual rows | Identify where the optimizer misestimates cardinality |
| Timing | Planning/compile time, elapsed time, CPU time | Separate planning overhead from execution cost |
| I/O | Logical reads, physical reads, buffer hits, read latency | Measure data access volume and storage dependency |
| Memory | Memory grant, sort/hash memory, spills, temp usage | Detect under/over-allocation or disk spills |
| Plan structure | Access path, join order, join type, loops, parallelism | Explain why cost changed |
| Service quality | p50, p95, p99, throughput, errors, and timeouts | Evaluate user-facing experience under real load |
| Stability | Plan flips, compile counts, variance over time | Catch regressions and parameter sensitivity |

Do not apply a single rigid threshold to every query. For instance, 100 ms may be slow for a simple point-lookup endpoint yet entirely acceptable for a heavy aggregation report. Compare against the workload's SLO and prior baselines.

When documenting results, record:

- SQL text and relevant schema/index definitions.
- Actual parameter sets or parameter classes (omitting unnecessary sensitive data).
- Table sizes, data distributions, and statistics update timestamps.
- Plan and operator differences across test cases.
- Cache conditions, concurrent load, configuration, and version.
- Before/after metrics, variance, and side effects on other workloads.

## 9. Common Mistakes

- **Testing only one parameter set:** misses large tenants, common values, wide ranges, or empty results.
- **Testing only on a small table:** plans flip once tables exceed cache capacity or intermediate rows balloon.
- **Using artificially uniform synthetic data:** fails to expose production skew and column correlations.
- **Assuming one plan must win every case:** an index seek does not always beat a scan; the right plan depends on how much data must be read.
- **Treating optimizer cost as wall-clock time:** cost is an internal estimate; verify against actual runtime and resource usage.
- **Ignoring cardinality errors:** misestimated rows lead to poor join orders, memory grants, and access paths.
- **Forcing a single plan for all parameter values:** may fix one case while degrading another.
- **Testing with uncontrolled cache and load:** results get skewed by warm/cold cache shifts, background tasks, and competing users.
- **Measuring only once:** timing fluctuates with OS scheduling, I/O, and load; repeat enough runs and compare percentiles.
- **Adding indexes without measuring write cost:** new indexes increase storage footprint, `INSERT`/`UPDATE`/`DELETE` work, and maintenance cost.

## 10. Checklist Before Accepting a Change

- [ ] Selected rare, common, empty, narrow-range, and wide-range parameter groups aligned with business usage.
- [ ] Tested at current data scale as well as projected growth scales.
- [ ] Preserved production-like data distribution and skew in test datasets.
- [ ] Updated or recorded statistics and histograms before measuring.
- [ ] Compared estimated rows against actual rows on critical operators.
- [ ] Recorded plan, elapsed time, CPU, logical/physical reads, memory, and spills.
- [ ] Repeated measurements, separating warm cache and cold cache when relevant.
- [ ] Tested performance under representative concurrency and checked impact on other workloads.
- [ ] Evaluated write overhead, storage, and maintenance cost when adding or modifying indexes.
- [ ] Saved baseline metrics, test conditions, and rollback steps in case post-deployment performance regresses.

Comparing execution plans across multiple parameter values and data sizes surfaces parameter sensitivity, statistics gaps, and scaling tipping points early. Combining a structured test matrix with runtime metrics and concurrency testing helps teams pick the right optimization for each workload segment and maintain steady performance as the system grows.

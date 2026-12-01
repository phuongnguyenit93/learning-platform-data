# Sensitive Parameters, Parameter Sniffing, and Shared Plans Across DBMSs

A SQL statement can be executed with many different parameter values. Even when the query structure stays constant, the number of rows matching each value can vary enormously. For example, a query looking up orders by status may return millions of rows for a common status yet only dozens of rows for a rare status. The query optimizer must choose a data access path suited to that distribution.

To reduce compilation cost and save memory, many DBMSs cache or reuse execution plans. When a plan is built using one parameter value and then reused for another value, that plan may no longer fit. The phenomenon where performance shifts sharply by parameter value is commonly called **parameter sensitivity**; in SQL Server, optimizing based on the parameter value at compile time is commonly called **parameter sniffing**.

In the **DATABASE_PERFORMANCE** module, understanding this mechanism accurately explains why the same SQL statement is sometimes very fast and sometimes very slow; why statistics and data skew affect plans; and why solutions must match the specific DBMS. The goal is not to disable plan reuse by default, but to choose a strategy that balances compile cost, plan quality, and stability under real workload.

## 1. Parameter Sensitivity and Skewed Data Distributions

A query is called parameter-sensitive when the efficiency of its execution plan depends heavily on the input parameter value. This typically happens when data has an uneven distribution (*data skew*), row counts matching different values differ widely, or relationships across columns are not independent.

Suppose the `orders` table has 20 million rows and the `status` column has the following distribution:

| `status` value | Estimated rows | Share |
|---|---:|---:|
| `COMPLETED` | 15,000,000 | 75% |
| `PENDING` | 4,500,000 | 22.5% |
| `CANCELLED` | 450,000 | 2.25% |
| `REVIEW` | 50,000 | 0.25% |

The query below has the exact same shape yet vastly different result counts:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM orders
WHERE status = ?;
```

With `status = 'REVIEW'`, an index seek on a suitable index reads a small number of data pages. With `status = 'COMPLETED'`, reading most of the table via an index and going back to the table to fetch multiple columns can cost more than a table scan or a covering index scan. No single plan is guaranteed optimal for both cases.

Common symptoms of parameter sensitivity include:

- The same SQL has wildly different execution times depending on parameter values.
- A shared plan has estimated rows diverging significantly from actual rows for certain values.
- One value runs fast right after recompiling, yet runs slowly when the plan was compiled by a different value.
- Plans alternate among seek, scan, nested loop, hash join, or another access method whenever the cache refreshes.
- A query group in monitoring shows high average duration or high variance despite having the same SQL template.

Not every latency difference is caused by parameter sniffing. Lock contention, cold caches, I/O, load spikes, connection pool waits, environment differences, or changing data can produce similar symptoms. Always cross-check plans and actual metrics before drawing conclusions.

## 2. Parameter Sniffing and Execution Plan Lifecycle

In DBMSs that optimize using parameter values at compile time, the general process works as follows:

1. The application submits a statement or stored procedure with parameters.
2. The DBMS parses the statement and checks required metadata and statistics.
3. If no suitable cached plan exists, the optimizer estimates row counts and costs using available information, which may include the current parameter values.
4. The DBMS generates a plan and may store it in cache.
5. Subsequent executions can reuse that plan if they satisfy the DBMS's matching and reuse rules.

**Parameter sniffing itself is not a bug.** Inspecting parameter values at compile time usually helps the optimizer pick a better plan. The problem arises when a plan optimized for one value group is reused for another group with starkly different data characteristics.

### Example with a Stored Procedure in SQL Server

Suppose an application calls the following procedure:

```sql
CREATE OR ALTER PROCEDURE dbo.GetOrdersByStatus
    @Status varchar(20)
AS
BEGIN
    SET NOCOUNT ON;

    SELECT order_id, customer_id, created_at, total_amount
    FROM dbo.Orders
    WHERE status = @Status;
END;
```

If the procedure is first compiled with `@Status = 'REVIEW'`, the optimizer may estimate a small row count and pick an index seek paired with a nested loop or key lookup. When the procedure is later called with `@Status = 'COMPLETED'`, the cached plan may still be used even though actual rows are vastly higher. Accessing many rows through repeated lookups can be more expensive than a scan.

If the first compilation uses `COMPLETED`, a scan plan may fit the common value well yet be inefficient when `REVIEW` needs only a small number of rows. Call order can change which plan gets cached after a cache flush or recompile. That is why the same query can behave differently across environments or right after deployment.

### When Is a Plan Shared?

Not all textually similar SQL statements share a plan. Plan matching depends on the DBMS, statement form, parameterization, schema, metadata, session context, permissions, and relevant options. In SQL Server, for example, certain `SET` options, database context, or schema changes affect plan lookup and reuse. SQL strings with concatenated literals per value can also spawn many separate plans, increasing pressure on the plan cache.

When investigating, verify whether the plan is actually reused, what compile-time and runtime parameters were used, and any recompile reasons. Do not infer plan sharing merely because two SQL queries look alike.

## 3. Why Might the Optimizer Pick an Unsuitable Plan?

The optimizer does not test every plan against live data on each execution. It estimates row counts and costs using statistics, metadata, cardinality models, and DBMS assumptions. Several factors make accurate estimation difficult:

### Skewed Data Distributions

If one value occurs very frequently while many others are rare, an average estimate cannot represent both groups. Histograms in statistics can capture part of the distribution, though granularity is bounded by how the DBMS builds statistics.

### Multi-Column Correlations

Suppose a query filters on `tenant_id` and `status`. One tenant may have 95% of its orders in `COMPLETED`, while another tenant has 5%. If the optimizer assumes the two columns are independent, estimates for the combined predicate can be off. Multi-column or extended statistics can help in some DBMSs, though capabilities and usage vary.

### Stale or Missing Statistics

When data grows rapidly, distributions shift, or a new value becomes popular, old statistics fail to reflect current reality. Incomplete statistics also make it hard for the optimizer to distinguish rare values from common ones. Check update timestamps, sample sizes, and leading histogram columns as exposed by the DBMS.

### Type Conversions and Column Expressions

Mismatched casts or wrapping columns in functions can impair index usability and make estimation inaccurate. Check parameter types against column types, collations, implicit conversions, and expressions inside filter predicates.

### Index Limitations

An index that works well for a highly selective value can become expensive when a value returns many rows. Non-covering indexes can also trigger many lookups. The optimizer must balance index reads, table lookups, page counts, and memory; changing parameters shifts that balance point.

## 4. Distinguishing Parameter Sensitivity from Other Causes

Before making changes, prove that the performance gap is tied to parameter values and the chosen plan.

| Observation | Verification question |
|---|---|
| Same SQL pattern, differing runtimes | Do returned row counts differ? Are load, cache, and I/O comparable? |
| Plan changes after cache refresh | What parameter was used at compile time? Which plan was generated earlier? |
| Estimated rows differ from actual rows | Are statistics fresh and able to capture skew or correlation? |
| Re-running one value is faster | Is the new plan genuinely better, or did the data cache simply warm up? |
| Multiple plans for the same pattern | Is the DBMS intentionally generating multiple child plans or custom plans? |
| Slow under high concurrency | Are there lock waits, I/O bottlenecks, CPU saturation, memory grants, or connection pool waits? |

A useful test is to run representative values under identical conditions while collecting actual execution plans, estimated/actual row counts, logical reads, CPU, elapsed time, and relevant waits. If the system has Query Store or plan history, compare plans over time and across parameter groups.

Never flush the entire plan cache in production just to test a hypothesis. That can trigger a compile storm, spike CPU, and temporarily slow down many unrelated queries. Use a test environment, narrowly scoped actions, or DBMS-supported plan tracking mechanisms.

## 5. DBMS-Specific Mechanisms

Terminology and behavior differ across DBMSs. Do not apply a SQL Server solution directly onto PostgreSQL, Oracle, or MySQL.

### SQL Server: Parameter Sniffing and Plan Cache

SQL Server typically uses compile-time parameter values for cardinality estimation. For stored procedures or parameterized statements, plans can be cached and reused. This reduces compile overhead, yet a plan optimized for one value may perform poorly for another.

Remediation options include:

- **Update statistics and improve indexes:** fix inaccurate estimates or poor access paths before forcing plans.
- **`OPTION (RECOMPILE)`:** recompile the statement on every execution to optimize for current parameters. Useful for infrequent yet highly sensitive queries; the tradeoff is higher CPU and compile overhead.
- **`OPTIMIZE FOR`:** guide the optimizer toward a specific representative parameter value or a generic estimation strategy such as `OPTIMIZE FOR UNKNOWN`. Any chosen value must represent the target workload; plans may still underperform for other groups.
- **Query branching:** use separate branches for parameter groups with distinct characteristics, when groups are few, stable, and testable.
- **Parameter Sensitive Plan optimization:** on supported versions and compatibility levels, SQL Server can maintain multiple plan variants for different selectivity ranges rather than a single shared plan. Verify version support and actual runtime behavior.
- **Query Store:** track plan and performance history, pinpoint regressions, and evaluate adjustment impacts. Plan forcing or Query Store hints must be controlled and monitored because they can lock the system onto an outdated choice.

Example applying `OPTION (RECOMPILE)` to a single statement:

```sql
SELECT order_id, customer_id, created_at, total_amount
FROM dbo.Orders
WHERE status = @Status
OPTION (RECOMPILE);
```

Use it only after measuring compile cost and real benefit. If a statement executes thousands of times per second, compiling every time can shift the bottleneck to CPU.

### PostgreSQL: Custom Plan and Generic Plan

PostgreSQL distinguishes between a **custom plan** and a **generic plan** for prepared statements. A custom plan is planned using the specific parameter values of the execution; a generic plan does not depend on a specific value set and can be reused to save planning overhead.

Under the default setting `plan_cache_mode = auto`, PostgreSQL typically evaluates several initial custom plan executions and then compares estimated cost against a generic plan to decide whether to switch to the generic plan. Exact details can change across versions, so consult the documentation for your deployed version.

Illustrative example:

```sql
PREPARE orders_by_status(text) AS
SELECT order_id, customer_id, created_at, total_amount
FROM orders
WHERE status = $1;

EXPLAIN EXECUTE orders_by_status('REVIEW');
EXPLAIN EXECUTE orders_by_status('COMPLETED');
```

You can test strategies using `plan_cache_mode` in a test session or transaction:

```sql
SET plan_cache_mode = force_custom_plan;
EXPLAIN EXECUTE orders_by_status('REVIEW');

SET plan_cache_mode = force_generic_plan;
EXPLAIN EXECUTE orders_by_status('REVIEW');
```

`force_custom_plan` helps evaluate parameter-specific plan quality but increases planning cost. `force_generic_plan` helps test reuse benefits yet may overlook data skew. Never change system-wide settings based on one test query; measure against real workloads and connection scopes.

PostgreSQL can also use extended statistics for certain multi-column correlations. If combined filter predicates suffer estimation errors, check `ANALYZE`, histograms, and extended statistics before blaming generic plans.

### Oracle Database: Bind Peeking and Adaptive Cursor Sharing

Oracle supports bind variables to reduce statement re-parsing and improve cursor sharing. During a hard parse, **bind variable peeking** can inspect current bind values to estimate cardinality and choose a plan. If bind values vary widely in selectivity, sharing a single cursor can yield uneven performance.

**Adaptive Cursor Sharing** allows Oracle to detect when a cursor may not suit all bind values and, under appropriate conditions, create child cursors for different selectivity ranges. Statistics and histograms play a key role in modeling distributions. Inspect cursors, child cursors, bind sensitivity/bind awareness, and execution history using version-appropriate tools.

Do not abandon bind variables or force literals across all queries to avoid bind peeking. That drives up hard parses, CPU consumption, and cursor proliferation. Prioritize checking statistics, histograms, execution plans, and cursor sharing behavior; apply hints or configuration changes only with evidence.

### MySQL: Do Not Equate Prepared Statements with SQL Server Mechanics

MySQL supports prepared statements and metadata- or query-related caches, but you should not assume it shares the exact same parameter sniffing and plan-sharing model as SQL Server. Optimization behavior depends on version, protocol, statement type, and execution mode. When analyzing, use version-appropriate `EXPLAIN` or `EXPLAIN ANALYZE`, and check parameter types, statistics, indexes, and actual row counts. Do not apply SQL Server's `OPTION (RECOMPILE)`, `OPTIMIZE FOR`, or PostgreSQL's generic/custom plan assumptions to MySQL.

## 6. Step-by-Step Diagnostic Workflow

A repeatable workflow prevents tuning by guesswork:

1. **Identify the query pattern:** capture the query fingerprint or ID, involved tables, filter predicates, and parameterization form.
2. **Select representative values:** include common, rare, boundary, NULL (if valid), and differently distributed groups.
3. **Collect plans and parameters:** record compile-time values if exposed by the DBMS, runtime values, current plan, and plan history.
4. **Measure execution:** gather actual rows, estimated rows, logical/physical reads, CPU, elapsed time, memory grants, waits, and lookup counts where available.
5. **Inspect statistics:** check update timestamps, histogram detail, statistic columns, data skew, and predicate correlations.
6. **Inspect plan reuse:** verify whether plans are reused, recompiled, or have multiple variants, along with cache conditions.
7. **Compare under equivalent conditions:** same data, load, cache state, configuration, and concurrency.
8. **Formulate a hypothesis and test one change:** update statistics, adjust an index, split branches, or apply controlled plan strategy changes.
9. **Re-measure and watch for regressions:** compare across all value groups and any other queries that could be affected.

### Selecting Representative Test Values

Do not test only an average value. For skewed data, a test suite should cover:

| Group | Purpose |
|---|---|
| Very common values | Test the plan when processing many rows |
| Very rare values | Verify ability to exploit index seeks or selective access paths |
| Typical/median values | Evaluate performance for the group driving most workload |
| Newly added or fast-growing values | Detect statistics lagging behind current distribution |
| Values correlated with other columns | Catch estimation errors in combined predicates |
| `NULL` or boundary values | Verify semantics and plan branches where business rules allow |

Choose values based on real frequency and impact, while ensuring test data never exposes sensitive user information.

## 7. Remediation Strategies and Tradeoffs

No single fix works for every query. The table below guides choosing an experiment direction:

| Strategy | When to consider | Costs or risks |
|---|---|---|
| Update or add statistics | Estimates fail due to stale, missing, or unrepresentative stats | Collection consumes resources; stats still have limits and may need maintenance scheduling |
| Redesign indexes | One value group has an inefficient path or excessive lookups | Storage overhead, write penalty, and index maintenance |
| Split query by value group | A few distinct, stable selectivity regimes exist | Increases SQL complexity and branch testing surface |
| Selective recompilation | Values vary widely and custom-plan gains outweigh compile cost | Increases CPU, compile latency, and load under high concurrency |
| Use a generic/shared plan | Values perform acceptably with one balanced plan | May underperform for extreme rare or extreme common groups |
| Force or pin a plan | A proven stable plan exists and short-term regression control is needed | Easily becomes stale as data, schema, or load shifts |
| Multi-plan optimization mechanisms | DBMS supports it and queries span distinct selectivity regions | Extra memory usage and need to monitor plan classification/switching |

### Fix Statistics Before Forcing Plans

If estimated rows deviate sharply from actual rows, verify statistics and data types first. In SQL Server, inspect histograms, statistics dates, sampling, and statistic columns. In PostgreSQL, inspect `ANALYZE`, `pg_stats`, and extended statistics when correlations exist. In Oracle, inspect optimizer statistics, histograms, and cursor states. Each DBMS collects and interprets these differently.

Do not increase statistics update frequency mechanically. Overly frequent collection burns I/O and CPU, whereas slow-changing workloads do not need constant refreshes. Base update schedules on data churn rate and observed estimation drift.

### Branching by Selectivity

If two clear parameter regimes exist, consider separate queries or execution branches. For instance, rare values use a selective index query while common values use a path suited to high row counts. Verify that branching criteria remain stable and never alter business results.

Do not branch just because of a single slow execution. Having many groups, continuous distributions, or shifting thresholds makes code hard to maintain and multiplies plans to monitor.

### Using Recompile or Hints with Strict Limits

Recompilation or hints can solve a specific case, yet they can also mask root causes. Before applying them, measure compile cost, execution rate, concurrency, distinct parameter count, and overall workload impact. Prefer the narrowest scope possible, and document the rationale, removal criteria, and monitoring plan.

## 8. Evaluating Results After Adjustment

An adjustment is helpful only if it improves service quality across a representative workload. Do not measure latency for only one parameter value. Test common, rare, average groups, and related queries.

Metrics to compare before and after:

- Median, p95, and p99 execution times by parameter group.
- Estimated rows versus actual rows.
- Logical reads, physical reads, CPU, elapsed time, and lookup counts.
- Compile cost, recompile counts, and plan cache utilization.
- Memory grants, spills, waits, and contention under concurrent load.
- Throughput, error rate, and system-wide resource consumption.

Testing should cover both warm-cache runs and startup/recompilation scenarios if those happen in operations. Keep DBMS version, configuration, data, and load constant. When possible, repeat multiple times and record variance.

Illustrative evaluation example:

| Parameter group | Before change | After change | Notes |
|---|---:|---:|---|
| Rare | 12 ms | 8 ms | Improved |
| Average | 40 ms | 25 ms | Improved |
| Common | 1,800 ms | 620 ms | Substantial improvement |
| Compile cost | 2 ms/call, infrequent | 2 ms/call, every call | Must assess overall CPU load |

These figures are illustrative only. In a real system, if one group's latency drops while CPU spikes from constant compilation, weigh the tradeoff carefully. If p99 or throughput of another workload degrades, the change may have merely shifted the bottleneck elsewhere.

## 9. Common Mistakes

1. **Treating parameter sniffing as always a bug:** optimizing for parameters generally selects better plans; the issue is reusing a plan for an incompatible group.
2. **Testing only one parameter value:** fails to uncover data skew and regressions across groups.
3. **Clearing the plan cache to treat symptoms:** can trigger mass recompilations and spike system load.
4. **Adding `RECOMPILE` to every query:** CPU and compile cost can outweigh any gains.
5. **Pinning a fixed plan permanently:** today's good plan can turn bad as data or traffic changes.
6. **Ignoring statistics and data types:** cardinality errors may be the underlying root cause.
7. **Equating mechanisms across DBMSs:** SQL Server, PostgreSQL, and Oracle differ in bind handling, plan caches, and multi-plan features.
8. **Looking only at elapsed time:** omitting logical reads, CPU, waits, and throughput yields incomplete conclusions.
9. **Skipping concurrent load tests:** recompiles, memory grants, or plan cache contention behave differently under concurrency.
10. **Failing to monitor after rollout:** shifting data distributions can make plans unsuitable again.

## 10. Checklist for Investigating Parameter Sensitivity

- [ ] Identified query fingerprint, parameterization method, DBMS, and version.
- [ ] Selected common, rare, average, and correlated parameter values.
- [ ] Collected actual plans, estimated rows, actual rows, and runtime parameters.
- [ ] Verified whether plans are reused, recompiled, or have multiple variants.
- [ ] Checked statistics, histograms, data types, and relevant indexes.
- [ ] Ruled out causes like locks, I/O, CPU, cold caches, and connection pools.
- [ ] Chose an intervention aligned with the active DBMS's mechanisms.
- [ ] Measured compile cost, logical reads, CPU, latency percentiles, and throughput.
- [ ] Tested across all value groups and concurrent workloads before deployment.
- [ ] Established regression monitoring and criteria to remove temporary hints or settings.

Parameter sensitivity occurs when input values correspond to data characteristics divergent enough to demand different access plans. Parameter sniffing and plan reuse can improve performance by cutting optimization cost, yet can also cause a plan suited to one value to underperform on another. Verify using statistics, execution plans, and representative load; then pick a solution suited to SQL Server, PostgreSQL, Oracle, or whichever DBMS you operate. Every change must be evaluated across all parameter groups alongside resource cost and system stability.

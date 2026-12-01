# Cached Plans, Recompilation, and Planning Cost

## Lesson Objectives

Before executing a SQL statement, the database management system must parse syntax, resolve data objects, evaluate access paths, and choose an execution plan. This work consumes CPU and memory. To avoid repeating this work, many DBMSs cache generated plans and reuse them on subsequent executions. However, a cached plan may no longer fit current data, statistics, or parameter values. When that happens, the DBMS may recompile automatically or need guidance to produce a different plan.

In the **Query Optimizer** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains how the plan cache works, why plans are invalidated, the tradeoff between reuse and recompilation, and how to measure planning cost. The module trains a database performance tuning approach based on workload measurement, execution plans, statistics, and data access mechanisms; therefore, evaluate both planning time and execution time before changing configuration or SQL.

After this lesson, you will be able to:

- Describe the main phases from a SQL statement to an execution plan.
- Distinguish plan cache from data cache and query result cache.
- Explain when a plan can be reused, invalidated, or recompiled.
- Recognize the risk of a plan mismatching parameter values and data distribution.
- Measure parse/compile/plan cost, execution time, and plan reuse levels.
- Choose an appropriate balance among plan reuse, statement parameterization, and selective recompilation.

## 1. From SQL Statement to Execution Plan

When receiving a SQL statement, the DBMS generally performs several logical steps. Exact naming and detailed ordering vary across products, though the core idea is similar:

1. **Parsing:** verify whether the statement conforms to SQL grammar and construct an internal representation.
2. **Name resolution and semantic checking:** resolve tables, columns, functions, data types, access permissions, and referenced objects.
3. **Query rewrite:** apply transformation rules, view expansion, or expression normalization according to the DBMS's rules.
4. **Optimization/planning:** evaluate access paths, indexes, join orders, join algorithms, sorting, and aggregation; estimate cost using statistics and a cost model.
5. **Execution plan generation:** build the structure that the execution engine uses to read, filter, join, update, and return data.

These steps may be merged or iterated inside the engine. What matters for tuning is distinguishing **plan creation cost** from **plan execution cost**. One statement may plan very quickly yet execute slowly because it scans too much data; another statement may execute quickly yet spend a major share of time parsing and optimizing because it is called tens of thousands of times with constantly varying SQL text.

### 1.1. Planning Cost vs. Execution Cost

| Component | Includes | Diagnostic question |
|---|---|---|
| Parse/compile/plan | Parsing the statement, resolving objects, optimizing, and generating the plan | Is a plan rebuilt on every call? Are there too many SQL text variants? |
| Execution | Reading/writing data, filtering, joining, sorting, aggregating, returning results | Does the plan access too many rows or use resources inefficiently? |
| Wait time | Waiting for locks, I/O, log, memory, network, or other resources during processing | What is the session waiting on, and who or which resource causes the wait? |
| Client/application | Waiting for the application to send parameters, consume results, or process data | Does application-side timing include time outside the database? |

Never take total application-side duration and treat it as planning time. Nor should you treat the `cost` field in a plan as actual milliseconds. Cost is an optimizer model estimate, primarily useful for comparing alternatives within the same context.

### 1.2. Hard Parse, Soft Parse, and DBMS-Specific Terminology

Some DBMSs, especially in Oracle documentation, use the terms **hard parse** and **soft parse**:

- A hard parse generally refers to parsing and optimizing a statement to build a new cursor/plan, at higher cost.
- A soft parse generally refers to finding a matching cursor for reuse, avoiding most re-optimization work.

Other DBMSs have their own terms and mechanisms. SQL Server speaks of the plan cache and compile/recompile; PostgreSQL has prepared statements with custom plans or generic plans; MySQL has prepared statements and re-preparation when dependent metadata changes. Do not assume that one product's cache terminology or rules carry over identically to another product.

## 2. Why Are Plans Cached?

The plan cache stores information needed for the DBMS to reuse a statement's plan when conditions match. This reduces repeated parsing, checking, and optimization work. The benefit is typically clearest in OLTP workloads with many short, frequently executed statements of stable structure.

For example, an application runs a query fetching orders by customer ID thousands of times per minute. If each call sends a different SQL string merely because `customer_id` is concatenated directly into the text, the engine may have to process many distinct statement variants. Parameterization keeps the SQL text stable and enables plan or prepared statement reuse.

```sql
-- Pattern to avoid: concatenating literal values into SQL text:
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = 101;

-- Parameterized structure (exact placeholder depends on driver/DBMS):
SELECT order_id, status, created_at
FROM orders
WHERE customer_id = ?;
```

The second snippet illustrates a common driver-level placeholder. Actual syntax may be `$1` in PostgreSQL, `@CustomerId` in SQL Server, or whatever placeholder the client library supports. Applications should pass values via the driver's parameter API rather than string concatenation. Parameterization also reduces SQL injection risk and improves statement reuse.

### 2.1. Plan Cache Is Not Result Cache

Several types of caches are commonly confused:

| Cache type | What does it store? | When reused |
|---|---|---|
| Plan cache | Execution plan or structure of a SQL statement | The engine still reads data and computes results against current data state |
| Data/buffer cache | Data pages or blocks read from storage | The engine can serve pages from memory instead of reading from disk again |
| Result/query cache (if supported by product) | Results of a query under specific mechanisms and conditions | May return cached results while valid; many engines do not provide a general query result cache |

Reusing a plan does not mean reusing stale results. If an order just changed status, a query executed with a cached plan still reads data in accordance with the current transaction's consistency rules.

### 2.2. Conditions for Recognizing a Reusable Plan

The engine must decide whether a new statement is compatible with an existing cache entry. Depending on the product, factors may include:

- SQL text or normalized representation.
- Parameter types and binding method.
- Database, schema, owner, and name resolution context.
- Access permissions and dependent objects.
- Session settings that affect semantics or optimization.
- Schema version, indexes, statistics, or related metadata.

Thus, changing only a parameter value does not necessarily invalidate a cached plan; conversely, two visually identical SQL statements may not share a plan if their context or parameter types differ. Check the exact rules for the DBMS and version in use.

## 3. When Is a Plan Invalidated or Recompiled?

A plan is built on a set of assumptions about data structure, statistics, indexes, parameters, and execution environment. When key assumptions change, the old plan may become invalid or untrustworthy. The engine may mark the plan invalid, re-plan automatically on the next run, or create a new plan version.

Common causes include:

1. **Schema or dependent object changes:** adding/dropping/altering columns, modifying tables, views, functions, or objects referenced by the SQL.
2. **Index changes:** creating, dropping, or altering indexes can change the access paths available to the optimizer.
3. **Statistics changes:** updating statistics or significant data distribution shifts can trigger re-evaluation of the plan.
4. **Context or setting changes:** certain session options, permissions, schemas, or configuration parameters affect reusability.
5. **Internal engine mechanisms:** cache eviction under memory pressure, new plan versions being created, or prepared statements being re-prepared after metadata changes.

Not every data modification forces recompilation. If every `INSERT` forced all plans touching that table to recompile, the plan cache would lose nearly all value. Engines generally distinguish ordinary data modifications from metadata or statistics changes significant enough to affect plans. Evaluation rules and invalidation thresholds vary by product.

### 3.1. Recompilation Has a Cost

Recompilation can yield a better plan, but it also consumes CPU and time. If a short SQL statement runs at very high frequency and is constantly recompiled, cumulative planning cost can become substantial. In a high-concurrency system, many statements compiling simultaneously can cause CPU spikes or contention on cache management structures.

Conversely, holding onto a plan for too long after statistics or access conditions have changed can increase execution time. Balance both cost components:

\[
T_{total} = T_{planning} + T_{execution} + T_{waiting}
\]

This is a conceptual decomposition for reasoning. Actual DBMS metrics may measure or report components differently; application latency may also include network and client processing time.

## 4. Parameter-Sensitive Plans

A major reason a reused plan exhibits wildly varying performance is **parameter sensitivity**: different parameter values can select vastly different volumes of data.

Suppose `orders` has 100 million rows. Most customers have only dozens of orders, while one large customer has millions of orders. The following query keeps the same structure while parameter selectivity differs sharply:

```sql
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = :customer_id;
```

For a small customer, using an index seek/lookup and reading a few rows is efficient. For a very large customer, a sequential scan or a different access method may be cheaper. If the engine chooses a plan based on one parameter value and reuses it for all values, certain calls can become abnormally slow.

### 4.1. Parameter Sniffing and Plan Reuse

Some engines inspect parameter values at compile time to estimate row counts and select a plan. In SQL Server, this behavior is commonly called parameter sniffing. If the first compilation encounters a rare value, the plan may be optimized for very few rows; later, that same plan is reused for a common value and processes far more rows than expected. The reverse can also happen.

Do not assume parameter sniffing is always bad. When data distribution is fairly uniform or the workload has stable parameter patterns, optimizing with actual parameter values generally produces better plans. Problems arise when selectivity varies widely yet a single plan is used for all cases.

### 4.2. How to Identify It

- Compare execution times of the same SQL across different parameter value groups.
- Inspect the actual plan, estimated rows, and actual rows at each operator.
- Check plan history to see whether plan changes coincide with performance regressions.
- Review column statistics and histograms, distribution skew, distinct value counts, and column correlations.
- Check whether a single plan is shared across parameter groups with vastly different selectivities.

Do not jump to conclusions from one slow run. Data cache state, concurrency, locks, I/O, and factors outside the plan can give the same SQL different runtimes.

## 5. Remediation Options and Tradeoffs

No single cache or recompile policy fits every workload. Decisions must rely on evidence and blast radius.

| Approach | When it may help | Costs/risks to consider |
|---|---|---|
| Parameterize SQL | Many statements differ only in literal values; want fewer SQL variants and better prepared statement/plan cache use | Parameter types, schema context, and data distribution can still affect plans |
| Reuse plans | Query structure is stable and one plan performs well across primary parameter groups | A single plan may not fit all selectivities |
| Selective recompilation | Parameters vary widely or cached plans go stale and need optimization for current values | Higher CPU and planning latency; can cause a compile storm if applied broadly |
| Split queries by business segment | Parameter groups exhibit starkly different data behavior | More SQL statements and maintenance cost; must choose sensible segmentation thresholds |
| Improve statistics | Row estimates are wrong due to stale, missing, or unrepresentative statistics | Collecting statistics consumes resources and can shift plans for many queries |
| Adjust indexes or data model | Current access paths do not match the workload | Increases storage, write overhead, maintenance, and may affect other plans |

### 5.1. Parameterize Before Thinking About Clearing the Cache

If an application constructs SQL by concatenating values into strings, it can generate many nearly identical statements:

```sql
SELECT * FROM orders WHERE customer_id = 101;
SELECT * FROM orders WHERE customer_id = 102;
SELECT * FROM orders WHERE customer_id = 103;
```

Parameterization keeps the statement stable:

```sql
SELECT *
FROM orders
WHERE customer_id = @CustomerId;
```

The placeholder above illustrates SQL Server style. In application code, use prepared statements or the driver's parameter binding API. Never substitute parameters by manual string concatenation.

Parameterization can increase plan reuse, yet it also surfaces parameter sensitivity. After parameterizing, test plans across representative parameter groups instead of assuming reuse automatically makes every run faster.

### 5.2. Statement-Level Recompile Instead of System-Wide Flush

Once you identify a SQL statement with a bad plan due to varying parameters, some DBMSs provide a statement- or procedure-level recompile option. For example, in SQL Server:

```sql
SELECT order_id, created_at, status
FROM dbo.Orders
WHERE customer_id = @CustomerId
OPTION (RECOMPILE);
```

This option forces recompilation for each execution, letting the optimizer consider the current parameter value. It can fix parameter-sensitive queries, but adds compile overhead on every call. Use it only after measuring and comparing total compile-plus-execution time under representative load.

Other DBMSs have different or analogous mechanisms. For example, PostgreSQL lets you control custom/generic plan selection for prepared statements via `plan_cache_mode` in supported versions. Never port SQL Server syntax or assumptions directly onto PostgreSQL, MySQL, or Oracle.

### 5.3. Avoid Clearing the Entire Plan Cache as a Routine Fix

Clearing the cache system-wide evicts healthy plans that are actively reused. Afterward, many queries must re-parse and recompile, creating extra CPU load and latency spikes while the cache warms up. It also destroys diagnostic context needed to identify which plan actually caused the problem.

When dealing with a bad plan, prioritize identifying the specific SQL or plan, inspecting history, and using the narrowest control mechanism the DBMS supports. Only perform broad actions through operational change procedures after assessing impact.

## 6. Example: Observing Prepared Plans in PostgreSQL

PostgreSQL supports prepared statements within a session. For example:

```sql
PREPARE orders_by_customer(bigint) AS
SELECT order_id, created_at, status
FROM orders
WHERE customer_id = $1;

EXPLAIN EXECUTE orders_by_customer(42);
```

A prepared statement's plan can be a **custom plan** (planned using the specific parameter values) or a **generic plan** (independent of specific values). On PostgreSQL versions supporting `plan_cache_mode`, you can compare both modes in a test environment:

```sql
SET plan_cache_mode = force_custom_plan;
EXPLAIN EXECUTE orders_by_customer(42);

SET plan_cache_mode = force_generic_plan;
EXPLAIN EXECUTE orders_by_customer(42);
```

Repeat with values representing small and large customer groups. Compare plan structure, estimated rows, chosen indexes, and execution time. `force_custom_plan` can raise planning cost; `force_generic_plan` may pick a suboptimal plan for certain parameters. Do not force a global setting based on a single test query.

Plain `EXPLAIN` shows the estimated plan and cost without executing the query. To measure actual runtime and row counts, use `EXPLAIN (ANALYZE, BUFFERS)` on read queries in a test environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
EXECUTE orders_by_customer(42);
```

`ANALYZE` actually executes the statement. For `UPDATE`, `DELETE`, or side-effecting statements, carefully control transactions and test data; never run them casually on production. `Planning Time` and `Execution Time` in the output help separate those two components within PostgreSQL's measurement scope.

Once comparison finishes, deallocate the prepared statement and reset the session setting to default:

```sql
DEALLOCATE orders_by_customer;
RESET plan_cache_mode;
```

## 7. Example: Measuring Compile and Execution in SQL Server

SQL Server provides `SET STATISTICS TIME ON` to display parse/compile time and execution time in the Messages output:

```sql
SET STATISTICS TIME ON;

DECLARE @CustomerId int = 42;

SELECT order_id, created_at, status
FROM dbo.Orders
WHERE customer_id = @CustomerId;

SET STATISTICS TIME OFF;
```

To observe performance history, combine Query Store (if enabled and properly configured), actual execution plans, and DMVs such as `sys.dm_exec_query_stats` or `sys.dm_exec_cached_plans`. DMVs typically reflect the current cache or cumulative metrics since a plan entered cache; they do not replace long-term historical monitoring. DMV access depends on version and server permissions.

When evaluating a query, record compile time, execution CPU/time, logical reads, physical reads, execution count, and plan handle separately. A statement that compiles fast yet does millions of logical reads needs execution tuning; a statement that executes fast yet compiles on every high-frequency call may need invocation and reuse fixes.

## 8. Measurement and Diagnostic Workflow

Apply this workflow when a query appears slow or planning cost rises:

**Step 1 — Characterize workload.** Record the SQL text, call frequency, number of variants, parameter types, common value groups, concurrency level, and SLA. Identify whether the query belongs to OLTP, OLAP, or mixed load.

**Step 2 — Separate timing components.** Collect parse/compile/plan time, execution time, CPU time, wait time, and application-layer time using the engine's tools. Check whether metrics represent averages, cumulative totals, or percentiles.

**Step 3 — Measure reuse.** Check compile/recompile counts, cache hits, or executions per plan if exposed by the engine. Look for SQL variants caused by literals, mismatched parameter types, or differing contexts.

**Step 4 — Compare plans across parameters.** Run with values representing small, medium, and large data slices. Compare estimated rows with actual rows, access paths, join strategies, sorts/hashes, page reads, and resource consumption.

**Step 5 — Check invalidation reasons.** Correlate recompile timestamps with schema, index, statistics, configuration, permission, or cache eviction events. Do not guess from a single new compilation.

**Step 6 — Test one controlled change.** Options include parameterizing, updating appropriate statistics, tuning SQL/indexes, or testing narrowly scoped recompilation. Change only one factor at a time to isolate effects.

**Step 7 — Re-measure under identical conditions.** Compare combined planning and execution cost, p95/p99, CPU, logical/physical reads, wait events, throughput, and impact on other statements. Repeat enough times to avoid drawing conclusions from noisy single samples.

### 8.1. Symptom Interpretation Table

| Symptom | Likely areas to check | Next investigation direction |
|---|---|---|
| High compile time, short execution | Complex SQL, too many variants, continuous compile/recompile | Count compilations, check parameterization, cache churn, and call rate |
| Low compile time, high execution | Poor data access plan, wrong statistics, I/O, or blocking | Inspect actual plan, estimated/actual rows, buffers, wait events |
| Same SQL sometimes fast, sometimes very slow by parameter | Parameter sensitivity or cache/load differences | Compare plans and parameter groups; rule out blocking, cache, and background load |
| Recompiles spike after DDL or stats update | Dependent plans invalidated or estimates shifted | Correlate change history and new plans |
| Many nearly identical plans in cache | Differing SQL text/context or multiple plan versions | Investigate cache fragmentation causes; do not flush cache immediately |
| CPU and latency jump after clearing cache | Many queries forced to recompile while cache warms up | Let cache recover naturally, monitor compile rate and load |

## 9. Common Misconceptions

- **"The plan cache stores query results."** Usually it stores plans; data is still read and evaluated against current state.
- **"Identical SQL always uses the same plan."** Context, parameter types, permissions, schema, settings, and engine rules can produce distinct cache entries.
- **"Recompiling is always better."** A fresh plan may fit better, but compilation costs CPU and can add significant load under high call rates.
- **"Reusing a plan is always better."** A shared plan can perform poorly for parameter groups with sharply different selectivity.
- **"Cost is runtime in milliseconds."** Cost is an optimizer estimate, not a wall-clock measurement.
- **"If compilations are high, clear the whole cache."** Find the compilation cause and statement scope first; flushing cache can trigger a system-wide compilation wave.
- **"Testing one parameter value is enough."** A single value cannot represent data distribution and workload behavior.
- **"Recompile fixes every slow query."** If the bottleneck is I/O, locking, missing indexes, slow client consumption, or returning too much data, recompiling may not help.

## 10. Plan Cache and Recompile Review Checklist

- [ ] Identified SQL statement, call frequency, concurrency level, and representative parameter groups.
- [ ] Separated parse/compile/plan cost from execution and wait time using engine tools.
- [ ] Checked whether SQL is parameterized and whether unnecessary variants are generated.
- [ ] Determined whether plans are reused, invalidated, or recompiled frequently.
- [ ] Correlated recompile timing with schema, index, statistics, and cache events.
- [ ] Compared actual plans and estimated/actual rows across different parameter groups.
- [ ] Checked impact on compile CPU, cache churn, and plan cache memory.
- [ ] Tested a narrowly scoped change and documented test conditions.
- [ ] Re-measured p95/p99, compile time, execution time, CPU, I/O, waits, and throughput.
- [ ] Verified that improving the target SQL did not noticeably degrade other workloads.

## Conclusion

Cached execution plans reduce repeated parsing and optimization overhead. When schemas, statistics, metadata, or relevant contexts change, the DBMS can invalidate and regenerate plans. Plan reuse saves planning cost, yet a single plan may fail to fit all parameter values when data is skewed.

To tune effectively, measure planning, execution, and wait costs separately; inspect reuse levels, recompilation causes, and plan suitability across parameter groups. Parameterization, updating statistics, query tuning, and selective recompilation are all tools with tradeoffs. Draw conclusions only after comparing representative data, identical load conditions, and before/after performance metrics.

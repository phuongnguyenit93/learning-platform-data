# Diagnosing Discrepancies Between Estimated Rows and Actual Rows

The optimizer must predict how many rows will flow through each step of a query before choosing how to read data, join order, combining algorithms, and the amount of memory required. When actual row counts diverge widely from estimated row counts, the plan can end up doing far more work than expected: a Nested Loop iterates too many times, a Hash Join requires multiple batches, a Sort spills to disk, or the query reads far more data than predicted.

In database performance tuning, a discrepancy between **estimated rows** and **actual rows** is one of the most important clues for diagnosing inefficient plans. However, not every discrepancy causes a problem, and not every slow query stems from statistics. You must locate the exact first node with a discrepancy, understand how data is filtered and joined, and then verify your hypothesis using statistics, actual execution plans, and measurements under appropriate load.

## 1. What Are Estimated Rows and Actual Rows?

**Estimated rows** is the number of rows the optimizer predicts an operator will emit in a plan. This prediction is computed from statistics, query predicates, constraints, parameters, and the DBMS's estimation model.

**Actual rows** is the number of rows the operator actually emitted when the statement ran and the tooling captured the actual execution plan. This value depends on data at execution time, input parameters, and execution conditions.

For example, a query filtering `orders` by `status = 'OPEN'` has:

```text
Index Scan on orders
  estimated rows = 100
  actual rows    = 25,000
```

The optimizer predicted 100 rows, yet the operator actually emitted 25,000 rows—250 times higher. If this operator feeds into a join, upstream steps may have to process far more data than expected.

Estimated rows are a prediction, not a guarantee. Nor do actual rows explain the cause by themselves: they show what happened in the measured run, while finding the reason requires reading child nodes, filter predicates, statistics, and query context.

## 2. Why Does Cardinality Misestimation Affect Plans?

Cardinality is the number of rows at a point in a plan, such as after a scan, filter, join, or aggregate. The optimizer uses cardinality to estimate cost and compare execution alternatives.

Decisions easily affected include:

- **Join order:** the optimizer may start from the table predicted to be smallest. If that table is actually much larger, the join order can produce huge intermediate sets.
- **Nested Loop:** if the outer branch has more rows than expected, the inner branch may be invoked thousands or millions of times.
- **Hash Join:** if the input is larger than predicted, the hash table may require more memory, split into multiple batches, or even write temporary data to disk.
- **Sort and Aggregate:** more rows or wider rows than expected increase required memory, sorting duration, and spill likelihood.
- **Parallel execution:** underestimation can prevent the optimizer from choosing parallelism when beneficial; overestimation can also introduce unnecessary coordination overhead.
- **Index or scan choice:** if the returned row ratio is mispredicted, the optimizer may misjudge index access versus sequential scan.

For example, a Nested Loop can be very efficient when the outer branch returns 20 rows and each inner lookup reads only a few rows. If the outer branch actually returns 200,000 rows, the same plan can generate a massive number of accesses. A misestimation at the initial scan node can be the root cause of high cost at an upstream join node.

## 3. Reading Plans Bottom-Up and Finding the First Misestimated Node

When investigating, start from leaf nodes and follow the data upward to the root node. For each operator, record:

1. Estimated rows.
2. Actual rows.
3. Execution count or `loops`.
4. Access predicates and filter predicates.
5. Timing, buffers/I/O, rows removed by filter, and signs of temporary storage usage if exposed by the tool.

The first node with a large discrepancy usually deserves more attention than an upstream node merely reflecting errors accumulated from its inputs. For example:

```text
Hash Join  (estimated rows=500, actual rows=48,000)
  -> Seq Scan on customers
       (estimated rows=100, actual rows=12,000)
       Filter: region = 'NORTH'
  -> Index Scan on orders
       (estimated rows=50,000, actual rows=52,000)
       Index Cond: customer_id = customers.id
```

In this example, the estimate for `orders` is relatively close to reality. The major discrepancy already appeared at `customers`: the optimizer predicted 100 rows after the `region` condition, whereas there are actually 12,000 rows. The Hash Join receives a larger input than expected and produces more output than predicted. Investigate statistics and the distribution of `customers.region` before concluding the join algorithm is the root cause.

### Do Not Look Only at the Root Node

The root node shows the overall discrepancy of the result, but usually does not show where it began. If a filter misestimates and subsequent joins multiply row counts further, fixing only the join step can mask the real cause. Find the first node from the bottom up where estimated rows diverge significantly from actual rows.

### Distinguishing Single-Node Error from Propagated Error

A parent operator can be wrong because one or more child operators returned a different row count than predicted. If child nodes are all close to accurate yet the join estimate is still wrong, investigate how the relationship between the two inputs is estimated, join key uniqueness, duplicate keys, and constraints. For a join, output row count depends not only on the row counts of the two tables, but also on matching key counts and how many times each key appears.

## 4. Quantifying the Discrepancy

You can use the ratio between actual rows and estimated rows to screen nodes worth investigating:

\[
R=\frac{\text{Actual rows}}{\text{Estimated rows}}
\]

- `R` greater than 1: more actual rows than predicted.
- `R` less than 1: fewer actual rows than predicted.
- `R` close to 1: prediction relatively close.

For example, if estimated rows = 400 and actual rows = 20,000, then `R = 50`, meaning actuals are 50x the estimate. If estimated rows = 40,000 and actual rows = 800, then `R = 0.02`, meaning actuals are only 2% of the prediction.

When estimated rows can be 0 or very small, a simple ratio becomes hard to interpret. You can use absolute error, logarithmic error, or order-of-magnitude discrepancy indicators. A metric commonly used in optimizer research is Q-error:

\[
Q=\max\left(\frac{E}{A},\frac{A}{E}\right)
\]

Where `E` is estimated cardinality and `A` is actual cardinality; this formula requires a convention for handling zero values to avoid division by zero. Q-error equals 1 when the estimate matches exactly, and grows larger as the multiplicative error increases. This is a quantitative indicator, not a substitute for checking absolute row counts and operator costs.

No single error threshold fits every system. A 10x error at a node returning only 1 row may matter far less than a 2x error at a node processing tens of millions of records. Combine the error ratio with row counts, loop counts, duration, I/O, and the node's position in the tree.

## 5. Properly Understanding `loops` and Actual Rows

Some tools display the average row count per execution when an operator runs multiple iterations. In PostgreSQL, when `loops` is greater than 1, `actual rows` and `actual time` are typically displayed as averages per loop. Therefore, to estimate the total rows emitted across all loops, multiply `actual rows × loops`; keep in mind displayed figures may be rounded.

Example:

```text
Nested Loop  (actual rows=10,000 loops=1)
  -> Index Scan on customers
       (actual rows=5,000 loops=1)
  -> Index Scan on orders_customer_idx
       (actual rows=2 loops=5,000)
```

The inner branch returns an average of 2 rows per loop and runs 5,000 loops, emitting roughly 10,000 rows in total. Looking only at `actual rows=2`, a reader might underestimate the inner branch's work. When comparing estimated and actual rows, verify whether your tool reports estimated rows per execution or in total, and apply a consistent convention.

A high loop count does not automatically prove a plan is bad. If each loop is a cheap index lookup and the outer branch is small, a Nested Loop can be a good choice. If each loop must scan a large data region, total work can be very high. Evaluate operator type, loop count, data volume read, and duration together.

## 6. Common Cause Categories for Discrepancies

### 6.1. Stale or Unrepresentative Statistics

Statistics may no longer reflect the data after new loads, bulk deletes, migrations, or distribution shifts. A table growing severalfold without updated statistics can cause the optimizer to underpredict row counts. For tables with heavily skewed values, small samples can miss common values or anomalous data regions.

Check the statistics collection timestamp, sampled row count, current row count, auto-update mechanisms, and data churn rate. Updating statistics must follow the DBMS's mechanisms; do not assume an `ANALYZE` command has identical behavior or scope across all products.

### 6.2. Skewed Data Distributions and Most Common Values

NDV indicates how many distinct values exist, but does not tell how often each value appears. If the optimizer assumes values are uniformly distributed, it may underestimate a common value or overestimate a rare value.

For example, the `status` column has 5 distinct values. One value `ACTIVE` accounts for 85% of rows, while the remaining four share 15%. A uniform assumption predicts 20% per value, leading to a large discrepancy for `status = 'ACTIVE'`.

Inspect MCV (most common values) statistics, histograms, and actual selectivity of the queried value. If the skewed distribution shifts frequently, evaluate statistics update cadence and how the optimizer models values outside the MCV list.

### 6.3. Correlation Across Multiple Columns

The optimizer may estimate each predicate separately and combine them under the independence assumption. Yet business columns are often related: `country_code` and `postal_code`, `status` and `closed_at`, `tenant_id` and `region_id`, or `priority` and `assigned_to`.

Example:

```sql
SELECT ticket_id
FROM tickets
WHERE priority = 'URGENT'
  AND assigned_to IS NULL;
```

If 8% of tickets are urgent and 25% of tickets are unassigned, the independence assumption predicts 2% of the entire table satisfies both conditions. Yet if 60% of urgent tickets are unassigned, the actual combined share is 4.8% of the table. The discrepancy can exceed 2x.

Check multi-column statistics or extended statistics if supported by the DBMS. In PostgreSQL, extended statistics can describe combination NDV, column dependencies, and common value combinations. They improve certain estimates, though they do not model every relationship or apply to every expression form.

### 6.4. Histograms and Range Predicates

Conditions such as `created_at >= ...`, `price BETWEEN ...`, or `score > ...` depend on value distributions. If a histogram is too coarse, data clusters in specific intervals, or many new values fall outside the statistics bounds, estimates can be wrong.

Check histogram bounds, bucket counts, out-of-range values, and how the DBMS handles newly inserted values. Raising the statistics target or sampling level can describe details better, while also increasing collection and storage overhead.

### 6.5. NULLs and Three-Valued Logic

Conditions like `column IS NULL` or `column IS NOT NULL` depend on the NULL fraction. For standard equality comparisons, rows with NULL do not match under SQL logic. If the NULL fraction changes significantly while statistics remain un-updated, post-filter row counts can be mispredicted.

Check `null_frac`, business rules around NULLs, and the difference between `COUNT(*)` and `COUNT(column)`. Do not treat NULL as a default value or an empty string.

### 6.6. Joins, Duplicate Keys, and Constraints

Join estimation depends on row counts on each side, join key NDV, duplicate counts, and unique/foreign key constraints. If one side is assumed unique yet actually has many duplicate records, the join output can be larger than predicted.

Verify `PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY` constraints, duplicate keys, NULLs in join keys, and whether join conditions apply functions or type casts. A join using mismatched data types or expressions can prevent the optimizer from using expected statistics and indexes.

### 6.7. Expressions, Type Casts, and Functions on Columns

Predicates such as `LOWER(email) = ...`, `DATE(created_at) = ...`, or comparisons between different data types can prevent base-column statistics from describing the filtered expression accurately. Depending on the DBMS, the optimizer may be unable to use standard indexes or lack matching expression statistics.

Check data types on both sides, implicit casts, invoked functions, collations, and feasibility of expression indexes or computed columns. Before modifying SQL, confirm changes preserve semantics, time zones, collations, and NULL rules.

### 6.8. Parameters and Reused Plans

A single SQL statement can run with vastly different parameters. `status='ACTIVE'` may return 85% of the table, whereas `status='PENDING_REVIEW'` returns only 0.01%. A plan optimized for one value may perform poorly for another.

Some DBMSs or driver mechanisms use prepared statements and reuse plans; there may be generic plans or parameter-specific custom plans. Selection behavior depends on product, version, configuration, and driver. Test plans across multiple representative parameter groups—especially common values, rare values, and NULL if permitted.

### 6.9. Partition Statistics or Recent Data

In partitioned tables, the optimizer may use global statistics or per-partition statistics depending on the DBMS. A new partition may contain a distribution markedly different from older partitions. If statistics are not collected or aggregated properly, estimates after partition pruning or across the whole table can be wrong.

Inspect accessed partitions, per-partition statistics, and aggregate statistics. For time-growing tables, the newest partition often has a different distribution from historical intervals.

## 7. Step-by-Step Diagnostic Workflow

A repeatable workflow helps isolate root causes instead of tuning indexes or settings by guesswork.

### Step 1: Select a Query and Representative Parameters

Pick queries from workload statistics or traces based on total time consumed, p95/p99, execution frequency, and business impact. Record the query fingerprint, application version, parameters, timestamp, execution count, and data state. A query run once with a rare parameter does not represent a workload running thousands of times with common parameters.

### Step 2: Capture Estimated and Actual Plans

Save both the estimated plan and the actual plan if supported by the DBMS. In PostgreSQL, you can use `EXPLAIN` and `EXPLAIN (ANALYZE, BUFFERS)` for read queries in an appropriate environment. `EXPLAIN ANALYZE` executes the statement; weigh cost and side effects, especially for DML or functions with side effects.

Do not compare plans generated under different parameters, datasets, configurations, or cache states without recording those differences. If measuring in production, follow operational procedures and assess impact beforehand.

### Step 3: Flag Misestimated Nodes

Read from leaf nodes up to the root. Create a concise tracking table:

| Node | Estimated rows | Actual rows | Loops | Initial Discrepancy | Notes |
|---|---:|---:|---:|---:|---|
| Filter `customers.region` | 100 | 12,000 | 1 | 120x | Discrepancy starts at filter |
| Index lookup `orders` | 20 | 18 | 12,000 | Close per loop | Many invocations due to outer branch |
| Join result | 2,000 | 216,000 | 1 | 108x | Accumulated error |

The numbers above are illustrative examples. For iterated operators, clarify whether actual rows are displayed per loop or in total. Never draw conclusions from dividing two quantities with different units.

### Step 4: Find the Root Cause at the First Node

Inspect filter or join predicates, relevant statistics, data distributions, and parameters. Classify the root cause: stale statistics, skewed distribution, multi-column correlation, NULLs, non-unique join keys, expressions/casts, partitioning, or parameter sensitivity.

### Step 5: Formulate a Hypothesis and Pick the Minimal Test

For example: "The optimizer underestimates `region='NORTH'` rows because MCVs do not reflect recent data." Check statistics timestamps and value frequencies in a representative sample. Or: "The combined filter is underestimated because `status` and `closed_at` are correlated." Check multi-column statistics and intersection ratios. Every hypothesis should have a measurement capable of refuting or confirming it.

### Step 6: Apply the Corresponding Measure

Depending on the cause, you may:

- Update statistics or tune auto-analyze frequency.
- Raise the statistics target for columns with skewed distributions or needing finer histograms.
- Create multi-column or expression statistics if supported by the DBMS.
- Fix data types or SQL expressions to avoid unnecessary type casts.
- Adjust filter conditions or join structure while preserving exact business semantics.
- Design indexes tailored to query patterns after confirming access benefits.
- Evaluate parameter-aware plan strategies if the same query has widely differing parameter distributions.

Do not apply multiple changes simultaneously without clear justification. Changing one factor at a time makes it clear what improved or degraded the plan.

### Step 7: Re-Measure and Monitor the Workload

Re-run the same query with the same parameter group and comparable load conditions. Compare estimated rows, actual rows, join order, loops, duration, buffer reads, I/O, CPU, sort/hash spills, and p95/p99 latency. Also monitor related queries, write operations, and index footprint. A change may improve an individual query while increasing write cost or affecting other workloads.

## 8. Example: Stale Statistics Causing Underestimation of a New Value

Suppose the `orders` table has 10 million rows. Previously, `status='PENDING'` accounted for only 1% of data. After a business change, many orders transitioned to `PENDING` and the current share jumped to 25%, yet statistics have not been updated.

Query:

```sql
SELECT order_id, customer_id, created_at
FROM orders
WHERE status = 'PENDING'
  AND created_at >= TIMESTAMP '2026-10-01 00:00:00';
```

Suppose the optimizer estimates the `status` predicate returns 100,000 rows, while in reality there are 2,500,000 rows before applying the time filter. That access branch may be evaluated as small and placed into a Nested Loop or a plan with heavy repeated lookups. At runtime, the huge row count spikes loop iterations, I/O, and duration.

Troubleshooting workflow:

1. Confirm actual rows and estimated rows at the `status` filter.
2. Inspect MCV statistics, histograms, and the last collection timestamp.
3. Measure the current `PENDING` share in an appropriate environment; compare against stored statistics.
4. Update statistics using the DBMS's mechanism.
5. Re-capture the plan and check whether the optimizer picks a more suitable scan/join.
6. Measure latency, I/O, CPU, and impact on other statuses.

If fresh statistics still fail to model the data well due to sampling or skewed values, evaluate increasing the statistics level for that column. If the query adds a time-correlated condition, appropriate histograms or supplementary statistics may be needed. Do not default to adding an index as the first fix: when 25% of a table must be read, a sequential scan may still be the reasonable choice.

## 9. Example: Column Correlation Distorting a Join Estimate

A multi-tenant system has `users` and `orders` tables. Each `tenant_id` has its own set of users. A query retrieves orders for a tenant in a specific region:

```sql
SELECT o.order_id
FROM users AS u
JOIN orders AS o ON o.user_id = u.user_id
WHERE u.tenant_id = 77
  AND u.region_id = 3;
```

If the optimizer estimates `tenant_id=77` and `region_id=3` independently, it may predict too few or too many users. Misestimation on `users` propagates to the lookup count on `orders` and the post-join row count.

Verification steps:

- Inspect NDV and distributions of `tenant_id` and `region_id`.
- Determine how many regions a tenant can belong to and how the data correlates.
- Check constraints, join keys, and duplicate counts for `user_id`.
- Inspect multi-column or combined statistics capable of describing the relationship.
- Evaluate an index `(tenant_id, region_id)` on `users` or a join index on `orders` if query patterns and workload justify it.
- Compare actual rows at the `users` filter and the join after adjustments.

This example underscores that a join discrepancy can originate from filter statistics on an input table. Find where the discrepancy starts before changing the join algorithm.

## 10. Differences Across DBMSs

The concept of estimated/actual cardinality exists across many DBMSs, yet field names and collection methods differ:

| DBMS | Common Tools | What to Inspect |
|---|---|---|
| PostgreSQL | `EXPLAIN`, `EXPLAIN ANALYZE`, `BUFFERS`, `pg_stats`, extended statistics | `rows`, `actual rows`, `loops`, `null_frac`, `n_distinct`, MCVs, histograms, and per-node discrepancies |
| MySQL | `EXPLAIN`, `EXPLAIN FORMAT=TREE`, `EXPLAIN ANALYZE` in supported versions, `ANALYZE TABLE` | Estimated `rows`, actual rows/loops in iterator plans, access type, key, and histograms when present |
| SQL Server | Estimated/Actual Execution Plan, `SET STATISTICS XML`, `DBCC SHOW_STATISTICS` | Estimated/Actual Number of Rows, Actual Number of Executions, histograms, density, statistics date, and spill warnings |

In SQL Server, execution plans can display estimated/actual discrepancies at each operator alongside execution counts. In MySQL, verify version support for `EXPLAIN ANALYZE` and output formatting. In PostgreSQL, watch the `actual rows` per-`loops` convention. Never apply one product's field names or interpretation rules verbatim to another product.

## 11. Warnings When Using Actual Execution Plans

Actual execution plans require running the statement to collect metrics. In PostgreSQL, `EXPLAIN ANALYZE` executes the query. For read queries, it still consumes CPU, memory, and I/O; heavy queries can add load. For DML, the statement can modify data. Rollbacks do not guarantee reversing every side effect outside the database, such as external service calls triggered by functions.

Before measuring:

- Choose an appropriate environment and load window.
- Use representative parameters and record the exact parameter values or distribution group.
- Estimate runtime and the volume of data likely to be read.
- Avoid running DML with side effects in production solely to capture an actual plan.
- If measuring a heavy query in production is necessary, follow approval procedures and system resource limits.
- Record DBMS version, relevant configuration, statistics state, and measurement timestamp.

## 12. Evaluating Results After Adjustments

Do not treat closer alignment between estimated rows and actual rows as sole proof of better performance. The goal is improving workload behavior while preserving correct results and acceptable operational cost.

After a change, compare:

| Measurement Group | Metrics | Question |
|---|---|---|
| Cardinality | Estimated rows, actual rows, Q-error, or discrepancy ratio | Is the estimate closer at the problematic node? |
| Plan structure | Join order, scan type, join algorithm, loops | Does the plan eliminate unnecessary work? |
| Latency | Total duration, p50, p95, p99 | Does user experience improve consistently under load? |
| Resources | CPU, logical reads, physical reads, I/O, memory, spills | Did cost actually drop or merely shift to another resource? |
| Workload | Query frequency, throughput, write cost, related queries | Did the change degrade other operations? |
| Correctness | Row counts, results, constraints, concurrency behavior | Do results preserve semantics and consistency? |

Measure under comparable conditions: same dataset, parameter group, load level, configuration, and time window. If conditions differ, document them so improvements or regressions are not misattributed to the change just made.

## 13. Common Wrong Conclusions

- **Every discrepancy comes from stale statistics.** The cause may be column correlation, parameters, expressions, data types, join keys, or partitioning.
- **The node with the largest discrepancy is always the root cause.** Upstream nodes may simply inherit errors propagated from child nodes; find the first node from the leaves upward.
- **Actual rows lower than estimated rows always means the query is healthy.** Overestimation can still push the optimizer into expensive plans or excessive resource grants.
- **Estimated rows close to actual rows guarantees an optimal plan.** Cost models, I/O, contention, and parameters can still make a plan slow.
- **Just add an index hint to fix it.** Hints can mask root causes and fail to adapt as data changes.
- **A single parameter set is representative enough.** Queries may have heavily skewed parameter distributions and need testing across multiple groups.
- **More statistics or higher sampling is always better.** Collecting statistics also consumes resources; tune based on evidence.
- **Operator timings add up to total query duration.** Parent node timings may include child nodes; do not sum them mechanically.

## 14. Diagnostic Checklist

- [ ] Selected a query with clear impact and representative parameters.
- [ ] Collected estimated and actual plans under appropriate conditions.
- [ ] Read the tree from leaf nodes to the root and located the first misestimated node.
- [ ] Understood the DBMS's `actual rows` and `loops` conventions.
- [ ] Quantified the discrepancy and examined absolute row counts as well.
- [ ] Checked NDV, NULL fraction, MCVs, histograms, and statistics freshness.
- [ ] Checked multi-column correlations, join keys, duplicates, and constraints.
- [ ] Checked expressions, type casts, parameters, and partition statistics.
- [ ] Formulated a specific hypothesis and chose a test capable of confirming or refuting it.
- [ ] Made controlled changes and re-measured latency, I/O, CPU, memory, and workload.
- [ ] Verified query results and concurrency behavior did not regress or introduce discrepancies.

A discrepancy between estimated rows and actual rows signals that the optimizer's data model may not match runtime reality. An effective diagnostic approach traces the tree bottom-up, locates the first misestimated node, inspects statistics and assumptions at that exact node, and verifies one hypothesis through controlled measurement. By evaluating cardinality, loop counts, latency, I/O, memory, and broader workload impact together, engineering teams can improve execution plans based on evidence rather than guesswork.

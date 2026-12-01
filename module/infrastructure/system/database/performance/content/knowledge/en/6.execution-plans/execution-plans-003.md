# Reading Row Counts, Estimated Cost, Actual Time, and Intermediate Data Volume

## 1. Why Read the Numbers in an Execution Plan?

An execution plan reveals what steps the database management system (DBMS) intends to perform or has performed to return query results. A plan may include table scans, index lookups, row filtering, joins, sorting, grouping, and writing intermediate data to temporary storage.

Operator names alone only describe the type of work. The accompanying numbers allow us to assess the scale and efficiency of each step: how many rows the system predicted, how many rows were actually processed, what cost the optimizer assigned to the plan, how execution time was measured, and how much intermediate data passed through memory or disk.

In database performance optimization, these metrics must be read alongside statistics, indexes, filter predicates, join mechanisms, and CPU, memory, and I/O resources. A plan with a low estimated cost can still run slowly if statistics are wrong or actual data differs from the optimizer's assumptions. Conversely, a higher estimated cost does not automatically prove a query is slower if two plans are compared under different conditions.

This lesson focuses on four categories of metrics: row count (cardinality), estimated cost, actual time, and intermediate data volume. Exact display details depend on the DBMS and tooling, but the principles of reading and cross-checking apply broadly.

## 2. Distinguishing Estimated Plans from Actual Plans

Most DBMSs provide a way to view a plan without executing the query, typically called `EXPLAIN` or an estimated execution plan. Some systems also offer an execution mode that records actual runtime figures, such as `EXPLAIN ANALYZE`, an actual execution plan, or an equivalent feature.

- **Estimated plan:** describes the optimizer's choice based on the SQL statement, indexes, statistics, and assumptions about the data. It usually contains estimated row counts and costs, without actual execution time.
- **Actual plan:** collected as the query runs. Beyond the plan structure, it can record actual row counts, loop counts, timings, page reads, memory usage, and temporary storage activity.

Not every DBMS exposes the same fields or uses the same conventions. Some tools record timings per operator; some show CPU time and elapsed time; some report average rows per loop. Read the documentation for your exact DBMS and version before performing calculations or comparisons.

**Safety note:** actual measurement modes generally execute the query. Read queries can consume heavy CPU, memory, and I/O; write queries can modify data. Before running in production, assess data scope, current load, runtime duration, and statement side effects. Start with an estimated plan; use a staging environment or an appropriate load window to gather actual metrics. Do not assume that wrapping a statement in a transaction and rolling it back reverses all side effects.

## 3. Reading Estimated Rows and Actual Rows

### 3.1. Row Count (Cardinality)

The row count at an operator is the number of rows the operator is expected to produce or actually produces. This is foundational information because the optimizer relies heavily on cardinality to select access methods and join orders.

For example, if a filter predicate retains only 1% of rows, the optimizer may consider using an index to avoid a full table scan. If a join is expected to produce a few hundred rows but actually produces millions, the plan was selected under a severely flawed assumption.

In an estimated plan, look for fields named `rows`, `estimated rows`, or `cardinality`. In an actual plan, the corresponding field may be `actual rows`, `rows produced`, or a tool-specific name.

### 3.2. Comparing Estimates with Actuals

For each operator, compare estimated rows against actual rows. You can use a discrepancy ratio:

\[
\text{Discrepancy} = \frac{\max(\text{estimated},\text{actual})}{\max(\min(\text{estimated},\text{actual}),\epsilon)}
\]

Where \(\epsilon\) is a small constant used to avoid division by zero when expressing the ratio. When both estimated and actual values are greater than 0, a simpler way to read it is dividing the larger number by the smaller number. For instance, estimating 1,000 rows when actual is 50,000 rows is a 50x discrepancy.

A large discrepancy is a signal to investigate, especially at operators near the plan's inputs. If a filter step emits far more rows than expected, downstream joins, sorts, or aggregates will have to process much more data and consume extra resources.

Do not look solely at the final operator. Find the **first point of discrepancy** working upward from the input branches. If a scan already misestimates badly, that error propagates through multiple joins. Fixing an upper operator while ignoring the input-side root cause rarely solves the underlying problem.

### 3.3. Loop Counts and Rows per Loop

Some operators can execute multiple times. For example, in a nested loop join, the query reads one row from the outer branch and probes the inner branch; the inner lookup repeats for every row from the outer branch.

If the plan indicates an operator produces an average of 3 rows per loop and executes 2,000 loops, the total rows flowing through the operator is approximately:

\[
3 \times 2,000 = 6,000\text{ rows}
\]

In some plan formats, `actual rows` is the average per loop; in others, the tool may report the total or use a custom aggregation. Never multiply or sum mechanically before confirming the convention. In PostgreSQL-style plans, `actual rows` is typically shown as the per-loop average, while `loops` indicates the number of iterations.

Loop count is critical when evaluating a nested loop. An index lookup that appears cheap for a single call can become a huge expense when repeated hundreds of thousands of times. Inspect the outer branch row count, inner branch loop count, rows returned per loop, and actual timing together.

## 4. Reading Estimated Cost

### 4.1. Cost Is an Optimizer Score

Cost is a score the optimizer uses to compare candidate execution strategies. The cost model may factor in data page reads, index accesses, CPU work, comparisons, row processing, and other variables. Formulas and units vary by DBMS, configuration, and version.

Cost is normally **not time in milliseconds**. Do not read `cost=500` as meaning the query will run in 500 ms, and do not compare cost numbers directly across two different DBMSs or environments with different configurations.

Cost is most useful when comparing candidate plans within the same system under equivalent conditions. If a change causes the optimizer to pick a lower-cost plan, that signals the optimizer's prediction, not proof that the query is actually faster.

### 4.2. Startup Cost and Total Cost

Some DBMSs report both startup cost and total cost:

- **Startup cost** estimates the work required before the operator can return its first row. Sorting an entire input typically carries a substantial startup cost because it must read and sort the data before emitting any output.
- **Total cost** estimates the work required for the operator to finish producing its entire output.

These two values help distinguish queries needing fast time-to-first-row from queries processing the full result set. For queries with `LIMIT`, the optimizer may prefer a plan with a low startup cost to return a few rows early, even if its total cost for the whole dataset is not the lowest.

In some DBMSs, a parent node's cost already includes the costs of its child nodes. Therefore, do not add a parent node's cost to each child node's cost to derive total plan cost. Understand how your tool accumulates costs before summing anything.

### 4.3. When Does a Cost Change Matter?

Cost can change when data grows, statistics are updated, indexes are added or dropped, filter predicates change, query parameters shift, or optimizer settings are adjusted. Check whether that shift leads to a structurally different plan, such as:

- Full table scan switching to an index scan or vice versa.
- Join order changing.
- Nested loop switching to hash join or merge join.
- Sorting or grouping switching to a different mechanism.
- An intermediate step beginning to spill to temporary storage.

Do not optimize purely to lower a cost number. Verify that the new plan returns accurate data, delivers better real measurements, and does not regress other queries through changes to indexes, statistics, or shared resources.

## 5. Reading Actual Time

### 5.1. Operator Time vs. Total Query Time

An actual plan may provide per-operator timing as well as overall timing. Common labels include `actual time`, elapsed time, execution time, or duration. Time on an operator may include work done by child nodes depending on how the tool measures and displays it; therefore, do not sum the timings of every node to compute query duration.

Some formats show both the time to emit the first row and the time to finish emitting the last row. Other formats provide CPU time, elapsed time, or average time per execution. Distinguish between:

- **Time to first row:** useful for streaming queries or UIs rendering partial results incrementally.
- **Completion time:** time for the query to finish all work within the measured scope.
- **CPU time:** amount of CPU time consumed; total CPU time can exceed elapsed wall-clock time under parallel execution.
- **Elapsed time:** actual wall-clock time from start to finish under the measured conditions.

Actual time is influenced by cache state, concurrent load, locks, I/O, CPU scheduling, network, configuration, memory sizing, and measurement overhead. A single faster run is not enough to prove that a change yields stable performance gains.

### 5.2. Combining Time with Row Counts and Loops

An operator with a small single-execution time can still consume substantial total time if invoked many times. Conversely, a node with a large reported time may simply be a parent aggregating the timings of its child steps.

When reading an operator's timing, cross-check it with actual rows, loop counts, rows per loop, and child branch timings. For nested loops, pay close attention to inner lookups repeated many times. For sorts or hashes, check whether time grows during preparation, processing, or output emission.

### 5.3. Measurement Caution

Collecting actual plans can introduce overhead from timing instrumentation, row counting, or buffer tracking. Parallel queries may also report per-worker figures differently from aggregated figures. When comparing before and after, use the same measurement method, same dataset, parameters, load level, and comparable cache state; repeat runs enough times to separate genuine improvements from random variance.

## 6. Estimating Intermediate Data Volume

### 6.1. Row Count Alone Does Not Show Data Size

Two operators both emitting 100,000 rows can consume vastly different amounts of memory if one carries only a few small numeric columns while the other carries wide text or large payload columns. You can roughly approximate intermediate data size using:

\[
\text{Approximate size} \approx \text{row count} \times \text{average row width}
\]

In plans, row width may appear as `width`, estimated row size, or an equivalent metric. This is a comparative estimate, not an exact byte count of actual memory consumption. Real memory usage also depends on tuple/row overhead, hash table structures, pointers, alignment, encoding, and DBMS internal storage formats.

For example, an operator expects to produce 200,000 rows with a width of 160 bytes. Estimated raw data size is:

\[
200,000 \times 160 = 32,000,000\text{ bytes} \approx 30.5\text{ MiB}
\]

If actual rows rise to 2,000,000, raw data alone reaches roughly 305 MiB. Hash or sort structures require additional memory beyond raw row width. This can exceed the operator's memory limit and force the system to partition work or spill temporary data to disk.

### 6.2. Operators That Commonly Generate Large Intermediate Data

- **Sort:** must arrange rows in order. If data exceeds the memory budget, sorting may create temporary runs and merge from disk.
- **Hash join:** builds a hash table from one input branch. Build-side size, actual row count, and row width strongly affect memory usage.
- **Hash aggregate/group by:** maintains state for groups. Having more groups than expected can raise memory consumption or trigger spills.
- **Materialize/spool:** stores intermediate results for reuse or to support an execution strategy. Reread counts and storage volume can be significant.
- **Join:** can inflate row counts dramatically when join keys are non-unique or data has many-to-many relationships. Output rows can far exceed either input.

Look for operators generating many rows or wide rows before filtering, sorting, joining, or grouping. Pushing filter predicates closer to the data source, dropping unnecessary columns, or tightening join conditions can cut down data flowing through downstream steps, provided query semantics remain intact.

### 6.3. Recognizing Spills and Temporary I/O

When intermediate data exceeds memory budgets, certain operators spill to temporary storage. Field names vary by DBMS, such as temp read/write, disk-based sort, hash batches, spill, workfile, or temporary tablespace.

If a plan shows a sort or hash spill, inspect all of the following together:

1. Actual row count and row width entering the operator.
2. Number of groups or hash keys created.
3. Memory granted and memory limit per operator or per query.
4. Temporary bytes or blocks read/written, if reported by the tool.
5. Number of parallel workers and concurrent operations sharing memory.

Increasing memory can reduce spills, yet raising it too high can cause concurrent queries to contend for RAM or put pressure on the OS. Before tuning memory, determine whether intermediate data ballooned due to misestimation, excessive columns/rows being processed, or an undersized memory limit.

## 7. Example: Analyzing a Plan

Suppose an application joins customers with active orders. The simplified plan below only illustrates how to read metrics; syntax and field names do not represent a specific DBMS:

```text
Hash Join
  estimated rows: 800
  actual rows:    48,000
  estimated cost: 2,400
  actual time:    1,850 ms
  Hash
    estimated rows: 1,200
    actual rows:    72,000
    actual width:   180 bytes
    temp writes:    present
    Scan orders
      estimated rows after filter: 1,200
      actual rows after filter:    72,000
  Scan customers
    estimated rows: 800
    actual rows:    800
```

We can draw questions in sequence:

1. The `orders` scan expected 1,200 rows but actually produced 72,000 rows—a 60x discrepancy. This is the first major discrepancy to investigate.
2. The `customers` scan shows matching estimated and actual row counts. Thus, customer data is not the source of cardinality error in this example.
3. Hash join expected 800 rows but produced 48,000 rows. Output rows are 60x higher than projected, likely because matching order counts or join key uniqueness differed from assumptions.
4. The hash branch holds 72,000 rows at 180 bytes wide. Raw data alone is roughly 12.96 MB before overhead. The presence of temp writes indicates a need to inspect memory grants and temporary I/O activity.
5. The 1,850 ms duration shows noticeable latency during measurement, though it is not enough to blame hash join alone. Read per-branch timings, buffers, temp I/O, and loop counts to identify where time was spent.

The first place to investigate is the filter predicate on `orders`. Check statistics on the filtered column, when statistics were last updated, value distribution, data skew, actual parameter values, and column correlations. If the optimizer assumes predicates are independent when the data is actually correlated, row estimates can be wildly off. Once the root cause is known, update statistics appropriately, use extended/multi-column statistics if supported, or adjust the query or indexes where justified.

Next, verify whether the join key is unique and check average orders per customer. If the actual relationship is one-to-many, the row growth after the join is data-correct; evaluate whether the query genuinely needs all those rows. Do not add an index or force a different join algorithm merely upon seeing a high operator time without first understanding input row counts.

## 8. Common Causes of Estimation Errors

| Cause | Signal in Plan | Investigation Direction |
|---|---|---|
| Stale or missing statistics | Estimated rows diverge sharply from actual rows after filtering | Check when and how statistics were updated; inspect distribution data |
| Skewed data | Certain common values yield far more rows than others | Inspect histograms, most-common value frequencies, and query parameters |
| Correlated columns | Combined estimate across multiple predicates is far off | Check column correlation and multi-column statistics if supported |
| Expressions or functions on columns | Optimizer struggles to estimate predicate selectivity | Check expression statistics, data types, implicit casts, and indexability |
| Parameters varying across runs | Same SQL exhibits wildly different actual cardinalities | Check parameter sniffing/plan caching and plan sensitivity to parameters |
| Non-unique join keys | Post-join row counts far exceed inputs | Check unique constraints, one-to-many/many-to-many relationships, and duplicate data |
| Lack of data distribution info | Plan selects poor join order or algorithm | Cross-check statistics, actual row counts, and alternative viable plans |

A flawed plan is not necessarily caused by a missing index. Indexes provide different data access paths, but they do not automatically fix every cardinality misestimate. When statistics or distribution assumptions are wrong, the optimizer can still pick a poor plan even when an index exists.

## 9. Workflow for Reading and Investigating Execution Plans

Follow this sequence to avoid fixating prematurely on a single operator:

1. **Identify the query and runtime context.** Record SQL text, parameters, data characteristics, load level, DBMS engine, and version. Ensure you are analyzing the right query.
2. **Collect the estimated plan.** Read the tree from input branches to the root. Note row counts, costs, access methods, join order, and sort/hash/materialize steps.
3. **Safely collect the actual plan.** Use a staging environment or safe measurement approach to record actual rows, loops, timings, buffers, and temp I/O. Confirm whether collection executes the statement.
4. **Find the first cardinality discrepancy.** Compare estimated rows versus actual rows on input operators. Check loops and the tool's row-reporting conventions.
5. **Evaluate intermediate data.** Estimate row count multiplied by row width; look for sort/hash spills, temp reads/writes, and steps generating large row volumes before filtering.
6. **Cross-check time and resources.** Inspect total query time, operator timings, CPU, buffer/cache hits, physical reads, locks, and memory usage. Do not sum node timings if they already include child timings.
7. **Formulate a testable hypothesis.** Examples: stale statistics misestimate rows; a filter predicate has low selectivity; nested loop runs too many iterations; hash spills to disk; query fetches unneeded columns.
8. **Make controlled changes.** Adjust one factor backed by a clear hypothesis, such as updating statistics, rewriting predicates, adding an appropriate index, or trimming intermediate data.
9. **Re-measure under equivalent conditions.** Compare plans, estimated/actual rows, loops, timings, buffers, temp I/O, and query output. Also check other affected queries.

Use a consistent table when recording findings:

| Item | Before Tuning | After Tuning |
|---|---:|---:|
| Estimated rows at key filter point | 1,200 | 70,000 |
| Actual rows at filter point | 72,000 | 72,000 |
| Estimate/actual discrepancy | 60x | ~1x |
| Temporary data written to disk | Yes | No |
| Completion time | 1,850 ms | 620 ms |
| Result correctness and row count returned | Correct | Correct |

The figures in the table are illustrative examples. Even if actual row counts stay unchanged after tuning, bringing estimated rows closer to reality can help the optimizer choose a better plan. Still, verify that execution time drops consistently across multiple runs and that query results remain accurate.

## 10. Common Interpretation Mistakes

- **Treating cost as milliseconds:** cost is a score in the optimizer's model. Use actual time and operational metrics to evaluate real duration.
- **Looking only at the root node:** errors in input branches propagate up the whole tree. Find the first discrepancy starting from leaf branches.
- **Ignoring loops:** a per-call cheap operator becomes very expensive when iterated many times.
- **Summing timings of every node:** parent node times may include child node times. Follow your DBMS conventions.
- **Equating row count with data size:** also consider row width, tuple overhead, and temporary structures.
- **Assuming every full table scan is bad:** sequential scans can be efficient when most of a table is needed or the table is small. Compare data read volume and actual cost.
- **Adding indexes whenever a query is slow:** first identify cardinality errors, intermediate data volume, loop counts, and resource bottlenecks.
- **Running actual measurements without assessing impact:** analysis modes may execute the query, consuming resources or modifying data.
- **Comparing two runs under different conditions:** differences in caching, concurrency, parameters, data, and configuration render metrics non-comparable.

## 11. Self-Check Exercises

**Exercise 1.** An operator is estimated to produce 2,000 rows but actually produces 80,000 rows. What is the discrepancy factor, and what would you check first?

*Hint:* The discrepancy is 40x. Inspect the filter predicates and statistics at that operator; then check whether the discrepancy originated from an earlier input node before it.

**Exercise 2.** An inner lookup in a nested loop produces an average of 2 rows per loop and executes 5,000 loops. Approximately how many rows flow through the operator across the entire execution?

*Hint:* If the format reports average rows per loop, the approximate total is \(2 \times 5,000 = 10,000\) rows. Confirm the tool's `actual rows` convention before calculating.

**Exercise 3.** A hash join has estimated row counts close to actual row counts, yet the plan records heavy temporary disk spills. What factors should be investigated?

*Hint:* Check row width, build-side row count, number of groups/hash keys, memory granted to the operator, batch/spill counts, temp I/O, and concurrency from other queries.

**Exercise 4.** Estimated cost decreases after adding an index, yet actual execution time increases. List possibilities to investigate.

*Hint:* Check whether the actual plan changed access paths or loop counts; whether cache state, concurrent load, and I/O differed; whether statistics reflect current data; and whether costs were compared under identical conditions and the same cost model.

## 12. Takeaways for Optimization

Reading an execution plan effectively requires combining four perspectives. Row counts show the scale of work each operator handles; cost reveals how the optimizer scores candidate strategies; actual time shows how long a run took; and intermediate data volume explains memory and I/O pressure.

When numbers do not align, trace the plan tree to find the first cardinality discrepancy, inspect loops and row widths, and cross-check against statistics, indexes, query predicates, and system resources. After each adjustment, re-measure under equivalent conditions and verify query correctness. This evidence-driven approach pinpoints true bottlenecks and validates the real impact of changes.

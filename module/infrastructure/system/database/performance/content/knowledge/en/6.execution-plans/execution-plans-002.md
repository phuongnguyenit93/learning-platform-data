# Reading Execution Trees: Data Flow, Operation Order, and Loop Counts

An execution plan shows how a database management system (DBMS) translates an SQL statement into physical operations to retrieve, combine, sort, and return data. Being able to read an execution tree helps identify which steps data passes through, which step generates excessive intermediate rows, which join strategy is selected, and why an operation is repeated many times.

In database performance optimization, an execution plan must be examined alongside workload metrics, query statistics, indexes, I/O, and memory. A seemingly reasonable plan can still be slow when actual data diverges from estimates, input parameters change, or multiple transactions contend for resources. The goal of this lesson is to read the structure and evidence inside the tree accurately before proposing SQL or index changes.

## 1. What Does an Execution Plan Represent?

SQL describes the desired result declaratively. The author specifies what data to fetch, filter conditions, and how tables are joined; the DBMS decides how to execute it. The optimizer can reorder joins, push filter predicates closer to data reads, pick indexes, choose join algorithms, or introduce sorting steps.

An execution plan represents those choices as **physical operators**. Names and display formats vary by DBMS, but they generally fall into these categories:

- Data reading: sequential scan (table/sequence scan), index scan, covering/index-only scan, or key lookup.
- Filtering and transformation: filter, projection, compute scalar, distinct.
- Data combination: nested loop join, hash join, merge join.
- Result organization: sort, aggregate, window operation, limit/top.
- Coordination: materialize, spool, gather, exchange, or distribution steps across worker threads.

A plan typically contains two types of information. The **estimated plan** represents the optimizer's prediction based on statistics, parameters, and its cost model. The **actual plan** adds what happened when the statement ran, such as actual row counts, operator execution counts, timings, and data blocks read. Some tools display both in the same tree for direct comparison.

A plan is a snapshot of a statement within a specific context: DBMS engine and version, configuration, statistics, parameters, cache state, and data characteristics. When any of these factors change, the optimizer may pick a different plan. Therefore, always record the context when comparing two plans.

## 2. Understanding Tree Structure and Data Flow Direction

In common text representations, each line represents an operator. Indented lines are child operators supplying data to their parent operator. The top operator is typically the final step returning results; deep leaf operators at the bottom are typically where data reading begins.

Illustrative example:

```text
Nested Loop
  -> Index Scan on orders
  -> Index Scan on order_items
```

The two `Index Scan` operators are inputs to `Nested Loop`. Nested Loop receives rows from the first branch, then uses each row's values to probe the second branch and produce joined rows. Data flows from child branches up to the parent operator. When analyzing, you generally read from the leaf nodes up to the root to see how data is produced and transformed.

Some graphical interfaces draw trees horizontally or reverse the visual direction. Do not rely mechanically on left/right or top/bottom placement; determine parent-child relationships using connecting lines, indentation, or the tool's description. For each operator, ask three questions:

1. Which child operators does it receive data from?
2. How does it transform, filter, or combine that data?
3. How many rows does it emit, and how many times is it invoked?

### Tree Order Differs from SQL Clause Order

The order of tables listed in the `FROM` clause is not necessarily the order in which data is read in the plan. The optimizer may start with the table having the most selective filter predicate and then join the others. For commutative joins, the execution tree reflects the physical order selected by the optimizer.

For example, an SQL query may be written as `orders JOIN customers JOIN order_items`, while the plan reads `customers` first, looks up `orders` via an index, and then reads `order_items`. This is an optimizer choice aimed at reducing intermediate row counts or access costs. Do not assume a query is wrong merely because the tree order differs from the SQL text.

### Pipelined Operators vs. Blocking/Accumulating Operators

Some operators can pass rows to their parent immediately as they are read, such as many scan and filter operators. Other operations must accumulate a large portion or all of their input before emitting results, such as sort, certain aggregates, or the build phase of a hash join. These steps can require substantial memory; when limits are exceeded, the DBMS may spill temporary data to disk.

This characteristic explains why a query can read data quickly yet still take a long time before returning its first row. Inspect startup time, sort method, memory allocation, batch counts, and spill metrics when provided by the DBMS.

## 3. Reading Key Fields of an Operator

Field names vary by DBMS and version, but the core concepts are usually equivalent:

| Field or Attribute | Meaning | Question to Ask When Reading |
|---|---|---|
| Operator / Node type | Physical operation being performed | Is this a scan, join, sort, aggregate, or coordination step? |
| Estimated rows | Number of output rows predicted by the optimizer | Is the estimate close to the actual data? |
| Actual rows | Actual number of rows emitted by the operator | At which step does actual data diverge from predictions? |
| Loops / Executions | Number of times the operator is invoked or executed | Is an operator running repeatedly for each row of a parent branch? |
| Startup cost / time | Cost or time before the first row is emitted | Does the query wait to accumulate or sort its input? |
| Total cost / time | Estimated cost or completion time of the operator | Which step warrants deeper investigation? |
| Filter / Predicate | Condition applied at the operator | Is the condition used to seek data or only to filter after reading? |
| Buffers / Logical reads | Number of data blocks or pages accessed | Is the query reading heavily from cache or storage devices? |
| Memory / Spill | Memory used and temporary data written to disk | Did a sort or hash exceed its memory budget? |

In PostgreSQL plans, `cost=startup..total` uses internal optimizer cost units, not milliseconds. `rows` is the estimated row count; `width` is the estimated average row width in bytes. With `EXPLAIN ANALYZE`, `actual time`, `rows`, and `loops` describe actual runtime behavior. Other DBMSs have their own field names and display conventions.

Do not compare cost numbers directly between two different DBMSs or between configurations with different cost models. Even within the same DBMS, cost primarily explains the optimizer's relative choice; to evaluate real duration, measure execution under representative load conditions.

## 4. Row Estimates and Loop Counts

Row count (cardinality) is central to the optimizer's decisions. If the optimizer predicts a branch will return only a few rows when it actually returns hundreds of thousands, it may choose an unsuitable join algorithm, join order, or memory allocation.

Distinguish between:

- **Estimated rows:** expected number of rows per execution of the operator.
- **Actual rows:** actual number of rows emitted by the operator in one run, or the per-loop average depending on the tool's display convention.
- **Loops:** number of times the operator is invoked.

In PostgreSQL, when `loops` is greater than 1, `actual rows` and operator time are generally displayed as averages per loop. To estimate the total rows emitted by the operator, multiply `actual rows` by `loops`, keeping in mind that displayed numbers may be rounded. Verify the convention of your DBMS before applying this calculation to another tool.

Example:

```text
Nested Loop  (cost=... rows=160 ... actual rows=160 loops=1)
  -> Index Scan on orders
       (cost=... rows=80 ... actual rows=80 loops=1)
  -> Index Scan on order_items
       (cost=... rows=2 ... actual rows=2 loops=80)
```

This can be read as follows:

1. The `orders` branch returns 80 rows.
2. Nested Loop uses each of those rows to invoke the `order_items` branch, so the inner branch has 80 loops.
3. Each loop of the inner branch returns an average of 2 rows.
4. The inner branch emits approximately `2 × 80 = 160` rows; Nested Loop produces 160 joined rows.

A high loop count is not automatically a defect. With a small outer input and a very cheap index lookup, repeated lookups can be an excellent choice. However, if the inner branch scans a large table on every loop, cost can escalate rapidly. Always read `loops` alongside operator type, rows per loop, blocks read, and actual time.

### Finding Discrepancies Between Estimated Rows and Actual Rows

A quick check is comparing the ratio between actual rows and estimated rows at each key node. For instance, predicting 10 rows when reality produces 10,000 rows is a massive error. An error at an early node propagates upward into joins and alters plan selection.

When you spot a discrepancy, check:

- Whether table or index statistics are stale after significant data changes.
- Whether data distribution is heavily skewed or a few values occur very frequently.
- Whether multiple filter columns are correlated, invalidating the optimizer's independence assumption.
- Whether data types, implicit casts, or functions on columns make predicates hard to estimate or non-sargable.
- Whether actual parameter values differ from those the plan was originally optimized for.
- Whether join conditions produce duplicate matches or one-to-many fan-outs that the reader overlooked.

Solutions may involve updating statistics, adding multi-column statistics, adjusting SQL expressions, aligning data types, or modifying indexes. Do not immediately add an index upon spotting a discrepancy: first identify which node originated the misestimation and what data characteristic misled the optimizer.

## 5. Understanding Scan Types and Filter Predicates

### Sequential Scan and Table Scan

A sequential scan reads table pages in sequence. This can be a sound choice when a query needs most of the data, the table is small, or sequential reads are cheaper than numerous random index lookups. Seeing `Seq Scan` or `Table Scan` does not mean a plan is bad.

Inspect the number of rows and pages read, filter predicates, fraction of rows discarded, and table size. If only a few rows are needed yet the scan reads almost the entire table, investigate index usability, predicate selectivity, and expression compatibility with indexes.

### Index Scan and Index-Only / Covering Scan

An index scan uses an index structure to locate matching row positions. Afterward, the DBMS may need to fetch the table to retrieve missing columns. If the query only needs columns already present in the index and the DBMS supports it, an index-only or covering scan can reduce table accesses.

An index-based plan can still be slow if the predicate matches too many rows, triggers heavy random table I/O, or requires many extra checks. Examine actual row counts, lookup counts, buffer reads, and heap/table fetches if reported by the tool.

### Index Condition vs. Filter

Some DBMSs distinguish conditions used to navigate the index from conditions checked after rows are read. In PostgreSQL, `Index Cond` is the predicate applied during index traversal, while `Filter` is an additional predicate checked at that node. `Rows Removed by Filter` reports how many rows were discarded after being read by the node.

If a scan reads huge numbers of rows and discards nearly all of them via a filter, check whether the predicate can be expressed in a more index-friendly way, whether an existing index has the right column order, and whether statistics reflect the data distribution. Not every predicate belongs in an index: indexes increase write overhead, storage footprint, and maintenance cost.

## 6. Reading Join Order and Join Algorithms

Joins are where intermediate row counts and loop counts can dramatically drive up cost. The plan typically shows the selected algorithm and its two input branches. Identify which branch is read first, which is probed or joined against, row counts for each branch, and row counts after the join.

### Nested Loop Join

Nested Loop takes each row from the outer branch and searches for matching rows in the inner branch. It usually works well when the outer branch is small and the inner branch has a suitable index or low access cost.

For example, a query fetches a few dozen orders for a customer and looks up line items for each order via an `order_items(order_id)` index. The inner branch runs dozens of times, reading only a few rows each time.

Nested Loop becomes suspect when the outer branch is large, the inner branch lacks a selective access path, or the inner operator scans significant data on each loop. To evaluate it, approximate `actual rows × loops` for the inner branch according to the tool's conventions, then compare with execution time and I/O.

### Hash Join

Hash Join typically builds a hash table from one input (the build side), then reads the other input (the probe side) to find matching rows. This algorithm is effective when joining large datasets without suitable indexes for repeated lookups.

Check the sizes of both inputs, estimated versus actual row counts, memory allocated to the hash, batch counts, and temporary spill details. If the hash must split into multiple batches or spill to disk, memory may be a bottleneck. Increasing memory for a single query may speed it up while reducing memory available to concurrent queries; test under representative concurrency.

### Merge Join

Merge Join combines two inputs already sorted by the join key. If the inputs already possess the required order, the algorithm can avoid extra sorting. Otherwise, the plan may need to sort one or both branches before merging.

When you see Merge Join, check whether either branch includes a Sort step, whether sorting stays in memory or spills to disk, and whether an index order could supply rows already ordered by the required key.

No join algorithm is universally best. Choice depends on row counts, data distribution, input ordering, indexes, memory, and access costs. Rather than forcing the optimizer to use a specific algorithm simply because its name sounds fast, gather evidence showing why estimates or access paths make the current choice expensive.

## 7. Example: Reading a Complete Execution Tree

Suppose an application needs to find a customer's orders within a date range and retrieve their corresponding line items:

```sql
SELECT o.order_id, o.created_at, i.product_id, i.quantity
FROM orders AS o
JOIN order_items AS i ON i.order_id = o.order_id
WHERE o.customer_id = 42
  AND o.created_at >= DATE '2026-01-01';
```

An illustrative PostgreSQL plan might look like:

```text
Nested Loop  (cost=0.85..120.00 rows=160 width=32)
             (actual time=0.05..1.80 rows=160 loops=1)
  -> Index Scan using orders_customer_created_idx on orders o
       (cost=0.42..8.00 rows=80 width=16)
       (actual time=0.03..0.40 rows=80 loops=1)
       Index Cond: ((customer_id = 42)
                    AND (created_at >= '2026-01-01'::date))
  -> Index Scan using order_items_order_id_idx on order_items i
       (cost=0.43..1.30 rows=2 width=16)
       (actual time=0.01..0.01 rows=2 loops=80)
       Index Cond: (order_id = o.order_id)
```

These numbers only illustrate how to read the plan, not target performance thresholds. You can analyze it step-by-step:

1. The root is `Nested Loop`, so final results are produced by combining two branches.
2. The `orders` branch uses a composite index on customer and timestamp. Both filter predicates appear in `Index Cond`, so they are applied during index traversal.
3. The `orders` branch returns 80 actual rows, matching the 80 estimated rows. This indicates cardinality estimation on this branch is accurate for this illustrative run.
4. The `order_items` branch is invoked 80 times, returning an average of 2 rows per invocation. Total output from the inner branch is roughly 160 rows.
5. The index on `order_items(order_id)` enables lookup by order. With only 80 outer rows and small lookups, Nested Loop can be a reasonable choice.
6. The root returns 160 rows. If the application only needed the first 10 orders or just a count, you could revisit the requirement and SQL structure to avoid reading unnecessary rows; do not change indexes before identifying superfluous work.

Suppose in another scenario the inner branch was `Seq Scan on order_items` with `loops=80`. That means the DBMS scans the detail table repeatedly. That is a warning sign worth investigating, though you must still check table size, rows read, buffer reads, and actual cost before concluding. Possible causes include a missing index on the join key, incompatible column data types, or misestimated row counts.

## 8. Recognizing Sorts, Aggregates, and Memory-Intensive Operations

Data-organizing operators often explain most of the latency in reporting queries or queries returning large result sets.

- **Sort:** examine row count and row width entering the sort, sort keys, sort method, memory used, and temporary disk spills. If the query only needs a small subset of results, check whether rows can be limited earlier or satisfied by index ordering.
- **Aggregate:** inspect how many input rows the aggregate processes to produce how many groups. If an aggregation reads millions of rows, check filter predicates, grouping keys, and whether data can be reduced before aggregating.
- **Hash:** inspect build-side row count, memory usage, bucket/batch counts, and spills. Bad estimates can cause insufficient memory reservations.
- **Materialize / spool:** operators may store intermediate results for reuse. Check reread counts and the volume of materialized data.
- **Parallel / gather / exchange:** check how many workers actually participate, rows processed per worker, and coordination or data-exchange overhead. Having a parallel plan does not guarantee faster execution; for small inputs, coordination overhead can outweigh benefits.

When a plan shows temporary disk spills, cross-check I/O statistics and DBMS memory settings. Do not raise global memory limits based on a single query; inspect concurrent query counts and total memory consumption.

## 9. Reading Time and I/O Without Jumping to Conclusions

Timing at a node usually includes time spent in its child nodes, depending on DBMS conventions. Therefore, do not sum the times of all nodes in the tree to compute a total: doing so double-counts child branch durations. Use the total execution time reported by the tool and use per-node timings to pinpoint notable work.

In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` adds block access counts. You can distinguish blocks served from cache from blocks read from storage according to the fields displayed by your version. A query with high buffer hits can still be CPU-bound; a query returning few output rows may still read many blocks to locate them.

When reading I/O, distinguish between:

- Rows emitted versus rows or pages that had to be read to produce them.
- Cache hits versus physical reads from storage devices.
- I/O generated by the query itself versus wait time caused by other queries contending for storage.
- Execution time inside the database versus application time spent waiting for connections, network transfer, or result processing.

Execution plans often do not fully expose lock contention or waits external to the statement. If the application is slow while plan execution time is low, check connection pool waits, wait events, lock waits, network latency, and application-side processing. Do not blame SQL solely based on end-user observed latency.

## 10. Workflow for Reading Execution Trees in Optimization Work

Follow a consistent workflow to avoid guesswork:

1. **Select a representative query.** Pick queries from workload statistics or traces, prioritizing high total time, high p95/p99 latency, or high execution frequency. Record fingerprint, parameters, frequency, and call context.
2. **Collect the estimated plan.** Examine operator structure, join order, scans, filters, sorts, and aggregates. Record row estimates at key nodes.
3. **Collect the actual plan safely.** Choose representative parameters and appropriate load conditions. In PostgreSQL, `EXPLAIN (ANALYZE, BUFFERS)` works well for read queries. Note that `ANALYZE` actually executes the statement; do not run it carelessly on DML or statements with side effects in production.
4. **Read from leaves to root.** Identify where data is read, where it is filtered, in what order it is joined, and which steps accumulate data.
5. **Compare estimated vs. actual.** Locate nodes with large cardinality discrepancies, especially early nodes prior to joins. Record `rows`, `loops`, and approximate total rows processed across all loops.
6. **Identify expensive work.** Compare timings, buffer reads, discarded rows, loop counts, sort/hash spills, and worker usage. Do not look solely at a node's cost percentage.
7. **Formulate a testable hypothesis.** Examples: predicate cannot use an index; outer branch of Nested Loop returns too many rows; stale statistics; sort spilling to disk; or application waiting on connection pool before query execution starts.
8. **Make one controlled change at a time.** Examples: update statistics, revise SQL expressions, adjust filter scope or order, or design a targeted index. Document the change and rationale.
9. **Re-measure under equivalent conditions.** Use the same representative parameters, data, load level, and configuration. Compare results, p95/p99, row counts, loops, buffers, I/O, CPU, and impact on write operations.
10. **Verify correctness.** Confirm query outputs, data consistency, and behavior under concurrent transactions. A faster plan that returns wrong results or degrades writes is not a valid improvement.

### Caution with EXPLAIN ANALYZE

Plain `EXPLAIN` normally only asks the optimizer to generate a plan without executing the query. `EXPLAIN ANALYZE` executes the statement to gather actual runtime metrics. Even for `SELECT`, execution consumes CPU, memory, and I/O; heavy queries can impact system load. For `INSERT`, `UPDATE`, `DELETE`, or statements calling functions with side effects, the command can modify data or trigger other actions.

Only measure actual execution after assessing impact and choosing an appropriate environment. A rolled-back transaction does not guarantee reversal of side effects external to the database. Follow your system's testing and operational procedures.

## 11. Differences Across DBMSs

Concepts of trees, cardinality, joins, and execution counts are similar, but field names and display styles differ:

| DBMS | Common Viewing Methods | Details to Watch For |
|---|---|---|
| PostgreSQL | `EXPLAIN`, `EXPLAIN ANALYZE`, often with `BUFFERS` | Indented tree; estimated/actual rows, loops, actual time, buffers; actual rows/time follow per-loop average convention when loops > 1 |
| MySQL | `EXPLAIN`, `EXPLAIN FORMAT=TREE`, `EXPLAIN ANALYZE` in supported versions | Tree format shows iterators; inspect actual rows and loops, access type, key, filter, and iterator timings |
| SQL Server | Estimated Execution Plan and Actual Execution Plan in management tools | Inspect Estimated/Actual Number of Rows, Actual Number of Executions, seek/scan, join operator, warnings, spills, and parallelism properties |

Do not transfer field interpretations verbatim from one DBMS to another. For example, cost percentage in the SQL Server graphical plan is a relative estimate within the plan, not the percentage of measured actual execution time. Always read the documentation and legends for your specific engine version.

## 12. Common Misreadings

- **Seeing a table scan and assuming a missing index.** A scan may be cheaper when most of the table is needed or the table is small. Inspect row ratio and pages read.
- **Seeing an index scan and assuming the query is already optimal.** An index may return too many rows, triggering numerous table lookups or heavy random I/O.
- **Ignoring loops.** A fast per-call operator becomes expensive when invoked hundreds of thousands of times.
- **Confusing estimated rows with actual rows.** Estimates are optimizer predictions; actual data is required to verify them.
- **Summing timings across all nodes.** Parent node timings may include child node timings; use total query time and read individual nodes to localize hotspots.
- **Equating cost with milliseconds.** Cost is an internal unit, not wall-clock time.
- **Checking a plan for only one parameter set.** Parameters with different selectivity distributions may require different plans.
- **Forcing join or index hints prematurely.** Hints can mask statistical problems and become harmful as data evolves.
- **Reading a plan while ignoring concurrency.** A single plan does not capture lock contention, pool exhaustion, network bottlenecks, or I/O contention from other queries.
- **Running EXPLAIN ANALYZE on statements with side effects without risk assessment.** The tool executes the statement to collect runtime metrics.

## 13. Execution Tree Reading Exercise

Given the following illustrative tree:

```text
Nested Loop  (estimated rows=500, actual rows=4000, loops=1)
  -> Seq Scan on customers
       (estimated rows=20, actual rows=2000, loops=1)
       Filter: region = 'NORTH'
  -> Index Scan on orders_customer_id_idx
       (estimated rows=25, actual rows=2, loops=2000)
       Index Cond: customer_id = customers.id
```

Answer the following:

1. Which operator is the root and which two branches supply data to it?
2. Why does the `orders` branch have 2,000 loops?
3. In which direction does the `customers` branch have a cardinality discrepancy?
4. The `orders` branch returns an average of 2 rows per invocation. What is the estimated total output rows from this branch under the illustrative display convention?
5. What data or statistics should be checked before deciding to add an index?

Analysis hints:

- `Nested Loop` is the root operator; the two scan branches are its inputs. Data flows from both child branches up to the join.
- The `customers` branch returns 2,000 rows, so the inner branch of Nested Loop is invoked once per customer; hence `orders` has 2,000 loops.
- The optimizer predicted 20 customers, whereas reality returned 2,000—an underestimate by a factor of 100. The error in the outer branch drove up order lookups much higher than projected.
- The `orders` branch returns an average of 2 rows per loop, corresponding to roughly `2 × 2,000 = 4,000` rows before upper steps.
- Inspect statistics on `customers.region`, selectivity of `'NORTH'`, data distribution, whether statistics are stale, and existing indexes. If queries frequently filter by `region` and join on `customer_id`, you can evaluate an appropriate index after understanding query frequency and patterns, while weighing write overhead and storage cost of a new index.

## 14. Checklist Before Proposing Changes

- [ ] Identified the root operator, child branches, and data flow direction.
- [ ] Distinguished between the estimated plan and the actual plan.
- [ ] Checked estimated rows, actual rows, and loops on key nodes.
- [ ] Understood the join order and why the outer/inner branches were chosen.
- [ ] Reviewed index access predicates, filters, and rows discarded.
- [ ] Checked sorts, hashes, aggregates, memory usage, and temporary spills.
- [ ] Cross-checked timings, buffers/I/O, and concurrent load.
- [ ] Checked statistics, data distribution, and representative parameters.
- [ ] Assessed the impact of runtime measurement before executing the statement.
- [ ] Formulated a specific hypothesis and a plan to re-measure after tuning.

Reading an execution tree effectively means tracing data from leaf operators up to the result node, understanding how many rows are produced at each step, and multiplying properly by loop counts according to your DBMS conventions. By placing data flow alongside estimates, timing, I/O, and memory, you can pinpoint exactly which step inflates work, form evidence-based hypotheses, and verify performance improvements with real data.

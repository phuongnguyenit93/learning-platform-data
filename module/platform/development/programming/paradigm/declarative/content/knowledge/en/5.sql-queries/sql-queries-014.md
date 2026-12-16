# Reading EXPLAIN to Reconcile Query Intent with the Execution Plan

An SQL statement describes the data to retrieve, conditions to satisfy, and join or aggregate operations to perform. The database management system (DBMS) parses that description and chooses how to access data and in what order to execute operators. When a query is slow, looking only at the SQL text is usually not enough to see what the DBMS is doing. **EXPLAIN** lets us inspect the plan the optimizer chose to execute the query.

Reading `EXPLAIN` bridges two perspectives:

- **Logical intent:** which rows the query wants, how tables are combined, and how results are grouped and ordered.
- **Physical plan:** whether the DBMS uses a table scan or index scan, which join algorithm runs, whether sorts or aggregates occur, and how many rows are estimated to flow through each step.

The goal is not finding the most complex-looking plan or the one with the most indexes. The goal is verifying that the plan carries out the intent properly, processes a reasonable volume of data, and avoids unnecessary costs.

## 1. What Does EXPLAIN Tell Us?

In many DBMSs, `EXPLAIN` asks the DBMS to parse the query and display the projected plan. General SQL example:

~~~sql
EXPLAIN
SELECT customer_id, SUM(amount) AS total_amount
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

The output is typically presented as a tree or list of operators. A plan may include:

- Reading data from tables or indexes.
- Filtering rows by conditions.
- Combining two data sources via a join algorithm.
- Sorting or grouping data.
- Computing aggregates and returning results.

`EXPLAIN` usually shows an estimated plan without necessarily running the query to measure real metrics. Some DBMSs provide modes like `EXPLAIN ANALYZE` or Actual Execution Plan to execute the query and gather actual runtime metrics. Names, syntax, and displayed details vary by DBMS and version.

### Plans Are Not a Line-by-Line Rewrite of the SQL

A query with `JOIN` does not necessarily correspond to a single join operator in exact textual position. The optimizer can change table join order. A `WHERE` condition can be applied inside an index read step or after an operator produces rows. `GROUP BY` can run via hash aggregate or sort-based aggregate.

Therefore, treat the plan as how the DBMS intends to produce the result, then match each operator back to the query's meaning.

## 2. Start from the Query and Envision the Expected Plan

Suppose we need total paid revenue per customer in a region:

~~~sql
SELECT c.customer_id, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID'
GROUP BY c.customer_id;
~~~

Before opening the plan, state the intent:

1. Select customers in region `NORTH`.
2. Keep only orders with status `PAID`.
3. Pair customers with orders on `customer_id`.
4. Group rows by customer and sum `amount`.

From that intent, we can expect the DBMS to read both tables, apply two filters, join on customer key, and aggregate results. Yet we cannot conclude in advance that it must use a specific index or specific join algorithm. That is the optimizer's decision based on data and cost.

| Intent in SQL | Possible Operators in Plan |
|---|---|
| Reading tables | Sequential/Table Scan, Index Scan, Index Only Scan, Bitmap Scan |
| Filtering conditions | Index Condition, Filter, Predicate |
| Combining tables | Nested Loop, Hash Join, Merge Join |
| Grouping and aggregating | Hash Aggregate, Group Aggregate, Stream Aggregate |
| Sorting results | Sort, Top-N Sort |
| Holding intermediate results | Materialize, spool, or equivalent operator depending on DBMS |

Operator names are not identical across DBMSs. Use the names and interpretation guides from your target DBMS's documentation.

## 3. Reading the Plan Tree from Data Sources Up to the Result

Many plans are presented as trees. Leaf nodes are typically where input data is read; parent nodes receive rows from child nodes and then filter, combine, sort, or aggregate them. When reading a tree, usually start at the leaf nodes and follow the data upward to the root node.

Conceptual diagram example:

~~~text
Aggregate by customer_id
            |
          Join
         /    \
  Filter      Filter
    |            |
 Scan customers  Scan orders
~~~

In this diagram, both data sources are read and filtered before joining; the join result goes into the aggregation step. This is only an illustrative plan. The DBMS may change order, push conditions into scans, or pick different algorithms.

When inspecting each node, ask:

- Where does this node receive data from?
- How many rows does it produce?
- Does it filter, sort, combine, or buffer data?
- How many times does the parent node consume this result?
- Does this node's cost or time dominate the plan?

Some tools display trees upside down or place parent nodes before child nodes. Rely on parent/child relationships or data-flow arrows rather than screen position alone.

## 4. Understanding Estimates and Actual Metrics

Plans typically report several key fields. Exact labels depend on the DBMS; the names below are common in PostgreSQL and tools with equivalent concepts.

| Field | Meaning | How to Use |
|---|---|---|
| Startup cost | Estimated cost before the node can emit its first row. | Useful for queries fetching partial results or using `LIMIT`. |
| Total cost | Estimated cost for the node to finish. | Relative comparison across alternatives in the same context; not real wall-clock time. |
| Plan rows / estimated rows | Number of rows the optimizer predicts the node will output. | Compare against actual rows to spot cardinality misestimates. |
| Width | Estimated average size of one row, typically in bytes in some DBMSs. | Helps gauge row transfer, storage, and processing cost. |
| Actual time | Measured execution time when using analysis mode. | Identifies actually expensive steps; read alongside loops and row counts. |
| Actual rows | Actual number of rows produced by the node at runtime. | Compare with estimates to detect prediction errors. |
| Loops | Number of times the node executed. | A node that is fast per call can still incur huge total time if looped many times. |

### Cost Is Not Milliseconds

In PostgreSQL, cost is an internal unit derived from estimated CPU and I/O parameters. It is not milliseconds and should not be compared directly to wall-clock duration. Other DBMSs have their own cost models as well.

Total cost normally accumulates the costs of child steps per the optimizer's model. Do not sum the costs of every node in the tree as though each node were independent work; many costs already include descendant costs.

### Estimated Rows vs. Actual Rows

This is often one of the most informative comparisons. If the optimizer predicts a node outputs 100 rows while it actually outputs 100,000 rows, downstream steps may be planned on severely flawed assumptions.

For example:

~~~text
Hash Join
  estimated rows: 500
  actual rows:    120000
~~~

Large discrepancies can cause the optimizer to choose a hash join with an inadequate memory budget, choose a nested loop for an overly large dataset, or underestimate sort and aggregate costs. Find the earliest node in the tree where estimates begin diverging sharply; early misestimates propagate to upper nodes.

### Reading Actual Rows Together with Loops

In PostgreSQL, Actual Rows and Actual Time are normally displayed as averages per iteration of the node, while Loops shows how many times the node ran. To estimate total processed rows, consider both values. For instance, 10 rows per loop across 5,000 loops means the node was invoked repeatedly; looking at 10 rows alone underestimates the cost.

## 5. Recognizing Data Access Patterns

### Sequential Scan / Table Scan

The DBMS sequentially reads pages or rows of a table. This can be a sensible choice when:

- The table is small.
- Filter conditions return most rows.
- Sequential reads are cheaper than many index lookups and scattered row fetches.
- No suitable index exists, or the optimizer estimates a full scan is cheaper.

A Sequential Scan is not automatically a sign of a bad query. When a query needs most of the data, using an index can increase random I/O and run slower.

### Index Scan

The DBMS traverses an index to find matching keys, then fetches corresponding rows from the table. This access method is usually helpful when conditions have high selectivity and an index matches the columns or column order in the conditions.

An Index Scan can also be costly if results span many rows scattered across many pages. Having an index does not guarantee the optimizer will choose it.

### Index Only Scan

If an index contains all columns needed for reading and the DBMS can verify row visibility via MVCC or an equivalent mechanism, the DBMS can return results straight from the index without visiting the table for each row. In some DBMSs, visibility maps or storage state affect whether this occurs.

### Bitmap Scan and Combined Index Access

Some DBMSs can combine multiple conditions or indexes, build a bitmap of row locations, and then read the corresponding pages. This helps when more rows are needed than suit a single Index Scan yet a full table scan is unnecessary.

### Filter vs. Index Condition

Distinguish conditions used to locate entries in an index from conditions evaluated only after rows are read. In some PostgreSQL plans:

- `Index Cond` indicates conditions participating in index lookup.
- `Filter` indicates conditions evaluated on rows produced by the node.
- `Rows Removed by Filter` shows how many rows were discarded after that step.

If a scan reads huge numbers of rows only to discard nearly all via `Filter`, check whether the condition can be supported by an index or pushed down earlier. However, not every condition can become an index condition; data types, expressions, column order, and operators all matter.

## 6. Understanding JOIN Algorithms

A join query can execute using several algorithms. Reading the plan reveals which option the DBMS picked and whether that choice fits the data scale.

### Nested Loop

Nested Loop takes rows from one side and looks up matching rows on the other side. It usually fits when the outer side has few rows and the inner side has an efficient access path, such as an index on the join key.

If the outer side has thousands or millions of rows while the inner side undergoes a full scan every round, iteration count can explode. Check `Loops` on the inner node and rows per invocation.

### Hash Join

Hash Join typically builds a hash table from one input on the join key, then probes it with the other input. It is often effective for equi-joins on sufficiently large datasets. However, if the hash table exceeds its memory budget, the engine can split into multiple batches or spill temporarily to disk, raising cost.

When reading the plan, watch batch counts, memory used, and spill metrics if shown by the DBMS. Hash Join is not inherently better than Nested Loop; selection depends on cardinality and resources.

### Merge Join

Merge Join pairs two inputs already sorted by the join key by advancing through them in order. If data already has the required order, it can avoid sorting cost. If both inputs must be sorted first, factor in total cost.

### Reconciling with Join Conditions

For each join, verify:

- Does the join key match the business relationship?
- Is there row multiplication from one-to-many or many-to-many relationships?
- Can filter conditions shrink row counts before joining?
- Are estimated rows close to actual rows?
- Does the chosen algorithm fit row counts, indexes, and memory?

Do not reorder tables in the SQL query just to force an algorithm. The optimizer can reorder joins on its own. Before intervening with DBMS-specific hints or settings, diagnose why the plan is suboptimal.

## 7. Reading Sort, Aggregate, and Materialize

After reading and combining data, a query may need to sort, group, aggregate, or hold an intermediate result.

| Operator | Role | What to Observe |
|---|---|---|
| Sort | Sorts rows by keys. | Row count, data size, memory, and disk spilling. |
| Hash Aggregate | Builds groups via hashing and computes aggregates. | Group count, memory, batches, or spills. |
| Group/Stream Aggregate | Aggregates rows already ordered by grouping keys. | Whether input is pre-sorted or requires a prior sort. |
| Materialize | Holds a node's output for rereading. | Output size, number of rereads, and storage location. |
| Spool | Temporarily stores rows for reuse within the plan; naming varies by DBMS. | Whether it avoids recomputation or adds extra I/O and memory. |

If a query has `ORDER BY` without a matching index or pre-sorted input, a Sort step can appear. Large sorts can exceed memory thresholds and write temporary runs to disk. Inspect memory, disk, temp, or spill details provided by your DBMS tools.

`GROUP BY` can likewise use Hash Aggregate or order-based aggregation. Neither aggregate type is universally superior: group count, input ordering, row width, and memory all influence selection.

## 8. Reconciling Intent and Plan Through an Example

Query:

~~~sql
SELECT c.customer_id, SUM(o.amount) AS total_amount
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = 'NORTH'
  AND o.status = 'PAID'
GROUP BY c.customer_id
ORDER BY total_amount DESC
LIMIT 20;
~~~

When reading `EXPLAIN`, check each intent:

| Intent | Questions When Reading the Plan |
|---|---|
| Only `NORTH` region customers | Is the `region` condition applied early or late? How many rows does the scan read vs. discard? |
| Only `PAID` orders | Is an Index Cond or Filter used properly? Are estimated paid order counts close to reality? |
| Join on `customer_id` | Which join algorithm is picked? Are post-join row counts reasonable for the data relationship? |
| Aggregate by customer | Hash Aggregate or Group Aggregate? Is a prior sort needed? How many actual groups exist? |
| Sort total amount and take 20 rows | Sort or Top-N Sort? Can the DBMS use an appropriate row-limiting strategy? |

A plan may scan the entire `orders` table sequentially if the proportion of `PAID` orders is high and a sequential scan is cheaper than index access. That does not prove the query is broken. Conversely, if the table is massive and only a tiny fraction of rows qualify yet the plan reads almost the whole table, inspect statistics, indexes, filter expressions, and cardinality estimates.

## 9. Estimated Plans vs. Actual Plans

To understand differences between predictions and reality, know which `EXPLAIN` mode is being used.

### Estimated Plan

Plain `EXPLAIN` in many DBMSs only plans without executing the query. It reveals the optimizer's chosen operators, costs, and row counts. This is useful for inspecting optimizer choices before running an expensive query, though it provides no actual runtime metrics.

### Plans with Actual Metrics

Tools like PostgreSQL `EXPLAIN ANALYZE` or Actual Execution Plan in SQL Server run the query and collect metrics during execution. Some MySQL versions also support `EXPLAIN ANALYZE`. Actual metrics help validate estimates, with important caveats:

PostgreSQL example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT customer_id, SUM(amount)
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

`ANALYZE` runs the query for real measurements; `BUFFERS` adds page cache hit and disk read metrics; `VERBOSE` shows extra plan detail. Options and interpretation vary by DBMS. In SQL Server, enable Actual Execution Plan in management tools; in MySQL, use `EXPLAIN ANALYZE` if supported by your deployed version.

- Analysis runs can execute the real query.
- A `SELECT` can still invoke functions with side effects or expensive computation.
- `INSERT`, `UPDATE`, `DELETE`, or other statements can mutate data.
- Analysis mode adds measurement overhead and can alter cache state and system load.
- Timing from a single run does not represent every run or every load state.

For data-modifying statements, some DBMSs permit running inside a transaction and issuing `ROLLBACK` to undo database changes. However, rolling back does not necessarily reverse external side effects such as sending emails, calling HTTP endpoints, or writing to other systems. Only use this approach when you fully understand statement behavior and the test environment.

## 10. Finding Root Causes Rather Than Looking Only at High-Cost Nodes

When a query is slow, trace data flow to locate where cost or divergence originates. Common symptoms include:

| Symptom | Possibilities to Check |
|---|---|
| Estimated rows differ hugely from Actual rows | Stale statistics, skewed distribution, correlated columns, or hard-to-estimate conditions. |
| Nested Loop has very high Loops | Inner side is invoked too often; check indexes and outer cardinality. |
| Scan reads many rows while Filter drops nearly all | Condition is not used for efficient access; inspect indexes and filter expressions. |
| Sort or Hash spills | Insufficient memory, larger input than expected, or config/design needs review. |
| Join produces more rows than expected | Non-unique join keys, many-to-many relationship, or missing join condition. |
| Single node shows high duration | Check child nodes, loop counts, and wait times; do not blame one number alone. |
| Plan changes across parameters | Varying selectivity, parameter-sensitive plans, or DBMS plan caching. |

### Cardinality Misestimates Usually Propagate Upward

For example, if the optimizer predicts a filtered table yields 50 rows while it actually yields 50,000 rows, it may choose Nested Loop thinking the input is tiny. At runtime, the inner node gets invoked tens of thousands of times. A problem visible at the join may originate from a bad estimate at an earlier filter step.

Find the lowest node with a major misestimate, check statistics and conditions there, and re-evaluate upper nodes. This is usually far more effective than simply forcing a join type.

### Do Not Assume Index Scan Is Always Better Than Table Scan

If a condition returns most of a table, the DBMS may choose a sequential scan to avoid random I/O. Adding indexes increases storage space and write/update costs; it also does not guarantee a faster plan. Add or alter indexes only with evidence from real queries and representative workloads.

## 11. Workflow for Diagnosing Queries with EXPLAIN

Use this workflow when a query is slow or has a puzzling plan:

1. **Lock down intent:** record exact target result set, filters, join keys, grouping, ordering, and row limits.
2. **Inspect estimated plan:** identify scans, joins, sorts, aggregates, and materialization boundaries.
3. **Trace tree from leaves upward:** inspect data sources, access conditions, and rows flowing up each step.
4. **Reconcile cardinality:** if environment permits, capture Actual Plan and compare estimated rows with actual rows; check loops.
5. **Find bottlenecks:** inspect time, I/O, memory, spills, loop counts, and discarded rows.
6. **Check underlying causes:** statistics, data distribution, indexes, data types, expressions, parameters, and transaction isolation levels.
7. **Test one hypothesis-driven change:** e.g., update statistics, add a suitable index, or rewrite an expression while preserving semantics.
8. **Remeasure under comparable conditions:** use identical data, parameters, config, and measurement method; compare both results and cost.
9. **Verify correctness:** ensure the modified query still returns exact expected rows, counts, aggregates, and ordering.

Do not change multiple factors at once. Changing an index, query structure, and memory settings simultaneously makes it hard to tell which change made the difference.

## 12. Comparing Plans Fairly

When comparing two plans or two query formulations, keep test conditions consistent:

- Use the same dataset and identical input parameters.
- Run with comparable statistics and record the DBMS version.
- Distinguish cold-cache runs from warm-cache runs.
- Measure multiple times if latency fluctuates; examine medians and distributions rather than a single best run.
- Separate query execution time from result-transfer and application-processing time when possible.
- Verify results match in rows, duplicates, `NULL`s, and ordering.

A plan with a lower estimated cost does not guarantee lower actual runtime. Cost comes from the optimizer's model; data, cache, concurrent load, I/O, and hardware configuration affect real outcomes.

## Takeaways

`EXPLAIN` shows how the DBMS translates query intent into physical operators such as scans, joins, sorts, and aggregates. Read the tree following data flow, treat cost as an estimate, compare estimated rows against actual rows and loops when runtime data is available, and trace back to the earliest node showing divergence or unusual cost. A good plan is one that preserves semantics and fits the data, parameters, and deployment environment—not the plan with the most Index Scans or the lowest number displayed on screen.

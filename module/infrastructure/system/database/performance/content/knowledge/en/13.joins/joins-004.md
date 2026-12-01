# Predicate pushdown and the impact of join order

## Lesson objectives

A multi-table join query can process millions of rows even when the final result contains only a few hundred rows. A common cause is that filter predicates are applied late, after tables have already produced a large intermediate set. The query optimizer can push valid predicates down close to where data is read while reordering joins to reduce the number of rows processed. However, moving predicates is not always safe, especially with `LEFT JOIN`, `RIGHT JOIN`, and `FULL JOIN`.

In the **Joins** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains predicate pushdown, the impact of join order, and how to verify results with execution plans. The module trains a database performance tuning methodology grounded in load measurements, execution plans, statistics, and data access mechanisms; therefore, every change must be evaluated by estimated/actual row counts, read resources, and runtime under representative load.

After this lesson, you will be able to:

- Explain why early filtering usually shrinks intermediate dataset sizes.
- Identify predicates that can be pushed down into scans or subqueries.
- Understand how the optimizer reorders joins and selects join algorithms.
- Distinguish the meaning of predicates in `ON` vs. `WHERE`, especially with outer joins.
- Read `EXPLAIN (ANALYZE, BUFFERS)` to detect late filtering, poor join orders, and estimation discrepancies.
- Choose SQL rewrites, statistics updates, and tests to improve queries while preserving exact results.

## 1. Filtering data and joining in a query

A join combines rows from two or more relations according to a condition. If input tables have many rows, a join can generate a large intermediate result set before filters discard most of the data.

Suppose a sales system has three tables:

- `customers`: customer details and region.
- `orders`: orders, customer, creation timestamp, and status.
- `order_items`: products and quantities in each order.

The following query calculates revenue from completed orders by customers in a given region over a time range:

```sql
SELECT
    c.region,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE c.region = 'SOUTH'
  AND o.status = 'COMPLETED'
  AND o.created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-11-01 00:00:00'
GROUP BY c.region;
```

The `c.region` predicate relates only to the customers table; the status and time predicates relate only to the orders table. If these predicates can be applied right when reading each table, the DBMS reduces the number of rows entering subsequent joins.

For example, if `customers` has 10 million rows but the `SOUTH` region accounts for only 5%, pre-filtering can shrink the customer set to around 500 thousand rows. If `orders` holds multi-year history while the query needs only one month and one status, pre-filtering can also sharply cut the orders to join. These numbers are illustrative only; actual ratios must come from your system's data and statistics.

## 2. What is predicate pushdown?

**Predicate pushdown** is moving a filter predicate as close to the data source as possible, typically into a table scan, partition scan, or subquery. The goal is to discard unneeded rows before they pass through expensive operators such as joins, sorts, aggregates, or inter-node data transfers.

A simplified view:

```text
Late filtering:
  Read customers -------+
                        +--> JOIN --> JOIN --> FILTER --> GROUP BY
  Read orders ----------+
  Read order_items -----------------+

Early filtering (when valid):
  Read customers --> FILTER -+
                             +--> JOIN --> JOIN --> GROUP BY
  Read orders -----> FILTER -+
  Read order_items ----------+
```

The diagram illustrates the idea of shrinking input data; the actual physical plan chosen by the optimizer may not look identical to the diagram.

### 2.1. Local filter predicates vs. join predicates

Query conditions can be grouped into categories:

| Predicate group | Example | Where it can be applied |
|---|---|---|
| Single-table filter | `o.status = 'COMPLETED'` | Scan of the `orders` table |
| Join predicate | `o.customer_id = c.customer_id` | Join node or access path using the join key |
| Multi-table expression filter | `o.total > c.credit_limit` | Usually requires data from both sides, often at a join/filter node |
| Post-aggregation filter | `SUM(oi.quantity) > 10` | `HAVING`, after groups are formed |

A predicate depending on only one table is usually a good candidate for pushdown. A predicate needing values from both tables cannot be fully applied before the two sides are combined. However, the optimizer may transform expressions or derive equivalent predicates when valid.

### 2.2. Example of filtering before joining

You can clearly express the target set of orders using a CTE:

```sql
WITH recent_completed_orders AS (
    SELECT order_id, customer_id
    FROM orders
    WHERE status = 'COMPLETED'
      AND created_at >= TIMESTAMP '2026-10-01 00:00:00'
      AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
)
SELECT
    c.region,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM recent_completed_orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE c.region = 'SOUTH'
GROUP BY c.region;
```

The CTE clarifies intent and shows the order set is constrained. However, a CTE does not automatically guarantee data is materialized or executed first. PostgreSQL 12 and later can typically inline non-recursive, side-effect-free CTEs referenced once; the optimizer continues optimizing across the whole query. `MATERIALIZED` can request a materialization boundary, while `NOT MATERIALIZED` permits inlining where supported. Other DBMSs have their own rules.

Do not create a CTE solely to force execution order without evidence. A materialization boundary can block certain transformations and force the DBMS to write and read an intermediate set. Compare plans before deciding to use `MATERIALIZED` or an equivalent construct.

### 2.3. Sargability: predicates must be able to leverage access paths

Pushing a predicate down to a scan does not automatically mean an index can be used. The predicate needs a form compatible with the index and data type. For example, with a B-tree index on `created_at`, writing a time range as follows is usually easier to exploit:

```sql
WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-01 00:00:00'
```

Compared to wrapping the column in a function:

```sql
WHERE DATE(created_at) = DATE '2026-10-15'
```

The second expression may not directly use a standard B-tree index on `created_at`, depending on the DBMS and optimizer transformations. You can rewrite it as an equivalent time range or create an expression index if queries frequently use that expression. For timezone-aware columns, clarify the business timezone before rewriting the predicate so the result set does not change.

Principles that support pushdown and index access:

- Compare columns against constants or parameters with compatible data types.
- Avoid type casts or function calls on indexed columns unless a matching expression index exists.
- Use half-open intervals for date/time filters to handle boundaries accurately.
- Select only needed columns, avoiding `SELECT *` when full rows are unnecessary.
- Preserve logical equivalence when rewriting; do not change NULL, collation, or data-type semantics.

## 3. How does the optimizer change join order?

For inner joins, combination order can usually be changed without altering the logical result. For example, in relational algebra:

\[
(A \bowtie B) \bowtie C \equiv A \bowtie (B \bowtie C)
\]

When join conditions and semantics allow, the optimizer can choose to join the two tables with the smallest combined result first, then join that output with the remaining table. The goal is usually to shrink intermediate row counts and overall cost.

Suppose:

- `orders` has 50 million rows.
- `customers` has 5 million rows, of which only a small fraction belong to the queried region.
- `order_items` has 200 million rows, averaging a few rows per order.
- The query only needs completed orders in one month and customers in one region.

One plan might start by filtering `orders` and `customers`, then joining those smaller sets with `order_items`. Another plan might start from a partition of `orders`, use an index on `customer_id` or `order_id`, or choose a different join algorithm. Optimal order cannot be determined from total table row counts alone; you need post-filter row counts, key duplication, data distribution, and access costs.

### 3.1. Why does join order affect performance?

Every join produces an output row set. If both sides have many duplicate keys, output row counts can be significantly larger than either input. Feeding a large set into multiple downstream joins increases:

- Rows that must be matched and processed.
- Memory for hash tables or sorts.
- I/O if intermediate data exceeds memory.
- Inner scan iterations in nested loops.
- Data transferred between workers or nodes in distributed systems.

A good join order typically keeps intermediate sets reasonable. However, "join the smallest table first" is only a rule of thumb. A small table lacking a suitable access path or having an unfavorable join-key distribution can still yield a poor plan. Optimal join order must account for both post-filter cardinality and each algorithm's cost.

### 3.2. Row estimates drive the choice

The optimizer does not test-run every join order on full data. It uses statistics to estimate row counts after filters and joins, then compares projected costs of candidate plans.

For example, if statistics estimate `status = 'COMPLETED'` returns 2% of orders when reality is 70%, the optimizer may choose a nested loop assuming a small input set. At runtime, the inner scan repeats far too many times and the query runs much slower than expected.

Common causes of misestimates:

- Statistics not updated after major data changes.
- Skewed data distribution where certain values occur very frequently.
- Filter columns are correlated, yet the optimizer assumes independence.
- Distinct value counts or join-key duplication rates are misestimated.
- Runtime parameters differ from planning values or vary widely in selectivity.
- Conditions involve expressions, data types, or functions that hinder estimation.

In PostgreSQL, `ANALYZE` updates basic statistics; extended statistics such as `dependencies`, `mcv`, and `ndistinct` can improve multi-column correlation estimates within the same table. They do not automatically model all correlations across tables. Identify the type of discrepancy before raising statistics targets or creating extended statistics.

## 4. Join algorithms and their relationship to join order

Join order and join algorithm are two related yet distinct decisions. Join order determines which relations are combined first; the algorithm determines how each join is executed.

### 4.1. Nested Loop Join

Nested loop iterates through rows on the outer side, then finds matching rows on the inner side. It can be efficient when the outer side is small and the inner side has a good index on the join key.

```text
Nested Loop
  -> filtered outer row set (few rows)
  -> Index Scan on inner table by join key
```

If the outer side has 100 rows and each inner index scan reads only a few rows, nested loop can be very fast. But if the outer side actually has millions of rows, repeating inner scans can become expensive. When reading a plan, inspect `loops` on the inner node and actual rows per loop.

### 4.2. Hash Join

Hash join typically builds a hash table from one side, then scans the other side to find matching keys. It usually suits large datasets when the join condition is an equality predicate and ordered output is unnecessary.

```text
Hash Join
  Hash Cond: (o.customer_id = c.customer_id)
  -> Scan probe side
  -> Hash
       -> Scan build side
```

Build-side size, allocated memory, and actual row counts strongly impact performance. If the hash table does not fit in memory, PostgreSQL may split into batches and use temporary storage. Check batch info, disk usage, and buffers in the plan when this happens.

### 4.3. Merge Join

Merge join combines two inputs already sorted by the join key. It can be efficient when inputs already have compatible order from indexes or when sort cost is amortized across other operations. If two very large sets must be sorted solely to merge, sorting cost can be substantial.

### 4.4. Comparison table

| Algorithm | Typically suitable | Risks to monitor |
|---|---|---|
| Nested Loop | Small outer side; inner side has an index or cheap lookup | High `loops`, repeated inner scans, wrong outer estimates |
| Hash Join | Large sets, equality condition, no pre-sorted input needed | Large hash table, batches/spill to disk, memory pressure |
| Merge Join | Both inputs ordered by join key or sorting is beneficial | Sort consumes CPU/memory/I/O, mismatched input order |

Do not force an algorithm solely from a node name. If the optimizer picked nested loop, it may be relying on a small input estimate and cheap index lookups. Investigate why that estimate is accurate or flawed before changing configuration.

## 5. Limits of pushdown: ON, WHERE, and outer joins

A common SQL rewrite mistake is moving predicates between `ON` and `WHERE` without considering outer join semantics. With inner joins, many predicates can be transformed equivalently. With outer joins, unmatched rows are padded with `NULL` values, so predicate placement can alter the result.

### 5.1. INNER JOIN

With an inner join, a single-sided filter predicate can usually be placed in `WHERE` or in the join condition while keeping equivalent results if expressions and types match:

```sql
-- Approach 1
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'COMPLETED';

-- Approach 2
SELECT c.customer_id, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'COMPLETED';
```

The two queries above share identical inner join semantics. The optimizer can typically push `o.status` down to the `orders` scan regardless of where it is written. Even so, verify the plan and avoid rewriting when expressions contain volatile functions, type casts, or special semantics.

### 5.2. LEFT JOIN: predicate on the right table

Suppose you need to list all customers and their paid orders if any exist. The correct query for the requirement:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
```

Because `o.status = 'PAID'` is in `ON`, it restricts which rows on the right side qualify as matches. Customers with no paid orders still appear with `NULL` in `o.*` columns.

If that predicate is moved down to `WHERE`:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

Rows without orders will have `o.status = NULL`; the `WHERE` predicate does not retain them. The result therefore drops customers without paid orders and behaves like an inner join with respect to that predicate.

### 5.3. LEFT JOIN: predicate on the left table

Predicate placement on the preserved side can also alter results:

```sql
-- Keep all customers; match orders only if customer is in SOUTH region
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND c.region = 'SOUTH';
```

Customers in other regions are still returned, just with no matched orders. If `c.region = 'SOUTH'` is placed in `WHERE`, customers outside that region are excluded from the output. Therefore, never move predicates between `ON` and `WHERE` mechanically.

### 5.4. FULL JOIN and outer joins

`RIGHT JOIN` has symmetric semantics to `LEFT JOIN`; `FULL JOIN` preserves unmatched rows from both sides. Filter predicates on a side that can produce `NULL`s must be analyzed under SQL's three-valued logic. A condition in `WHERE` can discard NULL-extended rows produced by an outer join, significantly changing the result.

The optimizer may push certain predicates across an outer join when equivalence is proven, or simplify an outer join into an inner join when a condition on the nullable side rejects all NULL-extended rows. Still, these transformations are bounded by semantics. When rewriting queries manually, test both matched and unmatched cases along with NULL values.

## 6. Conditions that limit or prevent pushdown

Not every predicate can be pushed down to a scan. Common barriers include:

- **Outer joins:** unmatched rows and NULL-generation boundaries must be preserved.
- **Aggregation:** group filters (`HAVING`) usually apply only after groups are formed; predicates on input columns may be pushed before aggregation if equivalent.
- **Window functions:** filtering before or after a window alters the row set participating in calculations and ranking results.
- **LIMIT/OFFSET:** pushing filters across limits can change which rows are selected; it is not always equivalent.
- **Set operations:** `UNION`, `INTERSECT`, `EXCEPT` follow specific rules; push predicates only if results and duplicate handling remain identical.
- **Volatile or side-effecting functions:** changing call counts or timing can alter behavior.
- **CTEs or subqueries with materialization boundaries:** the optimizer may not push predicates across the boundary.
- **Data types, collations, and NULLs:** type casts, string comparisons, or NULL conditions can break rewrite equivalence.

Some DBMSs also enforce security boundaries such as security barrier views or row-level security policies, which can restrict predicate movement to preserve semantics and security.

## 7. Reading EXPLAIN to spot late filtering and join order

In PostgreSQL, `EXPLAIN` displays the plan tree. Read from leaf nodes (scans) up to parent nodes (joins, aggregates, sorts). `EXPLAIN (ANALYZE, BUFFERS)` executes the statement and adds actual runtime metrics.

```sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT
    c.region,
    SUM(oi.quantity * oi.unit_price) AS revenue
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE c.region = 'SOUTH'
  AND o.status = 'COMPLETED'
  AND o.created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-11-01 00:00:00'
GROUP BY c.region;
```

### 7.1. Key fields

| Field/node | How to interpret |
|---|---|
| `Seq Scan` / `Index Scan` / `Bitmap Heap Scan` | How data is read from each relation |
| `Index Cond` | Condition used to locate entries in an index |
| `Filter` | Condition checked on rows at that node; may indicate partial filtering applied after the access path |
| `Hash Cond` / `Merge Cond` | Condition used for the corresponding join |
| `Join Filter` | Extra condition evaluated at the join node |
| `Rows Removed by Filter` | Rows discarded at the node by the filter |
| `Rows Removed by Join Filter` | Rows or row pairs discarded by the join filter |
| `estimated rows` and `actual rows` | Compare estimated vs. actual row counts |
| `loops` | Number of times the node executed; especially important for nested loops |
| `Buffers` | Shared/local/temp buffer usage reported in output |
| `Planning Time` / `Execution Time` | Reported planning and execution times |

Not every `Filter` is a bug. A condition may sit at that node for semantic reasons, cost reasons, or lack of a matching index. Check row counts before and after filtering, buffer counts, and node timing to gauge the overhead.

### 7.2. Detecting misestimates

Suppose a plan shows:

```text
Nested Loop  (cost=... rows=100 ...)
  (actual time=... rows=250000 loops=1)
  -> Index Scan ... (rows=100)
       (actual ... rows=5000 loops=1)
  -> Index Scan ... (rows=1)
       (actual ... rows=50 loops=5000)
```

This illustrates a case where actual rows exceed estimates. The inner scan is invoked 5,000 times and returns far more rows each time than expected; total work can surge. Inspect statistics, key duplication, and filter predicates before concluding nested loop is wrong.

If a filter appears above a join and discards most rows, ask:

1. Does the condition depend on only a single table?
2. Can it be applied earlier without changing the result?
3. Is there an index or partition pruning supporting the condition?
4. Does the optimizer have good enough statistics to estimate post-filter row counts?
5. Is there an outer join, aggregate, LIMIT, or materialization boundary blocking pushdown?

### 7.3. Join order reflected in the plan tree

In a plan tree, lower join nodes execute before upper join nodes. For example:

```text
Hash Join
  Hash Cond: (o.customer_id = c.customer_id)
  -> Hash Join
       Hash Cond: (oi.order_id = o.order_id)
       -> Scan order_items
       -> Scan orders (filtered)
  -> Hash
       -> Scan customers (filtered)
```

This is only one illustrative order. Another plan might join customers with orders first and then join line items. To understand the choice, inspect estimated/actual rows on each branch and total access cost rather than just looking at textual table order in the SQL.

## 8. Strategies to improve queries

### 8.1. Write clear predicates that can leverage indexes

Place predicates directly on columns with matching data types and avoid unnecessary conversions. Use range conditions for time filtering. If queries frequently filter on multiple columns, consider composite indexes based on predicate order, selectivity, and other queries.

### 8.2. Reduce columns and rows before joining

Select only needed columns. If a large table only needs a key set for joining, avoid carrying wide payloads across multiple join nodes. However, do not add `DISTINCT` or aggregates solely to shrink rows if doing so alters semantics or introduces extra sort/hash costs.

### 8.3. Use EXISTS when only existence checks are needed

If the goal is to retrieve customers with at least one completed order, there is no need to return every customer-order pair. This can be expressed with `EXISTS`:

```sql
SELECT c.customer_id, c.region
FROM customers AS c
WHERE c.region = 'SOUTH'
  AND EXISTS (
      SELECT 1
      FROM orders AS o
      WHERE o.customer_id = c.customer_id
        AND o.status = 'COMPLETED'
  );
```

`EXISTS` expresses a semi-join: each customer is returned at most once when at least one qualifying row exists. Writing `JOIN` followed by `DISTINCT` can generate many intermediate rows before deduplication. The optimizer may transform some query forms into semi-joins automatically, yet `EXISTS` directly states intent and avoids unintended row multiplication.

### 8.4. Update and improve statistics

If actual rows diverge widely from estimated rows, check `ANALYZE` recency, distribution skew, and column correlations. In PostgreSQL:

```sql
ANALYZE customers;
ANALYZE orders;
ANALYZE order_items;
```

For correlated columns within the same table, consider extended statistics:

```sql
CREATE STATISTICS orders_status_region_stats
    (dependencies, mcv)
ON status, sales_channel
FROM orders;

ANALYZE orders;
```

The example above only makes sense if `sales_channel` is an existing column and the two columns are correlated in the data. Extended statistics carry storage and collection costs; create them based on observed estimation discrepancies. They cannot directly model correlations across separate tables.

### 8.5. Consider partition pruning

If a large table is time-partitioned, filter predicates on the partition key can skip irrelevant partitions. For instance, querying October orders only needs to read partitions covering that period if the predicate aligns with the partitioning strategy. Check the plan to verify whether partitions are pruned. Wrapping the partition key in a function or incompatible cast can hinder pruning depending on the DBMS.

### 8.6. Do not force join order before understanding the optimizer

Some DBMSs offer hints or settings restricting join reordering. PostgreSQL has parameters like `join_collapse_limit` that affect flattening and reordering explicit joins. Forcing order can help in a measured, reproducible case, yet easily makes queries degrade when data or statistics shift.

Before using hints or settings to lock join order:

- Verify whether estimated rows are trustworthy.
- Check whether indexes, partition pruning, and filter predicates are already leveraged.
- Test across multiple parameter values and load levels.
- Re-measure after updating statistics or data changes.
- Document the rationale, scope, and conditions for revisiting the hint.

## 9. Practical walkthrough: from a poor plan to a better plan

Suppose a reporting query joins `customers`, `orders`, and `order_items`, while actually needing only customers in one region and completed orders within one month.

**Step 1 — Record the baseline.** Run the original query with `EXPLAIN (ANALYZE, BUFFERS)`. Save runtime, actual rows, estimated rows, loops, buffers, temp I/O, and join algorithms.

**Step 2 — Identify local filters.** Check whether `c.region`, `o.status`, and `o.created_at` are applied at each table's scan. If a filter appears after a join, investigate semantic reasons or optimizer limitations.

**Step 3 — Check access paths.** Check whether indexes matching filter predicates and join keys already exist. For example, an index on `orders(created_at, customer_id)` or `(status, created_at, customer_id)` may help depending on selectivity and other queries; do not create an index based solely on the example.

**Step 4 — Inspect estimates.** If actual rows deviate far from estimates, update statistics and inspect distributions and column correlations. Re-measure before changing SQL.

**Step 5 — Test a controlled rewrite.** You may use a CTE/subquery to clarify the filtered order set, while confirming the optimizer still inlines or selects a good plan. For existence-only queries, consider `EXISTS` to prevent row multiplication.

**Step 6 — Verify semantics.** If the query contains outer joins, compare before/after outputs on unmatched rows, multiple matches, and NULL values. Ensure moving predicates does not drop preserved rows.

**Step 7 — Re-measure the full workload.** Compare p50/p95/p99, throughput, CPU, I/O, temp spills, lock waits, and latencies of other queries. Keep the change only when business results are unchanged and performance gains are confirmed.

## 10. Common misconceptions

- **"Every predicate should go into a CTE to filter early."** The optimizer may inline CTEs; unnecessary materialization can block cross-query optimization opportunities.
- **"The smallest table must always be joined first."** Account for post-filter row counts, key duplication, indexes, and join algorithms.
- **"Table order in FROM is always execution order."** For inner joins, the optimizer can usually reorder; outer joins and semantic boundaries constrain transformations.
- **"Moving a predicate from WHERE to ON is always equivalent."** This may hold for inner joins, but alters results for outer joins.
- **"A Filter on a top node is always a bug."** It may be semantically required or cheaper; measure row counts and resource usage.
- **"Nested Loop is always slow on large tables."** It can perform well when the outer side is small and inner lookups have effective indexes.
- **"Hash Join always needs entire tables in RAM."** Hash join can split into batches and use temporary storage; spilling increases cost but does not necessarily fail the query.
- **"Forcing join order fixes every bad plan."** If statistics are wrong or predicates cannot use indexes, hints only mask symptoms and go stale quickly.
- **"EXPLAIN cost equals actual runtime."** Cost is an estimate; `ANALYZE`, buffers, and load tests are needed for evaluation.

## 11. Checklist for optimizing predicate pushdown and join order

- [ ] Identified resource-heavy queries and workloads using metrics.
- [ ] Classified single-table filter predicates, join predicates, and post-aggregation predicates.
- [ ] Checked whether filters are applied at scans or after joins.
- [ ] Confirmed predicates can leverage indexes or partition pruning.
- [ ] Compared estimated rows against actual rows at scan and join nodes.
- [ ] Inspected `loops`, join algorithms, buffers, and temp I/O.
- [ ] Checked statistics, data skew, and cross-column correlations.
- [ ] Preserved `ON`/`WHERE` semantics, NULLs, and unmatched rows in outer joins.
- [ ] Considered `EXISTS` when only existence checks are required.
- [ ] Measured before/after with identical data, parameters, and representative concurrency.
- [ ] Checked the impact of changes on other queries and transactions.

## Conclusion

Predicate pushdown reduces data flowing through joins, while join reordering helps the optimizer control intermediate set sizes and per-algorithm costs. Both techniques depend on row estimation accuracy, index structure, data distribution, and query semantics.

When tuning, identify local predicates, verify whether predicates can use indexes or partition pruning, read the join tree, and compare estimated vs. actual row counts. Above all, preserve outer join semantics when moving predicates between `ON` and `WHERE`. Keep changes only after verifying identical data outputs and proving better performance through before/after measurements on a representative workload.

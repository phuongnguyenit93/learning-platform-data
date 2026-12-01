# Predicate Pushdown, Eliminating Redundant Computations, and Equivalent Query Rewrites

A SQL statement can return the exact right result yet still force the database to read, compute, and transfer far more data than necessary. A query may filter data too late, evaluate the same expression multiple times, join a table solely to check existence, or perform unnecessary intermediate steps. This redundant work increases CPU, I/O, memory usage, lock hold duration, and latency.

In the **Query Optimizer** chapter, this lesson focuses on three groups of techniques: pushing filter predicates closer to the data source, eliminating unnecessary computations or operations, and rewriting SQL into equivalent forms capable of producing better execution plans. This approach serves the goal of the **DATABASE_PERFORMANCE** module: optimizing performance based on workload measurement, execution plans, statistics, and data access mechanisms.

A rewrite is only valuable when it preserves results under SQL semantics and delivers measurable benefit. Therefore, this lesson consistently asks two questions: is the transformation equivalent across all relevant cases, and does the post-rewrite execution plan actually reduce work?

## Learning Objectives

After this lesson, you will be able to:

- Explain predicate pushdown and why filtering data early typically reduces processing cost.
- Identify filter predicates that can leverage indexes, partition pruning, or other access paths.
- Rewrite expressions to avoid unnecessary functions or type conversions on filtered columns.
- Eliminate repeated computations, unused columns, redundant joins, and unnecessary subqueries.
- Choose appropriate `JOIN`, `EXISTS`, `IN`, or `UNION` formulations while preserving row multiplicity and NULL semantics.
- Recognize rewrite scenarios that easily alter results, such as outer joins, NULLs, duplicate rows, `LIMIT`, aggregates, and sort order.
- Verify transformations using representative data, execution plans, and before/after measurements.

## 1. Optimization Mindset: Reduce Work Before Adding Resources

When a query is slow, the first instinct is sometimes to add an index or increase memory. Yet if the query is processing too many rows or repeating calculations, a more effective approach may be eliminating unnecessary work directly in the SQL structure.

A query typically passes through operations such as scan, filter, join, projection, sort, and aggregate. Each operation can produce an intermediate dataset. If a filter keeps only 1% of the data but runs after a large join, the DBMS may process far more rows than needed. If a query selects all columns while the application uses only two, data transfer and intermediate memory can grow unnecessarily.

The general principle can be visualized as:

~~~text
Data source
    |
    v
Filter out unnecessary rows early
    |
    v
Keep only required columns
    |
    v
Perform joins / computations on a smaller dataset
    |
    v
Sort or aggregate the remaining data
    |
    v
Return results
~~~

This is a logical guideline. The optimizer may automatically move filters, prune unused projections, or reorder joins. Even so, SQL authors still need to write clear statements, avoid blocking valid transformations, and verify whether the optimizer actually picked a good plan.

## 2. Predicate Pushdown

### 2.1. What Is a Predicate?

A predicate is a conditional expression that evaluates to TRUE, FALSE, or UNKNOWN under SQL's three-valued logic. Conditions in `WHERE`, `HAVING`, and `ON` are common examples.

~~~sql
SELECT order_id, customer_id, total
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-11-01';
~~~

The two conditions in `WHERE` are predicates. They determine which rows are retained.

Predicate pushdown means moving filter conditions as close to the data source as possible to reduce the number of rows flowing through subsequent operators. Depending on query structure, a predicate may be pushed into a subquery, derived table, view, scan, or join input.

### 2.2. Why Does Early Filtering Help?

Suppose the `orders` table has 10 million rows, of which only 100,000 have status `PAID`. A query needs to combine `orders` with `order_items`. Filtering `PAID` before the join can shrink the join input dramatically.

Logical illustration:

~~~sql
-- Writing style that explicitly fetches matching orders first.
SELECT o.order_id, i.product_id, i.quantity
FROM (
    SELECT order_id
    FROM orders
    WHERE status = 'PAID'
) AS paid_orders
JOIN order_items AS i
  ON i.order_id = paid_orders.order_id;
~~~

This query pulls `order_id` from the filtered orders first and then joins with `order_items`. The optimizer may perform an equivalent pushdown automatically even when the SQL is written differently.

Potential benefits include:

- Fewer input rows for joins, sorts, and aggregates.
- Fewer data pages read if predicates enable index access or partition pruning.
- Less memory needed for hash tables or intermediate buffers.
- Fewer rows passed between operators or across the network in distributed queries.
- Lower risk of temporary data spilling to storage.

However, early filtering does not always make a query faster. If a condition selects most of the table, the DBMS may still need a scan. If splitting into a subquery causes a DBMS to materialize intermediate data, cost may rise. Always inspect the actual execution plan.

### 2.3. Predicate Pushdown Through Derived Tables and Views

A query may wrap a table inside a derived table or view:

~~~sql
SELECT *
FROM (
    SELECT order_id, customer_id, status, total
    FROM orders
) AS order_view
WHERE status = 'PAID';
~~~

Semantically, the `status` condition can be pushed into the inner query because the derived table does not alter the row set. Optimizers can usually flatten or merge such subqueries.

However, not every view or subquery can be flattened. `DISTINCT`, `GROUP BY`, window functions, `LIMIT`, `OFFSET`, set operations, materialization hints, or DBMS-specific rules can restrict transformations. In some cases, an outer predicate filters only after the intermediate dataset has been built.

When you suspect a filter has not been pushed down, inspect the plan to see whether the condition appears at the scan or in a Filter node above it. Do not rely solely on where `WHERE` sits in the SQL text.

## 3. Pushing Predicates Through JOINs

### 3.1. INNER JOIN

With an `INNER JOIN`, a condition referencing only one side of the join can generally be applied to that side before the join while preserving the result.

~~~sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.region = 'NORTH';
~~~

The predicate `c.region = 'NORTH'` depends only on `customers`. The DBMS can filter `customers` first and then join with `orders`. This can reduce the number of rows on that input side.

Writing the condition directly inside a derived table can sometimes make intent easier to read:

~~~sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN (
    SELECT customer_id, customer_name
    FROM customers
    WHERE region = 'NORTH'
) AS c
  ON c.customer_id = o.customer_id;
~~~

Both forms can produce the same result and the same plan. If the optimizer already pushes predicates down, adding a subquery yields no benefit. Keep the more maintainable SQL form unless the plan proves there is an issue.

### 3.2. LEFT JOIN and Conditions in ON vs. WHERE

With an outer join, predicate placement can change the result. This is one of the most common rewrite bugs.

Suppose you need to list all customers along with their `PAID` orders if any exist:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
~~~

The `status` condition in `ON` restricts which `orders` rows are matched. Customers without `PAID` orders still appear with `NULL` values for the `orders` columns.

If you move the condition to `WHERE`:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
~~~

Rows without orders have `o.status = NULL`; the predicate evaluates to UNKNOWN and those rows are filtered out. The query now behaves like an `INNER JOIN` with respect to that condition, so customers without `PAID` orders disappear.

Practical rules:

- Conditions restricting matched rows on the nullable side of an outer join usually belong in `ON` if unmatched left-side rows must still be preserved.
- `WHERE` conditions filter results after the join and can eliminate NULL-extended rows.
- Move a predicate across an outer join only after proving equivalence under NULLs and three-valued logic.

### 3.3. Conditions Referencing Both Sides

A predicate referencing columns from both tables can usually only be evaluated once values from both sides are available, for example:

~~~sql
SELECT o.order_id, i.product_id
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE i.quantity > o.minimum_quantity;
~~~

Independent predicates for each table can be pushed down before the join, while the condition comparing `i.quantity` with `o.minimum_quantity` needs both sides. The optimizer may exploit join conditions or constraints to infer additional filter predicates, provided results are preserved.

## 4. Pushing Predicates into Subqueries and Aggregations

### 4.1. WHERE and HAVING Serve Different Roles

`WHERE` filters rows before aggregation; `HAVING` filters groups after aggregation.

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total) > 100000;
~~~

Here, `status = 'PAID'` can filter individual rows before grouping. The condition `SUM(total) > 100000` depends on the aggregated group result and is evaluated after aggregation.

You cannot replace every `HAVING` condition with `WHERE`. For example:

~~~sql
-- Filter groups whose total revenue exceeds 100000.
HAVING SUM(total) > 100000
~~~

This is not equivalent to filtering orders with `total > 100000` before summing. The two conditions describe different datasets.

### 4.2. Pushing Predicates on Grouping Keys

A predicate referencing only grouping columns can in many cases be moved from `HAVING` down to `WHERE`:

~~~sql
-- Form that filters after grouping
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING customer_id = 42;
~~~

Can be written as:

~~~sql
-- Form that filters before grouping
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE customer_id = 42
GROUP BY customer_id;
~~~

Because `customer_id` is a grouping key, every row in the group shares that same value. Filtering before aggregation reduces the number of rows processed. Optimizers can usually perform this transformation automatically.

### 4.3. Aggregation and Predicates on Base Data

For aggregation queries, filtering early usually helps shrink the input:

~~~sql
SELECT customer_id, SUM(total) AS revenue
FROM orders
WHERE created_at >= DATE '2026-11-01'
  AND created_at < DATE '2026-12-01'
GROUP BY customer_id;
~~~

If the time predicate aligns with an index or partition key, the DBMS can read only the relevant regions. Inspect actual rows entering the aggregation and blocks read to confirm the benefit.

## 5. Sargability: Writing Predicates to Leverage Access Paths

### 5.1. Concept

"Sargable" refers to a predicate that the DBMS can use effectively to seek key ranges in an index or choose an efficient access path. The term is most commonly used in relation to B-tree indexes. Not every non-sargable predicate is slow, and optimizers may have special techniques for certain expressions. Still, how a condition is written can heavily influence index usability.

### 5.2. Avoid Wrapping Columns in Functions Unnecessarily

For example:

~~~sql
-- May have difficulty using a regular index on created_at.
SELECT order_id
FROM orders
WHERE DATE(created_at) = DATE '2026-11-19';
~~~

The expression `DATE(created_at)` applies a function to every column value. A standard index on `created_at` may not directly support this predicate, depending on the DBMS and optimizer rewrite capabilities.

It can be rewritten as a half-open range:

~~~sql
SELECT order_id
FROM orders
WHERE created_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND created_at <  TIMESTAMP '2026-11-20 00:00:00';
~~~

The new predicate compares the column directly against two timestamps, usually enabling a range scan on the `created_at` index. Using a half-open interval avoids guessing timestamp precision and avoids missing late-day timestamps.

Timezone and data types must be handled accurately. If `created_at` stores UTC while date boundaries are defined in a local timezone, convert the boundary parameters consistently. Rewriting with the wrong timezone can alter the result set.

### 5.3. Avoid Type Conversions on Columns

Suppose `customer_id` is an integer. Writing the condition like this can force the DBMS to cast the column:

~~~sql
WHERE CAST(customer_id AS VARCHAR(20)) = '42'
~~~

If the application already holds a numeric value, pass the parameter with the matching type:

~~~sql
WHERE customer_id = 42
~~~

Or use a bind parameter with the appropriate data type. Implicit or explicit casting behavior depends on the DBMS, collation, and parameter type; in some cases the optimizer can still use an index, and in others it cannot. Always inspect the plan instead of assuming.

### 5.4. LIKE and Wildcards

The predicate:

~~~sql
WHERE email LIKE 'user%'
~~~

can use a B-tree index in many DBMSs under a compatible collation because the prefix is fixed. By contrast:

~~~sql
WHERE email LIKE '%example.test'
~~~

has a leading wildcard, making it hard for a standard B-tree to locate the start of matching keys. Full-text search, trigram indexes, reverse indexes, or specialized search mechanisms may be required depending on requirements and the DBMS.

Do not change a `LIKE` expression if doing so alters collation, case sensitivity, or Unicode semantics. String matching requires verifying the system's exact comparison rules.

### 5.5. OR and Access Path Choices

An `OR` predicate can make it harder for the optimizer to use a single index, though many DBMSs support bitmap ORs or index merges. For example:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id = 42
   OR assigned_agent_id = 17;
~~~

If both columns have suitable indexes, the optimizer may combine the row identifier sets. Rewriting to `UNION` can be helpful in some cases, provided duplicate semantics are handled properly:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id = 42
UNION
SELECT order_id
FROM orders
WHERE assigned_agent_id = 17;
~~~

`UNION` deduplicates across all selected columns. That can be equivalent to `OR` in this example when selecting only `order_id` (assuming uniqueness), at the cost of extra sort/hash work for deduplication. If `UNION ALL` is used, orders matching both conditions appear twice, unlike `OR`. If additional non-unique columns are selected, deduplication rules can also diverge from expectations. Identify row keys and test with overlapping rows.

## 6. Eliminating Unnecessary Computations and Data

### 6.1. Select Only Needed Columns

`SELECT *` can force the DBMS to read and transfer unnecessary columns, especially when a table contains large text, JSON, or binary payloads.

~~~sql
-- Only status and total are needed, yet every column is fetched.
SELECT *
FROM orders
WHERE customer_id = 42;
~~~

Select only the columns the application actually needs:

~~~sql
SELECT order_id, status, total
FROM orders
WHERE customer_id = 42;
~~~

Narrowing the projection can reduce bytes read, intermediate memory, network traffic, and enable covering indexes in some cases. Still, a DBMS might avoid reading unused columns of `SELECT *` if an upper projection prunes them; check the actual plan and data transfer cost.

### 6.2. Eliminate Repeated Expressions

If the same complex expression is computed multiple times, it can be computed once in a derived table or CTE to clarify intent:

~~~sql
SELECT order_id,
       total * tax_rate AS tax_amount,
       total + total * tax_rate AS grand_total
FROM orders;
~~~

The expression can be structured as:

~~~sql
SELECT order_id,
       tax_amount,
       total + tax_amount AS grand_total
FROM (
    SELECT order_id,
           total,
           total * tax_rate AS tax_amount
    FROM orders
) AS calculated;
~~~

This improves structural clarity, though it does not guarantee the DBMS computes the expression only once. The optimizer may inline the derived table and recompute it, or perform common subexpression elimination automatically. If an expression is very expensive, inspect the plan and CPU profile. Do not use a CTE assuming it always materializes or always caches results; behavior depends on DBMS and version.

### 6.3. Avoid Repeated Function Calls or Scalar Subqueries

A correlated scalar subquery may be executed once per outer row:

~~~sql
SELECT c.customer_id,
       (SELECT MAX(o.created_at)
        FROM orders AS o
        WHERE o.customer_id = c.customer_id) AS last_order_at
FROM customers AS c;
~~~

If `customers` has many rows, the subquery may execute repeatedly or be transformed by the optimizer into another form. You can test pre-aggregating once and joining:

~~~sql
SELECT c.customer_id, x.last_order_at
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, MAX(created_at) AS last_order_at
    FROM orders
    GROUP BY customer_id
) AS x
  ON x.customer_id = c.customer_id;
~~~

This rewrite can be efficient if `orders` is scanned and aggregated once. However, if only a few customers are selected and an index on `orders(customer_id, created_at)` is very efficient, scalar lookup can be cheaper. Compare both plans across representative customer counts and data distributions.

### 6.4. Avoid Unnecessary Formatting and Conversions in the DBMS

Date, number, or string formatting functions can consume CPU and make results harder to reuse. If the application just needs typed data, return native types and format in the presentation layer when appropriate.

However, do not move business logic to the client if doing so breaks consistency, filtering, sorting, or aggregation. Conversions should happen in the layer with proper responsibility without inflating transferred data excessively.

## 7. Eliminating Unnecessary JOINs or Subqueries

### 7.1. Join Only When Data or Predicates from That Table Are Needed

For example:

~~~sql
SELECT o.order_id, o.total
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
~~~

If no columns from `customers` are used, no filter on `customers` exists, and foreign key plus uniqueness constraints guarantee every order has exactly one matching customer, the join may be unnecessary. It can be written as:

~~~sql
SELECT o.order_id, o.total
FROM orders AS o
WHERE o.status = 'PAID';
~~~

However, verify every assumption. An `INNER JOIN` filters out orders without a matching customer. If orphan rows exist, removing the join changes the result. In a one-to-many relationship, a join can multiply rows in `orders`. Never remove a join merely because no columns from the other table are selected.

### 7.2. EXISTS When Only Checking Existence

If the goal is to find customers with at least one order, `EXISTS` expresses the intent clearly:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

If written with `JOIN`:

~~~sql
SELECT c.customer_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
~~~

A customer with multiple orders appears multiple times in the `JOIN` result. If each customer should appear only once, `DISTINCT` may be needed, adding extra work. `EXISTS` expresses a semi-join: it only checks whether at least one matching row exists without duplicating customers per order.

Optimizers can typically convert `EXISTS` into a semi-join or equivalent plan. Performance still depends on indexes, cardinality, and input row counts.

### 7.3. NOT EXISTS and NOT IN in the Presence of NULLs

To find customers with no orders, `NOT EXISTS` is usually the clearest formulation:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

Be careful with `NOT IN`:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
);
~~~

If the subquery returns even a single `NULL`, the `NOT IN` expression can evaluate to UNKNOWN for non-matching values and filter out results unexpectedly. `NOT EXISTS` has different semantics in that case. Rewrite between the two forms only when nullability and business rules are completely clear.

## 8. Equivalent Query Rewrites

### 8.1. Result Equivalence Is Mandatory

Two SQL statements are equivalent when they return identical results under the semantics that must be preserved, including:

- Column values and data types.
- Multiplicity of each row (bag semantics), unless the query uses `DISTINCT` or deduplicating set operations.
- `NULL` handling under three-valued logic.
- Ordering constraints when `ORDER BY` is present.
- Collation, timezone, and type-casting rules.
- Behavior when duplicate data exists or relationships violate assumptions.
- Consistency when executed within a specific transaction and isolation level.

SQL generally does not guarantee result order without `ORDER BY`. Two plans returning the same multiset of rows in different orders remain equivalent if the application does not require an order. If the application relies on an implicit order, that is a query contract bug that should be fixed with an explicit `ORDER BY`.

### 8.2. Replacing a Subquery with a JOIN

A subquery returning keys from a related table can be rewritten as a `JOIN`. For example:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id IN (
    SELECT customer_id
    FROM customers
    WHERE region = 'NORTH'
);
~~~

Can be written as:

~~~sql
SELECT o.order_id
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.region = 'NORTH';
~~~

Both forms are equivalent if `customer_id` in `customers` is unique or duplicate rows do not alter the required result. If `customers` has multiple rows with the same `customer_id`, `JOIN` can duplicate `order_id`, whereas `IN` only checks membership and does not duplicate outer rows.

To preserve membership semantics, `EXISTS` can be used:

~~~sql
SELECT o.order_id
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM customers AS c
    WHERE c.customer_id = o.customer_id
      AND c.region = 'NORTH'
);
~~~

Choose which form to use based on data relationships and plans; do not assume `JOIN` is always faster than a subquery.

### 8.3. UNION and UNION ALL

`UNION` combines results and removes duplicates; `UNION ALL` keeps all rows. If two branches are guaranteed disjoint, `UNION ALL` can avoid the deduplication sort/hash step.

For example, two mutually exclusive status conditions:

~~~sql
SELECT order_id FROM orders WHERE status = 'PAID'
UNION ALL
SELECT order_id FROM orders WHERE status = 'CANCELLED';
~~~

If the conditions are not mutually exclusive, `UNION ALL` can produce duplicate rows. Replacing `UNION` with `UNION ALL` is valid only when branches are proven disjoint or the application accepts duplicates.

### 8.4. OR into UNION

Splitting `OR` into two branches can allow each branch to use its own index. However, overlap and duplicate semantics must be handled. `UNION` deduplication can be expensive; `UNION ALL` keeps duplicates. Another option is `UNION ALL` where the second branch excludes rows already matched by the first:

~~~sql
SELECT order_id
FROM orders
WHERE customer_id = 42

UNION ALL

SELECT order_id
FROM orders
WHERE assigned_agent_id = 17
  AND (customer_id <> 42 OR customer_id IS NULL);
~~~

The exclusion predicate must be written accurately for nullable semantics and selected columns. This illustrates the technique rather than a mechanical template. Compare against the original `OR` plan and test with overlapping rows and `NULL`s.

### 8.5. BETWEEN and Half-Open Intervals

`BETWEEN` is inclusive at both endpoints. With timestamps, the condition:

~~~sql
WHERE created_at BETWEEN TIMESTAMP '2026-11-01 00:00:00'
                     AND TIMESTAMP '2026-11-30 00:00:00'
~~~

only includes exact midnight `00:00:00` on the last day if the column has matching or coarser precision; later timestamps on the 30th can be missed.

A half-open interval is usually clearer:

~~~sql
WHERE created_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-12-01 00:00:00'
~~~

The half-open interval includes the start of the period and excludes the start of the next period, avoiding assumptions about timestamp precision. Preserve the same timezone and casting rules when rewriting.

## 9. Transformations That Easily Alter Results

### 9.1. NULL and Three-Valued Logic

In SQL, comparing to `NULL` with `=` does not return TRUE; it returns UNKNOWN. Use `IS NULL` or `IS NOT NULL` to test for `NULL`.

~~~sql
WHERE cancelled_at = NULL
~~~

is not equivalent to:

~~~sql
WHERE cancelled_at IS NULL
~~~

The optimizer may simplify expressions using NULL rules, but query authors must understand the predicate. Rewrites involving `NOT IN`, `NOT EXISTS`, `NOT`, `OR`, and nullable comparisons require careful testing.

### 9.2. Duplicate Rows

SQL treats query results as bags (multisets) by default, meaning duplicate rows can appear multiple times. `JOIN` can multiply rows; `EXISTS` checks only existence; `DISTINCT` and `UNION` eliminate duplicates.

When replacing `JOIN` with `EXISTS`, or `UNION` with `UNION ALL`, check row multiplicity. Comparing two results solely as distinct sets can miss duplicate bugs. Compare multiplicity as well, for example by grouping across all output columns and counting occurrences.

### 9.3. LIMIT, OFFSET, and ORDER BY

`LIMIT` or `OFFSET` alters how many rows are taken. Moving a filter across a subquery containing `LIMIT` can change results because the row set is truncated before filtering.

For example, these two forms are not equivalent:

~~~sql
-- Take the 10 newest orders, then keep only PAID orders among those 10 rows.
SELECT *
FROM (
    SELECT *
    FROM orders
    ORDER BY created_at DESC
    LIMIT 10
) AS recent
WHERE status = 'PAID';
~~~

~~~sql
-- Filter PAID orders first, then take the 10 newest among them.
SELECT *
FROM orders
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 10;
~~~

Results can differ because `LIMIT` position changed. When using `LIMIT`, ensure a deterministic `ORDER BY` and understand logical execution order.

### 9.4. Non-Deterministic Functions and Side-Effect Functions

Functions such as `random()`, context-specific current timestamp semantics, sequence generators, or user-defined functions can produce different values when evaluated at different positions or different numbers of times. Predicate pushdown or expression elimination can alter call counts.

Do not rewrite expressions containing volatile or side-effecting functions without understanding DBMS behavior. Textually identical expressions cannot necessarily be recomputed arbitrarily.

### 9.5. Numeric Operations and Precision

Algebraic transformations such as distributing multiplication, addition, or division can change results due to integer types, overflow, floating-point rounding, or decimal precision. For example, integer division truncates fractional parts; changing evaluation order can change where overflow occurs.

When exact financial results are required, use `DECIMAL`/`NUMERIC` types and check scale/precision. Do not assume arithmetic transformations are strictly equivalent across all numeric types.

### 9.6. Outer Joins and Generated NULLs

An outer join produces `NULL` values for unmatched sides. Pushing filter conditions into or out of the join can change whether unmatched rows are preserved. Always test datasets containing matching rows, non-matching rows, and genuine `NULL` column values before rewriting.

## 10. CTEs, Derived Tables, and Materialization

CTEs (`WITH` clauses) and derived tables help break complex queries into readable steps. However, do not assume a CTE is always a temporary table or always evaluated exactly once.

~~~sql
WITH paid_orders AS (
    SELECT order_id, customer_id, total
    FROM orders
    WHERE status = 'PAID'
)
SELECT customer_id, SUM(total)
FROM paid_orders
GROUP BY customer_id;
~~~

Some DBMSs can inline a CTE into the main query; some cases or versions may materialize it. Materialization can help if an intermediate result is referenced multiple times and avoids recomputation, yet it can also block predicate pushdown and build large temporary data.

When deciding to use a CTE, consider:

- Does the DBMS and version inline or materialize by default?
- Are there materialization control hints, and are they genuinely needed?
- How many times is the CTE referenced?
- Can predicates be pushed down to the data source?
- How large is the intermediate result?
- Does the execution plan show `Materialize`, `CTE Scan`, or an equivalent operator?

A CTE is primarily a tool for organizing readable SQL. Use materialization controls only with plan and performance evidence.

## 11. Partition Pruning and Storage Pushdown

If a table is partitioned by time or key, appropriate predicates can allow the DBMS to skip irrelevant partitions. This process is usually called partition pruning.

~~~sql
SELECT event_id, occurred_at, event_type
FROM events
WHERE occurred_at >= TIMESTAMP '2026-11-01 00:00:00'
  AND occurred_at <  TIMESTAMP '2026-11-02 00:00:00';
~~~

If `events` is partitioned by month or day on `occurred_at`, the DBMS can access only partitions intersecting that time range. If the partition key is wrapped in a function or uses an incompatible parameter type, pruning may be restricted depending on the DBMS.

In distributed or columnar storage systems, predicates can be pushed down to the storage engine so only matching blocks or row groups are read. Mechanisms such as zone maps, min/max metadata, bloom filters, and column pruning can cut data read volume. Specific features depend on the engine.

Conditions for effective pushdown:

- The predicate can be evaluated at the storage layer.
- Data types and comparisons are supported.
- Functions or expressions do not block evaluation.
- Statistics or metadata are sufficient to skip data regions.
- Results remain faithful to DBMS semantics.

## 12. Checking Whether the Optimizer Already Rewrote the Query

Many transformations are performed automatically by the optimizer. Before rewriting SQL, inspect the execution plan to see what the DBMS already did.

Observable signs include:

- Predicates appear in `Index Cond` or scan conditions rather than solely in an upper `Filter`.
- `actual rows` drops sharply before joins or aggregates.
- Scans access only relevant partitions.
- Projections retain only required columns.
- `Semi Join` or `Anti Join` is used for `EXISTS`/`NOT EXISTS`.
- Join order and join algorithms change sensibly.
- Unnecessary sorts or materializations are eliminated.
- Estimated rows align more closely with actual rows after updating statistics.

Operator names differ across PostgreSQL, MySQL, SQL Server, and other systems. Read execution plans according to your specific DBMS and version.

Example with PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE c.region = 'NORTH'
  AND o.created_at >= TIMESTAMP '2026-11-01 00:00:00';
~~~

Compare:

- Estimated rows and actual rows at scans and joins.
- `Filter` and `Index Cond`.
- `loops` count for each node.
- Buffers hit/read.
- Actual time and total time.
- Any sorts, hash spills, or temporary I/O.

`EXPLAIN ANALYZE` executes the query. For write statements, it can make real changes. Never run it on production without assessing impact and following safe procedures.

## 13. Rewrite and Verification Workflow

### Step 1: Capture Baseline

Save the original SQL, representative parameter values, execution plan, estimated/actual row counts, timing, buffer reads, CPU, I/O, and concurrency level. Also record application-level p50/p95/p99 latency if the query sits on a user-facing path.

### Step 2: Identify Redundant Work

Look for symptoms:

- A filter placed after a large join or sort when it could filter earlier.
- Scanning many rows while returning only a few.
- `SELECT *` or unused intermediate columns.
- Repeated scalar subqueries or expressions.
- Joins used solely to check existence.
- Unnecessary deduplication via `DISTINCT` or `UNION`.
- Functions on filtered columns preventing access path usage.
- Subqueries/CTEs unnecessarily materializing large datasets.

### Step 3: Formulate a Specific Hypothesis

For example: "The `created_at` condition is being applied after the join; pushing the predicate into the `orders` scan will reduce actual rows entering the join." The hypothesis must identify a plan or metric signal that can be verified.

### Step 4: Rewrite One Change at a Time

Preserve semantics, modify a single SQL construct, and save before/after versions. Avoid changing multiple predicates, indexes, and settings at once because it obscures what caused the difference.

### Step 5: Verify Equivalence

Run both versions against the same data snapshot or transaction under an appropriate isolation level. Compare:

- Output row count and multiplicity of each row.
- `NULL` values and data types.
- Results with duplicates, unmatched rows, and time boundaries.
- Results with common parameters, rare parameters, and `NULL` values if permitted.
- Result ordering when `ORDER BY` is required.
- Behavior of non-deterministic or side-effecting functions if present.

For large queries, results can be compared in batches or via controlled checksums, though checksums do not replace semantic checks when strict accuracy is required.

### Step 6: Re-Measure Under Equivalent Conditions

Use the same data, parameters, cache state, and concurrency level. Compare plans, actual rows, CPU, I/O, temp usage, latency percentiles, and throughput. Do not compare a warm run against a cold run.

### Step 7: Assess Workload-Wide Impact

A rewrite can speed up a read query while increasing call frequency, altering locking, or holding transaction resources longer. Inspect other query digests, write operations, and concurrent workloads.

### Step 8: Monitor After Deployment

Watch p95/p99, errors, CPU, I/O, wait events, rows read, and execution counts in production. If expected gains fail to appear or side effects occur, roll back according to the established change procedure.

## 14. End-to-End Example: Optimizing an Order History Query

Suppose an application displays the 20 newest `PAID` orders for customers in a region within a time window. The `orders` table has tens of millions of rows and `order_items` contains multiple line items per order.

An initial query:

~~~sql
SELECT o.order_id,
       o.created_at,
       o.total,
       (SELECT COUNT(*)
        FROM order_items AS i
        WHERE i.order_id = o.order_id) AS item_count
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE DATE(o.created_at) = DATE '2026-11-19'
  AND c.region = 'NORTH'
  AND o.status = 'PAID'
ORDER BY o.created_at DESC
LIMIT 20;
~~~

Several points deserve investigation:

1. `DATE(o.created_at)` wraps the timestamp column, potentially preventing range access on a standard index.
2. `customers` is joined solely to filter `region`; the `region` predicate could be pushed down to `customers`.
3. The scalar subquery counting `order_items` may execute for every order evaluated.
4. `LIMIT` requires ordering, so check whether the DBMS can leverage an index to avoid a large sort.
5. If filters and joins prune data late, the DBMS may process far more rows than needed.

A rewritten version to test:

~~~sql
SELECT o.order_id,
       o.created_at,
       o.total,
       (
           SELECT COUNT(*)
           FROM order_items AS i
           WHERE i.order_id = o.order_id
       ) AS item_count
FROM orders AS o
WHERE o.created_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-11-20 00:00:00'
  AND o.status = 'PAID'
  AND EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = o.customer_id
        AND c.region = 'NORTH'
  )
ORDER BY o.created_at DESC
LIMIT 20;
~~~

This version replaces the column function with a timestamp range and expresses the `customers` filter as an existence check. Switching `JOIN` to `EXISTS` preserves row counts in this example when `customer_id` is unique in `customers` (for instance guaranteed by a primary key or unique constraint); if that key is not unique, the original `JOIN` could duplicate orders whereas `EXISTS` does not. It is not guaranteed to be faster in every DBMS. The optimizer might already perform similar rewrites on the first query; the scalar count may still access `order_items` per order.

If `order_items` has an index on `order_id`, per-order counting can be fine when only 20 orders are evaluated. If the DBMS picks a poor plan or must aggregate many rows, you can test pre-aggregating:

~~~sql
SELECT o.order_id,
       o.created_at,
       o.total,
       COALESCE(i.item_count, 0) AS item_count
FROM orders AS o
LEFT JOIN (
    SELECT order_id, COUNT(*) AS item_count
    FROM order_items
    GROUP BY order_id
) AS i
  ON i.order_id = o.order_id
WHERE o.created_at >= TIMESTAMP '2026-11-19 00:00:00'
  AND o.created_at <  TIMESTAMP '2026-11-20 00:00:00'
  AND o.status = 'PAID'
  AND EXISTS (
      SELECT 1
      FROM customers AS c
      WHERE c.customer_id = o.customer_id
        AND c.region = 'NORTH'
  )
ORDER BY o.created_at DESC
LIMIT 20;
~~~

Pre-aggregating can be expensive if it must group all of `order_items` when counts are needed for only 20 orders. A good optimizer may push the limit or choose another plan, but do not assume it will. Another query structure or suitable index may be needed.

To decide, measure both forms with the same data and parameters. Inspect how many `orders` rows are examined before `LIMIT`, `order_items` accesses, actual loops, buffers, sorts, and total time. Also verify identical results for orders with zero items, missing customer data, other statuses, and boundary timestamps.

## 15. Practical Guidelines

- Write clear filter conditions and keep parameter types aligned with column types.
- Filter early whenever possible without altering outer join or aggregation semantics.
- Select only required columns, especially on tables with large payloads.
- Use `EXISTS` when only checking existence; use `JOIN` when you genuinely need combined rows.
- Check duplicates and `NULL`s before changing between `JOIN`, `IN`, `EXISTS`, `UNION`, or `UNION ALL`.
- Use half-open intervals for time-range queries when appropriate.
- Do not wrap columns in functions when an equivalent predicate can be written directly on the column.
- Do not assume CTEs are materialized or inlined; verify DBMS behavior.
- Let the optimizer choose plans if it already optimizes well; intervene only with evidence.
- Measure both read costs and impact on writes, cache, concurrency, and other workloads.

## 16. Checklist Before Accepting a Rewrite

- [ ] Have the original SQL, parameters, and execution plan been saved?
- [ ] Have redundant data reads or computations been identified?
- [ ] Can predicates be pushed down to the scan or join input?
- [ ] Is there any risk of altering `LEFT`/`RIGHT`/`FULL JOIN` semantics?
- [ ] Are there `NULL`s, duplicate rows, `NOT IN`, or three-valued logic edge cases to verify?
- [ ] Do `LIMIT`, `OFFSET`, `ORDER BY`, `DISTINCT`, or aggregations affect transformation order?
- [ ] Are there volatile functions, side effects, timezone, collation, or precision-sensitive operations?
- [ ] Are parameter types and column types compatible to allow access path usage?
- [ ] Have before/after results been compared on boundary data and representative parameters?
- [ ] Does the new execution plan reduce actual rows, loops, I/O, sorts, or CPU?
- [ ] Have latency percentiles, throughput, and impact on other queries been measured?
- [ ] Is there a monitoring and rollback plan if production results worsen?

## Conclusion

Predicate pushdown, eliminating redundant computations, and query rewriting are ways to reduce work before considering additional hardware resources. Predicate pushdown can shrink inputs to joins, sorts, and aggregations; sargable conditions help the DBMS leverage indexes or partition pruning; lean projections, well-placed `EXISTS`, and removing unnecessary joins can cut the data that must be processed.

Every transformation must preserve SQL semantics, particularly with `NULL`s, outer joins, duplicate rows, `LIMIT`, aggregations, non-deterministic functions, and data types. The optimizer may already apply many rewrites automatically, so execution plans and actual metrics are the decisive evidence. Measure a baseline, change one factor at a time, verify result equivalence, and re-measure on a representative workload to confirm real gains.

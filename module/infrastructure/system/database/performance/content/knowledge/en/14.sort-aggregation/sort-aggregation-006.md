# WHERE and HAVING: Filter Timing and Aggregation Correctness

WHERE and HAVING are both used to filter data, yet they act at different logical stages of a query. WHERE selects input rows before GROUP BY forms groups and computes aggregates. HAVING filters groups after aggregations have been computed. Placing a condition in the wrong clause can alter row counts, COUNT, SUM, AVG, or even unintentionally turn an outer join into an inner join.

In database performance optimization, distinguishing these two clauses properly shrinks the volume of data processed while preserving business semantics. A condition can be pushed down to WHERE if it equivalently restricts input rows; a condition depending on aggregate results must be evaluated after GROUP BY. Inspect the execution plan to verify how early the engine applies predicates, and test results against boundary cases, NULLs, and empty groups.

## 1. Logical Processing Order of a Query

A SELECT query is written in syntactic order, whereas its logical processing order is generally understood as follows:

1. FROM and JOIN: identify data sources and combine relations.
2. ON: apply join conditions within each JOIN.
3. WHERE: filter input rows.
4. GROUP BY: group remaining rows.
5. Aggregates: compute COUNT, SUM, AVG, MIN, MAX, and aggregate expressions.
6. HAVING: filter groups based on grouping keys or aggregate results.
7. SELECT: evaluate output expressions and columns.
8. DISTINCT: remove duplicate result rows if requested.
9. ORDER BY: sort results.
10. LIMIT/OFFSET or equivalent row-limiting clause: cap final output.

This is a logical model for understanding semantics, not a guarantee of the physical order in which the engine executes. The optimizer may reorder joins, push predicates down into scans, or pick an alternative plan as long as results remain equivalent under SQL rules.

The crucial point is that WHERE sees rows after FROM/JOIN but before GROUP BY; HAVING sees groups after aggregation. Therefore, WHERE cannot directly inspect a group's SUM or COUNT at the same SELECT level, whereas HAVING can.

## 2. WHERE Filters Rows Before Aggregation

WHERE determines which rows are permitted to enter GROUP BY and aggregation. If a row is excluded by WHERE, it does not contribute to COUNT, SUM, AVG, or other group calculations.

For example, the orders table stores orders in multiple statuses:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

This query counts and sums only PAID orders. CANCELLED or PENDING orders do not participate in aggregation.

If the table has 10 million rows and only 15% are PAID, WHERE can dramatically cut the rows entering aggregation. With suitable indexes or partitioning, the engine can also read a subset of data rather than scanning the entire table.

### 2.1. Conditions Appropriate for WHERE

Typically, place in WHERE conditions that:

- Filter by timestamp, status, tenant, or business key prior to grouping.
- Restrict the data range actually needed by the report.
- Filter by join columns or single-table attributes, provided doing so does not alter outer join semantics.
- Exclude rows that should not participate in aggregation.

Example:

~~~sql
SELECT
    product_id,
    SUM(quantity) AS units_sold
FROM order_items
WHERE created_at >= :from_time
  AND created_at < :to_time
  AND is_test_order = FALSE
GROUP BY product_id;
~~~

The time range and test-order filter restrict input data before computing total units sold.

### 2.2. WHERE Cannot Filter by Same-Level Aggregate Results

The following example is invalid in standard SQL:

~~~sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE SUM(total_amount) > 100000
GROUP BY customer_id;
~~~

Because WHERE runs before grouping and computing SUM. To filter customers by total revenue, use HAVING:

~~~sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
GROUP BY customer_id
HAVING SUM(total_amount) > 100000;
~~~

## 3. HAVING Filters Groups After Aggregation

HAVING is applied after GROUP BY. It typically uses conditions depending on aggregates, such as total revenue, order count, average value, or counts of records meeting a criterion.

Example:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS revenue
FROM orders
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY customer_id
HAVING COUNT(*) >= 5
   AND SUM(total_amount) >= 100000;
~~~

WHERE restricts orders to the time window. GROUP BY creates one group per customer. HAVING keeps only groups with at least 5 orders and total revenue meeting the threshold.

### 3.1. Grouping Key Conditions in HAVING

SQL permits HAVING conditions on grouping columns even without aggregates:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING customer_id = 125;
~~~

For a simple GROUP BY on customer_id, this condition can usually be moved to WHERE:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE customer_id = 125
GROUP BY customer_id;
~~~

Both forms yield identical results here because every row in a group shares the same customer_id. The WHERE form generally gives the optimizer a clearer opportunity to filter data early and use an index on customer_id.

However, not every HAVING expression can be moved straight to WHERE. Consider grouping expressions, NULLs, grouping sets, and query semantics. With ROLLUP or GROUPING SETS, a column may hold NULL to represent a subtotal; naively filtering on the grouping column can unintentionally drop subtotal rows.

### 3.2. HAVING Does Not Replace WHERE

The query:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING customer_id = 125;
~~~

may return only one group, yet the engine might still read and group many rows before discarding other groups if it fails to push the predicate down. Placing the grouping-key condition in WHERE makes the input-filtering intent explicit:

~~~sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE customer_id = 125
GROUP BY customer_id;
~~~

Rewriting is unnecessary if the optimizer already transforms it effectively, though placing row predicates in WHERE is preferred for readability and clear optimization opportunities.

## 4. Direct Comparison of WHERE and HAVING

| Criterion | WHERE | HAVING |
|---|---|---|
| Logical timing | Before GROUP BY | After GROUP BY and aggregates |
| Unit filtered | Input rows | Result groups |
| Using aggregates like SUM/COUNT | Cannot directly reference same-level aggregates | Can reference aggregates |
| Common purpose | Reduce data to process | Select groups based on aggregated results |
| Effect on aggregates | Filtered-out rows do not contribute to aggregates | Aggregates are computed before groups are eliminated |
| Optimization opportunity | Can reduce scan, join, and aggregate inputs | Can reduce output groups; optimizer may push equivalent predicates if safe |

Distinguishing example:

~~~sql
-- Count only paid orders, then keep customers with at least 3 PAID orders.
SELECT customer_id, COUNT(*) AS paid_orders
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 3;
~~~

If status = 'PAID' were moved to HAVING, you would have to group by status or use a conditional aggregate expression; the result would carry different semantics if the goal is counting only PAID orders.

## 5. Why Filter Placement Affects Correctness

Whether a condition sits before or after aggregation decides which rows contribute to calculations. Moving conditions between WHERE and HAVING without checking semantics can alter results.

### 5.1. Filtering Rows Before Computing SUM

Suppose a customer has three orders:

| Order | Status | Amount |
|---|---|---:|
| O1 | PAID | 100 |
| O2 | PAID | 200 |
| O3 | CANCELLED | 500 |

The query:

~~~sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
~~~

returns revenue of 300. If you group all orders and use a HAVING condition to keep groups having a PAID order while still computing SUM across all statuses, revenue becomes 800. The two queries are not equivalent.

If business logic needs total revenue across all orders while keeping only customers with at least one PAID order, use conditional aggregation:

~~~sql
SELECT
    customer_id,
    SUM(total_amount) AS all_order_amount,
    SUM(CASE WHEN status = 'PAID' THEN total_amount ELSE 0 END) AS paid_amount,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) AS paid_count
FROM orders
GROUP BY customer_id
HAVING SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) > 0;
~~~

Here all orders contribute to all_order_amount; only the CASE expressions restrict contributions to PAID status.

### 5.2. COUNT(*) vs. COUNT(column)

COUNT(*) counts all rows in the group. COUNT(column) counts only rows where the column expression is non-NULL.

Example:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS row_count,
    COUNT(shipped_at) AS shipped_count
FROM orders
GROUP BY customer_id;
~~~

If a group has 10 orders and only 6 have a non-NULL shipped_at, row_count is 10 while shipped_count is 6. Adding WHERE shipped_at IS NOT NULL removes four rows before computing both counts, changing row_count.

### 5.3. AVG Is Not Equal to the Average of Averages

When splitting data into groups and aggregating further, do not blindly take the AVG of AVG. Averages must be weighted by row counts:

~~~sql
-- Average across all rows
SELECT AVG(amount)
FROM payments;
~~~

If groups have unequal row counts, AVG(avg_per_group) generally differs from AVG(amount) across the entire dataset. Moving filters or changing aggregation granularity can alter weights and final results.

## 6. Filtering on Aggregates and Conditional Aggregation

Not every report simply discards all rows failing one condition. Sometimes a single group needs multiple metrics, each computed over a different subset.

### 6.1. Using CASE Inside Aggregates

Example needing total orders and PAID orders per customer:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_orders,
    SUM(CASE WHEN status = 'PAID' THEN 1 ELSE 0 END) AS paid_orders,
    SUM(CASE WHEN status = 'CANCELLED' THEN total_amount ELSE 0 END) AS cancelled_amount
FROM orders
GROUP BY customer_id;
~~~

Adding WHERE status = 'PAID' here would drop orders in other statuses and prevent all_orders from reflecting total orders. CASE keeps all input rows while allowing only qualifying rows to contribute to each aggregate.

### 6.2. FILTER on Aggregates When Supported by the DBMS

Some DBMSs support the FILTER clause to scope rows per aggregate:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS all_orders,
    COUNT(*) FILTER (WHERE status = 'PAID') AS paid_orders,
    SUM(total_amount) FILTER (WHERE status = 'CANCELLED') AS cancelled_amount
FROM orders
GROUP BY customer_id;
~~~

FILTER is supported in PostgreSQL and several other DBMSs; it is not portable syntax across all engines. In SQL Server or MySQL, use SUM(CASE...) or COUNT(CASE...) with matching semantics.

### 6.3. HAVING with Multiple Aggregates

Groups can be filtered using multiple aggregate conditions:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    COUNT(CASE WHEN status = 'PAID' THEN 1 END) AS paid_count,
    SUM(total_amount) AS total_amount
FROM orders
GROUP BY customer_id
HAVING COUNT(*) >= 10
   AND COUNT(CASE WHEN status = 'PAID' THEN 1 END) >= 5
   AND SUM(total_amount) > 500000;
~~~

These conditions evaluate group results, so they belong in HAVING. If a predicate can restrict input rows without changing the aggregates being computed, separate that predicate into WHERE while keeping aggregate thresholds in HAVING.

## 7. Outer Joins, NULLs, and Predicate Placement

A common mistake is moving predicates between ON and WHERE in a LEFT JOIN. Those two placements carry different semantics.

Suppose you need to list every customer and their count of PAID orders, including customers with zero PAID orders.

**Preserving all customers:**

~~~sql
SELECT
    c.id,
    COUNT(o.id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
   AND o.status = 'PAID'
GROUP BY c.id;
~~~

Because the status filter sits in ON, only PAID orders are matched. Customers without PAID orders still appear with COUNT(o.id) equal to 0.

**Accidentally eliminating customers without PAID orders:**

~~~sql
SELECT
    c.id,
    COUNT(o.id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
WHERE o.status = 'PAID'
GROUP BY c.id;
~~~

LEFT JOIN produces NULL-extended rows for orders columns when a customer has no orders. WHERE o.status = 'PAID' discards those NULL rows, making the result behave like an INNER JOIN. The two queries are not equivalent.

### 7.1. COUNT(*) vs. Counting the Right Table's Key

With a LEFT JOIN, a customer with no orders still generates one output row with NULLs for the orders side. Consequently:

- COUNT(*) counts that NULL-extended row and returns 1.
- COUNT(o.id) ignores NULL and returns 0 when no matching order exists.

When counting rows on the right-hand side of an outer join, typically use COUNT on a non-NULL key from the right table.

### 7.2. HAVING After LEFT JOIN

To retain customers with at least two PAID orders:

~~~sql
SELECT c.id, COUNT(o.id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.id
   AND o.status = 'PAID'
GROUP BY c.id
HAVING COUNT(o.id) >= 2;
~~~

HAVING filters customer groups by matched order count. Customers with 0 or 1 orders are removed after aggregation. If customers with zero orders must be retained, do not put a threshold in HAVING that excludes them.

## 8. HAVING, DISTINCT, and Advanced Grouping Forms

### 8.1. DISTINCT Does Not Replace All Aggregations

SELECT DISTINCT removes duplicate output rows after SELECT expressions are computed. GROUP BY forms groups to compute aggregates. Both can be equivalent when selecting only grouping columns, but are not interchangeable when COUNT, SUM, or group-dependent expressions are present.

### 8.2. ROLLUP, CUBE, and GROUPING SETS

DBMSs supporting GROUPING SETS, ROLLUP, or CUBE can produce both detail groups and subtotal rows. Grouping columns in subtotal rows may appear as NULL, even when source data itself contains NULLs.

Example:

~~~sql
SELECT
    region,
    status,
    SUM(total_amount) AS revenue,
    GROUPING(region) AS is_region_total,
    GROUPING(status) AS is_status_total
FROM orders
GROUP BY ROLLUP (region, status);
~~~

Adding HAVING status IS NOT NULL can eliminate subtotal rows where status is NULL to represent region totals. To distinguish source-data NULLs from rollup-generated NULLs, use the GROUPING function or your engine's equivalent mechanism.

### 8.3. Window Functions Have Their Own Filtering Stage

Window functions are evaluated over the row set produced after WHERE and GROUP BY/HAVING at the same query level per SQL semantics. To filter by ROW_NUMBER or RANK, an outer query layer is typically required:

~~~sql
SELECT customer_id, order_id, row_num
FROM (
    SELECT
        customer_id,
        id AS order_id,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, id DESC
        ) AS row_num
    FROM orders
    WHERE status = 'PAID'
) AS ranked_orders
WHERE row_num <= 3;
~~~

The inner WHERE restricts PAID orders prior to numbering. The outer WHERE selects the top three rows per customer after window evaluation. HAVING cannot directly filter window function results within the same SELECT level.

## 9. Performance Optimization: Placing Conditions at the Right Stage

### 9.1. Reducing Rows Before Aggregation

If a report only needs data from a time window, place the time predicate in WHERE:

~~~sql
SELECT product_id, SUM(quantity) AS units
FROM order_items
WHERE created_at >= :from_time
  AND created_at < :to_time
GROUP BY product_id
HAVING SUM(quantity) > 100;
~~~

The engine can leverage an index on created_at, partition pruning, or predicate pushdown to shrink data read and aggregated. HAVING retains its role of filtering groups by total quantity.

### 9.2. Keeping Predicates Index-Friendly

Avoid wrapping columns in expressions in WHERE when doing so prevents index usage. Example:

~~~sql
-- May prevent using a standard index on created_at
WHERE CAST(created_at AS DATE) = DATE '2026-01-15'
~~~

Rewrite as a half-open interval:

~~~sql
WHERE created_at >= TIMESTAMP '2026-01-15 00:00:00'
  AND created_at < TIMESTAMP '2026-01-16 00:00:00'
~~~

Half-open intervals avoid timestamp-precision pitfalls and generally produce range predicates easier for indexes to satisfy. Match literal types and time zones to the DBMS and column type.

### 9.3. Pushing Equivalent Predicates from HAVING to WHERE

If HAVING only filters on a grouping key:

~~~sql
SELECT department_id, COUNT(*) AS employee_count
FROM employees
GROUP BY department_id
HAVING department_id = 20;
~~~

it can be written as:

~~~sql
SELECT department_id, COUNT(*) AS employee_count
FROM employees
WHERE department_id = 20
GROUP BY department_id;
~~~

Filtering upfront lets the engine read fewer rows and build just one group. Some optimizers automatically perform this equivalence rewrite, though explicit SQL still clarifies intent to readers.

Never push HAVING clauses containing aggregates down to WHERE. For example, HAVING COUNT(*) > 10 must be checked after counting groups. Likewise, do not move a predicate if it changes the row set entering SUM/AVG or alters outer join/grouping-set semantics.

### 9.4. Predicate Pushdown Across Views and Subqueries

The optimizer may push predicates from an outer query into a view or subquery to shrink intermediate data. This capability depends on query structure, aggregates, DISTINCT, LIMIT, window functions, outer joins, and DBMS specifics.

For instance, filtering on a grouping key can be pushed before aggregation if proven equivalent. Filtering on a non-grouping column, however, can alter the data contributing to aggregates. Do not manually rewrite solely to force pushdown without verifying both results and the actual plan.

## 10. Example: Analyzing a Sales Report

Requirement: compute PAID order counts and revenue per customer in a quarter, showing only customers with at least 5 orders and revenue of at least 1,000,000.

Query:

~~~sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS paid_revenue
FROM orders
WHERE status = 'PAID'
  AND created_at >= :quarter_start
  AND created_at < :next_quarter_start
GROUP BY customer_id
HAVING COUNT(*) >= 5
   AND SUM(total_amount) >= 1000000
ORDER BY paid_revenue DESC;
~~~

How to read it:

1. WHERE restricts rows to PAID orders within the quarter's time range.
2. Depending on design and selectivity, the engine can leverage indexes or partitions on status/created_at to shrink inputs.
3. GROUP BY creates groups by customer_id.
4. COUNT and SUM evaluate over the rows remaining after WHERE.
5. HAVING discards groups failing the minimum order count or revenue thresholds.
6. ORDER BY sorts surviving groups by revenue.

Suppose the table holds 80 million orders, with only 4 million PAID orders in the quarter. Placing time and status filters properly in WHERE gives the engine the chance to process only that subset. Moving the status filter into HAVING by grouping on status or restructuring differently could force aggregating far more data and risk distorting revenue semantics.

An index worth testing might be (status, created_at, customer_id), or an alternative tailored to actual distribution and workload. You cannot pick index column order solely from the SQL statement: examine equality/range predicates, selectivity, returned columns, partitioning, neighboring queries, and write overhead.

After running, inspect the actual execution plan:

- Actual rows surviving the status and created_at predicates.
- Index Seek/Range Scan vs. Table/Seq Scan.
- Input rows and output group count of the Aggregate node.
- Whether Sort processes many groups or spills to temporary storage.
- Whether estimated rows diverge widely from actual rows.
- Logical reads, physical reads, CPU, and elapsed time.

If WHERE reduces data effectively yet aggregation remains slow, inspect group counts, row width, Hash/Sort spills, and memory. If post-WHERE row counts far exceed expectations, check statistics and data distribution before adding indexes.

## 11. Correctness Testing When Modifying WHERE/HAVING

Before keeping a rewrite, compare results on the exact same data snapshot. Test cases should include:

- Zero rows matching WHERE.
- A group with only one row.
- Groups sitting right at, just below, and just above the HAVING threshold.
- NULL values in filtered columns.
- NULL values in aggregated input columns.
- Groups containing both matching rows and rows excluded by predicates.
- LEFT JOIN with no matching rows on the right table.
- Duplicate keys or one-to-many relationships.
- Negative values, zero, and boundary values if allowed by business rules.
- ROLLUP/GROUPING SETS or window functions if used by the query.

Verify two queries by running them against an identical snapshot and comparing row counts, group keys, and aggregate values. EXCEPT/MINUS or equivalent set comparisons can spot differences, but watch out for duplicates: set operators like EXCEPT normally deduplicate, so also verify multiplicity or aggregate checksums per key.

Never stop at checking equal row counts. Two results with the same number of rows but differing SUM, AVG, or COUNT values are still wrong.

## 12. Workflow for Optimizing WHERE and HAVING

1. **Clarify business requirements:** define which rows participate in calculations and which groups must be kept.
2. **Record the baseline query:** save SQL, parameters, execution plan, row counts, reads, CPU, and elapsed time.
3. **Classify every predicate:** row-level filters go in WHERE; aggregate-level filters go in HAVING; join predicates go in ON or WHERE per join type.
4. **Check NULLs and outer joins:** verify COUNT(*), COUNT(column), NULL extension, and three-valued logic.
5. **Check early filtering opportunities:** see if predicates can use indexes, partition pruning, or pushdown.
6. **Propose one change:** move equivalent grouping-key predicates to WHERE, refine range predicates, or use conditional aggregates when multiple subsets are needed.
7. **Re-measure on identical data:** keep parameters, cache state, concurrency, and measurement methods consistent.
8. **Inspect the new plan:** verify scans, joins, pre/post-aggregate row counts, Sort/Hash, temp I/O, and estimated vs. actual rows.
9. **Compare results:** verify group keys, row counts, COUNT, SUM, AVG, NULLs, and edge cases.
10. **Evaluate overall workload:** confirm query improvements do not inflate write cost or slow down neighboring queries.

## 13. Common Mistakes

- **Putting aggregate conditions in WHERE:** WHERE runs before aggregation, so it cannot filter a group's SUM/COUNT at the same query level.
- **Putting all conditions in HAVING:** obscures row-filtering intent and can force processing many rows before dropping groups.
- **Moving status from WHERE to HAVING:** can alter which rows contribute to COUNT/SUM.
- **Pushing predicates across a LEFT JOIN:** can drop unmatched rows and turn an outer join into an inner join.
- **Using COUNT(*) to count right-table rows after LEFT JOIN:** NULL-extended rows are still counted; typically COUNT the right table's key instead.
- **Confusing COUNT(*) with COUNT(column):** COUNT(column) skips NULLs.
- **Taking an average of averages:** ignores per-group row-count weighting.
- **Using HAVING on ROLLUP without accounting for subtotal NULLs:** can inadvertently drop subtotal rows.
- **Assuming the optimizer always pushes HAVING down to WHERE:** only provably equivalent rewrites are safe.
- **Comparing only execution time:** verify aggregate values and resource metrics to confirm real improvement.

## 14. Filter Placement Verification Checklist

- [ ] Clearly identified the row set that should participate in aggregation.
- [ ] Row-level predicates are placed in WHERE when appropriate.
- [ ] Predicates depending on SUM, COUNT, AVG, or other aggregates are placed in HAVING.
- [ ] Checked whether grouping-key predicates can equivalently move down to WHERE.
- [ ] Confirmed JOIN conditions sit properly in ON or WHERE per row-retention rules.
- [ ] Checked NULLs, COUNT(*), and COUNT(column).
- [ ] Considered conditional aggregation when multiple metrics need distinct subsets.
- [ ] Checked ROLLUP/GROUPING SETS and window functions if present.
- [ ] Inspected the actual plan and row counts before/after filters, joins, and aggregates.
- [ ] Confirmed whether index access, partition pruning, or predicate pushdown actually occurred.
- [ ] Compared row counts, group keys, and aggregate values before and after.
- [ ] Re-measured reads, CPU, duration, and temp I/O under representative load.

WHERE and HAVING serve two distinct filtering stages. WHERE decides which rows enter aggregation; HAVING decides which groups survive after aggregation finishes. Placing predicates at the right stage preserves COUNT/SUM/AVG semantics while unlocking early data reduction. Every change must be verified with an actual execution plan and result comparison on representative data.

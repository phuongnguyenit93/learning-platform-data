# GROUP BY, HAVING, and Distinguishing Filtering Before or After Aggregation

In **Declarative Programming**, SQL allows describing the dataset to obtain using conditions, grouping, and aggregate functions. When writing reports or analytical queries, the `WHERE` and `HAVING` clauses often appear together but operate at two different levels: **`WHERE` filters individual rows before grouping; `HAVING` filters groups after aggregation**.

Distinguishing these two milestones accurately determines the query's meaning. If filtering too early, we may accidentally discard rows that still need to contribute to a sum. If filtering too late, the engine may have to group and compute over more data than necessary. The goal is to express the requirement accurately first, then let the database management system choose a suitable execution plan while preserving the result.

```mermaid
flowchart TD
    A[FROM and JOIN<br/>Build input row set] --> B[WHERE<br/>Filter individual rows]
    B --> C[GROUP BY<br/>Partition rows into groups]
    C --> D[Aggregate functions<br/>COUNT, SUM, AVG, MIN, MAX]
    D --> E[HAVING<br/>Filter groups by aggregate results]
    E --> F[SELECT<br/>Produce output columns]
    F --> G[ORDER BY<br/>Sort results if requested]
```

## 1. Why Are Grouping and Aggregation Needed?

A transaction table usually stores each transaction on one row. However, business questions may ask for information at the customer, product, month, or region level. For example:

- How many orders has each customer placed?
- What is each store's revenue for the month?
- Which products have been sold more than 100 times?
- Which regions have an average order value above a threshold?

These questions require gathering multiple rows into groups, then computing a representative value for each group. `GROUP BY` defines **group boundaries**; aggregate functions compute **group values**.

Suppose the `orders` table has columns `order_id`, `customer_id`, `status`, `total_amount`, and `created_at`:

| order_id | customer_id | status | total_amount |
|---:|---|---|---:|
| 101 | A | PAID | 1.200.000 |
| 102 | A | PAID | 800.000 |
| 103 | A | PENDING | 900.000 |
| 104 | B | PAID | 4.500.000 |
| 105 | B | PAID | 600.000 |
| 106 | C | PAID | 500.000 |

If we need total paid amount per customer, we must exclude unpaid orders, group the remaining rows by `customer_id`, and then sum `total_amount`.

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS paid_revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

The result has one row for each customer with at least one `PAID` order:

| customer_id | paid_order_count | paid_revenue |
|---|---:|---:|
| A | 2 | 2.000.000 |
| B | 2 | 5.100.000 |
| C | 1 | 500.000 |

A's `PENDING` order does not participate in the aggregation because it was excluded by `WHERE` before grouping.

## 2. GROUP BY: Defining Groups

`GROUP BY` partitions the input row set into groups based on one or more expressions. Rows with the same grouping key values are placed in the same group. The query can then compute aggregate functions for each group.

### Grouping by a Single Column

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id;
```

The query creates one group per `customer_id` and counts the rows in each group. If a customer has 20 orders, that customer's result is still just one row with `order_count = 20`.

### Grouping by Multiple Columns

```sql
SELECT
    customer_id,
    status,
    COUNT(*) AS order_count,
    SUM(total_amount) AS amount_sum
FROM orders
GROUP BY customer_id, status;
```

The grouping key here is the pair `(customer_id, status)`. Customer A can produce two distinct groups: `(A, PAID)` and `(A, PENDING)`. Grouping by multiple columns means all key values within a group must match according to the DBMS's comparison rules.

### Grouping by Expressions

You can group by expressions such as order month or product category:

```sql
SELECT
    EXTRACT(YEAR FROM created_at) AS order_year,
    EXTRACT(MONTH FROM created_at) AS order_month,
    COUNT(*) AS order_count
FROM orders
GROUP BY
    EXTRACT(YEAR FROM created_at),
    EXTRACT(MONTH FROM created_at);
```

When grouping by date/time expressions, standardize time zones and period definitions. A transaction near a day or month boundary can belong to a different period if time zone conversion happens before grouping.

### GROUP BY Changes Result Granularity

Before grouping, each row typically represents a single transaction. After `GROUP BY customer_id`, each result row represents a single customer. This is a change in *granularity*. Consequently, a column not in the grouping key usually cannot appear independently in `SELECT`, unless it is aggregated or the DBMS allows it based on a recognized functional dependency.

The following example is invalid in standard SQL because `status` is neither in the grouping key nor aggregated:

```sql
-- Invalid in standard SQL:
SELECT customer_id, status, SUM(total_amount)
FROM orders
GROUP BY customer_id;
```

A customer can have multiple order statuses, so there is no single `status` value to display for the entire group. Either add `status` to `GROUP BY`, or define an appropriate aggregation rule if business requirements genuinely call for a representative value.

## 3. Commonly Used Aggregate Functions

Aggregate functions take multiple values within a group and produce a single value:

| Function | Meaning | Example Use |
|---|---|---|
| `COUNT(*)` | Count rows in the group | Customer order count |
| `COUNT(column)` | Count rows with a non-`NULL` column value | Orders with recorded amount |
| `COUNT(DISTINCT column)` | Count distinct values, ignoring `NULL` | Distinct products sold |
| `SUM(column)` | Sum non-`NULL` values | Total revenue |
| `AVG(column)` | Average non-`NULL` values | Average order value |
| `MIN(column)` | Minimum non-`NULL` value | Lowest-value order |
| `MAX(column)` | Maximum non-`NULL` value | Highest-value order |

Example combining multiple functions:

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    COUNT(total_amount) AS known_amount_count,
    SUM(total_amount) AS total_amount,
    AVG(total_amount) AS average_amount,
    MIN(total_amount) AS smallest_order,
    MAX(total_amount) AS largest_order
FROM orders
GROUP BY customer_id;
```

### COUNT(*) and COUNT(column) Are Not the Same

`COUNT(*)` counts all rows in the group, including rows with `NULL` columns. `COUNT(total_amount)` counts only rows where `total_amount` is not `NULL`. If a customer has four orders and one has no recorded amount, the two functions can return 4 and 3.

### How SUM and AVG Handle NULL

`SUM`, `AVG`, `MIN`, and `MAX` normally ignore `NULL` values. `SUM` or `AVG` can return `NULL` if there are no non-`NULL` values to compute. If business rules treat missing data as 0, `COALESCE` can be used, but only once that rule is confirmed:

```sql
SELECT
    customer_id,
    SUM(COALESCE(total_amount, 0)) AS amount_treating_missing_as_zero
FROM orders
GROUP BY customer_id;
```

Replacing `NULL` with 0 alters the meaning of data. "Unknown amount" is not necessarily equivalent to "amount equals 0". Choose the rule intentionally and test it.

## 4. WHERE: Filtering Rows Before Aggregation

`WHERE` evaluates a condition on each individual row after the data source is formed by `FROM` and `JOIN`, but before `GROUP BY`. Rows that do not satisfy the condition do not enter groups and do not contribute to aggregate functions.

For example, calculating revenue solely from paid orders in 2026:

```sql
SELECT
    customer_id,
    SUM(total_amount) AS paid_revenue
FROM orders
WHERE status = 'PAID'
  AND created_at >= DATE '2026-01-01'
  AND created_at < DATE '2027-01-01'
GROUP BY customer_id;
```

The conditions in `WHERE` are row-level conditions: each order's status and each order's creation date. They determine which transactions are allowed to contribute to total revenue.

`WHERE` is suited for:

- Conditions on attributes of individual records.
- Restricting a time range or input data scope.
- Excluding invalid records or records outside the report's scope.
- Join conditions or source conditions placed in `JOIN`/`ON` when appropriate.

An aggregate condition like `SUM(total_amount) > 5000000` cannot be placed directly in `WHERE`, because group totals have not yet been computed at that stage. To filter by a total, use `HAVING` or an outer query over the aggregated result.

## 5. HAVING: Filtering Groups After Aggregation

`HAVING` evaluates a condition on each group after `GROUP BY` has formed the groups and aggregate values have been determined. The condition can be based on grouping keys or aggregate functions.

Example: keep only customers with at least two paid orders and paid revenue exceeding five million:

```sql
SELECT
    customer_id,
    COUNT(*) AS paid_order_count,
    SUM(total_amount) AS paid_revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
   AND SUM(total_amount) > 5000000;
```

On the sample data at the start, customer A has two orders but their total is only 2.000.000, failing the revenue threshold. B has two orders totaling 5.100.000 and is retained. C has only one order and fails the count condition.

Result:

| customer_id | paid_order_count | paid_revenue |
|---|---:|---:|
| B | 2 | 5.100.000 |

The conditions `COUNT(*) >= 2` and `SUM(total_amount) > 5000000` are evaluated per group, so they belong in `HAVING`.

### HAVING Can Filter on Grouping Keys

A `HAVING` condition does not have to contain an aggregate function. For example:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
GROUP BY customer_id
HAVING customer_id <> 'TEST';
```

This condition is valid because `customer_id` is a grouping key. However, if a condition only filters individual row values and can be placed in `WHERE`, it should normally go in `WHERE` to eliminate rows before grouping. That expresses the proper data level and can reduce aggregation work.

## 6. WHERE and HAVING: Differing in Timing and Filter Target

| Criterion | WHERE | HAVING |
|---|---|---|
| Target | Individual rows | Groups of rows |
| Logical timing | Before `GROUP BY` | After `GROUP BY` and aggregation |
| Typical condition | `status = 'PAID'` | `SUM(total_amount) > 5000000` |
| Can use aggregate functions? | Not directly in same-level `WHERE` conditions | Can use aggregate functions |
| Impact | Determines which rows contribute to groups | Determines which groups appear in the result |

Remember them by two questions:

- "Should this record be included in the report calculation?" → `WHERE`.
- "After calculation, does this group qualify to appear?" → `HAVING`.

## 7. Why Moving Conditions Between WHERE and HAVING Can Break Results

Consider the requirement: calculate revenue from all paid orders per customer, then keep only customers whose total revenue exceeds three million.

Correct query:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING SUM(total_amount) > 3000000;
```

Suppose customer A has two paid orders: 1.200.000 and 2.000.000. A's total is 3.200.000 and meets the condition.

If someone tries to replace the total condition with a row filter `total_amount > 3000000` in `WHERE`:

```sql
-- This is a different requirement, not equivalent to the query above.
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
  AND total_amount > 3000000
GROUP BY customer_id;
```

Neither of A's orders exceeds three million, so both orders are discarded before grouping. A does not appear, even though the sum of the two orders exceeds the threshold. We changed the question from "does the group total exceed three million?" to "does any individual row exceed three million?".

Conversely, if the requirement is "only sum orders valued over one million, then keep customers whose total of those orders exceeds three million", then `total_amount > 1000000` belongs in `WHERE` and `HAVING` still checks the sum of the remaining rows. Meaning depends on the business question, not on whether the conditions look similar.

## 8. Logical Processing Order of a Grouped Query

A simple model for reading an SQL query with `GROUP BY` is:

1. `FROM` and `JOIN`: determine row sources and combine tables.
2. `WHERE`: exclude out-of-scope rows.
3. `GROUP BY`: partition remaining rows into groups.
4. Compute aggregate functions and apply `HAVING`: produce group metrics and exclude non-qualifying groups.
5. `SELECT`: produce output expressions and columns.
6. `DISTINCT`: remove duplicate result rows if requested.
7. `ORDER BY`: sort the result.
8. `LIMIT`/`OFFSET` or equivalent pagination syntax: restrict the returned subset.

This is the **logical order** for understanding query meaning, not a promise that the engine physically executes sequentially in that exact order. The optimizer can reorder operations, use indexes, choose grouping algorithms, or push conditions down to sources as long as semantics are preserved.

Because `SELECT` is evaluated after `HAVING` in the logical model, some DBMSs do not allow using an alias created in `SELECT` inside `HAVING`. For portable queries across DBMSs, repeat the aggregate expression in `HAVING` or isolate the aggregation step into a CTE/subquery. Alias usability and rules for non-`GROUP BY` expressions vary across dialects.

## 9. Common Query Patterns

### Counting Orders by Order Status

```sql
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY order_count DESC;
```

The query creates one group per status. If `status` contains `NULL`, rows with a `NULL` grouping key are gathered into the same group according to SQL grouping rules.

### Finding Products Selling More Than 100 Units

```sql
SELECT product_id, SUM(quantity) AS units_sold
FROM order_items
WHERE item_status = 'CONFIRMED'
GROUP BY product_id
HAVING SUM(quantity) > 100
ORDER BY units_sold DESC;
```

`WHERE` selects confirmed line items; `HAVING` selects products whose total quantity exceeds 100.

### Finding High-Revenue Months

```sql
SELECT
    EXTRACT(YEAR FROM created_at) AS order_year,
    EXTRACT(MONTH FROM created_at) AS order_month,
    SUM(total_amount) AS revenue
FROM orders
WHERE status = 'PAID'
GROUP BY
    EXTRACT(YEAR FROM created_at),
    EXTRACT(MONTH FROM created_at)
HAVING SUM(total_amount) >= 100000000
ORDER BY order_year, order_month;
```

The query filters orders first, aggregates by year and month, and retains only periods meeting the revenue threshold.

### Aggregating Across a JOIN

```sql
SELECT
    c.region,
    COUNT(o.order_id) AS paid_order_count,
    SUM(o.total_amount) AS revenue
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.region
HAVING SUM(o.total_amount) > 10000000;
```

The result is at the region level. Verify whether join keys multiply rows. If a customer joins with multiple address rows or multiple classification records, counts and totals can be inflated. Before grouping, understand the relationship cardinality and `JOIN` conditions.

## 10. NULL and Groups Without Data

SQL uses three-valued logic in conditions: `TRUE`, `FALSE`, and `UNKNOWN`. `WHERE` and `HAVING` retain only rows or groups where the condition evaluates to `TRUE`; both `FALSE` and `UNKNOWN` are excluded.

For example:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
GROUP BY customer_id
HAVING SUM(total_amount) > 0;
```

If all `total_amount` values in a group are `NULL`, `SUM(total_amount)` can be `NULL`; comparing `NULL > 0` yields `UNKNOWN`, so the group does not pass `HAVING`. If business rules treat missing sums as 0, you can write `HAVING COALESCE(SUM(total_amount), 0) > 0`, but confirm the replacement meaning first.

An aggregate query without `GROUP BY` usually treats the entire row set as a single group. On empty input, `COUNT(*)` returns 0, while `SUM`, `AVG`, `MIN`, and `MAX` usually return `NULL`. With `GROUP BY`, if there are no input rows then no groups are formed, so the result has zero rows. This distinction matters when handling reports with no transactions.

## 11. HAVING, Subqueries, and CTEs

`HAVING` is the direct way to filter group results. Sometimes it helps to separate the aggregation step into a CTE or subquery and filter in the outer query. This is useful when an aggregate result is referenced multiple times, when readable aliases are desired, or when combining with subsequent operations.

```sql
WITH customer_revenue AS (
    SELECT
        customer_id,
        COUNT(*) AS paid_order_count,
        SUM(total_amount) AS paid_revenue
    FROM orders
    WHERE status = 'PAID'
    GROUP BY customer_id
)
SELECT customer_id, paid_order_count, paid_revenue
FROM customer_revenue
WHERE paid_order_count >= 2
  AND paid_revenue > 5000000;
```

The condition in the outer query is evaluated on the already-aggregated rows in the CTE. In meaning, it is equivalent to the `HAVING` condition in the earlier example. However, a CTE is not automatically materialized into a temporary table; the engine may inline or optimize it in DBMS-specific ways.

## 12. GROUP BY Differs from Window Functions

`GROUP BY` collapses multiple rows into one row per group. A window function computes values over a window of rows while retaining each input row in the result.

Example using `GROUP BY`:

```sql
SELECT customer_id, SUM(total_amount) AS customer_total
FROM orders
GROUP BY customer_id;
```

Each customer appears only once.

Example using a window function:

```sql
SELECT
    order_id,
    customer_id,
    total_amount,
    SUM(total_amount) OVER (PARTITION BY customer_id) AS customer_total
FROM orders;
```

Each order remains a row; `customer_total` repeats across rows belonging to the same customer. If you need individual transaction details alongside group totals, a window function is more suitable. If you only need one row per group, `GROUP BY` is the natural choice.

## 13. Engine Execution and Optimization of Grouped Queries

DBMSs typically parse queries into an operator tree or execution plan. For grouped queries, common physical strategies include:

- **Hash aggregation:** uses a hash structure on grouping keys to accumulate metrics. Usually useful when data is not sorted by the grouping key and memory is sufficient.
- **Sort-based aggregation:** sorts by the grouping key and processes consecutive rows sharing the same key. Can leverage already-sorted data or a suitable index.
- **Partial aggregation:** aggregates partially across partitions or nodes, then merges intermediate results. Common in parallel and distributed processing.

The optimizer can push source-column conditions down before the grouping step, select indexes, prune unread columns, or reorder joins. A condition on a grouping key can sometimes be moved from `HAVING` to `WHERE` if the transformation is equivalent and does not alter observable behavior. Conditions involving `SUM`, `COUNT`, or `AVG` typically must be checked after group values are computed.

Several factors affect performance:

- Number of groups and distinctness of grouping keys.
- Number of input rows remaining after `WHERE`.
- Data size and number of columns retained during aggregation.
- Indexes, statistics, and physical ordering of data.
- Memory allocated for hash tables or sorting; if memory is insufficient, the engine may spill to disk.
- Ability to perform local aggregation followed by merging in parallel systems.

Do not guess the plan solely from syntax. Use `EXPLAIN` or the equivalent tool to inspect the actual plan, then measure on representative data.

## 14. Common Mistakes and Misconceptions

| Mistake or Misconception | Correct Understanding |
|---|---|
| Putting `SUM(...) > ...` in `WHERE` | Aggregate conditions belong in `HAVING` or an outer query after grouping. |
| Putting row conditions in `HAVING` when they can filter early | Use `WHERE` to exclude rows before grouping, clarifying meaning and often reducing cost. |
| Selecting a column neither in `GROUP BY` nor aggregated | A group can have multiple values for that column; add a grouping key or aggregation rule. |
| Thinking `GROUP BY` automatically sorts results | Without `ORDER BY`, output order is not guaranteed. |
| Thinking `COUNT(column)` counts all rows | `COUNT(column)` skips `NULL`; use `COUNT(*)` to count rows. |
| Turning a total-revenue threshold into a per-order threshold | The two conditions have different meanings and can yield different results. |
| Ignoring the effect of JOINs before GROUP BY | JOINs can multiply rows, distorting `COUNT` and `SUM`. |
| Treating `NULL` as 0 | `NULL` has distinct semantics; only substitute 0 when business rules dictate. |
| Thinking CTEs are always physical temporary tables | The engine may inline or optimize CTEs depending on the DBMS and query. |

## 15. Process for Designing and Testing Aggregate Queries

When writing queries with `GROUP BY` and `HAVING`, follow this sequence:

1. **Determine result grain:** does each final row represent an order, customer, product, date, or which group?
2. **Identify sources and join keys:** inspect `FROM`/`JOIN` relationships, cardinality, and row-multiplication risk.
3. **Identify row-level conditions:** which statuses, date ranges, record types, or access rules belong in `WHERE`/`JOIN`?
4. **Determine grouping keys:** single column, multiple columns, or time/category expressions?
5. **Determine group metrics:** which `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`, or aggregate expressions are needed?
6. **Identify group-level conditions:** which total thresholds, minimum counts, or averages belong in `HAVING`?
7. **Determine output and order:** choose columns, aliases, `NULL` handling, deduplication, and `ORDER BY`.
8. **Test boundary data:** no rows, one group, multiple groups, duplicate rows, `NULL`, boundary-threshold values, and one-to-many JOINs.
9. **Check plan and performance:** inspect execution plan, estimated/actual row counts, grouping cost, and memory usage.

A good test dataset should include at least one qualifying group, one non-qualifying group, one multi-row group, one row excluded by `WHERE`, and a case where the total sits right on the threshold. This helps uncover conditions placed at the wrong level.

## 16. Self-Check Questions

Given the `orders` table with `order_id`, `customer_id`, `status`, `total_amount`, and `created_at`, write a query to find customers who have at least three paid orders in 2026 whose total value exceeds 10 million VND.

Then explain:

- Which conditions belong in `WHERE` and which belong in `HAVING`? Why?
- If `SUM(total_amount) > 10000000` is changed to `total_amount > 10000000` in `WHERE`, how has the business question changed?
- If `total_amount` can be `NULL`, how can `COUNT(*)`, `COUNT(total_amount)`, and `SUM(total_amount)` differ?
- If a product detail table is joined before grouping by customer, what can happen to total revenue?
- If each individual order needs to be shown alongside the customer's total revenue, should you use `GROUP BY` or a window function?

By always clarifying which rows enter a group, which groups are retained after aggregation, and what each result row represents, you will write SQL queries that match business intent, are easy to verify, and have a solid basis for optimization.

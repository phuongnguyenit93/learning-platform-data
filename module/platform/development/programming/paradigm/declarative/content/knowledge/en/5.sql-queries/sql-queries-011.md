# Window Functions and Per-Group Calculations While Preserving Each Row

In SQL, `GROUP BY` typically collapses multiple rows into one result row per group. This is useful when computing total revenue per month or order counts per customer, yet it has a limitation: the original detail rows no longer appear individually in the aggregated result.

**Window functions** solve a different need. They compute over a set of rows related to the current row while still returning a result attached to each row passing through the windowing step. Thus, you can display each transaction alongside its customer total, rank products within a category, calculate running daily totals, or compare each order against the previous order.

This is a key feature of declarative SQL: the author describes how to partition groups, order rows, and bound the range of rows to inspect; the DBMS chooses an appropriate execution strategy. Using window functions correctly requires understanding `PARTITION BY`, `ORDER BY`, and *window frames*, and distinguishing them from `GROUP BY` and final display ordering.

## 1. Difference Between GROUP BY and Window Functions

Suppose the `sales` table contains:

| sale_id | customer_id | sale_date | amount |
|---|---|---|---:|
| S01 | C01 | 2026-04-01 | 100 |
| S02 | C01 | 2026-04-03 | 150 |
| S03 | C01 | 2026-04-05 | 80 |
| S04 | C02 | 2026-04-02 | 200 |
| S05 | C02 | 2026-04-05 | 50 |

To get total revenue per customer, use `GROUP BY`:

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total
FROM sales
GROUP BY customer_id;
```

The result has two rows: one for `C01` with total 330, and one for `C02` with total 250. Individual transaction IDs and dates no longer appear in the aggregated output.

To retain each transaction and append the customer's total to every row, use a window function:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total
FROM sales;
```

The result still has five rows. Each transaction is preserved, while `customer_total` repeats across rows belonging to the same customer. In this example, all three rows for `C01` carry total 330; both rows for `C02` carry total 250.

| Aspect | `GROUP BY` | Window Function |
|---|---|---|
| Role | Collapses rows into group results | Computes over related rows and attaches the result to each row |
| Output row count | Usually one row per group | Equals the number of rows entering the window step |
| Keeps row-level details | No, unless attributes are grouped or aggregated | Yes |
| Can compute sum, avg, count | Yes | Yes, via aggregate window functions |
| Can rank and compare previous/next rows | Not directly | Yes |

The row count of a query with window functions does not necessarily equal the base table's row count. `WHERE`, joins, `GROUP BY`, or `HAVING` may already have filtered, multiplied, or grouped rows before window functions apply. The rule is that window functions preserve the input rows entering the window stage—they do not restore rows excluded earlier.

## 2. OVER Syntax and Its Three Main Components

A window function typically takes the form:

```sql
function_name(arguments) OVER (
    PARTITION BY partition_expression
    ORDER BY sort_expression
    frame_clause
)
```

The three components have distinct meanings:

- `PARTITION BY` divides rows into independent partitions. The function is computed separately within each partition.
- `ORDER BY` defines logical row ordering within a partition. This order matters for ranking, preceding/following values, and running calculations.
- *Window frame* specifies the subset of rows forming the current row's window for functions that use frames.

Not all components are mandatory. Omitting `PARTITION BY` places all input rows in one partition. Omitting `ORDER BY` leaves ordering within partitions unspecified; this suits partition-wide totals, yet does not suit running totals or fetching previous/next rows.

## 3. PARTITION BY: Dividing Rows into Partitions

`PARTITION BY` splits data into logical groups so the window function computes independently per group. It does not collapse rows into a single row like `GROUP BY`.

For example, computing transaction totals and averages per customer:

```sql
SELECT
    sale_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_total,
    AVG(amount) OVER (
        PARTITION BY customer_id
    ) AS customer_average
FROM sales;
```

Rows for `C01` form one partition; rows for `C02` form another. Each row in a partition receives that partition's total and average.

You can partition by multiple attributes:

```sql
SUM(amount) OVER (
    PARTITION BY region, customer_id
)
```

Each `(region, customer_id)` pair forms a separate partition. `NULL` values in partition attributes follow DBMS rules; in standard SQL engines, rows sharing `NULL` partition values belong to the same partition.

If `PARTITION BY` is omitted, all input rows are treated as a single partition:

```sql
SELECT
    sale_id,
    amount,
    SUM(amount) OVER () AS all_sales_total
FROM sales;
```

Each row receives the grand total across all input rows.

## 4. ORDER BY: Logical Ordering Inside the Window

Inside a window function, `ORDER BY` establishes the order for computation, such as from earliest date to latest date:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS sale_sequence
FROM sales;
```

Each customer receives a sequence of transaction numbers. `sale_id` is added as a tie-breaker to order same-day transactions. Ordering solely by `sale_date` when multiple rows share a date can leave their relative order unstable.

**`ORDER BY` inside `OVER` does not sort the final query result.** To display rows ordered by date, add an outer query `ORDER BY`:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS sale_sequence
FROM sales
ORDER BY customer_id, sale_date, sale_id;
```

The two `ORDER BY` clauses serve separate purposes. One defines the ordering used to evaluate the window function; the other defines the ordering of rows returned to the caller.

## 5. Window Frame: Defining Which Rows Are Computed With the Current Row

For many window functions, `PARTITION BY` and `ORDER BY` are still not enough. A window frame defines the range of rows within the partition evaluated at the current row's position.

### 5.1. ROWS Frame

`ROWS` defines the range by number of rows before or after the current row in window order:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date, sale_id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
) AS rolling_3_sales
```

This frame covers at most three rows: the current row and the two preceding rows. For customer `C01`, the total at the third transaction sums all three initial transactions; if a fourth transaction exists, the total includes only the second through fourth transactions.

`ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` means up to seven rows, not seven days. If one day has multiple transactions or some days have zero transactions, row count differs from calendar time span.

### 5.2. RANGE Frame

`RANGE` defines a frame based on sort-expression values and groups rows sharing the same sort value (*peers*) per DBMS rules. With frames ending at `CURRENT ROW`, peer rows can be included together in the frame.

General example:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date
    RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
) AS cumulative_by_date
```

Transactions on the same date can receive the same cumulative total up to that date, because `RANGE` inspects `sale_date` values and includes peers. This differs from `ROWS`, which steps by physical row position. Frame syntax for value-offset ranges, such as date or numeric intervals, varies substantially across DBMSs; consult your target dialect's documentation.

### 5.3. GROUPS Frame

`GROUPS` counts the range in terms of preceding or following peer groups rather than individual rows or value intervals. For example, `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW` includes the current sort-value group and the immediately preceding peer group.

`GROUPS` is helpful when multiple rows share the same sort value and business logic treats them as a single unit. Not all DBMSs support this syntax.

### 5.4. Common Frame Bounds

| Bound | Meaning |
|---|---|
| `UNBOUNDED PRECEDING` | From the start of the partition |
| `n PRECEDING` | Back n rows/groups or value offset depending on frame type |
| `CURRENT ROW` | Current row or current peer group depending on frame type |
| `n FOLLOWING` | Forward n rows/groups or value offset |
| `UNBOUNDED FOLLOWING` | To the end of the partition |

Sample frames:

```sql
-- From start of partition to current row
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW

-- Two rows before, current row, and one row after
ROWS BETWEEN 2 PRECEDING AND 1 FOLLOWING

-- Entire partition
ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
```

### 5.5. Watch Out for the Default Frame

When `ORDER BY` is present without an explicit frame, many DBMSs default to a frame equivalent to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, though details and support vary across DBMSs. That means peer rows can receive the same cumulative value rather than summing strictly up to the current row position.

To compute a deterministic row-by-row running total, declare the frame explicitly with a sufficiently distinguishing order:

```sql
SUM(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
) AS running_total
```

Explicit declaration avoids relying on default frames and clarifies the calculation's exact intent.

## 6. Common Categories of Window Functions

Window functions can be grouped into main categories: aggregate functions, ranking functions, value-access functions, and statistical distribution functions.

### 6.1. Aggregate Window Functions

Familiar aggregates like `SUM`, `AVG`, `COUNT`, `MIN`, and `MAX` work with `OVER`:

```sql
SELECT
    sale_id,
    customer_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
    ) AS total_by_customer,
    AVG(amount) OVER (
        PARTITION BY customer_id
    ) AS average_by_customer,
    COUNT(*) OVER (
        PARTITION BY customer_id
    ) AS sales_count
FROM sales;
```

Without `ORDER BY`, these compute across the entire partition and repeat the result on each row. Adding `ORDER BY` and a frame enables running totals or moving averages.

Running total example:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM sales
ORDER BY customer_id, sale_date, sale_id;
```

Three-transaction moving average example:

```sql
AVG(amount) OVER (
    PARTITION BY customer_id
    ORDER BY sale_date, sale_id
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
) AS moving_average_3
```

At the start of a partition, the frame has fewer than three rows, so the average is computed over the rows actually present in the frame. If business rules require at least three transactions before displaying a value, check the frame row count or apply an appropriate condition.

### 6.2. Ranking Functions

Common ranking functions include:

- `ROW_NUMBER()`: assigns sequential numbers to every row, even when sort values are equal.
- `RANK()`: tied rows receive the same rank, leaving gaps after tie groups.
- `DENSE_RANK()`: tied rows receive the same rank without skipping subsequent numbers.
- `NTILE(n)`: divides rows into n roughly equal buckets according to window order.

Example ranking transaction amounts per customer:

```sql
SELECT
    sale_id,
    customer_id,
    amount,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC, sale_id
    ) AS row_no,
    RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC
    ) AS amount_rank,
    DENSE_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount DESC
    ) AS dense_amount_rank
FROM sales;
```

If two transactions have the same `amount`, `RANK` and `DENSE_RANK` treat them as tied; `ROW_NUMBER` still assigns distinct numbers. In `ROW_NUMBER`, adding a secondary key like `sale_id` ensures deterministic tie-breaking.

### 6.3. LAG and LEAD

`LAG` retrieves a value from a preceding row in window order; `LEAD` retrieves a value from a following row. They are useful for comparing with prior or next periods without self-joining the table.

```sql
SELECT
    customer_id,
    sale_date,
    amount,
    LAG(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS previous_amount,
    LEAD(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS next_amount
FROM sales;
```

The first row in each partition has no preceding row, so `LAG` normally returns `NULL` unless a default is specified. Similarly, the last row has no following row, so `LEAD` normally returns `NULL`. Standard syntax allows specifying an offset and default value, though verify DBMS support.

Computing change from the previous transaction:

```sql
SELECT
    customer_id,
    sale_date,
    amount,
    amount - LAG(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS change_from_previous
FROM sales;
```

### 6.4. FIRST_VALUE, LAST_VALUE, and NTH_VALUE

These functions retrieve the first, last, or nth value within the frame:

```sql
SELECT
    customer_id,
    sale_date,
    amount,
    FIRST_VALUE(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS first_amount,
    LAST_VALUE(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS last_amount
FROM sales;
```

`LAST_VALUE` is easily misunderstood. If the default frame ends at the current row, the last value in the frame can simply be the current row's value rather than the last value of the entire partition. To fetch the last value of the partition, extend the frame to `UNBOUNDED FOLLOWING` as shown.

### 6.5. Distribution and Ratio Functions

Some distribution analysis functions include:

- `PERCENT_RANK()`: relative rank position, typically ranging from 0 to 1.
- `CUME_DIST()`: fraction of rows with sort values less than or equal to the current row in the partition.
- `NTILE(n)`: distributes rows into roughly equal buckets.

Example:

```sql
SELECT
    customer_id,
    sale_id,
    amount,
    PERCENT_RANK() OVER (
        PARTITION BY customer_id
        ORDER BY amount
    ) AS relative_rank,
    CUME_DIST() OVER (
        PARTITION BY customer_id
        ORDER BY amount
    ) AS cumulative_distribution
FROM sales;
```

These functions help with percentile analysis, bucketing, and relative comparisons. Understand how ties and single-row partitions are handled by each function's definition.

## 7. Combining GROUP BY and Window Functions

Window functions can operate over already-grouped results. For example, computing total revenue per customer and then ranking customers:

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total,
    RANK() OVER (
        ORDER BY SUM(amount) DESC
    ) AS revenue_rank
FROM sales
GROUP BY customer_id;
```

Here, `GROUP BY` creates one row per customer first; `RANK` then ranks the aggregated rows. Window functions cannot recover individual transactions that were already collapsed. They retain each row of the post-grouping result set.

Another example is computing each customer's share of grand total revenue:

```sql
SELECT
    customer_id,
    SUM(amount) AS customer_total,
    SUM(SUM(amount)) OVER () AS grand_total,
    SUM(amount) * 1.0 / NULLIF(SUM(SUM(amount)) OVER (), 0)
        AS revenue_share
FROM sales
GROUP BY customer_id;
```

`SUM(amount)` is the sum within each customer group. `SUM(...) OVER ()` sums those group totals across the entire grouped row set. `NULLIF` guards against division by zero; floating-point or appropriate decimal types avoid unintended integer division. Exact casting syntax and types depend on the DBMS.

## 8. Position of Window Functions in an SQL Query

In the standard logical processing model, `FROM` and `WHERE` determine input rows, `GROUP BY` and `HAVING` may group/filter groups, and window functions are evaluated over the remaining rows before final ordering and limiting. This model explains why window functions cannot be used directly in `WHERE` in many DBMSs.

For example, the following is not portable SQL:

```sql
-- Invalid in many SQL DBMSs
SELECT
    sale_id,
    customer_id,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ) AS rn
FROM sales
WHERE rn <= 2;
```

`WHERE` is evaluated before `rn` is computed. Place the window calculation in a CTE or subquery and filter in the outer layer:

```sql
WITH ranked_sales AS (
    SELECT
        sale_id,
        customer_id,
        sale_date,
        amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY sale_date, sale_id
        ) AS rn
    FROM sales
)
SELECT sale_id, customer_id, sale_date, amount
FROM ranked_sales
WHERE rn <= 2
ORDER BY customer_id, rn;
```

This query fetches the first two transactions for each customer. Some DBMSs support `QUALIFY` to filter after window functions, yet `QUALIFY` is not available in every dialect. A CTE or subquery is the more universal and portable expression.

## 9. Multiple Window Functions in the Same Query

Multiple metrics can share the same partitioning and ordering:

```sql
SELECT
    sale_id,
    customer_id,
    sale_date,
    amount,
    ROW_NUMBER() OVER w AS sequence_no,
    SUM(amount) OVER w_rows AS running_total,
    AVG(amount) OVER w_rows AS running_average,
    LAG(amount) OVER w AS previous_amount
FROM sales
WINDOW
    w AS (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
    ),
    w_rows AS (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    );
```

The `WINDOW` clause allows naming windows for reuse. Support and window-extension syntax vary by DBMS. If named windows are not used, repeat the `OVER (...)` specification on each function.

Identical windows give the optimizer opportunities to share sorting or partitioning. Still, do not assume the DBMS definitely sorts only once; inspect the execution plan when performance matters.

## 10. Common Mistakes and How to Avoid Them

### 10.1. Confusing PARTITION BY with GROUP BY

`PARTITION BY` divides rows for calculation while retaining them. `GROUP BY` collapses rows into group results. Use window functions if transaction details alongside group totals are needed; use `GROUP BY` if only one row per group is needed.

### 10.2. Assuming ORDER BY Inside OVER Sorts Final Results

Ordering in `OVER` serves only the function calculation. Add an outermost `ORDER BY` when the UI or API requires a specific output order.

### 10.3. Ignoring Tied Values

When rows share sort keys, relative order can be undetermined. With `ROW_NUMBER`, `LAG`, `LEAD`, or `ROWS`-based calculations, add a stable tie-breaker key if business rules require reproducible results.

### 10.4. Relying on Default Frames Without Checking

The default `RANGE` frame can pull peer rows into the same frame. For row-by-row running totals, declare `ROWS` explicitly along with a sufficiently distinguishing order. For date-level running totals, you may want `RANGE` or explicit date grouping.

### 10.5. Using LAST_VALUE with an Unsuitable Frame

If a frame ends at the current row, `LAST_VALUE` normally does not return the value at the end of the entire partition. Extend the frame to `UNBOUNDED FOLLOWING` when the partition's final value is needed.

### 10.6. Forgetting to Filter After Window Calculation

Do not use window-function aliases in same-level `WHERE` clauses on DBMSs that disallow it. Use a CTE, subquery, or `QUALIFY` if supported by the dialect.

### 10.7. Assuming Window Functions Are Always Faster Than GROUP BY or Self-Joins

Window functions can require sorting, partitioning, memory, and temporary storage. On large tables, multiple windows with different sort orders can incur substantial cost. Check the plan, indexes, data partitioning, and measure on realistic data.

## 11. Performance and Optimizer Execution

The DBMS typically needs to organize rows by window partition and order. Depending on the query and engine, plans can involve sorts, scans, data redistribution, materialization, or dedicated window operators.

Factors affecting cost include:

- **Partition count:** many small partitions versus one massive partition have different memory characteristics.
- **Required ordering:** functions sharing `PARTITION BY` and `ORDER BY` can reuse the same ordering; differing windows may require extra sorts.
- **Frame size:** frames looking far ahead or behind may force the engine to buffer more rows.
- **Data distribution:** *skew* makes one partition far larger than others, causing imbalance in parallel execution.
- **Indexes and storage order:** some DBMSs can leverage a matching index to reduce sorting cost, depending on the plan.
- **Memory:** sorting or window state exceeding memory can spill temporary data to disk.

To inspect, use the DBMS's query plan tool:

```sql
EXPLAIN
SELECT
    sale_id,
    customer_id,
    SUM(amount) OVER (
        PARTITION BY customer_id
        ORDER BY sale_date, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM sales;
```

Check for large sort steps, estimated row counts, temporary data volume, and window operators. Depending on the DBMS, `EXPLAIN ANALYZE` can actually execute the query and report actual metrics; weigh the cost when running on large datasets.

Do not mechanically add indexes for every column in `PARTITION BY` and `ORDER BY`. Indexes raise write overhead and storage usage; column order in the index and query selectivity determine usefulness. Base indexing decisions on actual workloads and DBMS plans.

## 12. Testing Window Function Results

A good test suite should cover:

1. A partition with only one row.
2. Multiple rows in a partition.
3. Multiple independent partitions.
4. Rows with identical sort values (*ties*).
5. `NULL` values in aggregated or sorted columns.
6. Frames at the start and end of a partition, where the range contains fewer rows than the maximum configured.
7. Empty partitions after filtering, and queries with zero input rows.
8. Large values, negative numbers, or values that could overflow data types.

For running totals, verify values at the start, middle, and end of partitions. For `LAG`/`LEAD`, check boundary rows lacking a predecessor/successor and default values. For rankings, verify tie handling. For `LAST_VALUE`, verify the frame to confirm the final value matches expectations.

When replacing a self-join or subquery with a window function, compare both results on datasets containing duplicates, `NULL`s, ties, and multiple partitions. Results must match per the exact contract: set of rows, multiset of rows, or explicitly declared order.

## 13. Window Function Checklist

1. Should individual detail rows be retained in the result, or is one row per group needed?
2. Which attributes define the partition?
3. Is logical ordering needed for ranking, cumulative metrics, or accessing preceding/following rows?
4. When sort values tie, is a secondary tie-breaker key needed?
5. Should the frame use `ROWS`, `RANGE`, or `GROUPS`?
6. Does the DBMS's default frame match intent?
7. Does the function properly handle single-row partitions, `NULL`s, ties, and frame boundaries?
8. Should window results be filtered via CTE, subquery, or `QUALIFY`?
9. Is final display order declared separately?
10. Does the query plan have overly expensive sorts or window state?
11. Have results been tested on edge-case data and compared against a reference calculation?

Window functions extend SQL's declarative expressive power: we specify partitioning, ordering, and row ranges for calculations while preserving row-level detail at the window stage. By clearly distinguishing them from `GROUP BY`, understanding frames, and declaring required ordering, we can build analytical queries that are readable, semantically accurate, and soundly optimizable.

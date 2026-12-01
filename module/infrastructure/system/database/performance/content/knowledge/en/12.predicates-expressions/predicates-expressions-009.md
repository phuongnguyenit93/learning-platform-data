# Reducing Columns and Row Counts Early While Preserving Exact Results

## 1. Why Reduce Data as Early as Possible?

A query may return only a few dozen rows yet read, join, sort, or pass millions of intermediate rows through multiple operators. The more columns each row carries, the more data memory, CPU, I/O, and network bandwidth must process. If unnecessary columns can be pruned and non-matching rows filtered out right near the data source, downstream operators usually become much lighter.

Two foundational techniques are **column pruning / projection pushdown** (retaining only required columns) and **predicate pushdown / selection pushdown** (pushing filter predicates close to where data is read). They reduce row width, row count, and intermediate data size before joining, sorting, aggregating, or returning results to the application.

In database performance optimization, the goal is reducing physical work while preserving SQL semantics: the exact same result set, the same multiplicity of each row, the same NULL values, the same ordering when ordering is requested, and the same pagination rules. A rewrite that looks faster yet drops rows, duplicates rows, or alters outputs is not a valid optimization.

This lesson covers reducing columns and rows early, pushing filters past joins and aggregates, using `EXISTS`, handling outer joins, `DISTINCT`, window functions, and pagination, along with a verification workflow using execution plans and actual metrics. Optimizers can perform some transformations automatically; writing clear SQL expresses intent accurately and makes execution plans easier to analyze.

## 2. Two Dimensions of Data Reduction: Width and Volume

### 2.1. Reducing Row Width via Projection

Projection selects which columns to retain. If a query only needs `order_id`, `created_at`, and `total_amount`, also reading product descriptions, JSON payloads, or large binary data increases the amount of data decoded and passed across operators.

Example:

```sql
-- Fetch all columns even though the application uses only three
SELECT *
FROM orders
WHERE customer_id = :customer_id;

-- Fetch only the columns actually needed
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id;
```

The second query explicitly states the required output data. The engine can leverage a covering index if the index holds the required columns and matches the predicate. Even when table pages must still be read, pruning columns reduces decoding, memory allocation, intermediate row width, and network transfer volume.

### 2.2. Reducing Row Count via Predicates

Selection filters rows satisfying conditions. For instance, if a report only needs orders for one customer over one month, filter by customer and time range as close to the data source as possible.

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at <  :to_time;
```

Direct filter predicates on columns can help the optimizer use index seeks/range scans or partition pruning if data types, indexes, partitions, and statistics align. Still, an index-capable predicate does not mean the engine must always choose an index; if most of the table matches, a sequential scan can still be cheaper.

### 2.3. Combined Impact

Intermediate data volume can be roughly estimated as:

\[
\text{Intermediate data} \approx \text{row count} \times \text{average row width}
\]

Reducing row count and row width typically compounds multiplicatively. For example, a join step receiving 500,000 rows at 400 bytes each handles roughly 200 MB of raw data. Filtering early down to 20,000 rows and keeping only columns totaling 80 bytes per row shrinks raw data to roughly 1.6 MB. This is a simplified estimate; hash tables, sort buffers, tuple headers, alignment, and memory overhead cause actual sizes to vary.

Reducing data before joins or sorts is especially valuable because those operators may need to hold data in memory, build hash tables, sort, or spill to temporary storage when exceeding memory budgets.

## 3. Column Pruning and Projection Pushdown

### 3.1. Select Only Required Output Columns

Avoid `SELECT *` in application queries, APIs, and reports when only a subset of columns is used. Explicit column selection helps:

- Reduce bytes read and transmitted to the application.
- Avoid loading unnecessary LOB, JSON, or wide columns.
- Shrink row width in sorts, hash joins, aggregates, and materializations.
- Increase opportunities for covering indexes or index-only access.
- Reduce schema coupling when new columns are added to tables.

However, a column absent from `SELECT` cannot always be dropped from earlier steps. A column is still needed if referenced in `WHERE`, `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`, window expressions, or branching conditions. The optimizer must retain a column until the last operator that consumes it.

### 3.2. Pushing Projection Closer to the Data Source

Suppose `order_items` has a `line_total` column, and a query joins `orders` and `order_items`, while the report only needs order ID, timestamp, and line total. You can constrain input columns prior to the join:

```sql
SELECT o.order_id, o.created_at, i.line_total
FROM (
    SELECT order_id, created_at
    FROM orders
    WHERE created_at >= :from_time
      AND created_at <  :to_time
) AS o
JOIN (
    SELECT order_id, line_total
    FROM order_items
    WHERE is_cancelled = FALSE
) AS i
  ON i.order_id = o.order_id;
```

The subqueries here illustrate the logical boundaries of required data. Optimizers can inline them and perform projection/predicate pushdown automatically. What matters is not carrying large or unused columns across joins unnecessarily.

### 3.3. Projection and Covering Indexes

A covering index contains the columns needed for filtering, joining, and returning results. If a query requests only columns present in the index, the engine can read from leaf pages without returning to data pages for each row, depending on visibility mechanisms and index type.

For example, the query:

```sql
SELECT order_id, created_at
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at <  :to_time;
```

can be supported by a composite index starting with `(customer_id, created_at)` and including `order_id` in a manner supported by the DBMS. Weigh the cost of adding columns to an index: wider indexes consume more storage, lower page density, and raise write and cache-maintenance overhead. Add columns only when workload measurements demonstrate a net gain.

## 4. Predicate Pushdown: Filtering Near the Data Source

### 4.1. Relational Algebra Intuition

In relational algebra, selection is commonly denoted \(\sigma\), and projection is denoted \(\pi\). When a predicate references only one input table, filtering can be performed prior to joining with another table while preserving inner join results:

\[
\sigma_{P(A)}(A \bowtie B) = \sigma_{P(A)}(A) \bowtie B
\]

Here, \(P(A)\) is a predicate referencing only columns of relation A. Similarly, if pruned columns are not referenced in join, filter, grouping, or output expressions, projection can be pushed below the join to reduce row width.

These equivalences illustrate the principle, yet cannot be applied mechanically to every SQL construct. Outer joins, aggregations, window functions, DISTINCT, LIMIT, set operations, and non-deterministic expressions can alter equivalence conditions.

### 4.2. Filtering Before Joining

For example, fetching completed orders within a time period along with corresponding customer information:

```sql
SELECT o.order_id, o.created_at, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.status = 'COMPLETED'
  AND o.created_at >= :from_time
  AND o.created_at <  :to_time;
```

The optimizer can push both predicates on `orders` below the join. If `orders` is very large while only a small fraction of rows match, the join processes far fewer rows. Writing predicates directly on the source table clarifies filtering intent; still inspect the execution plan to confirm the engine performed pushdown.

### 4.3. Sargable Predicates Support Pushdown

Direct predicates on columns are generally easier to convert into ranges or seeks than predicates wrapping columns in functions:

```sql
-- May hinder using a standard index on created_at
WHERE DATE(created_at) = :target_date

-- Half-open interval, able to seek on the time index
WHERE created_at >= :day_start
  AND created_at <  :next_day_start
```

Both forms are equivalent only if boundaries are computed accurately for the timestamp type and business timezone. Likewise, parameter types must match column types to prevent unwanted implicit conversions.

## 5. Reducing Data Before and Inside Joins

### 5.1. Filtering Each Branch by Its Own Predicates

When a query joins multiple tables, identify which predicates reference columns from only a single table. Those predicates can usually filter directly on their respective branch. For instance, filter orders by date on `orders` and active products on `products` before joining with `order_items`.

You do not necessarily have to rewrite every branch as a subquery. Optimizers usually push predicates past inner joins automatically. Ensure predicates are accurate, avoid unnecessary function wrappers on columns, and inspect the plan to verify input row counts for each branch.

### 5.2. Using EXISTS When You Only Need to Know Related Records Exist

If the goal is finding customers with at least one completed order, a standard join can emit one row per order. If a customer has multiple orders, the customer appears multiple times. When you only need an existence check, `EXISTS` directly expresses semi-join intent:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'COMPLETED'
);
```

Compared to:

```sql
SELECT DISTINCT c.customer_id, c.customer_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'COMPLETED';
```

`EXISTS` states that a single matching row suffices. The engine can stop searching once existence is confirmed or choose a semi-join strategy. A join plus `DISTINCT` must generate duplicate records first and then deduplicate them. Both queries may return the same result set under these conditions, yet you must compare column, NULL, and duplicate semantics whenever rewriting real queries.

### 5.3. Using NOT EXISTS for Anti-Joins

If you need customers who have no orders, use `NOT EXISTS`:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Be cautious when substituting `NOT IN`. If the subquery's value set contains NULL, `NOT IN` can yield different results due to SQL three-valued logic. `NOT EXISTS` checks for the presence of matching rows and generally expresses safe anti-joins more reliably. Always confirm comparison conditions and NULL handling against business requirements.

### 5.4. Pre-Aggregating Before Joining When Appropriate

If you need total revenue per customer, you can aggregate order rows before joining with the customers table:

```sql
SELECT c.customer_id, c.customer_name, x.total_amount
FROM customers AS c
JOIN (
    SELECT customer_id, SUM(total_amount) AS total_amount
    FROM orders
    WHERE status = 'COMPLETED'
    GROUP BY customer_id
) AS x
  ON x.customer_id = c.customer_id;
```

The `orders` branch can be collapsed down to one row per customer prior to the join. This helps when order counts are large while customer counts are much smaller.

Pre-aggregate before joining only when the transformation preserves exact results. If the join multiplies rows, aggregating before vs. after can differ. Verify whether join keys are unique, whether relationships are one-to-many or many-to-many, whether filters depend on the other table, and whether the aggregate requires per-row visibility. For `COUNT(DISTINCT ...)`, group ratios, or duplicate-sensitive aggregates, prove equivalence before rewriting.

## 6. Preserving Outer Join Semantics

### 6.1. Difference Between ON and WHERE Conditions

An outer join preserves rows from the preserved side even when no matching row exists on the other side; unmatched columns are filled with NULL. Therefore, moving a condition from `ON` to `WHERE` can eliminate preserved rows and turn behavior into an inner join.

Example keeping all customers while joining only completed orders:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'COMPLETED';
```

If you move the status condition into `WHERE`:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'COMPLETED';
```

customers without orders receive NULL for `o.status` and are filtered out by `WHERE`. The output no longer retains all customers.

### 6.2. When Can You Pre-Filter the Right Branch?

You can write the right branch as a filtered subset to express intent clearly:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN (
    SELECT customer_id, order_id
    FROM orders
    WHERE status = 'COMPLETED'
) AS o
  ON o.customer_id = c.customer_id;
```

In this example, the status filter applies to `orders` rows before the outer join; customers without completed orders still appear with NULL order columns. This matches the meaning of placing the condition inside `ON` in the previous example.

Do not mechanically push predicates across outer joins, anti-joins, or lateral joins. Check which side is preserved, whether the condition accepts NULL, and whether the desired output retains unmatched rows.

## 7. GROUP BY, HAVING, DISTINCT, and Window Functions

### 7.1. WHERE and HAVING Serve Different Roles

`WHERE` filters rows before grouping; `HAVING` filters groups after aggregation. If a condition does not depend on aggregate results, placing it in `WHERE` typically reduces input rows to the grouping step:

```sql
-- Filter status before grouping
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
WHERE status = 'COMPLETED'
GROUP BY customer_id
HAVING SUM(total_amount) > :minimum_revenue;
```

You cannot move `SUM(total_amount) > :minimum_revenue` into `WHERE`, because sums exist only after grouping. Likewise, conditions referencing aggregates or post-grouping aliases must stay in `HAVING` or an appropriate outer query block.

### 7.2. DISTINCT May Require Handling Duplicates

`DISTINCT` removes duplicate rows across the entire selected column list. It may require a sort or hash to detect duplicates. If you only need to check existence in a related table, `EXISTS` can avoid generating duplicates only to deduplicate them afterward.

Never remove `DISTINCT` simply because it looks expensive. First determine where duplicates originate and whether the query intentionally deduplicates. Changing joins or the column list in `SELECT DISTINCT` can alter what defines a duplicate row.

### 7.3. Window Functions Require Retaining Sufficient Rows and Columns

Window functions such as `ROW_NUMBER`, `RANK`, `LAG`, and `LEAD` compute values across rows within a partition and window ordering. Pushing filters below a window can alter ranks or neighboring row values.

For instance, to get each customer's 3 most recent orders, you cannot arbitrarily filter down to 3 rows before computing `ROW_NUMBER`; you must rank across all qualifying orders first and then filter the ranked results:

```sql
SELECT customer_id, order_id, created_at
FROM (
    SELECT customer_id,
           order_id,
           created_at,
           ROW_NUMBER() OVER (
               PARTITION BY customer_id
               ORDER BY created_at DESC, order_id DESC
           ) AS rn
    FROM orders
    WHERE status = 'COMPLETED'
) AS ranked
WHERE rn <= 3;
```

The `status = 'COMPLETED'` condition can filter before ranking because the requirement is ranking completed orders. However, `rn <= 3` must be applied after window evaluation. The secondary ordering on `order_id` ensures deterministic results when multiple orders share the same `created_at`.

## 8. LIMIT, TOP, and Pagination

### 8.1. Limiting Output Row Counts

`LIMIT`, `FETCH FIRST`, or `TOP` can reduce rows returned to the application. With a matching `ORDER BY` and supporting index, the optimizer may use a top-N strategy to avoid sorting the entire dataset.

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Add row limits only when business logic genuinely wants that limited set. Without `ORDER BY`, result order is not guaranteed; limiting rows can return different rows across executions.

### 8.2. Do Not Arbitrarily Push LIMIT Past Joins

Fetching 20 orders first and then joining line items differs from joining everything and taking 20 rows, especially when each order has multiple line items. If the goal is the 20 latest orders along with all their line items, select 20 order keys deterministically first, then join to fetch details:

```sql
WITH recent_orders AS (
    SELECT order_id, created_at
    FROM orders
    WHERE customer_id = :customer_id
    ORDER BY created_at DESC, order_id DESC
    FETCH FIRST 20 ROWS ONLY
)
SELECT r.order_id, r.created_at, i.product_id, i.quantity
FROM recent_orders AS r
JOIN order_items AS i
  ON i.order_id = r.order_id
ORDER BY r.created_at DESC, r.order_id DESC, i.product_id;
```

This query limits **orders** first, then returns all line items for those 20 orders. It does not limit the final output to 20 rows. If the requirement is 20 detail rows, the limit belongs in a different place. Clarify the business entity being paginated: orders, customers, or line items.

### 8.3. OFFSET Pagination and Keyset Pagination

Pagination with a large `OFFSET` can force the engine to read and discard many rows before returning the requested page. With a deterministic sort order, keyset pagination uses the last key from the previous page to seek to the next slice:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND (created_at, order_id) < (:last_created_at, :last_order_id)
ORDER BY created_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

Tuple comparison syntax is not supported identically across all DBMSs; it can be written as an equivalent `OR` condition:

```sql
AND (
    created_at < :last_created_at
    OR (created_at = :last_created_at AND order_id < :last_order_id)
)
```

Keyset pagination typically cuts the work of skipping prior pages and stays steadier when new items are inserted at the top of the list. It requires an index aligned with the filters and sort order; the sort key must be uniquely ordered or include a tie-breaker. If underlying sort data mutates during pagination, still define the snapshot semantics expected by the application.

## 9. CTEs, Subqueries, and Automatic Optimizer Pushdown

CTEs and subqueries break queries into readable logical steps. They are not inherently materialized temporary tables. Many DBMSs can inline, merge, or transform CTEs/subqueries to push predicates and projections down to base sources.

```sql
WITH filtered_orders AS (
    SELECT order_id, customer_id, created_at, total_amount
    FROM orders
    WHERE status = 'COMPLETED'
      AND created_at >= :from_time
      AND created_at <  :to_time
)
SELECT customer_id, SUM(total_amount) AS revenue
FROM filtered_orders
GROUP BY customer_id;
```

The CTE above expresses the required order subset before grouping. However, some engines or constructs may materialize a CTE while others inline it; some provide hints or keywords controlling materialization. Materializing can help when reusing a result multiple times, yet can also cause temporary writes/reads and block pushdown. Check the execution plan on your specific DBMS.

Operators such as window functions, aggregates, DISTINCT, LIMIT, set operations, volatile functions, or security boundaries can restrict transformations. Never assume that merely wrapping a query in a CTE guarantees predicate pushdown or physical materialization.

## 10. Cases Where Equivalence Must Be Proven

Before pushing predicates, dropping columns, or reordering operators, verify the following cases:

| Scenario | Transformation Risk | Questions to Check |
|---|---|---|
| LEFT/RIGHT/FULL OUTER JOIN | Dropping unmatched rows or altering generated NULLs | Does the predicate belong in `ON` or `WHERE`? Which side must be preserved? |
| Duplicates and DISTINCT | Unintentionally multiplying or dropping rows | Is the join one-to-many or many-to-many? Which columns define a duplicate? |
| GROUP BY/HAVING | Altering input row sets or aggregate conditions | Can the filter apply before grouping without changing sums/counts? |
| Window functions | Altering partitions, rankings, or neighboring values | Does business logic apply the filter before or after the window? |
| LIMIT/TOP/OFFSET | Picking a different subset or changing pagination unit | Is ordering deterministic? Does the limit apply to the entity or joined rows? |
| NULL and NOT IN | Three-valued logic alters results | Can the subquery return NULL? Is `NOT EXISTS` more appropriate? |
| UNION/UNION ALL | Changing duplicates and row counts | Should duplicates be removed or should every occurrence be kept? |
| Non-deterministic/volatile functions | Call counts or evaluation order may change | Does the function depend on time, randomness, sequences, or state? |
| Row-level security/views | Security filters or view logic may be affected | Is the predicate applied in the proper permission and policy context? |

A safe transformation must preserve exact SQL logic, including duplicates, NULLs, and ordering when specified. If equivalence cannot be proven, keep the original query structure and look for other optimizations.

## 11. Comprehensive Example: Filtering and Projecting Before Joining

Suppose a report requires revenue by customer for the previous month, counting only paid orders. The original query joins order data with every line item before aggregating:

```sql
SELECT c.customer_id,
       c.customer_name,
       SUM(i.quantity * i.unit_price) AS revenue
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS i
  ON i.order_id = o.order_id
WHERE o.paid_at >= :month_start
  AND o.paid_at <  :next_month_start
  AND o.status = 'PAID'
GROUP BY c.customer_id, c.customer_name;
```

If the report only needs customer IDs and total revenue, you can prune columns, filter orders first, aggregate line items per customer, and join customer names afterward:

```sql
WITH paid_orders AS (
    SELECT order_id, customer_id
    FROM orders
    WHERE status = 'PAID'
      AND paid_at >= :month_start
      AND paid_at <  :next_month_start
),
revenue_by_customer AS (
    SELECT p.customer_id,
           SUM(i.quantity * i.unit_price) AS revenue
    FROM order_items AS i
    JOIN paid_orders AS p
      ON p.order_id = i.order_id
    GROUP BY p.customer_id
)
SELECT c.customer_id, c.customer_name, r.revenue
FROM revenue_by_customer AS r
JOIN customers AS c
  ON c.customer_id = r.customer_id;
```

The rewritten query retains only required columns at each step. Orders are filtered by status and date range before joining with line items. Line-item details are aggregated by customer; customer names are fetched only after reducing the result set.

Before adopting this, confirm:

1. `customer_id` is unique in `customers` and `order_id` is unique in `orders`.
2. Each `order_items` row belongs to only one order via the join key.
3. The report intends to compute revenue as `quantity * unit_price`, not from a separate total column with discount/tax rules.
4. The `PAID` filter and `paid_at` range define the exact business order set.
5. No other join in the original query intentionally alters row multiplicity.
6. Handling of orders without line items and customers without orders matches reporting requirements.

If the original query needed to return individual line items, it cannot be replaced with the aggregated version above. If customers with zero revenue must be kept, use an appropriate outer join and handle NULLs at aggregation time. Optimization must always begin from the exact result specification.

## 12. Measuring and Verifying Data Reduction

### 12.1. Reading the Execution Plan

After rewriting, compare before and after plans. Look for:

- Do filter predicates appear close to the source table scan/seek?
- Did estimated and actual rows entering joins drop?
- Are operators carrying unnecessary columns across joins, sorts, or hashes?
- Did key lookups / heap fetches or page reads decrease?
- Did join algorithms, join order, sorts, or aggregates change?
- Did temporary materialization or temp spills appear?

Do not evaluate plans solely by having fewer nodes. A plan with an extra early filter node that eliminates millions of rows downstream can be far better than a shorter plan.

### 12.2. Comparing Metrics Under Identical Conditions

| Metric | Meaning During Verification |
|---|---|
| Actual rows per operator | Confirms early row elimination and join input scale |
| Row width / estimated row size | Confirms projection shrinks row width |
| Logical reads | Measures pages accessed in the buffer pool |
| Physical reads / read-ahead | Measures storage read activity |
| CPU time | Assesses processing, comparison, and aggregation work |
| Elapsed time | Measures completion time under specific load conditions |
| Memory grant / temp spill | Inspects memory demand and temporary disk usage |
| Network bytes / result rows | Evaluates data volume returned to the application |

Run with identical data, parameters, load levels, and measurement methodology; test multiple representative parameter values. Inspect outputs to verify row counts, duplicates, NULLs, and aggregate values remain unchanged. If necessary, compare both result sets via symmetric set difference or an appropriate checksum, noting that row order can be compared only when the query specifies a deterministic `ORDER BY`.

### 12.3. Verify Beyond a Single Query

Pruning columns can make a read query faster while making a new covering index wider. Filtering early can shrink joins yet alter access order or affect other queries sharing the table. After tuning, check related workloads, write overhead, index size, cache behavior, and plans of other critical queries.

## 13. Common Mistakes

- **Using `SELECT *`:** reads and transfers unnecessary columns, potentially pulling LOBs or widening intermediate rows.
- **Filtering only at the end of the query:** lets too many rows flow through joins, sorts, or aggregates before being discarded.
- **Pushing every predicate everywhere:** outer joins, windows, aggregates, and LIMITs can change semantics if moved improperly.
- **Replacing JOIN with EXISTS without checking duplicates:** both forms are equivalent only when checking existence and output columns align.
- **Mechanically aggregating before joining:** can corrupt sums or counts when join relationships introduce multiplicity.
- **Moving outer join conditions from ON to WHERE:** can drop unmatched rows meant to be preserved.
- **Removing DISTINCT merely to cut cost:** can introduce unintended duplicates into the output.
- **Pushing LIMIT before a join:** can limit the wrong data unit and lose needed detail rows.
- **Assuming CTEs always materialize or always inline:** behavior varies by DBMS, version, and query shape.
- **Looking only at final row counts:** measure row counts and row widths at intermediate operators too.
- **Comparing single-run execution times:** cache state, concurrency, and parameters cause timing variance.
- **Optimizing without verifying results:** faster execution with wrong duplicates, NULLs, totals, or ordering is still a bug.

## 14. Practical Workflow

1. **Define business output.** Specify output columns, row grain, filter predicates, duplicate handling, NULL rules, and ordering/pagination.
2. **Inspect current query and execution plan.** Locate large scans, high-input joins, sorts/hashes, materializations, and wide columns.
3. **List columns needed at each step.** Retain columns required for output, filtering, joining, grouping, ordering, and windows; drop excess columns as early as possible.
4. **Classify filter predicates.** Distinguish single-table filters, aggregate filters, outer-join filters, and post-window/post-limit filters.
5. **Push predicates safely.** Filter near scans/seeks, use sargable ranges, leverage partition pruning, and shrink each branch before joining.
6. **Choose the right join form.** Use `EXISTS` when checking existence; consider `NOT EXISTS` for anti-joins; pre-aggregate before joining only when multiplicity preservation is proven.
7. **Respect semantic boundaries.** Verify outer joins, DISTINCT, GROUP BY, HAVING, windows, LIMIT, NULLs, volatile functions, and pagination.
8. **Re-measure.** Compare actual rows, row width, reads, CPU, elapsed time, memory, temp I/O, and returned data.
9. **Verify correctness and broader impact.** Reconcile outputs, test edge cases and representative parameters, and check related read/write workloads.

## 15. Self-Check Exercises

**Exercise 1.** A query uses `SELECT *` even though the application reads only `order_id` and `created_at`. State the benefits of selecting only those two columns and one case where another column must still be kept internally even if absent from the final output.

*Hint:* Reduces row width, I/O, network transfer, and may enable a covering index. Another column is still required if referenced in WHERE, JOIN, GROUP BY, ORDER BY, or window calculations.

**Exercise 2.** You need a list of customers with at least one paid order. Why might `EXISTS` be better suited than `JOIN` plus `DISTINCT`?

*Hint:* The goal is checking existence; `EXISTS` expresses a semi-join and avoids multiplying customer rows only to deduplicate afterward. Verify output columns and duplicate semantics.

**Exercise 3.** A LEFT JOIN query preserves all customers. What happens if you move `orders.status = 'PAID'` from `ON` to `WHERE`?

*Hint:* Customers without orders get NULL on the orders side and are eliminated by WHERE; behavior can degrade into an inner join.

**Exercise 4.** A query retrieves the 20 latest orders and needs all line items for those orders. At which step should the limit of 20 be applied?

*Hint:* Select 20 order keys in deterministic order first, then join to fetch all line items. Applying the limit after joining can return 20 detail rows rather than 20 orders.

**Exercise 5.** Pre-aggregating before a join sharply reduces row counts, yet total revenue changes. What causes should you investigate?

*Hint:* Check whether the join multiplies rows; whether the join key is unique; whether pre-aggregation missed row-level distinctions, filters from the other table, NULLs, or outer-join rules; and whether the revenue formula preserves business rules.

## 16. Key Takeaways When Optimizing

Reducing columns and row counts early shrinks the width and volume of data flowing through query operators. Projection pushdown retains only necessary columns; predicate pushdown eliminates non-qualifying rows near the data source; semi-joins, pre-join filtering, and controlled pre-aggregation can substantially cut intermediate work.

Every transformation must preserve SQL semantics—especially for outer joins, duplicates, NULLs, aggregates, window functions, and pagination. Define exact business outputs before rewriting, then read the execution plan and measure actual rows, row width, reads, CPU, memory, temp I/O, and duration. An optimization is validated only when returned data remains exact and the actual workload performs less work under comparable measurement conditions.

# Optimizing Joins and Aggregations with Large Intermediate Datasets

## 1. The Problem: Only a Few Thousand Output Rows, Yet the Query Processes Hundreds of Millions of Rows

A report might return just a few hundred customers, a few dozen product categories, or a monthly revenue summary. Yet to produce that result, the database may have to join several detail tables, generate a massive intermediate dataset, sort or hash millions of rows, and only then group and discard most of the data.

This phenomenon commonly occurs when:

- Joining tables with one-to-many or many-to-many relationships without controlling row multiplication.
- Applying filters too late, after joins have already generated huge numbers of unnecessary rows.
- Aggregating after joining multiple independent detail tables, causing metrics to multiply and intermediate data to balloon.
- The optimizer misestimates row counts due to stale statistics, skewed data, or column correlations.
- Choosing a join algorithm ill-suited to input sizes or available access paths.
- Hash aggregates, hash joins, or sorts lack sufficient memory and spill to temporary storage.

In the DATABASE_PERFORMANCE module, the goal is optimizing performance based on load measurement, execution plans, statistics, and data access mechanisms. This capstone practice focuses on reading and controlling cardinality, shrinking intermediate data, choosing join order and algorithms, pre-aggregating before joining when semantics allow, designing indexes, diagnosing memory spills, and verifying result correctness. A faster query is only valuable when its results still obey business rules.

## 2. Distinguishing Result Size from Processing Work

Three quantities must be separated:

1. **Output cardinality:** the final number of rows returned by the query.
2. **Intermediate cardinality:** the number of rows produced at operators in the middle of the execution plan, such as after a join or before an aggregate.
3. **Work volume:** the total work performed to produce those rows, including rows read, access counts, bytes, comparisons, hashes, sorts, spills, and I/O.

A query returning 500 rows can still generate 50 million rows after a join before running `GROUP BY`. In that case, a small output does not prove the query is efficient.

Beyond row count, inspect **row width**. Two million narrow rows containing only keys and a few integers can be far lighter than two million rows carrying JSON, long text, or unneeded columns. During hashing or sorting, memory depends on row count, row width, internal structures, and engine overhead.

When reading an execution plan, do not look only at the final operator. Look for where row counts spike suddenly, where estimates first diverge, and where data gets sorted, hashed, or written to temporary space.

## 3. Join Cardinality and Row Explosion

### 3.1. One-to-one, one-to-many, and many-to-many relationships

Suppose:

- One customer has many orders.
- One order has many order items.
- One order can have many payments.

Joining Customers with Orders typically produces one row per customer order. Joining OrderItems next repeats each order by its item count. Joining Payments as well repeats each order item by the order's payment count.

If an order has 8 items and 3 payments, directly joining both detail tables creates 8 × 3 = 24 rows for a single order. If a report sums revenue from OrderItems and paid amounts from Payments after that join, each value gets multiplied by the row count of the other detail table.

### 3.2. Equijoin cardinality formula

For a join on key K, output row count can be approximated by:

\[
|A \bowtie B| = \sum_{k} f_A(k) \times f_B(k)
\]

where $f_A(k)$ and $f_B(k)$ are the number of rows carrying key $k$ on each side. This formula shows that a handful of very high-frequency keys can dominate the entire output.

If the key is unique in A, each row of B matches at most one row of A. If both sides have multiple rows for the same key, the join produces the product of row counts per key. Therefore, you must know key uniqueness and multiplicity, not just the total row counts of both tables.

### 3.3. Example of row multiplication

| Table | Rows for order_id = 900 |
|---|---:|
| Orders | 1 |
| OrderItems | 8 |
| Payments | 3 |
| Result of Orders JOIN OrderItems JOIN Payments | 24 |

If each order item is worth 100,000 and each payment has a distinct amount, a naive join repeats every item three times and every payment eight times. `SUM` after the join produces wrong answers even though the SQL is valid and the execution plan runs cleanly.

### 3.4. Checking multiplicity before optimizing

Before modifying SQL, determine:

- Is the join key unique on one side or both sides?
- How many detail rows can a single entity have?
- Is there a bridge table for a many-to-many relationship?
- Can NULLs appear in the join key?
- Are there filter conditions that alter multiplicity?
- Should the desired result have one row per order, per customer, per item, or per payment?

You can run a diagnostic query:

~~~sql
SELECT order_id, COUNT(*) AS row_count
FROM order_items
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY row_count DESC;
~~~

Do the same for Payments and other detail tables. The keys with the highest row counts are usually where you should investigate skew and row explosion.

## 4. Defining Report Grain Before Writing SQL

**Grain** is the level of detail that one row in the result represents. For example:

- One row per order.
- One row per customer per month.
- One row per product per warehouse.
- One row per invoice line.

Every join and aggregate must preserve the intended grain. If the output requires one row per customer, yet the query joins multiple detail tables, you must know how much each join can multiply row counts.

Write down the grain of each source:

| Source | Example Grain | Natural/Logical Key |
|---|---|---|
| Orders | One row per order | `order_id` |
| OrderItems | One row per line item | `order_item_id`; `order_id` is not unique |
| Payments | One row per payment transaction | `payment_id`; `order_id` is not unique |
| Customers | One row per customer | `customer_id` |
| Item totals | One row per order | `order_id` |
| Payment totals | One row per order | `order_id` |

When OrderItems and Payments are aggregated separately to one row per `order_id`, both results can join Orders without cross-multiplying detail rows. Clear grain definitions also make double-counting bugs obvious.

## 5. Reading Join Order and Finding Data Explosion Points

The optimizer usually has the freedom to reorder joins to lower cost. Writing table A before table B in SQL does not guarantee the engine executes them in lexical order. When reading a plan, track:

1. Input row count of each branch.
2. Row count after each join.
3. Estimated rows vs. actual rows.
4. Which join condition has low selectivity.
5. Which filters are only applied after joins.
6. Whether any branch generates many duplicate rows prior to aggregation.

If both inputs are large and share many repeated keys, a hash join or merge join can produce a huge output even if each table is read only once. If one branch is highly selective yet the filter is applied late, the engine performs far more work than necessary.

Do not force join order immediately upon spotting a suboptimal order. Check statistics, predicates, indexes, cardinality, and plan stability first. Hints or forced join orders may help one specific workload while making other queries or growing data run worse.

## 6. Join Algorithms and When Each Fits

### 6.1. Nested loop join

A nested loop takes each row from the outer input and probes the inner input for matching rows. It fits when the outer input is small and the inner side has an efficient index/access path.

For example, fetching details for 20 `order_id`s filtered from a large Orders set can use a nested loop with an index on `OrderItems(order_id)`. However, if the outer input has 5 million rows and the inner lookup executes millions of times, random access cost can become huge.

When a nested loop is slow, check:

- Are outer actual rows larger than estimated?
- How many times does the inner operator execute (`loops`)?
- How many pages does each lookup read?
- Does the index support the exact join key and filters?
- Can the outer input be reduced before the join?

### 6.2. Hash join

A hash join typically builds a hash table from one input and probes it with the other input on the join key. It is useful for equijoins on two large sets when data is not pre-sorted and index lookups are unsuitable.

Cost depends on build-side size, row width, hash keys, memory grant, and key distribution. If estimates are wrong or the build side is too big, a hash join can split into multiple batches and spill to temporary storage.

Inspect build/probe sides, actual rows, hash batches, memory grants, temp I/O, and skew. Pruning unneeded columns, filtering early, and pre-aggregating can shrink the hash table.

### 6.3. Merge join

A merge join reads two inputs already sorted on the join key and advances through them in lockstep. It fits when data already arrives sorted from an index or when a required sort has already been performed.

If two large inputs must be sorted before a merge join, sort cost can be high. Check whether the plan contains sort operators, whether sorts spill, and whether an index can provide the needed order.

### 6.4. No single algorithm is best for every query

Nested loop, hash join, and merge join each have sweet spots. Evaluate input sizes, selectivity, data order, indexes, memory, and loop counts. A change that flips the optimizer from a hash join to a nested loop may help when the outer set is tiny, yet perform terribly when cardinality spikes.

## 7. Pushing Predicates Down Early (Predicate Pushdown)

Predicate pushdown applies filter conditions as close to the data source as possible to reduce the rows entering joins or aggregates. The optimizer can push predicates down automatically when the transformation preserves semantics and the query is written clearly enough.

For example, a report only needing Orders within a specific time range and status:

~~~sql
SELECT ...
FROM orders AS o
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE o.created_at >= :from_time
  AND o.created_at < :to_time
  AND o.status = 'COMPLETED';
~~~

An appropriate index on Orders lets the database read only matching orders before looking up OrderItems. If filter conditions sit on OrderItems, evaluate the corresponding access path.

### 7.1. Sargability

A predicate can use an index effectively when the expression preserves searchability along the index order or structure. For instance, the condition:

~~~sql
WHERE created_at >= :day_start
  AND created_at < :next_day
~~~

is generally easier to index-seek than:

~~~sql
WHERE DATE(created_at) = :day
~~~

because wrapping a column in a function can block standard index seeks unless a matching expression/function-based index exists.

Avoid implicit data type conversions between joined columns. Mismatched types can introduce conversions, block index usage, and degrade cardinality estimates.

### 7.2. Filters on outer joins

Pushing predicates across a `LEFT JOIN` must preserve semantics. Example:

~~~sql
SELECT ...
FROM orders AS o
LEFT JOIN payments AS p
  ON p.order_id = o.order_id
 AND p.payment_status = 'SETTLED';
~~~

Keeping `payment_status` in the `ON` clause allows orders without settled payments to appear with NULL payment columns. Moving that condition into `WHERE` eliminates the NULL rows and effectively turns the join into an `INNER JOIN` with respect to that condition.

Do not move predicates just to "filter early." Verify outer join behavior, NULL semantics, and the rows that must be preserved.

## 8. Pre-Aggregation: Aggregating Before Joining

### 8.1. The idea

If a report needs totals per order while detail sources contain multiple rows per order, aggregate each source down to the right grain before joining.

Instead of joining OrderItems with Payments at detail grain, produce:

- `ItemTotals`: one row per `order_id`, containing total item revenue.
- `PaymentTotals`: one row per `order_id`, containing total settled payment amount.

Then join both aggregated sets with Orders. Cardinality drops from the product of detail row counts to at most one row per order per branch.

### 8.2. When can you pre-aggregate?

Pre-aggregation fits when:

- The output aggregates at a coarser grain than the detail data.
- Join conditions and grouping keys preserve required relationships.
- Individual detail rows across multiple tables do not need to be combined simultaneously.
- Aggregations compose in the right order with exact semantics.

Be careful when:

- Filters depend on columns from another table.
- A specific row must be picked by timestamp or status.
- Using `COUNT(DISTINCT)`, median, percentiles, or non-decomposable aggregates.
- Many-to-many joins involve weighting or value allocation.
- Rows without matching child records must be preserved.

### 8.3. Composable aggregations

`SUM`, `COUNT`, `MIN`, and `MAX` can usually be computed on smaller groups and then re-aggregated if keys and filters are preserved. `AVG` requires carrying both `SUM` and `COUNT` to recompute accurately:

\[
AVG(x) = \frac{SUM(x)}{COUNT(x)}
\]

Never take an unweighted average of subgroup averages when group sizes differ. `COUNT(DISTINCT)` generally cannot be summed across partitions/groups if the same value can appear in multiple groups.

## 9. Avoiding Double Counting When Joining Multiple Detail Tables

### 9.1. Error-prone query

Suppose an order has multiple line items and multiple payments. The following query joins both detail tables directly:

~~~sql
SELECT
    o.customer_id,
    SUM(oi.quantity * oi.unit_price) AS item_revenue,
    SUM(p.amount) AS paid_amount
FROM orders AS o
JOIN order_items AS oi
  ON oi.order_id = o.order_id
LEFT JOIN payments AS p
  ON p.order_id = o.order_id
 AND p.payment_status = 'SETTLED'
WHERE o.created_at >= :from_time
  AND o.created_at < :to_time
GROUP BY o.customer_id;
~~~

If an order has 8 items and 3 settled payments, each item appears 3 times and each payment appears 8 times. Both sums are wrong. Adding `DISTINCT` inside `SUM` is not a general fix because two legitimate rows can have the same amount or line-item value.

### 9.2. Query aggregated per order

~~~sql
WITH item_totals AS
(
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price) AS item_revenue,
        COUNT(*) AS item_line_count
    FROM order_items AS oi
    GROUP BY oi.order_id
),
payment_totals AS
(
    SELECT
        p.order_id,
        SUM(p.amount) AS paid_amount,
        COUNT(*) AS settled_payment_count
    FROM payments AS p
    WHERE p.payment_status = 'SETTLED'
    GROUP BY p.order_id
)
SELECT
    o.customer_id,
    COUNT(*) AS order_count,
    SUM(COALESCE(it.item_revenue, 0)) AS item_revenue,
    SUM(COALESCE(pt.paid_amount, 0)) AS paid_amount
FROM orders AS o
LEFT JOIN item_totals AS it
  ON it.order_id = o.order_id
LEFT JOIN payment_totals AS pt
  ON pt.order_id = o.order_id
WHERE o.created_at >= :from_time
  AND o.created_at < :to_time
  AND o.status = 'COMPLETED'
GROUP BY o.customer_id;
~~~

Each CTE produces at most one row per `order_id`. If `orders` also has exactly one row per `order_id`, the `LEFT JOIN`s do not multiply order rows. `COUNT(*)` thus counts orders within the filtered scope.

This is an illustrative pattern; in practice, an optimized query might filter Orders first and only aggregate details for the matching order list, depending on the optimizer and engine. If CTEs are materialized or scan entire detail tables, inspect the plan and consider alternative rewrites.

### 9.3. Defining monetary semantics accurately

Item revenue and paid amount do not necessarily align on the same time range or status:

- Revenue may be based on order creation date, shipment date, or accounting recognition date.
- Paid amount may be based on `paid_at`, payment status, or settlement date.
- Refunds may live in a separate table or as negative payment amounts.
- An order may have partial payments, retries, reversals, or chargebacks.

If a report asks for payments collected within a date range, the `paid_at` filter must be applied inside `payment_totals`. If it asks for total payments linked to orders created in that period, filter Orders by `created_at` and aggregate Payments belonging to those orders. The two definitions yield different results.

## 10. Semi-Joins and Anti-Joins When Child Columns Are Not Needed

When you only need to check whether matching records exist, `EXISTS` usually expresses the intent better than joining details and applying `DISTINCT`:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS
(
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'COMPLETED'
);
~~~

Logically this is a semi-join: each customer appears at most once if they have at least one matching order, regardless of how many orders exist.

To find customers with no orders, use `NOT EXISTS`:

~~~sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS
(
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

`NOT EXISTS` also avoids NULL pitfalls associated with `NOT IN` when a subquery returns NULL. The optimizer can transform `EXISTS` into a semi-join or anti-join. Verify the plan, indexes, and NULL semantics.

## 11. Optimizing GROUP BY and Aggregations

### 11.1. Shrinking input before aggregating

Fewer rows entering an aggregate means less CPU, memory, and sort/hash work. Apply filters before grouping whenever semantics remain unchanged. Select only needed columns to minimize row width.

### 11.2. Hash aggregate and sort aggregate

Hash aggregate groups rows using a hash table; it fits when grouping unordered rows and memory is sufficient. Sort aggregate expects input ordered by the group key or sorts first. If group cardinality is large, a hash table can spill or a sort can write to temporary storage.

Check:

- Actual vs. estimated number of groups.
- Rows entering the aggregate.
- Row width and number of group key columns.
- Hash batches, memory grants, sort spills, or temp reads/writes.
- Whether an index provides a useful grouping order.

### 11.3. DISTINCT and COUNT DISTINCT

`DISTINCT` may require sorting or hashing to deduplicate. If it is only there to mask join row multiplication, fix the grain and joins first. `COUNT(DISTINCT)` can consume substantial memory and CPU; verify whether business logic truly requires distinctness at that grain.

### 11.4. Window functions

Window functions can avoid self-joins or extra sub-aggregates, but may require sorting by `PARTITION BY`/`ORDER BY`. Keep only needed partitions and columns; monitor sort spills and cardinality. Window functions do not collapse rows the way `GROUP BY` does.

## 12. Indexes for Joins and Aggregations

Indexes can reduce scanned rows and support join keys, filters, or data ordering. Base design on actual access paths:

- Indexing foreign keys or join keys on detail tables speeds up finding related rows.
- Composite indexes should start with filter/join columns suited to selectivity and query patterns.
- Covering indexes can reduce lookups by including output columns, though they widen the index.
- Indexes on group keys can provide order or range access in some plans.
- Partition-local and global indexes carry distinct engine-specific trade-offs.

Candidate examples to evaluate:

~~~sql
CREATE INDEX ix_orders_status_created
    ON orders (status, created_at, order_id);

CREATE INDEX ix_items_order
    ON order_items (order_id);

CREATE INDEX ix_payments_order_status
    ON payments (order_id, payment_status);
~~~

Do not apply column orders from examples mechanically. If queries filter by `tenant_id` first, `tenant_id` may belong in the index. If `payment_status` is highly selective and filtered before joining on `order_id`, a different order may be better. Measure using execution plans, logical reads, physical reads, write cost, and index size.

Indexes do not eliminate row explosion from wrong-grain joins. They may make a bad join run slightly faster, yet the output remains wrong and intermediate data stays large.

## 13. Statistics, Skew, and Cardinality Estimation

The optimizer relies on statistics to estimate row counts across filters, joins, and aggregates. Bad estimates can cause poor join orders or algorithms, granting too little or too much memory.

Common causes:

- Stale statistics after bulk loads or shifting data distributions.
- Histograms failing to capture rare or common values adequately.
- Correlated columns where the optimizer assumes independence.
- A few keys with massive frequency (data skew).
- Parameter sniffing or bind peeking optimizing plans for unrepresentative parameter values.
- Partition statistics failing to reflect global distribution or new partitions.

### 13.1. Finding where estimates first go wrong

In the actual plan, compare estimated rows and actual rows at each operator. Find the first operator with a large divergence; downstream divergences are often cascading effects.

For instance, the optimizer estimates a filter returns 100 rows when reality is 500,000 rows. A nested loop with 100 lookups might be chosen, resulting in 500,000 actual lookups. Tuning indexes without fixing estimates may fail to fix plan choice.

### 13.2. Handling skew

For skewed data, examine histograms, most common values, multi-column statistics, or extended statistics depending on the engine. Query specialization for ultra-hot values can be used when a single shared plan fails, provided plan cache and correctness are managed.

Do not refresh statistics across the entire database reflexively. Update the specific objects/columns involved, verify sampling, and weigh analyze cost on large tables.

## 14. Memory Grants and Temporary Storage Spills

Joins and aggregates on large datasets require memory:

- Hash joins need a hash table for the build side.
- Hash aggregates need a grouping table.
- Sorts need memory buffers for sorting.
- Other operators need memory grants or workspaces.

If allocated memory is insufficient, the engine spills data to tempdb, temporary tablespaces, or temp files. Spills increase I/O, latency, and contention with other workloads.

### 14.1. Indicators

- PostgreSQL: hash batches greater than 1, temp blocks read/written, or sort/hash disk logs.
- SQL Server: spill warnings in the execution plan, insufficient memory grants, rising tempdb I/O.
- MySQL: on-disk temporary tables, sort merge passes, or rising temp table usage.
- Oracle: workareas executing in TEMP instead of optimal memory; monitor workarea and temp usage.

Metric names and displays vary across versions. Use actual plans and engine-appropriate monitoring tools.

### 14.2. How to reduce spills

1. Reduce cardinality before hashing/sorting via predicate pushdown.
2. Narrow row width by dropping unneeded columns.
3. Pre-aggregate when semantically valid.
4. Improve statistics for more accurate memory estimates.
5. Shrink group counts or build-side size.
6. Tune memory grants/`work_mem` within concurrency limits, rather than increasing them unboundedly.
7. Offload heavy reports to dedicated workload pools or replicas if architecture allows.

Giving more memory to one query can starve many concurrent queries. Evaluate total concurrency and system-wide p95/p99.

## 15. Partitioning and Partition Pruning

Partitioning splits a large table by range, list, or hash. When queries filter on the partition key, partition pruning can skip irrelevant partitions, reducing scans and intermediate data.

For example, an Orders table partitioned by `created_at` may only read partitions for a specific window. However:

- Predicates must allow the engine to deduce which partitions are needed.
- Joins between partitioned tables require compatible partition keys and distributions.
- Partitioning does not automatically reduce row explosion if join multiplicity remains high.
- Too many partitions can increase metadata and planning overhead.
- Per-partition and global statistics must be managed properly.

If two tables are partitioned compatibly by key/time, some DBMSs can perform partition-wise joins. Inspect the plan rather than assuming partitioning always accelerates joins.

## 16. CTEs, Derived Tables, and Materialization

CTEs and derived tables clarify step-by-step filtering and aggregation logic. However, they are not always physical temporary tables. The optimizer may inline, merge, or materialize them depending on engine and version.

Use a CTE to clarify grain:

~~~sql
WITH monthly_orders AS
(
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    WHERE created_at >= :month_start
      AND created_at < :next_month
    GROUP BY customer_id
)
SELECT c.customer_id, c.customer_name, m.order_count
FROM customers AS c
JOIN monthly_orders AS m
  ON m.customer_id = c.customer_id;
~~~

If an intermediate result is referenced multiple times, materialization can avoid recomputation; however, it also reads/writes temp space and can block predicate pushdown. If separate statistics are needed for a large intermediate set, a temporary table with indexes/statistics may be better. Decide based on plans and workloads.

Do not use CTEs assuming the database executes steps sequentially in the order written. SQL is declarative; the optimizer is free to transform queries whenever semantics permit.

## 17. End-to-End Practice: Customer Revenue and Payment Report

### 17.1. Data model

Assume the following tables:

| Table | Grain | Relationships |
|---|---|---|
| `customers` | One row per customer | `customer_id` is key |
| `orders` | One row per order | `customer_id` references `customers` |
| `order_items` | One row per item in an order | `order_id` repeats |
| `payments` | One row per payment | `order_id` repeats |

Requirement: for completed orders created within a time window, compute order count, item revenue, and settled payment amount per customer.

### 17.2. Defining business rules

Before writing SQL, agree on:

- Include only orders with status `COMPLETED`.
- The time range applies to `orders.created_at`.
- Item revenue is `SUM(quantity × unit_price)` across all items belonging to the selected orders.
- Paid amount is the sum of `SETTLED` payments for those orders, regardless of `paid_at` date.
- Orders without items or payments are retained with 0 for the corresponding total.
- Each order is counted only once.

If paid amount is required by payment date, add a `paid_at` filter inside the `payment_totals` branch. That is a semantically different report.

### 17.3. Error-prone and resource-heavy version

~~~sql
SELECT
    o.customer_id,
    COUNT(DISTINCT o.order_id) AS order_count,
    SUM(oi.quantity * oi.unit_price) AS item_revenue,
    SUM(p.amount) AS paid_amount
FROM orders AS o
JOIN order_items AS oi
  ON oi.order_id = o.order_id
LEFT JOIN payments AS p
  ON p.order_id = o.order_id
 AND p.payment_status = 'SETTLED'
WHERE o.created_at >= :from_time
  AND o.created_at < :to_time
  AND o.status = 'COMPLETED'
GROUP BY o.customer_id;
~~~

`COUNT(DISTINCT)` may make `order_count` right, yet both `SUM`s are still multiplied whenever an order has multiple items and multiple payments. `DISTINCT` cannot fix monetary sums in general. The database also builds a large joined detail set before aggregating.

### 17.4. Aggregating each branch separately

~~~sql
WITH selected_orders AS
(
    SELECT order_id, customer_id
    FROM orders
    WHERE created_at >= :from_time
      AND created_at < :to_time
      AND status = 'COMPLETED'
),
item_totals AS
(
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price) AS item_revenue
    FROM order_items AS oi
    JOIN selected_orders AS so
      ON so.order_id = oi.order_id
    GROUP BY oi.order_id
),
payment_totals AS
(
    SELECT
        p.order_id,
        SUM(p.amount) AS paid_amount
    FROM payments AS p
    JOIN selected_orders AS so
      ON so.order_id = p.order_id
    WHERE p.payment_status = 'SETTLED'
    GROUP BY p.order_id
)
SELECT
    so.customer_id,
    COUNT(*) AS order_count,
    SUM(COALESCE(it.item_revenue, 0)) AS item_revenue,
    SUM(COALESCE(pt.paid_amount, 0)) AS paid_amount
FROM selected_orders AS so
LEFT JOIN item_totals AS it
  ON it.order_id = so.order_id
LEFT JOIN payment_totals AS pt
  ON pt.order_id = so.order_id
GROUP BY so.customer_id;
~~~

Both detail branches are scoped to `selected_orders` and aggregated down to one row per order before joining together. Because `selected_orders` has one row per order, the final result is not multiplied by item or payment counts.

The optimizer may inline CTEs and choose an execution strategy different from the textual layout. What matters is verifying that the actual plan shrinks row counts across joins and aggregates, not necessarily seeing a separate materialize operator.

### 17.5. Verifying correctness via reconciliation

Pick a few representative orders:

- An order with one item and one payment.
- An order with multiple items and one payment.
- An order with one item and multiple payments.
- An order with multiple items and multiple payments.
- An order with no settled payments.
- An order with no items due to anomalous data or allowed business rules.

Compute item and payment totals per order using standalone queries, then reconcile against the report. Check global totals and per-customer totals against authoritative sources.

### 17.6. Scaling further

If `selected_orders` is tiny, nested loops with indexes on `order_items(order_id)` and `payments(order_id, payment_status)` can be efficient. If the selected range is large, hash joins with pre-aggregation may be better. If Orders is partitioned by `created_at`, time filters can prune partitions.

If the report runs frequently over fixed windows, consider summary tables or materialized views updated under control. Define freshness, refresh cost, late-arriving data handling, and reconciliation against source tables.

## 18. Reading Actual Execution Plans in Sequence

### 18.1. Start at the first diverging operator

Read from the leaf/source operators upward:

1. Compare estimated rows with actual rows at each source.
2. Check whether filters reduce rows as expected.
3. Check whether the first join generates unexpectedly large row counts.
4. Check inner loop counts in nested loops.
5. Check hash build sides, hash batches, and spills.
6. Check whether sorts/aggregates spill or process more rows than necessary.
7. Check final row count and row width.

The first divergence is usually where to hunt for root causes: statistics, skew, predicates, or column correlation. Later operators may merely amplify that initial error.

### 18.2. PostgreSQL

Use `EXPLAIN` to view estimated plans and `EXPLAIN ANALYZE` to execute the query and measure actual rows, loops, and timings. Example:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, VERBOSE)
SELECT ...;
~~~

`EXPLAIN ANALYZE` actually runs the statement. Use it only on safe read queries or test environments; for DML, understand the impact and note that transaction rollback does not reverse all external side effects. Inspect shared/local/temp blocks, rows, loops, hash batches, and sort methods.

### 18.3. SQL Server

Use Actual Execution Plan with `SET STATISTICS IO ON` and `SET STATISTICS TIME ON` to inspect actual rows, logical reads, CPU, and elapsed time. Check memory grants, spill warnings, hash/sort operators, parallelism, and parameter sensitivity. Query Store helps compare plans and runtime statistics over time.

### 18.4. MySQL

`EXPLAIN ANALYZE` in supported versions provides actual timings/rows for the iterator tree and executes the query. Combine with `EXPLAIN FORMAT=JSON`, Performance Schema, and session status to inspect rows examined, temporary tables, sort merge passes, and handler activity. Verify version support before using specific syntax.

### 18.5. Oracle

Use `DBMS_XPLAN.DISPLAY_CURSOR` with appropriate runtime statistics such as `ALLSTATS LAST` when row source statistics are collected. Inspect `E-Rows` vs. `A-Rows`, `Starts`, `Buffers`, `TempSpc`, join methods, and workareas. Check SQL Monitor for long-running statements if features and privileges allow.

## 19. Benchmarking Before and After Optimization

Do not compare two runs under different conditions and conclude the new query is better. Keep identical:

- Dataset and data distribution.
- Time range, tenant, or filter parameters.
- Cache state, or clearly separate cold-cache/warm-cache runs.
- Concurrent client count and request mix.
- Database version, configuration, and statistics.
- Background load and replica/storage state.

Record:

| Metric | Purpose |
|---|---|
| Elapsed time p50/p95/p99 | Response time |
| CPU time | Processing cost |
| Logical reads | Pages accessed through buffer/cache |
| Physical reads | Reads from storage |
| Rows examined/actual rows | Data volume processed |
| Intermediate rows | Data size across joins/aggregates |
| Temp read/write and spills | Temporary storage pressure |
| Memory grant/`work_mem` usage | Memory for hashes/sorts |
| Throughput | Reports or requests completed |
| Concurrency impact | Impact on other workloads |

Run multiple times and compare percentiles, not just a single best run. A query with lower single-run time that raises memory pressure and slows down other queries may not be a net win.

## 20. Verifying Result Correctness

Optimizing joins and aggregates always carries a risk of changing semantics. Before releasing:

1. Confirm the grain of the output and each source.
2. Compare row counts per grouping key.
3. Reconcile `SUM`/`COUNT`/`MIN`/`MAX` against a reference query on a small dataset.
4. Check orders with no detail rows and orders with many detail rows.
5. Check NULLs, duplicate keys, missing data, and negative values.
6. Check outer joins and `ON`/`WHERE` predicates.
7. Check `DISTINCT`, `COUNT DISTINCT`, and `AVG` division.
8. Check timezones, interval boundaries, and late-arriving data.
9. Check concurrent inserts/updates if the report runs over changing data.
10. Specify isolation/snapshot levels so reconciliation compares the exact same dataset.

Use `EXCEPT`/`MINUS` or a full outer join between two outputs to pinpoint groups with differing values. For large datasets, compare by partition or key range to avoid running an overly heavy reconciliation pass.

## 21. Symptoms and Quick Diagnostic Directions

| Symptom | Likely Cause | Diagnostic Direction |
|---|---|---|
| Join output far exceeds inputs | Many-to-many, duplicate keys, or missing join condition | Check grain, multiplicity, and join predicates |
| Aggregate takes millions of rows, returns a few hundred groups | Late filtering or aggregating after detail join | Predicate pushdown, pre-aggregation, semi-join |
| Nested loop has huge loop count | Large outer cardinality or bad estimate | Actual rows, inner index lookup, and statistics |
| Hash join uses many batches | Large build side or insufficient memory | Row width, filters, pre-aggregate, memory grants |
| Sort/aggregate spills | Large sort/hash, bad estimate, or high concurrency | Temp I/O, group count, statistics, memory |
| Estimate wrong early in plan | Statistics, skew, correlation, or parameter sensitivity | Histograms, extended stats, per-parameter plans |
| High CPU with low I/O | Heavy hash/sort/aggregate or join work | Operator costs, rows, loops, and parallelism |
| `SUM` output inflated | Join fanout across multiple detail tables | Reconcile grain, aggregate each branch separately |
| Fast on small data, slow on production | Skew, cardinality, cache, or memory spill | Representative data and actual plan |

## 22. Common Optimization Mistakes

- **Looking only at final row count:** ignoring intermediate cardinality and row width.
- **Joining multiple detail tables before `GROUP BY`:** causes fanout and double counting.
- **Using `DISTINCT` to hide join bugs:** wastes sort/hash work and can drop legitimate rows.
- **Forcing join order prematurely:** strips the optimizer's ability to adapt to real data.
- **Indexing every join column:** increases write overhead, storage, and maintenance.
- **Optimizing nested loops solely by adding indexes:** the outer input may still be too large.
- **Increasing memory unboundedly to stop spills:** causes memory pressure under concurrency.
- **Using CTEs assuming they always materialize:** behavior depends on optimizer and version.
- **Pushing predicates across `LEFT JOIN` without checking NULLs:** accidentally turns outer joins into inner joins.
- **Averaging subgroup `AVG`s:** yields wrong results when group sizes differ.
- **Summing per-group `COUNT DISTINCT`s:** wrong if the same value appears in multiple groups.
- **Ignoring late-arriving data or refunds:** technically optimized, yet violates report definitions.
- **Comparing benchmarks with different caches or background load:** yields unreliable conclusions.
- **Testing speed only:** failing to reconcile totals and row counts for accuracy.

## 23. Capstone Workflow from Requirement to Verification

1. **Write the data contract:** grain, filters, time windows, NULLs, duplicates, and metric definitions.
2. **Map the relationship diagram:** cardinality, unique keys, foreign keys, and one-to-many/many-to-many links.
3. **Run the baseline:** actual plan, runtime, reads, CPU, memory, temp usage, and business results.
4. **Find row explosion:** identify the join/aggregate with the largest intermediate row count.
5. **Find estimate divergence:** locate the first operator where estimated and actual cardinality diverge.
6. **Choose transformations:** filter early, pre-aggregate, semi/anti-joins, fix join predicates, or split queries.
7. **Evaluate indexes:** join keys, filter keys, covering options, and write overhead.
8. **Evaluate memory/parallelism:** hash/sort spills, grants, temp space, and concurrency.
9. **Write the optimized version:** keep grain explicit using CTEs/derived tables or appropriate staging.
10. **Reconcile results:** compare groups, totals, row counts, and edge cases against a reference source.
11. **Benchmark under identical conditions:** multiple runs, representative load, p95/p99, and throughput.
12. **Controlled rollout:** canary, monitor plan regressions, and keep SQL rollback ready.
13. **Document evidence:** query version, plans, parameters, metrics, and business rules.

## 24. Self-Check Exercises

**Exercise 1.** An order has 6 items and 4 payments. Directly joining both detail tables on `order_id` creates at most how many rows for that order? How can both `SUM`s after the join go wrong?

*Hint:* It can create 24 rows. Item totals are multiplied 4 times and payment totals are multiplied 6 times.

**Exercise 2.** A report only needs customers who have at least one completed order. Should you use `JOIN` plus `DISTINCT` or `EXISTS`? Why?

*Hint:* `EXISTS` expresses a semi-join, does not multiply customers by order count, and avoids needing `DISTINCT` to deduplicate.

**Exercise 3.** Why can `COUNT(DISTINCT order_id)` be right while `SUM(item_amount)` is still wrong?

*Hint:* `DISTINCT` only fixes counting orders; amount values remain duplicated by the payment or item count of the other detail table.

**Exercise 4.** An actual plan shows a nested loop with 800,000 outer actual rows and 800,000 inner index lookups. What do you investigate?

*Hint:* Check outer estimates, filters that can be pushed down early, index lookup cost, pre-aggregation, or a better-suited hash/merge join.

**Exercise 5.** A hash join spills to temp. Name four ways to relieve pressure.

*Hint:* Filter early, shrink row width, pre-aggregate, fix statistics, shrink the build side, or tune memory within concurrency limits.

**Exercise 6.** When can each branch be aggregated before joining?

*Hint:* When each branch can be grouped to the same join grain and filters/relationships do not require preserving individual detail rows. NULLs, outer joins, and aggregation semantics must be preserved.

**Exercise 7.** Why can subgroup `AVG`s not always be simply averaged to get the global `AVG`?

*Hint:* Groups have different row counts. You must sum `SUM` and `COUNT` separately and divide total `SUM` by total `COUNT`.

**Exercise 8.** An aggregating CTE looks like it shrinks data, yet the actual plan still scans the entire detail table. What do you check?

*Hint:* Whether the CTE was inlined, whether predicate pushdown worked, whether joining on selected keys uses an index, statistics, and whether the plan chose a scan legitimately based on range size.

## 25. Key Takeaways for Optimization

Join and aggregate performance depends on grain, multiplicity, cardinality, row width, access paths, statistics, memory, and concurrency. A tiny output can still arise from a massive intermediate dataset. Joining multiple independent detail tables multiplies rows and corrupts sums; aggregate each branch to the right grain or use `EXISTS` when only existence checks are required.

Read actual execution plans from data sources upward, locate where row counts spike and the first operator with misestimates. Choose nested loop, hash join, or merge join according to input sizes and characteristics. Push filters down early when semantics allow, use targeted indexes, control spills, and evaluate partitioning/materialization with measurements.

Every change must be reconciled for row counts and business values, then benchmarked on representative data and load. The ultimate objective is reducing work volume and latency while preserving exact grain, aggregations, NULL semantics, and business rules.

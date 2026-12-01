# Multi-table joins: shrinking intermediate datasets and verifying results

A query joining multiple tables can generate far more intermediate data than the final row count it needs to return. When tables have one-to-many or many-to-many relationships, each row on one side can match many rows on the other. Joining multiple large datasets before filtering or aggregating can force the DBMS to process, buffer, sort, and pass excessive rows through many operators.

In the **Joins** chapter of the **DATABASE_PERFORMANCE** module, this lesson teaches how to read table relationships, control intermediate row counts, and verify results when tuning multi-join queries. The module builds a database performance optimization methodology based on load measurements, execution plans, statistics, and data access mechanisms. Therefore, the goal is reducing work done by the DBMS while preserving the semantics, row counts, and output values required by business logic.

## 1. Why do multi-table joins easily incur high cost?

Suppose a sales system has these tables:

- customers: one row per customer.
- orders: multiple orders can belong to one customer.
- order_items: each order can have multiple line items.
- payments: an order can have multiple payments or refunds.
- products: one product can appear in many order line items.

A report wants to display customer, order, total item value, and total paid amount. Joining orders directly with order_items and payments means an order with 5 line items and 3 payment transactions can produce 15 intermediate rows. Item totals and payment totals can then get multiplied if SUM is computed after the join.

This is fan-out: row counts grow when a parent row matches many child rows, or when multiple one-to-many relationships are combined. Fan-out is not always a bug; a detail query may need all combinations. However, if the final output only needs one row per order, generating detailed combinations only to roll them back up is usually wasted work and risks corrupting aggregations.

Costs can arise in multiple places:

- Reading more rows and data pages than needed.
- Creating large intermediate result sets in memory.
- Hash joins or sorts consuming excessive memory and even spilling to temporary storage.
- High lookup loop counts in nested loops.
- Passing large row volumes between operators.
- Higher CPU for filtering, joining, deduplicating, and aggregating.
- Higher I/O when intermediate sets exceed memory or data is not cached.

To optimize, first understand the desired output and the cardinality of each relationship, then decide how to filter, join, and aggregate.

## 2. Start from semantics and data relationships

Before changing JOIN order or rewriting SQL, describe the relationships between tables:

| Relationship | Typical multiplicity | Meaning |
|---|---|---|
| customers → orders | One-to-many | One customer can have many orders |
| orders → order_items | One-to-many | One order has many line items |
| orders → payments | One-to-many | One order can have multiple payments |
| products → order_items | One-to-many | One product can appear in many orders |
| orders ↔ products | Many-to-many via order_items | An order has many products and a product appears in many orders |

Multiplicity must rely on actual keys and data constraints. If order_items.order_id references orders.order_id, an order_items row belongs to one order, while one order can have many line items. If payments allows multiple payment attempts, the orders–payments relationship is also one-to-many.

Clarify:

- Each table's primary key.
- Foreign keys and join columns.
- Whether a UNIQUE constraint enforces one-to-one.
- Whether a relationship can lack child rows.
- Whether the query needs one row per entity or all detail rows.
- Whether unmatched rows must be preserved.

These questions determine whether to use INNER JOIN, LEFT JOIN, EXISTS, aggregation, or another pattern. Picking the wrong join type can make a query faster while returning the wrong row set.

## 3. Cardinality: row counts at each join step

Cardinality is the number of rows produced or expected at a plan step. The optimizer needs cardinality estimates to select join order, join algorithms, and data access paths.

For an equi-join, output row count depends on both inputs' row counts and join-key value distribution. You cannot simply multiply table A's rows by table B's rows and treat that as the result; actual matches depend on keys, duplication, and filter predicates.

For example:

| Dataset | Row count |
|---|---:|
| customers after region filter | 20,000 |
| orders for those customers | 180,000 |
| order_items for those orders | 720,000 |
| payments for those orders | 210,000 |

If the query needs a detailed list of every line item, 720,000 order_items rows may be a reasonable intermediate result. Yet if a report only needs total amount per order, carrying all 720,000 rows to the end before GROUP BY may be unnecessary.

Read row counts at every operator in EXPLAIN. With tools supporting runtime metrics, compare estimated rows against actual rows. Large discrepancies in early steps can cause downstream joins to be misestimated and receive poor plans.

### 3.1. How do estimation errors propagate?

Suppose the optimizer predicts 2 orders per customer, whereas one large customer actually has 20,000 orders. When joining next with order_items, actual row counts can surge far beyond expectations. A nested loop plan chosen for a small set can become very costly when actual inputs are large.

Causes of discrepancies can include:

- Stale statistics or unrepresentative sampling.
- Skewed join-key distributions.
- Correlated filter columns.
- Large size differences across certain customers or tenants.
- Filter predicates and join keys inadequately captured in statistics.
- Query parameters varying across executions.

If actual rows are many times larger than estimated rows, inspect statistics, key distributions, parameters, and the earliest node where the discrepancy appears. Do not inspect only the final operator, as the root cause may begin at an earlier filter or join.

## 4. Filter early to shrink join inputs

Predicate pushdown moves filter predicates as close to source tables as possible to eliminate unneeded rows before they travel through downstream joins.

For example, a report needing only completed orders within a time window:

~~~sql
SELECT
    c.customer_id,
    c.customer_name,
    o.order_id,
    o.created_at
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = :region
  AND o.status = 'COMPLETED'
  AND o.created_at >= :start_time
  AND o.created_at < :end_time;
~~~

The predicates on customers and orders can be applied while reading each table prior to joining, provided the optimizer proves the transformation preserves semantics. Thus, only customers in the target region and qualifying orders enter the join.

There is no need to rewrite the query into subqueries solely to force early filtering. Many DBMSs push predicates across eligible joins automatically. What matters is clear predicates, compatible data types, and a plan showing filters applied in effective positions.

### 4.1. Put the condition in ON or WHERE?

With INNER JOIN, placing a predicate in ON or WHERE can usually be transformed equivalently. With OUTER JOIN, predicate placement can alter results.

For example, keeping all customers while matching only completed orders:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'COMPLETED';
~~~

If the status predicate is moved down to WHERE:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'COMPLETED';
~~~

Customer rows without matching orders will have NULL order columns and get dropped by WHERE. The result then behaves like an INNER JOIN for that predicate, no longer retaining all customers.

Therefore, never push predicates across an OUTER JOIN solely to shrink rows without checking unmatched-row semantics.

## 5. Choosing join order based on datasets and filters

When a query joins multiple tables, the optimizer can evaluate many combination orders. With INNER JOINs, many orders are result-equivalent, so the DBMS is usually free to reorder them to minimize intermediate cardinality and cost.

A commonly useful principle is starting from a heavily filtered dataset if doing so dramatically reduces input rows. However, there is no universal rule to always start with the smallest table. Access costs, indexes, key distribution, required sort order, and join algorithms all matter.

For example, a query finding orders for customers in a region:

~~~sql
SELECT o.order_id, o.created_at, c.customer_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE c.region = :region
  AND o.created_at >= :start_time
  AND o.created_at < :end_time;
~~~

If region selects only 1% of customers and each customer has few orders in that window, starting from filtered customers and looking up orders can be efficient. If the time window selects very few orders system-wide, starting from orders by time and joining customers may be better.

Check:

- Row counts after each filter.
- Row counts after each join.
- Operator loop counts.
- Index lookup capability on each side.
- Memory and I/O of the join algorithm.
- Partition pruning or ordered-read opportunities.

Never infer execution order from table order written in FROM. Only the execution plan shows which order the DBMS chose.

## 6. Understanding join algorithms

### 6.1. Nested loop join

Nested loop typically takes each row from the outer input and searches for matching rows in the inner input. When the outer input is small and the inner side has an index on the join key, this can be very efficient.

For example, filtering down to 100 customers and looking up orders by customer_id via an index may take only a small number of lookups.

Yet if the outer input has millions of rows and each iteration scans significant inner data, cost can rise sharply. When reading a plan, inspect loop counts, rows per loop, and total accesses.

### 6.2. Hash join

Hash join typically builds a hash table from one input and probes it with rows from the other input. It fits many equi-joins when both datasets are substantial and lack pre-existing compatible ordering.

Hash join needs memory. If the build dataset exceeds the memory budget, the DBMS may partition or spill intermediate data to temporary storage. A query can be fast under low load yet slow when many concurrent hash joins compete for memory.

### 6.3. Merge join

Merge join combines two inputs already sorted by the join key. If data already has ordering from an index or an earlier operator, merge join can avoid some sorting costs. Without pre-existing order, sorting both sides can add CPU, memory, and I/O.

### 6.4. No single join algorithm is best for every query

Nested loop, hash join, and merge join fit different conditions. Do not conclude hash join is always faster than nested loop or merge join is always cheapest. Compare cardinality, loop counts, sort cost, memory, spills, and I/O in actual plans.

## 7. Reducing fan-out when joining multiple one-to-many relationships

One of the most common reasons intermediate row counts surge is joining multiple one-to-many child tables in the same query.

Suppose each order has:

- 4 order_items rows.
- 2 payments records.
- 3 shipment_events records.

Joining all three child tables directly to orders can yield 4 × 2 × 3 = 24 rows per order, even when the business output only needs one summary row per order.

Example prone to inflating sums:

~~~sql
SELECT
    o.order_id,
    SUM(oi.quantity * oi.unit_price) AS item_total,
    SUM(p.amount) AS paid_total
FROM orders AS o
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
LEFT JOIN payments AS p
  ON p.order_id = o.order_id
GROUP BY o.order_id;
~~~

If an order has 4 line items and 2 payments, the joins produce 8 rows. Each line item repeats twice and each payment repeats four times. Both item_total and paid_total get multiplied.

Do not patch this bug mechanically with SUM(DISTINCT amount) or SELECT DISTINCT. Two distinct payments can have the exact same amount; DISTINCT would drop a valid payment. Fix the aggregation structure so each relationship is aggregated at its proper data grain.

## 8. Aggregating before joining (pre-aggregation)

If the final result needs one row per order, aggregate each child table to the order level before joining them together.

For example:

~~~sql
WITH item_totals AS (
    SELECT
        order_id,
        SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT
        order_id,
        SUM(amount) AS paid_total
    FROM payments
    WHERE status = 'SETTLED'
    GROUP BY order_id
)
SELECT
    o.order_id,
    COALESCE(i.item_total, 0) AS item_total,
    COALESCE(p.paid_total, 0) AS paid_total
FROM orders AS o
LEFT JOIN item_totals AS i
  ON i.order_id = o.order_id
LEFT JOIN payment_totals AS p
  ON p.order_id = o.order_id
WHERE o.created_at >= :start_time
  AND o.created_at < :end_time;
~~~

Here, item_totals has at most one row per order_id; payment_totals also has at most one row per order_id. When joined with orders, the two child relationships no longer cross-multiply row counts.

Consider filtering efficiency before aggregating. If reporting only on a subset of orders in a time range, filter the target order set first and aggregate only child rows belonging to those orders. Exact phrasing depends on the DBMS and optimizer; you can use a CTE, derived table, subquery, or join with a filtered key set.

Pre-aggregation does not always reduce cost. If all detail rows are required in the final output, pre-aggregating loses information. If only a tiny fraction of the parent table is selected, aggregating the entire child table before joining can read unneeded data. Compare input row counts and execution plans.

### 8.1. Preserving grain

Grain is the level of detail represented by each row. For example:

- orders: one row per order.
- order_items: one row per line item.
- payments: one row per payment transaction.
- item_totals: one row per order after aggregating line items.
- payment_totals: one row per order after aggregating payments.

Before joining, state the grain of each dataset. Two datasets can be joined without unexpected row multiplication only if join keys and uniqueness match that grain.

If a table is expected to have one row per order yet actual data contains multiple rows, inspect constraints, duplicate records, and aggregation logic. Never rely on business assumptions without confirming via keys and data.

## 9. Using EXISTS or semi-joins when only checking existence

If a query only needs to know whether a customer has orders, joining customers directly with orders can return multiple rows per customer. When the output only needs each customer once, EXISTS expresses intent more clearly:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'COMPLETED'
);
~~~

EXISTS only checks whether at least one qualifying row exists. The optimizer can execute it via a semi-join or equivalent operator and stop searching once a match is found.

If you need customers without orders, use NOT EXISTS:

~~~sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
~~~

Do not replace EXISTS with JOIN plus SELECT DISTINCT merely to strip duplicates when the true intent is an existence check. EXISTS expresses semantics directly and avoids generating unnecessary child rows.

Be careful when replacing NOT IN with NOT EXISTS (or vice versa). If the subquery contains NULLs, NOT IN can behave differently under three-valued logic from a non-existence check. Check nullability and intended semantics.

## 10. Reducing intermediate row count and row width

Row count is not the only factor. The wider each intermediate row is, the more memory and bandwidth it consumes across operators.

Ways to reduce work:

- Select only needed columns instead of fetching all columns.
- Push filter predicates close to source tables when valid.
- Eliminate unnecessary joins when constraints and semantics prove they can be dropped.
- Aggregate early when the final output needs an aggregated grain.
- Use EXISTS when only existence checks are needed.
- Avoid creating duplicate intermediate copies from one-to-many relationships.
- Avoid unnecessary sorts or DISTINCTs.

For example, if only customer_id and order_id are needed, avoid carrying large JSON columns, long notes, or binary payloads through multiple JOIN steps only to discard them later. Projection pruning may happen automatically in the optimizer, yet clear SQL still makes actual data needs obvious.

Never drop columns or joins if they affect results, filter predicates, ordering, or uniqueness. Every change must be confirmed with equivalence checks.

## 11. Indexes supporting multi-table joins

Indexes can speed up inner lookups in nested loops, filter tables before joining, or supply order for merge joins. Yet not every join needs indexes on both sides.

Questions to verify:

- Do join-key columns have appropriate indexes or constraints?
- Which tables have filter predicates applied before joining?
- Does the inner side of a nested loop need repeated key lookups?
- Is a table small enough that a sequential scan is cheaper?
- Can a hash join scan both inputs efficiently?
- Does the column order of a composite index align with filters and joins?
- Do statistics accurately capture row counts and key distributions?

For example, if a query filters orders by tenant_id and status and then joins customers on customer_id, an index on orders may be worth evaluating based on query patterns. The customers table typically has a unique index on customer_id if it is the primary key.

An index on a child table can help verify or fetch related rows. However, if a query needs most of the child table's rows, a sequential scan and hash join can be cheaper than many lookups.

Never create an index solely because a column appears in ON. Inspect plans, actual row counts, and read/write workloads.

## 12. OUTER JOIN and preserving unmatched rows

LEFT JOIN keeps all rows on the left side, even when no row matches on the right. Right-side columns receive NULL for unmatched rows. RIGHT JOIN and FULL OUTER JOIN follow analogous rules for their preserved sides.

When tuning, verify:

- Must parent rows without child rows be kept?
- Does a predicate on the right table belong in ON or WHERE?
- Does any condition accidentally drop NULL-extended rows?
- Can an outer join be reduced to an inner join given constraints and predicates?
- Does pre-filtering the child table still preserve unmatched parent rows?

For example, to get all customers and their completed order counts, aggregate orders first and then LEFT JOIN the aggregated result:

~~~sql
WITH completed_order_counts AS (
    SELECT customer_id, COUNT(*) AS order_count
    FROM orders
    WHERE status = 'COMPLETED'
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    COALESCE(x.order_count, 0) AS order_count
FROM customers AS c
LEFT JOIN completed_order_counts AS x
  ON x.customer_id = c.customer_id;
~~~

This keeps customers without completed orders and avoids joining individual orders into the final result. If customers also need filtering, place those conditions properly and verify output row counts.

## 13. DISTINCT and GROUP BY are not cures for fan-out

DISTINCT eliminates duplicate rows across the entire selected column list. GROUP BY collapses rows by grouping keys. Both serve specific purposes and should not be tacked on merely to hide row multiplication caused by joining at the wrong grain.

For instance, if an order has multiple payments and multiple line items, DISTINCT might strip identical-looking rows without restoring accurate monetary totals. If two payments share the same amount, SUM(DISTINCT amount) can drop a legitimate payment.

Whenever you find yourself adding DISTINCT after a chain of JOINs to get the "right row count," check:

- Which one-to-many relationship is causing fan-out?
- Are all detail rows actually needed?
- Can EXISTS be used if only an existence check is needed?
- Should each child table be pre-aggregated before joining?
- Is the join key missing a component?
- Does data violate the uniqueness assumed by the query?

If DISTINCT is a genuine business requirement, keep it. Still, understand its sort/hash deduplication cost and make sure it expresses the exact required output.

## 14. Reading multi-table join execution plans

EXPLAIN or equivalent tools reveal the join order and operators chosen by the DBMS. When reading a plan, focus on:

1. Input row counts of each table after filtering.
2. Estimated rows vs. actual rows at every join.
3. Join algorithm: nested loop, hash join, merge join, or variants.
4. Nested loop iteration counts and rows processed per iteration.
5. Hash table sizes, sorts, and spills to temporary storage.
6. Where join conditions and filter predicates are applied.
7. Indexes and scan types used.
8. Final row count compared to intermediate row counts.
9. Runtime, CPU, I/O, and wait events when provided by tools.

General command example:

~~~sql
EXPLAIN
SELECT
    c.customer_id,
    o.order_id,
    oi.product_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
JOIN order_items AS oi
  ON oi.order_id = o.order_id
WHERE c.region = 'NORTH'
  AND o.status = 'COMPLETED';
~~~

Some DBMSs support EXPLAIN ANALYZE or actual runtime execution modes. Read documentation before running because analysis modes may execute the statement. For INSERT, UPDATE, or DELETE, assess data-modification impact and use a safe environment or transaction wrapper.

Do not look solely at total cost. Cost is usually a relative internal unit; look for where cardinality first diverges, operators reading excessive data, abnormal loop counts, or disk spills.

## 15. Verifying results after rewriting queries

Optimizing multi-table joins must prove two things: unchanged results and better real-workload performance.

### 15.1. Checking result equivalence

Use the exact same data snapshot or an unchanging dataset during comparison. Check:

- Total row count.
- Row counts per business key.
- Sums, counts, mins/maxes, and key aggregations.
- Rows with no child records.
- Rows with multiple child records.
- Duplicate keys or NULLs in join columns.
- Cases where multiple child tables each have multiple rows.
- Time and status boundary conditions.

You can use EXCEPT, MINUS, or equivalent comparisons depending on the DBMS to find rows present in one result and absent from the other. If ordering is part of the output contract, verify an explicit ORDER BY; SQL guarantees no order without ORDER BY.

### 15.2. Building test data with fan-out

A test dataset should include:

- Orders with zero line items.
- Orders with one line item.
- Orders with multiple line items.
- Orders with multiple payments.
- Orders with both multiple items and multiple payments.
- Customers with zero orders.
- Two distinct payments with the exact same amount.
- Child rows whose status is excluded by filters.

These cases expose inflated sums, dropped rows from INNER JOIN, and corrupted outputs from DISTINCT.

### 15.3. Measuring performance under representative load

Compare before and after with identical data, parameters, and concurrency:

- p50, p95, p99.
- Throughput and timeout rate.
- Rows and pages read.
- CPU, I/O, and memory.
- Hash/sort spills.
- Lock waits and wait events.
- Write overhead if indexes were changed.

Never conclude from a single run. Warm/cold caches, background load, and plan caching can skew individual measurements. Run multiple iterations using a representative workload, including parameters with varying cardinalities.

## 16. End-to-end example: order report without inflated totals

Suppose a report must list each order for a segment of customers, including customer name, total line-item value, and total paid amount. Both order_items and payments have one-to-many relationships with orders.

### Direct join approach causing fan-out

~~~sql
SELECT
    o.order_id,
    c.customer_name,
    SUM(oi.quantity * oi.unit_price) AS item_total,
    SUM(p.amount) AS paid_total
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
LEFT JOIN order_items AS oi
  ON oi.order_id = o.order_id
LEFT JOIN payments AS p
  ON p.order_id = o.order_id
WHERE c.region = :region
GROUP BY o.order_id, c.customer_name;
~~~

If an order has 3 line items and 2 payments, the joins produce 6 rows. item_total is doubled; paid_total is tripled. The query finishes cleanly, yet business numbers are wrong.

### Aggregating each child table

~~~sql
WITH selected_orders AS (
    SELECT
        o.order_id,
        o.customer_id
    FROM orders AS o
    JOIN customers AS c
      ON c.customer_id = o.customer_id
    WHERE c.region = :region
      AND o.created_at >= :start_time
      AND o.created_at < :end_time
),
item_totals AS (
    SELECT
        oi.order_id,
        SUM(oi.quantity * oi.unit_price) AS item_total
    FROM order_items AS oi
    JOIN selected_orders AS so
      ON so.order_id = oi.order_id
    GROUP BY oi.order_id
),
payment_totals AS (
    SELECT
        p.order_id,
        SUM(p.amount) AS paid_total
    FROM payments AS p
    JOIN selected_orders AS so
      ON so.order_id = p.order_id
    WHERE p.status = 'SETTLED'
    GROUP BY p.order_id
)
SELECT
    so.order_id,
    c.customer_name,
    COALESCE(i.item_total, 0) AS item_total,
    COALESCE(p.paid_total, 0) AS paid_total
FROM selected_orders AS so
JOIN customers AS c
  ON c.customer_id = so.customer_id
LEFT JOIN item_totals AS i
  ON i.order_id = so.order_id
LEFT JOIN payment_totals AS p
  ON p.order_id = so.order_id;
~~~

In this query, selected_orders identifies the orders to report on. Both item_totals and payment_totals produce at most one row per order_id. When joining the aggregated outputs, each order still produces at most one row.

This is a semantic structure designed to prevent cross-multiplication. The optimizer may inline CTEs or choose another execution strategy depending on the DBMS. Inspect the plan to verify whether selected_orders is recomputed, how child tables are filtered, and whether intermediate row counts drop. If selected_orders is large, using a CTE does not guarantee materialization or better performance; measure it.

### Verifying results

Pick a few orders with multiple items and multiple payments. Compute item and payment totals separately with independent queries, then compare against the report. Confirm payments include only SETTLED status per business rules, orders without items/payments are handled as required, and no orders are unintentionally dropped.

Next, compare plans and timings across multiple customer regions, time ranges, and load levels. A query that is accurate yet scans all of order_items and payments per call may still need improvement via earlier filtering of selected_orders, suitable indexes, or materialized summaries if the workload justifies it.

## 17. Common mistakes

- **Joining all child tables before aggregating.** Multiple one-to-many relationships can cross-multiply rows and corrupt SUM/COUNT.
- **Using DISTINCT to patch fan-out.** DISTINCT does not restore accurate sums and can drop valid records sharing equal values.
- **Always starting from the smallest table.** A smaller table does not necessarily offer a cheaper access path or a better plan.
- **Assuming written JOIN order equals execution order.** The optimizer can reorder inner joins.
- **Pushing every condition into WHERE.** With LEFT JOIN, a right-side predicate in WHERE can drop unmatched rows.
- **Pre-aggregating without scope filtering.** Can scan and group entire child tables when only a tiny subset is needed.
- **Choosing join algorithms by rules of thumb.** Nested loop, hash, and merge have distinct suitability conditions.
- **Ignoring cardinality estimates.** Estimation errors can lead to poor join plans.
- **Indexing every JOIN column.** Indexes must be evaluated alongside row counts, join types, and write overhead.
- **Checking only speed.** A fast query that multiplies sums or drops rows is wrong.
- **Testing only simple data.** Data with few child rows fails to expose fan-out and aggregation bugs.

## 18. Checklist for tuning multi-table joins

- [ ] Defined the grain and relationship multiplicity of each table.
- [ ] Confirmed primary keys, foreign keys, and join-key uniqueness.
- [ ] Measured row counts after each filter and each join.
- [ ] Checked estimated rows against actual rows.
- [ ] Filtered early when transformations preserve semantics.
- [ ] Verified ON/WHERE placement for OUTER JOINs.
- [ ] Identified fan-out from multiple one-to-many relationships.
- [ ] Pre-aggregated each child table before joining when an aggregated grain is needed.
- [ ] Used EXISTS/NOT EXISTS for existence checks and accounted for NULLs.
- [ ] Trimmed intermediate columns and row width where appropriate.
- [ ] Inspected join algorithms, loop counts, memory grants, and spills.
- [ ] Evaluated indexes and statistics on filter and join columns.
- [ ] Verified results on data with multiple child rows, NULLs, and unmatched records.
- [ ] Compared p50/p95/p99, CPU, I/O, memory, and timeouts.
- [ ] Recorded before/after execution plans and evidence.

## 19. Core principles to remember

Optimizing multi-table joins starts with understanding grain, keys, and relationship multiplicity. Cardinality at each step dictates the volume of intermediate data the DBMS must process. Filtering early, picking a sound join order, matching join algorithms to input sizes, narrowing row width, and pre-aggregating child tables before joining can substantially cut work.

Every transformation must preserve INNER/OUTER JOIN semantics, NULL handling, row multiplicity, and aggregations. Inspect plans, compare estimated vs. actual row counts, test data with fan-out, and cross-check before/after results. A query is truly optimized only when it reduces execution cost on a representative workload while returning exact business data.

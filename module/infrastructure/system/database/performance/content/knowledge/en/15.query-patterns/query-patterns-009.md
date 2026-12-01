# Verifying Semantics, Duplicates, and NULLs After Rewriting SQL

Rewriting SQL can reduce reads, eliminate an unnecessary join, leverage an index, or help the optimizer choose a better plan. Yet two queries that look equivalent do not necessarily return identical results. SQL typically processes results as **multisets** (bags), meaning a row can appear multiple times; meanwhile `NULL` causes comparisons to operate under three-valued logic. Such differences are easily masked if you compare only total row counts or test on simple data.

This lesson belongs to the **Query Patterns** chapter of the **DATABASE_PERFORMANCE** module. The module teaches database performance optimization based on load measurements, execution plans, statistics, and data access mechanisms; content covers index design, SQL improvements, identifying transaction contention, I/O bottlenecks, memory, and verifying post-tuning results. Accordingly, every rewrite in this lesson must be verified for both semantics and performance on representative workloads. A faster query is only an improvement when it still returns the exact required rows, the exact occurrence counts, and the right handling of missing values.

## 1. SQL Equivalence Must Account for Both Values and Multiplicity

In the classical relational model, a relation is described as a set of tuples without duplicate rows. In practice, SQL generally retains duplicate rows unless an operator is instructed to deduplicate, such as `DISTINCT`, `UNION`, or certain set operations. Thus, query results are usually multisets.

For example, the `orders` table has two orders sharing `customer_id = 10`. The query:

```sql
SELECT customer_id
FROM orders;
```

can return:

```text
customer_id
-----------
10
10
20
```

If replaced with:

```sql
SELECT DISTINCT customer_id
FROM orders;
```

the result contains only `10` and `20`. Distinct values match, yet occurrence counts differ. If the application layer relies on row count for totals, pagination, billing, or transaction counts, this change breaks business logic.

When saying two queries are equivalent, specify clearly whether you want:

- Same distinct values, ignoring repetition counts (set equivalence).
- Same rows and same occurrence count for every row (bag equivalence).
- Same returned row order, in addition to identical values and occurrence counts (ordered-result equivalence).

Most SQL queries without `ORDER BY` only guarantee result sets as multisets, not ordering. If an API or business rule requires order, verify that ordering separately with a deterministic `ORDER BY`.

## 2. Where Do Duplicate Rows Originate?

### 2.1. One-to-Many and Many-to-Many JOINs

A join produces one output row for each pair of rows satisfying the join condition. If a customer has 3 orders, joining `customers` with `orders` on `customer_id` produces 3 rows for that customer. This is correct one-to-many join behavior, not a DBMS bug.

Example:

```sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

If the right table has multiple matching rows, each left row repeats accordingly. With many-to-many joins, row count can grow by the product of matching rows on both sides. If a customer has 3 orders and each order has 4 line items, joining all three tables can yield 12 rows for that customer.

### 2.2. Non-Unique Key Data

A join expected to be one-to-one where the referenced join column lacks a unique constraint can produce multiple results. Example:

```sql
SELECT o.order_id, p.product_name
FROM orders AS o
JOIN products AS p
  ON p.product_code = o.product_code;
```

If `products.product_code` has two rows with the same code, every order using that code appears twice. Before tuning, verify whether the data model and constraints truly enforce the one-to-one assumption.

### 2.3. UNION ALL, Duplicate Source Data, and Projections

`UNION ALL` retains all rows from all branches, including identical rows. Duplicates can also come from staging tables, data syncs, event logs, or projections selecting only a few columns so distinct rows become identical in the output.

For instance, two orders with different `order_id`s yet identical `customer_id` look like two duplicate rows when projecting only `customer_id`. Before adding `DISTINCT`, determine which business key defines duplicates and whether occurrence counts carry meaning.

## 3. How NULL Affects Joins and Filters

`NULL` represents an unknown or undefined value. Standard comparisons against `NULL` return `UNKNOWN`, not `TRUE` or `FALSE`:

```sql
NULL = NULL       -- UNKNOWN
NULL <> 10        -- UNKNOWN
NOT (NULL = 10)   -- UNKNOWN
```

`WHERE` retains rows only when the condition evaluates to `TRUE`; rows evaluating to `FALSE` or `UNKNOWN` are filtered out. Therefore:

```sql
SELECT *
FROM customers
WHERE middle_name = NULL;
```

fails to find rows with empty `middle_name` in the `NULL` sense. You must use:

```sql
WHERE middle_name IS NULL
```

### 3.1. NULL in JOIN Conditions

With an ordinary equijoin:

```sql
SELECT a.external_code, b.description
FROM source_rows AS a
JOIN target_rows AS b
  ON a.external_code = b.external_code;
```

two rows with `external_code IS NULL` on both sides do not match, because `NULL = NULL` evaluates to `UNKNOWN`. If business rules treat two missing values as equivalent, use a DBMS-supported null-safe comparison such as `IS NOT DISTINCT FROM` or MySQL's `<=>` operator. This is a semantic change that can greatly expand matched pairs if both sides contain many `NULL` rows.

### 3.2. NULL in NOT IN

`NOT IN` can produce surprising results if the right-hand set contains `NULL`:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT b.customer_id
    FROM blocked_customers AS b
);
```

If the subquery returns `10`, `20`, `NULL`, then for `customer_id = 30`, comparisons `30 <> 10` and `30 <> 20` are true, yet `30 <> NULL` is `UNKNOWN`. The overall predicate fails to become `TRUE`, so the row is excluded.

If the business requirement is "no blocking row exists with the same ID", `NOT EXISTS` usually expresses it more clearly:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM blocked_customers AS b
    WHERE b.customer_id = c.customer_id
);
```

However, `NOT EXISTS` can keep a left-side row where `customer_id IS NULL`, since no comparison produces a matching row. `NOT IN` against a non-empty right-hand set typically drops that row. If only defined customer IDs are allowed, add `c.customer_id IS NOT NULL` per business rules. Never replace `NOT IN` with `NOT EXISTS` mechanically.

## 4. JOIN and EXISTS: When Does a Join Multiply Rows?

If the goal is solely checking whether a row has at least one related row, `EXISTS` usually expresses intent better than `JOIN`.

Suppose you want customers who have at least one order:

```sql
-- JOIN approach
SELECT c.customer_id, c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

Customers with multiple orders appear multiple times. If you only want each customer once, `DISTINCT` can be added, yet the join still logically generates pairs before deduplicating.

Expressing existence directly:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

`EXISTS` only checks whether at least one matching row exists, so it never multiplies customer rows by order count. The optimizer can often convert this pattern into a semi-join and stop searching upon finding the first match, though the actual plan must be verified.

### 4.1. Replace JOIN with EXISTS Only When Right-Side Columns Are Unneeded

If the query needs to return `order_id`, `created_at`, or sum by individual order, `EXISTS` cannot directly replace the join because it exposes none of those columns. To aggregate order counts per customer, keep the join or use an appropriate aggregate subquery.

### 4.2. EXISTS and Duplicate Rows on the Right Side

For existence checks, one matching row or one hundred matching rows yield the same `TRUE` outcome. Hence, `EXISTS` is unaffected by duplicate right-side records in the way `JOIN` multiplies rows. Still, duplicate records can corrupt other joins or aggregations if the query depends on row counts.

## 5. LEFT JOIN and Filter Conditions: ON vs. WHERE

`LEFT JOIN` preserves left-side rows even when no matching right-side row is found; right-side columns are filled with `NULL`. Filter placement can change that.

To fetch all customers and their open order info if any:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'OPEN';
```

The condition `o.status = 'OPEN'` sits in `ON`, so customers without open orders are preserved with `order_id` as `NULL`.

If you move the condition down to `WHERE`:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'OPEN';
```

rows without orders have `o.status = NULL`; the `WHERE` predicate evaluates to `UNKNOWN` and filters them out. The query now behaves like an inner join with respect to that predicate.

### 5.1. Anti-Join Using LEFT JOIN ... IS NULL

To find customers without open orders:

```sql
SELECT c.customer_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'OPEN'
WHERE o.order_id IS NULL;
```

The check condition must test a right-side column guaranteed `NOT NULL` when a matching row exists, typically a primary key like `order_id`. If you test a nullable business column, a matched row could be mistaken for an unmatched one.

This pattern can often be transformed by the optimizer into an anti-join, similar to `NOT EXISTS`. Inspect the plan and benchmark before choosing syntax.

## 6. UNION, UNION ALL, and DISTINCT

`UNION ALL` concatenates branch results while preserving occurrence counts. `UNION` removes duplicate rows across the combined result. Example:

```sql
SELECT email FROM customers_2025
UNION ALL
SELECT email FROM customers_2026;
```

If an email appears in both tables, it appears twice. Replacing with `UNION` collapses identical rows into one.

Deduplication may require sorting or hash aggregation, consuming CPU, memory, and potentially spilling to disk. If the business requires keeping every source record, `UNION ALL` is usually more accurate and avoids deduplication work. If the business requires a list of unique values, `UNION` or `DISTINCT` may be mandatory.

### 6.1. DISTINCT Is Not a Fix for Every JOIN

Adding `DISTINCT` can mask row multiplication caused by flawed join conditions or non-unique key data. It can also discard two distinct business entities that happen to match across selected columns.

Before adding `DISTINCT`, ask:

- Why are multiple rows sharing the same selected values?
- Are those rows true duplicates or distinct entities projected into identical outputs?
- Should there be one row per business key or should every transaction be preserved?
- Can we fix the join condition or use `EXISTS` if only an existence check is needed?

Remove `DISTINCT` only after proving data or constraints guarantee no duplicates within the result scope. Add `DISTINCT` only when business rules genuinely require deduplication.

## 7. Aggregating After JOIN: Avoiding Double-Counting or Double-Summing

A one-to-many join can replicate values from the "one" side. Summing order revenue after joining with a line-item table causes any order with multiple items to have its revenue summed repeatedly.

Example:

```sql
SELECT
    o.customer_id,
    SUM(o.total_amount) AS revenue
FROM orders AS o
JOIN order_items AS i
  ON i.order_id = o.order_id
GROUP BY o.customer_id;
```

If an order has 4 line items, `o.total_amount` repeats 4 times in the input to `SUM`. The result can exceed actual revenue.

If you only need revenue from `orders`, omit joining `order_items`:

```sql
SELECT customer_id, SUM(total_amount) AS revenue
FROM orders
GROUP BY customer_id;
```

If a condition on line items is also needed, use `EXISTS` to filter orders without multiplying rows:

```sql
SELECT o.customer_id, SUM(o.total_amount) AS revenue
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_items AS i
    WHERE i.order_id = o.order_id
      AND i.product_id = :product_id
)
GROUP BY o.customer_id;
```

Or aggregate the detail table before joining, depending on goals and cardinality. Pushing an aggregate below a join is only safe when the transformation preserves relationships and occurrence counts.

### 7.1. COUNT(*) and COUNT(column)

`COUNT(*)` counts all input rows. `COUNT(column)` counts only non-`NULL` values of that column. With `LEFT JOIN`, the two can differ:

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id;
```

A customer with no orders still produces one expanded row from `LEFT JOIN`: `COUNT(*)` is 1, while `COUNT(o.order_id)` is 0 assuming `order_id` is non-`NULL` when an order exists. If also joining `order_items`, row count can grow by line items; then `COUNT(o.order_id)` can also count a single order multiple times.

`COUNT(DISTINCT o.order_id)` counts distinct order IDs, yet incurs deduplication overhead and is right only if the business definition is unique order count. Consider pre-aggregation or `EXISTS` to avoid needless fan-out.

### 7.2. SUM(DISTINCT ...) Is Not a General Fan-Out Fix

`SUM(DISTINCT o.total_amount)` adds each distinct total amount value only once. Two independent orders with the exact same `total_amount` would collapse into one, even though both must be summed. This is not a safe fix for multiplying joins. Aggregate by entity key before joining or eliminate unnecessary joins.

## 8. Common Rewrites and Equivalence Conditions

| Rewrite | May preserve equivalence when | Risks to verify |
|---|---|---|
| `JOIN` to `EXISTS` | Only checking matching rows and right-side columns are unneeded | `JOIN` may return multiple rows; `EXISTS` keeps one left row |
| `NOT IN` to `NOT EXISTS` | Nullability and left/right key policies are properly defined | `NULL` in subquery or left side alters results |
| `LEFT JOIN ... IS NULL` to `NOT EXISTS` | Join condition and match-indicator column are chosen properly | Using a nullable column or misplacing filters |
| `UNION` to `UNION ALL` | Business needs all occurrences or branches are proven disjoint | May introduce duplicate records |
| Removing `DISTINCT` | Constraints or data proofs guarantee uniqueness | Duplicate rows appear after joins or projections |
| Moving predicate from WHERE to ON | Aligns with outer join row-preservation goal | Can alter the retained row set |
| Pre-aggregating before JOIN | Group keys and join relations preserve required cardinality | Pre-aggregation may lose details or alter multiplicity |
| Replacing `OR` with `UNION ALL` | Branches are proven disjoint or deduplication exists | A row matching both branches can appear twice |

No rewrite is proven equivalent merely because two SQL queries look similar. Verify constraints, nullability, uniqueness, cardinality, and business intent.

## 9. Replacing OR with UNION or UNION ALL

Sometimes an `OR` condition prevents a plan from leveraging indexes effectively. You can test splitting into branches, while checking for overlaps.

Original query:

```sql
SELECT ticket_id, owner_id
FROM tickets
WHERE priority = 'HIGH'
   OR owner_id = :owner_id;
```

If replaced with `UNION ALL`:

```sql
SELECT ticket_id, owner_id
FROM tickets
WHERE priority = 'HIGH'

UNION ALL

SELECT ticket_id, owner_id
FROM tickets
WHERE owner_id = :owner_id;
```

a ticket that is both high priority and belongs to the target owner appears twice, whereas the original query returned one row for that ticket. Using `UNION` removes duplicates yet adds cost and can collapse rows identical in projection without necessarily sharing business identity.

One way to preserve the original query's multiset semantics is making the two branches disjoint:

```sql
SELECT ticket_id, owner_id
FROM tickets
WHERE priority = 'HIGH'

UNION ALL

SELECT ticket_id, owner_id
FROM tickets
WHERE owner_id = :owner_id
  AND (priority <> 'HIGH' OR priority IS NULL);
```

The second branch condition excludes rows already selected by the first branch, while preserving rows where `priority IS NULL` if they match `owner_id`. The rewrite still needs verification of types, expressions, collation, and index usability. It may not be faster than the original `OR` query.

## 10. Verifying Equivalence with Targeted Test Data

Do not merely run both queries against current production data and compare total row counts. Test datasets must include edge cases capable of exposing semantic discrepancies.

### 10.1. Edge-Case Matrix

| Case | Why it matters | Test example |
|---|---|---|
| No matching rows | Tests outer joins, anti-joins, and empty sets | Customer with zero orders |
| One matching row | Baseline case | Customer with one order |
| Multiple matching rows | Detects fan-out and duplicates | Customer with multiple orders |
| Duplicate keys in right table | Tests one-to-one assumptions | Two records referencing the same code |
| NULL on left side | Detects NOT IN/NOT EXISTS differences | `customer_id IS NULL` |
| NULL on right side | Detects UNKNOWN in NOT IN | Subquery containing `NULL` |
| Empty subset | Tests `NOT IN` semantics | Blocked table has zero rows |
| Identical rows in projection | Tests bag semantics | Two orders with different IDs yet identical selected columns |
| Row matching multiple OR branches | Detects duplication when splitting to UNION ALL | Ticket both high priority and owned by target owner |
| Group with no values to aggregate | Tests COUNT/SUM/AVG and NULLs | Group with no items or all values NULL |
| Boundary values | Tests range predicates and data types | Timestamps right at interval start/end |
| Concurrently changing data | Avoids comparing two different snapshots | Rows inserted/deleted between runs |

### 10.2. Comparing Multisets Rather Than Only Row Counts

Suppose old and new queries both return two columns `customer_id`, `status`. Identical total row counts do not prove identical results: one row could be missing while another row is duplicated.

A general technique is grouping by all result columns and counting occurrences of each tuple, then comparing value tuples together with their multiplicity. PostgreSQL example using `IS NOT DISTINCT FROM` for null-safe comparison:

```sql
WITH old_result AS (
    -- Query before rewrite
    SELECT customer_id, status
    FROM ...
),
new_result AS (
    -- Query after rewrite
    SELECT customer_id, status
    FROM ...
),
old_counts AS (
    SELECT customer_id, status, COUNT(*) AS copies
    FROM old_result
    GROUP BY customer_id, status
),
new_counts AS (
    SELECT customer_id, status, COUNT(*) AS copies
    FROM new_result
    GROUP BY customer_id, status
)
SELECT
    o.customer_id AS old_customer_id,
    n.customer_id AS new_customer_id,
    o.status AS old_status,
    n.status AS new_status,
    o.copies AS old_copies,
    n.copies AS new_copies
FROM old_counts AS o
FULL OUTER JOIN new_counts AS n
  ON o.customer_id IS NOT DISTINCT FROM n.customer_id
 AND o.status IS NOT DISTINCT FROM n.status
WHERE COALESCE(o.copies, 0) <> COALESCE(n.copies, 0);
```

If this query returns zero rows, both results share the exact same value tuples and occurrence counts in the compared snapshot. Replace `...` with actual queries and ensure both branches have compatible output data types.

DBMSs have different null-safe comparison syntax:

- PostgreSQL and some DBMSs support `IS NOT DISTINCT FROM`.
- MySQL supports the `<=>` operator for null-safe equality.
- SQL Server can express each column as `(a.col = b.col OR (a.col IS NULL AND b.col IS NULL))`.

With multiple output columns, perform null-safe comparisons across every column. If results contain data types that cannot be grouped or compared directly, use a stable key/representation or verify across sections that can be reconciled accurately.

### 10.3. EXCEPT and INTERSECT Do Not Always Check Multiplicity

`EXCEPT`, `MINUS`, or `INTERSECT` typically operate on distinct sets, meaning they deduplicate per product semantics. They are useful for finding values present on only one side, yet may miss multiplicity differences.

For instance, the old query returns `A, A, B` and the new query returns `A, B, B`. Using set comparison alone, both yield the set `{A, B}` and may appear equivalent. Comparing occurrence counts per tuple as shown above exposes `A` dropping from 2 to 1 and `B` rising from 1 to 2.

Some DBMSs support `EXCEPT ALL` or equivalent bag operations; support varies. Verify version and semantics before using. Never assume ordinary `EXCEPT` preserves occurrence counts.

### 10.4. Comparing Order When Order Is Part of the Contract

If an API requires a specific order, first ensure both queries have a deterministic `ORDER BY`, including a unique tie-breaker key. You can assign `ROW_NUMBER()` using the same ordering and compare rows position by position. Never compare ordering of two queries lacking `ORDER BY`, as the DBMS makes no ordering guarantee.

## 11. Ensuring Both Comparisons Use Identical Data

Results can differ solely because data changed between running the old query and the new query. For meaningful comparisons:

- Use the same data snapshot or appropriate transaction isolation so both queries see the identical state.
- Keep parameters, parameter data types, timezone, collation, and session settings constant.
- Never run one query before a background job updates data and the other query afterward.
- Record measurement timestamp, schema version, constraints, and relevant statistics.
- For large tables, create a representative test copy/snapshot to repeat comparisons cleanly.

Isolation levels and transaction snapshot syntax vary across DBMSs. Overly long snapshots can retain old row versions, increasing storage pressure or disrupting vacuum/cleanup. Choose verification methods suited to your platform and test duration.

## 12. Checking Performance After Semantics Are Confirmed

Only after proving results are equivalent per requirements should you compare performance. Collect the same metrics before and after:

| Group | Metric | Analysis goal |
|---|---|---|
| Latency | p50, p95, p99, elapsed time | Is the query faster at critical percentiles? |
| Throughput | requests/sec, transactions/sec | Can the system handle more requests? |
| Cardinality | Estimated rows, actual rows, loops | Did the optimizer estimate accurately and avoid fan-out? |
| CPU | CPU time, compilation count | Did the rewrite increase compute work? |
| I/O | Logical reads, physical reads, temp reads/writes | Did pages read or sort/hash spills decrease? |
| Memory | Memory grant, memory used, spill | Does the plan cause memory pressure or temp writes? |
| Concurrency | Lock waits, blocking, deadlocks | Did lock hold durations or contention rise? |
| Side effects | Write overhead, index footprint, errors/timeouts | Did optimizing this query harm other workloads? |

Keep data, parameters, concurrency, request rate, cache state, and measurement window comparable. Repeat enough times to separate real gains from natural variance. Never run only a single isolated query if the issue occurs under concurrent workloads.

### 12.1. Reading Plans to Understand Why It Is Faster or Slower

After rewriting, check:

- Did join type, join order, or input row counts change?
- Were unnecessary joins or sorts eliminated?
- Were `DISTINCT`, hash aggregates, or sorts introduced to deduplicate?
- Did loop counts in nested loops surge?
- Are new indexes or better seek predicates being used?
- Are estimated rows close to actual rows?
- Does the plan spill or wait on I/O or locks?

A rewrite can make SQL shorter yet produce a worse plan. Conversely, a query with extra CTEs or subqueries can still be inlined by the optimizer into an efficient plan. Never infer performance from SQL string length.

## 13. End-to-End Example: Removing a Redundant JOIN While Preserving Row Counts

Requirement: retrieve the list of customers who have at least one paid order. Original query:

```sql
SELECT DISTINCT c.customer_id, c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

`JOIN` creates one row per paid order; `DISTINCT` then collapses identical customer rows. If only checking existence, you can write:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

Both queries can return the exact same row per customer if `customer_id` uniquely identifies a customer and projections match. Before concluding, check:

1. Does `customers.customer_id` have a unique/primary key?
2. Did the original query intentionally deduplicate across the exact two selected columns?
3. Are there customers with `customer_id IS NULL`, and how did the equijoin handle them?
4. Can `orders.customer_id` be `NULL`? Such rows do not match under ordinary equality.
5. Are there duplicate rows in `customers` under the projection?
6. Compare multiplicity of old and new results on the same snapshot.
7. Inspect the plan: were join and distinct replaced by a semi-join?
8. Measure p95, CPU, logical reads, and throughput across customers with varying order counts.

If `customers.customer_id` is not unique, the `EXISTS` query preserves every physical left row once, whereas the original query's `DISTINCT` would collapse multiple customer rows matching across the two selected columns. In that case, the two queries are not equivalent. Constraints and projections determine the outcome.

## 14. Common Verification Mistakes

- **Comparing only COUNT(*):** two results can have identical row counts yet differ in values or multiplicity.
- **Using only EXCEPT:** set operations can overlook occurrence count differences.
- **Ignoring NULLs:** `NOT IN`, `JOIN`, outer joins, and comparisons can change results.
- **Adding DISTINCT to hide bugs:** can drop distinct entities or increase sort/hash cost.
- **Replacing JOIN with EXISTS without checking projection:** `EXISTS` exposes no right-table columns and never multiplies rows.
- **Replacing UNION ALL with UNION or vice versa:** alters occurrence counts.
- **Aggregating after many-to-many joins:** can double-sum or double-count upstream entities.
- **Using SUM(DISTINCT value) to fix fan-out:** collapses two independent entities sharing the same value.
- **Misplacing filters in LEFT JOIN:** drops unmatched rows or changes outer join behavior.
- **Comparing across two different data states:** differing outputs do not reflect the rewrite.
- **Testing only clean data:** fails to uncover duplicate keys, NULLs, empty sets, or skewed distributions.
- **Benchmarking before verifying semantics:** risks optimizing a query that returns wrong answers.

## 15. Self-Check Exercises

### Exercise 1: JOIN or EXISTS?

A customer has 5 paid orders. A query joins `customers` and `orders` selecting only `customer_id`, `full_name`.

**Question:** why can the customer appear 5 times? If you only need to know whether the customer has paid orders, how should you rewrite it?

**Answer hint:** each matching order row generates a joined row. Use `WHERE EXISTS (...)` to check for at least one matching order without multiplying customer rows. Confirm customer key uniqueness and original projection.

### Exercise 2: NOT IN with NULL

The subquery returns `4`, `7`, and `NULL`. The outer query filters `item_id NOT IN (subquery)`. Is a row with `item_id = 12` retained?

**Answer hint:** no. Comparing against `NULL` makes the overall result `UNKNOWN`; `WHERE` retains only `TRUE`. If the business rule is no matching row exists, consider `NOT EXISTS` and separately specify how left-side `NULL` `item_id`s should be handled.

### Exercise 3: UNION ALL Creating Duplicate Rows

A ticket satisfies both `priority = 'HIGH'` and `owner_id = :owner_id`. The `OR` query returns the ticket once, whereas a rewrite combining two branches with `UNION ALL` returns it twice.

**Question:** how should the rewrite be fixed to preserve bag semantics?

**Answer hint:** make the two branches disjoint—for example, add a condition to the second branch excluding rows already matched by the first branch, while handling `NULL` properly under three-valued logic. Or use `UNION` if the business genuinely requires deduplication by projection, while accounting for cost and duplicate definition.

### Exercise 4: SUM Multiplied After JOIN

Each order has 4 line items. A query joins `orders` with `order_items` and computes `SUM(orders.total_amount)`.

**Question:** why is the total amount multiplied, and how should it be fixed?

**Answer hint:** each order repeats by its number of line items. If only order revenue is needed, remove the join; if filtering by line items is needed, use `EXISTS`; if both sets of info are needed, consider aggregating line items by key before joining. Never use `SUM(DISTINCT total_amount)` because two distinct orders can share the exact same total amount.

### Exercise 5: Comparing Before and After Results

Both queries return 1,000 rows. The old query returns key `A` three times and key `B` once; the new query returns key `A` twice and key `B` twice.

**Question:** will comparing total row counts detect the discrepancy? How should you verify?

**Answer hint:** no. Both total 1,000 rows yet differ in multiplicity per key. Group by all output columns, count occurrences, and perform a null-safe comparison of every tuple on the same snapshot.

### Checklist Before Accepting an SQL Rewrite

- [ ] Determined whether results must be compared by set, bag, or order as well.
- [ ] Checked unique keys, foreign keys, and nullability of join columns.
- [ ] Identified one-to-one, one-to-many, or many-to-many relationships.
- [ ] Checked duplicates arising from JOINs, projections, UNION ALL, or source data.
- [ ] Checked NULLs on both sides, empty subsets, and UNKNOWN logic.
- [ ] Verified ON/WHERE predicate placement in outer joins.
- [ ] Reviewed effects of DISTINCT, UNION, COUNT, and SUM on multiplicity.
- [ ] Tested zero-match, multi-match, duplicate-key, and NULL cases.
- [ ] Compared every value tuple along with its occurrence count, not just total row counts.
- [ ] Used the same snapshot, parameters, and session settings during comparison.
- [ ] Read execution plans and measured latency, throughput, CPU, I/O, and memory after confirming semantics.
- [ ] Documented hypotheses, results, limitations, and rollback steps.

A proper SQL rewrite must preserve the data meaning, occurrence counts, and `NULL` handling policy required by the business. JOIN, EXISTS, NOT IN, NOT EXISTS, UNION, DISTINCT, and aggregates can produce different results even when statements look nearly identical. Test edge cases, compare multisets on the same snapshot, and only then evaluate execution plans and load metrics to select an option that performs well while preserving exact results.

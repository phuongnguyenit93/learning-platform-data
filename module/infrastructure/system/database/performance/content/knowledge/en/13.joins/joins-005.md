# INNER JOIN, OUTER JOIN, and semantic constraints when rewriting

## Learning objectives

After this lesson, you will be able to:

- Distinguish the results of INNER JOIN, LEFT/RIGHT OUTER JOIN, and FULL OUTER JOIN, including when multiple rows match or no rows match.
- Explain how SQL handles NULLs and why placing a predicate in ON vs. WHERE can change results.
- Identify JOIN rewrites that preserve semantics versus rewrites that drop rows or duplicate data.
- Use EXISTS, NOT EXISTS, and pre-join aggregation when they accurately express business intent.
- Evaluate the impact of JOIN type, data constraints, indexes, and cardinality estimates on execution plans.

## 1. JOIN combines rows based on a condition

A JOIN combines rows from two data sources based on a condition. In relational databases, results typically follow bag (multiset) semantics: if one row in the left table matches multiple rows in the right table, the left row appears multiple times in the result. JOIN does not automatically deduplicate rows.

Suppose we have two tables:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    customer_name VARCHAR(200) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    total_amount DECIMAL(12, 2) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
);
```

A customer can have multiple orders. A query combining customer names with each order:

```sql
SELECT c.customer_id, c.customer_name, o.order_id, o.total_amount
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

The output has one row per matching customer/order pair. Customers with no orders do not appear. This is the core characteristic of INNER JOIN.

In the DATABASE_PERFORMANCE module, understanding JOIN semantics accurately is a prerequisite before tuning SQL or altering plans. A rewrite may reduce reads and still be wrong if it drops rows, adds rows, or changes how many times a row appears.

## 2. INNER JOIN

INNER JOIN returns only row pairs that satisfy the join condition. If no pair matches, the row does not appear in the output.

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

If a customer has three orders, that customer appears three times. If a customer has no orders, that customer does not appear.

### Join conditions and filter conditions

The condition in ON determines whether two rows match. With INNER JOIN, a filter predicate can often be moved between ON and WHERE while keeping the exact same result:

```sql
-- Approach 1
SELECT c.customer_id, o.order_id
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';

-- Approach 2
SELECT c.customer_id, o.order_id
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

In this example, both queries return only paid customer/order pairs. The optimizer can usually push `status = 'PAID'` down close to the `orders` table to shrink rows before joining.

For INNER JOIN, pushing filter predicates down is generally more flexible than for OUTER JOIN. Still, preserve expressions, data types, and NULL rules; never assume every expression can be moved arbitrarily.

## 3. LEFT OUTER JOIN

LEFT OUTER JOIN retains all rows from the left source. If a left row finds no matching row on the right, the output still includes the left row with right-side columns filled with NULL. This process is called null extension.

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

The query returns:

- One row for each order matching a customer.
- One row with `o.order_id IS NULL` for customers without orders.

LEFT JOIN is commonly used when you need a complete list of primary entities alongside optional data, such as all customers including those who have not yet placed an order.

### ON predicates can restrict matches while preserving left rows

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
```

The query keeps every customer, matching only paid orders. Customers with only unpaid orders still appear once with NULL order columns, because no row satisfies the full ON condition.

### WHERE predicates can discard null-extended rows

```sql
SELECT c.customer_id, c.customer_name, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

Here, rows without orders will have `o.status = NULL`. The expression `NULL = 'PAID'` evaluates to UNKNOWN, not TRUE; WHERE keeps only rows whose condition evaluates to TRUE. Consequently, rows without orders are dropped, and the query produces the same result as an INNER JOIN for that predicate.

This is a common mistake when moving a condition from ON to WHERE in a LEFT JOIN. The two positions are not equivalent because WHERE runs after null extension.

## 4. RIGHT OUTER JOIN and FULL OUTER JOIN

### RIGHT OUTER JOIN

RIGHT JOIN retains all rows from the right source, even when no left row matches. Left-side columns are filled with NULL when there is no corresponding row.

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
RIGHT JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

With an enforced foreign key, every order must have a corresponding customer, so this example would produce no unmatched right rows. Still, RIGHT JOIN can be useful when the right source is the set to preserve completely or when data is unconstrained.

RIGHT JOIN can be rewritten as LEFT JOIN by swapping the two sources and adjusting column order. Swapping sources must preserve join conditions and output column order if applications depend on result structure.

### FULL OUTER JOIN

FULL OUTER JOIN retains all rows from both sides:

- Matching rows are combined.
- Rows present only on the left still appear with NULL right columns.
- Rows present only on the right still appear with NULL left columns.

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
FULL OUTER JOIN orders AS o
    ON o.customer_id = c.customer_id;
```

FULL JOIN is useful for reconciling two datasets, detecting records existing on only one side, or comparing synchronized data. You cannot replace FULL JOIN with a plain LEFT JOIN if right-only rows must be retained.

## 5. ON and WHERE: semantic differences with NULLs

SQL uses three-valued logic: TRUE, FALSE, and UNKNOWN. Standard comparisons against NULL typically evaluate to UNKNOWN. WHERE retains only rows evaluating to TRUE; both FALSE and UNKNOWN are discarded.

The table below illustrates this:

| Expression | Result when column is NULL | Row kept by WHERE? |
| --- | --- | --- |
| `x = 10` | UNKNOWN | No |
| `x <> 10` | UNKNOWN | No |
| `x > 10` | UNKNOWN | No |
| `x IS NULL` | TRUE | Yes |
| `x IS NOT NULL` | FALSE | No |
| `COALESCE(x, 0) = 0` | TRUE | Yes |

Consider customers who may not have orders yet:

```sql
-- Keep all customers, match paid orders if any
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';

-- Keep only rows with paid orders
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

The first query keeps customers without paid orders; the second drops them. Placing the predicate in ON means it decides which right-side rows qualify to match. Placing it in WHERE means it decides which result rows survive after the JOIN.

### Case where WHERE checks IS NULL

```sql
SELECT c.customer_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

Because `order_id` is a non-NULL primary key, this query finds customers with no orders. If you used a nullable column like `o.note IS NULL`, the output could also include orders whose note is NULL, breaking exact anti-join behavior.

To clearly express the non-existence of child rows, NOT EXISTS is usually preferable:

```sql
SELECT c.customer_id
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

NOT EXISTS does not need to construct null-extended rows only to filter them out; the optimizer can implement it as an anti-join. An index on `orders(customer_id)` can support fast child-row lookups.

## 6. Null-rejecting predicates and converting OUTER JOIN to INNER JOIN

A predicate is null-rejecting with respect to one side of an OUTER JOIN if it can never evaluate to TRUE when that side's columns are replaced with NULL.

For example, `o.status = 'PAID'` is null-rejecting for the orders side: when `o.status` is NULL, the condition is not TRUE. Therefore:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

can be rewritten semantically equivalently as:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

This conversion can give the optimizer greater freedom to reorder JOINs, pick join order, or push filter predicates down. Many DBMSs detect and perform this outer-join reduction automatically.

Not every WHERE condition is null-rejecting. For instance, `o.status IS NULL` is TRUE when status is NULL, so you cannot convert LEFT JOIN to INNER JOIN under that rule. `COALESCE(o.status, 'UNKNOWN') = 'UNKNOWN'` can also retain null-extended rows.

Before rewriting, test three cases: right side has matches, right side has no matches, and right side has matches whose filtered column is NULL. If multiple rows match, verify occurrence counts in the result as well.

## 7. Rewriting JOINs with EXISTS and NOT EXISTS

JOIN is normally used to return data from both tables. When you only need to know whether at least one related row exists, EXISTS expresses intent better and avoids duplicating left-side rows.

### Using EXISTS to check existence

The following query returns customers with at least one paid order:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

If written with INNER JOIN:

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
INNER JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
```

a customer with multiple paid orders will appear multiple times. Adding DISTINCT removes duplicates but incurs extra sort or hash cost and can mask the fact that the query is generating many intermediate rows. EXISTS fits better when only existence is checked.

### Using NOT EXISTS to check non-existence

```sql
SELECT c.customer_id, c.customer_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Semantically this is an anti-semi join: it returns a left row only when no matching right row exists.

### Why can NOT IN differ from NOT EXISTS?

```sql
SELECT c.customer_id
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
);
```

If the subquery returns even one NULL, the result of NOT IN can become UNKNOWN for non-matching values, causing WHERE to reject them. NOT EXISTS with an equivalent correlation predicate avoids this NULL trap. If using NOT IN, prove the subquery column cannot be NULL or handle NULLs explicitly.

## 8. Avoiding row multiplication when joining multiple one-to-many tables

A common performance and correctness error is joining multiple independent child tables before aggregating.

Suppose each order has multiple line items and multiple payments. The query:

```sql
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
```

can multiply combinations of line items and payments. If an order has 3 line items and 2 payments, the joins generate 6 intermediate rows. Each line item repeats twice and each payment repeats three times; both sums become wrong.

A safer formulation aggregates each child table down to one row per order before joining:

```sql
WITH item_totals AS (
    SELECT order_id,
           SUM(quantity * unit_price) AS item_total
    FROM order_items
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id,
           SUM(amount) AS paid_total
    FROM payments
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
    ON p.order_id = o.order_id;
```

Pre-aggregating ensures each CTE has at most one row per order_id, preventing Cartesian multiplication between the two child sets. Here the CTE is a way of structuring SQL; the DBMS may inline or materialize it depending on version and plan. Inspect the execution plan instead of assuming CTEs always create temporary tables.

COALESCE converts NULLs from missing child rows into 0 according to business rules. Use 0 only if having no transactions truly means a sum of 0; if you need to distinguish missing data from a zero value, keep NULL.

## 9. COUNT and aggregations over OUTER JOIN

OUTER JOIN creates a result row for the left entity even when no child row exists. Therefore, `COUNT(*)` and `COUNT(column)` can return different numbers.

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

For a customer with no orders:

- `COUNT(*)` counts the null-extended row, yielding 1.
- `COUNT(o.order_id)` ignores NULLs, yielding 0 because order_id is a non-NULL primary key.

If the goal is counting orders, use `COUNT(o.order_id)` or count a guaranteed NOT NULL column from the right side. Do not use `COUNT(*)` mechanically.

SUM, AVG, and other aggregate functions also ignore NULL inputs; however, when no matching input rows exist, SUM typically returns NULL. Use COALESCE if business logic requires 0.

## 10. JOIN conditions can alter uniqueness and cardinality

Joining on a unique key on the right side yields at most one matching row per left row. Joining on a non-unique column can produce many output rows. The optimizer uses PRIMARY KEY, UNIQUE, NOT NULL, and statistics to estimate row counts.

For example:

- `orders.customer_id` can repeat because multiple orders belong to the same customer.
- `customers.customer_id` is a PRIMARY KEY, so each order matches at most one customer.
- If joining on `email` without a UNIQUE constraint, a duplicate email can match one source row to multiple target rows.

Data constraints not only protect correctness but also help the optimizer estimate cardinality and pick JOIN algorithms. If data is actually unique in practice without a corresponding constraint, the optimizer may lack information to choose the best plan.

Do not add DISTINCT just to make results look unique. First determine whether the business relationship is genuinely one-to-one, then fix the JOIN condition or data constraints if needed.

## 11. JOIN rewrites and semantic boundaries

### INNER JOIN can be reordered in many cases

With INNER joins and pure predicates, the optimizer can usually reorder joins because the relational result is semantically equivalent. For instance, `(A JOIN B) JOIN C` can be organized as `A JOIN (B JOIN C)` when join predicates are preserved.

This lets the optimizer pick a small table or highly selective filter as an earlier input, shrinking intermediate row counts. However, outer joins, side-effecting functions, row-limiting clauses, window functions, or impure expressions impose different constraints.

### OUTER JOIN cannot be swapped arbitrarily

`A LEFT JOIN B` retains all rows of A. Changing it to `B LEFT JOIN A` retains all rows of B, typically changing the result. Likewise, replacing LEFT JOIN with INNER JOIN drops A rows lacking a B match.

Pushing filter predicates across an outer join must also account for null extension. A filter on the preserved table can be pushed down before the join in certain cases, whereas a predicate on the null-extended side can change meaning if moved to the wrong place.

### UNION ALL cannot always replace JOIN

Rewrites using UNION ALL may separate matched and unmatched cases, yet must properly handle duplicates, NULLs, and exclusion conditions. Never replace a JOIN with UNION ALL based solely on query appearance.

### DISTINCT cannot fix every JOIN bug

DISTINCT removes duplicate rows across the entire SELECT list. It does not repair inflated sums, cannot identify the correct child row, and may erase legitimate business duplicates.

## 12. JOINs, indexes, and access paths

Indexes support JOINs by providing access paths for join predicates or filter predicates. Yet whether an index helps depends on the number of rows read and the JOIN type.

With the customers/orders relationship:

```sql
CREATE INDEX ix_orders_customer_id
    ON orders (customer_id);
```

An index on `orders.customer_id` can assist nested loops when a query starts from a small customer set. The primary key `customers(customer_id)` assists looking up customers from orders.

If a query reads most of the orders table, a hash join with scans can be cheaper than millions of index lookups. If both inputs already share join-key order, a merge join can avoid sorting. An index is not always used simply because it exists.

### Factors to verify

- Does the join predicate use the key column directly or wrap it in a function/CAST?
- Do both sides share identical data type, length, and collation?
- Does the index lead with the key JOIN columns or important filter predicates?
- Is a composite index needed to serve both WHERE and ORDER BY?
- Are row estimates close to actual row counts?
- Is the lookup loop count too high?
- Are there oversized sorts, hash spills, bitmap operations, or scans?

For example, if one side is BIGINT and the other is VARCHAR, the join may trigger implicit conversion, hurting index usability or cardinality estimation. Standardize key types in the schema and bind parameters with matching types.

## 13. Reading execution plans to inspect JOINs

The execution plan reveals how the DBMS implemented the JOIN. When analyzing, examine both query semantics and physical cost.

| Operator/characteristic | What to check |
| --- | --- |
| Nested Loop | Outer row count, loop count, and inner seeks/lookups |
| Hash Join | Input sizes, memory grant, hash spill, and actual row count |
| Merge Join | Whether inputs are pre-sorted or require sorts, row counts on both sides |
| Left/Right/Full Join | Whether the right preserved side and null extension are maintained |
| Semi/Anti Join | Whether it is used for EXISTS/NOT EXISTS |
| Estimated vs actual rows | Whether cardinality error caused wrong algorithm or join order |

### PostgreSQL example

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID'
WHERE c.customer_id BETWEEN 1000 AND 1100;
```

Inspect join type, actual rows, loops, shared hit/read, and filter/join filter predicates. Check whether the status filter is applied before or during access to orders, and verify that results still keep customers without paid orders.

`EXPLAIN ANALYZE` executes the query. With write queries, it has side effects; use an appropriate test environment or transaction. Single-run timing can also vary due to caching and concurrent load.

### SQL Server example

```sql
SET STATISTICS IO, TIME ON;

SELECT c.CustomerId, o.OrderId
FROM dbo.Customers AS c
LEFT JOIN dbo.Orders AS o
    ON o.CustomerId = c.CustomerId
   AND o.Status = 'PAID'
WHERE c.CustomerId BETWEEN 1000 AND 1100;

SET STATISTICS IO, TIME OFF;
```

Read the actual execution plan, logical reads, CPU time, and elapsed time. Inspect Nested Loops/Hash Match/Merge Join, actual row counts, residual predicates, lookups, and spills.

## 14. Process for safe JOIN rewrites

1. **Specify the required business output.** Must every left row be kept, every row on both sides, or only existence/non-existence of related rows?
2. **Determine cardinality.** Document one-to-one, one-to-many, or many-to-many relationships; identify unique keys and nullable columns.
3. **Build edge-case test data.** Include matching rows, unmatched rows, multiple matches, NULL values, and rows failing filter conditions.
4. **Record the baseline query.** Save results, row counts, aggregates, and the execution plan under clearly defined measurement conditions.
5. **Propose one change.** For example, convert LEFT JOIN to INNER JOIN when the predicate is null-rejecting, use EXISTS instead of JOIN for existence checks, or pre-aggregate child tables before joining.
6. **Compare outputs under bag semantics.** Do not compare only distinct value sets; verify occurrence counts of every row when duplicates matter.
7. **Read the new plan.** Verify access paths, JOIN algorithm, cardinality, pages read, and sort/hash cost.
8. **Measure on a representative workload.** Compare throughput, p50/p95/p99, CPU, I/O, errors, and impact on related queries.
9. **Deploy safely and monitor.** Watch data changes, statistics, and plans over time.

## 15. Example of semantic verification

Suppose the data has three customers:

| customer_id | customer_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |

And two orders:

| order_id | customer_id | status |
| ---: | ---: | --- |
| 101 | 1 | PAID |
| 102 | 1 | PENDING |

LEFT JOIN query with status predicate in ON:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
   AND o.status = 'PAID';
```

Result:

| customer_id | order_id |
| ---: | ---: |
| 1 | 101 |
| 2 | NULL |
| 3 | NULL |

Query with the same predicate in WHERE:

```sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
    ON o.customer_id = c.customer_id
WHERE o.status = 'PAID';
```

Only `(1, 101)` remains. Customers 2 and 3 are dropped because the WHERE predicate is not TRUE for the NULL generated on the orders side.

If customer 1 has two PAID orders, two output rows are produced in both initial queries. If the goal is merely listing customers with at least one PAID order, use EXISTS to avoid duplication.

## 16. Common mistakes

- **Moving a LEFT JOIN condition from ON to WHERE.** This can drop unmatched rows and accidentally turn the output into an INNER JOIN.
- **Converting OUTER JOIN to INNER JOIN without checking NULLs.** Only valid when a post-join predicate genuinely rejects null-extended rows and other semantics are preserved.
- **Using JOIN when only checking existence.** A left row with multiple matching right rows gets duplicated; EXISTS usually expresses intent better.
- **Using NOT IN with a subquery that may contain NULLs.** Three-valued logic can make results differ from NOT EXISTS.
- **Using COUNT(*) to count child rows after a LEFT JOIN.** Null-extended rows still get counted; count a non-NULL child key column instead.
- **Joining multiple one-to-many tables and calling SUM directly.** Child sets can cross-multiply and inflate sums.
- **Adding DISTINCT to mask duplication bugs.** DISTINCT does not fix wrong aggregations and can strip valid duplicates.
- **Swapping OUTER JOIN order arbitrarily.** Which side is preserved changes, so outputs can differ.
- **Assuming indexes always make JOINs faster.** Hash joins or scans can be cheaper when most of the data is needed.
- **Ignoring data types and statistics.** Implicit conversions or bad cardinality estimates can lead to inefficient plans.

## 17. Pre-optimization JOIN checklist

- [ ] Clearly identified JOIN type and which side must be preserved.
- [ ] Distinguished join conditions in ON from filter conditions in WHERE.
- [ ] Checked NULL logic and unmatched-row scenarios.
- [ ] Understood cardinality and potential row multiplication.
- [ ] Used EXISTS/NOT EXISTS when business logic only checks existence/non-existence.
- [ ] Checked whether NOT IN risks receiving NULLs from the subquery.
- [ ] Prevented cross-multiplication across multiple child tables in aggregations.
- [ ] Verified PRIMARY KEY, UNIQUE, FOREIGN KEY, and NOT NULL constraints reflect real data.
- [ ] Confirmed both sides of the JOIN have compatible data types with no unnecessary casts.
- [ ] Confirmed execution plan shows reasonable estimated/actual rows, JOIN algorithm, and lookup counts.
- [ ] Measured logical/physical reads, CPU, throughput, and p95/p99 before and after.
- [ ] Compared outputs on both row values and row occurrence counts.

## Conclusion

INNER JOIN keeps only matching row pairs; OUTER JOIN also preserves rows on one or both sides by generating NULLs for the unmatched side. Consequently, placing predicates in ON versus WHERE can change results, especially with LEFT JOIN. Rewrites such as outer-to-inner reduction, using EXISTS/NOT EXISTS, reordering joins, or pre-aggregating before joining are safe only when NULL logic, cardinality, and row multiplicity are preserved. Verify with edge-case data, read execution plans, and measure realistic workloads to achieve strong performance while keeping business semantics intact.

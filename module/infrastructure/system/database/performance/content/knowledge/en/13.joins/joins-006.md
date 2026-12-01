# EXISTS, NOT EXISTS, and semi-joins for existence checks

Many queries need to answer a simple question: does a customer have any orders, does a product belong to an active category, or does an account have any flagged transactions? In these cases, the query only needs to know whether at least one row satisfies the condition. It does not need all columns from the related table, nor does it need result rows multiplied by the count of matching records.

SQL provides `EXISTS` to check for existence and `NOT EXISTS` to check for absence. The optimizer can often transform these conditions into a **semi-join** or **anti-semi-join**, which are joins concerned only with whether a match exists. Choosing the right query form clarifies intent, avoids unnecessary duplicate rows, and gives the optimizer room to pick an efficient plan.

In the **DATABASE_PERFORMANCE** module, you need to know when to use `EXISTS`, when to use `NOT EXISTS`, how to write correlated subqueries, how to handle `NULL`s, and how to design indexes for existence checks. Final effectiveness must be confirmed via execution plans, rows read, and real workloads; syntax alone does not guarantee a specific physical plan.

## 1. EXISTS: checking whether at least one row matches

`EXISTS` evaluates to true if the subquery produces at least one row. The columns in the subquery's `SELECT` list are not used to build the outer result; all that matters is whether any row satisfies the condition.

For example, finding customers who have at least one order:

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

The outer query scans customers. Logically, for each customer, the subquery checks whether any order has the same `customer_id`. A customer with one order or a thousand orders still appears only once in the result, provided that customer row appears only once in the outer input.

`SELECT 1` is a readable convention showing the subquery only checks existence. You could write `SELECT *` or select another column; the boolean result of `EXISTS` does not depend on the selected value.

### EXISTS does not generate duplicate rows from the child table

Suppose customer 10 has three orders. With the `EXISTS` query, customer 10 is returned once. The query only asks "is there at least one order?". It does not bring each order row into the result set.

This is a key difference from `INNER JOIN`:

```sql
-- May return one customer row for each matching order.
SELECT c.customer_id, c.full_name
FROM customer AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;

-- Returns each customer row only once from the outer result set.
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

If the goal is retrieving data from both tables, `JOIN` is usually the right expression. If the goal is simply filtering the outer table by whether related records exist, `EXISTS` expresses intent more accurately and avoids needing `DISTINCT` solely to strip duplicates from a one-to-many relationship.

## 2. What is a semi-join?

A semi-join is a join that returns rows from one side when at least one matching row exists on the other side. In standard SQL queries, `EXISTS` is a common way to request a semi-join.

Given two datasets `Customer` and `Orders`, the condition:

```sql
WHERE EXISTS (
    SELECT 1
    FROM Orders o
    WHERE o.customer_id = c.customer_id
)
```

returns only columns from `Customer`. Data from `Orders` is used to determine whether a match exists, not merged into the output.

<escape>Relationship illustration:</escape>

```text
Customer                  Orders
+-------------+           +------------------+
| customer_id |           | customer_id      |
+-------------+           +------------------+
| 10          |---------->| 10               |
| 20          |----+      | 10               |
| 30          |    |      | 20               |
+-------------+    |      +------------------+
                   |
EXISTS returns:    |
+-------------+    |
| customer_id |
+-------------+
| 10          |   Has at least one order
| 20          |   Has at least one order
+-------------+
```

In the execution plan, the DBMS may use a nested loops semi-join, hash semi-join, merge semi-join, or an equivalent strategy. Displayed operator names and forms depend on the DBMS. Do not assume `EXISTS` always runs the subquery once per outer row; the optimizer can transform or decorrelate the query to build another join plan.

## 3. Correlated and uncorrelated subqueries

### Correlated subquery

A *correlated subquery* references columns from the outer query:

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

The predicate `o.customer_id = c.customer_id` links the subquery to the current customer row. Logically, the check depends on the customer under evaluation. However, the optimizer can convert this query into a semi-join and pick an appropriate access order rather than running an independent sequential search for each row.

### Uncorrelated subquery

A subquery that does not reference outer rows:

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM system_feature
    WHERE feature_name = 'ORDER_MODULE'
      AND enabled = TRUE
);
```

This condition checks whether a feature is enabled. If the subquery returns at least one row, every customer row passing the remaining conditions satisfies `EXISTS`; if it returns no rows, no customer rows are returned from this condition. The DBMS can evaluate the subquery once or use another suitable strategy.

### Do not confuse logical correlation with physical execution count

The word "correlated" describes a referencing relationship between two query levels; it does not mean the subquery is necessarily re-executed from scratch for every row. The optimizer can decorrelate, push predicates, build a hash table, or choose nested loops depending on statistics and cost. When analyzing performance, inspect the actual execution plan and actual execution counts of each operator.

## 4. NOT EXISTS: checking that no matching row exists

`NOT EXISTS` is true when the subquery returns zero rows. For example, finding customers who have never placed an order:

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

This is a form of **anti-semi-join**: it returns an outer row when no corresponding inner row exists. The `orders` table participates only to check absence; its columns do not appear in the output.

Another example is finding products without an inventory record at a specified warehouse:

```sql
SELECT p.product_id, p.product_name
FROM product AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM warehouse_stock AS s
    WHERE s.product_id = p.product_id
      AND s.warehouse_id = ?
);
```

This query is useful for missing-data reports, reconciliation checks, or finding entities lacking a related record. If the goal is finding unmatched rows, `NOT EXISTS` usually expresses intent more directly than joining and filtering for a null column.

## 5. EXISTS, JOIN, and DISTINCT: choosing by desired output

These three formulations can yield identical outputs in some scenarios, yet they do not carry the same semantics in every case.

| Formulation | Primary result | Behavior when related side has multiple matches |
|---|---|---|
| `EXISTS` | Outer rows when at least one match exists | Does not multiply outer rows by match count |
| `INNER JOIN` | Row combinations satisfying join condition | One outer row can appear multiple times |
| `JOIN` with `DISTINCT` | Distinct rows across selected column list | May require deduplication via sort or hash; deduplication can alter semantics if more columns are selected |

For instance, if you only need a list of customers with orders, the following is usually unnecessary:

```sql
SELECT DISTINCT c.customer_id, c.full_name
FROM customer AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

A more direct expression is:

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

`DISTINCT` can require sorting or hash aggregation, consuming CPU and memory, and even spilling to disk on large datasets. The optimizer can sometimes simplify a join-distinct query, but do not rely on that to mask unclear intent. Choose the query form matching the desired cardinality.

If you need order counts or total revenue, `EXISTS` is insufficient because it only answers yes/no. In that case, use `JOIN` with `GROUP BY`, an aggregate query, or another structure suited to the goal.

## 6. NOT EXISTS and the NOT IN NULL trap

A common mistake is replacing `NOT EXISTS` with `NOT IN` without checking for `NULL`s in the subquery.

For example:

```sql
SELECT c.customer_id
FROM customer AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM orders AS o
);
```

If the subquery returns even a single `NULL`, the comparison `x NOT IN (subquery)` can evaluate to `UNKNOWN` for non-matching values. In a `WHERE` clause, `UNKNOWN` is not treated as true, so the query may return zero rows even when customers have no orders.

`NOT EXISTS` usually avoids this trap because the correlation predicate is evaluated per row and a `NULL` in one inner row does not automatically turn the entire negated predicate into `UNKNOWN`:

```sql
SELECT c.customer_id
FROM customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
);
```

Still, understand how `NULL`s compare inside the correlation predicate. With `o.customer_id = c.customer_id`, if either value is `NULL`, the comparison is not true; that row produces no match. If business rules treat two `NULL`s as equivalent, write a null-safe predicate supported by the DBMS.

### When is NOT IN still usable?

`NOT IN` can work if expressions on both the outer side and subquery result are guaranteed `NOT NULL`, or if the subquery explicitly filters `IS NOT NULL` and outer semantics are well-defined. For example:

```sql
SELECT c.customer_id
FROM customer AS c
WHERE c.customer_id IS NOT NULL
  AND c.customer_id NOT IN (
      SELECT o.customer_id
      FROM orders AS o
      WHERE o.customer_id IS NOT NULL
  );
```

Even then, prefer readable syntax and inspect the plan. Do not add `IS NOT NULL` mechanically if doing so alters the intended business result.

## 7. LEFT JOIN ... IS NULL vs. NOT EXISTS

Another way to find rows without a relationship is `LEFT JOIN` followed by filtering unmatched rows:

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL;
```

This query can be equivalent to `NOT EXISTS` if `o.order_id` is non-null in every actual joined row, such as a primary key. If you pick a column that can be null in stored data, `o.column IS NULL` cannot distinguish an unmatched row from a matched row whose column value is actually null.

Another subtle bug is placing a right-table condition in `WHERE` instead of `ON`:

```sql
-- May break LEFT JOIN intent because the WHERE predicate drops null-extended rows.
SELECT c.customer_id
FROM customer AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
  AND o.order_id IS NULL;
```

If you want to check for the absence of paid orders, the status predicate belongs in the join condition:

```sql
SELECT c.customer_id
FROM customer AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
WHERE o.order_id IS NULL;
```

Or express it directly with `NOT EXISTS`:

```sql
SELECT c.customer_id
FROM customer AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

`NOT EXISTS` is often easier to read because related conditions stay neatly inside the subquery. `LEFT JOIN ... IS NULL` remains useful when the query also needs columns from the outer join or when a team follows an explicit convention.

## 8. Designing indexes for EXISTS and NOT EXISTS

Existence-check performance depends heavily on quickly finding matching rows in the inner table. Index the columns used for correlation and filtering.

For the query:

```sql
SELECT c.customer_id
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
);
```

A candidate index might be:

```sql
CREATE INDEX ix_orders_customer_status
ON orders (customer_id, status);
```

If the DBMS iterates over customers and looks up orders by `customer_id` and `status`, this composite index can support the search. Column order should be based on other queries in the workload, selectivity, and the expected plan. If queries typically filter by status first and then group by customer, another order might fit better.

For an anti-semi-join:

```sql
SELECT p.product_id
FROM product AS p
WHERE NOT EXISTS (
    SELECT 1
    FROM warehouse_stock AS s
    WHERE s.product_id = p.product_id
      AND s.warehouse_id = ?
);
```

an index on `(product_id, warehouse_id)` or `(warehouse_id, product_id)` can be a candidate depending on access direction and related queries. If `warehouse_id` is fixed and highly selective, key order can strongly affect cost. Check estimated rows, actual rows, and pages read rather than guessing column order.

### Covering indexes and columns needed

Because `EXISTS` only checks whether a match exists, the DBMS may only need to read key columns in the index. There is no need to include every column of the inner table in the index if the subquery does not reference them. Extra columns bloat the index and raise write costs without improving the check.

Some DBMSs can stop searching after finding a single match under a nested loops strategy; however, hash or merge semi-join plans may have to process more data to build or scan structures. Never assume every `EXISTS` reads literally one physical row. The goal is helping the optimizer pick a low-cost access path.

### Partial or filtered indexes

If only a small status subset needs checking, a partial/filtered index can shrink index size on supported platforms:

```sql
-- PostgreSQL example
CREATE INDEX ix_orders_paid_customer
ON orders (customer_id)
WHERE status = 'PAID';
```

Query predicates must be compatible with the index predicate for the optimizer to use it. Recognition depends on the DBMS, parameterization, and predicate form. SQL Server offers filtered indexes with its own syntax; do not assume every DBMS supports partial indexes in the same way.

## 9. Semi-join and anti-semi-join strategies in execution plans

The optimizer can choose among multiple strategies depending on row counts, statistics, indexes, and selectivity:

| Strategy | General mechanism | Potentially suitable scenarios |
|---|---|---|
| Nested loops semi-join | For each outer row, search inner matches; stop scanning inner once a match is found | Small outer set with good inner index seek |
| Hash semi-join | Build a hash structure from one side and probe with the other | Large datasets needing many rows processed with adequate memory |
| Merge semi-join | Stream two inputs already sorted by join key | Both inputs share compatible order or sort cost is acceptable |
| Anti-semi-join | Return outer rows with no matching key on the inner side | Finding records missing relationships or lacking events |

Displayed operator names vary by DBMS. Some systems explicitly show `Left Semi Join`, `Left Anti Semi Join`, `Hash Match`, `Nested Loops`, or variants; others represent them via filters, subplans, or internal join operators.

### When does nested loops become expensive?

If the outer set has millions of rows and each row triggers an inner lookup, even with an index, random accesses can be high. Hash semi-join can be more efficient when data is large and memory suffices. Conversely, hash join must build a hash table and can spill to disk if memory grants are insufficient.

### When can a scan be reasonable?

If most inner rows must be checked or the table is small, a sequential scan can be cheaper than millions of index lookups. Therefore, "having an index" does not mean the DBMS should always use it. Inspect the actual plan, loop counts, logical reads, CPU, memory grants, and waits.

## 10. EXISTS in business scenarios

### Customers with paid orders

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.payment_status = 'PAID'
);
```

We only need to know whether at least one paid order exists. If total order count or total amount is required, use aggregation instead.

### Products with at least one in-stock warehouse entry

```sql
SELECT p.product_id, p.product_name
FROM product AS p
WHERE EXISTS (
    SELECT 1
    FROM warehouse_stock AS s
    WHERE s.product_id = p.product_id
      AND s.quantity > 0
);
```

The `quantity > 0` predicate is part of the existence definition. Even across multiple warehouses, each product appears only once in the output.

### Accounts with no transactions in a period

```sql
SELECT a.account_id
FROM account AS a
WHERE NOT EXISTS (
    SELECT 1
    FROM account_transaction AS t
    WHERE t.account_id = a.account_id
      AND t.created_at >= ?
      AND t.created_at < ?
);
```

Using a half-open time interval `[start, end)` avoids boundary ambiguity and can leverage a suitable index. A candidate index is `(account_id, created_at)` or another order depending on access patterns and workload.

### Checking active related records

```sql
SELECT u.user_id, u.username
FROM app_user AS u
WHERE EXISTS (
    SELECT 1
    FROM user_role AS ur
    JOIN role AS r
      ON r.role_id = ur.role_id
    WHERE ur.user_id = u.user_id
      AND r.role_name = 'ADMIN'
      AND ur.revoked_at IS NULL
);
```

The query returns only users holding at least one active admin role. Bridge tables may need indexes on `user_role(user_id, role_id)` and `role(role_name)` or an equivalent design guided by cardinality and actual plans.

## 11. EXISTS does not replace integrity constraints or concurrency control

A `NOT EXISTS` query can check before inserting a record:

```sql
INSERT INTO customer_account (email)
SELECT ?
WHERE NOT EXISTS (
    SELECT 1
    FROM customer_account
    WHERE email = ?
);
```

This pattern can be helpful in certain operations, but it does not guarantee uniqueness under concurrent transactions. Two transactions can still both observe no matching row before writing. If business rules require uniqueness, enforce a `UNIQUE` constraint or unique index as the final safeguard and handle conflict errors in the application.

Similarly, `EXISTS` inside a transaction reflects only data visible under that transaction's isolation level and snapshot. Another transaction can insert or delete a row after the check. If logic requires locking or multi-operation consistency, choose transaction isolation, locking, or constraints appropriate to the DBMS.

## 12. EXISTS with pagination and relationship filtering

When querying a parent list conditioned on having at least one child record, `EXISTS` filters before pagination:

```sql
SELECT c.customer_id, c.full_name
FROM customer AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'OPEN'
)
ORDER BY c.customer_id
FETCH FIRST 50 ROWS ONLY;
```

Row-limiting syntax varies across DBMSs; `FETCH FIRST` is widely supported, though adjustments may be needed across engines. Use a deterministic sort order for consistent pagination. With large offsets, skipping rows grows costly; keyset pagination may fit better.

When using `EXISTS` in paginated queries, inspect the plan to confirm the DBMS pushes filters and row limits effectively. An index on the outer table's sort key and an index on the inner table's correlation column are often important.

## 13. Diagnostics and tuning across DBMSs

`EXISTS` and `NOT EXISTS` semantics are standard SQL, though plans and diagnostic tools differ:

| DBMS | Inspection tool | What to look for |
|---|---|---|
| PostgreSQL | `EXPLAIN (ANALYZE, BUFFERS)` | Semi/anti join, actual rows, loops, shared hit/read, and timing |
| SQL Server | Actual Execution Plan, `SET STATISTICS IO, TIME ON` | Logical reads, execution count, semi/anti semi join, CPU, and elapsed time |
| MySQL | `EXPLAIN`, `EXPLAIN ANALYZE` in supported versions | Subquery transformation, semijoin strategy, access type, and actual rows |
| Oracle Database | `DBMS_XPLAN.DISPLAY_CURSOR` with runtime stats | SEMI/ANTI join, starts, actual rows, buffers, and timing |

Some DBMSs use subquery-to-semi-join transformation strategies such as materialization, duplicate weedout, first match, or loose scan depending on query shape and version. These are internal optimizer choices; do not force a specific strategy without measured benefit.

### Investigation workflow

1. Determine whether the query only needs an existence check or actually needs columns from both tables.
2. Record input row counts and actual matching row counts in the related table.
3. Check correlation predicates, filters, `NULL` handling, and join-key data types.
4. Inspect indexes on the inner side covering join and filter columns.
5. Read the actual execution plan to identify semi-join, anti-join, nested loops, hash, merge, or scan operators.
6. Compare estimated rows vs. actual rows; update statistics if discrepancies are large.
7. Measure logical/physical reads, CPU, elapsed time, memory grants, spills, and waits.
8. Test a scoped change, such as a composite index or rewriting `JOIN DISTINCT` to `EXISTS`.
9. Re-run with representative data, cache state, and concurrency.
10. Check related workloads to verify the improvement does not significantly regress other queries or writes.

## 14. Common mistakes

1. **Using JOIN when only checking existence:** outer rows can be multiplied by matching row counts.
2. **Adding DISTINCT to patch unnecessary duplicates:** can trigger CPU- and memory-heavy sorts/hashes.
3. **Assuming EXISTS always executes once per outer row:** the optimizer can decorrelate and choose another semi-join strategy.
4. **Assuming EXISTS always stops after one physical read:** this depends on the plan; hash or merge may process more data.
5. **Using NOT IN when the subquery may contain NULLs:** the result can become UNKNOWN and drop expected rows.
6. **Using LEFT JOIN ... IS NULL on a nullable column:** can confuse matched rows carrying null values with unmatched rows.
7. **Putting a right-table predicate in WHERE after LEFT JOIN:** can accidentally turn an outer join into inner-join-like behavior.
8. **Missing indexes on correlation keys:** existence checks may read far too many inner rows.
9. **Creating overly wide indexes:** increases storage and write overhead even though the query only checks a key.
10. **Using NOT EXISTS in place of a unique constraint:** existence checks do not prevent race conditions across transactions.
11. **Inspecting only estimated plans:** measure actual rows, loops, I/O, and runtime under real load.

## 15. Pre-optimization checklist

- [ ] Determined whether the query needs related column data or only a yes/no existence check.
- [ ] Used `EXISTS` for "at least one row" conditions and `NOT EXISTS` for "no matching rows" conditions.
- [ ] Checked whether outer rows are multiplied when using `JOIN`.
- [ ] Accounted for `NULL`s before using `NOT IN` or `LEFT JOIN ... IS NULL`.
- [ ] Verified correlation predicates and join-key data types.
- [ ] Designed indexes on key correlation and filter columns of the inner table.
- [ ] Inspected the actual execution plan and semi/anti join strategy.
- [ ] Compared estimated rows, actual rows, loops, logical reads, and CPU.
- [ ] Measured p95/p99 and throughput with representative data, cache, and load.
- [ ] Enforced constraints or appropriate transactions when integrity under concurrent writes is required.

`EXISTS` and `NOT EXISTS` directly express the presence or absence of related rows. They align naturally with semi-joins and anti-semi-joins, preventing outer row duplication when the related table has multiple matches. To achieve strong performance, verify `NULL` semantics, design indexes around correlation keys and filters, and confirm execution strategies with real metrics. When an existence rule is a data integrity requirement, enforce it with constraints or proper transaction mechanisms rather than relying solely on an `EXISTS` check.

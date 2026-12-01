# Verifying Result Equivalence Before Optimizing

When a SQL query runs slowly, we often think of **creating indexes**, **reordering JOINs**, **pushing filters down early**, **turning subqueries into JOINs**, **changing aggregations**, or **replacing DISTINCT with GROUP BY**. Those techniques can produce lighter execution plans, but one critical condition must hold first: **the new query must return the exact result required by the business**.

For example, two queries may both run fast and return the same row count, yet one double-counts orders because it joined multiple detail lines, while the other drops customers with no orders. A new index can alter the row output order; if the application uses `LIMIT 10` without a deterministic `ORDER BY`, page one may contain different rows even though the underlying data did not change. Rewriting `NOT IN` into `NOT EXISTS` can change results if the subquery contains `NULL`.

Hence the rule of SQL optimization can be summarized simply:

> **Prove or verify result equivalence first; measure performance second.** A faster execution plan is worthless if it returns wrong rows, drops rows, duplicates rows, computes wrong values, or breaks the ordering or scope guaranteed by the API.

This lesson belongs to **Database SQL → Indexes and Query Plans**. It uses PostgreSQL for hands-on practice, builds a self-contained dataset, compares two queries via **bag/multiset** `EXCEPT ALL`, analyzes transformations that are not always equivalent, establishes a result contract, and only then proceeds to `EXPLAIN (ANALYZE, BUFFERS)`, test plans, and cross-DBMS notes.

## 1. Before Optimizing: What Does "Same Result" Mean?

Two SQL queries can be considered equivalent in a given context when, over **the same valid database state and declared assumptions**, they produce results satisfying **the same observable contract**.

That contract covers more than the final numbers in a `SELECT`. Depending on the business case, it also includes:

| Aspect | What to Verify | Example |
| --- | --- | --- |
| **Row count** | Are rows missing or multiplied? | 100 orders become 110 rows after a JOIN |
| **Row set and multiplicity** | Does each row appear the exact same number of times? | Two orders with `amount=100` must not collapse into one |
| **Column values** | Are calculations or predicates altered? | Different `SUM` due to NULL or fanout |
| **NULLs** | Is NULL semantics preserved? | `COUNT(*)` differs from `COUNT(amount)` |
| **Data types** | Does output remain integer/decimal/text/date? | Integer division truncates decimals |
| **Ordering** | Are `ORDER BY` and tie-breakers preserved? | `LIMIT 10` picks a different 10 rows |
| **Pagination** | Same rows per page, same cursor? | Offset shifts under concurrent writes |
| **Grain** | What entity does each row represent? | One row per order vs. one row per order line |
| **Filter scope** | Tenant, soft delete, time bounds, status | Forgetting to filter active customers |
| **Snapshot state** | Do both runs read the same data state? | A reads before COMMIT, B reads after COMMIT |
| **Errors & side effects** | Are errors suppressed or side effects changed? | `SELECT` invoking a volatile function |

### 1.1. Three Levels of Equivalence to Distinguish

1. **Set equivalence:** ignores duplicate occurrences. Useful when the output truly is a set of distinct keys.
2. **Bag/multiset equivalence:** every distinct row value must appear the exact same number of times. This is standard SQL `SELECT` semantics without `DISTINCT`.
3. **Ordered sequence equivalence:** matches as a multiset *and* preserves ordering required by `ORDER BY`, including how ties on sort keys are handled.

Two queries returning the **same `DISTINCT` set** are not automatically equivalent as ordinary SQL lists. Conversely, two queries with the same bag but **different ordering** may be equivalent for an unordered report, yet **not equivalent** for an ordered paginated or cursor API.

### 1.2. Equivalence on a Test Dataset Is Not a Universal Proof

A test over 100 clean rows may contain no `NULL`s, no duplicate values, no customers without orders, and no boundary timestamps. Matching results on that sample **does not prove** universal equivalence over all valid inputs.

Combine multiple forms of verification:

- **Semantic reasoning:** which SQL rules guarantee the transformation is valid?
- **Schema assumptions:** unique keys, `NOT NULL`, foreign keys, `CHECK` constraints, and 1:N relationships.
- **Counterexample dataset:** deliberately include `NULL`s, duplicates, unmatched `LEFT JOIN` rows, and boundary values.
- **Actual result diffing:** two-way comparison on the same snapshot.
- **Regression testing:** re-run whenever schema, engine version, settings, or data patterns change.

## 2. Self-Contained PostgreSQL Practice Dataset

Run this once in a PostgreSQL session. Temporary tables ensure the lesson needs no external setup.

```sql
CREATE TEMP TABLE demo_eq_customers (
    customer_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    full_name TEXT NOT NULL,
    region TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TEMP TABLE demo_eq_orders (
    order_id INTEGER PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_id INTEGER NOT NULL REFERENCES demo_eq_customers(customer_id),
    status TEXT NOT NULL CHECK (status IN ('PAID', 'PENDING', 'CANCELED')),
    amount NUMERIC(12, 2),
    created_at TIMESTAMPTZ NOT NULL,
    deleted_at TIMESTAMPTZ
);

CREATE TEMP TABLE demo_eq_items (
    order_id INTEGER NOT NULL REFERENCES demo_eq_orders(order_id),
    line_no INTEGER NOT NULL,
    sku TEXT NOT NULL,
    line_amount NUMERIC(12, 2) NOT NULL,
    PRIMARY KEY (order_id, line_no)
);

INSERT INTO demo_eq_customers
    (customer_id, tenant_id, full_name, region, is_active)
VALUES
    (1, 10, 'An',   'Bắc', TRUE),
    (2, 10, 'Bình', 'Nam', TRUE),
    (3, 10, 'Chi',  'Bắc', TRUE),
    (4, 10, 'Dũng', NULL,  TRUE),
    (5, 10, 'Em',   'Nam', FALSE),
    (6, 10, 'Hoa',  'Nam', TRUE),
    (7, 10, 'Lan',  'Nam', TRUE);

INSERT INTO demo_eq_orders
    (order_id, tenant_id, customer_id, status, amount, created_at, deleted_at)
VALUES
    (101,10,1,'PAID',    100.00,'2026-10-01 08:00:00+07',NULL),
    (102,10,1,'PAID',    100.00,'2026-10-01 08:00:00+07',NULL),
    (103,10,1,'PENDING',  50.00,'2026-10-02 09:00:00+07',NULL),
    (104,10,2,'PAID',      NULL,'2026-10-02 09:00:00+07',NULL),
    (105,10,3,'PAID',    200.00,'2026-10-03 10:00:00+07',NULL),
    (106,10,3,'CANCELED',  0.00,'2026-10-04 10:00:00+07',NULL),
    (107,10,4,'PAID',     60.00,'2026-10-04 11:00:00+07',NULL),
    (108,10,5,'PAID',     80.00,'2026-10-05 09:00:00+07',NULL),
    (109,10,6,'PAID',    100.00,'2026-10-05 09:00:00+07',NULL),
    (110,10,6,'PAID',    100.00,'2026-10-06 09:00:00+07',
        '2026-10-07 10:00:00+07');

INSERT INTO demo_eq_items
    (order_id, line_no, sku, line_amount)
VALUES
    (101,1,'PEN', 60.00),
    (101,2,'PAD', 40.00),
    (102,1,'BOX',100.00),
    (105,1,'BAG',120.00),
    (105,2,'TAG', 80.00),
    (107,1,'PEN', 60.00),
    (109,1,'BOX',100.00);
```

In this dataset:

- There are **7 customers**: customer 5 is inactive; customer 7 is active **with zero orders**.
- There are **10 orders**, including `PENDING`, `CANCELED`, a `PAID` order for an inactive customer, and a soft-deleted order.
- Order 104 is `PAID` with `amount IS NULL`.
- Orders 101 and 102 both have amount 100; order 109 also has amount 100: **distinct rows can share identical values**.
- Orders 101 and 105 each have **two item lines**; joining directly multiplies order rows.
- Orders 101 and 102 share the **same `created_at`**, ideal for testing `ORDER BY` ties.

### 2.1. A Reference Business Definition Used Throughout

For example, consider the requirement:

> "Fetch **non-soft-deleted** `PAID` orders belonging to **active** customers in tenant 10."

Reference query:

```sql
SELECT
    o.order_id,
    c.customer_id,
    c.full_name,
    o.amount,
    o.created_at
FROM demo_eq_orders AS o
JOIN demo_eq_customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = 10
  AND c.is_active = TRUE
  AND o.deleted_at IS NULL
  AND o.status = 'PAID';
```

In our sample dataset, these are orders **101, 102, 104, 105, 107, 109**: **6 rows**. Among these six orders, **one has a `NULL` amount**, and the known amounts sum to **560.00** (100 + 100 + 200 + 60 + 100).

This baseline targets **valid orders of active customers**. If a finance report needs to include historical orders of archived customers, `c.is_active` does not belong in that report's contract. Never force one filter template onto every business rule.

### 2.2. Why Do We Need a Dataset with "Sharp Corners"?

A dataset where every customer is active, every customer has one order, no amounts are `NULL`, and all timestamps are distinct fails to catch many rewrite bugs. We deliberately included:

| Sharp Corner | Sample Row(s) | Bugs Exposed |
| --- | --- | --- |
| No child records | Customer 7 | `LEFT JOIN` turned into `INNER JOIN` |
| Inactive customer | Customer 5, Order 108 | Missing parent status filter |
| Soft-deleted order | Order 110 | Missing child soft-delete filter |
| `NULL` amount | Order 104 | Changed `COUNT`/`AVG`/`COALESCE` behavior |
| Duplicate amounts | Orders 101, 102, 109 | `DISTINCT`/`UNION` losing multiplicity |
| Multiple line items | Orders 101, 105 | JOIN fanout inflating `SUM` |
| Equal timestamps | Orders 101, 102 | `LIMIT`/pagination missing tie-breaker |
| `NULL` region | Customer 4 | Group comparisons and `NULL` filtering |

## 3. SQL Uses Bag (Multiset) Semantics by Default

A standard `SELECT` returns rows **without automatically deduplicating identical rows**.

```sql
SELECT amount
FROM demo_eq_orders
WHERE order_id IN (101, 102);
```

Returns **two rows**:

```text
amount
------
100.00
100.00
```

Adding `DISTINCT`:

```sql
SELECT DISTINCT amount
FROM demo_eq_orders
WHERE order_id IN (101, 102);
```

collapses them to **one row of 100.00**. If the output contract requires "one row per order," these two queries are **not equivalent**, even though no new amount value appeared.

### 3.1. UNION vs. UNION ALL

```sql
SELECT amount FROM demo_eq_orders WHERE order_id = 101
UNION
SELECT amount FROM demo_eq_orders WHERE order_id = 102;
```

`UNION` deduplicates, yielding one row of 100.00.

```sql
SELECT amount FROM demo_eq_orders WHERE order_id = 101
UNION ALL
SELECT amount FROM demo_eq_orders WHERE order_id = 102;
```

`UNION ALL` keeps both rows of 100.00. Rewriting `UNION ALL` into `UNION` can change both the execution plan **and the data**.

### 3.2. Why Can Set Comparisons Miss Bugs?

Consider:

```sql
WITH a AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id IN (101, 102)
),
b AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id = 101
)
SELECT * FROM a
EXCEPT
SELECT * FROM b;
```

The result is **empty**, because plain `EXCEPT` uses set semantics and sees that both sides contain 100.00—ignoring that A had two rows while B had only one.

**Never conclude two queries are equivalent just because `A EXCEPT B` is empty**; even two-way `EXCEPT` (without `ALL`) cannot detect multiplicity differences.

## 4. EXCEPT ALL: Two-Way Multiset Diffing

PostgreSQL supports `EXCEPT ALL`, which subtracts **occurrence counts** per distinct row.

```sql
WITH a AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id IN (101, 102)
),
b AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id = 101
)
SELECT * FROM a
EXCEPT ALL
SELECT * FROM b;
```

This query returns **one row of 100.00**, because A has 2 copies while B has 1. Conversely:

```sql
WITH a AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id IN (101, 102)
),
b AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id = 101
)
SELECT * FROM b
EXCEPT ALL
SELECT * FROM a;
```

returns **0 rows**.

### 4.1. Two-Way Verification Template

Substitute the two CTEs with the queries under test while keeping **identical column structure**:

```sql
WITH
old_result AS (
    -- Original query: column order and types kept fixed.
    SELECT order_id, customer_id, amount
    FROM demo_eq_orders
    WHERE status = 'PAID'
      AND deleted_at IS NULL
),
new_result AS (
    -- Equivalent rewrite example to illustrate the syntax.
    SELECT o.order_id, o.customer_id, o.amount
    FROM demo_eq_orders AS o
    WHERE o.deleted_at IS NULL
      AND o.status IN ('PAID')
),
old_minus_new AS (
    SELECT * FROM old_result
    EXCEPT ALL
    SELECT * FROM new_result
),
new_minus_old AS (
    SELECT * FROM new_result
    EXCEPT ALL
    SELECT * FROM old_result
)
SELECT 'OLD_ONLY' AS side, d.*
FROM old_minus_new AS d
UNION ALL
SELECT 'NEW_ONLY' AS side, d.*
FROM new_minus_old AS d;
```

You expect **0 rows** for this example rewrite. In general diffing:

- **OLD_ONLY**: rows appearing more times in the old query than in the new query.
- **NEW_ONLY**: rows appearing more times in the new query than in the old query.
- If both are empty, the rows and their multiplicities match under PostgreSQL comparison rules **on the current snapshot**.

Avoid casual `SELECT *` inside the two candidate queries when schema changes are possible; in this template `SELECT *` is safe only **after both CTEs declare identical column lists**.

### 4.2. Why Must You Check Both Directions?

If only `A EXCEPT ALL B` is empty, B might still contain **extra** rows. If A returns 10 orders and B returns 11 orders, `A EXCEPT ALL B` can be empty while `B EXCEPT ALL A` reveals the extra row. Checking both directions catches both missing and extra rows whenever both results share the same shape.

### 4.3. Never Compare Two Runs Across Different Snapshots

If data changes between executing A and B, differences may come from **another committed transaction**, not the rewrite. Writing both A and B inside **a single PostgreSQL statement** typically lets both branches read the same statement snapshot under standard isolation.

When comparing across multiple statements, a `REPEATABLE READ READ ONLY` transaction keeps a consistent snapshot under PostgreSQL rules. Keep in mind that volatile functions or queries with side effects are not automatically guaranteed to be equivalent merely by sharing a snapshot.

## 5. Counting Occurrences via GROUP BY: Alternative Without EXCEPT ALL

Some engines lack `EXCEPT ALL`. Instead, you can **tag the source, `UNION ALL`, group by all output columns, and compare occurrence counts**.

```sql
WITH a AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id IN (101, 102)
),
b AS (
    SELECT amount
    FROM demo_eq_orders
    WHERE order_id = 101
),
tagged AS (
    SELECT amount, 'A' AS side FROM a
    UNION ALL
    SELECT amount, 'B' AS side FROM b
),
counts AS (
    SELECT
        amount,
        SUM(CASE WHEN side = 'A' THEN 1 ELSE 0 END) AS count_a,
        SUM(CASE WHEN side = 'B' THEN 1 ELSE 0 END) AS count_b
    FROM tagged
    GROUP BY amount
)
SELECT amount, count_a, count_b
FROM counts
WHERE count_a <> count_b;
```

The output reveals `amount=100.00` appears **2 times in A and 1 time in B**.

### 5.1. Advantages of the Multiplicity Grouping Pattern

- Detects missing rows, extra rows, **and differing multiplicity counts**.
- With `GROUP BY`, `NULL` values are grouped together under standard SQL rules without requiring `a.col = b.col` join workarounds.
- Shows exact side-by-side counts for diagnosis.
- Extends to multi-column outputs by listing **all columns** in `SELECT` and `GROUP BY`.

### 5.2. Limitations

- Must preserve **exact columns, column order, data types, and meaning** across both branches.
- Non-groupable or non-comparable DBMS types require alternative handling.
- Large result sets can consume substantial memory/CPU during diffing; run on copies or authorized test datasets per policy.
- Database-level value equality does not guarantee identical metadata/client serialization; e.g., `NUMERIC` and `FLOAT` might look identical on sample rows while differing in precision.

Do not carelessly replace value checks with **hashes**: hashes carry collision risk, and string/NULL/type canonicalization can erase distinctions. Hashing can help narrow down suspect partitions, but conclusive equivalence requires comparing raw values or collision-aware handling.

## 6. Three Verification Layers: Schema, Aggregates, Row-by-Row

An optimization pipeline should verify equivalence across layers:

### Layer 1 — Output Structure

- Column count, column names, and column order.
- Data types and precision/scale.
- Nullability and timestamp/timezone formatting.
- Semantic definition of each column (e.g., `revenue_net` vs. `revenue_gross`).

If a rewrite changes `amount NUMERIC(12,2)` into `DOUBLE PRECISION`, sample numbers may compare equal while the decimal contract expected by the API is broken. Verify schema metadata alongside rows.

### Layer 2 — Aggregate Sanity Checks

For example:

```sql
SELECT
    COUNT(*) AS rows,
    COUNT(DISTINCT order_id) AS distinct_orders,
    COUNT(amount) AS rows_with_known_amount,
    COALESCE(SUM(amount), 0) AS total_amount
FROM demo_eq_orders
WHERE status = 'PAID'
  AND deleted_at IS NULL;
```

Aggregates catch obvious fanout or `NULL` shifts, yet two different row sets can happen to share the same `COUNT` and `SUM`. Matching `COUNT`/`SUM` is **a quick smoke signal, never final proof**.

### Layer 3 — Two-Way Multiset Comparison

Use `EXCEPT ALL` or multiplicity grouping as shown above. When a unique business key exists, you can also run a `FULL OUTER JOIN` on that key to pinpoint **exactly which rows changed values**—first verifying the key truly is unique so the diff join does not multiply rows further.

### 6.1. Key-Based Row Diff Example

Suppose both queries guarantee **exactly one row per `order_id`**:

```sql
WITH old_result AS (
    SELECT order_id, amount
    FROM demo_eq_orders
    WHERE status = 'PAID'
),
new_result AS (
    SELECT order_id, amount
    FROM demo_eq_orders
    WHERE status IN ('PAID')
)
SELECT
    o.order_id AS old_id,
    n.order_id AS new_id,
    o.amount AS old_amount,
    n.amount AS new_amount
FROM old_result AS o
FULL OUTER JOIN new_result AS n USING (order_id)
WHERE o.order_id IS NULL
   OR n.order_id IS NULL
   OR o.amount IS DISTINCT FROM n.amount;
```

PostgreSQL's `IS DISTINCT FROM` is **NULL-safe**: `NULL` compared with `NULL` is not distinct; `NULL` compared with a number is distinct. Using `o.amount <> n.amount` instead yields `UNKNOWN` when one side is `NULL`, which **silently misses changes**.

**Prerequisite:** `order_id` must be unique in **both outputs**. If one query duplicated `order_id` via a JOIN, `FULL OUTER JOIN` on the key multiplies rows further and obscures the diff. Check key uniqueness first.

## 7. NULL and Three-Valued Logic: Where Rewrites Silently Break

In SQL, predicates evaluate to **TRUE, FALSE, or UNKNOWN**. When `NULL` appears in `=`, `<>`, `<`, or `>` in ordinary predicates, the result is `UNKNOWN`; `WHERE` retains only rows evaluating to `TRUE`.

### 7.1. `= NULL` Is Not `IS NULL`

Wrong:

```sql
SELECT order_id
FROM demo_eq_orders
WHERE amount = NULL;
```

Right for finding rows with missing amount:

```sql
SELECT order_id
FROM demo_eq_orders
WHERE amount IS NULL;
-- Order 104.
```

### 7.2. `<> 0` Does Not Mean "Including NULL"

```sql
SELECT order_id
FROM demo_eq_orders
WHERE amount <> 0;
```

Rows with `amount IS NULL` are filtered out because the comparison evaluates to `UNKNOWN`. In PostgreSQL:

```sql
SELECT order_id
FROM demo_eq_orders
WHERE amount IS DISTINCT FROM 0;
```

retains rows where `amount` is `NULL` (`NULL` is treated as distinct from 0). Those are two different contracts.

### 7.3. `NOT IN` and `NOT EXISTS` Are Not Always Equivalent

Example:

```sql
SELECT 2 AS value
WHERE 2 NOT IN (1, NULL);
-- Returns no rows in PostgreSQL.
```

Because the list contains `NULL`, `2 NOT IN (1, NULL)` evaluates to `UNKNOWN`, not `TRUE`. By contrast:

```sql
SELECT 2 AS value
WHERE NOT EXISTS (
    SELECT 1
    FROM (VALUES (1), (NULL)) AS t(x)
    WHERE t.x = 2
);
-- Returns value 2.
```

checks whether any row **satisfies `t.x = 2`**. `NULL` does not satisfy it, so `NOT EXISTS` returns 2.

To rewrite `NOT IN` as `NOT EXISTS` validly, prove `NOT NULL` constraints and intended `NULL` semantics on **both the left expression and the subquery**, or write explicit `NULL`-handling conditions.

### 7.4. `COALESCE` Can Alter Semantics

```sql
WHERE amount > 0
```

is not equivalent to:

```sql
WHERE COALESCE(amount, 0) >= 0
```

The first excludes both 0 and `NULL`; the second keeps both 0 and `NULL`. Even if they produce similar outputs on a `NULL`-free test table, they are not logically equivalent.

## 8. COUNT, SUM, AVG: Subtle Differences Caused by NULL

Among valid `PAID` orders of active customers in tenant 10, there are **6 orders**, one of which has a `NULL` amount.

```sql
SELECT
    COUNT(*) AS paid_orders,
    COUNT(o.amount) AS paid_orders_with_amount,
    SUM(o.amount) AS paid_amount,
    AVG(o.amount) AS avg_known_amount
FROM demo_eq_orders AS o
JOIN demo_eq_customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = 10
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
  AND c.is_active = TRUE;
```

Result:

| Metric | Value |
| --- | ---: |
| `COUNT(*)` | 6 |
| `COUNT(o.amount)` | 5 |
| `SUM(o.amount)` | 560.00 |
| `AVG(o.amount)` | 112.00 |

`AVG(amount)` skips `NULL` in both numerator **and denominator**, giving 560 / 5 = 112, not 560 / 6.

### 8.1. Mistakenly Rewriting to `AVG(COALESCE(amount,0))`

```sql
AVG(COALESCE(o.amount, 0))
```

treats `NULL` as 0, yielding 560 / 6 ≈ 93.33. The two formulas are **not equivalent** unless `amount` is guaranteed `NOT NULL` or business rules define missing values as 0.

### 8.2. SUM Over an Empty Set

`SUM(amount)` returns `NULL` when there are no non-`NULL` values; `COUNT(*)` returns 0 on zero rows. Thus:

```sql
SUM(amount)
```

and:

```sql
COALESCE(SUM(amount), 0)
```

differ on empty or all-`NULL` groups. Choose based on whether "no data" means `NULL` or `0` in your contract.

### 8.3. COUNT(*) After LEFT JOIN

A customer with no orders still creates **one `NULL`-extended row** after a `LEFT JOIN`. `COUNT(*)` evaluates to 1, while `COUNT(o.order_id)` evaluates to 0. Swapping one for the other to "simplify the query" corrupts the report.

## 9. INNER JOIN and LEFT JOIN Are Not Interchangeable at Will

Suppose we need **every active customer** along with their count of valid `PAID` orders. Customer 7, who has no orders, must still appear.

Correct query:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count
FROM demo_eq_customers AS c
LEFT JOIN demo_eq_orders AS o
  ON o.customer_id = c.customer_id
 AND o.tenant_id = c.tenant_id
 AND o.status = 'PAID'
 AND o.deleted_at IS NULL
WHERE c.tenant_id = 10
  AND c.is_active = TRUE
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Customer 7 appears with `paid_order_count = 0`; the others show their respective counts.

### 9.1. Moving Predicates from ON to WHERE Changes Results

Buggy version:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count
FROM demo_eq_customers AS c
LEFT JOIN demo_eq_orders AS o
  ON o.customer_id = c.customer_id
 AND o.tenant_id = c.tenant_id
WHERE c.tenant_id = 10
  AND c.is_active = TRUE
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
GROUP BY c.customer_id, c.full_name;
```

For a customer with no orders, `o.status` is `NULL`, so `o.status='PAID'` evaluates to `UNKNOWN` and `WHERE` drops that row. The query no longer keeps all active customers.

For a customer who only has `PENDING` orders, the `LEFT JOIN` finds a matching row, and `WHERE` then eliminates it because its status is not `PAID`—nor does it recreate a `NULL`-extended row.

### 9.2. Understand the Exception, Don't Memorize a Shortcut

In an **`INNER JOIN`**, moving a predicate referencing only the right-side table between `ON` and `WHERE` normally preserves relational semantics under standard conditions. In an **`OUTER JOIN`**, `ON` decides **which rows match**, whereas `WHERE` filters **after `NULL`-extended rows are generated**.

Optimizers can push predicates down or simplify outer joins into inner joins only when **proven safe**, but SQL authors must never assume such rewrites are universally equivalent.

## 10. JOIN Fanout: Correct Rows, Multiplied Amounts

The detail table `demo_eq_items` contains:

```text
Order 101 -> 2 line items
Order 102 -> 1 line item
Order 105 -> 2 line items
```

A deceptively plausible query:

```sql
SELECT SUM(o.amount) AS paid_amount
FROM demo_eq_orders AS o
JOIN demo_eq_customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
JOIN demo_eq_items AS i
  ON i.order_id = o.order_id
WHERE o.tenant_id = 10
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
  AND c.is_active = TRUE;
```

This query is **not equivalent** to summing `orders`:

- Each item line duplicates the order-level `amount`.
- Order 101 has amount 100 and two lines, so 100 is added **twice**.
- Order 105 has amount 200 and two lines, so 200 is added **twice**.
- Orders with zero item lines vanish due to the `INNER JOIN`.

To sum order-level amounts, never join directly down to the **line-item** grain before summing `o.amount`.

### 10.1. Fixing by Preserving the Right Grain

If you specifically want **orders that have at least one item**, use `EXISTS`:

```sql
SELECT SUM(o.amount) AS paid_amount
FROM demo_eq_orders AS o
JOIN demo_eq_customers AS c
  ON c.customer_id = o.customer_id
 AND c.tenant_id = o.tenant_id
WHERE o.tenant_id = 10
  AND o.status = 'PAID'
  AND o.deleted_at IS NULL
  AND c.is_active = TRUE
  AND EXISTS (
      SELECT 1
      FROM demo_eq_items AS i
      WHERE i.order_id = o.order_id
  );
```

`EXISTS` never duplicates an order regardless of how many item lines it has. However, note that this query **only selects orders with items**, not all `PAID` orders—it matches the business requirement only if that condition is actually desired.

If you just want total `PAID` order amount, the simplest fix is **do not join `items` at all**.

### 10.2. Why Is `SUM(DISTINCT o.amount)` Not a General Fix?

Our dataset has multiple distinct valid orders sharing `amount=100`. `SUM(DISTINCT o.amount)` counts 100 only once even when it represents **several real orders**. To eliminate fanout, deduplicate or aggregate at the **`order_id` key**, never by monetary amount.

Standard solutions include:

- Using `EXISTS` for "has at least one line item" checks.
- Aggregating items down to **one row per order** before joining.
- Selecting distinct `order_id`s deliberately before summing order amounts.
- Enforcing cardinality with `UNIQUE`/`FK` constraints and verifying `COUNT(DISTINCT order_id)`.

## 11. DISTINCT, GROUP BY, and Window Functions

All three queries below may happen to return "one row per customer" on a small dataset, yet **they do not always select the same values**:

```sql
SELECT DISTINCT customer_id
FROM demo_eq_orders;
```

returns unique customer IDs without picking any specific order.

```sql
SELECT customer_id, MAX(created_at) AS latest_order_time
FROM demo_eq_orders
GROUP BY customer_id;
```

returns each customer's latest timestamp, without identifying which `order_id` tied at that timestamp.

```sql
SELECT customer_id, order_id, created_at
FROM (
    SELECT
        customer_id,
        order_id,
        created_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY created_at DESC, order_id DESC
        ) AS rn
    FROM demo_eq_orders
) AS ranked
WHERE rn = 1;
```

deterministically selects **one specific order per customer** ordered by timestamp then `order_id`. That is a different contract from `MAX(created_at)` alone.

### 11.1. ROW_NUMBER, RANK, and DENSE_RANK

When two orders share the same `created_at`:

- `ROW_NUMBER()` assigns 1, 2..., but **without a tie-breaker which row receives 1 can be non-deterministic**.
- `RANK()` gives tied rows the same rank and leaves gaps in subsequent ranks.
- `DENSE_RANK()` gives tied rows the same rank with no gaps.

Changing `ROW_NUMBER() = 1` to `RANK() = 1` can return **multiple rows per customer** on ties.

### 11.2. PostgreSQL DISTINCT ON

```sql
SELECT DISTINCT ON (customer_id)
    customer_id, order_id, created_at
FROM demo_eq_orders
ORDER BY customer_id, created_at DESC, order_id DESC;
```

This PostgreSQL syntax selects **the first row per group** based on `ORDER BY`. It is equivalent to `ROW_NUMBER() ... WHERE rn=1` when the partition keys, ordering criteria, deterministic tie-breakers, and column semantics all match.

Do not copy `DISTINCT ON` to SQL Server or MySQL as standard SQL; verify equivalence per dialect.

## 12. ORDER BY: Execution Plans Promise No Default Order

A query such as:

```sql
SELECT order_id, amount
FROM demo_eq_orders
WHERE status = 'PAID';
```

**carries no guaranteed output order in SQL**. Before adding an index, PostgreSQL may scan the table sequentially in heap order; after adding an index, it may pick an index scan and return rows in a different order.

Two results with the same multiset but different row order are **not necessarily an optimizer bug**. Usually the bug is that the application relied on an undeclared order.

### 12.1. `ORDER BY` on Non-Unique Columns Alone

```sql
SELECT order_id, created_at
FROM demo_eq_orders
ORDER BY created_at DESC
LIMIT 3;
```

If multiple rows share the same `created_at` right at the `LIMIT` boundary, SQL has no tie-breaker to dictate which tied rows come first. A plan change can alter page contents even though every row satisfies the `ORDER BY`.

Add a unique key tie-breaker:

```sql
SELECT order_id, created_at
FROM demo_eq_orders
ORDER BY created_at DESC, order_id DESC
LIMIT 3;
```

When `order_id` is unique, the full sort order is deterministic over **a fixed snapshot**. Still, under concurrent `INSERT`/`DELETE` operations between page requests, `OFFSET` pagination can shift rows across pages.

### 12.2. LIMIT/OFFSET Must Keep the Same Contract

```sql
ORDER BY created_at DESC, order_id DESC
LIMIT 20 OFFSET 20
```

is not equivalent to:

```sql
ORDER BY order_id DESC
LIMIT 20 OFFSET 20
```

even if an index exists on `order_id`. Changing the sort order just to run faster **changes the business result**.

### 12.3. Keyset Pagination

A common pattern for chronological paging:

```sql
SELECT order_id, created_at
FROM demo_eq_orders
WHERE (created_at, order_id)
    < (TIMESTAMPTZ '2026-10-05 09:00:00+07', 109)
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

This PostgreSQL tuple comparison implements cursor paging over two `NOT NULL` columns. It is often much faster and steadier than `OFFSET`, yet **not identical in every respect** to `OFFSET` page N when underlying rows mutate. Define your pagination contract explicitly regarding inserts, deletes, and sort-key updates.

## 13. Predicate Pushdown: Account for Outer Joins and NULLs

**Predicate pushdown** moves filter conditions closer to the data source to shrink intermediate rows. Optimizers perform this automatically in many cases, though not every placement is semantically equivalent.

### 13.1. Filtering the Inner Side of an INNER JOIN

```sql
SELECT o.order_id, c.full_name
FROM demo_eq_orders AS o
JOIN demo_eq_customers AS c
  ON o.customer_id = c.customer_id
WHERE c.is_active = TRUE;
```

In a regular `INNER JOIN`, moving `c.is_active = TRUE` into `ON`:

```sql
JOIN demo_eq_customers AS c
  ON o.customer_id = c.customer_id
 AND c.is_active = TRUE
```

preserves the result set under standard semantics. Never generalize that rule to `LEFT JOIN`.

### 13.2. LEFT JOIN Must Preserve Unmatched Rows

To return **every active customer even with zero `PAID` orders**, the order's `PAID` filter must remain inside `ON`, as shown in Section 9. Pushing it into `WHERE` drops customers without matching orders.

### 13.3. Predicates Before GROUP BY Affect Input Cardinality

Applying `status='PAID'` **before `GROUP BY`** changes which rows enter aggregation. Turning a `WHERE` filter into `HAVING` on grouped results without preserving the expression changes semantics.

For example:

```sql
SELECT customer_id, COUNT(*) AS paid_count
FROM demo_eq_orders
WHERE status = 'PAID'
GROUP BY customer_id;
```

differs from:

```sql
SELECT customer_id, COUNT(*) AS all_count
FROM demo_eq_orders
GROUP BY customer_id
HAVING COUNT(*) > 0;
```

The latter counts **all statuses**, merely excluding empty groups (which wouldn't appear anyway). Never treat `HAVING` as a generic substitute for `WHERE`.

## 14. WHERE, HAVING, and FILTER in Aggregates

Suppose you want one row per active customer showing their `PAID` order count and total amount, still keeping customers with zero orders.

PostgreSQL:

```sql
SELECT
    c.customer_id,
    COUNT(o.order_id) FILTER (
        WHERE o.status = 'PAID'
          AND o.deleted_at IS NULL
    ) AS paid_count,
    COALESCE(
        SUM(o.amount) FILTER (
            WHERE o.status = 'PAID'
              AND o.deleted_at IS NULL
        ),
        0
    ) AS paid_amount
FROM demo_eq_customers AS c
LEFT JOIN demo_eq_orders AS o
  ON o.customer_id = c.customer_id
 AND o.tenant_id = c.tenant_id
WHERE c.tenant_id = 10
  AND c.is_active = TRUE
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Compare with `CASE`:

```sql
COUNT(CASE
    WHEN o.status = 'PAID' AND o.deleted_at IS NULL
    THEN o.order_id
END)
```

and:

```sql
SUM(CASE
    WHEN o.status = 'PAID' AND o.deleted_at IS NULL
    THEN o.amount
END)
```

Often these behave identically to `FILTER`, **but check `NULL`s and `ELSE` branches carefully**.

### 14.1. `SUM(CASE ... ELSE 0 END)` Differs When No Group Rows Match

```sql
SUM(CASE WHEN predicate THEN amount ELSE 0 END)
```

returns `0` when the group exists even if no rows satisfy the predicate, whereas:

```sql
SUM(amount) FILTER (WHERE predicate)
```

returns `NULL`. If `0` is required, wrap with `COALESCE` explicitly after confirming the intended behavior. Never swap one for the other purely for plan aesthetics without testing empty matches.

### 14.2. Conditional Counting

```sql
COUNT(*) FILTER (WHERE status = 'PAID')
```

counts all `PAID` rows, while:

```sql
COUNT(amount) FILTER (WHERE status = 'PAID')
```

counts only `PAID` rows whose `amount` is **non-`NULL`**. They differ on order 104.

## 15. Date/Time Predicates: Boundaries and Timezones

A common rewrite turns:

```sql
WHERE created_at::DATE = DATE '2026-10-01'
```

into:

```sql
WHERE created_at >= TIMESTAMPTZ '2026-10-01 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-10-02 00:00:00+07'
```

The two forms are **equivalent only if** the session timezone used when evaluating `created_at::DATE` matches the `+07` offset used to construct the bounds. In PostgreSQL, casting `TIMESTAMPTZ` to `DATE` depends on the session timezone; if the session runs in UTC, timestamps near midnight land on a different calendar day.

### 15.1. Prefer Half-Open Intervals for Date Queries

Given a well-defined timezone day boundary:

```sql
created_at >= :start_instant
AND created_at < :next_day_start_instant
```

defines the interval **[start, next_day_start)**. This pattern is much friendlier to timestamp indexes than casting the column, provided the start/end instants match business **timezone and DST rules**.

### 15.2. BETWEEN Has Inclusive Bounds

```sql
created_at BETWEEN :start AND :end
```

includes **both endpoints**. If `end` is midnight of the following day, `BETWEEN` includes an event occurring right at `00:00` of that next day. Never rewrite `< :end` into `<= :end` without checking boundary cases.

### 15.3. Date, Timestamp, and Clock Functions

Time functions like `CURRENT_TIMESTAMP`, `clock_timestamp()`, and `NOW()` have different evaluation rules across DBMSs and transactions. A rewrite that evaluates a clock function repeatedly or shifts it across query blocks can alter results if it depends on wall-clock timing.

When verifying equivalence, **pin an explicit `:as_of` parameter** from the application or a single CTE if a fixed business instant is desired, rather than letting each query read "now" independently.

## 16. Data Types: Casts Can Change Numerical Results

Consider integer division:

```sql
SELECT 1 / 2 AS integer_division;
```

In PostgreSQL, with integer operands, integer division yields **0**. Casting to numeric:

```sql
SELECT 1::NUMERIC / 2 AS decimal_division;
```

yields **0.5**. A rewrite that drops `::NUMERIC` to "avoid casting" corrupts ratios.

### 16.1. Exact Decimal vs. Floating Point

`NUMERIC`/`DECIMAL` represents exact base-10 decimals, whereas `REAL`/`DOUBLE PRECISION` uses binary floating point. For monetary totals, `SUM` or `AVG` across different numeric types can diverge due to rounding or binary precision artifacts.

Refactoring to:

```sql
SUM(amount::DOUBLE PRECISION)
```

cannot be assumed strictly equivalent to:

```sql
SUM(amount)
```

when the API contract requires exact decimal arithmetic.

### 16.2. Overflow and Return Types

Result types of `COUNT`, `SUM`, multiplication, `CASE`, and `UNION` depend on the DBMS and input types. A rewrite may trigger integer overflow or silently reduce precision even while returning identical values on tiny sample rows.

Verify **output schema types** and large boundary values—not just a handful of small numbers.

## 17. Collation and Strings: Not Every Name Comparison Behaves Alike

Two databases or columns with different collations compare case, diacritics, and Unicode differently. For example:

```sql
WHERE lower(email) = lower(:email)
```

is not universally equivalent to:

```sql
WHERE email = :email
```

unless collations, constraints, and normalization rules enforce case insensitivity.

### 17.1. DISTINCT and GROUP BY Depend on Equality Semantics

When a collation treats two strings as equal, `DISTINCT`, `GROUP BY`, and sort order reflect that equality rule. Switching to an index with a different collation or expression must still respect the business comparison contract.

### 17.2. Unicode Normalization

Visually identical strings can be encoded as composed vs. decomposed Unicode sequences. Depending on DBMS and collation, they may compare equal or unequal. Do not assume `LOWER` handles full Unicode normalization.

### 17.3. NULL vs. Empty String

In Oracle, empty strings behave like `NULL` in many contexts; PostgreSQL, MySQL, and SQL Server normally distinguish `NULL` from `''`. Any string-related rewrite must be verified **against the target dialect**.

## 18. Logical Transformations That Require Side Conditions

SQL optimization is not merely swapping keywords; many rewrites are valid only under **data constraints**.

### 18.1. Dropping a JOIN Because "No Columns from the Joined Table Are Used"

Consider:

```sql
SELECT o.order_id
FROM demo_eq_orders AS o
JOIN demo_eq_customers AS c
  ON c.customer_id = o.customer_id;
```

Dropping the JOIN and selecting `o.order_id` directly is equivalent **only if** every order matches exactly one valid customer and the JOIN imposes no extra filter. In our schema, `customer_id` is `NOT NULL` with a foreign key to `customers.customer_id` (`PRIMARY KEY`), so that assumption holds here.

However, if `customers` were multi-versioned, or the JOIN filtered `c.is_active`, dropping the JOIN changes the result.

### 18.2. INNER JOIN with a Lookup Table Can Multiply Rows

If the lookup join column is not `UNIQUE`, one order can match multiple lookup rows. Dropping that JOIN or converting it to `EXISTS` lowers row counts. To justify such a rewrite, you must know the **multiplicity** of the relationship.

### 18.3. Rewriting OR as UNION ALL

```sql
WHERE status = 'PAID' OR amount >= 100
```

is not automatically equivalent to:

```sql
SELECT ... WHERE status = 'PAID'
UNION ALL
SELECT ... WHERE amount >= 100
```

because an order that is both `PAID` and has `amount >= 100` appears **twice** in `UNION ALL`. Switching to `UNION` to deduplicate might accidentally collapse distinct business rows that share identical projected columns. You must construct **mutually exclusive** branches or deduplicate safely by primary key and multiplicity.

### 18.4. Rewriting LEFT JOIN as INNER JOIN

This is valid only when you can prove **every left-side row has a match** satisfying the entire `ON` clause and the contract does not need unmatched rows preserved. A foreign key guarantees existence of the parent row, yet an additional status, active, or timestamp predicate on the right table can still cause rows not to match.

### 18.5. Moving Conditions from HAVING to WHERE

A predicate filtering directly on a **`GROUP BY` key column** can often be pushed into `WHERE`. However, aggregate predicates such as `HAVING COUNT(*) >= 2` cannot be pushed into row-level `WHERE`. Always check whether moving a condition changes **which rows enter the aggregate**.

## 19. Non-Deterministic Functions and Volatile Data

Some queries use:

- `random()`
- `clock_timestamp()`
- UUID generators
- User-defined functions with side effects
- Reads of external or session-dependent state
- Expressions whose outcome changes if evaluation order shifts

For example:

```sql
SELECT random() AS sample_value;
```

Two consecutive runs return different values; simple equality cannot declare a rewrite broken. DBMSs classify functions by **volatility/determinism** so planners know which transformations are safe.

### 19.1. Pin Volatile Parameters When Possible

When business logic needs an `as_of` timestamp, pass it as an explicit constant parameter. When randomized sampling is intended, validate **distributions and sampling contracts** rather than asserting identical per-row picks.

### 19.2. LIMIT and Volatile Functions

Reordering `LIMIT` relative to an expensive or volatile function changes how many times the function is invoked, its results, or its side effects. Never allow "pushing `LIMIT` down" solely because the plan looks faster without confirming semantics.

### 19.3. SELECT Is Not Always Side-Effect Free

A `SELECT` can invoke a side-effecting function, acquire row locks via `FOR UPDATE`, or advance a sequence (`nextval`). Whenever running `EXPLAIN ANALYZE` or executing both old and new queries to compare results, **remember that the SQL actually runs**.

## 20. Consistent Snapshots During Comparison

If execution proceeds as:

```text
T0: Query A -> 1000 rows
T1: another transaction INSERT/COMMITs 5 rows
T2: Query B -> 1005 rows
```

you cannot blame the 5-row difference on Query B.

### 20.1. Comparing Two CTEs Inside One Statement

Under PostgreSQL `READ COMMITTED`, a single `SELECT` statement sees a consistent snapshot across its reads, making the single-statement `WITH old_result, new_result` template practical. If either CTE calls volatile functions or causes side effects, analyze separately.

### 20.2. A READ ONLY REPEATABLE READ Transaction

When results must be collected across multiple statements:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

-- Run old query, record result.
-- Run new query, record result.
-- Compare within the same snapshot per PostgreSQL rules.

COMMIT;
```

Both statements must execute on **the same connection and transaction**. Opening `BEGIN` on connection A does not cause connection B to share A's snapshot.

### 20.3. Do Not Hold Long Snapshots in Production

In PostgreSQL, long-running transactions pin old MVCC row versions, blocking `VACUUM` and hurting performance. If diffing two queries takes hours, use an authorized data copy, staging environment, or offline snapshot procedure rather than holding transactions open on live production databases.

### 20.4. Distinguish Changed Data from Changed Plans

Execution plans change with statistics, indexes, parameters, memory settings, cardinality estimates, and DBMS versions. If output changes because live rows were inserted or deleted, that is an **input change**, not a plan defect.

## 21. "Indexes Make It Faster" Comes After the Correctness Gate

Indexes change **how rows are located**; they are not supposed to alter the row set returned by a purely deterministic `SELECT`. Still, adding an index can cause:

- The planner to switch from sequential scan to index scan.
- Unordered row output (**without `ORDER BY`**) to shift.
- A different join plan, exposing application bugs that secretly depended on accidental ordering.
- A rewritten query meant to hit the index while accidentally dropping a filter or altering a JOIN.

### 21.1. Example Index Creation

In the PostgreSQL lab:

```sql
CREATE INDEX idx_demo_eq_paid_active
ON demo_eq_orders (tenant_id, customer_id, created_at DESC)
WHERE status = 'PAID'
  AND deleted_at IS NULL;
```

This index covers only orders with `status='PAID'` and `deleted_at IS NULL`. It **does not enforce** `c.is_active` from the customers table and does not choose the right revenue metric. An index speeds up access; **the query definition still governs the answer**.

### 21.2. Expression Indexes Must Preserve Semantics Too

If a query filters on `lower(email)`, creating an expression index on `lower(email)` speeds up that exact predicate. Changing the query to compare raw `email` just to hit another index alters case-sensitivity and collation semantics.

### 21.3. Partial / Filtered Indexes

PostgreSQL supports partial indexes via `WHERE predicate`. SQL Server offers filtered indexes. MySQL lacks the same general partial-index syntax and uses expression indexes or generated columns in some cases. When translating across dialects, preserve **predicate semantics** and verify query equivalence rather than copying syntax blindly.

## 22. Run EXPLAIN Only After Results Are Equivalent

In PostgreSQL:

```sql
EXPLAIN
SELECT order_id, customer_id, amount
FROM demo_eq_orders
WHERE tenant_id = 10
  AND status = 'PAID'
  AND deleted_at IS NULL;
```

`EXPLAIN` without `ANALYZE` displays the **predicted** plan—showing nodes like Seq Scan, Index Scan, Bitmap Heap Scan, Hash Join, Nested Loop, Sort, Aggregate, plus estimated cost and row counts.

When ready to measure real execution in an appropriate environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, customer_id, amount
FROM demo_eq_orders
WHERE tenant_id = 10
  AND status = 'PAID'
  AND deleted_at IS NULL;
```

The output reports:

- **Actual time** per plan node.
- **Actual rows / loops**.
- **Buffers** read/hit per engine accounting.
- **Planning Time** and **Execution Time**.
- Divergence between **estimated rows** and **actual rows**.

### 22.1. Do Not Mistake a Fast Plan for a Correct Query

If a rewrite drops `c.is_active`, it reads fewer tables and finishes sooner, yet includes orders from archived customers. No matter how clean `EXPLAIN` looks, the rewrite is **invalid** when the contract specifies active customers.

### 22.2. EXPLAIN ANALYZE Actually Executes the Statement

For a pure `SELECT`, that is usually fine in a test environment. For `UPDATE`, `DELETE`, or `INSERT`, `EXPLAIN ANALYZE` **executes the DML**; wrap test runs in a transaction with `ROLLBACK` and watch for non-transactional side effects.

Never blindly run `EXPLAIN ANALYZE DELETE ...` in production assuming it merely prints a plan.

### 22.3. Tiny Lab Data Does Not Validate Real-World Index Behavior

With 10 orders, PostgreSQL may choose a Seq Scan because it is cheaper than an index scan; that proves nothing about whether the index is helpful on 100 million orders. Performance tuning requires representative data volumes and statistics, plus repeated measurements to account for cache warmup and noise.

## 23. Optimization Workflow with a Correctness Gate

A disciplined workflow has six stages:

### Stage 1 — Specify Requirements

Write down explicitly:

```text
Input:
  tenant_id = ...
  date range = [start, end)
  status and active condition = ...

Output:
  Does each row represent an order? customer? or order-item?
  Columns, types, NULL semantics
  Is ORDER BY / pagination required?
  Should Count/Sum/AVG include soft-deleted records?
  As-of snapshot or latest data?
```

Without knowing what one row represents, you cannot tell whether a join that multiplies rows is right or wrong.

### Stage 2 — Preserve the Original Query as Baseline

Save the original SQL, parameters, schema version, session settings, and test state. Do not simultaneously alter the baseline query, test data, and configuration, or you lose your reference point.

### Stage 3 — Design an Edge-Case Test Suite

Your test data should cover:

- `NULL` values in key columns.
- Duplicate business values, with and without unique keys.
- Unmatched parent rows with zero child rows.
- 1:N child rows triggering fanout.
- Soft-deleted, inactive, and cross-tenant rows.
- Boundary timestamps, including timezones and DST if relevant.
- Empty groups, zero/negative amounts, and large numbers.
- Ties on `ORDER BY` columns and `LIMIT`/`OFFSET` page boundaries.

### Stage 4 — Compare Output Sets

- Verify output schema metadata.
- Check `COUNT`, `COUNT(DISTINCT ...)`, and control sums.
- Run two-way `EXCEPT ALL` or multiplicity grouping.
- For ordered outputs, check `ORDER BY` and tie-breakers.
- Use consistent snapshots/isolation where required.
- Add tests on authorized representative data.

### Stage 5 — Measure Plans Only After Correctness Passes

- Run `EXPLAIN`, then `EXPLAIN (ANALYZE, BUFFERS)` in a safe environment.
- Inspect execution time, actual rows/loops, buffers, sort/hash spills, and resource consumption.
- Test plan stability across varying parameters, cardinalities, and statistics.
- Measure end-to-end latency if the application fetches large result sets over the network.

### Stage 6 — Deploy with Monitoring and Rollback

- Roll out after equivalence and regression suites pass.
- Monitor row counts/metrics in production where authorized, without logging PII.
- Watch latency, timeouts, CPU/I/O, error rates, and plan regressions.
- Keep a quick path back to the baseline query or feature flag if outputs or KPIs diverge.

Never ship a rewrite just because one unrepresentative `EXPLAIN ANALYZE` run looked faster.

## 24. Rules for Proving JOIN Rewrites via Keys and Constraints

Before changing a JOIN, check:

1. Does the right-side table have a **`UNIQUE` or `PRIMARY KEY`** on the exact JOIN columns?
2. Does the left-side table have a `FOREIGN KEY` and is the FK column **`NOT NULL`**?
3. Are there extra conditions (`active`, `deleted_at`, effective dates, tenant) that can cause rows not to match?
4. Can the right table hold **multiple valid rows** (history / SCD Type 2)?
5. Is the join `INNER` or `LEFT`/`RIGHT`/`FULL`?
6. Do downstream `GROUP BY`, `DISTINCT`, `LIMIT`, or window functions depend on multiplicity?

### 24.1. One-to-Many Example

`demo_eq_orders.order_id` is a `PRIMARY KEY`, yet `demo_eq_items.order_id` is not `UNIQUE` because one order has many items. An `INNER JOIN` from orders to items expands one order into multiple rows. Even if `SELECT` projects only `o.order_id`, the output still **contains duplicate `order_id`s**.

### 24.2. An FK Does Not Equal an Unconditional INNER JOIN

An FK only guarantees physical referential existence per its constraint definition. If you also have:

```sql
AND c.is_active = TRUE
```

then orders of inactive customers fail to match even with a valid FK. Dropping the `customers` JOIN solely because an FK exists **silently removes that business filter**.

### 24.3. Versioned Lookups

If a pricing table holds multiple historical versions:

```text
product_id, valid_from, valid_to, price
```

joining on `product_id` alone multiplies rows. You must join with effective-date bounds and verify intervals do not overlap. Whether the optimizer picks a Hash Join or Nested Loop never repairs a missing join condition.

## 25. Equivalence Capabilities Across DBMSs

| Feature | PostgreSQL | SQL Server | MySQL | SQLite | Oracle |
| --- | --- | --- | --- | --- | --- |
| Set `EXCEPT` | Yes | Yes | Version-dependent | Yes | `MINUS` / `EXCEPT` depending on version |
| `EXCEPT ALL` | Yes | Not standard cross-version syntax | Version/limit dependent | Not standard cross-version syntax | Version-dependent |
| `FULL OUTER JOIN` | Yes | Yes | Workaround needed if unsupported | Version-dependent | Yes |
| `IS DISTINCT FROM` | Yes | Yes in modern versions | NULL-safe `<=>` operator | Yes in modern versions | Version-dependent |
| Partial/filtered index | Partial index | Filtered index | Different mechanism (expression/generated cols) | Partial index | Expression/function-based workarounds |
| `EXPLAIN` | `EXPLAIN` / `ANALYZE` | Execution Plan / `SHOWPLAN` | `EXPLAIN` / `EXPLAIN ANALYZE` by version | `EXPLAIN QUERY PLAN` | `EXPLAIN PLAN` / `DBMS_XPLAN` |
| Bag diffing method | Two-way `EXCEPT ALL` | Grouped counts or alternatives | Grouped counts | Grouped counts | Grouped counts or version features |

This table gives a conceptual orientation and **does not claim any given syntax works on every release**. Verify operator names, `EXCEPT ALL` support, NULL-safe equality, data types, collations, and query hints for your exact DBMS version.

### 25.1. SQL Server: Multiset Comparison

Where `EXCEPT ALL` is unavailable, use the tagged-count pattern:

```sql
WITH tagged AS (
    SELECT key_col, value_col, 'OLD' AS src FROM old_result
    UNION ALL
    SELECT key_col, value_col, 'NEW' AS src FROM new_result
),
counts AS (
    SELECT
        key_col, value_col,
        SUM(CASE WHEN src='OLD' THEN 1 ELSE 0 END) AS old_count,
        SUM(CASE WHEN src='NEW' THEN 1 ELSE 0 END) AS new_count
    FROM tagged
    GROUP BY key_col, value_col
)
SELECT *
FROM counts
WHERE old_count <> new_count;
```

Here `old_result` and `new_result` are **placeholder CTEs** representing the two queries under comparison. Ensure matching data types and collations; non-groupable types require a separate strategy.

### 25.2. MySQL: NULL-Safe Equality

MySQL provides `<=>` for NULL-safe equality in supported versions rather than PostgreSQL's `IS DISTINCT FROM`. Meanwhile, comparing multiplicities via `GROUP BY` avoids needing per-column NULL-safe join predicates altogether.

### 25.3. SQLite: EXPLAIN QUERY PLAN

SQLite's `EXPLAIN QUERY PLAN` reports access paths such as `SCAN`/`SEARCH` and which index is used; it does not provide PostgreSQL-style `EXPLAIN (ANALYZE, BUFFERS)` telemetry. Correctness checks must still verify SQLite's specific type affinity, `NULL`, and collation rules.

### 25.4. Oracle: MINUS, NULLs, and Data Types

Oracle traditionally uses `MINUS` for set difference, with newer releases also supporting `EXCEPT`. Support for `ALL` variants and `NULL` behavior varies by version. Additionally, Oracle treats empty strings `''` as `NULL` in many contexts—never copy PostgreSQL test assumptions blindly to Oracle without accounting for this.

## 26. Common Mistakes When Comparing Before/After Optimization

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Checking only execution time | A broken query can be very fast | Enforce correctness gate before `EXPLAIN` |
| Comparing only `COUNT(*)` | Two completely different sets can match counts | Compare multisets and values |
| Comparing only `SUM(amount)` | Errors can cancel out; fanout hides | Diff by keys and bag multiplicity |
| Using `EXCEPT` without `ALL` | Misses differing duplicate counts | Use two-way `EXCEPT ALL` or grouped counts |
| Checking only one direction (`A - B`) | Misses extra rows present in B | Always verify both directions |
| Testing only on clean data | Misses `NULL`, duplicate, and orphan bugs | Include sharp-corner edge cases |
| Confusing `COUNT(*)` with `COUNT(col)` | `NULL` shifts counts | Define exact metric semantics |
| Changing `AVG(x)` to `AVG(COALESCE(x,0))` | Changes the denominator | Preserve `NULL` semantics |
| Pushing `ON` predicates to `WHERE` in `LEFT JOIN` | Drops unmatched left-side rows | Verify outer join semantics |
| Summing after a 1:N JOIN | Inflates totals by child row count | Preserve grain or pre-aggregate |
| Masking fanout with `SUM(DISTINCT amount)` | Collapses distinct orders sharing an amount | Deduplicate by business key |
| Rewriting `UNION ALL` to `UNION` | Drops legitimate duplicate rows | Prove whether duplicates can exist |
| Rewriting `OR` to overlapping `UNION ALL` | Duplicates rows matching both branches | Make branches disjoint |
| Rewriting `NOT IN` to `NOT EXISTS` without checking `NULL`s | Changes filter outcome | Prove `NOT NULL` or handle `NULL`s explicitly |
| Dropping a JOIN due to FK while active filter remains | Exposes inactive rows | Inspect every predicate on the joined table |
| Using `LIMIT` without `ORDER BY` | Page output shifts with execution plan | Specify deterministic ordering with tie-breaker |
| Sorting on a non-unique column | Ties destabilize pagination | Append a unique tie-breaker key |
| Diffing across two different snapshots | Live writes create false diffs | Run in the same statement or snapshot transaction |
| Changing `< end` to `<= end` | Includes boundary timestamp rows | Use half-open intervals and boundary tests |
| Casting `TIMESTAMPTZ` to `DATE` ignoring timezone | Shifts dates near midnight | Fix timezone and explicit instants |
| Dropping decimal casts | Triggers integer division or precision loss | Check output types and scale |
| Removing `LOWER` or switching collation | Alters string equality | Verify normalization rules |
| Comparing hashes without raw inspection | Collisions/encoding can hide diffs | Use hashes only for coarse filtering |
| Running `EXPLAIN ANALYZE` on DML in production | Mutates live data | Use test databases or rolled-back transactions |
| Testing only on 10 rows | Does not predict large-scale plans | Benchmark representative scale after correctness |
| Dropping tenant/soft-delete predicates | Faster query, leaked or corrupted data | Lock down output scope in the contract |

## 27. Practice Exercises

All exercises use `demo_eq_customers`, `demo_eq_orders`, and `demo_eq_items` from Section 2. Run them within the same PostgreSQL session because the tables are `TEMP`. Most exercises require no data edits.

### Exercise 1 — Stating the Result Contract

Write in plain words the contract for "non-soft-deleted `PAID` orders of active customers in tenant 10": what does each row represent, which columns are included, how many rows are expected, and is a `NULL` amount allowed?

### Exercise 2 — Multiset vs. Set

Compare `SELECT amount` for orders 101 and 102 with `SELECT DISTINCT amount`. How many rows does each return? Why does `DISTINCT` change the meaning even though both rows have amount 100?

### Exercise 3 — EXCEPT Misses Duplicates

Let A contain both orders with amount 100, and B contain one order with amount 100. Run `A EXCEPT B` and `B EXCEPT A`. Then run two-way `EXCEPT ALL`. Which catches the multiplicity difference?

### Exercise 4 — GROUP BY Multiplicity Pattern

Create a `tagged` CTE with `OLD`/`NEW` labels, `UNION ALL` both sides, and `GROUP BY amount`. Write a `HAVING` or `WHERE` clause on the counts showing A appears twice and B once.

### Exercise 5 — NULL-Safe Comparison

Build two CTEs sharing an `order_id`, with `amount` set to `NULL` on one side and `0` on the other. Why does `a.amount <> b.amount` fail to catch the difference? Use PostgreSQL's `IS DISTINCT FROM` instead.

### Exercise 6 — COUNT and AVG

Compute the count of active-customer `PAID` orders, `COUNT(amount)`, `SUM(amount)`, and `AVG(amount)`. Why are the answers 6, 5, 560.00, and 112.00 respectively? What changes if `AVG` becomes `AVG(COALESCE(amount, 0))`?

### Exercise 7 — Customers Without Orders

`LEFT JOIN` active customers with non-deleted `PAID` orders, keeping order filters inside `ON`. Why does customer 7 show 0 orders? Does customer 7 disappear if `o.status='PAID'` moves to `WHERE`?

### Exercise 8 — LEFT JOIN and COUNT(*)

For customer 7, compare `COUNT(*)` and `COUNT(o.order_id)` after the `LEFT JOIN`. Which metric accurately reports real order count?

### Exercise 9 — JOIN Fanout

Join order 101 with `demo_eq_items`. How many rows are returned? What is `SUM(o.amount)`? Why is 200 not order 101's actual total?

### Exercise 10 — DISTINCT Cannot Fix Fanout

Multiple valid orders share `amount=100`. If you write `SUM(DISTINCT amount)`, which valid revenue gets dropped? Propose a way to preserve one row per order via `order_id`.

### Exercise 11 — OR vs. UNION ALL

Compare `status='PAID' OR amount>=100` against `UNION ALL` of the two predicates. Which orders fall into both branches? How do you rewrite the `UNION ALL` branches so they are mutually exclusive?

### Exercise 12 — NOT IN vs. NOT EXISTS

Execute both examples from Section 7.3 with `NULL` in the list. Why does `2 NOT IN (1, NULL)` fail to evaluate to `TRUE` while `NOT EXISTS` returns 2? What assumption is needed to make the rewrite safe?

### Exercise 13 — ORDER BY and LIMIT

Orders 101 and 102 share the same `created_at`. Write a query picking customer 1's latest order using `ROW_NUMBER`. Why is `order_id DESC` needed to pick the same row deterministically on a fixed snapshot?

### Exercise 14 — ROW_NUMBER vs. RANK

Rank each customer's orders by `created_at DESC` without a tie-breaker. Compare filtering `ROW_NUMBER = 1` vs. `RANK = 1` for customer 1; how can the row counts differ?

### Exercise 15 — DISTINCT ON

Write a PostgreSQL query using `DISTINCT ON (customer_id)` to fetch each customer's latest order with `ORDER BY customer_id, created_at DESC, order_id DESC`. Compare it against `ROW_NUMBER` with the same ordering.

### Exercise 16 — Date Boundaries

Compare `created_at::DATE` against a `[start, end)` range defined in `+07`. If the PostgreSQL session timezone is UTC, why can results differ near midnight? Propose properly computed UTC instants as parameters.

### Exercise 17 — BETWEEN vs. Half-Open Intervals

Does an event at exactly `00:00` of the next day satisfy `BETWEEN start AND next_day_start`? Does it satisfy `created_at < next_day_start`? Explain the boundary rules.

### Exercise 18 — Type Semantics

Compare `SELECT 1/2` with `SELECT 1::NUMERIC/2` in PostgreSQL. Why can dropping a cast alter report ratios?

### Exercise 19 — Two-Way Diff Check

Take the reference query from Section 2.1. Write an alternative version using a CTE to pre-filter orders before joining customers. Verify with two-way `EXCEPT ALL` that both produce the same bag.

### Exercise 20 — Dropping a Required Filter

In your rewrite from Exercise 19, deliberately drop `c.is_active`. Use two-way `EXCEPT ALL` to see which extra order appears. Why doesn't faster execution justify that discrepancy?

### Exercise 21 — Snapshot Isolation

Suppose concurrent requests `INSERT` and `COMMIT` new orders between two query runs. How do you distinguish data drift from a rewrite bug? Write a `REPEATABLE READ READ ONLY` transaction to run the comparison.

### Exercise 22 — Index Then EXPLAIN

Create index `idx_demo_eq_paid_active` from Section 21 and compare `EXPLAIN` before and after for active non-deleted `PAID` orders. Why might a 10-row table still choose a Seq Scan? Does index usage prove query correctness?

### Exercise 23 — JOIN Plans

Write two equivalent customer/order queries and inspect how `EXPLAIN` shifts join strategies. Explain why Hash Join and Nested Loop can emit the same bag while offering no row-order guarantee without `ORDER BY`.

### Exercise 24 — Finance Reporting and Soft Deletes

Suppose historical revenue reports must include orders from inactive customers. Is the active-customer reference query still right for that report? Redefine the contract and explain why dropping `is_active` is right for this report yet wrong for an active-customer API.

### Exercise 25 — End-to-End Verification Plan

You are tasked with optimizing a 5-million-row query involving multiple JOINs and `LIMIT` pagination. Design a verification plan covering:

1. Result contract: grain, types, `NULL`s, tenant, active status, sort order.
2. Edge-case test data covering duplicates, `NULL`s, unmatched rows, fanout, and ties.
3. Two-way multiset diffing and output schema verification.
4. Consistent snapshots and handling of volatile functions.
5. `EXPLAIN`/`ANALYZE`, actual rows, loops, buffers, and representative benchmarks.
6. Production monitoring and rollback plan if outputs diverge.

## 28. Checklist Before Accepting a SQL Optimization

### Contract

- [ ] Does each row represent the intended business grain?
- [ ] Are column count, names, data types, and `NULL` semantics unchanged?
- [ ] Are tenant, active status, soft-delete, and effective-time filters intact?
- [ ] Are `ORDER BY` and pagination tie-breakers specified if required?
- [ ] Do aggregates preserve denominators, `NULL` handling, and empty groups?

### Equivalence

- [ ] Were both queries executed on the same snapshot and equivalent conditions?
- [ ] Were `COUNT` and `SUM` checked as quick sanity indicators?
- [ ] Was **multiset** diffing run in both directions, not just set or count checks?
- [ ] Did tests cover duplicates, `NULL`s, unmatched outer joins, fanout, boundaries, and ties?
- [ ] Were differences in data types, collations, timezones, and volatile functions checked?

### Performance

- [ ] Did the query pass the correctness gate before measuring `EXPLAIN`/`ANALYZE`?
- [ ] Does the query use suitable indexes for predicates and `ORDER BY`?
- [ ] Are there major mismatches between estimated rows and actual rows?
- [ ] Have join order, sorting, aggregation, spills, buffers, and memory been inspected?
- [ ] Do benchmark data and parameters reflect real production workloads?

### Rollout

- [ ] Are permanent regression tests added?
- [ ] Are post-deploy row counts/KPIs monitored safely without exposing sensitive data?
- [ ] Is there a feature flag or rollback path?
- [ ] Are DBMS version, collation, isolation level, and schema constraints verified?

## 29. Mental Model Diagram

```text
               SLOW ORIGINAL QUERY
                        |
                        v
            Define the result contract
              grain, NULL, duplicates,
              scope, types, ORDER BY
                        |
                        v
          Choose rewrite / index / strategy
                        |
                        v
             Same snapshot and edge cases
                        |
                        v
              Compare output schemas
                        |
                        v
        Two-way EXCEPT ALL / group counts
                        |
            +-----------+------------+
            |                        |
        Different                Equivalent
            |                        |
            v                        v
   STOP: find the root cause    EXPLAIN / ANALYZE
   NULL, JOIN, bag, type,            |
   ORDER BY, time bounds             v
                              Benchmark workload
                                     |
                                     v
                            Deploy with monitoring
                                     |
                                     v
                               Regression tests
```

## 30. Conclusion

**Result equivalence is a prerequisite for query optimization.** SQL operates under **multiset (bag)** semantics by default, so two queries returning the same `DISTINCT` set do not necessarily preserve row multiplicities. `NULL`s, `LEFT JOIN`s, 1:N relationships, aggregates, `GROUP BY`, `DISTINCT`, `LIMIT`/`ORDER BY`, numeric types, collations, timezones, and non-deterministic functions are all places where rewrites can silently corrupt results without throwing syntax errors.

A reliable optimization process starts with **an explicit result contract and schema assumptions**, runs both queries over **the same snapshot**, performs **two-way verification via `EXCEPT ALL` or `GROUP BY` multiplicity counts**, and inspects column types and sort order where needed. Only after clearing the correctness gate should you examine `EXPLAIN`, indexes, join strategies, estimated vs. actual rows, and runtime metrics.

The ultimate goal is not merely shaving milliseconds off a query, but **delivering the exact right data at lower cost**. A clean execution plan cannot fix a wrong query; an equivalence check that accounts for multiplicity, `NULL`s, snapshots, and business boundaries turns optimization from "hoping the output didn't change" into a verifiable, safely operated engineering improvement.

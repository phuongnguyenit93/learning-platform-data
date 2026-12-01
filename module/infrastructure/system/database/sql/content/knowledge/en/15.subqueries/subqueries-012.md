# Testing Subqueries with Empty Inputs, Multiple Rows, and Duplicates

A *subquery* can work flawlessly on a few clean test rows yet return wrong results as soon as production data changes. The scenarios most often overlooked are:

- **Empty input:** the subquery returns zero rows.
- **Single row:** the easy case, usually tested first by learners.
- **Multiple rows:** a subquery used as a single value may raise an error, whereas `IN` or `EXISTS` handles multiple rows naturally.
- **Duplicates:** `IN` and `EXISTS` usually ignore multiplicity, while `JOIN`, `COUNT`, and `SUM` can alter row counts or aggregate totals.
- **`NULL` values:** one row containing `NULL` behaves differently from zero rows, especially with `NOT IN`.

These are not mere "edge cases." They directly determine whether queries finding customers without orders, filtering qualifying transactions, summing amounts, and picking a single related record produce right or wrong results.

This lesson shows how to build a **deliberate test dataset**, predict outcomes under SQL semantics, and write queries aligned with the row counts a subquery can return. Hands-on examples primarily use **PostgreSQL**; notable differences in MySQL, SQL Server, Oracle, and SQLite are called out explicitly.

## 1. Three Dimensions to Check for Every Subquery

Before writing SQL containing a subquery, inspect three dimensions:

| Dimension | Question to answer | Example |
| --- | --- | --- |
| **Cardinality (row count)** | Can the subquery return 0, 1, or many rows? | A customer may have 0 or 5 orders. |
| **Column count / result shape** | Does the slot accept a single value, one column of many rows, or a multi-column table? | `SELECT (SELECT amount ...)` requires one value; `FROM (SELECT ...)` acts as a table source. |
| **Duplicates and missing values** | Can multiple rows share the same comparison value? Can `NULL` appear? | A customer has two orders with the same `amount`; `customer_id` on an order may be `NULL`. |

Overlooking any of these three dimensions leads to very different bugs:

- **Runtime error:** a subquery in a scalar position returns multiple rows.
- **Unexpected empty output:** `NOT IN` encounters a `NULL` in the right-hand set.
- **Row multiplication:** using `JOIN` when only an existence check was needed.
- **Inflated totals:** joining a detail table before aggregating a parent-level metric.
- **Unstable row selection:** using `LIMIT 1` without a deterministic sort order.

### 1.1. What Do "Duplicates" Mean in Query Results?

Here **duplicates** refer to **repeated rows or repeated values in SQL query results**, not copying files or backing up a database.

Example:

```text
Subquery returns:
customer_id
-----------
1
1
2
2
2
```

The set of **distinct values** is `{1, 2}`, yet the actual result has **5 rows**.

In SQL, an ordinary query result has **bag/multiset** semantics: the same value can appear multiple times. Only `DISTINCT` or `UNION` deduplicates in their respective contexts.

Therefore, inspect **row count**, **distinct value count**, and **`NULL` row count** separately.

## 2. Subquery Types and Row-Count Expectations

Not every subquery shares the same cardinality contract.

| Usage / position | Valid row counts | What to verify |
| --- | --- | --- |
| Scalar subquery: `(SELECT one_column ...)` in `SELECT` or compared with `=` | 0 or 1; more than 1 usually fails | 0 rows → `NULL`; 1 row → value; many rows → error in most DBMSs |
| `x IN (SELECT one_column ...)` | 0, 1, or many | Whether matches exist, whether `NULL` exists, and that duplicates do not alter truthiness |
| `x NOT IN (SELECT one_column ...)` | 0, 1, or many | Watch especially for `NULL` inside the subquery |
| `EXISTS (SELECT ...)` | 0, 1, or many | Asks only whether **at least one row** exists |
| `NOT EXISTS (SELECT ...)` | 0, 1, or many | Asks only whether **zero rows** exist |
| `x op ANY (SELECT ...)` | 0, 1, or many | Comparison operator and three-valued logic |
| `x op ALL (SELECT ...)` | 0, 1, or many | Every comparison must hold; empty set is a special case |
| Derived table in `FROM (SELECT ...) AS t` | 0, 1, or many rows; can have many columns | Output participates in `JOIN` or downstream logic as a relation |
| Correlated subquery | Row count **varies per outer row** | Must test outer rows with 0, 1, and N matches—not just one sample case |

Key point: **the row count SQL allows depends on where the subquery is used**. Never judge a subquery solely by "running it standalone and seeing it return rows."

## 3. Building a Sample Dataset Covering All Cases

Examples use two tables:

- `demo_customers`: four customers.
- `demo_orders`: orders including multi-order customers, duplicate values, and one row with an unassigned customer ID.

Run in **PostgreSQL inside a test database**:

```sql
CREATE TABLE demo_customers (
    customer_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(100) NOT NULL
);

CREATE TABLE demo_orders (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NULL
        REFERENCES demo_customers(customer_id),
    order_status VARCHAR(20) NOT NULL,
    amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO demo_customers (customer_id, customer_name)
VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dung');

INSERT INTO demo_orders (order_id, customer_id, order_status, amount)
VALUES
    (101, 1, 'PAID',    500),
    (102, 1, 'NEW',     200),
    (103, 1, 'NEW',     200),
    (104, 2, 'PAID',    800),
    (105, 2, 'PAID',    800),
    (106, 3, 'NEW',     300),
    (107, NULL, 'REVIEW', 100);
```

**Customers table:**

| customer_id | customer_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dung |

**Orders table:**

| order_id | customer_id | order_status | amount |
| ---: | ---: | --- | ---: |
| 101 | 1 | PAID | 500 |
| 102 | 1 | NEW | 200 |
| 103 | 1 | NEW | 200 |
| 104 | 2 | PAID | 800 |
| 105 | 2 | PAID | 800 |
| 106 | 3 | NEW | 300 |
| 107 | `NULL` | REVIEW | 100 |

`demo_orders` has `order_id` as primary key, so **no two orders share an `order_id`**. Yet:

```sql
SELECT customer_id
FROM demo_orders
ORDER BY order_id;
```

returns:

```text
1, 1, 1, 2, 2, 3, NULL
```

meaning there are **duplicate `customer_id` values**. There are also orders with duplicate `amount`:

- Both `102` and `103` have amount `200`.
- Both `104` and `105` have amount `800`.

### 3.1. Test Case Matrix

| Customer | Matching orders | Characteristics |
| --- | ---: | --- |
| An (`1`) | 3 | Multiple rows; two orders share amount `200` |
| Bình (`2`) | 2 | Multiple rows; both orders share amount `800` |
| Chi (`3`) | 1 | Exactly one row |
| Dung (`4`) | 0 | Empty input |
| Order row `107` | `NULL` customer ID | `NULL` case in subquery result |

This dataset ensures a single correlated subquery encounters **0, 1, 2, and 3 rows** within one SQL execution.

## 4. Testing the Subquery Before Nesting It

An intuitive way to inspect a subquery is running the inner query standalone for a sample value.

For example, An's orders:

```sql
SELECT order_id, amount
FROM demo_orders
WHERE customer_id = 1
ORDER BY order_id;
```

Result:

| order_id | amount |
| ---: | ---: |
| 101 | 500 |
| 102 | 200 |
| 103 | 200 |

Change `customer_id = 1` to `3` and it returns one row; change it to `4` and it returns zero rows.

### 4.1. Verifying Row Count, Distinct Count, and NULL Count

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(DISTINCT customer_id) AS distinct_customer_count,
    COUNT(customer_id) AS non_null_customer_count,
    SUM(
        CASE WHEN customer_id IS NULL THEN 1 ELSE 0 END
    ) AS null_customer_count
FROM demo_orders;
```

Result:

| row_count | distinct_customer_count | non_null_customer_count | null_customer_count |
| ---: | ---: | ---: | ---: |
| 7 | 3 | 6 | 1 |

Explanation:

- `COUNT(*) = 7` because there are seven order rows.
- `COUNT(DISTINCT customer_id) = 3` because there are three distinct known IDs: `1`, `2`, and `3`.
- `COUNT(customer_id) = 6` because `COUNT(column)` skips `NULL`.
- One order has `customer_id IS NULL`.

These metrics describe **different properties** of the output. `COUNT(DISTINCT ...)` cannot substitute for `COUNT(*)` when checking how many rows a scalar subquery will return.

### 4.2. Keeping Experiments Independent

When testing boundary cases, isolate each case with its own query and predicted result:

```sql
-- Zero rows
SELECT order_id
FROM demo_orders
WHERE customer_id = 4;

-- One row
SELECT order_id
FROM demo_orders
WHERE customer_id = 3;

-- Multiple rows
SELECT order_id
FROM demo_orders
WHERE customer_id = 1;

-- Multiple identical values
SELECT amount
FROM demo_orders
WHERE customer_id = 2;
```

This tests **cardinality** cleanly without assuming production data already exhibits every case.

## 5. Scalar Subqueries: Zero Rows Returns NULL

A **scalar subquery** uses a query as a **single value** inside an expression.

Example:

```sql
SELECT (
    SELECT amount
    FROM demo_orders
    WHERE order_id = 101
) AS selected_amount;
```

Because primary key `order_id = 101` pinpoints one order, the result is:

| selected_amount |
| ---: |
| 500 |

### 5.1. When No Row Is Found

```sql
SELECT (
    SELECT amount
    FROM demo_orders
    WHERE order_id = 999
) AS selected_amount;
```

The result is **one row with `selected_amount = NULL`**, not an empty zero-row result set.

| selected_amount |
| --- |
| `NULL` |

Distinguish clearly:

- The **subquery** returned **0 rows**.
- The **outer query** still returns one row whose scalar expression evaluated to **`NULL`**.

Also distinguish this from a subquery **returning one row whose selected value is `NULL`**: in a scalar context, both produce `NULL`, so you need a separate check if you must distinguish existence from missing values.

### 5.2. Testing Across Every Customer

Looking up by a single order's primary key never hits multi-row issues. Filtering by `customer_id`, however:

```sql
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT o.amount
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS one_order_amount
FROM demo_customers AS c
ORDER BY c.customer_id;
```

is **unsafe** in PostgreSQL because An has three orders and Bình has two. Their scalar subqueries return **more than one row**.

Never conclude that because Dung has zero orders (or Chi has one), the scalar subquery is "always valid." Always check cardinality across **every kind of outer row**.

## 6. Multi-Row Scalar Subqueries: Error or First Row?

This query fails in PostgreSQL:

```sql
-- PostgreSQL: error because the scalar subquery returns 3 rows.
SELECT (
    SELECT amount
    FROM demo_orders
    WHERE customer_id = 1
) AS ambiguous_amount;
```

PostgreSQL typically reports:

```text
more than one row returned by a subquery used as an expression
```

Other DBMSs such as MySQL, SQL Server, and Oracle also raise an error when a scalar subquery returns multiple rows.

**Important exception:** SQLite typically takes the **first row** of a multi-row scalar subquery. Consequently, the same SQL may not error on SQLite, yet **still fails to define a deterministic selection** without ordering. Never rely on SQLite's behavior for cross-DBMS code.

### 6.1. One Row Differs from One Distinct Value

Inspect Bình's two orders:

```sql
SELECT amount
FROM demo_orders
WHERE customer_id = 2;
```

Result:

```text
800
800
```

There are **two rows**, even though there is only **one distinct value**. Scalar subqueries in DBMSs enforcing at-most-one-row still treat this as **multiple rows** and raise an error.

You cannot argue "both rows have the same value so scalar use is fine."

### 6.2. DISTINCT Can Reduce Row Count, Yet Changes the Problem

```sql
SELECT (
    SELECT DISTINCT amount
    FROM demo_orders
    WHERE customer_id = 2
) AS one_distinct_amount;
-- 800 in PostgreSQL: after DISTINCT, the subquery has only 1 row.
```

For Bình, `DISTINCT` collapses two `800`s into one row. Yet for An:

```sql
SELECT DISTINCT amount
FROM demo_orders
WHERE customer_id = 1;
-- 500 and 200: still 2 rows.
```

Hence `DISTINCT` **does not guarantee scalar safety for all rows**. More importantly, it changes the question from "pick one row" to "pick the unique distinct value." Use it only if that is truly the business rule.

## 7. Picking One Row Intentionally: ORDER BY and LIMIT

If the business wants the **order with the largest ID** per customer, state the ordering rule and limit to one row:

```sql
-- PostgreSQL/MySQL/SQLite
SELECT
    c.customer_id,
    c.customer_name,
    (
        SELECT o.amount
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
        ORDER BY o.order_id DESC
        LIMIT 1
    ) AS amount_of_highest_order_id
FROM demo_customers AS c
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name | amount_of_highest_order_id |
| ---: | --- | ---: |
| 1 | An | 200 |
| 2 | Bình | 800 |
| 3 | Chi | 300 |
| 4 | Dung | `NULL` |

Because `order_id` is the primary key, `ORDER BY order_id DESC` uniquely identifies the highest-ID order per group.

### 7.1. LIMIT 1 Without ORDER BY Is Not Enough

```sql
SELECT (
    SELECT amount
    FROM demo_orders
    WHERE customer_id = 1
    LIMIT 1
);
```

This caps rows at one, avoiding the multi-row error, yet **never specifies which row**. Since An has `500`, `200`, and `200`, the output could be `500` or `200` depending on physical scan order and query plan.

`LIMIT 1` controls **how many rows**; `ORDER BY` controls **which row**.

### 7.2. Use Aggregate Functions When You Want an Aggregate Metric

If the goal is **maximum order amount**, you do not need to pick a specific order row:

```sql
SELECT
    c.customer_id,
    (
        SELECT MAX(o.amount)
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS max_order_amount
FROM demo_customers AS c
ORDER BY c.customer_id;
```

Result:

| customer_id | max_order_amount |
| ---: | ---: |
| 1 | 500 |
| 2 | 800 |
| 3 | 300 |
| 4 | `NULL` |

Ungrouped `MAX` returns **one aggregate row** per customer, even with zero orders (where the value is `NULL`).

Still, `MAX(amount)` returns only the **maximum amount**, not the order ID when multiple orders tie at that amount. If you need the order ID, use ordered row selection with a tie-breaker or a window function.

### 7.3. Top-1 Dialect Variations

| DBMS | Common pattern |
| --- | --- |
| PostgreSQL, MySQL, SQLite | `ORDER BY ... LIMIT 1` |
| SQL Server | `SELECT TOP (1) ... ORDER BY ...` |
| Oracle 12c+ | `ORDER BY ... FETCH FIRST 1 ROW ONLY` |

Syntax differs across engines, while the test case stays the same: **exactly one row picked when many match, and zero rows (scalar `NULL`) when none match**.

## 8. EXISTS: Caring Only Whether Any Row Exists

`EXISTS (subquery)` returns:

- `TRUE` when the subquery returns **at least one row**.
- `FALSE` when the subquery returns **zero rows**.

`EXISTS` itself never evaluates to `UNKNOWN`.

Example finding customers who have placed orders:

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |

Dung is omitted because the correlated subquery for `customer_id = 4` returns zero rows.

### 8.1. Duplicates Do Not Multiply EXISTS Output

For An, the subquery matches **three orders**, yet `EXISTS` returns a single boolean `TRUE`. An appears **once** because `EXISTS` acts as a filter predicate rather than joining all three child rows into the outer output.

Likewise, Bình has two orders yet appears once.

### 8.2. Do SELECT 1 and SELECT NULL Differ Inside EXISTS?

`EXISTS` tests **row existence**, not selected column values.

```sql
SELECT EXISTS (
    SELECT NULL
) AS has_row;
-- PostgreSQL: TRUE, because SELECT NULL produces one row.
```

Conversely:

```sql
SELECT EXISTS (
    SELECT NULL
    WHERE 1 = 0
) AS has_row;
-- FALSE, because zero rows are returned.
```

Therefore:

```sql
EXISTS (SELECT 1 FROM demo_orders WHERE ...)
```

and:

```sql
EXISTS (SELECT NULL FROM demo_orders WHERE ...)
```

have identical **row-existence** semantics given the same `FROM` and `WHERE`.

### 8.3. DISTINCT Is Usually Unnecessary Inside EXISTS

```sql
WHERE EXISTS (
    SELECT DISTINCT o.customer_id
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

When you only need existence of at least one row, inner `DISTINCT` does not alter `TRUE`/`FALSE`. The cleaner form is:

```sql
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

Similarly, `ORDER BY` is unnecessary for existence checks unless paired with a clause that actually alters row presence.

## 9. NOT EXISTS: Testing the Zero-Row Case

`NOT EXISTS` returns `TRUE` when the **subquery has zero matching rows**.

```sql
SELECT
    c.customer_id,
    c.customer_name
FROM demo_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result:

| customer_id | customer_name |
| ---: | --- |
| 4 | Dung |

Duplicates in the orders table **have no effect**: whether An has one, three, or a hundred orders, `NOT EXISTS` is still `FALSE` for An.

### 9.1. Does NULL in the Child Table "Poison" NOT EXISTS?

`demo_orders` contains `order_id = 107` with `customer_id = NULL`. Yet the correlation predicate:

```sql
o.customer_id = c.customer_id
```

is never `TRUE` for that `NULL` row against any known customer ID. That row produces no match, so Dung is still properly identified as having no orders.

That is the core contrast against `NOT IN` when the right-hand set contains `NULL`.

### 9.2. EXISTS Is Not Necessarily Faster Than JOIN in Every Case

A DBMS can optimize `EXISTS` as a *semi-join* and `NOT EXISTS` as an *anti-join*. Actual execution plans depend on indexes, statistics, and predicates.

Choose `EXISTS`/`NOT EXISTS` for **existence or non-existence questions** because the semantics are crystal clear; then measure performance if needed.

## 10. IN with Empty Inputs, Multiple Rows, and Duplicate Values

`x IN (subquery)` checks whether `x` equals **at least one value** returned by the subquery, under SQL's three-valued logic.

Example:

```sql
SELECT c.customer_id, c.customer_name
FROM demo_customers AS c
WHERE c.customer_id IN (
    SELECT o.customer_id
    FROM demo_orders AS o
)
ORDER BY c.customer_id;
```

Result: **An, Bình, Chi**.

The subquery emits:

```text
1, 1, 1, 2, 2, 3, NULL
```

Yet `IN` does not turn An into three rows or Bình into two rows. An outer customer row is kept once if its `IN` check evaluates to `TRUE`.

### 10.1. Duplicates Do Not Change IN Results

Compare:

```sql
WHERE c.customer_id IN (
    SELECT customer_id FROM demo_orders
)
```

and:

```sql
WHERE c.customer_id IN (
    SELECT DISTINCT customer_id FROM demo_orders
)
```

Here both select the exact same three customers. `DISTINCT` only shortens the conceptual value list; duplicate values never alter `IN`'s truthiness.

Do not assume adding `DISTINCT` automatically speeds up the query. Optimizers handle membership deduplication on their own when appropriate.

### 10.2. Empty Input Makes IN Return FALSE

```sql
SELECT
    1 IN (
        SELECT customer_id
        FROM demo_orders
        WHERE 1 = 0
    ) AS in_empty;
-- FALSE.
```

With no elements in the right-hand set to match, the result is `FALSE`.

Even when the left-hand value is `NULL`, if the right-hand set is **truly empty**:

```sql
-- PostgreSQL
SELECT
    NULL::integer IN (
        SELECT customer_id
        FROM demo_orders
        WHERE 1 = 0
    ) AS null_in_empty;
-- FALSE.
```

**Never confuse an empty subquery with a subquery returning one `NULL` row.** They yield different outcomes across many operators.

### 10.3. IN with a Set Containing NULL

```sql
SELECT
    2 IN (1, NULL) AS a,
    1 IN (1, NULL) AS b;
```

Result:

| Expression | Result |
| --- | --- |
| `2 IN (1, NULL)` | `UNKNOWN` (displayed as `NULL`) |
| `1 IN (1, NULL)` | `TRUE` |

Why:

```text
2 IN (1, NULL)
⇔ (2 = 1) OR (2 = NULL)
⇔ FALSE OR UNKNOWN
⇔ UNKNOWN
```

When a concrete element equals `x`, `IN` still returns `TRUE`. When no known element equals `x` and `NULL` is present, the result is `UNKNOWN`.

In `WHERE`, only `TRUE` rows survive; both `FALSE` and `UNKNOWN` are dropped.

## 11. NOT IN: Where NULL Is Far More Dangerous Than Duplicates

`NOT IN` is the negation of set membership:

```sql
x NOT IN (a, b, c)
```

is semantically equivalent to:

```sql
x <> a AND x <> b AND x <> c
```

A single `NULL` in that list turns the whole conjunction into `UNKNOWN` whenever no known element matches `x`.

### 11.1. A Query That Looks Right Yet Returns Empty

Suppose you want customers without orders:

```sql
SELECT c.customer_id, c.customer_name
FROM demo_customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM demo_orders AS o
)
ORDER BY c.customer_id;
```

**Result: zero rows.**

Even though Dung clearly has no orders. The cause is that the subquery returns `1,1,1,2,2,3,NULL`.

For Dung:

```text
4 NOT IN (1, 1, 1, 2, 2, 3, NULL)
⇔ (4<>1) AND ... AND (4<>3) AND (4<>NULL)
⇔ TRUE AND ... AND TRUE AND UNKNOWN
⇔ UNKNOWN
```

`WHERE` drops `UNKNOWN`. Customers whose IDs appear in the set get `NOT IN = FALSE`. The overall output is empty.

### 11.2. Adding DISTINCT Does Not Fix the NULL Trap

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE c.customer_id NOT IN (
    SELECT DISTINCT o.customer_id
    FROM demo_orders AS o
);
```

The subquery becomes `1,2,3,NULL`. `NULL` **is still there**, so Dung is still dropped.

**Removing duplicates and handling `NULL` are two completely different problems.**

### 11.3. Option 1: Filter NULL When Business Rules Permit

```sql
SELECT c.customer_id, c.customer_name
FROM demo_customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM demo_orders AS o
    WHERE o.customer_id IS NOT NULL
)
ORDER BY c.customer_id;
```

Result: Dung (`4`).

This works cleanly here because `demo_customers.customer_id` is a primary key (**cannot be `NULL`**), and orders lacking a customer ID are explicitly excluded from customer-ID matching.

### 11.4. Option 2: Use NOT EXISTS

```sql
SELECT c.customer_id, c.customer_name
FROM demo_customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Also returns Dung (`4`), unaffected by the order row with `customer_id = NULL`.

When the intent is **no related record exists**, `NOT EXISTS` states it more cleanly. Note that if the left-hand column can also be `NULL`, you must decide whether rows missing a key should count as "no matching record."

### 11.5. Empty Set: NOT IN Returns TRUE

```sql
SELECT
    4 NOT IN (
        SELECT customer_id
        FROM demo_orders
        WHERE 1 = 0
    ) AS not_in_empty;
-- TRUE.
```

This holds even when the left-hand value is `NULL` and the right-hand set is empty:

```sql
-- PostgreSQL
SELECT
    NULL::integer NOT IN (
        SELECT customer_id
        FROM demo_orders
        WHERE 1 = 0
    ) AS null_not_in_empty;
-- TRUE.
```

**Summary table to remember:**

| Right-hand set | `4 IN (...)` | `4 NOT IN (...)` |
| --- | --- | --- |
| Zero rows | `FALSE` | `TRUE` |
| One `NULL` row | `UNKNOWN` | `UNKNOWN` |
| `1,2,3` | `FALSE` | `TRUE` |
| `1,2,3,NULL` | `UNKNOWN` | `UNKNOWN` |
| `4,4,NULL` | `TRUE` | `FALSE` |

Repeating `4` changes nothing; **the presence of `NULL`** is what changes the outcome.

## 12. ANY, SOME, and ALL on Empty Subqueries

Beyond `IN`, SQL has quantified set comparisons:

```sql
x > ANY (SELECT ...)
x >= ALL (SELECT ...)
x = SOME (SELECT ...)
```

In DBMSs supporting this syntax:

- `ANY` or `SOME` means **at least one comparison holds**.
- `ALL` means **every comparison holds**.

On an **empty set**:

- `x op ANY (empty)` → `FALSE`.
- `x op ALL (empty)` → `TRUE`.

PostgreSQL example:

```sql
SELECT
    500 > ANY (
        SELECT amount FROM demo_orders WHERE 1 = 0
    ) AS any_empty,
    500 > ALL (
        SELECT amount FROM demo_orders WHERE 1 = 0
    ) AS all_empty;
-- any_empty = FALSE
-- all_empty = TRUE
```

### 12.1. Why Is ALL Over an Empty Set TRUE?

No element exists to falsify `x > value`. Under universal quantification, "true for every element of the empty set" is **vacuous truth**.

This easily causes bugs if an application asks:

> "Is 500 greater than every order of this customer, **and does the customer have at least one order**?"

`500 > ALL (subquery)` alone returns `TRUE` when the customer **has zero orders**. If business rules require at least one order, add an existence guard:

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
AND 500 > ALL (
    SELECT o.amount
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

On the sample data, this returns Chi (`3`), because only Chi has orders and every order amount is below 500. An has a 500 order, Bình has two 800 orders, and Dung has no orders.

### 12.2. ANY and ALL with Duplicate Values

Example:

```sql
SELECT
    800 = ANY (
        SELECT amount
        FROM demo_orders
        WHERE customer_id = 2
    ) AS has_amount_800,
    800 = ALL (
        SELECT amount
        FROM demo_orders
        WHERE customer_id = 2
    ) AS every_amount_800;
```

Bình has two orders both with `amount = 800`, so both expressions return `TRUE`.

Repeating an existing value **does not alter the logical result** of `ANY`/`ALL` as long as distinct values and `NULL` presence stay unchanged. Still, duplicates do affect counts, sums, and ordinary joins.

### 12.3. NULL in ANY/ALL

For non-empty sets, comparing against `NULL` can yield `UNKNOWN`:

- `ANY`: if any comparison is `TRUE`, returns `TRUE`; if none is `TRUE` and at least one is `UNKNOWN`, returns `UNKNOWN`.
- `ALL`: if any comparison is `FALSE`, returns `FALSE`; if none is `FALSE` and at least one is `UNKNOWN`, returns `UNKNOWN`.

Example:

```sql
SELECT
    5 > ANY (
        SELECT v
        FROM (VALUES (NULL::integer)) AS t(v)
    ) AS any_one_null,
    5 > ALL (
        SELECT v
        FROM (VALUES (NULL::integer)) AS t(v)
    ) AS all_one_null;
-- Both expressions evaluate to UNKNOWN/NULL.
```

Hence in tests, always separate an **empty set** from a **single-row `NULL` set**.

## 13. Duplicates Multiply JOIN Output, Never EXISTS

To find customers who have placed orders, both queries below look plausible.

**Approach A — EXISTS:**

```sql
SELECT c.customer_id, c.customer_name
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: **3 rows**, An, Bình, and Chi once each.

**Approach B — INNER JOIN:**

```sql
SELECT c.customer_id, c.customer_name
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | customer_name |
| ---: | --- |
| 1 | An |
| 1 | An |
| 1 | An |
| 2 | Bình |
| 2 | Bình |
| 3 | Chi |

**6 rows**: An three times, Bình twice, Chi once.

This is not a `JOIN` bug. `JOIN` did its job: **one output row per matching pair**. The bug happens when someone uses `JOIN` to express "at least one row exists" without accounting for row multiplication.

### 13.1. Adding DISTINCT to JOIN Can Yield the Same Customer List

```sql
SELECT DISTINCT c.customer_id, c.customer_name
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id;
```

In this simple case, output shrinks back to the same three customers as `EXISTS`.

Yet adding `DISTINCT` does not make both forms **always equivalent** in complex queries. If `SELECT` also outputs `o.order_id`, every order differs, so `DISTINCT` can no longer collapse rows to one per customer.

Nor should you use `DISTINCT` to paper over row multiplication inside an aggregate before fixing the data grain.

### 13.2. LEFT JOIN Keeps Orderless Customers While Still Multiplying Multi-Order Customers

```sql
SELECT c.customer_id, o.order_id
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result includes:

- An: three rows.
- Bình: two rows.
- Chi: one row.
- Dung: one row with `order_id = NULL`.

Total **7 rows**. Order `107` (`customer_id = NULL`) matches no customer key, so it contributes no `JOIN` row here.

### 13.3. COUNT(*) vs. COUNT(o.order_id) After LEFT JOIN

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows,
    COUNT(o.order_id) AS order_count
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

Result:

| customer_id | joined_rows | order_count |
| ---: | ---: | ---: |
| 1 | 3 | 3 |
| 2 | 2 | 2 |
| 3 | 1 | 1 |
| 4 | 1 | 0 |

For Dung, `LEFT JOIN` creates **one placeholder row** with `NULL` on the orders side. `COUNT(*)` counts that placeholder row as 1; `COUNT(o.order_id)` counts only non-`NULL` order keys, returning 0.

This demonstrates why **joined row count** differs from **actual child record count**.

## 14. Aggregates and Duplicates: When Does SUM Go Wrong?

`demo_orders` has two orders for Bình, each `800`. Summing Bình's order amounts:

```sql
SELECT
    COUNT(*) AS order_count,
    SUM(amount) AS total_amount
FROM demo_orders
WHERE customer_id = 2;
```

Result:

| order_count | total_amount |
| ---: | ---: |
| 2 | 1600 |

Two distinct `order_id`s happen to share amount `800`, yet both are **real transactions**; the accurate total includes both.

### 14.1. SUM(DISTINCT amount) Can Be Business-Wrong

```sql
SELECT
    SUM(DISTINCT amount) AS distinct_amount_sum
FROM demo_orders
WHERE customer_id = 2;
-- 800, not 1600.
```

`DISTINCT` strips the second `800`, even though those are **two distinct orders**. `SUM(DISTINCT amount)` returns 800 while real revenue is 1600.

This is a classic mistake when using `DISTINCT` as a "band-aid" for a row-multiplying join. Always identify the **record's primary identifier** first, then aggregate at the proper grain.

### 14.2. Joining Multiple Child Tables Cross-Multiplies Rows

Suppose a customer has:

- Three orders.
- Two shipping addresses.

Joining `customers` to both `orders` and `addresses` on customer ID creates **3 × 2 = 6 rows** for that customer. Summing `orders.amount` over the joined result counts every order twice.

The safe pattern is **pre-aggregating each child table to at most one row per parent key**, then joining the aggregated results:

```sql
WITH order_totals AS (
    SELECT
        customer_id,
        COUNT(*) AS order_count,
        SUM(amount) AS total_amount
    FROM demo_orders
    WHERE customer_id IS NOT NULL
    GROUP BY customer_id
)
SELECT
    c.customer_id,
    c.customer_name,
    COALESCE(t.order_count, 0) AS order_count,
    COALESCE(t.total_amount, 0) AS total_amount
FROM demo_customers AS c
LEFT JOIN order_totals AS t
    ON t.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Result:

| customer_id | order_count | total_amount |
| ---: | ---: | ---: |
| 1 | 3 | 900 |
| 2 | 2 | 1600 |
| 3 | 1 | 300 |
| 4 | 0 | 0 |

The `order_totals` CTE produces at most one row per non-`NULL` `customer_id`, preventing multiplication when joined to customers.

### 14.3. Counting Orders Differs from Counting Distinct Amounts

```sql
SELECT
    customer_id,
    COUNT(*) AS number_of_orders,
    COUNT(DISTINCT amount) AS number_of_distinct_amounts
FROM demo_orders
WHERE customer_id IS NOT NULL
GROUP BY customer_id
ORDER BY customer_id;
```

Result:

| customer_id | number_of_orders | number_of_distinct_amounts |
| ---: | ---: | ---: |
| 1 | 3 | 2 |
| 2 | 2 | 1 |
| 3 | 1 | 1 |

These two metrics answer **two different questions**. When testing subqueries with duplicates, always state **which column has duplicates** rather than saying vaguely that "data repeats."

## 15. Aggregate Subqueries on Empty Inputs

An aggregate query without `GROUP BY` is a critical case: it normally **returns one row** even when zero source rows match the filter.

Example:

```sql
SELECT
    c.customer_id,
    (
        SELECT COUNT(*)
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS order_count,
    (
        SELECT SUM(o.amount)
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
    ) AS total_amount
FROM demo_customers AS c
ORDER BY c.customer_id;
```

Result:

| customer_id | order_count | total_amount |
| ---: | ---: | ---: |
| 1 | 3 | 900 |
| 2 | 2 | 1600 |
| 3 | 1 | 300 |
| 4 | 0 | `NULL` |

For Dung:

- `COUNT(*)` returns **0**, inside one aggregate result row.
- `SUM(amount)` returns **`NULL`**, also inside one aggregate result row.

`SUM` does not turn into 0 automatically. If reporting rules dictate "customer without orders → total 0," write it explicitly:

```sql
COALESCE((
    SELECT SUM(o.amount)
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
), 0) AS total_amount
```

### 15.1. With GROUP BY, Empty Input Produces Zero Rows

Compare two subqueries:

**A — Aggregate without GROUP BY:**

```sql
SELECT COUNT(*) AS count_value
FROM demo_orders
WHERE customer_id = 4;
-- One row, count_value = 0.
```

**B — Aggregate with GROUP BY:**

```sql
SELECT customer_id, COUNT(*) AS count_value
FROM demo_orders
WHERE customer_id = 4
GROUP BY customer_id;
-- Zero rows.
```

In a scalar subquery fetching `count_value` from B, the expression evaluates to `NULL` due to zero rows, **not `0`**.

Just adding `GROUP BY` changes both **cardinality** and empty-input results.

### 15.2. EXISTS Over an Ungrouped Aggregate Can Always Be TRUE

Look at:

```sql
SELECT EXISTS (
    SELECT COUNT(*)
    FROM demo_orders
    WHERE customer_id = 4
) AS has_aggregate_row;
-- TRUE.
```

This surprises many people: customer 4 has zero orders, yet `SELECT COUNT(*)` **still returns one row** containing 0. Because `EXISTS` checks for a row, it evaluates to `TRUE`.

**Wrong intent:**

```sql
WHERE EXISTS (
    SELECT COUNT(*)
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

This evaluates to `TRUE` for **every customer** because an ungrouped aggregate always emits one row.

**Right way to check for orders:**

```sql
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
```

Or if you genuinely need a numeric count check, compare against 0 explicitly:

```sql
WHERE (
    SELECT COUNT(*)
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
) > 0
```

`EXISTS (SELECT 1 ...)` expresses existence much more cleanly.

## 16. Correlated Subqueries: Test Every Category of Outer Row

A **correlated subquery** references columns from the outer query:

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

`o.customer_id = c.customer_id` makes the inner row set depend on the current customer.

A single correlated subquery can simultaneously encounter:

- Empty input for Dung.
- One row for Chi.
- Two rows for Bình.
- Three rows for An.

Thus "how many rows does this subquery return?" **has no single constant answer** across the query when the subquery is correlated.

### 16.1. Prediction Table Before Running

| Outer customer | Child rows | `EXISTS` | `NOT EXISTS` | `COUNT(*)` in scalar aggregate |
| --- | ---: | --- | --- | ---: |
| An (`1`) | 3 | `TRUE` | `FALSE` | 3 |
| Bình (`2`) | 2 | `TRUE` | `FALSE` | 2 |
| Chi (`3`) | 1 | `TRUE` | `FALSE` | 1 |
| Dung (`4`) | 0 | `FALSE` | `TRUE` | 0 |

Such a prediction table verifies each operator's semantics without relying on "tested one customer and it looked right."

### 16.2. Unqualified Column Comparison Trap

Consider:

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE customer_id = customer_id
);
```

Inside the subquery, unqualified `customer_id` resolves to the **inner table's column** on both sides—comparing the column to **itself** rather than to the outer customer ID. As long as the orders table contains at least one non-`NULL` `customer_id`, `EXISTS` becomes `TRUE` for every customer, including Dung.

Clear version:

```sql
WHERE o.customer_id = c.customer_id
```

**Always qualify columns with table aliases when names can appear at both levels**, especially in correlated subqueries.

### 16.3. Correlated Subqueries Do Not Necessarily Execute Physically Once per Row

We explain correlated subqueries as checking each customer one by one. That is the **semantic model**; the optimizer can rewrite `EXISTS` to a semi-join, use indexes, or choose another plan.

When verifying **correctness**, rely on SQL logic; when analyzing **performance**, inspect the execution plan instead of assuming N separate physical executions.

## 17. Testing Empty Sets Without Deleting Real Tables

You never need to delete production rows or mutate tables to test empty-subquery behavior.

PostgreSQL example:

```sql
SELECT
    1 IN (
        SELECT customer_id
        FROM demo_orders
        WHERE 1 = 0
    ) AS in_empty,
    1 NOT IN (
        SELECT customer_id
        FROM demo_orders
        WHERE 1 = 0
    ) AS not_in_empty,
    EXISTS (
        SELECT 1
        FROM demo_orders
        WHERE 1 = 0
    ) AS exists_empty;
```

Result:

| in_empty | not_in_empty | exists_empty |
| --- | --- | --- |
| `FALSE` | `TRUE` | `FALSE` |

`WHERE 1 = 0` guarantees the subquery **returns zero rows**, regardless of actual table contents.

### 17.1. Using VALUES to Create Duplicate Inputs

In PostgreSQL, you can construct an inline test set:

```sql
WITH values_with_duplicates(value) AS (
    VALUES
        (1),
        (1),
        (2),
        (2),
        (2)
)
SELECT
    COUNT(*) AS rows_total,
    COUNT(DISTINCT value) AS distinct_values
FROM values_with_duplicates;
```

Result:

| rows_total | distinct_values |
| ---: | ---: |
| 5 | 2 |

This set exists only for the statement; nothing is written to `demo_orders`.

### 17.2. Using VALUES to Create a Single-Row NULL Input

```sql
WITH one_null(value) AS (
    VALUES (NULL::integer)
)
SELECT
    2 IN (
        SELECT value FROM one_null
    ) AS in_one_null,
    2 NOT IN (
        SELECT value FROM one_null
    ) AS not_in_one_null;
```

Result: **`UNKNOWN`/`NULL` for both expressions**.

This query cleanly separates **one row containing NULL** from **zero rows**.

### 17.3. Do Not Use IN () as a Portable Empty Set

`IN ()` is rejected by most DBMSs; SQLite has non-standard extensions, which must never be relied upon for portable SQL.

When application code builds a query with an empty parameter list, decide the business meaning in the query builder instead of expecting `IN ()` to work.

For example, if empty selection means "nothing selected," an `IN` filter on an empty list is logically `FALSE`. If empty selection means "no filter applied," omit the filter altogether instead of returning zero rows. **That decision belongs to business logic**, not SQL syntax.

## 18. Mini Verification Matrix for Each Operator

Fix `x = 2` and consider these right-hand sets:

- A: empty `{}`.
- B: `{2}`.
- C: `{2, 2}`.
- D: `{1, 3}`.
- E: `{1, NULL}`.
- F: `{2, NULL}`.
- G: `{NULL}`.

### 18.1. Predicted Results

| Right-hand set | `2 IN (...)` | `2 NOT IN (...)` | `EXISTS(subquery)` | `NOT EXISTS(subquery)` |
| --- | --- | --- | --- | --- |
| A: zero rows | `FALSE` | `TRUE` | `FALSE` | `TRUE` |
| B: `2` | `TRUE` | `FALSE` | `TRUE` | `FALSE` |
| C: `2,2` | `TRUE` | `FALSE` | `TRUE` | `FALSE` |
| D: `1,3` | `FALSE` | `TRUE` | `TRUE` | `FALSE` |
| E: `1,NULL` | `UNKNOWN` | `UNKNOWN` | `TRUE` | `FALSE` |
| F: `2,NULL` | `TRUE` | `FALSE` | `TRUE` | `FALSE` |
| G: `NULL` | `UNKNOWN` | `UNKNOWN` | `TRUE` | `FALSE` |

This matrix highlights three principles:

1. **Duplicates**: replacing `{2}` with `{2,2}` changes nothing for `IN`, `NOT IN`, `EXISTS`, or `NOT EXISTS`.
2. **Empty set**: `EXISTS` is false; `NOT EXISTS` is true; `IN` is false; `NOT IN` is true.
3. **One `NULL` row**: `EXISTS` is true because a row exists, while `IN`/`NOT IN` can produce `UNKNOWN`.

For `EXISTS`, the table assumes the subquery returns the listed rows. `EXISTS` does not compare values against 2; it checks solely whether any row exists.

### 18.2. Testing B and C in SQL

```sql
WITH one_value(value) AS (
    VALUES (2)
), duplicate_values(value) AS (
    VALUES (2), (2)
)
SELECT
    2 IN (
        SELECT value FROM one_value
    ) AS in_one,
    2 IN (
        SELECT value FROM duplicate_values
    ) AS in_duplicates,
    EXISTS (
        SELECT 1 FROM duplicate_values
    ) AS exists_duplicates;
```

Result: all three expressions evaluate to `TRUE`.

### 18.3. Testing E in SQL

```sql
WITH values_with_null(value) AS (
    VALUES
        (1),
        (NULL::integer)
)
SELECT
    2 IN (
        SELECT value FROM values_with_null
    ) AS in_null,
    2 NOT IN (
        SELECT value FROM values_with_null
    ) AS not_in_null,
    EXISTS (
        SELECT 1 FROM values_with_null
    ) AS exists_null;
```

Result:

| in_null | not_in_null | exists_null |
| --- | --- | --- |
| `NULL`/`UNKNOWN` | `NULL`/`UNKNOWN` | `TRUE` |

## 19. When to Use DISTINCT, GROUP BY, LIMIT, or EXISTS?

These tools can all "reduce row counts," yet **they mean completely different things**.

| Tool | What it does | When appropriate |
| --- | --- | --- |
| `DISTINCT` | Removes duplicate rows across selected expressions | You want a set of **distinct values or tuples** |
| `GROUP BY` | Groups rows by keys; supports aggregates | You want one summary row per group |
| `LIMIT 1`/`TOP (1)` | Keeps at most one row (ordered if `ORDER BY` is given) | You want to pick **one specific record** |
| `MAX`/`MIN` | Computes extremum of an expression | You want the **greatest/least value**, not necessarily row identity |
| `EXISTS` | Checks row presence | You only need to know **whether a related record exists** |
| `NOT EXISTS` | Checks row absence | You want rows lacking any related record |
| `IN` | Checks set membership | Comparing a value against a list or subquery |
| `JOIN` | Pairs matching rows | You need columns from related rows and accept multiplicity |

### 19.1. Choose by Intent, Not by Patching Errors

When a scalar subquery raises a multi-row error, never rush to slap on `DISTINCT` or `LIMIT 1` without checking the requirement:

- Need **one latest order**? Sort by date/ID and limit to 1.
- Need **maximum amount**? `MAX(amount)`.
- Need **total amount**? `SUM(amount)`.
- Need **whether any order exists**? `EXISTS`.
- Need **all orders**? Use `JOIN` or a tabular source intentionally returning multiple rows.

A multi-row error often signals that **the chosen subquery shape does not fit the problem**, not merely that a limiting keyword is missing.

## 20. Using CTEs to Test Step by Step

For complex queries, `WITH` lets you name an intermediate subset and inspect its row counts before consuming it.

Example finding customers with at least one `PAID` order:

```sql
WITH paid_customer_ids AS (
    SELECT customer_id
    FROM demo_orders
    WHERE order_status = 'PAID'
)
SELECT
    c.customer_id,
    c.customer_name
FROM demo_customers AS c
WHERE c.customer_id IN (
    SELECT customer_id FROM paid_customer_ids
)
ORDER BY c.customer_id;
```

Result: An and Bình.

The `paid_customer_ids` CTE returns:

```text
1
2
2
```

With `IN`, Bình appearing twice **does not make Bình appear twice** in the output.

### 20.1. Verifying CTE Row Counts

```sql
WITH paid_customer_ids AS (
    SELECT customer_id
    FROM demo_orders
    WHERE order_status = 'PAID'
)
SELECT
    COUNT(*) AS rows_total,
    COUNT(DISTINCT customer_id) AS customers_total
FROM paid_customer_ids;
```

Result:

| rows_total | customers_total |
| ---: | ---: |
| 3 | 2 |

Counting both metrics shows the subset has three rows yet only two distinct customers.

### 20.2. CTEs Do Not Automatically Deduplicate

```sql
WITH paid_customer_ids AS (
    SELECT customer_id
    FROM demo_orders
    WHERE order_status = 'PAID'
)
SELECT customer_id
FROM paid_customer_ids
ORDER BY customer_id;
```

Result is still `1, 2, 2`. `WITH` simply names a subquery within the statement; it **does not** turn the result into a deduplicated set.

To deduplicate:

```sql
SELECT DISTINCT customer_id
FROM paid_customer_ids;
```

and do so only when business rules call for distinct customer IDs.

## 21. Subqueries in FROM and Row Multiplication

A subquery in `FROM` can return multiple rows and columns, acting as a **relational data source**.

```sql
SELECT
    c.customer_id,
    recent.order_id,
    recent.amount
FROM demo_customers AS c
JOIN (
    SELECT customer_id, order_id, amount
    FROM demo_orders
    WHERE order_status = 'PAID'
) AS recent
    ON recent.customer_id = c.customer_id
ORDER BY c.customer_id, recent.order_id;
```

Result:

| customer_id | order_id | amount |
| ---: | ---: | ---: |
| 1 | 101 | 500 |
| 2 | 104 | 800 |
| 2 | 105 | 800 |

Bình appears twice because the right side has two `PAID` orders. Putting a derived table in `FROM` **does not automatically collapse matches to one row per customer**.

### 21.1. When You Want One Summary Row per Customer

Pre-aggregate first:

```sql
SELECT
    c.customer_id,
    paid.paid_count,
    paid.paid_total
FROM demo_customers AS c
LEFT JOIN (
    SELECT
        customer_id,
        COUNT(*) AS paid_count,
        SUM(amount) AS paid_total
    FROM demo_orders
    WHERE order_status = 'PAID'
    GROUP BY customer_id
) AS paid
    ON paid.customer_id = c.customer_id
ORDER BY c.customer_id;
```

Result:

| customer_id | paid_count | paid_total |
| ---: | ---: | ---: |
| 1 | 1 | 500 |
| 2 | 2 | 1600 |
| 3 | `NULL` | `NULL` |
| 4 | `NULL` | `NULL` |

Here `paid` returns at most one row per customer with `PAID` orders. Because `LEFT JOIN` finds no `PAID` group for Chi/Dung, both right-hand columns are `NULL`. If the UI expects `0`, apply `COALESCE(paid.paid_count,0)` and `COALESCE(paid.paid_total,0)` per business rules.

### 21.2. Derived Tables vs. LATERAL

When a derived table in `FROM` must reference a preceding table's column, PostgreSQL uses `LATERAL`:

```sql
SELECT
    c.customer_id,
    latest.order_id
FROM demo_customers AS c
LEFT JOIN LATERAL (
    SELECT o.order_id
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
    ORDER BY o.order_id DESC
    LIMIT 1
) AS latest ON TRUE
ORDER BY c.customer_id;
```

This picks at most one order **per customer**. Dung is retained with `order_id = NULL`. It shows how to turn **0/many rows** into **0 or 1 row** under an explicit selection rule.

SQL Server uses `OUTER APPLY` for the same intent; other dialects differ in syntax and restrictions.

## 22. Differences Between Standard SQL and DBMS Engines

Core semantics of `EXISTS`, `IN`, `NOT IN`, and aggregates are defined by the SQL standard, yet syntax details and certain scalar subquery behaviors require care.

| DBMS | Multi-row scalar subquery | Common top-1 syntax | Notes |
| --- | --- | --- | --- |
| PostgreSQL | Raises error in single-value context | `ORDER BY ... LIMIT 1` or `FETCH FIRST 1 ROW ONLY` | Supports `VALUES`, CTE, `LATERAL`, `ANY/ALL` |
| MySQL | Raises error: "Subquery returns more than 1 row" | `ORDER BY ... LIMIT 1` | Watch `NOT IN` with `NULL`; version differences exist |
| SQL Server | Raises error when scalar subquery returns >1 value | `SELECT TOP (1) ... ORDER BY ...` | Uses `APPLY` for correlated derived sources |
| Oracle Database | Raises error when single-row subquery returns >1 row | `FETCH FIRST 1 ROW ONLY` on 12c+ | Classic error `ORA-01427`; older versions use `ROWNUM` |
| SQLite | Scalar subquery typically takes first row if multiple exist | `ORDER BY ... LIMIT 1` | Never rely on first-row behavior for portable SQL |

### 22.1. Be Careful Saying "SQL Raises an Error"

Distinguish clearly:

- **Under standard semantics enforced by most DBMSs**, a scalar subquery in a single-value slot allows at most one row.
- **SQLite** is a real-world exception worth knowing: it does not necessarily error when a scalar subquery returns multiple rows.

Therefore, when verifying cross-DBMS correctness, never run a query once on SQLite and assume it is portable.

### 22.2. Types and NULL Handling per DBMS

Even for valid SQL, type inference on `NULL`, booleans, strings, and `VALUES` expressions can vary. Snippets using `NULL::integer` in this lesson are **PostgreSQL cast syntax**. On other engines, use `CAST(NULL AS INTEGER)` as supported.

### 22.3. Distinguish Errored Queries from Zero-Row Queries

When a multi-row scalar subquery errors out, the result is **not** a one-row table containing `NULL`. It is a runtime error. Never treat it as "no result found."

Conversely, a `NOT IN` query returning empty because `WHERE` evaluated to `UNKNOWN` is a **query that succeeded yet returned the wrong dataset**—a logic bug, not a syntax error.

## 23. Designing a Verification Dataset for Real-World Queries

For any production subquery, build test scenarios covering:

| Case | Data to construct | What it catches |
| --- | --- | --- |
| **0 rows** | Customer without orders | Scalar returns `NULL`, `EXISTS` false, `NOT EXISTS` true, aggregate `COUNT` equals 0 |
| **1 row** | Customer with exactly one order | Baseline for scalar, `IN`, `EXISTS` |
| **2+ distinct rows** | Customer with orders of different amounts | Whether scalar errors or picks arbitrarily |
| **2+ rows with identical selected value** | Two orders sharing the same amount | Confusing "one distinct value" with "one row" |
| **`NULL` inside subquery** | Order missing customer ID | Whether `NOT IN` unexpectedly returns empty |
| **Single-row `NULL`** | `VALUES (NULL)` | Separating empty set from one missing value |
| **Outer `NULL` value** | Outer row with missing optional key | Whether `IN/NOT IN` and `NOT EXISTS` match business rules |
| **Ties in top-1 selection** | Two rows sharing timestamp/score | Whether tie-breakers guarantee deterministic selection |
| **Joining two 1:N tables** | One parent with many orders and many addresses | Cross-multiplication corrupting `COUNT`/`SUM` |
| **Concurrent changes** | Inserts/deletes between runs | Whether snapshot/transaction isolation is required |

### 23.1. Verify Both Row Counts and Values

Instead of eyeballing just the top few rows, check:

- **Which IDs appear.**
- **How many times each ID appears.**
- **Whether values contain `NULL`.**
- **Whether `SUM`/`COUNT` match the right grain.**
- **Whether zero-row behavior differs from single-`NULL`-row behavior.**

For example, detect multiplied customers in a JOIN:

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
HAVING COUNT(*) > 1
ORDER BY c.customer_id;
```

This flags An (3) and Bình (2). That does not prove the join is "wrong"; it proves the join **does not have one-row-per-customer cardinality**.

### 23.2. Do Not Rely on Production Data Lacking Edge Cases

A database might coincidentally have at most one order per customer today, so a buggy scalar subquery passes quietly. Months later, once a customer places a second order, the query blows up in production.

A deliberate test dataset catches **latent bugs** even before production data hits those cases.

### 23.3. Business Rules and Data Constraints

If each customer genuinely must have **at most one** record of a certain kind, enforce it with `UNIQUE` or key design.

Yet if business rules permit multiple orders per customer, **never add `UNIQUE(customer_id)` to orders just to keep a scalar subquery from failing**. Choose a query form designed for multiple orders instead.

## 24. Practice Exercises and Solutions

Use `demo_customers` and `demo_orders` from Section 3.

### Exercise 1. Subquery Row Counts

**Question:** How many rows does this query return when `:id` is `1`, `2`, `3`, and `4`?

```sql
-- :id represents an application-layer parameter.
SELECT order_id
FROM demo_orders
WHERE customer_id = :id;
```

**Answer:** `3`, `2`, `1`, and `0` rows. Those are the four cardinality cases to account for whenever nesting this subquery.

### Exercise 2. Is Bình's Scalar Subquery Valid?

```sql
SELECT (
    SELECT amount
    FROM demo_orders
    WHERE customer_id = 2
) AS amount;
```

**Answer:** In PostgreSQL, invalid in a scalar context because the subquery returns **two rows** (`800`, `800`), even though both share the same value.

### Exercise 3. Does DISTINCT Work for Every Customer?

```sql
SELECT (
    SELECT DISTINCT amount
    FROM demo_orders
    WHERE customer_id = 1
) AS amount;
```

**Answer:** No. An has distinct amounts `500` and `200`, so the subquery still returns two rows. `DISTINCT` does not make it scalar-safe.

### Exercise 4. What Does an Empty Scalar Subquery Return?

```sql
SELECT (
    SELECT amount
    FROM demo_orders
    WHERE customer_id = 4
) AS amount;
```

**Answer:** The outer query returns one row with `amount = NULL`, because the scalar subquery returned zero rows.

### Exercise 5. Do EXISTS and JOIN Return the Same Row Count?

**Query A:**

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE EXISTS (
    SELECT 1
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Query B:**

```sql
SELECT c.customer_id
FROM demo_customers AS c
JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

**Answer:** A returns three rows (`1,2,3`); B returns six rows (`1,1,1,2,2,3`). `EXISTS` checks existence only, whereas `JOIN` multiplies by matching pairs.

### Exercise 6. Why Does NOT IN Fail to Find Dung?

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE c.customer_id NOT IN (
    SELECT customer_id
    FROM demo_orders
);
```

**Answer:** The subquery contains `NULL`, so `4 NOT IN (1,1,1,2,2,3,NULL)` yields `UNKNOWN`. `WHERE` drops Dung. Replace with correlated `NOT EXISTS`, or filter `customer_id IS NOT NULL` in the subquery if unassigned rows should be ignored.

### Exercise 7. How Does COUNT on Empty Input Differ from SUM?

```sql
SELECT
    COUNT(*) AS count_orders,
    SUM(amount) AS sum_amount
FROM demo_orders
WHERE customer_id = 4;
```

**Answer:** One row with `count_orders = 0` and `sum_amount = NULL`.

### Exercise 8. Does EXISTS Over COUNT Detect Orderless Customers?

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE EXISTS (
    SELECT COUNT(*)
    FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

**Answer:** It returns **all four customers**, because ungrouped `SELECT COUNT(*)` emits one row even with zero orders. This does not check for orders; use `EXISTS (SELECT 1 FROM ... WHERE ...)`.

### Exercise 9. Why Is SUM(DISTINCT amount) Wrong for Bình?

```sql
SELECT
    SUM(amount) AS actual_total,
    SUM(DISTINCT amount) AS distinct_amount_total
FROM demo_orders
WHERE customer_id = 2;
```

**Answer:** `actual_total = 1600`, `distinct_amount_total = 800`. Two distinct orders happen to share price `800`; true revenue must sum both.

### Exercise 10. ANY and ALL on Empty Sets

```sql
SELECT
    999 > ANY (
        SELECT amount FROM demo_orders WHERE 1 = 0
    ) AS a,
    999 > ALL (
        SELECT amount FROM demo_orders WHERE 1 = 0
    ) AS b;
```

**Answer:** `a = FALSE`, `b = TRUE`. `ALL` on an empty set is true under universal quantifier semantics.

### Exercise 11. Picking the Highest Order ID per Customer

```sql
SELECT
    c.customer_id,
    (
        SELECT o.order_id
        FROM demo_orders AS o
        WHERE o.customer_id = c.customer_id
        ORDER BY o.order_id DESC
        LIMIT 1
    ) AS selected_order_id
FROM demo_customers AS c
ORDER BY c.customer_id;
```

**Answer:**

| customer_id | selected_order_id |
| ---: | ---: |
| 1 | 103 |
| 2 | 105 |
| 3 | 106 |
| 4 | `NULL` |

`ORDER BY order_id DESC` defines which row wins, and `LIMIT 1` ensures the scalar subquery returns at most one row.

### Exercise 12. Finding Orderless Customers Two Ways

**Approach A:**

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE NOT EXISTS (
    SELECT 1 FROM demo_orders AS o
    WHERE o.customer_id = c.customer_id
);
```

**Approach B:**

```sql
SELECT c.customer_id
FROM demo_customers AS c
WHERE c.customer_id NOT IN (
    SELECT o.customer_id
    FROM demo_orders AS o
    WHERE o.customer_id IS NOT NULL
);
```

**Answer:** On the sample data, both return `4`. Both are equivalent here because `c.customer_id` is a **non-`NULL`** primary key and Approach B explicitly excludes `NULL` on the right.

### Exercise 13. Checking Whether an Outer Query Multiplies Customers

```sql
SELECT
    c.customer_id,
    COUNT(*) AS joined_rows
FROM demo_customers AS c
LEFT JOIN demo_orders AS o
    ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

**Answer:** An `3`, Bình `2`, Chi `1`, Dung `1`. For Dung, that 1 row is the `LEFT JOIN` placeholder row, not a real order. To count actual orders, use `COUNT(o.order_id)` so Dung gets `0`.

### Exercise 14. Distinguishing a NULL Row from Zero Rows

Inspect:

```sql
SELECT
    EXISTS (
        SELECT 1 WHERE 1 = 0
    ) AS exists_empty,
    EXISTS (
        SELECT NULL
    ) AS exists_one_null;
```

**Answer:** `exists_empty = FALSE` and `exists_one_null = TRUE`. `EXISTS` checks **row presence**, not row values.

## 25. Pitfalls to Avoid

| Pitfall | Problem | Fix |
| --- | --- | --- |
| Testing a scalar subquery only on a 1-order customer | Misses runtime errors when multiple orders exist | Test customers with 0, 1, and many orders |
| Thinking two rows with equal values work as a scalar | Scalar checks **row count**, not distinct value count | Pick the right construct: aggregate, top-1, or tabular query |
| Adding `LIMIT 1` without `ORDER BY` | Non-deterministic row selection | Add `ORDER BY` with a clear tie-breaker |
| Sprinkling `DISTINCT` everywhere to patch bugs | Can erase legitimate business records | Identify record keys and aggregation grain |
| Using `NOT IN` with a subquery containing `NULL` | Non-matching values become `UNKNOWN` | Use `NOT EXISTS` or filter `NULL` deliberately |
| Treating empty set and single-`NULL` row as identical | `EXISTS`, `IN`, and `NOT IN` behave differently | Build separate test cases for both |
| Thinking `COUNT(*) = 0` means "subquery returned 0 rows" | Ungrouped aggregate still returns one row | Distinguish aggregate output rows from source rows |
| Using `EXISTS (SELECT COUNT(*))` to test for data | `COUNT` returns one row even when 0 | Use `EXISTS (SELECT 1 FROM ... WHERE ...)` |
| Using `JOIN` solely to check existence | Multiplies rows per child record | Use `EXISTS` or control join grain |
| Using `COUNT(*)` after `LEFT JOIN` to count child rows | Placeholder row from left join gets counted | Use `COUNT(child.primary_key)` |
| Using `SUM(DISTINCT amount)` to "prevent double counting" | Distinct transactions with identical amounts get merged | Aggregate at the proper grain; avoid cross-multiplying joins |
| Never testing `NULL` correlation keys | Misunderstands `=` and missing-key semantics | Define an explicit `NULL` policy |
| Confusing `ANY` and `ALL` on empty sets | `ANY` is false, `ALL` is true | Add `EXISTS` if a non-empty set is required |
| Generalizing from a single DBMS | Multi-row scalar behavior differs in engines like SQLite | Test target dialect and version |

## 26. Short Checklist for Verifying Subqueries

Whenever reading or writing a subquery, walk through these steps:

1. **Identify the usage position:** scalar, `IN`/`NOT IN`, `EXISTS`/`NOT EXISTS`, `ANY`/`ALL`, or a table source in `FROM`?
2. **Check column count:** scalar slots require one column; a derived table can expose many.
3. **Predict row counts:** can the subquery return 0, 1, or many rows, or vary per outer row?
4. **Build boundary data:** at least one zero-match case, one single-match case, and one multi-match case.
5. **Create deliberate duplicates:** multiple records sharing the same foreign key or selected value with distinct primary keys.
6. **Add `NULL` where columns are nullable:** separate zero rows, one `NULL` row, and a mixed set containing both values and `NULL`.
7. **Read operator semantics accurately:** `EXISTS` tests row presence; `IN` tests membership; `JOIN` pairs rows; scalar requires one value.
8. **Decide how to handle multiple rows:** ordered top-N, aggregate, existence check, or keep all rows—never pick arbitrarily.
9. **Verify aggregation grain:** `COUNT(*)`, `COUNT(column)`, `COUNT(DISTINCT ...)`, and `SUM(DISTINCT ...)` mean different things.
10. **Verify target DBMS and version:** especially multi-row scalar rules, `LIMIT`/`TOP`/`FETCH` syntax, and dialect extensions.

**Core principle:** To validate a subquery, never test only on a "tidy" dataset with one row. Force your SQL to face **empty sets, multiple rows, duplicate values, and `NULL`s**. Then match the tool to the business question: **scalar** for a single value, **`EXISTS`** for existence, **`IN`** for set membership, **`JOIN`** for paired records, and **aggregates** for summary metrics. Keeping these semantics straight ensures your SQL stays accurate as real data grows and uncovers cases unseen in early testing.

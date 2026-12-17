# Outer Join, Semi-Join, and Anti-Join at the Conceptual Level

Suppose a store has four customers, yet only three have ever placed an order. When building reports, we may need to answer different questions:

- **List customers along with their corresponding orders**, including customers who have not purchased yet.
- **Find customers who have placed at least one order**, with each customer appearing only once.
- **Find customers who have placed no orders**.
- **Reconcile data imported from an external system**, including orders whose customer ID is not found in the customers table.

These requests may use the same input data yet require **different relational operations**: **outer join**, **semi-join**, and **anti-join**. Understanding the differences not only helps write accurate SQL, but also helps read query plans, detect missing data, manage foreign keys, and avoid double counting in reports.

This lesson belongs to the **Relational Algebra** chapter of the **DATABASE_FUNDAMENTALS** module. The first part focuses on the conceptual semantics of these joins, then maps them to standard PostgreSQL syntax. Do not confuse **theoretical relational algebra using sets** with **practical SQL typically using bag/multiset semantics and `NULL`**.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain what a **matching row** means under a join condition.
2. Distinguish **inner join**, **left/right/full outer join**, **semi-join**, and **anti-join**.
3. Predict the exact output row set, especially when a left row matches multiple right rows or zero rows.
4. Write SQL expressing semi-join via `EXISTS` and anti-join via `NOT EXISTS`.
5. Understand why `LEFT JOIN ... WHERE right.id IS NULL` can express anti-join, while paying attention to the checked column and condition placement in `ON` vs. `WHERE`.
6. Avoid common pitfalls with `NULL`, `NOT IN`, `COUNT(*)`, and join-induced duplicates.
7. Choose a join based on **business goal** rather than using `JOIN` mechanically.

## 2. Quick Review: What Does a Join Depend On?

Suppose we have two relations `R` and `S`. A join uses a **condition \(\theta\)** to decide which row pairs are related:

```text
R ⋈θ S
```

In the common case, \(\theta\) is a **key equality** condition, such as:

```sql
c.customer_id = o.customer_id
```

Joining on an equality condition is called an **equi-join**. In SQL, `ON` can contain more complex conditions, such as time ranges or multiple columns simultaneously.

### 2.1. Inner Join as a Baseline

**Inner join** returns **matching row pairs** satisfying the condition. If one left row matches three right rows, the result has **three corresponding pairs**. If it matches zero rows, the left row does not appear in the result.

```sql
SELECT c.customer_id, c.full_name, o.order_id
FROM customers AS c
INNER JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

Inner join is useful when you only want records **with an actual link on both sides**.

### 2.2. Why Are Other Joins Needed?

Inner join **drops unmatched rows**. Yet many questions need to keep unmatched rows or care only about the **existence** of a link:

- Outer join: **keeps one or both sides**, even when unmatched.
- Semi-join: **keeps left rows having at least one matching row**, without bringing right-side attributes into the result.
- Anti-join: **keeps left rows having no matching rows at all**.

This is a difference in **question meaning**, not merely SQL syntax.

## 3. Running Example Dataset

Consider tables in a sales system:

**CUSTOMERS**

| customer_id | full_name |
|---:|---|
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dũng |

**ORDERS**

| order_id | customer_id | status |
|---:|---:|---|
| 101 | 1 | PAID |
| 102 | 1 | NEW |
| 103 | 3 | PAID |
| 104 | 4 | NEW |

Rules:

- An has **two orders**.
- Bình **has no orders**.
- Chi has **one paid order**.
- Dũng has **one order**, not yet paid.
- Each order has one unique `order_id` and references an existing customer.

PostgreSQL script to create the data:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name VARCHAR(100) NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

INSERT INTO customers (customer_id, full_name)
VALUES (1, 'An'), (2, 'Bình'), (3, 'Chi'), (4, 'Dũng');

INSERT INTO orders (order_id, customer_id, status)
VALUES
    (101, 1, 'PAID'),
    (102, 1, 'NEW'),
    (103, 3, 'PAID'),
    (104, 4, 'NEW');
```

All subsequent queries use these two tables, except where a separate table for external data reconciliation is explicitly introduced.

```mermaid
flowchart LR
    C1["An • ID 1"] --> O101["Order 101 • PAID"]
    C1 --> O102["Order 102 • NEW"]
    C2["Bình • ID 2"]
    C3["Chi • ID 3"] --> O103["Order 103 • PAID"]
    C4["Dũng • ID 4"] --> O104["Order 104 • NEW"]
```

## 4. Inner Join: Keeping Only Related Pairs

Before diving into variants, look at inner join:

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 1 | An | 102 | NEW |
| 3 | Chi | 103 | PAID |
| 4 | Dũng | 104 | NEW |

**Bình disappears** because there is no matching order. **An appears twice** because of having two orders.

Note: a join **does not automatically "collapse into one row per customer"**. Output row count depends on the number of matching pairs. This is an important contrast when comparing with semi-join.

## 5. Left Outer Join (LEFT OUTER JOIN)

**Left outer join** keeps **every row from the left relation**. For each left row:

1. If at least one right row matches, return **every matching pair**, just like inner join.
2. If **no right row matches**, still emit **one result row** for that left row; attributes belonging exclusively to the right side are **padded with `NULL`** in SQL.

Common extended notation:

```text
R ⟕θ S
```

Saying "keeps all left rows" **does not mean** the result has exactly the left table's row count: one left row can match **multiple** right rows.

### 5.1. SQL Example

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 1 | An | 102 | NEW |
| 2 | Bình | *NULL* | *NULL* |
| 3 | Chi | 103 | PAID |
| 4 | Dũng | 104 | NEW |

Bình remains present; order fields are `NULL` because no matching order was found. **Total row count is 5**, even though the customers table has only 4 rows.

### 5.2. Distinguishing "No Order" from "Order Attribute Has No Value"

In the example, `orders.order_id` is a **primary key**, so it is never `NULL` on a real order row. Thus, when `LEFT JOIN` yields `o.order_id IS NULL`, we can conclude **no matching order row exists**.

Conversely, checking a nullable column like `o.note IS NULL` can also be true when **an order exists yet its note is missing**. Therefore, to detect unmatched rows via `LEFT JOIN`, check a **right-side column guaranteed non-`NULL` on matching rows**, typically the primary key.

### 5.3. When to Use Left Outer Join?

- Display all customers, with orders if any.
- List all classes, including classes with no student enrollments yet.
- Report products, including unsold products.
- Reconcile primary records with optional supplementary data.
- Count child records per parent record, including 0.

## 6. Right Outer Join (RIGHT OUTER JOIN)

**Right outer join** keeps **every row from the right relation**. Unmatched right rows are retained with left-side attributes padded with `NULL`.

Notation:

```text
R ⟖θ S
```

Semantically, table order can be swapped to write it using `LEFT JOIN`:

```text
R ⟖θ S  equivalent to  S ⟕θ R
```

Column names and conditions must swap roles accordingly.

### 6.1. Why Do Tables with Foreign Keys Sometimes Show No Difference?

In the initial example, `orders.customer_id` has a `NOT NULL` FK to `customers.customer_id`, so **every order has an existing customer**. Writing:

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id
FROM customers AS c
RIGHT JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY o.order_id;
```

returns four orders, all matching customers. With valid data and enforced foreign keys, the result here **looks like inner join**. Yet that **does not turn `RIGHT JOIN` into `INNER JOIN` in general**; it is merely because current data and constraints have no orphan orders.

### 6.2. Separate Example Showing Unmatched Rows on the Right

A system has an orders table **imported from an external file**. Unvalidated data may contain non-existent customer IDs; therefore the staging table does not declare an FK to `customers`:

```sql
CREATE TABLE imported_orders (
    import_order_id BIGINT PRIMARY KEY,
    customer_id BIGINT,
    source_label VARCHAR(50) NOT NULL
);

INSERT INTO imported_orders
    (import_order_id, customer_id, source_label)
VALUES
    (201, 1, 'ERP'),
    (202, 99, 'ERP');
```

Customer 99 **does not exist** in `customers`. Run:

```sql
SELECT
    c.customer_id AS known_customer_id,
    c.full_name,
    x.import_order_id,
    x.customer_id AS imported_customer_id
FROM customers AS c
RIGHT JOIN imported_orders AS x
  ON x.customer_id = c.customer_id
ORDER BY x.import_order_id;
```

Result:

| known_customer_id | full_name | import_order_id | imported_customer_id |
|---:|---|---:|---:|
| 1 | An | 201 | 1 |
| *NULL* | *NULL* | 202 | 99 |

Imported row 202 is still preserved because it is on the **right side**, despite no matching customer being found. This is how unreconciled import rows are detected.

**Do not drop FKs in main transactional tables just to allow orphan rows.** Table `imported_orders` is a raw/staging area meant for validation before loading into official tables.

## 7. Full Outer Join (FULL OUTER JOIN)

**Full outer join** retains:

- Matching row pairs.
- Every unmatched left row, padding right columns with `NULL`.
- Every unmatched right row, padding left columns with `NULL`.

Notation:

```text
R ⟗θ S
```

### 7.1. Reconciling All Customers with Externally Imported Orders

Continuing with `customers` and `imported_orders` created above:

```sql
SELECT
    c.customer_id AS known_customer_id,
    c.full_name,
    x.import_order_id,
    x.customer_id AS imported_customer_id
FROM customers AS c
FULL OUTER JOIN imported_orders AS x
  ON x.customer_id = c.customer_id
ORDER BY
    COALESCE(c.customer_id, x.customer_id),
    x.import_order_id;
```

Result:

| known_customer_id | full_name | import_order_id | imported_customer_id |
|---:|---|---:|---:|
| 1 | An | 201 | 1 |
| 2 | Bình | *NULL* | *NULL* |
| 3 | Chi | *NULL* | *NULL* |
| 4 | Dũng | *NULL* | *NULL* |
| *NULL* | *NULL* | 202 | 99 |

Explanation:

- Customer 1 matched imported order 201.
- Customers 2, 3, 4 have no **orders in the import file** (which does not mean they have no orders in the `orders` table).
- Imported order 202 references customer 99, unknown to the current customer table.

A classification column can be added for reconciliation:

```sql
SELECT
    COALESCE(c.customer_id, x.customer_id) AS reference_customer_id,
    x.import_order_id,
    CASE
        WHEN c.customer_id IS NULL THEN 'MISSING_CUSTOMER'
        WHEN x.import_order_id IS NULL THEN 'NO_IMPORTED_ORDER'
        ELSE 'MATCHED'
    END AS match_status
FROM customers AS c
FULL JOIN imported_orders AS x
  ON x.customer_id = c.customer_id
ORDER BY reference_customer_id, x.import_order_id;
```

In the example, `customers.customer_id` and `imported_orders.import_order_id` are both non-nullable primary keys, so the `CASE` conditions accurately classify which side is absent. Choosing a nullable column for classification could confuse real rows with `NULL`-padded rows.

### 7.2. DBMS Support Note

PostgreSQL supports `FULL OUTER JOIN`. Some other SQL engines do not support it directly or use different syntax; when needed, an equivalent result can be built via unioning left join with **rows existing only on the right**. Care must be taken with `UNION`/`UNION ALL` so rows are not unintentionally dropped or duplicated.

## 8. Semi-Join (SEMI-JOIN): Only Needing to Know If a Match Exists

**Left semi-join** takes from `R` **rows having at least one matching row in `S`**, while **keeping only attributes of `R`**.

A common notation:

```text
R ⋉θ S
```

Exact statement: "Keep a row of `R` if there **exists** at least one row of `S` satisfying condition `θ` with it".

In set-based relational algebra, it can be expressed as:

```text
R ⋉θ S = π_attributes(R) (R ⋈θ S)
```

Here `π` is projection onto attributes of `R`. Under **set** semantics, projection does not retain identical duplicate tuples.

### 8.1. Example Data: Customers Who Have Placed at Least One Order

With tables from Section 3:

- An has two orders → **kept once** in the set-based semi-join representation.
- Bình has no orders → **excluded**.
- Chi has one order → **kept**.
- Dũng has one order → **kept**.

Desired result:

| customer_id | full_name |
|---:|---|
| 1 | An |
| 3 | Chi |
| 4 | Dũng |

There is no need for `order_id`, `status`, or separate rows per order.

### 8.2. SQL Commonly Uses EXISTS

Mainstream SQL has no standard `LEFT SEMI JOIN` keyword in common syntax; semi-join meaning is expressed via `WHERE EXISTS`:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

The subquery is called **correlated** because it references `c.customer_id` from the outer query. For each customer row, the logical question is: **does a matching order exist?**

`SELECT 1` indicates **the value selected inside the subquery does not matter**: `EXISTS` only checks whether any row is returned. The optimizer can execute this in various ways, not necessarily re-running the full subquery per row.

### 8.3. Why Not Habitually Use JOIN Followed by DISTINCT?

One could write:

```sql
SELECT DISTINCT c.customer_id, c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id;
```

With primary key `customers.customer_id` and current data, this query has the **same result** as `EXISTS`. However:

- `JOIN` logically produces **every matching pair**, and then `DISTINCT` must deduplicate.
- `EXISTS` directly expresses the goal of **checking existence only**.
- The optimizer may recognize a semi-join operation in either form; **never assert `EXISTS` is always faster** without measuring.

For the requirement **customers with at least one order**, `EXISTS` is usually clearer semantically.

### 8.4. Semi-Join with Extra Conditions

To find customers who have at least one **paid** order:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Result: **An** and **Chi**. Dũng has an order, yet it is `NEW`, so it does not satisfy the condition.

### 8.5. Right Semi-Join

**Right semi-join** keeps rows of `S` having at least one matching row in `R`; the two sides reverse roles. It can be expressed by **swapping relations and using left semi-join**:

```text
Rows of S having a partner in R = S ⋉θ R
```

Semi-join is not a `LEFT JOIN` that "selects only a few columns": `LEFT JOIN` still multiplies left rows when the right side has multiple matches, whereas semi-join answers only "does the left row have a partner?".

## 9. Anti-Join (ANTI-JOIN): Finding Rows Without a Partner

**Left anti-join** returns rows of `R` **matching no row at all in `S`** under condition `θ`.

Notation varies by text; a common symbol is:

```text
R ▷θ S
```

In relational algebra under set semantics:

```text
R ▷θ S = R − (R ⋉θ S)
```

The `−` sign is **set difference**: take rows of `R` and remove those having at least one matching partner. Some textbooks use a different anti-join symbol, yet the **"no partner exists"** semantics remain unchanged.

### 9.1. Customers Who Have Never Placed an Order

In the sample data, only **Bình** does not appear in `orders`:

| customer_id | full_name |
|---:|---|
| 2 | Bình |

Preferred SQL:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Key point: `NOT EXISTS` negates **the existence of a matching row**, not a value returned from the subquery.

### 9.2. Customers Without Any Paid Orders

Another question: "Which customers **have no `PAID` orders at all**?". Query:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
      AND o.status = 'PAID'
)
ORDER BY c.customer_id;
```

Result: **Bình** and **Dũng**.

Dũng **has an order**, yet Dũng's order is `NEW`. Thus:

- **Has no orders at all** → only Bình.
- **Has no paid orders** → Bình and Dũng.

Choosing the wrong join/existence condition can make results diverge from business rules even though the SQL executes cleanly.

### 9.3. Using LEFT JOIN Combined with IS NULL

An equality anti-join can be written as:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Checking `o.order_id IS NULL` is safe here because `order_id` is a primary key and cannot be `NULL` on any actual order row. Each customer without orders yields one `NULL`-padded row and gets kept by the filter.

If wanting **customers with no `PAID` orders**, the `PAID` condition must define **what qualifies as a matching partner**:

```sql
SELECT c.customer_id, c.full_name
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
WHERE o.order_id IS NULL
ORDER BY c.customer_id;
```

Result: Bình and Dũng. Never move `o.status = 'PAID'` down into `WHERE` in this query; it fundamentally alters the meaning.

**Practical tip:** When the goal is simply finding "no matching record", `NOT EXISTS` is usually easier to read and avoids bugs from nullable check columns or complex `JOIN` conditions.

## 10. Condition Placement: ON Differs from WHERE in OUTER JOIN

With **inner join**, many filter conditions can move between `ON` and `WHERE` while keeping the same result, when reasoned semantically. Yet with **outer join**, condition placement can change **which rows are preserved**.

### 10.1. Condition Inside ON

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Result:

| customer_id | full_name | order_id | status |
|---:|---|---:|---|
| 1 | An | 101 | PAID |
| 2 | Bình | *NULL* | *NULL* |
| 3 | Chi | 103 | PAID |
| 4 | Dũng | *NULL* | *NULL* |

**All customers are still preserved**, because `LEFT JOIN` always keeps left rows. `NEW` orders do not qualify as matches under this condition; Dũng has a `NEW` order yet no `PAID` order, so Dũng receives a `NULL`-padded row.

### 10.2. Condition Inside WHERE

```sql
SELECT
    c.customer_id,
    c.full_name,
    o.order_id,
    o.status
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
ORDER BY c.customer_id, o.order_id;
```

Result keeps **only An and Chi**. Bình's row has `o.status = NULL`; `NULL = 'PAID'` yields **UNKNOWN**, and `WHERE` does not keep `UNKNOWN`. Dũng's row has a `NEW` order and is discarded.

In this situation, `WHERE o.status = 'PAID'` strips the query of **its property of preserving all left customers**.

### 10.3. Rules for Choosing Condition Placement

- Put in **`ON`** if the condition defines **which right rows qualify to match** while still preserving all left rows.
- Put in **`WHERE`** if after joining you want to **filter result rows** by that condition, accepting that some left rows will be excluded.
- For anti-join, use `NOT EXISTS` to express "no partner exists" clearly; or put all match conditions inside `ON` and test a non-nullable right column for `NULL`.

Do not treat `ON` and `WHERE` as always interchangeable.

## 11. NULL and Three-Valued Logic in Joins

SQL uses three truth values: **TRUE**, **FALSE**, and **UNKNOWN**. In `ON` or `WHERE` conditions, comparing with `NULL` usually yields **UNKNOWN**, not TRUE.

```sql
-- Incorrect if wanting to check for NULL.
WHERE some_column = NULL

-- Correct when wanting to check for NULL.
WHERE some_column IS NULL
```

### 11.1. What Does NULL in a Join Key Mean?

If `customer_id` in a staging table contains `NULL`, the condition:

```sql
x.customer_id = c.customer_id
```

does not return `TRUE` when either or both sides are `NULL`. Consequently, that row is treated as **unmatched** under ordinary equality.

With `FULL OUTER JOIN`, a staging row with a `NULL` customer ID can still be kept on the right side with unpopulated customer columns.

If business rules truly want two `NULL` values to count as "matching", PostgreSQL offers the `IS NOT DISTINCT FROM` operator. However, determine whether missing values should genuinely be treated as **the same key**; pairing two "unknown" records together is rarely meaningful.

### 11.2. The NOT IN Trap When the Right Set Contains NULL

Compare two ways to find customer IDs **absent from an external ID set**.

Suppose the external set is `{1, NULL}`:

```sql
WITH imported_customer_ids(customer_id) AS (
    VALUES (1::BIGINT), (NULL::BIGINT)
)
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE c.customer_id NOT IN (
    SELECT x.customer_id
    FROM imported_customer_ids AS x
)
ORDER BY c.customer_id;
```

Many expect the result to be Bình, Chi, Dũng (IDs 2, 3, 4). Yet **the query returns zero rows** in this case:

- For customer 1: `1 IN (1, NULL)` is TRUE, so `NOT IN` is FALSE.
- For customer 2: `2 = 1` is FALSE, yet `2 = NULL` is UNKNOWN; the overall `IN` cannot be determined FALSE, so `NOT IN` is UNKNOWN.
- `WHERE` keeps only TRUE, so customers 2, 3, 4 are all eliminated.

A safer and clearer anti-join formulation for equality key matching is:

```sql
WITH imported_customer_ids(customer_id) AS (
    VALUES (1::BIGINT), (NULL::BIGINT)
)
SELECT c.customer_id, c.full_name
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM imported_customer_ids AS x
    WHERE x.customer_id = c.customer_id
)
ORDER BY c.customer_id;
```

Result: Bình, Chi, Dũng. The `x.customer_id IS NULL` row does not match any customer ID under `=` and does not "poison" the negation of existence.

If choosing `NOT IN`, verify that the **right-side expression can never be `NULL`** by schema and query filters, and handle `NULL` on the left side per business rules. This is why `NOT EXISTS` is generally preferred for anti-join.

## 12. How Semi-Join and Anti-Join Differ from Projection, DISTINCT, and EXCEPT

### 12.1. Sets in Relational Algebra

In **classical relational algebra**, a relation is a **set of tuples**: a tuple never appears multiple times. Projection `π` eliminates duplicate tuples.

Thus:

```text
R ⋉θ S = π_attrs(R)(R ⋈θ S)
R ▷θ S = R − (R ⋉θ S)
```

are standard formulations under set semantics. Semi-join returns left tuples **with** a partner, while anti-join returns left tuples **without** a partner.

### 12.2. SQL Typically Uses Multisets (Bags)

SQL can return duplicate rows unless `DISTINCT` is requested. Example:

```sql
SELECT c.full_name
FROM customers AS c
JOIN orders AS o
  ON o.customer_id = c.customer_id
ORDER BY c.full_name;
```

An appears **twice** because of having two orders.

Yet:

```sql
SELECT c.full_name
FROM customers AS c
WHERE EXISTS (
    SELECT 1
    FROM orders AS o
    WHERE o.customer_id = c.customer_id
)
ORDER BY c.full_name;
```

An appears **once in this dataset**, because `customers` has exactly one row with ID 1. `EXISTS` **does not duplicate** a left row by the count of matching right rows.

If the left table itself has multiple rows duplicating the **selected columns**, `EXISTS` does not remove those duplicates. For example, two customers with different IDs yet both named "An" can still yield two `full_name = 'An'` rows. To deduplicate displayed values, use `DISTINCT` per report requirements. Do not confuse "once per left row" with "once per name value".

### 12.3. EXCEPT Expresses Set Difference Yet Requires Keeping the Right Key

SQL supports result set difference:

```sql
SELECT c.customer_id
FROM customers AS c

EXCEPT

SELECT o.customer_id
FROM orders AS o;
```

On source tables with FKs as in the example, the result is `2` — Bình's ID. This expresses **set difference over ID sets**. It does not automatically carry `full_name`; another query step can join it back if needed.

`EXCEPT` by default operates on **sets** (removing duplicates), unlike `EXCEPT ALL` supported by some engines as multiset difference. If comparing the wrong column set or having `NULL` values, semantics can differ from a key-based anti-join. `NOT EXISTS` usually expresses anti-match relationships better when original left attributes and complex correlated conditions must be retained.

## 13. Counting Results After Outer Join: COUNT(*) vs. COUNT(column)

A common report tallies **order count per customer, including 0**.

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

Result:

| customer_id | full_name | order_count |
|---:|---|---:|
| 1 | An | 2 |
| 2 | Bình | 0 |
| 3 | Chi | 1 |
| 4 | Dũng | 1 |

**Why use `COUNT(o.order_id)` instead of `COUNT(*)`?**

- `COUNT(*)` counts **every output row**, including `NULL`-padded rows for unmatched records. Bình would be counted as **1**.
- `COUNT(o.order_id)` counts only rows where `order_id` is non-`NULL`; because it is the right-side PK, the result is 0 for customers without orders.

To count **paid orders** while still keeping all customers:

```sql
SELECT
    c.customer_id,
    c.full_name,
    COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
GROUP BY c.customer_id, c.full_name
ORDER BY c.customer_id;
```

`paid_order_count` results are **1, 0, 1, 0** for An, Bình, Chi, Dũng, respectively.

Placing `o.status = 'PAID'` inside `ON` keeps customers without `PAID` orders. Moving this condition down to `WHERE` drops Bình and Dũng from the report instead of showing 0.

## 14. Comparing All Joins on the Same Dataset

| Operation | Unmatched Left Row | Unmatched Right Row | Left Row Matching Multiple Right Rows | Right Attributes in Result? |
|---|---|---|---|---|
| **INNER JOIN** | Dropped | Dropped | Emits multiple pairs | Yes, when selected |
| **LEFT OUTER JOIN** | **Kept**, right part `NULL` | Dropped | Emits multiple pairs | Yes, may be `NULL` |
| **RIGHT OUTER JOIN** | Dropped | **Kept**, left part `NULL` | Emits multiple pairs | Yes |
| **FULL OUTER JOIN** | **Kept** | **Kept** | Emits multiple pairs | Yes, may be `NULL` |
| **LEFT SEMI-JOIN** | Dropped | N/A | **Not multiplied by partner count** | **No** |
| **LEFT ANTI-JOIN** | **Kept when no partner** | N/A | Dropped if partner exists | **No** |

With the customer–order data in Section 3:

| Question | Suitable Operation | Result by Customer |
|---|---|---|
| View only real customer–order pairs | INNER JOIN | An×2, Chi×1, Dũng×1 |
| View all customers with orders if any | LEFT OUTER JOIN | An×2, Bình×1 empty order, Chi×1, Dũng×1 |
| Customers with **at least one** order | SEMI-JOIN / `EXISTS` | An, Chi, Dũng |
| Customers **with no orders** | ANTI-JOIN / `NOT EXISTS` | Bình |
| Customers with **at least one PAID order** | Conditional SEMI-JOIN | An, Chi |
| Customers **with no PAID orders** | Conditional ANTI-JOIN | Bình, Dũng |
| Reconcile both sides of external import | FULL OUTER JOIN | Customers lacking import rows and import rows lacking customers |

Notation `An×2` describes **two output rows corresponding to two orders**, not two distinct customers.

## 15. Relational Algebra Perspective: Combining Matching and Unmatched Parts

Outer join can be understood as **inner join plus unmatched rows padded with missing values**. In a theoretical model **extended with absence markers**, the idea of left outer join is:

```text
LEFT_OUTER(R, S, θ)
  = matching pairs of R ⋈θ S
    ∪ rows of R having no partner in S,
      extended with empty S attributes
```

Right outer join works symmetrically on the right side. Full outer join unions matching pairs with **unmatched rows from both sides**.

Important: **classical relational algebra lacks SQL's `NULL` concept as an ordinary value**. Therefore outer join is usually considered an **extension** over basic operators; do not treat `NULL` markers in SQL tables as an undisputed part of the pure set model.

### Outer Joins Do Not Always Reorder Arbitrarily Like Inner Joins

With inner joins under proper conditions, many algebraic equivalences allow the optimizer to reorder joins. However, **outer joins generate additional `NULL`-padded rows**, so arbitrarily reordering joins, pushing filters, or commuting joins can alter results.

For example, "All customers, alongside paid orders" differs from "Get customers who have paid orders". Moving `status = 'PAID'` from `ON` to `WHERE` created that exact difference.

This is why reading execution plans and optimizing queries must always **preserve business semantics**, not merely shorten SQL text.

### Relationship Between Semi-Join and Distributed Optimization

Semi-join can help systems **filter candidates before transmitting data**. For example, when data is distributed across two sites, if we only want customer IDs from `R` that have at least one order in `S`, a key set can reduce the rows transferred rather than shipping all order data.

This is a classic optimization idea, yet actual effectiveness still depends on selectivity, key size, round trips, network, and the DBMS optimizer. **Semi-join is not a magic command guaranteeing a distributed query is always faster.**

## 16. Choosing Joins from Business Rules

Before writing SQL, ask yourself:

1. **What is the primary subject of the question?** E.g., a list of customers or a list of orders?
2. **Must unlinked subjects be preserved?** If yes, look at `LEFT/RIGHT/FULL OUTER JOIN`.
3. **Are details from the other table needed?** If you only need "yes/no", look at `EXISTS`/`NOT EXISTS`.
4. **Can one subject match multiple rows?** If yes, `JOIN` can multiply rows; compute sums and counts properly.
5. **What does the match condition include?** Just customer ID, or only `PAID` orders, date ranges, active status?
6. **Are there `NULL` columns or staging data without FKs?** Understand how `NULL` affects joins and negation.
7. **Must both sides be preserved?** Reconciling data from two systems usually calls for `FULL OUTER JOIN` or two directional anti-joins.
8. **Which syntax does the DBMS support and how does the optimizer execute it?** Verify the target engine's behavior instead of assuming all products are identical.

### Quick Selection Examples

| Business Need | Usually Clear SQL Pattern |
|---|---|
| Display all products, even unsold ones | `products LEFT JOIN order_items` |
| Find products that have ever been sold | `WHERE EXISTS (...)` |
| Find products never sold | `WHERE NOT EXISTS (...)` |
| Find departments with no employees | `WHERE NOT EXISTS` from `departments` to `employees` |
| List employees and managers, including top leaders | `employees e LEFT JOIN employees m` |
| Reconcile two ID lists from independent systems | `FULL OUTER JOIN` on matching key, classify missing sides |
| Report `PAID` order count per customer including 0 | `LEFT JOIN` with `PAID` condition in `ON`, using `COUNT(o.order_id)` |
| Get customers with no orders in the last 30 days | `NOT EXISTS` with date condition on orders table |

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `INNER JOIN` when unmatched rows must be kept | Loses customers/products without transactions | Use `LEFT/RIGHT/FULL OUTER JOIN` for the side to preserve |
| Thinking `LEFT JOIN` always yields the exact left row count | Can undercount/miscount because one left matches multiple right rows | Check relationship multiplicity, group/count on proper keys |
| Wanting customers with orders yet using `JOIN` without handling duplicates | Customers with multiple orders appear multiple times | Use `EXISTS` if only existence is needed |
| Using `NOT IN` when subquery can return `NULL` | May unexpectedly get an empty result set | Prefer `NOT EXISTS` |
| Using `WHERE right.status = 'PAID'` after `LEFT JOIN` while wanting to keep all left rows | Drops rows without `PAID` orders | Place matching condition inside `ON` |
| Using `WHERE right.note IS NULL` to find non-matches | Wrongly picks matching rows that happen to have blank notes | Check a non-nullable right key or use `NOT EXISTS` |
| Using `COUNT(*)` to count child records through `LEFT JOIN` | Non-existent child still gets counted as 1 | `COUNT(right.id)` on a non-nullable column |
| Confusing "no `PAID` orders" with "no orders at all" | Wrongly excludes customers with `NEW` orders | Put business condition inside existence expression |
| Assuming SQL always has set semantics | Surprised by duplicate rows from `JOIN` | Distinguish sets from bags and use `DISTINCT` deliberately |
| Treating staging tables without FKs as core schema design | Allows orphan records into transactions | Reconcile first, enforce FKs on official tables |
| Optimizing by arbitrarily reordering outer joins | Makes `NULL`-padded rows disappear | Prove semantic equivalence before rewriting |

## 18. Practice Exercises

### Exercise 1. Counting Rows of LEFT JOIN

Given `R` has 3 rows `A`, `B`, `C`. In `S`:

- `A` matches 2 rows.
- `B` matches no rows.
- `C` matches 3 rows.

**Question:** How many rows does `R LEFT JOIN S` have?

**Answer:** **6 rows**: 2 for `A`, 1 `NULL`-padded row for `B`, and 3 for `C`. Left outer join does not guarantee the row count equals the left table's row count.

### Exercise 2. Predicting Semi-Join and Anti-Join

Data from Section 3: An has two orders, Bình has no orders, Chi has one `PAID` order, Dũng has one `NEW` order.

**Task:** State the result of:

- Semi-join customers with **all orders**.
- Anti-join customers with **all orders**.
- Semi-join customers with **PAID orders**.
- Anti-join customers with **PAID orders**.

**Answer:** **{An, Chi, Dũng}**; **{Bình}**; **{An, Chi}**; **{Bình, Dũng}**, respectively.

### Exercise 3. Fixing a Query That Drops Customers

Given:

```sql
SELECT c.customer_id, COUNT(o.order_id)
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'PAID'
GROUP BY c.customer_id;
```

**Task:** Fix it to return all customers, even when paid order count is 0.

**One answer:**

```sql
SELECT c.customer_id, COUNT(o.order_id) AS paid_order_count
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID'
GROUP BY c.customer_id
ORDER BY c.customer_id;
```

**Explanation:** Move `PAID` condition into `ON` and use `COUNT(o.order_id)`.

### Exercise 4. Finding Departments Without Employees

Given `departments(department_id, department_name)` and `employees(employee_id, department_id)`. Write a query finding departments **without employees**, preserving department names.

**One answer:**

```sql
SELECT d.department_id, d.department_name
FROM departments AS d
WHERE NOT EXISTS (
    SELECT 1
    FROM employees AS e
    WHERE e.department_id = d.department_id
);
```

The query directly expresses an anti-join on department key.

### Exercise 5. Explaining RIGHT JOIN

Customers table has IDs 1, 2. External import table has order 201 with customer ID 1 and order 202 with customer ID 99. Why does:

```sql
customers RIGHT JOIN imported_orders
    ON customers.customer_id = imported_orders.customer_id
```

still include order 202?

**Answer:** Because `RIGHT JOIN` keeps **all rows from `imported_orders`**, even with no matching customer row. Customer columns on order 202 receive `NULL` padding.

### Exercise 6. The NOT IN Trap

A subquery returns two values `(1, NULL)`. What happens to `customer_id NOT IN (subquery)` when `customer_id = 2`?

**Answer:** The expression evaluates to **UNKNOWN**, not TRUE; `WHERE` drops that row. For anti-join on keys that may be nullable on the right source, using `NOT EXISTS` is usually safer.

### Exercise 7. Multiple-Choice Join Distinction

To retrieve **each customer row having at least one order** while **not needing order data**, which option describes it most directly?

A. `FULL OUTER JOIN`.

B. `WHERE EXISTS (SELECT 1 FROM orders ... )`.

C. Unconditional `LEFT JOIN`.

D. `WHERE NOT EXISTS (SELECT 1 FROM orders ... )`.

**Answer:** **B**, corresponding to semi-join. **D** corresponds to anti-join; the other options do not directly express the existence condition.

### Exercise 8. Reconciling Two Sources

A system has two customer ID lists:

```text
CRM:      {1, 2, 3}
BILLING:  {1, 3, 5}
```

**Task:** Under full reconciliation, which IDs are on both sides, only in CRM, and only in BILLING?

**Answer:** **Both: {1, 3}**; **CRM only: {2}**; **BILLING only: {5}**. This can be done using `FULL OUTER JOIN` and classifying non-nullable key columns, or with two directional anti-joins combined with intersection.

## 19. Key Takeaways

- **INNER JOIN** takes only matching pairs; **LEFT/RIGHT/FULL OUTER JOIN** also keeps unmatched rows on one or both sides, padding missing parts with `NULL` in SQL.
- **SEMI-JOIN** returns left rows **having at least one partner**, without multiplying by right-side match count; in SQL, `EXISTS` expresses this clearly.
- **ANTI-JOIN** returns left rows **having no partner**; in SQL, `NOT EXISTS` is usually suitable and less risky than `NOT IN` when `NULL`s exist.
- With outer joins, conditions placed in **`ON`** differ from filters in **`WHERE`**. `LEFT JOIN` can still drop left rows if `WHERE` filters out `NULL`-padded rows.
- **Classical relational algebra uses sets**, whereas **SQL usually uses multisets and three-valued logic**. Thus, consider result multiplicity, `NULL`, and choices of `COUNT`/`DISTINCT` when aggregating.
- Choose joins from the **business question**: need matching pair details, need to preserve missing rows, need to check partner existence, or need to find subjects lacking partners.

Understanding outer join, semi-join, and anti-join is foundational for writing accurate queries, reconciling data, evaluating referential integrity, and selecting effective processing strategies on a database management system.

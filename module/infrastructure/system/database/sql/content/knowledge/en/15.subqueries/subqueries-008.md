# Choosing Between JOIN, Subqueries, and CTEs by Purpose in SQL

When a query needs data from multiple sources or requires multi-step calculations, you often have more than one way to write the SQL. For instance, to find **customers who have made a payment**, you could connect customers and orders with a `JOIN`, check existence with `EXISTS`, or filter keys using an `IN` subquery. For a revenue report, you could aggregate inside a derived table, use a correlated subquery, or break the logic into `WITH ... AS (...)` steps—known as a **CTE** (*Common Table Expression*).

Those alternatives **are not always interchangeable**. A `JOIN` can duplicate a customer across multiple orders; `EXISTS` only answers yes or no; a scalar subquery requires at most one row; and a CTE mainly names and structures processing stages. Choosing the right construct is first a decision about **result semantics**, and only then about readability and performance.

This lesson belongs to the **Subqueries** chapter of the **Database SQL** module. We will use a self-contained PostgreSQL dataset, solve the same categories of problems with multiple techniques, and examine outputs, `NULL` risks, JOIN row multiplication, and how to evaluate performance without relying on myths.

## 1. Four Tools to Distinguish

### 1.1. JOIN: Combining Data Sources

`JOIN` builds output by pairing rows from two sources based on a condition. It is the natural choice when you need **columns from multiple tables** or want to combine related rows.

~~~sql
SELECT
    kh.ho_ten,
    dh.id AS ma_don
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id;
~~~

This is a syntax illustration, not the tables created later in the lesson. It returns **one row per matching customer–order pair**. A customer with three orders typically appears three times.

### 1.2. Subquery: Nesting a SELECT Inside Another Query

A subquery appears in several positions:

- Inside `WHERE`, testing conditions such as `IN`, `EXISTS`, or `NOT EXISTS`.
- Inside `SELECT`, returning a single value per row, typically a **scalar subquery**.
- Inside `FROM` or `JOIN`, acting as a tabular data source called a **derived table**.
- Inside `HAVING`, comparing a group aggregate against a value computed by another query.

Example checking whether a customer has orders:

~~~sql
SELECT kh.ho_ten
FROM khach_hang AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
);
~~~

Here the subquery answers **whether at least one row exists**, without pulling order rows into the outer output.

### 1.3. CTE: Naming an Intermediate Result Within the Same Statement

~~~sql
WITH don_paid AS (
    SELECT id, khach_hang_id
    FROM don_hang
    WHERE trang_thai = 'PAID'
)
SELECT kh.ho_ten, dp.id
FROM khach_hang AS kh
JOIN don_paid AS dp
    ON dp.khach_hang_id = kh.id;
~~~

`don_paid` is declared in the `WITH` clause; its scope is limited to the **current statement**, not a permanent table for subsequent statements to query.

CTEs are especially helpful for structuring a query **into named steps**, particularly when there are multiple filters, aggregations, rankings, or an intermediate result referenced in multiple places.

### 1.4. Derived Table: A Subquery in a Data-Source Position

~~~sql
SELECT kh.ho_ten, x.so_don
FROM khach_hang AS kh
LEFT JOIN (
    SELECT khach_hang_id, COUNT(*) AS so_don
    FROM don_hang
    GROUP BY khach_hang_id
) AS x
    ON x.khach_hang_id = kh.id;
~~~

Derived table `x` has one row per `khach_hang_id`, so joining it to customers does not multiply rows per order.

**Key distinction:** both CTEs and derived tables produce a **logical data source** for downstream query steps; `JOIN` is an **operation that combines sources**; and subqueries inside `EXISTS` or scalar expressions serve other roles. A single SQL statement can use **`JOIN`, subqueries, and CTEs together**.

## 2. Quick Selection Table by Purpose

| What are you trying to do? | Usually best approach | Why? |
|---|---|---|
| Get customer names paired with each order | `JOIN ... ON` | Need columns from both tables and one row per matching pair |
| Keep customers who have no orders | `LEFT JOIN` | Preserves the left side even when the right side has no match |
| Only ask "does the customer have a PAID order?" | `EXISTS` | Existence check; does not duplicate customers per order |
| Ask "does the customer have no PAID order?" | `NOT EXISTS` | Expresses non-existence and avoids the `NOT IN` NULL trap |
| Filter IDs belonging to a set returned by another query | `IN (SELECT ...)` or `EXISTS` | Expresses membership/existence |
| Compare against a shared total or average | Scalar subquery | Needs a single value as threshold |
| Show order count for every customer | `LEFT JOIN` to a `GROUP BY` result, or scalar subquery | Keeps counts at one row per customer |
| Aggregate detail lines before joining to orders | Derived table/CTE + `JOIN` | Controls granularity and avoids row multiplication |
| Multiple stages of filtering, aggregation, and ranking | CTE | Names each step cleanly for readability and maintenance |
| Reuse one intermediate result multiple times in one statement | CTE | Avoids repeating SQL text, though it does not promise single execution |
| Fetch one dependent row per outer row | `LATERAL`/`APPLY` or window function | Handy for "latest record per entity" |
| Traverse hierarchical data such as an org tree | Recursive CTE | Uses `WITH RECURSIVE` in supporting DBMSs |

There is no rule that "subqueries are always slower than JOINs" or "CTEs are always faster than subqueries." The primary decisions are **desired row count**, **existence semantics**, **SQL clarity**, and **`NULL` handling**. Performance comes afterward via execution plans and real data.

## 3. PostgreSQL Practice Dataset

Examples use a small sales database. Run these commands in a **test PostgreSQL** instance within a single connection session. `TEMP` tables exist only for the current session, avoiding persistent business tables in your database.

### 3.1. Creating Customers, Orders, Products, and Order Details Tables

~~~sql
CREATE TEMP TABLE jc_khach_hang (
    id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    khu_vuc VARCHAR(20) NOT NULL
);

CREATE TEMP TABLE jc_don_hang (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL
        REFERENCES jc_khach_hang(id),
    ngay_dat DATE NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TEMP TABLE jc_san_pham (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);

CREATE TEMP TABLE jc_chi_tiet_don (
    don_hang_id INTEGER NOT NULL
        REFERENCES jc_don_hang(id),
    san_pham_id INTEGER NOT NULL
        REFERENCES jc_san_pham(id),
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0),
    PRIMARY KEY (don_hang_id, san_pham_id)
);
~~~

Core relationships:

~~~text
jc_khach_hang (1) ── (N) jc_don_hang
                              │
                              │ (1)
                              │
                              └── (N) jc_chi_tiet_don (N) ── (1) jc_san_pham
~~~

A customer can have many orders. Each order can have multiple product line items, or zero items. `don_gia` in the detail table is the unit price recorded on that order line, not necessarily the product table's current price.

### 3.2. Loading Sample Data

~~~sql
INSERT INTO jc_khach_hang (id, ho_ten, khu_vuc) VALUES
    (1, 'An',   'Bắc'),
    (2, 'Bình', 'Nam'),
    (3, 'Chi',  'Bắc'),
    (4, 'Dũng', 'Trung'),
    (5, 'Hà',   'Nam');

INSERT INTO jc_don_hang
    (id, khach_hang_id, ngay_dat, trang_thai)
VALUES
    (101, 1, DATE '2026-11-01', 'PAID'),
    (102, 1, DATE '2026-11-03', 'NEW'),
    (103, 2, DATE '2026-11-04', 'PAID'),
    (104, 2, DATE '2026-11-05', 'CANCELLED'),
    (105, 4, DATE '2026-11-06', 'PAID'),
    (106, 4, DATE '2026-11-08', 'PAID'),
    (107, 5, DATE '2026-11-09', 'NEW');

INSERT INTO jc_san_pham (id, ten) VALUES
    (10, 'Sách SQL'),
    (20, 'Sổ tay'),
    (30, 'Bút');

INSERT INTO jc_chi_tiet_don
    (don_hang_id, san_pham_id, so_luong, don_gia)
VALUES
    (101, 10, 2, 100000),
    (101, 20, 1,  30000),
    (102, 30, 3,  10000),
    (103, 10, 1, 100000),
    (103, 30, 2,  10000),
    (104, 20, 1,  30000),
    (105, 20, 2,  30000),
    (105, 30, 1,      0);
~~~

The dataset has **5 customers**, **7 orders**, **3 products**, and **8 detail lines**.

Cases deliberately included:

- **Chi (ID 3) has no orders**.
- **Hà (ID 5) has one NEW order and no PAID orders**.
- **Dũng (ID 4) has two PAID orders**, where order 106 has no detail lines yet.
- Orders 101 and 103 have **multiple detail lines**, so direct JOINs can multiply rows.
- One line of order 105 has `don_gia = 0`, yet it is still a real detail row.

### 3.3. Reference Results for Verification

Total amount per order, adopting the convention of displaying 0 for orders without detail lines:

| Order | Customer | Status | Detail line count | Total amount |
|---:|---|---|---:|---:|
| 101 | An | PAID | 2 | 230000 |
| 102 | An | NEW | 1 | 30000 |
| 103 | Bình | PAID | 2 | 120000 |
| 104 | Bình | CANCELLED | 1 | 30000 |
| 105 | Dũng | PAID | 2 | 60000 |
| 106 | Dũng | PAID | 0 | 0 |
| 107 | Hà | NEW | 0 | 0 |

Totals by **PAID orders**:

| Customer | PAID order count | Total from PAID order details |
|---|---:|---:|
| An | 1 | 230000 |
| Bình | 1 | 120000 |
| Chi | 0 | 0 |
| Dũng | 2 | 60000 |
| Hà | 0 | 0 |

This is the sum of **detail lines on PAID orders in the sample data**. Do not treat it automatically as real accounting revenue, since production systems involve taxes, refunds, discounts, and recognition timing.

## 4. Case 1: Need Columns from Two Tables → JOIN

Requirement: **list each order alongside its customer's name**.

~~~sql
SELECT
    dh.id AS ma_don,
    kh.ho_ten,
    dh.trang_thai,
    dh.ngay_dat
FROM jc_don_hang AS dh
JOIN jc_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
ORDER BY dh.id;
~~~

Result:

| ma_don | ho_ten | trang_thai | ngay_dat |
|---:|---|---|---|
| 101 | An | PAID | 2026-11-01 |
| 102 | An | NEW | 2026-11-03 |
| 103 | Bình | PAID | 2026-11-04 |
| 104 | Bình | CANCELLED | 2026-11-05 |
| 105 | Dũng | PAID | 2026-11-06 |
| 106 | Dũng | PAID | 2026-11-08 |
| 107 | Hà | NEW | 2026-11-09 |

Here `JOIN` emits **one row per order**, because every order references exactly one customer via its foreign key. `kh.id = dh.khach_hang_id` reflects the data relationship.

### 4.1. JOIN Can Multiply Rows in a One-to-Many Relationship

If you reverse direction and start from customers:

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    dh.id AS ma_don
FROM jc_khach_hang AS kh
JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id, dh.id;
~~~

The output has **7 rows**. An appears twice, Bình twice, and Dũng twice. **Chi does not appear** because Chi has no orders.

That is not a SQL bug: every matching pair generates a row. Yet if the requirement is "a list of customers who have placed an order, **one row per customer**," a direct JOIN needs extra work or should be replaced by `EXISTS`.

### 4.2. Keeping Customers Without Orders → LEFT JOIN

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    dh.id AS ma_don
FROM jc_khach_hang AS kh
LEFT JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id, dh.id;
~~~

The result has **8 rows**: seven customer–order pairs plus one row for **Chi** with `ma_don = NULL`.

`LEFT JOIN` helps when you must preserve the entire left side to show customers with no related rows. Still, if you want **one row per customer**, a JOIN still duplicates customers with multiple orders; you need `GROUP BY`, an aggregated table, or an existence check.

### 4.3. Determine Output Grain Before Writing a JOIN

Before writing a JOIN, ask:

> "Does each row in the final result represent **one customer**, **one order**, or **one product line item in an order**?"

If the target is one row per order, you can join customers 1:1 to orders without multiplying orders. However, joining `jc_chi_tiet_don` too produces **one row per detail line** for orders that have details, and drops orders without details under an INNER JOIN. That change fits a line-item report, but breaks an order-level summary.

## 5. Case 2: Only Checking Existence → EXISTS

Requirement: **list customers with at least one PAID order, exactly one row per customer**.

### 5.1. A Direct JOIN Can Duplicate Customers

~~~sql
SELECT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
WHERE dh.trang_thai = 'PAID'
ORDER BY kh.id;
~~~

Result is **4 rows**:

| id | ho_ten |
|---:|---|
| 1 | An |
| 2 | Bình |
| 4 | Dũng |
| 4 | Dũng |

Dũng has two PAID orders (105 and 106), so Dũng appears twice. When you only ask **yes or no**, you do not want individual order records in the outer result.

### 5.2. EXISTS Expresses "Yes or No" Directly

~~~sql
SELECT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
WHERE EXISTS (
    SELECT 1
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

Result:

| id | ho_ten |
|---:|---|
| 1 | An |
| 2 | Bình |
| 4 | Dũng |

`EXISTS` evaluates to TRUE if the subquery returns **at least one row**. It does not add extra outer rows for additional PAID orders. Thus each customer from `jc_khach_hang` appears at most once, assuming no duplicate IDs in the customers table.

In this query:

- `kh.id` is a column from the **outer** query.
- `dh.khach_hang_id` and `dh.trang_thai` are columns from the **inner** query.
- `dh.khach_hang_id = kh.id` makes the subquery **correlated** with the outer row.

### 5.3. Why Write SELECT 1 Inside EXISTS?

~~~sql
WHERE EXISTS (
    SELECT 1
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
)
~~~

`EXISTS` cares only **whether the subquery returns any row**, ignoring specific values in the `SELECT` list. Therefore `SELECT 1` is a readable convention emphasizing pure existence.

Do not think SQL literally fetches the number `1` to compare it. Semantically, `EXISTS (SELECT 1 ...)` and `EXISTS (SELECT dh.id ...)` are equivalent for existence checks. Optimizers often execute it as a **semi-join** rather than manually running the full subquery per row.

### 5.4. Can JOIN DISTINCT Replace EXISTS?

On this small problem:

~~~sql
SELECT DISTINCT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
WHERE dh.trang_thai = 'PAID'
ORDER BY kh.id;
~~~

also returns An, Bình, and Dũng once each. However, `DISTINCT` deduplicates **after generating paired rows**, whereas `EXISTS` states the existence question up front.

When you only need existence and no columns from orders, **`EXISTS` is usually clearer**. Do not assume `DISTINCT` is always wrong or `EXISTS` is always faster; plan choice depends on the optimizer and data.

## 6. Case 3: Checking Non-Existence → NOT EXISTS

Requirement: **find customers who have no PAID orders**.

~~~sql
SELECT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
WHERE NOT EXISTS (
    SELECT 1
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

Result:

| id | ho_ten |
|---:|---|
| 3 | Chi |
| 5 | Hà |

- **Chi:** has no orders at all.
- **Hà:** has order 107, which is NEW rather than PAID.

Both satisfy "has no PAID order," though for different reasons.

### 6.1. "No Orders" Differs from "No PAID Orders"

If the goal shifts to **customers who have never placed any order**, remove the status condition:

~~~sql
SELECT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
WHERE NOT EXISTS (
    SELECT 1
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
)
ORDER BY kh.id;
~~~

Only **Chi** is returned.

`NOT EXISTS` strictly negates the set described inside the subquery. It has no implicit notion of "valid order" or "revenue-generating order"; any such conditions must be stated explicitly.

### 6.2. LEFT JOIN ... IS NULL as an Anti-Join Pattern

You can also find customers without PAID orders using:

~~~sql
SELECT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
LEFT JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
   AND dh.trang_thai = 'PAID'
WHERE dh.id IS NULL
ORDER BY kh.id;
~~~

The result is still Chi and Hà. This is the **anti-join** pattern using `LEFT JOIN` and testing a **non-nullable key on the right-hand source**.

`NOT EXISTS` typically expresses "no matching row exists" more concisely, especially with multi-column predicates. Both can perform well; inspect `EXPLAIN` on real data when performance matters.

## 7. IN, EXISTS, and the NOT IN Trap with NULL

### 7.1. IN: Value Belongs to a Subquery Result Set

~~~sql
SELECT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
WHERE kh.id IN (
    SELECT dh.khach_hang_id
    FROM jc_don_hang AS dh
    WHERE dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

The result is again **An, Bình, Dũng**. `IN` is very natural when a subquery returns a single ID column for membership comparison.

In our practice dataset, `dh.khach_hang_id` is `NOT NULL`, so `NULL` does not appear in the key set. Still, for other subqueries that may emit `NULL`, remember SQL's three-valued logic.

### 7.2. Why Can NOT IN Unexpectedly Return Zero Rows?

Try this standalone PostgreSQL example:

~~~sql
SELECT a.id
FROM (
    VALUES (1), (2), (3)
) AS a(id)
WHERE a.id NOT IN (
    SELECT b.id
    FROM (
        VALUES (1), (NULL::INTEGER)
    ) AS b(id)
)
ORDER BY a.id;
~~~

**Result: zero rows.**

For `a.id = 1`, the set contains 1, so `NOT IN` is FALSE. For `a.id = 2` or `3`, neither matches any concrete value, yet the inner set **contains NULL**. Comparing against NULL produces UNKNOWN, preventing `NOT IN` from evaluating to TRUE, so `WHERE` drops the row.

This is one of the most common bugs when writing "not in set" via `NOT IN`.

### 7.3. When Is NOT IN Still Safe to Use?

When you are certain **neither the outer expression nor any subquery value can be NULL**, and data types match, `NOT IN` can state the requirement clearly.

Example using `jc_don_hang.khach_hang_id NOT NULL`:

~~~sql
SELECT kh.id, kh.ho_ten
FROM jc_khach_hang AS kh
WHERE kh.id NOT IN (
    SELECT dh.khach_hang_id
    FROM jc_don_hang AS dh
    WHERE dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

This returns Chi and Hà on our dataset. Nonetheless, whenever a subquery might produce NULL from another table or expression, **`NOT EXISTS` is generally safer and expresses non-existence more cleanly**.

Do not try to fix `NOT IN` by adding `DISTINCT` inside the subquery: `DISTINCT` does not remove `NULL` in a way that avoids `UNKNOWN` comparisons.

### 7.4. EXISTS and IN Are Not Equivalent in Every Case

In the example filtering customers by PAID order IDs, both give identical outputs. Still, be careful:

- `EXISTS` checks **row existence**, rather than comparing one concrete value to a set.
- `IN` compares **a value** against values in a set.
- `NULL` on the outer expression or inside the set can make `IN` return UNKNOWN.
- Multi-column subqueries or complex correlation conditions require checking exact syntax and semantics.
- `EXISTS` is usually cleaner when linking **multiple columns** between inner and outer queries.

**Choose by meaning first:** "is there a matching row?" → `EXISTS`; "is this value in a list?" → `IN`; "is there no matching row?" → `NOT EXISTS`.

## 8. Case 4: Need a Single Value to Compare → Scalar Subquery

A **scalar subquery** is a subquery placed in an expression slot that returns at most **one row and one column**.

Example: find orders placed on the **latest date in the table**.

~~~sql
SELECT
    dh.id,
    dh.khach_hang_id,
    dh.ngay_dat
FROM jc_don_hang AS dh
WHERE dh.ngay_dat = (
    SELECT MAX(ngay_dat)
    FROM jc_don_hang
)
ORDER BY dh.id;
~~~

`SELECT MAX(ngay_dat) ...` returns **one value**, `2026-11-09`. The outer query selects order **107**.

If multiple orders share that latest date, the outer query returns **all of them**, even though the scalar subquery returns a single date. That matches "every order on the latest date."

### 8.1. Uncorrelated Subquery

`SELECT MAX(ngay_dat) FROM jc_don_hang` references no outer column. It is an **uncorrelated subquery**.

An aggregate expression like `MAX` without `GROUP BY` normally returns one row—even on an empty table (where its value is `NULL`). Thus it fits scalar subquery positions well.

### 8.2. What If a Scalar Subquery Returns Multiple Rows?

Misguided example:

~~~sql
-- Likely error: subquery returns multiple IDs.
SELECT kh.id
FROM jc_khach_hang AS kh
WHERE kh.id = (
    SELECT khach_hang_id
    FROM jc_don_hang
);
~~~

`jc_don_hang` has multiple rows, so the subquery returns many values. In PostgreSQL, a scalar subquery used with `=` as shown above must return **at most one row**; multiple rows raise an error.

The fix depends on your goal:

- Want "customer ID belongs to the ordering IDs" → `IN` or `EXISTS`.
- Want "ID equals one uniquely defined value" → define how to pick that single value, such as an aggregate or an intentional `ORDER BY ... LIMIT 1`.
- Want columns from every order row → use `JOIN`.

**Never slap on `LIMIT 1` just to silence the error** without knowing why a single row is needed and what rule selects it.

### 8.3. Scalar Subquery Returning 0 Rows and NULL

When a scalar subquery returns **0 rows**, it evaluates to NULL:

~~~sql
SELECT (
    SELECT dh.id
    FROM jc_don_hang AS dh
    WHERE dh.id = -999
) AS ma_don_khong_ton_tai;
~~~

Result: one row containing `NULL`. If that result is used with `=`, three-valued logic causes `WHERE` to drop rows.

This differs from `EXISTS`: `EXISTS` evaluates to FALSE when the subquery has zero rows, regardless of column values.

## 9. Correlated Subqueries to Compute Per-Row Metrics

Requirement: **display every customer along with their PAID order count**, including customers with 0 PAID orders.

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    (
        SELECT COUNT(*)
        FROM jc_don_hang AS dh
        WHERE dh.khach_hang_id = kh.id
          AND dh.trang_thai = 'PAID'
    ) AS so_don_paid
FROM jc_khach_hang AS kh
ORDER BY kh.id;
~~~

Result:

| id | ho_ten | so_don_paid |
|---:|---|---:|
| 1 | An | 1 |
| 2 | Bình | 1 |
| 3 | Chi | 0 |
| 4 | Dũng | 2 |
| 5 | Hà | 0 |

This is a **correlated scalar subquery** because of `dh.khach_hang_id = kh.id`. The count varies per outer customer row.

### 9.1. Why Does COUNT(*) Return 0?

An ungrouped `COUNT(*)` aggregate over an empty set returns `0`, so customers without PAID orders receive `0`. With `SUM`, `AVG`, `MIN`, or `MAX`, an empty set returns `NULL`.

Example summing amounts from PAID order details:

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    (
        SELECT SUM(ct.so_luong * ct.don_gia)
        FROM jc_don_hang AS dh
        JOIN jc_chi_tiet_don AS ct
            ON ct.don_hang_id = dh.id
        WHERE dh.khach_hang_id = kh.id
          AND dh.trang_thai = 'PAID'
    ) AS tong_paid
FROM jc_khach_hang AS kh
ORDER BY kh.id;
~~~

Result: An 230000, Bình 120000, Chi NULL, Dũng 60000, Hà NULL.

`SUM` over a group with no matching detail lines returns NULL; if a report wants `0`, wrap it in `COALESCE(..., 0)`. When you must distinguish "no data yet" from "confirmed total of 0," keep supporting metrics or model missingness explicitly.

### 9.2. Must the Subquery Physically Execute One Row at a Time?

**Logically**, the subquery depends on the outer row's `kh.id`. Yet you must not conclude PostgreSQL literally scans the entire orders table once per customer. The optimizer may use an index, decorrelate into a JOIN, or pick another plan depending on the query.

With many customers and multiple summary metrics, writing several separate correlated subqueries can become hard to read or costly; a pre-aggregated derived table plus JOIN or a CTE is often worth considering.

## 10. Same PAID-Order-Count Problem: Correlated Subquery vs. Aggregated JOIN?

Section 9's query emits one row per customer. You can write it as **aggregate first, JOIN second**.

### 10.1. Derived Table Inside LEFT JOIN

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(ds.so_don_paid, 0) AS so_don_paid
FROM jc_khach_hang AS kh
LEFT JOIN (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don_paid
    FROM jc_don_hang
    WHERE trang_thai = 'PAID'
    GROUP BY khach_hang_id
) AS ds
    ON ds.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

The output matches Section 9: `1, 1, 0, 2, 0` by customer ID.

**Why is this right?** Derived table `ds` has **at most one row per `khach_hang_id`** due to `GROUP BY`. `LEFT JOIN` against customers does not multiply customer rows; customers with no PAID group are preserved with `ds.so_don_paid = NULL`, and `COALESCE` converts it to `0`.

### 10.2. Comparing the Two Expressions

| Criterion | Correlated scalar subquery | LEFT JOIN aggregated derived table |
|---|---|---|
| Meaning | For each customer, compute one metric from related orders | Build a per-customer metrics table, then join |
| Example output | One row per customer | One row per customer |
| Keeping customers without orders | Automatically kept since outer source is customers | Use `LEFT JOIN` |
| Adding more summary columns | May require extra subqueries or restructuring | Add aggregate expressions inside the same derived table |
| Row-multiplication risk | Never multiplies outer rows when truly scalar | Never multiplies when derived table has at most one row per join key |
| Performance | Depends on optimizer, indexes, and scale | Depends on optimizer, indexes, and scale |

Do not claim one style is always superior. For a single compact metric, a correlated subquery can be very clear. For multiple metrics keyed the same way, an aggregated derived table or CTE is usually easier to read and maintain.

## 11. Derived Tables: Compute at One Level, Then JOIN at Another

Requirement: **list every order along with its total amount**, including orders without detail lines.

~~~sql
SELECT
    dh.id AS ma_don,
    kh.ho_ten,
    dh.trang_thai,
    COALESCE(tong.tong_tien, 0) AS tong_tien
FROM jc_don_hang AS dh
JOIN jc_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
LEFT JOIN (
    SELECT
        ct.don_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_tien
    FROM jc_chi_tiet_don AS ct
    GROUP BY ct.don_hang_id
) AS tong
    ON tong.don_hang_id = dh.id
ORDER BY dh.id;
~~~

Result:

| ma_don | ho_ten | trang_thai | tong_tien |
|---:|---|---|---:|
| 101 | An | PAID | 230000 |
| 102 | An | NEW | 30000 |
| 103 | Bình | PAID | 120000 |
| 104 | Bình | CANCELLED | 30000 |
| 105 | Dũng | PAID | 60000 |
| 106 | Dũng | PAID | 0 |
| 107 | Hà | NEW | 0 |

Inside the derived table:

~~~sql
SELECT
    don_hang_id,
    SUM(so_luong * don_gia) AS tong_tien
FROM jc_chi_tiet_don
GROUP BY don_hang_id
~~~

each `don_hang_id` produces **at most one result row**. Thus joining it to orders keeps one row per order without multiplying by line items.

### 11.1. Counting Detail Lines at the Same Level

~~~sql
SELECT
    dh.id,
    COALESCE(tong.so_dong, 0) AS so_dong,
    COALESCE(tong.tong_tien, 0) AS tong_tien
FROM jc_don_hang AS dh
LEFT JOIN (
    SELECT
        don_hang_id,
        COUNT(*) AS so_dong,
        SUM(so_luong * don_gia) AS tong_tien
    FROM jc_chi_tiet_don
    GROUP BY don_hang_id
) AS tong
    ON tong.don_hang_id = dh.id
ORDER BY dh.id;
~~~

The same derived table supplies multiple order-level metrics: line count and total amount. That is why pre-aggregating before joining fits so cleanly when you need several metrics at the **order grain**.

### 11.2. Derived Tables Do Not Persist Data

`FROM (SELECT ...) AS tong` creates a logical result source for the **current statement**. You cannot run another `SELECT` afterward and reference `tong` like a physical table once the statement finishes.

For long-lived reuse, consider a **VIEW**; for temporary data shared across multiple statements, consider a **TEMP TABLE**. Those are different objects with different costs and lifecycles.

## 12. CTEs: Splitting a Multi-Step Report into Readable Blocks

A real-world report might require:

1. Compute the total amount **per order**.
2. Keep only **PAID orders**.
3. Compute **PAID order count and total PAID spend per customer**.
4. Join back to display **every customer**, including those with zero PAID orders.

CTEs let you name each step according to its exact purpose.

~~~sql
WITH tong_tung_don AS (
    SELECT
        dh.id AS don_hang_id,
        dh.khach_hang_id,
        dh.trang_thai,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0)
            AS tong_tien
    FROM jc_don_hang AS dh
    LEFT JOIN jc_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY dh.id, dh.khach_hang_id, dh.trang_thai
),
don_paid AS (
    SELECT
        don_hang_id,
        khach_hang_id,
        tong_tien
    FROM tong_tung_don
    WHERE trang_thai = 'PAID'
),
tong_theo_khach AS (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don_paid,
        SUM(tong_tien) AS tong_paid
    FROM don_paid
    GROUP BY khach_hang_id
)
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(tk.so_don_paid, 0) AS so_don_paid,
    COALESCE(tk.tong_paid, 0) AS tong_paid
FROM jc_khach_hang AS kh
LEFT JOIN tong_theo_khach AS tk
    ON tk.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

Result:

| id | ho_ten | so_don_paid | tong_paid |
|---:|---|---:|---:|
| 1 | An | 1 | 230000 |
| 2 | Bình | 1 | 120000 |
| 3 | Chi | 0 | 0 |
| 4 | Dũng | 2 | 60000 |
| 5 | Hà | 0 | 0 |

### 12.1. Reading a CTE Pipeline

~~~text
jc_don_hang LEFT JOIN jc_chi_tiet_don
            │
            ▼
      tong_tung_don
      (one row / order)
            │
            ▼
         don_paid
      (PAID orders only)
            │
            ▼
      tong_theo_khach
      (one row / customer)
            │
            ▼
jc_khach_hang LEFT JOIN tong_theo_khach
            │
            ▼
    one row / customer
~~~

Each block marks **a single change in grain or scope**:

- `tong_tung_don`: one row per order.
- `don_paid`: still one row per order, restricted to PAID orders.
- `tong_theo_khach`: one row per customer who has PAID orders.
- Final `SELECT`: one row for **every customer**.

When a status rule changes or a new metric is needed, named steps make it much easier to locate where to edit than deeply nested parentheses.

### 12.2. A CTE Is Not a New Physical Table

A CTE does not persist results permanently, nor does it **guarantee single evaluation**. The optimizer may inline or materialize it depending on DBMS, version, and usage. Since PostgreSQL 12, non-recursive CTEs are often folded into the outer query when beneficial; PostgreSQL also offers explicit `MATERIALIZED` or `NOT MATERIALIZED` hints.

The main lesson here is: **CTEs organize and name intermediate results**—they are not an automatic speed promise.

### 12.3. Reusing a CTE Within the Same Statement

~~~sql
WITH tong_don AS (
    SELECT
        dh.id,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_tien
    FROM jc_don_hang AS dh
    LEFT JOIN jc_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY dh.id
)
SELECT
    td.id,
    td.tong_tien,
    tb.trung_binh
FROM tong_don AS td
CROSS JOIN (
    SELECT AVG(tong_tien) AS trung_binh
    FROM tong_don
) AS tb
WHERE td.tong_tien > tb.trung_binh
ORDER BY td.tong_tien DESC, td.id;
~~~

Here `tong_don` appears in both the outer `SELECT` and the average-computing derived table. The query computes **the average total across all 7 orders** (including zero-total and unpaid orders). Orders above the average are **101** and **103**.

The average is:

\[
\frac{230000 + 30000 + 120000 + 30000 + 60000 + 0 + 0}{7}
= \frac{470000}{7}
\approx 67142.86
\]

The CTE avoids duplicating the per-order summation logic in two places. Whether it executes once or multiple times remains up to the DBMS.

## 13. Same Requirement: Three Different Ways to Write It

Chosen requirement: **show each customer with their PAID order count**, including customers with 0 orders. Expected output: An 1, Bình 1, Chi 0, Dũng 2, Hà 0.

### Way A — Correlated Scalar Subquery

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    (
        SELECT COUNT(*)
        FROM jc_don_hang AS dh
        WHERE dh.khach_hang_id = kh.id
          AND dh.trang_thai = 'PAID'
    ) AS so_don_paid
FROM jc_khach_hang AS kh
ORDER BY kh.id;
~~~

This is concise when you only need one computed value per customer.

### Way B — LEFT JOIN Derived Table

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(x.so_don_paid, 0) AS so_don_paid
FROM jc_khach_hang AS kh
LEFT JOIN (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don_paid
    FROM jc_don_hang
    WHERE trang_thai = 'PAID'
    GROUP BY khach_hang_id
) AS x
    ON x.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

This cleanly separates per-customer counting before the JOIN, making it easy to add more metrics in the same group.

### Way C — CTE + LEFT JOIN

~~~sql
WITH so_don_paid_theo_khach AS (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don_paid
    FROM jc_don_hang
    WHERE trang_thai = 'PAID'
    GROUP BY khach_hang_id
)
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(x.so_don_paid, 0) AS so_don_paid
FROM jc_khach_hang AS kh
LEFT JOIN so_don_paid_theo_khach AS x
    ON x.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

Ways B and C share the exact same aggregation logic. The main difference is where the counting source is declared: **a derived table sits inline inside `JOIN`**, whereas **a CTE is named at the top of the statement**.

### 13.1. Which One Should You Pick?

If the task has one short metric, Way A is very readable. If you expect to expand the per-customer summary table, Way B or C is more convenient. When chaining multiple complex stages, CTEs stand out for structure.

**Correct results and identical data semantics are the prerequisite for comparing performance.** Never compare the runtime of a query counting all orders against one counting only PAID orders and declare one SQL construct faster.

## 14. Avoiding Row Explosion When Joining Multiple One-to-Many Relationships

This is a critical mistake when choosing between **direct JOIN** and **pre-aggregating via subquery/CTE**.

Requirement: **one row per customer with order count and total spend from detail lines**.

### 14.1. Direct JOIN Can Corrupt COUNT

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COUNT(dh.id) AS dem_sau_join
FROM jc_khach_hang AS kh
LEFT JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
LEFT JOIN jc_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

Counts produced:

| Customer | Actual orders | `COUNT(dh.id)` after detail JOIN |
|---|---:|---:|
| An | 2 | 3 |
| Bình | 2 | 3 |
| Chi | 0 | 0 |
| Dũng | 2 | 3 |
| Hà | 1 | 1 |

Because order 101 has two detail lines and order 102 has one, An expands to 3 rows after the JOIN. Bình has 2 lines in order 103 and 1 in order 104, also counted as 3. Dũng has 2 lines in order 105 plus 1 `LEFT JOIN` row for order 106 (no details), yielding `COUNT(dh.id) = 3`. Hà has order 107 with no details, so `LEFT JOIN` preserves one row for it.

**The bug is granularity:** `COUNT(dh.id)` counts rows after the JOIN, not distinct orders.

### 14.2. DISTINCT Fixes One Metric, Not Every Calculation

~~~sql
SELECT
    kh.id,
    COUNT(DISTINCT dh.id) AS so_don
FROM jc_khach_hang AS kh
LEFT JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
LEFT JOIN jc_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
GROUP BY kh.id
ORDER BY kh.id;
~~~

`COUNT(DISTINCT dh.id)` fixes the order count. Never use `SUM(DISTINCT ct.so_luong * ct.don_gia)` to "fix" an inflated sum: two legitimate line items can have the same line total, and `DISTINCT` would wrongly drop one.

When metrics live at **different source grains**, isolate and aggregate each at its own grain before combining them.

### 14.3. Pre-Aggregate Both Branches Separately, Then JOIN

~~~sql
WITH so_don AS (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don
    FROM jc_don_hang
    GROUP BY khach_hang_id
),
tong_tien AS (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong
    FROM jc_don_hang AS dh
    JOIN jc_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY dh.khach_hang_id
)
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(sd.so_don, 0) AS so_don,
    COALESCE(tt.tong, 0) AS tong_tien_cac_dong
FROM jc_khach_hang AS kh
LEFT JOIN so_don AS sd
    ON sd.khach_hang_id = kh.id
LEFT JOIN tong_tien AS tt
    ON tt.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

Result:

| ho_ten | so_don | tong_tien_cac_dong |
|---|---:|---:|
| An | 2 | 260000 |
| Bình | 2 | 150000 |
| Chi | 0 | 0 |
| Dũng | 2 | 60000 |
| Hà | 1 | 0 |

This report intentionally sums detail lines **across all order statuses**, including NEW and CANCELLED. Hence An gets 230000 + 30000 = 260000, and Bình gets 120000 + 30000 = 150000. If you want PAID spend only, filter `dh.trang_thai = 'PAID'` inside the `tong_tien` CTE.

Because each CTE groups by `khach_hang_id`, each has **at most one row per customer**, so `LEFT JOIN` introduces no unwanted multiplication.

## 15. WHERE, ON, HAVING, and Subquery Scope

When translating between JOINs and subqueries, **where a filter sits** can change the result.

### 15.1. LEFT JOIN with Condition Inside ON

Requirement: **keep every customer and count their PAID orders**.

~~~sql
SELECT
    kh.ho_ten,
    COUNT(dh.id) AS so_don_paid
FROM jc_khach_hang AS kh
LEFT JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
   AND dh.trang_thai = 'PAID'
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

Result: An 1, Bình 1, Chi 0, Dũng 2, Hà 0.

`dh.trang_thai = 'PAID'` sits in `ON`, so it controls only **which orders match**, without dropping left-hand customers who lack PAID orders.

### 15.2. Moving the Filter to WHERE Drops Unmatched Customers

~~~sql
SELECT
    kh.ho_ten,
    COUNT(dh.id) AS so_don_paid
FROM jc_khach_hang AS kh
LEFT JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
WHERE dh.trang_thai = 'PAID'
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

Only **An, Bình, Dũng** remain. Because `WHERE` rejects rows where `dh.trang_thai` is `NULL` or non-PAID, Chi and Hà vanish.

When choosing among `LEFT JOIN`, derived tables, or `EXISTS`, decide explicitly **whether unmatched entities should be kept or dropped**.

### 15.3. HAVING to Filter Groups by Aggregates

Requirement: **customers with at least two orders**.

~~~sql
SELECT
    dh.khach_hang_id,
    COUNT(*) AS so_don
FROM jc_don_hang AS dh
GROUP BY dh.khach_hang_id
HAVING COUNT(*) >= 2
ORDER BY dh.khach_hang_id;
~~~

Result: customers 1, 2, and 4, each with 2 orders.

This can also be written using a derived table:

~~~sql
SELECT x.khach_hang_id, x.so_don
FROM (
    SELECT khach_hang_id, COUNT(*) AS so_don
    FROM jc_don_hang
    GROUP BY khach_hang_id
) AS x
WHERE x.so_don >= 2
ORDER BY x.khach_hang_id;
~~~

Both yield the same output here. `HAVING` is shorter when you simply filter groups immediately. Derived tables or CTEs shine when the counts must be **joined, reused, or processed further**.

## 16. Comparing Against an Average: Scalar Subquery or CTE?

Requirement: **find PAID orders whose total exceeds the average total of PAID orders**.

Watch the grain: order totals do not live directly on `jc_don_hang`—they must be summed from `jc_chi_tiet_don`. So first produce **one row per PAID order**.

### 16.1. Using a CTE for Totals and Average

~~~sql
WITH don_paid_co_tong AS (
    SELECT
        dh.id AS ma_don,
        dh.khach_hang_id,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0)
            AS tong_tien
    FROM jc_don_hang AS dh
    LEFT JOIN jc_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.id, dh.khach_hang_id
)
SELECT
    d.ma_don,
    d.tong_tien
FROM don_paid_co_tong AS d
WHERE d.tong_tien > (
    SELECT AVG(tong_tien)
    FROM don_paid_co_tong
)
ORDER BY d.tong_tien DESC, d.ma_don;
~~~

There are four PAID orders: 101 = 230000, 103 = 120000, 105 = 60000, 106 = 0. Average:

\[
\frac{230000 + 120000 + 60000 + 0}{4} = 102500
\]

Result:

| ma_don | tong_tien |
|---:|---:|
| 101 | 230000 |
| 103 | 120000 |

Here the CTE **defines per-order totals once in the SQL statement**, while the scalar subquery in `WHERE` computes **one average value** from that CTE.

### 16.2. Same Idea by Joining a One-Row Average Table

~~~sql
WITH don_paid_co_tong AS (
    SELECT
        dh.id AS ma_don,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0)
            AS tong_tien
    FROM jc_don_hang AS dh
    LEFT JOIN jc_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.id
)
SELECT
    d.ma_don,
    d.tong_tien,
    tb.avg_tong_tien
FROM don_paid_co_tong AS d
CROSS JOIN (
    SELECT AVG(tong_tien) AS avg_tong_tien
    FROM don_paid_co_tong
) AS tb
WHERE d.tong_tien > tb.avg_tong_tien
ORDER BY d.tong_tien DESC, d.ma_don;
~~~

Derived table `tb` has **one row** because `AVG` has no `GROUP BY`, so `CROSS JOIN` appends the average column to every order without multiplying rows. The output still returns orders 101 and 103, plus the 102500 threshold column.

**How to choose:** if you only need the threshold in a filter, a scalar subquery is compact; if you want to **display the threshold** or reuse it across multiple expressions, `CROSS JOIN`ing a one-row source is clearer.

## 17. Getting the Latest Row per Customer: Window Function, LATERAL, or Correlated Subquery?

Requirement: **display every customer with their latest order ID**, or `NULL` if they have no orders. When two orders share the same date, pick the larger ID as a tie-breaker.

This is a **top 1 per group** problem, solvable in several ways as long as ordering rules stay consistent.

### 17.1. CTE + ROW_NUMBER

~~~sql
WITH don_co_hang AS (
    SELECT
        dh.id,
        dh.khach_hang_id,
        dh.ngay_dat,
        ROW_NUMBER() OVER (
            PARTITION BY dh.khach_hang_id
            ORDER BY dh.ngay_dat DESC, dh.id DESC
        ) AS rn
    FROM jc_don_hang AS dh
)
SELECT
    kh.id,
    kh.ho_ten,
    d.id AS don_moi_nhat
FROM jc_khach_hang AS kh
LEFT JOIN don_co_hang AS d
    ON d.khach_hang_id = kh.id
   AND d.rn = 1
ORDER BY kh.id;
~~~

Result:

| Customer | don_moi_nhat |
|---|---:|
| An | 102 |
| Bình | 104 |
| Chi | NULL |
| Dũng | 106 |
| Hà | 107 |

`ROW_NUMBER` numbers orders inside each customer partition. `rn = 1` picks the latest order under the declared ordering. Keeping `d.rn = 1` inside `ON` preserves **Chi** who has no orders.

### 17.2. PostgreSQL: LEFT JOIN LATERAL

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    moi.id AS don_moi_nhat
FROM jc_khach_hang AS kh
LEFT JOIN LATERAL (
    SELECT dh.id
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
    ORDER BY dh.ngay_dat DESC, dh.id DESC
    LIMIT 1
) AS moi ON TRUE
ORDER BY kh.id;
~~~

The `LATERAL` subquery is allowed to reference `kh.id` from the left-hand source, picking one order under the specified ordering. When no order exists, `LEFT JOIN` keeps the customer and sets `moi.id = NULL`.

This syntax is specific to PostgreSQL and select DBMSs. In SQL Server, a similar dependent pattern uses `OUTER APPLY`. `LATERAL` is unnecessary for trivial lookups, yet shines when fetching multiple columns or top N related rows per entity.

### 17.3. Scalar Subquery in SELECT

When you only need **one order ID column**:

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    (
        SELECT dh.id
        FROM jc_don_hang AS dh
        WHERE dh.khach_hang_id = kh.id
        ORDER BY dh.ngay_dat DESC, dh.id DESC
        LIMIT 1
    ) AS don_moi_nhat
FROM jc_khach_hang AS kh
ORDER BY kh.id;
~~~

The output matches the two methods above. If you need multiple columns from that latest order, `LATERAL` or CTE/window + JOIN is cleaner than repeating multiple scalar subqueries.

### 17.4. Why Not Just Take MAX(id)?

Never assume the largest ID is the latest order unless business rules strictly guarantee IDs increase monotonically with business timestamps. Our sample data happens to have IDs rising with dates, yet the true rule here is **`ORDER BY ngay_dat DESC, id DESC`**. In production, backdated entries, data migrations, or key changes break the "`MAX(id)` means latest" assumption.

## 18. Recursive CTEs: When Queries Traverse Hierarchies

In most examples above, CTEs are non-recursive: each step reads base tables or previously declared CTEs. For **org trees, parent–child categories, or path traversal**, a recursive CTE fits much better than fixed-depth self-JOINs.

Self-contained PostgreSQL example using sample values:

~~~sql
WITH RECURSIVE cay AS (
    SELECT
        id,
        ten,
        cha_id,
        0 AS do_sau
    FROM (
        VALUES
            (1, 'Gốc', NULL::INTEGER),
            (2, 'Nhánh A', 1),
            (3, 'Nhánh B', 1),
            (4, 'Lá A1', 2)
    ) AS v(id, ten, cha_id)
    WHERE cha_id IS NULL

    UNION ALL

    SELECT
        v.id,
        v.ten,
        v.cha_id,
        cay.do_sau + 1
    FROM cay
    JOIN (
        VALUES
            (1, 'Gốc', NULL::INTEGER),
            (2, 'Nhánh A', 1),
            (3, 'Nhánh B', 1),
            (4, 'Lá A1', 2)
    ) AS v(id, ten, cha_id)
        ON v.cha_id = cay.id
)
SELECT id, ten, cha_id, do_sau
FROM cay
ORDER BY do_sau, id;
~~~

This yields the hierarchy: Gốc at depth 0; Nhánh A and Nhánh B at depth 1; Lá A1 at depth 2. The `VALUES` clause is repeated so the SQL runs standalone without creating a table; real applications query an actual hierarchy table.

**Watch out for cycles:** if parent–child data contains loops and the recursive query lacks cycle detection or depth limits, it can run indefinitely or emit unintended rows. This section only introduces **when a recursive CTE fits**; it does not replace a dedicated lesson on recursion, cycle detection, and tree optimization.

## 19. Understanding Name Scope and Return Shape

Syntax and logic errors often stem from losing track of whether a subquery returns **one value**, **many rows**, or **a named-column table**.

### 19.1. A Subquery in FROM Must Expose Columns to the Outer Query

~~~sql
SELECT x.ma_don, x.so_dong
FROM (
    SELECT
        don_hang_id AS ma_don,
        COUNT(*) AS so_dong
    FROM jc_chi_tiet_don
    GROUP BY don_hang_id
) AS x
ORDER BY x.ma_don;
~~~

The outer query sees only `x.ma_don` and `x.so_dong`. It **cannot** reference `x.don_hang_id` because the inner column was renamed to `ma_don`.

### 19.2. Inner Aliases Do Not Leak Outside

~~~sql
SELECT x.ma_don
FROM (
    SELECT ct.don_hang_id AS ma_don
    FROM jc_chi_tiet_don AS ct
) AS x;
~~~

Alias `ct` is valid only inside the subquery. Outside, you must use source name `x` and the columns `x` exposes. You cannot write `SELECT ct.don_hang_id` outside `ct`'s scope.

### 19.3. SELECT Column Aliases and Same-Level WHERE

In PostgreSQL, you can use an output column alias in `ORDER BY`:

~~~sql
SELECT
    id,
    so_luong * don_gia AS thanh_tien
FROM jc_chi_tiet_don
ORDER BY thanh_tien DESC;
~~~

Wait—the snippet above actually errors because `jc_chi_tiet_don` **has no `id` column**; a valid example on our schema is:

~~~sql
SELECT
    don_hang_id,
    so_luong * don_gia AS thanh_tien
FROM jc_chi_tiet_don
ORDER BY thanh_tien DESC, don_hang_id;
~~~

In a same-level `WHERE`, a column alias declared in `SELECT` is normally out of scope:

~~~sql
-- Invalid in PostgreSQL: WHERE cannot see alias thanh_tien.
SELECT so_luong * don_gia AS thanh_tien
FROM jc_chi_tiet_don
WHERE thanh_tien > 100000;
~~~

Either repeat the expression or place the calculation inside a derived table or CTE:

~~~sql
SELECT x.don_hang_id, x.thanh_tien
FROM (
    SELECT
        don_hang_id,
        so_luong * don_gia AS thanh_tien
    FROM jc_chi_tiet_don
) AS x
WHERE x.thanh_tien > 100000
ORDER BY x.don_hang_id;
~~~

This is a practical reason to pick a derived table: **name an expression inside, then filter or JOIN by that name outside**.

### 19.4. Regular Derived Tables vs. Correlated Dependencies

Not every DBMS lets a subquery in `FROM` reference aliases of preceding tables. In PostgreSQL, when a source depends on each left-hand row, use `LATERAL` as shown in Section 17. In SQL Server, the corresponding constructs are `CROSS APPLY` and `OUTER APPLY`.

When intermediate data is independent of outer rows, a regular derived table or CTE is usually easier to read.

## 20. Performance: Do Not Choose Tools by Prejudice

A widespread myth is:

> "JOIN is definitely faster than a subquery," or "A CTE always runs once so it's faster."

In reality, the DBMS optimizes the **execution plan of the entire SQL statement**. An `EXISTS` query may compile to a semi-join; a derived table may be flattened; a CTE may be inlined or materialized; a correlated subquery may use an index effectively. Conversely, a careless JOIN can multiply rows and make downstream aggregation far more expensive.

### 20.1. Questions to Ask Before Tuning

1. **Is the result correct?** Same requirement means same dataset, row count, and `NULL` handling.
2. **What is the grain?** One customer, one order, or one product line item?
3. **Which filters reduce data early semantically?** E.g., PAID orders only.
4. **Are JOIN predicates explicit and complete?** Avoid accidental Cartesian products.
5. **Do JOIN and filter columns have suitable indexes?** E.g., `jc_don_hang.khach_hang_id`.
6. **Do estimated vs. actual row counts diverge sharply?** Could indicate stale stats or JOIN multiplicity.
7. **Are you computing multiple aggregates over the same group repeatedly?** Consider pre-aggregating to one row per key.
8. **Is there a specific `ORDER BY`/`LIMIT`?** Top-N patterns heavily influence plan selection.

### 20.2. Using EXPLAIN in PostgreSQL

~~~sql
EXPLAIN
SELECT
    kh.id,
    kh.ho_ten
FROM jc_khach_hang AS kh
WHERE EXISTS (
    SELECT 1
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.trang_thai = 'PAID'
);
~~~

`EXPLAIN` shows PostgreSQL's estimated plan. You may see operators like Seq Scan, Index Scan, Hash Join, Nested Loop, or semi-joins depending on statistics, indexes, table size, and engine version.

`EXPLAIN ANALYZE` runs the SQL to measure real execution, so be cautious with data-modifying statements and production systems. Our tiny sample tables contain only a few rows, so plans favor simplicity; never extrapolate from tiny test tables to millions of rows.

### 20.3. How Do Indexes Help?

In our order schema:

- An index on `jc_don_hang.khach_hang_id` speeds up finding orders by customer.
- A composite index `(khach_hang_id, trang_thai)` can help when regularly checking PAID orders per customer, depending on row counts and selectivity.
- The primary key on `jc_chi_tiet_don(don_hang_id, san_pham_id)` already creates an index leading on `don_hang_id` in PostgreSQL, useful for order-level JOINs and aggregations.

Do not create indexes just because a toy example has a JOIN. Indexes add write and storage overhead; base indexing choices on real workloads, query plans, and data volumes.

### 20.4. CTE Does Not Automatically Mean Materialization

In modern PostgreSQL, many non-recursive, side-effect-free CTEs are folded into the outer query. Depending on context, you may encounter:

~~~sql
WITH tong AS MATERIALIZED (
    SELECT khach_hang_id, COUNT(*) AS so_don
    FROM jc_don_hang
    GROUP BY khach_hang_id
)
SELECT *
FROM tong;
~~~

or:

~~~sql
WITH tong AS NOT MATERIALIZED (
    SELECT khach_hang_id, COUNT(*) AS so_don
    FROM jc_don_hang
    GROUP BY khach_hang_id
)
SELECT *
FROM tong;
~~~

`MATERIALIZED` and `NOT MATERIALIZED` are PostgreSQL-specific directives in supported cases, not portable SQL syntax across engines. They influence inlining vs. intermediate buffering, yet are **not an automatic speed recipe**. Use them only when you understand the execution plan and have a concrete tuning goal.

## 21. Portability Across DBMSs

JOINs, subqueries, and CTEs are universal SQL constructs, yet engine and version differences exist.

| DBMS | JOIN / Subquery / CTE | Important notes |
|---|---|---|
| **PostgreSQL** | All broadly supported | `WITH RECURSIVE`, `LATERAL`, `FILTER`, `LIMIT`; supports `MATERIALIZED`/`NOT MATERIALIZED` on CTEs |
| **MySQL** | JOIN/subquery; CTE in modern versions | MySQL 8.0+ supports CTEs; `LIMIT`, derived-table/CTE optimization vary by version |
| **MariaDB** | JOIN/subquery and CTE in supporting versions | Check exact version for recursion, `LATERAL`, and optimization behavior |
| **SQL Server** | JOIN/subquery and CTE | `WITH` has semicolon rules; `CROSS APPLY`/`OUTER APPLY`; uses `TOP` or `OFFSET ... FETCH` instead of `LIMIT` |
| **Oracle** | JOIN/subquery and CTE | Subquery factoring with `WITH`; row-limiting syntax and table aliases differ from PostgreSQL |
| **SQLite** | JOIN/subquery and CTE in modern releases | `WITH RECURSIVE` supported; data typing, dates, and some JOIN features differ from major servers |

### 21.1. SQL Server: CTE with WITH

T-SQL example, assuming `dbo.DonHang` has matching columns:

~~~sql
;WITH so_don AS (
    SELECT
        KhachHangId,
        COUNT(*) AS SoDon
    FROM dbo.DonHang
    GROUP BY KhachHangId
)
SELECT KhachHangId, SoDon
FROM so_don;
~~~

The leading semicolon before `WITH` safely terminates any preceding statement in T-SQL scripts. A CTE in SQL Server should not be assumed to store a separate physical result; optimization depends on the plan.

### 21.2. PostgreSQL and MySQL: LIMIT

~~~sql
SELECT id, ngay_dat
FROM jc_don_hang
ORDER BY ngay_dat DESC, id DESC
LIMIT 1;
~~~

This uses our PostgreSQL sample table; engines like MySQL have similar `LIMIT` syntax. SQL Server uses `TOP 1` or `FETCH` with `ORDER BY`; modern Oracle has `FETCH FIRST 1 ROW ONLY`.

### 21.3. Oracle and Table Aliases

Oracle typically writes table aliases **without `AS`**:

~~~sql
SELECT d.id, d.khach_hang_id
FROM don_hang d
WHERE EXISTS (
    SELECT 1
    FROM chi_tiet_don ct
    WHERE ct.don_hang_id = d.id
);
~~~

Table names here are illustrative for Oracle. PostgreSQL-specific syntax like `::NUMERIC`, `LIMIT`, or `FILTER` does not port verbatim.

### 21.4. Recursion and Lateral Sources Have Engine-Specific Syntax

- PostgreSQL, SQLite, and modern MySQL use `WITH RECURSIVE` for recursive CTEs.
- SQL Server uses T-SQL recursive CTE syntax, usually without the `RECURSIVE` keyword after `WITH`.
- PostgreSQL has `LATERAL`; SQL Server has `APPLY`; Oracle has its own support for lateral sources.
- MySQL/MariaDB support for `LATERAL` and derived tables varies by version.

Therefore, **choosing the right construct by purpose is far more portable than exact syntax details**. Check the official documentation for your target DBMS version when porting advanced patterns.

## 22. Common Pitfalls When Choosing JOIN, Subqueries, and CTEs

| Error or misconception | Problem | Appropriate approach |
|---|---|---|
| "To know whether a customer has orders, you must JOIN" | JOIN can repeat customers per order | Use `EXISTS` when only yes/no is needed |
| "`NOT IN` is always equivalent to `NOT EXISTS`" | `NULL` inside `NOT IN` can make results `UNKNOWN` | Prefer `NOT EXISTS` for non-existence checks |
| "Scalar subqueries always return one valid value" | Can return 0 rows (`NULL`) or many rows (error) | Verify cardinality; use aggregates/`IN`/`EXISTS` properly |
| "A CTE is a pre-stored temporary table" | Statement-scoped; optimizer decides materialization | Never rely on physical storage assumptions |
| "Joining details does not affect order COUNT" | One-to-many relationships multiply rows | Control grain, pre-aggregate, or use `COUNT(DISTINCT ...)` carefully |
| "`SUM(DISTINCT ...)` fixes every inflated sum" | Distinct legitimate items with the same amount get dropped | Aggregate at the proper key before joining |
| "`LEFT JOIN` plus `WHERE status = 'PAID'` still keeps empty customers" | `WHERE` filters out `NULL` rows on the right | Place partner filters inside `ON` |
| "Nesting subqueries is always fast" | Speed depends on plan, indexes, and data | Inspect `EXPLAIN` and compare semantically equivalent queries |
| "CTEs are always faster than subqueries" | Both can be inlined or materialized depending on DBMS | Pick CTEs for clarity of steps; measure if needed |
| "`GROUP BY order_id` fixes joining multiple 1:N branches" | Branches cross-multiply each other before grouping | Pre-aggregate each branch at its own grain before joining |
| "`MAX(id)` is always the newest record" | IDs do not guarantee chronological order | Order by date plus a tie-breaker |
| "Adding `LIMIT 1` solves multi-row scalar subqueries" | Arbitrary row selection without `ORDER BY` | Define exact criteria for picking one row |
| "`ORDER BY` inside a CTE guarantees final order" | Outer query order is not guaranteed | Put `ORDER BY` on the outermost `SELECT` |
| "Every syntax style locks in a fixed execution plan" | Optimizers rewrite queries across forms | Inspect actual execution plans |
| "Working on a tiny sample means it's bug-free" | Real data has `NULL`s, ties, and multi-row relations | Verify invariants and edge cases |

### 22.1. Check Row Counts After Every Step

When a report looks wrong, a simple debugging technique is checking `COUNT(*)` at each grain:

~~~sql
SELECT COUNT(*) AS so_khach
FROM jc_khach_hang;

SELECT COUNT(*) AS so_don
FROM jc_don_hang;

SELECT COUNT(*) AS so_dong_chi_tiet
FROM jc_chi_tiet_don;
~~~

The counts are **5, 7, 8**.

When joining orders to details:

~~~sql
SELECT COUNT(*) AS so_dong_sau_join
FROM jc_don_hang AS dh
JOIN jc_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id;
~~~

The result is **8**, because that is one row per detail line, not 7 orders. If you want one row per order, use `GROUP BY` or pre-aggregate before joining.

### 22.2. Never Depend on Undeclared Ordering

Our examples include `ORDER BY` to make output comparison easy. Whether using `JOIN`, subqueries, or CTEs, **without an outermost `ORDER BY`, SQL makes no guarantee on output order**. This matters especially for pagination and `LIMIT`.

## 23. Practice Exercises with Solutions

These exercises use `jc_khach_hang`, `jc_don_hang`, `jc_san_pham`, and `jc_chi_tiet_don` created in Section 3. All queries below are read-only and do not modify tables.

### Exercise 1. Choosing the Right Construct

**Task:** pair each order with its customer's name and order date. Should you choose `JOIN`, `EXISTS`, or a scalar subquery?

**Answer:** `JOIN`, because columns from both tables are required and each order belongs to exactly one customer.

~~~sql
SELECT
    dh.id,
    kh.ho_ten,
    dh.ngay_dat
FROM jc_don_hang AS dh
JOIN jc_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
ORDER BY dh.id;
~~~

Result has **7 rows**, one per order.

### Exercise 2. Customers with at Least One PAID Order

**Task:** each customer appears at most once, with no individual order details needed.

~~~sql
SELECT kh.id, kh.ho_ten
FROM jc_khach_hang AS kh
WHERE EXISTS (
    SELECT 1
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

**Answer:** An, Bình, Dũng. Dũng has two PAID orders yet appears only once.

### Exercise 3. Customers Without Any PAID Order

~~~sql
SELECT kh.id, kh.ho_ten
FROM jc_khach_hang AS kh
WHERE NOT EXISTS (
    SELECT 1
    FROM jc_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.trang_thai = 'PAID'
)
ORDER BY kh.id;
~~~

**Answer:** Chi and Hà. Chi has no orders; Hà has a NEW order, not a PAID one.

### Exercise 4. Latest Order Date

**Task:** find all orders placed on the latest date in the table.

~~~sql
SELECT id, ngay_dat, trang_thai
FROM jc_don_hang
WHERE ngay_dat = (
    SELECT MAX(ngay_dat)
    FROM jc_don_hang
)
ORDER BY id;
~~~

**Answer:** order 107 on 2026-11-09, status NEW. The scalar subquery returns one date, while the outer query can return multiple rows if several orders share that latest date.

### Exercise 5. Counting Each Customer's Orders with a Correlated Subquery

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    (
        SELECT COUNT(*)
        FROM jc_don_hang AS dh
        WHERE dh.khach_hang_id = kh.id
    ) AS so_don
FROM jc_khach_hang AS kh
ORDER BY kh.id;
~~~

**Answer:** An 2, Bình 2, Chi 0, Dũng 2, Hà 1.

### Exercise 6. Rewriting Exercise 5 with a LEFT JOIN Derived Table

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(x.so_don, 0) AS so_don
FROM jc_khach_hang AS kh
LEFT JOIN (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don
    FROM jc_don_hang
    GROUP BY khach_hang_id
) AS x
    ON x.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

**Answer:** same result as Exercise 5. The difference is computing `COUNT(*)` per customer inside the derived table first, then joining one row per customer.

### Exercise 7. Total PAID Spend per Customer Using CTEs

**Task:** retain all customers, including those without PAID orders; show 0 for PAID orders lacking detail lines.

~~~sql
WITH tong_don AS (
    SELECT
        dh.id,
        dh.khach_hang_id,
        dh.trang_thai,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_tien
    FROM jc_don_hang AS dh
    LEFT JOIN jc_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY dh.id, dh.khach_hang_id, dh.trang_thai
),
tong_paid AS (
    SELECT
        khach_hang_id,
        SUM(tong_tien) AS tong
    FROM tong_don
    WHERE trang_thai = 'PAID'
    GROUP BY khach_hang_id
)
SELECT
    kh.ho_ten,
    COALESCE(tp.tong, 0) AS tong_paid
FROM jc_khach_hang AS kh
LEFT JOIN tong_paid AS tp
    ON tp.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

**Answer:** An 230000, Bình 120000, Chi 0, Dũng 60000, Hà 0.

### Exercise 8. Spotting a JOIN Order-Count Multiplication Bug

**Problem:** why doesn't the query below return An's true order count?

~~~sql
SELECT
    kh.ho_ten,
    COUNT(dh.id) AS so_don
FROM jc_khach_hang AS kh
JOIN jc_don_hang AS dh
    ON dh.khach_hang_id = kh.id
JOIN jc_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
WHERE kh.id = 1
GROUP BY kh.ho_ten;
~~~

**Answer:** An has 2 orders totaling **3 detail lines** across those two orders, so `COUNT(dh.id)` yields 3. A short fix just for the order count metric is `COUNT(DISTINCT dh.id)`; a cleaner general fix is counting from orders before joining details. If orders without details must also be kept, consider `LEFT JOIN` and matching conditions.

### Exercise 9. Why Does NOT IN Return Zero Rows?

~~~sql
SELECT a.id
FROM (VALUES (1), (2), (3)) AS a(id)
WHERE a.id NOT IN (
    SELECT b.id
    FROM (VALUES (1), (NULL::INTEGER)) AS b(id)
);
~~~

**Answer:** zero rows, because `NULL` in the subquery set causes non-matching values to evaluate to `UNKNOWN` rather than `TRUE` under `NOT IN`. When checking for non-existence, `NOT EXISTS` with a correlated condition is usually easier to control safely.

### Exercise 10. Getting the Latest Order per Customer

~~~sql
WITH xep_hang AS (
    SELECT
        id,
        khach_hang_id,
        ngay_dat,
        ROW_NUMBER() OVER (
            PARTITION BY khach_hang_id
            ORDER BY ngay_dat DESC, id DESC
        ) AS rn
    FROM jc_don_hang
)
SELECT
    kh.ho_ten,
    x.id AS don_moi_nhat
FROM jc_khach_hang AS kh
LEFT JOIN xep_hang AS x
    ON x.khach_hang_id = kh.id
   AND x.rn = 1
ORDER BY kh.id;
~~~

**Answer:** An 102, Bình 104, Chi NULL, Dũng 106, Hà 107. The CTE names the ranked intermediate result; `LEFT JOIN` retains customers without orders.

### Exercise 11. PAID Orders Exceeding the PAID Average

**Task:** compute total amount per PAID order first, then keep orders whose total exceeds the average of the four PAID orders.

~~~sql
WITH tong_paid_theo_don AS (
    SELECT
        dh.id AS ma_don,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_tien
    FROM jc_don_hang AS dh
    LEFT JOIN jc_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.id
)
SELECT ma_don, tong_tien
FROM tong_paid_theo_don
WHERE tong_tien > (
    SELECT AVG(tong_tien)
    FROM tong_paid_theo_don
)
ORDER BY tong_tien DESC, ma_don;
~~~

**Answer:** orders 101 (230000) and 103 (120000). The PAID order average is 102500.

### Exercise 12. Choosing the Tool Yourself

Review these four questions. For each, pick the clearest solution and explain why:

| Requirement | Suggestion |
|---|---|
| List products alongside each order line using that product | `JOIN` to pull columns from products and detail lines |
| Customers with at least one NEW order | `EXISTS` because only an existence check is needed |
| Orders placed on the system-wide latest date | Scalar subquery taking `MAX(ngay_dat)` |
| Multi-step report: per-order totals → filter PAID → sum by region | CTE combining `GROUP BY` and `JOIN` |

**Takeaway:** the tool itself does not guarantee correctness. First define **what one output row represents**, then choose `JOIN`, subqueries, and CTEs to serve that goal cleanly.

## 24. Practical Decision Workflow for Writing Queries

When faced with a multi-table query requirement, follow this sequence of decisions.

### Step 1: Identify What One Output Row Represents

For example: **each customer**, **each order**, or **each product inside an order**. Defining the *grain* tells you which JOINs risk multiplying rows.

### Step 2: Decide Whether You Need Data Columns or Only a Filter

If you need columns from another table → usually `JOIN`. If you only need yes/no on related rows → `EXISTS`/`NOT EXISTS`. If you need to compare against a computed threshold → a scalar subquery may fit.

### Step 3: Decide Whether Intermediate Results Need Grouping

If the source is detail lines while output is at order level, `GROUP BY don_hang_id` **before joining** to order-level sources when appropriate. Use a derived table or CTE to name the aggregated result.

### Step 4: Assess Number of Steps and Reuse

A single short step fits inline in `FROM (SELECT ...)`. Multiple dependent or reused steps read better when declared with `WITH`. A CTE does not turn into a persistent table.

### Step 5: Verify NULLs, Empty Sets, and Unmatched Records

- `EXISTS` with zero rows → FALSE.
- `NOT EXISTS` with zero rows → TRUE.
- Scalar subquery with zero rows → NULL.
- Ungrouped `COUNT(*)` on an empty set → 0.
- `SUM` on an empty set → NULL.
- `LEFT JOIN` keeps left rows, yet a `WHERE` filter on right-hand columns can drop them.
- `NOT IN` requires caution whenever the value set can contain `NULL`.

### Step 6: Tune Performance Only After Correctness

Check indexes, data sizes, selectivity, `EXPLAIN` plans, and row counts after each JOIN. Never pick `JOIN` or `CTE` purely because someone claimed "this one is always faster."

### Step 7: End with ORDER BY When Order Matters

If the application paginates or tests ordered outputs, place `ORDER BY` on the outermost query with a deterministic tie-breaker when needed.

## 25. Summary

**JOINs, subqueries, and CTEs are not mutually exclusive alternatives.** They address different facets of a problem:

- **`JOIN`** is the primary tool for pairing rows and pulling columns across sources. Watch one-to-many relationships and row multiplicity.
- **`EXISTS`/`NOT EXISTS`** fit whenever you only need to know whether a related record exists; they avoid duplicating outer rows. **`IN`** fits set membership checks, while **`NOT IN`** requires special care around `NULL`.
- **Scalar subqueries** fit when comparing against or displaying one value per row. They return `NULL` for zero rows and raise an error for multiple rows in single-value contexts.
- **Derived tables** let you compute or aggregate into a source before joining or filtering further—essential for preserving the right grain.
- **CTEs** split complex logic into named steps; they do not guarantee physical materialization or single execution.
- **Window functions, `LATERAL`/`APPLY`, and recursive CTEs** handle per-group ranking, row-dependent sources, and hierarchical data.

Good SQL **returns the right row count, captures the exact meaning, handles `NULL` cleanly, and reads clearly**. Once those hold, use execution plans and realistic data to choose the optimal physical strategy.

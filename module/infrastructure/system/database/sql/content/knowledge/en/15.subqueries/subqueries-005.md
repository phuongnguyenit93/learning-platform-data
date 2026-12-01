# Correlated Subqueries and Reference Scope in SQL

A SQL statement can contain another query nested inside it. For example, to find customers **who have placed at least one order**, you can use a subquery to check orders. When the subquery needs to know **which customer is currently being evaluated in the outer query**, it references a column from the outer query. That is a **correlated subquery**.

The core focus of this lesson is not merely `EXISTS` syntax or nested `SELECT` statements, but **reference scope** (*name/reference scope*): **which query level** does a table name, alias, or column name inside the subquery resolve to? Why does `dh.khach_hang_id = kh.id` make the subquery depend on each customer, while a single aliasing mistake can silently turn the statement into an uncorrelated query?

This lesson uses **PostgreSQL** as the demonstration environment, with a model of customers, orders, and payments. The principles of reference scope, `EXISTS`, `NOT EXISTS`, scalar subqueries, and key matching apply broadly across SQL, though features such as `LATERAL`, `LIMIT`, and specialized syntax vary across DBMSs.

## 1. What Is a Subquery?

A **subquery** is a query expression nested inside another SQL statement, commonly used to:

- Check **whether or not** a row meets a condition using `EXISTS`/`NOT EXISTS`;
- Check membership in a set using `IN`/`NOT IN`;
- Compute **a single value** such as `COUNT`, `AVG`, or `MAX` for an outer row;
- Produce an intermediate row set in `FROM`, a CTE, or a join;
- Filter, classify, sort, or update data based on conditions involving another table.

Example of an uncorrelated subquery:

~~~sql
SELECT id, ten_khach_hang
FROM khach_hang_tq
WHERE id IN (
    SELECT khach_hang_id
    FROM don_hang_tq
);
~~~

The inner query retrieves customer IDs that have orders. It **uses no column or alias from the outer `SELECT`**. Therefore, it is an **uncorrelated subquery**.

By contrast:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
);
~~~

The expression `kh.id` sits inside the subquery, yet `kh` is declared in the **outer query**. That creates the correlation: the inner query needs the key value of the `kh` row currently under evaluation.

**Way to remember it:** an ordinary subquery can stand on its own with respect to the data it references; a correlated subquery **borrows context from an enclosing outer query** to evaluate its condition or result.

## 2. PostgreSQL Practice Dataset

To track scope and row counts accurately, we use three temporary tables inside **a single PostgreSQL connection session**. If you open a new session, recreate the temporary tables.

### 2.1. Customers Table

~~~sql
CREATE TEMP TABLE khach_hang_tq (
    id INTEGER PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    ten_khach_hang TEXT NOT NULL,
    thanh_pho TEXT,
    CONSTRAINT uq_khach_theo_to_chuc_tq UNIQUE (to_chuc_id, id)
);

INSERT INTO khach_hang_tq
    (id, to_chuc_id, ten_khach_hang, thanh_pho)
VALUES
    (1, 10, 'An',   'Hà Nội'),
    (2, 10, 'Bình', 'Đà Nẵng'),
    (3, 10, 'Chi',  'Hà Nội'),
    (4, 20, 'Dung', 'TP.HCM'),
    (5, 20, 'Em',   'TP.HCM'),
    (6, 10, 'Lan',  NULL);
~~~

There are six customers; each row represents **one customer**, identified by `id`. The `to_chuc_id` column illustrates a multi-tenant system where every related operation may need to enforce organization boundaries.

### 2.2. Orders Table

~~~sql
CREATE TEMP TABLE don_hang_tq (
    id INTEGER PRIMARY KEY,
    to_chuc_id INTEGER NOT NULL,
    khach_hang_id INTEGER NOT NULL,
    thoi_diem_dat TIMESTAMPTZ NOT NULL,
    trang_thai TEXT NOT NULL,
    tong_tien NUMERIC(12, 2) NOT NULL CHECK (tong_tien >= 0),
    CONSTRAINT fk_don_khach_tq
        FOREIGN KEY (to_chuc_id, khach_hang_id)
        REFERENCES khach_hang_tq(to_chuc_id, id)
);

INSERT INTO don_hang_tq
    (id, to_chuc_id, khach_hang_id,
     thoi_diem_dat, trang_thai, tong_tien)
VALUES
    (101, 10, 1, '2026-10-01 09:00:00+07', 'DA_THANH_TOAN', 200000),
    (102, 10, 1, '2026-10-05 10:00:00+07', 'MOI',           300000),
    (103, 10, 2, '2026-10-03 14:00:00+07', 'DA_THANH_TOAN', 150000),
    (104, 10, 3, '2026-10-04 08:00:00+07', 'DA_HUY',        120000),
    (105, 20, 4, '2026-10-06 16:00:00+07', 'DA_THANH_TOAN', 400000),
    (106, 20, 4, '2026-10-07 11:00:00+07', 'MOI',           500000),
    (107, 10, 3, '2026-10-09 09:00:00+07', 'DA_THANH_TOAN',  80000),
    (108, 10, 1, '2026-10-10 13:00:00+07', 'DA_THANH_TOAN', 300000);
~~~

The orders table has eight rows; each row is **one order**, and the pair `(to_chuc_id, khach_hang_id)` references the owning customer. Distribution:

| Customer | Customer ID | Orders | Order count |
| --- | ---: | --- | ---: |
| An | 1 | 101, 102, 108 | 3 |
| Bình | 2 | 103 | 1 |
| Chi | 3 | 104, 107 | 2 |
| Dung | 4 | 105, 106 | 2 |
| Em | 5 | None | 0 |
| Lan | 6 | None | 0 |

### 2.3. Payments Table

~~~sql
CREATE TEMP TABLE thanh_toan_tq (
    id INTEGER PRIMARY KEY,
    don_hang_id INTEGER REFERENCES don_hang_tq(id),
    ket_qua TEXT NOT NULL,
    so_tien NUMERIC(12, 2) NOT NULL CHECK (so_tien >= 0)
);

INSERT INTO thanh_toan_tq (id, don_hang_id, ket_qua, so_tien)
VALUES
    (201, 101, 'THANH_CONG', 200000),
    (202, 103, 'THANH_CONG', 150000),
    (203, NULL, 'CHO_XU_LY',      0),
    (204, 105, 'THANH_CONG', 400000),
    (205, 108, 'THANH_CONG', 300000),
    (206, 108, 'THAT_BAI',   300000);
~~~

The `don_hang_id` column is intentionally **nullable** on transaction 203 to demonstrate the `NOT IN` pitfall. Order 108 has **two payment records** with different outcomes, helping distinguish "has at least one successful payment" from "all payment attempts succeeded."

Data relationships:

~~~mermaid
flowchart LR
    KH["khach_hang_tq\n1 row / customer"] -->|"0..n orders"| DH["don_hang_tq\n1 row / order"]
    DH -->|"0..n payments"| TT["thanh_toan_tq\n1 row / payment transaction"]
~~~

**Constraint note:** a nullable `FOREIGN KEY` permits a payment record with no referenced order under standard semantics; when the order ID is non-`NULL`, it must point to a valid order. This dataset is solely for learning queries; a real payment system needs status rules, access control, and business integrity checks.

## 3. How Does a Correlated Subquery Work?

Requirement: **list customers who have placed at least one order**.

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
)
ORDER BY kh.id;
~~~

Result:

| id | ten_khach_hang |
| ---: | --- |
| 1 | An |
| 2 | Bình |
| 3 | Chi |
| 4 | Dung |

Em and Lan have no orders, so `EXISTS` finds no matching rows. The two predicates inside the subquery:

~~~sql
dh.khach_hang_id = kh.id
AND dh.to_chuc_id = kh.to_chuc_id
~~~

link order `dh` in the **subquery** to customer `kh` in the **outer query**.

### 3.1. The "Row-by-Row" Mental Model

Logically, you can imagine the SQL statement being evaluated as:

1. Consider customer An (`kh.id = 1`, `kh.to_chuc_id = 10`).
2. Inside the subquery, look for orders with `dh.khach_hang_id = 1` and `dh.to_chuc_id = 10`.
3. Orders 101, 102, and 108 exist, so `EXISTS` returns `TRUE`; keep An.
4. Check Bình, Chi, and Dung similarly: each has orders, so keep them.
5. Check Em and Lan: no orders exist, `EXISTS` is `FALSE`; drop them.

This is a **semantic mental model** to understand outer references—**not a claim that the DBMS necessarily executes the subquery physically six times**. The optimizer can convert it to a *semi-join*, use indexes, cache results, reorder operations, or choose another plan while preserving the exact same result.

### 3.2. Which Piece Creates the Correlation?

Look at:

~~~sql
SELECT 1
FROM don_hang_tq AS dh
WHERE dh.khach_hang_id = kh.id
~~~

`dh` is declared inside the subquery, so it belongs to the **inner scope**; `kh` is not declared there, so it resolves from the **outer query scope**. The pair `dh.khach_hang_id = kh.id` makes the predicate vary with the customer currently being inspected.

If you omit the correlation predicate:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
);
~~~

then because `don_hang_tq` has rows, `EXISTS` is `TRUE` for **every** customer; the result returns all **six** rows. This is a common bug when someone forgets to link the subquery to the outer query.

### 3.3. Correlation Does Not Require a FOREIGN KEY on the Child Table

A subquery can reference any valid outer column or expression, even without a foreign-key constraint. However, when modeling entity relationships, **rely on the designed keys and relationships**. Joining two tables by customer name, address, or a non-unique code can return wrong results even when the correlated subquery syntax is valid.

## 4. Reference Scope: Which Name Belongs to Which Level?

The single most important rule of this lesson: **every `SELECT` introduces a query scope with its own data sources and aliases**. When a column reference appears at an inner level, the DBMS must resolve which source it belongs to.

~~~text
Outer SELECT
  FROM khach_hang_tq AS kh       <-- alias kh in outer scope
  WHERE EXISTS (
      Inner SELECT
        FROM don_hang_tq AS dh   <-- alias dh in inner scope
        WHERE dh.khach_hang_id = kh.id
                ^ inner            ^ from outer scope
  )
~~~

**Key practical rule:** in a correlated subquery, always **qualify every participating column with an explicit alias**. Writing `kh.id` tells any reader it is the outer customer; writing `dh.khach_hang_id` tells any reader it is the order's foreign key.

### 4.1. Unqualified Column Names Can Resolve Unexpectedly

Easy-to-make mistake:

~~~sql
-- Avoid: id resolves inside the don_hang_tq scope!
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE khach_hang_id = id
);
~~~

Inside the subquery, `don_hang_tq` has **both `khach_hang_id` and `id`**, so both unqualified names resolve to columns on `dh`. The condition actually means `dh.khach_hang_id = dh.id`, **not** `dh.khach_hang_id = kh.id`. Since no sample order has an order ID equal to its customer ID, the query returns empty—wrong for the intended requirement.

Fix:

~~~sql
WHERE dh.khach_hang_id = kh.id
~~~

**A query running without errors does not guarantee it resolved the right scope.** In a correlated subquery, unqualified column names can accidentally create an **uncorrelated** query, yielding always `TRUE`, always `FALSE`, or mismatched joins.

### 4.2. Reused Aliases Cause *Shadowing*

Consider:

~~~sql
-- Intentionally buggy example:
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS kh
    WHERE kh.khach_hang_id = 1
);
~~~

Both query levels declare the alias `kh`. **The inner `kh` alias shadows the outer `kh` alias** during name resolution inside the subquery. Because orders exist for customer 1, `EXISTS` is always true, returning **all six customers** rather than just customer 1.

Clear version:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
);
~~~

Role-based alias conventions (`kh` for customers, `dh` for orders, `tt` for payments) are not mandated by SQL syntax, yet they prevent subtle bugs that are very hard to spot.

### 4.3. Inner Subquery Aliases Cannot Be Referenced Outside

~~~sql
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
)
-- Cannot ORDER BY dh.id here: dh is not in the outer scope.
ORDER BY kh.id;
~~~

`dh` exists only within the subquery's scope. Likewise, a column alias computed in an outer `SELECT` list does not automatically become visible in that same level's `WHERE` clause. Alias rules in `ORDER BY`, `GROUP BY`, and `HAVING` have engine-specific differences and limits; never treat them as a substitute for qualifying correlation columns properly.

### 4.4. Scope of Derived Tables in FROM: Lateral Requires LATERAL

In PostgreSQL, a plain **derived table** in `FROM` cannot freely reference tables listed before it in the same `FROM` clause:

~~~sql
-- Invalid as a plain derived table in PostgreSQL:
-- SELECT kh.id, x.so_don
-- FROM khach_hang_tq AS kh
-- JOIN (
--     SELECT COUNT(*) AS so_don
--     FROM don_hang_tq AS dh
--     WHERE dh.khach_hang_id = kh.id
-- ) AS x ON TRUE;
~~~

To let a subquery inside `FROM` **access row values from preceding tables**, PostgreSQL uses `LATERAL`. Section 12 shows a runnable example. This is a **scoping rule of the `FROM` clause**, not a contradiction of correlation in `WHERE` or `SELECT`.

## 5. EXISTS: Checking Whether at Least One Matching Row Exists

`EXISTS (subquery)` returns `TRUE` if the subquery produces **at least one row**, and `FALSE` if it produces zero rows. It does not need to fetch full child row details to determine the result.

Example: customers in organization 10 who have at least one paid order:

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE kh.to_chuc_id = 10
  AND EXISTS (
      SELECT 1
      FROM don_hang_tq AS dh
      WHERE dh.to_chuc_id = kh.to_chuc_id
        AND dh.khach_hang_id = kh.id
        AND dh.trang_thai = 'DA_THANH_TOAN'
  )
ORDER BY kh.id;
~~~

The result is An, Bình, and Chi (`id` 1, 2, 3). Dung has a paid order but belongs to organization 20, outside the outer filter. Em and Lan have no orders.

### 5.1. SELECT 1 or SELECT * in EXISTS?

~~~sql
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
)
~~~

With `EXISTS`, what matters is **whether any row exists**, not which values are selected. Writing `SELECT 1` signals intent clearly to readers; `SELECT *` also works in most standard situations. Do not assume `SELECT 1` is always faster than `SELECT *`, because DBMS optimizers recognize existence checks.

If the subquery returns one row containing `NULL`, `EXISTS` is still **`TRUE`**, because **the row exists**. Unlike `IN`, `EXISTS` does not compare values from the `SELECT` list against an outer value.

### 5.2. EXISTS Does Not Multiply Customer Rows

Customer An has three orders, yet the query:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
);
~~~

still returns **one row for An**, because each customer in the outer table is kept or dropped **once**. By contrast, an `INNER JOIN` between customers and orders produces three rows for An before applying `DISTINCT` or `GROUP BY`.

For **"customers with at least one order,"** `EXISTS` gets the output granularity right from the start.

### 5.3. EXISTS with Multiple Tables Inside

Requirement: customers with at least one order **that has a recorded successful payment transaction**:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    INNER JOIN thanh_toan_tq AS tt
        ON tt.don_hang_id = dh.id
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
      AND tt.ket_qua = 'THANH_CONG'
)
ORDER BY kh.id;
~~~

The result is **An, Bình, Dung** (IDs 1, 2, 4). Chi has order `107` with status `DA_THANH_TOAN`, yet the **sample data has no successful payment transaction referencing that order**, so Chi does not appear here. That illustrates the difference between **order status** and **existence of a successful payment record**.

### 5.4. No Need to Add LIMIT 1 to Make EXISTS "Faster"

Because `EXISTS` only needs to know whether a row exists, many DBMSs already optimize for early exit. Writing `LIMIT 1` inside the subquery is generally unnecessary semantically:

~~~sql
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
)
~~~

Adding `LIMIT 1` in PostgreSQL does not change the `EXISTS` result here, nor does it guarantee faster execution. Conversely, `LIMIT 0` forces zero rows and makes `EXISTS` always `FALSE`. Write for clarity of intent, and inspect the query plan if performance becomes an issue.

## 6. NOT EXISTS: Finding Cases with No Related Rows

`NOT EXISTS (subquery)` returns `TRUE` when the subquery **finds zero rows** matching the correlation predicate.

Example: customers who have never placed an order:

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
)
ORDER BY kh.id;
~~~

Result:

| id | ten_khach_hang |
| ---: | --- |
| 5 | Em |
| 6 | Lan |

The query does not fetch customers and count orders; it directly asks whether **no order matches this customer**.

### 6.1. Negation Must Target the Right Scope

Compare two requirements:

**A. "Customers with no orders at all":**

~~~sql
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
)
~~~

**B. "Customers with no PAID orders":**

~~~sql
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
      AND dh.trang_thai = 'DA_THANH_TOAN'
)
~~~

These two conditions are not equivalent. A customer with a NEW order and no paid order **fails A** yet **satisfies B**. Whenever writing `NOT EXISTS`, ask yourself **the existence of which subset** you are negating.

### 6.2. "All Orders Are Paid": The Empty-Set Trap

One phrasing:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
      AND dh.trang_thai <> 'DA_THANH_TOAN'
);
~~~

Literally, this says **"the customer has no order marked other than PAID."** Em and Lan **also match**, because they have zero orders to violate the condition. This is an instance of **vacuous truth**: "every element satisfies P" holds unchallenged when the set of elements is empty.

If the business rule is **"customers who have placed at least one order and all of their orders are paid,"** add an existence requirement for at least one order:

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
)
AND NOT EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
      AND dh.trang_thai <> 'DA_THANH_TOAN'
)
ORDER BY kh.id;
~~~

In the sample dataset, only **Bình** (ID 2) qualifies: one order (103), and it is paid; An has a NEW order, Chi has a CANCELLED order, and Dung has a NEW order.

If `trang_thai` were nullable, `<> 'DA_THANH_TOAN'` would not catch `NULL`. When `NULL` must count as **not yet confirmed paid**, the negated condition needs `OR dh.trang_thai IS NULL` or `IS DISTINCT FROM` in PostgreSQL. In our schema, the column is `NOT NULL`, avoiding that edge case.

## 7. Why Is NOT EXISTS Usually Safer Than NOT IN When NULL Exists?

Two queries that look similar at first glance:

~~~sql
-- A: check not belonging to the set of order IDs in payments.
SELECT dh.id
FROM don_hang_tq AS dh
WHERE dh.id NOT IN (
    SELECT tt.don_hang_id
    FROM thanh_toan_tq AS tt
);
~~~

and:

~~~sql
-- B: check that no payment transaction matches the order ID.
SELECT dh.id
FROM don_hang_tq AS dh
WHERE NOT EXISTS (
    SELECT 1
    FROM thanh_toan_tq AS tt
    WHERE tt.don_hang_id = dh.id
)
ORDER BY dh.id;
~~~

**On the sample data, their results differ.**

Query A **returns zero rows**, because `tt.don_hang_id` contains a `NULL` (transaction 203). For any ID not matching the non-`NULL` elements in the set, `NOT IN` against `NULL` yields `UNKNOWN` rather than `TRUE`; `WHERE` drops those rows. For IDs that do match, `NOT IN` is `FALSE`.

Query B returns orders **102, 104, 106, 107**: they have no payment transaction linked by `tt.don_hang_id = dh.id`. The row with `tt.don_hang_id IS NULL` does not match any non-`NULL` order ID, so it does not wipe out these results.

### 7.1. NULL on Either Side Still Needs Careful Handling

`NOT EXISTS` is not "poisoned" by a `NULL` in the **inner set** the way `NOT IN` is, yet it simply checks **whether any row satisfies the correlation predicate**. If the outer key can be `NULL`, `=` does not treat two `NULL`s as equal; business requirements must decide whether that behavior is intended.

When you are certain the subquery cannot emit `NULL` and types align, `NOT IN` can validly express some requirements. Still, for **anti-join** queries with nullable keys or messy data, `NOT EXISTS` is usually easier to reason about safely.

### 7.2. Do Not Use COALESCE with a Sentinel Value to "Fix" NULL

For example:

~~~sql
-- Be cautious:
-- WHERE COALESCE(tt.don_hang_id, -1) = COALESCE(dh.id, -1)
~~~

If `-1` ever appears as a legitimate ID, it creates a **false match**. Even if `-1` never occurs, treating two missing keys as the same entity is rarely sound domain modeling. Define relationships over valid keys and handle missing data explicitly.

## 8. Correlated Subqueries Returning a Single Value (*Scalar Subquery*)

Not every correlated subquery returns `TRUE`/`FALSE`. A subquery can also appear where **a single value** is expected, such as in the `SELECT` list:

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang,
    (
        SELECT COUNT(*)
        FROM don_hang_tq AS dh
        WHERE dh.to_chuc_id = kh.to_chuc_id
          AND dh.khach_hang_id = kh.id
    ) AS so_don
FROM khach_hang_tq AS kh
ORDER BY kh.id;
~~~

Result:

| id | ten_khach_hang | so_don |
| ---: | --- | ---: |
| 1 | An | 3 |
| 2 | Bình | 1 |
| 3 | Chi | 2 |
| 4 | Dung | 2 |
| 5 | Em | 0 |
| 6 | Lan | 0 |

The `SELECT COUNT(*)` subquery yields **one row with one value** per customer, even when there are no orders: `COUNT(*)` over an empty set returns `0`. Outer customers **are not dropped**, because the subquery only computes a column value for display.

### 8.1. Scalar Subquery Rule: One Column, At Most One Row

A scalar subquery must produce **one column** and **at most one row** to act as a single value:

- **One row, one column:** uses that cell's value.
- **Zero rows:** the scalar subquery expression evaluates to **`NULL`**.
- **More than one row:** the DBMS usually raises an error because there is no unique value.
- **More than one column:** invalid in a single scalar expression context.

Error-prone example:

~~~sql
-- Invalid for customer An who has three orders:
-- SELECT kh.id,
--     (SELECT dh.id
--      FROM don_hang_tq AS dh
--      WHERE dh.khach_hang_id = kh.id) AS mot_don
-- FROM khach_hang_tq AS kh;
~~~

The subquery returns three IDs (`101, 102, 108`) for An, so it cannot fit into one `mot_don` cell. Do not rely on "just pick the first row" without an explicit selection criterion.

### 8.2. Using COUNT, SUM, AVG, and MAX to Produce a Single Value

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang,
    (
        SELECT SUM(dh.tong_tien)
        FROM don_hang_tq AS dh
        WHERE dh.to_chuc_id = kh.to_chuc_id
          AND dh.khach_hang_id = kh.id
    ) AS tong_gia_tri,
    (
        SELECT MAX(dh.thoi_diem_dat)
        FROM don_hang_tq AS dh
        WHERE dh.to_chuc_id = kh.to_chuc_id
          AND dh.khach_hang_id = kh.id
    ) AS lan_dat_gan_nhat
FROM khach_hang_tq AS kh
ORDER BY kh.id;
~~~

On the sample data, An's total order value is `800000`, Bình `150000`, Chi `200000`, Dung `900000`. Em and Lan have no orders, so `SUM` and `MAX` return `NULL` rather than `0`. That differs from `COUNT(*)`.

If a report wants to display `0` total for customers without orders:

~~~sql
COALESCE(
    (
        SELECT SUM(dh.tong_tien)
        FROM don_hang_tq AS dh
        WHERE dh.to_chuc_id = kh.to_chuc_id
          AND dh.khach_hang_id = kh.id
    ),
    0
) AS tong_gia_tri_hien_thi
~~~

Apply `COALESCE` according to **business meaning**: an order total with no orders can reasonably display `0`, whereas a missing latest order date should typically remain `NULL` or display "no orders yet."

### 8.3. Scalar Subqueries Work in WHERE Too

Requirement: which orders have a value **greater than that customer's own average order value**?

~~~sql
SELECT
    dh.id,
    dh.khach_hang_id,
    dh.tong_tien
FROM don_hang_tq AS dh
WHERE dh.tong_tien > (
    SELECT AVG(d2.tong_tien)
    FROM don_hang_tq AS d2
    WHERE d2.to_chuc_id = dh.to_chuc_id
      AND d2.khach_hang_id = dh.khach_hang_id
)
ORDER BY dh.id;
~~~

Result:

| id | khach_hang_id | tong_tien | Explanation |
| ---: | ---: | ---: | --- |
| 102 | 1 | 300000 | An: average `800000 / 3` |
| 104 | 3 | 120000 | Chi: average `(120000+80000)/2 = 100000` |
| 106 | 4 | 500000 | Dung: average `(400000+500000)/2 = 450000` |
| 108 | 1 | 300000 | An: also above An's average |

Order 103 **equals** Bình's average because Bình has only one order, so it does not satisfy strict `>`.

Key point: the average is computed **per correlated customer group for each order**, not as a table-wide average.

## 9. Multi-Level Correlation: Nesting Subqueries Inside Subqueries

A subquery can contain another subquery. At the deepest level, references can reach either the immediate enclosing level or an outer level further up, as long as the name is in scope and not shadowed by a closer source with the same name.

Example: find customers who have **an order** that has **a successful payment transaction**:

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
      AND EXISTS (
          SELECT 1
          FROM thanh_toan_tq AS tt
          WHERE tt.don_hang_id = dh.id
            AND tt.ket_qua = 'THANH_CONG'
      )
)
ORDER BY kh.id;
~~~

Levels:

~~~text
Level 1: khach_hang_tq AS kh
   |
   +-- Level 2: don_hang_tq AS dh
          uses kh.id and kh.to_chuc_id from Level 1
          |
          +-- Level 3: thanh_toan_tq AS tt
                 uses dh.id from Level 2
~~~

The result is An, Bình, and Dung (1, 2, 4). Here each `EXISTS` preserves the exact link: **the payment transaction must belong to the found order**, and that order must belong to the current customer.

### 9.1. Direct References to Distant Outer Levels Are Possible

Scope-wise, a Level 3 subquery can reference `kh.id` from Level 1 if the name is visible and valid. Always ask whether **entity linkage predicates** are still complete. In the model above, payments link to **orders** via `tt.don_hang_id = dh.id`; never drop that link and try to match payments straight to customer ID just because distant outer references are syntactically legal.

**Syntactic scope visibility does not imply business relationship correctness.**

### 9.2. Use Distinct Aliases at Every Level

A readable convention:

- `kh`: customer at the outer level;
- `dh`: order at the middle level;
- `tt`: payment at the innermost level.

Avoid reusing `x` across all three levels. When aliases are reused, name resolution picks **the nearest enclosing source**, introducing silent, hard-to-catch bugs.

## 10. Picking One Representative Row with a Correlated Subquery

Requirement: **for each customer with orders, pick the single latest order by placement time; break ties by larger ID**. This is no longer "does an order exist?", but picking **one representative row from each customer's orders**.

In PostgreSQL:

~~~sql
SELECT
    dh.id AS don_hang_id,
    dh.khach_hang_id,
    dh.thoi_diem_dat,
    dh.tong_tien
FROM don_hang_tq AS dh
WHERE dh.id = (
    SELECT d2.id
    FROM don_hang_tq AS d2
    WHERE d2.to_chuc_id = dh.to_chuc_id
      AND d2.khach_hang_id = dh.khach_hang_id
    ORDER BY d2.thoi_diem_dat DESC, d2.id DESC
    LIMIT 1
)
ORDER BY dh.khach_hang_id;
~~~

Result:

| khach_hang_id | don_hang_id |
| ---: | ---: |
| 1 | 108 |
| 2 | 103 |
| 3 | 107 |
| 4 | 106 |

Because the outer query scans **orders**, Em and Lan have no orders and thus no row. `ORDER BY ... LIMIT 1` inside the scalar subquery picks **one unique ID** under an explicit rule.

### 10.1. Do Not Unconditionally Substitute MAX(id) for "Latest Order"

`MAX(id)` picks the **largest ID**, which is not guaranteed to be the **most recent timestamp**. If IDs are imported from external systems, have gaps, or are inserted out of order relative to order timestamps, the two concepts diverge. When the business says "latest," sort by the timestamp column with a secondary tie-breaker for identical timestamps.

### 10.2. Distinguishing One Row from All Tied Rows

If the requirement is "the order with the **highest total amount** for each customer," the following expression can return **multiple orders for one customer** on ties:

~~~sql
SELECT
    dh.id,
    dh.khach_hang_id,
    dh.tong_tien
FROM don_hang_tq AS dh
WHERE dh.tong_tien = (
    SELECT MAX(d2.tong_tien)
    FROM don_hang_tq AS d2
    WHERE d2.to_chuc_id = dh.to_chuc_id
      AND d2.khach_hang_id = dh.khach_hang_id
)
ORDER BY dh.khach_hang_id, dh.id;
~~~

Customer An has **two** orders, 102 and 108, both totaling `300000`, so both match `MAX`. That is **correct** when all tied maximums are wanted; if exactly **one** order is required, add a *tie-breaker* such as timestamp then ID.

### 10.3. Using ROW_NUMBER as an Equivalent-Intent Alternative

Another common SQL technique:

~~~sql
WITH don_duoc_xep AS (
    SELECT
        dh.*,
        ROW_NUMBER() OVER (
            PARTITION BY dh.to_chuc_id, dh.khach_hang_id
            ORDER BY dh.thoi_diem_dat DESC, dh.id DESC
        ) AS rn
    FROM don_hang_tq AS dh
)
SELECT id, khach_hang_id, thoi_diem_dat, tong_tien
FROM don_duoc_xep
WHERE rn = 1
ORDER BY khach_hang_id;
~~~

`ROW_NUMBER` ranks rows inside each customer partition; `rn = 1` picks the single latest order. On the sample data, the result matches the correlated subquery with `LIMIT 1`. For **top-N per group** problems or when selecting multiple columns from the representative row, window functions or `LATERAL` are often more readable; the best choice still depends on the DBMS and indexes.

## 11. Subqueries in HAVING and Other Contexts

Correlation is not restricted to `WHERE`. A subquery can be used in `SELECT`, `HAVING`, `ORDER BY`, or data-modification statements, provided scope and result shape are valid.

### 11.1. HAVING: Referencing the Grouping Key

Suppose you need **organizations that have at least one order of 450,000 or more**, along with their customer count:

~~~sql
SELECT
    kh.to_chuc_id,
    COUNT(*) AS so_khach
FROM khach_hang_tq AS kh
GROUP BY kh.to_chuc_id
HAVING EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.tong_tien >= 450000
)
ORDER BY kh.to_chuc_id;
~~~

The result is organization `20` with `so_khach = 2`, because it has order 106 worth `500000`. Organization 10 has no order meeting that threshold.

In a query with `GROUP BY kh.to_chuc_id`, `kh.to_chuc_id` is the **grouping key**, so it can be referenced in `HAVING`'s correlation condition. Do not casually reference an outer column that is **neither grouped nor aggregated** in the same context, as the DBMS will reject it or give undefined behavior.

### 11.2. UPDATE with an EXISTS Condition

A correlated subquery can determine **which rows are updated**. In this illustrative transaction, transition paid orders to a fulfillment label only when at least one successful payment record exists:

~~~sql
BEGIN;

UPDATE don_hang_tq AS dh
SET trang_thai = 'CHO_GIAO'
WHERE dh.trang_thai = 'DA_THANH_TOAN'
  AND EXISTS (
      SELECT 1
      FROM thanh_toan_tq AS tt
      WHERE tt.don_hang_id = dh.id
        AND tt.ket_qua = 'THANH_CONG'
  );

SELECT id, trang_thai
FROM don_hang_tq
ORDER BY id;

ROLLBACK;
~~~

On the sample data, orders 101, 103, 105, and 108 satisfy the `UPDATE` condition. `ROLLBACK` restores the data to its prior state. This is **not a complete payment state-transition workflow** for production; real updates require proper transaction boundaries, concurrency control, auditing, and payment verification.

Correlated subqueries can also be used in `DELETE` with `EXISTS`/`NOT EXISTS`, though deleting real data demands strict safeguards. Never confuse the simplicity of a practice `SELECT` with the risk profile of a write statement.

### 11.3. ORDER BY with a Scalar Subquery

Example: sort customers by descending order count:

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang_tq AS kh
ORDER BY (
    SELECT COUNT(*)
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
) DESC,
kh.id;
~~~

`COUNT(*)` evaluates to a single value, so it can serve as a sort key. For complex queries, computing `so_don` in a CTE or `SELECT` subquery first and then doing `ORDER BY so_don` avoids duplicating expressions and improves readability.

## 12. LATERAL: A Subquery in FROM Referencing Rows to Its Left

In PostgreSQL, `LATERAL` allows a subquery in `FROM` to reference columns from preceding tables/sources in the same `FROM` list or on the left side of the corresponding JOIN.

Example: **every customer** along with **their single latest order if any**:

~~~sql
SELECT
    kh.id AS khach_hang_id,
    kh.ten_khach_hang,
    don_gan_nhat.id AS don_hang_id,
    don_gan_nhat.thoi_diem_dat,
    don_gan_nhat.tong_tien
FROM khach_hang_tq AS kh
LEFT JOIN LATERAL (
    SELECT
        dh.id,
        dh.thoi_diem_dat,
        dh.tong_tien
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
    ORDER BY dh.thoi_diem_dat DESC, dh.id DESC
    LIMIT 1
) AS don_gan_nhat ON TRUE
ORDER BY kh.id;
~~~

The result keeps all **six customers**, with:

| khach_hang_id | ten_khach_hang | don_hang_id |
| ---: | --- | ---: |
| 1 | An | 108 |
| 2 | Bình | 103 |
| 3 | Chi | 107 |
| 4 | Dung | 106 |
| 5 | Em | `NULL` |
| 6 | Lan | `NULL` |

Here:

1. `kh` is the left-hand source.
2. The `LATERAL` subquery sees `kh.id` and `kh.to_chuc_id`.
3. It selects at most one latest order using `ORDER BY ... LIMIT 1`.
4. `LEFT JOIN LATERAL ... ON TRUE` preserves customers without orders, filling `NULL` for order columns.

Using `INNER JOIN LATERAL` instead of `LEFT JOIN LATERAL` with this subquery would **drop Em and Lan**, because no right-hand row is emitted to match them.

### 12.1. How Does LATERAL Differ from a Scalar Subquery?

| Criterion | Scalar correlated subquery | LATERAL derived table |
| --- | --- | --- |
| Typical placement | `SELECT`, `WHERE`, `ORDER BY` | `FROM` / `JOIN` |
| Return shape in a scalar context | At most **one row, one column** | Can return **multiple columns, multiple rows** |
| Outer references | To valid enclosing query scopes | To preceding/left-hand sources per `LATERAL` rules |
| Fetching multiple fields of the latest order | May need multiple scalar subqueries or restructuring | One `LATERAL` fetches ID, timestamp, and amount together |
| Keeping customers without orders | Outer query on customers keeps the row; empty scalar returns `NULL` | `LEFT JOIN LATERAL` keeps customers; `INNER JOIN LATERAL` drops unmatched customers |

In SQL Server, the corresponding construct usually uses **`CROSS APPLY`** or **`OUTER APPLY`**; Oracle also provides `LATERAL`/`APPLY` capabilities in supported versions. MySQL 8.0.14+ supports lateral derived tables with its own syntax and restrictions. Do not copy `LEFT JOIN LATERAL ... LIMIT 1` verbatim across every DBMS without adapting syntax.

## 13. Correlated Subqueries vs. JOIN and GROUP BY

Many questions can be expressed in more than one way. For instance, counting orders per customer:

**Approach A — scalar correlated subquery:**

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang,
    (
        SELECT COUNT(*)
        FROM don_hang_tq AS dh
        WHERE dh.to_chuc_id = kh.to_chuc_id
          AND dh.khach_hang_id = kh.id
    ) AS so_don
FROM khach_hang_tq AS kh
ORDER BY kh.id;
~~~

**Approach B — LEFT JOIN and GROUP BY:**

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang,
    COUNT(dh.id) AS so_don
FROM khach_hang_tq AS kh
LEFT JOIN don_hang_tq AS dh
    ON dh.to_chuc_id = kh.to_chuc_id
   AND dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ten_khach_hang
ORDER BY kh.id;
~~~

Both return six customers and order counts `3,1,2,2,0,0` on the sample data.

**Why `COUNT(dh.id)` instead of `COUNT(*)`?** With `LEFT JOIN`, a customer with zero orders still produces a padded row where `dh.id = NULL`. `COUNT(*)` counts that row as `1`, whereas `COUNT(dh.id)` ignores `NULL` and yields `0`.

**Approach C — pre-aggregate then JOIN:**

~~~sql
WITH thong_ke_don AS (
    SELECT
        to_chuc_id,
        khach_hang_id,
        COUNT(*) AS so_don,
        SUM(tong_tien) AS tong_tien
    FROM don_hang_tq
    GROUP BY to_chuc_id, khach_hang_id
)
SELECT
    kh.id,
    kh.ten_khach_hang,
    COALESCE(tk.so_don, 0) AS so_don,
    COALESCE(tk.tong_tien, 0) AS tong_tien_hien_thi
FROM khach_hang_tq AS kh
LEFT JOIN thong_ke_don AS tk
    ON tk.to_chuc_id = kh.to_chuc_id
   AND tk.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

The `thong_ke_don` CTE reduces data to **one row per customer–organization with orders**, so joining it does not multiply customer rows. This works nicely when you need multiple metrics at the same grain.

### 13.1. Which Approach Should You Choose?

| Need | Usually clearest choice |
| --- | --- |
| Only asking "is there a related row?" | `EXISTS` |
| Only asking "is there no related row?" | `NOT EXISTS` |
| Need one count/sum per outer row | Scalar correlated subquery or aggregated JOIN |
| Need multiple metrics for the same group | Pre-aggregate with `GROUP BY`/CTE then JOIN |
| Need multiple columns from the latest row | Window function or `LATERAL`/APPLY |
| Need every matching detail row | Regular `INNER JOIN` |
| Need to keep outer rows with no child rows | `LEFT JOIN`, `LEFT JOIN LATERAL`, or an appropriate scalar subquery |

There is no blanket rule that "correlated subqueries are always slow" or "JOIN is always fast." The exact same SQL can compile into different execution plans depending on DBMS version, row counts, and statistics.

## 14. Organization Scope, Composite Keys, and Cross-Tenant Mismatch Risks

In the sample dataset, `khach_hang_tq.id` is a **global** primary key, so `dh.khach_hang_id = kh.id` suffices to pinpoint the customer row by key. Yet the schema also defines a **composite foreign key** `(to_chuc_id, khach_hang_id)` to enforce tenant scope.

If another system issues customer codes **unique only per organization**, the same `ma_khach = 'KH001'` can appear in both organization 10 and organization 20. In that case, this correlated subquery would be buggy:

~~~sql
-- Illustrating the bug when ma_khach is only unique per organization:
-- WHERE EXISTS (
--     SELECT 1
--     FROM don_theo_to_chuc AS dh
--     WHERE dh.ma_khach = kh.ma_khach
-- )
~~~

The proper predicate must include **both organization ID and customer code**:

~~~sql
-- Composite key pattern:
-- WHERE EXISTS (
--     SELECT 1
--     FROM don_theo_to_chuc AS dh
--     WHERE dh.to_chuc_id = kh.to_chuc_id
--       AND dh.ma_khach = kh.ma_khach
-- )
~~~

A correlated subquery **does not automatically protect tenant boundaries** if you omit key components. The error can be worse than a miscount: "has this customer placed an order?" could evaluate to `TRUE` by matching an order from **a different organization with the same code**.

For access control, implement proper enforcement in both the database and application layers; writing full keys in subqueries expresses the right relationship, though it does not replace a complete authorization architecture.

## 15. Easy-to-Make Reference Scope Mistakes

### 15.1. Forgetting the Correlation Condition

~~~sql
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.trang_thai = 'DA_THANH_TOAN'
);
~~~

Because the orders table has at least one paid order, `EXISTS` is `TRUE` for **every** customer. This does not ask "does this customer have a paid order?", it asks "does **the whole system** have any paid order?" Fix it by adding `dh.khach_hang_id = kh.id` and the appropriate organization scope.

### 15.2. Matching Columns with the Same Name by Mistake

Inside a subquery:

~~~sql
-- This condition does NOT reference outer kh:
WHERE dh.khach_hang_id = dh.id
~~~

is not equivalent to:

~~~sql
WHERE dh.khach_hang_id = kh.id
~~~

Both sides of the first expression belong to the orders table, giving a completely different meaning.

### 15.3. Referencing an Alias Outside Its Visible Scope

You cannot reference a table/alias **that is not visible in the current scope**. For example, a subquery cannot directly reference an alias declared in a **sibling** subquery or in a table appearing **later** in a non-lateral `FROM`. Structure query nesting properly, use `LATERAL` when appropriate, or lift the `JOIN` to a level that sees both sources.

### 15.4. Thinking EXISTS Needs the SELECT Value to Be TRUE

~~~sql
WHERE EXISTS (
    SELECT NULL
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
)
~~~

In PostgreSQL, if a matching row exists, `EXISTS` is still `TRUE` even when the `SELECT` list evaluates to `NULL`. It checks **row existence**, not whether the selected expression is truthy or non-`NULL`.

### 15.5. Thinking a Multi-Row Scalar Subquery Automatically Picks the First Row

There is no general SQL rule that a scalar subquery picks the first row. When multiple rows are returned, DBMSs normally raise an error. Specify **an aggregate value** or **a single representative row with explicit ordering and a limit**.

### 15.6. Thinking NOT EXISTS and NOT IN Are Always Equivalent

`NOT IN` is affected by `NULL` values inside the inner set. `NOT EXISTS` tests row-matching conditions directly; pick according to data semantics and handle nullable outer keys explicitly.

## 16. Performance: A Correlated Subquery Is Not Necessarily N+1 Queries

The logical explanation "for each customer, check their orders" often misleads learners into thinking the DBMS must **send a new network query per customer**. That is **not true**.

The **N+1 query problem** in application code means your code issues multiple database round-trips: one query to fetch the customer list, followed by N separate queries to fetch orders per customer, causing N+1 network round-trips.

This SQL statement:

~~~sql
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
);
~~~

is **a single SQL statement sent to the database**. The DBMS may execute it via a *semi-join*, hash join, indexed nested loop, or another plan. Even if a plan performs repeated internal probes, that is **not N application round-trips**.

### 16.1. When Can a Correlated Subquery Become Expensive?

Cost can rise when:

- The outer row set is very large;
- The inner query scans a large table without an index supporting the correlation predicates;
- The subquery uses complex expressions, aggregations, sorts, or limits that impede decorrelation;
- Predicates wrap key columns in functions or casts that prevent standard index lookups;
- Parameter values and data skew lead the planner to choose a suboptimal plan.

You cannot judge cost merely by spotting `EXISTS` or nested `SELECT`s.

### 16.2. Indexes Supporting Correlation Predicates

Queries in this lesson frequently look up orders by:

~~~sql
WHERE dh.to_chuc_id = kh.to_chuc_id
  AND dh.khach_hang_id = kh.id
~~~

In PostgreSQL, you might consider an index:

~~~sql
CREATE INDEX idx_don_hang_tq_khach
ON don_hang_tq (to_chuc_id, khach_hang_id);
~~~

For the latest-order-per-customer pattern:

~~~sql
CREATE INDEX idx_don_hang_tq_khach_moi_nhat
ON don_hang_tq (
    to_chuc_id,
    khach_hang_id,
    thoi_diem_dat DESC,
    id DESC
);
~~~

The second index can support lookups by customer and retrieval in newest-first order without scanning excessive rows. However, **you do not automatically need both indexes**; a wider composite index can cover part of a shorter index's workload, and every index adds storage and write overhead. Decide based on real queries and execution plans.

PostgreSQL **does not automatically create an index on child-table foreign key columns** just because a `FOREIGN KEY` exists. Parent PK/UNIQUE indexes and child indexes are separate concerns. Correlation predicates on child foreign keys are often worth indexing once tables grow large.

### 16.3. Reading Plans with EXPLAIN

~~~sql
EXPLAIN
SELECT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
);
~~~

`EXPLAIN` shows the estimated plan. You may see operators such as **semi join**, **nested loop**, or **subplan** depending on the query, data, and engine version. When evaluating performance, examine **estimated rows, actual rows, loop counts, and access paths** on representative data.

`EXPLAIN ANALYZE` actually executes the statement to measure runtime; exercise caution with write statements or production systems. Temporary tables with a handful of rows in this lesson do not reflect the cost of large production tables.

### 16.4. Comparing Against JOIN/GROUP BY on Real Data

If you need multiple per-customer metrics such as `COUNT`, `SUM`, `MAX`, and ratios, a pre-aggregated CTE joined once usually avoids repeating multiple scalar subqueries. When you only need an existence check, `EXISTS` is concise and accurate. When you need detail rows, JOIN or `LATERAL` fits better.

Never use `DISTINCT` to paper over row multiplication from a JOIN instead of analyzing the **intended output grain**.

## 17. Differences Across PostgreSQL, MySQL, SQL Server, and Oracle

All major DBMSs support core correlated subqueries, though syntax for single-row selection and `FROM`-clause correlation differs:

| Need | PostgreSQL | MySQL | SQL Server | Oracle Database |
| --- | --- | --- | --- | --- |
| Correlated subquery in WHERE | Yes | Yes | Yes | Yes |
| `EXISTS` / `NOT EXISTS` | Yes | Yes | Yes | Yes |
| Scalar correlated subquery | Yes | Yes | Yes | Yes |
| Limit to one row after ORDER BY | `LIMIT 1` or `FETCH FIRST 1 ROW ONLY` | `LIMIT 1` | `TOP (1)` or `OFFSET ... FETCH` as appropriate | `FETCH FIRST 1 ROW ONLY` in supported versions |
| Derived table referencing preceding source | `LATERAL` | `LATERAL` in supported versions | `CROSS APPLY` / `OUTER APPLY` | `LATERAL` / `CROSS APPLY` / `OUTER APPLY` by version |
| Null-safe comparison | `IS [NOT] DISTINCT FROM` | `<=>` operator and related features | `IS [NOT] DISTINCT FROM` depending on version; otherwise explicit expression | `IS [NOT] DISTINCT FROM` in supported versions; alternatives in older versions |
| Plan inspection | `EXPLAIN`, `EXPLAIN ANALYZE` | `EXPLAIN`, version-specific tools | Estimated/Actual Execution Plan | `EXPLAIN PLAN`, `DBMS_XPLAN` |

### 17.1. Picking the Latest Order: Different Row-Limiting Syntaxes

**PostgreSQL / MySQL** typically use:

~~~sql
SELECT d2.id
FROM don_hang_tq AS d2
WHERE d2.khach_hang_id = kh.id
ORDER BY d2.thoi_diem_dat DESC, d2.id DESC
LIMIT 1
~~~

**SQL Server** typically uses:

~~~sql
SELECT TOP (1) d2.id
FROM don_hang AS d2
WHERE d2.khach_hang_id = kh.id
ORDER BY d2.thoi_diem_dat DESC, d2.id DESC
~~~

**Oracle** in versions supporting standard row-limiting syntax:

~~~sql
SELECT d2.id
FROM don_hang d2
WHERE d2.khach_hang_id = kh.id
ORDER BY d2.thoi_diem_dat DESC, d2.id DESC
FETCH FIRST 1 ROW ONLY
~~~

These are **per-DBMS syntax patterns**, not three queries for the same engine. With multi-tenant data, also include the `to_chuc_id` predicate just like the main PostgreSQL example.

### 17.2. SQL Server and APPLY

A SQL Server pattern:

~~~sql
SELECT
    kh.id,
    d_moi.id AS don_hang_id
FROM khach_hang AS kh
OUTER APPLY (
    SELECT TOP (1) dh.id
    FROM don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
    ORDER BY dh.thoi_diem_dat DESC, dh.id DESC
) AS d_moi;
~~~

`OUTER APPLY` preserves customers without orders, playing the role of `LEFT JOIN LATERAL`; `CROSS APPLY` keeps only customers where the right side returns a row, analogous to `INNER JOIN LATERAL` here. Verify actual SQL Server syntax and execution plans when porting applications.

### 17.3. Nulls, Collations, and Data Types Still Affect Results

Fundamentally, `NULL = NULL` does not match in `=`-based correlation predicates. Some DBMSs offer different operators or comparison settings. For string keys, collations can treat strings differing only in case as equal or distinct. Therefore, **the exact same correlated subquery text can produce different outputs** when data types, collations, normalization, and constraints differ.

Never assume a PostgreSQL query translates blindly to another engine when `LIMIT`, `LATERAL`, string keys, nullable keys, or edge-case predicates are involved.

## 18. Summary of Common Pitfalls

| Pitfall | Why it is dangerous | Fix |
| --- | --- | --- |
| Forgetting `dh.khach_hang_id = kh.id` | `EXISTS` becomes global, potentially keeping every customer | Put the outer key predicate inside the subquery |
| Writing unqualified `khach_hang_id = id` | `id` may resolve to the inner table instead of the outer table | Write `dh.khach_hang_id = kh.id` explicitly |
| Reusing the same alias at two levels | Inner alias shadows outer alias | Use distinct role-based aliases |
| Dropping `to_chuc_id` on a composite key | Cross-tenant scope bugs, potential data leaks | Include all composite key parts and enforce authorization |
| `NOT IN` with a subquery containing `NULL` | Can return zero rows even when non-matching rows exist | Use `NOT EXISTS` with explicit matching conditions |
| Thinking `EXISTS (SELECT NULL ...)` is FALSE | `EXISTS` checks **row presence**, not the `SELECT` value | Use `EXISTS` as intended |
| Multi-row scalar subquery | No single value exists; DBMS errors out | Aggregate or select one row with explicit ordering |
| Using `MAX(id)` for latest order | Largest ID does not guarantee newest timestamp | Sort by timestamp plus a tie-breaker |
| Using `NOT EXISTS` for "all orders paid" without checking an order exists | Customers with zero orders also pass the negation | Add `EXISTS` requiring at least one order |
| Thinking `COUNT(*)` and `SUM(...)` both return 0 on empty input | `SUM`/`MAX` return `NULL` on empty sets | Use `COALESCE` per reporting semantics |
| Derived table in FROM referencing outer table without `LATERAL` | Exceeds standard `FROM` scope rules | Use `LATERAL`/APPLY or rewrite |
| Thinking a correlated subquery always fires N network queries | Single SQL statement; optimizer may use a semi-join | Check execution plans; distinguish from app-level N+1 |
| Replacing with JOIN without checking row multiplication | Customers with multiple orders produce multiple rows | Verify grain; use `EXISTS`, `GROUP BY`, or pre-aggregation |

## 19. Practice Exercises with Solutions

These exercises use the three PostgreSQL tables from Section 2. When solving each one, identify **which alias belongs to the inner vs. outer scope**, then predict the row count or values. Several exercises include intentionally flawed SQL to sharpen error-spotting skills.

### Exercise 1: Customers Who Have Orders

**Task:** list ID and name of customers who have at least one order, each customer appearing once. Use a correlated subquery.

**One solution:**

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
)
ORDER BY kh.id;
~~~

Result includes IDs `1,2,3,4`. The grain is **one row per customer**, not per order.

### Exercise 2: Customers Without Orders

**Task:** find customers who have never placed an order.

**Solution:**

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE NOT EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
)
ORDER BY kh.id;
~~~

Result: IDs `5,6` — Em and Lan. `NOT EXISTS` checks **no matching row exists**, not `COUNT(*) = NULL`.

### Exercise 3: Counting Orders per Customer

**Task:** retain all six customers and display their order counts, showing 0 for customers with no orders.

**Solution:**

~~~sql
SELECT
    kh.id,
    (
        SELECT COUNT(*)
        FROM don_hang_tq AS dh
        WHERE dh.khach_hang_id = kh.id
          AND dh.to_chuc_id = kh.to_chuc_id
    ) AS so_don
FROM khach_hang_tq AS kh
ORDER BY kh.id;
~~~

Result: `3,1,2,2,0,0`. `COUNT(*)` returns 0 when no matching rows exist.

### Exercise 4: Multi-Row Scalar Subquery

Given:

~~~sql
SELECT kh.id,
       (
           SELECT dh.id
           FROM don_hang_tq AS dh
           WHERE dh.khach_hang_id = kh.id
       ) AS don_hang_id
FROM khach_hang_tq AS kh;
~~~

**Question:** Why is this query unsuitable for retrieving one order ID per customer?

**Solution:** An has three orders, and Chi and Dung each have two; the scalar subquery returns more than one row, so PostgreSQL raises an error. To get the latest order, add full key correlation and `ORDER BY dh.thoi_diem_dat DESC, dh.id DESC LIMIT 1`. To get the order count, use `COUNT(*)`.

### Exercise 5: Spotting Wrong Scope Resolution

Given:

~~~sql
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE khach_hang_id = id
);
~~~

**Question:** Which table does `id` in the inner `WHERE` refer to?

**Solution:** `id` exists on `don_hang_tq AS dh` in the **inner scope**, so it resolves to `dh.id`. The condition becomes `dh.khach_hang_id = dh.id`, completely unlinked from outer `kh`. Fix it to `dh.khach_hang_id = kh.id` (and add `dh.to_chuc_id = kh.to_chuc_id` if enforcing organization scope).

### Exercise 6: Shadowed Alias

Given:

~~~sql
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS kh
    WHERE kh.khach_hang_id = 1
);
~~~

**Question:** Why does this return all six customers instead of just customer 1?

**Solution:** The inner `kh` refers to the **orders table**, shadowing the outer `kh`. Because orders with `khach_hang_id = 1` exist, `EXISTS` becomes a global condition true for every customer. Rename the inner alias to `dh` and write `dh.khach_hang_id = kh.id`.

### Exercise 7: NOT IN and NULL

Suppose you want orders **that have no payment transactions**. Should you use:

~~~sql
WHERE dh.id NOT IN (
    SELECT don_hang_id
    FROM thanh_toan_tq
)
~~~

**Solution:** Do not use this form as written on the sample dataset, because the list contains `NULL`, causing `NOT IN` to return zero rows. Use:

~~~sql
SELECT dh.id
FROM don_hang_tq AS dh
WHERE NOT EXISTS (
    SELECT 1
    FROM thanh_toan_tq AS tt
    WHERE tt.don_hang_id = dh.id
)
ORDER BY dh.id;
~~~

The result is `102,104,106,107`.

### Exercise 8: Orders Larger Than the Customer's Average

**Task:** find orders whose `tong_tien` exceeds the average order total of that order's owning customer.

**Solution:**

~~~sql
SELECT dh.id, dh.khach_hang_id, dh.tong_tien
FROM don_hang_tq AS dh
WHERE dh.tong_tien > (
    SELECT AVG(d2.tong_tien)
    FROM don_hang_tq AS d2
    WHERE d2.to_chuc_id = dh.to_chuc_id
      AND d2.khach_hang_id = dh.khach_hang_id
)
ORDER BY dh.id;
~~~

Result IDs: `102,104,106,108`. The correlation predicates make `AVG` vary per customer rather than taking the system-wide average.

### Exercise 9: Latest Order for Each Customer

**Task:** exactly one latest order for each customer **who has orders**.

**A PostgreSQL solution:**

~~~sql
SELECT dh.id, dh.khach_hang_id
FROM don_hang_tq AS dh
WHERE dh.id = (
    SELECT d2.id
    FROM don_hang_tq AS d2
    WHERE d2.to_chuc_id = dh.to_chuc_id
      AND d2.khach_hang_id = dh.khach_hang_id
    ORDER BY d2.thoi_diem_dat DESC, d2.id DESC
    LIMIT 1
)
ORDER BY dh.khach_hang_id;
~~~

Result `(order, customer)` pairs: `(108,1)`, `(103,2)`, `(107,3)`, `(106,4)`. `id DESC` serves as the tie-breaker if timestamps match.

### Exercise 10: "All Orders Paid" and Empty Sets

**Task:** find customers who have placed **at least one order** and have **no orders in any status other than `DA_THANH_TOAN`**.

**A solution:**

~~~sql
SELECT kh.id, kh.ten_khach_hang
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
)
AND NOT EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
      AND dh.trang_thai <> 'DA_THANH_TOAN'
);
~~~

Only **Bình (ID 2)** matches. If you omit the first `EXISTS`, Em and Lan (with zero orders) also satisfy the second `NOT EXISTS`; that is the empty-set trap.

### Exercise 11: Multi-Level References

**Task:** get customers who have at least one order linked to a `THANH_CONG` payment transaction. Identify the alias at each level.

**Solution:**

~~~sql
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
      AND EXISTS (
          SELECT 1
          FROM thanh_toan_tq AS tt
          WHERE tt.don_hang_id = dh.id
            AND tt.ket_qua = 'THANH_CONG'
      )
)
ORDER BY kh.id;
~~~

`kh` is at the outer level, `dh` at the middle level, and `tt` at the innermost level. Result: `1,2,4`.

### Exercise 12: Keeping Customers Without Orders When Fetching the Latest Order

**Task:** one row per customer, with their latest order ID if one exists, including Em and Lan.

**PostgreSQL solution:**

~~~sql
SELECT
    kh.id AS khach_hang_id,
    d_moi.id AS don_hang_id
FROM khach_hang_tq AS kh
LEFT JOIN LATERAL (
    SELECT dh.id
    FROM don_hang_tq AS dh
    WHERE dh.to_chuc_id = kh.to_chuc_id
      AND dh.khach_hang_id = kh.id
    ORDER BY dh.thoi_diem_dat DESC, dh.id DESC
    LIMIT 1
) AS d_moi ON TRUE
ORDER BY kh.id;
~~~

The result has **six rows**, where Em and Lan have `don_hang_id = NULL`. `LATERAL` allows the right-hand `FROM` subquery to reference `kh`, while `LEFT JOIN` retains customers without orders.

## 20. Choosing Syntax Based on Question Semantics

| Question | Desired grain | Appropriate construct |
| --- | --- | --- |
| Which customers have orders? | One row per customer with orders | `WHERE EXISTS (SELECT 1 ... WHERE dh.khach_hang_id = kh.id)` |
| Which customers have no orders? | One row per customer without orders | `WHERE NOT EXISTS (...)` |
| Which customers have a successful payment? | One row per qualifying customer | Nested `EXISTS` or `EXISTS` with a JOIN inside the subquery |
| How many orders does each customer have? | One row per customer | Correlated scalar `SELECT COUNT(*)` or LEFT JOIN/GROUP BY |
| Total spend per customer? | One row per customer | Scalar `SUM` or pre-aggregated CTE |
| Which orders exceed their owner's average? | One row per qualifying order | Correlated scalar `AVG` in WHERE or a window function |
| Latest order per customer with orders? | One row per customer with orders | Scalar subquery picking ID, `ROW_NUMBER`, or PostgreSQL `DISTINCT ON` |
| Every customer, plus latest order if any? | One row per customer | `LEFT JOIN LATERAL` or window function with LEFT JOIN |
| Orders with no payment transaction? | One row per unpaid order | `NOT EXISTS`, avoiding `NOT IN` with `NULL` |
| Records to update when related rows exist? | Qualifying target rows | Transaction-controlled `UPDATE ... WHERE EXISTS (...)` |

## 21. Conclusion: Recognizing Correlation Through Name Scope

When reading a SQL query:

~~~sql
SELECT kh.id
FROM khach_hang_tq AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang_tq AS dh
    WHERE dh.khach_hang_id = kh.id
      AND dh.to_chuc_id = kh.to_chuc_id
);
~~~

verify four things:

1. **What is the outer level?** `khach_hang_tq AS kh`; each outer row represents one customer.
2. **What is the inner level?** `don_hang_tq AS dh`; the subquery searches for matching orders.
3. **Which columns genuinely reference outward?** `kh.id` and `kh.to_chuc_id`, drawn from the outer level.
4. **What result shape must the subquery produce?** `EXISTS` only checks row presence; a scalar subquery must return at most one row and one column; `LATERAL` in `FROM` can emit multiple columns/rows while referencing sources to its left.

**Core takeaway:** a subquery becomes **correlated** when it **depends on a value or expression from an enclosing query scope**. Using clear aliases and complete key predicates ensures the query matches the right related rows. `EXISTS`/`NOT EXISTS` fit existence/non-existence questions; aggregate subqueries produce one value per outer row; `LATERAL`, window functions, and JOINs handle multi-column or multi-row requirements. When tuning performance, preserve semantic correctness first, then inspect the execution plan instead of guessing iteration counts from SQL surface syntax.

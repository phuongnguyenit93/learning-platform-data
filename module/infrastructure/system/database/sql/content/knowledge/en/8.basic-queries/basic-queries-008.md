# Combining Queries with Derived Tables in SQL

In many querying problems, a single simple `SELECT` is not enough to express results in the processing order you need. For instance, you may need to **compute the total amount of each order first**, then keep only orders whose total exceeds a threshold; or **count orders per customer first**, then join the counts back to the customer list so customers who have never placed an order still appear.

A **derived table** lets you place a `SELECT` query inside a `FROM` or `JOIN` clause and use its output as a named temporary table scoped to the current SQL statement. It is an essential technique for combining filtering, JOINs, and aggregation into a readable query.

This lesson belongs to **Basic Queries** in Database SQL and uses **PostgreSQL** as the practice environment. The derived-table concept applies across many relational DBMSs, though rules for aliases, row limits, and correlated queries may vary in MySQL, SQL Server, Oracle, or SQLite.

## 1. What Is a Derived Table?

A regular query reads data from an existing table:

~~~sql
SELECT id, ho_ten
FROM khach_hang;
~~~

A derived table is the result of another `SELECT` placed inside the `FROM` clause:

~~~sql
SELECT dt.id, dt.ho_ten
FROM (
    SELECT id, ho_ten
    FROM khach_hang
) AS dt;
~~~

The part inside parentheses:

~~~sql
(
    SELECT id, ho_ten
    FROM khach_hang
) AS dt
~~~

acts as a **tabular data source** for the outer query. The name `dt` is the **alias** of the derived table, used to reference columns returned by the inner query.

Logical diagram:

~~~text
Base table
   │
   ▼
Inner SELECT: filter / JOIN / compute columns / GROUP BY
   │
   ▼
Derived-table result, aliased as dt
   │
   ▼
Outer SELECT: filter further / JOIN / sort / compute
   │
   ▼
Final result table
~~~

Key points to remember:

- A derived table **is not necessarily persisted physically as a new table**. It is the logical result of a subquery within a single statement; the DBMS may optimize or merge execution steps.
- A derived table exists within the **naming scope** of the currently executing SQL statement; the alias `dt` is not a table name you can query in a separate statement afterward.
- The inner query determines **which columns and rows the outer query sees**. Columns omitted from the inner `SELECT` list cannot be referenced directly from `dt` outside.
- A derived table can appear after `FROM` or serve as a data source in a `JOIN` with another table.

This is a form of *subquery*, but **not every subquery is a derived table**. A subquery in `WHERE EXISTS (...)` typically checks existence; a scalar subquery in `SELECT` returns a single value; a derived table sits in a **data-source position**.

## 2. Basic Syntax: Selecting from Another SELECT

Common pattern:

~~~sql
SELECT dt.col_a, dt.col_b
FROM (
    SELECT
        b.src_col AS col_a,
        b.other_col AS col_b
    FROM base_table AS b
    WHERE inner_condition
) AS dt
WHERE outer_condition
ORDER BY dt.col_a;
~~~

Each component has a distinct role:

| Component | Role |
|---|---|
| Inner `SELECT ... FROM base_table` | Produces the rows and columns of the derived table |
| Parentheses `(...)` | Delimit the subquery in a data-source position |
| `AS dt` | Assigns an alias to reference the result |
| `dt.col_a` | Accesses a column exposed by the inner query |
| Inner `WHERE` | Filters input rows before the next step |
| Outer `WHERE` | Filters rows supplied by the derived table |
| Outer `JOIN` | Combines processed results with another table |
| Outermost `ORDER BY` | Determines the order of the final output |

In basic examples, qualifying names with an alias like `dt.col_a` identifies which source a column belongs to. When a derived table appears alongside other tables, aliases become essential to avoid ambiguous column names.

### 2.1. Why Are Two Levels of SELECT Needed?

Suppose you want to compute `thanh_tien = so_luong * don_gia` and filter rows where `thanh_tien` is 100,000 or more. In standard SQL, a column alias just defined in `SELECT` usually **cannot be referenced directly in the same-level `WHERE`**:

~~~sql
-- Invalid in PostgreSQL syntax:
SELECT
    so_luong * don_gia AS thanh_tien
FROM chi_tiet_don_hang
WHERE thanh_tien >= 100000;
~~~

One option is repeating the expression:

~~~sql
SELECT so_luong * don_gia AS thanh_tien
FROM chi_tiet_don_hang
WHERE so_luong * don_gia >= 100000;
~~~

When an expression is long and referenced multiple times, a derived table lets you name it once:

~~~sql
SELECT dt.thanh_tien
FROM (
    SELECT so_luong * don_gia AS thanh_tien
    FROM chi_tiet_don_hang
) AS dt
WHERE dt.thanh_tien >= 100000;
~~~

The two examples above are **syntax patterns**; subsequent sections provide a dedicated dataset with its own table names so you can run everything end to end. Using a derived table clarifies processing boundaries and column scope. The database can still optimize evaluation without materializing an entire intermediate table.

## 3. Preparing Practice Data

We will use a simple retail schema consisting of customers, orders, products, and order line items.

Run the entire SQL block below on a **test PostgreSQL** instance within **the same connection session**. Table names begin with `dt_` to distinguish them from other domain tables. Because they are declared `TEMP`, they normally exist only for the current session; if your SQL client opens a new connection per tab, you may not see the tables just created.

~~~sql
CREATE TEMP TABLE dt_khach_hang (
    id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    khu_vuc VARCHAR(20) NOT NULL
);

CREATE TEMP TABLE dt_don_hang (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL
        REFERENCES dt_khach_hang(id),
    ngay_dat DATE NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE TEMP TABLE dt_san_pham (
    id INTEGER PRIMARY KEY,
    ten VARCHAR(100) NOT NULL
);

CREATE TEMP TABLE dt_chi_tiet_don (
    don_hang_id INTEGER NOT NULL REFERENCES dt_don_hang(id),
    san_pham_id INTEGER NOT NULL REFERENCES dt_san_pham(id),
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0),
    PRIMARY KEY (don_hang_id, san_pham_id)
);

INSERT INTO dt_khach_hang (id, ho_ten, khu_vuc) VALUES
    (1, 'An',   'Bắc'),
    (2, 'Bình', 'Nam'),
    (3, 'Chi',  'Bắc'),
    (4, 'Dũng', 'Trung');

INSERT INTO dt_don_hang
    (id, khach_hang_id, ngay_dat, trang_thai)
VALUES
    (101, 1, DATE '2026-06-01', 'PAID'),
    (102, 1, DATE '2026-06-03', 'NEW'),
    (103, 2, DATE '2026-06-04', 'PAID'),
    (104, 2, DATE '2026-06-05', 'CANCELLED'),
    (105, 4, DATE '2026-06-06', 'PAID');

INSERT INTO dt_san_pham (id, ten) VALUES
    (10, 'Sách SQL'),
    (20, 'Sổ tay'),
    (30, 'Bút');

INSERT INTO dt_chi_tiet_don
    (don_hang_id, san_pham_id, so_luong, don_gia)
VALUES
    (101, 10, 2, 120000),
    (101, 20, 1,  30000),
    (102, 20, 3,  30000),
    (103, 10, 1, 120000),
    (103, 30, 2,  15000);
~~~

### 3.1. Relationships Between Tables

~~~mermaid
erDiagram
    DT_KHACH_HANG ||--o{ DT_DON_HANG : places
    DT_DON_HANG ||--o{ DT_CHI_TIET_DON : contains
    DT_SAN_PHAM ||--o{ DT_CHI_TIET_DON : appears_in
~~~

A customer can place many orders; each order can have many product line items. The detail table stores `so_luong` and `don_gia` at the time of recording to compute line totals.

### 3.2. Reference Order Totals

If we compute each order's total from its line items:

| Order ID | Customer | Status | Line Items | Total |
|---:|---|---|---|---:|
| 101 | An | PAID | 2 × 120,000 + 1 × 30,000 | 270,000 |
| 102 | An | NEW | 3 × 30,000 | 90,000 |
| 103 | Bình | PAID | 1 × 120,000 + 2 × 15,000 | 150,000 |
| 104 | Bình | CANCELLED | No line items yet | 0 |
| 105 | Dũng | PAID | No line items yet | 0 |

Customer **Chi has no orders yet**. Orders 104 and 105 exist without any line items yet. These cases highlight the difference between `INNER JOIN`, `LEFT JOIN`, and `NULL` handling.

## 4. First Example: Creating a Derived Table from Computed Columns

Requirement: **List product line items whose line total is 100,000 or more**.

### 4.1. Subquery Generating the Data

~~~sql
SELECT
    ct.don_hang_id,
    ct.san_pham_id,
    ct.so_luong,
    ct.don_gia,
    ct.so_luong * ct.don_gia AS thanh_tien
FROM dt_chi_tiet_don AS ct;
~~~

This query produces 5 rows, with `thanh_tien` computed from two source columns.

### 4.2. Placing the Query Inside FROM

~~~sql
SELECT
    dong.don_hang_id,
    dong.san_pham_id,
    dong.thanh_tien
FROM (
    SELECT
        ct.don_hang_id,
        ct.san_pham_id,
        ct.so_luong * ct.don_gia AS thanh_tien
    FROM dt_chi_tiet_don AS ct
) AS dong
WHERE dong.thanh_tien >= 100000
ORDER BY dong.don_hang_id, dong.san_pham_id;
~~~

Result:

| don_hang_id | san_pham_id | thanh_tien |
|---:|---:|---:|
| 101 | 10 | 240000 |
| 103 | 10 | 120000 |

Read it in two logical steps:

1. `dong` is a derived table with three columns: `don_hang_id`, `san_pham_id`, and `thanh_tien`.
2. The outer `SELECT` filters rows with `dong.thanh_tien >= 100000` and sorts them.

**Column scope:** if the inner query does not expose `ct.so_luong`, the outer query cannot write `dong.so_luong`. To use quantity outside, include that column in the inner `SELECT`.

### 4.3. Joining Products with a Derived Table

If you also need the product name:

~~~sql
SELECT
    dong.don_hang_id,
    sp.ten AS ten_san_pham,
    dong.thanh_tien
FROM (
    SELECT
        don_hang_id,
        san_pham_id,
        so_luong * don_gia AS thanh_tien
    FROM dt_chi_tiet_don
) AS dong
JOIN dt_san_pham AS sp
    ON sp.id = dong.san_pham_id
WHERE dong.thanh_tien >= 100000
ORDER BY dong.don_hang_id;
~~~

The result is two rows of `Sách SQL`, belonging to orders 101 and 103 respectively. This is a direct example of **combining an inner query with an outer JOIN**.

## 5. Aggregating Inside a Derived Table, Then Filtering Results

Requirement: **Find orders with a total amount of 100,000 or more**. Each order's total is only known after aggregating its line items.

### 5.1. Aggregating by Order

~~~sql
SELECT
    ct.don_hang_id,
    SUM(ct.so_luong * ct.don_gia) AS tong_tien
FROM dt_chi_tiet_don AS ct
GROUP BY ct.don_hang_id
ORDER BY ct.don_hang_id;
~~~

The result has three rows:

| don_hang_id | tong_tien |
|---:|---:|
| 101 | 270000 |
| 102 | 90000 |
| 103 | 150000 |

Orders 104 and 105 do not appear because the detail table has no matching rows.

### 5.2. Filtering Totals in the Outer Query

~~~sql
SELECT
    tong.don_hang_id,
    tong.tong_tien
FROM (
    SELECT
        ct.don_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_tien
    FROM dt_chi_tiet_don AS ct
    GROUP BY ct.don_hang_id
) AS tong
WHERE tong.tong_tien >= 100000
ORDER BY tong.tong_tien DESC, tong.don_hang_id;
~~~

Result:

| don_hang_id | tong_tien |
|---:|---:|
| 101 | 270000 |
| 103 | 150000 |

The inner query produces **one row per order that has line items**, and the outer query selects groups with a sufficiently large total.

### 5.3. Can HAVING Be Used Instead?

Yes. When you only need a simple aggregate filter, need no additional JOINs, and do not reuse the total column in complex outer logic, `HAVING` is more concise:

~~~sql
SELECT
    ct.don_hang_id,
    SUM(ct.so_luong * ct.don_gia) AS tong_tien
FROM dt_chi_tiet_don AS ct
GROUP BY ct.don_hang_id
HAVING SUM(ct.so_luong * ct.don_gia) >= 100000
ORDER BY tong_tien DESC, ct.don_hang_id;
~~~

Both queries return the same data here. Derived tables shine when you want to **turn an aggregated result into a data source for further JOINs or processing**. Not every condition on `SUM` requires a derived table.

### 5.4. How Do Inner WHERE, GROUP BY, HAVING, and Outer WHERE Differ?

| Condition Location | Logical Timing | Example |
|---|---|---|
| `WHERE` inside subquery | Filters source rows before aggregation | Keep only PAID orders |
| `GROUP BY` inside subquery | Forms groups from remaining rows | One group per `don_hang_id` |
| `HAVING` inside subquery | Filters aggregated groups | Groups with `SUM(...) >= 100000` |
| `WHERE` of outer query | Filters rows supplied by the derived table | `WHERE tong.tong_tien >= 100000` |

At execution time, the optimizer may move or combine operations as long as results are preserved. The table above describes SQL's **logical semantics**, not a promise that the server physically executes steps in that exact sequence.

## 6. Preserving Orders Without Line Items

If every order must still have **one total row**, including orders with no products yet, put orders on the left side of a `LEFT JOIN`:

~~~sql
SELECT
    dh.id AS ma_don,
    COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_tien
FROM dt_don_hang AS dh
LEFT JOIN dt_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
GROUP BY dh.id
ORDER BY dh.id;
~~~

Result:

| ma_don | tong_tien |
|---:|---:|
| 101 | 270000 |
| 102 | 90000 |
| 103 | 150000 |
| 104 | 0 |
| 105 | 0 |

For orders 104 and 105, the detail side of the LEFT JOIN is NULL; multiplying NULL detail columns also yields NULL. `SUM` ignores NULL values and returns NULL for a group with no valid numeric inputs; `COALESCE(..., 0)` replaces that result with 0.

### 6.1. Wrapping This Result as a Derived Table

~~~sql
SELECT
    tong.ma_don,
    tong.tong_tien
FROM (
    SELECT
        dh.id AS ma_don,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_tien
    FROM dt_don_hang AS dh
    LEFT JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY dh.id
) AS tong
WHERE tong.tong_tien = 0
ORDER BY tong.ma_don;
~~~

The result is orders **104** and **105**. These are the orders whose total line-item value is 0 in the sample data; this condition does not by itself imply the order's business status.

### 6.2. NULL and 0 Are Different

Without `COALESCE`, an order with no line items has `SUM(...) = NULL`. Then `WHERE tong_tien = 0` will not select those rows because `NULL = 0` evaluates to UNKNOWN.

Decide the intended semantics clearly:

- Want missing totals displayed as 0: use `COALESCE(SUM(...), 0)`.
- Want to distinguish **no line items yet** from a genuine sum of 0: preserve NULL or add a count column `COUNT(ct.san_pham_id)`.

Example:

~~~sql
SELECT
    dh.id,
    COUNT(ct.san_pham_id) AS so_dong_chi_tiet,
    SUM(ct.so_luong * ct.don_gia) AS tong_tien_nullable
FROM dt_don_hang AS dh
LEFT JOIN dt_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
GROUP BY dh.id
ORDER BY dh.id;
~~~

For orders 104 and 105, `so_dong_chi_tiet = 0`, while `tong_tien_nullable = NULL`. These two pieces of information complement each other.

## 7. Joining a Derived Table with the Customers Table

One of the most common patterns is **aggregate first, join to the dimension/entity table afterward**.

Requirement: **Display all customers along with their total amount from PAID orders that have line items**. Customers with zero paid amount must still appear with 0.

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(dt.tong_da_thanh_toan, 0) AS tong_da_thanh_toan
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_da_thanh_toan
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.khach_hang_id
) AS dt
    ON dt.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

Result:

| id | ho_ten | tong_da_thanh_toan |
|---:|---|---:|
| 1 | An | 270000 |
| 2 | Bình | 150000 |
| 3 | Chi | 0 |
| 4 | Dũng | 0 |

Steps:

1. **Inner:** select only `PAID` orders, JOIN with line items, and sum by `khach_hang_id`. The derived table returns two rows: An 270,000 and Bình 150,000.
2. **Outer:** start from **all customers**. `LEFT JOIN` attaches totals where matching rows exist.
3. **Presentation:** `COALESCE` turns NULL for unmatched customers into 0.

Dũng has a PAID order (105), but that order has no line items yet; the inner `JOIN` produces no revenue row for Dũng. The outer query still retains Dũng and displays 0.

**Key insight:** the derived table here has at most **one row per customer**, thanks to `GROUP BY dh.khach_hang_id`. Consequently, joining it to the customers table does not multiply customer rows.

### 7.1. Why Not Use INNER JOIN Outside?

If the outer `LEFT JOIN` were changed to `JOIN`, only An and Bình would remain because Chi and Dũng have no matching rows in the derived table. To keep entities with no related activity, choose the right left-hand table and JOIN type.

### 7.2. What Does Placing the Status Filter Inside Achieve?

Inside the derived table:

~~~sql
WHERE dh.trang_thai = 'PAID'
~~~

ensures only PAID orders enter the sum. An's order 102 is NEW with 90,000 in line items, so it is **excluded from the paid total**. Cancelled order 104 is likewise excluded.

Removing the status filter would give An a total of 360,000 across all line items instead of 270,000 for PAID orders.

### 7.3. Filtering Customers by Paid Total

Requirement: return only customers whose PAID total is at least 200,000:

~~~sql
SELECT
    kh.ho_ten,
    COALESCE(dt.tong_da_thanh_toan, 0) AS tong_da_thanh_toan
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_da_thanh_toan
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.khach_hang_id
) AS dt
    ON dt.khach_hang_id = kh.id
WHERE COALESCE(dt.tong_da_thanh_toan, 0) >= 200000
ORDER BY kh.id;
~~~

The result has only **An — 270,000**. When filtering in the outer query, remember this condition applies to the **aggregated value**, not individual line items.

## 8. Computing Per-Order Totals First, Then Joining Multiple Tables

Requirement: **View a list of orders with customer name, status, and total amount per order**, including orders without line items.

Instead of joining all detail rows directly in the outer query, aggregate them to **one row per order** first:

~~~sql
SELECT
    dh.id AS ma_don,
    kh.ho_ten,
    dh.trang_thai,
    COALESCE(tong.tong_tien, 0) AS tong_tien
FROM dt_don_hang AS dh
JOIN dt_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
LEFT JOIN (
    SELECT
        don_hang_id,
        SUM(so_luong * don_gia) AS tong_tien
    FROM dt_chi_tiet_don
    GROUP BY don_hang_id
) AS tong
    ON tong.don_hang_id = dh.id
ORDER BY dh.id;
~~~

Result:

| ma_don | ho_ten | trang_thai | tong_tien |
|---:|---|---|---:|
| 101 | An | PAID | 270000 |
| 102 | An | NEW | 90000 |
| 103 | Bình | PAID | 150000 |
| 104 | Bình | CANCELLED | 0 |
| 105 | Dũng | PAID | 0 |

The derived table returns strictly **one row per `don_hang_id`**; the outer query attaches customer details and order status. This separation makes the final output's grain unmistakable: **one row per order**.

### 8.1. Why Must You Define "What Does One Row Represent"?

Joining `dt_don_hang` directly to `dt_chi_tiet_don` produces **two rows** for order 101 because it has two products. That is right if the goal is **one row per product line in an order**, but wrong if the goal is **one row per order**.

The derived table with `GROUP BY don_hang_id` shifts the grain from "product line" to "order", letting you join it to `dt_don_hang` without duplicating order IDs.

## 9. Joining Multiple Derived Tables to Prevent Row Multiplication

A customer has many orders, and each order has many line items. Joining across a 1:N chain causes an order to repeat multiple times. Counting directly:

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COUNT(dh.id) AS so_dong_sau_join
FROM dt_khach_hang AS kh
LEFT JOIN dt_don_hang AS dh
    ON dh.khach_hang_id = kh.id
LEFT JOIN dt_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

An's count becomes **3**, because order 101 has 2 line items and order 102 has 1 line item. Yet An's actual **order** count is **2**. `COUNT(dh.id)` is counting order IDs duplicated by the JOIN.

When you only need to count orders, `COUNT(DISTINCT dh.id)` works. However, when a query joins **multiple independent 1:N branches**, direct JOINs also inflate sums. Derived tables let you compute **each metric at its proper grain first**.

### 9.1. Computing Order Count and PAID Revenue in Two Derived Tables

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COALESCE(so_don.so_don_hang, 0) AS so_don_hang,
    COALESCE(doanh_thu.tong_paid, 0) AS tong_paid
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don_hang
    FROM dt_don_hang
    GROUP BY khach_hang_id
) AS so_don
    ON so_don.khach_hang_id = kh.id
LEFT JOIN (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_paid
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.khach_hang_id
) AS doanh_thu
    ON doanh_thu.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

Result:

| id | ho_ten | so_don_hang | tong_paid |
|---:|---|---:|---:|
| 1 | An | 2 | 270000 |
| 2 | Bình | 2 | 150000 |
| 3 | Chi | 0 | 0 |
| 4 | Dũng | 1 | 0 |

The derived table `so_don` has one row per customer with orders; `doanh_thu` has one row per customer with PAID line-item revenue. Because both are grouped by `khach_hang_id`, joining both sources never multiplies customer rows.

### 9.2. The One-Row-Per-Join-Key Rule

A very helpful mental check:

> Before joining a derived table to the customers table on `khach_hang_id`, ask: "Does this derived table have **at most one row per khach_hang_id**?"

If yes, the JOIN will not duplicate customer rows from that source. If no, multiple output rows are either expected behavior or a query-design bug, depending on the goal.

**Do not slap on `DISTINCT` whenever rows repeat.** `DISTINCT` can mask the root cause of a bad JOIN and discard legitimately distinct business rows. Clarify output grain first.

## 10. Filter Before or After the Derived Table?

Placing conditions in the inner vs. outer query can produce different meanings.

### 10.1. Filtering Rows Before Aggregation

Requirement: **Total amount of PAID orders only, per customer**.

~~~sql
SELECT
    dt.khach_hang_id,
    dt.tong_paid
FROM (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_paid
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.khach_hang_id
) AS dt
ORDER BY dt.khach_hang_id;
~~~

`trang_thai = 'PAID'` filters **input orders** before summing.

### 10.2. Filtering After Aggregation

Requirement: **Customers whose total across all orders is at least 300,000**:

~~~sql
SELECT
    dt.khach_hang_id,
    dt.tong_tat_ca
FROM (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_tat_ca
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY dh.khach_hang_id
) AS dt
WHERE dt.tong_tat_ca >= 300000;
~~~

Result: customer An has **360,000**, combining PAID order 101 and NEW order 102. The outer filter does not exclude NEW orders before summing.

### 10.3. Do Not Confuse Row Conditions with Group Conditions

Wrong for "orders with a total of 100,000 or more":

~~~sql
-- Keeps only line ITEMS >= 100000 before SUM.
SELECT
    don_hang_id,
    SUM(so_luong * don_gia) AS tong_tien
FROM dt_chi_tiet_don
WHERE so_luong * don_gia >= 100000
GROUP BY don_hang_id;
~~~

With the sample data, order 101's total in this result becomes **240,000** because the 30,000 Sổ tay line was dropped before aggregation—whereas order 101's true total is **270,000**.

If the intent is "sum the whole order first, then check the threshold", use `HAVING SUM(...) >= 100000` or aggregate in a derived table and apply `WHERE` outside.

## 11. LEFT JOINing a Derived Table and Filter Placement

Derived tables are often LEFT JOINed to retain entities lacking related records. However, placing a filter in the outer `WHERE` can discard rows that LEFT JOIN was meant to keep.

### 11.1. Conditions in ON Preserve Left-Side Customers

Suppose you want to display PAID totals **only when the total exceeds 200,000**, while still keeping all customers:

~~~sql
SELECT
    kh.ho_ten,
    t.tong_paid
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_paid
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.khach_hang_id
) AS t
    ON t.khach_hang_id = kh.id
   AND t.tong_paid > 200000
ORDER BY kh.id;
~~~

Result: An shows 270,000; Bình, Chi, and Dũng remain in the output with `tong_paid` as NULL. The condition in `ON` controls **which derived-table row matches**, without dropping left-hand rows.

### 11.2. Putting the Condition in WHERE Filters Customers Too

~~~sql
SELECT kh.ho_ten, t.tong_paid
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_paid
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.khach_hang_id
) AS t
    ON t.khach_hang_id = kh.id
WHERE t.tong_paid > 200000;
~~~

Only **An** remains. For customers without a matching row, `t.tong_paid` is NULL, so `NULL > 200000` is not TRUE and those rows are dropped.

Either query can be right depending on the question: **keep all customers** vs. **keep only customers meeting the threshold**.

## 12. Derived Tables with DISTINCT and UNION

Not every derived table needs `GROUP BY`. It can wrap a deduplicated set or combine multiple datasets.

### 12.1. DISTINCT to Build a Set of Distinct Values

~~~sql
SELECT khu.khu_vuc
FROM (
    SELECT DISTINCT khu_vuc
    FROM dt_khach_hang
) AS khu
ORDER BY khu.khu_vuc;
~~~

The result has regions **Bắc**, **Nam**, and **Trung** (ordered according to the active collation). The derived table has one column `khu_vuc` and one row per distinct value.

In this simple case, `SELECT DISTINCT khu_vuc FROM dt_khach_hang ORDER BY khu_vuc` suffices. A derived table becomes useful when the distinct set needs to be **JOINed**, counted, or further processed in the outer query.

### 12.2. UNION ALL Inside a Derived Table

Suppose you want a combined activity stream of new and paid orders, then count rows by type:

~~~sql
SELECT
    hoat_dong.loai,
    COUNT(*) AS so_don
FROM (
    SELECT id, 'NEW' AS loai
    FROM dt_don_hang
    WHERE trang_thai = 'NEW'

    UNION ALL

    SELECT id, 'PAID' AS loai
    FROM dt_don_hang
    WHERE trang_thai = 'PAID'
) AS hoat_dong
GROUP BY hoat_dong.loai
ORDER BY hoat_dong.loai;
~~~

Result:

| loai | so_don |
|---|---:|
| NEW | 1 |
| PAID | 3 |

`UNION ALL` appends row sets, **keeping duplicates if any**; `UNION` deduplicates across all selected columns. Column counts and corresponding data types across branches must be compatible. In real systems, this derived-table pattern is handy for merging multiple identically shaped event sources before summarizing them together.

## 13. Using Derived Tables to Get Top N

A common pattern computes values first, then sorts and limits results afterward.

Requirement: **Top two orders by highest total**, including orders without line items.

~~~sql
SELECT
    tong.ma_don,
    tong.tong_tien
FROM (
    SELECT
        dh.id AS ma_don,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_tien
    FROM dt_don_hang AS dh
    LEFT JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY dh.id
) AS tong
ORDER BY tong.tong_tien DESC, tong.ma_don
LIMIT 2;
~~~

Result:

| ma_don | tong_tien |
|---:|---:|
| 101 | 270000 |
| 103 | 150000 |

Aggregation happens inside the derived table, while the outer `ORDER BY ... LIMIT` picks the final two rows. `tong.ma_don` is added as a secondary sort key for deterministic ordering on ties.

### 13.1. An Inner LIMIT Changes the Input Data

These two patterns have **different meanings**:

~~~sql
-- Pattern A: aggregate all orders first, then pick Top 2.
SELECT *
FROM (
    SELECT don_hang_id, SUM(so_luong * don_gia) AS tong_tien
    FROM dt_chi_tiet_don
    GROUP BY don_hang_id
) AS t
ORDER BY tong_tien DESC, don_hang_id
LIMIT 2;
~~~

~~~sql
-- Pattern B: pick the top 2 LINE ITEMS first, then aggregate.
SELECT
    t.don_hang_id,
    SUM(t.so_luong * t.don_gia) AS tong_tien
FROM (
    SELECT don_hang_id, so_luong, don_gia
    FROM dt_chi_tiet_don
    ORDER BY so_luong * don_gia DESC, don_hang_id
    LIMIT 2
) AS t
GROUP BY t.don_hang_id;
~~~

Pattern A returns the Top 2 **orders by total amount**. Pattern B only sums **the two highest-value line items**, potentially dropping other lines of the same order. Always know which set `LIMIT` restricts: raw line items or aggregated orders.

### 13.2. An Inner ORDER BY Does Not Guarantee Outer Order

If the subquery has `ORDER BY` but the outer query does not, **never assume the final output keeps that order**. Final SQL result order is guaranteed only by an appropriate `ORDER BY` on the outermost query.

An inner `ORDER BY` is meaningful when paired with `LIMIT`/`FETCH` to control **which rows enter** the derived table. Yet if you want the **final output sorted**, you still need an outer `ORDER BY`.

Some DBMSs, such as SQL Server, even disallow `ORDER BY` inside a derived table unless paired with `TOP`, `OFFSET`, or another supported construct.

## 14. Multi-Level Derived Tables

You can nest one derived table inside another, for example:

1. Compute each order's total.
2. Compute the average order total per customer.
3. Filter customers whose average is 150,000 or higher.

~~~sql
SELECT
    trung_binh.khach_hang_id,
    trung_binh.avg_tong_don
FROM (
    SELECT
        don.khach_hang_id,
        AVG(don.tong_tien) AS avg_tong_don
    FROM (
        SELECT
            dh.id AS ma_don,
            dh.khach_hang_id,
            COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_tien
        FROM dt_don_hang AS dh
        LEFT JOIN dt_chi_tiet_don AS ct
            ON ct.don_hang_id = dh.id
        GROUP BY dh.id, dh.khach_hang_id
    ) AS don
    GROUP BY don.khach_hang_id
) AS trung_binh
WHERE trung_binh.avg_tong_don >= 150000
ORDER BY trung_binh.khach_hang_id;
~~~

On the sample data:

| khach_hang_id | avg_tong_don |
|---:|---:|
| 1 | 180000 |

An has two orders totaling 270,000 and 90,000, averaging 180,000. Bình has 150,000 and 0, averaging 75,000; Dũng has one order of 0. Chi has no orders and does not appear in the order-based aggregation.

**Note on the denominator:** the query above averages across **every order**, including cancelled orders and orders without line items counted as 0. If you want the average across PAID orders with line items, both the filter and denominator definition must change explicitly. Never compute an arbitrary average and label it "average order value" without defining which orders are included.

Deep nesting can express steps clearly, yet makes SQL harder to read when stacked too deep. When queries have multiple stages, `WITH` (CTEs) often makes the flow easier to follow.

## 15. How Do Derived Tables, CTEs, VIEWs, and TEMP TABLEs Differ?

These mechanisms all represent or reuse query results, but differ in scope and lifecycle.

| Mechanism | Syntax | Scope | Stores Separate Data? |
|---|---|---|---|
| **Derived table** | `FROM (SELECT ...) AS dt` | Current statement | No separate storage required; optimizer decides execution |
| **CTE (Common Table Expression)** | `WITH dt AS (SELECT ...)` | Current statement, referenceable multiple times depending on DBMS/syntax | Usually logical; may be inlined or materialized |
| **VIEW** | `CREATE VIEW ... AS SELECT ...` | Named database object usable across statements | Standard views store no copy of result data |
| **Temporary table** | `CREATE TEMP TABLE ...` | Session/transaction depending on DBMS | Real temp table object; data is written and stored temporarily |
| **Physical table** | `CREATE TABLE ...` | Persistent until dropped via DB management | Persists table data |

### 15.1. Writing the Same Logic with a CTE

Derived-table query:

~~~sql
SELECT tong.don_hang_id, tong.tong_tien
FROM (
    SELECT
        don_hang_id,
        SUM(so_luong * don_gia) AS tong_tien
    FROM dt_chi_tiet_don
    GROUP BY don_hang_id
) AS tong
WHERE tong.tong_tien > 100000;
~~~

Can be written as a CTE:

~~~sql
WITH tong AS (
    SELECT
        don_hang_id,
        SUM(so_luong * don_gia) AS tong_tien
    FROM dt_chi_tiet_don
    GROUP BY don_hang_id
)
SELECT tong.don_hang_id, tong.tong_tien
FROM tong
WHERE tong.tong_tien > 100000;
~~~

Both return orders **101 and 103** on the sample data. A derived table is handy when a sub-step is used only once inside `FROM/JOIN`. CTEs help split multi-step logic into clearly named sections, especially when steps are reused or chained multiple times.

Never assume a CTE always runs faster or that a derived table is always evaluated upfront. Depending on DBMS version and query shape, the optimizer may inline or materialize a CTE; modern PostgreSQL even provides `MATERIALIZED`/`NOT MATERIALIZED` hints where appropriate.

### 15.2. When Should You Create a VIEW?

If many queries share "order total by order", a view lets you reuse the definition:

~~~sql
-- Example for environments with permanent domain tables.
CREATE VIEW v_tong_tien_don_demo AS
SELECT
    don_hang_id,
    SUM(so_luong * don_gia) AS tong_tien
FROM dt_chi_tiet_don
GROUP BY don_hang_id;
~~~

**Do not run this permanent view creation directly in PostgreSQL against a TEMP `dt_chi_tiet_don` table**: a permanent view cannot safely depend on a session-scoped temporary object; to demonstrate on TEMP tables, create a `TEMP VIEW` or use permanent domain tables.

A VIEW is a database object requiring privilege, definition-version, and dependency management. When you only need an intermediate result within one statement, a derived table or CTE is simpler.

### 15.3. When Do You Need a TEMP TABLE?

A temporary table is useful when you must persist an intermediate set to manipulate across **multiple SQL statements**, add indexes to it, or run multi-step procedural logic within a session. A derived table does not retain results after the SQL statement completes. Still, temp tables incur object-creation, write, and session-management overhead; avoid using them merely to replace a simple derived table.

## 16. Alias Scope and Common Syntax Errors

### 16.1. Forgetting the Derived Table Alias

~~~sql
-- Not portable across many DBMSs:
SELECT *
FROM (
    SELECT id, ho_ten
    FROM dt_khach_hang
);
~~~

Many DBMSs require every derived table to have an alias. PostgreSQL 16+ allows omitting the alias in certain cases, but MySQL and many other systems still require it; for clarity and portability, always provide one:

~~~sql
SELECT dt.id, dt.ho_ten
FROM (
    SELECT id, ho_ten
    FROM dt_khach_hang
) AS dt;
~~~

### 16.2. Referencing a Column Not Selected Inside

~~~sql
-- Wrong: dt.khu_vuc does not exist in the inner output.
SELECT dt.id, dt.khu_vuc
FROM (
    SELECT id, ho_ten
    FROM dt_khach_hang
) AS dt;
~~~

Fix by adding `khu_vuc` to the inner column list:

~~~sql
SELECT dt.id, dt.khu_vuc
FROM (
    SELECT id, ho_ten, khu_vuc
    FROM dt_khach_hang
) AS dt;
~~~

A derived table **exposes only the columns it defines**. The outer query cannot "peek through" to grab omitted base-table columns.

### 16.3. Duplicate or Missing Names for Computed Columns

~~~sql
SELECT dt.thanh_tien
FROM (
    SELECT so_luong * don_gia AS thanh_tien
    FROM dt_chi_tiet_don
) AS dt;
~~~

Use `AS thanh_tien` so the computed column has a clear name. If multiple inner columns share the same name, the outer query may encounter ambiguous references or be rejected by the DBMS; assign unique aliases to every column you need.

### 16.4. Missing Parentheses Around the Inner SELECT

~~~sql
-- Syntax error: missing parentheses around subquery in FROM.
SELECT *
FROM SELECT id FROM dt_khach_hang;
~~~

Requires:

~~~sql
SELECT *
FROM (
    SELECT id
    FROM dt_khach_hang
) AS dt;
~~~

Parentheses mark the data source as a SELECT result rather than an existing table name.

### 16.5. Confusing Inner and Outer Aliases

~~~sql
SELECT dt.id
FROM (
    SELECT kh.id
    FROM dt_khach_hang AS kh
) AS dt;
~~~

The alias `kh` exists only inside the inner query. The outer query uses `dt`. Likewise, if the inner query writes `kh.id AS ma_khach`, the outer query must use `dt.ma_khach` instead of `dt.id`.

### 16.6. Derived Tables Do Not Inherit Constraints

A `SELECT` result is tabular, yet it is not a new table carrying copied `PRIMARY KEY`, `FOREIGN KEY`, or `UNIQUE` constraints. Rows can repeat depending on JOINs, WHERE filters, or UNION ALL.

When you need **one row per key**, enforce it through conditions, `GROUP BY`, `DISTINCT`, or appropriate filters, and verify the result semantics.

## 17. Can a Derived Table Reference Outer Tables?

An ordinary derived table in `FROM` **cannot arbitrarily reference aliases of preceding tables** in the outer query.

For example, attempting to fetch each customer's latest order:

~~~sql
-- Invalid as a plain derived table in PostgreSQL:
SELECT kh.ho_ten, don_moi.id
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT id
    FROM dt_don_hang
    WHERE khach_hang_id = kh.id
    ORDER BY ngay_dat DESC
    LIMIT 1
) AS don_moi ON TRUE;
~~~

The alias `kh` belongs to the outer query. PostgreSQL supports the **`LATERAL`** keyword so a `FROM/JOIN` subquery can reference columns from preceding sources:

~~~sql
SELECT
    kh.ho_ten,
    don_moi.id AS ma_don_moi_nhat
FROM dt_khach_hang AS kh
LEFT JOIN LATERAL (
    SELECT dh.id
    FROM dt_don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
    ORDER BY dh.ngay_dat DESC, dh.id DESC
    LIMIT 1
) AS don_moi ON TRUE
ORDER BY kh.id;
~~~

Result:

| ho_ten | ma_don_moi_nhat |
|---|---:|
| An | 102 |
| Bình | 104 |
| Chi | NULL |
| Dũng | 105 |

Here each customer acts as an implicit parameter to the `LATERAL` subquery, and `LIMIT 1` picks the single newest order; customer Chi is preserved via `LEFT JOIN`.

This is an extended technique; for mastering **basic queries**, focus first on standalone derived tables, JOINs, and GROUP BY. SQL Server provides a similar mechanism via `CROSS APPLY` and `OUTER APPLY`; PostgreSQL syntax does not translate verbatim.

## 18. Performance and How the Optimizer Handles Derived Tables

A multi-step diagram is **how SQL authors express intent**. The server is not forced to create a physical intermediate table for every pair of parentheses.

Modern DBMSs can:

- Merge simple derived tables into the outer query (view merging / subquery flattening).
- Push selective filter predicates closer to base tables when results remain unchanged.
- Pick suitable indexes, scans, sorts, hash aggregates, or JOIN algorithms.
- Materialize intermediate results when required by `LIMIT`, aggregation, cost estimates, or other conditions.

Thus, **derived tables are neither inherently faster nor slower** than flat queries or CTEs.

### 18.1. Place Selective Filters at the Right Semantic Level

For instance, if totaling only `PAID` orders, placing:

~~~sql
WHERE dh.trang_thai = 'PAID'
~~~

inside the derived table shrinks the rows entering the JOIN and aggregation while matching requirements. However, never push a filter on a **GROUP BY total** down into a per-line filter, because doing so alters the result.

### 18.2. Index Base Tables

You cannot create an index directly on an ephemeral derived-table alias in `FROM`. Indexes serving queries are created on base tables or persistent/session storage objects (real temp tables or materialized views depending on the DBMS).

In our example model, real-world indexes might be considered on:

- `dt_don_hang.khach_hang_id` for joining or looking up orders by customer.
- `dt_chi_tiet_don.don_hang_id` for aggregating line items per order.
- `dt_don_hang.trang_thai` when filtering large volumes by status, if sufficiently selective.

The sample dataset has only a few rows, so indexes are unnecessary for speed here. In PostgreSQL, the composite PK `(don_hang_id, san_pham_id)` already provides an index with `don_hang_id` as its leading column. Whether to add more indexes depends on scale, read/write workload, and execution plans.

### 18.3. Reading Execution Plans

On large datasets in PostgreSQL:

~~~sql
EXPLAIN
SELECT
    tong.don_hang_id,
    tong.tong_tien
FROM (
    SELECT
        don_hang_id,
        SUM(so_luong * don_gia) AS tong_tien
    FROM dt_chi_tiet_don
    GROUP BY don_hang_id
) AS tong
WHERE tong.tong_tien >= 100000;
~~~

`EXPLAIN` displays the estimated plan; `EXPLAIN ANALYZE` actually executes the query to measure runtime and rows, so use caution if underlying SQL modifies data. You may see Aggregate, Filter, and Scan nodes, though exact formatting depends on version and chosen plan. Never assume every derived table shows up labeled "temporary table" in the plan.

## 19. Syntax Differences Across DBMSs

Derived tables are widely supported, though minor syntax differences affect portability.

| DBMS | Derived Table Alias | Other Points to Note |
|---|---|---|
| **PostgreSQL** | Prefer `AS dt`; from v16, alias can be omitted in some cases | Supports `LIMIT`, `LATERAL`, `FILTER`, and rich aggregate syntax |
| **MySQL/MariaDB** | Derived tables must have an alias | `LIMIT` is standard; optimizer and correlated subquery behavior varies by version |
| **SQL Server** | Derived tables require an alias; `AS dt` is valid | Uses `TOP`/`OFFSET ... FETCH` instead of `LIMIT`; `APPLY` for correlated sources |
| **Oracle** | Uses Oracle table alias syntax, typically **without AS** before table aliases | Uses `FETCH FIRST ... ROWS ONLY` or version-appropriate row limiting |
| **SQLite** | Supports subqueries in `FROM` and aliases | Supports `LIMIT`; optimizer details and some advanced features differ from PostgreSQL |

A relatively standard-SQL aggregation pattern:

~~~sql
SELECT dt.don_hang_id, dt.tong_tien
FROM (
    SELECT
        don_hang_id,
        SUM(so_luong * don_gia) AS tong_tien
    FROM chi_tiet_don_hang
    GROUP BY don_hang_id
) dt
WHERE dt.tong_tien >= 100000;
~~~

`chi_tiet_don_hang` here is an illustrative table name without the `dt_` prefix; to run on the lesson dataset, change it to `dt_chi_tiet_don`. Omitting `AS` before the table alias is helpful for Oracle compatibility, while PostgreSQL/MySQL/SQL Server generally accept both with and without `AS`.

SQL Server may require different table names, data types, or syntax when adapting the full PostgreSQL setup script. **Do not assume the same SELECT runs verbatim on every DBMS** when other parts of a script use dialect-specific features.

## 20. Practice Exercises

Use `dt_khach_hang`, `dt_don_hang`, and `dt_chi_tiet_don` created in section 3. All solutions below read data without mutating sample tables.

### Exercise 1. List Every Customer and Order Count

Requirement: one row per customer; if they have no orders yet, show 0. Use a **derived table** to count by `khach_hang_id`.

**Solution:**

~~~sql
SELECT
    kh.ho_ten,
    COALESCE(dt.so_don, 0) AS so_don
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT
        khach_hang_id,
        COUNT(*) AS so_don
    FROM dt_don_hang
    GROUP BY khach_hang_id
) AS dt
    ON dt.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

| ho_ten | so_don |
|---|---:|
| An | 2 |
| Bình | 2 |
| Chi | 0 |
| Dũng | 1 |

**Explanation:** the derived table has at most one row per purchasing customer. LEFT JOIN preserves Chi, and COALESCE converts NULL to 0.

### Exercise 2. Find the Order with the Highest Total

Requirement: compute each order's total, then retrieve the order with the largest total.

**Solution:**

~~~sql
SELECT
    dt.don_hang_id,
    dt.tong_tien
FROM (
    SELECT
        don_hang_id,
        SUM(so_luong * don_gia) AS tong_tien
    FROM dt_chi_tiet_don
    GROUP BY don_hang_id
) AS dt
ORDER BY dt.tong_tien DESC, dt.don_hang_id
LIMIT 1;
~~~

Result: order **101 — 270,000**. If multiple orders tie, this returns only one by the tie-breaker; keeping all tied orders requires another approach like `RANK()` or matching the max via a separate query.

### Exercise 3. Count Customers with PAID Total Greater Than 100,000

Requirement: count **customers**, not orders or line items.

**Solution:**

~~~sql
SELECT COUNT(*) AS so_khach_hang
FROM (
    SELECT
        dh.khach_hang_id,
        SUM(ct.so_luong * ct.don_gia) AS tong_paid
    FROM dt_don_hang AS dh
    JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    WHERE dh.trang_thai = 'PAID'
    GROUP BY dh.khach_hang_id
) AS dt
WHERE dt.tong_paid > 100000;
~~~

Result: **2 customers**, An and Bình.

**Reason:** the derived table returns at most one row per customer with PAID line items; the outer COUNT counts customers exceeding the threshold. Filtering raw line items before GROUP BY would miscount products or orders.

### Exercise 4. Customers Without Any PAID Order

Requirement: find all customers who **have no PAID order**, regardless of whether they have NEW or CANCELLED orders.

**Solution:**

~~~sql
SELECT kh.id, kh.ho_ten
FROM dt_khach_hang AS kh
LEFT JOIN (
    SELECT DISTINCT khach_hang_id
    FROM dt_don_hang
    WHERE trang_thai = 'PAID'
) AS dt
    ON dt.khach_hang_id = kh.id
WHERE dt.khach_hang_id IS NULL
ORDER BY kh.id;
~~~

Result: **Chi**. In the sample data, An, Bình, and Dũng all have at least one PAID order; Dũng counts as **having a PAID order** even though order 105 has no line items yet.

**Note:** "has no PAID order" differs from "has no revenue from PAID orders". Always choose the source table matching the exact question.

### Exercise 5. Total Amount by Region

Requirement: sum the amount across **all line items**, grouped by customer region, returning one row per region. Regions without orders must show 0.

**Solution:**

~~~sql
SELECT
    kv.khu_vuc,
    COALESCE(SUM(kv.tong_khach), 0) AS tong_khu_vuc
FROM (
    SELECT
        kh.id AS khach_hang_id,
        kh.khu_vuc,
        COALESCE(SUM(ct.so_luong * ct.don_gia), 0) AS tong_khach
    FROM dt_khach_hang AS kh
    LEFT JOIN dt_don_hang AS dh
        ON dh.khach_hang_id = kh.id
    LEFT JOIN dt_chi_tiet_don AS ct
        ON ct.don_hang_id = dh.id
    GROUP BY kh.id, kh.khu_vuc
) AS kv
GROUP BY kv.khu_vuc
ORDER BY kv.khu_vuc;
~~~

Result by region:

| khu_vuc | tong_khu_vuc |
|---|---:|
| Bắc | 360000 |
| Nam | 150000 |
| Trung | 0 |

An in Bắc has orders totaling 270,000 and 90,000, while Chi is also in Bắc with no orders. Bình in Nam has 150,000 from line items, and Dũng in Trung has 0.

This query uses **two levels of aggregation**: from line items up to each customer, then from customers up to regions. It does not filter order status, so NEW orders are included; if PAID revenue is needed, add the status filter in the right place while keeping customers without PAID orders.

### Exercise 6. Predict Output When Joining at the Wrong Grain

Consider:

~~~sql
SELECT
    kh.ho_ten,
    COUNT(dh.id) AS so_dong_dem
FROM dt_khach_hang AS kh
JOIN dt_don_hang AS dh
    ON dh.khach_hang_id = kh.id
JOIN dt_chi_tiet_don AS ct
    ON ct.don_hang_id = dh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

Question: will An's `so_dong_dem` be 2 or 3? Will Chi and Dũng appear?

**Answer:** An gets **3** because of two line items in order 101 and one line item in order 102. Chi has no orders; Dũng has order 105 with no line items, so both are dropped by INNER JOIN. If the goal is counting orders per customer, aggregate directly from `dt_don_hang` or use `COUNT(DISTINCT dh.id)` with the proper JOIN type.

### Exercise 7. Fix a Query Referencing an Out-of-Scope Column

The following query errors:

~~~sql
SELECT dt.ho_ten, dt.khu_vuc
FROM (
    SELECT ho_ten
    FROM dt_khach_hang
) AS dt;
~~~

**Why?** The derived table `dt` only returns `ho_ten` and does not expose `khu_vuc`.

**Fix:**

~~~sql
SELECT dt.ho_ten, dt.khu_vuc
FROM (
    SELECT ho_ten, khu_vuc
    FROM dt_khach_hang
) AS dt;
~~~

A derived-table alias cannot access base-table columns omitted by the inner query.

## 21. Mental Checklist When Combining Queries with Derived Tables

When using `FROM (SELECT ...) AS dt` in practice, ask yourself:

1. **At what grain does the derived table represent data?** One row per line item, per order, per customer, or per region?
2. **Which columns does it expose?** Are all join keys and filter metrics present in the inner `SELECT`?
3. **Which conditions must apply before aggregation?** For example, filtering PAID orders before summing.
4. **Which conditions apply after aggregation?** For example, keeping customers whose total spending reaches 200,000.
5. **Must unmatched records be preserved?** If yes, pick the right left-hand table for `LEFT JOIN`.
6. **What should NULL mean?** Missing data, empty sum, or a true zero value?
7. **How many rows per join key exist in the derived table?** If more than one, the outer result will multiply by matching rows.
8. **Which set do ORDER BY and LIMIT apply to?** Raw input rows or aggregated results?
9. **Are aliases and column names unambiguous?** Avoid out-of-scope column references or colliding names across sources.
10. **Does the result need persistence or reuse across statements?** If yes, evaluate CTEs, VIEWs, or temp tables as appropriate.

Derived tables break a complex SQL query into clear, meaningful stages: **build an inner result set, then use that set as a data source for further filtering, JOINing, sorting, or aggregation**. Understanding each source's grain and where filters sit prevents inflated metrics, wrong counts, and dropped unmatched rows.

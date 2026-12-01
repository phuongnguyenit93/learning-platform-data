# Structure of OVER, PARTITION BY, and ORDER BY in SQL Window Functions

When viewing a transaction report, you may want to see **each individual transaction** while also knowing **the region's total amount**, **the transaction's position within its region**, or **the running total by date**. If you use `GROUP BY`, multiple transaction rows collapse into a single representative row per group. However, if you want to keep each transaction intact and attach comparative metrics, SQL provides **window functions**.

The three most important components to understand windows are:

- **`OVER (...)`**: declares the window context in which the function is evaluated.
- **`PARTITION BY`**: divides input rows into independent groups for calculation, **without collapsing rows into one row**.
- **`ORDER BY` inside `OVER`**: defines the ordering of rows **within each window** when computing ranks, offsets, running totals, or other order-dependent functions.

An advanced yet crucial point: for many functions, the **window frame** such as `ROWS BETWEEN ...` determines precisely **which rows participate in the calculation at each row**. Without an explicit frame, whether `ORDER BY` is present inside `OVER` can change the result of `SUM` or `AVG`.

This lesson is part of the **Window Functions** chapter in the **Database SQL** module. The hands-on examples use **PostgreSQL** and a complete sample dataset containing duplicate dates, zero values, and `NULL` values. The foundational concepts apply broadly across SQL, while syntax and frame rules in certain DBMSs will be clearly distinguished.

## 1. What problem do window functions solve?

Suppose a transactions table has these rows:

| Transaction | Region | Amount |
|---:|---|---:|
| 101 | Bắc | 100 |
| 102 | Bắc | 200 |
| 103 | Bắc | 150 |
| 201 | Nam | 300 |
| 202 | Nam | 100 |

You want a report with a **regional transaction total** column next to **each transaction**:

| Transaction | Region | Amount | Regional total |
|---:|---|---:|---:|
| 101 | Bắc | 100 | 450 |
| 102 | Bắc | 200 | 450 |
| 103 | Bắc | 150 | 450 |
| 201 | Nam | 300 | 400 |
| 202 | Nam | 100 | 400 |

You can visualize it as:

~~~text
Source rows:
   Bắc: 101 (100), 102 (200), 103 (150)
   Nam: 201 (300), 202 (100)

PARTITION BY khu_vuc:
   Bắc ──► set of 3 rows ──► SUM = 450
   Nam ──► set of 2 rows ──► SUM = 400

Result:
   Each transaction keeps its own row,
   plus the corresponding total for its region.
~~~

Main SQL query:

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tong_khu_vuc
FROM giao_dich;
~~~

`giao_dich` above is an illustrative table name. Section 3 creates the practice table `wc_giao_dich` so you can run every example.

**Core point:** a window function returns a result attached to **each row under evaluation**. Unlike regular `GROUP BY`, it does not erase the identity of individual source rows.

## 2. General syntax of OVER

Common form:

~~~sql
ham_cua_so(...) OVER (
    PARTITION BY bieu_thuc_phan_nhom
    ORDER BY bieu_thuc_sap_xep [ASC | DESC]
    frame_clause
)
~~~

The three parts inside the parentheses of `OVER` serve distinct roles:

| Component | Required for every function? | Role |
|---|---|---|
| `OVER (...)` | Yes, when calling a function as a window function | Defines the window evaluation context |
| `PARTITION BY` | Usually optional | Splits the input set into partitions |
| `ORDER BY` inside OVER | Depends on function and DBMS; required by some functions | Defines row ordering within each partition |
| `ROWS / RANGE / GROUPS ...` | Optional for functions that support frames | Selects the rows in the frame for the current row |
| Outermost `ORDER BY` | Optional, but needed if you want a deterministic display order | Sorts the final output |

Some basic patterns:

~~~sql
-- All rows form a single window.
SUM(so_tien) OVER ()

-- Partition by region, no internal ordering.
SUM(so_tien) OVER (PARTITION BY khu_vuc)

-- Partition by region, then define date order.
SUM(so_tien) OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_giao_dich, id
)

-- Explicitly define a row-based running total frame.
SUM(so_tien) OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_giao_dich, id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
~~~

The expressions above are **not standalone statements**; they must appear in `SELECT` or another position supported by the DBMS. In PostgreSQL, window functions are allowed in the `SELECT` list and in the query's `ORDER BY` clause; clauses like `WHERE`, `GROUP BY`, and `HAVING` do not allow same-level window functions directly.

### 2.1. Aggregate functions can also become window functions

Compare:

~~~sql
-- Standard aggregate function: one result for the entire dataset.
SELECT SUM(so_tien)
FROM giao_dich;
~~~

with:

~~~sql
-- Aggregate function used as a window function:
-- still returns one row per transaction.
SELECT
    id,
    so_tien,
    SUM(so_tien) OVER () AS tong_tat_ca
FROM giao_dich;
~~~

When followed by `OVER`, functions such as `SUM`, `AVG`, `COUNT`, `MIN`, and `MAX` compute over a window instead of collapsing rows like regular aggregates.

There are also dedicated window functions such as `ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LAG`, `LEAD`, `FIRST_VALUE`, and `LAST_VALUE`. These depend heavily on the ordering declared inside `OVER`.

## 3. PostgreSQL practice dataset

Practice in a **sandbox database**, within the same PostgreSQL session. We create a temporary table `wc_giao_dich` so we do not modify any existing business data.

### 3.1. Create the table

~~~sql
CREATE TEMP TABLE wc_giao_dich (
    id INTEGER PRIMARY KEY,
    khu_vuc VARCHAR(20) NOT NULL,
    nhan_vien VARCHAR(60) NOT NULL,
    ngay_giao_dich DATE NOT NULL,
    so_tien NUMERIC(12,2)
        CHECK (so_tien >= 0)
);
~~~

Explanation:

- `id` is the unique primary key, used as a tiebreaker when two transactions share the same date.
- `khu_vuc` is the key used to illustrate `PARTITION BY`.
- `nhan_vien` is an additional analytical dimension.
- `ngay_giao_dich` provides chronological ordering.
- `so_tien` is nullable because `NOT NULL` is not specified. It can also be 0.

In this lesson, `NULL` in `so_tien` represents **an amount not yet determined**, distinct from **a recorded amount of 0**. That is a convention of the sample dataset, not a mandatory rule for all transaction systems.

### 3.2. Insert 12 transactions

~~~sql
INSERT INTO wc_giao_dich
    (id, khu_vuc, nhan_vien, ngay_giao_dich, so_tien)
VALUES
    (101, 'Bắc', 'An',    DATE '2026-10-01', 100),
    (102, 'Bắc', 'Bình',  DATE '2026-10-03', 200),
    (103, 'Bắc', 'An',    DATE '2026-10-03', 150),
    (104, 'Bắc', 'Chi',   DATE '2026-10-05', NULL),
    (105, 'Bắc', 'Bình',  DATE '2026-10-07', 50),

    (201, 'Nam', 'Dũng',  DATE '2026-10-02', 300),
    (202, 'Nam', 'Hà',    DATE '2026-10-03', 100),
    (203, 'Nam', 'Dũng',  DATE '2026-10-03', 100),
    (204, 'Nam', 'Giang', DATE '2026-10-06', 0),
    (205, 'Nam', 'Hà',    DATE '2026-10-08', NULL),

    (301, 'Trung', 'Khôi', DATE '2026-10-02', NULL),
    (302, 'Trung', 'Lan',  DATE '2026-10-04', NULL);
~~~

### 3.3. Inspect the source table

~~~sql
SELECT
    id,
    khu_vuc,
    nhan_vien,
    ngay_giao_dich,
    so_tien
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

| id | khu_vuc | nhan_vien | ngay_giao_dich | so_tien |
|---:|---|---|---|---:|
| 101 | Bắc | An | 2026-10-01 | 100 |
| 102 | Bắc | Bình | 2026-10-03 | 200 |
| 103 | Bắc | An | 2026-10-03 | 150 |
| 104 | Bắc | Chi | 2026-10-05 | NULL |
| 105 | Bắc | Bình | 2026-10-07 | 50 |
| 201 | Nam | Dũng | 2026-10-02 | 300 |
| 202 | Nam | Hà | 2026-10-03 | 100 |
| 203 | Nam | Dũng | 2026-10-03 | 100 |
| 204 | Nam | Giang | 2026-10-06 | 0 |
| 205 | Nam | Hà | 2026-10-08 | NULL |
| 301 | Trung | Khôi | 2026-10-02 | NULL |
| 302 | Trung | Lan | 2026-10-04 | NULL |

Key details to keep in mind:

- Bắc and Nam have **5 rows** per region; Trung has **2 rows**.
- Total amount of Bắc = 100 + 200 + 150 + 50 = **500**.
- Total amount of Nam = 300 + 100 + 100 + 0 = **500**.
- Trung has **two rows but all amounts are NULL**, so `SUM(so_tien)` for Trung returns NULL.
- Total across the entire table = **1000**, consisting of 8 non-NULL numeric values.
- Bắc has two transactions **on the same date 2026-10-03** (102 and 103); Nam also has two transactions on that date (202 and 203).
- Nam has **two transactions with the same amount 100** (202 and 203), convenient for learning `RANK`.
- Nam has an amount of **0** (204), helping distinguish 0 from NULL.

Examples in subsequent sections are **read-only**, except for the table creation and data loading statements in this section.

## 4. OVER () without PARTITION BY and without ORDER BY

The simplest form:

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER () AS tong_tat_ca
FROM wc_giao_dich
ORDER BY id;
~~~

`OVER ()` treats **every row in the input set to the window evaluation step** as a single partition.

The result has 12 rows; `tong_tat_ca` is **1000** on all of them:

| id | khu_vuc | so_tien | tong_tat_ca |
|---:|---|---:|---:|
| 101 | Bắc | 100 | 1000 |
| 102 | Bắc | 200 | 1000 |
| 103 | Bắc | 150 | 1000 |
| 104 | Bắc | NULL | 1000 |
| 105 | Bắc | 50 | 1000 |
| 201 | Nam | 300 | 1000 |
| 202 | Nam | 100 | 1000 |
| 203 | Nam | 100 | 1000 |
| 204 | Nam | 0 | 1000 |
| 205 | Nam | NULL | 1000 |
| 301 | Trung | NULL | 1000 |
| 302 | Trung | NULL | 1000 |

### 4.1. Multiple functions on the same window

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    COUNT(*) OVER () AS so_hang_tat_ca,
    COUNT(so_tien) OVER () AS so_gia_tri_co_tien,
    SUM(so_tien) OVER () AS tong_tien,
    AVG(so_tien) OVER () AS avg_tien,
    MIN(so_tien) OVER () AS min_tien,
    MAX(so_tien) OVER () AS max_tien
FROM wc_giao_dich
ORDER BY id;
~~~

On each row, the global aggregate columns yield:

| so_hang_tat_ca | so_gia_tri_co_tien | tong_tien | avg_tien | min_tien | max_tien |
|---:|---:|---:|---:|---:|---:|
| 12 | 8 | 1000 | 125 | 0 | 300 |

`COUNT(*)` counts all 12 rows. `COUNT(so_tien)` counts only the 8 rows with non-NULL amounts. `AVG(so_tien)` = 1000/8 = **125**, not 1000/12.

### 4.2. Comparison with GROUP BY

~~~sql
-- Returns one row because it aggregates without GROUP BY.
SELECT SUM(so_tien) AS tong_tien
FROM wc_giao_dich;
~~~

Result: **one row** with total 1000.

Whereas:

~~~sql
-- Returns 12 rows; each transaction still appears.
SELECT
    id,
    SUM(so_tien) OVER () AS tong_tien
FROM wc_giao_dich
ORDER BY id;
~~~

Result: **12 rows**. Using `OVER` does not collapse each transaction's identity.

## 5. PARTITION BY: creating independent groups without collapsing rows

When you specify `PARTITION BY khu_vuc`, each region gets its own calculation set:

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tong_khu_vuc
FROM wc_giao_dich
ORDER BY khu_vuc, id;
~~~

Result:

| id | khu_vuc | so_tien | tong_khu_vuc |
|---:|---|---:|---:|
| 101 | Bắc | 100 | 500 |
| 102 | Bắc | 200 | 500 |
| 103 | Bắc | 150 | 500 |
| 104 | Bắc | NULL | 500 |
| 105 | Bắc | 50 | 500 |
| 201 | Nam | 300 | 500 |
| 202 | Nam | 100 | 500 |
| 203 | Nam | 100 | 500 |
| 204 | Nam | 0 | 500 |
| 205 | Nam | NULL | 500 |
| 301 | Trung | NULL | NULL |
| 302 | Trung | NULL | NULL |

Data is **logically partitioned**, with each partition having its own sum. Rows for region Trung still appear, while Trung's sum is NULL because no numeric values participate in `SUM`.

### 5.1. Row count does not decrease

`PARTITION BY` is often confused with `GROUP BY` because both involve the concept of "groups".

Compare:

~~~sql
-- GROUP BY: 3 rows, one row per region.
SELECT khu_vuc, SUM(so_tien) AS tong
FROM wc_giao_dich
GROUP BY khu_vuc
ORDER BY khu_vuc;
~~~

~~~sql
-- PARTITION BY: 12 rows, one row per transaction.
SELECT
    id,
    khu_vuc,
    SUM(so_tien) OVER (PARTITION BY khu_vuc) AS tong
FROM wc_giao_dich
ORDER BY khu_vuc, id;
~~~

Comparison table:

| Characteristic | GROUP BY khu_vuc | OVER (PARTITION BY khu_vuc) |
|---|---|---|
| Row count on sample data | 3 | 12 |
| Result granularity | One row/region | One row/transaction |
| Bắc total | One row with 500 | 500 repeated across all 5 Bắc transactions |
| Can display individual transaction id without extra aggregation? | No, as an ungrouped regular column | Yes |
| Purpose | Produce group summary reports | Attach group metrics to each row |

**PARTITION BY is not a second GROUP BY.** It defines the evaluation scope of the window function over rows that have reached the window processing stage.

### 5.2. Counting rows and non-NULL values per partition

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    COUNT(*) OVER (
        PARTITION BY khu_vuc
    ) AS so_giao_dich_khu_vuc,
    COUNT(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS so_giao_dich_co_tien,
    AVG(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tien_trung_binh
FROM wc_giao_dich
ORDER BY khu_vuc, id;
~~~

These metrics repeat on every row within the same region:

| khu_vuc | so_giao_dich_khu_vuc | so_giao_dich_co_tien | tien_trung_binh |
|---|---:|---:|---:|
| Bắc | 5 | 4 | 125 |
| Nam | 5 | 4 | 125 |
| Trung | 2 | 0 | NULL |

There are no values to compute AVG in Trung; you should not automatically call that **an average of 0** when the data only indicates that amounts are not yet recorded.

### 5.3. PARTITION BY with multiple expressions

You can partition by a **combination of multiple columns**:

~~~sql
SELECT
    id,
    khu_vuc,
    nhan_vien,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc, nhan_vien
    ) AS tong_nhan_vien_trong_vung
FROM wc_giao_dich
ORDER BY khu_vuc, nhan_vien, id;
~~~

For example:

- Bắc–An: transactions 101 (100) and 103 (150) → total 250.
- Bắc–Bình: 102 (200) and 105 (50) → total 250.
- Bắc–Chi: only 104 (NULL) → total NULL.
- Nam–Dũng: 201 (300) and 203 (100) → total 400.
- Nam–Hà: 202 (100) and 205 (NULL) → total 100.

**A partition** is the set of rows sharing identical values across **all expressions** in `PARTITION BY`. Therefore, partitioning by two columns will not necessarily produce the same result as partitioning by either column alone.

### 5.4. PARTITION BY with a computed expression

In PostgreSQL, you can partition by month and region:

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    SUM(so_tien) OVER (
        PARTITION BY
            khu_vuc,
            DATE_TRUNC('month', ngay_giao_dich)
    ) AS tong_khu_vuc_thang
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

Because all sample rows fall in **October 2026**, the region–month totals match the region totals. If November data were present, each month would create a separate partition for the same region.

Using `DATE_TRUNC('month', ngay_giao_dich)` instead of just `EXTRACT(MONTH FROM ngay_giao_dich)` avoids accidentally merging October of **different years** into the same partition.

### 5.5. What if the partition key is NULL?

`PARTITION BY` can use a nullable column. In that case, rows sharing the same partition key tuple — including rows with NULL in the partition key — are placed in the same partition according to window grouping rules.

Standalone example:

~~~sql
SELECT
    v.id,
    v.nhom,
    v.gia_tri,
    COUNT(*) OVER (
        PARTITION BY v.nhom
    ) AS so_hang_trong_nhom
FROM (
    VALUES
        (1, 'A'::TEXT, 10),
        (2, 'A'::TEXT, 20),
        (3, NULL::TEXT, 30),
        (4, NULL::TEXT, 40)
) AS v(id, nhom, gia_tri)
ORDER BY v.id;
~~~

Every row gets `so_hang_trong_nhom = 2`: two rows in group A and two rows in the NULL group. Do not confuse this grouping mechanism with the `NULL = NULL` comparison in `WHERE`, which does not evaluate to TRUE.

## 6. What does ORDER BY inside OVER mean?

Add `ORDER BY` inside a window when you need to define **the sequence of rows within each partition**.

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich ASC, id ASC
    ) AS so_thu_tu_trong_vung
FROM wc_giao_dich
ORDER BY khu_vuc, so_thu_tu_trong_vung;
~~~

Result for region Bắc:

| id | ngay_giao_dich | so_thu_tu_trong_vung |
|---:|---|---:|
| 101 | 2026-10-01 | 1 |
| 102 | 2026-10-03 | 2 |
| 103 | 2026-10-03 | 3 |
| 104 | 2026-10-05 | 4 |
| 105 | 2026-10-07 | 5 |

Result for region Nam: 201 → 1, 202 → 2, 203 → 3, 204 → 4, 205 → 5. Region Trung: 301 → 1, 302 → 2.

### 6.1. Why add id after the date?

Bắc has two rows on 2026-10-03 (102 and 103). If you only write:

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_giao_dich
)
~~~

the order between the two same-date rows is **not uniquely determined by the date key**. The DBMS may pick an order depending on the plan or physical data, causing `ROW_NUMBER` for 102 and 103 to swap across runs.

Add `id ASC` as a tiebreaker:

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_giao_dich ASC, id ASC
)
~~~

Because `id` is unique, ordering by the pair `(ngay_giao_dich, id)` is deterministic on the dataset at any point in time.

### 6.2. Window ORDER BY is not display ORDER BY

These two clauses do not do the same job:

~~~sql
-- Sort for ROW_NUMBER numbering within each region by time.
ROW_NUMBER() OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_giao_dich, id
)
~~~

~~~sql
-- Sort the rows returned by the final SELECT.
ORDER BY khu_vuc DESC, id DESC
~~~

You can number by **ascending date** while displaying rows by **descending ID**:

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich ASC, id ASC
    ) AS stt_theo_ngay
FROM wc_giao_dich
ORDER BY khu_vuc DESC, id DESC;
~~~

For instance, in region Bắc, row 105 has `stt_theo_ngay = 5` yet appears before 104 and 103 in the descending-ID display order.

**Which order the window computes in** and **which order the final result is displayed in** are two independent requirements. If the outer SELECT has no `ORDER BY`, SQL does not guarantee display order, even when window functions have an internal `ORDER BY`.

### 6.3. ASC, DESC, and multiple keys can be used

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY khu_vuc
    ORDER BY so_tien DESC NULLS LAST, id ASC
)
~~~

In PostgreSQL, this numbers the highest-amount transaction first within each region; transactions with NULL amounts are placed last; on tied amounts, the smaller ID comes first.

Depending on the DBMS, `NULLS FIRST`/`NULLS LAST` may not share the same syntax. One way to express NULL placement explicitly when needed is a CASE sort key:

~~~sql
ROW_NUMBER() OVER (
    PARTITION BY khu_vuc
    ORDER BY
        CASE WHEN so_tien IS NULL THEN 1 ELSE 0 END,
        so_tien DESC,
        id
)
~~~

These expressions can be used in the SELECT list of a complete query. They define an **ordering key**, without filtering out transactions that have NULL.

## 7. ORDER BY can change SUM: running totals

This is the most important part of understanding the `OVER` structure.

### 7.1. Without ORDER BY: whole-partition sum

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tong_khu_vuc
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

For every Bắc transaction, `tong_khu_vuc = 500`; for every Nam transaction it is also 500. There is no ordering to build a point-in-time running total; `SUM` treats the entire partition as its aggregation scope.

### 7.2. With ORDER BY: default is usually a cumulative frame

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich
    ) AS tong_theo_ngay
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

In **PostgreSQL**, when `ORDER BY` is present without an explicit frame, the default frame for frame-aware functions has semantics equivalent to:

~~~sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

Understand `CURRENT ROW` in `RANGE` mode: the frame extends **through all peer rows (*peers*) sharing the same `ORDER BY` key values as the current row**, not necessarily stopping at just the single physical row under inspection.

Because Bắc has two transactions on 2026-10-03, when `ORDER BY` is **only by date**, both 102 and 103 sit in the same peer group. The total for the entire date 2026-10-03 already appears on both rows.

### 7.3. Default frame results when dates are duplicated

Bắc rows:

| id | ngay_giao_dich | so_tien | Default SUM with ORDER BY date |
|---:|---|---:|---:|
| 101 | 2026-10-01 | 100 | 100 |
| 102 | 2026-10-03 | 200 | 450 |
| 103 | 2026-10-03 | 150 | 450 |
| 104 | 2026-10-05 | NULL | 450 |
| 105 | 2026-10-07 | 50 | 500 |

On 2026-10-03:

\[
100 + 200 + 150 = 450
\]

Both 102 and 103 receive 450, because **RANGE by date** includes all rows dated 2026-10-03. This makes sense if you want a running total **through the end of each day**, but can be surprising if you wanted a running total **after each individual transaction by ID**.

Region Nam:

| id | ngay_giao_dich | so_tien | Default SUM by date |
|---:|---|---:|---:|
| 201 | 2026-10-02 | 300 | 300 |
| 202 | 2026-10-03 | 100 | 500 |
| 203 | 2026-10-03 | 100 | 500 |
| 204 | 2026-10-06 | 0 | 500 |
| 205 | 2026-10-08 | NULL | 500 |

In region Trung, both rows have NULL amounts, so the running `SUM` values remain NULL.

## 8. ROWS: row-by-row running total with deterministic order

If the requirement is **after each transaction, the total recorded up to that row**, use `ROWS` along with an ordering that includes a tiebreaker.

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich ASC, id ASC
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke_theo_giao_dich
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

Explanation:

- `PARTITION BY khu_vuc`: each region has its own sum.
- `ORDER BY ngay_giao_dich, id`: determines transaction position by date then ID.
- `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`: takes all rows from the **start of the partition up to the exact current row** in that order.
- `SUM(so_tien)`: sums non-NULL amounts in that frame.

Bắc result:

| id | so_tien | tong_luy_ke_theo_giao_dich |
|---:|---:|---:|
| 101 | 100 | 100 |
| 102 | 200 | 300 |
| 103 | 150 | 450 |
| 104 | NULL | 450 |
| 105 | 50 | 500 |

Nam result:

| id | so_tien | tong_luy_ke_theo_giao_dich |
|---:|---:|---:|
| 201 | 300 | 300 |
| 202 | 100 | 400 |
| 203 | 100 | 500 |
| 204 | 0 | 500 |
| 205 | NULL | 500 |

### 8.1. Why does ROWS differ from RANGE?

`ROWS` defines the frame by **row position** in the window ordering. `RANGE` defines the frame by **`ORDER BY` key values** and peer groups, with different rules depending on the declared frame.

In Bắc, for the two same-date transactions 102/103:

- `RANGE ... CURRENT ROW` with `ORDER BY ngay_giao_dich`: both receive **450**.
- `ROWS ... CURRENT ROW` with `ORDER BY ngay_giao_dich, id`: transaction 102 receives **300**, 103 receives **450**.

It is not that RANGE is "wrong" or ROWS is "right" in every problem. The two frame types match two different definitions of **"up to the current point"**.

### 8.2. What if ORDER BY includes id without writing ROWS?

With `ORDER BY ngay_giao_dich, id`, the key pair is unique because ID is unique; no row has any other peer sharing the **entire `ORDER BY` key**. Consequently, on the **current dataset**, the default `RANGE` frame yields the same result as row-based `ROWS` accumulation.

Nevertheless, writing explicitly:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

clearly communicates the intent of **row-by-row accumulation**, reducing reliance on readers remembering the default frame or checking whether the sort keys are always unique.

### 8.3. NULL values in running totals

`SUM` ignores `NULL` when adding. Therefore, on Bắc transaction 104 with a NULL amount, the running total stays at 450. A NULL value **does not reset the sum back to NULL** if the frame already contains earlier numeric values.

However, in region Trung, both 301 and 302 have NULL amounts; no frame contains any non-NULL amount, so `SUM` returns NULL on both rows.

If the requirement is **merely to display 0 for a frame with no amounts yet**, you can use:

~~~sql
COALESCE(
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ),
    0
) AS tong_luy_ke_hien_thi
~~~

However, doing so erases the distinction between "no values to sum" and "an actual sum of 0". Decide based on the metric's meaning.

## 9. What is a frame, and why distinguish it from a partition?

A three-layer mental model:

~~~text
Input set of SELECT
       │
       ▼
PARTITION BY
  Bắc | Nam | Trung          ← split into partitions
       │
       ▼
ORDER BY inside OVER         ← sort within each partition
       │
       ▼
Window frame                 ← select rows participating in the calculation
  for each current row
       │
       ▼
SUM / AVG / FIRST_VALUE / ...
~~~

A **partition** is the entire group defined by `PARTITION BY`. A **frame** is the subset determined relative to the current row, according to the frame specification and ordering.

A 5-row partition can yield:

- A 5-row frame on every row, if the function evaluates across the whole partition.
- Frames of 1, 2, 3, 4, 5 rows across positions when accumulating with `ROWS`.
- Sliding 3-row frames at positions with enough preceding rows.
- Frames varying by peer groups when using `RANGE` or `GROUPS`.

### 9.1. Syntax of ROWS BETWEEN

~~~sql
ROWS BETWEEN frame_start AND frame_end
~~~

Common bounds:

| Syntax | Meaning in window order |
|---|---|
| `UNBOUNDED PRECEDING` | From the start of the partition |
| `n PRECEDING` | n rows before the current row |
| `CURRENT ROW` | The current row (for ROWS) |
| `n FOLLOWING` | n rows after the current row |
| `UNBOUNDED FOLLOWING` | To the end of the partition |

Cumulative example:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

Three-row sliding window example (current row plus two preceding rows):

~~~sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
~~~

Whole-partition example within a declared order:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
~~~

Not every combination of start and end bounds is valid; you must use a sensible start-to-end ordering permitted by the DBMS syntax.

### 9.2. Three-transaction moving average

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,
    AVG(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS avg_3_giao_dich
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

For Bắc:

| id | Transactions in frame | Non-NULL values | AVG |
|---:|---|---|---:|
| 101 | 101 | 100 | 100 |
| 102 | 101–102 | 100, 200 | 150 |
| 103 | 101–103 | 100, 200, 150 | 150 |
| 104 | 102–104 | 200, 150, NULL | 175 |
| 105 | 103–105 | 150, NULL, 50 | 100 |

On row 104, the frame contains **three transactions** but only **two non-NULL amounts**, so AVG is (200 + 150)/2 = **175**. It does not divide by 3 unless you deliberately replace NULL with 0 before computing AVG.

### 9.3. ROWS is not "last three calendar days"

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` means **at most three rows in the ordering**, not three calendar days up to today.

If a single day has hundreds of transactions, a three-row frame may contain only transactions from that same day. If you need a true time span such as "from two days ago through today", design by date, use `RANGE` syntax with an appropriate offset, or use a calendar/daily summary table depending on the DBMS and business definition.

### 9.4. RANGE and GROUPS

In modern PostgreSQL, `RANGE` and `GROUPS` are two other frame modes:

- `RANGE` looks at **`ORDER BY` key values**, and when peers exist, tied rows are typically included together at the corresponding boundary.
- `GROUPS` counts **peer groups** — groups of rows sharing the same sort key — rather than counting individual rows.
- `ROWS` counts **row positions**.

Example using Bắc's transaction dates:

~~~sql
SUM(so_tien) OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_giao_dich
    GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
)
~~~

On 2026-10-05, the frame consists of the **2026-10-03 peer group** and the **2026-10-05 peer group**, so it sums 200 + 150 + NULL = **350**; it excludes 2026-10-01. `GROUPS 1 PRECEDING` means **the immediately preceding date group present in the data**, not "one calendar day earlier".

Availability and syntax for `RANGE`/`GROUPS` vary across DBMSs and versions. When starting out and needing transaction-by-transaction accumulation, `ROWS` with a unique tiebreaker is the clearest choice.

## 10. ROW_NUMBER, RANK, and DENSE_RANK: ORDER BY determines rank

Ranking functions illustrate another effect of `ORDER BY` inside `OVER`: instead of computing sums, they assign a **position/rank** according to a rule.

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC NULLS LAST, id
    ) AS so_thu_tu,
    RANK() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC NULLS LAST
    ) AS hang_co_khoang_trong,
    DENSE_RANK() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC NULLS LAST
    ) AS hang_lien_tiep
FROM wc_giao_dich
ORDER BY khu_vuc, so_tien DESC NULLS LAST, id;
~~~

For Nam:

| id | so_tien | so_thu_tu | hang_co_khoang_trong | hang_lien_tiep |
|---:|---:|---:|---:|---:|
| 201 | 300 | 1 | 1 | 1 |
| 202 | 100 | 2 | 2 | 2 |
| 203 | 100 | 3 | 2 | 2 |
| 204 | 0 | 4 | 4 | 3 |
| 205 | NULL | 5 | 5 | 4 |

### 10.1. Three distinct numbering behaviors

- **`ROW_NUMBER()`**: unique sequential number per row in the partition; 202 and 203 receive 2 and 3 thanks to `id` breaking the tie.
- **`RANK()`**: tied rows get the same rank; after two rows at rank 2, the next rank is **4** (with a gap).
- **`DENSE_RANK()`**: tied rows get the same rank, and the next rank is **3** (no gap).

### 10.2. Why not add id to RANK's ORDER BY?

Consider:

~~~sql
RANK() OVER (
    PARTITION BY khu_vuc
    ORDER BY so_tien DESC NULLS LAST, id
)
~~~

When you add the unique `id` to the `ORDER BY` list, two rows with the same amount of 100 but different IDs are **no longer peers** on the full key. Both receive different ranks, defeating the goal of "same amount gets same rank".

Therefore:

- For **`ROW_NUMBER`** to pick one deterministic row: usually add a tiebreaker like `id`.
- For **`RANK`/`DENSE_RANK`** to preserve ties on amount: `ORDER BY` only the criteria that **define the rank**, and do not add a uniqueness key if it is not part of the ranking definition.

### 10.3. NULLs are also ranked according to the declared order

In region Trung, both transactions have `so_tien = NULL`. With `ORDER BY so_tien DESC NULLS LAST` in PostgreSQL, they are peers and both receive rank 1 under `RANK` and `DENSE_RANK`, even though neither has an actual monetary value to compare.

If the business logic should not rank transactions missing an amount, you can filter them out before ranking or use `CASE` to return a NULL rank for rows missing an amount. Both choices affect the numbered set differently, so document the reporting rule clearly.

## 11. LAG and LEAD: accessing previous/next rows in the same partition

`LAG` and `LEAD` are useful functions for comparing rows chronologically:

- `LAG(bieu_thuc)`: retrieves the value from the **preceding** row in the window's `ORDER BY`.
- `LEAD(bieu_thuc)`: retrieves the value from the **following** row.
- Both commonly accept an optional offset and default value argument.

Example:

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,
    LAG(id) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
    ) AS id_giao_dich_truoc,
    LAG(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
    ) AS tien_truoc,
    LEAD(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
    ) AS tien_sau
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

Partial result for Bắc:

| id | so_tien | id_giao_dich_truoc | tien_truoc | tien_sau |
|---:|---:|---:|---:|---:|
| 101 | 100 | NULL | NULL | 200 |
| 102 | 200 | 101 | 100 | 150 |
| 103 | 150 | 102 | 200 | NULL |
| 104 | NULL | 103 | 150 | 50 |
| 105 | 50 | 104 | NULL | NULL |

### 11.1. LAG returning NULL has two different causes

At 101, `LAG(so_tien)` returns NULL because **there is no preceding row**.

At 105, `LAG(so_tien)` is also NULL, but because the preceding row is transaction **104 whose `so_tien` is NULL**. There is a preceding row; only its value is unknown.

To distinguish the two, select `LAG(id)` as shown in the example: at 105, the previous ID is 104; at 101, the previous ID is NULL.

### 11.2. LAG's default value does not replace source NULLs

Example:

~~~sql
LAG(so_tien, 1, 0) OVER (
    PARTITION BY khu_vuc
    ORDER BY ngay_giao_dich, id
)
~~~

The `0` argument is the **default value when no row exists at the requested offset**; it **does not replace an actual NULL stored on the preceding row**. Thus at 101 the result is 0, whereas at 105 it remains NULL because transaction 104 has a NULL amount.

If you write `COALESCE(LAG(so_tien) OVER (...), 0)`, both kinds of NULL become 0; that is a different display decision and can mask missing data.

### 11.3. ORDER BY matters for LAG/LEAD

Without a clear transaction ordering, the notion of "previous row" or "next row" has no stable business meaning. When data contains duplicate dates, add a business-accepted tiebreaker such as ID or a finer-grained timestamp.

## 12. FIRST_VALUE and LAST_VALUE: watch the frame carefully

`FIRST_VALUE` retrieves the value from the **first row of the frame**, and `LAST_VALUE` retrieves the value from the **last row of the frame**. Contrary to what many people expect, `LAST_VALUE` does not automatically return "the last value of the entire partition" if the default frame stops at the current row.

### 12.1. LAST_VALUE with the default frame

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    LAST_VALUE(id) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
    ) AS last_id_mac_dinh
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

For Bắc, because `ORDER BY ngay_giao_dich, id` is unique, the default `RANGE` frame ends at the current row itself, so `last_id_mac_dinh` evaluates to **101, 102, 103, 104, 105** respectively.

Many people expect every Bắc row to return **105** and assume the function is buggy. In reality, they omitted a frame extending to the end of the partition.

### 12.2. Explicitly specify a frame spanning the entire partition

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    FIRST_VALUE(id) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS id_dau_tien,
    LAST_VALUE(id) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS id_cuoi_cung
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

Result by region:

| khu_vuc | id_dau_tien on every row of region | id_cuoi_cung on every row of region |
|---|---:|---:|
| Bắc | 101 | 105 |
| Nam | 201 | 205 |
| Trung | 301 | 302 |

`ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` spans the entire partition, so `FIRST_VALUE` and `LAST_VALUE` see the true first and last rows of the partition in the declared chronological order.

### 12.3. Do not arbitrarily infer "last" from MAX(id)

In the sample dataset, IDs increase along with dates, so the last row happens to coincide with the largest ID. In real systems, IDs do not necessarily reflect time. If you need the newest transaction, use **`ORDER BY ngay_giao_dich DESC, id DESC`** or an appropriate timestamp criterion, along with a frame and selection method suited to the goal.

## 13. A single SELECT can contain multiple different windows

A report can simultaneously display regional totals, system-wide totals, amount ranks, and chronological running totals:

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,

    SUM(so_tien) OVER () AS tong_toan_bo,

    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tong_khu_vuc,

    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC NULLS LAST, id
    ) AS thu_tu_theo_tien,

    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke

FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

The same row can belong to **different windows** depending on the expression:

- `SUM(...) OVER ()`: all regions, total 1000.
- `SUM(...) OVER (PARTITION BY khu_vuc)`: regional total, 500 for Bắc/Nam.
- `ROW_NUMBER(...) OVER (PARTITION BY khu_vuc ORDER BY so_tien DESC ...)`: order by **amount** within the region.
- `SUM(...) OVER (PARTITION BY khu_vuc ORDER BY ngay_giao_dich, id ROWS ...)`: running total by **date**.

There is no requirement that window functions in the same `SELECT` share the same `PARTITION BY` or `ORDER BY`.

### 13.1. Each column has independent meaning

Suppose Bắc transaction 102 has amount 200, which is the largest in Bắc, so `thu_tu_theo_tien = 1`. Yet because its date is 2026-10-03, after transaction 101, the chronological running total at 102 is **300**. The rank column and the running total column use **two different orderings**, so there is no contradiction.

### 13.2. When do multiple windows make SQL hard to read?

If the same `SELECT` repeats a long `PARTITION BY khu_vuc ORDER BY ngay_giao_dich, id` specification multiple times, PostgreSQL supports declaring **named windows** via the `WINDOW` clause. The next section shows how.

## 14. Named windows with the WINDOW clause

PostgreSQL syntax:

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    COUNT(*) OVER w_khu_vuc AS so_giao_dich_vung,
    SUM(so_tien) OVER w_khu_vuc AS tong_vung,
    SUM(so_tien) OVER w_luy_ke AS tong_luy_ke
FROM wc_giao_dich
WINDOW
    w_khu_vuc AS (
        PARTITION BY khu_vuc
    ),
    w_luy_ke AS (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    )
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

Benefits:

- The name `w_khu_vuc` describes a window partitioned only by region.
- The name `w_luy_ke` describes a window with ordering and frame for running totals.
- Functions sharing a window configuration do not need to duplicate the entire `OVER(...)` clause.
- When changing a frame rule, you can update it in the named definition.

### 14.1. Position of the WINDOW clause

In a simple PostgreSQL `SELECT`, `WINDOW` goes after filtering/grouping clauses such as `WHERE`, `GROUP BY`, and `HAVING` (if present), and before the final `ORDER BY`.

General template:

~~~sql
SELECT
    ...,
    SUM(cot) OVER w AS ket_qua
FROM bang
WHERE dieu_kien
WINDOW w AS (PARTITION BY nhom)
ORDER BY ...;
~~~

This is an illustrative template; replace `...`, `bang`, `cot`, and `nhom` with actual identifiers.

### 14.2. Difference from CTEs

A CTE names an **intermediate row set**; `WINDOW` names a **window specification** within a single `SELECT`. They solve two different kinds of repetition:

- `WITH ban_da_loc AS (...)`: defines the data that `SELECT` will read from.
- `WINDOW w AS (PARTITION BY ...)`: defines the evaluation scope for window functions.

A SQL statement can use **both a CTE and `WINDOW`**:

~~~sql
WITH giao_dich_co_tien AS (
    SELECT *
    FROM wc_giao_dich
    WHERE so_tien IS NOT NULL
)
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER w AS tong_vung
FROM giao_dich_co_tien
WINDOW w AS (PARTITION BY khu_vuc)
ORDER BY khu_vuc, id;
~~~

Note: because the CTE removed NULL rows, the outer `SELECT` now operates on **8 transactions** instead of 12. That is a change to the **row set**, not a change in window syntax.

## 15. Calculating each transaction's share of its region

Requirement: each row displays **what percentage of the region's total amount the transaction accounts for**.

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tong_vung,
    ROUND(
        100.0 * so_tien
        / NULLIF(
            SUM(so_tien) OVER (PARTITION BY khu_vuc),
            0
        ),
        2
    ) AS ty_trong_phan_tram
FROM wc_giao_dich
ORDER BY khu_vuc, id;
~~~

Sample output rows:

| id | khu_vuc | so_tien | tong_vung | ty_trong_phan_tram |
|---:|---|---:|---:|---:|
| 101 | Bắc | 100 | 500 | 20.00 |
| 102 | Bắc | 200 | 500 | 40.00 |
| 103 | Bắc | 150 | 500 | 30.00 |
| 105 | Bắc | 50 | 500 | 10.00 |
| 201 | Nam | 300 | 500 | 60.00 |
| 202 | Nam | 100 | 500 | 20.00 |
| 203 | Nam | 100 | 500 | 20.00 |
| 204 | Nam | 0 | 500 | 0.00 |
| 301 | Trung | NULL | NULL | NULL |

Role of each operation:

- `SUM(so_tien) OVER (PARTITION BY khu_vuc)` is the regional **denominator**.
- `100.0 * so_tien` produces the percentage numerator and ensures decimal division in PostgreSQL.
- `NULLIF(tong_vung, 0)` turns a 0 denominator into NULL to prevent division by zero.
- `ROUND(..., 2)` rounds to two decimal places in PostgreSQL.

For region Trung, the `SUM` denominator is NULL because there are no amounts; the percentage is also NULL. For transaction 204, whose amount is 0 while Nam's total is 500, the share is **0.00%** — a well-defined value.

To avoid repeating the `SUM` expression in `SELECT`, you can create an intermediate CTE holding `tong_vung` and compute the percentage in the outer `SELECT`. That is helpful when several metrics reuse the same total.

## 16. Window functions and WHERE: logical processing order

An important principle: **`WHERE` filters rows before window functions in the same-level `SELECT` are evaluated**, according to SQL's logical processing model.

### 16.1. Filtering to non-NULL transactions changes partitions

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    COUNT(*) OVER (
        PARTITION BY khu_vuc
    ) AS so_hang_vung
FROM wc_giao_dich
WHERE so_tien IS NOT NULL
ORDER BY khu_vuc, id;
~~~

Here:

- Bắc has **4 rows** left, not 5.
- Nam has **4 rows** left, not 5.
- Trung has no rows left because both amounts are NULL.

Window functions only see the row set that survived the current query's `WHERE` clause. Thus, `COUNT(*) OVER (PARTITION BY khu_vuc)` returns 4 for Bắc/Nam rather than 5.

### 16.2. Want to compute totals over everything, then display only a subset?

Use a CTE or derived table to **compute first, filter later**:

~~~sql
WITH da_tinh AS (
    SELECT
        id,
        khu_vuc,
        so_tien,
        COUNT(*) OVER (
            PARTITION BY khu_vuc
        ) AS so_hang_vung,
        SUM(so_tien) OVER (
            PARTITION BY khu_vuc
        ) AS tong_vung
    FROM wc_giao_dich
)
SELECT *
FROM da_tinh
WHERE so_tien IS NOT NULL
ORDER BY khu_vuc, id;
~~~

The result displays only the **8 rows with amounts**, yet `so_hang_vung` for Bắc/Nam remains **5**, because the window inside the CTE ran over all 12 rows before the outer `SELECT` filtered.

This is not just a syntactic difference, but a difference in **metric definition**:

- "Number of transactions with an amount in the region" → filter NULLs first, then `COUNT`.
- "Total number of transactions in the region, displaying only those with an amount" → evaluate the window first, filter the outer output.

### 16.3. Cannot filter directly by ROW_NUMBER in same-level WHERE

The query below is invalid in PostgreSQL:

~~~sql
SELECT
    id,
    khu_vuc,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich DESC, id DESC
    ) AS rn
FROM wc_giao_dich
WHERE rn = 1;
~~~

`WHERE` cannot reference the window alias `rn` defined in the same-level `SELECT`. Nor can you place a window function directly inside a same-level `WHERE` predicate.

The proper pattern is **compute rank in a CTE, filter in the outer query**:

~~~sql
WITH xep_hang AS (
    SELECT
        id,
        khu_vuc,
        ngay_giao_dich,
        ROW_NUMBER() OVER (
            PARTITION BY khu_vuc
            ORDER BY ngay_giao_dich DESC, id DESC
        ) AS rn
    FROM wc_giao_dich
)
SELECT id, khu_vuc, ngay_giao_dich
FROM xep_hang
WHERE rn = 1
ORDER BY khu_vuc;
~~~

Result:

| id | khu_vuc | ngay_giao_dich |
|---:|---|---|
| 105 | Bắc | 2026-10-07 |
| 205 | Nam | 2026-10-08 |
| 302 | Trung | 2026-10-04 |

**Note:** the newest transactions for Nam and Trung have `so_tien = NULL`, because this query asked for **the newest transaction**, not **the newest transaction with an amount**.

If you only want to consider transactions that have an amount, put `WHERE so_tien IS NOT NULL` inside the CTE **before computing `ROW_NUMBER`**:

~~~sql
WITH xep_hang AS (
    SELECT
        id,
        khu_vuc,
        ngay_giao_dich,
        so_tien,
        ROW_NUMBER() OVER (
            PARTITION BY khu_vuc
            ORDER BY ngay_giao_dich DESC, id DESC
        ) AS rn
    FROM wc_giao_dich
    WHERE so_tien IS NOT NULL
)
SELECT id, khu_vuc, so_tien
FROM xep_hang
WHERE rn = 1
ORDER BY khu_vuc;
~~~

The result contains only Bắc 105 (50) and Nam 204 (0). Trung has no partition left in the input set because it has no transactions with an amount.

## 17. GROUP BY, HAVING, and windows can be used together

Window functions do not operate solely on raw transaction tables. They can also operate on results **already aggregated by `GROUP BY`**, such as computing daily revenue and then a running total across days.

### 17.1. Step 1: aggregate by day within each region

~~~sql
SELECT
    khu_vuc,
    ngay_giao_dich,
    COUNT(*) AS so_giao_dich,
    SUM(so_tien) AS tong_tien_ngay
FROM wc_giao_dich
GROUP BY khu_vuc, ngay_giao_dich
ORDER BY khu_vuc, ngay_giao_dich;
~~~

Example for Bắc:

| ngay_giao_dich | so_giao_dich | tong_tien_ngay |
|---|---:|---:|
| 2026-10-01 | 1 | 100 |
| 2026-10-03 | 2 | 350 |
| 2026-10-05 | 1 | NULL |
| 2026-10-07 | 1 | 50 |

Unlike the 5 raw transaction rows, Bắc's daily result table has **4 rows** because the two 2026-10-03 transactions were grouped together.

### 17.2. Step 2: running total over the aggregated days

~~~sql
WITH theo_ngay AS (
    SELECT
        khu_vuc,
        ngay_giao_dich,
        COUNT(*) AS so_giao_dich,
        SUM(so_tien) AS tong_tien_ngay
    FROM wc_giao_dich
    GROUP BY khu_vuc, ngay_giao_dich
)
SELECT
    khu_vuc,
    ngay_giao_dich,
    so_giao_dich,
    tong_tien_ngay,
    SUM(tong_tien_ngay) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke_den_ngay
FROM theo_ngay
ORDER BY khu_vuc, ngay_giao_dich;
~~~

For Bắc, the daily running totals are **100, 450, 450, 500**.

### 17.3. Why use a daily CTE?

Because the requirement calls for **one row per day–region**, not one row per transaction. The `theo_ngay` CTE makes the granularity explicit before applying the window. The final query operates on an already-grouped set, helping avoid confusion between "transaction-level running total" and "end-of-day running total".

Certain combinations of aggregates and windows can be written in the same `GROUP BY` `SELECT` using expressions like `SUM(SUM(so_tien)) OVER (...)` in PostgreSQL, though splitting with a CTE is usually easier to explain when learning.

### 17.4. HAVING and rows entering the window

In the logical model, windows in the same `SELECT` are evaluated **after `WHERE`, `GROUP BY`, and `HAVING`**. If `HAVING` eliminates a daily group for not meeting a threshold, a same-level window only operates on the remaining groups.

To **compute the running total across all days and then display only days meeting a threshold**, compute the running total inside a CTE and filter in the outer `SELECT`. Where the filter is placed defines the meaning of the running total.

## 18. Must PARTITION BY and ORDER BY always appear together?

No. It depends on the function type and the desired calculation.

| Pattern | Typical use | Notes |
|---|---|---|
| `SUM(x) OVER ()` | Dataset-wide total attached to each row | No partitioning, no ordering |
| `SUM(x) OVER (PARTITION BY nhom)` | Group total attached to each row | Whole partition typically participates |
| `SUM(x) OVER (ORDER BY ngay, id ROWS ...)` | Dataset-wide running total | No partitions; accumulates across all regions |
| `SUM(x) OVER (PARTITION BY nhom ORDER BY ngay, id ROWS ...)` | Per-group running total | Resets at each partition |
| `ROW_NUMBER() OVER (PARTITION BY nhom ORDER BY ngay, id)` | Row numbering within group | Ordering must be explicit for deterministic results |
| `RANK() OVER (ORDER BY diem DESC)` | Dataset-wide ranking | Not split by group |
| `LAG(x) OVER (PARTITION BY nhom ORDER BY ngay, id)` | Previous value within group | Requires clear "before/after" meaning |

Some DBMSs **require `ORDER BY`** for functions like `ROW_NUMBER`, `RANK`, or `LAG`. PostgreSQL permits calling certain ranking functions without `ORDER BY`, though the resulting order or peer grouping may lack business meaning. Do not rely on "any `OVER` works without `ORDER BY`" across all DBMSs.

### 18.1. ORDER BY without PARTITION BY

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    so_tien,
    SUM(so_tien) OVER (
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke_toan_bo
FROM wc_giao_dich
ORDER BY ngay_giao_dich, id;
~~~

The query computes a running total **across all regions**, ordered by date and ID, without resetting when the region changes. If you want accumulation per region, add `PARTITION BY khu_vuc`.

### 18.2. PARTITION BY without ORDER BY

~~~sql
SELECT
    id,
    khu_vuc,
    MAX(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS tien_lon_nhat_vung
FROM wc_giao_dich
ORDER BY id;
~~~

The `MAX` result repeats within each region: Bắc 200, Nam 300, Trung NULL. Since no chronological positioning is needed, `ORDER BY` inside `OVER` is unnecessary.

## 19. Advanced frame scenarios

### 19.1. Computing the whole-partition sum even when ORDER BY is present

If ordering is present for other reasons, yet `SUM` should still cover the **entire partition**, do not let the default cumulative frame mislead you.

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS tong_toan_vung
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

The result for Bắc/Nam remains 500 on every row, and Trung is NULL. The frame was expanded **to the end of the partition** instead of stopping at the current row.

The simpler way when only the regional sum is needed is still to omit `ORDER BY`:

~~~sql
SUM(so_tien) OVER (PARTITION BY khu_vuc)
~~~

### 19.2. Three-row sliding sum

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS tong_3_hang
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

In Bắc:

| id | IDs in frame | tong_3_hang |
|---:|---|---:|
| 101 | 101 | 100 |
| 102 | 101, 102 | 300 |
| 103 | 101, 102, 103 | 450 |
| 104 | 102, 103, 104 | 350 |
| 105 | 103, 104, 105 | 200 |

Row 105's frame no longer includes 101/102 even though they belong to the same Bắc partition, because we requested only **two preceding rows plus the current row**.

### 19.3. Running average to date

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    AVG(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS avg_luy_ke
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

Bắc has running averages:

- 101: 100.
- 102: (100 + 200)/2 = 150.
- 103: (100 + 200 + 150)/3 = 150.
- 104: still 150 because the NULL value is ignored.
- 105: (100 + 200 + 150 + 50)/4 = 125.

In Trung, the running `AVG` stays NULL because there are no non-NULL amounts.

### 19.4. FIRST_VALUE/LAST_VALUE can be affected by peers

When `ORDER BY` has only a date column and two rows share the same date, `RANGE` frame boundaries can include multiple peers. If "last row" needs a deterministic meaning, use a sufficiently granular ordering (e.g., date + ID) and an appropriate frame.

With frame-position functions such as `FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE`, reading the frame carefully is often just as important as reading `ORDER BY`.

## 20. Performance and organizing windows

Window functions are very convenient for ranks, running totals, and group totals while preserving detail rows, though on large tables they may require sorting, partitioning, and temporary buffering depending on the optimizer's plan.

### 20.1. Cost factors

- **Input row count** after `WHERE`/`GROUP BY`.
- **Number of partitions** and size of the largest partition.
- **`ORDER BY` keys**: whether order is already available from an index/plan or requires a sort.
- **Number of distinct window specifications**: a `SELECT` with multiple different `PARTITION BY`/`ORDER BY` clauses may require multiple data reorganizations.
- **Frame**: simple cumulative, sliding, or accessing partition-end rows have different execution characteristics.
- **Duplicate keys** and value distribution: affect peer handling and group sizes.
- **Filter predicates**: whether they shrink the input set while remaining true to business logic.

### 20.2. EXPLAIN in PostgreSQL

~~~sql
EXPLAIN
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke
FROM wc_giao_dich;
~~~

`EXPLAIN` displays the estimated plan. You may see `WindowAgg`, `Sort`, `Seq Scan`, or other node arrangements depending on version, data size, indexes, and predicates.

`EXPLAIN ANALYZE` actually executes the query to measure runtime, so use caution in production systems or with data-modifying statements. Our sample dataset has only 12 rows; do not extrapolate performance on millions of transactions from this tiny example.

### 20.3. Indexes can assist ordering but do not replace thinking about results

For queries that frequently partition by region and sort by date and ID, an index on a real table covering:

~~~sql
-- Optional example on the lesson's temporary table:
CREATE INDEX wc_giao_dich_vung_ngay_id_idx
ON wc_giao_dich (khu_vuc, ngay_giao_dich, id);
~~~

may suit certain access paths, though it **does not guarantee** the optimizer will use the index or avoid every sort. Indexes incur write and storage overhead; create them on real systems only after evaluating the workload.

### 20.4. What to do when many windows are similar?

If multiple functions share a configuration, you can:

- Use the `WINDOW` clause to name the partition and frame.
- Group metrics sharing the same semantics in one `SELECT`.
- Use a CTE to separate the **input set** from the **window-computed output**, especially when filtering by `ROW_NUMBER`.
- Keep filters at the right stage so you do not discard baseline rows needed by metrics.

Do not split a query into multiple CTEs merely hoping it will "run faster": CTEs mainly improve structural clarity, while the execution plan depends on the DBMS.

## 21. Differences across database management systems

The `OVER` construct and the concepts of `PARTITION BY` and `ORDER BY` appear widely in modern SQL. However, detailed support for functions, frames, and `NULL` ordering varies by DBMS and version.

| DBMS | Window functions | Points to verify |
|---|---|---|
| **PostgreSQL** | Broad support | `ROWS`, `RANGE`, `GROUPS` in supported versions, named `WINDOW`s, `NULLS FIRST/LAST`, many ranking/offset/value functions |
| **MySQL 8.0+** | Supported | Per-function frame limits, named windows, and `NULL` sorting behavior; do not copy every PostgreSQL example verbatim |
| **MariaDB** | Supported in applicable versions | Function/frame support and optimization differ from PostgreSQL |
| **SQL Server** | Supported | Some ranking functions require `ORDER BY`; no PostgreSQL-style `NULLS LAST` syntax; `ROWS/RANGE` has specific constraints |
| **Oracle** | Analytic functions supported | Rich analytic function and frame syntax; verify frame clause details, `NULL`s, and aliases |
| **SQLite 3.25+** | Window functions supported | `WINDOW`, `ROWS/RANGE/GROUPS` in applicable versions; data types and helper functions differ from PostgreSQL |

### 21.1. SQL Server: no PostgreSQL-style NULLS LAST

In T-SQL, to push NULL amounts to the end when sorting descending, you can use `CASE`:

~~~sql
SELECT
    Id,
    KhuVuc,
    SoTien,
    ROW_NUMBER() OVER (
        PARTITION BY KhuVuc
        ORDER BY
            CASE WHEN SoTien IS NULL THEN 1 ELSE 0 END,
            SoTien DESC,
            Id
    ) AS Stt
FROM dbo.GiaoDich;
~~~

`dbo.GiaoDich` is an illustrative name for a SQL Server table with matching columns, not the PostgreSQL temporary table `wc_giao_dich`. The key takeaway is that **`NULL` ordering policy** must be expressed explicitly when syntax differs across DBMSs.

### 21.2. MySQL: a ROW_NUMBER example

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
    ) AS stt
FROM giao_dich;
~~~

This illustrates the structure in MySQL 8.0+, assuming a `giao_dich` table. Older MySQL versions do not have window functions.

### 21.3. Oracle: analytic SUM

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke
FROM giao_dich;
~~~

Semantically, this is a regional running total. However, use table names, data types, and syntax suited to the Oracle version in use.

### 21.4. Default frames should be verified

For window aggregate functions with `ORDER BY` and no explicit frame, many DBMSs follow a cumulative `RANGE` model with peers, though support, `RANGE` bounds, and per-function details can differ.

When running totals with duplicate dates matter, **declare the frame explicitly** and choose clear `ORDER BY` keys. This minimizes surprises when porting across DBMSs.

### 21.5. Some DBMSs support QUALIFY, PostgreSQL does not

Certain SQL engines such as BigQuery, Snowflake, or DuckDB offer a `QUALIFY` clause to filter on window results. However, **PostgreSQL does not support `QUALIFY`** in the standard syntax used here. Therefore we use:

~~~sql
WITH xep_hang AS (
    SELECT
        id,
        khu_vuc,
        ROW_NUMBER() OVER (
            PARTITION BY khu_vuc
            ORDER BY ngay_giao_dich DESC, id DESC
        ) AS rn
    FROM wc_giao_dich
)
SELECT id, khu_vuc
FROM xep_hang
WHERE rn = 1;
~~~

When porting SQL across engines, verify which ones support `QUALIFY` and which require a CTE or derived table.

## 22. Common errors and misconceptions

| Misconception/error | What is wrong? | How to handle |
|---|---|---|
| `PARTITION BY` is the same as `GROUP BY` | Partitions do not collapse rows | Decide whether you need one row per transaction or one row per group |
| `OVER()` means no calculation scope | `OVER()` evaluates over the whole input set as one partition | Understand whole-set scope |
| `ORDER BY` inside `OVER` sorts the outer result | It sorts for evaluating the window function | Add an outermost `ORDER BY` for display order |
| `SUM OVER(PARTITION BY ...)` is always cumulative | Without `ORDER BY`, it typically sums the whole partition | Add `ORDER BY` and a frame when accumulation is needed |
| `SUM OVER(... ORDER BY ngay)` always adds row by row | Default `RANGE` frame can merge same-date peers | Use `ROWS` and a tiebreaker for row-by-row |
| `CURRENT ROW` in `RANGE` includes only one row | It can include all peers | Understand value-based boundaries |
| `ROW_NUMBER` on duplicate dates is always stable | Missing tiebreaker causes non-deterministic order | Add ID or finer-grained timestamp |
| `RANK` and `DENSE_RANK` are identical | `RANK` leaves gaps after ties | Pick the ranking type matching the goal |
| Adding ID to `RANK` for stability while preserving amount ties | ID makes rows non-peers | Omit tiebreakers if they change the rank definition |
| `LAST_VALUE` automatically picks the partition end | Default frame may stop at the current row | Use a frame ending at `UNBOUNDED FOLLOWING` |
| NULL in `SUM` always makes the whole sum NULL | `SUM` ignores NULL when non-NULL values exist | Distinguish all-NULL frames from frames with numbers |
| 0 and NULL are the same | 0 is a real value; NULL means missing/unknown | Preserve data semantics; use `COALESCE` thoughtfully |
| `LAG` default 0 replaces a NULL amount on the preceding row | Default only applies when no preceding row exists | Use `LAG(id)` to distinguish or handle NULL deliberately |
| Can filter `ROW_NUMBER` with `WHERE` in the same `SELECT` | Windows cannot be used directly in same-level `WHERE` in PostgreSQL | Compute in CTE/derived table, filter outside |
| `WHERE` does not affect window sums | `WHERE` removes rows before window evaluation | Compute first, then filter outside if context must stay intact |
| `ROWS 2 PRECEDING` means two days ago | `ROWS` counts row count, not calendar days | Choose a frame matching the time requirement |
| An index guarantees no sort is needed | The optimizer may choose another plan | Check `EXPLAIN` on real data |

## 23. Practice exercises with solutions

The exercises below use `wc_giao_dich` from Section 3. All statements are read-only unless noted otherwise.

### Exercise 1. Compute table-wide total while keeping all transactions

**Requirement:** display `id`, `khu_vuc`, `so_tien`, and the table-wide total amount using a window function.

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER () AS tong_toan_bo
FROM wc_giao_dich
ORDER BY id;
~~~

**Answer:** 12 rows; every row has `tong_toan_bo = 1000`.

### Exercise 2. Compute transaction count and average per region

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    COUNT(*) OVER (
        PARTITION BY khu_vuc
    ) AS so_hang_vung,
    AVG(so_tien) OVER (
        PARTITION BY khu_vuc
    ) AS avg_vung
FROM wc_giao_dich
ORDER BY khu_vuc, id;
~~~

**Answer:** Bắc 5 rows, AVG 125; Nam 5 rows, AVG 125; Trung 2 rows, AVG NULL.

### Exercise 3. Number transactions chronologically within each region

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
    ) AS stt
FROM wc_giao_dich
ORDER BY khu_vuc, stt;
~~~

**Answer:** Bắc has IDs 101–105 with `stt` 1–5; Nam 201–205 with `stt` 1–5; Trung 301–302 with `stt` 1–2.

### Exercise 4. Explain the default running total when dates collide

~~~sql
SELECT
    id,
    ngay_giao_dich,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich
    ) AS tong
FROM wc_giao_dich
WHERE khu_vuc = 'Bắc'
ORDER BY ngay_giao_dich, id;
~~~

**Question:** why do both ID 102 and ID 103 have a total of 450?

**Answer:** they share the same date 2026-10-03, making them peers under `ORDER BY ngay_giao_dich`. The default `RANGE` frame with `CURRENT ROW` extends across all peers with the same key, so both sum rows 101, 102, and 103.

### Exercise 5. Write a transaction-by-transaction running total

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

**Answer:** Bắc yields 100, 300, 450, 450, 500; Nam yields 300, 400, 500, 500, 500; Trung yields NULL on both rows.

### Exercise 6. Compare ROW_NUMBER, RANK, and DENSE_RANK in Nam

~~~sql
SELECT
    id,
    so_tien,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC NULLS LAST, id
    ) AS stt,
    RANK() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC NULLS LAST
    ) AS hang,
    DENSE_RANK() OVER (
        PARTITION BY khu_vuc
        ORDER BY so_tien DESC NULLS LAST
    ) AS hang_dac
FROM wc_giao_dich
WHERE khu_vuc = 'Nam'
ORDER BY so_tien DESC NULLS LAST, id;
~~~

**Answer:** 201 gets (1,1,1), 202 gets (2,2,2), 203 gets (3,2,2), 204 gets (4,4,3), 205 gets (5,5,4), in the order `(stt, hang, hang_dac)`.

### Exercise 7. Newest transaction in each region

~~~sql
WITH xep_hang AS (
    SELECT
        id,
        khu_vuc,
        ngay_giao_dich,
        ROW_NUMBER() OVER (
            PARTITION BY khu_vuc
            ORDER BY ngay_giao_dich DESC, id DESC
        ) AS rn
    FROM wc_giao_dich
)
SELECT id, khu_vuc, ngay_giao_dich
FROM xep_hang
WHERE rn = 1
ORDER BY khu_vuc;
~~~

**Answer:** Bắc 105, Nam 205, Trung 302. A CTE is required in PostgreSQL because a same-level `WHERE` cannot filter directly on the newly computed `ROW_NUMBER` result.

### Exercise 8. Newest transaction that has an amount

**Requirement:** like Exercise 7, but excluding transactions where `so_tien IS NULL`.

~~~sql
WITH xep_hang AS (
    SELECT
        id,
        khu_vuc,
        so_tien,
        ROW_NUMBER() OVER (
            PARTITION BY khu_vuc
            ORDER BY ngay_giao_dich DESC, id DESC
        ) AS rn
    FROM wc_giao_dich
    WHERE so_tien IS NOT NULL
)
SELECT id, khu_vuc, so_tien
FROM xep_hang
WHERE rn = 1
ORDER BY khu_vuc;
~~~

**Answer:** Bắc 105 (50), Nam 204 (0); Trung is absent. Filtering NULLs **before `ROW_NUMBER`** changes the candidate set being ranked.

### Exercise 9. Three-transaction moving average

~~~sql
SELECT
    id,
    khu_vuc,
    AVG(so_tien) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS avg_3
FROM wc_giao_dich
ORDER BY khu_vuc, ngay_giao_dich, id;
~~~

**Answer for Bắc:** ID 101 → 100; 102 → 150; 103 → 150; 104 → 175; 105 → 100. At 104, the three-transaction frame contains one NULL amount, so `AVG` divides by the remaining two values.

### Exercise 10. Retrieve the last ID of the entire partition

**Requirement:** on each transaction, attach the chronological last transaction ID of its region.

~~~sql
SELECT
    id,
    khu_vuc,
    LAST_VALUE(id) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich, id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS id_cuoi_vung
FROM wc_giao_dich
ORDER BY khu_vuc, id;
~~~

**Answer:** every Bắc row has `id_cuoi_vung = 105`; Nam = 205; Trung = 302. Without the explicit frame, default `LAST_VALUE` would return the current row's ID.

### Exercise 11. Create a named window

~~~sql
SELECT
    id,
    khu_vuc,
    COUNT(*) OVER w AS so_hang,
    SUM(so_tien) OVER w AS tong_vung
FROM wc_giao_dich
WINDOW w AS (
    PARTITION BY khu_vuc
)
ORDER BY khu_vuc, id;
~~~

**Answer:** window `w` is reused for both `COUNT` and `SUM`. Bắc/Nam have `so_hang = 5`, `tong_vung = 500`; Trung has `so_hang = 2`, `tong_vung = NULL`.

### Exercise 12. Why does regional COUNT change after WHERE?

~~~sql
SELECT
    id,
    khu_vuc,
    COUNT(*) OVER (
        PARTITION BY khu_vuc
    ) AS dem
FROM wc_giao_dich
WHERE so_tien IS NOT NULL
ORDER BY khu_vuc, id;
~~~

**Answer:** `WHERE` drops transactions with NULL amounts before the window is evaluated. Bắc has 4 rows, Nam has 4 rows, and Trung has none left. To show the 8 rows with amounts while still keeping the total transaction count of 5 for Bắc/Nam, compute `COUNT` inside a CTE first and filter in the outer `SELECT`.

### Exercise 13. Transaction share within a region

~~~sql
SELECT
    id,
    khu_vuc,
    so_tien,
    ROUND(
        100.0 * so_tien
        / NULLIF(
            SUM(so_tien) OVER (PARTITION BY khu_vuc),
            0
        ),
        2
    ) AS phan_tram
FROM wc_giao_dich
ORDER BY khu_vuc, id;
~~~

**Answer:** Bắc: ID 101 = 20%, 102 = 40%, 103 = 30%, 105 = 10%. Nam: ID 201 = 60%, 202 = 20%, 203 = 20%, 204 = 0%. Rows with NULL amounts have NULL share; Trung has no defined total amount, so it has no share.

### Exercise 14. Daily totals followed by daily running total

~~~sql
WITH theo_ngay AS (
    SELECT
        khu_vuc,
        ngay_giao_dich,
        SUM(so_tien) AS tong_ngay
    FROM wc_giao_dich
    GROUP BY khu_vuc, ngay_giao_dich
)
SELECT
    khu_vuc,
    ngay_giao_dich,
    tong_ngay,
    SUM(tong_ngay) OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM theo_ngay
ORDER BY khu_vuc, ngay_giao_dich;
~~~

**Answer for Bắc:** dates 01, 03, 05, 07 Oct have daily totals 100, 350, NULL, 50 and corresponding running totals 100, 450, 450, 500. The CTE ensures one row per day before evaluating the window.

### Exercise 15. Distinguishing ORDER BY inside vs outside OVER

~~~sql
SELECT
    id,
    khu_vuc,
    ngay_giao_dich,
    ROW_NUMBER() OVER (
        PARTITION BY khu_vuc
        ORDER BY ngay_giao_dich ASC, id ASC
    ) AS rn
FROM wc_giao_dich
ORDER BY khu_vuc DESC, id DESC;
~~~

**Question:** why can ID 105 appear first within region Bắc even though `rn = 5`?

**Answer:** `ROW_NUMBER` is evaluated in **ascending date order**, while the final `SELECT` displays rows by **descending region then descending ID**. The two `ORDER BY` clauses perform two different jobs.

## 24. Checklist before writing a window function

When faced with a requirement involving `OVER`, ask yourself:

1. **What entity must one result row represent?** If each original row must be kept, a window function may fit better than `GROUP BY`.
2. **Am I computing over the whole set or per group?** No `PARTITION BY` means one shared partition; with `PARTITION BY`, each group is evaluated separately.
3. **Is ordering inside the window actually needed?** A whole-region sum needs no ordering; `ROW_NUMBER`, `LAG`, and running totals usually do.
4. **Which columns belong in `ORDER BY` inside `OVER`?** With duplicate dates or amounts, does the result need a tiebreaker?
5. **Do I want to preserve ties?** If ranking by amount with `RANK`, adding ID could break ties.
6. **Does the function depend on the frame?** Especially `SUM`/`AVG` with `ORDER BY`, and `LAST_VALUE`.
7. **Does the default frame create peers?** With `ORDER BY` on duplicate dates, `RANGE` may include the entire same-date group.
8. **Does `ROWS` strictly mean "row count"?** Do not confuse `ROWS 2 PRECEDING` with two calendar days earlier.
9. **What do `NULL` and `0` mean?** `SUM`/`AVG` ignore `NULL`, whereas `0` participates.
10. **Does `WHERE` drop rows needed by the metric?** If you need to compute over the full set and filter display rows, use a CTE/derived table.
11. **Do you want to filter by `ROW_NUMBER`?** In PostgreSQL, compute it in an inner layer and filter in the outer layer.
12. **Is the final `ORDER BY` present?** If deterministic display or pagination is required, sort the outermost result.
13. **Can `WINDOW` reduce repeated specifications?** Useful when multiple functions share the same partition/frame.
14. **Should you inspect `EXPLAIN` or adjust indexes?** For large datasets, check the plan instead of guessing.
15. **Which DBMS will run the SQL?** Verify frame support, `NULLS FIRST/LAST`, `QUALIFY`, and version-specific functions.

## 25. Summary

**`OVER` defines the window evaluation context; `PARTITION BY` defines group boundaries; `ORDER BY` inside `OVER` defines the calculation order.** They work together without doing the same job.

- `SUM(x) OVER ()` computes the whole-set total and repeats it on every row.
- `SUM(x) OVER (PARTITION BY nhom)` computes each group's total without collapsing rows.
- `ROW_NUMBER() OVER (PARTITION BY nhom ORDER BY ngay, id)` numbers rows in a deterministic order within each group.
- `SUM(x) OVER (PARTITION BY nhom ORDER BY ngay, id ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` computes a row-by-row running total.
- When `ORDER BY` is present **without an explicit frame**, certain aggregate and value functions may use a default frame that differs from your intent; pay special attention to **rows sharing the same sort key** and `LAST_VALUE`.
- `ORDER BY` inside `OVER` serves computation, while `ORDER BY` in the outermost `SELECT` serves display order.
- `WHERE` can alter the set fed into the window; when filtering on window results, use a CTE/derived table in PostgreSQL.

Once you clearly understand the three layers **partition → order → frame**, you can confidently build group metrics, rankings, row-to-row comparisons, and running totals while keeping every analytical row intact.

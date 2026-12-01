# SUM, AVG, MIN, MAX, and NULL Handling in SQL

In sales, HR, or reporting systems, the question is often not just "which records exist?" but also **what is the total revenue**, **what is the average value**, and **what are the minimum and maximum levels**. SQL provides aggregate functions to turn multiple values into a single result:

- `SUM`: sums numeric values.
- `AVG`: computes the arithmetic mean of numeric values.
- `MIN`: finds the smallest value.
- `MAX`: finds the largest value.

However, results are easily misinterpreted when data contains **`NULL`**, when a group has no rows, when `LEFT JOIN` is used, or when a query author confuses **a value of 0** with **an unknown value**.

This lesson belongs to the **Data Aggregation** chapter of the Database SQL module. The main examples use **PostgreSQL** and a self-contained dataset; standard SQL rules are explained alongside key differences across other DBMSs.

## 1. How Do Aggregate Functions Work?

Suppose we have order revenue values:

~~~text
250000, NULL, 150000, 0, NULL, 300000, NULL, NULL
~~~

With standard `SUM`, `AVG`, `MIN`, and `MAX`, SQL **ignores `NULL` values** when evaluating the input expression. The values that actually participate are:

~~~text
250000, 150000, 0, 300000
~~~

We get:

| Aggregate | Result | Explanation |
|---|---:|---|
| `SUM(tong_tien)` | 700000 | 250000 + 150000 + 0 + 300000 |
| `AVG(tong_tien)` | 175000 | 700000 / **4 non-NULL values** |
| `MIN(tong_tien)` | 0 | The smallest value present is 0 |
| `MAX(tong_tien)` | 300000 | The largest value |
| `COUNT(tong_tien)` | 4 | Counts non-NULL values |
| `COUNT(*)` | 8 | Counts all rows, including rows where tong_tien is NULL |

**Two foundational rules:**

1. `NULL` is not automatically treated as 0. It indicates a missing or unknown value, depending on the data model.
2. `AVG(x)` divides the sum of non-NULL values by **the count of non-NULL values**, not by the total number of rows.

Visualizing the calculation flow:

~~~text
Input rows
    │
    ├── Numeric values: 250000, 150000, 0, 300000
    │       ├── SUM → 700000
    │       ├── AVG → 175000
    │       ├── MIN → 0
    │       └── MAX → 300000
    │
    └── NULL: 4 rows → do not participate in the four operations above
            └── COUNT(*) still counts these rows
~~~

When **there are no non-NULL values at all**, these functions behave differently from `COUNT`; we will examine this in detail in Section 4.

## 2. Preparing PostgreSQL Data

So that you can run all examples from scratch, let's create a simple system with customers and orders.

**Environment:** PostgreSQL in a test database. The tables use `TEMP`, so they exist within the current connection session. If your SQL client opens another connection, the temporary tables you created may no longer be visible; keep the same session while studying.

### 2.1. Creating Tables and Constraints

~~~sql
CREATE TEMP TABLE agg_khach_hang (
    id INTEGER PRIMARY KEY,
    ho_ten VARCHAR(100) NOT NULL,
    khu_vuc VARCHAR(20) NOT NULL
);

CREATE TEMP TABLE agg_don_hang (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL
        REFERENCES agg_khach_hang(id),
    ngay_dat DATE NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN ('NEW', 'PAID', 'CANCELLED')),
    tong_tien NUMERIC(12,2)
        CHECK (tong_tien >= 0)
);
~~~

The `tong_tien` column **is nullable** because it has no `NOT NULL`. The `CHECK (tong_tien >= 0)` constraint rejects negative values, but in PostgreSQL it does not automatically reject `NULL`: the check expression evaluates to UNKNOWN, and standard CHECK constraints allow that case.

In this lesson, the assumed meanings are:

- `tong_tien = 0`: the recorded value is **zero**.
- `tong_tien > 0`: a positive amount has been recorded.
- `tong_tien IS NULL`: the monetary figure is not yet available or undetermined.

This is a convention for the sample dataset, not a rule for every commercial system. In real software, a PAID order with a NULL total may be a condition requiring investigation.

### 2.2. Loading Data

~~~sql
INSERT INTO agg_khach_hang (id, ho_ten, khu_vuc) VALUES
    (1, 'An',   'Bắc'),
    (2, 'Bình', 'Nam'),
    (3, 'Chi',  'Bắc'),
    (4, 'Dũng', 'Trung');

INSERT INTO agg_don_hang
    (id, khach_hang_id, ngay_dat, trang_thai, tong_tien)
VALUES
    (101, 1, DATE '2026-11-01', 'PAID',      250000),
    (102, 1, DATE '2026-11-03', 'NEW',       NULL),
    (103, 1, DATE '2026-11-05', 'PAID',      150000),
    (104, 2, DATE '2026-11-02', 'PAID',      0),
    (105, 2, DATE '2026-11-04', 'CANCELLED', NULL),
    (106, 2, DATE '2026-11-07', 'PAID',      300000),
    (107, 4, DATE '2026-11-08', 'NEW',       NULL),
    (108, 4, DATE '2026-11-09', 'PAID',      NULL);
~~~

### 2.3. Inspecting the Rows

~~~sql
SELECT
    dh.id,
    kh.ho_ten,
    dh.trang_thai,
    dh.ngay_dat,
    dh.tong_tien
FROM agg_don_hang AS dh
JOIN agg_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
ORDER BY dh.id;
~~~

| id | ho_ten | trang_thai | ngay_dat | tong_tien |
|---:|---|---|---|---:|
| 101 | An | PAID | 2026-11-01 | 250000 |
| 102 | An | NEW | 2026-11-03 | NULL |
| 103 | An | PAID | 2026-11-05 | 150000 |
| 104 | Bình | PAID | 2026-11-02 | 0 |
| 105 | Bình | CANCELLED | 2026-11-04 | NULL |
| 106 | Bình | PAID | 2026-11-07 | 300000 |
| 107 | Dũng | NEW | 2026-11-08 | NULL |
| 108 | Dũng | PAID | 2026-11-09 | NULL |

Note: **Chi exists in the customers table but has no orders yet**. Dũng has two orders, **both with NULL `tong_tien`**. Bình has one order with an amount of **0**. These are three distinct cases that are critical when using aggregation and JOINs.

## 3. SUM: Summing Non-NULL Values

### 3.1. Basic Syntax

~~~sql
SELECT SUM(tong_tien) AS tong_tat_ca
FROM agg_don_hang;
~~~

Result: `700000`.

Corresponding calculation:

\[
250000 + 150000 + 0 + 300000 = 700000
\]

The four rows with `tong_tien = NULL` do not participate in the addition. Zero is still a **valid participating value**, though it does not change the sum.

### 3.2. SUM of an Expression

`SUM` does not have to take only a column name; it can aggregate a computed expression:

~~~sql
-- Syntax example with a line-items table having columns so_luong, don_gia:
SELECT SUM(so_luong * don_gia) AS tong_gia_tri
FROM chi_tiet_don;
~~~

The query above is an **example for a hypothetical `chi_tiet_don` table**, not the temporary tables created in Section 2. If each row has a quantity and unit price, `SUM(so_luong * don_gia)` sums the extended price of each line.

**Important:** if either `so_luong` or `don_gia` is NULL, that row's multiplication evaluates to NULL and will be ignored by `SUM`. If the business requires price and quantity to always be present, add `NOT NULL` in the table definition and validate the data.

### 3.3. SUM Does Not Automatically Distinguish Order Statuses

~~~sql
SELECT SUM(tong_tien)
FROM agg_don_hang;
~~~

The result 700000 is the sum across **all statuses** that have a monetary value, because there is no filter condition. If you want the sum for paid orders only:

~~~sql
SELECT SUM(tong_tien) AS tong_paid
FROM agg_don_hang
WHERE trang_thai = 'PAID';
~~~

On this dataset the result is still 700000, because the NEW and CANCELLED orders happen to have NULL amounts. That is an **accidental trait of the sample data**, not proof that the status filter does not matter. In a real system, NEW orders can have monetary values and should not automatically be counted as paid revenue.

## 4. AVG: Arithmetic Mean and the Real Denominator

`AVG(x)` computes the average over **non-NULL** `x` values.

~~~sql
SELECT
    AVG(tong_tien) AS trung_binh_tien_don,
    COUNT(*) AS tong_so_don,
    COUNT(tong_tien) AS so_don_co_so_tien
FROM agg_don_hang;
~~~

Result:

| trung_binh_tien_don | tong_so_don | so_don_co_so_tien |
|---:|---:|---:|
| 175000 | 8 | 4 |

The denominator of AVG is **4**, not 8.

\[
AVG(tong\_tien)
=\frac{250000+150000+0+300000}{4}
=175000
\]

### 4.1. AVG Ignores NULL but Does Not Ignore Zero

Bình's order 104 has an amount of **0**. The value 0 participates in AVG and lowers the average. This is right: 0 is a recorded fact, while NULL is a missing value.

A common misconception is that AVG only includes positive numbers. In reality, it accepts any **non-NULL** value, including 0 or negative numbers if the data type and constraints permit them.

### 4.2. AVG(COALESCE(x, 0)) Changes the Meaning

Compare:

~~~sql
SELECT
    AVG(tong_tien) AS avg_bo_qua_null,
    AVG(COALESCE(tong_tien, 0)) AS avg_coi_null_la_0
FROM agg_don_hang;
~~~

Result:

| avg_bo_qua_null | avg_coi_null_la_0 |
|---:|---:|
| 175000 | 87500 |

Explanation:

- `AVG(tong_tien)` has 4 values: 250000, 150000, 0, 300000 → 700000 / 4.
- `AVG(COALESCE(tong_tien, 0))` replaces all 4 NULLs with 0 **before computing AVG** → 700000 / 8.

Neither formula is universally right. If NULL means "no data yet," turning it into 0 can skew the report. If business rules define NULL as **intentionally treated as 0**, document that rule clearly and consider why the data is stored as NULL instead of 0.

### 4.3. AVG per Order or per Customer?

Average **order value** and average **total spend per customer** are two different metrics.

- `AVG(tong_tien)` on the orders table: average across orders that have an amount.
- Aggregating `SUM(tong_tien)` by customer and then taking `AVG` outside: average of **customer totals**, where handling of NULL/zero-order groups must be explicitly defined.

Aggregation order matters. If customers have different numbers of orders, the average of group averages **does not automatically equal** the average across all orders. Section 13 illustrates weighted averages.

## 5. MIN and MAX: Finding Minimum and Maximum Values

### 5.1. MIN and MAX on Numeric Columns

~~~sql
SELECT
    MIN(tong_tien) AS gia_tri_nho_nhat,
    MAX(tong_tien) AS gia_tri_lon_nhat
FROM agg_don_hang;
~~~

Result:

| gia_tri_nho_nhat | gia_tri_lon_nhat |
|---:|---:|
| 0 | 300000 |

`MIN` ignores NULL and returns **0** because the data actually contains an order with total 0. `MAX` returns 300000. If you want to find **the smallest positive value**, you must filter:

~~~sql
SELECT MIN(tong_tien) AS tien_duong_nho_nhat
FROM agg_don_hang
WHERE tong_tien > 0;
~~~

Result: `150000`.

Do not assume `MIN(tong_tien)` means "the smallest positive order amount": MIN does not know "positive" is a business condition unless you write that filter.

### 5.2. MIN and MAX Are Not Only for Numbers

They can also aggregate dates, timestamps, and other data types with comparison rules.

~~~sql
SELECT
    MIN(ngay_dat) AS ngay_dat_som_nhat,
    MAX(ngay_dat) AS ngay_dat_muon_nhat
FROM agg_don_hang;
~~~

Result:

| ngay_dat_som_nhat | ngay_dat_muon_nhat |
|---|---|
| 2026-11-01 | 2026-11-09 |

Another example:

~~~sql
SELECT
    MIN(ho_ten) AS ten_nho_nhat_theo_collation,
    MAX(ho_ten) AS ten_lon_nhat_theo_collation
FROM agg_khach_hang;
~~~

For string types, ordering depends on **collation** (rules for comparing characters, Vietnamese accents, and letter case). `MIN(ho_ten)` does not mean "shortest name"; it is the value that sorts earliest according to the database's collation rules.

### 5.3. MIN/MAX Value vs. Retrieving the Full Row Are Two Different Requirements

~~~sql
SELECT MAX(tong_tien)
FROM agg_don_hang;
~~~

returns **the highest value**, not the full details of the order with that value. If you want the orders matching the maximum value:

~~~sql
SELECT id, khach_hang_id, tong_tien
FROM agg_don_hang
WHERE tong_tien = (
    SELECT MAX(tong_tien)
    FROM agg_don_hang
)
ORDER BY id;
~~~

With the sample data, this query returns order **106**. If multiple orders tie for the maximum value, it returns **multiple rows**. If you want only one row with a tie-breaker rule, you can use `ORDER BY tong_tien DESC NULLS LAST, id` followed by `LIMIT 1` in PostgreSQL.

Do not use `MAX(id)` to infer "latest order" unless IDs are guaranteed to reflect business time. When you need the latest record, use a timestamp column along with an explicit tie-breaker criterion.

## 6. Three Different Situations: Value 0, All NULL, and No Rows

Accurately distinguishing these three situations prevents misleading reports.

### 6.1. At Least One Value Is 0

For example, Bình's order 104 has `tong_tien = 0`. Even though aggregate functions ignore NULL, 0 is still treated as a valid value:

~~~sql
SELECT
    SUM(tong_tien),
    AVG(tong_tien),
    MIN(tong_tien),
    MAX(tong_tien)
FROM agg_don_hang
WHERE id = 104;
~~~

Result: **0, 0, 0, 0**.

### 6.2. Rows Exist, but Every Value Is NULL

Dũng's two orders (107, 108) both have NULL `tong_tien`:

~~~sql
SELECT
    COUNT(*) AS so_hang,
    COUNT(tong_tien) AS so_gia_tri,
    SUM(tong_tien) AS tong,
    AVG(tong_tien) AS trung_binh,
    MIN(tong_tien) AS nho_nhat,
    MAX(tong_tien) AS lon_nhat
FROM agg_don_hang
WHERE khach_hang_id = 4;
~~~

Result:

| so_hang | so_gia_tri | tong | trung_binh | nho_nhat | lon_nhat |
|---:|---:|---|---|---|---|
| 2 | 0 | NULL | NULL | NULL | NULL |

There are **2 rows**, but zero numeric values available to compute sum, average, min, or max.

### 6.3. No Rows Match the Condition

~~~sql
SELECT
    COUNT(*) AS so_hang,
    COUNT(tong_tien) AS so_gia_tri,
    SUM(tong_tien) AS tong,
    AVG(tong_tien) AS trung_binh,
    MIN(tong_tien) AS nho_nhat,
    MAX(tong_tien) AS lon_nhat
FROM agg_don_hang
WHERE khach_hang_id = 3;
~~~

Because Chi has no orders, the input set is empty. When aggregating **without GROUP BY**, the query still returns **one row**:

| so_hang | so_gia_tri | tong | trung_binh | nho_nhat | lon_nhat |
|---:|---:|---|---|---|---|
| 0 | 0 | NULL | NULL | NULL | NULL |

In standard SQL:

- `COUNT(*)` on an empty set → **0**.
- `COUNT(column)` on an empty set → **0**.
- `SUM`, `AVG`, `MIN`, `MAX` on an empty set → **NULL**.

An aggregate result row with NULL columns **does not mean a source data row was found**.

### 6.4. Quick Comparison Table

| Input situation | COUNT(*) | COUNT(x) | SUM(x) | AVG(x) | MIN(x) | MAX(x) |
|---|---:|---:|---|---|---|---|
| One row, x = 0 | 1 | 1 | 0 | 0 | 0 | 0 |
| Two rows, both x NULL | 2 | 0 | NULL | NULL | NULL | NULL |
| No rows | 0 | 0 | NULL | NULL | NULL | NULL |
| Two rows, x = 0 and 100 | 2 | 2 | 100 | 50 | 0 | 100 |
| Two rows, x = NULL and 100 | 2 | 1 | 100 | 100 | 100 | 100 |

This table is very handy when verifying metrics displayed on dashboards or APIs.

## 7. Where Is the Right Place for COALESCE?

`COALESCE(a, b, ...)` returns its first non-NULL argument. It is often used to display **0 instead of a NULL aggregate result**, but where you place `COALESCE` can alter the calculation's meaning.

### 7.1. COALESCE Wrapping SUM

~~~sql
SELECT
    COALESCE(SUM(tong_tien), 0) AS tong_hien_thi
FROM agg_don_hang
WHERE khach_hang_id = 4;
~~~

Result: `0` instead of SUM returning NULL.

This is appropriate **if the UI simply needs to show 0 when no sum can be computed**. However, it blurs the distinction between "the true sum is 0" and "there were no values to sum."

You can include extra metrics to clarify:

~~~sql
SELECT
    COUNT(*) AS so_don,
    COUNT(tong_tien) AS so_don_co_tien,
    COALESCE(SUM(tong_tien), 0) AS tong_hien_thi
FROM agg_don_hang
WHERE khach_hang_id = 4;
~~~

The result is `so_don = 2`, `so_don_co_tien = 0`, `tong_hien_thi = 0`. That way, the reader knows the 0 is a **display fallback**, not the sum of actual monetary values.

### 7.2. COALESCE Inside SUM

~~~sql
SELECT SUM(COALESCE(tong_tien, 0)) AS tong
FROM agg_don_hang
WHERE khach_hang_id = 4;
~~~

Dũng has two rows, and each NULL is turned into 0 before summing, so the result is **0**.

But on an **empty set**:

~~~sql
SELECT SUM(COALESCE(tong_tien, 0)) AS tong
FROM agg_don_hang
WHERE khach_hang_id = 3;
~~~

the result is still **NULL**: there are no input rows for the inner expression to evaluate on.

Therefore:

| Expression | Two rows all NULL | No rows |
|---|---|---|
| `SUM(x)` | NULL | NULL |
| `SUM(COALESCE(x, 0))` | 0 | NULL |
| `COALESCE(SUM(x), 0)` | 0 | 0 |
| `COALESCE(SUM(COALESCE(x, 0)), 0)` | 0 | 0 |

If you only need to display 0 when there is no total, `COALESCE(SUM(x), 0)` is usually shorter and states the intent more clearly.

### 7.3. COALESCE Outside AVG vs. Inside AVG

~~~sql
SELECT
    COALESCE(AVG(tong_tien), 0) AS avg_hien_thi,
    AVG(COALESCE(tong_tien, 0)) AS avg_null_thanh_0
FROM agg_don_hang;
~~~

With the sample data:

- `COALESCE(AVG(tong_tien),0)` → **175000**, because AVG already has a value, so COALESCE does not change the denominator.
- `AVG(COALESCE(tong_tien,0))` → **87500**, because every NULL becomes 0 and enters the denominator.

The two queries differ only in where `COALESCE` is placed, yet they **define different metrics**. For analytics, this is a major business decision.

### 7.4. When Should NULL Not Be Turned into 0?

For example, a PAID order with a NULL `tong_tien` might indicate missing invoice data. Displaying 0 without signaling missing data can mislead readers into thinking the order was confirmed at zero value.

You can return both the result and data completeness status:

~~~sql
SELECT
    COUNT(*) AS so_don,
    COUNT(tong_tien) AS so_don_co_so_tien,
    SUM(tong_tien) AS tong_chua_thay_the_null,
    COALESCE(SUM(tong_tien), 0) AS tong_de_hien_thi
FROM agg_don_hang
WHERE trang_thai = 'PAID';
~~~

A report that requires high data quality should expose **source data completeness** alongside the displayed total.

## 8. GROUP BY: Aggregating by Group

Without `GROUP BY`, aggregate functions typically produce one overall result for the row set. With `GROUP BY`, each group produces one summary row.

### 8.1. By Order Status

~~~sql
SELECT
    trang_thai,
    COUNT(*) AS so_don,
    COUNT(tong_tien) AS so_don_co_tien,
    SUM(tong_tien) AS tong,
    AVG(tong_tien) AS trung_binh,
    MIN(tong_tien) AS nho_nhat,
    MAX(tong_tien) AS lon_nhat
FROM agg_don_hang
GROUP BY trang_thai
ORDER BY trang_thai;
~~~

Logical result:

| trang_thai | so_don | so_don_co_tien | tong | trung_binh | nho_nhat | lon_nhat |
|---|---:|---:|---|---|---|---|
| CANCELLED | 1 | 0 | NULL | NULL | NULL | NULL |
| NEW | 2 | 0 | NULL | NULL | NULL | NULL |
| PAID | 5 | 4 | 700000 | 175000 | 0 | 300000 |

PAID has five orders: 101, 103, 104, 106, 108. However, order 108 has a NULL amount, so only **four values** participate in SUM/AVG/MIN/MAX. Both NEW and CANCELLED form groups (because rows exist), but every `tong_tien` in those groups is NULL.

### 8.2. WHERE Filters Rows Before GROUP BY

~~~sql
SELECT
    khach_hang_id,
    SUM(tong_tien) AS tong_paid
FROM agg_don_hang
WHERE trang_thai = 'PAID'
GROUP BY khach_hang_id
ORDER BY khach_hang_id;
~~~

Result:

| khach_hang_id | tong_paid |
|---:|---|
| 1 | 400000 |
| 2 | 300000 |
| 4 | NULL |

Dũng has PAID order 108, so Dũng's group exists, though that order's `tong_tien` is NULL. Chi has no orders at all, so **no group** appears in the result.

Rows excluded by `WHERE` never enter the aggregation. Changing the status condition or adding a date filter can also change the `AVG` denominator and `SUM` values.

### 8.3. HAVING Filters Groups After Aggregation

Requirement: find customers with **PAID total greater than 300000**.

~~~sql
SELECT
    khach_hang_id,
    SUM(tong_tien) AS tong_paid
FROM agg_don_hang
WHERE trang_thai = 'PAID'
GROUP BY khach_hang_id
HAVING SUM(tong_tien) > 300000
ORDER BY khach_hang_id;
~~~

The result contains only customer **1 — An, total 400000**. Bình has exactly 300000 and does not satisfy the strictly-greater-than condition.

**Distinction:**

- `WHERE trang_thai = 'PAID'` filters **source rows** before `GROUP BY`.
- `HAVING SUM(tong_tien) > 300000` filters **aggregated groups**.

You cannot normally write `WHERE SUM(tong_tien) > 300000` at the same query level, because `WHERE` is not evaluated on group-level aggregates.

### 8.4. GROUP BY on a Nullable Column

When grouping by a nullable column, SQL groups rows with a NULL grouping key into **a single NULL group**. This differs from ordinary comparisons like `NULL = NULL`, which evaluate to UNKNOWN.

For example, in a table with a nullable `khu_vuc` column, rows missing a region appear together in one group under `GROUP BY khu_vuc`. However, having a NULL group does not make it an actual geographic region; in a report, label it explicitly as "Unspecified."

## 9. LEFT JOIN: Keeping Groups Without Related Records

A common requirement: **display all customers**, including those without orders, along with order count and total amount.

If you `GROUP BY` only from the orders table, customer Chi cannot appear because Chi has no orders. You must use the customers table as the left-hand source:

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COUNT(dh.id) AS so_don,
    COUNT(dh.tong_tien) AS so_don_co_tien,
    SUM(dh.tong_tien) AS tong,
    AVG(dh.tong_tien) AS trung_binh,
    MIN(dh.tong_tien) AS nho_nhat,
    MAX(dh.tong_tien) AS lon_nhat
FROM agg_khach_hang AS kh
LEFT JOIN agg_don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

Result:

| id | ho_ten | so_don | so_don_co_tien | tong | trung_binh | nho_nhat | lon_nhat |
|---:|---|---:|---:|---|---|---|---|
| 1 | An | 3 | 2 | 400000 | 200000 | 150000 | 250000 |
| 2 | Bình | 3 | 2 | 300000 | 150000 | 0 | 300000 |
| 3 | Chi | 0 | 0 | NULL | NULL | NULL | NULL |
| 4 | Dũng | 2 | 0 | NULL | NULL | NULL | NULL |

This result is very instructive:

- **An:** three orders, but only two have `tong_tien`. Sum 400000, AVG 200000.
- **Bình:** three orders, two amounts of 0 and 300000. AVG 150000, MIN 0.
- **Chi:** no orders, yet has a row thanks to `LEFT JOIN`. Total amount is NULL.
- **Dũng:** has two orders, but both amounts are NULL; total amount is also NULL.

### 9.1. Why Use COUNT(dh.id), Not COUNT(*)?

In a `LEFT JOIN`, if a customer has no orders, SQL still keeps one row representing that customer, with **right-side columns set to NULL**. Therefore:

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COUNT(*) AS so_hang_sau_join,
    COUNT(dh.id) AS so_don_that
FROM agg_khach_hang AS kh
LEFT JOIN agg_don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

Result:

| ho_ten | so_hang_sau_join | so_don_that |
|---|---:|---:|
| An | 3 | 3 |
| Bình | 3 | 3 |
| Chi | 1 | 0 |
| Dũng | 2 | 2 |

`COUNT(*)` counts the row preserved by `LEFT JOIN`, giving Chi **1**, even though Chi has no orders. `COUNT(dh.id)` ignores the NULL from the orders side and accurately returns **0**. Because `dh.id` is the primary key and non-NULL for real orders, it is the right column for counting matching orders.

### 9.2. Displaying 0 Total While Still Showing Completeness

~~~sql
SELECT
    kh.ho_ten,
    COUNT(dh.id) AS so_don,
    COUNT(dh.tong_tien) AS so_don_co_tien,
    COALESCE(SUM(dh.tong_tien), 0) AS tong_hien_thi
FROM agg_khach_hang AS kh
LEFT JOIN agg_don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

| ho_ten | so_don | so_don_co_tien | tong_hien_thi |
|---|---:|---:|---:|
| An | 3 | 2 | 400000 |
| Bình | 3 | 2 | 300000 |
| Chi | 0 | 0 | 0 |
| Dũng | 2 | 0 | 0 |

Chi and Dũng both have `tong_hien_thi = 0`, yet they **are not in the same data state**. Chi has no orders; Dũng has orders whose amounts are undetermined. The two additional count columns distinguish those cases.

### 9.3. Put the Condition in ON or WHERE?

Requirement: keep all customers, but aggregate only **PAID orders**. Place the status condition in `ON`:

~~~sql
SELECT
    kh.ho_ten,
    COUNT(dh.id) AS so_don_paid,
    SUM(dh.tong_tien) AS tong_paid
FROM agg_khach_hang AS kh
LEFT JOIN agg_don_hang AS dh
    ON dh.khach_hang_id = kh.id
   AND dh.trang_thai = 'PAID'
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

The result retains all four customers. If you move `dh.trang_thai = 'PAID'` into the outer `WHERE`, customers without PAID orders are dropped because the NULL values on the orders side fail the condition.

**Rule:** in a `LEFT JOIN`, conditions determining **which right-side rows may match** belong in `ON` when you want to preserve every row from the left table.

## 10. Conditional Aggregation

Many reports must show metrics for different conditions on the same row, such as PAID order count, NEW order count, and PAID total amount.

### 10.1. PostgreSQL: FILTER

PostgreSQL supports `FILTER (WHERE ...)` on many aggregate functions:

~~~sql
SELECT
    COUNT(*) AS tong_so_don,
    COUNT(*) FILTER (
        WHERE trang_thai = 'PAID'
    ) AS so_don_paid,
    COUNT(*) FILTER (
        WHERE trang_thai = 'NEW'
    ) AS so_don_new,
    COUNT(*) FILTER (
        WHERE trang_thai = 'CANCELLED'
    ) AS so_don_huy,
    SUM(tong_tien) FILTER (
        WHERE trang_thai = 'PAID'
    ) AS tong_paid,
    AVG(tong_tien) FILTER (
        WHERE trang_thai = 'PAID'
    ) AS avg_paid
FROM agg_don_hang;
~~~

Result:

| tong_so_don | so_don_paid | so_don_new | so_don_huy | tong_paid | avg_paid |
|---:|---:|---:|---:|---:|---:|
| 8 | 5 | 2 | 1 | 700000 | 175000 |

`FILTER` feeds only matching rows into **that specific aggregate function**, without removing rows from the entire `SELECT` query.

### 10.2. SUM with FILTER Still Ignores NULL

~~~sql
SELECT
    COUNT(*) FILTER (
        WHERE trang_thai = 'PAID'
    ) AS so_don_paid,
    COUNT(tong_tien) FILTER (
        WHERE trang_thai = 'PAID'
    ) AS so_paid_co_tien,
    SUM(tong_tien) FILTER (
        WHERE trang_thai = 'PAID'
    ) AS tong_paid
FROM agg_don_hang;
~~~

Result: **5 PAID orders, 4 PAID orders with amounts, total 700000**. `FILTER` selects rows by status; afterward, `COUNT(col)` and `SUM(col)` still apply their NULL-ignoring rules to the argument.

Filtering for NEW:

~~~sql
SELECT
    COUNT(*) FILTER (WHERE trang_thai = 'NEW') AS so_new,
    SUM(tong_tien) FILTER (WHERE trang_thai = 'NEW') AS tong_new
FROM agg_don_hang;
~~~

Result: `so_new = 2`, `tong_new = NULL` because neither NEW order has a monetary value.

### 10.3. CASE WHEN for Conditional Aggregation

For broader cross-DBMS portability, place `CASE` inside the aggregate function:

~~~sql
SELECT
    SUM(
        CASE
            WHEN trang_thai = 'PAID' THEN tong_tien
            ELSE NULL
        END
    ) AS tong_paid,
    COUNT(
        CASE
            WHEN trang_thai = 'PAID' THEN 1
            ELSE NULL
        END
    ) AS so_don_paid
FROM agg_don_hang;
~~~

Result: `tong_paid = 700000`, `so_don_paid = 5`.

Because `SUM` ignores NULL, writing `SUM(CASE WHEN ... THEN tong_tien END)` is equivalent to passing only the amounts of matching rows. `COUNT(CASE WHEN ... THEN 1 END)` counts **matching rows**, regardless of whether that row's amount is NULL.

### 10.4. ELSE 0 and ELSE NULL Are Not Always the Same

~~~sql
SELECT
    SUM(CASE
            WHEN trang_thai = 'PAID' THEN tong_tien
            ELSE NULL
        END) AS tong_paid_null,
    SUM(CASE
            WHEN trang_thai = 'PAID' THEN tong_tien
            ELSE 0
        END) AS tong_paid_zero
FROM agg_don_hang;
~~~

On the current dataset, both columns equal 700000. However, when a group contains only NEW orders (no PAID rows):

- `ELSE NULL` → SUM returns **NULL**.
- `ELSE 0` → SUM returns **0**, because non-PAID rows are replaced with 0.

This difference becomes especially clear when grouping by customer. Dũng has one NEW order and one PAID order with a NULL amount. `SUM(CASE WHEN PAID THEN tong_tien END)` returns NULL, while `SUM(CASE WHEN PAID THEN tong_tien ELSE 0 END)` returns 0 due to the NEW row.

Do not arbitrarily convert NULL to 0 when undetermined revenue has a different business meaning from confirmed zero revenue.

## 11. SUM(DISTINCT) and AVG(DISTINCT): Not a Fix for JOIN Row Multiplication

Alongside the standard forms:

~~~sql
SUM(tong_tien)
AVG(tong_tien)
~~~

SQL also supports `DISTINCT` variants for eligible functions:

~~~sql
SUM(DISTINCT tong_tien)
AVG(DISTINCT tong_tien)
~~~

`DISTINCT` removes **duplicate expression values** prior to aggregation—it does not deduplicate orders by ID.

### 11.1. Small Example with Duplicate Numbers

~~~sql
SELECT
    SUM(x) AS tong_thuong,
    SUM(DISTINCT x) AS tong_distinct,
    ROUND(AVG(x), 2) AS avg_thuong,
    ROUND(AVG(DISTINCT x), 2) AS avg_distinct
FROM (
    VALUES
        (100::NUMERIC),
        (100::NUMERIC),
        (200::NUMERIC),
        (NULL::NUMERIC)
) AS v(x);
~~~

Result:

| tong_thuong | tong_distinct | avg_thuong | avg_distinct |
|---:|---:|---:|---:|
| 400 | 300 | 133.33 | 150.00 |

- Standard SUM: 100 + 100 + 200 = 400.
- SUM DISTINCT: 100 + 200 = 300.
- Standard AVG: 400 / 3 ≈ 133.33.
- AVG DISTINCT: 300 / 2 = 150.

If two **different orders happen to have the exact same monetary value**, both must be included in total revenue. Using `SUM(DISTINCT tong_tien)` would wrongly drop one value and corrupt the report.

### 11.2. DISTINCT Does Not Replace Understanding JOIN Keys

If data is duplicated by a one-to-many JOIN, what needs fixing is the **grain and JOIN condition**, not erasing identical amounts with `DISTINCT`. The next section demonstrates this concretely.

## 12. Avoiding Wrong SUM/AVG When JOIN Multiplies Rows

Suppose you join orders with line items. Each order can have multiple detail lines; if you sum the **order's** `tong_tien` after the JOIN, the same order gets counted repeatedly.

### 12.1. Creating Line-Item Data

~~~sql
CREATE TEMP TABLE agg_dong_hang (
    don_hang_id INTEGER NOT NULL
        REFERENCES agg_don_hang(id),
    so_thu_tu INTEGER NOT NULL,
    mo_ta VARCHAR(100) NOT NULL,
    PRIMARY KEY (don_hang_id, so_thu_tu)
);

INSERT INTO agg_dong_hang (don_hang_id, so_thu_tu, mo_ta) VALUES
    (101, 1, 'Product A'),
    (101, 2, 'Product B'),
    (103, 1, 'Product C'),
    (104, 1, 'Product D'),
    (106, 1, 'Product E'),
    (106, 2, 'Product F');
~~~

Order 101 has two lines, 103 has one line, 104 has one line, and 106 has two lines. Order 108 is PAID but has no lines yet.

### 12.2. Query Prone to Double Counting

~~~sql
SELECT SUM(dh.tong_tien) AS tong_bi_nhan
FROM agg_don_hang AS dh
JOIN agg_dong_hang AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.trang_thai = 'PAID';
~~~

Result:

\[
250000 \times 2 + 150000 + 0 + 300000 \times 2
= 1250000
\]

**1,250,000 is the wrong total** if you are asking for the total amount across orders. Order 101's 250000 was added twice, and order 106's 300000 was also added twice.

### 12.3. Aggregating Correctly at the Right Level

If the total amount already lives on the orders table, sum **directly from the orders table**:

~~~sql
SELECT SUM(tong_tien) AS tong_paid_dung
FROM agg_don_hang
WHERE trang_thai = 'PAID';
~~~

Result: **700000**.

If you still need the detail line count, aggregate the detail lines to **one row per order** before joining:

~~~sql
SELECT
    dh.id,
    dh.tong_tien,
    COALESCE(ct.so_dong, 0) AS so_dong_chi_tiet
FROM agg_don_hang AS dh
LEFT JOIN (
    SELECT
        don_hang_id,
        COUNT(*) AS so_dong
    FROM agg_dong_hang
    GROUP BY don_hang_id
) AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.trang_thai = 'PAID'
ORDER BY dh.id;
~~~

The derived table `ct` has at most one row per order, so it does not multiply rows in `dh`.

**Key principle:** before aggregating across a JOIN, ask **does each result row represent one order, one customer, or one detail line?**. Calculations must be performed at the right *grain* of the data.

## 13. Weighted Averages and Misleading AVG Calculations

`AVG(x)` gives every row with a non-NULL `x` **equal weight**. This works when each row represents the same kind of entity, but can be wrong when each row represents a group of differing size.

### 13.1. Example: Quantity-Weighted Average Price

Suppose there are two line items:

| Quantity | Unit price |
|---:|---:|
| 2 | 100 |
| 1 | 300 |

Running `AVG(don_gia)` across the two lines gives (100 + 300) / 2 = **200**. However, the average price **per unit actually sold** must be weighted by quantity:

\[
\frac{2 \times 100 + 1 \times 300}{2 + 1}
=\frac{500}{3}
\approx 166.67
\]

PostgreSQL SQL:

~~~sql
SELECT
    ROUND(AVG(don_gia), 2) AS avg_theo_dong,
    ROUND(
        SUM(so_luong * don_gia)
        / NULLIF(SUM(so_luong), 0),
        2
    ) AS avg_theo_so_luong
FROM (
    VALUES
        (2::NUMERIC, 100::NUMERIC),
        (1::NUMERIC, 300::NUMERIC)
) AS v(so_luong, don_gia);
~~~

Result: `avg_theo_dong = 200.00`, `avg_theo_so_luong = 166.67`.

`NULLIF(SUM(so_luong), 0)` turns a zero denominator into NULL to prevent division-by-zero errors. When the denominator is NULL, the division expression evaluates to NULL; the application can show a "cannot calculate" state instead of rounding to 0.

### 13.2. Average of Averages

For example, customer A has 100 orders and customer B has 1 order. A's average order amount is 100, and B's is 1000.

The average of the two numbers **(100 + 1000)/2 = 550** is the **average across the two customers**, giving each customer equal weight. Yet the average across all **101 orders** must be:

\[
\frac{100 \times 100 + 1 \times 1000}{101}
\approx 108.91
\]

Do not treat those two calculations as the same metric. When aggregating across groups of different sizes, explicitly decide the denominator and weighting before writing `AVG`.

### 13.3. AVG on Integer Columns

The return type and division behavior of `AVG` depend on the DBMS and input data type. In PostgreSQL, `AVG` over integer types typically returns `NUMERIC`, but you cannot assume every DBMS preserves fractional digits in the same way.

If exact fractional precision is required, cast appropriately:

~~~sql
SELECT AVG(so_nguyen::NUMERIC) AS avg_chinh_xac
FROM (
    VALUES (1), (2)
) AS v(so_nguyen);
~~~

The PostgreSQL result is **1.5**. On other systems, the cast syntax may be `CAST(so_nguyen AS DECIMAL(...))`.

For monetary amounts, prefer `NUMERIC/DECIMAL` over binary floating-point types when exact decimal arithmetic is required, and apply rounding rules at the proper business layer.

## 14. MIN/MAX Over Time and Grouped Data

### 14.1. First and Last Order Date for Each Customer

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    MIN(dh.ngay_dat) AS ngay_dat_dau,
    MAX(dh.ngay_dat) AS ngay_dat_cuoi
FROM agg_khach_hang AS kh
LEFT JOIN agg_don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

Result:

| ho_ten | ngay_dat_dau | ngay_dat_cuoi |
|---|---|---|
| An | 2026-11-01 | 2026-11-05 |
| Bình | 2026-11-02 | 2026-11-07 |
| Chi | NULL | NULL |
| Dũng | 2026-11-08 | 2026-11-09 |

Chi has no orders, so MIN/MAX dates are NULL. Dũng has both order dates populated even though both orders have NULL amounts: **NULL is handled independently for each aggregate expression**. `MIN(ngay_dat)` does not depend on `tong_tien` unless the query includes a filter involving it.

### 14.2. Finding the Customer with the Latest Order

The query:

~~~sql
SELECT MAX(ngay_dat) AS ngay_cuoi_cung
FROM agg_don_hang;
~~~

returns only **2026-11-09**, not the customer's name. If you want the full details of the latest order:

~~~sql
SELECT
    dh.id,
    kh.ho_ten,
    dh.ngay_dat
FROM agg_don_hang AS dh
JOIN agg_khach_hang AS kh
    ON kh.id = dh.khach_hang_id
WHERE dh.ngay_dat = (
    SELECT MAX(ngay_dat)
    FROM agg_don_hang
)
ORDER BY dh.id;
~~~

The result is Dũng's order **108**. When multiple orders share the latest date, the query returns multiple rows, matching the requirement "all orders on the latest date."

### 14.3. MAX of Status Is Not the Highest-Priority Status

`MAX(trang_thai)` on a string column picks the largest value according to the DBMS's collation rules, not the highest-priority status. To find a priority status, **define ranking explicitly via CASE or a configuration table** before picking the rank, rather than applying string MIN/MAX and attaching arbitrary business meaning.

## 15. How Do Window Aggregate Functions Differ from GROUP BY?

`GROUP BY` collapses multiple rows into one row per group. In PostgreSQL and many other DBMSs, the same `SUM`/`AVG`/`MIN`/`MAX` functions can also be used as **window functions** with `OVER(...)`: keeping each detail row and adding the aggregate result over a window.

~~~sql
SELECT
    id,
    khach_hang_id,
    tong_tien,
    SUM(tong_tien) OVER (
        PARTITION BY khach_hang_id
    ) AS tong_tien_cua_khach,
    AVG(tong_tien) OVER (
        PARTITION BY khach_hang_id
    ) AS avg_tien_cua_khach
FROM agg_don_hang
ORDER BY khach_hang_id, id;
~~~

Each order still appears as its own row; the two computed columns repeat the corresponding customer's total and average.

| Order | Customer | tong_tien | tong_tien_cua_khach | avg_tien_cua_khach |
|---:|---:|---:|---|---|
| 101 | An | 250000 | 400000 | 200000 |
| 102 | An | NULL | 400000 | 200000 |
| 103 | An | 150000 | 400000 | 200000 |
| 104 | Bình | 0 | 300000 | 150000 |
| 105 | Bình | NULL | 300000 | 150000 |
| 106 | Bình | 300000 | 300000 | 150000 |
| 107 | Dũng | NULL | NULL | NULL |
| 108 | Dũng | NULL | NULL | NULL |

Window aggregate functions still apply the rule of ignoring NULL in their argument. However, **the number of result rows is not collapsed** as in `GROUP BY`.

If you add `ORDER BY` inside `OVER` to compute a running total, specify an appropriate frame, for example:

~~~sql
SELECT
    id,
    khach_hang_id,
    ngay_dat,
    tong_tien,
    SUM(tong_tien) OVER (
        PARTITION BY khach_hang_id
        ORDER BY ngay_dat, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke
FROM agg_don_hang
ORDER BY khach_hang_id, ngay_dat, id;
~~~

For Dũng, the running total remains NULL because no non-NULL value has appeared yet. For An, the row with NULL `tong_tien` does not increase the sum; the running total carries forward the sum of previously encountered values. Using `ROWS` and the tie-breaker `id` makes the frame ordering unambiguous.

## 16. Common Pitfalls and How to Interpret Results

| Claim or pattern | Why it goes wrong | Right approach |
|---|---|---|
| "SUM treats NULL as 0" | SUM ignores NULL; when all values are NULL it returns NULL | Distinguish ignoring NULL from substituting 0 |
| "AVG divides by COUNT(*)" | AVG divides by the count of non-NULL input values | Check `COUNT(x)` |
| "MIN only includes positive numbers" | Zero and negative numbers participate if present | Filter `WHERE x > 0` when needed |
| "SUM of an empty set is 0" | In standard SQL, SUM returns NULL | Use `COALESCE(SUM(x), 0)` if business display requires 0 |
| "COUNT(x) counts all rows" | COUNT(x) ignores NULL | Use `COUNT(*)` to count rows |
| "COALESCE inside and outside AVG are the same" | Inside AVG changes the denominator | Pick the formula based on what NULL means |
| "LEFT JOIN with COUNT(*) counts orders accurately" | A customer without orders still produces one row after LEFT JOIN | Use `COUNT(dh.id)` to count actual orders |
| "SUM after JOIN is always fine" | One-to-many relationships multiply parent monetary values | Aggregate at the proper data grain |
| "SUM(DISTINCT) fixes JOIN row duplication" | Two distinct orders with the same amount get dropped mistakenly | Fix the JOIN or pre-aggregate |
| "MIN/MAX date gives all columns of that row" | The function returns one scalar, not the whole row | Use an appropriate JOIN, subquery, or window |
| "HAVING and WHERE are the same" | WHERE filters rows, HAVING filters groups | Put conditions at the right level |
| "No matching rows means no result row" | Aggregation without GROUP BY on an empty set still returns one row | Inspect `COUNT(*)` and NULL |
| "Summing group averages and averaging is enough" | Group averages have different weights | Define denominators and weights explicitly |
| "NULL across all columns is handled together" | Each aggregate evaluates its own argument independently | `MIN(date)` can be populated while `SUM(amount)` is NULL |

### 16.1. Check COUNT Before Interpreting AVG

When an average looks unusual, output these alongside it:

~~~sql
SELECT
    COUNT(*) AS so_hang,
    COUNT(tong_tien) AS so_gia_tri,
    SUM(tong_tien) AS tong,
    AVG(tong_tien) AS trung_binh
FROM agg_don_hang;
~~~

A lone AVG column does not reveal how much data is missing. The two count columns confirm the denominator and data completeness.

### 16.2. Do Not Strip NULL with WHERE When Measuring Missingness

A query like:

~~~sql
SELECT AVG(tong_tien)
FROM agg_don_hang
WHERE tong_tien IS NOT NULL;
~~~

yields the same AVG as `AVG(tong_tien)` without `WHERE` on this dataset, because AVG already ignores NULL. However, when you also need **`COUNT(*)`**, status breakdown, or missing-data rate, filtering out NULL rows upfront strips vital context from the report.

Filter according to business meaning; do not strip NULLs just out of a mistaken belief that aggregate functions fail on NULL.

## 17. Differences Across SQL Database Systems

The rule that `SUM`, `AVG`, `MIN`, and `MAX` ignore NULL values is standard across relational SQL. Still, DBMSs differ in **conditional syntax, result data types, rounding, and type-conversion behavior**.

| DBMS | Aggregation notes |
|---|---|
| **PostgreSQL** | Supports `FILTER (WHERE ...)`, `NUMERIC`, and `::NUMERIC` casts; AVG over integer types typically returns NUMERIC |
| **MySQL/MariaDB** | SUM/AVG/MIN/MAX ignore NULL; watch out for implicit input conversions, SQL modes, and result types |
| **SQL Server** | Provides `SUM`, `AVG`, `MIN`, `MAX`; PostgreSQL-style `FILTER` syntax is not common; AVG over integer types can return an integer with truncated fractional digits |
| **Oracle** | Equivalent aggregate functions exist; numeric handling and cast/NULL syntax have their own specifics |
| **SQLite** | `sum(x)` returns NULL when there are no non-NULL numeric inputs; SQLite's proprietary `total(x)` returns 0.0 as floating-point and is not standard SQL |

### 17.1. COALESCE Is More Portable Than Dialect-Specific NULL Replacements

PostgreSQL example:

~~~sql
SELECT COALESCE(SUM(tong_tien), 0)
FROM agg_don_hang;
~~~

`COALESCE` is widely supported across DBMSs. Some engines also provide proprietary functions like `ISNULL`, `IFNULL`, or `NVL` with different syntax and typing rules. When writing cross-DBMS SQL, choose expressions and result types suited to your target engine.

### 17.2. Input Numeric Type Affects AVG

Example in PostgreSQL:

~~~sql
SELECT AVG(x::NUMERIC)
FROM (
    VALUES (1), (2)
) AS v(x);
~~~

The average result is 1.5. On SQL Server, `AVG` over an `INT` column can return an `INT`, so if fractional precision is needed, you usually must `CAST` to an appropriate `DECIMAL` before taking `AVG`. Do not assume every DBMS promotes integer types automatically like PostgreSQL.

### 17.3. SQLite Has a Proprietary total Function

SQLite distinguishes:

~~~sql
SELECT SUM(x), TOTAL(x)
FROM bang_sqlite;
~~~

With no non-NULL inputs, `SUM` returns NULL, whereas `TOTAL` returns **0.0** per SQLite's specification. `TOTAL` is not supported across standard SQL DBMSs and uses floating-point semantics; do not port this query as-is to PostgreSQL, SQL Server, or Oracle.

### 17.4. FILTER Is Not Universally Available

`COUNT(*) FILTER (WHERE ...)` exists in PostgreSQL and several other DBMSs, but is not universally portable across all engines.

When migrating to SQL Server or a dialect without `FILTER`, a common alternative is:

~~~sql
SELECT
    SUM(CASE WHEN trang_thai = 'PAID' THEN 1 ELSE 0 END)
        AS so_don_paid,
    SUM(CASE WHEN trang_thai = 'PAID' THEN tong_tien ELSE NULL END)
        AS tong_paid
FROM bang_don_hang;
~~~

This example uses a placeholder table name `bang_don_hang`; replace it with your actual table name. On an empty set, `SUM(CASE... THEN 1 ELSE 0 END)` still returns NULL because there are no rows. If the count must always be 0, use `COUNT(CASE WHEN trang_thai = 'PAID' THEN 1 END)` or wrap `SUM` in `COALESCE` depending on intent.

### 17.5. MIN/MAX on Text Depends on Collation

Each DBMS has its own collation mechanisms and string types. `MIN(ten)` or `MAX(ma_trang_thai)` can sort differently across locales/collations. Do not use string MIN/MAX to determine **business priority** solely from status names.

## 18. Practice Exercises with Solutions

Use the `agg_khach_hang` and `agg_don_hang` tables from Section 2. The exercises read data; the JOIN detail exercise additionally requires `agg_dong_hang` created in Section 12.

### Exercise 1. Compute the Four Basic Aggregates

**Requirement:** return total amount, average, minimum, and maximum across all orders, while also showing total order count and count of orders with an amount.

~~~sql
SELECT
    COUNT(*) AS so_don,
    COUNT(tong_tien) AS so_don_co_tien,
    SUM(tong_tien) AS tong,
    AVG(tong_tien) AS trung_binh,
    MIN(tong_tien) AS nho_nhat,
    MAX(tong_tien) AS lon_nhat
FROM agg_don_hang;
~~~

**Answer:** `so_don = 8`, `so_don_co_tien = 4`, `tong = 700000`, `trung_binh = 175000`, `nho_nhat = 0`, `lon_nhat = 300000`.

### Exercise 2. Distinguish 0 from NULL

**Requirement:** retrieve orders with an amount of 0; then retrieve orders with NULL `tong_tien`.

~~~sql
SELECT id
FROM agg_don_hang
WHERE tong_tien = 0
ORDER BY id;

SELECT id
FROM agg_don_hang
WHERE tong_tien IS NULL
ORDER BY id;
~~~

**Answer:** the first query returns order **104**; the second returns **102, 105, 107, 108**. Comparing `tong_tien = NULL` is not the way to find missing values.

### Exercise 3. Count PAID Orders and Sum Amounts

~~~sql
SELECT
    COUNT(*) AS so_paid,
    COUNT(tong_tien) AS so_paid_co_tien,
    SUM(tong_tien) AS tong_paid,
    AVG(tong_tien) AS avg_paid
FROM agg_don_hang
WHERE trang_thai = 'PAID';
~~~

**Answer:** 5 PAID orders, 4 of which have monetary values; total 700000 and average 175000. Order 108 is PAID with NULL amount, making `COUNT(*)` larger than `COUNT(tong_tien)`.

### Exercise 4. Find Customers Without Orders

**Requirement:** retain every customer and count actual orders.

~~~sql
SELECT
    kh.id,
    kh.ho_ten,
    COUNT(dh.id) AS so_don
FROM agg_khach_hang AS kh
LEFT JOIN agg_don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

**Answer:** An 3, Bình 3, Chi 0, Dũng 2. Replacing `COUNT(dh.id)` with `COUNT(*)` would wrongly count Chi as 1 because `LEFT JOIN` still emits a row for the customer side.

### Exercise 5. Find Customers with PAID Total at Least 300000

~~~sql
SELECT
    khach_hang_id,
    SUM(tong_tien) AS tong_paid
FROM agg_don_hang
WHERE trang_thai = 'PAID'
GROUP BY khach_hang_id
HAVING SUM(tong_tien) >= 300000
ORDER BY khach_hang_id;
~~~

**Answer:** An (ID 1) with 400000 and Bình (ID 2) with 300000. Using `>=` keeps Bình in the result.

### Exercise 6. SUM on an All-NULL Group

**Requirement:** compute Dũng's SUM/AVG and include COUNT columns.

~~~sql
SELECT
    COUNT(*) AS so_hang,
    COUNT(tong_tien) AS so_gia_tri,
    SUM(tong_tien) AS tong,
    AVG(tong_tien) AS avg_tien,
    COALESCE(SUM(tong_tien), 0) AS tong_hien_thi
FROM agg_don_hang
WHERE khach_hang_id = 4;
~~~

**Answer:** 2 rows, 0 non-NULL values, SUM NULL, AVG NULL, and displayed total 0. `tong_hien_thi = 0` does not prove the two orders actually had amounts of 0.

### Exercise 7. Earliest and Latest Order Dates per Customer

~~~sql
SELECT
    kh.ho_ten,
    MIN(dh.ngay_dat) AS dau,
    MAX(dh.ngay_dat) AS cuoi
FROM agg_khach_hang AS kh
LEFT JOIN agg_don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ho_ten
ORDER BY kh.id;
~~~

**Answer:** An from 11/01 to 11/05, Bình from 11/02 to 11/07, Chi NULL/NULL, Dũng from 11/08 to 11/09 in 2026.

### Exercise 8. Why Do the Averages Differ?

Given two expressions:

~~~sql
SELECT
    AVG(tong_tien) AS a,
    AVG(COALESCE(tong_tien, 0)) AS b
FROM agg_don_hang;
~~~

**Answer:** a = 175000 because it includes only the 4 non-NULL values; b = 87500 because NULLs are turned into 0 and the denominator becomes 8. The difference is not a SQL bug, but **two different metric definitions**.

### Exercise 9. Why Does the Sum Inflate After JOIN?

After creating `agg_dong_hang` in Section 12:

~~~sql
SELECT SUM(dh.tong_tien)
FROM agg_don_hang AS dh
JOIN agg_dong_hang AS ct
    ON ct.don_hang_id = dh.id
WHERE dh.trang_thai = 'PAID';
~~~

**Answer:** 1250000 instead of 700000, because the amounts of orders 101 and 106 are repeated for each detail line. The fix is to aggregate on the orders table or pre-aggregate the detail side to one row per order before joining.

### Exercise 10. Write a Data-Quality Report by Status

**Requirement:** for each status, display order count, orders with amount, orders missing amount, and total amount if available.

~~~sql
SELECT
    trang_thai,
    COUNT(*) AS so_don,
    COUNT(tong_tien) AS so_don_co_tien,
    COUNT(*) - COUNT(tong_tien) AS so_don_thieu_tien,
    SUM(tong_tien) AS tong
FROM agg_don_hang
GROUP BY trang_thai
ORDER BY trang_thai;
~~~

**Result:**

| trang_thai | so_don | so_don_co_tien | so_don_thieu_tien | tong |
|---|---:|---:|---:|---|
| CANCELLED | 1 | 0 | 1 | NULL |
| NEW | 2 | 0 | 2 | NULL |
| PAID | 5 | 4 | 1 | 700000 |

This is an example of a report combining **summary metrics** and **data quality metrics**. A large total amount alone does not tell the full reliability story when orders are still missing values.

## 19. Conclusion

`SUM`, `AVG`, `MIN`, and `MAX` are core functions for SQL data aggregation. They can operate over an entire table, within `GROUP BY` groups, through `FILTER/CASE` conditions, and inside `OVER(...)` windows when supported by the DBMS.

Key points to always remember:

1. **Standard SUM, AVG, MIN, and MAX ignore NULL** in their input expression; zero remains a valid value.
2. **AVG divides by the count of non-NULL values**, not automatically by total row count.
3. **When all inputs are NULL or no values exist**, these four functions return NULL under standard SQL semantics; `COUNT` returns 0 on an empty set.
4. **COALESCE inside vs. outside an aggregate can carry different meanings**, especially with AVG and empty sets.
5. **GROUP BY, WHERE, HAVING, and LEFT JOIN** alter row sets and calculation grain; clearly identify whether you are aggregating by order, by customer, or by line item.
6. **Do not use SUM(DISTINCT) to hide JOIN row multiplication**; fix the JOIN keys and source grain properly.
7. **MIN/MAX on dates and strings do not return the entire record** or infer business priority order.
8. When reports contain missing data, display **`COUNT(*)` and `COUNT(column)`** alongside totals so readers understand how many values actually participated.

Understanding how aggregate functions handle NULL and choose denominators is essential for building accurate SQL reports, especially when data is incomplete or combined across multiple tables.

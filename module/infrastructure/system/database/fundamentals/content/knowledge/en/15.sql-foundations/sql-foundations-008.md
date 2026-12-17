# GROUP BY, Aggregate Functions, and HAVING

## Learning Objectives

After this lesson, learners will be able to:

1. Explain why `GROUP BY` collapses detail rows into **data groups**, and what each aggregated result row represents.
2. Accurately use `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX`, including `DISTINCT`, `NULL`, and empty datasets.
3. Distinguish **filtering rows before grouping** with `WHERE` from **filtering groups after aggregation** with `HAVING`.
4. Write aggregation queries on one or multiple columns, combining `JOIN`, `LEFT JOIN`, conditional aggregation, and time-based grouping.
5. Recognize common errors: selecting ungrouped columns, miscounting after `LEFT JOIN`, multiplying totals when `JOIN`ing multiple child rows, and confusing `ORDER BY` with filtering conditions.
6. Verify aggregated results against sample data, reconcile counts, and explain the effects of relational model constraints.

This lesson sits in the **SQL Foundations** chapter of the `DATABASE_FUNDAMENTALS` module. `GROUP BY` and `HAVING` bridge reading individual rows of a table and building **reports, metrics, analytical queries, and data checks**. Content uses PostgreSQL as the illustrative DBMS; the core concepts also apply to many other RDBMSs, though syntactic differences may exist.

## 1. From Transaction Data to Aggregation Questions

Suppose a store records every order:

| ma_don | ma_khach | ngay_dat | trang_thai | tong_tien |
| ---: | ---: | --- | --- | ---: |
| 1001 | 1 | 2026-01-05 | hoan_tat | 150000 |
| 1002 | 1 | 2026-01-10 | hoan_tat | 300000 |
| 1003 | 2 | 2026-01-12 | hoan_tat | 120000 |
| 1004 | 2 | 2026-02-02 | da_huy | 50000 |
| 1005 | 3 | 2026-02-05 | hoan_tat | 450000 |
| 1006 | 1 | 2026-02-07 | cho_xu_ly | 80000 |
| 1007 | 2 | 2026-02-15 | hoan_tat | 180000 |
| 1008 | 5 | 2026-02-20 | da_huy | 90000 |

Each row answers **“what is this order?”**. Managers, however, typically ask:

- How many **completed orders** are there?
- How many completed orders and what total amount does **each customer** have?
- Which customers have **at least two orders**?
- What is completed revenue **by month**?
- Which customers have **no completed orders**, including customers with only cancelled orders?

A detail `SELECT` query cannot answer those on its own. We need two operations:

1. **Group rows sharing the same criterion values** into buckets: `GROUP BY`.
2. **Compute a summary value representing the entire group**: aggregate functions `COUNT`, `SUM`, `AVG`, `MIN`, `MAX`.

If you only want one summary number over **all** rows passing `WHERE`, you still use aggregate functions without **requiring `GROUP BY`**.

## 2. Preparing the Practice Dataset

So examples run standalone, create two tables `khach_hang` and `don_hang` in a test schema/database without conflicting table names.

### 2.1. Creating Tables and Constraints

```sql
-- PostgreSQL: run in a practice environment, do not overwrite production tables.
CREATE TABLE khach_hang (
    ma_khach BIGINT PRIMARY KEY,
    ho_ten TEXT NOT NULL
);

CREATE TABLE don_hang (
    ma_don BIGINT PRIMARY KEY,
    ma_khach BIGINT NOT NULL REFERENCES khach_hang(ma_khach),
    ngay_dat DATE NOT NULL,
    trang_thai VARCHAR(20) NOT NULL
        CHECK (trang_thai IN ('hoan_tat', 'cho_xu_ly', 'da_huy')),
    tong_tien NUMERIC(14, 2) NOT NULL
        CHECK (tong_tien >= 0)
);
```

`ma_don` is the primary key, so an order appears in **at most one row** in `don_hang`; `ma_khach` is a foreign key, allowing multiple orders to belong to the same customer. Type `NUMERIC(14,2)` avoids binary floating-point rounding errors in the basic monetary calculations of these examples.

### 2.2. Loading Data

```sql
INSERT INTO khach_hang (ma_khach, ho_ten) VALUES
    (1, 'Nguyễn An'),
    (2, 'Trần Bình'),
    (3, 'Lê Chi'),
    (4, 'Phạm Dung'),
    (5, 'Đỗ Em');

INSERT INTO don_hang
    (ma_don, ma_khach, ngay_dat, trang_thai, tong_tien)
VALUES
    (1001, 1, DATE '2026-01-05', 'hoan_tat',   150000.00),
    (1002, 1, DATE '2026-01-10', 'hoan_tat',   300000.00),
    (1003, 2, DATE '2026-01-12', 'hoan_tat',   120000.00),
    (1004, 2, DATE '2026-02-02', 'da_huy',      50000.00),
    (1005, 3, DATE '2026-02-05', 'hoan_tat',   450000.00),
    (1006, 1, DATE '2026-02-07', 'cho_xu_ly',  80000.00),
    (1007, 2, DATE '2026-02-15', 'hoan_tat',   180000.00),
    (1008, 5, DATE '2026-02-20', 'da_huy',      90000.00);
```

In this dataset:

- **Customers 1, 2, and 3** have at least one completed order.
- **Customer 4** has no orders yet.
- **Customer 5** has only a cancelled order, and **no completed orders**.
- There are **8 orders** in total: **5 completed (`hoan_tat`)**, **2 cancelled (`da_huy`)**, and **1 pending (`cho_xu_ly`)**.
- Total `tong_tien` of the **5 completed orders** is **1,200,000**, excluding cancelled/pending orders.

> **Metric scope:** In this lesson, “completed revenue” means **the sum of `tong_tien` for orders with `trang_thai='hoan_tat'`** per practice assumptions. In real systems, accounting revenue may depend on returns, taxes, fees, discounts, recognition dates, and many other rules. `SUM` does not define those rules by itself.

## 3. Basic Aggregate Functions

An **aggregate function** takes multiple values/rows and returns **a single result for the evaluated set**.

| Function | Meaning | Example |
| --- | --- | --- |
| `COUNT(*)` | Counts **rows**. | Total number of orders. |
| `COUNT(cot)` | Counts rows where `cot` is **not `NULL`**. | Orders with a delivery date, if delivery date allows `NULL`. |
| `COUNT(DISTINCT cot)` | Counts **distinct non-`NULL` values** of the column. | Number of distinct customers who placed orders. |
| `SUM(cot)` | Sums non-`NULL` values. | Total amount of completed orders. |
| `AVG(cot)` | Averages non-`NULL` values. | Average value per completed order. |
| `MIN(cot)` | Minimum among non-`NULL` values. | Earliest order date. |
| `MAX(cot)` | Maximum among non-`NULL` values. | Latest order date. |

### 3.1. Computing a Set of Metrics for All Completed Orders

```sql
SELECT
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat,
    AVG(tong_tien) AS trung_binh_moi_don,
    MIN(tong_tien) AS don_nho_nhat,
    MAX(tong_tien) AS don_lon_nhat
FROM don_hang
WHERE trang_thai = 'hoan_tat';
```

Expected result:

| so_don_hoan_tat | tong_tien_hoan_tat | trung_binh_moi_don | don_nho_nhat | don_lon_nhat |
| ---: | ---: | ---: | ---: | ---: |
| 5 | 1200000.00 | 240000.00 | 120000.00 | 450000.00 |

Explanation:

- `COUNT(*) = 5` because there are five completed order rows.
- `SUM(tong_tien) = 150000 + 300000 + 120000 + 450000 + 180000 = 1200000`.
- `AVG(tong_tien) = 1200000 / 5 = 240000`.
- `MIN` and `MAX` inspect **the `tong_tien` values**, not the smallest/largest order ID.

There is no `GROUP BY` here, so rows remaining after `WHERE` are aggregated as **one global group**.

### 3.2. Counting Distinct Values

```sql
SELECT
    COUNT(*) AS tong_so_don,
    COUNT(ma_khach) AS so_don_co_ma_khach,
    COUNT(DISTINCT ma_khach) AS so_khach_da_dat
FROM don_hang;
```

The results are **8**, **8**, and **4** respectively. Five customers exist in `khach_hang`, but **customer 4 has no orders**, so `COUNT(DISTINCT ma_khach)` on **the orders table** finds only four customer IDs.

`COUNT(DISTINCT ma_khach)` does not return the row count of the customers table; it returns the number of **distinct customer IDs observed in the evaluated orders**.

## 4. How Does `GROUP BY` Work?

Basic syntax:

```sql
SELECT cot_nhom,
       HAM_TONG_HOP(bieu_thuc) AS ten_chi_so
FROM ten_bang
WHERE dieu_kien_tren_tung_hang
GROUP BY cot_nhom;
```

With `GROUP BY cot_nhom`, the DBMS treats rows sharing the same value of `cot_nhom` as **one group**, then runs aggregate functions within each group.

### 4.1. Example: Counting Orders by Status

```sql
SELECT
    trang_thai,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien_ghi_trong_don
FROM don_hang
GROUP BY trang_thai
ORDER BY trang_thai;
```

Result (ordered by status name):

| trang_thai | so_don | tong_tien_ghi_trong_don |
| --- | ---: | ---: |
| cho_xu_ly | 1 | 80000.00 |
| da_huy | 2 | 140000.00 |
| hoan_tat | 5 | 1200000.00 |

**Each result row represents one status**, not one order. `SUM(tong_tien)` in the `da_huy` row is merely the sum of amounts recorded on cancelled orders, and **must not be mislabeled as realized revenue**.

The sum of orders across the three groups is \(1+2+5=8\), matching the source row count. That serves as a quick **reconciliation check** because each order has exactly one status.

### 4.2. Counting Orders and Total Amount for **Each Customer**

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien_cac_don
FROM don_hang
GROUP BY ma_khach
ORDER BY ma_khach;
```

Result:

| ma_khach | so_don | tong_tien_cac_don |
| ---: | ---: | ---: |
| 1 | 3 | 530000.00 |
| 2 | 3 | 350000.00 |
| 3 | 1 | 450000.00 |
| 5 | 1 | 90000.00 |

**Customer 4 does not appear** because the query starts from `don_hang`, which has no rows for that customer. `GROUP BY` does not invent groups for values **absent from the source**.

In the table above, totals include completed, pending, and cancelled orders. That is a different metric from **completed order revenue**. Column naming and filter selection determine a report's meaning.

### 4.3. Which Columns Are Allowed in `SELECT`?

In a query with `GROUP BY`, the `SELECT` list typically contains:

- **Grouping expressions** listed in `GROUP BY`, such as `ma_khach`, `trang_thai`.
- **Aggregate functions** over each group's rows, such as `COUNT(*)`, `SUM(tong_tien)`.
- Expressions built from the valid components above.

Example **invalid in PostgreSQL**:

```sql
-- Wrong: one ma_khach can have multiple distinct ma_don values.
SELECT ma_khach, ma_don, SUM(tong_tien)
FROM don_hang
GROUP BY ma_khach;
```

Because `ma_don` is neither a grouping expression nor inside an aggregate function, the DBMS **does not know which order ID to display** for the entire customer group. PostgreSQL raises an error.

Fix according to intent:

```sql
-- If a numerically representative order ID is needed, define it explicitly:
SELECT ma_khach,
       MIN(ma_don) AS ma_don_nho_nhat,
       SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY ma_khach;
```

If you want **one row per order**, drop `GROUP BY ma_khach` and query details; if you want all order IDs per group, use a specialized list aggregate such as PostgreSQL's `ARRAY_AGG` with appropriate ordering and size limits.

Some DBMSs make an exception for **functional dependencies** (for instance in PostgreSQL, columns of the same table functionally determined by a grouped primary key in certain contexts). Still, when learning foundations and writing portable SQL, the safe habit is **including all non-aggregated columns in `GROUP BY`** or redesigning the expression.

## 5. `GROUP BY` on Multiple Columns

Groups are defined by **the full combination** of expressions in `GROUP BY`. Example:

```sql
SELECT
    ma_khach,
    trang_thai,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY ma_khach, trang_thai
ORDER BY ma_khach, trang_thai;
```

Result:

| ma_khach | trang_thai | so_don | tong_tien |
| ---: | --- | ---: | ---: |
| 1 | cho_xu_ly | 1 | 80000.00 |
| 1 | hoan_tat | 2 | 450000.00 |
| 2 | da_huy | 1 | 50000.00 |
| 2 | hoan_tat | 2 | 300000.00 |
| 3 | hoan_tat | 1 | 450000.00 |
| 5 | da_huy | 1 | 90000.00 |

Group `(ma_khach=1, trang_thai='hoan_tat')` differs from `(ma_khach=1, trang_thai='cho_xu_ly')`, because despite the same customer, the status differs.

In SQL, `GROUP BY ma_khach, trang_thai` does **not** mean “group by customer and also emit a separate subtotal row by status”. It creates **one group for each distinct value pair** actually observed. Parent/child rollups require operations like `ROLLUP`/`GROUPING SETS` or separate summary queries.

### 5.1. Difference Between `GROUP BY` and `DISTINCT`

To get only the list of statuses appearing:

```sql
SELECT DISTINCT trang_thai
FROM don_hang;
```

In this simple case, the query could also be written:

```sql
SELECT trang_thai
FROM don_hang
GROUP BY trang_thai;
```

Both return the same set of statuses. However, `DISTINCT`'s purpose is **eliminating duplicate rows from output**, while `GROUP BY`'s main purpose is creating **groups to compute aggregates**. Avoid using `GROUP BY` as a trick to “fix” a `JOIN` producing duplicate rows without understanding why.

## 6. Logical Processing Order of an Aggregate Query

SQL clauses are written in one order, yet reasoning about results requires distinguishing **logical order**:

```text
FROM / JOIN         -> build source row set
WHERE               -> filter individual rows before grouping
GROUP BY            -> partition rows into groups
Aggregate functions -> compute COUNT, SUM, AVG, ... per group
HAVING              -> keep or drop groups based on condition
SELECT              -> produce result columns
DISTINCT            -> remove duplicate output rows if present
ORDER BY            -> sort for display
LIMIT/OFFSET        -> take requested slice of results (if used)
```

This is a **logical model for reasoning**, not a claim that the DBMS physically executes steps one by one in this sequence. The query optimizer may alter the plan so long as SQL semantics are preserved.

Key distinctions:

- **`WHERE`** tests conditions on **each source row** before rows are grouped.
- **`HAVING`** tests conditions on **the entire group**, typically referencing `COUNT`, `SUM`, `AVG`, or grouping expressions.
- **`ORDER BY`** only determines result ordering; it is not a way to filter qualifying groups.

```mermaid
flowchart TD
    A["FROM / JOIN<br/>Detail rows"] --> B["WHERE<br/>Keep matching rows"]
    B --> C["GROUP BY<br/>Form groups by grouping key"]
    C --> D["COUNT / SUM / AVG / MIN / MAX<br/>Compute group metrics"]
    D --> E["HAVING<br/>Keep qualifying groups"]
    E --> F["SELECT / ORDER BY<br/>Present results"]
```

## 7. `WHERE` vs. `HAVING`: Distinguishing by Question

Suppose the question is:

> “Among **completed orders**, which customers have **at least two orders**?”

There are **two condition layers**:

1. `trang_thai = 'hoan_tat'` decides **which orders enter the calculation** → `WHERE`.
2. `COUNT(*) >= 2` decides **which customer groups remain after counting** → `HAVING`.

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 2
ORDER BY ma_khach;
```

Result:

| ma_khach | so_don_hoan_tat | tong_tien_hoan_tat |
| ---: | ---: | ---: |
| 1 | 2 | 450000.00 |
| 2 | 2 | 300000.00 |

Customer 3 totals 450000 yet has only **one order**, failing `COUNT(*) >= 2`. Customer 5 has an order, but it was cancelled and therefore excluded by `WHERE`.

### 7.1. `HAVING` with `SUM`

Change the question:

> “Which customers have **total completed order amount of at least 400000**?”

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING SUM(tong_tien) >= 400000
ORDER BY ma_khach;
```

Result: **customer 1** and **customer 3**, each reaching 450000. **Customer 2** has two orders totaling only 300000, so customer 2 is excluded.

If **both conditions** are needed:

```sql
SELECT ma_khach,
       COUNT(*) AS so_don,
       SUM(tong_tien) AS tong_tien
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 2
   AND SUM(tong_tien) >= 400000;
-- Result: only ma_khach = 1.
```

### 7.2. Never Put Aggregate Functions Directly in `WHERE`

```sql
-- Wrong: WHERE cannot directly use SUM as a group condition.
SELECT ma_khach, SUM(tong_tien)
FROM don_hang
WHERE SUM(tong_tien) >= 400000
GROUP BY ma_khach;
```

Fix with `HAVING SUM(tong_tien) >= 400000`, along with `WHERE trang_thai=...` if the goal counts only completed orders.

**Why?** At the logical `WHERE` point evaluating individual rows, **no groups exist yet** on which to call `SUM`. `HAVING` is defined for the post-grouping stage.

### 7.3. `HAVING` Can Exist Without `GROUP BY`

If `GROUP BY` is omitted in a query containing aggregate functions, SQL treats all rows surviving `WHERE` as **a single aggregated group**. You can check a condition via `HAVING`:

```sql
SELECT COUNT(*) AS so_don_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
HAVING COUNT(*) >= 5;
-- Returns one row: 5.
```

If the threshold changes to `HAVING COUNT(*) > 5`, the query **returns zero rows**, rather than returning a row with `FALSE`. Distinguishing between **no result rows** and **one row with COUNT = 0** matters when applications consume results.

### 7.4. Should You Use `HAVING` Instead of `WHERE` When There Is No Aggregate Function?

Some DBMSs permit `HAVING` conditions on grouped expressions. However, if a criterion **only inspects individual row values**, placing it in `WHERE` is clearer semantically and lets the DBMS prune rows earlier before aggregation.

**Practical rule:** Filter **rows** with `WHERE`; filter **group metrics** with `HAVING`.

## 8. `COUNT`, `SUM`, `AVG`, and `NULL`

Misunderstanding `NULL` is a common cause of inaccurate reports.

### 8.1. `COUNT(*)` Differs from `COUNT(cot)`

`COUNT(*)` counts rows regardless of whether any column is `NULL`. `COUNT(cot)` counts only rows where `cot` is **non-`NULL`**.

Direct illustration with `VALUES`:

```sql
SELECT
    COUNT(*) AS so_hang,
    COUNT(x) AS so_gia_tri_co_du_lieu,
    COUNT(DISTINCT x) AS so_gia_tri_khac_nhau,
    SUM(x) AS tong,
    AVG(x) AS trung_binh
FROM (VALUES (10::numeric), (NULL::numeric), (20::numeric)) AS t(x);
```

Result:

| so_hang | so_gia_tri_co_du_lieu | so_gia_tri_khac_nhau | tong | trung_binh |
| ---: | ---: | ---: | ---: | ---: |
| 3 | 2 | 2 | 30 | 15 |

**`AVG` excludes `NULL` from its denominator**, rather than treating missing values as 0. If business logic genuinely treats missing values as 0, write that explicitly, e.g., `AVG(COALESCE(x,0))`, recognizing that this is **a computation with a different meaning**.

### 8.2. Empty Input Sets

```sql
SELECT
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien,
    AVG(tong_tien) AS trung_binh
FROM don_hang
WHERE ngay_dat < DATE '2000-01-01';
```

Because no orders match `WHERE`:

- `COUNT(*)` is **0**.
- `SUM(tong_tien)` and `AVG(tong_tien)` are **`NULL`**, not 0.
- `MIN` and `MAX` also return `NULL` when given no input values.

For metrics where an empty sum should display 0:

```sql
SELECT COALESCE(SUM(tong_tien), 0::numeric) AS tong_tien
FROM don_hang
WHERE ngay_dat < DATE '2000-01-01';
-- Result: 0.
```

**Do not casually `COALESCE` every `AVG` to 0**: a group with zero orders has no observed average spend. `0` could mislead readers into thinking the customer actually placed zero-amount orders.

### 8.3. Grouping on a Column Containing `NULL`

In SQL, rows with `NULL` in **the same grouping expression** are placed into **one `NULL` group**:

```sql
SELECT loai, COUNT(*) AS so_lan
FROM (
    VALUES ('A'::text), (NULL::text), (NULL::text)
) AS t(loai)
GROUP BY loai
ORDER BY loai NULLS FIRST;
```

The result has **two groups**: the `loai=NULL` group with count **2**, and the `loai='A'` group with count **1**. This does not contradict `NULL = NULL` not returning `TRUE` in `WHERE`; **grouping equality rules** differ from standard equality comparisons.

## 9. Combining `GROUP BY` with `JOIN`

To show **customer names** instead of only customer IDs:

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(*) AS so_don_hoan_tat,
    SUM(d.tong_tien) AS tong_tien_hoan_tat
FROM khach_hang AS k
JOIN don_hang AS d ON d.ma_khach = k.ma_khach
WHERE d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Result:

| ma_khach | ho_ten | so_don_hoan_tat | tong_tien_hoan_tat |
| ---: | --- | ---: | ---: |
| 1 | Nguyễn An | 2 | 450000.00 |
| 2 | Trần Bình | 2 | 300000.00 |
| 3 | Lê Chi | 1 | 450000.00 |

Because this is an **`INNER JOIN`**, customers 4 and 5 do not appear since they have no completed orders matching the filter. If a report must include **all customers**, including those without completed orders, use `LEFT JOIN` properly.

### 9.1. Keeping Customers Without Orders Using `LEFT JOIN`

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) AS so_don_hoan_tat,
    COALESCE(SUM(d.tong_tien), 0::numeric) AS tong_tien_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d
    ON d.ma_khach = k.ma_khach
   AND d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Result:

| ma_khach | ho_ten | so_don_hoan_tat | tong_tien_hoan_tat |
| ---: | --- | ---: | ---: |
| 1 | Nguyễn An | 2 | 450000.00 |
| 2 | Trần Bình | 2 | 300000.00 |
| 3 | Lê Chi | 1 | 450000.00 |
| 4 | Phạm Dung | 0 | 0.00 |
| 5 | Đỗ Em | 0 | 0.00 |

Two points to remember:

1. The status condition sits inside **`LEFT JOIN`'s `ON` clause**. Thus **customer rows remain** even without matching completed orders.
2. **`COUNT(d.ma_don)`** counts only **genuinely matched order rows**. Using `COUNT(*)` would count a customer without orders as **1** because `LEFT JOIN` emits a result row with `NULL`s on the right side.

`COALESCE(SUM(...), 0)` is used here because the requirement asks for “customers without completed orders show completed total 0”. Strictly in terms of data, `SUM` over a group with no input values yields `NULL`.

### 9.2. Bug: Putting the Right-Table Condition in `WHERE` After `LEFT JOIN`

```sql
-- Wrong if you need to keep all customers, including those with no completed orders.
SELECT
    k.ma_khach,
    COUNT(d.ma_don) AS so_don
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.ma_khach = k.ma_khach
WHERE d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach;
```

Condition `WHERE d.trang_thai = 'hoan_tat'` eliminates rows where `d.trang_thai = NULL`. Hence customers **4** and **5** are dropped. In effect, the `LEFT JOIN` no longer preserves customers lacking completed orders.

Note: Moving a condition from `WHERE` to `ON` is **not a universal trick replacing all `WHERE`s**. Understand whether a condition belongs to **filtering source rows** or **defining which right-side rows match** while preserving left-side rows.

### 9.3. `HAVING` to Find Customers Without Completed Orders

Building on the valid `LEFT JOIN` query above, add a group condition:

```sql
SELECT k.ma_khach, k.ho_ten
FROM khach_hang AS k
LEFT JOIN don_hang AS d
    ON d.ma_khach = k.ma_khach
   AND d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
HAVING COUNT(d.ma_don) = 0
ORDER BY k.ma_khach;
```

Result: **customer 4** and **customer 5**. Customer 4 has no orders; customer 5 has an order, yet **only a cancelled one**. Both have a completed order count of 0, illustrating why you must define **the exact kind of orders being counted**.

## 10. Conditional Aggregation: Multiple Metrics in One Grouping Pass

Sometimes you want **one row per customer** containing simultaneously completed order count, cancelled order count, and completed total amount.

### 10.1. Using `CASE WHEN`

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) AS tat_ca_don,
    SUM(CASE
        WHEN d.trang_thai = 'hoan_tat' THEN 1
        ELSE 0
    END) AS so_don_hoan_tat,
    SUM(CASE
        WHEN d.trang_thai = 'da_huy' THEN 1
        ELSE 0
    END) AS so_don_huy,
    SUM(CASE
        WHEN d.trang_thai = 'hoan_tat' THEN d.tong_tien
        ELSE 0::numeric
    END) AS tong_tien_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.ma_khach = k.ma_khach
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Result:

| Customer | tat_ca_don | so_don_hoan_tat | so_don_huy | tong_tien_hoan_tat |
| --- | ---: | ---: | ---: | ---: |
| Nguyễn An | 3 | 2 | 0 | 450000.00 |
| Trần Bình | 3 | 2 | 1 | 300000.00 |
| Lê Chi | 1 | 1 | 0 | 450000.00 |
| Phạm Dung | 0 | 0 | 0 | 0.00 |
| Đỗ Em | 1 | 0 | 1 | 0.00 |

In customer 4's group, `LEFT JOIN` creates one row with `NULL` order columns; `CASE WHEN d.trang_thai=...` fails to match and returns **0**. Because there is one joined row, `SUM(CASE ... ELSE 0 END)` evaluates to 0. If `SUM(CASE WHEN ... THEN value END)` **omits `ELSE`**, a group with zero matches returns `NULL`; consider `COALESCE` per metric definition.

### 10.2. PostgreSQL's `FILTER` Syntax

PostgreSQL supports conditions attached **directly to individual aggregate functions**:

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) FILTER (
        WHERE d.trang_thai = 'hoan_tat'
    ) AS so_don_hoan_tat,
    COUNT(d.ma_don) FILTER (
        WHERE d.trang_thai = 'da_huy'
    ) AS so_don_huy,
    COALESCE(
        SUM(d.tong_tien) FILTER (
            WHERE d.trang_thai = 'hoan_tat'
        ),
        0::numeric
    ) AS tong_tien_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d ON d.ma_khach = k.ma_khach
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

`FILTER` keeps expressions cleaner when one group computes multiple metrics with **different filter criteria**. DBMS support for `FILTER` varies; `CASE WHEN` is more portable, though you must still watch branch types and `NULL` handling.

**Distinction:** query-level `WHERE trang_thai='hoan_tat'` drops cancelled/pending orders **before computing any metrics**. `FILTER (WHERE ...)` filters values **only for that specific aggregate function**, allowing multiple statuses in a single result row.

## 11. Grouping by Time

A classic question is “Completed revenue by month”. If the date column is stored properly as `DATE`, you can group by **month start**.

### 11.1. Using PostgreSQL's `date_trunc`

```sql
SELECT
    date_trunc('month', ngay_dat::timestamp)::date AS thang,
    COUNT(*) AS so_don_hoan_tat,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY date_trunc('month', ngay_dat::timestamp)::date
ORDER BY thang;
```

Result:

| thang | so_don_hoan_tat | tong_tien_hoan_tat |
| --- | ---: | ---: |
| 2026-01-01 | 3 | 570000.00 |
| 2026-02-01 | 2 | 630000.00 |

`date_trunc('month', ...)` snaps every date in a month to **the first day of that month**, grouping cleanly without mixing months across years. The two months sum to 5 orders and 1,200,000, matching the overall total.

### 11.2. Why Not Group Only by Month Number?

`EXTRACT(MONTH FROM ngay_dat)` yields `1` for **January of every year**. Across multiple years, `GROUP BY EXTRACT(MONTH ...)` accidentally merges January 2025 with January 2026.

Group by **both year and month**, or by a normalized first-of-month date:

```sql
SELECT
    EXTRACT(YEAR FROM ngay_dat) AS nam,
    EXTRACT(MONTH FROM ngay_dat) AS thang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY EXTRACT(YEAR FROM ngay_dat),
         EXTRACT(MONTH FROM ngay_dat)
ORDER BY nam, thang;
```

This second query counts **all statuses**, because it has no `WHERE trang_thai='hoan_tat'`. Comparing the two outputs without noticing the filter difference would distort revenue interpretation.

### 11.3. Months Without Orders Do Not Appear Automatically

If March has zero completed orders, `GROUP BY` on the orders table **does not automatically invent a `2026-03-01` row with revenue 0**. For continuous monthly series, generate a **calendar table** or month series and `LEFT JOIN` the aggregated results onto it.

PostgreSQL example with `generate_series`:

```sql
WITH cac_thang AS (
    SELECT thang::date
    FROM generate_series(
        TIMESTAMP '2026-01-01 00:00:00',
        TIMESTAMP '2026-03-01 00:00:00',
        INTERVAL '1 month'
    ) AS t(thang)
),
theo_thang AS (
    SELECT date_trunc('month', ngay_dat::timestamp)::date AS thang,
           COUNT(*) AS so_don,
           SUM(tong_tien) AS tong_tien
    FROM don_hang
    WHERE trang_thai = 'hoan_tat'
    GROUP BY date_trunc('month', ngay_dat::timestamp)::date
)
SELECT
    c.thang,
    COALESCE(t.so_don, 0) AS so_don,
    COALESCE(t.tong_tien, 0::numeric) AS tong_tien
FROM cac_thang AS c
LEFT JOIN theo_thang AS t ON t.thang = c.thang
ORDER BY c.thang;
```

The result includes January, February as above, and **March with `so_don=0`, `tong_tien=0`**. `generate_series` is PostgreSQL-specific; other DBMSs use calendar tables or different sequence generators.

## 12. Calculation Errors When `JOIN` Multiplies Rows

A very dangerous bug is **summing order-level amounts after joining orders with detail line items**.

Suppose order 1001 has two product lines. The following query uses a CTE solely to **simulate a line-items table**, without creating a real table:

```sql
WITH dong_don_hang(ma_don, stt_dong) AS (
    VALUES (1001::bigint, 1),
           (1001::bigint, 2),
           (1002::bigint, 1)
)
SELECT
    d.ma_don,
    COUNT(*) AS so_hang_sau_join,
    SUM(d.tong_tien) AS tong_tien_bi_nhan
FROM don_hang AS d
JOIN dong_don_hang AS ct ON ct.ma_don = d.ma_don
WHERE d.ma_don = 1001
GROUP BY d.ma_don;
```

Result:

| ma_don | so_hang_sau_join | tong_tien_bi_nhan |
| ---: | ---: | ---: |
| 1001 | 2 | 300000.00 |

Yet **order 1001's actual value is 150000.00**. Because `JOIN` produces **two rows for the same order**, `SUM(d.tong_tien)` adds 150000 **twice**.

### 12.1. Why `SUM(DISTINCT d.tong_tien)` Is Not a General Fix

`SUM(DISTINCT d.tong_tien)` only removes **equal monetary amounts**, not **duplicate orders by order ID**. If two distinct orders happen to have the same total of 150000, `SUM(DISTINCT ...)` adds 150000 only once, undercounting revenue.

To compute **order totals**, aggregate from **order-level** sources or aggregate detail lines down to **one row per order** before joining:

```sql
WITH dong_don_hang(ma_don, stt_dong) AS (
    VALUES (1001::bigint, 1),
           (1001::bigint, 2),
           (1002::bigint, 1)
),
dem_dong AS (
    SELECT ma_don, COUNT(*) AS so_dong
    FROM dong_don_hang
    GROUP BY ma_don
)
SELECT
    d.ma_don,
    d.tong_tien,
    ct.so_dong
FROM don_hang AS d
JOIN dem_dong AS ct ON ct.ma_don = d.ma_don
WHERE d.ma_don = 1001;
-- Result: ma_don=1001, tong_tien=150000, so_dong=2.
```

**Rule on granularity (*grain*):** Before every `SUM`, ask “**does each current row represent one order, one order line, or a multiplied combination from JOIN?**” Aggregation is accurate only when the row set's grain matches the metric's definition.

### 12.2. `COUNT(DISTINCT ma_don)` Helps Some Counts, Not All Metrics

If an order has multiple lines, `COUNT(DISTINCT d.ma_don)` counts **distinct orders** after `JOIN`. However, that **does not fix** `SUM(d.tong_tien)` already multiplied across detail lines. Each metric needs its own clear **counting/summing unit**.

## 13. `HAVING`, `ORDER BY`, and Limiting Results

Suppose you want **the top three customers by highest completed order total**, keeping only customers with **at least one** completed order:

```sql
SELECT
    ma_khach,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien_hoan_tat
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 1
ORDER BY tong_tien_hoan_tat DESC, ma_khach ASC
LIMIT 3;
```

With the sample data, three customers qualify. Two customers tie at 450000 (customers 1 and 3), while customer 2 totals 300000; secondary sort `ma_khach ASC` ensures stable ordering between the two tied groups.

**Do not confuse `LIMIT 3` with the condition “has at least three orders”.** `LIMIT` caps **final result rows**, whereas `HAVING COUNT(*) >= 3` filters by **order count within a group**.

### 13.1. Using Aggregate Aliases

Alias `AS tong_tien_hoan_tat` names the output column. PostgreSQL allows referencing this alias in `ORDER BY`, as shown above. However, do not write `HAVING tong_tien_hoan_tat >= 400000` at the same PostgreSQL query level; write **`HAVING SUM(tong_tien) >= 400000`**.

If you want to use the alias name in a condition of an **outer query**, wrap the grouped result in a CTE:

```sql
WITH theo_khach AS (
    SELECT ma_khach,
           COUNT(*) AS so_don,
           SUM(tong_tien) AS tong_tien_hoan_tat
    FROM don_hang
    WHERE trang_thai = 'hoan_tat'
    GROUP BY ma_khach
)
SELECT ma_khach, so_don, tong_tien_hoan_tat
FROM theo_khach
WHERE tong_tien_hoan_tat >= 400000
ORDER BY ma_khach;
-- Result: ma_khach 1 and 3.
```

Now the outer `WHERE` filters **the already-aggregated rows produced by the CTE**, which is completely valid.

## 14. `GROUP BY` and Window Functions Are Not the Same

`GROUP BY` **collapses multiple rows per group into one summary row**, barring other grouping sets specified by the query.

By contrast, **window functions** such as `SUM(...) OVER (PARTITION BY ...)` keep **each order as its own row** while attaching the sum across all orders of that customer.

```sql
SELECT
    ma_don,
    ma_khach,
    tong_tien,
    SUM(tong_tien) OVER (
        PARTITION BY ma_khach
    ) AS tong_tien_cua_khach
FROM don_hang
WHERE trang_thai = 'hoan_tat'
ORDER BY ma_khach, ma_don;
```

For customer 1, both orders 1001 and 1002 **remain in the output**, each showing the customer's total of 450000. Meanwhile:

```sql
SELECT ma_khach, SUM(tong_tien) AS tong_tien_cua_khach
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach;
```

returns only **one row for customer 1**.

Window functions are a deeper topic; the key takeaway here is **deciding whether output needs one row per item or one row per group**, and choosing the matching tool.

## 15. Checking Correctness and Performance of Aggregate Queries

### 15.1. Basic Reconciliation

When groups form a **non-overlapping partition** of the input set, the sum of row counts across groups must equal the filtered source row count:

```sql
WITH theo_trang_thai AS (
    SELECT trang_thai, COUNT(*) AS so_don
    FROM don_hang
    GROUP BY trang_thai
)
SELECT SUM(so_don) AS tong_don_sau_nhom
FROM theo_trang_thai;
-- Result: 8.
```

Compare with:

```sql
SELECT COUNT(*) AS tong_don_nguon
FROM don_hang;
-- Result: 8.
```

Similarly, summing `SUM(tong_tien)` across status groups equals the whole table's `tong_tien` when no rows are filtered out, no `JOIN` multiplies rows, and `NULL`s are handled as intended.

### 15.2. Performance Factors

- **Rows remaining after `WHERE`:** filtering accurately early reduces data that must be grouped.
- **Number of groups:** `GROUP BY ma_khach` can create millions of groups; `GROUP BY trang_thai` typically has very few.
- **Indexes:** can help `WHERE`, `JOIN`, and sometimes reading pre-ordered grouping keys; however, there is no rule saying “every `GROUP BY` column needs an index”.
- **Memory and volume:** the DBMS can choose **hash aggregation** or **sort/group aggregation** depending on the plan.
- **`COUNT(DISTINCT ...)`:** may require extra deduplication work, costing more than simple counting.
- **Multi-table `JOIN`:** check post-join row grain before aggregating.

In PostgreSQL, use `EXPLAIN` or `EXPLAIN (ANALYZE, BUFFERS)` to examine plans on representative data in test environments. `EXPLAIN ANALYZE` actually **runs the query**, so be careful if statements contain write operations; examples here are primarily `SELECT` queries.

## 16. Common Pitfalls

**Pitfall 1: “`COUNT(cot)` always equals `COUNT(*)`.”**  
No. `COUNT(cot)` ignores `NULL`, and `LEFT JOIN` can emit unmatched right-side rows.

**Pitfall 2: “`HAVING` is just another name for `WHERE`.”**  
No. `WHERE` filters rows before aggregation; `HAVING` filters groups after computing aggregates.

**Pitfall 3: “You can put `SUM(tong_tien)` directly in `WHERE`.”**  
Not at the same aggregate query level. Use `HAVING` or filter the aggregated output in an outer query.

**Pitfall 4: “Once `GROUP BY ma_khach` is used, you can select any `ma_don`.”**  
No. A customer has multiple order IDs; there is no single `ma_don` for the entire group.

**Pitfall 5: “`GROUP BY` automatically shows customers with 0 orders.”**  
No. Starting from the orders table means customers without orders have no source rows. Put the customers table on the left side of a `LEFT JOIN` to retain them.

**Pitfall 6: “`COUNT(*)` after `LEFT JOIN` equals child row count.”**  
Not for unmatched parents. `COUNT(*)` counts rows with `NULL` child columns; use `COUNT(child_primary_key)` when counting child rows.

**Pitfall 7: “`SUM` on a `JOIN`ed table is always right.”**  
No. An order with two line items causes the order's total amount to be added twice.

**Pitfall 8: “`AVG` treats every `NULL` as 0.”**  
No. `AVG` ignores `NULL` values; `SUM` over empty input also returns `NULL`.

**Pitfall 9: “`GROUP BY EXTRACT(MONTH ...)` distinguishes every year.”**  
No. January of multiple years shares month number 1. Include year+month or first-of-month date.

**Pitfall 10: “`ORDER BY SUM(...) DESC LIMIT 3` only sums the first three source rows.”**  
No. The query aggregates across all qualifying rows, then sorts **groups** and returns the top three groups.

**Pitfall 11: “Alias `AS tong` always works directly inside `HAVING tong > ...`.”**  
Not guaranteed, and in PostgreSQL write the full aggregate expression `HAVING SUM(...) > ...` or use an outer CTE.

**Pitfall 12: “The same customer ID appearing in multiple orders means bad duplicate data.”**  
No. That is a valid one-to-many relationship. `GROUP BY` aggregates by customer key without replacing understanding of primary/foreign keys and row semantics.

## 17. Practice Exercises with Suggested Answers

These questions use the `khach_hang` and `don_hang` data created in section 2, prior to any changes.

### Exercise 1 — Total Orders by Status

Write SQL showing order counts per status. How many completed orders are there?

*Suggested answer:*

```sql
SELECT trang_thai, COUNT(*) AS so_don
FROM don_hang
GROUP BY trang_thai
ORDER BY trang_thai;
```

Result: `hoan_tat=5`, `da_huy=2`, `cho_xu_ly=1`.

### Exercise 2 — Customers with at Least Two Completed Orders

Return customer ID, order count, and total amount of **completed orders**, keeping only customers with two or more such orders.

*Suggested answer:*

```sql
SELECT ma_khach,
       COUNT(*) AS so_don,
       SUM(tong_tien) AS tong_tien
FROM don_hang
WHERE trang_thai = 'hoan_tat'
GROUP BY ma_khach
HAVING COUNT(*) >= 2
ORDER BY ma_khach;
```

Result: customers **1** and **2**.

### Exercise 3 — Customers with Completed Total Over 400000

In the sample dataset, which customers have a completed total **greater than 400000**?

*Suggested answer:* Use `WHERE trang_thai='hoan_tat' GROUP BY ma_khach HAVING SUM(tong_tien)>400000`. Result: customers **1** and **3**.

### Exercise 4 — Including Customers Without Orders in the Report

Write SQL returning **all five customers** with their completed order counts, including 0.

*Suggested answer:*

```sql
SELECT
    k.ma_khach,
    k.ho_ten,
    COUNT(d.ma_don) AS so_don_hoan_tat
FROM khach_hang AS k
LEFT JOIN don_hang AS d
    ON d.ma_khach = k.ma_khach
   AND d.trang_thai = 'hoan_tat'
GROUP BY k.ma_khach, k.ho_ten
ORDER BY k.ma_khach;
```

Order counts for customers 1→5 are **2, 2, 1, 0, 0**.

### Exercise 5 — Choosing the Right `COUNT`

In the `LEFT JOIN` query of Exercise 4, what would customers **4** and **5** show if `COUNT(d.ma_don)` were replaced by `COUNT(*)`? Why?

*Suggested answer:* Each would display **1**, because `LEFT JOIN` emits one row per customer with `NULL`s on the order side. `COUNT(*)` counts joined rows; `COUNT(d.ma_don)` only counts non-null order keys.

### Exercise 6 — Completed Total by Month

Group completed orders by month start; what are the exact results for January and February 2026?

*Suggested answer:* Use `date_trunc('month', ngay_dat::timestamp)::date` in `SELECT` and `GROUP BY`, with `WHERE trang_thai='hoan_tat'`. January: **3 orders, 570000**. February: **2 orders, 630000**.

### Exercise 7 — Finding Customers with Only Cancelled Orders or No Orders

Write a query returning customers **without completed orders**. Distinguish those with zero orders from those with only cancelled orders.

*Suggested answer:* `LEFT JOIN` filtering `hoan_tat` in `ON`, `GROUP BY` customer, `HAVING COUNT(d.ma_don)=0` returns customers **4** and **5**. To distinguish them, also compute each customer's total order count via a separate aggregated set or conditional `COUNT` over all orders.

### Exercise 8 — Conditional Counting and Aggregation

One query needs both completed and cancelled order counts for each customer. Should you put `WHERE trang_thai='hoan_tat'` at the top level or use `FILTER`/`CASE`?

*Suggested answer:* Use **`FILTER` or `CASE`** per metric; a top-level `WHERE` would drop cancelled orders before counting.

### Exercise 9 — `SUM` Error After `JOIN`

Order 1001 has total 150000, and a line-items table has **two rows** pointing to it. Why does `SUM(don_hang.tong_tien)` after `JOIN` become 300000?

*Suggested answer:* Two child rows duplicate the order-level value via `JOIN`; aggregate at **one row per order** grain or group the line-items table before joining—do not use `SUM(DISTINCT tong_tien)` as a general fix.

### Exercise 10 — Can `HAVING` Stand Alone?

Without `GROUP BY`, write an SQL statement returning the completed order count only if there are **at least five** such orders. What is returned if only four exist?

*Suggested answer:*

```sql
SELECT COUNT(*) AS so_don
FROM don_hang
WHERE trang_thai = 'hoan_tat'
HAVING COUNT(*) >= 5;
```

If only four orders exist, the query returns **zero rows**, not a row saying `4`.

## Summary

`GROUP BY` creates **groups of rows sharing grouping-key values**; `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX` compute metrics for each group, or for the entire row set if no explicit grouping is given. `WHERE` decides **which rows enter the calculation**, whereas `HAVING` decides **which groups qualify to appear in the result**.

To write accurate aggregate queries, always ask: **What does one source row represent? Which dimensions are we grouping by? Which statuses and time ranges are included? How are `NULL`s and unmatched `JOIN` rows handled? Can aggregated totals be reconciled against source row counts?**

When `GROUP BY`, `HAVING`, keys, `JOIN`, filter conditions, and exact monetary types work together properly, SQL becomes a tool not only for reading data, but for **building trustworthy reports and consistency checks**—essential groundwork for lessons on indexing, transactions, analytics, and database operations.

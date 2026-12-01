# Eliminating Duplicates with DISTINCT and Defining Result Granularity

When querying relational data, the number of returned rows does not depend solely on how many rows are stored in a table. It also depends on the **selected columns**, **table relationships in JOINs**, **filter conditions**, **grouping**, and **deduplication rules**. Two queries reading the same table can return different row counts and both be completely right.

`DISTINCT` removes **duplicate result rows across the SELECT expression list**. However, using it properly requires defining the **result grain** (*granularity*): **which entity or combination does a single result row represent?** One customer, one order, one order line item, or one customer–status pair?

This lesson belongs to SQL *Basic Queries*. Examples use **PostgreSQL** syntax for practice; standard SQL features such as `SELECT DISTINCT`, `GROUP BY`, and `JOIN` are explained separately from PostgreSQL-specific extensions like `DISTINCT ON`.

## 1. What Is a Duplicate Result Row?

Suppose we have a customer table:

| id | ten_khach_hang | thanh_pho |
| --- | --- | --- |
| 1 | An | Hà Nội |
| 2 | Bình | Hà Nội |
| 3 | Chi | Đà Nẵng |
| 4 | Dung | `NULL` |
| 5 | Em | `NULL` |

If we query both customer ID and city:

~~~sql
SELECT id, thanh_pho
FROM khach_hang;
~~~

every row still differs on `id`, even when multiple people live in the same city. But if we select only the city:

~~~sql
SELECT thanh_pho
FROM khach_hang;
~~~

the result can contain `Hà Nội`, `Hà Nội`, `Đà Nẵng`, `NULL`, `NULL`. **The two occurrences of `Hà Nội` are duplicates in the single-column result set**, even though customers An and Bình remain two distinct entities in the base table.

"Duplicate" is therefore **relative to the data being projected by the query**:

- If selecting `id`, customers with distinct IDs are not duplicate rows.
- If selecting `thanh_pho`, customers in the same city produce duplicate values.
- If selecting `thanh_pho, ten_khach_hang`, each **pair** is the unit of comparison.

`DISTINCT` does not detect "business duplicate records" in the table and does not delete stored data. It only adjusts the set of rows **returned by the SELECT statement**.

## 2. SELECT DISTINCT Syntax

General syntax:

~~~sql
SELECT DISTINCT expr_1, expr_2, ...
FROM table_name
WHERE condition;
~~~

`DISTINCT` applies to the **entire SELECT expression list**, not just the first expression. Two rows are treated as duplicates in the output only when all corresponding values are indistinguishable under the DBMS's deduplication rules.

Example:

~~~sql
SELECT DISTINCT thanh_pho
FROM khach_hang;
~~~

On the sample data, there are three distinct city values: `Hà Nội`, `Đà Nẵng`, and `NULL`. `DISTINCT` keeps one occurrence of each distinct value.

Adding `ten_khach_hang`:

~~~sql
SELECT DISTINCT thanh_pho, ten_khach_hang
FROM khach_hang;
~~~

Because all five customers have different names, all five `(thanh_pho, ten_khach_hang)` pairs remain distinct. That query **is not the way to pick one representative customer per city**.

### 2.1. SELECT Defaults to ALL

In standard SQL, omitting `DISTINCT` keeps duplicate rows whenever they occur. You can write it explicitly:

~~~sql
SELECT ALL thanh_pho FROM khach_hang;
~~~

and:

~~~sql
SELECT thanh_pho FROM khach_hang;
~~~

which carry the same meaning. The result model of an SQL query is normally a **multiset** or *bag*: the same row of values can appear multiple times, unlike a mathematical set where each element appears once.

### 2.2. DISTINCT Does Not Sort Results

~~~sql
SELECT DISTINCT thanh_pho
FROM khach_hang;
~~~

does not guarantee `Hà Nội` appears before `Đà Nẵng`, even though the DBMS may sometimes implement `DISTINCT` using a sort operation. For deterministic ordering, add `ORDER BY`:

~~~sql
SELECT DISTINCT thanh_pho
FROM khach_hang
ORDER BY thanh_pho;
~~~

The position of `NULL` during sorting and string comparison rules depend on the DBMS, collation, and `NULLS FIRST`/`NULLS LAST` options if supported.

### 2.3. DISTINCT Does Not Modify Source Data

~~~sql
SELECT DISTINCT thanh_pho
FROM khach_hang;
~~~

only deduplicates on **read**. The `khach_hang` table still contains all customers: An, Bình, Chi, Dung, and Em. To prevent duplicates on **write** per a business rule, use an appropriate `UNIQUE` constraint/key; to actually remove stored rows, use intentional DML operations. Never confuse `SELECT DISTINCT` with `DELETE`, `DROP`, or `UNIQUE`.

## 3. Practicing with a Consistent Dataset

The examples below use three small tables. You can run the entire setup block in a fresh **PostgreSQL** session. A `TEMP TABLE` exists only for that connection session and is not a permanent table.

~~~sql
CREATE TEMP TABLE khach_hang (
    id INTEGER PRIMARY KEY,
    ten_khach_hang TEXT NOT NULL,
    thanh_pho TEXT
);

INSERT INTO khach_hang (id, ten_khach_hang, thanh_pho)
VALUES
    (1, 'An',   'Hà Nội'),
    (2, 'Bình', 'Hà Nội'),
    (3, 'Chi',  'Đà Nẵng'),
    (4, 'Dung', NULL),
    (5, 'Em',   NULL);

CREATE TEMP TABLE don_hang (
    id INTEGER PRIMARY KEY,
    khach_hang_id INTEGER NOT NULL REFERENCES khach_hang(id),
    thoi_diem_dat TIMESTAMPTZ NOT NULL,
    trang_thai TEXT NOT NULL,
    tong_tien NUMERIC(12, 2) NOT NULL
);

INSERT INTO don_hang
    (id, khach_hang_id, thoi_diem_dat, trang_thai, tong_tien)
VALUES
    (101, 1, '2026-01-02 09:00:00+07', 'DA_XAC_NHAN', 200000),
    (102, 1, '2026-01-05 10:00:00+07', 'DA_XAC_NHAN', 150000),
    (103, 2, '2026-01-03 14:00:00+07', 'MOI',         300000),
    (104, 3, '2026-01-04 16:00:00+07', 'DA_XAC_NHAN', 200000),
    (105, 3, '2026-01-06 08:00:00+07', 'MOI',         100000);

CREATE TEMP TABLE chi_tiet_don_hang (
    id INTEGER PRIMARY KEY,
    don_hang_id INTEGER NOT NULL REFERENCES don_hang(id),
    ma_san_pham TEXT NOT NULL,
    so_luong INTEGER NOT NULL
);

INSERT INTO chi_tiet_don_hang
    (id, don_hang_id, ma_san_pham, so_luong)
VALUES
    (1001, 101, 'SP_A', 1),
    (1002, 101, 'SP_B', 2),
    (1003, 102, 'SP_A', 1),
    (1004, 103, 'SP_C', 3),
    (1005, 104, 'SP_B', 1),
    (1006, 105, 'SP_C', 2);
~~~

Each table has a different row count and natural granularity:

| Table | Row Count | Natural Grain | Key Identifying Each Row |
| --- | ---: | --- | --- |
| `khach_hang` | 5 | One customer | `khach_hang.id` |
| `don_hang` | 5 | One order | `don_hang.id` |
| `chi_tiet_don_hang` | 6 | One product line item in an order | `chi_tiet_don_hang.id` |

Their relationships:

~~~mermaid
flowchart LR
    K["khach_hang\n1 row / customer"] -->|"1 customer: 0..n orders"| D["don_hang\n1 row / order"]
    D -->|"1 order: 0..n line items"| C["chi_tiet_don_hang\n1 row / line item"]
~~~

Customer `1` has two orders (101, 102); customer `3` has two orders (104, 105); customers `4` and `5` have no orders yet. Order `101` has two line items. These facts determine row counts when joining tables.

## 4. What Is Result Granularity (*Grain*)?

**Grain** answers the question: **"Which entity or identifying combination does one row of the result correspond to?"**

Examples:

| Goal | Grain | Typical Result Identifier Column(s) |
| --- | --- | --- |
| Customer list | One row per customer | `khach_hang.id` |
| Order list | One row per order | `don_hang.id` |
| Products per order | One row per order line item | `chi_tiet_don_hang.id` |
| Cities with customers | One row per city value | `thanh_pho` |
| Total spending per customer | One row per customer | `khach_hang_id` |
| Order count by customer and status | One row per customer–status pair | `(khach_hang_id, trang_thai)` |

Grain must be determined **before** choosing `DISTINCT`, `GROUP BY`, or `JOIN`. If the requirement is "one row per customer", a query returning multiple rows because a customer placed multiple orders needs a rethink of **how tables are joined or aggregated**, rather than blindly assuming duplicate rows after JOIN mean corrupted data.

### 4.1. Grain Is Not Column Count

A row with 15 columns can still represent **one customer**. Conversely, a result with just 2 columns—`khach_hang_id` and `ma_san_pham`—can represent **one customer–product pair**, causing the same customer to appear on multiple rows.

The query author should make the **logical key of the result** explicit. For example:

~~~sql
SELECT id, ten_khach_hang, thanh_pho
FROM khach_hang;
~~~

One row corresponds to one customer `id`. However:

~~~sql
SELECT thanh_pho
FROM khach_hang;
~~~

no longer includes `id`; now the query returns **the city value of each customer row**, allowing repeated cities. Only adding `DISTINCT` shifts the meaning to **one row per distinct city**.

### 4.2. Reducing Grain Can Lose Information

Going from five customer rows down to two non-null cities and one `NULL` **drops** information about how many customers live in each city and who they are. Reducing row count is not inherently wrong; it is right when the goal is a **list of distinct cities present**.

If the goal is "how many customers live in each city", `DISTINCT` alone loses the count information. You must use `GROUP BY` with the `COUNT(*)` aggregate function.

## 5. DISTINCT Across Multiple Columns: The Deduplication Unit Is a Tuple

Example listing all order statuses that appear:

~~~sql
SELECT DISTINCT trang_thai
FROM don_hang
ORDER BY trang_thai;
~~~

The result has two rows:

| trang_thai |
| --- |
| `DA_XAC_NHAN` |
| `MOI` |

Add `khach_hang_id`:

~~~sql
SELECT DISTINCT khach_hang_id, trang_thai
FROM don_hang
ORDER BY khach_hang_id, trang_thai;
~~~

The result has four pairs:

| khach_hang_id | trang_thai |
| ---: | --- |
| 1 | `DA_XAC_NHAN` |
| 2 | `MOI` |
| 3 | `DA_XAC_NHAN` |
| 3 | `MOI` |

Orders 101 and 102 are both `(1, 'DA_XAC_NHAN')`, so only **one** pair remains. Customer 3 has two statuses, so **two rows** remain. This fits the question "which order statuses has each customer had?", not "only one row per customer".

If you add the order `id`:

~~~sql
SELECT DISTINCT id, khach_hang_id, trang_thai
FROM don_hang;
~~~

all five orders appear because `id` is already unique. **Adding a unique column to the SELECT list prevents `DISTINCT` from removing any rows**. Hence, `SELECT DISTINCT *` rarely solves a problem that requires deduplicating over **a subset of columns**.

### 5.1. DISTINCT Operates on Expressions, Not Just Column Names

~~~sql
SELECT DISTINCT upper(trang_thai) AS trang_thai_chuan_hoa
FROM don_hang
ORDER BY trang_thai_chuan_hoa;
~~~

Here duplicate comparison applies to the **result of `upper(trang_thai)`**. With text differing only in case, or rounding/bucketing expressions, two distinct source rows can evaluate to the same expression and collapse into one output row.

Rounding example:

~~~sql
SELECT DISTINCT round(tong_tien / 100000.0) AS bac_gia
FROM don_hang
ORDER BY bac_gia;
~~~

Original `tong_tien` values may differ while `bac_gia` duplicates. Before applying `DISTINCT` over expressions, know **whether you want to distinguish raw values or transformed results**.

### 5.2. Collation and Data Types Affect What Counts as Duplicate

For character strings, the DBMS compares values according to data type and active collation; some collations treat `An` and `an` as equal, while others distinguish them. `DISTINCT` deduplication reflects those rules. Do not assume every DBMS and database treats casing, accents, or whitespace identically.

If business logic calls for "each normalized email once", define a valid normalization—such as `lower(btrim(email))` in an appropriate environment—and apply `DISTINCT` to the **normalized expression**, rather than assuming `DISTINCT email` understands business email rules on its own.

## 6. DISTINCT and NULL

`NULL` in SQL represents a missing or unknown value. In ordinary comparisons:

~~~sql
SELECT NULL = NULL AS ket_qua;
~~~

the result is not `TRUE`, but the logical value **`UNKNOWN`** (commonly displayed as `NULL`). Yet in **`SELECT DISTINCT`**, multiple rows with `NULL` in the same expression position are **grouped into a single result tuple**.

On the sample table:

~~~sql
SELECT DISTINCT thanh_pho
FROM khach_hang;
~~~

returns three distinct values: `Hà Nội`, `Đà Nẵng`, and **one** `NULL`. Customers Dung and Em are not deleted; the query simply displays one instance of the "unknown city" state.

To inspect customers missing a city individually:

~~~sql
SELECT id, ten_khach_hang
FROM khach_hang
WHERE thanh_pho IS NULL
ORDER BY id;
~~~

Both rows appear because their `id`s differ and the query preserves customer grain.

### 6.1. DISTINCT and UNIQUE Behave Differently with NULL

Both share the word "unique", yet the two mechanisms serve different goals:

- `SELECT DISTINCT thanh_pho` collapses `NULL` outputs into one representative in the returned row set.
- `UNIQUE (thanh_pho)` is a **write-time constraint**. DBMSs handle multiple `NULL`s in a unique constraint differently: PostgreSQL defaults to allowing multiple `NULL`s, whereas SQL Server on a standard single-column unique constraint has different restrictions.

Never infer from `SELECT DISTINCT` behavior that `UNIQUE` will permit or reject `NULL` data in the exact same way.

### 6.2. Counting NULLs Requires the Right Function

~~~sql
SELECT
    COUNT(*) AS tong_so_khach,
    COUNT(thanh_pho) AS so_khach_co_thanh_pho,
    COUNT(DISTINCT thanh_pho) AS so_thanh_pho_co_gia_tri
FROM khach_hang;
~~~

With the sample data:

| tong_so_khach | so_khach_co_thanh_pho | so_thanh_pho_co_gia_tri |
| ---: | ---: | ---: |
| 5 | 3 | 2 |

`COUNT(*)` counts all rows; `COUNT(thanh_pho)` counts rows where city is **not `NULL`**; `COUNT(DISTINCT thanh_pho)` counts **distinct non-`NULL` city values**. Meanwhile, `SELECT DISTINCT thanh_pho` returns **three** rows because it also displays one `NULL` row. This is not a contradiction: `COUNT(expr)` ignores `NULL` arguments.

## 7. DISTINCT and GROUP BY: Both Can Reduce Rows, but Answer Different Questions

A unique list of cities can be produced in two ways:

~~~sql
SELECT DISTINCT thanh_pho
FROM khach_hang;

SELECT thanh_pho
FROM khach_hang
GROUP BY thanh_pho;
~~~

When selecting **only the grouping column(s)** as above, both statements normally yield the same set of values, including one `NULL` group. However:

- `DISTINCT` emphasizes **eliminating identical output rows after projection**.
- `GROUP BY` defines **groups of rows** and enables aggregate functions such as `COUNT`, `SUM`, `AVG`, `MIN`, and `MAX`.

For example, asking "how many customers are in each city?":

~~~sql
SELECT
    thanh_pho,
    COUNT(*) AS so_khach
FROM khach_hang
GROUP BY thanh_pho
ORDER BY thanh_pho NULLS LAST;
~~~

Result:

| thanh_pho | so_khach |
| --- | ---: |
| Đà Nẵng | 1 |
| Hà Nội | 2 |
| `NULL` | 2 |

You cannot run `SELECT DISTINCT thanh_pho` and read off the count of two customers in Hà Nội, because multiplicity was discarded.

### 7.1. GROUP BY Can Establish a New Grain

Example aggregating revenue per customer:

~~~sql
SELECT
    khach_hang_id,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_doanh_thu
FROM don_hang
GROUP BY khach_hang_id
ORDER BY khach_hang_id;
~~~

Result:

| khach_hang_id | so_don | tong_doanh_thu |
| ---: | ---: | ---: |
| 1 | 2 | 350000.00 |
| 2 | 1 | 300000.00 |
| 3 | 2 | 300000.00 |

The new grain is **one row per customer who has orders**. An's two orders are **summed**, not collapsed into one order as with `DISTINCT khach_hang_id`.

If the requirement includes customers without orders, start from the customer table, use `LEFT JOIN`, and count/aggregate carefully to keep customers with no child records:

~~~sql
SELECT
    kh.id AS khach_hang_id,
    kh.ten_khach_hang,
    COUNT(dh.id) AS so_don,
    COALESCE(SUM(dh.tong_tien), 0) AS tong_doanh_thu
FROM khach_hang AS kh
LEFT JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ten_khach_hang
ORDER BY kh.id;
~~~

`COUNT(dh.id)` returns `0` when there are no orders because `dh.id` is `NULL` on an unmatched `LEFT JOIN` row. Using `COUNT(*)` would still count the null-extended row and falsely report `1`. That is a grain and counting bug that `DISTINCT` cannot fix.

### 7.2. COUNT DISTINCT Differs from SELECT DISTINCT

~~~sql
SELECT COUNT(DISTINCT khach_hang_id) AS so_khach_da_mua
FROM don_hang;
~~~

returns `3`, because orders come from customers 1, 2, and 3. Meanwhile:

~~~sql
SELECT DISTINCT khach_hang_id
FROM don_hang;
~~~

returns **three rows** containing IDs `1`, `2`, `3`. Both use the notion of distinct values, yet the first returns **a single count**, while the second returns **a list**.

Some DBMSs permit counting distinct across multiple expressions, though syntax and `NULL` handling vary. To count distinct `(khach_hang_id, trang_thai)` pairs cleanly in PostgreSQL, you can use a subquery:

~~~sql
SELECT COUNT(*) AS so_cap_phan_biet
FROM (
    SELECT DISTINCT khach_hang_id, trang_thai
    FROM don_hang
) AS cac_cap;
~~~

The result is `4` on the sample data.

## 8. DISTINCT After JOIN: Always Check Relationships First

This is the most common scenario where learners reach for `DISTINCT` prematurely. First understand **what each row entering or leaving the JOIN represents**.

### 8.1. One-to-Many Relationship: One Customer – Many Orders

~~~sql
SELECT
    kh.id AS khach_hang_id,
    kh.ten_khach_hang,
    dh.id AS don_hang_id
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id, dh.id;
~~~

Result:

| khach_hang_id | ten_khach_hang | don_hang_id |
| ---: | --- | ---: |
| 1 | An | 101 |
| 1 | An | 102 |
| 2 | Bình | 103 |
| 3 | Chi | 104 |
| 3 | Chi | 105 |

An and Chi appear twice because each has two orders. This **is not corrupted data**. The post-JOIN grain is **one row per order with customer info**. Since `don_hang_id` is selected, all five rows are distinct, so:

~~~sql
SELECT DISTINCT
    kh.id AS khach_hang_id,
    kh.ten_khach_hang,
    dh.id AS don_hang_id
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id;
~~~

still returns five rows.

### 8.2. When You Only Want Customers Who Have Orders

When the true requirement is **each customer with at least one order appearing once**, there are two approaches:

**Approach A: JOIN then DISTINCT at customer grain**

~~~sql
SELECT DISTINCT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id
ORDER BY kh.id;
~~~

The result has three customers: An, Bình, Chi. Notice **`dh.id` is omitted**, because including it forces the grain back to per-order.

**Approach B: EXISTS to express existence**

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang
FROM khach_hang AS kh
WHERE EXISTS (
    SELECT 1
    FROM don_hang AS dh
    WHERE dh.khach_hang_id = kh.id
)
ORDER BY kh.id;
~~~

`EXISTS` directly answers "does this customer **have at least one** order?" without generating multiplied rows from orders. When no columns from the child rows are needed, `EXISTS` expresses intent more cleanly and lets the optimizer execute it as a *semi-join*. Never assume it is always faster; verify against the actual execution plan and indexes.

### 8.3. Joining to a Detail Table Multiplies Rows Further

~~~sql
SELECT
    dh.id AS don_hang_id,
    ct.id AS chi_tiet_id,
    ct.ma_san_pham,
    ct.so_luong
FROM don_hang AS dh
JOIN chi_tiet_don_hang AS ct
    ON ct.don_hang_id = dh.id
ORDER BY dh.id, ct.id;
~~~

The result has **six** detail rows because order 101 has two line items. If you need **one row per order**, joining directly to line items without grouping produces multiple rows for order 101. Adding `DISTINCT dh.id` only lists order IDs and cannot compute total product quantities.

To find the total quantity of products in each order:

~~~sql
SELECT
    dh.id AS don_hang_id,
    SUM(ct.so_luong) AS tong_so_luong
FROM don_hang AS dh
JOIN chi_tiet_don_hang AS ct
    ON ct.don_hang_id = dh.id
GROUP BY dh.id
ORDER BY dh.id;
~~~

The grain is one row per **order**, and total quantity is summed from the line items. With the sample data, order `101` totals `3` product units (`1 + 2`), not `2` (the line count) and not `1` (looking at one item).

### 8.4. Wrong JOIN Condition: DISTINCT Hides Symptoms

Example intentionally missing a join condition:

~~~sql
-- Risk illustration: without ON, every pair is produced!
SELECT kh.id, dh.id
FROM khach_hang AS kh
CROSS JOIN don_hang AS dh;
~~~

With five customers and five orders, the output has **25 pairs**. `SELECT DISTINCT kh.id` afterward might return five customer IDs and look "right in count", yet that does not prove the join is logically valid. A bad join can inflate revenue totals, order counts, or pagination results.

Whenever row counts surge unexpectedly, check **join keys and 1–1, 1–n, n–n relationships** first. `DISTINCT` should only be used when the true goal is a **set of distinct values**.

## 9. "One Row per Customer" While Still Needing Order Details

This requirement demands a **representative selection rule**, not simple deduplication.

Suppose you want **one row per purchasing customer, along with their latest order**. If you write:

~~~sql
SELECT DISTINCT
    kh.id,
    kh.ten_khach_hang,
    dh.id,
    dh.thoi_diem_dat
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id;
~~~

you still get five rows, because An's two orders have different IDs and timestamps. Removing order columns from SELECT to get three customers **loses the latest order details**. You need a rule to pick one representative order.

### 9.1. Using ROW_NUMBER to Pick a Representative Row

An SQL pattern using a **window function**:

~~~sql
WITH don_duoc_xep_hang AS (
    SELECT
        dh.id AS don_hang_id,
        dh.khach_hang_id,
        dh.thoi_diem_dat,
        dh.tong_tien,
        ROW_NUMBER() OVER (
            PARTITION BY dh.khach_hang_id
            ORDER BY dh.thoi_diem_dat DESC, dh.id DESC
        ) AS stt
    FROM don_hang AS dh
)
SELECT
    kh.id AS khach_hang_id,
    kh.ten_khach_hang,
    dxh.don_hang_id,
    dxh.thoi_diem_dat,
    dxh.tong_tien
FROM khach_hang AS kh
JOIN don_duoc_xep_hang AS dxh
    ON dxh.khach_hang_id = kh.id
   AND dxh.stt = 1
ORDER BY kh.id;
~~~

`PARTITION BY dh.khach_hang_id` partitions orders by customer; `ORDER BY` sorts newest orders first; `ROW_NUMBER()` assigns `1, 2, ...` within each customer; `stt = 1` picks **one latest order**.

Adding `dh.id DESC` breaks ties deterministically if two orders share the same timestamp. On the sample data:

| khach_hang_id | ten_khach_hang | don_hang_id |
| ---: | --- | ---: |
| 1 | An | 102 |
| 2 | Bình | 103 |
| 3 | Chi | 105 |

Customers without orders do not appear because of `JOIN`. To include Dung and Em as well, switch to `LEFT JOIN` with `dxh.stt = 1` in the **`ON` clause** (or pre-filter in the CTE) so customers without orders appear with `NULL` order columns.

A window function does not reduce row count by itself; the `stt = 1` filter is what selects one representative row at the desired grain.

### 9.2. PostgreSQL: DISTINCT ON Picks One Row per Group

PostgreSQL offers the **`DISTINCT ON`** extension, which is not portable standard SQL across all DBMSs:

~~~sql
SELECT DISTINCT ON (khach_hang_id)
    khach_hang_id,
    id AS don_hang_id,
    thoi_diem_dat,
    tong_tien
FROM don_hang
ORDER BY khach_hang_id, thoi_diem_dat DESC, id DESC;
~~~

`DISTINCT ON (khach_hang_id)` **keeps the first row of each customer group** according to the `ORDER BY` order. PostgreSQL requires the `DISTINCT ON` expressions to match the leading expressions of `ORDER BY` per its rules. Thus `ORDER BY khach_hang_id, thoi_diem_dat DESC, id DESC` is proper: group by customer, then prefer the latest order and highest ID on ties.

Without a sufficiently deterministic sort order, "the first row" is not reproducible. This marks a major difference from standard **`SELECT DISTINCT`**: `DISTINCT ON` keeps **other columns from a chosen row**, whereas `SELECT DISTINCT` only removes **completely identical output tuples**.

If your application targets multiple DBMSs, `ROW_NUMBER() OVER (PARTITION BY ... ORDER BY ...)` is usually more portable, though target syntax and optimizer behavior should still be verified.

## 10. DISTINCT, ORDER BY, and LIMIT/OFFSET

Filtering, deduplication, sorting, and pagination play distinct roles. One common way to picture the **logical** processing order of an SQL query is:

~~~mermaid
flowchart TD
    A["FROM / JOIN: form the source row set"] --> B["WHERE: filter rows"]
    B --> C["GROUP BY: group when aggregating"]
    C --> D["HAVING: filter groups"]
    D --> E["SELECT: compute result expressions"]
    E --> F["DISTINCT: remove duplicate result tuples"]
    F --> G["ORDER BY: sort results"]
    G --> H["LIMIT / OFFSET / FETCH: take result slice"]
~~~

This is a **logical model for understanding semantics**, not a guarantee of physical execution order in the plan. The optimizer may alter strategies or push filters down for efficiency while preserving exact semantics.

### 10.1. Paginating After Deduplication

~~~sql
SELECT DISTINCT trang_thai
FROM don_hang
ORDER BY trang_thai
LIMIT 1;
~~~

This returns one status in sorted order after deduplication. It is not equivalent to taking one order first and then inspecting its status:

~~~sql
SELECT DISTINCT trang_thai
FROM (
    SELECT trang_thai
    FROM don_hang
    ORDER BY id
    LIMIT 1
) AS mot_don;
~~~

The second query intentionally limits the **input** data to one order before `DISTINCT`, which can yield a different set of statuses. Where `LIMIT` sits in a query or subquery changes meaning.

### 10.2. ORDER BY with SELECT DISTINCT

In PostgreSQL, when using `SELECT DISTINCT`, expressions used in `ORDER BY` must normally appear in the SELECT list:

~~~sql
-- Valid:
SELECT DISTINCT trang_thai
FROM don_hang
ORDER BY trang_thai;

-- Invalid in PostgreSQL:
-- SELECT DISTINCT trang_thai
-- FROM don_hang
-- ORDER BY thoi_diem_dat DESC;
~~~

Because a status can appear across multiple orders at different timestamps, "sort by the timestamp of the status" **is ambiguous about which timestamp to pick**. If you want to sort by the latest occurrence of each status, define it explicitly with an aggregate:

~~~sql
SELECT
    trang_thai,
    MAX(thoi_diem_dat) AS xuat_hien_moi_nhat
FROM don_hang
GROUP BY trang_thai
ORDER BY xuat_hien_moi_nhat DESC, trang_thai;
~~~

### 10.3. Paginated Results Need Deterministic Ordering

`LIMIT 10 OFFSET 10` does not give a "stable second page" without an explicit `ORDER BY`. Even with `DISTINCT`, page contents can shift as data is inserted or updated. For large, frequently updated datasets, consider **keyset pagination** when an appropriate key/ordering exists; that is a pagination-model choice, not a substitute for `DISTINCT`.

## 11. Performance: DISTINCT Has a Cost and Does Not Fix Bad Design

To identify distinct rows, the DBMS typically uses strategies such as **sorting and deduplicating** or **hashing by distinct keys**. On large datasets, this consumes memory, CPU, I/O, or temp space. The exact plan depends on the DBMS, statistics, indexes, row width, and query.

For example:

~~~sql
SELECT DISTINCT khach_hang_id
FROM don_hang;
~~~

may outperform fetching all orders and deduplicating in the application, but `DISTINCT` is never "free". If your goal is filtering customers with orders, `EXISTS` may express it better; if your goal is total spending per customer, `GROUP BY` provides the right calculation. Pick the **right operator for the semantics**, then optimize.

### 11.1. Questions to Ask When Row Counts Spike Unexpectedly

1. Is the **desired grain** one customer, one order, one line item, or one value pair?
2. What is each table's grain? Which key uniquely identifies each row?
3. Does the JOIN condition use the right key and all required components, especially in multi-tenant data?
4. Are you joining from a parent table to multiple child rows or multiple 1–n relationships at once?
5. Are you selecting an `id` column that prevents `DISTINCT` from reducing row count?
6. Do you need to deduplicate tuples, count distinct values, aggregate, or select a representative row?

In particular, joining **two 1–n child tables** of the same parent multiplies one side's rows by the other's. For example, an order with three line items and two payment events produces six rows when joined together. Taking `SUM(so_luong)` after that join **doubles** the sum. Adding `DISTINCT` in SELECT does not guarantee the sum is right; normally you must **aggregate each child table to order grain before joining**.

### 11.2. Using EXPLAIN to Spot Row Multiplication

In PostgreSQL:

~~~sql
EXPLAIN
SELECT DISTINCT kh.id, kh.ten_khach_hang
FROM khach_hang AS kh
JOIN don_hang AS dh ON dh.khach_hang_id = kh.id;
~~~

`EXPLAIN` shows the optimizer's planned execution steps, revealing joins, sorts, or deduplication nodes. Running `EXPLAIN ANALYZE` **actually executes the query** to measure real timings and row counts; only use it in an appropriate environment, especially with data-modifying statements.

You cannot accurately judge performance merely by spotting the `DISTINCT` keyword; performance depends on data, indexes, configuration, and query intent.

## 12. Ways to Verify Grain and Row Counts

When debugging a real query, run small diagnostic queries:

**Count source rows:**

~~~sql
SELECT COUNT(*) AS so_don
FROM don_hang;
-- 5
~~~

**Count distinct customers in orders:**

~~~sql
SELECT COUNT(DISTINCT khach_hang_id) AS so_khach_co_don
FROM don_hang;
-- 3
~~~

**Find customers appearing more than once in orders:**

~~~sql
SELECT
    khach_hang_id,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY khach_hang_id
HAVING COUNT(*) > 1
ORDER BY khach_hang_id;
-- Customers 1 and 3, each with 2 orders.
~~~

**Check row count after JOIN:**

~~~sql
SELECT COUNT(*) AS so_dong_sau_join
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id;
-- 5 rows: one row per order, in this sample set.
~~~

**Check grain via distinct key counts:**

~~~sql
SELECT
    COUNT(*) AS so_dong,
    COUNT(DISTINCT kh.id) AS so_khach,
    COUNT(DISTINCT dh.id) AS so_don
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id;
-- so_dong = 5, so_khach = 3, so_don = 5.
~~~

In this example, `so_dong` equals `so_don`, so the post-JOIN result keeps one row per order; `so_khach` is smaller because one customer can place multiple orders. Even so, row-count checks alone are **not sufficient proof** that a JOIN is always right: missing rows and duplicated rows can accidentally cancel out in counts. Also inspect join keys, relationship logic, and sample rows.

### 12.1. Do Not Rely on DISTINCT to Clean Up a Dirty Source Table

If a source table truly contains business duplicates—say two customer records with the same identifier from an import bug—fix it at write time and consider a `UNIQUE` constraint. `SELECT DISTINCT` only alters display output and does not stop duplicates from being inserted or causing bugs elsewhere.

Conversely, multiple orders for one customer or multiple products in one order are completely **valid** data. Calling them "duplicates" because a customer name repeats confuses customer grain with order or line-item grain.

## 13. Quick Selection Guide: Which Approach for Which Requirement?

| Business Question | Result Grain | Appropriate Approach |
| --- | --- | --- |
| Which cities appear in customer data? | One city value | `SELECT DISTINCT thanh_pho` |
| How many cities have been entered? | One count | `COUNT(DISTINCT thanh_pho)` |
| How many customers are in each city? | One row per city | `GROUP BY thanh_pho`, `COUNT(*)` |
| Which customers have placed orders? | One row per purchasing customer | `WHERE EXISTS (...)`, or JOIN then `DISTINCT` on customer columns only |
| How many orders has each customer placed? | One row per customer | `GROUP BY khach_hang_id`, `COUNT(*)` |
| Which order statuses has each customer had? | One row per customer–status pair | `SELECT DISTINCT khach_hang_id, trang_thai` |
| Latest order per customer? | One row per purchasing customer | `ROW_NUMBER()` and filter `rn = 1`; PostgreSQL has `DISTINCT ON` |
| Total product quantity per order? | One row per order | JOIN line items then `SUM`/`GROUP BY` at order grain |
| Prevent duplicate emails in the DB? | Write-time rule, not a read query | `UNIQUE` constraint matching business semantics |

## 14. Common Mistakes with DISTINCT

| Misconception or Buggy Pattern | Why It Is Wrong or Insufficient | Correct Mental Model |
| --- | --- | --- |
| "`DISTINCT` applies only to the first column." | It applies to the **entire tuple of expressions** in SELECT. | Identify the full column set defining uniqueness. |
| "JOIN returns too many rows, so add `DISTINCT *`." | A 1–n JOIN legitimately produces distinct rows. | Check JOIN keys and desired grain. |
| "`DISTINCT id, ten` gives one row per name." | Unique `id` makes every pair distinct. | Select only columns that define uniqueness or pick a representative rule. |
| "`DISTINCT` picks the latest order." | It cannot select by date on its own. | Use `ROW_NUMBER`, `DISTINCT ON`, or a rule-based query pattern. |
| "`DISTINCT` results are automatically ordered." | Without `ORDER BY`, ordering is not guaranteed. | Add an explicit sort order when needed. |
| "`DISTINCT` and `GROUP BY` are the same." | `GROUP BY` enables aggregation; `DISTINCT` removes duplicate output tuples. | Choose according to the business question. |
| "`COUNT(DISTINCT col)` equals the row count of `SELECT DISTINCT col`." | `COUNT(expr)` ignores `NULL`; `SELECT DISTINCT` can keep one `NULL` row. | Account for each expression's `NULL` rules. |
| "Using `DISTINCT` fixes inflated money totals from a bad JOIN." | Row multiplication affects sums before deduplication. | Fix the JOIN or aggregate at the right grain first. |
| "Using `DISTINCT` prevents new duplicate data." | `DISTINCT` only affects `SELECT` queries. | Enforce appropriate constraints/indexes on write. |
| "Fewer rows means a more accurate query." | Needed detail may have been discarded. | Verify against the required grain. |

## 15. Practice Exercises with Solutions

All exercises use the data from section 3 in PostgreSQL unless stated otherwise. Identify the **grain** (what one row represents) before predicting row counts.

### Exercise 1: Single-Column DISTINCT

~~~sql
SELECT DISTINCT trang_thai
FROM don_hang;
~~~

**Question:** How many rows? **Solution:** Two rows, corresponding to `DA_XAC_NHAN` and `MOI`. Without `ORDER BY`, do not assume display order.

### Exercise 2: Two-Column DISTINCT

~~~sql
SELECT DISTINCT khach_hang_id, trang_thai
FROM don_hang;
~~~

**Question:** How many rows? **Solution:** Four rows: `(1, DA_XAC_NHAN)`, `(2, MOI)`, `(3, DA_XAC_NHAN)`, `(3, MOI)`. Orders 101 and 102 of customer 1 share the same pair, so they appear once.

### Exercise 3: Adding an ID Column

~~~sql
SELECT DISTINCT id, khach_hang_id, trang_thai
FROM don_hang;
~~~

**Question:** Why does the result have five rows? **Solution:** `id` is the unique order key, so every `(id, khach_hang_id, trang_thai)` triple is unique. `DISTINCT` reduces zero rows.

### Exercise 4: DISTINCT and NULL

~~~sql
SELECT DISTINCT thanh_pho
FROM khach_hang;

SELECT COUNT(DISTINCT thanh_pho)
FROM khach_hang;
~~~

**Question:** Why does the first query return three rows while the second returns `2`? **Solution:** `SELECT DISTINCT` displays the two non-null cities plus one `NULL` row. `COUNT(DISTINCT ...)` counts only distinct non-`NULL` values.

### Exercise 5: JOIN or Duplicate Data?

~~~sql
SELECT kh.ten_khach_hang, dh.id
FROM khach_hang AS kh
JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id;
~~~

**Question:** Why do An and Chi repeat twice? **Solution:** Each has two orders. The query's grain is **one order with customer name**; repeating customer names is expected for a 1–n relationship. If you want one row per customer, clarify whether you need purchasing customers, order counts, or latest orders, and pick `EXISTS`, `GROUP BY`, or `ROW_NUMBER` accordingly.

### Exercise 6: Order Count per Customer, Including Non-Buyers

Write a query returning one row per customer (five rows total), with `so_don = 0` for Dung and Em.

**One solution:**

~~~sql
SELECT
    kh.id,
    kh.ten_khach_hang,
    COUNT(dh.id) AS so_don
FROM khach_hang AS kh
LEFT JOIN don_hang AS dh
    ON dh.khach_hang_id = kh.id
GROUP BY kh.id, kh.ten_khach_hang
ORDER BY kh.id;
~~~

`COUNT(dh.id)` counts **non-NULL** order IDs, returning `0` for customers without orders. `COUNT(*)` is wrong here because the null-extended row from `LEFT JOIN` still gets counted.

### Exercise 7: Selecting the Latest Order

**Requirement:** Return one row per purchasing customer with the ID of their latest order. Should you use `SELECT DISTINCT khach_hang_id, id`?

**Solution:** No, because every order `id` is unique, that query still returns all five rows. You can write:

~~~sql
SELECT khach_hang_id, don_hang_id
FROM (
    SELECT
        khach_hang_id,
        id AS don_hang_id,
        ROW_NUMBER() OVER (
            PARTITION BY khach_hang_id
            ORDER BY thoi_diem_dat DESC, id DESC
        ) AS rn
    FROM don_hang
) AS x
WHERE rn = 1
ORDER BY khach_hang_id;
~~~

The result contains `(1, 102)`, `(2, 103)`, `(3, 105)`. The grain is one row per customer with orders.

### Exercise 8: A Product Can Appear in Multiple Orders

~~~sql
SELECT DISTINCT ma_san_pham
FROM chi_tiet_don_hang
ORDER BY ma_san_pham;
~~~

**Question:** Which codes appear in the result? **Solution:** `SP_A`, `SP_B`, `SP_C` — each once. This is a **list of product codes that have appeared**, not line-item counts, total quantities, or the full system product catalog.

### Exercise 9: Distinguishing Order Line Count from Total Product Quantity

~~~sql
SELECT
    don_hang_id,
    COUNT(*) AS so_dong_hang,
    SUM(so_luong) AS tong_so_luong
FROM chi_tiet_don_hang
GROUP BY don_hang_id
ORDER BY don_hang_id;
~~~

**Question:** For order `101`, what are the two result columns? **Solution:** `so_dong_hang = 2` because there are two line items, whereas `tong_so_luong = 3` because quantities are `1 + 2`. `SELECT DISTINCT don_hang_id` only tells you the order exists, not these metrics.

## 16. Checklist When Reading Any Query

Before any SQL query containing `DISTINCT`, state in one short sentence: **"I need one row per ..."**. If the rest of that sentence is *city value*, `SELECT DISTINCT thanh_pho` fits. If it is *customer*, preserve the customer key; if it is *order*, preserve the order key; if it is *latest order per customer*, define a representative selection rule.

`DISTINCT` is a useful tool for removing **repeated output tuples**. It operates across the full SELECT expression list, merges matching `NULL`s at corresponding positions, and neither sorts nor modifies source data. Combining `DISTINCT` properly with **grain**, `JOIN`, `GROUP BY`, `COUNT(DISTINCT ...)`, `EXISTS`, and representative-row patterns keeps SQL results both semantically accurate and free from lost or inflated data.

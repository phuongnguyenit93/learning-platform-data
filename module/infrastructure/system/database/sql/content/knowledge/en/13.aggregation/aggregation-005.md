# Column Selection Rules with GROUP BY in SQL

> **Module:** Database SQL  
> **Chapter:** Data Aggregation  
> **Lesson:** Column Selection Rules with GROUP BY

## 1. Lesson Objectives

After completing this lesson, you will be able to:

- Explain that **GROUP BY produces one row per group** and why the column list in SELECT must follow specific rules.
- Distinguish **grouping columns**, **aggregate functions**, and **detail columns that are not uniquely determined within a group**.
- Write semantically correct SELECT queries combining **GROUP BY**, **COUNT**, **SUM**, **AVG**, **MIN**, **MAX**, **WHERE**, **HAVING**, and **ORDER BY**.
- Spot queries like **SELECT danh_muc, ten_san_pham, COUNT(*) ... GROUP BY danh_muc** that may be rejected or return non-deterministic data.
- Understand the **functional dependency** exception and differences across PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite.
- Know when to add a column to GROUP BY, when to aggregate a column with MIN/MAX, and when to select a **representative row** via a subquery or window function.
- Understand cases involving **NULL** groups, expression-based groups, columns from JOINs, and rows multiplied by one-to-many relationships.
- Avoid the misconception that **ORDER BY**, **DISTINCT**, **ANY_VALUE**, or **MAX** automatically selects the "right row" for each group.
- Verify aggregation results using sample data and accurately express business requirements.

## 2. What Problem Does GROUP BY Solve?

In SQL, a transactional table typically holds **many detail rows**. For example, each order is a row; each customer can have multiple orders. When you need statistics like "how many orders does each customer have" or "how much revenue does each category generate," you must collapse detail rows into **groups**.

Suppose the **don_hang** table contains:

| ma_don_hang | ma_khach_hang | trang_thai | tong_tien | ngay_dat |
|---:|---:|---|---:|---|
| 101 | 1 | PAID | 200000 | 2026-01-10 |
| 102 | 1 | PAID | 150000 | 2026-01-20 |
| 103 | 2 | PENDING | 100000 | 2026-02-01 |
| 104 | 2 | PAID | 300000 | 2026-02-05 |
| 105 | 3 | PAID | 120000 | 2026-02-07 |
| 106 | 2 | PAID | 250000 | 2026-02-10 |
| 107 | NULL | CANCELLED | 90000 | 2026-02-11 |

Column meanings:

- **ma_don_hang**: unique ID of each order.
- **ma_khach_hang**: ID of the customer owning the order, nullable in this sample set.
- **trang_thai**: order status.
- **tong_tien**: value of each order, in Vietnamese Dong.
- **ngay_dat**: order date, of type DATE in this example.

Without GROUP BY:

~~~sql
SELECT
    ma_don_hang,
    ma_khach_hang,
    tong_tien
FROM don_hang;
~~~

The result has one row per order (7 rows).

With GROUP BY:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang
ORDER BY ma_khach_hang;
~~~

Resulting values:

| ma_khach_hang | so_don |
|---:|---:|
| 1 | 2 |
| 2 | 3 |
| 3 | 1 |
| NULL | 1 |

GROUP BY collapses rows with the same **ma_khach_hang** value into groups. Each group produces one result row, and **COUNT(*)** counts the rows in that group.

**Core idea:** after grouping by customer ID, each group has only **one customer ID**, yet it can have **multiple order IDs, multiple order dates, and multiple totals**. Therefore, SELECT cannot arbitrarily pick an ungrouped detail column without specifying which value it represents within the group.

## 3. Foundational Rule for Selecting Columns with GROUP BY

In a SELECT query with GROUP BY, returned expressions must generally belong to one of the following categories:

1. **Grouping key expressions** or expressions derived from values uniquely determined for each group.
2. **Aggregate expressions** such as COUNT(*), SUM(...), AVG(...), MIN(...), MAX(...).
3. **Constant expressions** or expressions combining only values already determined for each group.
4. In DBMSs that support it, columns **functionally dependent** on the grouping key may also be permitted without being listed directly in GROUP BY.

A concise phrasing for beginners:

> **Every value appearing in a grouped result row must have a well-defined meaning for that entire group.** If a column has multiple distinct values within the same group, you must specify how to select or aggregate it, or change the grouping.

### 3.1. Valid Example: Grouping Keys and Aggregates

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_chi,
    MIN(ngay_dat) AS ngay_dau,
    MAX(ngay_dat) AS ngay_cuoi
FROM don_hang
GROUP BY ma_khach_hang
ORDER BY ma_khach_hang;
~~~

Within each customer group:

- **ma_khach_hang** is constant across the group, so it can be returned directly.
- **COUNT(*)** returns the number of rows in the group.
- **SUM(tong_tien)** returns the total amount in the group.
- **MIN(ngay_dat)** and **MAX(ngay_dat)** return the earliest and latest dates in the group, respectively.

Result for the three customers with non-NULL IDs:

| ma_khach_hang | so_don | tong_chi | ngay_dau | ngay_cuoi |
|---:|---:|---:|---|---|
| 1 | 2 | 350000 | 2026-01-10 | 2026-01-20 |
| 2 | 3 | 650000 | 2026-02-01 | 2026-02-10 |
| 3 | 1 | 120000 | 2026-02-07 | 2026-02-07 |

The NULL ma_khach_hang group also produces one row, with so_don = 1 and tong_chi = 90000.

### 3.2. Invalid Example Under Strict Rules

~~~sql
-- Missing rule to pick ma_don_hang for each group.
SELECT
    ma_khach_hang,
    ma_don_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

For customer 1, the group contains **orders 101 and 102**. The query does not state whether to return **101**, **102**, the first order, or the last order. For customer 2, there are three order IDs: **103, 104, 106**.

DBMSs with strict GROUP BY checking reject this query because **ma_don_hang** is neither in GROUP BY nor aggregated. Some DBMSs/modes may execute it and pick an unguaranteed value; that is **not** a reliable way to write SQL.

### 3.3. "Present in GROUP BY" and "Present in SELECT" Do Not Have to Match

You can group by multiple columns while displaying only a subset of the grouping values:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang, trang_thai;
~~~

This query runs, yet it is easily misunderstood: each **(ma_khach_hang, trang_thai)** pair forms its own group, while SELECT displays only the customer ID. Consequently, the same customer ID can appear on **multiple result rows** with no status column explaining why.

**GROUP BY determines the grain of the result; SELECT does not.** When grouping by multiple columns, it is usually best to display all grouping keys so readers understand what each row represents.

## 4. Group Granularity (Grain)

Before writing GROUP BY, answer:

> **What single entity or key combination does each result row represent?**

Examples:

| Requirement | Grouping key | Meaning of each row |
|---|---|---|
| Orders per customer | ma_khach_hang | One customer |
| Orders per status | trang_thai | One status |
| Orders per customer and status | ma_khach_hang, trang_thai | One customer–status pair |
| Revenue per day | ngay_dat | One day |
| Revenue per month | Year/month expression from ngay_dat | One month |
| System-wide revenue | No explicit GROUP BY, only aggregates | One overall total |

Example aggregating by customer and status:

~~~sql
SELECT
    ma_khach_hang,
    trang_thai,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY ma_khach_hang, trang_thai
ORDER BY ma_khach_hang, trang_thai;
~~~

For customer 2:

| ma_khach_hang | trang_thai | so_don | tong_tien |
|---:|---|---:|---:|
| 2 | PAID | 2 | 550000 |
| 2 | PENDING | 1 | 100000 |

If you remove **trang_thai** from GROUP BY, these two groups merge into one group with **3 orders** and **650000** total. If you only remove it from SELECT while keeping it in GROUP BY, the output has two rows for customer 2 that look identical in the displayed key column.

**Wrong grain is the root cause of many incorrect reports, even when the SQL syntax is accepted by the DBMS.**

## 5. Which Expressions Are Allowed in SELECT?

### 5.1. Columns in the GROUP BY Key

~~~sql
SELECT
    trang_thai,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY trang_thai;
~~~

**trang_thai** is used to partition the groups, so its value is uniquely determined within each group.

### 5.2. Aggregate Functions

~~~sql
SELECT
    trang_thai,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien,
    AVG(tong_tien) AS trung_binh,
    MIN(tong_tien) AS thap_nhat,
    MAX(tong_tien) AS cao_nhat
FROM don_hang
GROUP BY trang_thai;
~~~

Each function has a clear meaning within the group:

- **COUNT(*)** counts all rows.
- **COUNT(column)** counts **non-NULL** column values.
- **SUM(column)** sums non-NULL values.
- **AVG(column)** averages non-NULL values.
- **MIN(column)** and **MAX(column)** find the smallest/largest value in the group, ignoring NULL under standard semantics.

If a group has only NULL values for tong_tien, SUM/AVG/MIN/MAX return NULL. **COUNT(*) still counts the rows**, regardless of whether tong_tien is NULL.

### 5.3. Expressions Computed from Grouping Keys

If **ma_khach_hang** is already a grouping key, you can apply a deterministic calculation to it:

~~~sql
SELECT
    ma_khach_hang,
    ma_khach_hang + 1000 AS ma_bao_cao,
    COUNT(*) AS so_don
FROM don_hang
WHERE ma_khach_hang IS NOT NULL
GROUP BY ma_khach_hang;
~~~

**ma_khach_hang + 1000** is uniquely determined by the group value. It is not a detail column varying across rows.

Similarly, with **ngay_dat** as the grouping key:

~~~sql
SELECT
    ngay_dat,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ngay_dat
ORDER BY ngay_dat;
~~~

When you only need the year derived from a date already in GROUP BY, you can use a year-extraction function if the DBMS supports that syntax:

~~~sql
SELECT
    ngay_dat,
    EXTRACT(YEAR FROM ngay_dat) AS nam,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ngay_dat;
~~~

**EXTRACT** is standard SQL syntax, whereas SQL Server uses **YEAR()** or **DATEPART()**, and DBMSs differ on date types. This example illustrates the rule "deterministic expressions of grouped columns," rather than guaranteeing identical syntax across all DBMSs.

### 5.4. Constants

~~~sql
SELECT
    trang_thai,
    'BAO_CAO_DON_HANG' AS loai_bao_cao,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY trang_thai;
~~~

The string **'BAO_CAO_DON_HANG'** is a constant identical across all result rows. It introduces no ambiguity when grouping.

### 5.5. Expressions Combining Grouping Keys and Aggregate Values

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_chi,
    CASE
        WHEN SUM(tong_tien) >= 500000 THEN 'CAO'
        ELSE 'THAP_HOAC_CHUA_BIET'
    END AS nhom_chi_tieu
FROM don_hang
WHERE ma_khach_hang IS NOT NULL
GROUP BY ma_khach_hang;
~~~

Here:

- **ma_khach_hang** is the grouping key.
- **SUM(tong_tien)** is already aggregated per group.
- **CASE** evaluates an aggregated value for the entire group.

The ELSE label in the example is chosen carefully: if SUM returns NULL, the condition **SUM(...) >= 500000** evaluates to UNKNOWN and ELSE is taken. That does not necessarily prove spending is low, so the label includes "unknown."

## 6. Why Is an Ungrouped, Unaggregated Column Considered Ambiguous?

Suppose you need order counts per customer while also showing **order date**:

~~~sql
SELECT
    ma_khach_hang,
    ngay_dat,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

For customer 1, who has two dates **2026-01-10** and **2026-01-20**, which **ngay_dat** value should be returned?

The SQL above **contains no selection rule**. The author might have intended one of the following:

1. Want the customer's **first date** → MIN(ngay_dat).
2. Want the **latest date** → MAX(ngay_dat).
3. Want **one row per day** → include ngay_dat in GROUP BY.
4. Want **details of every order alongside customer order count** → use a window function instead of collapsing to one row per customer.
5. Want **the row of the latest order**, including both the order ID and total amount from that exact row → use ROW_NUMBER or a row-selection query.

A GROUP BY syntax error is often a symptom of an underspecified requirement, not merely a missing column in the GROUP BY list.

### 6.1. Fixing with MIN/MAX When You Truly Want Extrema

~~~sql
SELECT
    ma_khach_hang,
    MIN(ngay_dat) AS ngay_dat_dau,
    MAX(ngay_dat) AS ngay_dat_cuoi,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

This query returns one row per customer with well-defined earliest and latest dates.

**Do not blindly wrap a detail column in MIN or MAX just to silence a DBMS error**. The aggregate function must match business semantics. For instance, MIN(ten_san_pham) returns the lexicographically smallest name by collation, which does not necessarily mean a meaningful "representative product name."

### 6.2. Fixing by Adding the Column to GROUP BY When You Want a Finer Grain

~~~sql
SELECT
    ma_khach_hang,
    ngay_dat,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang, ngay_dat
ORDER BY ma_khach_hang, ngay_dat;
~~~

This returns one row per **customer–date pair**, no longer one row per customer. For customer 1, the output has two rows, each with count 1.

This fixes **the syntax**, yet it is only **business-correct** if the report is meant to group by both customer and date.

## 7. Functional Dependency — An Important Exception

The rule "every non-aggregated column must appear in GROUP BY" is very helpful for beginners, though it is **incomplete** with respect to all SQL features and dialects.

**Functional dependency** means: once you know the value of a column set A, a single unique value of column B is determined. Notation:

~~~text
A -> B
~~~

For example, suppose table **khach_hang** has:

~~~text
khach_hang(
    ma_khach_hang PRIMARY KEY,
    ten_khach_hang,
    thanh_pho
)
~~~

Because **ma_khach_hang** is the primary key, each customer ID corresponds to at most one customer row. Within that table:

~~~text
ma_khach_hang -> ten_khach_hang
ma_khach_hang -> thanh_pho
~~~

Even if name and city are not in GROUP BY, their values are uniquely determined when grouping by the **primary key** of that customer table.

### 7.1. Example: GROUP BY Primary Key

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang;
~~~

In DBMSs that perform the relevant functional-dependency inference, **k.ten_khach_hang** is accepted because the primary key **k.ma_khach_hang** uniquely determines the customer name in each group.

However, **not all DBMSs allow this syntax**, even though a human can deduce it is unambiguous.

A more portable and maintainable way to write it:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY
    k.ma_khach_hang,
    k.ten_khach_hang
ORDER BY k.ma_khach_hang;
~~~

This explicitly lists every displayed detail column and works across many database systems.

### 7.2. Functional Dependency Does Not Mean Every Column from Joined Tables Can Be Selected

Suppose:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    d.ma_don_hang,
    COUNT(*) AS so_dong
FROM khach_hang k
JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang;
~~~

Even when **k.ma_khach_hang** is a primary key, one customer can have **multiple ma_don_hang values**. Therefore:

~~~text
k.ma_khach_hang -> k.ten_khach_hang    (true)
k.ma_khach_hang -> d.ma_don_hang       (generally false)
~~~

Performing a JOIN does not make every column across related tables unique per customer.

### 7.3. Unique Keys and Nullable Keys

A **UNIQUE** constraint can express a one-to-one relationship when its key columns are guaranteed non-NULL, yet NULL handling in UNIQUE constraints and DBMS functional-dependency proofs vary. Do not assume that having a UNIQUE constraint automatically lets every DBMS omit a column from GROUP BY.

If you want portable queries, list all non-aggregated display columns in GROUP BY, or aggregate in a subquery first and JOIN the descriptive details afterward.

## 8. Differences Across SQL Database Systems

How GROUP BY is validated depends on the DBMS and version. The table below summarizes key behaviors in typical queries.

| DBMS | Non-aggregated column outside GROUP BY | Notes |
|---|---|---|
| **PostgreSQL** | Generally rejected, except in recognized functional-dependency cases | PostgreSQL can infer functional dependency when the table's primary key appears in GROUP BY |
| **MySQL 5.7+/8.x** | Generally rejected when **ONLY_FULL_GROUP_BY** is enabled, unless functional dependency or conditional uniqueness is proven | If strict mode is disabled, MySQL may pick an unguaranteed value from the group |
| **SQL Server** | Generally requires non-aggregated columns to be in GROUP BY or derived from grouped columns | Do not assume SQL Server lets you omit customer name just because you grouped by primary key |
| **Oracle Database** | Common releases such as 19c strictly check ungrouped expressions | GROUP BY syntax and alias support vary across versions; verify against your version |
| **SQLite** | Allows **bare columns** in many GROUP BY queries | Ungrouped column values may come from an arbitrary row; special rules apply with MIN/MAX |

A **bare column** is a column placed directly in the SELECT list of an aggregate query without being grouped or wrapped in an aggregate function.

### 8.1. PostgreSQL and Primary Key Constraints

Suppose **khach_hang.ma_khach_hang** is genuinely declared as **PRIMARY KEY**. PostgreSQL can accept:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(*) AS so_dong
FROM khach_hang k
GROUP BY k.ma_khach_hang;
~~~

Because **ma_khach_hang** uniquely determines **ten_khach_hang**.

However, if the data comes from a **CTE**, derived table, or another transformation, the SQL analyzer may not retain enough metadata to infer the same functional dependency:

~~~sql
WITH k AS (
    SELECT ma_khach_hang, ten_khach_hang
    FROM khach_hang
)
SELECT
    ma_khach_hang,
    ten_khach_hang,
    COUNT(*) AS so_dong
FROM k
GROUP BY ma_khach_hang;
~~~

Do not assume this query will be accepted just because the CTE originates from a table with a primary key. A safer approach is to add **ten_khach_hang** to GROUP BY or rewrite the query.

### 8.2. MySQL with ONLY_FULL_GROUP_BY

MySQL has the **ONLY_FULL_GROUP_BY** SQL mode to check whether non-aggregated expressions appear in GROUP BY or can be proven functionally dependent/conditionally unique.

With this mode enabled, the query:

~~~sql
SELECT ma_khach_hang, ma_don_hang, COUNT(*)
FROM don_hang
GROUP BY ma_khach_hang;
~~~

is rejected because **ma_don_hang** is not determined by the customer ID.

If **ONLY_FULL_GROUP_BY** is turned off, MySQL may execute the query and pick an unguaranteed order ID. That is **not** an "automatically pick the first order" feature.

MySQL provides **ANY_VALUE(expr)** to declare that the author accepts an arbitrary value from the group or to satisfy determinism checks in a specific case:

~~~sql
SELECT
    ma_khach_hang,
    ANY_VALUE(ma_don_hang) AS mot_ma_don,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

**ANY_VALUE makes no guarantee to pick the smallest, largest, first, or latest row.** Use it only when the specific value truly does not matter, and remember it is a dialect-specific function, not a universal cross-engine SQL solution.

Some MySQL queries also permit ungrouped expressions if a WHERE condition guarantees uniqueness, though this rule has limits. Never rely on an exception simply because a query happens to pass on a small dataset.

### 8.3. SQL Server and Oracle

In SQL Server, you should write:

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY
    k.ma_khach_hang,
    k.ten_khach_hang;
~~~

Having **k.ma_khach_hang** as a primary key does not automatically allow omitting **k.ten_khach_hang** the way PostgreSQL or MySQL may support.

Common versions of Oracle Database likewise require non-aggregated SELECT expressions to match GROUP BY; the typical error is **not a GROUP BY expression**. Fix the query semantically rather than looking for ways to bypass the check.

### 8.4. SQLite and Bare Columns

SQLite allows selecting columns outside GROUP BY in many aggregate queries. For example:

~~~sql
SELECT
    ma_khach_hang,
    ma_don_hang,
    MAX(tong_tien) AS tien_cao_nhat
FROM don_hang
GROUP BY ma_khach_hang;
~~~

SQLite has special handling for **a single built-in MIN() or MAX()**: bare columns may be taken from a row containing the corresponding extremum, yet **if multiple rows tie for that extremum, which row gets picked is still unspecified**, and additional restrictions and exceptions apply. With multiple MIN/MAX calls or other aggregates, you cannot assume all bare columns come from a single intended business row.

This is SQLite-specific dialect behavior; do not carry the query over to PostgreSQL/SQL Server/Oracle expecting the same behavior. If you need "the order with the highest total and that exact order's ID," use a window function or an explicit row-selection query with tie-breaking rules.

## 9. Column Selection Rules Differ from Naming Aliases

Column alias in SELECT:

~~~sql
SELECT
    ma_khach_hang,
    SUM(tong_tien) AS tong_chi
FROM don_hang
GROUP BY ma_khach_hang;
~~~

**tong_chi** is the output name of SUM, not a pre-existing table column before GROUP BY.

Example:

~~~sql
-- DBMS-dependent; do not treat as portable.
SELECT
    LOWER(trang_thai) AS trang_thai_thuong,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY trang_thai_thuong;
~~~

Some DBMSs allow referencing a SELECT alias in GROUP BY; others do not. A less engine-dependent style:

~~~sql
SELECT
    LOWER(trang_thai) AS trang_thai_thuong,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY LOWER(trang_thai);
~~~

If the expression is long, place it in a subquery or CTE:

~~~sql
WITH don_da_chuan_hoa AS (
    SELECT
        ma_don_hang,
        LOWER(trang_thai) AS trang_thai_thuong
    FROM don_hang
)
SELECT
    trang_thai_thuong,
    COUNT(*) AS so_don
FROM don_da_chuan_hoa
GROUP BY trang_thai_thuong;
~~~

In the outer SELECT, **trang_thai_thuong** is already a column of the CTE source, making GROUP BY by that column clean and explicit.

### 9.1. GROUP BY by Column Ordinal Position

Some DBMSs allow:

~~~sql
SELECT trang_thai, COUNT(*)
FROM don_hang
GROUP BY 1;
~~~

Here **1** refers to the first SELECT expression, though not all DBMSs support this. Moreover, inserting another expression before **trang_thai** silently changes the meaning of GROUP BY.

When writing queries for learning, long-term maintenance, or cross-engine portability, prefer **explicit column names and expressions** over positional numbers.

## 10. GROUP BY Expressions: What Must Be Selected?

### 10.1. Grouping by a Simple Expression

Suppose you need to group orders by lowercase status:

~~~sql
SELECT
    LOWER(trang_thai) AS trang_thai_chuan,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY LOWER(trang_thai);
~~~

A group is defined by **LOWER(trang_thai)**, not necessarily by the raw **trang_thai** value.

Avoid writing:

~~~sql
-- Not portable and potentially non-deterministic:
SELECT
    trang_thai,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY LOWER(trang_thai);
~~~

If the table contains **'PAID'**, **'Paid'**, and **'paid'**, they land in the same group after LOWER, yet the raw **trang_thai** has multiple different representations. There is no universal DBMS rule to choose one spelling as representative.

### 10.2. Grouping by Value Buckets

Requirement: "Split orders into two total tiers: below 200000 and 200000 or more."

~~~sql
SELECT
    CASE
        WHEN tong_tien < 200000 THEN 'DUOI_200K'
        ELSE 'TU_200K_HOAC_THIEU'
    END AS nhom_tien,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY
    CASE
        WHEN tong_tien < 200000 THEN 'DUOI_200K'
        ELSE 'TU_200K_HOAC_THIEU'
    END;
~~~

This query follows the CASE expression grouping rule, yet **the ELSE label merges two distinct states**: amount >= 200000 and NULL amount. If the business requires three clear categories:

~~~sql
SELECT
    CASE
        WHEN tong_tien IS NULL THEN 'CHUA_BIET'
        WHEN tong_tien < 200000 THEN 'DUOI_200K'
        ELSE 'TU_200K'
    END AS nhom_tien,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY
    CASE
        WHEN tong_tien IS NULL THEN 'CHUA_BIET'
        WHEN tong_tien < 200000 THEN 'DUOI_200K'
        ELSE 'TU_200K'
    END;
~~~

You can use a CTE to avoid repeating the CASE expression:

~~~sql
WITH phan_loai AS (
    SELECT
        ma_don_hang,
        CASE
            WHEN tong_tien IS NULL THEN 'CHUA_BIET'
            WHEN tong_tien < 200000 THEN 'DUOI_200K'
            ELSE 'TU_200K'
        END AS nhom_tien
    FROM don_hang
)
SELECT
    nhom_tien,
    COUNT(*) AS so_don
FROM phan_loai
GROUP BY nhom_tien
ORDER BY nhom_tien;
~~~

### 10.3. When Grouping by an Expression, You Cannot Freely Select the Raw Column

With a table of values x:

~~~sql
SELECT
    x,
    COUNT(*) AS so_dong
FROM du_lieu
GROUP BY x / 10;
~~~

If x = 10, 11, 12 fall into the same group under the DBMS's integer division, SELECT x is ambiguous. Even if division/return types differ, grouping by an **expression of x** does not guarantee a single unique value of x.

Writing the intended query means selecting **the grouping key expression**:

~~~sql
SELECT
    x / 10 AS nhom,
    COUNT(*) AS so_dong
FROM du_lieu
GROUP BY x / 10;
~~~

Note that **/** on integers has different semantics across DBMSs and data types. If you want exact buckets of size ten, explicitly define the bucket formula, numeric type, and rounding/flooring behavior rather than relying on default division behavior.

## 11. WHERE, GROUP BY, HAVING, SELECT, and ORDER BY

Typical clause order:

~~~sql
SELECT
    khoa_nhom,
    HAM_TONG_HOP(cot) AS chi_so
FROM bang
WHERE dieu_kien_hang
GROUP BY khoa_nhom
HAVING dieu_kien_nhom
ORDER BY chi_so DESC;
~~~

Simple logical processing model:

~~~text
1. FROM / JOIN : builds the source row set
2. WHERE       : filters individual source rows
3. GROUP BY    : partitions remaining rows into groups
4. HAVING      : filters individual groups
5. SELECT      : produces group output columns
6. ORDER BY    : sorts the output rows
~~~

This is a **logical model for understanding semantics**, not a promise that the DBMS executes physical operators in this exact sequence. The optimizer may use indexes, push predicates down, or choose parallel plans.

### 11.1. WHERE Filters Rows Before Grouping

Requirement: "Count **PAID** orders per customer."

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don_paid
FROM don_hang
WHERE trang_thai = 'PAID'
GROUP BY ma_khach_hang
ORDER BY ma_khach_hang;
~~~

On the sample dataset, customer 1 has **2** PAID orders, customer 2 has **2** PAID orders, and customer 3 has **1** PAID order. The CANCELLED row with NULL customer ID is filtered out by WHERE.

### 11.2. HAVING Filters Groups After Aggregation

Requirement: "Include only customers with **at least two PAID orders**."

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don_paid
FROM don_hang
WHERE trang_thai = 'PAID'
GROUP BY ma_khach_hang
HAVING COUNT(*) >= 2
ORDER BY ma_khach_hang;
~~~

Result:

| ma_khach_hang | so_don_paid |
|---:|---:|
| 1 | 2 |
| 2 | 2 |

You cannot place **COUNT(*) >= 2** directly in WHERE of the same query block because logically WHERE runs before group formation.

### 11.3. HAVING Also Follows Column Selection Rules

~~~sql
-- Typically invalid: ngay_dat is not uniquely defined for the whole group.
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang
HAVING ngay_dat >= DATE '2026-02-01';
~~~

Aside from differences in **DATE** literal syntax across DBMSs, using **ngay_dat** in HAVING is the core problem: each customer group can have multiple dates. The condition "group's date >= ..." is undefined.

If the intent is to **count only orders from 2026-02-01 onward**, put the condition in WHERE:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
WHERE ngay_dat >= ?
GROUP BY ma_khach_hang;
~~~

If the intent is to **select only customers whose latest order date is from that date onward**, use MAX:

~~~sql
SELECT
    ma_khach_hang,
    MAX(ngay_dat) AS ngay_gan_nhat
FROM don_hang
GROUP BY ma_khach_hang
HAVING MAX(ngay_dat) >= ?;
~~~

The two queries answer **two different business questions**.

### 11.4. ORDER BY Can Reference Output Aliases

~~~sql
SELECT
    ma_khach_hang,
    SUM(tong_tien) AS tong_chi
FROM don_hang
GROUP BY ma_khach_hang
ORDER BY tong_chi DESC, ma_khach_hang;
~~~

Many DBMSs allow using the alias **tong_chi** in ORDER BY. However, ORDER BY **does not make an ungrouped column valid**, nor does it pick the "first row" of each group.

The following pattern should still be avoided:

~~~sql
-- Semantically wrong even with ORDER BY.
SELECT ma_khach_hang, ma_don_hang, COUNT(*)
FROM don_hang
GROUP BY ma_khach_hang
ORDER BY ma_don_hang DESC;
~~~

Even if a DBMS allows it to run, ORDER BY only sorts the **post-grouping result rows** by whichever value was already chosen; it does not guarantee ma_don_hang comes from the largest order in each group.

## 12. NULL in Grouping Keys and Aggregates

### 12.1. GROUP BY Collects NULL Keys into One Group

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

Rows with NULL ma_khach_hang belong to **a single NULL group**. This can be surprising because standard comparisons **NULL = NULL** yield UNKNOWN, whereas GROUP BY applies its own grouping rule, treating NULL values as belonging to the same group.

If the dataset has multiple orders with unidentified customers, all of them fall into the same NULL ma_khach_hang group; that does not mean they actually belong to the same person.

If you do not want the "unidentified customer" group to appear:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
WHERE ma_khach_hang IS NOT NULL
GROUP BY ma_khach_hang;
~~~

If you need a readable label, you can apply CASE or COALESCE in an outer query block to avoid data-type confusion:

~~~sql
WITH thong_ke AS (
    SELECT ma_khach_hang, COUNT(*) AS so_don
    FROM don_hang
    GROUP BY ma_khach_hang
)
SELECT
    CASE
        WHEN ma_khach_hang IS NULL THEN 'CHUA_XAC_DINH'
        ELSE 'DA_CO_MA'
    END AS tinh_trang_ma,
    ma_khach_hang,
    so_don
FROM thong_ke;
~~~

### 12.2. COUNT(*) vs. COUNT(column)

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_dong,
    COUNT(tong_tien) AS so_dong_co_tien,
    SUM(tong_tien) AS tong_chi
FROM don_hang
GROUP BY ma_khach_hang;
~~~

- **COUNT(*)** counts rows in the group.
- **COUNT(tong_tien)** counts only rows where tong_tien is not NULL.
- **SUM(tong_tien)** ignores NULL values.
- If every tong_tien value in a group is NULL, SUM typically returns NULL, not 0.

Include test cases with NULL tong_tien if your requirements distinguish "no monetary value" from "total equals 0."

### 12.3. COALESCE in GROUP BY Can Merge Groups Unintentionally

Suppose **ma_khach_hang** is numeric and the author writes:

~~~sql
SELECT
    COALESCE(ma_khach_hang, 0) AS ma_hien_thi,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY COALESCE(ma_khach_hang, 0);
~~~

If **0** is also a valid customer ID, the group with ID 0 and the NULL group **get merged into one**. Therefore, never pick a sentinel replacement value without verifying it cannot occur in the data or actually intending to merge them.

## 13. Conditional Aggregation: Selecting Columns Without Adding Grouping Keys

Sometimes a report needs **one row per customer** with multiple per-status metrics. Do not add **trang_thai** to GROUP BY just to count each status, because that splits each customer into multiple rows.

Use **conditional aggregation**:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don,
    SUM(
        CASE
            WHEN trang_thai = 'PAID' THEN 1
            ELSE 0
        END
    ) AS so_don_paid,
    SUM(
        CASE
            WHEN trang_thai = 'PENDING' THEN 1
            ELSE 0
        END
    ) AS so_don_pending,
    SUM(
        CASE
            WHEN trang_thai = 'PAID' THEN tong_tien
            ELSE 0
        END
    ) AS tien_paid
FROM don_hang
WHERE ma_khach_hang IS NOT NULL
GROUP BY ma_khach_hang
ORDER BY ma_khach_hang;
~~~

Result:

| ma_khach_hang | so_don | so_don_paid | so_don_pending | tien_paid |
|---:|---:|---:|---:|---:|
| 1 | 2 | 2 | 0 | 350000 |
| 2 | 3 | 2 | 1 | 550000 |
| 3 | 1 | 1 | 0 | 120000 |

Here, **trang_thai** is not a detail output column; it is used inside CASE to determine the value fed to the aggregate. Each SUM expression still returns one value per customer group.

### 13.1. COUNT(CASE WHEN ... THEN ... END)

An alternative:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(
        CASE
            WHEN trang_thai = 'PAID' THEN 1
        END
    ) AS so_don_paid
FROM don_hang
GROUP BY ma_khach_hang;
~~~

When the condition is false, a CASE without ELSE returns NULL; COUNT(expr) does not count NULL. Thus, COUNT(CASE WHEN ... THEN 1 END) counts matching rows in standard usage.

Distinguish this from:

~~~sql
COUNT(
    CASE WHEN trang_thai = 'PAID' THEN 1 ELSE 0 END
)
~~~

With ELSE 0, **every row yields a non-NULL value**, so COUNT counts all rows, not just PAID.

### 13.2. FILTER in DBMSs That Support It

Some engines, such as PostgreSQL, support the syntax:

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) FILTER (WHERE trang_thai = 'PAID') AS so_don_paid
FROM don_hang
GROUP BY ma_khach_hang;
~~~

This is very clean, though you should not assume all DBMSs support it. **SUM(CASE...)** and **COUNT(CASE...)** are usually more portable choices.

## 14. JOIN and Row Multiplication Before GROUP BY

One of the most dangerous aggregation bugs occurs when **a JOIN increases the input row count** without the author realizing it.

Suppose we have:

**don_hang**

| ma_don_hang | ma_khach_hang | tong_tien |
|---:|---:|---:|
| 201 | 1 | 100000 |
| 202 | 1 | 200000 |

**chi_tiet_don_hang**

| ma_don_hang | ma_san_pham | so_luong |
|---:|---:|---:|
| 201 | 10 | 1 |
| 201 | 11 | 2 |
| 202 | 12 | 1 |

One order can have **multiple detail lines**.

If you JOIN and then sum the order total:

~~~sql
-- Semantically wrong for order totals when an order has multiple detail lines.
SELECT
    d.ma_khach_hang,
    SUM(d.tong_tien) AS tong_chi
FROM don_hang d
JOIN chi_tiet_don_hang ct
    ON ct.ma_don_hang = d.ma_don_hang
GROUP BY d.ma_khach_hang;
~~~

After the JOIN, order 201 appears **twice**, so SUM adds:

~~~text
100000 + 100000 + 200000 = 400000
~~~

Whereas the true total of the **two original orders** is:

~~~text
100000 + 200000 = 300000
~~~

This issue is **not solved** by adding d.tong_tien to GROUP BY or arbitrarily using SUM(DISTINCT d.tong_tien). SUM(DISTINCT) would drop a valid value if two distinct orders happened to have the same total amount.

### 14.1. Choose the Right Source Grain for Aggregation

If the requirement only needs order totals from the orders table, do not JOIN the detail table:

~~~sql
SELECT
    ma_khach_hang,
    SUM(tong_tien) AS tong_chi
FROM don_hang
GROUP BY ma_khach_hang;
~~~

If you need to combine aggregated metrics from both tables, aggregate each source **at its proper grain** before joining the results:

~~~sql
WITH tong_theo_khach AS (
    SELECT
        ma_khach_hang,
        COUNT(*) AS so_don,
        SUM(tong_tien) AS tong_chi
    FROM don_hang
    GROUP BY ma_khach_hang
),
so_luong_theo_khach AS (
    SELECT
        d.ma_khach_hang,
        SUM(ct.so_luong) AS tong_so_luong
    FROM don_hang d
    JOIN chi_tiet_don_hang ct
        ON ct.ma_don_hang = d.ma_don_hang
    GROUP BY d.ma_khach_hang
)
SELECT
    t.ma_khach_hang,
    t.so_don,
    t.tong_chi,
    COALESCE(s.tong_so_luong, 0) AS tong_so_luong
FROM tong_theo_khach t
LEFT JOIN so_luong_theo_khach s
    ON s.ma_khach_hang = t.ma_khach_hang;
~~~

With our example of two orders for customer 1, the expected result is **so_don = 2**, **tong_chi = 300000**, **tong_so_luong = 4**.

**Note on NULL in JOIN keys:** the example above assumes customer IDs are known. If both sides have NULL customer IDs, **s.ma_khach_hang = t.ma_khach_hang** will not match two NULLs as equal. When you need to match NULL groups as well, state the business rule and use an appropriate join predicate.

### 14.2. COUNT(DISTINCT) Helps but Does Not Fix Every JOIN Error

In the joined example, if you only need **the count of distinct orders**:

~~~sql
SELECT
    d.ma_khach_hang,
    COUNT(DISTINCT d.ma_don_hang) AS so_don
FROM don_hang d
JOIN chi_tiet_don_hang ct
    ON ct.ma_don_hang = d.ma_don_hang
GROUP BY d.ma_khach_hang;
~~~

COUNT(DISTINCT d.ma_don_hang) gives the count of distinct orders **that have at least one detail line**. That may fit if that exact intent is desired; however, orders without detail lines are dropped by the INNER JOIN, so the system-wide order count can still be understated.

**Rule:** before aggregating after a JOIN, check for row multiplication and verify whether relationships are one-to-one, one-to-many, or many-to-many.

## 15. Selecting Columns from Another Table When Grouping by Customer Key

Suppose we also have the table:

~~~text
khach_hang(
    ma_khach_hang PRIMARY KEY,
    ten_khach_hang,
    thanh_pho
)
~~~

Requirement: "One row per customer, showing name, city, order count, and total amount."

Two approaches:

### 15.1. GROUP BY All Non-Aggregated Display Columns

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    k.thanh_pho,
    COUNT(d.ma_don_hang) AS so_don,
    COALESCE(SUM(d.tong_tien), 0) AS tong_chi
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY
    k.ma_khach_hang,
    k.ten_khach_hang,
    k.thanh_pho
ORDER BY k.ma_khach_hang;
~~~

This style is broadly portable across DBMSs and explicitly states all displayed columns at the customer level.

**Why COUNT(d.ma_don_hang) instead of COUNT(*)?**

With a LEFT JOIN, a customer without orders still produces **a result row padded with NULLs on the right**. COUNT(*) would return 1, not 0. Since ma_don_hang is a non-NULL primary key on the orders table, COUNT(d.ma_don_hang) counts only actual matched order rows.

### 15.2. Aggregate the Orders Table First, Then JOIN Customers

~~~sql
WITH thong_ke_don AS (
    SELECT
        ma_khach_hang,
        COUNT(*) AS so_don,
        SUM(tong_tien) AS tong_chi
    FROM don_hang
    GROUP BY ma_khach_hang
)
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    k.thanh_pho,
    COALESCE(t.so_don, 0) AS so_don,
    COALESCE(t.tong_chi, 0) AS tong_chi
FROM khach_hang k
LEFT JOIN thong_ke_don t
    ON t.ma_khach_hang = k.ma_khach_hang
ORDER BY k.ma_khach_hang;
~~~

In the **outer** query block, there is no GROUP BY. The name and city columns are plain columns from khach_hang, while so_don/tong_chi have already been computed in the CTE.

This approach improves **grain clarity** when the customer table has many descriptive columns. Still, if real data has key anomalies or multiple joined tables, you must analyze relationships and NULLs. The optimizer may also choose a different execution plan; do not assume a CTE is always faster.

## 16. When You Need "One Representative Row per Group," GROUP BY Is Not Enough

A very common requirement is:

> "For each customer, retrieve the **latest order** and display the **order ID, order date, and total amount of that exact order**."

Many people try:

~~~sql
-- Incorrect: MAX(ngay_dat) does not identify the accompanying ma_don_hang.
SELECT
    ma_khach_hang,
    ma_don_hang,
    MAX(ngay_dat) AS ngay_moi_nhat,
    tong_tien
FROM don_hang
GROUP BY ma_khach_hang;
~~~

Under strict rules, ma_don_hang and tong_tien are invalid because they are neither grouped nor aggregated. In DBMSs that permit them, they might not come from the same row as MAX(ngay_dat).

### 16.1. Pitfall: Independent MAX per Column Can "Mix" Two Rows

~~~sql
SELECT
    ma_khach_hang,
    MAX(ma_don_hang) AS ma_don_lon_nhat,
    MAX(ngay_dat) AS ngay_moi_nhat,
    MAX(tong_tien) AS tien_cao_nhat
FROM don_hang
GROUP BY ma_khach_hang;
~~~

This query is syntactically valid, yet each MAX is evaluated **independently**. The largest order ID, latest date, and highest amount can come from **three different orders**. One aggregated row does not mean all its values came from a single detail row.

For customer 2 in our sample table:

- **Largest ma_don_hang = 106**.
- **Latest ngay_dat = 2026-02-10** (order 106).
- **Highest tong_tien = 300000** (order 104).

Displaying these three values as "latest order with amount 300000" is wrong: order 106 has an amount of **250000**.

### 16.2. Using ROW_NUMBER to Pick Exactly One Row

A standard pattern on DBMSs supporting window functions:

~~~sql
WITH don_xep_hang AS (
    SELECT
        d.ma_don_hang,
        d.ma_khach_hang,
        d.ngay_dat,
        d.tong_tien,
        ROW_NUMBER() OVER (
            PARTITION BY d.ma_khach_hang
            ORDER BY d.ngay_dat DESC, d.ma_don_hang DESC
        ) AS stt
    FROM don_hang d
)
SELECT
    ma_khach_hang,
    ma_don_hang,
    ngay_dat,
    tong_tien
FROM don_xep_hang
WHERE stt = 1
ORDER BY ma_khach_hang;
~~~

Explanation:

- **PARTITION BY ma_khach_hang** partitions rows by customer; it does not collapse them into one row at this step.
- **ORDER BY ngay_dat DESC** puts the latest date first.
- **ma_don_hang DESC** acts as a tie-breaker when multiple orders share the same date, assuming order IDs are unique.
- **ROW_NUMBER()** numbers each row within its partition.
- The outer query filters **stt = 1**, returning exactly one row per customer.

For customer 2, the selected row is **order 106, date 2026-02-10, total 250000**.

**Note on NULL:** default NULL ordering in ORDER BY differs across DBMSs. If ngay_dat is nullable and business rules require non-NULL dates first, specify an explicit sort clause or handle NULLs upfront.

### 16.3. Handling Ties

If two orders share the same **ngay_dat** and the user asks for **all orders tied on the latest date**, ROW_NUMBER with a tie-breaker returns only one row. You can use **RANK()** or **DENSE_RANK()** by date to return all rank-1 rows:

~~~sql
WITH don_xep_hang AS (
    SELECT
        d.ma_don_hang,
        d.ma_khach_hang,
        d.ngay_dat,
        d.tong_tien,
        DENSE_RANK() OVER (
            PARTITION BY d.ma_khach_hang
            ORDER BY d.ngay_dat DESC
        ) AS hang_ngay
    FROM don_hang d
)
SELECT
    ma_khach_hang,
    ma_don_hang,
    ngay_dat,
    tong_tien
FROM don_xep_hang
WHERE hang_ngay = 1;
~~~

You still need to account for how your DBMS sorts NULLs; if a group has only NULL dates, an explicit policy is required. If the business wants a single order, use ROW_NUMBER with a **deterministic tie-breaker**.

### 16.4. Joining Back to MAX Works, but Ties Must Be Handled

~~~sql
WITH ngay_gan_nhat AS (
    SELECT
        ma_khach_hang,
        MAX(ngay_dat) AS ngay_moi_nhat
    FROM don_hang
    WHERE ma_khach_hang IS NOT NULL
    GROUP BY ma_khach_hang
)
SELECT
    d.ma_khach_hang,
    d.ma_don_hang,
    d.ngay_dat,
    d.tong_tien
FROM don_hang d
JOIN ngay_gan_nhat g
    ON g.ma_khach_hang = d.ma_khach_hang
   AND g.ngay_moi_nhat = d.ngay_dat;
~~~

This returns all orders matching each customer's maximum date; if two orders fall on the latest date, the result contains **two rows for that customer**. That is fine if the requirement is "all tied latest orders," but does not satisfy "exactly one order per customer."

## 17. Window Functions Do Not Directly Replace GROUP BY

Window functions can compute per-group metrics **while preserving detail rows**:

~~~sql
SELECT
    d.ma_don_hang,
    d.ma_khach_hang,
    d.tong_tien,
    COUNT(*) OVER (
        PARTITION BY d.ma_khach_hang
    ) AS so_don_cua_khach,
    SUM(d.tong_tien) OVER (
        PARTITION BY d.ma_khach_hang
    ) AS tong_chi_cua_khach
FROM don_hang d
ORDER BY d.ma_khach_hang, d.ma_don_hang;
~~~

Customer 1 appears on **two rows** (orders 101, 102), and each row displays **so_don_cua_khach = 2**, **tong_chi_cua_khach = 350000**.

Comparison:

| Tool | Output row count | Best suited for |
|---|---|---|
| **GROUP BY** | Typically one row per group | Summary reports |
| **COUNT/SUM OVER(PARTITION BY ...)** | Keeps all detail rows | Detail rows alongside group metrics |
| **ROW_NUMBER OVER(...) + outer filter** | Picks specific row(s) per group | Latest order, representative row |
| **JOIN summary to detail table** | Follows post-JOIN detail grain | Attaching precomputed summary metrics to detail rows |

Do not place a window function directly inside WHERE at the same level assuming it filters like a regular predicate. Most DBMSs require placing window calculations in a CTE/derived table and filtering in the outer query block; a few engines support a dedicated **QUALIFY** clause.

## 18. GROUP BY Without Selecting the Grouping Key

Sometimes the question is merely: "How many distinct statuses exist?" or "What are the row counts per group?" You may not always need to display every grouping column, though you must understand the consequences.

Example:

~~~sql
SELECT COUNT(*) AS so_don
FROM don_hang
GROUP BY trang_thai;
~~~

This returns **one row per status** without displaying the status names. On the sample table, you see numbers like 5, 1, 1 without knowing which count belongs to which group; furthermore, row order is not guaranteed without ORDER BY.

If you need the **total number of statuses**, that is a different query:

~~~sql
SELECT COUNT(DISTINCT trang_thai) AS so_trang_thai
FROM don_hang;
~~~

With PAID, PENDING, and CANCELLED in our sample table, the result is **3**. COUNT(DISTINCT column) generally ignores NULL values of that column.

**COUNT(DISTINCT trang_thai)** does not have the same semantics as **COUNT(*) GROUP BY trang_thai**. The first returns a single scalar number; the second returns one row per group.

## 19. Aggregates Without GROUP BY

A query containing only aggregate functions and no GROUP BY aggregates **the entire input set** into one result:

~~~sql
SELECT
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien
FROM don_hang;
~~~

The result is **one row**, e.g., so_don = 7 on the lesson dataset.

However:

~~~sql
-- Typically invalid: trang_thai is not uniquely determined.
SELECT
    trang_thai,
    COUNT(*) AS so_don
FROM don_hang;
~~~

Because COUNT(*) collapses all rows into one result while trang_thai has multiple values. To get one row per status, you must add **GROUP BY trang_thai**.

### 19.1. Empty Input Sets

If zero rows satisfy WHERE:

~~~sql
SELECT COUNT(*) AS so_don
FROM don_hang
WHERE trang_thai = 'KHONG_TON_TAI';
~~~

A query without GROUP BY still returns **one row** with **COUNT(*) = 0**.

By contrast:

~~~sql
SELECT
    trang_thai,
    COUNT(*) AS so_don
FROM don_hang
WHERE trang_thai = 'KHONG_TON_TAI'
GROUP BY trang_thai;
~~~

creates no groups, so it returns **0 rows**.

This distinction is important to remember when an application expects "one row with zero" while a GROUP BY query returns an empty result set.

### 19.2. Aggregating Empty Sets and NULL

Typically:

~~~sql
SELECT
    COUNT(*) AS so_don,
    SUM(tong_tien) AS tong_tien
FROM don_hang
WHERE trang_thai = 'KHONG_TON_TAI';
~~~

yields **COUNT(*) = 0**, while **SUM(tong_tien) = NULL**. If the UI should display 0, you can use **COALESCE(SUM(tong_tien), 0)**, provided that aligns with business display rules.

## 20. DISTINCT Does Not Replace GROUP BY Rules

**DISTINCT** removes duplicate rows in the SELECT output, whereas **GROUP BY** creates groups for aggregation.

Example:

~~~sql
SELECT DISTINCT ma_khach_hang
FROM don_hang;
~~~

Returns the list of distinct customer IDs (including one NULL if present), without counting orders.

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

Returns the order count per customer ID.

Adding DISTINCT to a GROUP BY query that already has an undetermined column:

~~~sql
-- DISTINCT does not resolve an ambiguous ma_don_hang.
SELECT DISTINCT
    ma_khach_hang,
    ma_don_hang,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

still leaves no rule for picking which order ID from each group. DISTINCT runs only after SELECT expressions have been determined, so it cannot fix value selection inside a group.

### 20.1. PostgreSQL DISTINCT ON Is Engine-Specific

PostgreSQL supports **DISTINCT ON (...)** to select one row per key value according to ORDER BY:

~~~sql
SELECT DISTINCT ON (ma_khach_hang)
    ma_khach_hang,
    ma_don_hang,
    ngay_dat,
    tong_tien
FROM don_hang
ORDER BY ma_khach_hang, ngay_dat DESC, ma_don_hang DESC;
~~~

This is a PostgreSQL-specific feature and requires a matching ORDER BY to produce a deterministic representative row. Do not confuse **DISTINCT ON** with standard **DISTINCT** or GROUP BY; for cross-DBMS SQL, use ROW_NUMBER where supported.

## 21. Multi-Level Grouping: ROLLUP, CUBE, and GROUPING SETS

Beyond standard GROUP BY, SQL offers tools for generating **subtotal** and **grand total** groups:

~~~sql
SELECT
    ma_khach_hang,
    trang_thai,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY ROLLUP (ma_khach_hang, trang_thai);
~~~

Syntax and support levels vary across DBMSs and versions. In systems supporting ROLLUP, the result can contain:

- Detail groups by **(ma_khach_hang, trang_thai)**.
- Subtotal groups by **ma_khach_hang**.
- A grand total group.

Subtotal rows typically use NULL in certain key columns to denote the rollup level, **yet this NULL can be a ROLLUP-generated NULL**, not an actual NULL from the input data.

### 21.1. Distinguishing Real NULLs from Subtotal NULLs

When using ROLLUP or GROUPING SETS, many DBMSs provide a **GROUPING(column)** function or equivalent to tell whether a column was rolled up into a subtotal or held a real NULL.

Example using standard syntax where supported:

~~~sql
SELECT
    ma_khach_hang,
    GROUPING(ma_khach_hang) AS la_nhom_tong,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY ROLLUP (ma_khach_hang);
~~~

In practice, **la_nhom_tong** distinguishes the grand total row from a group whose ma_khach_hang was genuinely NULL. Always verify alias handling, group ordering, and GROUPING behavior on your target DBMS.

**Connection to this lesson:** even when extended GROUP BY produces multiple aggregation levels, every SELECT column must remain well-defined at each level. You still cannot arbitrarily select a detail column and treat it as belonging to a summary group.

## 22. Impact of Bad Data and Constraints on Column Selection Rules

### 22.1. Duplicate Customer Names Do Not Mean the Same Customer

Suppose:

| ma_khach_hang | ten_khach_hang |
|---:|---|
| 1 | An |
| 2 | An |
| 3 | Bình |

If you group by **ten_khach_hang**:

~~~sql
SELECT
    ten_khach_hang,
    COUNT(*) AS so_khach
FROM khach_hang
GROUP BY ten_khach_hang;
~~~

both customers named An are merged together. If the goal is to count **people sharing the same name**, this is right; if the goal is a report with **one row per customer**, grouping by name is wrong. You must group by the proper identifier key.

### 22.2. A Column That "Happens to Be Equal" Is Not a Functional Dependency

Suppose in today's data, all orders for a customer share the status PAID. The query:

~~~sql
SELECT
    ma_khach_hang,
    trang_thai,
    COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang;
~~~

is still unsafe even if every current group happens to hold only one trang_thai. Adding a single new PENDING order breaks that assumption.

**Durable functional dependencies** must come from defined data rules, keys, and constraints—never from a momentary snapshot of the data.

### 22.3. Status Changing Over Time

If a table stores status history (multiple status records over time per order), grouping by ma_don_hang and selecting an unaggregated trang_thai is also ambiguous. To get the latest status, you must identify **the latest history row** first; you cannot just pick MAX(ngay_cap_nhat) and arbitrarily read trang_thai.

Design example:

~~~sql
WITH trang_thai_xep_hang AS (
    SELECT
        ma_don_hang,
        trang_thai,
        ngay_cap_nhat,
        ROW_NUMBER() OVER (
            PARTITION BY ma_don_hang
            ORDER BY ngay_cap_nhat DESC, ma_lich_su DESC
        ) AS stt
    FROM lich_su_trang_thai
)
SELECT
    ma_don_hang,
    trang_thai
FROM trang_thai_xep_hang
WHERE stt = 1;
~~~

This assumes **lich_su_trang_thai** has a unique key **ma_lich_su** to break ties when multiple rows share the exact same update timestamp. Without a tie-breaker rule, "latest" may not uniquely identify a single row.

## 23. Common Mistakes and How to Fix Them

| Mistake or misconception | Consequence | How to handle it |
|---|---|---|
| Selecting an ungrouped, unaggregated detail column | SQL error or non-deterministic value | Clarify intent: add to grouping key, aggregate, or pick a row |
| Mechanically adding every SELECT column to GROUP BY | Splits one row/customer into multiple rows/customer | Confirm target grain before editing |
| Using MIN/MAX just to "clear the error" | Produces business-meaningless extrema | Use only when you genuinely want min/max values |
| Using MAX(ngay_dat), MAX(tong_tien) as if from one order | Extrema can come from different rows | Use ROW_NUMBER or join back on a chosen key |
| Using ORDER BY to pick the first row in a group | Final ORDER BY does not govern bare columns | Select the target row explicitly before sorting |
| Using DISTINCT to fix GROUP BY | DISTINCT does not resolve ambiguous columns | Fix the grain or aggregation logic |
| Relying on MySQL with ONLY_FULL_GROUP_BY disabled | Picks values from arbitrary rows | Enable strict checks and fix the query |
| Treating SQLite bare columns as standard SQL | Fails or behaves differently on other DBMSs | Write semantically deterministic SQL |
| Assuming one table's PK determines columns across all JOINs | One-to-many joins still yield multiple values | Analyze functional dependencies per table |
| Adding status to GROUP BY when wanting one row/customer | Each customer appears multiple times | Use SUM(CASE...) for per-status metrics |
| Using COUNT(*) with LEFT JOIN for customers without orders | Counts 1 for the NULL-padded row | Use COUNT(non-NULL key of right table) |
| Summing after a one-to-many JOIN | Parent table amounts get multiplied | Aggregate at the proper grain before joining |
| Using SUM(DISTINCT tong_tien) to remove JOIN duplicates | Drops genuine distinct orders with identical amounts | Fix via business keys, not DISTINCT on money values |
| Ignoring NULL in grouping keys | Rows missing keys collapse into one group | Apply IS NULL/IS NOT NULL and data policies |
| Grouping by name instead of customer ID | Merges different people with the same name | Group by identifier key |
| Assuming every DBMS supports GROUP BY on SELECT aliases | Syntax or resolution errors | Repeat the expression or use a CTE |
| Giving an alias the same name as a real column | GROUP BY/ORDER BY may resolve names differently | Use distinct, unambiguous aliases |
| Counting groups with COUNT(*) without GROUP BY | Counts rows, not groups | Use COUNT(DISTINCT ...) as required |
| Believing a GROUP BY query always returns 1 row on empty data | Queries with grouping keys return 0 rows | Distinguish ungrouped aggregates from keyed GROUP BY |

## 24. How to Analyze a GROUP BY Query Yourself

When encountering a query with multiple SELECT items, JOINs, and GROUP BY, follow this sequence:

### Step 1: State the Output Requirement in One Sentence

Example: "One row per customer, showing ID, name, PAID order count, and PAID total amount."

The phrase **"one row per customer"** locks in the result grain. Every SELECT column must have a single unique value or an appropriate aggregate at the customer level.

### Step 2: Identify the Grouping Key

This could be **k.ma_khach_hang**. If the query also displays **k.ten_khach_hang** and needs wide portability, put both ID and name in GROUP BY, or aggregate the orders table first and JOIN the name afterward.

### Step 3: Classify Every SELECT Expression

| Expression | Classification |
|---|---|
| k.ma_khach_hang | Grouping key |
| k.ten_khach_hang | Customer attribute; handle per GROUP BY rules |
| COUNT(d.ma_don_hang) | Aggregate function |
| SUM(d.tong_tien) | Aggregate function |
| d.ma_don_hang | Multi-valued detail column; cannot be selected arbitrarily |
| MAX(d.ngay_dat) | Date aggregate |
| 'PAID' | Constant |

### Step 4: Check the Row Stream After FROM/JOIN

- How many orders can match one customer?
- How many detail lines can match one order?
- Can LEFT JOIN emit right-side NULL rows?
- Should status filters go in ON or WHERE to preserve all customers?
- Are there duplicate rows from source data or one-to-many relationships?

### Step 5: Check Pre-Group and Post-Group Filters

- **WHERE** filters individual input rows, e.g., only PAID orders.
- **HAVING** filters groups, e.g., customers with two or more PAID orders.
- If a group filter evaluates a NULL SUM, the resulting UNKNOWN must align with business rules.

### Step 6: Validate Output Against Multi-Row Edge Cases

Do not test only a customer with one order. At minimum include:

- A customer with **0 orders**.
- A customer with **1 order**.
- A customer with **2 or more orders**.
- A customer with **mixed** order statuses.
- Two orders on the same date or with the same amount to expose ties.
- A row with a NULL aggregated column.
- Two customers sharing the same name but different IDs.
- An order with multiple detail lines to catch post-JOIN multiplication.

### Step 7: Check DBMS Portability

If the query relies on functional-dependency exceptions, GROUP BY aliases, ANY_VALUE, bare columns, DISTINCT ON, or extended grouping syntax, verify the **DBMS and version**. For cross-engine code, favor patterns with explicit semantics.

## 25. Practice Exercises

### Exercise 1 — Which Query Follows Column Selection Rules?

Consider the don_hang table from Section 2. Which query adheres to strict GROUP BY rules?

**A**

~~~sql
SELECT ma_khach_hang, COUNT(*)
FROM don_hang
GROUP BY ma_khach_hang;
~~~

**B**

~~~sql
SELECT ma_khach_hang, ma_don_hang, COUNT(*)
FROM don_hang
GROUP BY ma_khach_hang;
~~~

**C**

~~~sql
SELECT ma_khach_hang, MAX(ngay_dat), COUNT(*)
FROM don_hang
GROUP BY ma_khach_hang;
~~~

<details>
<summary>Suggested Answer</summary>

**A and C** are valid under standard rules. B leaves ma_don_hang ambiguous for customer groups with multiple orders. A DBMS might allow B under an extended mode, but you should not rely on it.

</details>

### Exercise 2 — Fix an Invalid Query

~~~sql
SELECT
    trang_thai,
    ma_don_hang,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY trang_thai;
~~~

The actual business requirement is **total amount by status**. Fix the query.

<details>
<summary>Suggested Answer</summary>

~~~sql
SELECT
    trang_thai,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY trang_thai;
~~~

Remove ma_don_hang because it is an individual order ID with no single value at the status level.

</details>

### Exercise 3 — Why Can Adding a Column to GROUP BY Be Wrong for Business Logic?

Someone fixes the query above as:

~~~sql
SELECT
    trang_thai,
    ma_don_hang,
    SUM(tong_tien) AS tong_tien
FROM don_hang
GROUP BY trang_thai, ma_don_hang;
~~~

This query runs, but does it still return "total amount by status" as originally requested?

<details>
<summary>Suggested Answer</summary>

**No.** Grouping by both status and order ID means each group effectively represents a single order (assuming unique IDs). It no longer aggregates all orders of the same status into one row.

</details>

### Exercise 4 — Output Granularity

Given:

~~~sql
SELECT ma_khach_hang, COUNT(*) AS so_don
FROM don_hang
GROUP BY ma_khach_hang, trang_thai;
~~~

How many rows can a customer with two order statuses produce?

<details>
<summary>Suggested Answer</summary>

Up to **two rows** or more depending on the number of distinct statuses. SELECT hides trang_thai, yet GROUP BY still forms groups per (ma_khach_hang, trang_thai) pair. Either display trang_thai or adjust GROUP BY to match the needed grain.

</details>

### Exercise 5 — First and Latest Order Dates

Write a query returning one row per customer ID with **first order date** and **latest order date**.

<details>
<summary>Suggested Answer</summary>

~~~sql
SELECT
    ma_khach_hang,
    MIN(ngay_dat) AS ngay_dau,
    MAX(ngay_dat) AS ngay_cuoi
FROM don_hang
GROUP BY ma_khach_hang;
~~~

</details>

### Exercise 6 — COUNT(*) and LEFT JOIN

The customers table includes someone with zero orders. Why can:

~~~sql
SELECT k.ma_khach_hang, COUNT(*) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang;
~~~

return **so_don = 1** for a customer with no orders? Rewrite the count properly.

<details>
<summary>Suggested Answer</summary>

LEFT JOIN preserves a customer without orders using a NULL-padded row on the right. COUNT(*) counts that row. Use:

~~~sql
SELECT k.ma_khach_hang, COUNT(d.ma_don_hang) AS so_don
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
GROUP BY k.ma_khach_hang;
~~~

Assuming ma_don_hang is a NOT NULL primary key, COUNT(d.ma_don_hang) returns 0 for customers with no matching orders.

</details>

### Exercise 7 — COUNT(*) vs. COUNT(column)

A group has 4 rows with tong_tien values **100**, **NULL**, **200**, **NULL**. Compute COUNT(*), COUNT(tong_tien), and SUM(tong_tien).

<details>
<summary>Suggested Answer</summary>

**COUNT(*) = 4**, **COUNT(tong_tien) = 2**, **SUM(tong_tien) = 300**.

</details>

### Exercise 8 — One Row per Customer, Multiple Status Metrics

Write a query returning one row per customer with total orders and PAID orders, without adding trang_thai to GROUP BY.

<details>
<summary>Suggested Answer</summary>

~~~sql
SELECT
    ma_khach_hang,
    COUNT(*) AS so_don,
    SUM(CASE WHEN trang_thai = 'PAID' THEN 1 ELSE 0 END)
        AS so_don_paid
FROM don_hang
GROUP BY ma_khach_hang;
~~~

COUNT(CASE WHEN trang_thai = 'PAID' THEN 1 END) is also a valid way to count PAID orders per group.

</details>

### Exercise 9 — Functional Dependency

Suppose khach_hang has ma_khach_hang as PRIMARY KEY. Is a query that only groups by k.ma_khach_hang while also selecting k.ten_khach_hang guaranteed to run on every DBMS?

<details>
<summary>Suggested Answer</summary>

**No.** Some DBMSs such as PostgreSQL and MySQL may accept it via functional-dependency inference, whereas SQL Server and common Oracle versions require non-aggregated columns to match GROUP BY. For portability, add k.ten_khach_hang to GROUP BY or aggregate first and join the name afterward.

</details>

### Exercise 10 — Columns from a Joined Table

Why does **ma_khach_hang** being PRIMARY KEY on customers not allow freely selecting **d.ma_don_hang** when grouping by k.ma_khach_hang?

<details>
<summary>Suggested Answer</summary>

One customer can have multiple orders, so a customer ID **does not uniquely determine** an order ID. The functional dependency **k.ma_khach_hang -> k.ten_khach_hang** does not imply **k.ma_khach_hang -> d.ma_don_hang** across a one-to-many relationship.

</details>

### Exercise 11 — MAX Does Not Mean a Single Row

For customer 2 in the sample table, find:

- MAX(ma_don_hang).
- MAX(ngay_dat).
- MAX(tong_tien).

Do these values belong to the same order?

<details>
<summary>Suggested Answer</summary>

- **MAX(ma_don_hang) = 106**.
- **MAX(ngay_dat) = 2026-02-10**.
- **MAX(tong_tien) = 300000**.

The date and ID belong to order **106**, while the highest amount belongs to order **104**. Therefore, the three MAX values cannot be interpreted as attributes of a single order.

</details>

### Exercise 12 — Find the Latest Order per Customer

Write a query retrieving the **ID, date, and amount of each customer's exact latest order**, assuming date and order ID define the order, using ROW_NUMBER.

<details>
<summary>Suggested Answer</summary>

~~~sql
WITH x AS (
    SELECT
        ma_khach_hang,
        ma_don_hang,
        ngay_dat,
        tong_tien,
        ROW_NUMBER() OVER (
            PARTITION BY ma_khach_hang
            ORDER BY ngay_dat DESC, ma_don_hang DESC
        ) AS rn
    FROM don_hang
)
SELECT ma_khach_hang, ma_don_hang, ngay_dat, tong_tien
FROM x
WHERE rn = 1;
~~~

If ngay_dat can be NULL or ties can occur, specify NULL ordering and an appropriate tie-breaker key.

</details>

### Exercise 13 — SUM After JOIN

Two orders have amounts 100000 and 200000; the first has 2 detail lines, the second has 1 detail line. If you JOIN both tables and compute SUM(d.tong_tien), what erroneous result do you typically get?

<details>
<summary>Suggested Answer</summary>

**400000** because the first order is duplicated into two rows: 100000 + 100000 + 200000. The true order-level total is **300000**. Aggregate from the orders table directly or aggregate each level separately before joining.

</details>

### Exercise 14 — GROUP BY and NULL

If there are three orders with ma_khach_hang = NULL, how many NULL groups will GROUP BY ma_khach_hang create? Why does this not contradict NULL = NULL evaluating to UNKNOWN?

<details>
<summary>Suggested Answer</summary>

Typically **one NULL group**. The GROUP BY rule placing NULL keys into the same group is separate from standard **=** equality comparisons in WHERE.

</details>

### Exercise 15 — Empty Sets

Compare the output row counts of these two queries when WHERE matches zero orders:

~~~sql
SELECT COUNT(*) FROM don_hang WHERE trang_thai = 'X';
~~~

~~~sql
SELECT trang_thai, COUNT(*)
FROM don_hang
WHERE trang_thai = 'X'
GROUP BY trang_thai;
~~~

<details>
<summary>Suggested Answer</summary>

The first query typically returns **one row with COUNT(*) = 0**. The second returns **0 rows**, because no grouping keys remain after WHERE.

</details>

### Exercise 16 — GROUP BY LOWER Expression

Suppose the data has 'PAID', 'Paid', and 'paid'. Why might:

~~~sql
SELECT trang_thai, COUNT(*)
FROM don_hang
GROUP BY LOWER(trang_thai);
~~~

be rejected or return unpredictable trang_thai values?

<details>
<summary>Suggested Answer</summary>

Groups are defined by **LOWER(trang_thai)**, yet the raw **trang_thai** column can have multiple spellings inside the same group. Select **LOWER(trang_thai)** instead, or create a normalized column in a CTE and group by it.

</details>

### Exercise 17 — DISTINCT and GROUP BY

Can you fix:

~~~sql
SELECT ma_khach_hang, ma_don_hang, COUNT(*)
FROM don_hang
GROUP BY ma_khach_hang;
~~~

by adding DISTINCT right after SELECT?

<details>
<summary>Suggested Answer</summary>

**No.** DISTINCT only deduplicates rows after SELECT expressions have already been resolved; it does not solve picking which order ID to return from a group with multiple orders.

</details>

### Exercise 18 — Designing a Reporting Query

Requirement: "One row per customer showing customer ID, customer name, PAID order count, and PAID total amount. Include customers with zero PAID orders."

Write a query using LEFT JOIN, proper GROUP BY columns, and the status condition in the right place.

<details>
<summary>Suggested Answer</summary>

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don_paid,
    COALESCE(SUM(d.tong_tien), 0) AS tong_tien_paid
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
GROUP BY
    k.ma_khach_hang,
    k.ten_khach_hang
ORDER BY k.ma_khach_hang;
~~~

Placing the PAID condition in **ON** keeps customers without PAID orders. COUNT(d.ma_don_hang) avoids counting the NULL-padded row from LEFT JOIN. Using COALESCE(SUM(...), 0) here is a reporting convention to show 0 when there is no total, which should be confirmed with business rules.

</details>

## 26. Comprehensive Scenario: From Requirement to Correct SQL

Suppose a sales system requires this report:

> "For **each customer**, display ID, name, **paid order count**, **paid total amount**, and **most recent paid date**; include only customers with two or more PAID orders; sort by total amount descending."

Tables used:

~~~text
khach_hang(
    ma_khach_hang PRIMARY KEY,
    ten_khach_hang
)

don_hang(
    ma_don_hang PRIMARY KEY,
    ma_khach_hang,
    trang_thai,
    tong_tien,
    ngay_dat
)
~~~

### Step 1: Define the Grain

**Each row = one customer**. The grouping key is **ma_khach_hang**; name is a customer attribute.

### Step 2: Define the Aggregates

- PAID order count = COUNT(d.ma_don_hang) after joining only PAID orders.
- PAID total amount = SUM(d.tong_tien).
- Latest PAID date = MAX(d.ngay_dat).
- At least two orders condition = HAVING COUNT(...) >= 2.

### Step 3: Write the Query

~~~sql
SELECT
    k.ma_khach_hang,
    k.ten_khach_hang,
    COUNT(d.ma_don_hang) AS so_don_paid,
    SUM(d.tong_tien) AS tong_tien_paid,
    MAX(d.ngay_dat) AS ngay_paid_gan_nhat
FROM khach_hang k
LEFT JOIN don_hang d
    ON d.ma_khach_hang = k.ma_khach_hang
   AND d.trang_thai = 'PAID'
GROUP BY
    k.ma_khach_hang,
    k.ten_khach_hang
HAVING COUNT(d.ma_don_hang) >= 2
ORDER BY
    tong_tien_paid DESC,
    k.ma_khach_hang ASC;
~~~

Here, even with LEFT JOIN, HAVING at least two PAID orders filters out customers without enough orders, matching the final requirement.

### Step 4: Classify Columns in SELECT

| Column or expression | Why is it valid? |
|---|---|
| k.ma_khach_hang | Grouping key |
| k.ten_khach_hang | Included in GROUP BY |
| COUNT(d.ma_don_hang) | Aggregate function counting matched orders |
| SUM(d.tong_tien) | Aggregate function summing group amounts |
| MAX(d.ngay_dat) | Aggregate function returning latest date |
| ORDER BY tong_tien_paid | Sorts by aggregated output |

If you wanted to add **d.ma_don_hang** to SELECT to show the latest PAID order ID, you cannot simply add it to this same query without defining a representative row. Instead, use a separate query/CTE selecting the latest PAID row and join it to the customer summary, or use window functions with clear tie-breaking criteria.

### Step 5: Consider Edge-Case Data

- If **tong_tien is NULL** on a PAID order, SUM ignores the missing amount while COUNT still counts the order.
- If multiple orders share the latest date, MAX(ngay_dat) gives only the date, not a single order ID.
- If a customer shares a name with another customer, GROUP BY includes **ma_khach_hang** so they stay separate groups.
- If the orders table joins a multi-line detail table, prevent amount multiplication.
- If you also need to show customers with zero PAID orders, remove the current HAVING clause or change the group filter requirement.

This example demonstrates how **column selection rules with GROUP BY** are tightly bound to defining **what a single result row represents**.

## 27. Key Takeaways

1. **GROUP BY defines the result grain:** one row per key group, not one row per original detail record.
2. Expressions in SELECT must be **well-defined at the group level**: grouping keys, aggregate functions, constants, expressions of determined values, or DBMS-recognized functional dependencies.
3. **Never arbitrarily select detail columns** when a group can contain multiple values of that column. Strict DBMSs error out; permissive ones return unguaranteed values.
4. **Adding columns to GROUP BY can alter business semantics** by making groups finer. Never silence an error simply by dumping every SELECT column into GROUP BY.
5. **MIN/MAX** pick the extreme value of an expression, not all columns from the row holding that extremum.
6. When you need **one specific row per group**, use ROW_NUMBER, RANK, a subquery, or a join-back with explicit tie-breaking rules.
7. **Functional dependency** lets some DBMSs infer columns from primary keys; support differs across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
8. **SQLite bare columns, MySQL ANY_VALUE, and DISTINCT ON** are dialect-specific behaviors/features; do not treat them as universal SQL solutions.
9. **COUNT(*) and COUNT(column)** differ when columns are NULL; with LEFT JOIN, COUNT(non-NULL right-side key) is usually right for counting matched records.
10. **GROUP BY places NULL keys into a group**, unlike NULL = NULL comparisons in WHERE.
11. **One-to-many JOINs can multiply rows before aggregation**. Verify each table's grain and pre-aggregate at the proper source before joining when needed.
12. **WHERE filters rows before grouping, HAVING filters groups after aggregation, and ORDER BY sorts the output**. None of these clauses resolves an ambiguous ungrouped column.
13. A query can be **syntactically valid yet return wrong report numbers**. Always test against groups with 0, 1, and many rows, NULL values, and ties.

### Further Reference

When applying these rules to a real database, consult the official documentation for your exact product and **deployed version**, especially sections on SELECT, GROUP BY, HAVING, aggregate functions, functional dependencies, window functions, and SQL modes:

- **PostgreSQL Documentation:** *SELECT*, *GROUP BY*, *Aggregate Functions*, *Window Functions*.
- **MySQL Reference Manual:** *MySQL Handling of GROUP BY*, *Detection of Functional Dependence*, *ONLY_FULL_GROUP_BY*, *ANY_VALUE()*.
- **Microsoft Learn — Transact-SQL:** *SELECT — GROUP BY*, *Aggregate Functions*, *OVER Clause*.
- **Oracle Database SQL Language Reference:** *SELECT*, *GROUP BY Clause*, *Aggregate Functions*, *Analytic Functions*.
- **SQLite Documentation:** *SELECT — Bare Columns in an Aggregate Query*, *Aggregate Functions*, *Window Functions*.

**Most important takeaway:** before putting any column into SELECT in a GROUP BY query, ask yourself **"within each group, does this column have a single meaningful value; if not, what rule determines the returned value?"**. Asking that question prevents both syntax errors and silent reporting bugs in queries that SQL still executes.

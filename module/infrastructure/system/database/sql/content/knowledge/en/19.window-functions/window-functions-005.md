# LAG and LEAD for Comparing Rows in SQL

Suppose you have a daily revenue table and need to answer: **"Did today's store revenue go up or down compared to the previous recorded day?"**, **"Which event happened immediately after the current event?"**, or **"What state did the order transition from and to?"**. A regular `SELECT` only operates on values within the current row; `GROUP BY` collapses multiple rows into one group row and loses per-row detail. By contrast, **window functions** can read values from **related rows** while keeping every source row in the result.

Two essential functions are:

- **`LAG`**: retrieves a value from a row **preceding** the current row in a defined ordering.
- **`LEAD`**: retrieves a value from a row **following** the current row in the same ordering.

Example:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_lan_truoc,
    LEAD(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_lan_sau
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

Here, `PARTITION BY cua_hang_id` splits rows by store, and `ORDER BY ngay` defines the **before/after** relationship within each store. This lesson thoroughly explains the syntax, difference calculations, `NULL` handling, calendar gaps, tied sort keys, state-transition events, and pitfalls to avoid when combining window functions with `WHERE`, CTEs, `JOIN`, and `GROUP BY`.

The hands-on examples use **PostgreSQL**. `LAG` and `LEAD` are also supported in modern versions of MySQL, SQL Server, and Oracle Database, though there are differences in `NULL` handling, syntax, and data types.

## 1. From "current row" to "previous row" and "next row"

Suppose a store has three records sorted by date:

| Date | Revenue | LAG(doanh_thu) | LEAD(doanh_thu) |
| --- | ---: | ---: | ---: |
| 01/10 | 100,000 | `NULL` | 130,000 |
| 02/10 | 130,000 | 100,000 | 90,000 |
| 04/10 | 90,000 | 130,000 | `NULL` |

On 02/10:

- `LAG` looks **one row back**, returning the revenue from 01/10.
- `LEAD` looks **one row ahead**, returning the revenue from 04/10.

A common misconception: **04/10 sits immediately after 02/10 in the sorted row set**, even though **03/10 has no record** in between. Therefore, "previous row" **does not automatically mean "yesterday"**. If the problem truly requires comparing consecutive calendar days, you must check the date difference or join against a calendar table.

One way to picture this:

~~~mermaid
flowchart LR
    A["01/10\n100,000"] -->|"LEAD from 01/10\nLAG from 02/10"| B["02/10\n130,000"]
    B -->|"LEAD from 02/10\nLAG from 04/10"| C["04/10\n90,000"]
~~~

**`LAG` and `LEAD` do not search for rows by matching value or nearest timestamp.** They rely strictly on **row order within a window** defined by the SQL author.

## 2. PostgreSQL practice dataset

We create a revenue table already aggregated by store and date. The `TEMP` tables below exist only within the **current PostgreSQL session**; opening a new session requires re-running the table creation script.

~~~sql
CREATE TEMP TABLE doanh_thu_ngay_win (
    cua_hang_id INTEGER NOT NULL,
    ngay DATE NOT NULL,
    doanh_thu NUMERIC(14, 2) CHECK (doanh_thu >= 0),
    so_don INTEGER CHECK (so_don >= 0),
    PRIMARY KEY (cua_hang_id, ngay)
);

INSERT INTO doanh_thu_ngay_win
    (cua_hang_id, ngay, doanh_thu, so_don)
VALUES
    (10, DATE '2026-10-01', 1000000, 10),
    (10, DATE '2026-10-02', 1300000, 12),
    (10, DATE '2026-10-04',  900000,  9),
    (10, DATE '2026-10-05',    NULL, NULL),
    (10, DATE '2026-10-06',       0,  0),
    (10, DATE '2026-10-07',  800000,  8),
    (20, DATE '2026-10-01',  500000,  5),
    (20, DATE '2026-10-03',  550000,  6),
    (20, DATE '2026-10-04',  550000,  6),
    (20, DATE '2026-10-06',  100000,  2),
    (20, DATE '2026-10-07',  900000,  9);
~~~

The table has **11 rows**: six records for store `10` and five records for store `20`. The primary key `(cua_hang_id, ngay)` guarantees at most **one row per store per day**.

### 2.1. Cases intentionally included

| Case | Data | What to understand |
| --- | --- | --- |
| Multiple stores across days | Stores 10 and 20 | Need `PARTITION BY` to avoid cross-store comparisons |
| Missing date record | Store 10 is missing 03/10 | `LAG` on 04/10 returns 02/10, not 03/10 |
| Unknown revenue | Store 10 on 05/10 has `doanh_thu = NULL` | Row exists, but its value is missing |
| Actual revenue of 0 | Store 10 on 06/10 has revenue `0` | `0` differs from `NULL`; affects growth denominators |
| Two days with equal revenue | Store 20 on 03/10 and 04/10 are both 550,000 | Difference is 0, neither an increase nor decrease |
| First/last day per group | First and last day of each store | No preceding/following row, so returns `NULL` or default value |

This model is a **daily revenue snapshot**. It neither assumes `NULL` revenue means 0 nor fabricates rows for missing dates.

### 2.2. Inspecting the table in explicit order

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    so_don
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

In SQL, without an `ORDER BY` on the final query, **display order is not guaranteed**, even if the table has a primary key or was inserted chronologically. This is especially important when learning neighbor-row functions.

## 3. LAG and LEAD syntax

In PostgreSQL, the basic form is:

~~~sql
LAG(bieu_thuc [, do_lech [, gia_tri_mac_dinh]])
    OVER (
        [PARTITION BY cot_chia_nhom]
        ORDER BY cot_xac_dinh_thu_tu
    )

LEAD(bieu_thuc [, do_lech [, gia_tri_mac_dinh]])
    OVER (
        [PARTITION BY cot_chia_nhom]
        ORDER BY cot_xac_dinh_thu_tu
    )
~~~

The `[...]` brackets above denote **optional components**, not literal characters to type into SQL.

| Component | Meaning | Example |
| --- | --- | --- |
| `bieu_thuc` | Value to retrieve from another row | `doanh_thu`, `trang_thai`, `ngay` |
| `do_lech` | Number of row positions to step back/forward; default `1` | `LAG(doanh_thu, 2)` |
| `gia_tri_mac_dinh` | Fallback value when **no row exists at that position**; default `NULL` | `LAG(doanh_thu, 1, 0)` |
| `OVER` | Declares the window context for the function | `OVER (PARTITION BY ... ORDER BY ...)` |
| `PARTITION BY` | Splits data into independent groups | `PARTITION BY cua_hang_id` |
| `ORDER BY` inside `OVER` | Defines which row precedes/follows another | `ORDER BY ngay` |

### 3.1. LAG and LEAD default to an offset of one row

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_truoc,
    LEAD(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_sau
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

For store `10`, the key part of the result is:

| ngay | doanh_thu | doanh_thu_truoc | doanh_thu_sau |
| --- | ---: | ---: | ---: |
| 01/10 | 1,000,000 | `NULL` | 1,300,000 |
| 02/10 | 1,300,000 | 1,000,000 | 900,000 |
| 04/10 | 900,000 | 1,300,000 | `NULL` |
| 05/10 | `NULL` | 900,000 | 0 |
| 06/10 | 0 | `NULL` | 800,000 |
| 07/10 | 800,000 | 0 | `NULL` |

On 04/10, `LEAD(doanh_thu)` is `NULL` **not because there is no next row**: the 05/10 row **exists**, but its `doanh_thu` is `NULL`. This distinction is crucial when discussing default values.

### 3.2. LAG does not reduce row count

With `GROUP BY cua_hang_id`, 11 rows would collapse into two summary rows. Conversely, adding `LAG`/`LEAD` to `SELECT` **never collapses or drops rows**. Without additional filtering, the query above still returns **11 rows**, preserving every daily record.

This **row-granularity preservation** makes window functions ideal for time-series charts, event logs, variance reports, and change analysis.

## 4. PARTITION BY: avoid comparing across groups by mistake

Example omitting the partition:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        ORDER BY cua_hang_id, ngay
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

This treats **all 11 rows as one continuous sequence**. When transitioning from store `10`'s last row (07/10, 800,000) to store `20`'s first row (01/10, 500,000), store 20's `LAG` picks up **store 10's 800,000**. You get a number, yet **the comparison target is wrong**.

Better:

~~~sql
LAG(doanh_thu) OVER (
    PARTITION BY cua_hang_id
    ORDER BY ngay
)
~~~

`PARTITION BY` creates **an independent time series per store**:

~~~text
Store 10: 01/10 -> 02/10 -> 04/10 -> 05/10 -> 06/10 -> 07/10
Store 20: 01/10 -> 03/10 -> 04/10 -> 06/10 -> 07/10
          ^ First row's LAG returns NULL, never pulling the previous group's last row
~~~

### 4.1. Partitioning by multiple columns

If data is at the **store + product + date** level and the goal is comparing sales of the same product across days:

~~~sql
LAG(so_luong_ban) OVER (
    PARTITION BY cua_hang_id, ma_san_pham
    ORDER BY ngay
)
~~~

Now each `(cua_hang_id, ma_san_pham)` combination is a partition. Omitting `ma_san_pham` could pull a value from **another product**; omitting `cua_hang_id` could pull a value from **another store**.

**Choose `PARTITION BY` based on the entity being compared**, not blindly from whatever columns exist in the table.

### 4.2. What if there is no PARTITION BY?

Omitting `PARTITION BY` is completely valid **when comparing across the entire row set**. For example, an exchange-rate or market-index table has a single global time series requiring no grouping. Bugs only happen when data holds multiple independent series and the author accidentally mixes them.

## 5. ORDER BY: what order do "before" and "after" depend on?

`LAG`/`LEAD` have no absolute notion of "before". They only know **the ordering declared inside `OVER`**.

### 5.1. Ascending vs descending give opposite meanings

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay ASC
    ) AS doanh_thu_ngay_som_hon,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay DESC
    ) AS doanh_thu_ngay_muon_hon
FROM doanh_thu_ngay_win
WHERE cua_hang_id = 20
ORDER BY ngay;
~~~

`ORDER BY ngay ASC` places older dates before newer ones; `LAG` on 04/10 returns **03/10**. With `ORDER BY ngay DESC`, the sequence runs backward in time; `LAG` on 04/10 returns **06/10**. Thus **"LAG" does not inherently mean "earlier calendar date"** if the query uses descending order.

### 5.2. ORDER BY inside OVER differs from outermost ORDER BY

~~~sql
SELECT
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay ASC
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win
WHERE cua_hang_id = 10
ORDER BY ngay DESC;
~~~

`LAG` still evaluates in **ascending date order** inside `OVER`, even though the final result **displays in descending date order**. The two `ORDER BY` clauses have separate responsibilities:

- **Inside `OVER`**: defines neighbor rows for the window function.
- **Outermost**: controls the display order of the result set.

Having only an outer `ORDER BY` **cannot compensate** for missing the proper sort inside `OVER`.

### 5.3. When rows share the same sort key

If two events for one order have the same `thoi_diem`, the expression:

~~~sql
LAG(trang_thai) OVER (
    PARTITION BY don_hang_id
    ORDER BY thoi_diem
)
~~~

**is insufficient to establish a unique order** between the two simultaneous rows. The DBMS can pick any order among peers, making "previous status" non-deterministic for business logic.

Usually you should add a meaningful *tie-breaker*:

~~~sql
LAG(trang_thai) OVER (
    PARTITION BY don_hang_id
    ORDER BY thoi_diem, id
)
~~~

If `id` is merely a generated number that does not reflect business sequence, use an **event sequence number** or another reliable timestamp/sequence column. Adding `id` stabilizes the technical ordering, though it cannot guarantee real-world order if source events were logged out of ID sequence.

## 6. OFFSET: looking multiple rows back or ahead

The second argument specifies **how many rows to jump**. If omitted, the default offset is `1`:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu, 1) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS lan_truoc,
    LAG(doanh_thu, 2) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS hai_hang_truoc,
    LEAD(doanh_thu, 2) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS hai_hang_sau
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

For store `10` on 04/10:

- `LAG(doanh_thu, 1)` returns **1,300,000** (02/10).
- `LAG(doanh_thu, 2)` returns **1,000,000** (01/10).
- `LEAD(doanh_thu, 2)` returns **0** (06/10); the intervening 05/10 row still counts as one step even though its revenue is `NULL`.

If fewer than `offset` rows exist, the default result is `NULL`. For example, store 10 on 02/10 has only one preceding row, so `LAG(doanh_thu, 2)` returns `NULL`.

### 6.1. An offset of two rows is not always two days

Because store 10 is missing 03/10, `LAG(..., 2)` on 04/10 lands on 01/10: **three calendar days apart**, not "two days ago".

The same holds for transaction data: `LAG(..., 5)` means **the transaction five positions earlier in the order**, not five minutes, five hours, or five days ago.

### 6.2. Offset 0 and inappropriate offsets

In PostgreSQL, `LAG(bieu_thuc, 0)` references the **current row**, which is generally unnecessary when you simply want the current value. When comparing preceding/following rows, use an **explicit non-negative integer offset**, typically 1 or 2.

Do not rely on negative offsets to flip direction between `LAG` and `LEAD`: support and bounds for this argument can vary by DBMS. When stepping forward, use `LEAD` so readers immediately understand your intent.

## 7. Default value: missing row vs row with NULL

The third argument of `LAG`/`LEAD` provides a **default value when no row exists at the target offset**:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu, 1, -1) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS truoc_hoac_am_mot
FROM doanh_thu_ngay_win
WHERE cua_hang_id = 10
ORDER BY ngay;
~~~

For store 10:

| Date | Value from LAG(doanh_thu, 1, -1) | Reason |
| --- | ---: | --- |
| 01/10 | `-1` | No **preceding row** in the partition |
| 02/10 | 1,000,000 | Preceding row has revenue 1,000,000 |
| 04/10 | 1,300,000 | Preceding row is 02/10 |
| 05/10 | 900,000 | Preceding row is 04/10 |
| 06/10 | `NULL` | Preceding row **exists** (05/10) but `doanh_thu IS NULL` |
| 07/10 | 0 | Preceding row exists and revenue is 0 |

**Core point:** `LAG`/`LEAD`'s `default` does not mean "replace every `NULL` coming from the previous row". It is used only when **no row exists at the requested position**.

The default argument must be type-compatible with the target expression. For a `NUMERIC` column, constants like `0`, `-1`, or `NULL::numeric` work per DBMS casting rules.

### 7.1. Avoid defaulting to 0 when it causes confusion

~~~sql
LAG(doanh_thu, 1, 0) OVER (...)
~~~

gives the first row a "previous" value of 0, yet **0 is also a real possible revenue**. When displaying reports or calculating percent change, conflating "no previous day" with "previous day had 0 revenue" leads to misinterpretation.

To distinguish them, also retrieve the **key of the previous row**:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(ngay) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS ngay_truoc,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

If `ngay_truoc IS NULL` in our sample table (where `ngay NOT NULL`), there is genuinely no preceding row. If `ngay_truoc` is non-null while `doanh_thu_truoc IS NULL`, the preceding row exists and its revenue data is missing.

## 8. Calculating row-to-row differences with LAG

A common use case is comparing **current revenue** against the **same store's previously recorded revenue**.

~~~sql
WITH co_doanh_thu_truoc AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(ngay) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS ngay_truoc,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    ngay_truoc,
    doanh_thu_truoc,
    doanh_thu - doanh_thu_truoc AS chenh_lech
FROM co_doanh_thu_truoc
ORDER BY cua_hang_id, ngay;
~~~

From our data:

- Store 10, 02/10: `1,300,000 - 1,000,000 = +300,000`.
- Store 10, 04/10: `900,000 - 1,300,000 = -400,000`.
- Store 10, 06/10: `0 - NULL = NULL`; you cannot claim a drop of 900,000 because the **preceding existing day is 05/10 with unknown revenue**.
- Store 10, 07/10: `800,000 - 0 = +800,000`.
- Store 20, 04/10: `550,000 - 550,000 = 0` (unchanged).

Every row stays intact in the output; `chenh_lech` is simply an **added computed column**.

### 8.1. Classifying increase, decrease, unchanged, and missing data

~~~sql
WITH co_lan_truoc AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(ngay) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS ngay_truoc,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    doanh_thu_truoc,
    CASE
        WHEN ngay_truoc IS NULL THEN 'LAN_GHI_NHAN_DAU'
        WHEN doanh_thu IS NULL OR doanh_thu_truoc IS NULL
            THEN 'THIEU_DU_LIEU'
        WHEN doanh_thu > doanh_thu_truoc THEN 'TANG'
        WHEN doanh_thu < doanh_thu_truoc THEN 'GIAM'
        ELSE 'KHONG_DOI'
    END AS xu_huong
FROM co_lan_truoc
ORDER BY cua_hang_id, ngay;
~~~

When there is no preceding row, it reports `LAN_GHI_NHAN_DAU`. When a preceding row exists yet data is missing, it reports `THIEU_DU_LIEU`. Both cases are kept distinct instead of collapsing into 0 or an "unchanged" label.

### 8.2. Why use a CTE to alias LAG?

The `co_lan_truoc` CTE computes `ngay_truoc` and `doanh_thu_truoc` **once at the query level**, making the outer `CASE` and subtraction easy to read. This CTE is not necessarily physically materialized; PostgreSQL's optimizer may transform the plan while preserving identical semantics.

## 9. Calculating percentage growth and avoiding division by zero

The rate of change compared to the previous record is usually calculated as:

\[
\text{Growth (\%)} =
\frac{\text{current value} - \text{previous value}}{\text{previous value}}
\times 100
\]

For example, revenue rising from 1,000,000 to 1,300,000:

\[
\frac{1\,300\,000 - 1\,000\,000}{1\,000\,000}\times100 = 30\%
\]

In SQL, **the denominator can be 0 or `NULL`**. Use `NULLIF` to avoid division by zero:

~~~sql
WITH co_lan_truoc AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    doanh_thu_truoc,
    doanh_thu - doanh_thu_truoc AS chenh_lech,
    ROUND(
        (doanh_thu - doanh_thu_truoc) * 100.0
        / NULLIF(doanh_thu_truoc, 0),
        2
    ) AS ty_le_thay_doi_pct
FROM co_lan_truoc
ORDER BY cua_hang_id, ngay;
~~~

Sample values:

| Store | Date | Previous revenue | Current revenue | Difference | Rate |
| ---: | --- | ---: | ---: | ---: | ---: |
| 10 | 02/10 | 1,000,000 | 1,300,000 | +300,000 | +30.00% |
| 10 | 04/10 | 1,300,000 | 900,000 | -400,000 | approx. -30.77% |
| 10 | 06/10 | `NULL` | 0 | `NULL` | `NULL` |
| 10 | 07/10 | 0 | 800,000 | +800,000 | `NULL` |
| 20 | 03/10 | 500,000 | 550,000 | +50,000 | +10.00% |
| 20 | 04/10 | 550,000 | 550,000 | 0 | 0.00% |
| 20 | 06/10 | 550,000 | 100,000 | -450,000 | approx. -81.82% |
| 20 | 07/10 | 100,000 | 900,000 | +800,000 | +800.00% |

When previous revenue is `0`, **the percentage under this formula is undefined**; `NULLIF(doanh_thu_truoc, 0)` turns a zero denominator into `NULL`, yielding `NULL` rather than an error.

If an application wants to display `'N/A'` for undefined rates, create a **separate display label** rather than forcing an undefined rate to `0%` or `100%` without an explicit business rule.

### 9.1. Numeric types and integer division

In our example, `doanh_thu` is `NUMERIC` and `100.0` is a decimal literal, so the result retains decimal precision for rounding. With `INTEGER` columns in other DBMSs, dividing two integers can **truncate the fractional part**. When computing ratios, cast explicitly to `DECIMAL`/`NUMERIC` or use an appropriately typed literal for your DBMS.

### 9.2. Growth between two records is not necessarily daily growth

In store 10, 04/10 is compared against 02/10 because 03/10 has no record. Thus `-30.77%` is the change **between two consecutive recorded entries**, not automatically a **one-day change**. If a report calls this "daily growth", handle missing dates first.

## 10. Row-order LAG vs adjacent-day comparison

To check how many **days apart** the previous date really is, use `LAG(ngay)`:

~~~sql
WITH chuoi AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(ngay) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS ngay_truoc,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT
    cua_hang_id,
    ngay,
    ngay_truoc,
    ngay - ngay_truoc AS so_ngay_cach,
    CASE
        WHEN ngay_truoc IS NULL THEN 'LAN_DAU'
        WHEN ngay - ngay_truoc = 1 THEN 'NGAY_LIEN_TRUOC'
        ELSE 'CO_KHOANG_TRONG'
    END AS loai_khoang
FROM chuoi
ORDER BY cua_hang_id, ngay;
~~~

In PostgreSQL, `DATE - DATE` returns the **integer number of days** between two dates. In our sample data:

- Store 10, **04/10** has `ngay_truoc = 02/10`, a gap of **2 days**.
- Store 20, **03/10** has `ngay_truoc = 01/10`, a gap of **2 days**.
- Store 20, **06/10** has `ngay_truoc = 04/10`, a gap of **2 days**.

If the business only wants comparisons against **yesterday**, restrict the calculation:

~~~sql
WITH chuoi AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(ngay) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS ngay_truoc,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT
    cua_hang_id,
    ngay,
    CASE
        WHEN ngay_truoc = ngay - 1
            THEN doanh_thu - doanh_thu_truoc
        ELSE NULL
    END AS chenh_lech_so_voi_hom_qua
FROM chuoi
ORDER BY cua_hang_id, ngay;
~~~

Store 10's 04/10 gets `NULL` in this column because its immediately preceding record is 02/10, **not yesterday**. The SQL avoids fabricating revenue for 03/10.

### 10.1. Generating a date calendar when needed

If a chart must display **every day from 01/10 to 07/10**, PostgreSQL can generate a date series using `generate_series` and `LEFT JOIN` actual data:

~~~sql
WITH lich AS (
    SELECT
        generate_series(
            TIMESTAMP '2026-10-01 00:00:00',
            TIMESTAMP '2026-10-07 00:00:00',
            INTERVAL '1 day'
        )::date AS ngay
),
chuoi_du_ngay AS (
    SELECT
        l.ngay,
        d.ngay IS NULL AS thieu_ban_ghi,
        d.doanh_thu
    FROM lich AS l
    LEFT JOIN doanh_thu_ngay_win AS d
        ON d.cua_hang_id = 10
       AND d.ngay = l.ngay
)
SELECT
    ngay,
    thieu_ban_ghi,
    doanh_thu,
    LAG(doanh_thu) OVER (ORDER BY ngay) AS doanh_thu_hom_truoc
FROM chuoi_du_ngay
ORDER BY ngay;
~~~

For store 10:

- **03/10** is generated by the calendar, with `thieu_ban_ghi = TRUE` and `NULL` revenue.
- **05/10** has a real record, so `thieu_ban_ghi = FALSE`, yet its revenue is still `NULL`.
- **06/10** has a record with revenue **equal to 0**.

These are **three distinct data states**. Applying `COALESCE(doanh_thu, 0)` inside the CTE turns both missing-record days and unknown-revenue days into 0, potentially skewing reports. Only backfill 0 when the business **guarantees** a missing record means zero transactions or zero revenue.

For multiple stores, you can build a **store × date** grid from the store list and calendar, then `LEFT JOIN` revenue; watch the row count if the number of stores and date range are very large.

## 11. LEAD: looking ahead to measure distance to the next event

`LEAD` is very useful when data has a **start milestone** and needs the **next milestone**:

~~~sql
SELECT
    cua_hang_id,
    ngay AS ngay_hien_tai,
    LEAD(ngay) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS ngay_tiep_theo,
    LEAD(ngay) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) - ngay AS so_ngay_den_lan_tiep
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

Store 10:

| Current date | Next date | Days until next |
| --- | --- | ---: |
| 01/10 | 02/10 | 1 |
| 02/10 | 04/10 | 2 |
| 04/10 | 05/10 | 1 |
| 05/10 | 06/10 | 1 |
| 06/10 | 07/10 | 1 |
| 07/10 | `NULL` | `NULL` |

Another application: a price table with `ngay_hieu_luc` effective dates. If the data models **each milestone as starting an effective period up until right before the next milestone**, `LEAD(ngay_hieu_luc)` computes the **exclusive end date** of the current interval:

~~~sql
-- Conceptual template for a hypothetical bang_gia_lich_su table:
SELECT
    ma_san_pham,
    ngay_hieu_luc AS tu_ngay,
    LEAD(ngay_hieu_luc) OVER (
        PARTITION BY ma_san_pham
        ORDER BY ngay_hieu_luc, id
    ) AS den_truoc_ngay
FROM bang_gia_lich_su;
~~~

This query is a **design template** and requires a `bang_gia_lich_su` table with matching columns to run. `den_truoc_ngay IS NULL` on the final record can be interpreted as "no subsequent milestone yet"; the actual effective end policy must be defined by business rules.

### 11.1. LAG and LEAD are not min/max lookup functions

`LEAD(ngay)` takes the **date on the immediately following row** in the ordering, not necessarily the closest future date if the declared order differs from time. `LAG(doanh_thu)` takes the **value of the previous row**, not the **closest smaller revenue value**. When you need extrema per group, use `MIN`, `MAX`, `FIRST_VALUE`, or a targeted lookup query.

## 12. LAG and LEAD with event-driven state transitions

A major application is **order status history**. To track state transitions, you need event order plus an event ID to handle events sharing the same timestamp.

~~~sql
CREATE TEMP TABLE su_kien_don_win (
    id INTEGER PRIMARY KEY,
    don_hang_id INTEGER NOT NULL,
    thoi_diem TIMESTAMPTZ NOT NULL,
    trang_thai TEXT NOT NULL
);

INSERT INTO su_kien_don_win
    (id, don_hang_id, thoi_diem, trang_thai)
VALUES
    (1, 101, '2026-10-01 08:00:00+07', 'MOI'),
    (2, 101, '2026-10-01 09:00:00+07', 'XAC_NHAN'),
    (3, 101, '2026-10-01 09:00:00+07', 'DANG_GIAO'),
    (4, 101, '2026-10-02 17:00:00+07', 'HOAN_TAT'),
    (5, 102, '2026-10-03 10:00:00+07', 'MOI'),
    (6, 102, '2026-10-03 11:00:00+07', 'HUY');
~~~

There are six events, split into two sequences by `don_hang_id`. In our practice dataset, when timestamps match, we **adopt the convention that ascending event ID reflects order**. Production systems must verify this or store a dedicated `thu_tu_su_kien` column.

### 12.1. Finding the immediately preceding and following status

~~~sql
SELECT
    don_hang_id,
    id AS su_kien_id,
    thoi_diem,
    trang_thai,
    LAG(trang_thai) OVER (
        PARTITION BY don_hang_id
        ORDER BY thoi_diem, id
    ) AS trang_thai_truoc,
    LEAD(trang_thai) OVER (
        PARTITION BY don_hang_id
        ORDER BY thoi_diem, id
    ) AS trang_thai_sau
FROM su_kien_don_win
ORDER BY don_hang_id, thoi_diem, id;
~~~

Main result:

| Order | Event | Current status | Previous | Next |
| ---: | ---: | --- | --- | --- |
| 101 | 1 | MOI | `NULL` | XAC_NHAN |
| 101 | 2 | XAC_NHAN | MOI | DANG_GIAO |
| 101 | 3 | DANG_GIAO | XAC_NHAN | HOAN_TAT |
| 101 | 4 | HOAN_TAT | DANG_GIAO | `NULL` |
| 102 | 5 | MOI | `NULL` | HUY |
| 102 | 6 | HUY | MOI | `NULL` |

There is no previous status for each order's first event, and no next status for each order's last event.

### 12.2. Extracting only actual state transitions

If a history table can record consecutive events with the **same status**, identify which events actually represent a state change:

~~~sql
WITH co_trang_thai_truoc AS (
    SELECT
        id,
        don_hang_id,
        thoi_diem,
        trang_thai,
        LAG(id) OVER (
            PARTITION BY don_hang_id
            ORDER BY thoi_diem, id
        ) AS su_kien_truoc_id,
        LAG(trang_thai) OVER (
            PARTITION BY don_hang_id
            ORDER BY thoi_diem, id
        ) AS trang_thai_truoc
    FROM su_kien_don_win
)
SELECT
    don_hang_id,
    id AS su_kien_id,
    trang_thai_truoc,
    trang_thai AS trang_thai_moi
FROM co_trang_thai_truoc
WHERE su_kien_truoc_id IS NOT NULL
  AND trang_thai IS DISTINCT FROM trang_thai_truoc
ORDER BY don_hang_id, su_kien_id;
~~~

In PostgreSQL, `IS DISTINCT FROM` is a **null-safe** comparison: it determines whether two values differ even when `NULL`s are involved. Our sample dataset defines `trang_thai NOT NULL`, yet this pattern extends cleanly to nullable sources.

The result has **4 transitions**: order 101 has three (`MOI → XAC_NHAN → DANG_GIAO → HOAN_TAT`), and order 102 has one (`MOI → HUY`). Initial events do not count as "transitions from a previous status" because no preceding row exists.

### 12.3. Grouping consecutive runs of identical status

When data may contain repeated recordings of the same status, you can flag the **start of each new status run** and take a running sum of those flags:

~~~sql
WITH su_kien_co_truoc AS (
    SELECT
        *,
        LAG(trang_thai) OVER (
            PARTITION BY don_hang_id
            ORDER BY thoi_diem, id
        ) AS trang_thai_truoc
    FROM su_kien_don_win
),
co_dau_doan AS (
    SELECT
        *,
        CASE
            WHEN trang_thai IS DISTINCT FROM trang_thai_truoc
                THEN 1 ELSE 0
        END AS bat_dau_doan_moi
    FROM su_kien_co_truoc
)
SELECT
    don_hang_id,
    id,
    trang_thai,
    SUM(bat_dau_doan_moi) OVER (
        PARTITION BY don_hang_id
        ORDER BY thoi_diem, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS so_doan
FROM co_dau_doan
ORDER BY don_hang_id, thoi_diem, id;
~~~

Here, `LAG` detects **changes between adjacent rows**, and `SUM(... OVER)` builds an **incrementing segment ID**. The intermediate CTE is required because you cannot arbitrarily nest one window function directly inside another window function at the same query level.

This is a variant of the **gaps and islands** pattern in event-sequence analysis.

## 13. LAG with missing data: RESPECT NULLS vs IGNORE NULLS

Under PostgreSQL's behavior, `LAG`/`LEAD` **respect the positions of rows containing `NULL`**. They do not automatically skip over blank-value rows:

~~~sql
SELECT
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (ORDER BY ngay) AS doanh_thu_truoc
FROM doanh_thu_ngay_win
WHERE cua_hang_id = 10
ORDER BY ngay;
~~~

06/10 returns `doanh_thu_truoc = NULL` because **05/10**'s value is `NULL`, even though 04/10 had revenue 900,000.

### 13.1. "Value of the previous row" vs "most recent non-NULL value" are two different problems

If business rules require the **most recent non-`NULL` revenue before the current date**, you cannot use plain `LAG(doanh_thu)` in PostgreSQL and expect it to skip blank rows. One way to express this uses a correlated subquery:

~~~sql
SELECT
    d.cua_hang_id,
    d.ngay,
    d.doanh_thu,
    (
        SELECT d2.doanh_thu
        FROM doanh_thu_ngay_win AS d2
        WHERE d2.cua_hang_id = d.cua_hang_id
          AND d2.ngay < d.ngay
          AND d2.doanh_thu IS NOT NULL
        ORDER BY d2.ngay DESC
        LIMIT 1
    ) AS doanh_thu_co_gia_tri_gan_nhat
FROM doanh_thu_ngay_win AS d
WHERE d.cua_hang_id = 10
ORDER BY d.ngay;
~~~

For store 10:

- **06/10** retrieves **900,000** from 04/10, skipping the 05/10 record whose revenue is `NULL`.
- **07/10** retrieves **0** from 06/10, because `0` is a **non-`NULL`** value, even though it is not positive revenue.

This is the **closest prior non-NULL value**, which differs from **the value on the immediately preceding row**. If using this approach on large tables, evaluate an index on `(cua_hang_id, ngay)` and inspect the execution plan. In our sample table, the primary key already creates the corresponding index.

### 13.2. IGNORE NULLS support varies by DBMS

- **PostgreSQL:** does not provide `IGNORE NULLS` syntax for `LAG`/`LEAD`; its behavior corresponds to **RESPECT NULLS**.
- **Oracle Database:** supports `IGNORE NULLS`/`RESPECT NULLS` options on `LAG`/`LEAD` in applicable versions.
- **SQL Server 2022 and later:** supports `IGNORE NULLS`/`RESPECT NULLS` for `LAG`/`LEAD`; check exact versions and cumulative updates as related bug fixes have occurred.
- **MySQL 8.0:** supports `LAG`/`LEAD`, but do not assume `IGNORE NULLS` is implemented as in Oracle/SQL Server.

Therefore, **never copy a query with `IGNORE NULLS` verbatim from one DBMS to another**. When NULLs must be skipped, clarify the requirement first and choose compatible syntax or an alternative pattern.

### 13.3. Do not convert NULL to 0 by default

`COALESCE(doanh_thu, 0)` is an **imputation rule** that may fit some reports, yet can also turn "revenue not yet finalized" into "zero revenue". If comparisons should rely only on confirmed figures, filter or flag the data state instead of filling `NULL`s blindly.

## 14. At which query stage are window functions evaluated?

In PostgreSQL, window functions like `LAG`/`LEAD` are primarily used in the **`SELECT` list** and **`ORDER BY`** of that query block. Do not place them directly in a same-level `WHERE` or `HAVING`:

~~~sql
-- Invalid syntax in PostgreSQL:
-- SELECT *
-- FROM doanh_thu_ngay_win
-- WHERE doanh_thu > LAG(doanh_thu) OVER (
--     PARTITION BY cua_hang_id ORDER BY ngay
-- );
~~~

To **filter rows where revenue increased over the previous record**, compute `LAG` in a CTE or derived table first, then filter in the outer query:

~~~sql
WITH so_sanh AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id
            ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    doanh_thu_truoc
FROM so_sanh
WHERE doanh_thu > doanh_thu_truoc
ORDER BY cua_hang_id, ngay;
~~~

In our sample data, the increasing rows are:

| Store | Date | Reason |
| ---: | --- | --- |
| 10 | 02/10 | 1,300,000 is greater than 1,000,000 |
| 10 | 07/10 | 800,000 is greater than 0 |
| 20 | 03/10 | 550,000 is greater than 500,000 |
| 20 | 07/10 | 900,000 is greater than 100,000 |

The result has **4 rows**. Rows where either value is `NULL` do not satisfy the `>` comparison.

### 14.1. Filtering before LAG vs filtering after LAG are not equivalent

Requirement: **display only dates from 04/10 onward**, while still pulling previous revenue from **all recorded history**.

Wrong for the intent:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id ORDER BY ngay
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win
WHERE cua_hang_id = 10
  AND ngay >= DATE '2026-10-04'
ORDER BY ngay;
~~~

`WHERE` eliminates 01/10 and 02/10 **before the window function runs**, turning 04/10 into the **first row of the post-filter partition** with `LAG = NULL`. Yet the previously recorded revenue was actually **1,300,000 on 02/10**.

Correct for "compute over full history, filter only display output":

~~~sql
WITH lich_su AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
    WHERE cua_hang_id = 10
)
SELECT *
FROM lich_su
WHERE ngay >= DATE '2026-10-04'
ORDER BY ngay;
~~~

Now 04/10's `doanh_thu_truoc` is **1,300,000**. Keeping `cua_hang_id = 10` inside the CTE is fine because we only want store 10's series; filtering the **start date** must happen after `LAG` has seen the historical rows.

**Principle:** clearly decide whether a `WHERE` condition **restricts the computation input** or merely **filters rows displayed after computation**.

### 14.2. Combining GROUP BY and LAG

Window functions operate on the **query level's row set after filtering, grouping, and aggregation**. If a source has multiple transactions per day and you want to compare **daily total revenues**, **aggregate first**, then apply `LAG`.

~~~sql
-- Template using a hypothetical giao_dich table:
WITH doanh_thu_theo_ngay AS (
    SELECT
        cua_hang_id,
        ngay_giao_dich::date AS ngay,
        SUM(so_tien) AS doanh_thu
    FROM giao_dich
    WHERE trang_thai = 'THANH_CONG'
    GROUP BY cua_hang_id, ngay_giao_dich::date
)
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_ngay_truoc
FROM doanh_thu_theo_ngay
ORDER BY cua_hang_id, ngay;
~~~

This is a **conceptual template** requiring a `giao_dich` table with matching columns to run. Casting `ngay_giao_dich::date` depends on the session time zone if the column is `TIMESTAMPTZ` in PostgreSQL; when aggregating revenue by local calendar day, specify the business time zone before converting to `date`.

## 15. LAG/LEAD and window frames

Window-function learners often see:

~~~sql
OVER (
    PARTITION BY cua_hang_id
    ORDER BY ngay
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
~~~

This is a **window frame** commonly used for running aggregates like `SUM(doanh_thu)`. However, `LAG` and `LEAD` do not fetch rows within a frame the way `SUM`, `FIRST_VALUE`, or `LAST_VALUE` do. In PostgreSQL, **`LAG`/`LEAD` address rows by position within the ordered partition, unrestricted by the current frame**.

Hence, writing:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win;
~~~

is sufficient to retrieve the previous row; you do not add `ROWS BETWEEN 1 PRECEDING AND 1 PRECEDING` to "force" `LAG` to inspect one row. `LAG`'s lookback is already governed by the **`offset` argument**.

### 15.1. LAG differs from aggregating over a frame

An aggregate such as "sum of the two most recent records" can be written:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    SUM(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS tong_hai_lan_ghi_nhan
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

`SUM` over a frame aggregates values **across all rows covered by the frame**, whereas `LAG` pulls the **value from a single row at a specific offset**. To compare against a moving average, use `AVG(...) OVER (... ROWS ...)` instead of trying to emulate it with `LAG`.

### 15.2. ROWS and RANGE also differ

`ROWS` defines a frame by physical row count in the ordering. `RANGE` typically relies on sort-key value relationships and peer rules. When computing moving sums or averages, frame choice can alter results; for `LAG`/`LEAD`, the primary elements to define are **partition, order, and offset**.

## 16. Named windows with WINDOW

When multiple window functions share the **same partitioning and ordering**, PostgreSQL supports the `WINDOW` clause to name that specification:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER w AS doanh_thu_truoc,
    LEAD(doanh_thu) OVER w AS doanh_thu_sau,
    LAG(ngay) OVER w AS ngay_truoc,
    LEAD(ngay) OVER w AS ngay_sau
FROM doanh_thu_ngay_win
WINDOW w AS (
    PARTITION BY cua_hang_id
    ORDER BY ngay
)
ORDER BY cua_hang_id, ngay;
~~~

`w` is a **window** name, not a CTE or table. This avoids repeating `PARTITION BY cua_hang_id ORDER BY ngay` four times and reduces the risk of mistyping one clause differently from the others.

**Note:** PostgreSQL's `WINDOW` clause belongs to the `SELECT` statement structure, placed after `WHERE`/`GROUP BY`/`HAVING` and before the outermost `ORDER BY`. Some other DBMSs support named windows with matching syntax, while traditional SQL Server queries typically inline `OVER (...)` on each function; do not assume every engine version supports `WINDOW w AS (...)`.

## 17. Using LAG/LEAD in time-series analysis and reporting

### 17.1. Comparing consecutive price records per product

Suppose a table has `ma_san_pham`, `ngay`, and `gia_ban`. To track price changes per product:

~~~sql
-- Template when a lich_su_gia table exists:
SELECT
    ma_san_pham,
    ngay,
    gia_ban,
    LAG(gia_ban) OVER (
        PARTITION BY ma_san_pham
        ORDER BY ngay, id
    ) AS gia_truoc,
    LEAD(gia_ban) OVER (
        PARTITION BY ma_san_pham
        ORDER BY ngay, id
    ) AS gia_sau
FROM lich_su_gia;
~~~

`PARTITION BY ma_san_pham` isolates each product's price history; `ORDER BY ngay, id` orders multiple price changes on the same day. When prices vary by store or region, include those columns in the partition so market prices are not mixed.

### 17.2. Detecting account balance changes

Given a table `so_du_tai_khoan(account_id, thoi_diem, sequence_id, so_du)`:

~~~sql
-- Template on a hypothetical table:
SELECT
    account_id,
    thoi_diem,
    so_du,
    so_du - LAG(so_du) OVER (
        PARTITION BY account_id
        ORDER BY thoi_diem, sequence_id
    ) AS thay_doi_so_du
FROM so_du_tai_khoan;
~~~

The difference between two balances is the **net change between two balance snapshots**. It does not necessarily equal **a single transaction**, because multiple transactions may have occurred between snapshots. During financial reconciliation, verify the data model and how records are generated before inferring transaction amounts.

### 17.3. Measuring elapsed time between events

On the events table created earlier:

~~~sql
SELECT
    don_hang_id,
    id,
    thoi_diem,
    LEAD(thoi_diem) OVER (
        PARTITION BY don_hang_id
        ORDER BY thoi_diem, id
    ) - thoi_diem AS khoang_den_su_kien_sau
FROM su_kien_don_win
ORDER BY don_hang_id, thoi_diem, id;
~~~

In PostgreSQL, `TIMESTAMPTZ - TIMESTAMPTZ` returns an **`INTERVAL`**. Events 2 and 3 of order 101 share timestamp 09:00, so the elapsed time from event 2 to event 3 is **0**. Each order's final event has `NULL` elapsed time because no subsequent event exists yet.

When using events to compute SLAs or processing times, watch out for time zones, timestamp sources, late-arriving events, and equal timestamps.

### 17.4. Month-over-month comparison

When the source holds detailed transactions, **aggregate to one row per month before using `LAG`**. Example using standalone monthly aggregates:

~~~sql
WITH doanh_thu_thang AS (
    SELECT *
    FROM (VALUES
        (10, DATE '2026-08-01', 8000000::numeric),
        (10, DATE '2026-09-01', 9000000::numeric),
        (10, DATE '2026-10-01', 10000000::numeric),
        (20, DATE '2026-08-01', 4000000::numeric),
        (20, DATE '2026-10-01',  5500000::numeric)
    ) AS v(cua_hang_id, thang, tong_doanh_thu)
),
co_thang_truoc AS (
    SELECT
        cua_hang_id,
        thang,
        tong_doanh_thu,
        LAG(thang) OVER (
            PARTITION BY cua_hang_id ORDER BY thang
        ) AS thang_truoc,
        LAG(tong_doanh_thu) OVER (
            PARTITION BY cua_hang_id ORDER BY thang
        ) AS doanh_thu_truoc
    FROM doanh_thu_thang
)
SELECT
    cua_hang_id,
    thang,
    tong_doanh_thu,
    thang_truoc,
    doanh_thu_truoc,
    tong_doanh_thu - doanh_thu_truoc AS chenh_lech
FROM co_thang_truoc
ORDER BY cua_hang_id, thang;
~~~

For store 10, three consecutive months show +1,000,000 from 08→09 and +1,000,000 from 09→10. For store 20, `10/2026` is compared by `LAG` against **08/2026** because **no 09/2026 record exists**. To ensure true calendar "previous month", verify `thang_truoc = (thang - INTERVAL '1 month')::date` on month-start dates or generate a complete monthly calendar table.

## 18. Performance: sorting, partitioning, and indexing

`LAG`/`LEAD` generally require processing rows by **partition and order**. Performance can be affected by:

- Number of rows entering the window step;
- Number of partitions and size of the largest partition;
- Columns in `ORDER BY`, especially with multiple tiebreaker columns;
- Sort memory and potential temporary disk spills;
- Indexes, statistics, DBMS version, and execution plan.

### 18.1. Indexing by partition + order keys

For the query:

~~~sql
LAG(doanh_thu) OVER (
    PARTITION BY cua_hang_id
    ORDER BY ngay
)
~~~

a B-tree index on `(cua_hang_id, ngay)` can help in certain read plans. **Our practice table already has `PRIMARY KEY (cua_hang_id, ngay)`**, for which PostgreSQL creates a unique index automatically; do not add a duplicate index just because you are learning `LAG`.

On the events table, if frequently queried by `don_hang_id, thoi_diem, id`, consider:

~~~sql
CREATE INDEX idx_su_kien_don_win_thu_tu
ON su_kien_don_win (don_hang_id, thoi_diem, id);
~~~

Adding an index does not guarantee PostgreSQL will always use it: small tables may scan sequentially and sort faster; large tables require evaluating row count, selectivity, column count, and write overhead.

### 18.2. Do not use DISTINCT to "fix" LAG results

`LAG` preserves every source row. If you see multiple rows for the same store, that is usually **daily** or **event-level** granularity, not accidental duplication. `DISTINCT` can drop valid events or mask data that was not aggregated to the right grain.

### 18.3. Filter early enough without losing needed comparison history

Filtering `cua_hang_id` before window evaluation reduces partitions/rows processed when you only care about one store. However, filtering `ngay >= ...` before `LAG` deprives the first displayed date of its **preceding reference row**, as seen in Section 14.1.

When optimizing date-range queries, balance **limiting data read** against **retaining enough historical rows for the offset**. With a fixed max offset of 1 or 2, reading a small lookback margin before the start date can work, provided the implementation handles missing dates and partitions accurately.

### 18.4. Inspecting the plan with EXPLAIN

~~~sql
EXPLAIN
SELECT
    cua_hang_id,
    ngay,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win;
~~~

PostgreSQL may display operations such as `WindowAgg`, `Sort`, or an access path supplying the required order. For large queries, run `EXPLAIN (ANALYZE, BUFFERS)` in a safe environment to check actual row counts, timing, and resource usage, bearing in mind **`ANALYZE` actually executes the statement**. Our 11-row dataset is purely illustrative and does not represent production performance.

## 19. Differences across PostgreSQL, MySQL, SQL Server, and Oracle

These DBMSs support `LAG`/`LEAD` in modern versions, though you should consult documentation for the **exact server version** when porting code.

| Aspect | PostgreSQL | MySQL | SQL Server | Oracle Database |
| --- | --- | --- | --- | --- |
| `LAG(expr, offset, default)` | Yes | Yes in MySQL 8.0+ | Yes | Yes |
| `LEAD(expr, offset, default)` | Yes | Yes in MySQL 8.0+ | Yes | Yes |
| `OVER (PARTITION BY ... ORDER BY ...)` | Yes | Yes | Yes | Yes |
| `LAG`/`LEAD` skipping NULL via `IGNORE NULLS` | Syntax not supported | Do not assume implemented | Supported in SQL Server 2022+ | Supported |
| CTE to filter after window | `WITH ... SELECT` | `WITH ... SELECT` | `WITH ... SELECT` | `WITH ... SELECT` |
| `WINDOW w AS (...)` clause | Yes | Yes in applicable versions | Not standard across many SQL Server versions | Syntax/support varies by version; prefer inline `OVER (...)` for portability |
| Date/time arithmetic | `DATE - DATE` returns integer days | `DATEDIFF` and specific functions | `DATEDIFF`/`DATEDIFF_BIG` | `DATE` arithmetic, timestamp/interval per type |

### 19.1. Common syntax across engines

PostgreSQL:

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu, 1, 0) OVER (
        PARTITION BY cua_hang_id ORDER BY ngay
    ) AS lan_truoc
FROM doanh_thu_ngay_win;
~~~

MySQL 8.0+ (template on a similarly named table once created):

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LEAD(doanh_thu, 1, 0) OVER (
        PARTITION BY cua_hang_id ORDER BY ngay
    ) AS lan_sau
FROM doanh_thu_ngay_win;
~~~

SQL Server (template on a table using T-SQL data types/syntax):

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu, 1, 0) OVER (
        PARTITION BY cua_hang_id ORDER BY ngay
    ) AS lan_truoc
FROM dbo.doanh_thu_ngay;
~~~

Oracle (template on a hypothetical `DOANH_THU_NGAY` table):

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LEAD(doanh_thu, 1, 0) OVER (
        PARTITION BY cua_hang_id ORDER BY ngay
    ) AS lan_sau
FROM doanh_thu_ngay;
~~~

These examples show the similarity of the core syntax, and **do not imply** that the PostgreSQL table-creation scripts at the start of this lesson run verbatim on every DBMS.

### 19.2. ORDER BY must uniquely determine order

On any DBMS, if rows in the same partition have **duplicate `ORDER BY` keys**, preceding/following lookups depend on whichever order the engine happens to pick among peers. Thus a meaningful tiebreaker is a **correctness requirement**, not merely an optimization.

### 19.3. Return type and default value

`default` must be compatible with `expr`'s data type. For `NUMERIC` columns, use numeric literals; for `DATE` columns, valid date values; for `TEXT`, text labels. Implicit casting rules differ across PostgreSQL, MySQL, SQL Server, and Oracle, so add an explicit `CAST` whenever type conversion might be ambiguous.

### 19.4. Do not assume QUALIFY support

Some analytical engines provide a `QUALIFY` clause to filter **after** window functions are computed. Do not assume PostgreSQL, SQL Server, MySQL, and Oracle share `QUALIFY` syntax across versions. The **CTE + outer `SELECT` + `WHERE`** pattern is clear and highly portable for filtering `LAG`/`LEAD` outputs.

## 20. Common misconceptions

| Misconception | Why it is wrong | Correct understanding |
| --- | --- | --- |
| "LAG is always yesterday." | `LAG` steps back **one row**, regardless of missing dates. | Check `LAG(ngay)` or join a calendar table. |
| "LEAD is always tomorrow." | `LEAD` steps forward **one row** in `OVER` order. | Check the next row's date. |
| "No need for PARTITION BY since we already ORDER BY store." | One store's last row becomes the next store's "previous" row. | Partition by the comparison entity. |
| "Outermost ORDER BY sets previous/next row." | Window order is defined inside `OVER`. | Put `ORDER BY` in both places as needed. |
| "Two rows sharing a timestamp still have a fixed order." | The `ORDER BY` key does not define a unique order. | Add a valid tiebreaker column. |
| "OFFSET 2 means 2 days." | It means **2 row positions**. | Subtract dates when measuring calendar intervals. |
| "The default parameter replaces all NULLs." | It only applies when **no row exists at the offset**. | Distinguish missing rows from rows containing `NULL`. |
| "NULL revenue should just be treated as 0." | `NULL` may mean unknown or not yet updated. | Impute only per a confirmed data policy. |
| "LAG skips NULL by default." | PostgreSQL respects rows with `NULL`. | Use a dedicated pattern when needing the closest non-NULL value. |
| "LAG can be placed directly in WHERE." | Window functions are disallowed in same-level `WHERE` in PostgreSQL. | Compute in a CTE, filter in the outer `SELECT`. |
| "Filtering output dates before or after LAG gives the same result." | Pre-filtering drops reference rows for the first displayed date. | Keep history in the CTE, filter display dates outside. |
| "LAG drops or collapses rows." | `LAG` does not group rows. | Use `GROUP BY` or separate window aggregates to summarize. |
| "LAG uses a one-row window frame." | In PostgreSQL, `LAG` relies on partition offset. | Frames apply primarily to functions like `SUM`/`LAST_VALUE`. |
| "Dividing by 0 previous revenue should return 100%." | The standard ratio is mathematically undefined. | Use `NULLIF`, explicit labels, or business rules. |
| "Adding an index makes every window query fast." | Sorting, partitioning, row count, plan, and data still matter. | Check `EXPLAIN` and measure real workloads. |

## 21. Practice exercises with solutions

Exercises use `doanh_thu_ngay_win` from Section 2 or `su_kien_don_win` from Section 12. Identify the **partition**, **order**, **offset**, and **`NULL` semantics** before reading each answer.

### Exercise 1. Previous recorded revenue per store

**Requirement:** return store ID, date, revenue, and the previously recorded revenue for the **same store**.

**Solution:**

~~~sql
SELECT
    cua_hang_id,
    ngay,
    doanh_thu,
    LAG(doanh_thu) OVER (
        PARTITION BY cua_hang_id
        ORDER BY ngay
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

Each store's first day has `doanh_thu_truoc = NULL`; total remains **11 rows**.

### Exercise 2. What happens if PARTITION BY is omitted?

~~~sql
SELECT
    cua_hang_id, ngay,
    LAG(doanh_thu) OVER (
        ORDER BY cua_hang_id, ngay
    ) AS doanh_thu_truoc
FROM doanh_thu_ngay_win
ORDER BY cua_hang_id, ngay;
~~~

**Question:** What is `doanh_thu_truoc` for store 20 on 01/10? Is it semantically valid?

**Solution:** The value is **800,000**, store 10's revenue on 07/10, because that row immediately precedes it under global `ORDER BY cua_hang_id, ngay`. It is **wrong** for per-store comparison. Fix with `PARTITION BY cua_hang_id ORDER BY ngay`.

### Exercise 3. LAG with offset 2

**Requirement:** for store 10 on 04/10, what does `LAG(doanh_thu, 2)` return?

**Solution:** **1,000,000**, because two rows before 04/10 is 01/10. Not 02/10's value and not "two calendar days ago"; the offset counts **two row positions**.

### Exercise 4. Does default replace a preceding row's NULL?

~~~sql
SELECT
    ngay,
    LAG(doanh_thu, 1, -1) OVER (
        ORDER BY ngay
    ) AS gia_tri
FROM doanh_thu_ngay_win
WHERE cua_hang_id = 10
ORDER BY ngay;
~~~

**Question:** What do 01/10 and 06/10 return?

**Solution:** 01/10 returns **`-1`** because no preceding row exists. 06/10 returns **`NULL`** because the preceding row 05/10 **exists** with `doanh_thu IS NULL`. Default only handles **non-existent neighbor rows**.

### Exercise 5. Calculate absolute revenue change

**Requirement:** calculate `doanh_thu - doanh_thu_truoc` for each store.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT
    cua_hang_id,
    ngay,
    doanh_thu - doanh_thu_truoc AS chenh_lech
FROM x
ORDER BY cua_hang_id, ngay;
~~~

Store 10 on 02/10 is **+300,000**, on 04/10 is **-400,000**; store 20 on 04/10 is **0**.

### Exercise 6. Calculate percentage change without dividing by zero

**Requirement:** growth rate between consecutive records for store 10, rounded to two decimal places.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        ngay,
        doanh_thu,
        LAG(doanh_thu) OVER (ORDER BY ngay) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
    WHERE cua_hang_id = 10
)
SELECT
    ngay,
    ROUND(
        (doanh_thu - doanh_thu_truoc) * 100.0
        / NULLIF(doanh_thu_truoc, 0),
        2
    ) AS ty_le_pct
FROM x
ORDER BY ngay;
~~~

02/10 is **+30.00%**, 04/10 is roughly **-30.77%**, 07/10 is **`NULL`** due to the zero denominator. Never treat `NULL` as 0% without an explicit reporting rule.

### Exercise 7. Preceding row is not necessarily yesterday

**Question:** What is `LAG(ngay)` for store 10 on 04/10? If you strictly want the difference against **yesterday**, should you use it as-is?

**Solution:** `LAG(ngay)` is **02/10** because there is no 03/10 record. Only compute the change against yesterday when `ngay_truoc = ngay - 1`, or build a full calendar and define how missing days are handled.

### Exercise 8. Find revenue increases

**Requirement:** list only days whose revenue increased over the same store's previously recorded day.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        cua_hang_id,
        ngay,
        doanh_thu,
        LAG(doanh_thu) OVER (
            PARTITION BY cua_hang_id ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
)
SELECT cua_hang_id, ngay, doanh_thu
FROM x
WHERE doanh_thu > doanh_thu_truoc
ORDER BY cua_hang_id, ngay;
~~~

Result has **4 rows**: store 10 on 02/10 and 07/10; store 20 on 03/10 and 07/10. Do not write `LAG` directly inside a same-level `WHERE`.

### Exercise 9. Filtering before vs after LAG

**Requirement:** display store 10's revenue only from 04/10 onward, yet 04/10 must still know the previous record from 02/10.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        ngay,
        doanh_thu,
        LAG(doanh_thu) OVER (
            ORDER BY ngay
        ) AS doanh_thu_truoc
    FROM doanh_thu_ngay_win
    WHERE cua_hang_id = 10
)
SELECT *
FROM x
WHERE ngay >= DATE '2026-10-04'
ORDER BY ngay;
~~~

Place the date condition **after the CTE** so `LAG` can see rows prior to 04/10; previous revenue for 04/10 is **1,300,000**.

### Exercise 10. Previous and next status

**Requirement:** each event of order 101 has a previous status column and a next status column.

**Solution:**

~~~sql
SELECT
    id,
    trang_thai,
    LAG(trang_thai) OVER (
        PARTITION BY don_hang_id
        ORDER BY thoi_diem, id
    ) AS trang_thai_truoc,
    LEAD(trang_thai) OVER (
        PARTITION BY don_hang_id
        ORDER BY thoi_diem, id
    ) AS trang_thai_sau
FROM su_kien_don_win
WHERE don_hang_id = 101
ORDER BY thoi_diem, id;
~~~

Order 101 follows **MOI → XAC_NHAN → DANG_GIAO → HOAN_TAT**. The `id` column breaks the tie between the two 09:00 events per the sample dataset's convention.

### Exercise 11. Detecting state transitions

**Requirement:** retrieve only events whose status differs from the immediately preceding event, excluding each order's initial event.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        *,
        LAG(id) OVER (
            PARTITION BY don_hang_id ORDER BY thoi_diem, id
        ) AS id_truoc,
        LAG(trang_thai) OVER (
            PARTITION BY don_hang_id ORDER BY thoi_diem, id
        ) AS trang_thai_truoc
    FROM su_kien_don_win
)
SELECT don_hang_id, id, trang_thai_truoc, trang_thai
FROM x
WHERE id_truoc IS NOT NULL
  AND trang_thai IS DISTINCT FROM trang_thai_truoc
ORDER BY don_hang_id, id;
~~~

There are **4 state transitions** in the sample dataset. `IS DISTINCT FROM` is PostgreSQL's null-safe comparison operator.

### Exercise 12. Time until the next event

**Requirement:** calculate the elapsed time from each event to the next event of the **same order**.

**Solution:**

~~~sql
SELECT
    don_hang_id,
    id,
    LEAD(thoi_diem) OVER (
        PARTITION BY don_hang_id
        ORDER BY thoi_diem, id
    ) - thoi_diem AS khoang_cho
FROM su_kien_don_win
ORDER BY don_hang_id, thoi_diem, id;
~~~

The result is an `INTERVAL` in PostgreSQL. On each order's final event, `khoang_cho = NULL`; from event 2 to event 3 of order 101 it is **0** due to identical timestamps.

### Exercise 13. Respect NULL or skip NULL?

**Requirement:** for store 10 on 06/10, find the **most recent non-NULL revenue prior to that date**. What does plain `LAG(doanh_thu)` return? What is the desired value?

**Solution:** `LAG(doanh_thu)` returns **`NULL`** because 05/10 has a record with `NULL` revenue. The closest non-NULL value is **900,000** from 04/10. You can use a correlated subquery with `d2.doanh_thu IS NOT NULL AND d2.ngay < d.ngay ORDER BY d2.ngay DESC LIMIT 1` as in Section 13. Do not add `IGNORE NULLS` in PostgreSQL because that syntax is not supported for `LAG`.

### Exercise 14. One row per day before comparing

**Requirement:** the `giao_dich` source has multiple transactions per store on a single day. What step is needed before comparing **daily total revenues** with `LAG`?

**Solution:** You must **aggregate `SUM(so_tien)` by `cua_hang_id` and date** before applying `LAG` to the aggregated result. Using `LAG` directly on individual transactions compares the **previous transaction**, not the **previous day**. Create a `doanh_thu_theo_ngay` CTE as shown in Section 14.2.

### Exercise 15. Ordering tied timestamps

Two events for the same order have `thoi_diem = '2026-10-01 09:00:00+07'`. Why is `ORDER BY thoi_diem` alone insufficient for `LAG`/`LEAD`?

**Solution:** The two rows **tie on the sort key**, so timestamp alone provides no deterministic order between them. Add a meaningful column such as `id` or `thu_tu_su_kien`. If business order differs from ID order, use the actual business sequence column rather than forcing a technical ID order.

## 22. Quick reference table

| Question | SQL pattern | What must be verified |
| --- | --- | --- |
| Previous row's value | `LAG(x) OVER (... ORDER BY ...)` | Partition and ordering |
| Next row's value | `LEAD(x) OVER (... ORDER BY ...)` | Partition and ordering |
| Value two records away | `LAG(x, 2)` or `LEAD(x, 2)` | Offset is row count, not elapsed time |
| Default when no row exists | `LAG(x, 1, mac_dinh)` | Does not replace `NULL` on an existing row |
| Difference from previous record | `x - LAG(x) OVER (...)` or CTE | `NULL`s and chronological order |
| Growth rate | `(x - x_truoc) / NULLIF(x_truoc, 0)` | Zero denominator, numeric types, reporting rules |
| Only rows that increased | CTE builds `x_truoc`, outer `WHERE x > x_truoc` | Never put window functions directly in `WHERE` |
| Time until next event | `LEAD(thoi_diem) ... - thoi_diem` | Timestamp, time zone, tiebreaker |
| Strictly yesterday comparison | `LAG(ngay)` + 1-day gap check | Do not assume previous row equals yesterday |
| Closest non-NULL value | Correlated subquery, or `IGNORE NULLS` where supported | DBMS `NULL` behavior |
| Separate series per customer/store | `PARTITION BY ma_doi_tuong` | Complete grouping key to avoid mixing data |
| Daily/monthly total comparison | `GROUP BY` first, `LAG` second | Source grain must be right |
| Consecutive status runs | `LAG` change flag + running `SUM` | Intermediate CTE and deterministic ordering |
| Optimizing `LAG`/`LEAD` | Suitable index, `EXPLAIN`, filters | Do not drop historical rows needed for comparison |

## 23. Conclusion

`LAG` and `LEAD` let you compare **multiple rows within an ordered sequence** without self-joining a table. They are widely used in revenue analysis, inventory tracking, state transitions, price histories, interval measurement, and growth reporting.

Check these key points whenever writing a query:

1. **What does each row represent?** A transaction, a day, a month, or an event? If comparing daily totals, aggregate to one row per day first.
2. **Which rows may be compared with one another?** Set `PARTITION BY` accurately by customer, store, product, or business entity.
3. **Which field defines "before/after"?** Specify `ORDER BY` inside `OVER`, adding a tiebreaker whenever rows can tie.
4. **What unit does offset measure?** It counts **rows**; never assume it means days, months, or duration.
5. **Does a row exist with `NULL`, or is there no row at all?** The default argument of `LAG`/`LEAD` only handles the missing-row case.
6. **What if the previous value is 0 or missing?** Use `NULLIF`, `CASE`, and explicit data-handling rules before computing differences or ratios.
7. **Should you filter computed results or filter inputs beforehand?** CTEs separate the two stages so you do not accidentally drop reference rows.

**Key takeaway:** `LAG` and `LEAD` do not understand business concepts like "yesterday", "last valid value", or "true prior state" unless the author **defines the right grain, partition, ordering, and missing-data policy**. Once those four elements are clear, both functions become concise, powerful tools for turning row-level records into insights about **row-to-row change**.

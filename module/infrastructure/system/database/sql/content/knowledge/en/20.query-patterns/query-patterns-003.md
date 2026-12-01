# Running Totals, Moving Averages, and Contribution Percentages in SQL

In operational reporting, a single standalone number is often insufficient to answer a business question. The daily total for Oct 8 is 400, but what matters may be **how much has accumulated up to that day**, **whether the recent three-day trend is rising or falling**, or **what percentage the Books category contributes to the entire period**.

Three commonly used query patterns are:

1. **Running total (cumulative sum)**: accumulating data according to an ordering, typically time.
2. **Moving/rolling average**: taking the average of a sliding window of consecutive observations to track trends.
3. **Contribution percentage (share of total)**: comparing the value of a row or group against the total of a reference set.

They are typically built using `SUM`, `AVG`, `GROUP BY`, and **window functions** with `OVER`, `PARTITION BY`, `ORDER BY`, `ROWS`, or `RANGE`. What matters is not just memorizing syntax, but accurately defining the **unit of analysis** (transaction, day, category), the **denominator**, and the **meaning of missing data**.

This lesson belongs to the **Query Patterns** chapter of the **Database SQL** module. All hands-on examples use **PostgreSQL** and a test dataset you can create from scratch. Selected dialect differences across DBMSs are covered at the end.

## 1. Visualizing All Three Metrics on the Same Sequence of Days

Suppose the recorded amounts across ten days are:

| Day in Oct 2026 | Daily Total |
|---|---:|
| 10/01 | 180 |
| 10/02 | 290 |
| 10/03 | 180 |
| 10/04 | 250 |
| 10/05 | 100 |
| 10/06 | 300 |
| 10/07 | 0 |
| 10/08 | 400 |
| 10/09 | 200 |
| 10/10 | 100 |

The full-period total is **2,000**.

### 1.1. Running Total

On the third day:

\[
180+290+180=650
\]

On the sixth day:

\[
180+290+180+250+100+300=1300
\]

A running total answers: **“Up through the end of this day, how much has been recorded in total?”**

### 1.2. Three-Day Moving Average

On 10/04, take 10/02, 10/03, and 10/04:

\[
\frac{290+180+250}{3}=240
\]

On 10/08, take 10/06, 10/07, and 10/08:

\[
\frac{300+0+400}{3}\approx233.33
\]

A moving average answers: **“Within a recent time frame or number of observations, what is the typical level?”**

### 1.3. Contribution Percentage

10/08 has a total of 400 out of the period total 2,000:

\[
\frac{400}{2000}\times100=20\%
\]

If the Books group has a total of 900 out of 2,000:

\[
\frac{900}{2000}\times100=45\%
\]

Contribution percentage answers: **“How much of the reference total does this part account for?”**

A single value can be divided by the **monthly total**, **regional total**, **daily total**, or **category total**. Without specifying the denominator, the same amount can yield multiple percentages that are all arithmetically valid yet carry different business meanings.

## 2. Core SQL Formulas

Suppose you already have a dataset with **one row per day**, with columns `ngay` and `tong_ngay`:

~~~sql
SELECT
    ngay,
    tong_ngay,

    SUM(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke,

    AVG(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS trung_binh_3_hang,

    100.0 * tong_ngay
    / NULLIF(SUM(tong_ngay) OVER (), 0)
        AS ty_le_dong_gop

FROM bang_tong_theo_ngay
ORDER BY ngay;
~~~

`bang_tong_theo_ngay` here is an **illustrative source name**. Section 5 builds the corresponding source via a CTE from the practice data.

The three formulas use three scopes:

| Metric | Calculation Scope | Key Consideration |
|---|---|---|
| Running total | From start of ordering to current row | Requires explicit `ORDER BY` and appropriate frame |
| Three-row moving average | Current row plus up to two preceding rows | `ROWS` counts **rows**, not necessarily calendar days |
| Full-period contribution percentage | Row value / total over the entire set | `OVER ()` has no partition; handle zero denominators |

With multiple categories, add `PARTITION BY nhom` to the relevant functions so each category is computed independently.

## 3. Preparing the Practice Dataset

We have a small system with four product groups: **Books** (`SACH`), **Stationery** (`VPP`), **Accessories** (`PHU_KIEN`), and **Services** (`DICH_VU`). The Services group currently has no transactions, illustrating an existing category with zero activity.

**Environment:** PostgreSQL, test database, within a single session. All tables are `TEMP TABLE`s, not permanent business objects. If your SQL client opens a new connection, recreate the temporary tables.

### 3.1. Category Table

~~~sql
CREATE TEMP TABLE pt_nhom (
    ma_nhom VARCHAR(20) PRIMARY KEY,
    ten_nhom VARCHAR(100) NOT NULL,
    thu_tu INTEGER NOT NULL UNIQUE
);

INSERT INTO pt_nhom (ma_nhom, ten_nhom, thu_tu) VALUES
    ('SACH',      'Books',            1),
    ('VPP',       'Stationery',       2),
    ('PHU_KIEN',  'Accessories',      3),
    ('DICH_VU',   'Services',         4);
~~~

### 3.2. Transactions Table

~~~sql
CREATE TEMP TABLE pt_giao_dich (
    id INTEGER PRIMARY KEY,
    ngay DATE NOT NULL,
    ma_nhom VARCHAR(20) NOT NULL
        REFERENCES pt_nhom(ma_nhom),
    so_tien NUMERIC(12,2)
        CHECK (so_tien >= 0)
);
~~~

One row represents **one transaction**, not one day. A day can have multiple rows; a category can also have multiple transactions on the same day.

The `so_tien` column allows `NULL`. In this lesson, we assume:

- `so_tien > 0`: a recorded positive amount.
- `so_tien = 0`: a transaction with a known amount of zero.
- `so_tien IS NULL`: a transaction exists, but its amount is **unknown**.

This is a sample data convention. In real systems, never treat every `NULL` as zero without a business rule authorizing it.

### 3.3. Loading Books Data

~~~sql
INSERT INTO pt_giao_dich (id, ngay, ma_nhom, so_tien) VALUES
    (101, DATE '2026-10-01', 'SACH', 100),
    (102, DATE '2026-10-02', 'SACH', 200),
    (103, DATE '2026-10-02', 'SACH', 50),
    (104, DATE '2026-10-04', 'SACH', 150),
    (105, DATE '2026-10-05', 'SACH', NULL),
    (106, DATE '2026-10-07', 'SACH', 0),
    (107, DATE '2026-10-08', 'SACH', 300),
    (108, DATE '2026-10-10', 'SACH', 100);
~~~

Books has **8 transactions**, of which **7 have amount values**, totaling:

\[
100+200+50+150+0+300+100=900
\]

Transactions 102 and 103 share the date 10/02. Transaction 105 has a `NULL` amount; transaction 106 has an amount of 0.

### 3.4. Loading Stationery Data

~~~sql
INSERT INTO pt_giao_dich (id, ngay, ma_nhom, so_tien) VALUES
    (201, DATE '2026-10-01', 'VPP', 80),
    (202, DATE '2026-10-03', 'VPP', 120),
    (203, DATE '2026-10-04', 'VPP', 100),
    (204, DATE '2026-10-06', 'VPP', 200),
    (205, DATE '2026-10-08', 'VPP', 100),
    (206, DATE '2026-10-09', 'VPP', NULL),
    (207, DATE '2026-10-10', 'VPP', 0);
~~~

Stationery has **7 transactions**, **6 non-NULL amount values**, totaling:

\[
80+120+100+200+100+0=600
\]

### 3.5. Loading Accessories Data

~~~sql
INSERT INTO pt_giao_dich (id, ngay, ma_nhom, so_tien) VALUES
    (301, DATE '2026-10-02', 'PHU_KIEN', 40),
    (302, DATE '2026-10-03', 'PHU_KIEN', 60),
    (303, DATE '2026-10-05', 'PHU_KIEN', 100),
    (304, DATE '2026-10-06', 'PHU_KIEN', 100),
    (305, DATE '2026-10-09', 'PHU_KIEN', 200),
    (306, DATE '2026-10-10', 'PHU_KIEN', NULL);
~~~

Accessories has **6 transactions**, **5 non-NULL amount values**, totaling:

\[
40+60+100+100+200=500
\]

There are no `INSERT` rows for Services.

### 3.6. Checking Counts and Totals by Group

~~~sql
SELECT
    n.ma_nhom,
    n.ten_nhom,
    COUNT(g.id) AS so_giao_dich,
    COUNT(g.so_tien) AS so_co_tien,
    SUM(g.so_tien) AS tong_chua_thay_null,
    COALESCE(SUM(g.so_tien), 0) AS tong_hien_thi
FROM pt_nhom AS n
LEFT JOIN pt_giao_dich AS g
    ON g.ma_nhom = n.ma_nhom
GROUP BY n.ma_nhom, n.ten_nhom, n.thu_tu
ORDER BY n.thu_tu;
~~~

Result:

| Group | Transactions | With Amount | Raw SUM | Display Total |
|---|---:|---:|---:|---:|
| Books | 8 | 7 | 900 | 900 |
| Stationery | 7 | 6 | 600 | 600 |
| Accessories | 6 | 5 | 500 | 500 |
| Services | 0 | 0 | NULL | 0 |

Across all transactions there are **21 rows**, **18 non-NULL amount values**, and **2,000 monetary units**. The Services group is preserved by `LEFT JOIN`. Use `COUNT(g.id)` rather than `COUNT(*)` because a group with no transactions still has a left-side row preserved, yet has zero actual transactions to count.

## 4. Determining the Data Grain Before Computing Metrics

This decision matters more than the `OVER` syntax itself.

| Requirement | Row Grain Needed Before Calculation |
|---|---|
| Running total after **each transaction** | One row/transaction, ordered by date + ID |
| Running total through **end of each day** | One row/day, with daily transactions already summed |
| Average of **last three transactions** | One row/transaction, `ROWS 2 PRECEDING` |
| Average of **last three days** | One row/day, with full calendar dates if measuring three consecutive days |
| Share of **one transaction** in group total | One row/transaction plus group total via window |
| Share of **one category** in period total | One row/category after `GROUP BY` |
| Share of **one category within each day** | One row/category/day, summed across categories per day |
| **Cumulative** share against period total | One row/day, running total and period total |

If you want one row per day yet the query still has multiple transactions for a single day, `AVG` and `SUM` operate on **transaction rows**, not automatically treating a day as one observation unit. This is the root cause of many reports whose SQL runs cleanly yet computes the wrong business metric.

## 5. Creating a One-Row-per-Day Source with GROUP BY

Before computing daily running totals and averages, aggregate transactions:

~~~sql
SELECT
    ngay,
    COUNT(*) AS so_giao_dich,
    COUNT(so_tien) AS so_co_tien,
    SUM(so_tien) AS tong_ngay_chua_thay_null,
    COALESCE(SUM(so_tien), 0) AS tong_ngay
FROM pt_giao_dich
GROUP BY ngay
ORDER BY ngay;
~~~

Result:

| Date | Transactions | With Amount | Daily Total |
|---|---:|---:|---:|
| 2026-10-01 | 2 | 2 | 180 |
| 2026-10-02 | 3 | 3 | 290 |
| 2026-10-03 | 2 | 2 | 180 |
| 2026-10-04 | 2 | 2 | 250 |
| 2026-10-05 | 2 | 1 | 100 |
| 2026-10-06 | 2 | 2 | 300 |
| 2026-10-07 | 1 | 1 | 0 |
| 2026-10-08 | 2 | 2 | 400 |
| 2026-10-09 | 2 | 1 | 200 |
| 2026-10-10 | 3 | 2 | 100 |

Verify total:

\[
180+290+180+250+100+300+0+400+200+100=2000
\]

### 5.1. Having Transactions Differs from Having Amounts

10/05 has two transactions, yet only Accessories transaction 303 has amount 100; Books transaction 105 has `NULL` amount. Similarly, 10/09 has one Stationery transaction with `NULL` amount and one Accessories transaction with amount 200.

On those days, `SUM` still sees at least one non-NULL value, so the result is not NULL. However, when aggregating by **category/day**, some combinations have transactions whose `so_tien` are all NULL. We keep count columns to distinguish these in Section 11.

### 5.2. Days Without Transactions Do Not Appear Automatically

The table above only covers 10/01–10/10. If a report also requires **10/11 and 10/12**, `GROUP BY` does not synthesize those two days. A moving average over the returned rows is then an **average of days with records**, not necessarily an average over calendar days.

When a full calendar is required, generate the date series and `LEFT JOIN` to the data; details are in Section 10.

## 6. Pattern 1: Daily Running Total

Self-contained PostgreSQL query from `pt_giao_dich`:

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    ngay,
    tong_ngay,
    SUM(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke
FROM theo_ngay
ORDER BY ngay;
~~~

Result:

| Date | Daily Total | Running Total |
|---|---:|---:|
| 10/01 | 180 | 180 |
| 10/02 | 290 | 470 |
| 10/03 | 180 | 650 |
| 10/04 | 250 | 900 |
| 10/05 | 100 | 1000 |
| 10/06 | 300 | 1300 |
| 10/07 | 0 | 1300 |
| 10/08 | 400 | 1700 |
| 10/09 | 200 | 1900 |
| 10/10 | 100 | 2000 |

### 6.1. Reading Each Part of the SQL

~~~sql
SUM(tong_ngay) OVER (
    ORDER BY ngay
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
~~~

- `SUM(tong_ngay)` sums the daily totals.
- `OVER` indicates a window aggregate, keeping one row per day.
- `ORDER BY ngay` orders the days for accumulation.
- `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` spans from the first row to the current row.
- Without `PARTITION BY`, the running total runs across **all categories** in the daily dataset.

The running total does not increase after 10/07 because that day's total is 0, yet **a row for 10/07 still exists**.

### 6.2. Why Aggregate by Day First?

The source table has three transactions on 10/02. Computing the cumulative total directly per transaction would yield **three checkpoints within 10/02**, rather than one end-of-day total.

The `theo_ngay` CTE establishes the exact grain: **one row = one day**. Then the window cleanly expresses “through the end of each day”.

### 6.3. No Need for Another GROUP BY in the Outer Query

`GROUP BY ngay` is already inside the CTE. When the outer query runs `SUM(tong_ngay) OVER (...)`, it does not collapse the daily rows. The SQL returns **10 rows**, each representing one day.

Replacing the window with `SUM(tong_ngay)` without `OVER` and without grouping by day would produce **a single total row of 2000**, losing the cumulative series.

## 7. Running Total per Transaction

If the problem requires a **running total after each transaction**, skip the daily `GROUP BY` and use date + ID for a deterministic order:

~~~sql
SELECT
    id,
    ngay,
    ma_nhom,
    so_tien,
    SUM(so_tien) OVER (
        ORDER BY ngay, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_sau_giao_dich
FROM pt_giao_dich
ORDER BY ngay, id;
~~~

First few rows:

| id | Date | Group | Amount | Running Total After Transaction |
|---:|---|---|---:|---:|
| 101 | 10/01 | SACH | 100 | 100 |
| 201 | 10/01 | VPP | 80 | 180 |
| 102 | 10/02 | SACH | 200 | 380 |
| 103 | 10/02 | SACH | 50 | 430 |
| 301 | 10/02 | PHU_KIEN | 40 | 470 |
| 202 | 10/03 | VPP | 120 | 590 |
| 302 | 10/03 | PHU_KIEN | 60 | 650 |

### 7.1. ORDER BY Must Include a Tie-Breaker

10/02 has three transactions. If you only write:

~~~sql
SUM(so_tien) OVER (
    ORDER BY ngay
)
~~~

transactions on the **same day** are *peers* under `ORDER BY`. In PostgreSQL window aggregates with the default frame when `ORDER BY` is present, same-day rows are included **simultaneously** in the running total. All three transactions on 10/02 would show the end-of-day total of 470.

That matches an **end-of-day total** requirement, but differs from **after each transaction**.

### 7.2. Default Frame: RANGE and Peer Rows

In PostgreSQL, for a window aggregate with `ORDER BY` and no explicit frame clause, the default frame is equivalent to:

~~~sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

In `RANGE` mode, `CURRENT ROW` includes **all peers sharing the same `ORDER BY` key**, so with `ORDER BY ngay`, same-day transactions are treated as one group at the frame boundary.

For an explicit per-transaction running total, use:

~~~sql
ORDER BY ngay, id
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

Because `id` is the primary key, `(ngay, id)` uniquely orders every transaction. `ROWS` accurately expresses summing by **row position**, not by date group.

### 7.3. Why Can a Running Total Stay Unchanged on NULL?

If a transaction has `so_tien = NULL`, `SUM` ignores that value. When preceding rows in the frame already had non-NULL amounts, the cumulative sum stays unchanged. However, if all values in the frame so far are NULL, `SUM` returns NULL.

If the report also wants to show the **cumulative transaction count**, add another window:

~~~sql
SELECT
    id,
    ngay,
    so_tien,
    COUNT(*) OVER (
        ORDER BY ngay, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS so_giao_dich_luy_ke,
    COUNT(so_tien) OVER (
        ORDER BY ngay, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS so_co_tien_luy_ke,
    SUM(so_tien) OVER (
        ORDER BY ngay, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_tien_luy_ke
FROM pt_giao_dich
ORDER BY ngay, id;
~~~

`COUNT(*)` and `COUNT(so_tien)` distinguish rows encountered from values that actually contributed to the sum.

## 8. Running Total per Category

If you want **Books to accumulate from 0 separately and Stationery from 0 separately**, add `PARTITION BY ma_nhom`:

~~~sql
SELECT
    id,
    ma_nhom,
    ngay,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY ma_nhom
        ORDER BY ngay, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke_trong_nhom
FROM pt_giao_dich
ORDER BY ma_nhom, ngay, id;
~~~

For Books:

| id | Date | Amount | Books Cumulative |
|---:|---|---:|---:|
| 101 | 10/01 | 100 | 100 |
| 102 | 10/02 | 200 | 300 |
| 103 | 10/02 | 50 | 350 |
| 104 | 10/04 | 150 | 500 |
| 105 | 10/05 | NULL | 500 |
| 106 | 10/07 | 0 | 500 |
| 107 | 10/08 | 300 | 800 |
| 108 | 10/10 | 100 | 900 |

For Stationery, the ending running total is **600**; for Accessories it is **500**.

### 8.1. PARTITION BY Does Not Collapse Transactions

`PARTITION BY ma_nhom` only divides the computation scope. The number of returned rows remains **21 transactions**, not three group summary rows.

If you want **one row per category**, you need `GROUP BY ma_nhom`; if you want one row per **category and day**, you need `GROUP BY ma_nhom, ngay` before applying the window.

### 8.2. What If a Category Has No Transactions?

Services exists in `pt_nhom` with no rows in `pt_giao_dich`. A `SELECT` starting from the transactions table as above **does not generate a Services row**. If the report must display inactive groups too, start from the category table with `LEFT JOIN`, or build a **date × category grid** as in Section 11.

## 9. Row-Based Moving Average

To take the **average of the current observation and the two immediately preceding ones**, use:

~~~sql
AVG(gia_tri) OVER (
    ORDER BY thu_tu
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
~~~

`ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` means **at most three rows**: the current row plus the two preceding rows. It does not automatically mean “three calendar days” if dates repeat or are missing.

### 9.1. Three-Row Moving Average on Daily Totals

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    ngay,
    tong_ngay,
    ROUND(
        AVG(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS trung_binh_3_hang
FROM theo_ngay
ORDER BY ngay;
~~~

Result:

| Date | Daily Total | 3-Row Moving Average |
|---|---:|---:|
| 10/01 | 180 | 180.00 |
| 10/02 | 290 | 235.00 |
| 10/03 | 180 | 216.67 |
| 10/04 | 250 | 240.00 |
| 10/05 | 100 | 176.67 |
| 10/06 | 300 | 216.67 |
| 10/07 | 0 | 133.33 |
| 10/08 | 400 | 233.33 |
| 10/09 | 200 | 200.00 |
| 10/10 | 100 | 233.33 |

### 9.2. Why Do the First Two Days Divide by 1 or 2?

On 10/01, there are no two prior days in the dataset → the frame contains only one row → AVG is 180.

On 10/02, the frame has two rows:

\[
(180+290)/2=235
\]

From 10/03 onward in this contiguous ten-day series, the frame normally has three rows.

**`AVG` does not automatically divide by 3 on initial frames with fewer than three rows.** If the business strictly requires a **full three-day** average, choose a policy: omit the metric for the first two days, load historical prior-period days, or explicitly assume prior days had value 0. Those are three distinct decisions.

### 9.3. Tracking the Row Count in the Frame

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    ngay,
    tong_ngay,
    COUNT(*) OVER (
        ORDER BY ngay
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS so_ngay_trong_frame,
    ROUND(
        AVG(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS tb_3_hang
FROM theo_ngay
ORDER BY ngay;
~~~

`so_ngay_trong_frame` is 1, then 2, and then 3 from the third day onward in the sample data.

### 9.4. Showing the Average Only When Three Rows Are Present

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
),
co_frame AS (
    SELECT
        ngay,
        tong_ngay,
        COUNT(*) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS so_ngay,
        AVG(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS tb_3_hang
    FROM theo_ngay
)
SELECT
    ngay,
    tong_ngay,
    CASE WHEN so_ngay = 3 THEN ROUND(tb_3_hang, 2)
         ELSE NULL END AS trung_binh_du_3_ngay
FROM co_frame
ORDER BY ngay;
~~~

For the first two days, the average is NULL to indicate **fewer than three observations**. From 10/03 onward, results match Section 9.1.

## 10. Last Three Rows Are Not Always Last Three Calendar Days

Suppose a table only has rows for 10/01, 10/02, and 10/04. On 10/04:

- `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` includes **10/01, 10/02, and 10/04**.
- The **three-day calendar window ending 10/04** is **10/02, 10/03, 10/04**, excluding 10/01.

If 10/03 has no row, those two windows differ.

### 10.1. PostgreSQL RANGE by Time Interval

With one row per day and an appropriate timestamp column:

~~~sql
AVG(tong_ngay) OVER (
    ORDER BY ngay::TIMESTAMP
    RANGE BETWEEN INTERVAL '2 days' PRECEDING
              AND CURRENT ROW
)
~~~

In PostgreSQL, this considers rows whose timestamp falls within **two days before up through the current day** by value, rather than blindly taking the two preceding rows regardless of calendar gaps.

For example, with only 10/01, 10/02, and 10/04: 10/04 averages only the **10/02 and 10/04** rows in the two-day lookback; 10/03 is not synthesized if missing from the source.

**Time-based `RANGE` does not fabricate missing days.** It only selects rows **that exist** within the interval.

### 10.2. RANGE and ROWS Handle Duplicate Dates Differently

If input is still raw transactions, a single day may have multiple rows:

- `ROWS 2 PRECEDING` takes at most **three transactions**.
- `RANGE INTERVAL '2 days' PRECEDING` can include **all transactions across three calendar days** in the range, varying in row count by daily volume.

To compute the **average of daily totals**, **aggregate by day first**, then apply either approach with a clearly defined time scope.

### 10.3. To Make ROWS Equal Exactly Three Consecutive Days, Generate a Full Calendar

If the report defines “no transactions” as **daily revenue = 0**, generate one row for every calendar day in the period before taking `ROWS`. When every calendar day has exactly one row, `ROWS 2 PRECEDING` corresponds to **at most three consecutive days**.

If data is absent because **the source system has not yet delivered figures**, never assume it is 0 without verification. That case requires preserving missing-data status or applying an explicit rule.

## 11. Generating a Full Calendar and Distinguishing Empty Days, All-NULL Days, and Zero Days

PostgreSQL provides `generate_series` to build a date sequence. Consider **10/01 through 10/12/2026**, which has 12 days.

### 11.1. Generating the Date List

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01 00:00:00',
        TIMESTAMP '2026-10-12 00:00:00',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
)
SELECT ngay
FROM lich
ORDER BY ngay;
~~~

The result has **12 days**, where 10/11 and 10/12 have no transactions in the source table.

### 11.2. LEFT JOIN Calendar to Transactions

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01 00:00:00',
        TIMESTAMP '2026-10-12 00:00:00',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
),
theo_ngay AS (
    SELECT
        lich.ngay,
        COUNT(gd.id) AS so_giao_dich,
        COUNT(gd.so_tien) AS so_co_tien,
        SUM(gd.so_tien) AS tong_raw,
        COALESCE(SUM(gd.so_tien), 0) AS tong_hien_thi
    FROM lich
    LEFT JOIN pt_giao_dich AS gd
        ON gd.ngay = lich.ngay
    GROUP BY lich.ngay
)
SELECT *
FROM theo_ngay
ORDER BY ngay;
~~~

Last few rows:

| Date | so_giao_dich | so_co_tien | tong_raw | tong_hien_thi |
|---|---:|---:|---|---:|
| 10/10 | 3 | 2 | 100 | 100 |
| 10/11 | 0 | 0 | NULL | 0 |
| 10/12 | 0 | 0 | NULL | 0 |

**`COUNT(gd.id)` rather than `COUNT(*)`** counts actual transactions, because `LEFT JOIN` retains a calendar row even when there are no matching transactions.

### 11.3. Creating a Date × Category Grid

When you want per-category running totals including days with zero activity, use:

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01 00:00:00',
        TIMESTAMP '2026-10-12 00:00:00',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
),
luoi AS (
    SELECT
        lich.ngay,
        n.ma_nhom,
        n.ten_nhom,
        n.thu_tu
    FROM lich
    CROSS JOIN pt_nhom AS n
),
theo_ngay_nhom AS (
    SELECT
        luoi.ngay,
        luoi.ma_nhom,
        luoi.ten_nhom,
        luoi.thu_tu,
        COUNT(gd.id) AS so_giao_dich,
        COUNT(gd.so_tien) AS so_co_tien,
        SUM(gd.so_tien) AS tong_raw,
        COALESCE(SUM(gd.so_tien), 0) AS tong_hien_thi
    FROM luoi
    LEFT JOIN pt_giao_dich AS gd
        ON gd.ngay = luoi.ngay
       AND gd.ma_nhom = luoi.ma_nhom
    GROUP BY
        luoi.ngay,
        luoi.ma_nhom,
        luoi.ten_nhom,
        luoi.thu_tu
)
SELECT *
FROM theo_ngay_nhom
ORDER BY thu_tu, ngay;
~~~

This yields **12 days × 4 groups = 48 rows**, even when Services has no transactions.

### 11.4. Three Data States That Must Not Be Conflated

Examples from the grid:

| Date | Group | Transactions | With Amount | tong_raw | tong_hien_thi |
|---|---|---:|---:|---|---:|
| 10/05 | SACH | 1 | 0 | NULL | 0 |
| 10/07 | SACH | 1 | 1 | 0 | 0 |
| 10/06 | SACH | 0 | 0 | NULL | 0 |
| 10/11 | SACH | 0 | 0 | NULL | 0 |
| 10/01 | DICH_VU | 0 | 0 | NULL | 0 |

Three cases:

- **No transactions**: `so_giao_dich = 0`.
- **Has transactions but all amounts are NULL**: `so_giao_dich > 0` and `so_co_tien = 0`.
- **Has a confirmed zero amount**: `so_co_tien > 0` and `tong_raw = 0` (in a non-negative dataset).

`tong_hien_thi` may be 0 in all three, yet their business meanings are completely different.

### 11.5. Tagging Data Status with CASE

~~~sql
CASE
    WHEN so_giao_dich = 0 THEN 'KHONG_CO_GIAO_DICH'
    WHEN so_co_tien = 0 THEN 'THIEU_SO_TIEN'
    ELSE 'CO_GIA_TRI'
END AS tinh_trang_du_lieu
~~~

This expression goes in the `SELECT` **outside the `theo_ngay_nhom` CTE**, where the count columns are already computed. Keeping this status prevents dashboards from presenting a day of missing data as zero revenue without a warning.

## 12. Three-Day Moving Average on a Full Calendar

If reporting policy treats **days without transactions as 0**, use the calendar grid for one row per day:

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01 00:00:00',
        TIMESTAMP '2026-10-12 00:00:00',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
),
theo_ngay AS (
    SELECT
        lich.ngay,
        COUNT(gd.id) AS so_giao_dich,
        COALESCE(SUM(gd.so_tien), 0) AS tong_ngay
    FROM lich
    LEFT JOIN pt_giao_dich AS gd
        ON gd.ngay = lich.ngay
    GROUP BY lich.ngay
)
SELECT
    ngay,
    so_giao_dich,
    tong_ngay,
    SUM(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke,
    ROUND(
        AVG(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS tb_truot_3_ngay
FROM theo_ngay
ORDER BY ngay;
~~~

Result:

| Date | Daily Total | Running Total | 3-Day Moving Avg |
|---|---:|---:|---:|
| 10/01 | 180 | 180 | 180.00 |
| 10/02 | 290 | 470 | 235.00 |
| 10/03 | 180 | 650 | 216.67 |
| 10/04 | 250 | 900 | 240.00 |
| 10/05 | 100 | 1000 | 176.67 |
| 10/06 | 300 | 1300 | 216.67 |
| 10/07 | 0 | 1300 | 133.33 |
| 10/08 | 400 | 1700 | 233.33 |
| 10/09 | 200 | 1900 | 200.00 |
| 10/10 | 100 | 2000 | 233.33 |
| 10/11 | 0 | 2000 | 100.00 |
| 10/12 | 0 | 2000 | 33.33 |

10/11 averages 10/09, 10/10, and 10/11:

\[
(200+100+0)/3=100
\]

10/12 averages 10/10, 10/11, and 10/12:

\[
(100+0+0)/3\approx33.33
\]

### 12.1. Averaging Zero Activity Differs from Averaging Missing Data

If 10/11 and 10/12 genuinely had zero transactions, filling 0 makes sense. But if the system has only ingested data through 10/10, then 10/11–10/12 are unconfirmed and **should not be asserted as zero revenue**.

A rigorous reporting model typically separates:

- **Closed day with no transactions**: amount 0.
- **Day without data yet or unclosed**: amount NULL, or a distinct status.

Depending on the goal, a moving average can **ignore NULLs** (`AVG` divides only by days with values) or **return NULL if the window lacks enough valid days**. No single choice fits every domain.

## 13. Moving Average by Transaction vs. by Day

To illustrate, examine only the Books category.

### 13.1. Last Three Books Transactions

~~~sql
SELECT
    id,
    ngay,
    so_tien,
    ROUND(
        AVG(so_tien) OVER (
            PARTITION BY ma_nhom
            ORDER BY ngay, id
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS tb_3_giao_dich
FROM pt_giao_dich
WHERE ma_nhom = 'SACH'
ORDER BY ngay, id;
~~~

Result:

| id | Date | Amount | Avg of Up to 3 Transactions |
|---:|---|---:|---:|
| 101 | 10/01 | 100 | 100.00 |
| 102 | 10/02 | 200 | 150.00 |
| 103 | 10/02 | 50 | 116.67 |
| 104 | 10/04 | 150 | 133.33 |
| 105 | 10/05 | NULL | 100.00 |
| 106 | 10/07 | 0 | 75.00 |
| 107 | 10/08 | 300 | 150.00 |
| 108 | 10/10 | 100 | 133.33 |

At transaction 105, the frame contains 103 (50), 104 (150), and 105 (NULL). `AVG` skips NULL, so the average is `(50+150)/2 = 100`.

At 106, the frame contains 104 (150), 105 (NULL), and 106 (0). The average is `(150+0)/2 = 75`.

### 13.2. Last Three Days of Category Totals

To compute the **average of Books daily totals over three calendar days**, there must be one Books row per day. For example, the grid in Section 11 yields:

~~~text
10/01 Books: 100
10/02 Books: 250
10/03 Books:   0 (no transactions)
10/04 Books: 150
10/05 Books:   0 (transaction present, amount NULL, converted for display)
10/06 Books:   0 (no transactions)
10/07 Books:   0 (confirmed 0 transaction amount)
10/08 Books: 300
10/09 Books:   0 (no transactions)
10/10 Books: 100
~~~

Under a zero-fill policy, on **10/04** the three-day average for 10/02, 10/03, 10/04 is:

\[
(250+0+150)/3\approx133.33
\]

That number happens to match the three-transaction average at ID 104 in this example, yet **the contributing rows differ**. On 10/08, the three-day average for 10/06, 10/07, 10/08 is:

\[
(0+0+300)/3=100
\]

whereas the three-transaction average at ID 107 is **150**. This is the fundamental difference between **transaction grain** and **daily grain**.

## 14. Average per Transaction, per Active Day, and per All Days

Three KPIs are easily called by the same name “average revenue” yet have different denominators.

### 14.1. Average per Transaction with an Amount

~~~sql
SELECT
    COUNT(*) AS so_giao_dich,
    COUNT(so_tien) AS so_giao_dich_co_tien,
    SUM(so_tien) AS tong,
    ROUND(AVG(so_tien), 2) AS tb_theo_giao_dich_co_tien
FROM pt_giao_dich;
~~~

Result:

| so_giao_dich | so_giao_dich_co_tien | tong | tb_theo_giao_dich_co_tien |
|---:|---:|---:|---:|
| 21 | 18 | 2000 | 111.11 |

\[
2000/18\approx111.11
\]

### 14.2. Average per Day with at Least One Transaction

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    COUNT(*) AS so_ngay_co_giao_dich,
    SUM(tong_ngay) AS tong,
    ROUND(AVG(tong_ngay), 2) AS tb_ngay_co_giao_dich
FROM theo_ngay;
~~~

Result: **10 days**, total 2000, average **200.00**.

\[
2000/10=200
\]

### 14.3. Average per Day Across a 12-Day Period with Empty Days as 0

If the reporting period spans 10/01–10/12 and empty days count as 0:

\[
2000/12\approx166.67
\]

Query:

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01',
        TIMESTAMP '2026-10-12',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
),
theo_ngay AS (
    SELECT
        lich.ngay,
        COALESCE(SUM(gd.so_tien), 0) AS tong_ngay
    FROM lich
    LEFT JOIN pt_giao_dich AS gd
        ON gd.ngay = lich.ngay
    GROUP BY lich.ngay
)
SELECT
    COUNT(*) AS so_ngay_trong_ky,
    ROUND(AVG(tong_ngay), 2) AS tb_moi_ngay_trong_ky
FROM theo_ngay;
~~~

Result: **12 days**, average **166.67**.

| KPI | Denominator | Result |
|---|---:|---:|
| Average per transaction with amount | 18 | 111.11 |
| Average per day with transactions | 10 | 200.00 |
| Average per day in 12-day calendar, empty day = 0 | 12 | 166.67 |

**None of the `AVG` queries is wrong:** they answer **three different questions**.

## 15. Pattern 2: Category Contribution Percentage of Period Total

Requirement: what percentage of the total amount do Books, Stationery, Accessories, and Services represent?

### 15.1. Aggregate Each Category First

~~~sql
WITH theo_nhom AS (
    SELECT
        n.ma_nhom,
        n.ten_nhom,
        n.thu_tu,
        COUNT(g.id) AS so_giao_dich,
        COUNT(g.so_tien) AS so_co_tien,
        COALESCE(SUM(g.so_tien), 0) AS tong_nhom
    FROM pt_nhom AS n
    LEFT JOIN pt_giao_dich AS g
        ON g.ma_nhom = n.ma_nhom
    GROUP BY n.ma_nhom, n.ten_nhom, n.thu_tu
)
SELECT
    ma_nhom,
    ten_nhom,
    so_giao_dich,
    tong_nhom,
    ROUND(
        100.0 * tong_nhom
        / NULLIF(SUM(tong_nhom) OVER (), 0),
        2
    ) AS ty_le_phan_tram
FROM theo_nhom
ORDER BY tong_nhom DESC, thu_tu;
~~~

Result:

| Group | Transactions | Group Total | Contribution Share |
|---|---:|---:|---:|
| Books | 8 | 900 | 45.00% |
| Stationery | 7 | 600 | 30.00% |
| Accessories | 6 | 500 | 25.00% |
| Services | 0 | 0 | 0.00% |

### 15.2. Explaining the Denominator

In the `theo_nhom` CTE, each category has one row; `tong_nhom` totals are 900, 600, 500, 0.

Then:

~~~sql
SUM(tong_nhom) OVER ()
~~~

returns **2000 on every category row**. It does not collapse the four groups into one row because of `OVER ()`.

Each group's contribution share:

\[
\text{Group Share}=
\frac{\text{Group Total}}{\text{Total Across All Groups}}\times100
\]

For Stationery:

\[
600/2000\times100=30\%
\]

### 15.3. Why Use NULLIF in the Denominator?

If the entire period has a total of 0, the expression:

~~~sql
100.0 * tong_nhom / SUM(tong_nhom) OVER ()
~~~

can raise a division-by-zero error. Using:

~~~sql
100.0 * tong_nhom
/ NULLIF(SUM(tong_nhom) OVER (), 0)
~~~

turns a zero denominator into NULL, so the division returns NULL instead of a meaningless result or error. In reporting, **a share of a zero total is generally undefined**; do not automatically display 0% for every group unless explicitly confirmed by business policy.

### 15.4. Why Use 100.0 Instead of 100?

`100.0` explicitly signals decimal percentage calculation. Some DBMSs apply integer division rules that truncate fractional parts; when working with integer columns, cast to `NUMERIC`/`DECIMAL` appropriately to preserve precision.

With `NUMERIC(12,2)` currency columns in PostgreSQL, this expression works cleanly with `ROUND(..., 2)`. Other DBMSs may need explicit `CAST` to the corresponding numeric type.

## 16. Contribution Share of Each Transaction Within Its Group

If you want each transaction to show its **share of its own category total**, you do not need `GROUP BY` first:

~~~sql
SELECT
    id,
    ngay,
    ma_nhom,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY ma_nhom
    ) AS tong_nhom,
    ROUND(
        100.0 * so_tien
        / NULLIF(
            SUM(so_tien) OVER (PARTITION BY ma_nhom),
            0
        ),
        2
    ) AS ty_le_trong_nhom
FROM pt_giao_dich
ORDER BY ma_nhom, ngay, id;
~~~

Books example:

| id | so_tien | Books Total | Share Within Books |
|---:|---:|---:|---:|
| 101 | 100 | 900 | 11.11% |
| 102 | 200 | 900 | 22.22% |
| 103 | 50 | 900 | 5.56% |
| 104 | 150 | 900 | 16.67% |
| 105 | NULL | 900 | NULL |
| 106 | 0 | 900 | 0.00% |
| 107 | 300 | 900 | 33.33% |
| 108 | 100 | 900 | 11.11% |

### 16.1. Why Does NULL Not Produce 0%?

Transaction 105 has `so_tien NULL`, so the numerator has no value. Dividing NULL produces NULL. This is a useful distinction: **unknown share** is not the same as **a confirmed 0% share**.

Transaction 106 has a confirmed amount of 0 and a Books total of 900, so its share is **0%**.

### 16.2. Rounded Percentages May Not Sum to Exactly 100.00

The exact unrounded shares of non-NULL transactions in a non-negative group sum to 100%. After rounding each row independently to two decimal places, the displayed sum may drift slightly from 100.00%.

This is rounding error, not proof that the underlying total is wrong. If a report requires exact allocation down to the smallest unit, apply a remainder-allocation rule rather than independent row-by-row rounding.

### 16.3. Share Within Group Differs from Share of Period Total

Books transaction 101 has amount 100:

- Within Books: `100/900 × 100 ≈ 11.11%`.
- Within full period: `100/2000 × 100 = 5%`.

Both percentages are right against **two different denominators**. Name columns `ty_le_trong_nhom` or `ty_le_toan_ky` rather than a generic name like `percentage`.

## 17. Contribution Share by Day and by Category Within Each Day

Requirement: on **each day**, what percentage of the daily total do Books, Stationery, Accessories, and Services represent?

The output must have **one row/category/day**, not one row/transaction. Use a full calendar and category list to keep zero-activity pairs:

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01',
        TIMESTAMP '2026-10-12',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
),
theo_ngay_nhom AS (
    SELECT
        lich.ngay,
        n.ma_nhom,
        n.ten_nhom,
        n.thu_tu,
        COUNT(gd.id) AS so_giao_dich,
        COUNT(gd.so_tien) AS so_co_tien,
        COALESCE(SUM(gd.so_tien), 0) AS tong_nhom_ngay
    FROM lich
    CROSS JOIN pt_nhom AS n
    LEFT JOIN pt_giao_dich AS gd
        ON gd.ngay = lich.ngay
       AND gd.ma_nhom = n.ma_nhom
    GROUP BY
        lich.ngay,
        n.ma_nhom,
        n.ten_nhom,
        n.thu_tu
),
co_tong_ngay AS (
    SELECT
        ngay,
        ma_nhom,
        ten_nhom,
        thu_tu,
        so_giao_dich,
        so_co_tien,
        tong_nhom_ngay,
        SUM(tong_nhom_ngay) OVER (
            PARTITION BY ngay
        ) AS tong_ngay
    FROM theo_ngay_nhom
)
SELECT
    ngay,
    ma_nhom,
    tong_nhom_ngay,
    tong_ngay,
    ROUND(
        100.0 * tong_nhom_ngay
        / NULLIF(tong_ngay, 0),
        2
    ) AS ty_le_trong_ngay,
    so_giao_dich,
    so_co_tien
FROM co_tong_ngay
ORDER BY ngay, thu_tu;
~~~

The window:

~~~sql
SUM(tong_nhom_ngay) OVER (PARTITION BY ngay)
~~~

sums the **four categories on the same day**, creating the daily total denominator. With 12 days and 4 groups, the output has **48 rows**.

### 17.1. Results for 10/02

| Group | 10/02 Group Total | Daily Total | Share |
|---|---:|---:|---:|
| Books | 250 | 290 | 86.21% |
| Stationery | 0 | 290 | 0.00% |
| Accessories | 40 | 290 | 13.79% |
| Services | 0 | 290 | 0.00% |

Books share:

\[
250/290\times100\approx86.21\%
\]

10/02 had no Stationery or Services transactions; the display policy sets those combinations' totals to 0.

### 17.2. Days Whose Total Is 0

10/07 has a Books transaction of 0 and no positive amounts in other categories. Hence **the daily total is 0**.

With `NULLIF(tong_ngay, 0)`, the category share for that day returns **NULL** for every category. Never claim Books accounted for 100% solely because it was the only group with a transaction: this query allocates **monetary amount**, not **transaction count**.

If you want the share of **transaction count** by category, switch both numerator and denominator to `COUNT`:

~~~sql
100.0 * so_giao_dich
/ NULLIF(
    SUM(so_giao_dich) OVER (PARTITION BY ngay),
    0
)
~~~

Then on 10/07, Books accounts for **100% of transaction count**, yet has **no valid amount percentage** because the total amount is 0.

### 17.3. Missing Data Needs Visible Markers

On 10/05, Books has one transaction with a NULL amount; the Books display total is coerced to 0. The daily share may display 0% for this group, yet that **does not prove Books actually had 0 revenue**.

That is why the query retains `so_giao_dich` and `so_co_tien`. A reliable report can attach a warning whenever `so_giao_dich > so_co_tien`, instead of presenting only `COALESCE`d shares.

## 18. Cumulative Share of Period Total

A very common KPI for campaign progress: **up through the current date, what percentage of the entire period's total has been achieved?**

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
),
chi_so AS (
    SELECT
        ngay,
        tong_ngay,
        SUM(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS tong_luy_ke,
        SUM(tong_ngay) OVER () AS tong_ca_ky
    FROM theo_ngay
)
SELECT
    ngay,
    tong_ngay,
    tong_luy_ke,
    tong_ca_ky,
    ROUND(
        100.0 * tong_luy_ke
        / NULLIF(tong_ca_ky, 0),
        2
    ) AS phan_tram_luy_ke
FROM chi_so
ORDER BY ngay;
~~~

Result:

| Date | Daily Total | Running Total | Cumulative % of 2,000 |
|---|---:|---:|---:|
| 10/01 | 180 | 180 | 9.00% |
| 10/02 | 290 | 470 | 23.50% |
| 10/03 | 180 | 650 | 32.50% |
| 10/04 | 250 | 900 | 45.00% |
| 10/05 | 100 | 1000 | 50.00% |
| 10/06 | 300 | 1300 | 65.00% |
| 10/07 | 0 | 1300 | 65.00% |
| 10/08 | 400 | 1700 | 85.00% |
| 10/09 | 200 | 1900 | 95.00% |
| 10/10 | 100 | 2000 | 100.00% |

### 18.1. Distinguishing Two “Percentage” Metrics

On 10/08:

- **10/08 standalone contribution share** = `400/2000 = 20%`.
- **Cumulative share through end of 10/08** = `1700/2000 = 85%`.

If a column is simply named `phan_tram`, readers easily confuse them. Name them `ty_le_ngay_trong_ky` and `ty_le_luy_ke_trong_ky`.

### 18.2. Which Set Defines the Period Total?

The query computes `tong_ca_ky` from **the `theo_ngay` CTE itself**. If that CTE has a filter—such as only October or only Books—the denominator changes to match that filtered set.

If you need a percentage against a **planned target** rather than actual total, the denominator must come from the target table; do not use `SUM(tong_ngay) OVER ()` and call it “target attainment percentage”.

### 18.3. What If Data Contains Negative Numbers?

The sample dataset contains only non-negative amounts. In systems with refunds or negative adjustments, the running total can **decrease**, cumulative percentages may be non-monotonic, and contribution shares can be negative or exceed 100% if the net total is small. In such cases, specify whether the metric is **gross revenue**, **net revenue**, or **cash flow**; do not assume all shares are positive parts summing neatly to 100%.

## 19. Cumulative Contribution Share by Group: Pareto Pattern

A report may ask **how much the largest group contributed**, and then how much the top two groups together contributed. This is the **cumulative share** pattern, frequently used in Pareto analysis.

### 19.1. Compute Group Totals, Sort Descending, and Accumulate Shares

~~~sql
WITH theo_nhom AS (
    SELECT
        n.ma_nhom,
        n.ten_nhom,
        n.thu_tu,
        COALESCE(SUM(g.so_tien), 0) AS tong
    FROM pt_nhom AS n
    LEFT JOIN pt_giao_dich AS g
        ON g.ma_nhom = n.ma_nhom
    GROUP BY n.ma_nhom, n.ten_nhom, n.thu_tu
),
xep_nhom AS (
    SELECT
        ma_nhom,
        ten_nhom,
        thu_tu,
        tong,
        SUM(tong) OVER () AS tong_ca_ky,
        SUM(tong) OVER (
            ORDER BY tong DESC, thu_tu
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS tong_luy_ke_nhom
    FROM theo_nhom
)
SELECT
    ma_nhom,
    tong,
    ROUND(
        100.0 * tong / NULLIF(tong_ca_ky, 0),
        2
    ) AS ty_le_rieng,
    ROUND(
        100.0 * tong_luy_ke_nhom
        / NULLIF(tong_ca_ky, 0),
        2
    ) AS ty_le_luy_ke
FROM xep_nhom
ORDER BY tong DESC, thu_tu;
~~~

Result:

| Group | Total | Individual Share | Cumulative Share |
|---|---:|---:|---:|
| Books | 900 | 45.00% | 45.00% |
| Stationery | 600 | 30.00% | 75.00% |
| Accessories | 500 | 25.00% | 100.00% |
| Services | 0 | 0.00% | 100.00% |

### 19.2. ORDER BY Matters More Than PARTITION BY Here

The question asks for accumulation **across groups in the whole report**, so we **do not write `PARTITION BY ma_nhom`**: doing so would put each group in its own one-row partition, making its running total equal to its own total.

We use:

~~~sql
ORDER BY tong DESC, thu_tu
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

to sum the largest group first, then the next largest. `thu_tu` breaks ties when two groups have equal totals, keeping ordering deterministic. If policy wants tied groups to share the same rank/milestone, define an explicit rule instead of arbitrarily breaking ties.

### 19.3. Finding Groups Up Until a Contribution Threshold Is Reached

Suppose you want to keep **the fewest groups from largest downward needed to reach at least 70% of the period total**. Books reaches 45%, adding Stationery reaches 75%, so the set to keep is **Books and Stationery**.

You can use the cumulative sum **prior to the current row** to identify which rows still need to be added:

~~~sql
WITH theo_nhom AS (
    SELECT
        n.ma_nhom,
        n.ten_nhom,
        n.thu_tu,
        COALESCE(SUM(g.so_tien), 0) AS tong
    FROM pt_nhom AS n
    LEFT JOIN pt_giao_dich AS g
        ON g.ma_nhom = n.ma_nhom
    GROUP BY n.ma_nhom, n.ten_nhom, n.thu_tu
),
xep AS (
    SELECT
        ma_nhom,
        ten_nhom,
        tong,
        thu_tu,
        SUM(tong) OVER () AS tong_ky,
        COALESCE(
            SUM(tong) OVER (
                ORDER BY tong DESC, thu_tu
                ROWS BETWEEN UNBOUNDED PRECEDING
                         AND 1 PRECEDING
            ),
            0
        ) AS tong_truoc_nhom
    FROM theo_nhom
)
SELECT
    ma_nhom,
    ten_nhom,
    tong
FROM xep
WHERE tong_ky > 0
  AND 100.0 * tong_truoc_nhom / tong_ky < 70
ORDER BY tong DESC, thu_tu;
~~~

The result is **Books and Stationery**. The condition selects rows where **the total before adding the row has not yet reached 70%**, thereby keeping the row that crosses the threshold. For 80%, the set will also include Accessories because the first two groups only reach 75%.

This is one specific analytical policy. In practice, when multiple groups tie at the boundary, choosing how many boundary groups to include requires an explicit rule to avoid arbitrary output.

## 20. One Report Combining All Three Metrics

A dashboard often needs daily totals, running totals, three-day moving averages, and contribution percentages simultaneously.

The SQL below uses a **full 12-day calendar**, treats **days without transactions as 0**, and computes all metrics in one report:

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01',
        TIMESTAMP '2026-10-12',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
),
tong_theo_ngay AS (
    SELECT
        lich.ngay,
        COUNT(gd.id) AS so_giao_dich,
        COUNT(gd.so_tien) AS so_co_tien,
        COALESCE(SUM(gd.so_tien), 0) AS tong_ngay
    FROM lich
    LEFT JOIN pt_giao_dich AS gd
        ON gd.ngay = lich.ngay
    GROUP BY lich.ngay
),
chi_so_cua_so AS (
    SELECT
        ngay,
        so_giao_dich,
        so_co_tien,
        tong_ngay,
        SUM(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS tong_luy_ke,
        AVG(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS tb_3_ngay,
        SUM(tong_ngay) OVER () AS tong_ky
    FROM tong_theo_ngay
)
SELECT
    ngay,
    so_giao_dich,
    so_co_tien,
    tong_ngay,
    tong_luy_ke,
    ROUND(tb_3_ngay, 2) AS tb_3_ngay,
    ROUND(
        100.0 * tong_ngay / NULLIF(tong_ky, 0),
        2
    ) AS ty_le_ngay_trong_ky,
    ROUND(
        100.0 * tong_luy_ke / NULLIF(tong_ky, 0),
        2
    ) AS ty_le_luy_ke_trong_ky
FROM chi_so_cua_so
ORDER BY ngay;
~~~

### 20.1. Role of Each CTE

~~~text
generate_series
      │
      ▼
     lich ────────────────┐
                          ▼
pt_giao_dich ───────► tong_theo_ngay
                       (1 row/day)
                          │
                          ▼
                    chi_so_cua_so
          ┌───────────────┼─────────────────────┐
          │               │                     │
     SUM running      AVG 3 days          SUM full period
          │               │                     │
          └───────────────┼─────────────────────┘
                          ▼
                      Final SELECT
                 (shares and rounding)
~~~

Splitting into CTEs makes it clear to readers: **normalize the data grain first**, and only then apply windows to compute metrics.

### 20.2. Output Explains Three Different Percentage Types

- `ty_le_ngay_trong_ky`: standalone daily contribution share.
- `ty_le_luy_ke_trong_ky`: cumulative share through that date.
- A metric **against plan/target** would require a denominator from a target table, which is not in this example query.

### 20.3. Be Careful When Changing the Date Range

If `lich` is generated only through 10/08 while `pt_giao_dich` has data through 10/10, the period total in the query becomes **1700**, no longer 2000. Since the denominator comes from the **selected date set**, the percentages will be shares **within 10/01–10/08**, not shares of the full 10/01–10/10 period.

When displaying date labels on a report, state the reporting period and the policy for days lacking figures.

## 21. Partitioning by Period: Monthly Running Totals That Reset

In multi-month reports, you may want the running total to **reset at the start of each month**. In that case, the partition must include the period key.

Suppose a production table has date and amount columns. A PostgreSQL pattern:

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        DATE_TRUNC('month', ngay)::DATE AS dau_thang,
        SUM(so_tien) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay, DATE_TRUNC('month', ngay)::DATE
)
SELECT
    dau_thang,
    ngay,
    tong_ngay,
    SUM(tong_ngay) OVER (
        PARTITION BY dau_thang
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke_trong_thang
FROM theo_ngay
ORDER BY dau_thang, ngay;
~~~

The sample dataset contains only October 2026, so no reset is visible here yet. Once November 2026 data arrives, it forms a **separate partition**, and the running total restarts from the first day with data in November.

### 21.1. Do Not Partition Only by Month Number

Do not write:

~~~sql
PARTITION BY EXTRACT(MONTH FROM ngay)
~~~

in multi-year reports if October 2026 must stay separate from October 2027. Use a **year-month key**, such as `DATE_TRUNC('month', ngay)`, or `EXTRACT(YEAR FROM ngay), EXTRACT(MONTH FROM ngay)`.

### 21.2. Running Total by Category and Month

You can use:

~~~sql
PARTITION BY ma_nhom, DATE_TRUNC('month', ngay)
ORDER BY ngay, id
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

in a window expression over transaction data. Each **category-month** then gets its own independent cumulative sequence.

If you need **one row per category/day**, aggregate up to that level first instead of operating directly on individual transactions.

## 22. Named WINDOW to Avoid Repeating Window Definitions

In PostgreSQL, a `SELECT` can name window specifications using the `WINDOW` clause.

Example on the daily totals source:

~~~sql
WITH theo_ngay AS (
    SELECT
        ngay,
        COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    ngay,
    tong_ngay,
    SUM(tong_ngay) OVER w_luy_ke AS tong_luy_ke,
    AVG(tong_ngay) OVER w_3_ngay AS tb_3_ngay
FROM theo_ngay
WINDOW
    w_luy_ke AS (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ),
    w_3_ngay AS (
        ORDER BY ngay
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    )
ORDER BY ngay;
~~~

`w_luy_ke` and `w_3_ngay` are names of **window specifications**, not data tables.

- The `theo_ngay` CTE defines the **one-row-per-day input**.
- The named `WINDOW` defines **ordering and frame**.
- The outer `SELECT` outputs the metrics.

When several functions share the same `PARTITION BY/ORDER BY/frame`, a named `WINDOW` makes SQL shorter and more consistent. However, never force frames with different meanings into a single definition just to save lines of code.

## 23. Common Mistakes When Applying These Query Patterns

| Mistake | Impact | Fix |
|---|---|---|
| Computing `AVG` on transactions and calling it “daily average” | Denominator is non-NULL transactions, not days | `GROUP BY ngay` first |
| Using `ROWS 2 PRECEDING` on data with missing dates | Picks three **rows with data**, not three consecutive calendar days | Generate a calendar or use date-based `RANGE` |
| Running total with `ORDER BY ngay` when multiple transactions share a date | Default `RANGE` frame may sum same-day peers together | Use `ORDER BY ngay, id ROWS ...` when per-transaction is needed |
| Omitting outer `ORDER BY` | Display order is not guaranteed | Add `ORDER BY` on the final `SELECT` |
| Filtering data before/after window in the wrong place | Alters reference total or drops data needed for calculation | Use CTEs to separate computing before filtering |
| Not specifying the share denominator | Category, daily, and period shares get confused | Name columns clearly and document scope |
| Dividing directly by a total that can be zero | Division-by-zero error or undefined metric | `NULLIF(mau_so, 0)` |
| Using integer division in DBMSs with integer division | Truncates fractional decimals | Cast to `NUMERIC`/`DECIMAL` appropriately |
| `COALESCE`ing every NULL to 0 | Conflates missing data with true zero revenue | Keep `COUNT` and data quality flags |
| `COUNT(*)` after `LEFT JOIN` to category table | Empty category has a placeholder row counted as 1 | Use `COUNT(gd.id)` |
| Computing category % share on unaggregated multi-row data | Each transaction gets a share instead of one row per category | Aggregate by category first if one row/category is required |
| Expecting rounded percentages to sum to exactly 100.00 | Independent rounding can introduce slight drift | Distinguish exact ratios from display rounding |
| Summing parent amounts after a 1:N `JOIN` | Values are multiplied by child row count | Aggregate at the proper grain before joining |
| Omitting `PARTITION BY` when resetting by category/month | Running total bleeds across groups | Include full partition keys |
| Adding ID to `RANK` when wanting to preserve ties | ID breaks peer groups, eliminating ties | Order only by the rank-defining criteria |
| Using `MAX(id)` to identify the latest date | IDs are not guaranteed to reflect chronological order | Use date/timestamp and a tie-breaker |
| Treating “no records for day” as “data not yet ingested” | KPIs may be artificially depressed | Use reporting/close status calendar |
| Using `SUM(DISTINCT so_tien)` to fix row multiplication | Two distinct transactions with equal amounts get dropped | Fix the `JOIN` and data grain |
| Using CTEs to “guarantee faster execution” | CTEs do not automatically materialize or speed up queries | Inspect `EXPLAIN` and measure on real data |

### 23.1. Correct Ratio Formula, Wrong Denominator

Example:

~~~sql
SELECT
    ma_nhom,
    ROUND(
        100.0 * SUM(so_tien)
        / (SELECT SUM(so_tien) FROM pt_giao_dich),
        2
    ) AS ty_le
FROM pt_giao_dich
WHERE ngay <= DATE '2026-10-05'
GROUP BY ma_nhom;
~~~

The numerator only covers through **10/05**, whereas the denominator sums the **entire 10/01–10/10** period. The SQL runs cleanly, yet it computes “each category's early-period share of the **full-period total**”, not “each category's share within **10/01–10/05**”.

If the requirement is the share within 10/01–10/05, the denominator must share the **same date range** as the numerator. Putting a `du_lieu_trong_ky` CTE upfront so both numerator and denominator read from it prevents scope mismatch.

### 23.2. Do Not Accidentally Alter Grain When Adding a JOIN

Suppose a revenue table has one row per day, and you join it to a promotions table that has multiple promotions on the same day. Summing revenue after the join multiplies the daily total by the number of promotions.

Accurate running totals and contribution shares depend on **having the right grain before applying windows**. A window formula cannot fix a row-multiplying join.

## 24. Performance of Running Totals and Moving Averages

Windows with `ORDER BY` generally require an internal ordering. On large datasets, sorting and partitioning can consume CPU, memory, or temporary disk space.

### 24.1. Reduce Input to the Smallest Business-Valid Set

If you only need a daily running total, **`GROUP BY ngay` first** to shrink the row count entering the window step, provided transaction-level detail is unnecessary.

Example:

~~~sql
WITH theo_ngay AS (
    SELECT ngay, SUM(so_tien) AS tong_ngay
    FROM pt_giao_dich
    WHERE ngay >= DATE '2026-10-01'
      AND ngay < DATE '2026-11-01'
    GROUP BY ngay
)
SELECT
    ngay,
    SUM(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS tong_luy_ke
FROM theo_ngay
ORDER BY ngay;
~~~

A table with millions of transactions in a month collapses down to roughly thirty daily summary rows. However, if the KPI requires a cumulative total **per transaction**, you cannot substitute daily totals and preserve transaction-level semantics.

### 24.2. PostgreSQL EXPLAIN

~~~sql
EXPLAIN
WITH theo_ngay AS (
    SELECT ngay, SUM(so_tien) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    ngay,
    SUM(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM theo_ngay;
~~~

`EXPLAIN` shows the estimated plan. You may see steps such as `Aggregate`/`HashAggregate`, `Sort`, `WindowAgg`, or other choices depending on the optimizer, statistics, and version.

`EXPLAIN ANALYZE` actually executes the query to measure timings; use it only in appropriate environments when you understand the statement's impact. Never extrapolate million-row system performance from a temporary table of a couple dozen rows.

### 24.3. Indexes and Ordering

On real tables, an index on `(ngay, id)` can help queries filtering or sorting by date–ID. If you frequently partition by category and sort by date, an index on `(ma_nhom, ngay, id)` may suit certain plans.

**Optional** learning-environment example:

~~~sql
CREATE INDEX pt_giao_dich_nhom_ngay_id_idx
ON pt_giao_dich (ma_nhom, ngay, id);
~~~

An index does not guarantee the server will avoid a `Sort`, nor does it automatically speed up daily aggregations in all cases. Weigh data volume, predicates, distribution, write overhead, and actual execution plans.

### 24.4. CTEs Are Not Guaranteed Cache Tables

In modern PostgreSQL, a non-recursive CTE may be inlined or materialized by the optimizer depending on conditions. Chaining multiple CTEs before a window **clarifies each step**, but does not automatically precompute and reuse them once like a physical table.

When reports run repeatedly over huge datasets, consider daily summary tables or policy-refreshed materialized views—though that is a data architecture decision beyond a single query pattern.

## 25. Differences Across SQL DBMSs

Most modern DBMSs support window functions, though **frame support, numeric types, calendar generation, and NULL/DATE handling** can differ.

| DBMS | Core Capabilities | Notes |
|---|---|---|
| **PostgreSQL** | `SUM/AVG OVER`, `PARTITION BY`, `ROWS/RANGE/GROUPS`, `generate_series` | `::DATE` cast, `INTERVAL '2 days'`, `NULLS FIRST/LAST`, named `WINDOW` depending on version |
| **MySQL 8.0+** | Window functions and multiple frame types | Series generation syntax, interval `RANGE`, and return types vary by version |
| **MariaDB** | Window functions in supported versions | Verify frame limit details and numeric functions |
| **SQL Server** | `SUM/AVG OVER`, `PARTITION BY`, `ROWS` | Do not use PostgreSQL `generate_series` syntax; `NULLIF` and `CAST` remain useful; check series generation by version |
| **Oracle** | Analytic functions and frames | Date syntax, `INTERVAL`, time ranges, and sorting have engine-specific rules |
| **SQLite 3.25+** | Window functions and frame types in supported versions | Do not use PostgreSQL `::NUMERIC` cast; dates often need custom functions/CTEs |

### 25.1. Relatively Portable Running SUM Pattern

~~~sql
SELECT
    ngay,
    tong_ngay,
    SUM(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM bao_cao_theo_ngay;
~~~

`bao_cao_theo_ngay` is an illustrative one-row-per-day table/CTE. `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` is widely supported across DBMSs, though exact version and syntax details should still be verified.

### 25.2. SQL Server: Percentages with DECIMAL

~~~sql
SELECT
    Ngay,
    TongNgay,
    CAST(100.0 * TongNgay
         / NULLIF(SUM(TongNgay) OVER (), 0)
         AS DECIMAL(10,2)) AS TyLePhanTram
FROM dbo.BaoCaoNgay;
~~~

`dbo.BaoCaoNgay` is a **hypothetical table** with one row/day. SQL Server commonly uses `CAST(... AS DECIMAL(...))` to control type and precision; PostgreSQL's `::NUMERIC` syntax cannot be used verbatim.

### 25.3. MySQL: Rolling Average with ROWS

~~~sql
SELECT
    ngay,
    tong_ngay,
    AVG(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS tb_3_hang
FROM bao_cao_theo_ngay;
~~~

In MySQL 8.0+ with window functions, this averages **at most three rows**. To get “three calendar days” when dates are missing, you still must normalize the date set or use an appropriate interval method.

### 25.4. Data Type and Division Differences

For integer columns, some DBMSs have integer division or `AVG` return types that differ from PostgreSQL. When computing ratios, cast to an appropriate decimal type:

~~~sql
CAST(gia_tri AS DECIMAL(18,4))
/
NULLIF(CAST(tong AS DECIMAL(18,4)), 0)
~~~

This is an **illustrative expression** with placeholder column names. Choose precision/scale based on currency requirements and total range; do not hardcode `DECIMAL(18,4)` for every system.

### 25.5. ROUND and Displaying Ratios

The behavior and return type of `ROUND` can differ for floating-point vs. decimal arguments; in PostgreSQL, `ROUND(numeric, digits)` is standard for controlled financial rounding.

Do not treat displaying two decimal places as proof that underlying data is accurate to two decimals; distinguish **internal calculation** from **output formatting**.

## 26. Practice Exercises with Solutions

Exercises use the `pt_nhom` and `pt_giao_dich` tables created in Section 3. Do not run data-modifying statements in the exercises. When using a calendar, stick to the date range stated in each exercise.

### Exercise 1. Daily Running Total

**Requirement:** compute the total amount for each day with transactions, then accumulate from 10/01 to 10/10.

~~~sql
WITH theo_ngay AS (
    SELECT ngay, COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    ngay,
    tong_ngay,
    SUM(tong_ngay) OVER (
        ORDER BY ngay
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM theo_ngay
ORDER BY ngay;
~~~

**Answer:** sequentially 180, 470, 650, 900, 1000, 1300, 1300, 1700, 1900, 2000.

### Exercise 2. Running Total per Transaction

**Requirement:** keep all 21 rows, accumulating by date then ID.

~~~sql
SELECT
    id,
    ngay,
    so_tien,
    SUM(so_tien) OVER (
        ORDER BY ngay, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke
FROM pt_giao_dich
ORDER BY ngay, id;
~~~

**Answer:** on 10/01, transaction 101 has running total 100, transaction 201 has 180. On 10/02, IDs yield 102 → 380, 103 → 430, 301 → 470.

### Exercise 3. Running Total for Books Only

~~~sql
SELECT
    id,
    ngay,
    so_tien,
    SUM(so_tien) OVER (
        PARTITION BY ma_nhom
        ORDER BY ngay, id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS luy_ke_sach
FROM pt_giao_dich
WHERE ma_nhom = 'SACH'
ORDER BY ngay, id;
~~~

**Answer:** transactions 101–108 have running totals 100, 300, 350, 500, 500, 500, 800, 900.

### Exercise 4. Moving Average Over Three Active Days

~~~sql
WITH theo_ngay AS (
    SELECT ngay, COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT
    ngay,
    ROUND(
        AVG(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS tb_3_hang
FROM theo_ngay
ORDER BY ngay;
~~~

**Answer:** 10/04 = 240.00; 10/07 = 133.33; 10/10 = 233.33. Because 10/01–10/10 has transactions on every single day continuously, these three rows correspond to three calendar days.

### Exercise 5. Why Doesn't the First Day Divide by 3?

**Prompt:** on 10/01, `ROWS 2 PRECEDING` has only one row. Why is AVG 180 instead of 60?

**Answer:** the frame contains only the **one existing row**, so `AVG` divides by 1. SQL does not invent 09/29 and 09/30 with zero values. If three full days are required, include prior calendar days or adopt a policy to wait until three days exist before displaying the average.

### Exercise 6. Moving Average on the Last Three Days of a 12-Day Period

~~~sql
WITH lich AS (
    SELECT g.ngay_ts::DATE AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01',
        TIMESTAMP '2026-10-12',
        INTERVAL '1 day'
    ) AS g(ngay_ts)
),
ngay_co_tong AS (
    SELECT
        lich.ngay,
        COALESCE(SUM(gd.so_tien), 0) AS tong_ngay
    FROM lich
    LEFT JOIN pt_giao_dich AS gd
        ON gd.ngay = lich.ngay
    GROUP BY lich.ngay
)
SELECT
    ngay,
    tong_ngay,
    ROUND(
        AVG(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS tb_3_ngay
FROM ngay_co_tong
ORDER BY ngay;
~~~

**Answer:** 10/11 averages 100.00, 10/12 averages 33.33. This relies on the assumption that days without transactions are treated as 0.

### Exercise 7. Category Contribution Percentage of Period Total

~~~sql
WITH theo_nhom AS (
    SELECT
        n.ma_nhom,
        n.thu_tu,
        COALESCE(SUM(g.so_tien), 0) AS tong
    FROM pt_nhom AS n
    LEFT JOIN pt_giao_dich AS g
        ON g.ma_nhom = n.ma_nhom
    GROUP BY n.ma_nhom, n.thu_tu
)
SELECT
    ma_nhom,
    tong,
    ROUND(
        100.0 * tong
        / NULLIF(SUM(tong) OVER (), 0),
        2
    ) AS ty_le
FROM theo_nhom
ORDER BY tong DESC, thu_tu;
~~~

**Answer:** Books 45%, Stationery 30%, Accessories 25%, Services 0%.

### Exercise 8. Share of Transaction 107 Within Books

**Prompt:** ID 107 has amount 300, Books total is 900. Calculate the percentage and write the query for all Books transactions.

~~~sql
SELECT
    id,
    so_tien,
    ROUND(
        100.0 * so_tien
        / NULLIF(
            SUM(so_tien) OVER (PARTITION BY ma_nhom),
            0
        ),
        2
    ) AS ty_le_trong_nhom
FROM pt_giao_dich
WHERE ma_nhom = 'SACH'
ORDER BY id;
~~~

**Answer:** ID 107 contributes **33.33%** of the Books total.

### Exercise 9. Books' Share on 10/02

~~~sql
WITH theo_ngay_nhom AS (
    SELECT
        ngay,
        ma_nhom,
        SUM(so_tien) AS tong_nhom_ngay
    FROM pt_giao_dich
    WHERE ngay = DATE '2026-10-02'
    GROUP BY ngay, ma_nhom
)
SELECT
    ma_nhom,
    tong_nhom_ngay,
    ROUND(
        100.0 * tong_nhom_ngay
        / NULLIF(
            SUM(tong_nhom_ngay) OVER (PARTITION BY ngay),
            0
        ),
        2
    ) AS ty_le
FROM theo_ngay_nhom
ORDER BY ty_le DESC;
~~~

**Answer:** Books 250/290 = **86.21%**, Accessories 40/290 = **13.79%**. Stationery and Services had no transactions on that day so they do not appear in a query reading only source rows; to include all four categories, use the date × category grid from Section 17.

### Exercise 10. Cumulative Share Through 10/08

~~~sql
WITH theo_ngay AS (
    SELECT ngay, SUM(so_tien) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
),
chi_so AS (
    SELECT
        ngay,
        SUM(tong_ngay) OVER (
            ORDER BY ngay
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS luy_ke,
        SUM(tong_ngay) OVER () AS tong_ky
    FROM theo_ngay
)
SELECT
    ngay,
    luy_ke,
    ROUND(
        100.0 * luy_ke / NULLIF(tong_ky, 0),
        2
    ) AS phan_tram_luy_ke
FROM chi_so
WHERE ngay = DATE '2026-10-08';
~~~

**Answer:** running total 1700, representing **85.00%** of the period total 2000. Because the date filter is placed **in the outer `SELECT`**, the CTE window already saw all days prior to 10/08.

### Exercise 11. Cumulative Share of Categories in Descending Order

~~~sql
WITH theo_nhom AS (
    SELECT
        n.ma_nhom,
        n.thu_tu,
        COALESCE(SUM(g.so_tien), 0) AS tong
    FROM pt_nhom AS n
    LEFT JOIN pt_giao_dich AS g
        ON g.ma_nhom = n.ma_nhom
    GROUP BY n.ma_nhom, n.thu_tu
),
xep AS (
    SELECT
        ma_nhom,
        tong,
        thu_tu,
        SUM(tong) OVER () AS tong_ky,
        SUM(tong) OVER (
            ORDER BY tong DESC, thu_tu
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) AS tong_luy_ke
    FROM theo_nhom
)
SELECT
    ma_nhom,
    ROUND(
        100.0 * tong_luy_ke / NULLIF(tong_ky, 0),
        2
    ) AS ty_le_luy_ke
FROM xep
ORDER BY tong DESC, thu_tu;
~~~

**Answer:** Books 45%, Stationery 75%, Accessories 100%, Services 100%.

### Exercise 12. Why Does Transaction AVG Differ from Daily AVG?

**Prompt:** compute both metrics:

~~~sql
SELECT ROUND(AVG(so_tien), 2)
FROM pt_giao_dich;

WITH theo_ngay AS (
    SELECT ngay, COALESCE(SUM(so_tien), 0) AS tong_ngay
    FROM pt_giao_dich
    GROUP BY ngay
)
SELECT ROUND(AVG(tong_ngay), 2)
FROM theo_ngay;
~~~

**Answer:** average per transaction with an amount is **111.11** (2000/18); average per day with transactions is **200.00** (2000/10). The two denominators are different.

### Exercise 13. Distinguishing NULL and 0 for Books

**Requirement:** show the status of Books on 10/05 and 10/07.

~~~sql
SELECT
    ngay,
    COUNT(*) AS so_giao_dich,
    COUNT(so_tien) AS so_co_tien,
    SUM(so_tien) AS tong_raw
FROM pt_giao_dich
WHERE ma_nhom = 'SACH'
  AND ngay IN (
      DATE '2026-10-05',
      DATE '2026-10-07'
  )
GROUP BY ngay
ORDER BY ngay;
~~~

**Answer:** 10/05 has one transaction, zero amounts, and `SUM NULL`; 10/07 has one transaction, one non-NULL amount, and `SUM` equal to 0. If both totals are `COALESCE`d to 0 without keeping the count columns, readers lose this distinction.

### Exercise 14. Counting Three Transactions vs. Three Days

**Prompt:** why is the three-transaction average for Books at ID 107 equal to 150, while the three-day average for 10/06–10/08 (treating zero-transaction days as 0) is 100?

**Answer:** the **transaction-based** frame at ID 107 consists of three rows: 105 (NULL), 106 (0), 107 (300), so `AVG` averages only 0 and 300 → 150. The **day-based** frame consists of Books daily totals 10/06 = 0, 10/07 = 0, 10/08 = 300 → `AVG` = 100. You must decide whether the input grain is transaction or day.

### Exercise 15. Percentage Over a Zero Total

**Prompt:** 10/07 has a total amount of 0. What is wrong with `100.0 * tong_nhom_ngay / tong_ngay`?

**Answer:** the denominator is 0. Use:

~~~sql
100.0 * tong_nhom_ngay / NULLIF(tong_ngay, 0)
~~~

so the result is NULL, or define another display policy if the business requires it. Never automatically treat the sole group with a transaction as contributing 100% of **monetary amount** when the total amount is 0.

### Exercise 16. When Should a Monthly Running Total Reset?

**Prompt:** in a table spanning multiple years, why is `PARTITION BY EXTRACT(MONTH FROM ngay)` insufficient?

**Answer:** it puts October of different years into the same partition. Use `PARTITION BY DATE_TRUNC('month', ngay)` or a key combining both year and month so each period resets independently.

### Exercise 17. Top Groups Reaching at Least 70% of the Total

**Prompt:** the groups have shares Books 45%, Stationery 30%, Accessories 25%, Services 0%. Selecting the largest groups first until reaching at least 70%, how many groups are needed?

**Answer:** **two groups**: Books 45%, plus Stationery makes 75%. You must include **the row that crosses the threshold**, not just rows whose running share is still under 70% (that filter would drop Stationery and fall short of the target).

## 27. Practical Reporting Checklist

Before shipping these three query patterns into a dashboard or analytics system, verify:

1. **What does one source row represent?** A transaction, day, category/day, or order?
2. **What order drives the running total?** Date, timestamp, or date + ID to break ties?
3. **Should the running total reset by category/month?** If so, use `PARTITION BY` with the full key.
4. **Do I want an average of three rows, three calendar days, or three days with data?** These three definitions are not the same.
5. **Are there days missing data?** If a full calendar is required, generate rows and pick an empty-day policy.
6. **Are days without transactions truly 0?** Or has the system simply not closed or received data yet?
7. **Which values are averaged?** `AVG` skips NULL; `COALESCE` inside `AVG` changes the denominator.
8. **Against what total is the share calculated?** Full period, each day, each category, budget, or target?
9. **Can the denominator be 0 or NULL?** Use `NULLIF` and an appropriate display rule.
10. **Is there a 1:N JOIN before aggregation?** Check for risk of multiplying amounts.
11. **Did I `GROUP BY` to the right grain before the window?** If one row/day is needed, aggregate daily transactions first.
12. **Is the frame explicitly specified?** Especially `ROWS` for running totals on data with peers.
13. **Are percentage column names clear enough?** Distinguish daily share, category share, and cumulative share.
14. **At which step is rounding applied?** Compute on raw numbers and round on presentation, unless business rules specify otherwise.
15. **Does the output need deterministic ordering?** Put `ORDER BY` in the outermost `SELECT`.
16. **Which DBMS/version is running?** Check `generate_series`, interval frames, `DECIMAL` types, and `ROUND` syntax.
17. **Has performance been measured?** Check `EXPLAIN` against realistic data volumes instead of guessing.

## 28. Summary

**Running totals, moving averages, and contribution percentages** are three SQL reporting patterns with very similar syntax yet distinct **calculation scopes**:

- Running totals use `SUM(...) OVER (ORDER BY ... ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)` to accumulate along the chosen ordering.
- Moving averages use `AVG(...) OVER (ORDER BY ... ROWS BETWEEN n PRECEDING AND CURRENT ROW)`, though `ROWS` counts rows; to average by calendar days, normalize the source to daily grain or use an appropriate time frame.
- Contribution percentages divide a **component value by a reference total**, typically using `SUM(...) OVER ()` or `SUM(...) OVER (PARTITION BY ...)` as the denominator and `NULLIF(..., 0)` to guard against division by zero.
- When you need one row per day or category, `GROUP BY` **before** applying windows; when you need one row per transaction, keep transaction grain and specify a deterministic sort key.
- `NULL`, zero, days with no rows, and uningested days **are not synonymous**. `COALESCE` and calendar-filling choices must reflect actual data rules.
- The same dollar amount can produce different shares **by day**, **by category**, **for the full period**, or **cumulatively**; column names and denominator descriptions must be unambiguous.

Once you get **data grain → ordering → frame → denominator** right, you can build trend and contribution metrics in SQL that are both business-accurate and straightforward to verify and extend.

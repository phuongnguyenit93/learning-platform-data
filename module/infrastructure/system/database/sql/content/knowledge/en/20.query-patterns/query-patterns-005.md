# Finding Gaps and Consecutive Sequences in SQL

A ticket-tracking system records numbers `1, 2, 3, 6, 7, 10`. We can ask two different questions:

- **Where are the gaps?** Over the range from 1 to 10, the numbers 4, 5, 8, and 9 are absent.
- **What are the consecutive sequences (*islands*)?** The existing data forms three sequences: `1–3`, `6–7`, and `10`.

This is the **gaps and islands** query pattern, very useful in Database SQL. It appears in daily login streaks, document numbering sequences, sensor readings, room booking schedules, effective-dated price tables, maintenance windows, operational status logs, and data quality checks.

The key does not lie in a single SQL function, but in defining **what makes two rows consecutive**. If rows have dates 10/01 and 10/03, they are two **consecutive records in data order**, yet **not two consecutive calendar days**. Likewise, two room bookings can overlap, touch at the boundary, or be separated by an actual gap.

This lesson builds query patterns from fundamentals to advanced cases in **PostgreSQL**: `LAG`, `LEAD`, `ROW_NUMBER`, `SUM(...) OVER`, `generate_series`, `NOT EXISTS`, daily streak grouping, and interval merging. Afterward, we compare corresponding techniques in MySQL, SQL Server, and Oracle Database.

## 1. Understanding Both Problems: Gaps and Islands

Consider a sorted sequence of numbers:

~~~text
Actual values:     1  2  3     6  7       10      12 13 14                20
Gaps:                       4  5      8  9     11          15 16 17 18 19
Islands:          [1--3]     [6--7]      [10]    [12--14]                 [20]
~~~

Three concepts to distinguish:

1. **Next row in the query**: the row immediately following under `ORDER BY`. For example, after 3 comes 6 in the actual dataset.
2. **Next value under the continuity rule**: if the step size is 1, after 3 must come 4; if the step is one day, after 10/02 must come 10/03.
3. **Gap**: a value or range of values that should have appeared under the **defined expected domain**, yet was not recorded.

A “gap” is not automatically a **bug**. Database sequences, voided invoice numbers, distributed ID generators, or store closure days can all produce legitimate gaps. Before writing SQL, define **the data domain and business rules**.

### 1.1. Common Questions

| Requirement | Output Shape | Common SQL Pattern |
| --- | --- | --- |
| Where do numbers jump? | One row per pair of bounding points with a gap | `LAG` or `LEAD` |
| Which exact numbers are missing from 1 to 20? | One row per missing value | Expected series + `NOT EXISTS` |
| What are the consecutive number ranges? | One row per island | `ROW_NUMBER` or start-of-island flag + running sum |
| How many consecutive active days does a user have? | Length of each streak | Deduplicate dates + group consecutive days |
| What is each user's longest streak? | One row per user | Island results + `MAX`/`ROW_NUMBER` |
| Which bookings overlap or touch? | Merged intervals | Running `MAX(end)` + group numbering |
| Where is free room time between bookings? | Unoccupied intervals | Merge intervals then `LEAD(start)` |

For every problem, also ask: **within which customer, store, or organization?** This determines `PARTITION BY` and `JOIN` key columns.

## 2. PostgreSQL Practice Dataset

The examples use temporary tables that persist within **a single PostgreSQL connection**. If you open a new session, re-run the `CREATE TEMP TABLE` and `INSERT` statements below.

### 2.1. Ticket Numbers by Department

~~~sql
CREATE TEMP TABLE so_phieu_gap (
    bo_phan_id INTEGER NOT NULL,
    so_phieu INTEGER NOT NULL,
    PRIMARY KEY (bo_phan_id, so_phieu)
);

INSERT INTO so_phieu_gap (bo_phan_id, so_phieu)
VALUES
    (10,  1), (10,  2), (10,  3),
    (10,  6), (10,  7),
    (10, 10),
    (10, 12), (10, 13), (10, 14),
    (10, 20),
    (20,  2), (20,  3),
    (20,  5), (20,  6),
    (20,  8);
~~~

The table has **15 rows**. Each row is **one ticket number belonging to a department**. The composite primary key `(bo_phan_id, so_phieu)` ensures one department cannot have two rows with the same ticket number, while two departments **are allowed** to share numbers.

| Department | Present Ticket Numbers | Consecutive Sequences |
| ---: | --- | --- |
| 10 | 1, 2, 3, 6, 7, 10, 12, 13, 14, 20 | 1–3; 6–7; 10; 12–14; 20 |
| 20 | 2, 3, 5, 6, 8 | 2–3; 5–6; 8 |

When looking for gaps **per department**, never merge both departments into a single shared sequence: missing number 4 in department 10 cannot be “filled” by a row from department 20.

### 2.2. Daily User Activity

~~~sql
CREATE TEMP TABLE nguoi_dung_gap (
    id INTEGER PRIMARY KEY,
    ten TEXT NOT NULL
);

INSERT INTO nguoi_dung_gap (id, ten)
VALUES
    (101, 'An'),
    (102, 'Bình'),
    (103, 'Chi'),
    (104, 'Dung');

CREATE TEMP TABLE hoat_dong_ngay_gap (
    nguoi_dung_id INTEGER NOT NULL
        REFERENCES nguoi_dung_gap(id),
    ngay DATE NOT NULL,
    so_phien INTEGER NOT NULL CHECK (so_phien >= 0),
    PRIMARY KEY (nguoi_dung_id, ngay)
);

INSERT INTO hoat_dong_ngay_gap
    (nguoi_dung_id, ngay, so_phien)
VALUES
    (101, DATE '2026-10-01', 2),
    (101, DATE '2026-10-02', 1),
    (101, DATE '2026-10-03', 4),
    (101, DATE '2026-10-06', 1),
    (101, DATE '2026-10-07', 3),
    (101, DATE '2026-10-10', 1),
    (101, DATE '2026-10-12', 2),
    (101, DATE '2026-10-13', 1),
    (101, DATE '2026-10-14', 2),
    (101, DATE '2026-10-20', 1),
    (102, DATE '2026-10-02', 1),
    (102, DATE '2026-10-04', 2),
    (102, DATE '2026-10-05', 1),
    (102, DATE '2026-10-06', 3),
    (102, DATE '2026-10-09', 1),
    (102, DATE '2026-10-10', 2),
    (102, DATE '2026-10-12', 1),
    (103, DATE '2026-10-06', 1);
~~~

The activity table has **18 rows**: user 101 has 10 recorded days, user 102 has 7 days, user 103 has 1 day, and user 104 **has zero days**. In this example, a row with `so_phien = 3` still represents **one active day**, not three days.

Expected sequences:

| User | Consecutive Calendar Day Streaks | Longest Streak |
| ---: | --- | ---: |
| 101 | 10/01–10/03; 10/06–10/07; 10/10; 10/12–10/14; 10/20 | 3 days |
| 102 | 10/02; 10/04–10/06; 10/09–10/10; 10/12 | 3 days |
| 103 | 10/06 | 1 day |
| 104 | No activity | 0 days |

**Lesson definition:** two days are consecutive if they differ by exactly **one calendar day**. If a problem asks for “consecutive working days”, “school days”, or “consecutive shifts”, replace that rule with a business calendar.

### 2.3. Inspecting Source Data

~~~sql
SELECT bo_phan_id, so_phieu
FROM so_phieu_gap
ORDER BY bo_phan_id, so_phieu;

SELECT nguoi_dung_id, ngay, so_phien
FROM hoat_dong_ngay_gap
ORDER BY nguoi_dung_id, ngay;
~~~

These `ORDER BY` clauses are solely for viewing the data. Physical storage order or `INSERT` order **does not guarantee** correct “before/after” analysis; always declare explicit ordering inside each window function when needed.

## 3. Detecting Gaps with LAG

`LAG(expr)` retrieves the value of the **immediately preceding row** within the ordered partition:

~~~sql
SELECT
    bo_phan_id,
    so_phieu,
    LAG(so_phieu) OVER (
        PARTITION BY bo_phan_id
        ORDER BY so_phieu
    ) AS so_phieu_truoc
FROM so_phieu_gap
ORDER BY bo_phan_id, so_phieu;
~~~

In department 10, ticket 6 has `so_phieu_truoc = 3`. The two numbers differ by 3, so **two numbers are missing in between**: 4 and 5. In department 20, ticket 5 has `so_phieu_truoc = 3`, so 4 is missing.

Diagram:

~~~mermaid
flowchart LR
    A["Department 10\n1, 2, 3"] -->|"LAG at 6 returns 3\nMissing 4, 5"| B["6, 7"]
    B -->|"LAG at 10 returns 7\nMissing 8, 9"| C["10"]
    C -->|"LAG at 12 returns 10\nMissing 11"| D["12, 13, 14"]
    D -->|"LAG at 20 returns 14\nMissing 15–19"| E["20"]
~~~

### 3.1. Counting Missing Values in Each Gap

~~~sql
WITH phieu_co_hang_truoc AS (
    SELECT
        bo_phan_id,
        so_phieu,
        LAG(so_phieu) OVER (
            PARTITION BY bo_phan_id
            ORDER BY so_phieu
        ) AS so_phieu_truoc
    FROM so_phieu_gap
)
SELECT
    bo_phan_id,
    so_phieu_truoc AS moc_truoc,
    so_phieu AS moc_sau,
    so_phieu - so_phieu_truoc - 1 AS so_gia_tri_thieu
FROM phieu_co_hang_truoc
WHERE so_phieu_truoc IS NOT NULL
  AND so_phieu > so_phieu_truoc + 1
ORDER BY bo_phan_id, moc_truoc;
~~~

Result:

| Department | Lower Bound | Upper Bound | Missing Count |
| ---: | ---: | ---: | ---: |
| 10 | 3 | 6 | 2 |
| 10 | 7 | 10 | 2 |
| 10 | 10 | 12 | 1 |
| 10 | 14 | 20 | 5 |
| 20 | 3 | 5 | 1 |
| 20 | 6 | 8 | 1 |

Explaining `so_phieu > so_phieu_truoc + 1`:

- If `so_phieu = so_phieu_truoc + 1`: two consecutive numbers, **no gap**.
- If `so_phieu > so_phieu_truoc + 1`: at least one integer is missing between the two bounds.
- The first row of a partition has `LAG = NULL`; there is no prior bound to infer an internal gap.

For a step-1 integer sequence, the formula is:

\[
\text{missing count} = \text{upper bound} - \text{lower bound} - 1.
\]

This formula **does not apply verbatim** if the domain increments by 5, counts only business days, or uses non-numeric codes.

### 3.2. Returning Start–End Bounds of Each Missing Range

~~~sql
WITH phieu_co_hang_truoc AS (
    SELECT
        bo_phan_id,
        so_phieu,
        LAG(so_phieu) OVER (
            PARTITION BY bo_phan_id
            ORDER BY so_phieu
        ) AS so_phieu_truoc
    FROM so_phieu_gap
)
SELECT
    bo_phan_id,
    so_phieu_truoc + 1 AS tu_so,
    so_phieu - 1 AS den_so,
    so_phieu - so_phieu_truoc - 1 AS so_luong_thieu
FROM phieu_co_hang_truoc
WHERE so_phieu_truoc IS NOT NULL
  AND so_phieu > so_phieu_truoc + 1
ORDER BY bo_phan_id, tu_so;
~~~

Department 10 returns four gaps: **4–5**, **8–9**, **11–11**, **15–19**. The range `11–11` means only **the single number 11** is missing; a single-value range is completely valid.

## 4. Using LEAD Instead of LAG

`LEAD(expr)` retrieves the value of the **immediately following row** in the ordering:

~~~sql
WITH phieu_co_hang_sau AS (
    SELECT
        bo_phan_id,
        so_phieu,
        LEAD(so_phieu) OVER (
            PARTITION BY bo_phan_id
            ORDER BY so_phieu
        ) AS so_phieu_sau
    FROM so_phieu_gap
)
SELECT
    bo_phan_id,
    so_phieu + 1 AS tu_so,
    so_phieu_sau - 1 AS den_so
FROM phieu_co_hang_sau
WHERE so_phieu_sau > so_phieu + 1
ORDER BY bo_phan_id, tu_so;
~~~

This SQL also returns the same six missing ranges as Section 3. It frames each gap from the **point before the gap**, whereas `LAG` frames it from the **point after the gap**.

### 4.1. Should You Choose LAG or LEAD?

| Question | Natural Perspective |
| --- | --- |
| “What is missing between this ticket and the previous one?” | `LAG` |
| “What numbers are missing from this ticket up to the next one?” | `LEAD` |
| “When was the user's immediately preceding login?” | `LAG` |
| “When does the next event occur?” | `LEAD` |

Both functions require **`PARTITION BY` on the right entity** and **`ORDER BY` defining the sequence**. Nothing inherently makes `LAG` faster than `LEAD` in general; the optimizer and actual query workload determine cost.

## 5. Gaps Between Observed Points Only, or Within an Expected Domain?

Gap detection via `LAG`/`LEAD` only finds **gaps lying between two existing values**.

For department 10, data starts at 1 and ends at 20. If the business expects numbers from **1 to 25**, then **21–25** are missing, yet `LAG`/`LEAD` over source rows **cannot infer** the upper bound 25.

To detect missing values **beyond either end of the observed data**, you need a declared expected domain:

- Number range `1..25`;
- Date range from store opening date to report end date;
- Organization's list of working days;
- List of configured schedule slots;
- Business-defined valid version or status range.

**Never treat `MIN(so_phieu)` and `MAX(so_phieu)` as the complete bounds of required data**: they represent only the span of rows observed so far.

### 5.1. Declaring Bounds Explicitly in a Parameter CTE

Example inspecting department 10 ticket numbers over `1..20`:

~~~sql
WITH gioi_han AS (
    SELECT
        10::integer AS bo_phan_id,
        1::integer AS tu_so,
        20::integer AS den_so
)
SELECT *
FROM gioi_han;
~~~

In applications, `bo_phan_id`, `tu_so`, and `den_so` should be passed as **query parameters** or read from a trusted configuration table, never guessed from observed gaps.

## 6. Listing Each Missing Value with generate_series and NOT EXISTS

If you want **each missing number as its own row** rather than just gap bounds, PostgreSQL can generate the reference domain with `generate_series`.

~~~sql
WITH gioi_han AS (
    SELECT
        10::integer AS bo_phan_id,
        1::integer AS tu_so,
        20::integer AS den_so
),
tat_ca_so AS (
    SELECT
        g.bo_phan_id,
        gs.so_phieu
    FROM gioi_han AS g
    CROSS JOIN LATERAL generate_series(g.tu_so, g.den_so, 1)
        AS gs(so_phieu)
)
SELECT
    s.bo_phan_id,
    s.so_phieu AS so_con_thieu
FROM tat_ca_so AS s
WHERE NOT EXISTS (
    SELECT 1
    FROM so_phieu_gap AS p
    WHERE p.bo_phan_id = s.bo_phan_id
      AND p.so_phieu = s.so_phieu
)
ORDER BY s.so_phieu;
~~~

Result is ten numbers:

~~~text
4, 5, 8, 9, 11, 15, 16, 17, 18, 19
~~~

Key points:

1. The `gioi_han` CTE defines the **expected domain**.
2. `generate_series(1,20,1)` generates all 20 numbers.
3. `NOT EXISTS` asks **“does this number appear in department 10?”**.
4. Only numbers **with no matching row** in the real table are kept.

### 6.1. Same Problem with LEFT JOIN

~~~sql
WITH tat_ca_so AS (
    SELECT generate_series(1, 20) AS so_phieu
)
SELECT s.so_phieu
FROM tat_ca_so AS s
LEFT JOIN so_phieu_gap AS p
    ON p.bo_phan_id = 10
   AND p.so_phieu = s.so_phieu
WHERE p.so_phieu IS NULL
ORDER BY s.so_phieu;
~~~

Also returns the ten missing numbers. Because `p.so_phieu` is part of the primary key, it cannot be `NULL` in any real source row; `p.so_phieu IS NULL` after `LEFT JOIN` therefore identifies **unmatched** rows.

`NOT EXISTS` and `LEFT JOIN ... IS NULL` are two common **anti-join** patterns. On equivalent datasets and conditions, they produce the same result; performance should be judged from execution plans rather than assuming one is always faster.

### 6.2. Avoid NOT IN on Nullable Columns

~~~sql
-- Watch out if the subquery list can contain NULL:
-- WHERE s.so_phieu NOT IN (SELECT so_phieu FROM bang_nguon)
~~~

In SQL, `NOT IN` evaluates to `UNKNOWN` rather than `TRUE` whenever the subquery returns any `NULL`, unexpectedly filtering out unmatched numbers. Our sample table has a `NOT NULL` primary key, but in staging tables or nullable sources this risk is very real. For key-based missing checks, `NOT EXISTS` expresses the intent more safely.

### 6.3. Avoid Generating Unnecessarily Huge Domains

A series from 1 to one billion generates **one billion intermediate rows**, consuming massive resources. If you only need **gap ranges**, `LAG`/`LEAD` is usually far better. If you truly need individual missing values for reporting, constrain the bounds, chunk the range, and check row counts before generating data.

## 7. Finding Consecutive Sequences (Islands) with ROW_NUMBER

An elegant insight of the *islands* pattern is that for a **unique integer sequence incrementing by step 1**, the quantity

\[
\text{island key} = \text{value} - \text{row number}
\]

remains **constant** across a consecutive sequence.

Consider department 10:

| `so_phieu` | `ROW_NUMBER()` | `so_phieu - ROW_NUMBER()` | Island |
| ---: | ---: | ---: | --- |
| 1 | 1 | 0 | 1–3 |
| 2 | 2 | 0 | 1–3 |
| 3 | 3 | 0 | 1–3 |
| 6 | 4 | 2 | 6–7 |
| 7 | 5 | 2 | 6–7 |
| 10 | 6 | 4 | 10 |
| 12 | 7 | 5 | 12–14 |
| 13 | 8 | 5 | 12–14 |
| 14 | 9 | 5 | 12–14 |
| 20 | 10 | 10 | 20 |

Within `1,2,3`, both the value and row number increment by 1, so the difference stays 0. When jumping from 3 to 6, the value jumps by 3 while the row number increments by 1, changing the difference from 0 to 2: **a new island begins**.

### 7.1. Writing the SQL with CTEs

~~~sql
WITH phieu_danh_so AS (
    SELECT
        bo_phan_id,
        so_phieu,
        ROW_NUMBER() OVER (
            PARTITION BY bo_phan_id
            ORDER BY so_phieu
        ) AS stt
    FROM so_phieu_gap
),
phieu_co_khoa_day AS (
    SELECT
        bo_phan_id,
        so_phieu,
        so_phieu::bigint - stt AS khoa_day
    FROM phieu_danh_so
)
SELECT
    bo_phan_id,
    MIN(so_phieu) AS tu_so,
    MAX(so_phieu) AS den_so,
    COUNT(*) AS do_dai_day
FROM phieu_co_khoa_day
GROUP BY bo_phan_id, khoa_day
ORDER BY bo_phan_id, tu_so;
~~~

Result:

| Department | From | To | Island Length |
| ---: | ---: | ---: | ---: |
| 10 | 1 | 3 | 3 |
| 10 | 6 | 7 | 2 |
| 10 | 10 | 10 | 1 |
| 10 | 12 | 14 | 3 |
| 10 | 20 | 20 | 1 |
| 20 | 2 | 3 | 2 |
| 20 | 5 | 6 | 2 |
| 20 | 8 | 8 | 1 |

**Why `GROUP BY bo_phan_id, khoa_day`?** An island key value can coincide across **two different departments**. Grouping only by `khoa_day` would merge an island from department 10 with an island from department 20, corrupting the result.

### 7.2. Why Cast to BIGINT?

`ROW_NUMBER()` in PostgreSQL returns `BIGINT`. `so_phieu` is `INTEGER`. Writing `so_phieu::bigint - stt` makes the subtraction type explicit and avoids implicit-cast surprises; for data near extreme numeric limits, also watch for overflow when subtracting or adding bounds.

### 7.3. Limitations of Value Minus ROW_NUMBER

This trick works for **step-1 monotonically increasing data with no duplicates in each partition**. It breaks if:

- The same number appears twice due to undeduplicated data;
- The continuity rule has step 5 or a variable step;
- Ticket numbers do not follow standard arithmetic progression;
- You need to merge **overlapping** intervals rather than discrete points;
- You need business days excluding weekends or holidays.

In those cases, adjust the island key or use the **start-of-island flag + running sum** pattern in the following sections.

## 8. Finding Islands with LAG and Running Sum

Instead of subtracting `ROW_NUMBER()`, you can explicitly flag **each time a new island starts**:

~~~sql
WITH phieu_co_truoc AS (
    SELECT
        bo_phan_id,
        so_phieu,
        LAG(so_phieu) OVER (
            PARTITION BY bo_phan_id
            ORDER BY so_phieu
        ) AS so_truoc
    FROM so_phieu_gap
),
co_dau_day AS (
    SELECT
        *,
        CASE
            WHEN so_truoc IS NULL THEN 1
            WHEN so_phieu > so_truoc + 1 THEN 1
            ELSE 0
        END AS bat_dau_day_moi
    FROM phieu_co_truoc
),
co_ma_day AS (
    SELECT
        *,
        SUM(bat_dau_day_moi) OVER (
            PARTITION BY bo_phan_id
            ORDER BY so_phieu
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS ma_day
    FROM co_dau_day
)
SELECT
    bo_phan_id,
    MIN(so_phieu) AS tu_so,
    MAX(so_phieu) AS den_so,
    COUNT(*) AS do_dai_day
FROM co_ma_day
GROUP BY bo_phan_id, ma_day
ORDER BY bo_phan_id, tu_so;
~~~

This also returns the same **eight islands** as Section 7.

Layer-by-layer explanation:

1. `phieu_co_truoc` fetches the immediately preceding ticket number via `LAG`.
2. `co_dau_day` marks **1** if it is the first row in the partition or if the current value exceeds the previous value plus 1.
3. `co_ma_day` takes the running sum of the `1` flags, producing island IDs `1,1,1,2,2,3,4,4,4,5` in department 10.
4. `GROUP BY bo_phan_id, ma_day` aggregates each island to get its bounds and length.

### 8.1. When to Choose Flag + Running Sum?

This approach scales cleanly when “adjacent” is defined by a **compound business rule**:

~~~sql
CASE
    WHEN gia_tri_truoc IS NULL THEN 1
    WHEN ngay - ngay_truoc > 1 THEN 1
    WHEN trang_thai IS DISTINCT FROM trang_thai_truoc THEN 1
    ELSE 0
END
~~~

For example, a streak remains unbroken only when **dates are consecutive AND status is unchanged**. Here, **multiple conditions**—not simple arithmetic difference—determine where an island splits.

### 8.2. Why Are Multiple CTEs Needed?

In PostgreSQL, you cannot directly nest one window function inside the argument of another window function at the same query level. Splitting into CTEs—computing `LAG` first, creating flags next, and then running `SUM(...) OVER`—is clear and valid.

CTEs do not guarantee each step is materialized; they are primarily a way to **structure layered calculations**.

## 9. Detecting Consecutive Day Streaks (*Daily Streaks*)

Now consider the requirement: **during which consecutive date stretches was each user active?**

For PostgreSQL `DATE` values, `DATE - INTEGER` yields a date shifted backward by that many days. This lets us adapt the `value - ROW_NUMBER` trick from integers to dates.

### 9.1. ROW_NUMBER and Date Island Key

~~~sql
WITH ngay_danh_so AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id
            ORDER BY ngay
        ) AS stt
    FROM hoat_dong_ngay_gap
),
ngay_co_khoa_day AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ngay - stt::integer AS khoa_day
    FROM ngay_danh_so
)
SELECT
    nguoi_dung_id,
    MIN(ngay) AS tu_ngay,
    MAX(ngay) AS den_ngay,
    COUNT(*) AS so_ngay_lien_tiep
FROM ngay_co_khoa_day
GROUP BY nguoi_dung_id, khoa_day
ORDER BY nguoi_dung_id, tu_ngay;
~~~

Result:

| User | From Date | To Date | Days |
| ---: | --- | --- | ---: |
| 101 | 10/01 | 10/03 | 3 |
| 101 | 10/06 | 10/07 | 2 |
| 101 | 10/10 | 10/10 | 1 |
| 101 | 10/12 | 10/14 | 3 |
| 101 | 10/20 | 10/20 | 1 |
| 102 | 10/02 | 10/02 | 1 |
| 102 | 10/04 | 10/06 | 3 |
| 102 | 10/09 | 10/10 | 2 |
| 102 | 10/12 | 10/12 | 1 |
| 103 | 10/06 | 10/06 | 1 |

User 104 does not appear because they have **no activity** to form a streak.

### 9.2. Why Does Date Minus ROW_NUMBER Stay Constant Within a Streak?

Look at user 101:

| Date | Row Number | `ngay - stt::int` |
| --- | ---: | --- |
| 10/01 | 1 | 09/30 |
| 10/02 | 2 | 09/30 |
| 10/03 | 3 | 09/30 |
| 10/06 | 4 | 10/02 |
| 10/07 | 5 | 10/02 |
| 10/10 | 6 | 10/04 |
| 10/12 | 7 | 10/05 |
| 10/13 | 8 | 10/05 |
| 10/14 | 9 | 10/05 |
| 10/20 | 10 | 10/10 |

Within a streak, the date advances by **1** and the row number also advances by **1**, so their difference remains constant. When the date jumps over a gap, the difference shifts.

`khoa_day` is a **temporary grouping key in the query**, not the actual start date of the streak. For instance, streak 10/01–10/03 has key 09/30; always use `MIN(ngay)` for the start date.

### 9.3. Streak Length: COUNT or Date Difference?

Because the table has `PRIMARY KEY (nguoi_dung_id, ngay)`, each user has at most **one row per day**. For consecutive streaks, `COUNT(*)` equals the number of days.

If the source table records **individual logins** and a user can log in five times on the same day, running `COUNT(*)` on raw events counts **events**, not days. Deduplicate by **user + date** before numbering.

## 10. Deduplicating Before Finding Streaks

Suppose the source is an event-level log:

~~~sql
CREATE TEMP TABLE su_kien_dang_nhap_gap (
    id INTEGER PRIMARY KEY,
    nguoi_dung_id INTEGER NOT NULL,
    thoi_diem TIMESTAMPTZ NOT NULL
);

INSERT INTO su_kien_dang_nhap_gap
    (id, nguoi_dung_id, thoi_diem)
VALUES
    (1, 101, TIMESTAMPTZ '2026-10-01 08:00:00+07'),
    (2, 101, TIMESTAMPTZ '2026-10-01 18:00:00+07'),
    (3, 101, TIMESTAMPTZ '2026-10-02 09:00:00+07'),
    (4, 101, TIMESTAMPTZ '2026-10-03 10:00:00+07'),
    (5, 102, TIMESTAMPTZ '2026-10-04 12:00:00+07');
~~~

User 101 has **4 events** across only **3 active days**. Running `ROW_NUMBER` directly over the four events puts 10/01 **twice**, shifting `ngay - ROW_NUMBER()` within the same day and splitting the group incorrectly.

A safe pattern:

~~~sql
WITH ngay_hoat_dong AS (
    SELECT DISTINCT
        nguoi_dung_id,
        (thoi_diem AT TIME ZONE 'Asia/Ho_Chi_Minh')::date AS ngay
    FROM su_kien_dang_nhap_gap
),
ngay_danh_so AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id
            ORDER BY ngay
        ) AS stt
    FROM ngay_hoat_dong
),
co_khoa_nhom AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ngay - stt::integer AS khoa_day
    FROM ngay_danh_so
)
SELECT
    nguoi_dung_id,
    MIN(ngay) AS tu_ngay,
    MAX(ngay) AS den_ngay,
    COUNT(*) AS so_ngay
FROM co_khoa_nhom
GROUP BY nguoi_dung_id, khoa_day
ORDER BY nguoi_dung_id, tu_ngay;
~~~

Result for user 101: **one streak 10/01–10/03 of 3 days**; user 102: **one streak 10/04 of 1 day**.

### 10.1. Date in Which Time Zone?

With `TIMESTAMPTZ`, one instant can fall on **different calendar dates in different time zones**. Here we explicitly select `Asia/Ho_Chi_Minh` before casting to `DATE`. If an application serves multiple time zones, determine the **user's, store's, or organization's time zone** per business rules before computing streaks.

Never blindly cast `timestamp` to date using the database session time zone if the report requires another local date.

### 10.2. DISTINCT Must Use the Right Key

`SELECT DISTINCT nguoi_dung_id, ngay` means **one row per user per day**. Writing only `SELECT DISTINCT ngay` mixes active days across users and loses partition separation.

## 11. Finding Each User's Longest Streak

From the streaks in Section 9, we can find the **longest consecutive length**:

~~~sql
WITH ngay_danh_so AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id ORDER BY ngay
        ) AS stt
    FROM hoat_dong_ngay_gap
),
co_khoa_day AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ngay - stt::integer AS khoa_day
    FROM ngay_danh_so
),
cac_day AS (
    SELECT
        nguoi_dung_id,
        MIN(ngay) AS tu_ngay,
        MAX(ngay) AS den_ngay,
        COUNT(*) AS so_ngay
    FROM co_khoa_day
    GROUP BY nguoi_dung_id, khoa_day
),
day_dai_nhat AS (
    SELECT
        nguoi_dung_id,
        MAX(so_ngay) AS do_dai_lon_nhat
    FROM cac_day
    GROUP BY nguoi_dung_id
)
SELECT
    u.id AS nguoi_dung_id,
    u.ten,
    COALESCE(d.do_dai_lon_nhat, 0) AS so_ngay_lien_tiep_lon_nhat
FROM nguoi_dung_gap AS u
LEFT JOIN day_dai_nhat AS d
    ON d.nguoi_dung_id = u.id
ORDER BY u.id;
~~~

Result:

| User | Name | Longest Streak |
| ---: | --- | ---: |
| 101 | An | 3 |
| 102 | Bình | 3 |
| 103 | Chi | 1 |
| 104 | Dung | 0 |

`LEFT JOIN` preserves user 104 who has no events; `COALESCE(...,0)` here expresses **“zero active days, hence longest streak is 0”**. Do not routinely substitute 0 for `NULL` across unrelated metrics.

### 11.1. Also Retrieving the Bounds of the Longest Streak

If you also want the **start and end dates** of the longest streak, `MAX(so_ngay)` alone is not enough. Rank the streaks:

~~~sql
WITH ngay_danh_so AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id ORDER BY ngay
        ) AS stt
    FROM hoat_dong_ngay_gap
),
co_khoa_day AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ngay - stt::integer AS khoa_day
    FROM ngay_danh_so
),
cac_day AS (
    SELECT
        nguoi_dung_id,
        MIN(ngay) AS tu_ngay,
        MAX(ngay) AS den_ngay,
        COUNT(*) AS so_ngay
    FROM co_khoa_day
    GROUP BY nguoi_dung_id, khoa_day
),
day_xep_hang AS (
    SELECT
        *,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id
            ORDER BY so_ngay DESC, den_ngay DESC, tu_ngay DESC
        ) AS thu_hang
    FROM cac_day
)
SELECT nguoi_dung_id, tu_ngay, den_ngay, so_ngay
FROM day_xep_hang
WHERE thu_hang = 1
ORDER BY nguoi_dung_id;
~~~

User 101 has **two 3-day streaks**: 10/01–10/03 and 10/12–10/14. The query above uses a tie-breaker **preferring the streak ending later**, so it selects **10/12–10/14**. If the business needs **all tied longest streaks**, use `RANK()` or compare against `MAX` rather than `ROW_NUMBER() = 1`.

### 11.2. “Current Streak” Differs from “All-Time Longest Streak”

User 101's longest streak is 3 days, yet **their last active date is 10/20**, forming only a 1-day streak. If you need the streak **as of a reporting date**, verify whether the user was active on that date or the latest eligible date.

For example, a report as of `DATE '2026-10-20'` may require the streak ending **exactly on 10/20**. Filter streaks with `den_ngay = DATE '2026-10-20'` after computing streaks over the relevant history. Never assume “the last streak in the data” is automatically “the active streak as of today”, because data may be stale or the user may have been inactive for days.

## 12. Finding Missing Days with a Reference Calendar

`LAG` detects **gaps lying between two recorded dates**. To list **every missing date** across a reporting window, use a reference calendar.

Example: check user 101's activity **from 10/01 to 10/14**, inclusive on both ends:

~~~sql
WITH lich_ngay AS (
    SELECT gs::date AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01 00:00:00',
        TIMESTAMP '2026-10-14 00:00:00',
        INTERVAL '1 day'
    ) AS gs
)
SELECT
    l.ngay AS ngay_khong_co_hoat_dong
FROM lich_ngay AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM hoat_dong_ngay_gap AS a
    WHERE a.nguoi_dung_id = 101
      AND a.ngay = l.ngay
)
ORDER BY l.ngay;
~~~

Result:

~~~text
10/04, 10/05, 10/08, 10/09, 10/11
~~~

**Difference from internal gaps:** a reference calendar can reveal missing dates at the start or end of the range even when no surrounding records exist. Extending the window to 10/22 also flags 10/21 and 10/22 as missing, even though user 101's last row is 10/20.

### 12.1. Calendar for All Users

To check **every user, including users who have never been active**, build a user × date grid:

~~~sql
WITH lich_ngay AS (
    SELECT gs::date AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01 00:00:00',
        TIMESTAMP '2026-10-07 00:00:00',
        INTERVAL '1 day'
    ) AS gs
),
moi_nguoi_moi_ngay AS (
    SELECT
        u.id AS nguoi_dung_id,
        u.ten,
        l.ngay
    FROM nguoi_dung_gap AS u
    CROSS JOIN lich_ngay AS l
)
SELECT
    x.nguoi_dung_id,
    x.ten,
    x.ngay
FROM moi_nguoi_moi_ngay AS x
WHERE NOT EXISTS (
    SELECT 1
    FROM hoat_dong_ngay_gap AS a
    WHERE a.nguoi_dung_id = x.nguoi_dung_id
      AND a.ngay = x.ngay
)
ORDER BY x.nguoi_dung_id, x.ngay;
~~~

Over 7 days and 4 users, `moi_nguoi_moi_ngay` has **28 expected rows**. User 104 has no activity and appears with **all 7 days missing**.

**Scale warning:** a grid of 100,000 users × 365 days generates **36.5 million rows** just to begin comparing. For large reports, constrain users and dates, partition data, or use prebuilt calendar/summary tables.

### 12.2. Missing Activity Days Are Not Always Violations

An inactive day might be a holiday, a collection outage, or before the user signed up. If the requirement targets **mandatory working days**, join to a **working calendar table** and check only dates marked mandatory. Generating all calendar days does not encode business obligations.

## 13. Gaps Across Working Days Only and Holidays

For working days, the consecutive step is not fixed at `ngay + 1`. Friday and the following Monday are **not adjacent on the calendar**, yet may be **consecutive on the work schedule** when Saturday and Sunday are off.

A general pattern uses a calendar table:

~~~sql
-- The lich_lam_viec table below illustrates the model and has not been
-- created in the practice dataset.
-- Columns: ngay DATE, la_ngay_lam_viec BOOLEAN,
--          thu_tu_ngay_lam_viec INTEGER
~~~

Idea:

1. Build `lich_lam_viec` with one row per date, flagging weekends/holidays/non-working shifts per **organization**.
2. Assign a sequential integer **only to working days**: `1,2,3,...`.
3. `JOIN` activity rows to the working calendar to fetch `thu_tu_ngay_lam_viec`.
4. Apply **working-day sequence number minus `ROW_NUMBER()`** over the recorded working days.

Pattern:

~~~sql
-- Pattern assumes an appropriate calendar table exists.
WITH ngay_hoat_dong_hop_le AS (
    SELECT DISTINCT
        a.nguoi_dung_id,
        l.thu_tu_ngay_lam_viec
    FROM hoat_dong_ngay_gap AS a
    JOIN lich_lam_viec AS l
      ON l.ngay = a.ngay
    WHERE l.la_ngay_lam_viec = TRUE
),
co_so_thu_tu AS (
    SELECT
        nguoi_dung_id,
        thu_tu_ngay_lam_viec,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id
            ORDER BY thu_tu_ngay_lam_viec
        ) AS rn
    FROM ngay_hoat_dong_hop_le
)
SELECT
    nguoi_dung_id,
    MIN(thu_tu_ngay_lam_viec) AS tu_thu_tu,
    MAX(thu_tu_ngay_lam_viec) AS den_thu_tu,
    COUNT(*) AS so_ngay_lam_viec_lien_tiep
FROM co_so_thu_tu
GROUP BY nguoi_dung_id, thu_tu_ngay_lam_viec - rn
ORDER BY nguoi_dung_id, tu_thu_tu;
~~~

Do not run verbatim without a matching `lich_lam_viec` table. The goal here is **replacing step-1 calendar days with step-1 working-day sequence numbers**.

## 14. Multiple Independent Sequences: Composite Keys and Organizational Scope

In practice, ticket numbers may be issued **independently per organization and department**. Then the identifying key might be `(to_chuc_id, bo_phan_id, so_phieu)`.

Corresponding window pattern:

~~~sql
-- Illustrative over hypothetical table phieu_da_to_chuc.
SELECT
    to_chuc_id,
    bo_phan_id,
    so_phieu,
    LAG(so_phieu) OVER (
        PARTITION BY to_chuc_id, bo_phan_id
        ORDER BY so_phieu
    ) AS so_truoc
FROM phieu_da_to_chuc;
~~~

If you only write `PARTITION BY bo_phan_id`, ticket numbers from two organizations sharing a department ID get merged into one sequence. Gap or island detection then operates on the **wrong data scope**.

**Rule:** every column defining “one independent sequence” must appear in `PARTITION BY` and the outer `GROUP BY`. Never assume columns sharing a name or type form one global sequence when their business keys differ.

## 15. LAG, ROW_NUMBER, and Duplicate Data

Gaps-and-islands patterns are highly sensitive to **duplicates at the analyzed grain**.

Suppose a raw event table contains numbers:

~~~text
1, 2, 2, 3, 6, 7
~~~

Using `ROW_NUMBER()` directly:

| Number | RN by Number | Number - RN |
| ---: | ---: | ---: |
| 1 | 1 | 0 |
| 2 | 2 | 0 |
| 2 | 3 | -1 |
| 3 | 4 | -1 |
| 6 | 5 | 1 |
| 7 | 6 | 1 |

The two `2`s receive **different row numbers**, shifting the island key right in the middle of `1,2,3`. Row `3` even gets grouped with the second `2` instead of forming the valid sequence.

Fix this by extracting **unique values per partition** first:

~~~sql
-- Pattern when the source is a raw table that may contain duplicates:
WITH phieu_khong_trung AS (
    SELECT DISTINCT bo_phan_id, so_phieu
    FROM bang_phieu_tho
),
co_rn AS (
    SELECT
        bo_phan_id,
        so_phieu,
        ROW_NUMBER() OVER (
            PARTITION BY bo_phan_id
            ORDER BY so_phieu
        ) AS rn
    FROM phieu_khong_trung
)
SELECT
    bo_phan_id,
    MIN(so_phieu) AS tu_so,
    MAX(so_phieu) AS den_so
FROM co_rn
GROUP BY bo_phan_id, so_phieu::bigint - rn
ORDER BY bo_phan_id, tu_so;
~~~

`bang_phieu_tho` is a **hypothetical table name** illustrating the duplication bug, not part of the created dataset. `so_phieu_gap` in Section 2 has a primary key and thus **cannot contain duplicate department–ticket pairs**.

### 15.1. Can DENSE_RANK Replace DISTINCT?

With duplicate values, `DENSE_RANK()` assigns the same rank to equal values. That can keep the island key unchanged across duplicate records, yet **`COUNT(*)` afterward will still count duplicate rows**. When you need the **count of distinct values** or **distinct days** in a streak, the cleanest approach is normalizing the source to one row per value with `DISTINCT` or `GROUP BY` before applying the algorithm.

### 15.2. NULL in Sequence Values

`ROW_NUMBER` still assigns numbers to `NULL` rows entering the window, but `gia_tri - rn` yields `NULL` when `gia_tri IS NULL`, making the grouping key meaningless for arithmetic continuity. Sequence-defining columns should have **valid, non-NULL values and uniqueness** enforced before calculation. Never arbitrarily `COALESCE(gia_tri,0)` as that turns missing data into an actual numeric 0.

## 16. Sequences Incrementing by a Step Other Than 1

Not every consecutive sequence increments by 1. For example, sensors reporting every **5 minutes**, or valid ticket numbers `100, 105, 110, 120, 125`.

If the valid step is `5`, compare:

~~~sql
LAG(gia_tri) OVER (... ORDER BY gia_tri)
~~~

and start a new island when:

~~~sql
gia_tri - gia_tri_truoc <> 5
~~~

As long as values are sorted ascending and semantically deduplicated, you can construct the grouping key:

\[
\text{island key} = \text{value} - 5 \times \text{ROW_NUMBER()}.
\]

Standalone PostgreSQL example:

~~~sql
WITH so_mau(gia_tri) AS (
    VALUES (100), (105), (110), (120), (125)
),
co_stt AS (
    SELECT
        gia_tri,
        ROW_NUMBER() OVER (ORDER BY gia_tri) AS rn
    FROM so_mau
),
co_khoa AS (
    SELECT
        gia_tri,
        gia_tri::bigint - 5 * rn AS khoa_day
    FROM co_stt
)
SELECT
    MIN(gia_tri) AS tu_so,
    MAX(gia_tri) AS den_so,
    COUNT(*) AS so_phan_tu
FROM co_khoa
GROUP BY khoa_day
ORDER BY tu_so;
~~~

Result: island **100–110** with 3 elements and island **120–125** with 2 elements. Value 115 is absent, so the two islands cannot merge.

### 16.1. When Step Size Is Variable

If a system follows shift schedules, opening hours, holidays, or variable intervals, `gia_tri - buoc * rn` is insufficient. Map records to a **valid business sequence index**, such as `thu_tu_ca` or `thu_tu_ngay_lam_viec`, and group on that index; or use a start-of-island flag with business-defined continuity rules.

## 17. State-Based Sequences and Combined Conditions

A log may record daily state:

~~~sql
CREATE TEMP TABLE trang_thai_ngay_gap (
    thiet_bi_id INTEGER NOT NULL,
    ngay DATE NOT NULL,
    trang_thai TEXT NOT NULL,
    PRIMARY KEY (thiet_bi_id, ngay)
);

INSERT INTO trang_thai_ngay_gap
    (thiet_bi_id, ngay, trang_thai)
VALUES
    (1, DATE '2026-10-01', 'ON'),
    (1, DATE '2026-10-02', 'ON'),
    (1, DATE '2026-10-03', 'OFF'),
    (1, DATE '2026-10-04', 'OFF'),
    (1, DATE '2026-10-06', 'OFF'),
    (1, DATE '2026-10-07', 'ON'),
    (1, DATE '2026-10-08', 'ON'),
    (2, DATE '2026-10-01', 'ON'),
    (2, DATE '2026-10-03', 'ON');
~~~

Requirement: **a sequence is continuous only when days are consecutive AND status is identical**. Device 1 has sequences:

~~~text
10/01–10/02: ON
10/03–10/04: OFF
10/06:       OFF  (split because 10/05 is missing)
10/07–10/08: ON
~~~

If you only use `PARTITION BY thiet_bi_id, trang_thai`, returning `ON` days after an `OFF` stretch could merge across other rules. A cleaner, general solution defines **split points across both conditions**:

~~~sql
WITH co_hang_truoc AS (
    SELECT
        thiet_bi_id,
        ngay,
        trang_thai,
        LAG(ngay) OVER (
            PARTITION BY thiet_bi_id
            ORDER BY ngay
        ) AS ngay_truoc,
        LAG(trang_thai) OVER (
            PARTITION BY thiet_bi_id
            ORDER BY ngay
        ) AS trang_thai_truoc
    FROM trang_thai_ngay_gap
),
co_dau_day AS (
    SELECT
        *,
        CASE
            WHEN ngay_truoc IS NULL THEN 1
            WHEN ngay > ngay_truoc + 1 THEN 1
            WHEN trang_thai IS DISTINCT FROM trang_thai_truoc THEN 1
            ELSE 0
        END AS bat_dau_day
    FROM co_hang_truoc
),
co_ma_day AS (
    SELECT
        *,
        SUM(bat_dau_day) OVER (
            PARTITION BY thiet_bi_id
            ORDER BY ngay
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS ma_day
    FROM co_dau_day
)
SELECT
    thiet_bi_id,
    MIN(ngay) AS tu_ngay,
    MAX(ngay) AS den_ngay,
    MIN(trang_thai) AS trang_thai,
    COUNT(*) AS so_ngay
FROM co_ma_day
GROUP BY thiet_bi_id, ma_day
ORDER BY thiet_bi_id, tu_ngay;
~~~

`MIN(trang_thai)` in the output is valid for **this dataset and rule** because each `ma_day` guarantees every row in the island shares **the exact same status**. It does not mean `MIN` is generally the right status selector if the flag condition is wrong.

### 17.1. Consecutive Dates with Different States

Device 1's dates 10/02 and 10/03 are one day apart, yet `ON → OFF`, so the island must split. Dates 10/04 and 10/06 are both `OFF`, yet two days apart, so they must also split. Clearly, **“consecutive sequence” always requires an explicit adjacency definition**.

## 18. Time Intervals: Different from Discrete Points

Up to here, each source row could be viewed as **one point** on a number line or timeline. Many systems instead store **time intervals with start and end**:

- A room is booked from 09:00 to 10:00;
- Another booking runs from 09:30 to 09:45;
- A work session runs from 10:00 to 11:00.

Now we must decide:

1. Should **overlapping** intervals be merged?
2. Should **adjacent/touching** intervals (interval A ends right as interval B starts) count as continuous?
3. Is the end boundary inclusive or exclusive?

A standard choice is **half-open intervals** `[bat_dau, ket_thuc)`: including start, **excluding** end. Under this convention, `[09:00, 10:00)` and `[10:00, 11:00)` **do not overlap**, yet are **contiguous with zero gap**.

### 18.1. Creating Room Booking History Data

~~~sql
CREATE TEMP TABLE lich_phong_gap (
    id INTEGER PRIMARY KEY,
    phong_id TEXT NOT NULL,
    bat_dau TIMESTAMPTZ NOT NULL,
    ket_thuc TIMESTAMPTZ NOT NULL,
    CHECK (ket_thuc > bat_dau)
);

INSERT INTO lich_phong_gap
    (id, phong_id, bat_dau, ket_thuc)
VALUES
    (1, 'A',
     TIMESTAMPTZ '2026-10-01 09:00:00+07',
     TIMESTAMPTZ '2026-10-01 10:00:00+07'),
    (2, 'A',
     TIMESTAMPTZ '2026-10-01 09:30:00+07',
     TIMESTAMPTZ '2026-10-01 09:45:00+07'),
    (3, 'A',
     TIMESTAMPTZ '2026-10-01 10:00:00+07',
     TIMESTAMPTZ '2026-10-01 11:00:00+07'),
    (4, 'A',
     TIMESTAMPTZ '2026-10-01 12:00:00+07',
     TIMESTAMPTZ '2026-10-01 12:30:00+07'),
    (5, 'A',
     TIMESTAMPTZ '2026-10-01 12:15:00+07',
     TIMESTAMPTZ '2026-10-01 13:00:00+07'),
    (6, 'A',
     TIMESTAMPTZ '2026-10-01 14:00:00+07',
     TIMESTAMPTZ '2026-10-01 14:30:00+07'),
    (7, 'B',
     TIMESTAMPTZ '2026-10-01 09:00:00+07',
     TIMESTAMPTZ '2026-10-01 09:15:00+07'),
    (8, 'B',
     TIMESTAMPTZ '2026-10-01 09:30:00+07',
     TIMESTAMPTZ '2026-10-01 10:00:00+07');
~~~

For room A:

~~~text
09:00       10:00       11:00       12:00       13:00       14:00   14:30
|-------------|-----------|            |-----------|            |-------|
   [1]       [3]                      [4] + [5]                  [6]
     [2] lies completely inside [1]
<--- busy block 09:00–11:00 --->  gap  <--- 12:00–13:00 --> gap <14:00–14:30>
~~~

Under the rule **merge overlapping or touching intervals**, room A has three busy blocks:

- 09:00–11:00 (rows 1, 2, 3);
- 12:00–13:00 (rows 4, 5);
- 14:00–14:30 (row 6).

Two gaps **within the known schedule** are 11:00–12:00 and 13:00–14:00. Room B has a gap from 09:15–09:30.

## 19. Why LAG(ket_thuc) Is Not Enough to Merge Intervals

An initial idea is: sort by `bat_dau`, then use `LAG(ket_thuc)` to compare the current interval's start against the **immediately preceding** interval's end. However, nested intervals prove this fails.

Room A example:

| ID | Start | End |
| ---: | --- | --- |
| 1 | 09:00 | 10:00 |
| 2 | 09:30 | 09:45 |
| 3 | 10:00 | 11:00 |

At row 3, `LAG(ket_thuc)` from row 2 is **09:45**, while row 3 starts at **10:00**, looking like a 15-minute gap. Yet **row 1** extends to **10:00**, connecting seamlessly to row 3. The entire stretch has **no gap**.

Therefore, when merging intervals that **may overlap or nest**, compare the current `bat_dau` against the **furthest end time across all preceding intervals**, not just the `ket_thuc` of the single prior row.

### 19.1. Computing the Maximum End Time of All Preceding Rows

~~~sql
SELECT
    phong_id,
    id,
    bat_dau,
    ket_thuc,
    MAX(ket_thuc) OVER (
        PARTITION BY phong_id
        ORDER BY bat_dau, ket_thuc, id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND 1 PRECEDING
    ) AS ket_thuc_xa_nhat_truoc
FROM lich_phong_gap
ORDER BY phong_id, bat_dau, ket_thuc, id;
~~~

This is a **running maximum of preceding rows**, computed using a window frame ending at `1 PRECEDING` so **the current row itself is excluded**.

For room A, row 3 compares against the running maximum end **10:00** (from row 1), so `bat_dau = 10:00` **does not start a new group** under the touching-intervals-merge policy.

### 19.2. Marking the Start of a New Busy Block

~~~sql
WITH co_max_truoc AS (
    SELECT
        *,
        MAX(ket_thuc) OVER (
            PARTITION BY phong_id
            ORDER BY bat_dau, ket_thuc, id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND 1 PRECEDING
        ) AS max_ket_thuc_truoc
    FROM lich_phong_gap
),
co_dau_nhom AS (
    SELECT
        *,
        CASE
            WHEN max_ket_thuc_truoc IS NULL THEN 1
            WHEN bat_dau > max_ket_thuc_truoc THEN 1
            ELSE 0
        END AS bat_dau_nhom_moi
    FROM co_max_truoc
),
co_ma_nhom AS (
    SELECT
        *,
        SUM(bat_dau_nhom_moi) OVER (
            PARTITION BY phong_id
            ORDER BY bat_dau, ket_thuc, id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS ma_nhom
    FROM co_dau_nhom
)
SELECT
    phong_id,
    MIN(bat_dau) AS bat_dau_hop_nhat,
    MAX(ket_thuc) AS ket_thuc_hop_nhat,
    COUNT(*) AS so_khoang_goc
FROM co_ma_nhom
GROUP BY phong_id, ma_nhom
ORDER BY phong_id, bat_dau_hop_nhat;
~~~

Result (shown in `+07` local time for readability):

| Room | Merged Start | Merged End | Source Intervals |
| --- | --- | --- | ---: |
| A | 10/01 09:00 | 10/01 11:00 | 3 |
| A | 10/01 12:00 | 10/01 13:00 | 2 |
| A | 10/01 14:00 | 10/01 14:30 | 1 |
| B | 10/01 09:00 | 10/01 09:15 | 1 |
| B | 10/01 09:30 | 10/01 10:00 | 1 |

**The condition `bat_dau > max_ket_thuc_truoc`** treats touching intervals as **continuous**, keeping 09:00–10:00 and 10:00–11:00 merged. If the business wants to **merge only strictly overlapping intervals and keep touching intervals separate**, consider using `>=` instead of `>` to start a new group at the touching point. Boundary rules must be stated upfront.

### 19.3. Why Must the Running MAX Stop at 1 PRECEDING?

If you write:

~~~sql
MAX(ket_thuc) OVER (
    PARTITION BY phong_id
    ORDER BY bat_dau, ket_thuc, id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
~~~

then the max includes **the current interval**. Because valid intervals have `ket_thuc > bat_dau`, `bat_dau > max` can practically never detect a new group start. You need the **max end of prior intervals**, via `1 PRECEDING`, to check whether historical intervals bridge the gap.

## 20. Finding Gaps Between Merged Time Intervals

Once busy intervals are merged, each row represents **an uninterrupted occupied block**. Now you can use `LEAD(bat_dau_hop_nhat)` to find **the gap from the end of the current block to the start of the next block**.

~~~sql
WITH co_max_truoc AS (
    SELECT
        *,
        MAX(ket_thuc) OVER (
            PARTITION BY phong_id
            ORDER BY bat_dau, ket_thuc, id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND 1 PRECEDING
        ) AS max_ket_thuc_truoc
    FROM lich_phong_gap
),
co_dau_nhom AS (
    SELECT
        *,
        CASE
            WHEN max_ket_thuc_truoc IS NULL
              OR bat_dau > max_ket_thuc_truoc
                THEN 1 ELSE 0
        END AS dau_nhom
    FROM co_max_truoc
),
co_ma_nhom AS (
    SELECT
        *,
        SUM(dau_nhom) OVER (
            PARTITION BY phong_id
            ORDER BY bat_dau, ket_thuc, id
            ROWS BETWEEN UNBOUNDED PRECEDING
                     AND CURRENT ROW
        ) AS ma_nhom
    FROM co_dau_nhom
),
khoang_ban AS (
    SELECT
        phong_id,
        MIN(bat_dau) AS tu_luc,
        MAX(ket_thuc) AS den_luc
    FROM co_ma_nhom
    GROUP BY phong_id, ma_nhom
),
co_khoang_sau AS (
    SELECT
        phong_id,
        den_luc AS bat_dau_ranh,
        LEAD(tu_luc) OVER (
            PARTITION BY phong_id
            ORDER BY tu_luc
        ) AS ket_thuc_ranh
    FROM khoang_ban
)
SELECT
    phong_id,
    bat_dau_ranh AS trong_tu_luc,
    ket_thuc_ranh AS trong_den_truoc_luc,
    ket_thuc_ranh - bat_dau_ranh AS do_dai_khoang_trong
FROM co_khoang_sau
WHERE ket_thuc_ranh > bat_dau_ranh
ORDER BY phong_id, trong_tu_luc;
~~~

Result includes the three gaps **lying between recorded busy blocks**:

| Room | Free From | Free Until Before | Duration |
| --- | --- | --- | --- |
| A | 10/01 11:00 | 10/01 12:00 | 1 hour |
| A | 10/01 13:00 | 10/01 14:00 | 1 hour |
| B | 10/01 09:15 | 10/01 09:30 | 15 minutes |

Just like with integers, `LEAD` does not automatically detect free time **before the first booking or after the last booking**. To find room availability from **08:00 to 18:00**, declare the operating hours window and subtract/intersect the busy blocks against it. Outer gaps only have meaning within a **defined service window**.

### 20.1. Overlapping Intervals vs. Missing Gaps

Schedules A = `[09:00,10:00)` and B = `[09:30,09:45)` overlap. If the business **forbids double-booking**, the primary question is **detecting overlap violations**, not merely merging them into one busy block.

A standard overlap test for two half-open intervals is:

~~~sql
-- Two intervals [a.bat_dau, a.ket_thuc)
-- and [b.bat_dau, b.ket_thuc) overlap when:
-- a.bat_dau < b.ket_thuc
-- AND b.bat_dau < a.ket_thuc
~~~

Strict `<` excludes boundary-touching intervals from **overlap**, while still letting a separate policy merge touching intervals if desired.

### 20.2. PostgreSQL Has RANGE Types

PostgreSQL supports range types such as `tsrange`, `tstzrange`, `daterange`, and range relational operators. Example:

~~~sql
SELECT
    id,
    phong_id,
    tstzrange(bat_dau, ket_thuc, '[)') AS khoang_ban
FROM lich_phong_gap;
~~~

The `&&` operator tests whether two ranges overlap, while `-|-` tests whether two ranges are adjacent in relevant contexts. To **prevent overlapping bookings** at the database level, PostgreSQL also provides **exclusion constraints** using range types and appropriate operators. That is a schema design pattern requiring exact room keys, range types, indexes, and time rules; the CTE pattern above focuses on **analyzing and merging stored intervals**.

## 21. Missing Bounds at Start/End and Observation Windows

In data quality checks, the “expected domain” is often the decisive factor:

| Source | Observation Window | What LAG/LEAD Sees Alone | What Requires Explicit Bounds |
| --- | --- | --- | --- |
| Ticket numbers 1, 2, 3, 6, 7 | 1..10 | Missing 4–5 | Missing 8–10 if 10 is the expected end |
| Activity on 10/01 and 10/03 | 10/01..10/05 | Missing 10/02 | Missing 10/04–10/05 at end of period |
| Room busy 09–10, 12–13 | Open hours 08–18 | Free 10–12 | Free 08–09 and 13–18 |

Before computing gaps, explicitly document:

1. Are the **left bound** and **right bound** included in the domain?
2. What is the **continuity step**: one integer, one day, 15 minutes, one shift?
3. Are there optional days or excluded time windows?
4. What counts as **missing data** vs. a **valid zero value**?
5. Are results needed **per entity** or system-wide?

Without these answers, SQL can be syntactically valid yet return “gaps” with **no business meaning**.

## 22. Performance: Choose the Method by Output Type

### 22.1. When You Only Need Gap Ranges, Don't Generate Every Value

If a table holds 100,000 ticket numbers spanning 1 to 1 billion, `generate_series(1,1000000000)` builds a massive intermediate set. Meanwhile:

~~~sql
LAG(so_phieu) OVER (
    PARTITION BY bo_phan_id ORDER BY so_phieu
)
~~~

inspects only **rows that actually exist** to locate jumps between points. Match the method to the requirement:

- **Gap ranges and missing counts:** usually start with `LAG`/`LEAD`.
- **Every individual missing value:** requires a reference domain and anti-join, or expanding computed gap bounds under controlled limits.
- **Consecutive islands:** use `ROW_NUMBER` or start-of-island flag + `SUM`.
- **Overlapping intervals:** use running `MAX(end)`, not just `LAG(end)`.

### 22.2. Appropriate Indexes

`so_phieu_gap` already has `PRIMARY KEY (bo_phan_id, so_phieu)`, so PostgreSQL creates a unique index on those exact two columns. `hoat_dong_ngay_gap` likewise has primary key `(nguoi_dung_id, ngay)`. Both align well with queries partitioning by entity and sorting by value.

For the booking schedule table:

~~~sql
CREATE INDEX idx_lich_phong_gap_thu_tu
ON lich_phong_gap (phong_id, bat_dau, ket_thuc, id);
~~~

This index **may** help queries scanning a room chronologically, though the DBMS is not guaranteed to choose it. On an 8-row temporary table, a sequential scan and sort is cheaper than an index scan.

### 22.3. Execution Plans

~~~sql
EXPLAIN
WITH x AS (
    SELECT
        bo_phan_id,
        so_phieu,
        LAG(so_phieu) OVER (
            PARTITION BY bo_phan_id ORDER BY so_phieu
        ) AS so_truoc
    FROM so_phieu_gap
)
SELECT *
FROM x
WHERE so_phieu > so_truoc + 1;
~~~

`EXPLAIN` shows the estimated plan. You may see scan, sort, and `WindowAgg` nodes depending on the plan. When evaluating production systems, test with representative data, current statistics, and `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment; `ANALYZE` actually executes the query.

### 22.4. CTEs Are Not Materialized by Default

The examples split analyses into multiple CTEs for **readability and expressing transformation layers**. PostgreSQL may inline or materialize CTEs depending on version, query shape, and reference count. Never assume each CTE automatically builds an indexed temporary table or that more CTEs are always faster than a nested query.

## 23. Differences Across PostgreSQL, MySQL, SQL Server, and Oracle

The gaps-and-islands logic transfers across engines, though you must adapt series generation, date arithmetic, recursion limits, and certain functions.

| Need | PostgreSQL | MySQL | SQL Server | Oracle Database |
| --- | --- | --- | --- | --- |
| Previous/next row | `LAG`, `LEAD` | `LAG`, `LEAD` in 8.0+ | `LAG`, `LEAD` | `LAG`, `LEAD` |
| Numbering / running sum | `ROW_NUMBER`, `SUM OVER` | Window functions 8.0+ | Window functions | Analytic functions |
| Generate number series | `generate_series` | Recursive CTE or tally table | `GENERATE_SERIES` on supported versions/compatibility, or tally table/CTE | `CONNECT BY LEVEL`, recursive subquery factoring |
| Date minus N days | `date - integer` | `DATE_SUB(date, INTERVAL n DAY)` | `DATEADD(day, -n, date)` | `DATE - n` on `DATE` type |
| Difference of two dates | `date1 - date2` | `DATEDIFF(date1,date2)` | `DATEDIFF(day,date2,date1)` | `DATE` subtraction per Oracle semantics |
| Intervals | `INTERVAL`, `tstzrange` | Date/time functions and types | `datetime2`, `datetimeoffset`, `DATEDIFF` | `DATE`/`TIMESTAMP`, `INTERVAL` |

### 23.1. Island Numbering Pattern in MySQL 8.0+

With a deduplicated table `phieu(bo_phan_id, so_phieu)`:

~~~sql
WITH co_rn AS (
    SELECT
        bo_phan_id,
        so_phieu,
        ROW_NUMBER() OVER (
            PARTITION BY bo_phan_id ORDER BY so_phieu
        ) AS rn
    FROM phieu
)
SELECT
    bo_phan_id,
    MIN(so_phieu) AS tu_so,
    MAX(so_phieu) AS den_so,
    COUNT(*) AS do_dai
FROM co_rn
GROUP BY bo_phan_id, so_phieu - rn
ORDER BY bo_phan_id, tu_so;
~~~

Conceptually identical to PostgreSQL. For date streaks, MySQL uses `DATE_SUB(ngay, INTERVAL rn DAY)` with appropriate types and syntax, rather than relying on PostgreSQL's `DATE - INTEGER`.

### 23.2. Date Grouping Pattern in SQL Server

With a daily-deduplicated table `dbo.hoat_dong_ngay(nguoi_dung_id, ngay)`:

~~~sql
WITH co_rn AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id ORDER BY ngay
        ) AS rn
    FROM dbo.hoat_dong_ngay
),
co_khoa AS (
    SELECT
        nguoi_dung_id,
        ngay,
        DATEADD(day, -CAST(rn AS int), ngay) AS khoa_day
    FROM co_rn
)
SELECT
    nguoi_dung_id,
    MIN(ngay) AS tu_ngay,
    MAX(ngay) AS den_ngay,
    COUNT(*) AS so_ngay
FROM co_khoa
GROUP BY nguoi_dung_id, khoa_day;
~~~

This assumes row numbers fit within `int` when cast. SQL Server behavior for the `number` argument of `DATEADD` varies by version; for massive sets, verify numeric/version limits rather than casting blindly.

### 23.3. Oracle: Dates and Row Numbers

With a normalized `DATE` column:

~~~sql
WITH co_rn AS (
    SELECT
        nguoi_dung_id,
        ngay,
        ROW_NUMBER() OVER (
            PARTITION BY nguoi_dung_id ORDER BY ngay
        ) AS rn
    FROM hoat_dong_ngay
)
SELECT
    nguoi_dung_id,
    MIN(ngay) AS tu_ngay,
    MAX(ngay) AS den_ngay,
    COUNT(*) AS so_ngay
FROM co_rn
GROUP BY nguoi_dung_id, ngay - rn;
~~~

Oracle `DATE` can include a **time-of-day component**. When analyzing daily streaks, normalize with `TRUNC(ngay)` and deduplicate by date before applying `ngay - rn`; otherwise two timestamps on the same day break continuity.

### 23.4. Generating Date Calendars Across DBMSs

PostgreSQL's `generate_series` is very convenient. MySQL typically uses `WITH RECURSIVE` to generate dates while managing recursion depth; SQL Server can use a calendar table, numbers table, recursive CTE, or `GENERATE_SERIES` on supported versions/compatibility levels; Oracle can use `CONNECT BY LEVEL` or recursive subquery factoring.

For large reports with complex holiday and workday rules, a persistent **reference calendar table** containing date, working-day sequence, holiday flags, and organization scope is usually more flexible than generating calendars ad hoc in every query.

## 24. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating adjacent rows as consecutive days | Detects wrong streaks when intermediate days are missing | Check `ngay - ngay_truoc = 1` or use date island key |
| Omitting `PARTITION BY bo_phan_id` | Mixes two separate ticket sequences | Partition by the proper business key |
| Omitting organization column on composite keys | Merges data across organizations | Keep all key components in windows and `JOIN`s |
| Applying `ROW_NUMBER` directly on duplicate data | Splits an island or inflates counts | `DISTINCT`/`GROUP BY` to the proper grain first |
| Treating every ID gap as deleted/lost data | Sequences and distributed IDs are not gapless | Only audit gaps against an explicit expected domain |
| Using `LAG` for gaps and assuming no outer gaps | Blind to missing ranges outside `MIN..MAX` | Declare expected outer bounds |
| Generating billions of rows with `generate_series` | Massive intermediate memory/disk footprint | Return gap ranges instead and bound the domain |
| Using `NOT IN` on sets containing `NULL` | May fail to detect missing values | Use `NOT EXISTS` or handle `NULL` explicitly |
| Using `COUNT(*)` across multiple logins per day | Counts events rather than active days | Deduplicate user–date pairs first |
| Ignoring time zone when truncating timestamps to date | Streaks shift across local day boundaries | Specify the business time zone |
| Treating weekends as gap violations | Non-working days may not be required | Join to a working calendar |
| Using `LAG(end)` to merge nested intervals | Reports false gaps when an earlier interval still spans | Use running `MAX(end)` |
| Not defining `[)` vs. `[]` boundary semantics | Touching intervals misclassified as overlapping or gapped | Standardize interval boundary rules |
| Missing tie-breaker when timestamps collide | Unstable before/after row ordering | Add a deterministic tie-breaker to `ORDER BY` |
| Filtering before window at the wrong layer | Drops baseline rows at the start of the window | Separate source filtering from output filtering |
| Using CTEs without checking output grain | Incorrect `SUM`/`COUNT` totals | Verify what one row represents at every step |
| Assuming CTEs always materialize | Misleading performance expectations | Inspect `EXPLAIN` and engine behavior |

## 25. Practice Exercises with Solutions

The exercises below use the `so_phieu_gap`, `hoat_dong_ngay_gap`, `nguoi_dung_gap`, `trang_thai_ngay_gap`, and `lich_phong_gap` tables created earlier. Determine the **scope**, **step unit**, and **output grain** before checking each solution.

### Exercise 1. Gaps Between Ticket Numbers in Department 10

**Requirement:** return each missing range with `tu_so`, `den_so`, and `so_luong` without generating individual missing rows.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        so_phieu,
        LAG(so_phieu) OVER (ORDER BY so_phieu) AS so_truoc
    FROM so_phieu_gap
    WHERE bo_phan_id = 10
)
SELECT
    so_truoc + 1 AS tu_so,
    so_phieu - 1 AS den_so,
    so_phieu - so_truoc - 1 AS so_luong
FROM x
WHERE so_phieu > so_truoc + 1
ORDER BY tu_so;
~~~

Result: **4–5 (2 numbers)**, **8–9 (2 numbers)**, **11–11 (1 number)**, **15–19 (5 numbers)**.

### Exercise 2. Switching LAG to LEAD

**Requirement:** rewrite Exercise 1 using `LEAD`.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        so_phieu,
        LEAD(so_phieu) OVER (ORDER BY so_phieu) AS so_sau
    FROM so_phieu_gap
    WHERE bo_phan_id = 10
)
SELECT
    so_phieu + 1 AS tu_so,
    so_sau - 1 AS den_so
FROM x
WHERE so_sau > so_phieu + 1
ORDER BY tu_so;
~~~

Returns the same **four gaps** as Exercise 1.

### Exercise 3. Listing Every Missing Number from 1 to 20

**Requirement:** one row per missing number, checking only department 10.

**Solution:**

~~~sql
SELECT gs.so AS so_thieu
FROM generate_series(1, 20) AS gs(so)
WHERE NOT EXISTS (
    SELECT 1
    FROM so_phieu_gap AS p
    WHERE p.bo_phan_id = 10
      AND p.so_phieu = gs.so
)
ORDER BY gs.so;
~~~

Result: `4,5,8,9,11,15,16,17,18,19`. `NOT EXISTS` checks against the **defined 1..20 domain**, not just observed bounds.

### Exercise 4. Consecutive Sequences in Department 20

**Requirement:** group `2,3,5,6,8` using `ROW_NUMBER`.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        so_phieu,
        so_phieu::bigint -
        ROW_NUMBER() OVER (ORDER BY so_phieu) AS khoa_day
    FROM so_phieu_gap
    WHERE bo_phan_id = 20
)
SELECT
    MIN(so_phieu) AS tu_so,
    MAX(so_phieu) AS den_so,
    COUNT(*) AS so_phan_tu
FROM x
GROUP BY khoa_day
ORDER BY tu_so;
~~~

Result: **2–3**, **5–6**, **8–8**; lengths 2, 2, and 1.

### Exercise 5. Counting Gaps per Department

**Requirement:** count the **number of gap intervals**, not the count of missing numbers.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        bo_phan_id,
        so_phieu,
        LAG(so_phieu) OVER (
            PARTITION BY bo_phan_id ORDER BY so_phieu
        ) AS so_truoc
    FROM so_phieu_gap
)
SELECT
    bo_phan_id,
    COUNT(*) AS so_khoang_trong,
    SUM(so_phieu - so_truoc - 1) AS so_gia_tri_thieu
FROM x
WHERE so_phieu > so_truoc + 1
GROUP BY bo_phan_id
ORDER BY bo_phan_id;
~~~

Department 10 has **4 gaps**, **10 missing values**; department 20 has **2 gaps**, **2 missing values**. These are two distinct metrics.

### Exercise 6. Activity Streaks for User 101

**Requirement:** use `ngay - ROW_NUMBER` to group consecutive days.

**Solution:**

~~~sql
WITH x AS (
    SELECT
        ngay,
        ngay - ROW_NUMBER() OVER (ORDER BY ngay)::integer AS khoa_day
    FROM hoat_dong_ngay_gap
    WHERE nguoi_dung_id = 101
)
SELECT
    MIN(ngay) AS tu_ngay,
    MAX(ngay) AS den_ngay,
    COUNT(*) AS so_ngay
FROM x
GROUP BY khoa_day
ORDER BY tu_ngay;
~~~

Result has **five streaks**: 10/01–10/03, 10/06–10/07, 10/10, 10/12–10/14, 10/20. The longest streak is **3 days**.

### Exercise 7. Users Without Any Activity

**Requirement:** return the name of any user who has zero active days.

**Solution:**

~~~sql
SELECT u.id, u.ten
FROM nguoi_dung_gap AS u
WHERE NOT EXISTS (
    SELECT 1
    FROM hoat_dong_ngay_gap AS a
    WHERE a.nguoi_dung_id = u.id
)
ORDER BY u.id;
~~~

Result: **Dung (104)**. Querying only `hoat_dong_ngay_gap` has no row representing user 104; you must start from the **users table**.

### Exercise 8. Longest Streak per User, Including Inactive Users

**Requirement:** one row per user showing their maximum consecutive active days.

**Solution:** Use the `ngay_danh_so` → `co_khoa_day` → `cac_day` → `MAX(so_ngay)` CTEs as in Section 11, then `LEFT JOIN` from `nguoi_dung_gap` and apply `COALESCE(...,0)`.

Result for user IDs `101,102,103,104` is **3, 3, 1, 0**. Keep the users table on the left so user 104 is not lost.

### Exercise 9. Streaks from Raw Login Events

A source contains two logins for user 101 on 10/01. Can you run `ROW_NUMBER` directly over all events to group days?

**Solution:** No. Normalize to **one row per `nguoi_dung_id, ngay`** using `SELECT DISTINCT` or `GROUP BY` first; otherwise duplicate dates increment `ROW_NUMBER` twice while the date stays the same, breaking the island key. Also specify the time zone when converting timestamps to dates.

### Exercise 10. Missing Dates Within a Period

**Requirement:** find all days user 101 had no activity in **10/01–10/07**, inclusive.

**Solution:**

~~~sql
WITH lich AS (
    SELECT gs::date AS ngay
    FROM generate_series(
        TIMESTAMP '2026-10-01',
        TIMESTAMP '2026-10-07',
        INTERVAL '1 day'
    ) AS gs
)
SELECT l.ngay
FROM lich AS l
WHERE NOT EXISTS (
    SELECT 1
    FROM hoat_dong_ngay_gap AS a
    WHERE a.nguoi_dung_id = 101
      AND a.ngay = l.ngay
)
ORDER BY l.ngay;
~~~

Result: **10/04 and 10/05**. Without expected bounds, a query looking only at existing data cannot know which dates outside the observed min/max were required.

### Exercise 11. Distinguishing Date Gaps from Ticket Gaps

Active dates `2026-10-02` and `2026-10-04` have one missing day between them. In PostgreSQL, what does `ngay_sau - ngay_truoc - 1` evaluate to?

**Solution:** `DATE - DATE` in PostgreSQL returns an **integer number of days**, so `10/04 - 10/02 = 2`; subtracting 1 gives **1 day** (10/03). This formula works for calendar `DATE`s with a 1-day step. Hourly timestamps or working days require different logic.

### Exercise 12. State Changes and Missing Days

**Requirement:** on `trang_thai_ngay_gap`, split an island whenever **status changes** or **days are non-consecutive**.

**Solution:** Compute `LAG(ngay)` and `LAG(trang_thai)` with `PARTITION BY thiet_bi_id ORDER BY ngay`, set flag `1` when `ngay_truoc IS NULL` or `ngay > ngay_truoc + 1` or `trang_thai IS DISTINCT FROM trang_thai_truoc`, and take `SUM(flag) OVER (... ROWS UNBOUNDED PRECEDING)` as the island ID. For device 1, the output is **ON 10/01–10/02**, **OFF 10/03–10/04**, **OFF 10/06**, **ON 10/07–10/08**.

### Exercise 13. Why Is LAG(end) Insufficient for Overlapping Schedules?

Suppose we have intervals `[09:00,10:00)`, `[09:30,09:45)`, `[10:00,11:00)`. If you compare the third interval's start against `LAG(end)`, will the query think there is a gap?

**Solution:** Yes—it **falsely** detects a gap from 09:45 to 10:00 because `LAG(end)` returns 09:45 from the nested inner interval. In reality, the first interval covers up to 10:00. You need **`MAX(ket_thuc)` across all preceding rows**, not just the end of the single immediately preceding row.

### Exercise 14. Merged Busy Blocks for Room A

**Requirement:** using the half-open `[)` rule, merge overlapping or touching bookings and output the busy block bounds.

**Solution:** Sort by `(bat_dau, ket_thuc, id)`, compute `MAX(ket_thuc) OVER (... ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING)`, set a new-group flag when `bat_dau > max_ket_thuc_truoc`, take the running sum of flags, and aggregate `MIN(bat_dau)` and `MAX(ket_thuc)`. Room A yields **09:00–11:00**, **12:00–13:00**, **14:00–14:30**.

### Exercise 15. Gaps Between Busy Blocks

**Requirement:** after merging busy blocks, find internal free gaps for rooms A and B.

**Solution:** From the `khoang_ban` CTE having one row per merged busy block, compute `LEAD(tu_luc) OVER (PARTITION BY phong_id ORDER BY tu_luc)`, compare against `den_luc`, and keep only `LEAD(tu_luc) > den_luc`. Room A returns **11:00–12:00** and **13:00–14:00**; room B returns **09:15–09:30**. To find free windows at the start/end of opening hours, supply explicit operating-hour bounds.

### Exercise 16. Step-5 Number Sequence

**Requirement:** group `100,105,110,120,125` into consecutive islands with step 5.

**Solution:** Use the grouping key `gia_tri::bigint - 5 * ROW_NUMBER() OVER (ORDER BY gia_tri)` on deduplicated values, then `GROUP BY` that key. Result is **100–110** (3 elements) and **120–125** (2 elements). Do not use the step-1 formula `gia_tri - ROW_NUMBER()`.

### Exercise 17. Auto-Incrementing IDs with Gaps

A table contains IDs `101,102,105,108`. Can we conclude that records 103, 104, 106, and 107 were deleted?

**Solution:** **No.** Sequences/`IDENTITY` columns naturally produce gaps from rollbacks, preallocation/caching, failed transactions, bulk imports, or distributed architectures. Gaps-and-islands queries only show **which values are absent from the observed set**, not why they are missing. If business rules require gapless document numbers, implement dedicated sequence allocation, statuses, and auditing.

## 26. Quick Technique Selector

| Goal | Approach | Primary Caveat |
| --- | --- | --- |
| Find **which ranges** have missing numbers | `LAG`/`LEAD` and compare distance | Blind to gaps outside observed bounds |
| List **each individual** missing number | Reference domain + `NOT EXISTS` | Control generated domain size |
| Group step-1 integer islands | `gia_tri - ROW_NUMBER()` | Values must be deduplicated within each partition |
| Group step-k integer islands | `gia_tri - k * ROW_NUMBER()` | Step k must be fixed and values valid |
| Group calendar-day streaks | `ngay - rn::integer` | Must have one row per user/day |
| Group islands by custom rules | `LAG` + `CASE` + running `SUM` | Explicitly define island-opening condition |
| Group working-day streaks | Calendar table + working-day sequence | Account for weekends, holidays, org scope |
| Find longest streak | Compute islands then `MAX`/`ROW_NUMBER` | Define tie-breaking for equal-length streaks |
| Include users with no events | `LEFT JOIN` from users table or `NOT EXISTS` | Cannot discover them from empty event tables |
| Merge overlapping time intervals | Running `MAX(ket_thuc)` + group-start flag | Single `LAG(end)` causes false gaps |
| Find free time between bookings | Merge first, then `LEAD(tu_luc)` | Need opening hours for leading/trailing gaps |
| Multi-organization data | Partition/JOIN on full business key | Avoid mixing or misjoining scopes |

## 27. Conclusion

The **gaps and islands** pattern answers two dual questions: **“What is missing between values that ought to be continuous?”** and **“Which values form an unbroken sequence?”**.

Remember the mental workflow:

1. **Define the grain:** does one row represent a ticket number, active day, login event, or time interval? Deduplicate if multiple rows represent the same value.
2. **Define the partition:** which customer, department, device, or organization sequences must be evaluated independently?
3. **Define continuity:** difference of 1, 1 day, step 5, working day, matching state, or overlapping/touching time intervals?
4. **Define expected bounds:** `LAG`/`LEAD` only reveals gaps between observed points; detecting missing edges requires a reference domain.
5. **Choose the algorithm:** `LAG`/`LEAD` for gap ranges; `ROW_NUMBER` or flag + running sum for islands; `generate_series` with anti-join for enumerating missing points; running `MAX(end)` for merging possibly nested intervals.
6. **Check data semantics:** `NULL`, holidays, time zones, auto-generated IDs, and boundary rules all change what “missing” means.
7. **Measure performance on large data:** prefer computing ranges when only bounds are needed; use appropriate keys/indexes, cap generated series, and inspect actual execution plans.

**Core takeaway:** SQL can spot every numeric jump and group every contiguous span, yet **SQL does not inherently know whether a gap is an error**. Reliable results start with defining the **entity scope, continuity unit, expected domain, and meaning of missing data**, and only then picking the right window function, aggregation, or anti-join pattern.

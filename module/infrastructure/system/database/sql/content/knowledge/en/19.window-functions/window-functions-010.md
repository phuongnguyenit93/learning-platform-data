# Cumulative Frames, Sliding Frames, and Row Exclusion by Dialect

Suppose a store records sales transaction by transaction. A report may need not only **each transaction's amount**, but also **cumulative sales up to the current transaction**, **average of the last three transactions**, or **total sales prior to this transaction excluding itself**. When multiple transactions happen on the same day, the requirement might call for **summing the entire same-day group** rather than just a fixed number of physical rows.

These calculations are performed using **window functions** and, specifically, **window frames**. Within an ordered partition, the frame determines **which rows contribute to the calculation at each current row**.

This **Database SQL → Window Functions** lesson focuses on:

- **Cumulative frames** (*running/cumulative frame*): from the start of the partition to the current position.
- **Sliding frames** (*moving/sliding frame*): a few rows, a few equal-value groups, or a value interval around the current row.
- **Frame units `ROWS`, `RANGE`, `GROUPS`**: differing in how they define "preceding", "following", and "current".
- **Excluding rows inside a frame** with `EXCLUDE CURRENT ROW`, `EXCLUDE GROUP`, `EXCLUDE TIES`, and `EXCLUDE NO OTHERS`.
- **Differences across SQL DBMSs**: not every SQL dialect supports `GROUPS`, `EXCLUDE`, or PostgreSQL-style `RANGE` intervals.

Main examples use **PostgreSQL**, with outputs computed from a fixed sample table. Examples in other dialects are labeled separately so incompatible syntax is never mixed into one script.

## 1. Where does the window frame sit inside OVER?

Typical syntax:

~~~sql
SUM(amount) OVER (
    PARTITION BY store_id
    ORDER BY sale_day, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
~~~

Read it in four parts:

1. `SUM(amount)` is the calculation to perform.
2. `PARTITION BY store_id` splits data into **partitions**; here each store is computed separately.
3. `ORDER BY sale_day, sale_id` defines the **logical order within each partition**. Two transactions on the same day are ordered deterministically by `sale_id`.
4. `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` defines **each row's frame**: all rows from the start of the partition up to and including the current row.

Concepts to distinguish:

| Component | Question it answers |
| --- | --- |
| `PARTITION BY` | Which **store group** does the current row belong to? |
| `ORDER BY` inside `OVER` | Within that group, **which row precedes which**? |
| `ROWS` / `RANGE` / `GROUPS` | In **what unit** is the frame around the current row measured? |
| `BETWEEN ... AND ...` | **Where does the frame start and end**? |
| `EXCLUDE ...` | From the selected frame, **which rows are omitted** from calculation? |
| Outermost `ORDER BY` | In **what order are result rows displayed**? |

**Window functions do not collapse multiple transactions into one row** like regular `GROUP BY`. Each transaction remains an output row; the window function computes an additional value from surrounding rows.

### 1.1. Visualizing a moving frame

With one store's sales ordered sequentially:

~~~text
Transaction:          A      B      C      D      E
Amount:              10     20     30     40     50

Current row = C

Cumulative frame:   [10     20     30]    40     50  => SUM = 60
Last 2 rows + curr: [10     20     30]    40     50  => SUM = 60
1 prec / 1 foll:     10    [20     30     40]    50  => SUM = 90
~~~

At row D, the cumulative frame becomes `10+20+30+40 = 100`, while the "2 preceding and current row" frame slides to `20+30+40 = 90`. The difference is **whether the frame's start stays anchored to the partition start or moves with the current row**.

## 2. Preparing sample data with duplicate dates

To clearly see differences between `ROWS`, `RANGE`, and `GROUPS`, the table needs **multiple same-day transactions** and **date gaps**.

In a **dedicated sandbox PostgreSQL database**, run this setup **once** when `lab_wf242_sales` does not yet exist:

~~~sql
CREATE TABLE lab_wf242_sales (
    sale_id INTEGER PRIMARY KEY,
    store_id VARCHAR(10) NOT NULL,
    sale_day DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0)
);

INSERT INTO lab_wf242_sales (sale_id, store_id, sale_day, amount)
VALUES
    (101, 'A', DATE '2026-03-01', 10.00),
    (102, 'A', DATE '2026-03-02', 20.00),
    (103, 'A', DATE '2026-03-02', 30.00),
    (104, 'A', DATE '2026-03-04', 40.00),
    (105, 'A', DATE '2026-03-05', 50.00),
    (106, 'A', DATE '2026-03-08', 60.00),
    (201, 'B', DATE '2026-03-01',  5.00),
    (202, 'B', DATE '2026-03-03', 15.00),
    (203, 'B', DATE '2026-03-03', 25.00),
    (204, 'B', DATE '2026-03-07', 35.00);
~~~

Inspect rows ordered by **store, date, and ID**:

~~~sql
SELECT sale_id, store_id, sale_day, amount
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

| sale_id | store_id | sale_day | amount |
| ---: | --- | --- | ---: |
| 101 | A | 2026-03-01 | 10.00 |
| 102 | A | 2026-03-02 | 20.00 |
| 103 | A | 2026-03-02 | 30.00 |
| 104 | A | 2026-03-04 | 40.00 |
| 105 | A | 2026-03-05 | 50.00 |
| 106 | A | 2026-03-08 | 60.00 |
| 201 | B | 2026-03-01 | 5.00 |
| 202 | B | 2026-03-03 | 15.00 |
| 203 | B | 2026-03-03 | 25.00 |
| 204 | B | 2026-03-07 | 35.00 |

Store A's total sales = **210.00**, store B's = **80.00**. Store A has two transactions on **03-02**; store B has two transactions on **03-03**. Store A has **no transactions on 03-03, 03-06, or 03-07**.

Keeping empty dates is intentional: a "last three rows" frame is **not the same** as a "last three calendar days" frame.

## 3. Cumulative frames with ROWS

Requirement: "At each transaction, compute cumulative sales **up through that transaction**, separately per store."

~~~sql
SELECT
    store_id,
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

Result:

| store_id | sale_id | amount | running_total |
| --- | ---: | ---: | ---: |
| A | 101 | 10.00 | 10.00 |
| A | 102 | 20.00 | 30.00 |
| A | 103 | 30.00 | 60.00 |
| A | 104 | 40.00 | 100.00 |
| A | 105 | 50.00 | 150.00 |
| A | 106 | 60.00 | 210.00 |
| B | 201 | 5.00 | 5.00 |
| B | 202 | 15.00 | 20.00 |
| B | 203 | 25.00 | 45.00 |
| B | 204 | 35.00 | 80.00 |

`UNBOUNDED PRECEDING` means the **start of the partition**, not "a huge number of rows". `CURRENT ROW` in a `ROWS` frame means **exactly the current row** after sorting.

Moving from A to B, the sum resets to **5.00** because of `PARTITION BY store_id`. Omitting `PARTITION BY` would accumulate across a single partition spanning all stores, violating the per-store requirement.

### 3.1. Shorthand syntax

In PostgreSQL, these two forms are equivalent:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW

ROWS UNBOUNDED PRECEDING
~~~

Example:

~~~sql
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS UNBOUNDED PRECEDING
    ) AS running_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

Writing out `BETWEEN ... AND ...` is usually clearer for learners because it shows both ends of the frame.

### 3.2. Why must sale_id be in ROWS's ORDER BY?

Store A has two transactions **on the same date 03-02** with amounts 20 and 30. If you write only:

~~~sql
ORDER BY sale_day
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

SQL leaves unspecified **whether transaction 102 or 103 comes first** on that date. Each transaction's running total can vary depending on how ties happen to be processed.

Writing `ORDER BY sale_day, sale_id` ensures 102 precedes 103. When using `ROWS`, **the sort key should uniquely identify rows** whenever reproducible results on a snapshot are required.

Note: `ORDER BY` at the end of `SELECT` only sorts displayed rows; it **cannot fix** a `ROWS` frame already evaluated in a non-deterministic internal order.

## 4. Default for OVER with ORDER BY: the RANGE and peer-group trap

Someone writes a very short query:

~~~sql
SUM(amount) OVER (
    PARTITION BY store_id
    ORDER BY sale_day
)
~~~

They may expect **transaction-by-transaction** accumulation. Yet in PostgreSQL, when `ORDER BY` is given **without an explicit frame**, the default corresponds to:

~~~sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
~~~

Under `RANGE`, `CURRENT ROW` as an upper bound includes **all rows tied on `ORDER BY`** (*peers*), not just one physical row.

### 4.1. Comparing default RANGE vs explicit ROWS

~~~sql
SELECT
    store_id,
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day
    ) AS default_range_total,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS explicit_rows_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

| store_id | sale_id | sale_day | default_range_total | explicit_rows_total |
| --- | ---: | --- | ---: | ---: |
| A | 101 | 2026-03-01 | 10.00 | 10.00 |
| A | 102 | 2026-03-02 | 60.00 | 30.00 |
| A | 103 | 2026-03-02 | 60.00 | 60.00 |
| A | 104 | 2026-03-04 | 100.00 | 100.00 |
| A | 105 | 2026-03-05 | 150.00 | 150.00 |
| A | 106 | 2026-03-08 | 210.00 | 210.00 |
| B | 201 | 2026-03-01 | 5.00 | 5.00 |
| B | 202 | 2026-03-03 | 45.00 | 20.00 |
| B | 203 | 2026-03-03 | 45.00 | 45.00 |
| B | 204 | 2026-03-07 | 80.00 | 80.00 |

In A, the two 03-02 transactions are **peers** because both share `sale_day` when `ORDER BY` contains only date. Hence, right at transaction 102, the `RANGE` frame already includes **10 + 20 + 30 = 60**; transaction 103 also gets 60.

In the `ROWS` frame with `sale_id`, transaction 102 sums only **10 + 20 = 30**, while transaction 103 sums **10 + 20 + 30 = 60**.

**Neither approach is "always right".** If the report wants total **through end of day**, same-day rows receiving the same total may be exact. If it wants total **after each specific transaction**, use `ROWS` with a deterministic tiebreaker.

### 4.2. What are peers?

Within a partition, **peers** are rows **equal across all expressions in the window's `ORDER BY`**:

- `ORDER BY sale_day`: two same-day transactions are peers.
- `ORDER BY sale_day, sale_id`: because `sale_id` is unique in our sample table, no two distinct transactions are peers.
- No `ORDER BY` in the window: for peer semantics, **all rows in the partition** are peers.

Adding a tiebreaker column to `ORDER BY` makes per-transaction ordering deterministic, yet also **changes peer group membership** for `RANGE`, `GROUPS`, and `EXCLUDE TIES`/`GROUP`. Choose `ORDER BY` columns to match business semantics rather than blindly adding columns just to make output "look stable".

### 4.3. Without ORDER BY inside OVER

If you write:

~~~sql
SELECT
    sale_id,
    store_id,
    amount,
    SUM(amount) OVER (PARTITION BY store_id) AS store_total
FROM lab_wf242_sales
ORDER BY store_id, sale_id;
~~~

every A transaction gets **210.00**, and every B transaction gets **80.00**. When a window has no `ORDER BY` and no explicit frame, the default frame spans the **entire partition**.

Thus these three calculations differ:

1. `SUM(amount) OVER (PARTITION BY store_id)`: **whole-store** total on every row.
2. `SUM(amount) OVER (PARTITION BY store_id ORDER BY sale_day)`: cumulative **through the current date group**, including peers.
3. `SUM(amount) OVER (PARTITION BY store_id ORDER BY sale_day, sale_id ROWS UNBOUNDED PRECEDING)`: cumulative **through the current transaction** in deterministic order.

## 5. ROWS: sliding frame by row count

`ROWS` measures distance in **number of rows in the window ordering**, not days or value units.

### 5.1. Sum of the last three transactions

~~~sql
SELECT
    store_id,
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_sales_total,
    COUNT(*) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS rows_in_frame
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

Result:

| store_id | sale_id | amount | last_3_sales_total | rows_in_frame |
| --- | ---: | ---: | ---: | ---: |
| A | 101 | 10.00 | 10.00 | 1 |
| A | 102 | 20.00 | 30.00 | 2 |
| A | 103 | 30.00 | 60.00 | 3 |
| A | 104 | 40.00 | 90.00 | 3 |
| A | 105 | 50.00 | 120.00 | 3 |
| A | 106 | 60.00 | 150.00 | 3 |
| B | 201 | 5.00 | 5.00 | 1 |
| B | 202 | 15.00 | 20.00 | 2 |
| B | 203 | 25.00 | 45.00 | 3 |
| B | 204 | 35.00 | 75.00 | 3 |

Trace for A, transaction 104:

~~~text
101: 10
102: 20  <-- 2 PRECEDING
103: 30  <-- 1 PRECEDING
104: 40  <-- CURRENT ROW
105: 50
106: 60

Frame at 104 = {102, 103, 104}
Sum = 20 + 30 + 40 = 90
~~~

At transaction 101, **two preceding rows do not exist**, so the frame holds only transaction 101. SQL does not invent 0-amount rows to pad to three. When computing averages, `AVG(amount)` divides by the count of **non-`NULL` amounts actually in the frame**, not blindly by 3.

### 5.2. Moving average

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    ROUND(
        AVG(amount) OVER (
            PARTITION BY store_id
            ORDER BY sale_day, sale_id
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ),
        2
    ) AS avg_last_3_sales
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

For A, the values are **10.00, 15.00, 20.00, 30.00, 40.00, 50.00**:

- First transaction: average of 10 = 10.
- Second transaction: (10+20)/2 = 15.
- Fourth transaction: (20+30+40)/3 = 30.
- Sixth transaction: (40+50+60)/3 = 50.

If business rules require **displaying the average only once three full transactions exist**, separate the row-count check from the calculation:

~~~sql
WITH moving_values AS (
    SELECT
        store_id,
        sale_id,
        sale_day,
        AVG(amount) OVER (
            PARTITION BY store_id
            ORDER BY sale_day, sale_id
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS moving_avg,
        COUNT(*) OVER (
            PARTITION BY store_id
            ORDER BY sale_day, sale_id
            ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
        ) AS frame_count
    FROM lab_wf242_sales
)
SELECT
    store_id,
    sale_id,
    CASE
        WHEN frame_count = 3 THEN ROUND(moving_avg, 2)
        ELSE NULL
    END AS avg_only_full_frame
FROM moving_values
ORDER BY store_id, sale_id;
~~~

Each store's first two transactions receive `NULL` because the **frame does not yet hold three rows**. That is a **reporting rule we chose**, not `AVG`'s default behavior.

### 5.3. Centered frame: one row before and one row after

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING
    ) AS centered_3_rows_sum
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

For A, results across IDs 101–106 are **30, 60, 90, 120, 150, 110**. Transaction 103 gets 20+30+40 = 90. Transaction 106 only has a preceding row and itself, so it gets 50+60 = 110.

This frame **looks both backward and forward**. In complete historical reports that can be useful, yet in real-time systems the "next row" may **not have occurred yet**. Never label a metric "running average to date" when its formula peeks at future rows.

## 6. RANGE: sliding frame by value interval

`RANGE` differs from `ROWS` by inspecting **sort expression value intervals** rather than row positions. On date/time columns, time intervals can be used if supported by the SQL dialect.

In PostgreSQL, one example is:

~~~sql
RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
~~~

With ascending `ORDER BY sale_day`, the frame at date D includes transactions whose date lies in **D minus 2 days** through **D**, inclusive of both endpoints. All transactions on the same date are included together.

### 6.1. Total sales over a three-calendar-day window

~~~sql
SELECT
    store_id,
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day
        RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
    ) AS last_3_calendar_days_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

Result:

| store_id | sale_id | sale_day | last_3_calendar_days_total |
| --- | ---: | --- | ---: |
| A | 101 | 2026-03-01 | 10.00 |
| A | 102 | 2026-03-02 | 60.00 |
| A | 103 | 2026-03-02 | 60.00 |
| A | 104 | 2026-03-04 | 90.00 |
| A | 105 | 2026-03-05 | 90.00 |
| A | 106 | 2026-03-08 | 60.00 |
| B | 201 | 2026-03-01 | 5.00 |
| B | 202 | 2026-03-03 | 45.00 |
| B | 203 | 2026-03-03 | 45.00 |
| B | 204 | 2026-03-07 | 35.00 |

Key differences:

- For A on **03-04**, the three-calendar-day span covers **03-02, 03-03, 03-04**: sum 20+30+40 = **90**.
- For A on **03-05**, the span covers **03-03, 03-04, 03-05**: sum 40+50 = **90**, even with only **two transactions** because 03-03 had none.
- For A on **03-08**, the span covers **03-06, 03-07, 03-08**: only transaction 106 exists, so the sum is **60**.
- For B on **03-03**, the span covers 03-01 and 03-03, so 5+15+25 = **45**.

Compared with `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`, A's transaction 106 totals **150** across the last three rows, yet only **60** across the last three calendar days. Both numbers are right **under their respective frame definitions**.

### 6.2. Limitations of RANGE offsets

In PostgreSQL, when using a **finite-length** `PRECEDING`/`FOLLOWING` offset in `RANGE`:

- The window must have **strictly one `ORDER BY` expression** to measure intervals along that value.
- The offset type must match the sort type: e.g., `INTERVAL` for dates/timestamps, numeric for numeric columns where supported.
- For **equal values under `ORDER BY`**, tied rows are processed together by value bounds, not by ID.
- If `ORDER BY` uses `DESC`, `PRECEDING`/`FOLLOWING` follow the **declared sort direction**; do not assume `PRECEDING` means "earlier calendar date" as in ascending order.

Invalid example adding an ID key alongside a date offset:

~~~sql
-- PostgreSQL does not accept RANGE offsets with two ORDER BY keys.
SELECT
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
    )
FROM lab_wf242_sales;
~~~

When you need a **date-interval window**, keep only `ORDER BY sale_day` inside the `RANGE` window. Put `sale_id` in the **outermost `ORDER BY`** solely to display same-date rows deterministically; that never alters the frame's date span.

## 7. GROUPS: sliding frame by peer groups

`GROUPS` treats rows with equal `ORDER BY` values as **one peer group**. An offset of `1 PRECEDING` means the **preceding peer group**, whether that group holds one row or many.

For store A with `ORDER BY sale_day`, the groups are:

~~~text
Group 1: 03-01 -> [101: 10]
Group 2: 03-02 -> [102: 20, 103: 30]
Group 3: 03-04 -> [104: 40]
Group 4: 03-05 -> [105: 50]
Group 5: 03-08 -> [106: 60]
~~~

The frame:

~~~sql
GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
~~~

includes the **current date group** and **one immediately preceding populated date group**, not necessarily yesterday on the calendar.

~~~sql
SELECT
    store_id,
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS current_and_previous_date_group
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

Result:

| store_id | sale_id | sale_day | current_and_previous_date_group |
| --- | ---: | --- | ---: |
| A | 101 | 2026-03-01 | 10.00 |
| A | 102 | 2026-03-02 | 60.00 |
| A | 103 | 2026-03-02 | 60.00 |
| A | 104 | 2026-03-04 | 90.00 |
| A | 105 | 2026-03-05 | 90.00 |
| A | 106 | 2026-03-08 | 110.00 |
| B | 201 | 2026-03-01 | 5.00 |
| B | 202 | 2026-03-03 | 45.00 |
| B | 203 | 2026-03-03 | 45.00 |
| B | 204 | 2026-03-07 | 75.00 |

For example, at A on **03-08**: the preceding group is **03-05**, yielding 50+60 = **110**. That differs from `RANGE INTERVAL '2 days' PRECEDING`, which captures only 03-08 and returns **60** because 03-05 is three days away.

At A on **03-04**, the preceding group is **03-02** containing **two transactions**, yielding **20+30+40 = 90**. `1 PRECEDING` under `GROUPS` never means just one row.

### 7.1. Comparing all three frame units on the same data

| Unit | Example | What does "2 PRECEDING" mean? |
| --- | --- | --- |
| `ROWS` | `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` | **Two rows** immediately prior in window order |
| `RANGE` | `RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW` | Rows with date values within **two days** prior to the current date |
| `GROUPS` | `GROUPS BETWEEN 2 PRECEDING AND CURRENT ROW` | **Two peer groups** ordered prior to the current group |

`GROUPS` requires an ordering to form window peer groups. With multiple sales on the same date, `ORDER BY sale_day` groups by date. Adding unique `sale_id` to the window turns every row into its own peer group, making `GROUPS` behave like `ROWS` with the same offset on that dataset.

## 8. Frame bounds and their meanings

Frames can be declared using standard boundary keywords:

| Keyword/bound | Meaning |
| --- | --- |
| `UNBOUNDED PRECEDING` | Start of partition |
| `n PRECEDING` | n rows back (`ROWS`), n groups back (`GROUPS`), or n value units back (`RANGE`) |
| `CURRENT ROW` | Current row (`ROWS`) or current peer group (`RANGE`/`GROUPS`) |
| `n FOLLOWING` | n rows/groups/value units ahead depending on frame mode |
| `UNBOUNDED FOLLOWING` | End of partition |

Examples:

~~~sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING
ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
~~~

Bounds must appear in **valid order**. You cannot put an end bound that precedes the start bound in frame order, or put `UNBOUNDED FOLLOWING` as the start bound. Offset validity depends on SQL dialect and frame mode.

### 8.1. Summing the remaining tail of a partition

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
    ) AS remaining_including_current
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

For A, `remaining_including_current` is **210, 200, 180, 150, 110, 60**. At transaction 103, the frame holds 103–106, totaling 30+40+50+60 = **180**.

"Remaining" here means **remaining in the partition under the defined order**. It does not mean "unpaid revenue" or "forecasted future revenue"; those are different business concepts.

## 9. EXCLUDE: omitting rows right inside the window frame

Sometimes we want to keep the selected frame intact while **omitting specific rows** from the aggregate calculation. PostgreSQL supports the clause:

~~~sql
EXCLUDE NO OTHERS
EXCLUDE CURRENT ROW
EXCLUDE GROUP
EXCLUDE TIES
~~~

It appears **after the frame bounds**:

~~~sql
SUM(amount) OVER (
    PARTITION BY store_id
    ORDER BY sale_day
    GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    EXCLUDE GROUP
)
~~~

| Option | Rows excluded from the chosen frame |
| --- | --- |
| `EXCLUDE NO OTHERS` | **Excludes nothing**; default behavior |
| `EXCLUDE CURRENT ROW` | Excludes the **current row**, while keeping other peers if in the frame |
| `EXCLUDE GROUP` | Excludes the **entire peer group of the current row**, including itself |
| `EXCLUDE TIES` | Excludes **other peers**, while **keeping the current row** if in the frame |

**`EXCLUDE` never deletes rows from the `SELECT` output, nor does it replace `WHERE`.** It only adjusts **which rows inside the frame contribute when a specific window function evaluates**.

### 9.1. An example distinguishing all four options

Examine store A only. Use `ORDER BY sale_day` so the two 03-02 transactions are peers. The selected frame runs **from partition start through the end of the current date group**:

~~~sql
SELECT
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        ORDER BY sale_day
        GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE NO OTHERS
    ) AS no_others,
    SUM(amount) OVER (
        ORDER BY sale_day
        GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE CURRENT ROW
    ) AS without_current_row,
    SUM(amount) OVER (
        ORDER BY sale_day
        GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE GROUP
    ) AS without_current_group,
    SUM(amount) OVER (
        ORDER BY sale_day
        GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE TIES
    ) AS without_other_ties
FROM lab_wf242_sales
WHERE store_id = 'A'
ORDER BY sale_day, sale_id;
~~~

Result:

| sale_id | amount | no_others | without_current_row | without_current_group | without_other_ties |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 10.00 | 10.00 | `NULL` | `NULL` | 10.00 |
| 102 | 20.00 | 60.00 | 40.00 | 10.00 | 30.00 |
| 103 | 30.00 | 60.00 | 30.00 | 10.00 | 40.00 |
| 104 | 40.00 | 100.00 | 60.00 | 60.00 | 100.00 |
| 105 | 50.00 | 150.00 | 100.00 | 100.00 | 150.00 |
| 106 | 60.00 | 210.00 | 150.00 | 150.00 | 210.00 |

Trace for the two 03-02 transactions:

~~~text
Unexcluded frame for both 102 and 103:
    {101:10, 102:20, 103:30}
    SUM = 60

At transaction 102:
    NO OTHERS    = 10 + 20 + 30 = 60
    CURRENT ROW  = 10 + 30      = 40  (drops 102)
    GROUP        = 10           = 10  (drops both 102 and 103)
    TIES         = 10 + 20      = 30  (keeps 102, drops peer 103)

At transaction 103:
    NO OTHERS    = 10 + 20 + 30 = 60
    CURRENT ROW  = 10 + 20      = 30  (drops 103)
    GROUP        = 10           = 10  (drops both 102 and 103)
    TIES         = 10 + 30      = 40  (keeps 103, drops peer 102)
~~~

This is the single most important example distinguishing `EXCLUDE CURRENT ROW`, `EXCLUDE GROUP`, and `EXCLUDE TIES`: they are **not equivalent** whenever multiple rows share `ORDER BY` values.

### 9.2. Why does the first row return NULL when excluded?

At transaction 101, the initial frame holds **only transaction 101**. With `EXCLUDE CURRENT ROW` or `EXCLUDE GROUP`, the **frame becomes empty**.

In PostgreSQL:

- `SUM(amount)` on an empty frame returns **`NULL`**.
- `AVG(amount)` on an empty frame returns **`NULL`**.
- `COUNT(*)` on an empty frame returns **0**.

Never treat `SUM = NULL` as an actual 0 without an explicit policy for empty frames.

### 9.3. Why is EXCLUDE GROUP not the same as WHERE sale_day < current_day?

If the goal is **sales on transaction dates prior to the current date**, `EXCLUDE GROUP` on a group-cumulative frame expresses that directly: omit **all transactions on the same day** as the current transaction.

By contrast, you cannot simply add `WHERE sale_day < ...` at the outer query level to give each row its own prior-day total while still keeping every row in the output. To replace `EXCLUDE GROUP` with a correlated query or pre-aggregation by date, you must explicitly join/correlate the current row's date against prior data, as shown in the dialect alternatives below.

## 10. EXCLUDE CURRENT ROW vs shifting ROWS bounds

A frequent need is **sum of all prior transactions excluding the current one**. When order is uniquely defined by `sale_day, sale_id`, there are two ways:

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE CURRENT ROW
    ) AS previous_total_exclude,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS previous_total_bound
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

Both columns yield identical results on our sample table:

| store_id | sale_id | previous_total_exclude | previous_total_bound |
| --- | ---: | ---: | ---: |
| A | 101 | `NULL` | `NULL` |
| A | 102 | 10.00 | 10.00 |
| A | 103 | 30.00 | 30.00 |
| A | 104 | 60.00 | 60.00 |
| A | 105 | 100.00 | 100.00 |
| A | 106 | 150.00 | 150.00 |
| B | 201 | `NULL` | `NULL` |
| B | 202 | 5.00 | 5.00 |
| B | 203 | 20.00 | 20.00 |
| B | 204 | 45.00 | 45.00 |

`ROWS ... 1 PRECEDING` is a **more portable alternative** when a DBMS supports `ROWS` without `EXCLUDE`.

However, the two forms are **not interchangeable across all frames**. For example, `EXCLUDE GROUP` must exclude all peers, not just one current row. Likewise, `EXCLUDE TIES` must drop **other** peers while keeping the current row; you cannot emulate that mechanically by changing the bound to `1 PRECEDING`.

## 11. When EXCLUDE is unavailable: alternative representations

Some SQL dialects support `ROWS`/`RANGE` yet **lack `EXCLUDE`**. You can rewrite several cases using frame bounds, correlated subqueries, or intermediate aggregations. Always verify **business equivalence**, especially with `NULL`s and duplicate dates.

### 11.1. Sum of transactions prior to current, without EXCLUDE

The simplest approach uses `ROWS` ending at one row before:

~~~sql
SELECT
    store_id,
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS previous_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

The first transaction's empty frame still gives `SUM = NULL`, matching "no prior transactions exist".

### 11.2. Sum of prior dates, excluding all same-date peers

A widely portable pattern across DBMSs is a **correlated subquery**:

~~~sql
SELECT
    s.store_id,
    s.sale_id,
    s.sale_day,
    s.amount,
    (
        SELECT SUM(p.amount)
        FROM lab_wf242_sales AS p
        WHERE p.store_id = s.store_id
          AND p.sale_day < s.sale_day
    ) AS total_before_today
FROM lab_wf242_sales AS s
ORDER BY s.store_id, s.sale_day, s.sale_id;
~~~

For example, at A on 03-02, both transactions 102 and 103 get `total_before_today = 10`. On 03-04, the result is **60** (10+20+30). No transactions precede 03-01, so transaction 101 gets `NULL`.

This matches `GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW EXCLUDE GROUP` when ordered solely by date and amounts are non-`NULL`, without needing `EXCLUDE` syntax. The trade-off is that a correlated subquery can be costly on large datasets, depending on optimizer transformations.

### 11.3. Daily group totals followed by daily-level running sum

If the report is **per day**, rather than per transaction, group first:

~~~sql
WITH daily AS (
    SELECT store_id, sale_day, SUM(amount) AS daily_total
    FROM lab_wf242_sales
    GROUP BY store_id, sale_day
)
SELECT
    store_id,
    sale_day,
    daily_total,
    SUM(daily_total) OVER (
        PARTITION BY store_id
        ORDER BY sale_day
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_daily_total
FROM daily
ORDER BY store_id, sale_day;
~~~

In A, 03-02 has `daily_total = 50` and `cumulative_daily_total = 60`. Unlike the transactions table, this query returns **one row per `(store_id, sale_day)` pair**. Use it when the report's grain is truly **daily**; do not use it when individual transactions must remain separate without joining the daily totals back.

### 11.4. Do not subtract amount from a running sum and treat it as EXCLUDE

When `amount` is `NOT NULL` and using cumulative `SUM`, you might think of:

~~~sql
SUM(amount) OVER (...) - amount
~~~

Numerically this equals the sum prior to the current row, yet it is **not semantically identical** in SQL:

- On the first row, subtraction returns **0**, whereas `SUM` over an empty frame returns **`NULL`**.
- If `amount` is nullable, subtracting `NULL` yields `NULL` even when prior sums are known.
- For `EXCLUDE GROUP` or `EXCLUDE TIES`, the **entire peer group** matters, not just the current row's amount.
- For other functions like `AVG`, subtracting one value does not fix the denominator.

Whenever empty frames, peers, or missing values matter, use `ROWS` bounds, daily aggregation, or an explicit correlated query.

## 12. FIRST_VALUE, LAST_VALUE, and frame defaults

`SUM` and `AVG` are not the only functions governed by frames. `FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE` also read values from the **current frame**.

### 12.1. LAST_VALUE does not automatically mean "last row of partition"

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    LAST_VALUE(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
    ) AS last_in_default_frame,
    LAST_VALUE(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS last_in_partition
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

Because `ORDER BY sale_day, sale_id` gives each transaction a unique position, the default frame stops at the **current row**. Consequently, A's `last_in_default_frame` at transaction 102 is **20.00**, not A's final transaction amount.

By contrast, `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` spans the **entire partition**, so `last_in_partition` is **60.00** on all A rows and **35.00** on all B rows.

This is vital when writing "opening/closing value" reports. `LAST_VALUE` retrieves the **last row of the frame**, never automatically "the last value of the group" unless the frame covers the whole group.

### 12.2. Ranking functions and LAG/LEAD do not work like frame-based SUM

In PostgreSQL, `ROW_NUMBER`, `RANK`, `DENSE_RANK`, as well as `LAG`/`LEAD`, are defined by **partition and window order**; they **do not use frames the way `SUM`/`AVG` or `LAST_VALUE` do**. Never add `ROWS BETWEEN ...` expecting `LAG` to be limited to two frame rows or `ROW_NUMBER` to reset whenever the frame slides.

To fetch the previous transaction's amount, use:

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    LAG(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
    ) AS previous_amount
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

That looks up one row prior in partition order, **distinct from** summing multiple rows inside a frame.

## 13. Processing scope: WHERE, GROUP BY, HAVING, and ORDER BY

An `OVER` clause evaluates over **rows that passed the filtering/grouping stages** of that query level. This creates several common pitfalls.

### 13.1. WHERE filters rows before same-level windows run

~~~sql
SELECT
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        ORDER BY sale_day, sale_id
        ROWS UNBOUNDED PRECEDING
    ) AS running_total
FROM lab_wf242_sales
WHERE store_id = 'A'
  AND sale_day >= DATE '2026-03-04'
ORDER BY sale_day, sale_id;
~~~

The query keeps only three transactions (**104, 105, 106**) before computing the window. Running totals are therefore **40, 90, 150**, rather than 100, 150, 210 across A's **full history**.

If the requirement is "accumulate from the start of history, **then display only from 03-04 onward**", separate the two stages using a subquery/CTE:

~~~sql
WITH running AS (
    SELECT
        store_id, sale_id, sale_day, amount,
        SUM(amount) OVER (
            PARTITION BY store_id
            ORDER BY sale_day, sale_id
            ROWS UNBOUNDED PRECEDING
        ) AS running_total
    FROM lab_wf242_sales
)
SELECT sale_id, sale_day, amount, running_total
FROM running
WHERE store_id = 'A'
  AND sale_day >= DATE '2026-03-04'
ORDER BY sale_day, sale_id;
~~~

Now transactions **104, 105, 106** show **100, 150, 210**. Placing the exact same date predicate at **two different query levels** changes the accumulation scope.

### 13.2. Never use window functions directly in same-level WHERE

The following is **invalid** in PostgreSQL:

~~~sql
-- INVALID: window functions do not belong in same-level WHERE.
SELECT sale_id, amount
FROM lab_wf242_sales
WHERE SUM(amount) OVER (
    PARTITION BY store_id
    ORDER BY sale_day, sale_id
    ROWS UNBOUNDED PRECEDING
) >= 100;
~~~

To filter on a window result, compute it inside a CTE/subquery and apply `WHERE` outside:

~~~sql
WITH running AS (
    SELECT
        store_id, sale_id, sale_day, amount,
        SUM(amount) OVER (
            PARTITION BY store_id
            ORDER BY sale_day, sale_id
            ROWS UNBOUNDED PRECEDING
        ) AS running_total
    FROM lab_wf242_sales
)
SELECT store_id, sale_id, running_total
FROM running
WHERE running_total >= 100
ORDER BY store_id, sale_day, sale_id;
~~~

Result is A's transactions **104, 105, 106** with totals **100, 150, 210**. B never reaches 100 in our sample data.

### 13.3. ORDER BY inside OVER differs from outermost ORDER BY

~~~sql
SELECT
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS UNBOUNDED PRECEDING
    ) AS running_total
FROM lab_wf242_sales
ORDER BY amount DESC, sale_id DESC;
~~~

Rows are **displayed in descending amount order**, while `running_total` is still computed in **ascending date then ID order per store**. Both `ORDER BY` clauses serve **two different jobs**.

## 14. Naming windows when multiple calculations share scope

When needing a cumulative sum, moving sum, and moving average at once, a query would otherwise repeat `PARTITION BY` and `ORDER BY` multiple times. PostgreSQL provides the `WINDOW` clause to name configurations:

~~~sql
SELECT
    store_id,
    sale_id,
    sale_day,
    amount,
    SUM(amount) OVER w_running AS running_total,
    SUM(amount) OVER w_recent AS last_3_total,
    ROUND(AVG(amount) OVER w_recent, 2) AS last_3_average
FROM lab_wf242_sales
WINDOW
    w_running AS (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ),
    w_recent AS (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    )
ORDER BY store_id, sale_day, sale_id;
~~~

For example, at A–104, the three values are:

- `running_total = 100.00`.
- `last_3_total = 90.00`.
- `last_3_average = 30.00`.

The `WINDOW` clause creates no stored table; it names window definitions for reuse within the same `SELECT`. Inheritance/override rules across windows vary in subtle ways across DBMSs, so here we write **two explicit specifications** rather than extending a window that already declares a frame.

## 15. NULLs, empty frames, and days with no transactions

`lab_wf242_sales` intentionally declares `amount NOT NULL` so frame logic stays clear without missing values. On real tables containing `NULL`, distinguish **three concepts**:

1. **Rows in the frame**: determined by `ROWS`, `RANGE`, or `GROUPS` and potentially adjusted by `EXCLUDE`.
2. **Non-NULL `amount` values in the frame**: can be fewer than the row count.
3. **Days with no transactions**: have no rows to generate a window output unless you **first construct a calendar axis**.

Standalone runnable PostgreSQL example:

~~~sql
WITH sample(seq, amount) AS (
    VALUES
        (1, 10::numeric),
        (2, NULL::numeric),
        (3, 30::numeric)
)
SELECT
    seq,
    amount,
    COUNT(*) OVER (
        ORDER BY seq ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS row_count,
    COUNT(amount) OVER (
        ORDER BY seq ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS known_amount_count,
    SUM(amount) OVER (
        ORDER BY seq ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS amount_sum,
    AVG(amount) OVER (
        ORDER BY seq ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS amount_avg
FROM sample
ORDER BY seq;
~~~

| seq | amount | row_count | known_amount_count | amount_sum | amount_avg |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 10 | 1 | 1 | 10 | 10 |
| 2 | `NULL` | 2 | 1 | 10 | 10 |
| 3 | 30 | 3 | 2 | 40 | 20 |

`COUNT(*)` counts **rows in the frame**, whereas `COUNT(amount)` counts only rows with non-`NULL` amounts. `SUM` and `AVG` ignore `NULL` amounts. When every amount in a frame is `NULL` or the frame is empty, `SUM`/`AVG` return `NULL`; `COUNT(*)` on an empty frame returns 0.

### 15.1. "No transaction yesterday" vs "yesterday's sales were 0"

Applying `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` to a transactions table counts only **existing rows**. To compute a **calendar-day moving average** including zero-sale days, generate a date series, join or aggregate daily sales, and run the frame over **one row per calendar day**.

PostgreSQL example for **store A** across 03-01–03-08:

~~~sql
WITH calendar AS (
    SELECT d::date AS day_value
    FROM generate_series(
        DATE '2026-03-01',
        DATE '2026-03-08',
        INTERVAL '1 day'
    ) AS g(d)
),
daily AS (
    SELECT sale_day, SUM(amount) AS daily_amount
    FROM lab_wf242_sales
    WHERE store_id = 'A'
    GROUP BY sale_day
),
calendar_daily AS (
    SELECT
        c.day_value,
        COALESCE(d.daily_amount, 0) AS daily_amount
    FROM calendar AS c
    LEFT JOIN daily AS d
        ON d.sale_day = c.day_value
)
SELECT
    day_value,
    daily_amount,
    SUM(daily_amount) OVER (
        ORDER BY day_value
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_calendar_days
FROM calendar_daily
ORDER BY day_value;
~~~

03-03, 03-06, and 03-07 are generated by the calendar with 0 sales per the **zero-transaction day convention**. On this strictly one-row-per-day calendar set, `ROWS 2 PRECEDING` now corresponds to **three consecutive calendar days**. This is helpful for plotting continuous charts, though empty days should be imputed as 0 only when business and ingestion processes guarantee that meaning.

`generate_series` is a PostgreSQL utility; other DBMSs need a calendar dimension table or an alternative series generator.

## 16. Differences by SQL dialect

Window frame syntax is not uniform across DBMSs. A query using `EXCLUDE TIES` in PostgreSQL must not be assumed to work in MySQL or SQL Server.

| DBMS / version | `ROWS` | `RANGE` | `GROUPS` | `EXCLUDE` | Practical notes |
| --- | --- | --- | --- | --- | --- |
| **PostgreSQL 11+** | Yes | Yes, supports offsets matching `ORDER BY` types | Yes | Supports `NO OTHERS`, `CURRENT ROW`, `GROUP`, `TIES` | Examples like `INTERVAL '2 days'` and `IS DISTINCT FROM` use PostgreSQL syntax |
| **SQLite 3.28.0+** | Yes | Yes | Yes | Yes | Date/time expressions, types, and `RANGE` offsets must follow SQLite's value model |
| **MySQL 8.0** | Yes | Yes, with dialect restrictions | No `GROUPS` syntax | No PostgreSQL-style `EXCLUDE` | Use `ROWS`, `RANGE`, or auxiliary queries/aggregations instead |
| **SQL Server (T-SQL)** | Yes | Yes, but `RANGE` bounds are restricted; no arbitrary `n PRECEDING` like PostgreSQL | No PostgreSQL-style `GROUPS` | No PostgreSQL-style `EXCLUDE` | Typically uses `ROWS`, CTEs, or correlated subqueries for time windows |
| **Oracle Database** | Yes | Yes | Modern releases support group frames; verify exact version | Exclusion syntax/support depends on version; do not assume PostgreSQL parity | Oracle has rich analytic syntax, yet support details vary across releases |

**Version note:** the table above summarizes general capabilities and key version milestones, and never replaces documentation for the **exact server version running**. When porting reports, verify both syntax and **semantics of peers, `NULL`s, offsets, and default frames**, not merely whether the query compiles.

### 16.1. PostgreSQL: full unit support and EXCLUDE

Full PostgreSQL example:

~~~sql
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day
        GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE GROUP
    ) AS total_of_prior_date_groups
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

In store A on 03-02, both transactions 102 and 103 return **10.00**. This is not "total before one row", but **total prior to the current date group**.

### 16.2. MySQL: use ROWS for row-count frames

Pattern applicable in MySQL 8.0 once the corresponding source table and columns exist:

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

For date-group calculations or peer exclusions in MySQL, you cannot simply swap `GROUPS` for `ROWS`: reshape the data accordingly, such as pre-aggregating by date or using a correlated query.

### 16.3. SQL Server: ROWS is far more common than offset RANGE

T-SQL pattern:

~~~sql
-- T-SQL example, assuming dbo.sales exists with matching columns.
SELECT
    store_id,
    sale_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_total
FROM dbo.sales
ORDER BY store_id, sale_day, sale_id;
~~~

However, never assume that:

~~~sql
-- Not directly portable verbatim from PostgreSQL to T-SQL:
RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
~~~

is valid in SQL Server. For date-interval requirements, use date predicates in a correlated subquery or join a calendar table and apply `ROWS` over data **reduced to one row per day**.

### 16.4. SQLite: GROUPS and EXCLUDE exist in suitable versions

Recent SQLite supports `GROUPS` and `EXCLUDE` forms inside window frames, though it lacks PostgreSQL's full type/interval syntax. For example:

~~~sql
GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
EXCLUDE TIES
~~~

works in supported SQLite versions. Conversely, `INTERVAL '2 days'` cannot be copied verbatim to SQLite; understand how dates are stored (ISO-8601 text, Julian numbers, Unix timestamps...) before defining `RANGE` intervals.

### 16.5. Choosing a portable approach

| Need | Approach when portability is a priority |
| --- | --- |
| Cumulative per transaction | `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` with deterministic tiebreaker |
| Sum of last three transactions | `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` |
| Sum prior to current transaction | `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING` |
| Sum over three calendar days | Date predicate in correlated subquery; or one-row-per-day series + `ROWS` |
| Sum across tied value groups | Aggregate to one row per group, then apply frame over the grouped table |
| Exclude the entire current date | Correlated subquery with `other.sale_day < current.sale_day` or daily aggregation |
| Exclude other peers while keeping current row | Document peer group and math clearly; use `EXCLUDE TIES` where available, or construct per-function equivalents |

## 17. Performance and result stability

Window functions generally process rows by `PARTITION BY` and `ORDER BY`. Having multiple frames in a single query can force extra sorts, state tracking, or buffering on the server.

### 17.1. Indexes and ordering

For queries on our sample table, an index that may suit certain production workloads is:

~~~sql
-- Illustrative DDL: optional for the practice lab.
CREATE INDEX lab_wf242_store_day_id_idx
ON lab_wf242_sales (store_id, sale_day, sale_id);
~~~

An index on **store → date → ID** can assist queries filtering and sorting on those columns. Still, this **never guarantees** PostgreSQL will skip every sort or always pick the index: plans depend on row count, statistics, scan cost, and expressions.

On a ten-row table, a sequential scan plus tiny sort is completely reasonable. Do not add lots of indexes just for a practice exercise.

### 17.2. Inspecting plans with EXPLAIN

~~~sql
EXPLAIN
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_total
FROM lab_wf242_sales;
~~~

PostgreSQL's `EXPLAIN` displays `WindowAgg` steps and data access/sort nodes. Use it to inspect the **estimated plan**; real runtime characteristics differ between small test sets and production tables.

### 17.3. Avoid cumulative errors from fan-out JOINs

If before computing a window you join each sale with multiple detail rows, a single sale can **multiply into several rows**. Then `ROWS 2 PRECEDING` counts **post-JOIN rows** rather than three real sales.

Before applying a window frame, verify the **grain** of the input data: is one row a transaction, a line item, or a day? If accumulating per transaction, aggregate child details back to **one row per `sale_id`** before windowing.

### 17.4. OFFSET, new records, and deterministic ordering

Paginated reports sorted by `sale_day, sale_id` have deterministic ordering on a **fixed data snapshot**. However, if new transactions arrive mid-pagination, row positions shift and frames recompute differently.

For closed-period reports, stable snapshots are often preferable; for real-time feeds, account for live updates or design consistent read strategies.

## 18. Common mistakes

| Pattern or assumption | Problem | Fix |
| --- | --- | --- |
| `SUM(amount) OVER (ORDER BY sale_day)` expecting row-by-row accumulation | Default `RANGE` frame includes all same-date peers | For row-by-row: `ROWS UNBOUNDED PRECEDING` with `ORDER BY sale_day, sale_id` |
| `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` for "three calendar days" | Empty days or multiple same-day rows skew the day span | Use `RANGE INTERVAL` where supported or a calendar table |
| `ORDER BY depth` / `ORDER BY sale_day` omitting tiebreakers for `ROWS` | Tied rows have non-deterministic internal order | Add a unique key when counting by row |
| `ORDER BY sale_day, sale_id` in PostgreSQL `RANGE INTERVAL '2 days'` | Offset `RANGE` requires a single `ORDER BY` key | Use only `ORDER BY sale_day` inside the temporal window |
| Interpreting `GROUPS 1 PRECEDING` as one row back | One peer group can contain many rows | Distinguish group count from row count |
| Interpreting `EXCLUDE CURRENT ROW` as dropping all same-day rows | Drops only the current row itself | Use `EXCLUDE GROUP` to drop the whole peer group |
| Interpreting `EXCLUDE TIES` as dropping the current row too | `TIES` keeps current row and drops other peers | Use `EXCLUDE GROUP` to drop the whole group |
| Assuming `SUM` of an empty frame returns 0 | `SUM` returns `NULL` when nothing is summed | Keep `NULL` or apply `COALESCE` per business rules |
| Assuming `COUNT(*)` and `COUNT(amount)` are always equal | Rows with `amount IS NULL` are counted by `COUNT(*)` | Choose the right counting function |
| Adding `WHERE sale_day >= ...` expecting running total from start of history | `WHERE` filters inputs before same-level windows run | Compute window in a CTE, filter dates in the outer query |
| Using a window function directly in same-level `WHERE` | Invalid in PostgreSQL | Compute in a CTE/subquery, filter outside |
| Assuming `LAST_VALUE(amount)` always gets the partition's last value | Default frame can stop at current row or peer | Declare bounds up to `UNBOUNDED FOLLOWING` |
| Copying PostgreSQL `EXCLUDE` directly to MySQL/SQL Server | Syntax not equivalently supported | Use `ROWS` bounds or equivalent query rewrites |
| Subtracting `amount` to emulate all `EXCLUDE` modes | Fails on peers, empty frames, `NULL`, or `AVG` | Design equivalents tailored to the calculation and frame |
| Adding outermost `ORDER BY` thinking it controls the frame | Outer `ORDER BY` only sorts display output; frame order is inside `OVER` | Specify both explicitly as needed |

## 19. Practice exercises with answers

Exercises use `lab_wf242_sales` from Section 2 unless marked standalone. Predict **which rows enter the frame** before calculating sums; doing so prevents mistakes far better than memorizing formulas.

### Exercise 1 — Transaction-by-transaction running total

**Requirement:** write a query returning `store_id`, `sale_id`, `amount`, and `running_total` per store; same-day transactions ordered by ascending ID.

**Answer:**

~~~sql
SELECT
    store_id,
    sale_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

For A, totals are **10, 30, 60, 100, 150, 210**. For B: **5, 20, 45, 80**.

### Exercise 2 — Sum of the last three transactions

**Requirement:** find the sum of three transactions including the current one, regardless of date gaps.

**Answer:**

~~~sql
SELECT
    store_id,
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

At A–106, the result is **150** because the last three transactions are 104, 105, and 106 with amounts 40+50+60. This is not the sum of the last three calendar days.

### Exercise 3 — Default RANGE on duplicate dates

**Question:** do these two expressions always give the same value at transaction A–102?

~~~sql
SUM(amount) OVER (
    PARTITION BY store_id ORDER BY sale_day
)

SUM(amount) OVER (
    PARTITION BY store_id ORDER BY sale_day, sale_id
    ROWS UNBOUNDED PRECEDING
)
~~~

**Answer:** **no**. The first uses the default `RANGE` frame, capturing both same-day transactions 102 and 103, returning **60** at 102. The `ROWS` version with ID tiebreaker returns **30** at 102. Both return 60 at 103.

### Exercise 4 — Symmetric frame

**Requirement:** at A–104 (40), calculate the sum of one preceding row, current row, and one following row.

**Answer:**

~~~sql
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING
    ) AS centered_sum
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

At 104, the frame contains transactions **103 (30), 104 (40), 105 (50)**, totaling **120**.

### Exercise 5 — Three calendar days vs three transactions

**Requirement:** at A–106 on 03-08, compare these two frames:

~~~sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW

RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
~~~

**Answer:** `ROWS` ordered by `sale_day, sale_id` returns **150** (40+50+60). `RANGE` ordered by `sale_day` returns **60**, because 03-06–03-08 contains only transaction 106. These are two different reporting definitions.

### Exercise 6 — GROUPS with multi-transaction days

**Requirement:** use `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW` by date. What are the values for A–104 and A–106?

**Answer:**

~~~sql
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS sum_two_date_groups
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

A–104 gets **90** from the 03-02 group (20+30) and 03-04 group (40). A–106 gets **110** from the 03-05 group (50) and 03-08 group (60).

### Exercise 7 — All four EXCLUDE options

**Requirement:** at A–102, `GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` ordered by `sale_day` totals 60. Give the results when adding `EXCLUDE NO OTHERS`, `CURRENT ROW`, `GROUP`, and `TIES`.

**Answer:**

| Option | Result | Explanation |
| --- | ---: | --- |
| NO OTHERS | 60 | Sums 101, 102, 103 |
| CURRENT ROW | 40 | Drops 102, leaving 101 + 103 |
| GROUP | 10 | Drops both 102 and 103 since same date |
| TIES | 30 | Keeps 102, drops peer 103; leaves 101 + 102 |

Key point: **`CURRENT ROW` and `GROUP` differ when peers exist; `TIES` keeps the current row itself**.

### Exercise 8 — Total prior to transaction without EXCLUDE

**Requirement:** the DBMS lacks `EXCLUDE`; compute the total prior to the current transaction in date/ID order.

**Answer:**

~~~sql
SELECT
    store_id,
    sale_id,
    SUM(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
    ) AS previous_total
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

At A–101 no preceding row exists, so `previous_total IS NULL`; at A–104 the result is **60**.

### Exercise 9 — Total prior to current date, dropping same-date group

**Requirement:** at each transaction, sum only transactions from **prior dates**, excluding other transactions on the same date. Write without `EXCLUDE`.

**Answer:**

~~~sql
SELECT
    s.store_id,
    s.sale_id,
    s.sale_day,
    (
        SELECT SUM(p.amount)
        FROM lab_wf242_sales AS p
        WHERE p.store_id = s.store_id
          AND p.sale_day < s.sale_day
    ) AS previous_days_total
FROM lab_wf242_sales AS s
ORDER BY s.store_id, s.sale_day, s.sale_id;
~~~

Both A–102 and A–103 receive **10**, because only 03-01's 10 precedes them. A–104 receives **60**.

### Exercise 10 — Filtering on a window sum

**Requirement:** find transactions where the store's running total reaches **100 or more**. Why can't you place the window function directly in same-level `WHERE`?

**Answer:**

~~~sql
WITH running AS (
    SELECT
        store_id, sale_id, sale_day,
        SUM(amount) OVER (
            PARTITION BY store_id
            ORDER BY sale_day, sale_id
            ROWS UNBOUNDED PRECEDING
        ) AS running_total
    FROM lab_wf242_sales
)
SELECT store_id, sale_id, running_total
FROM running
WHERE running_total >= 100
ORDER BY store_id, sale_day, sale_id;
~~~

Output contains only A–104, A–105, and A–106 with totals **100, 150, 210**. Compute the window in a CTE and filter in the outer query; same-level `WHERE` executes before windows.

### Exercise 11 — Partition-end LAST_VALUE

**Requirement:** on each transaction, display the `amount` of the **final transaction** in `sale_day, sale_id` order within the same store.

**Answer:**

~~~sql
SELECT
    store_id,
    sale_id,
    LAST_VALUE(amount) OVER (
        PARTITION BY store_id
        ORDER BY sale_day, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS last_amount
FROM lab_wf242_sales
ORDER BY store_id, sale_day, sale_id;
~~~

All A transactions receive **60**; all B transactions receive **35**. Omitting `UNBOUNDED FOLLOWING` makes `LAST_VALUE` read the last row of the **default frame** instead.

### Exercise 12 — Choosing the right frame unit

**Requirement:** match each business requirement to a frame choice:

1. Last three **transactions**.
2. Last three **calendar days**, measured from the current date.
3. Last two **days with transactions**, where each day may have multiple transactions.
4. Total from start up to right before the current **same-day transaction group**.

**Reference answer (PostgreSQL):**

| Requirement | Frame / representation |
| --- | --- |
| 1 | `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` with deterministic transaction order |
| 2 | `RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW`, `ORDER BY sale_day` |
| 3 | `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW`, `ORDER BY sale_day` |
| 4 | `GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW EXCLUDE GROUP`, `ORDER BY sale_day` |

For requirement 2, if **days with zero transactions** must also appear as report rows, join against a calendar axis; `RANGE` over raw transactions alone never generates rows for empty days.

## 20. Quick reminders

| Goal | PostgreSQL pattern | Watch out for |
| --- | --- | --- |
| Transaction-by-transaction running total | `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` | Use an ordering with a tiebreaker |
| Sum of last few transactions | `ROWS BETWEEN n PRECEDING AND CURRENT ROW` | Counts rows, not days |
| Sum over a date span | `RANGE BETWEEN INTERVAL 'n days' PRECEDING AND CURRENT ROW` | Needs compatible date `ORDER BY`, single key with offsets |
| Sum over recent peer groups | `GROUPS BETWEEN n PRECEDING AND CURRENT ROW` | Peer groups are defined by `ORDER BY` |
| Default accumulation with `ORDER BY` | `RANGE UNBOUNDED PRECEDING` through current peer group | Rows sharing sort keys receive the same total |
| Omit current row itself | `EXCLUDE CURRENT ROW` | Does not automatically omit other peers |
| Omit whole current peer group | `EXCLUDE GROUP` | Also omits current row |
| Omit other peers, keep current row | `EXCLUDE TIES` | Different from `EXCLUDE GROUP` |
| Exclude nothing | `EXCLUDE NO OTHERS` | Default behavior |
| Prior total without `EXCLUDE` | `ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING` | First frame in partition is empty; `SUM` returns `NULL` |
| Partition-end value | `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING` with `LAST_VALUE` | Never rely on default frame |
| Filter on window result | CTE/subquery then outer `WHERE` | Same-level `WHERE` rejects window functions |

Before writing a window function, ask yourself: **"What is the unit of 'preceding'—rows, value intervals, or peer groups?"** Then confirm **what the window partitions by**, **whether the ordering is unambiguous**, **where the frame starts and ends**, and **whether any rows are excluded**. Separating those decisions ensures accurate running totals and moving averages, clean handling of same-day transactions, and safe query porting across SQL dialects without silently altering semantics.

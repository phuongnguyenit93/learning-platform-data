# Window Bounds, Default Frames, and Peer Row Effects

When learning SQL window functions, many people grow comfortable with `OVER (PARTITION BY ... ORDER BY ...)` yet overlook a component that determines the final result: the **window frame**. Simply having **two rows share the same sort value** can cause a running `SUM` to jump from 100 straight to 220 on **both same-date rows**, instead of incrementing 150 then 220 as the author expected.

Another trap appears with `LAST_VALUE`. Its name suggests it always returns "the value on the last row of the entire group", yet under the default frame with `ORDER BY`, it typically returns the value at the **last row of the current frame** — not the last row of the whole partition.

This lesson belongs to **Database SQL → Window Functions → Window Bounds, Default Frames, and Peer Row Effects**. We will distinguish:

- **Partition**: the group of rows the window function operates on.
- **Window ordering**: the logical ordering of rows within each partition.
- **Window frame**: the subset of the partition that frame-aware functions use when evaluating each row.
- **Peer rows**: rows sharing equal values across all `ORDER BY` expressions in the window specification.
- **Frame bounds**: start and end boundaries such as `UNBOUNDED PRECEDING`, `CURRENT ROW`, and `1 FOLLOWING`.

Hands-on queries primarily use **PostgreSQL**. Exact rules for defaults, frame options, and syntax support must be verified when porting to other DBMSs.

## 1. Three levels to distinguish: partition, ordering, and frame

The full structure can take the form:

```sql
window_function(...) OVER (
    PARTITION BY partition_expression
    ORDER BY sort_expression
    ROWS BETWEEN frame_start AND frame_end
)
```

The three components inside `OVER` serve distinct roles:

| Component | Question answered | Example |
| --- | --- | --- |
| `PARTITION BY region` | Which rows belong to the same calculation group? | Each region evaluated independently |
| `ORDER BY sold_on` | How are rows within the group logically ordered? | By sale date |
| `ROWS BETWEEN ... AND ...` | For the current row, which rows enter the calculation frame? | From group start to current row |

Example:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

means: for each sale row, take all rows in the **same region**, sort by date then transaction ID so no ties remain, and sum amounts from the **start of the region up to this exact row**.

However, omitting `ROWS BETWEEN ...` makes PostgreSQL apply the **default frame**, which can produce different numbers when rows share `sold_on`.

### Visualizing the three layers

```text
Entire table
  ├── partition North
  │     ├── 2026-03-01: sale 1
  │     ├── 2026-03-02: sale 2, sale 3  ← same date, peers
  │     ├── 2026-03-04: sale 4
  │     └── 2026-03-05: sale 5, sale 6  ← same date, peers
  └── partition South
        ├── 2026-03-01: sale 7, sale 8
        ├── 2026-03-03: sale 9
        └── 2026-03-06: sale 10

At sale 2, the frame can be:
  ROWS from start through 2nd row:      sale 1, sale 2
  Default RANGE by sold_on:             sale 1, sale 2, sale 3
  GROUPS covering current date group:   sale 2, sale 3
```

Key point: **a frame is a subset relative to the row being evaluated**, not always the entire partition.

## 2. Practice data: same-date transactions and NULL values

Open a **PostgreSQL sandbox** session and create the following temporary table:

```sql
CREATE TEMP TABLE window_frames_lab (
    sale_id INTEGER PRIMARY KEY,
    region  TEXT NOT NULL,
    sold_on DATE NOT NULL,
    amount  NUMERIC(10, 2)
);

INSERT INTO window_frames_lab (sale_id, region, sold_on, amount)
VALUES
    (1,  'North', DATE '2026-03-01', 100.00),
    (2,  'North', DATE '2026-03-02',  50.00),
    (3,  'North', DATE '2026-03-02',  70.00),
    (4,  'North', DATE '2026-03-04',   NULL),
    (5,  'North', DATE '2026-03-05',  20.00),
    (6,  'North', DATE '2026-03-05',   0.00),
    (7,  'South', DATE '2026-03-01',  40.00),
    (8,  'South', DATE '2026-03-01',  60.00),
    (9,  'South', DATE '2026-03-03',  90.00),
    (10, 'South', DATE '2026-03-06',   NULL);

SELECT sale_id, region, sold_on, amount
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

This is a **temporary table**, existing only for the current session. If a table with the same name already exists, use a fresh session or rename it before re-running.

Data groups:

| Region | Date | Transactions | Amounts |
| --- | --- | --- | --- |
| North | 2026-03-01 | 1 | 100 |
| North | 2026-03-02 | 2, 3 | 50, 70 |
| North | 2026-03-04 | 4 | `NULL` |
| North | 2026-03-05 | 5, 6 | 20, 0 |
| South | 2026-03-01 | 7, 8 | 40, 60 |
| South | 2026-03-03 | 9 | 90 |
| South | 2026-03-06 | 10 | `NULL` |

North's known total is **240**; South's is **190**. `NULL` means the amount is undetermined, not 0; transaction 6 has an **actual 0** amount.

Duplicate dates were included intentionally to illustrate **peer rows**.

## 3. How are peer rows determined?

Two rows are **peers** if they have equal values across **the window's entire list of `ORDER BY` expressions**.

Example:

```sql
OVER (
    PARTITION BY region
    ORDER BY sold_on
)
```

In North:

- Sale 2 and sale 3 are peers, sharing `sold_on = 2026-03-02`.
- Sale 5 and sale 6 are peers, sharing `sold_on = 2026-03-05`.
- Sale 1 and sale 4 have no peers in North.

In South, sale 7 and sale 8 are peers.

### Peers depend on all sort keys

If you add a second sort key:

```sql
OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
)
```

then sale 2 and sale 3 are **no longer peers**, because their `sale_id`s differ. Every transaction in our sample table has a distinct primary key, so no two rows tie across `(sold_on, sale_id)`.

This both makes ordering deterministic and **alters peer groups** — which in turn changes `RANGE`/`GROUPS` frames and functions like `RANK`.

### Peers do not mean identical entire rows

Sale 2 and sale 3 have different `sale_id` and `amount`, yet they remain peers when the window orders solely by `ORDER BY sold_on`. Columns absent from the window's `ORDER BY` **do not participate in determining peers**.

Also do not confuse peer rows with rows in the same `region`. `PARTITION BY region` defines the outer scope; within each partition there can be **many peer groups**.

## 4. PostgreSQL default frames: with ORDER BY vs without ORDER BY

This is the single most important rule in the lesson.

### 4.1. With ORDER BY and no explicit frame

In PostgreSQL, for frame-aware window functions, when `ORDER BY` is present without an explicit frame, the default semantics are:

```sql
RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

The frame starts at the **beginning of the partition** and ends at the **last peer of the current row** in `ORDER BY` order.

In `RANGE` mode, `CURRENT ROW` **does not simply mean the current physical row**. It includes the entire peer group at that boundary.

Example:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on
)
```

has the exact same frame as:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on
    RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

When evaluated at sale 2 (03-02), the frame contains **both sale 2 and sale 3** on that date, even though sale 3 follows sale 2 in display order.

### 4.2. Without ORDER BY inside OVER

When `ORDER BY` is omitted, all rows in a partition belong to **one single peer group**. The default frame therefore covers the **entire partition**.

```sql
SELECT
    sale_id,
    region,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
    ) AS region_total
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Every North row gets `region_total = 240`; every South row gets `region_total = 190`.

If you omit both `PARTITION BY` and `ORDER BY`:

```sql
SUM(amount) OVER ()
```

the entire result set forms **one partition**, and the table total of **430** appears on every row.

### 4.3. Outer ORDER BY does not change the frame

Compare:

```sql
SELECT sale_id,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on
       ) AS running_total
FROM window_frames_lab
ORDER BY sale_id DESC;
```

`ORDER BY sale_id DESC` at the end of the query only changes the **display order of result rows**. It does not turn the frame order into descending `sale_id`. To change window calculation logic, modify `ORDER BY` **inside `OVER`**.

## 5. Demonstrating the step-jump running total trap on duplicate dates

Run:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on
    ) AS sum_default
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Output on the sample table:

| `sale_id` | `region` | `sold_on` | `amount` | `sum_default` |
| ---: | --- | --- | ---: | ---: |
| 1 | North | 03-01 | 100 | 100 |
| 2 | North | 03-02 | 50 | 220 |
| 3 | North | 03-02 | 70 | 220 |
| 4 | North | 03-04 | `NULL` | 220 |
| 5 | North | 03-05 | 20 | 240 |
| 6 | North | 03-05 | 0 | 240 |
| 7 | South | 03-01 | 40 | 100 |
| 8 | South | 03-01 | 60 | 100 |
| 9 | South | 03-03 | 90 | 190 |
| 10 | South | 03-06 | `NULL` | 190 |

Displayed dates are abbreviated to month-day in 2026.

### Why did sale 2 already receive 220?

North through 03-02 has:

```text
03-01: sale 1 = 100
03-02: sale 2 =  50
       sale 3 =  70
-------------------
Total through end of 03-02 group = 220
```

Under `RANGE ... CURRENT ROW`, the frames for both sale 2 and sale 3 end at the **end of the 03-02 group**. Thus both receive 220.

Similarly, South has two transactions on 03-01: `40 + 60 = 100`, so **both sale 7 and sale 8** receive 100.

The DBMS is not double-counting; that is the **peer-group frame semantics**.

### Why sale 4 did not change the sum

Sale 4 has `amount = NULL`. `SUM` ignores `NULL` values, so North's total remains 220. It is still a **row in the frame**, just without adding any new monetary amount.

With `COUNT(*)`, sale 4 is still counted. With `COUNT(amount)`, sale 4 does not add to the count of known values.

## 6. For row-by-row running totals: use ROWS and a tiebreaker

When the goal is a sum increasing after **each individual transaction**, choose a deterministic order with a tiebreaker and write `ROWS` explicitly:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS sum_by_row
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Result:

| `sale_id` | `region` | `amount` | `sum_by_row` |
| ---: | --- | ---: | ---: |
| 1 | North | 100 | 100 |
| 2 | North | 50 | 150 |
| 3 | North | 70 | 220 |
| 4 | North | `NULL` | 220 |
| 5 | North | 20 | 240 |
| 6 | North | 0 | 240 |
| 7 | South | 40 | 40 |
| 8 | South | 60 | 100 |
| 9 | South | 90 | 190 |
| 10 | South | `NULL` | 190 |

A `ROWS` frame counts **row positions** in window order, without expanding to include peers at the same sort key.

### What if you write ROWS with only ORDER BY sold_on?

Example:

```sql
SUM(amount) OVER (
    PARTITION BY region
    ORDER BY sold_on
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

The frame stops at one specific row in processing order. However, sale 2 and sale 3 share `sold_on`, so the **order between them is unspecified**. Depending on the plan, 50 may be added before 70 or vice versa, causing intermediate totals to vary.

Therefore, whenever you need deterministic **transaction-by-transaction** running totals, add a tiebreaker like `sale_id` to `ORDER BY` **inside the window**, not just in the outer query's `ORDER BY`.

### Comparing both results in the same SQL query

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on
    ) AS sum_by_day_group,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS sum_by_transaction
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

For sale 2, `sum_by_day_group = 220` while `sum_by_transaction = 150`. Both expressions answer **two different questions**:

- Total through **the end of the transaction's date**.
- Total through **that specific transaction** in a deterministic order.

## 7. Syntax and meaning of frame bounds

A full declaration has the form:

```sql
ROWS | RANGE | GROUPS
BETWEEN frame_start AND frame_end
```

Common milestones:

| Bound | Intuitive meaning |
| --- | --- |
| `UNBOUNDED PRECEDING` | From the start of the partition |
| `n PRECEDING` | Back n rows, n peer groups, or a value interval, depending on mode |
| `CURRENT ROW` | Anchor at the current row; may encompass the whole peer group |
| `n FOLLOWING` | Forward n rows, n peer groups, or a value interval |
| `UNBOUNDED FOLLOWING` | To the end of the partition |

Common forms:

```sql
-- Accumulate from partition start to current
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW

-- Previous row + current row + next row
ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING

-- Entire partition, with ORDER BY for LAST_VALUE
ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING

-- From current row to end of partition
ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING

-- Two preceding peer groups plus current peer group
GROUPS BETWEEN 2 PRECEDING AND CURRENT ROW
```

Shorthand form:

```sql
ROWS UNBOUNDED PRECEDING
```

typically corresponds to:

```sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

In PostgreSQL, the start and end bounds must form a valid ordering. You cannot arbitrarily put `UNBOUNDED FOLLOWING` as the start bound or `UNBOUNDED PRECEDING` as the end bound. Exact constraints depend on the frame mode and offset syntax.

### UNBOUNDED does not mean the entire table

`UNBOUNDED PRECEDING` and `UNBOUNDED FOLLOWING` are bounded by the **current partition**; they never cross `PARTITION BY region` to pull rows from another region.

For example, a full frame inside North only covers North's 6 rows, never South's 4 rows.

## 8. Three frame modes: ROWS, RANGE, and GROUPS

The three frame modes differ in how they interpret **units** when shifting bounds:

| Mode | Unit for shifting bounds | Role of peers |
| --- | --- | --- |
| **`ROWS`** | Individual row position | `CURRENT ROW` is strictly the current row; if order has ties, preceding/following row choice is unstable |
| **`RANGE`** | `ORDER BY` expression value or peer range | `CURRENT ROW` extends to start/end of **peer group** per bound; offsets measure value distance |
| **`GROUPS`** | Ordered peer group count | `1 PRECEDING` is the **preceding tie group**, not one row back |

Example on North:

```text
Date group G1: 03-01 = [sale 1]
Date group G2: 03-02 = [sale 2, sale 3]
Date group G3: 03-04 = [sale 4]
Date group G4: 03-05 = [sale 5, sale 6]

At sale 3:
  ROWS 1 PRECEDING .. CURRENT ROW: sale 2, sale 3
  GROUPS 1 PRECEDING .. CURRENT ROW: G1 + G2
  RANGE 2 days PRECEDING .. CURRENT ROW: dates 03-01 and 03-02
```

At sale 4 (03-04), the difference becomes sharper:

```text
  ROWS 1 PRECEDING .. CURRENT ROW: sale 3, sale 4
  GROUPS 1 PRECEDING .. CURRENT ROW: G2 + G3
  RANGE 2 days PRECEDING .. CURRENT ROW: dates 03-02 through 03-04
```

The latter two produce the same number **on this specific dataset**, yet their semantics differ: `GROUPS` counts populated date groups, while `RANGE` measures actual calendar span along the time axis.

## 9. ROWS: sliding frame by row count

Example summing the **previous row and current row** within each region:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS previous_and_current
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

For North:

| sale_id | amount | Frame includes | previous_and_current |
| ---: | ---: | --- | ---: |
| 1 | 100 | 1 | 100 |
| 2 | 50 | 1, 2 | 150 |
| 3 | 70 | 2, 3 | 120 |
| 4 | `NULL` | 3, 4 | 70 |
| 5 | 20 | 4, 5 | 20 |
| 6 | 0 | 5, 6 | 20 |

For sale 4, the frame contains sale 3 = 70 and sale 4 = `NULL`; `SUM` skips `NULL` and returns 70.

### ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING

```sql
SELECT sale_id, amount,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
           ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING
       ) AS three_row_sum
FROM window_frames_lab
WHERE region = 'North'
ORDER BY sold_on, sale_id;
```

For sale 3, the frame holds sale 2 (50), sale 3 (70), and sale 4 (`NULL`), totaling **120**. For sale 1 at the start of the partition, there is no preceding row; the actual frame holds only sale 1 and sale 2, totaling **150**.

**Bounds reaching past partition edges** are clipped at the partition start or end; `ROWS` does not fabricate zero-valued placeholder rows for missing positions.

## 10. RANGE: frame by ORDER BY value interval

`RANGE` does not necessarily count rows. When the sort expression is a temporal type, offsets can express time intervals.

Example summing amounts within **two days back including the current date**:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on::TIMESTAMP
        RANGE BETWEEN INTERVAL '2 days' PRECEDING
                  AND CURRENT ROW
    ) AS sum_last_two_days_back
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

In PostgreSQL, we cast `sold_on` from `DATE` to `TIMESTAMP` so the `INTERVAL '2 days'` offset works explicitly.

The frame at date `d` includes rows whose sort timestamp falls in **`[d - 2 days, d]`**, including all same-date peers.

North example:

| Date | Populated dates in frame | Total |
| --- | --- | ---: |
| 03-01 | 03-01 | 100 |
| 03-02 | 03-01, 03-02 | 220 |
| 03-04 | 03-02, 03-04 | 120 |
| 03-05 | 03-04, 03-05 | 20 |

North has no record on 03-03, yet `RANGE` evaluates **actual calendar dates** rather than shifting back "two populated date groups".

### RANGE offsets differ from ROWS offsets

With duplicate dates:

- `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW` takes at most **three rows**.
- `RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW` takes **as many rows as exist** within the two-day span in that partition.

If a single date has 1,000 transactions, a `RANGE` frame covering that date includes all 1,000 transactions, not just one or two rows.

### Restrictions on RANGE with offsets

In PostgreSQL, when `RANGE` has an `n PRECEDING` or `n FOLLOWING` offset, the window's `ORDER BY` needs a single appropriate expression to define value distance. Offset type must be compatible with the sort expression type: numeric with numeric, interval with date/time.

Numeric example:

```sql
WITH measurements(measure_id, score) AS (
    VALUES
        (1, 10::NUMERIC),
        (2, 12::NUMERIC),
        (3, 12::NUMERIC),
        (4, 20::NUMERIC)
)
SELECT measure_id,
       score,
       COUNT(*) OVER (
           ORDER BY score
           RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
       ) AS nearby_score_count
FROM measurements
ORDER BY score, measure_id;
```

The four rows yield **1, 3, 3, 1**:

- At score 10, only one row has score 10.
- At score 12, `[10, 12]` captures one row at 10 and two rows at 12.
- At score 20, `[18, 20]` captures only the row at 20.

Never rewrite this as `ROWS BETWEEN 2 PRECEDING ...` expecting the same output: they measure two different units.

## 11. GROUPS: sliding frame by peer group

`GROUPS` counts **consecutive peer groups** in the window order. With `ORDER BY sold_on`, each populated date forms one peer group per region.

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS previous_day_group_and_current
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

For North:

| Date | Peer groups in frame | Total |
| --- | --- | ---: |
| 03-01 | G1 (03-01) | 100 |
| 03-02 | G1 + G2 | 220 |
| 03-04 | G2 + G3 | 120 |
| 03-05 | G3 + G4 | 20 |

Both rows on the same date receive the same result.

### GROUPS is not "one calendar day ago"

Between 03-02 and 03-04, there is a gap on 03-03:

- `GROUPS 1 PRECEDING` at 03-04 picks the populated group at 03-02.
- If you want strictly **24 hours prior**, use temporal `RANGE`, not `GROUPS`.

### Multiple ORDER BY expressions

`GROUPS` defines peer groups using the **entire** `ORDER BY`. Writing `ORDER BY sold_on, sale_id` on our sample table makes every `sale_id` unique, shrinking peer groups to **single-row groups**. On this data, `GROUPS 1 PRECEDING` looks similar to `ROWS 1 PRECEDING`, yet they remain two frame types with different underlying units.

## 12. CURRENT ROW does not have a single meaning

Consider the frame:

```sql
BETWEEN CURRENT ROW AND CURRENT ROW
```

Its meaning changes with the frame mode:

| Syntax | Rows inside frame |
| --- | --- |
| `ROWS BETWEEN CURRENT ROW AND CURRENT ROW` | Only the **current physical row** |
| `RANGE BETWEEN CURRENT ROW AND CURRENT ROW` | The entire **peer group of the current row** |
| `GROUPS BETWEEN CURRENT ROW AND CURRENT ROW` | The entire **peer group of the current row** |

Example:

```sql
SELECT
    sale_id, region, sold_on, amount,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on
        ROWS BETWEEN CURRENT ROW AND CURRENT ROW
    ) AS one_row,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on
        RANGE BETWEEN CURRENT ROW AND CURRENT ROW
    ) AS peer_row_count
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

At sale 2 and sale 3:

- `one_row = 1`.
- `peer_row_count = 2`.

At sale 1:

- `one_row = 1`.
- `peer_row_count = 1`.

This is the clearest demonstration that a **`RANGE` frame expands across peers even when written with `CURRENT ROW`**.

## 13. FIRST_VALUE, LAST_VALUE, and the default frame trap

`FIRST_VALUE`, `LAST_VALUE`, and `NTH_VALUE` are especially sensitive to frame bounds.

### LAST_VALUE: "end of frame", not automatically "end of partition"

Example:

```sql
SELECT
    sale_id, region, sold_on,
    LAST_VALUE(sale_id) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
    ) AS last_id_default
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Here `ORDER BY sold_on, sale_id` establishes a unique ordering. The default frame ends at the current row because no other peers exist. Consequently, `last_id_default` equals **each row's own `sale_id`**.

To get "the ID of the very last row in the region", extend the frame to the partition end:

```sql
SELECT
    sale_id, region, sold_on,
    LAST_VALUE(sale_id) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS final_id_in_region
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Result:

- Every North row has `final_id_in_region = 6`.
- Every South row has `final_id_in_region = 10`.

**The `sale_id` tiebreaker is essential.** With only `ORDER BY sold_on`, two transactions on the final date would tie, making which peer's value gets picked unstable.

### Why not use LAST_VALUE(amount) for the simple example?

South's final row has `amount = NULL`. If asked for "the value of the last row", the true data answer is **`NULL`**, not 90. PostgreSQL's `LAST_VALUE` does not automatically skip `NULL`s to find the last known amount. Finding "the latest non-NULL value" requires business-specific expressions/queries, not just changing the frame.

### FIRST_VALUE also uses the frame

`FIRST_VALUE` returns the value on the **first row of the frame**. With the default frame starting at `UNBOUNDED PRECEDING` and a complete ordering, that is normally the first row of the partition.

```sql
SELECT sale_id, region,
       FIRST_VALUE(sale_id) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
       ) AS first_id_in_default_frame
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Every North row returns 1; every South row returns 7.

However, if the frame starts at `CURRENT ROW`:

```sql
FIRST_VALUE(sale_id) OVER (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
)
```

the first row of the frame is the current row itself, so `FIRST_VALUE` returns that row's `sale_id`. The function's name never bypasses the frame specification.

### NTH_VALUE: returns NULL when the frame does not yet have N rows

`NTH_VALUE(expression, n)` returns the value of the `n`th row in the **current frame** counting from the start, with `n` starting at 1 in PostgreSQL.

```sql
SELECT
    sale_id, region,
    NTH_VALUE(sale_id, 2) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
    ) AS second_id_default,
    NTH_VALUE(sale_id, 2) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS second_id_full_partition
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

On North's first row, the default frame has only one row, so `second_id_default = NULL`; from the second row onward it is 2. In the full-partition column, every North row returns 2 and every South row returns 8.

**Lesson:** a `NULL` from `NTH_VALUE` may mean the **frame does not yet contain position n**, not necessarily that the underlying column at position n is `NULL`.

## 14. Which functions depend on the frame vs mainly partition and ordering?

Not every function using `OVER` uses frames like `SUM` or `LAST_VALUE`.

| Function group | Relationship with frame in PostgreSQL | Notes |
| --- | --- | --- |
| `SUM`, `AVG`, `COUNT`, `MIN`, `MAX` with `OVER` | Evaluates over the **current frame** | Frame dictates which values are aggregated |
| `FIRST_VALUE`, `LAST_VALUE`, `NTH_VALUE` | Sensitive to **frame bounds** | Defaults can surprise authors |
| `ROW_NUMBER` | Numbers rows by window order | Not bounded by frames; without a tiebreaker, peer order is non-deterministic |
| `RANK`, `DENSE_RANK` | Ranks by peer groups | Changing frame from `ROWS` to `RANGE` does not alter results |
| `PERCENT_RANK`, `CUME_DIST` | Based on rank/size of peers and partition | Peers directly affect results, though not via frame summation |
| `LAG`, `LEAD` | Reads values before/after in ordered partition | Not constrained by aggregation frames |
| `NTILE` | Splits partition into ordered buckets | Not a frame aggregation |

Example:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    ROW_NUMBER() OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
    ) AS row_no,
    RANK() OVER (
        PARTITION BY region
        ORDER BY sold_on
    ) AS rank_by_day,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY sold_on
    ) AS dense_rank_by_day
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

In North:

| sale_id | sold_on | row_no | rank_by_day | dense_rank_by_day |
| ---: | --- | ---: | ---: | ---: |
| 1 | 03-01 | 1 | 1 | 1 |
| 2 | 03-02 | 2 | 2 | 2 |
| 3 | 03-02 | 3 | 2 | 2 |
| 4 | 03-04 | 4 | 4 | 3 |
| 5 | 03-05 | 5 | 5 | 4 |
| 6 | 03-05 | 6 | 5 | 4 |

`RANK` leaves gaps after peer groups; `DENSE_RANK` does not. They depend on `ORDER BY` peers, yet differ fundamentally from `SUM` "jumping" due to a `RANGE` frame.

### LAG can look outside even the narrowest frame

```sql
SELECT sale_id, region, amount,
       LAG(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
           ROWS BETWEEN CURRENT ROW AND CURRENT ROW
       ) AS previous_amount
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Even though `ROWS BETWEEN CURRENT ROW AND CURRENT ROW` puts only the current row in the frame, `LAG` still accesses the **preceding row in the partition** by order; frames do not restrict `LAG` in PostgreSQL.

This is why you must know **whether a specific function uses the frame**, instead of forcing one mental model onto all window functions.

## 15. COUNT and NULL inside window frames

A frame can contain rows while having zero non-`NULL` amounts:

```sql
SELECT
    sale_id,
    region,
    amount,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN CURRENT ROW AND CURRENT ROW
    ) AS frame_rows,
    COUNT(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN CURRENT ROW AND CURRENT ROW
    ) AS known_amounts,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN CURRENT ROW AND CURRENT ROW
    ) AS frame_amount
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

For sale 4 (North) and sale 10 (South), each frame contains one row with `amount = NULL`:

- `frame_rows = 1`.
- `known_amounts = 0`.
- `frame_amount = NULL`.

For sale 6, `amount = 0` is a known value:

- `frame_rows = 1`.
- `known_amounts = 1`.
- `frame_amount = 0`.

Never replace `NULL` with 0 just to make every row show a number. Missing data and a numeric value of 0 are two different states.

### Empty frames

A completely empty frame produces:

- `COUNT(*) = 0`.
- `COUNT(amount) = 0`.
- `SUM(amount) = NULL`.
- `AVG(amount) = NULL`.

Example using **only the immediately preceding peer group**, excluding the current group:

```sql
SELECT sale_id, region, sold_on,
       COUNT(*) OVER (
           PARTITION BY region
           ORDER BY sold_on
           GROUPS BETWEEN 1 PRECEDING AND 1 PRECEDING
       ) AS previous_group_rows,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on
           GROUPS BETWEEN 1 PRECEDING AND 1 PRECEDING
       ) AS previous_group_amount
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

On the **first date group** of each region, there is no preceding peer group, so `previous_group_rows = 0` and `previous_group_amount = NULL`.

`NULL` from `SUM` here comes from an **empty frame**, not from a source row with `amount = NULL`.

## 16. EXCLUDE: omitting current row or peers from the frame

PostgreSQL supports the `EXCLUDE` clause in frame definitions, letting you remove certain rows after determining the initial frame bounds.

Common options:

| Option | Effect |
| --- | --- |
| `EXCLUDE NO OTHERS` | Exclude nothing; default behavior |
| `EXCLUDE CURRENT ROW` | Exclude the current row itself, **keeping other peers** if within the frame |
| `EXCLUDE GROUP` | Exclude the current row's **entire peer group**, including itself |
| `EXCLUDE TIES` | Exclude **other peers**, while **keeping the current row** |

Use `RANGE` for a daily cumulative frame and observe row counts:

```sql
SELECT
    sale_id, region, sold_on,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS normal_count,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE CURRENT ROW
    ) AS except_current,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE GROUP
    ) AS except_peer_group,
    COUNT(*) OVER (
        PARTITION BY region
        ORDER BY sold_on
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        EXCLUDE TIES
    ) AS except_other_peers
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

For **sale 2 and sale 3** (North, 03-02), the normal frame holds `1, 2, 3`:

| Frame | Row count |
| --- | ---: |
| Without `EXCLUDE` | 3 |
| `EXCLUDE CURRENT ROW` | 2 |
| `EXCLUDE GROUP` | 1 |
| `EXCLUDE TIES` | 2 |

Explanation:

- Exclude *current row*: leaves sale 1 and the other peer.
- Exclude *group*: leaves only sale 1.
- Exclude *ties*: keeps sale 1 and the current row, drops the other peer.

For sale 1 (no other peers), `EXCLUDE CURRENT ROW` and `EXCLUDE GROUP` leave an empty frame; `EXCLUDE TIES` still keeps sale 1.

### When is EXCLUDE useful?

- Comparing a transaction against **transactions prior to the current date**, excluding today: exclude the peer group or end the frame at the previous group.
- Comparing a transaction against **other transactions in the same group**, excluding itself.
- Computing reference totals or averages that leave out the entity currently under evaluation.

However, never use `EXCLUDE` without clearly specifying **which rows are excluded** and **whether other peers stay**. When data has same-date ties, these options yield substantially different outputs.

## 17. Reversing ORDER BY reverses PRECEDING/FOLLOWING

`PRECEDING` and `FOLLOWING` follow **window order**, not necessarily earlier vs later in wall-clock time.

Example:

```sql
SELECT sale_id, region, sold_on,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on DESC, sale_id DESC
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS reverse_running_total
FROM window_frames_lab
ORDER BY region, sold_on DESC, sale_id DESC;
```

For North, the order is sale 6, 5, 4, 3, 2, 1. Running total in **descending** order accumulates from newest transaction back to earliest:

```text
sale 6 (0)       → 0
sale 5 (20)      → 20
sale 4 (NULL)    → 20
sale 3 (70)      → 90
sale 2 (50)      → 140
sale 1 (100)     → 240
```

`UNBOUNDED PRECEDING` here is the **start of the descending order**, meaning the newest dates. Never assume it universally means "all dates in the past".

Likewise, `RANGE ... PRECEDING` with `ORDER BY ... DESC` must be interpreted according to the sort direction and DBMS offset rules.

## 18. PARTITION BY and GROUP BY are not interchangeable

`GROUP BY` turns multiple rows into grouped summary rows. Window functions generally **keep every row** and attach values computed over a partition/frame.

Compare:

```sql
-- One row per region
SELECT region, SUM(amount) AS total_amount
FROM window_frames_lab
GROUP BY region
ORDER BY region;
```

Output has **2 rows**: North = 240 and South = 190.

```sql
-- Still 10 sale rows, each carrying its region total
SELECT sale_id, region, amount,
       SUM(amount) OVER (PARTITION BY region) AS region_total
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Output has **10 rows**. Every North row carries `region_total = 240`, and South carries `190`.

One additional distinction: if a SQL query uses `GROUP BY`, window functions in `SELECT` evaluate over the **post-aggregation rows** of that query block. You cannot freely reference ungrouped detail columns inside a window expression after grouping. When needing windows over daily totals, aggregate in a CTE first and apply the window in the outer query.

## 19. Running totals over pre-aggregated days: a clean business pattern

If a report calls for **one row per day** and cumulative daily revenue, the clearest pattern is summing by day first, then running a window over the daily data:

```sql
WITH daily_sales AS (
    SELECT
        region,
        sold_on,
        SUM(amount) AS daily_amount
    FROM window_frames_lab
    GROUP BY region, sold_on
)
SELECT
    region,
    sold_on,
    daily_amount,
    SUM(daily_amount) OVER (
        PARTITION BY region
        ORDER BY sold_on
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_daily_amount
FROM daily_sales
ORDER BY region, sold_on;
```

For North:

| Date | daily_amount | running_daily_amount |
| --- | ---: | ---: |
| 03-01 | 100 | 100 |
| 03-02 | 120 | 220 |
| 03-04 | `NULL` | 220 |
| 03-05 | 20 | 240 |

03-04 has a transaction whose `amount` is `NULL`, so `daily_amount` is `NULL`. The running `SUM` skips it; if you need to track data completeness, include `COUNT(*)` and `COUNT(amount)` in the daily CTE.

At the `daily_sales` grain, `(region, sold_on)` is unique, so `ROWS` with `ORDER BY sold_on` gives a deterministic daily running total. This is a different design choice from returning **one row per transaction** with a peer-group `RANGE` frame.

## 20. Full frame for partition-wide metrics

When needing `FIRST_VALUE`, `LAST_VALUE`, or `NTH_VALUE` across the **entire partition**, declare explicitly:

```sql
ROWS BETWEEN UNBOUNDED PRECEDING
         AND UNBOUNDED FOLLOWING
```

Example:

```sql
SELECT
    sale_id,
    region,
    FIRST_VALUE(sale_id) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS first_sale_id,
    LAST_VALUE(sale_id) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS last_sale_id,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    ) AS region_total
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Result:

- North: `first_sale_id = 1`, `last_sale_id = 6`, `region_total = 240`.
- South: `first_sale_id = 7`, `last_sale_id = 10`, `region_total = 190`.

For partition-wide `SUM(amount)`, you can normally write more simply:

```sql
SUM(amount) OVER (PARTITION BY region)
```

since summation needs no ordering. `LAST_VALUE`, however, needs a **meaningful ordering** to define "last", so never drop `ORDER BY` from it.

### When wanting the sum of remaining rows ahead

```sql
SELECT sale_id, region, amount,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
           ROWS BETWEEN CURRENT ROW AND UNBOUNDED FOLLOWING
       ) AS remaining_total
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

For North:

| sale_id | remaining_total |
| ---: | ---: |
| 1 | 240 |
| 2 | 140 |
| 3 | 90 |
| 4 | 20 |
| 5 | 20 |
| 6 | 0 |

At sale 4, the sum from sale 4 through 6 is `NULL + 20 + 0 = 20` since `SUM` ignores `NULL`. If a frame holds only `NULL` amounts, `SUM` returns `NULL`, not 0.

## 21. WINDOW: naming a window specification

When multiple expressions share the same `PARTITION BY`, `ORDER BY`, and frame, PostgreSQL supports the `WINDOW` clause to name the configuration:

```sql
SELECT
    sale_id,
    region,
    sold_on,
    amount,
    SUM(amount) OVER w AS running_sum,
    COUNT(*) OVER w AS running_rows,
    COUNT(amount) OVER w AS running_known_amounts
FROM window_frames_lab
WINDOW w AS (
    PARTITION BY region
    ORDER BY sold_on, sale_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
ORDER BY region, sold_on, sale_id;
```

All three functions use the exact same frame `w`:

- `SUM(amount)` sums known amounts.
- `COUNT(*)` counts all transactions in the frame.
- `COUNT(amount)` counts only transactions with non-`NULL` amounts.

Naming windows prevents accidentally using different frames in the same report due to missing a `ROWS BETWEEN ...` line while copy-pasting.

### Two windows for two goals

```sql
SELECT
    sale_id,
    region,
    sold_on,
    SUM(amount) OVER w_running AS running_total,
    SUM(amount) OVER w_full AS full_region_total
FROM window_frames_lab
WINDOW
    w_running AS (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ),
    w_full AS (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    )
ORDER BY region, sold_on, sale_id;
```

Both window names clearly describe **running total** and **full region total**. Never merge them into one `w` merely because they share `PARTITION BY`.

## 22. Filtering on window results requires the right query level

In PostgreSQL, you cannot place a window function directly inside a same-level `WHERE` clause like a normal predicate:

```sql
-- Invalid example in PostgreSQL:
SELECT sale_id,
       ROW_NUMBER() OVER (
           PARTITION BY region ORDER BY sold_on, sale_id
       ) AS row_no
FROM window_frames_lab
WHERE ROW_NUMBER() OVER (
    PARTITION BY region ORDER BY sold_on, sale_id
) <= 2;
```

Compute the window function in a CTE first, then filter in the outer query:

```sql
WITH ranked_sales AS (
    SELECT sale_id, region, sold_on, amount,
           ROW_NUMBER() OVER (
               PARTITION BY region
               ORDER BY sold_on, sale_id
           ) AS row_no
    FROM window_frames_lab
)
SELECT sale_id, region, sold_on, amount, row_no
FROM ranked_sales
WHERE row_no <= 2
ORDER BY region, row_no;
```

This applies equally when filtering by a window `SUM` or by the difference between a running total and a partition total.

Importantly: filtering rows **before** running the window alters the rows remaining in each partition, potentially changing frames, peers, and computed numbers. Filtering **after** the window in an outer query preserves the semantics of "compute over the initial source set, then select rows".

## 23. NULLs and data types in window ORDER BY

In our practice table, `sold_on` is `NOT NULL` so peer groups are easy to observe. In real data, sort expressions can contain `NULL`, strings, or duplicate values.

### NULLs in sort keys

PostgreSQL allows specifying `NULL` placement:

```sql
ORDER BY some_date ASC NULLS LAST
```

or:

```sql
ORDER BY some_date DESC NULLS FIRST
```

In PostgreSQL, `NULL`s default to last under `ASC` and first under `DESC` if unspecified. Rows with `NULL` sort keys can be peers if all other `ORDER BY` keys also match under sort rules.

If missing dates must not enter a chronological running total, **define an explicit policy**: filter them out, separate an "undetermined date" group, or use a deliberate sort expression. Never assume every DBMS uses PostgreSQL's default `NULL` ordering.

### Strings and collation

When `ORDER BY` sorts strings, **collation** rules affect ordering and which values count as tied. For reports requiring deterministic output, understand the active collation and add tiebreakers as needed.

### Columns with equal values have no guaranteed internal order

If `ORDER BY sold_on` has two rows on the same date, SQL does not guarantee sale 2 precedes sale 3. Even if `ORDER BY region, sold_on, sale_id` at the end displays rows sorted by ID, it **does not retroactively set the internal order inside the window function**.

This is a frequent cause of `ROWS` running totals differing across environments or after an index/plan change.

## 24. Window frame performance and design choices

Window functions may need to sort rows by `PARTITION BY` and `ORDER BY`. Some frames also maintain running state or access rows surrounding the current row.

Key factors:

- Partition size: a region with millions of transactions behaves differently from one with 10 rows.
- Peer row count: if one date has huge transaction volume, default `RANGE` processes large frames.
- Frames ending at `UNBOUNDED FOLLOWING`: may require buffering ahead to see trailing rows.
- Sliding `ROWS` frames vs temporal `RANGE` frames vs peer `GROUPS` frames.
- Multiple window expressions with different orderings can multiply sort work.
- `ORDER BY` expressions, filter predicates, and indexes affect plans, yet no single index optimizes all queries.

In PostgreSQL, you can start with:

```sql
EXPLAIN
SELECT
    sale_id,
    SUM(amount) OVER (
        PARTITION BY region
        ORDER BY sold_on, sale_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_total
FROM window_frames_lab;
```

`EXPLAIN` shows the estimated plan. On tiny temporary tables, a sequential scan plus sort is completely reasonable. `EXPLAIN ANALYZE` executes the statement to gather actual runtime stats; use it only when safe and appropriate.

**Never switch `RANGE` to `ROWS` just because you guess it will run faster.** The two frames have different semantics whenever peers exist. Pick the right result first, then profile and optimize.

## 25. Differences across SQL DBMSs

The window function concept is universal, yet **not every DBMS supports the same frame modes, defaults, or peer handling**.

| Topic | PostgreSQL | Migration notes |
| --- | --- | --- |
| `PARTITION BY`, `ORDER BY` inside `OVER` | Yes | Broadly supported in modern DBMSs |
| `ROWS` frame | Yes | Exact syntax and per-function scope can differ |
| `RANGE` frame | Yes, including numeric/temporal offsets | SQL Server has major restrictions on finite `RANGE` offsets; many engines lack full PostgreSQL offset support |
| `GROUPS` frame | Yes in modern PostgreSQL | Not supported by all DBMSs |
| `EXCLUDE CURRENT ROW/GROUP/TIES` | Yes | Support varies; do not assume available everywhere |
| Default frame with `ORDER BY` | Typically `RANGE UNBOUNDED PRECEDING ... CURRENT ROW` | Verify rules by **function type and DBMS** |
| `LAST_VALUE` | Frame-dependent; usually needs full partition | The "always partition end" misconception occurs across engines |
| `NULLS FIRST/LAST` | Explicit syntax | Default `NULL` ordering varies across DBMSs |
| Named `WINDOW` clause | Yes | Support and window inheritance vary |
| `QUALIFY` for window filtering | Not standard PostgreSQL syntax | Supported in some engines; PostgreSQL uses outer CTE/subquery |

Specific notes:

- **PostgreSQL:** supports `ROWS`, `RANGE`, `GROUPS`, and `EXCLUDE` options. With `ORDER BY` and no explicit frame, boundary peers enter the default frame.
- **SQL Server:** supports `ROWS` and `RANGE`, yet you cannot assume PostgreSQL-style `RANGE n PRECEDING` offsets or `GROUPS` will run. `LAST_VALUE` still requires careful frame specification.
- **MySQL 8+:** supports window functions and several frame clauses, though exact restrictions on frame types, offsets, and functions differ from PostgreSQL. Verify your running version.
- **Modern SQLite:** supports `ROWS`, `RANGE`, `GROUPS`, and `EXCLUDE` per version docs; data types and sort expressions differ from PostgreSQL.
- **Oracle Database:** offers rich analytic/window frame features, yet syntax and limits with composite sort keys, time ranges, or specific types must be verified per release.

**Safe portability rule:** declare the frame type and bounds explicitly whenever a report depends on them, and test against the target DBMS rather than assuming identical function names behave identically.

## 26. Common errors

| Symptom | Likely cause | Resolution |
| --- | --- | --- |
| Running total jumps at once on two same-date transactions | Default `RANGE` includes all peers | Use `ROWS` + tiebreaker for per-transaction; keep `RANGE` for end-of-day totals |
| `LAST_VALUE` returns the current row's `sale_id` | Default frame stops at current row/last peer | Use a frame ending at `UNBOUNDED FOLLOWING` with explicit order |
| `FIRST_VALUE` changes when frame starts at `CURRENT ROW` | Function reads start of **frame**, not necessarily partition start | Choose bounds matching the goal |
| `NTH_VALUE` returns `NULL` on early rows | Frame does not yet have n rows | Expand frame or confirm "nth observed so far" is intended |
| `ROWS 1 PRECEDING` fluctuates on same-date rows | `ORDER BY` leaves peer order unspecified | Add a unique tiebreaker to the window's `ORDER BY` |
| `RANGE INTERVAL` fails on multi-column `ORDER BY` | `RANGE` offset syntax and type restrictions | Use one temporal sort key; check DBMS docs |
| `GROUPS 1 PRECEDING` picks dates many days apart | Counts **populated peer groups**, not calendar days | Use temporal `RANGE` when calendar span is needed |
| `CURRENT ROW` in `RANGE` returns multiple rows | Expands to the entire peer group | Use `ROWS` if strictly one row is needed |
| Using default frame expecting whole-partition sum | `ORDER BY` stops frame at current peer | Omit `ORDER BY` if unneeded, or declare full-partition frame |
| `COUNT(*)` and `SUM(amount)` differ on `NULL` rows | `COUNT(*)` counts rows; `SUM` ignores `NULL` | Include `COUNT(amount)` to track completeness |
| `EXCLUDE TIES` behaves differently from `EXCLUDE GROUP` | `TIES` keeps current row; `GROUP` drops it too | Pick based on comparison rule |
| Adding `sale_id` to `ORDER BY` alters `RANK` | Breaks peer groups | Separate date-ranking window from transaction-running window |
| Outer `ORDER BY` fails to fix `ROWS` order | Display order differs from window order | Put the tiebreaker inside `OVER` |
| Transaction sums double-counted after joining another table | One-to-many `JOIN` multiplied rows before window | Check cardinality and grain prior to windowing |
| Frame SQL runs on PostgreSQL but fails on SQL Server | `RANGE`/`GROUPS`/`EXCLUDE` support differs | Use syntax supported by the target DBMS |
| Cannot filter by window inside same-level `WHERE` | Windows disallowed directly in PostgreSQL `WHERE` | Compute window in CTE/subquery, filter outside |

## 27. Practice exercises

The exercises below use the `window_frames_lab` temporary table from Section 2. **Identify which rows belong to each frame** before computing function outputs. When per-row ordering is needed, use `ORDER BY sold_on, sale_id`.

### Exercise 1. Whole-partition sum

Write a query returning `sale_id`, `region`, `amount`, and `region_total` using `SUM(amount) OVER (PARTITION BY region)`. Predict totals for North and South.

### Exercise 2. Default frame and peers

Run:

```sql
SELECT sale_id, region, sold_on,
       SUM(amount) OVER (
           PARTITION BY region ORDER BY sold_on
       ) AS total_default
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Why do sale 2 and sale 3 both get 220? What totals do sale 7 and sale 8 get?

### Exercise 3. Transaction-by-transaction running total

Use `ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW` with `ORDER BY sold_on, sale_id`. Compute running totals at North's sale 2, sale 3, and sale 5.

### Exercise 4. CURRENT ROW bounds

Use `COUNT(*)` to compare:

- `ROWS BETWEEN CURRENT ROW AND CURRENT ROW`.
- `RANGE BETWEEN CURRENT ROW AND CURRENT ROW`.

At sale 2, what do both expressions return? Why?

### Exercise 5. Two-row frame

Compute `SUM(amount)` with `ROWS BETWEEN 1 PRECEDING AND CURRENT ROW`. At North's sales 3, 4, 5, and 6, what are the respective results?

### Exercise 6. Two-day interval frame

Use:

```sql
ORDER BY sold_on::TIMESTAMP
RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
```

On North's 03-04, which dates are included and what is the sum? Why is 03-01 excluded?

### Exercise 7. GROUPS vs RANGE

Write `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW` by `sold_on`. On North's 03-04 and 03-05, which peer groups are in the frame? What is `SUM(amount)`?

### Exercise 8. LAST_VALUE

Write two `LAST_VALUE(sale_id)` expressions with the same `ORDER BY sold_on, sale_id`:

1. Without a frame.
2. With `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`.

At sale 2, how do the two results differ? On every South row, what does the second expression return?

### Exercise 9. NTH_VALUE

Find the second `sale_id` in each region using `NTH_VALUE(sale_id, 2)`:

1. With the default frame.
2. With the full-partition frame.

Why does each region's first row return `NULL` in the first case?

### Exercise 10. RANK and peer rows

Compute `ROW_NUMBER` by `sold_on, sale_id`; `RANK` and `DENSE_RANK` by `sold_on`. Predict all three values at North's sale 3 and sale 4.

### Exercise 11. EXCLUDE

With frame `RANGE UNBOUNDED PRECEDING ... CURRENT ROW` and `COUNT(*)`, predict at sale 2:

- No exclusion.
- `EXCLUDE CURRENT ROW`.
- `EXCLUDE GROUP`.
- `EXCLUDE TIES`.

Explain the difference between `GROUP` and `TIES`.

### Exercise 12. Empty frame and NULL

Use `GROUPS BETWEEN 1 PRECEDING AND 1 PRECEDING`. On North's first date, what do `COUNT(*)` and `SUM(amount)` return?

### Exercise 13. One row per day report

Create a `daily_sales` CTE aggregating `SUM(amount)` by `region, sold_on`. Then compute daily running totals with `ROWS`. For North, what is 03-02's daily amount and cumulative total through that date?

### Exercise 14. Window and filtering

Fetch the **two earliest transactions per region** by `sold_on, sale_id`. Use `ROW_NUMBER` in a CTE and filter `row_no <= 2` in the outer query. Why can't `ROW_NUMBER()` go directly in a same-level `WHERE` clause in PostgreSQL?

## 28. Solution hints

### Exercise 1

```sql
SELECT sale_id, region, amount,
       SUM(amount) OVER (
           PARTITION BY region
       ) AS region_total
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

North = **240**, South = **190**. With no `ORDER BY` inside the window, the sum spans the entire partition.

### Exercise 2

Sale 2 and 3 are peers under `ORDER BY sold_on`, both falling inside the default frame from region start through **end of the 03-02 group**. North's sum through that date is `100+50+70=220`. South's sale 7 and 8 both return **100**.

### Exercise 3

```sql
SELECT sale_id, region, amount,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS running_amount
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

North: sale 2 = **150**, sale 3 = **220**, sale 5 = **240**.

### Exercise 4

```sql
SELECT sale_id,
       COUNT(*) OVER (
           PARTITION BY region ORDER BY sold_on
           ROWS BETWEEN CURRENT ROW AND CURRENT ROW
       ) AS rows_current,
       COUNT(*) OVER (
           PARTITION BY region ORDER BY sold_on
           RANGE BETWEEN CURRENT ROW AND CURRENT ROW
       ) AS range_current
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

At sale 2: `rows_current = 1`, `range_current = 2` because sale 2 and 3 share the same date peer group.

### Exercise 5

```sql
SELECT sale_id, region, amount,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
           ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
       ) AS two_row_sum
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

North: sale 3 = **120**, sale 4 = **70**, sale 5 = **20**, sale 6 = **20**.

### Exercise 6

```sql
SELECT sale_id, region, sold_on,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on::TIMESTAMP
           RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW
       ) AS amount_in_range
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

On 03-04, the frame is **`[03-02, 03-04]`**: two transactions on 03-02 and one `NULL` transaction on 03-04; sum is **120**. 03-01 falls outside the two-day window and is excluded.

### Exercise 7

```sql
SELECT sale_id, region, sold_on,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on
           GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
       ) AS sum_two_peer_groups
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

On 03-04, the frame covers groups 03-02 and 03-04, totaling **120**. On 03-05, the frame covers groups 03-04 and 03-05, totaling **20**.

### Exercise 8

```sql
SELECT sale_id, region,
       LAST_VALUE(sale_id) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
       ) AS last_default,
       LAST_VALUE(sale_id) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
           ROWS BETWEEN UNBOUNDED PRECEDING
                    AND UNBOUNDED FOLLOWING
       ) AS last_full
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Sale 2 returns `last_default = 2` and `last_full = 6`. Every South row has `last_full = 10`.

### Exercise 9

```sql
SELECT sale_id, region,
       NTH_VALUE(sale_id, 2) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
       ) AS second_default,
       NTH_VALUE(sale_id, 2) OVER (
           PARTITION BY region
           ORDER BY sold_on, sale_id
           ROWS BETWEEN UNBOUNDED PRECEDING
                    AND UNBOUNDED FOLLOWING
       ) AS second_full
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

On the first row of each partition, the default frame contains only one row, so no second position exists; `second_default = NULL`. `second_full` is always **2** for North and **8** for South.

### Exercise 10

```sql
SELECT sale_id, region, sold_on,
       ROW_NUMBER() OVER (
           PARTITION BY region ORDER BY sold_on, sale_id
       ) AS row_no,
       RANK() OVER (
           PARTITION BY region ORDER BY sold_on
       ) AS rank_no,
       DENSE_RANK() OVER (
           PARTITION BY region ORDER BY sold_on
       ) AS dense_rank_no
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

Sale 3: `row_no = 3`, `rank_no = 2`, `dense_rank_no = 2`. Sale 4: `row_no = 4`, `rank_no = 4`, `dense_rank_no = 3`.

### Exercise 11

At sale 2, the initial frame contains sales 1, 2, 3:

- Normal: **3**.
- `EXCLUDE CURRENT ROW`: **2**.
- `EXCLUDE GROUP`: **1**.
- `EXCLUDE TIES`: **2**.

`GROUP` excludes both sale 2 and sale 3; `TIES` excludes only the other peer while keeping sale 2.

### Exercise 12

```sql
SELECT sale_id, region, sold_on,
       COUNT(*) OVER (
           PARTITION BY region
           ORDER BY sold_on
           GROUPS BETWEEN 1 PRECEDING AND 1 PRECEDING
       ) AS rows_previous_group,
       SUM(amount) OVER (
           PARTITION BY region
           ORDER BY sold_on
           GROUPS BETWEEN 1 PRECEDING AND 1 PRECEDING
       ) AS amount_previous_group
FROM window_frames_lab
ORDER BY region, sold_on, sale_id;
```

On North's first date group, no preceding group exists: `rows_previous_group = 0`, `amount_previous_group = NULL`.

### Exercise 13

```sql
WITH daily_sales AS (
    SELECT region,
           sold_on,
           SUM(amount) AS daily_amount
    FROM window_frames_lab
    GROUP BY region, sold_on
)
SELECT region, sold_on, daily_amount,
       SUM(daily_amount) OVER (
           PARTITION BY region
           ORDER BY sold_on
           ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
       ) AS running_daily_amount
FROM daily_sales
ORDER BY region, sold_on;
```

North's 03-02 has `daily_amount = 120`, and the cumulative total through that day is **220**.

### Exercise 14

```sql
WITH ranked_sales AS (
    SELECT sale_id, region, sold_on, amount,
           ROW_NUMBER() OVER (
               PARTITION BY region
               ORDER BY sold_on, sale_id
           ) AS row_no
    FROM window_frames_lab
)
SELECT sale_id, region, sold_on, amount
FROM ranked_sales
WHERE row_no <= 2
ORDER BY region, row_no;
```

The result contains sales **1, 2** for North and sales **7, 8** for South. PostgreSQL disallows window functions directly inside same-level `WHERE`; compute them in an inner level and filter outside.

## 29. Summary: choosing frames from the business question

When writing a window function, do not only ask "which function should I use?". Also determine:

1. **What should we partition by?** E.g., per region, customer, account, or category.
2. **Which ordering matters?** Date, timestamp, transaction sequence, or score?
3. **Can rows tie?** Same date, same score, and same price tier are common cases.
4. **Do we want row-by-row accumulation or full peer-group accumulation?** Pick `ROWS` vs `RANGE`/`GROUPS` accordingly.
5. **What does the offset measure?** Row count, peer group count, or value/time interval.
6. **Does the chosen function use a frame?** `SUM`, `LAST_VALUE`, and `NTH_VALUE` differ from `LAG` and `RANK`.
7. **Do we want the end of the whole partition or the end of the current frame?** For `LAST_VALUE`, write `UNBOUNDED FOLLOWING` explicitly when needed.
8. **Must results be reproducible across runs?** For `ROWS` frames and positional functions, add a tiebreaker to the window's `ORDER BY`.
9. **Are there `NULL` values or empty frames?** `COUNT(*)`, `COUNT(column)`, and `SUM` behave differently.
10. **Which frames does the target DBMS support?** Never assume all `RANGE`, `GROUPS`, or `EXCLUDE` syntax is portable.

**The single rule to remember most:** in PostgreSQL, when `ORDER BY` is present without an explicit frame, the default frame for frame-aware functions runs **from the start of the partition through the end of the current row's peer group**. That is why running totals can "jump" across same-date rows, and `LAST_VALUE` can return the **frame end** instead of the partition end. Writing `ROWS`, `RANGE`, or `GROUPS` explicitly with proper bounds turns that behavior into an intentional, explainable, and reliable decision.

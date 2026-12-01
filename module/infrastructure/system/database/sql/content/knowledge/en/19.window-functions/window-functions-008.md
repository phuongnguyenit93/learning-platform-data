# ROWS, RANGE, and GROUPS by DBMS Support

In SQL, **window functions** let you compute values over rows related to the current row without collapsing them into a single row the way `GROUP BY` does. For instance, a transaction list can keep every transaction intact while displaying a **running total**, **moving average**, **sum of transactions near the current timestamp**, or **sum of tied-rank groups**.

To specify **which rows enter the window aggregation at each current row**, SQL provides the **window frame** concept. Three frame modes must be distinguished:

- **`ROWS`**: shifts boundaries by **row count in the window's ordering**.
- **`RANGE`**: shifts boundaries by **sort expression values**, or defines boundaries around **rows sharing identical sort values** (*peers*).
- **`GROUPS`**: shifts boundaries by **peer group count**, rather than individual rows or arithmetic distances between values.

These three modes can produce identical results when the sort column has no duplicates and consecutive values are evenly spaced, yet diverge dramatically when **multiple rows share sort keys** or **keys have gaps**. Not only do their semantics differ: **support for `ROWS`, `RANGE`, `GROUPS`, offsets, and `EXCLUDE`** also varies across PostgreSQL, SQL Server, MySQL, SQLite, Oracle, BigQuery, and other engines.

This lesson belongs to the **Window Functions** chapter of **Database SQL**. Primary examples use **PostgreSQL**, run in a single session with an isolated temporary table. Examples for other systems are explicitly labeled; never copy PostgreSQL syntax verbatim to another engine without checking its version and dialect constraints.

## 1. Distinguishing PARTITION, ORDER BY, and FRAME

A window aggregate function is typically written:

```sql
SUM(amount) OVER (
    PARTITION BY channel
    ORDER BY score
    ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
)
```

The three parts do not serve the same role:

| Component | Question answered | Example |
| --- | --- | --- |
| `PARTITION BY` | Which rows belong to the **same calculation scope**? | Events in the same `channel` |
| `ORDER BY` inside `OVER` | In **what order** are those rows arranged? | `score` ascending |
| Frame `ROWS` / `RANGE` / `GROUPS` | For **each current row**, which slice of the partition enters the frame-aware function? | Two preceding rows and the current row |

If a partition has 100 rows, **that does not mean the frame at a given row always contains all 100 rows**. A frame might contain a single row, one peer group, a few preceding groups, or the whole partition, depending on the specified bounds.

### 1.1. GROUP BY differs from window frames

```sql
SELECT channel, SUM(amount) AS channel_total
FROM events
GROUP BY channel;
```

This regular aggregate query produces **one row per channel**. By contrast:

```sql
SELECT
    event_id,
    channel,
    amount,
    SUM(amount) OVER (PARTITION BY channel) AS channel_total
FROM events;
```

keeps **one row per event** and repeats the channel total on each event. Adding a frame with `ORDER BY` makes each row's sum inspect only a **slice** of the channel.

### 1.2. Window ORDER BY differs from final result ORDER BY

```sql
SELECT
    event_id,
    score,
    SUM(amount) OVER (
        ORDER BY score, event_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_amount
FROM events
ORDER BY event_id DESC;
```

`ORDER BY score, event_id` **inside `OVER`** defines the accumulation order. `ORDER BY event_id DESC` **on the outer `SELECT`** only determines the display order of the already-computed rows. You cannot replace `ORDER BY` inside `OVER` with the final `ORDER BY` and expect the calculation to remain the same.

## 2. Creating data with duplicates and gaps

To see the differences clearly, use a PostgreSQL temporary table with two channels, **A** and **B**. Each row is an event, `score` is an integer sort key, and `amount` is the value to sum:

```sql
CREATE TEMP TABLE demo_frame_events (
    event_id INTEGER PRIMARY KEY,
    channel TEXT NOT NULL,
    score INTEGER NOT NULL,
    event_day DATE NOT NULL,
    amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO demo_frame_events
    (event_id, channel, score, event_day, amount)
VALUES
    (101, 'A', 1, DATE '2026-10-01', 10.00),
    (102, 'A', 1, DATE '2026-10-01', 20.00),
    (103, 'A', 2, DATE '2026-10-02', 30.00),
    (104, 'A', 4, DATE '2026-10-04', 40.00),
    (105, 'A', 4, DATE '2026-10-04', 50.00),
    (106, 'A', 7, DATE '2026-10-07', 60.00),
    (201, 'B', 1, DATE '2026-10-01',  5.00),
    (202, 'B', 3, DATE '2026-10-03', 15.00),
    (203, 'B', 3, DATE '2026-10-03', 25.00),
    (204, 'B', 6, DATE '2026-10-06', 35.00);
```

Inspect channel A data:

```sql
SELECT event_id, channel, score, event_day, amount
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

| Position when sorted by `(score, event_id)` | event_id | score | event_day | amount |
| ---: | ---: | ---: | --- | ---: |
| 1 | 101 | 1 | 2026-10-01 | 10.00 |
| 2 | 102 | 1 | 2026-10-01 | 20.00 |
| 3 | 103 | 2 | 2026-10-02 | 30.00 |
| 4 | 104 | 4 | 2026-10-04 | 40.00 |
| 5 | 105 | 4 | 2026-10-04 | 50.00 |
| 6 | 106 | 7 | 2026-10-07 | 60.00 |

Channel A's total `amount` is **210.00**. Distinct scores are **1, 2, 4, 7**; score 1 has **two rows**, and score 4 has **two rows**. There are no scores 3, 5, or 6 in channel A.

For channel B, scores are **1, 3, 3, 6**, with total amount **80.00**. Having two channels helps illustrate `PARTITION BY`.

## 3. Peer groups: the foundation for understanding RANGE and GROUPS

**Peers** are rows whose **entire list of `ORDER BY` expressions inside the window are equal** under the applicable comparison rules. Peers form a **peer group**.

If the window sorts solely by:

```sql
ORDER BY score
```

channel A has four groups:

```text
Group G1         Group G2       Group G3         Group G4
score = 1        score = 2      score = 4        score = 7
 101: 10           103: 30        104: 40          106: 60
 102: 20                          105: 50
 --------         --------       --------         --------
 sum: 30          sum: 30        sum: 90          sum: 60
```

There are **numeric value gaps** between groups: from score 2 to 4 is a jump of 2; from 4 to 7 is a jump of 3. Those gaps **matter for `RANGE` with offsets**, yet **do not increment the group count for `GROUPS`**.

If the window sorts by:

```sql
ORDER BY score, event_id
```

then every row in our sample data has a distinct sort key, because `event_id` is unique. The rows with score 1 are **no longer peers of each other across the full `ORDER BY`** of that window.

**When grouping ties by score, never accidentally add `event_id` to `ORDER BY` of `RANGE`/`GROUPS` and still expect peer groups to contain all same-score rows.** A tiebreaker makes `ROWS` deterministic, yet it changes the peer definition if placed in other windows.

## 4. Frame syntax and boundary semantics

Common form:

```sql
aggregate_function(...) OVER (
    PARTITION BY ...
    ORDER BY ...
    ROWS BETWEEN frame_start AND frame_end
)
```

Replace `ROWS` with `RANGE` or `GROUPS` where the DBMS supports those frame modes and bounds.

Common boundary keywords:

| Bound | General meaning |
| --- | --- |
| `UNBOUNDED PRECEDING` | From the start of the partition |
| `n PRECEDING` | Step back `n` rows / value units / groups, depending on mode |
| `CURRENT ROW` | At the current row for `ROWS`; at the current peer group for `RANGE`/`GROUPS` |
| `n FOLLOWING` | Step forward `n` rows / value units / groups, depending on mode |
| `UNBOUNDED FOLLOWING` | To the end of the partition |

Examples:

```sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

is a running total up to the **current row** in `ROWS` order.

```sql
ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
```

takes **at most three rows**: two preceding rows plus the current row.

```sql
RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
```

with an ascending numeric `ORDER BY` key, selects rows whose key lies in **current value minus 2 through current value**.

```sql
GROUPS BETWEEN 2 PRECEDING AND CURRENT ROW
```

selects the **current peer group plus up to two preceding peer groups**, regardless of whether each group contains one or many rows.

### 4.1. Not every pair of bounds is valid

A frame must have a sensible boundary order complying with DBMS grammar. For example, you cannot arbitrarily start at `UNBOUNDED FOLLOWING` and end at `CURRENT ROW`. Offset values must have valid types and ranges; engines typically require non-negative, non-NULL offsets for offset-based modes.

If you omit `AND ...` and `BETWEEN`, some dialects allow a shorthand:

```sql
ROWS UNBOUNDED PRECEDING
```

which typically corresponds to:

```sql
ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
```

In this lesson, we prefer the full `BETWEEN` syntax so bounds stay explicit.

## 5. ROWS: shifting the frame by actual row count in order

`ROWS` never asks **how many units** separate the current score from the previous score. It looks strictly at **row positions** after sorting within the partition.

PostgreSQL example:

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS sum_last_2_rows
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

Result:

| event_id | score | amount | sum_last_2_rows |
| ---: | ---: | ---: | ---: |
| 101 | 1 | 10.00 | **10.00** |
| 102 | 1 | 20.00 | **30.00** |
| 103 | 2 | 30.00 | **50.00** |
| 104 | 4 | 40.00 | **70.00** |
| 105 | 4 | 50.00 | **90.00** |
| 106 | 7 | 60.00 | **110.00** |

Trace:

- At event 101, no preceding row exists, so only 10.
- At event 102, takes event 101's 10 plus 102's 20.
- At event 103, takes **102's 20 + 103's 30 = 50**; event 101 fell outside the frame.
- At event 104, takes **103's 30 + 104's 40 = 70** even though score jumped from 2 to 4.
- At event 106, takes **105's 50 + 106's 60 = 110** even though score jumped from 4 to 7.

Key point: `ROWS BETWEEN 1 PRECEDING AND CURRENT ROW` always references the **immediately preceding row in `ORDER BY`**, not a score one unit lower.

### 5.1. Why is a tiebreaker needed when values tie?

If you write only:

```sql
ORDER BY score
ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
```

the order between events 101 and 102 (both score 1), or between 104 and 105 (both score 4), is **unspecified** by `ORDER BY`. Which row comes first can shift depending on the execution plan. For a row-based frame like `ROWS`, per-event values become non-deterministic.

Add a unique tiebreaker:

```sql
ORDER BY score, event_id
```

to guarantee deterministic order. This is an essential habit for **event-level** running totals.

### 5.2. ROWS on both sides of the current row

```sql
SELECT
    event_id,
    amount,
    AVG(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING
    ) AS avg_neighbors
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

The frame contains **at most three rows**: previous, current, and next. At the start/end of a partition, actual row count may be under three; `AVG` divides by the number of non-NULL values present rather than padding with zeros outside the partition.

### 5.3. When is ROWS appropriate?

- Average of the **last three transactions**.
- Sum of the **five immediately preceding log lines**.
- Running total over a **unique** event order.
- Metrics over a **fixed number of records**, regardless of time or score gaps between them.

If the business rule says **"within the last two days"**, `ROWS 2 PRECEDING` **does not directly express** that, because two preceding rows could be many days apart.

## 6. RANGE: shifting by ORDER BY key value

`RANGE` excels when **value distance** carries meaning: score within ±n, timestamps within a day/hour span, or cumulative totals by sort value. With finite offsets, DBMSs restrict `ORDER BY` and offset types, and many require **strictly one `ORDER BY` expression**.

PostgreSQL example:

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS sum_score_range_1
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

Here `RANGE 1 PRECEDING` with ascending score includes rows satisfying:

```text
current_score - 1 <= score <= current_score
```

Result:

| event_id | score | amount | sum_score_range_1 | Scores included |
| ---: | ---: | ---: | ---: | --- |
| 101 | 1 | 10.00 | **30.00** | Score 1: 10 + 20 |
| 102 | 1 | 20.00 | **30.00** | Score 1: 10 + 20 |
| 103 | 2 | 30.00 | **60.00** | Scores 1 and 2: 10 + 20 + 30 |
| 104 | 4 | 40.00 | **90.00** | Scores 3–4: 40 + 50 |
| 105 | 4 | 50.00 | **90.00** | Scores 3–4: 40 + 50 |
| 106 | 7 | 60.00 | **60.00** | Scores 6–7: only 60 |

At score 4, score 2 **falls outside `[3, 4]`**, so it is excluded even though it is the **immediately preceding score group**. At score 7, there is no score 6, so the frame contains only event 106.

### 6.1. RANGE includes same-key peers

Events 101 and 102 share score 1, so the `RANGE` frame at both events has identical boundaries and includes **both**. Likewise, events 104 and 105 share score 4 and both receive 90.00.

This is by design: for `RANGE` ordered by score, peer rows sharing the same score are processed together by value boundary. You do not need a `ROW_NUMBER` tiebreaker just to sum over a score range.

### 6.2. Do not treat RANGE as "another syntax for ROWS"

Compare side by side:

```sql
-- Count position: one row back.
SUM(amount) OVER (
    PARTITION BY channel
    ORDER BY score, event_id
    ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
)

-- Count score distance: one unit back.
SUM(amount) OVER (
    PARTITION BY channel
    ORDER BY score
    RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
)
```

At event 106, `ROWS` returns **110** (events 105 + 106), while `RANGE` returns **60** (no score 6). Both answers are right for **two different frame definitions**.

### 6.3. RANGE with dates or timestamps in PostgreSQL

When the `ORDER BY` column is a timestamp or date, you can use a type-compatible interval offset:

```sql
SELECT
    event_id,
    event_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY event_day
        RANGE BETWEEN INTERVAL '2 days' PRECEDING
                  AND CURRENT ROW
    ) AS amount_in_recent_2_day_range
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY event_day, event_id;
```

In PostgreSQL on our sample data:

- On **2026-10-04**, the frame captures rows from **2026-10-02 through 2026-10-04**, summing 30 + 40 + 50 = **120.00**.
- On **2026-10-07**, the frame captures **2026-10-05 through 2026-10-07**, only event 106 = **60.00**.
- On **2026-10-01**, both same-day events are included, totaling **30.00**.

Date/time offset syntax and types **differ across engines**. Never copy `INTERVAL '2 days'` verbatim across all DBMSs. With `TIMESTAMPTZ`, interval bounds and calendar-day interpretation by time zone must align with business rules.

### 6.4. Limitations of RANGE with finite offsets

In PostgreSQL and most systems supporting `RANGE ... n PRECEDING/FOLLOWING`, value-distance frames typically require **a single `ORDER BY` expression**. For example:

```sql
-- PostgreSQL: RANGE with offset 1 does not accept two ORDER BY keys.
SUM(amount) OVER (
    ORDER BY score, event_id
    RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
)
```

is invalid for a score distance of 1, because it is undefined how an offset of 1 applies to the **pair** `(score, event_id)`. Use `ORDER BY score` when distance is defined by score, or model the problem differently.

**Distinction:** `RANGE` forms **without finite offsets**, such as `RANGE UNBOUNDED PRECEDING ... CURRENT ROW`, can allow multiple `ORDER BY` keys depending on the DBMS, because the frame relies on ordering and peer groups rather than adding/subtracting an offset across a composite key.

### 6.5. DESC reverses the meaning of PRECEDING

`PRECEDING` and `FOLLOWING` refer to **direction in the window order**, not simply smaller vs larger numeric values:

```sql
ORDER BY score DESC
RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
```

With descending score, values **preceding** the current score are **larger numbers**; a finite `RANGE` interval must be interpreted in the sort direction. Never blindly reuse `ASC`'s `score - 2 <= ... <= score` formula under `DESC`. When specifying reports, state clearly whether you mean **higher values, lower values**, or **before/after in sort order**.

## 7. GROUPS: shifting by peer group count

`GROUPS` answers a different kind of question: **"sum the current rank tier and the n preceding/following rank tiers"**, where each tier can contain multiple rows. Arithmetic gaps between sort keys **do not affect the group count**.

PostgreSQL example (in versions supporting `GROUPS`):

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS sum_current_and_previous_score_group
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

Result:

| event_id | score | amount | sum_current_and_previous_score_group | Groups included |
| ---: | ---: | ---: | ---: | --- |
| 101 | 1 | 10.00 | **30.00** | Score 1 group |
| 102 | 1 | 20.00 | **30.00** | Score 1 group |
| 103 | 2 | 30.00 | **60.00** | Score 1 + 2 groups |
| 104 | 4 | 40.00 | **120.00** | Score 2 + 4 groups |
| 105 | 4 | 50.00 | **120.00** | Score 2 + 4 groups |
| 106 | 7 | 60.00 | **150.00** | Score 4 + 7 groups |

At score 4, the immediately preceding group is **score 2** (sum 30), even though no score 3 exists; adding the current score 4 group (90) yields **120**. At score 7, the preceding group is score 4 (90), so the sum is **150**. This differs from `RANGE 1 PRECEDING`, which only looks within `[score - 1, score]`.

### 7.1. GROUPS is not GROUP BY

- `GROUP BY score` collapses events sharing a score into **one row per score**.
- `GROUPS BETWEEN ...` in a window frame keeps **one row per event**, yet steps the frame forward/back by **peer groups**.

Similar names do not mean identical functionality. A query can use `GROUP BY` in a CTE and then `GROUPS` in a subsequent window step, though `GROUPS` then operates over **the CTE's input rows** rather than reaching back into raw rows before the CTE.

### 7.2. GROUPS supports multiple ORDER BY expressions

Unlike finite-offset `RANGE` which typically requires one sort key, `GROUPS` in PostgreSQL can define peers using **multiple `ORDER BY` expressions**:

```sql
SUM(amount) OVER (
    PARTITION BY channel
    ORDER BY score, event_day
    GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
)
```

Here peers must match on both **score and `event_day`**. If you add the unique `event_id` to `ORDER BY`, every peer group shrinks to one row, making `GROUPS` behave like row counting on that dataset. Therefore, the `ORDER BY` list must match the **business definition of ties**, not just a desire for uniqueness.

### 7.3. When is GROUPS appropriate?

- Sum of the **current score tier and the immediately preceding score tier**.
- Average across the **last three distinct price levels**, each having multiple transactions.
- Analysis of tied rows across **one or more sort keys**.
- Sums over **adjacent peer groups**, unaffected by numeric gaps between values.

`GROUPS` is not inherently a calendar "time bucket". If data only exists on days 1, 4, and 7, `GROUPS 1 PRECEDING` picks the **immediately preceding populated date**, not necessarily **yesterday on the calendar**.

## 8. Comparing all three modes on the same dataset

This is the centerpiece example of the lesson. We place all three frames side by side with the same `PARTITION BY channel`; `ROWS` adds the `event_id` tiebreaker for deterministic row order, while `RANGE`/`GROUPS` order solely by `score` because the goal is **score values and tied score groups**.

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS by_rows,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS by_range,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS by_groups
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

| event_id | score | amount | **ROWS** 1 preceding | **RANGE** 1 preceding | **GROUPS** 1 preceding |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 10.00 | 10.00 | 30.00 | 30.00 |
| 102 | 1 | 20.00 | 30.00 | 30.00 | 30.00 |
| 103 | 2 | 30.00 | 50.00 | 60.00 | 60.00 |
| 104 | 4 | 40.00 | 70.00 | 90.00 | 120.00 |
| 105 | 4 | 50.00 | 90.00 | 90.00 | 120.00 |
| 106 | 7 | 60.00 | 110.00 | 60.00 | 150.00 |

At event 106:

```text
ROWS 1 PRECEDING:
    one ROW back: event 105 (50) + event 106 (60) = 110

RANGE 1 PRECEDING:
    SCORE interval [6, 7]: only event 106 (60) = 60

GROUPS 1 PRECEDING:
    one PEER GROUP back: score 4 group (40+50)
    plus current score 7 group (60) = 150
```

**No single mode is universally "more correct".** `ROWS` is right when counting transactions, `RANGE` is right when measuring a score value interval, and `GROUPS` is right when counting distinct score tiers.

### 8.1. Meaning comparison table

| Frame | What does "1 PRECEDING" mean? | When two rows share a score | When intermediate scores are missing |
| --- | --- | --- | --- |
| `ROWS` | One row in sort order | Takes strictly the specified row count; needs deterministic order | Gaps have no effect on step count |
| `RANGE` | One value unit on numeric `ORDER BY` | Includes all same-score peers in the frame | Gaps can leave the frame empty of earlier rows |
| `GROUPS` | One preceding peer group | Includes the whole peer group | Still takes the preceding group regardless of value distance |

## 9. CURRENT ROW has three meanings to watch carefully

A major trap is that `CURRENT ROW` does not span the same rows across all modes.

### 9.1. ROWS CURRENT ROW contains only the current row

```sql
SUM(amount) OVER (
    PARTITION BY channel
    ORDER BY score, event_id
    ROWS BETWEEN CURRENT ROW AND CURRENT ROW
)
```

Because each frame holds only the current row, the result equals that row's `amount` (when non-NULL).

### 9.2. RANGE CURRENT ROW captures the whole peer group

```sql
SUM(amount) OVER (
    PARTITION BY channel
    ORDER BY score
    RANGE BETWEEN CURRENT ROW AND CURRENT ROW
)
```

At events 101 and 102, each row's frame holds **both** score-1 events, returning **30**. At events 104 and 105, each frame returns **90**.

### 9.3. GROUPS CURRENT ROW also captures the whole peer group

```sql
SUM(amount) OVER (
    PARTITION BY channel
    ORDER BY score
    GROUPS BETWEEN CURRENT ROW AND CURRENT ROW
)
```

With the same `ORDER BY score`, this frame matches `RANGE CURRENT ROW` above because both select the current peer group.

| event_id | score | ROWS CURRENT ROW | RANGE CURRENT ROW | GROUPS CURRENT ROW |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 10.00 | 30.00 | 30.00 |
| 102 | 1 | 20.00 | 30.00 | 30.00 |
| 103 | 2 | 30.00 | 30.00 | 30.00 |
| 104 | 4 | 40.00 | 90.00 | 90.00 |
| 105 | 4 | 50.00 | 90.00 | 90.00 |
| 106 | 7 | 60.00 | 60.00 | 60.00 |

**Current row** and **current peer group** are two different concepts. Whenever a `RANGE`/`GROUPS` result on a row looks like it "included the neighboring row", check whether that neighbor shares the same `ORDER BY` key.

## 10. Default frames: the most common cause of unexpected results

In PostgreSQL, for a frame-aware window aggregate:

- With `ORDER BY` inside `OVER` and **no explicit frame**: default behavior corresponds to `RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW`, including the current row's peers.
- Without `ORDER BY` inside `OVER`: the default frame covers the **entire partition**.

Example:

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
    ) AS default_running_sum
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

For channel A, result:

| event_id | score | default_running_sum |
| ---: | ---: | ---: |
| 101 | 1 | 30.00 |
| 102 | 1 | 30.00 |
| 103 | 2 | 60.00 |
| 104 | 4 | 150.00 |
| 105 | 4 | 150.00 |
| 106 | 7 | 210.00 |

At score 1, both rows receive **30**, not 10 then 30 as in event-by-event `ROWS`. At score 4, both rows receive **150**.

### 10.1. Specify ROWS explicitly for event-by-event running totals

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS running_by_event
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

Yields **10, 30, 60, 100, 150, 210** across event IDs 101–106.

### 10.2. Without ORDER BY: whole-partition sum

```sql
SELECT
    event_id,
    channel,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
    ) AS full_channel_amount
FROM demo_frame_events
ORDER BY channel, event_id;
```

Every channel A row gets **210**, and every channel B row gets **80**. Without ordering to define "up to current", an `OVER` with only `PARTITION BY` sums the entire partition.

### 10.3. Good convention when precision matters

For running totals, moving averages, `FIRST_VALUE`/`LAST_VALUE`, or any frame-sensitive calculation, **write explicit bounds** instead of assuming readers remember DBMS frame defaults.

Across dialects, default frame rules and syntax constraints can differ. Check your DBMS version's documentation before relying on a default for critical behavior.

## 11. Comparing cumulative ROWS, RANGE, and GROUPS

Using bounds from partition start through `CURRENT ROW`:

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_rows,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_range,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS cumulative_groups
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

| event_id | score | cumulative_rows | cumulative_range | cumulative_groups |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 1 | 10.00 | 30.00 | 30.00 |
| 102 | 1 | 30.00 | 30.00 | 30.00 |
| 103 | 2 | 60.00 | 60.00 | 60.00 |
| 104 | 4 | 100.00 | 150.00 | 150.00 |
| 105 | 4 | 150.00 | 150.00 | 150.00 |
| 106 | 7 | 210.00 | 210.00 | 210.00 |

When bounds are **`UNBOUNDED PRECEDING` to `CURRENT ROW`**, `RANGE` and `GROUPS` produce **identical** results under the same `ORDER BY` because both extend from the start through the **end of the current peer group**. Once **finite offsets** (`1 PRECEDING`, `2 FOLLOWING`) are used, `RANGE` measures **value intervals** while `GROUPS` counts **groups**, so their outputs diverge.

**Never conclude from a cumulative example with matching numbers that `RANGE` and `GROUPS` are always equivalent.**

## 12. FOLLOWING: forward-looking and backward-looking windows

Not every frame ends at `CURRENT ROW`. When studying **pre- and post-event effects**, you can use `FOLLOWING`.

### 12.1. ROWS one row back and one row ahead

```sql
SELECT
    event_id,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND 1 FOLLOWING
    ) AS sum_3_neighboring_rows
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

At event 103, the frame spans events 102 (20), 103 (30), and 104 (40), totaling **90**. The numeric jump from score 2 to 4 does not matter; `ROWS` takes the three neighboring rows.

### 12.2. RANGE from current score to one unit higher

```sql
SELECT
    event_id,
    score,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN CURRENT ROW AND 1 FOLLOWING
    ) AS sum_score_current_plus_one
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

At score 1, the frame covers **score 1 and score 2**, totaling 10 + 20 + 30 = **60**. At score 2, there is no score 3, leaving only amount 30. At score 4, there is no score 5, so the frame holds the two score-4 rows totaling 90.

### 12.3. GROUPS from current group to next group

```sql
SELECT
    event_id,
    score,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN CURRENT ROW AND 1 FOLLOWING
    ) AS sum_this_and_next_peer_group
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

At score 2, the next group is score **4**, yielding **30 + 90 = 120** even though score 3 is absent. At score 4, the next group is score **7**, totaling **90 + 60 = 150**.

`FOLLOWING` extends the distinction between **row count**, **value distance**, and **group count** in the forward direction past the current row.

## 13. Empty frames, NULLs, and COUNT vs SUM

A frame can contain zero rows. For example, on the first row:

```sql
SELECT
    event_id,
    amount,
    COUNT(*) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND 1 PRECEDING
    ) AS previous_row_count,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND 1 PRECEDING
    ) AS previous_row_amount
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

At event 101, no preceding row exists:

- `COUNT(*)` on an empty frame returns **0**.
- `SUM(amount)` on an empty frame returns **NULL**, not 0.

At event 102, the frame is event 101, giving `previous_row_count = 1` and `previous_row_amount = 10.00`.

### 13.1. NULL amount vs empty frame are two different situations

In our sample dataset, `amount` is `NOT NULL`. However, if a real system allows NULL amounts:

- `COUNT(*)` counts rows in the frame, including rows with NULL `amount`.
- `COUNT(amount)` counts only rows where `amount` is **non-NULL**.
- `SUM(amount)` and `AVG(amount)` ignore NULL amounts, and return NULL when no non-NULL value exists.

`COALESCE(SUM(amount) OVER (...), 0)` is appropriate when zero events means zero sum by business rule. Yet if events exist with unknown amounts, blindly turning NULL into 0 masks data-quality issues. You can pair it with a count of missing amounts.

### 13.2. Do not use COUNT(*) after JOIN to count child records

If the source data comes from a `LEFT JOIN` creating NULL-padded placeholder rows, frames operate on the **output rows of the `JOIN`**. `COUNT(*)` still counts placeholder rows; only `COUNT(child_id)` excludes rows without a child match. `ROWS`/`RANGE`/`GROUPS` **do not automatically fix multiplicity or placeholder rows introduced by `JOIN`s**.

## 14. LAST_VALUE and FIRST_VALUE: the default frame trap

A very common beginner mistake is:

```sql
SELECT
    event_id,
    score,
    amount,
    LAST_VALUE(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
    ) AS last_value_default_frame
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

A newcomer might expect every row to return **60** (channel A's final event amount), yet with a unique `ORDER BY` and the default frame ending at `CURRENT ROW`, `LAST_VALUE` sees the **last row of the frame up to now**, not the last row of the full partition. The default result in this example equals the **current row's own amount**.

To get the amount of the **final row in the entire partition** in deterministic order:

```sql
SELECT
    event_id,
    score,
    amount,
    LAST_VALUE(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN UNBOUNDED PRECEDING
                 AND UNBOUNDED FOLLOWING
    ) AS last_amount_of_channel
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

Every channel A row receives **60.00**. The frame spans the full partition, letting `LAST_VALUE` see all the way to event 106 even when evaluated at event 101.

### 14.1. Which functions are actually frame-sensitive?

| Function group | How does the frame affect it? |
| --- | --- |
| `SUM`, `AVG`, `MIN`, `MAX`, `COUNT` with `OVER` | Evaluates over the rows inside the frame |
| `FIRST_VALUE`, `LAST_VALUE`, `NTH_VALUE` | Highly sensitive to frame start/end bounds and extent |
| `ROW_NUMBER`, `RANK`, `DENSE_RANK` | Ordering and peer groups determine results; **do not use frames like `SUM`** |
| `LAG`, `LEAD` | Access preceding/following rows in partition order; not simply bounded by `ROWS`/`RANGE`/`GROUPS` frames like `SUM` |

Some DBMSs forbid specifying a frame clause on certain ranking or navigation functions. Never attach `GROUPS BETWEEN ...` to `ROW_NUMBER` expecting it to number groups: to number tie groups, use `DENSE_RANK()` with the business `ORDER BY`.

## 15. EXCLUDE: removing part of a frame where supported

Some engines support `EXCLUDE` syntax to omit specific rows from a frame **after its bounds have been determined**. This is an extra feature; **having `ROWS`/`RANGE`/`GROUPS` does not automatically imply `EXCLUDE` is supported**.

In PostgreSQL 11+:

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN CURRENT ROW AND CURRENT ROW
        EXCLUDE CURRENT ROW
    ) AS peer_amount_without_this_row
FROM demo_frame_events
WHERE channel = 'A'
ORDER BY score, event_id;
```

The initial frame is the **current peer group**. `EXCLUDE CURRENT ROW` drops the current row being evaluated while keeping all other peers:

- Event 101 has peer event 102: result **20**.
- Event 102 has peer event 101: result **10**.
- Event 103 has no other peers: `SUM` on an empty frame is **NULL**.
- Event 104 leaves event 105: result **50**.
- Event 105 leaves event 104: result **40**.

Common `EXCLUDE` options:

| Option | General meaning |
| --- | --- |
| `EXCLUDE NO OTHERS` | Exclude no additional rows from the frame |
| `EXCLUDE CURRENT ROW` | Exclude the current row |
| `EXCLUDE GROUP` | Exclude the **entire peer group of the current row**, including itself |
| `EXCLUDE TIES` | Exclude **other** peers while keeping the current row |

For instance, on the current-peer frame, `EXCLUDE GROUP` leaves an empty frame; `EXCLUDE TIES` typically retains only the current row's amount. The definition of "peer" still rests on the `ORDER BY` expressions.

**Compatibility:** SQL Server and MySQL do not provide PostgreSQL-style `EXCLUDE` syntax in mainstream releases. When needing "group sum minus current row" on an engine without `EXCLUDE`, you can compute the group sum and subtract current `amount` **only when** subtraction is semantically valid and `NULL`/data types are handled; otherwise use a subquery excluding by row key.

## 16. When GROUPS is unavailable: emulate with GROUP BY followed by ROWS

Not every DBMS supports `GROUPS`. A more portable approach is:

1. Produce **one row per peer group**.
2. Run **`ROWS` over the grouped set** since each group is now represented by strictly one row.
3. If **one row per event** output is needed, `JOIN` back on the group key.

The PostgreSQL example below intentionally uses only `ROWS` for the frame, illustrating a pattern portable to SQL Server/MySQL:

```sql
WITH score_groups AS (
    SELECT
        channel,
        score,
        SUM(amount) AS score_group_amount
    FROM demo_frame_events
    GROUP BY channel, score
),
group_windows AS (
    SELECT
        channel,
        score,
        SUM(score_group_amount) OVER (
            PARTITION BY channel
            ORDER BY score
            ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
        ) AS current_and_previous_group_amount
    FROM score_groups
)
SELECT
    e.event_id,
    e.channel,
    e.score,
    e.amount,
    g.current_and_previous_group_amount
FROM demo_frame_events AS e
JOIN group_windows AS g
    ON g.channel = e.channel
   AND g.score = e.score
WHERE e.channel = 'A'
ORDER BY e.score, e.event_id;
```

`score_groups` has **strictly one row per `(channel, score)` pair**, so `ROWS 1 PRECEDING` over that grouped CTE means **the previous peer group and the current group**. Channel A yields **30, 30, 60, 120, 120, 150**, matching the native `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW` example.

### 16.1. Conditions for faithful emulation

- The grouped CTE must include **all expressions defining peers**, omitting no `ORDER BY` key.
- In the grouped CTE, each key combination must have **strictly one row**, so `ROWS` genuinely counts groups.
- When joining back if group keys can be `NULL`, `=` does not match `NULL` with `NULL`; use a NULL-safe comparison suited to your DBMS.
- If measures contain `NULL`, preserve `SUM`/`COUNT` semantics; do not assume every `NULL` equals 0.
- If `GROUPS` uses multiple sort expressions, `ORDER BY` over the grouped CTE must use the exact same columns and `ASC`/`DESC` directions.

**Emulation does not mean identical performance:** a `GROUP BY` CTE, `ROWS` window, and re-`JOIN` add extra steps. On a DBMS with native `GROUPS`, evaluate writing it directly; on engines lacking `GROUPS`, the grouped pattern keeps semantics clean.

### 16.2. If only one row per group is needed, no re-JOIN is necessary

If the goal is a chart with **one row per score** rather than per event:

```sql
WITH score_groups AS (
    SELECT
        channel,
        score,
        SUM(amount) AS score_group_amount
    FROM demo_frame_events
    GROUP BY channel, score
)
SELECT
    channel,
    score,
    score_group_amount,
    SUM(score_group_amount) OVER (
        PARTITION BY channel
        ORDER BY score
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS current_and_previous_group_amount
FROM score_groups
WHERE channel = 'A'
ORDER BY score;
```

The output has only **4 score rows** (1, 2, 4, 7). That is a **different grain** from running `GROUPS` directly over raw events, even though the group sums carry related meaning.

## 17. When RANGE offsets are unsupported: value-range predicate patterns

For instance, **SQL Server** supports `RANGE` yet lacks finite offsets like `RANGE BETWEEN 1 PRECEDING AND CURRENT ROW` in standard T-SQL syntax. To sum rows whose score lies in `[current score - 1, current score]`, a clear SQL pattern is a correlated subquery:

```sql
-- Pattern following standard SQL Server SELECT syntax,
-- assuming dbo.events has columns channel, score, amount, event_id.
SELECT
    e.event_id,
    e.channel,
    e.score,
    e.amount,
    (
        SELECT SUM(x.amount)
        FROM dbo.events AS x
        WHERE x.channel = e.channel
          AND x.score >= e.score - 1
          AND x.score <= e.score
    ) AS sum_score_range_1
FROM dbo.events AS e
ORDER BY e.channel, e.score, e.event_id;
```

For non-NULL integer scores sorted ascending, those predicates select the exact same row set as `RANGE 1 PRECEDING`. **Do not reuse those predicates verbatim** if `score` can be NULL, is a temporal type, sorts `DESC`, or follows special comparison rules; express the true domain and business boundaries explicitly.

Correlated subqueries can execute repeatedly and become expensive on large datasets. Depending on the engine, an index on `(channel, score)`, a range `JOIN` followed by `GROUP BY` on the **event key**, or pre-designed aggregation strategies can help, though you must inspect the plan so a range join does not accidentally multiply rows.

**Key takeaway:** lacking `RANGE` offset syntax does not mean the metric cannot be computed; it means you must **express the value-range row set explicitly** and evaluate execution cost.

## 18. Date, timestamp, and time-interval data

A requirement like **"total amount over the seven days ending on the transaction date"** must distinguish:

- Last seven **transaction rows**: `ROWS` (e.g., `6 PRECEDING`).
- Span of **seven calendar days** by date/timestamp value: `RANGE` with a time offset or a date-range query.
- Last seven **distinct days with transactions**: `GROUPS` if peers are defined by date and the DBMS supports it.

Suppose transactions exist only on days 1, 2, 4, and 7 of a month:

```text
Calendar day:       01 02 03 04 05 06 07
Has transaction:     x  x  .  x  .  .  x

ROWS:   counts event rows; multiple rows can fall on one day.
RANGE:  includes time values falling within the specified interval.
GROUPS: counts populated dates (peer groups) when ORDER BY is date only.
```

Never confuse `GROUPS BETWEEN 2 PRECEDING AND CURRENT ROW` with "three calendar days": if populated days are 1, 2, 4, and 7, then on day 7 it picks day groups **2, 4, 7** — a six-day calendar span, not three consecutive days.

### 18.1. PostgreSQL temporal RANGE and time zones

```sql
-- Assuming occurred_at is TIMESTAMPTZ.
SUM(amount) OVER (
    PARTITION BY account_id
    ORDER BY occurred_at
    RANGE BETWEEN INTERVAL '24 hours' PRECEDING
              AND CURRENT ROW
)
```

This is a rolling 24-hour window by instant, not necessarily "calendar yesterday and today". If business reporting uses calendar days in `Asia/Ho_Chi_Minh`, define how timestamps map to business dates and day boundaries.

In regions observing daylight saving time, **24 hours** and **one calendar day** do not always span the same UTC duration. For calendar reporting, normalize or derive business dates before running `GROUPS`/`ROWS` over a date series.

### 18.2. Days with no events

`RANGE` with a date interval does not fabricate rows for a day **with no transactions**. It evaluates solely over actual rows in the partition. Likewise, `GROUPS` does not create a peer group for an empty day.

If a revenue chart needs **every calendar day**, generate a calendar table/series, `LEFT JOIN` daily totals, and apply `COALESCE` per the rule that no-sale days have 0 revenue. Then `ROWS` over the filled one-row-per-day series expresses **a calendar-day moving average** cleanly.

In PostgreSQL:

```sql
WITH calendar_days AS (
    SELECT d::DATE AS event_day
    FROM generate_series(
        DATE '2026-10-01',
        DATE '2026-10-07',
        INTERVAL '1 day'
    ) AS g(d)
),
daily_amount AS (
    SELECT
        event_day,
        SUM(amount) AS daily_total
    FROM demo_frame_events
    WHERE channel = 'A'
    GROUP BY event_day
),
complete_daily AS (
    SELECT
        c.event_day,
        COALESCE(d.daily_total, 0) AS daily_total
    FROM calendar_days AS c
    LEFT JOIN daily_amount AS d
        ON d.event_day = c.event_day
)
SELECT
    event_day,
    daily_total,
    SUM(daily_total) OVER (
        ORDER BY event_day
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS last_3_calendar_days_total
FROM complete_daily
ORDER BY event_day;
```

In this one-row-per-day output, 10-05 and 10-06 have totals of 0; on 10-07, the three-day window (05, 06, 07) totals **60.00**. You do not need `GROUPS` to handle date gaps once the source has been filled to one row per calendar day.

## 19. Frames and PARTITION BY: boundaries never cross partitions

All frames above apply **independently per channel** when you write:

```sql
PARTITION BY channel
```

Example:

```sql
SELECT
    event_id,
    channel,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS grouped_sum
FROM demo_frame_events
ORDER BY channel, score, event_id;
```

When transitioning from channel A to channel B, the frame **restarts on partition B**, never pulling channel A's score-7 group as the preceding group for B's score 1.

In channel B:

| event_id | score | amount | GROUPS 1 PRECEDING to CURRENT |
| ---: | ---: | ---: | ---: |
| 201 | 1 | 5.00 | 5.00 |
| 202 | 3 | 15.00 | 45.00 |
| 203 | 3 | 25.00 | 45.00 |
| 204 | 6 | 35.00 | 75.00 |

The score-3 group has two rows totaling 40; at score 3, the preceding group is score 1 (5), giving **45**. At score 6, the preceding group is score 3, so 40 + 35 = **75**.

If you omit `PARTITION BY channel`, rows from channels A and B with the same score become peers inside a single `ORDER BY score` window, **mixing channels**. Never confuse an outer `ORDER BY channel` with `PARTITION BY channel`: display sorting does not create computation boundaries.

## 20. Support across SQL dialects

DBMSs do not share an identical frame feature set. The table below summarizes typical support; for specific features and production servers, verify **version, `ORDER BY` types, offsets, and target dialect documentation**.

| DBMS | ROWS | RANGE | GROUPS | Points to watch |
| --- | --- | --- | --- | --- |
| **PostgreSQL** | Yes | Yes | Since PostgreSQL 11 | `RANGE` offsets require compatible types; `GROUPS`/`EXCLUDE` in supported versions |
| **Modern SQLite** | Yes | Yes | Yes | Supports `GROUPS` and `EXCLUDE` in newer releases; `RANGE` offsets mainly use numeric `ORDER BY` — watch how dates/times are stored |
| **DuckDB** | Yes | Yes | Yes | Rich window frame support; check type and version limits |
| **SQL Server** | Yes | Yes, but **finite `RANGE` offsets** are limited | No `GROUPS` in standard T-SQL | Do not use `RANGE 1 PRECEDING`; aggregate by group then use `ROWS` |
| **MySQL 8.0+** | Yes | Yes | No `GROUPS` in standard window syntax | `RANGE` offsets have specific rules for numeric/date types and `INTERVAL`; verify your MySQL version |
| **Oracle Database** | Yes | Yes | Yes in releases providing `GROUPS` | Check exact release and windowing clause syntax; `RANGE` offsets restrict `ORDER BY` keys |
| **BigQuery (GoogleSQL)** | Yes | Yes | No `GROUPS` in standard window frame syntax | `RANGE` offsets require a **numeric** `ORDER BY` expression; use `UNIX_DATE`/`UNIX_SECONDS` for day/second ranges |

**Never assume an engine supporting `OVER` automatically supports all three modes.** Some engines support ranking and `SUM OVER` with only `ROWS`/`RANGE`; others support `RANGE` with `UNBOUNDED`/`CURRENT ROW` bounds while disallowing `n PRECEDING`.

### 20.1. PostgreSQL: all three frames in one SELECT

The comparison query in Section 8 uses `ROWS`, `RANGE`, and `GROUPS` together and runs on PostgreSQL versions supporting `GROUPS`:

```sql
SELECT
    event_id,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS rows_sum,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS range_sum,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS groups_sum
FROM demo_frame_events;
```

PostgreSQL 11 and later support `GROUPS` and the corresponding `EXCLUDE` options. On older PostgreSQL releases or multi-DBMS SQL codebases, consider pre-grouping followed by `ROWS`.

### 20.2. SQL Server: ROWS and restricted RANGE

T-SQL supports frames such as:

```sql
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS rows_sum,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
    ) AS range_cumulative
FROM dbo.events;
```

`dbo.events` is a hypothetical SQL Server table with matching columns. **Do not use**:

```sql
-- Not standard supported RANGE offset syntax in SQL Server:
RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
```

For `GROUPS 1 PRECEDING`, use a CTE grouping to one row per score and then `ROWS` as in Section 16. For numeric/time `RANGE` with offsets, use interval predicates as in Section 17.

### 20.3. MySQL 8.0+: use ROWS and RANGE, do not assume GROUPS

In MySQL 8.0+, a `ROWS` example:

```sql
SELECT
    event_id,
    channel,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score, event_id
        ROWS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS last_two_rows_total
FROM events;
```

MySQL implements `RANGE` with its own rules and limits on `ORDER BY` types and intervals; check the `RANGE` frame documentation for your target version, especially when pairing `INTERVAL` with dates. Never copy PostgreSQL's `GROUPS ... PRECEDING` into MySQL expecting it to parse.

### 20.4. SQLite: GROUPS is useful, but check embedded version

SQLite supports advanced frames in applicable versions:

```sql
SELECT
    event_id,
    channel,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS grouped_sum
FROM events;
```

Mobile apps or embedded runtimes may bundle an older SQLite version than the developer's local CLI. Always verify the actual runtime engine. When timestamps are stored as `TEXT`, numeric `RANGE` offsets do not understand PostgreSQL-style `INTERVAL`; convert dates to numeric representations or normalize beforehand.

### 20.5. BigQuery: RANGE on a numeric key

In GoogleSQL, finite-offset `RANGE` frames typically require a **numeric `ORDER BY`**. Example with `score`:

```sql
-- BigQuery GoogleSQL: events table is an illustrative source.
SELECT
    event_id,
    score,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS range_sum
FROM `project.dataset.events`;
```

For `DATE`, convert dates to integer day counts using **`UNIX_DATE(event_day)`** to define `RANGE` in day units:

```sql
SELECT
    event_id,
    event_day,
    amount,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY UNIX_DATE(event_day)
        RANGE BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS total_in_day_value_range
FROM `project.dataset.events`;
```

The table name is illustrative and must be replaced with a real source. `UNIX_DATE` only converts `DATE` to day numbers; if the source is a `TIMESTAMP`, apply an explicit time-zone conversion rather than treating UTC timestamps as local calendar days.

### 20.6. Oracle: check release and frame restrictions

Oracle has long-standing analytic/window functions with `ROWS` and `RANGE`, and supports `GROUPS` in versions that implement it. Conceptual example:

```sql
SELECT
    event_id,
    channel,
    score,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    ) AS grouped_sum
FROM events;
```

Do not assume this runs on every Oracle release. When targeting an older or pinned corporate version, consult that release's SQL Language Reference for `GROUPS`, `RANGE` offsets, data types, and `ORDER BY` rules.

## 21. Choosing a frame from the business question

Do not pick `ROWS` just because it is concise, or `RANGE` because it "sounds like a time range". Translate the requirement into one of these patterns:

| Requirement | Mode to consider | Example |
| --- | --- | --- |
| Sum of **5 latest transactions** in event order | `ROWS` | `ROWS BETWEEN 4 PRECEDING AND CURRENT ROW` |
| Average of **3 immediately preceding rows plus current row** | `ROWS` | `ROWS BETWEEN 3 PRECEDING AND CURRENT ROW` (4 rows max) |
| Sum within **2 score units prior up to current score** | `RANGE` | `RANGE BETWEEN 2 PRECEDING AND CURRENT ROW` |
| Total transactions within the **last 24 hours** | `RANGE` on timestamp with offset or time predicate | `RANGE BETWEEN INTERVAL '24 hours' PRECEDING AND CURRENT ROW` in PostgreSQL |
| Sum of the **3 latest distinct price tiers** | `GROUPS` | `GROUPS BETWEEN 2 PRECEDING AND CURRENT ROW` |
| Sum by **calendar day** including zero-transaction days | Calendar + `ROWS` on one row per day | Use calendar dimension / `generate_series` |
| Sum of the **current tied group** | `RANGE CURRENT ROW` or `GROUPS CURRENT ROW` | Same `ORDER BY` as tie criteria |
| Rank orders/customers without frame sums | Ranking functions with right `ORDER BY` | `RANK()`, `DENSE_RANK()`, `ROW_NUMBER()` |

In the table above, "3 immediately preceding rows plus current row" spans **4 rows** max, because `3 PRECEDING` counts three **prior** rows plus the current row. Off-by-one sizing mistakes are very common.

### 21.1. When a problem says "last 7 days", clarify calendar days vs observed days

A `ROWS BETWEEN 6 PRECEDING AND CURRENT ROW` frame over a daily revenue table covers **only seven populated daily rows**. For strictly seven **calendar days**:

- Either backfill missing dates first and run `ROWS` over one row per day;
- Or use `RANGE` on `DATE`/timestamp with an explicit interval, provided your DBMS supports it and peer/day handling fits.

The two options differ in whether empty days appear and in average denominators. Clarify conventions for 0-revenue days and NULL-amount days upfront.

### 21.2. When a problem says "previous rank group", do not blindly use a numeric RANGE offset

With scores 2 then 4, the **group preceding score 4** is score 2. `RANGE 1 PRECEDING` at score 4 excludes score 2 because its numeric interval is only 3 through 4. `GROUPS 1 PRECEDING` directly expresses "one preceding peer group".

## 22. Interaction between frames, pre-aggregation, and JOINs

Frames evaluate strictly over **the rows arriving at the window step**. If an earlier `JOIN` or `GROUP BY` alters multiplicity or grain, `ROWS`/`RANGE`/`GROUPS` all compute over that altered row set.

### 22.1. One-to-many JOINs can multiply sums

Suppose one order has two line items and three payment records. If you `JOIN` both child tables before running:

```sql
SUM(o.amount) OVER (
    PARTITION BY o.customer_id
    ORDER BY o.created_at, o.order_id
    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
)
```

that single order appears **2 × 3 = 6 times** in the window input. `SUM` has no idea those rows originated from the same order; it simply sums values inside the frame. Switching `ROWS` to `RANGE` or `GROUPS` will not restore the true order total.

### 22.2. Pre-aggregate to the required grain

If the goal is **daily revenue**:

```sql
WITH daily_amount AS (
    SELECT
        event_day,
        SUM(amount) AS daily_total
    FROM demo_frame_events
    WHERE channel = 'A'
    GROUP BY event_day
)
SELECT
    event_day,
    daily_total,
    SUM(daily_total) OVER (
        ORDER BY event_day
        ROWS BETWEEN 2 PRECEDING AND CURRENT ROW
    ) AS sum_last_3_observed_days
FROM daily_amount
ORDER BY event_day;
```

Each CTE row now represents **one populated day**, so `ROWS` counts **observed** days rather than raw events. If the goal is three **calendar** days, you still must fill in a calendar series as in Section 18.

**A CTE does not change the meaning of `ROWS`**; it changes **the input row set** fed to `ROWS`. Getting the grain right at every step is just as important as picking the frame mode.

## 23. Performance and execution plans

Windows may require sorting by `(PARTITION BY, ORDER BY)` and buffering partition or frame state; cost depends on:

1. Number of rows entering the window and row width.
2. Number of partitions and size of the largest partition.
3. Number of peers sharing the same `ORDER BY` keys.
4. Frame type: row, value range, or peer group; frame width and DBMS incremental optimizations.
5. Indexes, existing sort order, statistics, memory, and parallel execution.
6. Whether `JOIN`s multiplied rows or `GROUP BY` left too many rows before the window.

There is no universal rule that **`ROWS` is always faster than `RANGE`** or **`GROUPS` is always slower than `ROWS`** across every query. A narrow `RANGE` frame might hold fewer rows; an unbounded `ROWS` frame might hold many; each engine's optimizer and incremental window algorithm drive the actual cost.

### 23.1. Indexes serving PARTITION and ORDER BY

In PostgreSQL, consider an index:

```sql
CREATE INDEX idx_demo_frame_channel_score_id
ON demo_frame_events (channel, score, event_id);
```

This index can assist filtering/scanning by `channel` and `score`, especially for `ROWS` aligned with `(score, event_id)`. Yet it never guarantees the DBMS will use the index; on small tables, a sequential scan plus sort is cheaper.

For `RANGE`/`GROUPS` ordered only by `score`, an index on `(channel, score)` can also supply sorted order; actual cost depends on expressions, frame, and partition sizes.

### 23.2. Using EXPLAIN

```sql
EXPLAIN
SELECT
    event_id,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW
    )
FROM demo_frame_events;
```

In a safe environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    event_id,
    SUM(amount) OVER (
        PARTITION BY channel
        ORDER BY score
        RANGE BETWEEN 1 PRECEDING AND CURRENT ROW
    )
FROM demo_frame_events;
```

In PostgreSQL, `EXPLAIN` shows the **estimated** plan; `EXPLAIN (ANALYZE, BUFFERS)` **actually executes the `SELECT`** and reports row counts, timings, and buffers. You may see `Sort`, `WindowAgg`, `Index Scan`, or other nodes depending on version and data.

If a `GROUPS` query is invalid on the target DBMS, **you cannot benchmark that exact SQL with `EXPLAIN`**; port the syntax or emulate it first. Never optimize a query whose result semantics are not yet verified.

### 23.3. Benchmark only while preserving identical business semantics

Comparing runtime of "`ROWS 1 PRECEDING`" vs "`RANGE 1 PRECEDING`" **is not benchmarking two ways of answering the same question**, because the two frames select different row sets. When evaluating whether to replace native `GROUPS` with a grouped CTE + `ROWS`, first verify **identical result sets**, then measure cost on representative data.

## 24. Common errors and misconceptions

| Misconception / error | Why is it wrong? | How to handle |
| --- | --- | --- |
| `ROWS 1 PRECEDING` means score minus 1 | `ROWS` counts rows, not values | Use `RANGE` for a score interval |
| `RANGE 1 PRECEDING` means the previous peer group | `RANGE` uses a value interval; scores may have gaps | Use `GROUPS` for preceding peer groups |
| `GROUPS 1 PRECEDING` means one row back | One group can hold multiple rows | Define peer groups via `ORDER BY` |
| `CURRENT ROW` always means only the current row | In `RANGE`/`GROUPS`, `CURRENT ROW` spans the peer group | Compare all three modes with duplicate values |
| Adding `event_id` to every `ORDER BY` never affects `GROUPS` | Peers are defined by the entire `ORDER BY` | Add tiebreakers only when tie rules permit |
| `SUM(...) OVER (ORDER BY score)` always accumulates row by row | Default frame includes all same-score peers | Write `ROWS` explicitly for per-event sums |
| `ROWS 2 PRECEDING` means two rows total | It takes **two preceding rows plus current row** | Remember max frame size is 3 |
| Date windows automatically show days with zero events | Windows operate only on existing source rows | Generate a calendar and `LEFT JOIN` |
| `GROUPS` last 3 groups means 3 calendar days | Groups follow populated dates without filling gaps | Backfill a calendar for calendar days |
| `ROWS` on duplicate scores is deterministic without a tiebreaker | Order among peers is unspecified | Add a unique tiebreaker for `ROWS` |
| Finite `RANGE` offsets work with any two `ORDER BY` columns | Many engines, including PostgreSQL, limit `RANGE` offsets to one key | Use a single key or redesign |
| Under `DESC`, `PRECEDING` still picks smaller values | Sort direction reverses before/after | Interpret relative to actual `ORDER BY` |
| `ROW_NUMBER` changes output under `GROUPS` frames | Ranking functions do not use frames like `SUM` | Use `DENSE_RANK` for tied groups |
| `LAST_VALUE` always returns the partition's last row | Default frame often stops at `CURRENT ROW` | Specify `UNBOUNDED FOLLOWING` |
| `COUNT` and `SUM` on an empty frame both return 0 | `COUNT = 0`, `SUM = NULL` | Apply `COALESCE` per business rules |
| `RANGE`/`GROUPS` can fix sums multiplied by `JOIN` | Frames operate on post-`JOIN` rows | Fix grain/totals at the `JOIN` and aggregation stage |
| Any engine with `SUM OVER` definitely has `GROUPS` | Frame mode support varies | Check dialect and version |
| Since SQL Server has `RANGE`, it has `RANGE 1 PRECEDING` | T-SQL restricts finite `RANGE` offsets | Emulate intervals with range predicates |
| `GROUPS` always requires a `GROUP BY` CTE | Several DBMSs support `GROUPS` natively | Use native where available; CTE is a fallback |
| `EXCLUDE` exists on every DBMS supporting `ROWS` | `EXCLUDE` is a separate optional feature | Verify support and design alternatives |
| Smaller frames always make every query faster | Performance depends on sort, partition, plan, index | Run `EXPLAIN` and measure real data |

## 25. Practice exercises

Use `demo_frame_events` from Section 2. Before running each query, **identify the rows/peer groups belonging to each frame**, then compute the sum by hand to cement the differences between `ROWS`, `RANGE`, and `GROUPS`.

### Exercise 1 — Last two rows

For channel A, use `SUM(amount) OVER (ORDER BY score, event_id ROWS BETWEEN 1 PRECEDING AND CURRENT ROW)`. Predict the results for events 101–106: **10, 30, 50, 70, 90, 110**. Why does event 106 include event 105's amount despite a score gap of 3?

### Exercise 2 — One-unit score interval

For channel A, use `RANGE BETWEEN 1 PRECEDING AND CURRENT ROW` ordered by `score`. Predict: **30, 30, 60, 90, 90, 60**. Why do score-4 events exclude score 2? Why do events 101 and 102 both get 30?

### Exercise 3 — One preceding peer group

For channel A, use `GROUPS BETWEEN 1 PRECEDING AND CURRENT ROW`. Result: **30, 30, 60, 120, 120, 150**. At event 106, which group precedes score 7? Does the arithmetic distance matter?

### Exercise 4 — CURRENT ROW across all three modes

Write three `SUM` expressions with `BETWEEN CURRENT ROW AND CURRENT ROW`. Compare events 101 and 102. Why does `ROWS` return 10/20 while `RANGE`/`GROUPS` on `score` both return 30?

### Exercise 5 — Default frame

Run `SUM(amount) OVER (PARTITION BY channel ORDER BY score)` on channel A. Why is the result **30, 30, 60, 150, 150, 210** instead of **10, 30, 60, 100, 150, 210**? Rewrite using `ROWS` and a tiebreaker to sum event by event.

### Exercise 6 — Two ORDER BY keys

Compare peers under `ORDER BY score` vs `ORDER BY score, event_id`. Why does `GROUPS CURRENT ROW` stop grouping the two score-1 events together once `event_id` is added? Why is `RANGE BETWEEN 1 PRECEDING` with two keys invalid in PostgreSQL?

### Exercise 7 — FOLLOWING

Compute sums using `RANGE BETWEEN CURRENT ROW AND 1 FOLLOWING` and `GROUPS BETWEEN CURRENT ROW AND 1 FOLLOWING` for score 2 and score 4 in channel A. Explain when the two outputs differ. Hint: at score 2, `RANGE` gives **30**, while `GROUPS` gives **120**.

### Exercise 8 — Independent channel B

Run `GROUPS 1 PRECEDING` by score with `PARTITION BY channel` across the entire table. Predict channel B results: **5, 45, 45, 75**. If `PARTITION BY` is removed, why are the results no longer channel-specific totals?

### Exercise 9 — Date interval

In PostgreSQL, use `RANGE BETWEEN INTERVAL '2 days' PRECEDING AND CURRENT ROW` ordered by `event_day`. On channel A's 10-04, which events are included and what is the sum? Compare with `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`: how do row count and boundaries differ?

### Exercise 10 — Calendar days with no transactions

Generate dates 10-01 through 10-07 with `generate_series`, `GROUP BY` daily amount, `LEFT JOIN` against the calendar, and compute `ROWS BETWEEN 2 PRECEDING AND CURRENT ROW`. 10-05 and 10-06 must have 0 per convention; on 10-07, the three-calendar-day total is **60**. Why doesn't `GROUPS` on populated transaction dates automatically produce the same seven chart rows?

### Exercise 11 — Empty frame

Compute `COUNT(*)` and `SUM(amount)` over `ROWS BETWEEN 1 PRECEDING AND 1 PRECEDING` for channel A. What do both expressions return at event 101? If you want 0 instead of NULL, when is `COALESCE` appropriate?

### Exercise 12 — LAST_VALUE

Compute `LAST_VALUE(amount) OVER (PARTITION BY channel ORDER BY score,event_id)` and add a version with `ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING`. Why does the second version return **60** on every channel A event?

### Exercise 13 — GROUPS when unsupported by the DBMS

Write a `score_groups` CTE grouping by `(channel, score)`, a CTE applying `ROWS 1 PRECEDING` per group row, then `JOIN` back to each event. Compare with PostgreSQL's native `GROUPS`. State why `GROUP BY` must include all columns defining the peer group.

### Exercise 14 — RANGE when offsets are unsupported

Suppose you are using SQL Server and want to sum amounts whose score lies in `[current_score - 1, current_score]`. Write a correlated subquery on the same channel for non-NULL numeric scores. Why can't you copy `RANGE BETWEEN 1 PRECEDING` from PostgreSQL to SQL Server? On large tables, what performance checks are needed?

### Exercise 15 — EXCLUDE

On a PostgreSQL version supporting `EXCLUDE`, use `GROUPS CURRENT ROW` and `EXCLUDE CURRENT ROW`. For events 101, 102, 104, 105, and 103, predict the sum of **other peers**. Why does an event with no other peers return a NULL sum?

### Exercise 16 — Designing a business report

A team requests:

1. Sum of the last 5 transactions.
2. Revenue within the last 24 hours.
3. Sum across the last three distinct score tiers.
4. Three-calendar-day revenue including zero-sale days.

Choose `ROWS`/`RANGE`/`GROUPS` or calendar + `ROWS` for each requirement. Specify `ORDER BY`, `PARTITION BY`, and how to handle `NULL`s or missing dates.

### Exercise 17 — Catching JOIN multiplication bugs

One source event has two detail rows and three category tags. If you `JOIN` both child branches before a window `SUM`, how many times can the event appear? Will switching `ROWS` to `GROUPS` fix the double-counting? Design an aggregation by event key before running the window.

### Exercise 18 — Choosing the right dialect

Create a three-column table describing how to solve "sum of current score group and previous score group" in modern PostgreSQL, SQL Server, and MySQL 8+. Which uses `GROUPS` natively? On engines without `GROUPS`, use `GROUP BY score` followed by `ROWS`.

## 26. Workflow for choosing frames in real projects

When reading an analytical requirement, follow this workflow:

1. **Identify the input row grain**: one transaction, one day, one customer, or one score group? Is a `GROUP BY` needed beforehand?
2. **Identify the partition**: per customer, per channel, per account, or whole table?
3. **Identify the sort criteria** and meaning of tied rows: should equal scores belong to the same business group?
4. **Pick the frame step unit**:
   - **Row** count → `ROWS`.
   - **Numeric/time value** interval → `RANGE`.
   - **Peer group** count → `GROUPS`.
5. **Write explicit bounds**: `CURRENT ROW`, `N PRECEDING`/`FOLLOWING`, `UNBOUNDED`.
6. **Verify target DBMS support**, including `ORDER BY` types, finite offsets, `GROUPS`, and `EXCLUDE`.
7. **Test edge cases**: `ORDER BY` ties, gaps, `NULL`s, empty frames, zero-event days, and `DESC` direction.
8. **Ensure `JOIN`s do not multiply measures** prior to the window; pre-aggregate when needed.
9. **Validate on a small sample**, then measure execution plans and runtime using DBMS profiling tools.

The single most important principle is that **the frame must accurately reflect the unit the business question is counting**. Two frames returning different sums are not necessarily a DBMS bug: one may be counting events, the second counting a value interval, and the third counting tied rank tiers.

## 27. Conclusion

```text
                  Window PARTITION
                         |
                         v
            ORDER BY defines row ordering
                         |
            +------------+------------+
            |            |            |
            v            v            v
           ROWS         RANGE        GROUPS
            |            |            |
         Nth ROW     VALUE RANGE   Nth PEER GROUP
            |            |            |
            +------------+------------+
                         |
                         v
                  Frame at each row
                         |
                         v
                SUM / AVG / COUNT /
                FIRST_VALUE / LAST_VALUE ...
```

**`ROWS` counts rows, `RANGE` relies on sort values, and `GROUPS` counts consecutive peer groups.** `CURRENT ROW` in `ROWS` means only the current row, whereas in `RANGE`/`GROUPS` it can expand to the entire tie group. If you omit the frame clause, the default for a window with `ORDER BY` can give tied-score rows the same running total; for `LAST_VALUE`, the default ending at the current row is often not what you expect.

Define **`PARTITION BY`, `ORDER BY`, peer groups, frame boundaries, and data grain** before choosing a mode. When a DBMS lacks `GROUPS`, collapse to one row per group and use `ROWS`; when `RANGE` offsets are restricted, express value intervals with another query construct. Any workaround must preserve **exact semantics and `NULL` behavior** before performance is tuned.

A reliable window query does more than write valid `OVER (...)` syntax — it accurately answers: **"At the current row, how many rows, what value interval, or how many tied groups do I want to inspect?"**

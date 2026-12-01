# ROW_NUMBER, RANK, DENSE_RANK, and Tie Handling

A leaderboard might seem to only require `ORDER BY score DESC`, yet when **two or more rows share the same score**, the system must answer harder questions: "Do tied participants receive the same rank?", "After two people tied for second, is the next person third or fourth?", "If the UI only has three slots, how do we pick exactly three rows?", and "What if we need to include everyone tied at the last position?"

SQL provides three very useful window functions:

- **`ROW_NUMBER()`**: assigns a **unique sequential number to each row**, never giving two rows the same number.
- **`RANK()`**: **tied** rows receive the same rank and **leave a gap** for the occupied positions.
- **`DENSE_RANK()`**: **tied** rows receive the same rank **without leaving gaps** between rank levels.

All three commonly appear in `OVER (PARTITION BY ... ORDER BY ...)`. They are not merely three ways to write the same result: **each function reflects a different business rule**.

This lesson belongs to the **Window Functions** chapter of the **Database SQL** module, using **PostgreSQL** as the primary practice environment. Beyond syntax, this lesson clarifies the concept of *ties/peers*, how to choose tiebreakers, fetching top-N by **row count** vs **rank level**, filtering by window function results, and edge cases that silently corrupt reports even when the SQL runs without errors.

## 1. Starting from a score table with ties

Suppose a competition has two regions, `North` and `South`. Each participant has exactly one row in `rank_lab_scores`, identified by `participant_id`.

| participant_id | full_name | region | score |
|---:|---|---|---:|
| 101 | An | North | 100 |
| 102 | Bình | North | 90 |
| 103 | Chi | North | 90 |
| 104 | Dũng | North | 80 |
| 105 | Hà | North | 80 |
| 106 | Hòa | North | 80 |
| 107 | Lan | North | 70 |
| 201 | Mai | South | 95 |
| 202 | Nam | South | 95 |
| 203 | Oanh | South | 85 |
| 204 | Phúc | South | 70 |
| 205 | Quỳnh | South | 70 |
| 206 | Sơn | South | 60 |

First goal: **rank participants within each region, highest score first**.

In the `North` region, the scores in descending order are:

```text
100, 90, 90, 80, 80, 80, 70
```

There are **two people at 90** and **three people at 80**. A correct leaderboard output must reflect the policy for handling these tied groups.

### 1.1. Three ways to number the same score sequence

| Person | Score | `ROW_NUMBER` | `RANK` | `DENSE_RANK` |
|---|---:|---:|---:|---:|
| An | 100 | 1 | 1 | 1 |
| Bình | 90 | 2 | 2 | 2 |
| Chi | 90 | 3 | 2 | 2 |
| Dũng | 80 | 4 | 4 | 3 |
| Hà | 80 | 5 | 4 | 3 |
| Hòa | 80 | 6 | 4 | 3 |
| Lan | 70 | 7 | 7 | 4 |

Here the `ROW_NUMBER` column assumes an extra `participant_id ASC` tiebreaker for tied scores. If ordered solely by `score DESC`, two people with the same score could receive row numbers in the reverse order.

Observe the three rules:

```text
Score:       100    90    90    80    80    80    70
ROW_NUMBER:    1     2     3     4     5     6     7
RANK:          1     2     2     4     4     4     7
DENSE_RANK:    1     2     2     3     3     3     4
```

**`ROW_NUMBER`** never repeats numbers; **`RANK`** repeats ranks and skips occupied positions; **`DENSE_RANK`** repeats ranks while numbering distinct score levels consecutively.

If you remember only one diagram from this lesson, remember these three number sequences.

## 2. Creating the practice table in PostgreSQL

Run the following SQL in a **sandbox database**. `CREATE TEMP TABLE` creates a temporary table that is automatically dropped when the PostgreSQL session ends.

```sql
CREATE TEMP TABLE rank_lab_scores (
    participant_id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    region TEXT NOT NULL,
    score NUMERIC(8, 2) NOT NULL,
    achieved_at TIMESTAMP NOT NULL
);

INSERT INTO rank_lab_scores
    (participant_id, full_name, region, score, achieved_at)
VALUES
    (101, 'An',     'North', 100, TIMESTAMP '2026-06-01 09:00:00'),
    (102, 'Bình',   'North',  90, TIMESTAMP '2026-06-02 11:00:00'),
    (103, 'Chi',    'North',  90, TIMESTAMP '2026-06-02 10:00:00'),
    (104, 'Dũng',   'North',  80, TIMESTAMP '2026-06-03 08:00:00'),
    (105, 'Hà',     'North',  80, TIMESTAMP '2026-06-03 08:00:00'),
    (106, 'Hòa',    'North',  80, TIMESTAMP '2026-06-04 10:00:00'),
    (107, 'Lan',    'North',  70, TIMESTAMP '2026-06-05 09:00:00'),
    (201, 'Mai',    'South',  95, TIMESTAMP '2026-06-01 09:00:00'),
    (202, 'Nam',    'South',  95, TIMESTAMP '2026-06-02 09:00:00'),
    (203, 'Oanh',   'South',  85, TIMESTAMP '2026-06-03 09:00:00'),
    (204, 'Phúc',   'South',  70, TIMESTAMP '2026-06-04 09:00:00'),
    (205, 'Quỳnh',  'South',  70, TIMESTAMP '2026-06-04 09:00:00'),
    (206, 'Sơn',    'South',  60, TIMESTAMP '2026-06-06 09:00:00');

SELECT participant_id, full_name, region, score, achieved_at
FROM rank_lab_scores
ORDER BY region, score DESC, participant_id ASC;
```

`participant_id` is the **primary key**, so it can serve as a unique tiebreaker when a deterministic order is needed. `achieved_at` records when the score was achieved, supporting examples with alternate tie-breaking rules. Storing `TIMESTAMP` without a time zone is simply a minimal time model for sample data; real multi-region systems should generally consider `TIMESTAMPTZ` and proper time-zone rules.

If a temporary table with the same name already exists in the current session, open a fresh session or rename the table. Do not run this script against production tables.

## 3. General syntax of the three window functions

Window functions have the form:

```sql
window_function() OVER (
    PARTITION BY group_expression
    ORDER BY sort_expression
)
```

In this lesson:

```sql
SELECT
    participant_id,
    full_name,
    region,
    score,
    ROW_NUMBER() OVER (
        PARTITION BY region
        ORDER BY score DESC, participant_id ASC
    ) AS row_no,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS rank_no,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS dense_rank_no
FROM rank_lab_scores
ORDER BY region, score DESC, participant_id ASC;
```

None of these three functions take arguments inside `()`. The partitioning and ordering rules live inside the **`OVER`** clause.

| Component | Role |
|---|---|
| `PARTITION BY region` | Splits rows into independent **partitions** by region |
| `ORDER BY score DESC` | Determines who has a higher score, and which rows **tie on score** |
| `ORDER BY score DESC, participant_id ASC` | Defines a distinct order for each row, even when scores are equal |
| `ROW_NUMBER()` | Numbers rows 1, 2, 3… within the partition |
| `RANK()` | Gives tied rows the same rank, leaving gaps |
| `DENSE_RANK()` | Gives tied rows the same rank, leaving no gaps |

### 3.1. `PARTITION BY` is optional

Without `PARTITION BY`, the entire window input set is treated as **a single partition**:

```sql
SELECT
    participant_id,
    region,
    score,
    RANK() OVER (ORDER BY score DESC) AS global_rank
FROM rank_lab_scores
ORDER BY score DESC, participant_id;
```

Here Mai and Nam (95 points) rank **behind An (100 points)** in the competition-wide leaderboard. With `PARTITION BY region`, however, Mai and Nam tie for **1st place in South**, while An is **1st place in North**. Same `RANK()` function, different **comparison scope**.

### 3.2. `ORDER BY` inside `OVER` vs outer `ORDER BY` have two roles

```sql
SELECT
    participant_id,
    score,
    RANK() OVER (ORDER BY score DESC) AS rank_no
FROM rank_lab_scores
ORDER BY participant_id ASC;
```

In this query:

- `ORDER BY score DESC` **inside `OVER`** determines the score rank.
- `ORDER BY participant_id ASC` **at the end of the query** determines the **display order of returned rows**.

The output can print from lowest to highest `participant_id` even if the ranks do not appear in 1, 2, 3 order. That is not a bug: the window function computed ranks using **one** rule, while the result is displayed using **another rule**.

If you want the table presented in rank order, add an appropriate `ORDER BY` on the outer `SELECT`:

```sql
ORDER BY region, score DESC, participant_id ASC
```

**Never assume `ORDER BY` inside `OVER` guarantees the final output display order.**

## 4. `ROW_NUMBER()`: unique sequential numbers per row

`ROW_NUMBER()` assigns consecutive integers starting at **1 within each partition**:

```sql
SELECT
    participant_id,
    full_name,
    region,
    score,
    ROW_NUMBER() OVER (
        PARTITION BY region
        ORDER BY score DESC, participant_id ASC
    ) AS row_no
FROM rank_lab_scores
ORDER BY region, row_no;
```

In `North`, `row_no` runs from 1 to 7. In `South`, it **restarts at 1** and runs through 6.

| North | Score | `row_no` |
|---|---:|---:|
| An | 100 | 1 |
| Bình | 90 | 2 |
| Chi | 90 | 3 |
| Dũng | 80 | 4 |
| Hà | 80 | 5 |
| Hòa | 80 | 6 |
| Lan | 70 | 7 |

### 4.1. Tied scores still receive two different numbers

Because Bình and Chi both have 90 points, `ROW_NUMBER()` **must** assign 2 to one and 3 to the other. Who comes first depends on **all expressions in the window's `ORDER BY`**.

If you write only:

```sql
ROW_NUMBER() OVER (
    PARTITION BY region
    ORDER BY score DESC
)
```

SQL leaves the order between Bình and Chi unspecified; they can receive `row_no` 2 or 3 in a non-guaranteed order. Storage layout, insertion order, or a previous run's output **do not substitute for a tiebreaker**.

Since our table has the unique primary key `participant_id`, we add:

```sql
ORDER BY score DESC, participant_id ASC
```

When scores are equal, the smaller ID comes first: Bình (102) gets `row_no=2`, Chi (103) gets `row_no=3`.

### 4.2. When is `ROW_NUMBER` appropriate?

- Picking **exactly one representative row** per group according to a priority rule.
- Fetching **at most N rows** per group.
- Numbering display rows in a deterministically sorted list.
- Processing multiple versions of a record and keeping one latest row (once tie-breaking for identical timestamps is defined).

If the business rule requires two tied participants **to share the same rank**, `ROW_NUMBER()` is not the right competition rank; it only reports **position after tie-breaking**.

### 4.3. `ROW_NUMBER` is not a permanent primary key

`row_no` is recomputed **from the current query's row set and ordering**. If a new participant joins, a score changes, or the `WHERE` filter differs, a person's number can change. Do not store `row_no` as a stable identifier in place of `participant_id`.

## 5. `RANK()`: competition ranking with gaps

`RANK()` assigns the same rank to rows that share **identical sort values in that window's `ORDER BY`**.

```sql
SELECT
    participant_id,
    full_name,
    region,
    score,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS rank_no
FROM rank_lab_scores
ORDER BY region, score DESC, participant_id;
```

In `North`:

```text
An            100 pts → rank 1
Bình, Chi      90 pts → tied rank 2
Dũng, Hà, Hòa  80 pts → tied rank 4
Lan            70 pts → rank 7
```

Why is the rank after two people tied at 2 equal to **4**? Because:

- Rank 1 is occupied by 1 person.
- Positions 2 and 3 are occupied by **two people tied at rank 2**.
- The next person sits at position 4, receiving `RANK=4`.

Similarly, three people tied at rank 4 occupy positions 4, 5, and 6; the next person is rank 7.

### 5.1. Thinking in terms of preceding rows

With descending score order:

\[
\operatorname{RANK}(x)
=1+\#\{\text{rows in the same partition with a score greater than }x\text{'s score}\}.
\]

In `North`, ahead of the 80-point participants are three people with higher scores (100, 90, 90), so their rank is **1+3=4**.

This formula describes sorting **solely by score**. If `ORDER BY` has multiple expressions, "ahead" must compare **the entire sort key tuple**, not score alone.

### 5.2. When is `RANK` appropriate?

- Competition leaderboards: two people with identical performance share the same rank.
- Reports where rank numbers reflect **how many people already occupy earlier positions**.
- Fetching participants in the **top N competition positions**, accepting that ties can vary the result row count.

**Do not** use `RANK()` if the report requires consecutive rank levels 1, 2, 3 regardless of how many people tie; that case is `DENSE_RANK()`.

## 6. `DENSE_RANK()`: ties without skipping rank numbers

`DENSE_RANK()` also assigns the same rank when sort keys match, but the rank number **increments by exactly 1 whenever moving to a new key level**.

```sql
SELECT
    participant_id,
    full_name,
    region,
    score,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS dense_rank_no
FROM rank_lab_scores
ORDER BY region, score DESC, participant_id;
```

In `North`:

```text
Distinct scores: 100 → 90 → 80 → 70
DENSE_RANK:        1 →  2 →  3 →  4
```

Everyone with 90 points shares rank 2. Everyone with 80 points shares rank 3. Lan with 70 points gets rank 4, not rank 7 as in `RANK`.

### 6.1. Thinking in terms of distinct score levels

With descending score order:

\[
\operatorname{DENSE\_RANK}(x)
=1+\#\{\text{distinct score levels greater than }x\text{'s score}\}.
\]

Before 80, there are **two distinct score levels** (100 and 90), so 80 gets `DENSE_RANK=3`, even though **three people** scored above 80.

### 6.2. When is `DENSE_RANK` appropriate?

- Listing the **three highest score tiers** and retrieving everyone at those tiers.
- Reports that group into consecutive rank tiers without gaps: tier 1, tier 2, tier 3…
- Categorizing by ordered distinct values without needing ranks to reflect the headcount ahead.

Do not assume `DENSE_RANK=3` always means "the third-place individual": in `North`, dense rank 3 contains **three 80-point people**, sitting in row positions 4–6.

## 7. Comparing all three functions across both regions

Combined query:

```sql
SELECT
    region,
    participant_id,
    full_name,
    score,
    ROW_NUMBER() OVER (
        PARTITION BY region
        ORDER BY score DESC, participant_id ASC
    ) AS row_no,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS competition_rank,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS dense_rank_no
FROM rank_lab_scores
ORDER BY region, score DESC, participant_id ASC;
```

Expected output:

| Region | ID | Score | `row_no` | `competition_rank` | `dense_rank_no` |
|---|---|---:|---:|---:|---:|
| North | 101 | 100 | 1 | 1 | 1 |
| North | 102 | 90 | 2 | 2 | 2 |
| North | 103 | 90 | 3 | 2 | 2 |
| North | 104 | 80 | 4 | 4 | 3 |
| North | 105 | 80 | 5 | 4 | 3 |
| North | 106 | 80 | 6 | 4 | 3 |
| North | 107 | 70 | 7 | 7 | 4 |
| South | 201 | 95 | 1 | 1 | 1 |
| South | 202 | 95 | 2 | 1 | 1 |
| South | 203 | 85 | 3 | 3 | 2 |
| South | 204 | 70 | 4 | 4 | 3 |
| South | 205 | 70 | 5 | 4 | 3 |
| South | 206 | 60 | 6 | 6 | 4 |

`South` provides an extra example: **two people tie for first**, so the 85-point participant receives `RANK=3` instead of 2. `DENSE_RANK` treats 95 as tier 1, 85 as tier 2, 70 as tier 3, and 60 as tier 4.

### 7.1. Relationship between the values

Within a partition with a deterministic total ordering across all rows:

- `ROW_NUMBER()` increases by **1 for each row**.
- `RANK()` increases by **the row count of the previous tied group**.
- `DENSE_RANK()` increases by **1 for each distinct tied group**.

Thus, on rankings like this example:

```text
DENSE_RANK <= RANK <= ROW_NUMBER
```

When there are no ties at all on the sort keys used by `RANK` and `DENSE_RANK`, all three produce the same sequence 1,2,3,… provided they share the **same total order**.

### 7.2. The label alone does not define the business rule

One product may define "Top 3" as **three people**, a competition may define "Top 3" as **top three competition rank positions**, and an analytics report may define "Top 3" as **three distinct score tiers**. The three requirements produce different row counts. Nail down the exact meaning before choosing `ROW_NUMBER`, `RANK`, or `DENSE_RANK`.

## 8. Which expressions actually determine a tie?

In `RANK()` and `DENSE_RANK()`, two rows are considered **tied** when they belong to **the same partition** and the values of **every `ORDER BY` expression inside `OVER`** are equal under the database's sorting rules.

Example:

```sql
RANK() OVER (
    PARTITION BY region
    ORDER BY score DESC
)
```

Only checks score. Bình and Chi both have 90 points, so they tie.

However, if you add achievement time:

```sql
RANK() OVER (
    PARTITION BY region
    ORDER BY score DESC, achieved_at ASC
)
```

the new rule becomes **"higher score first; if tied on score, earlier timestamp first"**. Chi scored 90 at `2026-06-02 10:00`, and Bình scored 90 at `11:00`; they **no longer tie under the new key pair**.

Meanwhile, Dũng and Hà both scored 80 at the exact same timestamp `2026-06-03 08:00`, so they still tie when using only `score` and `achieved_at`.

### 8.1. Three distinct levels of decision

Distinguish between:

1. **Performance definition:** use `score` to rank; everyone with equal score is officially tied.
2. **Performance tie-breaking rule:** add `achieved_at` to decide who ranks higher when scores match; this **changes the definition of a tie**.
3. **Display order within a tied group:** keep `RANK() OVER (ORDER BY score DESC)` while sorting by `score DESC, achieved_at ASC, participant_id ASC` in the **outermost `ORDER BY`**. Ties are preserved, yet display ordering among tied participants becomes deterministic.

Example satisfying the third case:

```sql
SELECT
    participant_id,
    full_name,
    region,
    score,
    achieved_at,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS official_rank
FROM rank_lab_scores
ORDER BY region, score DESC, achieved_at ASC, participant_id ASC;
```

**Key takeaway:** do not blindly add `participant_id` to `RANK() OVER (ORDER BY ...)` just to stabilize display order if policy requires **preserving ties on score**.

### 8.2. Why does `RANK` turn into row-by-row numbering if you add a unique ID?

```sql
RANK() OVER (
    PARTITION BY region
    ORDER BY score DESC, participant_id ASC
)
```

Because `participant_id` is **unique** per row, no two rows are ever equal across the **entire key tuple** `(score, participant_id)`. Every tie group shrinks to **one row**. In our sample table, this `RANK()` produces `1,2,3,...` identical to `ROW_NUMBER()` over the same keys.

That is valid only if the competition genuinely uses ID as an **official ranking criterion**, but is usually wrong when tied scorers are supposed to share a rank.

## 9. Fetching Top-N: by row count, competition rank, or score tier?

This is the most important application of the three functions.

### 9.1. Top 3 **people** per region — `ROW_NUMBER()`

Requirement: "Select **at most three people** per region. On tied scores, smaller ID comes first."

```sql
WITH numbered AS (
    SELECT
        participant_id,
        full_name,
        region,
        score,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY score DESC, participant_id ASC
        ) AS row_no
    FROM rank_lab_scores
)
SELECT participant_id, full_name, region, score, row_no
FROM numbered
WHERE row_no <= 3
ORDER BY region, row_no;
```

Result:

```text
North: 101 (An), 102 (Bình), 103 (Chi)
South: 201 (Mai), 202 (Nam), 203 (Oanh)
```

Each region has **exactly three rows** because both have at least three participants. If a region had only two people, `row_no <= 3` would return two rows without fabricating empty rows.

### 9.2. Top 3 **competition positions** — `RANK()`

Requirement: "Fetch everyone with **competition rank 1 through 3** by score, including ties."

```sql
WITH ranked AS (
    SELECT
        participant_id,
        full_name,
        region,
        score,
        RANK() OVER (
            PARTITION BY region
            ORDER BY score DESC
        ) AS rank_no
    FROM rank_lab_scores
)
SELECT participant_id, full_name, region, score, rank_no
FROM ranked
WHERE rank_no <= 3
ORDER BY region, score DESC, participant_id;
```

In our sample table:

- `North`: An rank 1; Bình and Chi tied at rank 2. **Nobody holds rank 3**, so **3 people** are returned.
- `South`: Mai and Nam tied at rank 1; Oanh rank 3. **3 people** are returned.

If filtering `rank_no <= 2`, `North` returns **3 people** (1,2,2), while `South` returns **2 people** (1,1). **Row count does not necessarily equal N.**

### 9.3. Top 3 **score tiers** — `DENSE_RANK()`

Requirement: "Fetch everyone belonging to the **three highest score tiers** in each region."

```sql
WITH ranked AS (
    SELECT
        participant_id,
        full_name,
        region,
        score,
        DENSE_RANK() OVER (
            PARTITION BY region
            ORDER BY score DESC
        ) AS dense_no
    FROM rank_lab_scores
)
SELECT participant_id, full_name, region, score, dense_no
FROM ranked
WHERE dense_no <= 3
ORDER BY region, score DESC, participant_id;
```

Result:

```text
North: 101, 102, 103, 104, 105, 106
       (score tiers 100, 90, 80 → 6 people)

South: 201, 202, 203, 204, 205
       (score tiers 95, 85, 70 → 5 people)
```

Because each score tier can contain multiple people, the row count is often **greater than three**.

### 9.4. Quick selection table

| Actual requirement | Function | Ties allowed? | Can row count exceed N? |
|---|---|---|---|
| "At most 3 people per region" | `ROW_NUMBER() <= 3` | Breaks ties to pick rows | No |
| "Everyone with competition rank ≤ 3" | `RANK() <= 3` | Yes, skips ranks when needed | Yes |
| "Everyone in top 3 score tiers" | `DENSE_RANK() <= 3` | Yes, does not skip rank tiers | Yes |

**Never put "Top 3" in an API spec without defining it.** Clarify whether it means three rows, three competition rank slots, or three distinct value tiers.

## 10. `FETCH FIRST ... WITH TIES` and its relation to ranking

PostgreSQL supports the clause:

```sql
SELECT participant_id, full_name, score
FROM rank_lab_scores
WHERE region = 'North'
ORDER BY score DESC
FETCH FIRST 2 ROWS WITH TIES;
```

Meaning: fetch the top two **rows** in the sort order, **plus any additional rows whose `ORDER BY` keys match the last selected row**.

For `North`, the first two rows have scores 100 and 90; the third person also has 90, so the result is:

```text
An (100), Bình (90), Chi (90)
```

Three people are returned even though the limit says **2 ROWS**, because `WITH TIES` expands the tied group at the **row-count boundary**.

### 10.1. `WITH TIES` is not the same as `DENSE_RANK <= N`

For `North`, `FETCH FIRST 2 ROWS WITH TIES` returns scores 100 and 90. `DENSE_RANK <= 2` also returns those scores **in this specific example**, but the two mechanisms are not identical.

For instance, take the top 3 rows of `North`: those three rows have scores 100, 90, 90, so `FETCH FIRST 3 ROWS WITH TIES` still returns only **three people**. Meanwhile, `DENSE_RANK <= 3` reaches the 80-point tier and returns **six people**.

`WITH TIES` expands the **peer group of the N-th row**, whereas `DENSE_RANK <= N` selects **N distinct value groups**.

### 10.2. Watch out for tiebreakers

```sql
-- Every (score, participant_id) tuple is unique,
-- so there are no ties under this ORDER BY.
SELECT participant_id, full_name, score
FROM rank_lab_scores
WHERE region = 'North'
ORDER BY score DESC, participant_id ASC
FETCH FIRST 2 ROWS WITH TIES;
```

This query returns only two people, An and Bình, **excluding Chi**, because Chi differs from Bình on `participant_id`. Even though their scores match, the two rows **do not share the entire `ORDER BY` key tuple**.

This is another reason to separate **business score ties** from **display tiebreakers**. To preserve score ties at the boundary, compute `RANK()` by score, filter in a CTE, and apply `ORDER BY score DESC, participant_id ASC` outside.

`FETCH FIRST ... WITH TIES` is useful for the **entire result set after `WHERE`**. When you need "top-N **per region**", window functions with `PARTITION BY` are usually much more convenient.

## 11. Why can't you put window functions directly in `WHERE`?

Beginners often try:

```sql
-- Invalid in PostgreSQL:
SELECT participant_id, region, score
FROM rank_lab_scores
WHERE ROW_NUMBER() OVER (
    PARTITION BY region
    ORDER BY score DESC
) <= 3;
```

In SQL, `WHERE` filters **source rows** before same-level window functions are evaluated. Therefore, PostgreSQL does not allow window functions directly inside `WHERE`; likewise, you cannot place them directly in a same-level `HAVING` clause.

The standard pattern is **compute in an inner query level, filter in the outer level**:

```sql
WITH numbered AS (
    SELECT
        participant_id,
        region,
        score,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY score DESC, participant_id ASC
        ) AS row_no
    FROM rank_lab_scores
)
SELECT *
FROM numbered
WHERE row_no <= 3
ORDER BY region, row_no;
```

Or using a subquery in `FROM`:

```sql
SELECT x.participant_id, x.region, x.score, x.row_no
FROM (
    SELECT
        participant_id,
        region,
        score,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY score DESC, participant_id ASC
        ) AS row_no
    FROM rank_lab_scores
) AS x
WHERE x.row_no <= 3
ORDER BY x.region, x.row_no;
```

Both follow the same rule: **compute the rank first in an intermediate result, then filter by that rank in the outer query**.

Some other DBMSs provide a `QUALIFY` clause to filter on window functions in the same query block, but **PostgreSQL does not support `QUALIFY`** in standard syntax. When writing portable SQL, CTEs or derived subqueries are the standard idiom.

## 12. Filtering before vs after ranking can produce different results

This is a critical semantic point.

### 12.1. Filtering before computing ranks

Requirement: "Consider only participants **scoring below 95**, then rank them within each region."

```sql
SELECT
    participant_id,
    region,
    score,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS rank_within_filtered_people
FROM rank_lab_scores
WHERE score < 95
ORDER BY region, score DESC, participant_id;
```

`WHERE score < 95` runs before the window receives data:

- `North`: An (100) is excluded; Bình and Chi (90) become **tied for 1st**.
- `South`: Mai and Nam (95) are excluded; Oanh (85) becomes **1st**.

### 12.2. Ranking everyone first, then filtering

Different requirement: "Rank everyone in each region, then **display** only those scoring below 95 while keeping their **original rank**."

```sql
WITH complete_ranking AS (
    SELECT
        participant_id,
        region,
        score,
        RANK() OVER (
            PARTITION BY region
            ORDER BY score DESC
        ) AS original_rank
    FROM rank_lab_scores
)
SELECT participant_id, region, score, original_rank
FROM complete_ranking
WHERE score < 95
ORDER BY region, score DESC, participant_id;
```

Now:

- Bình and Chi remain **tied for 2nd** in North, because An participated during rank computation.
- Oanh remains **3rd** in South, because Mai and Nam tied for 1st were counted.

**Both queries use the exact same `score < 95` predicate, yet answer different questions**: "rank within the filtered group" vs "filter the display of the original leaderboard".

If an application has an "active users only" filter, you must decide whether deactivated users still count toward other people's ranks. Where you place `WHERE` encodes that decision.

## 13. `PARTITION BY` is not `GROUP BY`

Both syntaxes involve "groups", yet their results differ in **granularity** (*grain*).

### 13.1. `GROUP BY`: collapses into one row per group

```sql
SELECT
    region,
    COUNT(*) AS participant_count,
    MAX(score) AS highest_score
FROM rank_lab_scores
GROUP BY region
ORDER BY region;
```

The result has only **two rows**: one for `North` and one for `South`.

### 13.2. `PARTITION BY` in a window function: keeps one row per person

```sql
SELECT
    participant_id,
    region,
    score,
    COUNT(*) OVER (
        PARTITION BY region
    ) AS people_in_region,
    MAX(score) OVER (
        PARTITION BY region
    ) AS highest_score_in_region,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS region_rank
FROM rank_lab_scores
ORDER BY region, score DESC, participant_id;
```

The result still has **13 rows**, because every participant remains present. `people_in_region` is 7 for North and 6 for South, repeated on every row of the corresponding partition.

```text
GROUP BY region:
    13 input rows → 2 summary rows

Window PARTITION BY region:
    13 input rows → 13 rows + regional analytical values
```

Hence, `RANK()` is useful when you need to rank **individuals** within groups without collapsing everyone into a single row.

### 13.3. When you need to rank groups after aggregation

For example, to rank **regions** by participant count, aggregate by region first and then apply a window function to the aggregated result:

```sql
WITH region_counts AS (
    SELECT
        region,
        COUNT(*) AS participant_count
    FROM rank_lab_scores
    GROUP BY region
)
SELECT
    region,
    participant_count,
    RANK() OVER (
        ORDER BY participant_count DESC
    ) AS region_rank
FROM region_counts
ORDER BY region_rank, region;
```

Result: North has 7 people (rank 1); South has 6 people (rank 2). When ranking groups, **each input row to the window is now a region**, not an individual person.

## 14. Ties across multiple criteria

In some leaderboards, performance is decided by **multiple criteria**, for example:

1. Higher score first.
2. On equal score, earlier achievement timestamp first.
3. If both score and timestamp match, the two participants officially tie.

Then:

```sql
SELECT
    participant_id,
    full_name,
    region,
    score,
    achieved_at,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC, achieved_at ASC
    ) AS official_rank,
    DENSE_RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC, achieved_at ASC
    ) AS official_dense_rank
FROM rank_lab_scores
ORDER BY region, score DESC, achieved_at ASC, participant_id ASC;
```

For North:

- An (100 points) ranks first.
- Chi scored 90 at 10:00, ahead of Bình who scored 90 at 11:00, so they **do not tie** once timestamp is a ranking criterion.
- Dũng and Hà both scored 80 at 08:00 on June 3, so they **still tie**.
- Hòa scored 80 a day later, so she does not tie with Dũng and Hà if timestamp is part of the ranking rules.

### 14.1. The final display order should still be deterministic

If two people tie on both score and timestamp, `RANK` still returns the same rank. To prevent the list from shuffling rows arbitrarily on display, you can add a unique ID **to the outermost `ORDER BY`**:

```sql
ORDER BY region, score DESC, achieved_at ASC, participant_id ASC
```

This stabilizes **presentation order** without altering the tie criteria inside `RANK() OVER (...)`.

### 14.2. Tie definitions must be explicitly documented

Saying "tied on score" is ambiguous if the rules also consider completion time, correct answers, error counts, attempts, or secondary metrics. In production reporting systems:

- Document the exact `ORDER BY` expressions used to **distinguish official ranks**.
- Include only secondary criteria that genuinely belong to the **ranking rules**.
- Place unique keys in the **outer `ORDER BY`** when deterministic display is needed while preserving official ties.

## 15. `NULL` in ranking scores

Our practice table defines `score NOT NULL`, so the main examples contain no missing scores. Real data, however, may include participants who have not finished an exam, stored as `NULL`.

In PostgreSQL, default sort ordering is typically:

- `ASC`: `NULL`s last unless specified otherwise.
- `DESC`: `NULL`s first unless specified otherwise.

If participants with undetermined scores **must not rank ahead of participants with actual scores**, write explicitly:

```sql
ORDER BY score DESC NULLS LAST
```

### 15.1. Example with `NULL` scores using a `VALUES` CTE

```sql
WITH sample(participant_id, score) AS (
    VALUES
        (1, 100::INTEGER),
        (2, NULL::INTEGER),
        (3, NULL::INTEGER),
        (4, 80::INTEGER)
)
SELECT
    participant_id,
    score,
    ROW_NUMBER() OVER (
        ORDER BY score DESC NULLS LAST, participant_id ASC
    ) AS row_no,
    RANK() OVER (
        ORDER BY score DESC NULLS LAST
    ) AS rank_no,
    DENSE_RANK() OVER (
        ORDER BY score DESC NULLS LAST
    ) AS dense_no
FROM sample
ORDER BY score DESC NULLS LAST, participant_id;
```

Result:

| participant_id | score | `row_no` | `rank_no` | `dense_no` |
|---:|---:|---:|---:|---:|
| 1 | 100 | 1 | 1 | 1 |
| 4 | 80 | 2 | 2 | 2 |
| 2 | `NULL` | 3 | 3 | 3 |
| 3 | `NULL` | 4 | 3 | 3 |

The two `NULL`-score rows belong to the same **tie group on the sort key** for `RANK`/`DENSE_RANK`, even though in regular comparisons `NULL = NULL` does not yield `TRUE`.

### 15.2. Missing-score policy is a business decision

There are at least three options:

1. **Exclude unscored participants before ranking:** `WHERE score IS NOT NULL`.
2. **Keep them and rank them last:** `ORDER BY score DESC NULLS LAST`.
3. **Separate status groups:** create a `CASE` classification or apply a dedicated display rule for ineligible participants.

Do not arbitrarily use `COALESCE(score, 0)` if a **valid 0 score** differs from **no score recorded**. If a conversion rule is used, confirm it with the business domain.

### 15.3. Portability across DBMSs

`NULLS FIRST`/`NULLS LAST` does not have identical syntax support across all DBMSs. A `CASE` expression can explicitly position the `NULL` group when needed:

```sql
ORDER BY
    CASE WHEN score IS NULL THEN 1 ELSE 0 END ASC,
    score DESC
```

If used **inside `RANK`**, this expression becomes part of the key determining tie groups. If used only for presentation, put it in the outermost `ORDER BY` as intended.

## 16. Difference between "tied" and "duplicate data"

Suppose two people have `score = 90`. They are **tied** if the rule considers only score. Yet they remain **two distinct records** because their `participant_id`s differ.

Do not confuse:

- `DISTINCT`: removes duplicate rows across the selected columns.
- `GROUP BY`: collapses multiple rows into one row per group.
- `RANK`: **keeps every row intact**, merely assigning the same rank value to tied rows.

Example:

```sql
SELECT DISTINCT region, score
FROM rank_lab_scores
ORDER BY region, score DESC;
```

This query keeps only **one row per score level within each region**. North has 4 score levels; individuals with the same score are collapsed out of the output.

In contrast:

```sql
SELECT
    participant_id,
    region,
    score,
    DENSE_RANK() OVER (
        PARTITION BY region ORDER BY score DESC
    ) AS dense_no
FROM rank_lab_scores
ORDER BY region, score DESC, participant_id;
```

still returns **all 13 people**, each carrying their corresponding rank.

### 16.1. When `GROUP BY` changes the ranking rule

```sql
WITH score_levels AS (
    SELECT
        region,
        score,
        COUNT(*) AS people_at_score
    FROM rank_lab_scores
    GROUP BY region, score
)
SELECT
    region,
    score,
    people_at_score,
    RANK() OVER (
        PARTITION BY region ORDER BY score DESC
    ) AS level_rank
FROM score_levels
ORDER BY region, score DESC;
```

In `score_levels`, **each score tier has only one row**, so `RANK()` evaluated on this result numbers the **score tiers** consecutively 1, 2, 3, 4. It is no longer the competition leaderboard of 13 people. Pre-aggregation **changed the granularity** of the window function's input.

That is why you must verify whether each input row to `RANK()` represents **a person**, **an order**, or **an aggregated group** before interpreting the rank numbers.

## 17. Picking the latest representative record with `ROW_NUMBER()`

These three functions are not only for competitions. In business systems, an entity may have many history records and we need **the single latest record per entity**.

Suppose we have a table:

```text
customer_status_history(
    history_id      -- primary key, unique
    customer_id
    status
    changed_at      -- timestamp of change
)
```

To pick **each customer's single latest status**:

```sql
WITH latest_status AS (
    SELECT
        history_id,
        customer_id,
        status,
        changed_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY changed_at DESC, history_id DESC
        ) AS rn
    FROM customer_status_history
)
SELECT customer_id, status, changed_at, history_id
FROM latest_status
WHERE rn = 1
ORDER BY customer_id;
```

- `PARTITION BY customer_id`: evaluates each customer independently.
- `changed_at DESC`: most recent record first.
- `history_id DESC`: if two records share a timestamp, the larger ID is chosen per this example's rule.
- `WHERE rn = 1`: keeps **only one record** per customer.

### 17.1. Using `RANK() = 1` can return multiple rows per customer

```sql
RANK() OVER (
    PARTITION BY customer_id
    ORDER BY changed_at DESC
)
```

When two history entries for a customer share the same latest `changed_at`, both receive rank 1; `WHERE rank_no = 1` returns **two rows** for that customer. That is right if the business wants **all records tied at the latest timestamp**, but wrong if the API demands **strictly one record**.

### 17.2. ID is a tiebreaker, not necessarily the business event time

A larger `history_id` does not automatically prove an event occurred later if data was backfilled or IDs were generated by another mechanism. The rule `changed_at DESC, history_id DESC` simply ensures a **deterministic choice when timestamps match**. If the product needs tie-breaking by true source event sequence, store and use an appropriate business sequence key.

## 18. Ranking over aggregates: salesperson revenue example

A very common requirement: "Rank salespeople by **total paid revenue** within each region."

Suppose there is a table:

```text
sales_orders(
    order_id,
    salesperson_id,
    region,
    total_amount,
    status
)
```

Because each salesperson has many orders, we must **aggregate to strictly one row per salesperson–region before ranking**:

```sql
WITH salesperson_totals AS (
    SELECT
        region,
        salesperson_id,
        SUM(total_amount) AS paid_revenue
    FROM sales_orders
    WHERE status = 'PAID'
    GROUP BY region, salesperson_id
),
ranked_salespeople AS (
    SELECT
        region,
        salesperson_id,
        paid_revenue,
        RANK() OVER (
            PARTITION BY region
            ORDER BY paid_revenue DESC
        ) AS revenue_rank,
        DENSE_RANK() OVER (
            PARTITION BY region
            ORDER BY paid_revenue DESC
        ) AS revenue_dense_rank
    FROM salesperson_totals
)
SELECT *
FROM ranked_salespeople
ORDER BY region, paid_revenue DESC, salesperson_id ASC;
```

`RANK` now ranks **salespeople by revenue**, rather than ranking individual **orders**. If two salespeople share the same total revenue, they tie when the rule looks only at total revenue.

### 18.1. Mistake: ranking orders and mistaking it for salesperson rank

```sql
-- Wrong granularity if the task asks for ranking by each salesperson's total revenue:
SELECT
    salesperson_id,
    total_amount,
    RANK() OVER (ORDER BY total_amount DESC) AS rank_no
FROM sales_orders;
```

This query ranks **individual order rows** by order amount, not salespeople by total revenue. The SQL is valid, yet answers **a different question**.

### 18.2. Ranking salespeople across multiple metrics

A rule might be:

1. Total revenue descending.
2. When revenue ties, order count ascending or descending per policy.
3. When both metrics match, the two salespeople still tie.

In that case, put **the metrics that actually belong to the rule** inside `RANK() OVER (ORDER BY ...)`. Add `salesperson_id` only in the outermost `ORDER BY` for stable display if business ties must still be preserved.

## 19. Ties when sorting strings, timestamps, or floating-point numbers

### 19.1. Scores with decimal places

With a `NUMERIC(8,2)` column, two scores `90.00` and `90.00` are equal. However, if the source is `DOUBLE PRECISION`, two values both formatted as "90.00" can still differ in hidden trailing digits. `RANK` only treats rows as tied when the **sort expression values are genuinely equal** under the database's comparison semantics.

If the scoring rules specify rounding to two decimals before ranking, choose an explicit expression:

```sql
RANK() OVER (
    PARTITION BY region
    ORDER BY ROUND(score, 2) DESC
)
```

In PostgreSQL, this works directly on `NUMERIC`. On floating-point types, `ROUND` availability and signature may require deliberate casting. **Rounding changes the definition of a tie**: apply it only when the grading rules demand it, never to hide arbitrary floating-point noise.

### 19.2. Ranking by timestamp

```sql
ROW_NUMBER() OVER (
    PARTITION BY customer_id
    ORDER BY created_at DESC, event_id DESC
)
```

Here two events sharing `created_at` still need a tiebreaker if a deterministic representative record is required. Even microsecond-precision timestamps are **not guaranteed unique**.

If the requirement recognizes **all events at the same timestamp as tied**, use `RANK() OVER (ORDER BY created_at DESC)` and sort by ID outside for display.

### 19.3. Ranking by string and collation

```sql
RANK() OVER (
    PARTITION BY department
    ORDER BY full_name ASC
)
```

Text ordering can be affected by **collation**: case sensitivity, diacritics, and locale comparison rules. If names or codes sort differently across environments, tie groups or display positions can differ. Use canonical business key columns, explicit collations, and clear normalization policies when cross-system precision matters.

## 20. Tie group boundaries and output row counts

The general behavior of the three functions can be seen across tie groups of varying sizes.

Suppose a partition has four score levels:

```text
Tier 1: 1 person
Tier 2: 2 people
Tier 3: 3 people
Tier 4: 1 person
```

The `RANK` values for each tier:

```text
Tier 1: RANK = 1
Tier 2: RANK = 1 + 1 = 2
Tier 3: RANK = 1 + 1 + 2 = 4
Tier 4: RANK = 1 + 1 + 2 + 3 = 7
```

Meanwhile, `DENSE_RANK` is always 1, 2, 3, 4 for the four tiers.

### 20.1. `RANK <= N` may have no row with rank equal to N

In North, ranks `1`, `2`, `4`, `7` exist, while **ranks `3`, `5`, `6` do not exist**. The condition:

```sql
WHERE rank_no <= 3
```

is still completely valid even when nobody holds rank 3. It selects the existing **top competition slots**.

### 20.2. `DENSE_RANK <= N` does not cap the headcount

If a single score tier has thousands of people, `DENSE_RANK <= 3` can return thousands of rows. Never use it to enforce a hard maximum of N records in an API or UI.

### 20.3. `ROW_NUMBER <= N` needs a selection rule for ties

With a hard limit of N rows, if row N and row N+1 tie on score, one person is kept and the other is dropped. When prizes or legal standing are at stake, leaving that choice to query-plan whim is unfair. **Define the tie-breaking rule upfront** rather than letting the database pick arbitrarily.

## 21. Pagination and deterministic ordering

Window functions can number rows for pagination:

```sql
WITH numbered AS (
    SELECT
        participant_id,
        region,
        score,
        ROW_NUMBER() OVER (
            PARTITION BY region
            ORDER BY score DESC, participant_id ASC
        ) AS row_no
    FROM rank_lab_scores
)
SELECT participant_id, region, score, row_no
FROM numbered
WHERE region = 'North'
  AND row_no BETWEEN 4 AND 6
ORDER BY row_no;
```

The result is Dũng (4), Hà (5), Hòa (6), i.e., **rows 4 through 6 of the North leaderboard**.

However, `ROW_NUMBER` does not by itself prevent users from seeing duplicate or skipped rows across pages fetched **at different times** if participants are added or scores change between requests.

- An `ORDER BY` with a **unique tiebreaker** makes the order **deterministic for a single data snapshot**.
- Mutating data can shift existing participants' row numbers on subsequent queries.
- When paginating large, continuously changing tables, consider **keyset pagination**, snapshots, or explicit data-versioning constraints.

Do not treat `ROW_NUMBER` as a durable cursor independent of data changes.

## 22. Performance and reading execution plans

`ROW_NUMBER`, `RANK`, and `DENSE_RANK` typically require data to be organized by partition and sort keys. On large datasets, this cost can be significant.

### 22.1. Sorting on suitable keys

Example:

```sql
SELECT
    participant_id,
    region,
    score,
    ROW_NUMBER() OVER (
        PARTITION BY region
        ORDER BY score DESC, participant_id ASC
    ) AS rn
FROM rank_lab_scores;
```

On a large table frequently queried with this pattern, you might consider an index:

```sql
CREATE INDEX idx_rank_lab_region_score_id
ON rank_lab_scores (region, score DESC, participant_id ASC);
```

An index can help the optimizer when filter predicates and ordering align, though it **does not guarantee** every window query avoids sorting or uses the index. Evaluate based on table size, statistics, selectivity, and the execution plan.

### 22.2. Multiple windows with different keys

In our full example, `ROW_NUMBER()` uses `(score DESC, participant_id ASC)` while `RANK()` uses `(score DESC)`. The optimizer may have to process different sort keys; execution details depend on the PostgreSQL version and plan.

Never change `RANK() OVER (ORDER BY score DESC)` to `RANK() OVER (ORDER BY score DESC, participant_id ASC)` merely hoping to share a sort if doing so **breaks official ties**. Correct semantics first, optimization second.

### 22.3. Inspecting `EXPLAIN`

```sql
EXPLAIN
SELECT
    participant_id,
    RANK() OVER (
        PARTITION BY region
        ORDER BY score DESC
    ) AS rank_no
FROM rank_lab_scores;
```

In PostgreSQL, the plan may contain `Sort`, `WindowAgg`, index scans, or sequential scans depending on the data. Do not assume "window functions always loop person by person" from an algorithmic mental model; SQL describes the computation, and the optimizer chooses the strategy.

### 22.4. Filter inputs when business logic permits

If you only rank eligible participants, you can filter `WHERE is_eligible = TRUE` (if a real schema has that column) before the window computes ranks. Yet as Section 12 showed, **filtering before vs after ranking changes rank numbers**. Do not apply a "filter as early as possible" trick if it alters the report's meaning.

## 23. Differences when migrating to other DBMSs

`ROW_NUMBER()`, `RANK()`, and `DENSE_RANK()` are standard window functions in modern SQL and are supported by PostgreSQL, SQL Server, MySQL 8+, Oracle, and many other engines. Still, note the following:

| Aspect | Migration notes |
|---|---|
| `OVER (PARTITION BY ... ORDER BY ...)` | Core is widely supported; type names and auxiliary syntax may differ |
| `NULLS FIRST` / `NULLS LAST` | Not every DBMS supports PostgreSQL's syntax |
| `FETCH ... WITH TIES` | Support and syntax for top-N with ties vary |
| `QUALIFY` | Available in some engines; PostgreSQL typically uses CTEs/subqueries |
| `ORDER BY` with collation | Text ordering and equality groups can differ |
| Indexes and optimizers | The same SQL can yield different plans across engines |
| Numeric types and rounding | Score comparisons require matching types and precision |

For example, in SQL Server you often see `TOP (n) WITH TIES`; in PostgreSQL you can use `FETCH FIRST n ROWS WITH TIES`. When you need top-N **per `region`**, however, `ROW_NUMBER`/`RANK` with `PARTITION BY` remains the common design pattern.

**Do not assume version support:** older DBMS releases may lack full window function support. When deploying, check the documentation for the exact version in production.

## 24. Common errors and how to fix them

| Misconception or query | Why is it wrong or incomplete? | Fix |
|---|---|---|
| Using `ROW_NUMBER` to treat tied scorers as equal rank | `ROW_NUMBER` always assigns distinct numbers to every row | Use `RANK` or `DENSE_RANK` per the rules |
| Thinking `RANK` always produces gapless 1,2,3 | `RANK` skips numbers after ties | Use `DENSE_RANK` if consecutive rank tiers are wanted |
| Thinking `DENSE_RANK <= 3` returns at most 3 rows | Each tier can contain multiple people | Use `ROW_NUMBER <= 3` if a hard row cap is required |
| Thinking `RANK <= 3` guarantees someone holds rank 3 | Ties can skip rank numbers | Understand competition ranking with gaps |
| `ROW_NUMBER OVER (ORDER BY score DESC)` without a tiebreaker | Order among tied scorers is non-deterministic | Add a unique ID or business rule inside `ROW_NUMBER` |
| Adding ID to `RANK OVER` just for stable display | A unique ID breaks score ties | Keep `RANK` on score; put ID in the outer `ORDER BY` |
| Omitting `PARTITION BY region` when regional ranks are wanted | Computes global rank instead of per-region rank | Add `PARTITION BY region` |
| Thinking `PARTITION BY` collapses rows like `GROUP BY` | Windows preserve every row | Use `GROUP BY` if one row per group is desired |
| Writing `WHERE RANK() OVER (...) <= 3` | Window functions cannot appear directly in same-level `WHERE` in PostgreSQL | Compute in a CTE or subquery, then filter |
| Filtering people before the window when wanting original ranks | Alters the ranked set, changing rank numbers | Rank first, filter display rows afterward |
| Forgetting `NULLS LAST` with `ORDER BY score DESC` | PostgreSQL may place `NULL` scores ahead of real scores | Define missing-score policy and write it explicitly |
| Using `FETCH ... WITH TIES` with a unique ID in `ORDER BY` | Keys no longer match at the boundary, so ties are not expanded | Sort only by score when tying on score, or use `RANK` |
| Ranking individual orders when wanting salesperson rank | Wrong input granularity | Aggregate by salesperson first, then rank |
| Row numbers shifting between page loads | Underlying data or scores changed | Use snapshots/keyset pagination as needed |
| Using `FLOAT` scores and expecting equal displayed values to tie | Underlying values can differ in hidden decimals | Specify precision, data type, or intentional rounding |
| Assuming `ORDER BY` inside `OVER` controls print order | The two `ORDER BY` levels serve different roles | Add an outermost `ORDER BY` |

## 25. Practice exercises

Use the `rank_lab_scores` table from Section 2. Before running each query, try **predicting the leaderboard by hand**: whenever you hit a new score level, trace how `ROW_NUMBER`, `RANK`, and `DENSE_RANK` increment.

### Exercise 1 — Compute all three orderings in North

Write a query displaying `participant_id`, `full_name`, `score`, `ROW_NUMBER`, `RANK`, and `DENSE_RANK` for the North region. Ensure `ROW_NUMBER` has a deterministic order on ties while `RANK` and `DENSE_RANK` still treat tied scorers as tied.

### Exercise 2 — Read South's leaderboard

Given South's scores `95,95,85,70,70,60`, write the three number sequences corresponding to the three functions. Explain why the 85-point participant has `RANK=3` and `DENSE_RANK=2`.

### Exercise 3 — Top 2 people

Select exactly **the two highest-scoring people per region**; on ties, smaller `participant_id` wins. Use `ROW_NUMBER`. Predict the selected IDs.

### Exercise 4 — Top 2 competition ranks

Fetch everyone with `RANK <= 2` in each region. How many people appear in North and South? Why can the counts differ?

### Exercise 5 — Top 3 score tiers

Fetch everyone in the three highest score tiers per region using `DENSE_RANK`. Predict the IDs for North and South.

### Exercise 6 — 1st place can have more than one person

Write a query fetching **everyone tied for 1st place by score** in each region. Compare with `ROW_NUMBER() = 1`. How many rows does South return in each case?

### Exercise 7 — Preserve ties when displaying

Display North's competition ranks in descending score order. On ties, show the person who achieved the score earlier first, and if still tied, ascending ID. **Score ties must still be preserved.** Write the window `ORDER BY` and outer `ORDER BY` differently for their respective purposes.

### Exercise 8 — Is timestamp an official criterion?

If a new rule states "on equal score, whoever achieved it earlier ranks higher", write `RANK` using both `score` and `achieved_at`. In North, do Bình and Chi still tie? Do Dũng and Hà still tie?

### Exercise 9 — Filter before or after?

Write two queries:

1. Filter people with `score < 95`, **then** rank within each region.
2. Rank everyone, **then** display only people with `score < 95`.

Compare the ranks of Bình and Oanh between the two results.

### Exercise 10 — Latest record per key

Suppose `customer_status_history(history_id, customer_id, status, changed_at)` has multiple records per customer. Write a query retrieving **strictly one latest record per customer**, even when multiple records share the same `changed_at`.

### Exercise 11 — Undetermined scores

Suppose a table has rows `(id, score) = (1,100), (2,NULL), (3,NULL), (4,80)`. With `ORDER BY score DESC NULLS LAST`, what `RANK` do the two `NULL` rows receive? If you want to completely exclude unscored people, where should the filter go?

### Exercise 12 — `FETCH FIRST ... WITH TIES`

In North, compare:

```sql
ORDER BY score DESC FETCH FIRST 3 ROWS WITH TIES
```

with the condition `DENSE_RANK <= 3`. How many people does each return? If you add `participant_id ASC` to `WITH TIES`'s `ORDER BY`, what happens to the notion of "ties"?

### Exercise 13 — Wrong granularity

You want to rank salespeople by total revenue, but the source table has multiple orders per salesperson. Why is using `RANK() OVER (ORDER BY total_amount DESC)` directly on the orders table wrong? Describe the CTE needed before ranking.

### Exercise 14 — Global vs regional rank

Write two ranking queries:

- Across **all** participants.
- Separately **by region**.

In each approach, do An and Mai both get rank 1? Why?

### Exercise 15 — Tied groups and display keys

Two products have the same units sold. The report requires **"tied on units sold, with the smaller product ID displayed first"**. Identify which part of the SQL should include `product_id ASC` and which part **should not** if the goal is to preserve ties.

<details>
<summary>Answer hints</summary>

**Exercise 1:** Use the unique key in `ROW_NUMBER`, but omit it from the two tie-preserving functions:

```sql
SELECT participant_id, full_name, score,
       ROW_NUMBER() OVER (
           ORDER BY score DESC, participant_id ASC
       ) AS row_no,
       RANK() OVER (ORDER BY score DESC) AS rank_no,
       DENSE_RANK() OVER (ORDER BY score DESC) AS dense_no
FROM rank_lab_scores
WHERE region = 'North'
ORDER BY score DESC, participant_id ASC;
```

Three sequences: `1,2,3,4,5,6,7`; `1,2,2,4,4,4,7`; `1,2,2,3,3,3,4`.

**Exercise 2:** South has:

```text
ROW_NUMBER: 1,2,3,4,5,6
RANK:       1,1,3,4,4,6
DENSE_RANK: 1,1,2,3,3,4
```

Two 95-point participants occupy positions 1 and 2; the 85-point participant sits at competition position 3, yet is only the **second score tier**.

**Exercise 3:**

```sql
WITH x AS (
    SELECT participant_id, region, score,
           ROW_NUMBER() OVER (
               PARTITION BY region
               ORDER BY score DESC, participant_id ASC
           ) AS rn
    FROM rank_lab_scores
)
SELECT *
FROM x
WHERE rn <= 2
ORDER BY region, rn;
```

North: **101, 102**. South: **201, 202**.

**Exercise 4:**

```sql
WITH x AS (
    SELECT participant_id, region, score,
           RANK() OVER (
               PARTITION BY region ORDER BY score DESC
           ) AS rk
    FROM rank_lab_scores
)
SELECT *
FROM x
WHERE rk <= 2
ORDER BY region, score DESC, participant_id;
```

North: 3 people **101, 102, 103**. South: 2 people **201, 202**.

**Exercise 5:**

```sql
WITH x AS (
    SELECT participant_id, region, score,
           DENSE_RANK() OVER (
               PARTITION BY region ORDER BY score DESC
           ) AS dr
    FROM rank_lab_scores
)
SELECT *
FROM x
WHERE dr <= 3
ORDER BY region, score DESC, participant_id;
```

North: **101,102,103,104,105,106**. South: **201,202,203,204,205**.

**Exercise 6:** Both functions are computed per region:

```sql
WITH x AS (
    SELECT participant_id, region, score,
           RANK() OVER (
               PARTITION BY region ORDER BY score DESC
           ) AS rk,
           ROW_NUMBER() OVER (
               PARTITION BY region
               ORDER BY score DESC, participant_id ASC
           ) AS rn
    FROM rank_lab_scores
)
SELECT * FROM x WHERE rk = 1 ORDER BY region, participant_id;
```

`RANK=1` returns **An** in North and **Mai, Nam** in South (two people). Replacing `WHERE rk=1` with `WHERE rn=1` leaves one person per region; in South that is Mai because ID 201 is smaller than 202.

**Exercise 7:** Competition rank keeps `ORDER BY score DESC` inside `OVER`; `achieved_at, participant_id` are only for presentation:

```sql
SELECT
    participant_id, full_name, score, achieved_at,
    RANK() OVER (ORDER BY score DESC) AS official_rank
FROM rank_lab_scores
WHERE region = 'North'
ORDER BY score DESC, achieved_at ASC, participant_id ASC;
```

Bình and Chi still share **rank 2**, even though Chi is displayed before Bình because she achieved the score earlier.

**Exercise 8:**

```sql
RANK() OVER (
    PARTITION BY region
    ORDER BY score DESC, achieved_at ASC
)
```

Chi scored 90 earlier than Bình so they **no longer tie** under the new rule; Dũng and Hà both scored 80 at the exact same timestamp 08:00 on June 3, so they **still tie**.

**Exercise 9:** Filtering first:

```sql
SELECT participant_id, region, score,
       RANK() OVER (
           PARTITION BY region ORDER BY score DESC
       ) AS rk
FROM rank_lab_scores
WHERE score < 95;
```

Bình is **rank 1** in North, Oanh is **rank 1** in South. If ranking in a CTE across the entire table and applying `WHERE score < 95` outside, Bình remains **rank 2** in North and Oanh remains **rank 3** in South.

**Exercise 10:**

```sql
WITH x AS (
    SELECT history_id, customer_id, status, changed_at,
           ROW_NUMBER() OVER (
               PARTITION BY customer_id
               ORDER BY changed_at DESC, history_id DESC
           ) AS rn
    FROM customer_status_history
)
SELECT customer_id, status, changed_at, history_id
FROM x
WHERE rn = 1
ORDER BY customer_id;
```

`history_id` acts as the tiebreaker when two records share the same timestamp.

**Exercise 11:** Under `score DESC NULLS LAST`, both `NULL` rows receive **`RANK=3`** because two people with real scores precede them. `ROW_NUMBER` still gives them distinct numbers. To rank only scored participants, add `WHERE score IS NOT NULL` **before evaluating the window function**.

**Exercise 12:** `FETCH FIRST 3 ROWS WITH TIES` returns **3 people** in North (100,90,90). `DENSE_RANK<=3` returns **6 people** (tiers 100,90,80). Putting a unique ID in `WITH TIES`'s `ORDER BY` makes tied scorers no longer match on the full key tuple, preventing extra tied rows from being pulled in at the boundary.

**Exercise 13:** The orders table has **one-order** granularity, while the requirement has **one-salesperson** granularity. You need `GROUP BY salesperson_id` (and region/period if required) to compute `SUM(total_amount)` per person, then apply `RANK() OVER (ORDER BY paid_revenue DESC)` to the aggregated result.

**Exercise 14:** Competition-wide rank:

```sql
SELECT participant_id, region, score,
       RANK() OVER (ORDER BY score DESC) AS global_rank
FROM rank_lab_scores;
```

Per-region rank:

```sql
SELECT participant_id, region, score,
       RANK() OVER (
           PARTITION BY region ORDER BY score DESC
       ) AS region_rank
FROM rank_lab_scores;
```

An (100) is **global rank 1**, and Mai (95) is **global rank 2** (tied with Nam). When partitioned by region, however, both An and Mai are **rank 1 in their respective regions**.

**Exercise 15:** Units sold is the key defining ties:

```sql
RANK() OVER (ORDER BY quantity_sold DESC)
```

Display order can use:

```sql
ORDER BY quantity_sold DESC, product_id ASC
```

Do not put the unique `product_id` inside `RANK`'s `ORDER BY` if two products with the same sales quantity must remain tied.

</details>

## 26. Self-check questions before writing SQL

Before writing any leaderboard or representative-row query, ask yourself:

1. **What does one input row represent?** A person, a product, an order, or an aggregated group?
2. **What is the ranking scope?** The entire table or groups defined by `PARTITION BY`?
3. **Which columns measure official performance?** Score alone, or score plus timestamp and secondary criteria?
4. **Are ties recognized?** If so, should rank numbers skip (`RANK`) or remain gapless (`DENSE_RANK`)?
5. **Is there a hard cap on row count?** If strictly/at most N rows are needed, use `ROW_NUMBER` with a deterministic tie-breaking rule.
6. **Does the sort key distinguish every row?** When `ROW_NUMBER` needs stable order, add a unique key to the window's `ORDER BY`.
7. **Does a tiebreaker break business ties?** Never add ID to `RANK` just to stabilize display order.
8. **Filter before or after ranking?** The two choices can produce different rank numbers.
9. **Are there `NULL` scores, floats, duplicate timestamps, or differing collations?** Define how to handle them before implementation.
10. **Is there an outermost `ORDER BY`?** Computed ranks do not guarantee rows print in the desired order.

Three PostgreSQL patterns to remember:

```sql
-- A. Unique sequential number per row using a unique tiebreaker.
ROW_NUMBER() OVER (
    PARTITION BY region
    ORDER BY score DESC, participant_id ASC
)

-- B. Competition ranking with gaps after tied groups.
RANK() OVER (
    PARTITION BY region
    ORDER BY score DESC
)

-- C. Ranking by consecutive score tiers without gaps.
DENSE_RANK() OVER (
    PARTITION BY region
    ORDER BY score DESC
)
```

**Final principle:** `ROW_NUMBER()` answers "which **row position** is this after tie-breaking?", `RANK()` answers "which **competition rank** is this, accounting for tied people ahead?", and `DENSE_RANK()` answers "which **distinct rank tier** does this belong to?". Once you clearly define tie rules, partition scope, and sort keys, you can build leaderboards, top-N reports, and latest-record queries that are clear, fair to the published rules, and verifiable.

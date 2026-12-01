# Fetching Top Rows and Handling Ties

When a report asks to “get the top 3 highest-scoring people”, that seemingly simple request has at least three interpretations:

1. Return **strictly 3 rows**, even when several people share the same score.
2. Take **the top 3 rows plus anyone tied with the 3rd-place person**.
3. Return everyone whose score falls in **the top 3 score tiers**, regardless of how many people sit in each tier.

These three requirements can return different row counts. Therefore, before writing `LIMIT`, `FETCH FIRST`, `TOP`, or ranking functions, you must define **what “top” and “tied” mean** for the business.

This lesson belongs to the **Sorting and Pagination** chapter of Database SQL. It uses PostgreSQL as the primary practice DBMS; the final sections compare SQL Server, Oracle, MySQL, and SQLite. Version-dependent examples are explicitly noted where syntax is not universal.

## 1. First, Define What “Top” Means in Order Terms

In SQL, a relational table **has no guaranteed default row order**. A query like:

```sql
SELECT member_id, display_name
FROM ranking_scores
LIMIT 3;
```

merely requests at most 3 rows; **without `ORDER BY`**, there is no basis for calling them “the 3 highest-scoring people”, “the 3 earliest-added people”, or “the 3 newest people”.

To define “top rows”, pick one or more **sort keys**:

```sql
ORDER BY points DESC
```

Higher scores now come before lower scores. Still, if two people share the same `points`, their relative order remains undefined.

Phrasings to distinguish:

| Requirement phrasing | Possible meaning | Check before writing SQL |
| --- | --- | --- |
| “Get the first 3 records” | 3 rows in a defined order | Which order, and must it be deterministic? |
| “Top 3 highest scorers” | Either strictly 3 people or including ties | Are more than 3 rows allowed? |
| “Top 3 with ties” | Keeps tied rows at the cutoff boundary | Tied on which column(s)? |
| “Top 3 score levels” | Top 3 **distinct score values** | Should `DENSE_RANK` be used? |
| “Top 2 in each department” | Ranked separately per group | Group by which `department`/`team`? |
| “First page of 3 rows” | Pagination over a total order | Tie-breaking key and live data changes? |

**Important point:** Agree on which attributes define a “tie”. If scores are equal yet a rule prioritizes earlier completion time, two people with the same score might no longer be tied under the **actual priority order**.

## 2. Sample Dataset: Covering All Tie Cases

Use a PostgreSQL temporary table so you can practice within one session without touching application tables.

```sql
CREATE TEMP TABLE ranking_scores (
    member_id    INTEGER PRIMARY KEY,
    display_name TEXT NOT NULL,
    team         TEXT NOT NULL,
    points       INTEGER CHECK (points >= 0)
);

INSERT INTO ranking_scores
    (member_id, display_name, team, points)
VALUES
    (1,  'An',    'Sales',   980),
    (2,  'Binh',  'Sales',   920),
    (3,  'Chi',   'Sales',   920),
    (4,  'Dung',  'Sales',   860),
    (5,  'Hanh',  'Sales',   860),
    (6,  'Giang', 'Sales',   790),
    (7,  'Khoa',  'Support', 950),
    (8,  'Lam',   'Support', 880),
    (9,  'Minh',  'Support', 880),
    (10, 'Nga',   'Support', 720),
    (11, 'Phuc',  'Support', NULL),
    (12, 'Quynh','Sales',   NULL);
```

In this dataset, `member_id` uniquely identifies each person, `team` provides groups for per-group Top N, and `points` is the ranking score. `Phuc` and `Quynh` do not have scores yet, represented by `NULL`.

A **complete, deterministic order on the current data** is:

```sql
SELECT member_id, display_name, team, points
FROM ranking_scores
ORDER BY points DESC NULLS LAST,
         member_id ASC;
```

Sorted by descending `points`, breaking ties with ascending `member_id`. `NULLS LAST` explicitly places unscored members at the end in PostgreSQL.

| Position with tie-breaker | Member | Team | Points |
| ---: | --- | --- | ---: |
| 1 | An | Sales | 980 |
| 2 | Khoa | Support | 950 |
| 3 | Binh | Sales | 920 |
| 4 | Chi | Sales | 920 |
| 5 | Lam | Support | 880 |
| 6 | Minh | Support | 880 |
| 7 | Dung | Sales | 860 |
| 8 | Hanh | Sales | 860 |
| 9 | Giang | Sales | 790 |
| 10 | Nga | Support | 720 |
| 11 | Phuc | Support | `NULL` |
| 12 | Quynh | Sales | `NULL` |

**Lesson convention:** In score leaderboards, rows with `points IS NULL` are **ungraded**, so Top N score queries filter `points IS NOT NULL` before ranking, except in the dedicated `NULL` section. That is a reporting rule, not an SQL requirement.

## 3. Fetching Strictly N Rows with ORDER BY and LIMIT

Question: **Return strictly the first 3 people by descending score; on tied scores, smaller `member_id` comes first.**

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3;
```

Result:

| `member_id` | `display_name` | `points` |
| ---: | --- | ---: |
| 1 | An | 980 |
| 7 | Khoa | 950 |
| 2 | Binh | 920 |

This is **3 rows**, not 3 score groups. `Chi` also scored 920 yet ranks after `Binh` due to the tie-breaker `member_id ASC`, so Chi is excluded.

### 3.1. Why Is a Unique Secondary Key Needed?

If you write only:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC
LIMIT 3;
```

then the top two slots are An and Khoa, while for the third slot PostgreSQL could return either Binh or Chi. There is no stability guarantee among rows **matching across every `ORDER BY` expression**.

Occasionally observing the exact same output across runs is no proof of guaranteed order. Indexes, execution plans, new data, and DBMS versions can all alter the order of tied rows.

When the requirement is **selecting strictly N reproducible rows**, end `ORDER BY` with a **unique** column or column combination, such as the primary key:

```sql
ORDER BY points DESC, member_id ASC
```

This ordering is a **tie-breaker to select N rows**; it does **not imply** someone with a smaller `member_id` performed better when scores are equal.

### 3.2. Standard SQL with FETCH FIRST ... ONLY

An equivalent expression in PostgreSQL and engines supporting standard row-limiting syntax is:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
FETCH FIRST 3 ROWS ONLY;
```

`FETCH FIRST 3 ROWS ONLY` takes at most 3 rows after sorting. On many engines, `FETCH NEXT 3 ROWS ONLY` is also used in pagination contexts.

If the entire result set has only two matching rows, `LIMIT 3` or `FETCH FIRST 3 ROWS ONLY` returns **two rows**, never padding a fake third row. With `N = 0` on supporting syntax, zero rows return; at the application layer, validate pagination inputs to reject negative counts or unreasonable page sizes.

## 4. “Fetching 3 Rows Plus Boundary Ties” Is a Different Requirement

Now the requirement is:

> Select the top 3 positions by score; if the last position has ties, **keep everyone tied at that score**.

Positions 3 and 4 both have 920 points: Binh and Chi. Hence the right result must include **4 people**: An, Khoa, Binh, Chi.

Starting in version 13, PostgreSQL supports `FETCH FIRST ... WITH TIES`:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC
FETCH FIRST 3 ROWS WITH TIES;
```

The result has four rows. However, between the two 920-point rows, display order is unspecified by `ORDER BY points DESC`. If you need **deterministic display order while preserving score ties**, wrap it in an outer query:

```sql
SELECT member_id, display_name, points
FROM (
    SELECT member_id, display_name, points
    FROM ranking_scores
    WHERE points IS NOT NULL
    ORDER BY points DESC
    FETCH FIRST 3 ROWS WITH TIES
) AS selected
ORDER BY points DESC, member_id ASC;
```

Result table:

| Member | Points | Reason selected |
| --- | ---: | --- |
| An | 980 | Position 1 |
| Khoa | 950 | Position 2 |
| Binh | 920 | Position 3 |
| Chi | 920 | Tied with position 3 |

Selection diagram:

```text
Points descending   Position under secondary order
980  An             1   ┐
950  Khoa           2   │  Top three positions
920  Binh           3   ┘
920  Chi            4   ← Also kept due to tying boundary score
880  Lam            5
880  Minh           6
...
```

**Special note:** `WITH TIES` determines ties using **the entire `ORDER BY` expression list of the query carrying `FETCH`**, not by guessing which single column the author considers the score.

### 4.1. Mistake: Adding member_id Inside WITH TIES's ORDER BY

This query looks like it gives “both deterministic order and ties”:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
FETCH FIRST 3 ROWS WITH TIES;
```

Yet it **returns only 3 rows** on the sample dataset, because Binh and Chi have different `member_id` values. Their sort key tuples:

```text
(920, 2)
(920, 3)
```

do not tie on **both `points` and `member_id`**.

To tie solely on `points`:

1. Select via `ORDER BY points DESC FETCH ... WITH TIES` in the inner query.
2. Re-sort by `points DESC, member_id ASC` in the outer query for deterministic display order.

This is a very common pitfall: **the tie-breaking key for display and the tie-defining criteria for inclusion can be two different sets of columns**.

### 4.2. WITH TIES Does Not Guarantee Strictly N Rows

`FETCH FIRST N ROWS WITH TIES` can return more than N rows; if position N lands inside a large tied score group, it can return very many rows. For instance, if 10,000 exam takers share the same score at the boundary, `WITH TIES` expands the result substantially.

Therefore, APIs should be explicit:

- “`pageSize = 3` means **at most 3 rows**” → do not use WITH TIES for fixed-size pages.
- “`topN = 3` means **include all boundary ties**” → returned rows can exceed 3.

Never assume `WITH TIES` is fixed-size pagination.

## 5. Three Window Functions: ROW_NUMBER, RANK, and DENSE_RANK

When a problem requires controlled tie handling, **window functions** are essential. They assign a sequence number or rank to every row without collapsing rows like `GROUP BY`.

Basic syntax:

```sql
FUNCTION_NAME() OVER (
    PARTITION BY ...
    ORDER BY ...
)
```

- `ORDER BY` **inside `OVER`** decides the numbering/ranking order.
- `PARTITION BY` splits data into independent ranking groups; omit it to rank across the whole result set.
- `ROW_NUMBER()` assigns a unique sequential number to each row in the window.
- `RANK()` assigns the same rank to tied rows and **skips subsequent rank numbers** after a tie group.
- `DENSE_RANK()` assigns the same rank and **does not skip rank numbers**.

### 5.1. Observing All Three Rank Columns on the Same Data

```sql
SELECT
    member_id,
    display_name,
    points,
    ROW_NUMBER() OVER (
        ORDER BY points DESC, member_id ASC
    ) AS row_num,
    RANK() OVER (
        ORDER BY points DESC
    ) AS competition_rank,
    DENSE_RANK() OVER (
        ORDER BY points DESC
    ) AS dense_rank
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC;
```

Result:

| Member | Points | `ROW_NUMBER` | `RANK` | `DENSE_RANK` |
| --- | ---: | ---: | ---: | ---: |
| An | 980 | 1 | 1 | 1 |
| Khoa | 950 | 2 | 2 | 2 |
| Binh | 920 | 3 | 3 | 3 |
| Chi | 920 | 4 | 3 | 3 |
| Lam | 880 | 5 | 5 | 4 |
| Minh | 880 | 6 | 5 | 4 |
| Dung | 860 | 7 | 7 | 5 |
| Hanh | 860 | 8 | 7 | 5 |
| Giang | 790 | 9 | 9 | 6 |
| Nga | 720 | 10 | 10 | 7 |

The output highlights the differences:

```text
Points       980  950  920  920  880  880  860  860  790  720
ROW_NUMBER     1    2    3    4    5    6    7    8    9   10
RANK           1    2    3    3    5    5    7    7    9   10
DENSE_RANK     1    2    3    3    4    4    5    5    6    7
```

Both people at 920 receive rank `3` under `RANK`; the next rank is `5` because 4 people precede the 880 group. Under `DENSE_RANK`, 880 continues at rank `4`.

**Note:** Above, `ROW_NUMBER` includes `member_id` for deterministic numbering, whereas `RANK` and `DENSE_RANK` use only `points` to **preserve ties**. Adding `member_id` inside `RANK() OVER (ORDER BY ...)` would eliminate all ties because the primary key is unique.

### 5.2. Filtering on a Window Function Requires an Outer Query or CTE

In PostgreSQL, you cannot use a window function directly inside `WHERE` at the same query level:

```sql
-- Syntax/context error in PostgreSQL:
SELECT member_id, points
FROM ranking_scores
WHERE RANK() OVER (ORDER BY points DESC) <= 3;
```

Window functions are logically evaluated after `WHERE` filtering. Therefore, use a CTE:

```sql
WITH ranked AS (
    SELECT
        member_id,
        display_name,
        points,
        RANK() OVER (ORDER BY points DESC) AS score_rank
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, display_name, points, score_rank
FROM ranked
WHERE score_rank <= 3
ORDER BY points DESC, member_id ASC;
```

Result: An, Khoa, Binh, and Chi.

Some DBMSs support a `QUALIFY` clause to filter window function results, yet PostgreSQL does not support standard `QUALIFY` in ordinary queries; a CTE or subquery is clean and portable across platforms.

## 6. Precisely Distinguishing “N Rows with Ties” vs. “N Rank Levels”

There is a crucial distinction:

- `FETCH FIRST N ROWS WITH TIES`: starts from the **first N rows**, then expands if rows tie at the boundary.
- `RANK() <= N`: selects rows with **competition rank at most N**; with identical sort expressions and dataset, this matches taking N rows and expanding ties.
- `DENSE_RANK() <= N`: selects the first **N distinct rank-value tiers**, which can return more rows than taking N rows with ties.

On the sample data, consider `N = 4`:

| Selection method | Selected members | Row count |
| --- | --- | ---: |
| `ROW_NUMBER <= 4` | An, Khoa, Binh, Chi | 4 |
| `FETCH FIRST 4 ROWS WITH TIES` by points | An, Khoa, Binh, Chi | 4 |
| `RANK <= 4` by points | An, Khoa, Binh, Chi | 4 |
| `DENSE_RANK <= 4` by points | An, Khoa, Binh, Chi, Lam, Minh | 6 |

Explanation: after the 920 group, 880 is the **4th distinct tier**, so `DENSE_RANK <= 4` includes Lam and Minh. Under competition ranking, however, 880 starts at position/rank **5** because 4 people already hold higher scores; thus `RANK <= 4` excludes that group.

### 6.1. Fetching Strictly 4 People with Tie-Breaking

```sql
WITH ranked AS (
    SELECT
        member_id,
        display_name,
        points,
        ROW_NUMBER() OVER (
            ORDER BY points DESC, member_id ASC
        ) AS rn
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, display_name, points
FROM ranked
WHERE rn <= 4
ORDER BY points DESC, member_id ASC;
```

Strictly 4 people: An, Khoa, Binh, Chi. If N changes to 3, the tie at 920 is broken by smallest `member_id`.

### 6.2. Fetching Top 4 Positions While Keeping Score Ties

```sql
WITH ranked AS (
    SELECT
        member_id,
        display_name,
        points,
        RANK() OVER (
            ORDER BY points DESC
        ) AS score_rank
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, display_name, points
FROM ranked
WHERE score_rank <= 4
ORDER BY points DESC, member_id ASC;
```

This also yields 4 people on the sample data because position 4 still falls in the 920 group. Changing N to 5 returns 6 people: adding Lam and Minh at 880.

### 6.3. Fetching Top 4 Distinct Score Levels

```sql
WITH ranked AS (
    SELECT
        member_id,
        display_name,
        points,
        DENSE_RANK() OVER (
            ORDER BY points DESC
        ) AS score_level
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, display_name, points, score_level
FROM ranked
WHERE score_level <= 4
ORDER BY points DESC, member_id ASC;
```

The result has 6 people: 980, 950, 920, 920, 880, 880. This is **top 4 score levels**, not “top 4 positions including ties” as defined by `WITH TIES`.

## 7. Keeping Ties Across Composite Multi-Column Criteria

Not every contest uses a single score column. Suppose the business rules state:

1. Prioritize highest `points`.
2. If `points` tie, prioritize higher `completed_tasks`.
3. Only if both metrics match is it a true tie.

Then ties are defined by the **pair `(points, completed_tasks)`**:

```sql
-- Structural example, assuming the table also has completed_tasks:
SELECT member_id, display_name, points, completed_tasks
FROM ranking_with_tasks
ORDER BY points DESC, completed_tasks DESC
FETCH FIRST 3 ROWS WITH TIES;
```

The `ranking_with_tasks` table is a conceptual example, not part of the temporary dataset at the start of the lesson. Add that column and sample rows if you want to run it.

People who **tie on points yet differ in completed tasks** are not considered tied under this rule. Conversely, if `completed_tasks` only decides **display order among ties** rather than qualifying as a performance metric, omit it from the `ORDER BY` of `WITH TIES`. Select score ties in an inner query and apply secondary display sorting outside.

A useful question before coding:

> “Which columns must match for two people to count as tied?”

The answer determines the `ORDER BY` of `RANK`, `DENSE_RANK`, or `WITH TIES`. Adding a unique column inside the ranking key **eliminates all ties**; adding it solely for **display order** leaves the selected set intact.

## 8. Top N per Group: PARTITION BY

Requirement: **Select the top 2 scorers in each team, keeping anyone tied for 2nd place**.

A single `LIMIT 2` at the end of the overall query cannot work, because it caps **the whole result**, not **each group**. You must rank independently within each team using `PARTITION BY`.

```sql
WITH team_ranked AS (
    SELECT
        member_id,
        display_name,
        team,
        points,
        RANK() OVER (
            PARTITION BY team
            ORDER BY points DESC
        ) AS team_rank
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, display_name, team, points, team_rank
FROM team_ranked
WHERE team_rank <= 2
ORDER BY team, team_rank, member_id;
```

Result:

| Team | Member | Points | Rank in team |
| --- | --- | ---: | ---: |
| Sales | An | 980 | 1 |
| Sales | Binh | 920 | 2 |
| Sales | Chi | 920 | 2 |
| Support | Khoa | 950 | 1 |
| Support | Lam | 880 | 2 |
| Support | Minh | 880 | 2 |

Each team gets 3 people even though the target was **top 2 positions**, because two people tie at rank 2.

### 8.1. Strictly 2 People per Team

If the business requires strictly two people, use `ROW_NUMBER` with a tie-breaker:

```sql
WITH team_numbered AS (
    SELECT
        member_id,
        display_name,
        team,
        points,
        ROW_NUMBER() OVER (
            PARTITION BY team
            ORDER BY points DESC, member_id ASC
        ) AS team_row
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, display_name, team, points
FROM team_numbered
WHERE team_row <= 2
ORDER BY team, team_row;
```

Result:

- Sales: An, Binh.
- Support: Khoa, Lam.

Chi and Minh tie on score with the 2nd-place member in their teams yet are excluded because `member_id ASC` breaks the tie.

### 8.2. Top 3 Score Levels per Team

If the requirement is “fetch the **top 3 score tiers** of each team”, use `DENSE_RANK`:

```sql
WITH team_levels AS (
    SELECT
        member_id,
        display_name,
        team,
        points,
        DENSE_RANK() OVER (
            PARTITION BY team
            ORDER BY points DESC
        ) AS level_no
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT team, display_name, points, level_no
FROM team_levels
WHERE level_no <= 3
ORDER BY team, level_no, member_id;
```

Sales results: An (980), Binh & Chi (920), Dung & Hanh (860). Support: Khoa (950), Lam & Minh (880), Nga (720). Row counts differ per team because each tier can contain multiple people.

**Observation:** For Sales, `RANK <= 3` would **exclude** the 860 group because their rank is 4, whereas `DENSE_RANK <= 3` includes them. This is why you must distinguish “top 3 positions with ties” from “top 3 score levels”.

## 9. Fetching Top N After GROUP BY and Aggregation

In business reporting, “top 3 customers by revenue” requires **summing revenue per customer first**, then selecting the top customers. Limiting transaction rows before aggregation produces wrong numbers.

Suppose we have a transactions table:

```sql
CREATE TEMP TABLE demo_sales (
    sale_id     INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount      NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    status      TEXT NOT NULL CHECK (status IN ('paid', 'cancelled'))
);

INSERT INTO demo_sales (sale_id, customer_id, amount, status) VALUES
    (1, 101, 150.00, 'paid'),
    (2, 101,  50.00, 'paid'),
    (3, 102, 200.00, 'paid'),
    (4, 103, 180.00, 'paid'),
    (5, 104,  40.00, 'paid'),
    (6, 104, 160.00, 'paid'),
    (7, 105, 300.00, 'cancelled');
```

Revenue here counts only `status = 'paid'`:

| Customer | Paid revenue |
| ---: | ---: |
| 101 | 200.00 |
| 102 | 200.00 |
| 103 | 180.00 |
| 104 | 200.00 |
| 105 | 0.00 (no paid transactions) |

Requirement: **Fetch the top 2 revenue positions and keep ties**.

```sql
WITH customer_revenue AS (
    SELECT
        customer_id,
        SUM(amount) AS revenue
    FROM demo_sales
    WHERE status = 'paid'
    GROUP BY customer_id
)
SELECT customer_id, revenue
FROM customer_revenue
ORDER BY revenue DESC
FETCH FIRST 2 ROWS WITH TIES;
```

The result includes **3 customers: 101, 102, 104**, each with 200 revenue. Because position 2 has 200 revenue, all others at 200 are retained. With a single tied sort column, the display order among the three customers is unspecified; for deterministic display, wrap the query and sort further by `customer_id ASC`.

You can also use `RANK`:

```sql
WITH customer_revenue AS (
    SELECT customer_id, SUM(amount) AS revenue
    FROM demo_sales
    WHERE status = 'paid'
    GROUP BY customer_id
),
ranked AS (
    SELECT
        customer_id,
        revenue,
        RANK() OVER (ORDER BY revenue DESC) AS revenue_rank
    FROM customer_revenue
)
SELECT customer_id, revenue, revenue_rank
FROM ranked
WHERE revenue_rank <= 2
ORDER BY revenue DESC, customer_id;
```

### Mistake: LIMIT Before SUM

```sql
-- Wrong semantics if the requirement is customers with the highest total revenue:
SELECT customer_id, SUM(amount) AS revenue
FROM (
    SELECT customer_id, amount
    FROM demo_sales
    WHERE status = 'paid'
    ORDER BY amount DESC
    LIMIT 2
) AS two_largest_transactions
GROUP BY customer_id;
```

This query selects only the **2 largest individual transactions**, then sums by customer. It ignores every customer's remaining transactions and fails to answer “which customers have the highest total revenue”.

**Grain** (what one row represents) determines correctness:

```text
Each transaction row
     ↓ filter paid
Each paid transaction row
     ↓ GROUP BY customer_id
Each customer row + total revenue
     ↓ rank revenue
Top customers
```

Apply Top N only after the input set reaches **the exact grain the business wants to rank**.

## 10. How Does NULL Affect Top Rows and Ties?

The `ranking_scores` table has two unscored members. In PostgreSQL, default `ORDER BY` behavior is:

- `ASC`: `NULL` values usually sort **last**.
- `DESC`: `NULL` values usually sort **first**.

Thus, running:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
ORDER BY points DESC
LIMIT 3;
```

would pick **unscored Phuc and Quynh** among the top rows instead of the highest scorers. That is why an explicit `NULL` policy is essential.

### 10.1. Three Approaches with Three Different Meanings

**Approach A — Rank only scored members:**

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id
LIMIT 3;
```

This is the policy used across most examples in this lesson.

**Approach B — Place unscored members at the end:**

```sql
SELECT member_id, display_name, points
FROM ranking_scores
ORDER BY points DESC NULLS LAST, member_id
LIMIT 3;
```

If limit N is large enough to reach `NULL` rows, they will still appear. With `WITH TIES` solely on `points`, `NULL` rows can even count as tied with one another on the sort key; decide explicitly whether they should be ranked at all.

**Approach C — Treat unscored as 0:**

```sql
SELECT member_id, display_name, points
FROM ranking_scores
ORDER BY COALESCE(points, 0) DESC, member_id
LIMIT 3;
```

This changes **data semantics**: unknown scores become equivalent to 0 for sorting. Only use it if business truly confirms that rule. If 0 means graded with 0 points while `NULL` means ungraded, do not conflate them.

### 10.2. NULL Sorting Syntax Varies by DBMS

Never rely on one DBMS's default `NULL` placement when porting applications across engines. PostgreSQL and Oracle support `NULLS FIRST`/`NULLS LAST`; other systems use different defaults or lack that syntax.

A portable way to express status-based placement across many engines:

```sql
ORDER BY
    CASE WHEN points IS NULL THEN 1 ELSE 0 END ASC,
    points DESC,
    member_id ASC
```

The `CASE` expression produces `0` for scored members and `1` for missing scores, pushing missing ones to the end. Still, when defining **score ties**, avoid accidentally putting `member_id` into the tie-defining keys of `WITH TIES` or `RANK`.

## 11. Pagination: Fixed Row Count vs. Not Splitting Tie Groups?

Fetching Top N and pagination are related, yet not identical.

### 11.1. Paginating with LIMIT/OFFSET

Requirement: each page holds at most 3 scored members, sorted by score then ID.

Page 1:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3 OFFSET 0;
```

Result: An, Khoa, Binh.

Page 2:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3 OFFSET 3;
```

Result: Chi, Lam, Minh.

**Notice:** Binh on page 1 and Chi on page 2 **tie at 920 points**. That is valid when the contract specifies **at most 3 rows per page**; fixed-size pages can split a tied group.

If the product demands “never split tied scorers across two pages”, you must change the pagination contract; page sizes will no longer stay fixed.

### 11.2. Paginating by Score Groups

One design selects **at most N people and expands the boundary tie group** on each load:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC
FETCH FIRST 3 ROWS WITH TIES;
```

Page 1 returns 4 people: An, Khoa, Binh, Chi. The lowest score on the page is `920`.

The next page starts from **scores strictly below 920**:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
  AND points < 920
ORDER BY points DESC
FETCH FIRST 3 ROWS WITH TIES;
```

The next page returns Lam, Minh (880), Dung, Hanh (860)—4 people again. The continuation key becomes `860`. This guarantees no equal-score group is split across pages **when grouping strictly by `points` and data does not change during the pagination session**.

In return, page lengths vary; this does not satisfy “always strictly 3 people per page”. When scores update frequently, define snapshots or report versions if a consistent leaderboard is required.

### 11.3. Keyset Pagination for Orders with a Tie-Breaker

When **fixed-size pages** are needed over large datasets, keyset pagination avoids several `OFFSET` drawbacks. Suppose page 1 fetched 3 rows under:

```sql
ORDER BY points DESC, member_id ASC
```

The last row on the page is `(points = 920, member_id = 2)`. The next page selects rows **following that key**:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
  AND (
      points < 920
      OR (points = 920 AND member_id > 2)
  )
ORDER BY points DESC, member_id ASC
LIMIT 3;
```

Result: Chi, Lam, Minh. Predicates must match **each column's direction in ORDER BY**: `points DESC` means lower scores follow; `member_id ASC` means higher IDs follow on tied scores.

Keyset advantages:

- Avoids skipping an ever-growing prefix like `OFFSET` on deep pages.
- Mitigates duplicates/skips when new rows arrive **ahead of the cursor** while paging forward.
- Provides a clear starting point anchored to returned sort keys.

Yet keyset **does not automatically ensure a consistent snapshot** if existing rows have their scores updated, are deleted, or move across the cursor. When a leaderboard must remain fixed throughout a browsing session, use snapshot transactions, report version markers, or a pre-materialized result table.

### 11.4. Limits of OFFSET Even with Total Order

Suppose page 1 returned An, Khoa, Binh. Between reads, a new member scores 970 and enters near the top of the list. `OFFSET 3` on page 2 can return Binh again because row positions shifted. Adding a unique tie-breaker makes order **deterministic within a single data state**, yet does not stop positional shifts from concurrent data changes between queries.

Keep these two needs distinct:

- **Deterministic order per query:** use `ORDER BY` with full tie-breaking keys.
- **Consistent data across multiple queries:** use an appropriate versioning or snapshot mechanism.

## 12. Business Rules for Ties in Reporting

A production system should specify explicitly how ties behave. Examples:

| Problem | What is a “tie”? | Appropriate SQL pattern |
| --- | --- | --- |
| Top 3 scorers, strictly 3 | No need to keep everyone tied | `ORDER BY points DESC, member_id ASC LIMIT 3` |
| Top 3 positions, keep boundary ties | Equal `points` | `FETCH FIRST 3 ROWS WITH TIES` or `RANK <= 3` |
| Top 3 distinct score levels | Equal score shares a dense rank | `DENSE_RANK <= 3` |
| Top 2 per department, strictly 2 | Per-department order with tie-breaker | `ROW_NUMBER OVER (PARTITION BY team ...) <= 2` |
| Top 2 positions per department, keep ties | Equal points within the same team | `RANK OVER (PARTITION BY team ORDER BY points DESC) <= 2` |
| Fixed 20-row paginated list | Score group may span two pages | `LIMIT/OFFSET` or keyset on total order |
| Pages never split tied groups | Whole boundary score group on one page | `WITH TIES` on score, cursor to strictly lower scores |

When asked for “top N”, never guess how ties should behave; even when SQL syntax is concise, the wrong choice alters award recipients, exported records, page sizes, or totals reported by an API.

## 13. Syntax Differences Across DBMSs

SQL engines support row limiting and ties through different syntaxes. Verify your exact version before copying SQL snippets.

### 13.1. PostgreSQL

PostgreSQL supports `LIMIT`/`OFFSET` and `FETCH FIRST ...`. Since PostgreSQL 13, it supports `WITH TIES`:

```sql
-- Strictly at most 3 rows, tie-broken by ID:
SELECT member_id, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3;

-- Top 3 positions, keeping boundary ties:
SELECT member_id, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC
FETCH FIRST 3 ROWS WITH TIES;
```

`ROW_NUMBER`, `RANK`, and `DENSE_RANK` are also supported; they fit especially well when ranking **per group**.

### 13.2. SQL Server

SQL Server uses `TOP` for leading rows, and supports `TOP (...) WITH TIES` when `ORDER BY` is present:

```sql
-- SQL Server: fetch strictly top 3 rows with deterministic order.
SELECT TOP (3) member_id, points
FROM dbo.ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC;

-- SQL Server: may return more than 3 rows on boundary ties.
SELECT TOP (3) WITH TIES member_id, points
FROM dbo.ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC;
```

`dbo.ranking_scores` assumes a corresponding table created in SQL Server; it is not the PostgreSQL temporary table from our lab.

In SQL Server, `OFFSET ... ROWS FETCH NEXT ... ROWS ONLY` is common for pagination, yet **there is no `WITH TIES` inside that OFFSET/FETCH syntax** akin to `TOP ... WITH TIES`. For per-group ranking, use window functions with a CTE/subquery.

### 13.3. Oracle Database

Oracle Database (12c and later) supports `FETCH FIRST ... ROWS ONLY` and `FETCH FIRST ... ROWS WITH TIES`:

```sql
-- Oracle:
SELECT member_id, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC
FETCH FIRST 3 ROWS WITH TIES;
```

In older Oracle releases, developers often encounter `ROWNUM`. Applying `ROWNUM` directly before sorting breaks “top after ORDER BY”; place `ORDER BY` in a subquery and limit in the outer query using the corresponding mechanism. Where available, prefer version-appropriate row-limiting clauses for clarity.

### 13.4. MySQL

MySQL commonly uses `LIMIT`:

```sql
-- MySQL:
SELECT member_id, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3;
```

In MySQL 8.0, window functions like `ROW_NUMBER`, `RANK`, and `DENSE_RANK` are supported, letting you express “keep all boundary ties” using `RANK`:

```sql
WITH ranked AS (
    SELECT member_id, points,
           RANK() OVER (ORDER BY points DESC) AS score_rank
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, points
FROM ranked
WHERE score_rank <= 3
ORDER BY points DESC, member_id;
```

Do not assume MySQL has PostgreSQL/Oracle's `FETCH FIRST N ROWS WITH TIES` in mainstream setups. `LIMIT` itself **has no option to keep ties**.

### 13.5. SQLite

SQLite supports `LIMIT`/`OFFSET` and window functions in modern versions (window functions since SQLite 3.25.0):

```sql
-- SQLite:
WITH ranked AS (
    SELECT member_id, points,
           RANK() OVER (ORDER BY points DESC) AS score_rank
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT member_id, points
FROM ranked
WHERE score_rank <= 3
ORDER BY points DESC, member_id;
```

SQLite lacks `FETCH FIRST ... WITH TIES` syntax as in PostgreSQL 13+. Beyond syntax, DBMSs differ in `NULL` sorting rules; always check missing-value placement when porting.

### 13.6. Quick Comparison

| DBMS | Fetch strictly N rows | Keep boundary ties |
| --- | --- | --- |
| PostgreSQL | `LIMIT N` or `FETCH FIRST N ROWS ONLY` | `FETCH FIRST N ROWS WITH TIES` (13+) or `RANK` |
| SQL Server | `TOP (N)` or `OFFSET/FETCH` | `TOP (N) WITH TIES` or `RANK` |
| Oracle | `FETCH FIRST N ROWS ONLY` (12c+) | `FETCH FIRST N ROWS WITH TIES` (12c+) or `RANK` |
| MySQL | `LIMIT N` | `RANK` via CTE/subquery (MySQL 8.0+) |
| SQLite | `LIMIT N` | `RANK` via CTE/subquery (SQLite 3.25.0+) |

“Supports `RANK`” does not mean every SQL snippet is identical: data types, table names, `WITH` placement, parameter binding, and aliasing rules still depend on the DBMS and driver.

## 14. Performance Considerations When Selecting Top Rows

This query:

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3;
```

can optimize nicely with an index matching the filter and sort order. PostgreSQL example:

```sql
CREATE INDEX idx_ranking_scores_points_id
    ON ranking_scores (points DESC NULLS LAST, member_id ASC);
```

An index can let the database read leading rows without sorting the entire dataset in many plans. Still, index selection depends on table size, statistics, filters, query shape, and score update frequency. On a tiny 12-row table, a sequential scan plus sort can beat an index scan.

Inspect the query plan in PostgreSQL:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3;
```

`EXPLAIN ANALYZE` actually executes the query; here it is a read-only `SELECT`. Metrics to inspect include input rows, sort step type, rows fetched, and buffer access cost.

### 14.1. WITH TIES and RANK May Read More Rows

When boundary ties must be retained, the database needs to find where the boundary tie group ends. Consequently, `WITH TIES` does not automatically cost the same as `LIMIT N`.

Queries using `RANK` or `DENSE_RANK` may have to sort or partition a large dataset before filtering by rank. Large tables and per-group Top N queries need well-chosen indexes, and may warrant periodic summary/snapshot tables or query patterns benchmarked against application requirements. No single formulation is guaranteed fastest across every engine.

### 14.2. Top N per Group and Indexes

For per-team Top N by score, an index such as:

```sql
CREATE INDEX idx_ranking_scores_team_points
    ON ranking_scores (team, points DESC NULLS LAST, member_id ASC);
```

can help certain plans on large datasets, yet does not guarantee eliminating all sorting or window passes. Measure real queries, because indexes also consume disk space and write overhead whenever `points` updates.

### 14.3. Deep Pagination with OFFSET

`LIMIT 20 OFFSET 100000` may need to scan or discard a vast number of rows before returning 20 rows, depending on plan and indexes. If the app scrolls sequentially through a long list, keyset pagination is often worth considering; if it must “jump to page 500”, different design trade-offs apply. Choose based on how users actually navigate data.

## 15. Common Mistakes with Top N and Ties

| Pattern or assumption | What can go wrong | How to handle |
| --- | --- | --- |
| `LIMIT 3` without `ORDER BY` | “Top 3 rows” has no defined criterion | Always specify business order |
| `ORDER BY score DESC LIMIT 3` with tied scores | Undefined which row wins at the cutoff | Add a unique tie-breaker if strictly 3 rows needed |
| `ORDER BY score DESC, id FETCH FIRST 3 ROWS WITH TIES` | Unique ID eliminates score ties | Select ties inside by score; sort by ID outside |
| Using `DENSE_RANK <= 3` for “top 3 positions with ties” | May return too many score tiers | Use `RANK <= 3` or `WITH TIES` |
| Using `RANK <= 3` for “top 3 score levels” | May miss the 3rd level if ranks skipped | Use `DENSE_RANK <= 3` |
| Final `LIMIT 2` for top 2 per team | Returns only 2 rows overall | Use window function with `PARTITION BY team` |
| Applying `LIMIT` to transactions before `SUM` by customer | Ranks individual transactions instead of customers | Aggregate to target grain before ranking |
| Ignoring `NULL` under PostgreSQL `DESC` | Unscored members may rank first | Filter `IS NOT NULL` or specify `NULLS LAST` |
| `OFFSET` when data changes between pages | Can duplicate or skip rows | Total order, keyset, or snapshot per goal |
| `ROW_NUMBER` without tie-breaker among ties | Numbering 1/2 across ties may shift | Add unique tie-breaker in `OVER ORDER BY` |
| Treating WITH TIES like fixed N-row pagination | Results can far exceed N rows | Document variable page size or use fixed pagination |
| Assuming largest ID is newest | ID does not always reflect business time | Use proper timestamp/period column plus tie-breaker |

## 16. Practice Exercises with Answers

The exercises below use `ranking_scores` from Section 2, unless `demo_sales` is explicitly specified.

### Exercise 1 — Strictly Top 3 Highest Scorers

Requirement: on tied scores, smaller `member_id` comes first.

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3;
```

**Answer:** An (980), Khoa (950), Binh (920). Chi also scored 920 yet lands fourth by ID.

### Exercise 2 — Top 3 Positions, Keeping Ties

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC
FETCH FIRST 3 ROWS WITH TIES;
```

**Answer:** An, Khoa, Binh, Chi — **4 rows**. Both members at 920 are kept because they sit on the 3rd-place boundary.

### Exercise 3 — What If member_id Is Added to FETCH WITH TIES?

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
FETCH FIRST 3 ROWS WITH TIES;
```

**Answer:** Only An, Khoa, Binh — **3 rows**. Chi does not tie with Binh on **the full pair (points, member_id)**. If business defines ties by `points`, this query violates the requirement.

### Exercise 4 — Difference Between RANK and DENSE_RANK at N = 4

Predict the counts returned by:

```sql
WITH ranked AS (
    SELECT member_id, display_name, points,
           RANK() OVER (ORDER BY points DESC) AS r,
           DENSE_RANK() OVER (ORDER BY points DESC) AS dr
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT
    COUNT(*) FILTER (WHERE r <= 4) AS rank_count,
    COUNT(*) FILTER (WHERE dr <= 4) AS dense_count
FROM ranked;
```

**PostgreSQL Answer:** `rank_count = 4`; `dense_count = 6`. Score 880 is rank 5 under `RANK` yet level 4 under `DENSE_RANK`. Aggregate `FILTER` is supported in PostgreSQL; on unsupported engines, use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`.

### Exercise 5 — Top 2 per Team with Ties

```sql
WITH ranked AS (
    SELECT team, display_name, points, member_id,
           RANK() OVER (
               PARTITION BY team ORDER BY points DESC
           ) AS team_rank
    FROM ranking_scores
    WHERE points IS NOT NULL
)
SELECT team, display_name, points
FROM ranked
WHERE team_rank <= 2
ORDER BY team, points DESC, member_id;
```

**Answer:** Sales has An, Binh, Chi; Support has Khoa, Lam, Minh. Each team returns 3 rows because two members tie at rank 2.

### Exercise 6 — Top 3 Score Levels per Team

Replace `RANK` in Exercise 5 with `DENSE_RANK` and filter `<= 3`. Who is selected?

**Answer:** Sales has An (980), Binh & Chi (920), Dung & Hanh (860); Support has Khoa (950), Lam & Minh (880), Nga (720). These are the **top three distinct score levels** in each team.

### Exercise 7 — Paginating Strictly 3 Rows

Page 1 under `points DESC, member_id ASC` is An, Khoa, Binh. Write the query for page 2 using `OFFSET`.

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
ORDER BY points DESC, member_id ASC
LIMIT 3 OFFSET 3;
```

**Answer:** Chi, Lam, Minh. Having Binh and Chi on separate pages **is not a bug** when the contract specifies fixed 3-row pages.

### Exercise 8 — Paginating with Keyset

Page 1 ended at `(points = 920, member_id = 2)`. Fetch the next three rows without using `OFFSET`.

```sql
SELECT member_id, display_name, points
FROM ranking_scores
WHERE points IS NOT NULL
  AND (
      points < 920
      OR (points = 920 AND member_id > 2)
  )
ORDER BY points DESC, member_id ASC
LIMIT 3;
```

**Answer:** Chi, Lam, Minh. In a real app, cursor parameters come from the previous page's last row rather than hardcoded 920 and 2.

### Exercise 9 — Revenue Grouping

In `demo_sales`, customers 101, 102, and 104 each have paid totals of 200; customer 103 has 180; customer 105's 300 transaction was cancelled. What does `FETCH FIRST 2 ROWS WITH TIES` after `GROUP BY customer_id` return?

**Answer:** 101, 102, 104 — all three customers tied at 200. Choosing `LIMIT 2` with tie-breaker `customer_id ASC` returns only 101 and 102.

### Exercise 10 — What If NULL Scores Are Not Filtered Out?

In PostgreSQL:

```sql
SELECT display_name, points
FROM ranking_scores
ORDER BY points DESC, member_id ASC
LIMIT 2;
```

**Answer:** `points IS NULL` rows appear first under default `DESC` sorting; with tie-breaker `member_id ASC`, Phuc (11) and Quynh (12) are returned. To get the highest scorers, add `WHERE points IS NOT NULL` or `ORDER BY points DESC NULLS LAST`, depending on missing-data rules.

### Exercise 11 — Conflicting Requirements

A dataset has 100 people tied at the top score. Product asks for “**strictly 20 people** per page and **never split any tied-score group across pages**”. Can both hold simultaneously for all inputs?

**Answer:** No. A 100-person tie group already exceeds a 20-row page size. Clarify the priority: fixed 20-row pages that may split ties, keeping ties intact with variable page sizes (potentially far exceeding 20), or changing group presentation rules.

## 17. Workflow for Choosing a Top N Solution

When asked to “fetch top rows”, follow these steps in order:

1. **Define the ranked entity:** a base row, a customer after `GROUP BY`, an order, or a group?
2. **Define ranking criteria:** highest score, newest timestamp, highest revenue, largest quantity… and `ASC`/`DESC` direction.
3. **Define `NULL` rules:** excluded from ranking, sorted last, or mapped per business rule?
4. **Define tie policy:** strictly N rows, N positions with ties, or N distinct value tiers?
5. **Define scope:** entire table or per team/group?
6. **Choose the tool:** `LIMIT/FETCH ... ONLY` for N rows; `WITH TIES` or `RANK` for N positions with ties; `DENSE_RANK` for N value levels; `PARTITION BY` for per-group ranking.
7. **Define presentation order:** for strictly N reproducible rows, use a unique tie-breaker; for preserving score ties, apply the tie-breaker only in an outer sort layer.
8. **If paginating:** decide fixed-size pages vs. tie-group pages, use `OFFSET` or keyset appropriately, and address cross-page data consistency.
9. **Test with boundary-tie data:** verify row counts, selected names/IDs, and missing scores before optimizing.
10. **Measure performance on the real DBMS:** inspect `EXPLAIN`, index ordering, and tie-group sizes at scale.

The core lesson is that **“top N” has no single definition**. `LIMIT` and `ROW_NUMBER` solve fixed row counts; `WITH TIES` and `RANK` preserve boundary ties by position; `DENSE_RANK` selects distinct rank levels. Separating ranking criteria, tie criteria, and display order ensures your SQL expresses requirements accurately and users understand why results may sometimes exceed N rows.

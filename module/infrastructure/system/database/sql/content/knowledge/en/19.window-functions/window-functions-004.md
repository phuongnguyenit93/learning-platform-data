# NTILE, PERCENT_RANK, and CUME_DIST

## 1. Three window functions answering three different questions

In SQL reporting, simply retrieving scores, revenue, or quantities is often not enough. You also want to know **where a value stands relative to other values**:

- "Divide all salespeople into four revenue tiers with nearly equal headcount."
- "What is a student's relative rank position within the class?"
- "Up through this score level, what percentage of students scored at or above this mark?"

These three needs correspond to three common window functions:

| Function | Core question | Return value |
| --- | --- | --- |
| `NTILE(k)` | If rows are ordered and divided into `k` groups of nearly equal size, which group does this row belong to? | Integer from `1` up to at most `k` |
| `PERCENT_RANK()` | What is the row's **relative rank position** within its partition? | Number from `0` to `1` |
| `CUME_DIST()` | What is the **cumulative fraction of rows** positioned ahead of or tied with this row? | Number greater than `0` and at most `1` |

All three use the `OVER (...)` syntax. They **do not collapse** a group into one row like `GROUP BY`, but instead keep the input rows intact and **append computed columns**.

General example:

~~~sql
SELECT
    student_id,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id
    ) AS score_quartile,
    PERCENT_RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS percent_rank,
    CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cume_dist
FROM exam_scores;
~~~

The three functions look similar because all rely on ordering, yet **how they treat ranks, row counts, and equal values differs substantially**. In particular, `NTILE` can split two rows with the **same score** into **two different buckets**, whereas `PERCENT_RANK` and `CUME_DIST` always return the **same value for rows tied** under their own `ORDER BY`.

In this lesson, `ORDER BY score DESC` means **higher scores come first**. Consequently, `NTILE(4) = 1` is the top-scoring group, while a **small** `PERCENT_RANK` or `CUME_DIST` indicates a position near the top of the list — not "a low score percentage".

## 2. Preparing data with ties and unequal group sizes

Create the `exam_scores` table storing scores for three cohorts: `A` with 8 students, `B` with 5 students, and `C` with 1 student.

The main examples use standard SQL supporting window functions such as PostgreSQL, MySQL 8+, SQL Server, Oracle, or SQLite versions with window function support. Minor DDL syntax adjustments may be needed depending on the DBMS.

~~~sql
CREATE TABLE exam_scores (
    student_id   INTEGER PRIMARY KEY,
    student_name VARCHAR(60) NOT NULL,
    cohort_code  VARCHAR(10) NOT NULL,
    score        INTEGER NOT NULL,
    CONSTRAINT chk_exam_score
        CHECK (score BETWEEN 0 AND 100)
);

INSERT INTO exam_scores (
    student_id, student_name, cohort_code, score
)
VALUES
    (101, 'An',    'A', 95),
    (102, 'Binh',  'A', 90),
    (103, 'Chi',   'A', 90),
    (104, 'Dung',  'A', 80),
    (105, 'Ha',    'A', 75),
    (106, 'Lan',   'A', 75),
    (107, 'Minh',  'A', 60),
    (108, 'Nam',   'A', 40),
    (201, 'Hoa',   'B', 88),
    (202, 'Khanh', 'B', 88),
    (203, 'Linh',  'B', 70),
    (204, 'Phong', 'B', 65),
    (205, 'Quynh', 'B', 50),
    (301, 'Trang', 'C', 77);
~~~

A query simply to inspect the data in order:

~~~sql
SELECT
    cohort_code,
    student_id,
    student_name,
    score
FROM exam_scores
ORDER BY cohort_code, score DESC, student_id;
~~~

| Cohort | ID | Name | Score |
| --- | ---: | --- | ---: |
| A | 101 | An | 95 |
| A | 102 | Binh | 90 |
| A | 103 | Chi | 90 |
| A | 104 | Dung | 80 |
| A | 105 | Ha | 75 |
| A | 106 | Lan | 75 |
| A | 107 | Minh | 60 |
| A | 108 | Nam | 40 |
| B | 201 | Hoa | 88 |
| B | 202 | Khanh | 88 |
| B | 203 | Linh | 70 |
| B | 204 | Phong | 65 |
| B | 205 | Quynh | 50 |
| C | 301 | Trang | 77 |

The dataset intentionally includes these cases:

1. **Tied scores:** Binh and Chi both scored 90; Ha and Lan both scored 75; Hoa and Khanh both scored 88.
2. **Non-divisible group size:** cohort B has 5 students that may need to be split into 4 buckets.
3. **Group smaller than bucket count:** cohort C has only 1 student.
4. **Cross-partition differences:** the same score can hold different relative positions when evaluated within its own cohort vs across all students.

All examples below use this **initial dataset**, unless a section explicitly states it is examining hypothetical data.

## 3. Reviewing OVER, PARTITION BY, and ORDER BY

A window function typically has the form:

~~~sql
<function_name>(<parameters_if_any>) OVER (
    PARTITION BY <partition_column>
    ORDER BY <sort_column> ASC|DESC
)
~~~

### PARTITION BY: what scope are we comparing against?

~~~sql
PARTITION BY cohort_code
~~~

splits rows into **independent calculation partitions**:

~~~text
Cohort A: 8 students
Cohort B: 5 students
Cohort C: 1 student

Each partition computes NTILE / PERCENT_RANK / CUME_DIST independently.
~~~

`PARTITION BY` is not the same as `GROUP BY`:

- `GROUP BY` typically collapses multiple rows into **one row per group** when aggregating.
- `PARTITION BY` inside `OVER` keeps **individual student rows**, merely defining the scope over which the window function evaluates related rows.

If you omit `PARTITION BY`:

~~~sql
NTILE(4) OVER (ORDER BY score DESC, student_id)
~~~

then all **14 students** are ranked together rather than split by cohort. The result now means "position across the entire exam", rather than "position within the cohort".

### ORDER BY inside OVER: which direction?

With:

~~~sql
ORDER BY score DESC
~~~

**higher scores come first, lower scores later**. Switching to `ASC` puts **lower scores first**.

All three functions in this lesson depend heavily on understanding which ordering they use. On the exact same dataset, changing `DESC` to `ASC` flips the meaning of buckets and distribution fractions.

### ORDER BY inside OVER does not replace the outer SELECT's ORDER BY

Example:

~~~sql
SELECT
    student_id,
    score,
    NTILE(4) OVER (ORDER BY score DESC, student_id) AS bucket
FROM exam_scores;
~~~

Without an **outermost** `ORDER BY`, the DBMS **does not guarantee** rows will be returned in score order, even though the function computed buckets by score.

For deterministic output, write:

~~~sql
SELECT
    student_id,
    score,
    NTILE(4) OVER (ORDER BY score DESC, student_id) AS bucket
FROM exam_scores
ORDER BY score DESC, student_id;
~~~

There are two separate roles:

- `ORDER BY` inside `OVER` governs the **analytical calculation**.
- `ORDER BY` at the end of the query governs **row display order**.

## 4. NTILE(k): splitting an ordered list into k buckets

### 4.1. Syntax

~~~sql
NTILE(4) OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC, student_id ASC
)
~~~

`NTILE(4)` divides each partition into **4 groups of nearly equal row counts**. Groups are numbered starting from **1** in the specified order.

For example, cohort A has 8 people. Split into 4 buckets:

~~~text
Descending score order — cohort A:

Position   1    2  |  3    4  |  5    6  |  7    8
Student  101  102  | 103  104 | 105  106 | 107  108
Score     95   90  |  90   80 |  75   75 |  60   40
Bucket     1    1  |   2    2 |   3    3 |   4    4
~~~

SQL example:

~~~sql
SELECT
    student_id,
    student_name,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id ASC
    ) AS bucket4
FROM exam_scores
WHERE cohort_code = 'A'
ORDER BY score DESC, student_id;
~~~

| ID | Name | Score | bucket4 |
| ---: | --- | ---: | ---: |
| 101 | An | 95 | 1 |
| 102 | Binh | 90 | 1 |
| 103 | Chi | 90 | 2 |
| 104 | Dung | 80 | 2 |
| 105 | Ha | 75 | 3 |
| 106 | Lan | 75 | 3 |
| 107 | Minh | 60 | 4 |
| 108 | Nam | 40 | 4 |

**Crucial point:** Binh and Chi **both scored 90**, yet land in **two different buckets**. `NTILE` divides by **sorted row position**, and does not guarantee keeping tied rows together.

In this example, `student_id ASC` serves as a **tiebreaker** so the ordering between tied students is deterministic. Removing `student_id` from `NTILE`'s `ORDER BY` lets the engine order Binh and Chi arbitrarily, meaning who lands in bucket 1 vs bucket 2 can shift if the execution plan changes.

### 4.2. How do row counts differ across buckets?

Suppose a partition has `N` rows and requests `k` buckets, where `k` is a positive integer.

When `N >= k`, let:

\[
q=\left\lfloor\frac{N}{k}\right\rfloor,\qquad r=N\bmod k
\]

Then:

- The **first** `r` buckets have `q + 1` rows.
- The remaining `k - r` buckets have `q` rows.
- Bucket sizes never differ by more than 1 row.

For example, cohort B has `N = 5`, `k = 4`:

~~~text
5 = 4 × 1 + 1

Bucket 1: 2 people
Bucket 2: 1 person
Bucket 3: 1 person
Bucket 4: 1 person
~~~

Query:

~~~sql
SELECT
    student_id,
    student_name,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id
    ) AS bucket4
FROM exam_scores
WHERE cohort_code = 'B'
ORDER BY score DESC, student_id;
~~~

| ID | Name | Score | bucket4 |
| ---: | --- | ---: | ---: |
| 201 | Hoa | 88 | 1 |
| 202 | Khanh | 88 | 1 |
| 203 | Linh | 70 | 2 |
| 204 | Phong | 65 | 3 |
| 205 | Quynh | 50 | 4 |

The first bucket gets two rows, and the later buckets get one row each. The last bucket does not receive the extra row: **remainder rows are distributed starting from the first bucket**.

### 4.3. When bucket count exceeds row count

Cohort C has only one student. With `NTILE(4)`:

~~~sql
SELECT
    student_id,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id
    ) AS bucket4
FROM exam_scores
WHERE cohort_code = 'C';
~~~

Result: Trang, ID `301`, gets `bucket4 = 1`.

Even though 4 buckets were requested, there is only one row, so **only bucket label 1 appears** in the output; there are no rows to carry labels 2, 3, or 4. Similarly, if a partition has 3 rows and `NTILE(10)`, only labels `1, 2, 3` appear.

**`NTILE(k)` does not synthesize empty rows for unpopulated buckets.** If a report must display empty buckets as well, generate a bucket dimension table or number series separately and join it with the computed results.

### 4.4. NTILE(3) and NTILE(4) split differently

For cohort A with 8 rows:

| Bucket | `NTILE(3)` | `NTILE(4)` |
| --- | --- | --- |
| 1 | 3 rows: 101, 102, 103 | 2 rows: 101, 102 |
| 2 | 3 rows: 104, 105, 106 | 2 rows: 103, 104 |
| 3 | 2 rows: 107, 108 | 2 rows: 105, 106 |
| 4 | None since only 3 buckets | 2 rows: 107, 108 |

`NTILE(3)` is often described as terciles by row order; `NTILE(4)` as quartiles; `NTILE(10)` as deciles. Those terms refer to **nearly equal-sized row buckets**, not interpolated statistical percentile values of the scores.

### 4.5. The parameter k must be valid

`NTILE(0)` or `NTILE(-2)` makes no sense: the bucket count must be a **positive integer** per DBMS rules. Support for expressions, dynamic parameters, large integers, or `NULL` as `k` varies across database systems.

When a client/API lets users choose `k`, **validate `k > 0`**, enforce a sensible upper bound, and pass parameters safely via the driver's parameterization mechanism. Never build SQL by concatenating untrusted user input.

## 5. PERCENT_RANK(): relative rank position

### 5.1. Formula

`PERCENT_RANK()` takes no arguments inside parentheses. It is computed from the row's **`RANK()`** within the same partition:

\[
\operatorname{PERCENT\_RANK}
=\frac{\operatorname{RANK}-1}{N-1},\qquad N>1
\]

Where:

- `N` is the total number of rows in the **partition**.
- `RANK` is the row's rank under `ORDER BY` inside `OVER`.
- When a partition has **only one row** (`N = 1`), `PERCENT_RANK()` returns **0** rather than dividing by zero.

`RANK()` assigns the same rank to rows **equal across all `ORDER BY` expressions** and leaves gaps for positions occupied by ties. For cohort A's scores:

~~~text
Score:        95  90  90  80  75  75  60  40
RANK():        1   2   2   4   5   5   7   8
PERCENT_RANK:  0  1/7 1/7 3/7 4/7 4/7 6/7  1
~~~

This is why `PERCENT_RANK` is derived from `RANK()`, **not from `ROW_NUMBER()` or `DENSE_RANK()`**.

### 5.2. Detailed calculation example in cohort A

~~~sql
SELECT
    student_id,
    student_name,
    score,
    RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS score_rank,
    PERCENT_RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS percent_rank
FROM exam_scores
WHERE cohort_code = 'A'
ORDER BY score DESC, student_id;
~~~

Result (displayed rounded to 6 decimal places):

| ID | Score | score_rank | percent_rank |
| ---: | ---: | ---: | ---: |
| 101 | 95 | 1 | 0.000000 |
| 102 | 90 | 2 | 0.142857 |
| 103 | 90 | 2 | 0.142857 |
| 104 | 80 | 4 | 0.428571 |
| 105 | 75 | 5 | 0.571429 |
| 106 | 75 | 5 | 0.571429 |
| 107 | 60 | 7 | 0.857143 |
| 108 | 40 | 8 | 1.000000 |

Cohort A has `N = 8`, so the denominator is `N - 1 = 7`. For score 80:

\[
\frac{\operatorname{RANK}-1}{N-1}
=\frac{4-1}{8-1}
=\frac{3}{7}
\approx0.428571
\]

For the two students scoring 90, `RANK = 2` for both:

\[
\frac{2-1}{8-1}=\frac{1}{7}\approx0.142857
\]

**Do not interpret `0.142857` as "the student scored 14.29% of the points".** It is the **relative rank position** in the descending-ordered list, computed from `RANK`.

### 5.3. Meaning of 0 and 1

With `ORDER BY score DESC`:

- The 1st-ranked student has `PERCENT_RANK = 0`.
- The lowest-scoring student **when untied at the bottom** has `PERCENT_RANK = 1`.
- Tied students receive the **same `PERCENT_RANK`**, because they share the same `RANK`.
- When **all rows have the same score**, every row has `RANK = 1`, so `PERCENT_RANK = 0`.
- With a **single row**, the result is also `0`.

A counterintuitive property: **`PERCENT_RANK` is not guaranteed to reach 1** if the lowest-scoring rows tie with one another.

Hypothetical example with four descending scores:

~~~text
Score:         90   80   70   70
RANK:           1    2    3    3
PERCENT_RANK:   0  1/3  2/3  2/3
~~~

The highest value in `percent_rank` is `2/3`, not `1`. Why: both bottom rows share `RANK = 3`, and no row has `RANK = 4`.

### 5.4. Switching to ASC flips the interpretation

If you write:

~~~sql
PERCENT_RANK() OVER (
    PARTITION BY cohort_code
    ORDER BY score ASC
)
~~~

then the **lowest** score gets `PERCENT_RANK = 0`, and the relative rank increases with score. Hence the question "what is the student's percentile rank?" is **ambiguous** unless you specify whether ordering goes **low-to-high** or **high-to-low**.

For example, a UI showing "higher percentile is better" may choose `ORDER BY score ASC` and label the value clearly as **relative rank position**, rather than assuming it literally means "percentage of students beaten" in all tied scenarios.

## 6. CUME_DIST(): cumulative distribution by order

### 6.1. Formula and meaning

`CUME_DIST()` stands for **cumulative distribution**. For a row in a partition of `N` rows:

\[
\operatorname{CUME\_DIST}
=\frac{\text{number of rows preceding or tied with the current row}}{N}
\]

If `ORDER BY score DESC`, "preceding or tied" means rows with a score **greater than or equal to** the current score. Therefore:

\[
\operatorname{CUME\_DIST}(x)
=\frac{\#\{\text{rows with score}\ge x\}}{N}
\]

With `ORDER BY score ASC`, the direction reverses:

\[
\operatorname{CUME\_DIST}(x)
=\frac{\#\{\text{rows with score}\le x\}}{N}
\]

These two illustrative formulas assume `score` is the sole `ORDER BY` key and is non-`NULL` as in our sample table. If ordering involves multiple expressions or `NULL`s, you must consider the **full ordering and peer relation** of rows, not just a single numeric comparison on score.

### 6.2. Cohort A example

~~~sql
SELECT
    student_id,
    student_name,
    score,
    CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cume_dist
FROM exam_scores
WHERE cohort_code = 'A'
ORDER BY score DESC, student_id;
~~~

Result:

| Score | Rows with score ≥ this level | N | cume_dist |
| ---: | ---: | ---: | ---: |
| 95 | 1 | 8 | 0.125000 |
| 90 | 3 | 8 | 0.375000 |
| 90 | 3 | 8 | 0.375000 |
| 80 | 4 | 8 | 0.500000 |
| 75 | 6 | 8 | 0.750000 |
| 75 | 6 | 8 | 0.750000 |
| 60 | 7 | 8 | 0.875000 |
| 40 | 8 | 8 | 1.000000 |

Step-by-step calculation:

- Score `95`: only `1` student scored at least 95 → `1/8 = 0.125`.
- Score `90`: `3` students scored at least 90 (95, 90, 90) → `3/8 = 0.375`.
- Score `75`: `6` students scored at least 75 → `6/8 = 0.75`.
- Score `40`: all `8` students scored at least 40 → `8/8 = 1`.

Both students tied at `90` receive `0.375`; both students tied at `75` receive `0.75`. The function evaluates up to the **end of the peer group** in the chosen order.

### 6.3. Difference from PERCENT_RANK

For a student with score `90` in cohort A:

- `PERCENT_RANK = (2-1)/(8-1) = 1/7 ≈ 0.142857`.
- `CUME_DIST = 3/8 = 0.375`.

`PERCENT_RANK` takes the **first rank position of the peer group** and normalizes by `N - 1`. `CUME_DIST` takes the **row count through the end of the peer group** divided by `N`.

Never use the two functions interchangeably under a vague phrase like "percent ahead of others": **both their tie handling and their denominators differ**.

### 6.4. Boundary properties

`CUME_DIST` has several useful properties:

- On a non-empty partition, the result is **greater than 0** and **at most 1**.
- The last row and all rows in the last peer group have `CUME_DIST = 1`.
- If the entire partition shares the same sort key value, every row has `CUME_DIST = 1`.
- If the partition has only one row, the result is `1`.
- With a tied group at the very top, the minimum value can be **greater than `1/N`**, because the top group contains multiple rows.

Cohort B has two students tied at 88 at the top out of 5 students. Hence `CUME_DIST` for **both** is `2/5 = 0.4`, not `1/5 = 0.2`.

## 7. Comparing all three functions side by side

Now use one query to compare the entire dataset:

~~~sql
SELECT
    cohort_code,
    student_id,
    student_name,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id ASC
    ) AS bucket4,
    RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS score_rank,
    PERCENT_RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS percent_rank,
    CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cume_dist
FROM exam_scores
ORDER BY cohort_code, score DESC, student_id;
~~~

Read the results below in **highest score first** order. Decimals are shown rounded to 6 places; exact precision/floating-point types returned by a DBMS may vary.

### Cohort A — 8 students

| ID | Score | NTILE(4) | RANK | PERCENT_RANK | CUME_DIST |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 95 | 1 | 1 | 0.000000 | 0.125000 |
| 102 | 90 | 1 | 2 | 0.142857 | 0.375000 |
| 103 | 90 | 2 | 2 | 0.142857 | 0.375000 |
| 104 | 80 | 2 | 4 | 0.428571 | 0.500000 |
| 105 | 75 | 3 | 5 | 0.571429 | 0.750000 |
| 106 | 75 | 3 | 5 | 0.571429 | 0.750000 |
| 107 | 60 | 4 | 7 | 0.857143 | 0.875000 |
| 108 | 40 | 4 | 8 | 1.000000 | 1.000000 |

Observations:

- Binh and Chi both scored 90, so their **`RANK`, `PERCENT_RANK`, and `CUME_DIST` are identical**.
- However, Binh gets `bucket4 = 1` and Chi gets `bucket4 = 2` because they sit on a `NTILE(4)` bucket boundary.
- Score 95 has `PERCENT_RANK = 0` yet `CUME_DIST = 0.125`.
- Score 40 has both `PERCENT_RANK` and `CUME_DIST` equal to 1.

### Cohort B — 5 students

| ID | Score | NTILE(4) | RANK | PERCENT_RANK | CUME_DIST |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 201 | 88 | 1 | 1 | 0.000000 | 0.400000 |
| 202 | 88 | 1 | 1 | 0.000000 | 0.400000 |
| 203 | 70 | 2 | 3 | 0.500000 | 0.600000 |
| 204 | 65 | 3 | 4 | 0.750000 | 0.800000 |
| 205 | 50 | 4 | 5 | 1.000000 | 1.000000 |

Observations:

- The two top scorers tie for rank 1 → `PERCENT_RANK = 0`.
- The top two represent `2/5 = 40%` of rows → `CUME_DIST = 0.4` for both.
- `NTILE(4)` splits the 5 rows into sizes **2–1–1–1**.

### Cohort C — 1 student

| ID | Score | NTILE(4) | RANK | PERCENT_RANK | CUME_DIST |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 301 | 77 | 1 | 1 | 0.000000 | 1.000000 |

With a single-row partition:

- `NTILE(4) = 1`.
- `PERCENT_RANK() = 0`.
- `CUME_DIST() = 1`.

These three values are **consistent**: first bucket, first relative rank position, and 100% of the partition's rows included in the cumulative distribution.

## 8. Ties: the single biggest difference when classifying

### 8.1. Tiebreakers in NTILE

`NTILE` must split **individual rows** into buckets. When two students tie at 90 right on the boundary between two buckets, it is mathematically impossible to guarantee both **nearly equal bucket sizes** and **keeping all tied rows in the same bucket** in every case.

In cohort A, `NTILE(4)` divides 8 students into 4 buckets of 2 each. Ordering by:

~~~sql
ORDER BY score DESC, student_id ASC
~~~

places Binh (ID 102) before Chi (ID 103), putting Binh in bucket 1 and Chi in bucket 2. Reversing the tiebreaker to `student_id DESC` swaps who lands in each bucket without changing scores or the fact that they tied on score.

If fairness rules require **two tied students to always land in the same tier**, `NTILE` may be **unsuitable** as the sole criterion.

### 8.2. Tiebreakers also alter the peer group of PERCENT_RANK and CUME_DIST

This is an easy design mistake to make:

~~~sql
-- This treats every distinct student_id as a distinct ordering step.
PERCENT_RANK() OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC, student_id ASC
)
~~~

Because `student_id` is unique, **no two rows tie across the full `ORDER BY` list anymore**. Two people with 90 points now receive **different** percent ranks despite having equal scores.

Compare:

~~~sql
-- Keep tied scores as one peer group:
PERCENT_RANK() OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC
)

-- Break ties by ID, changing the analysis:
PERCENT_RANK() OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC, student_id ASC
)
~~~

In many problems:

- Use `ORDER BY score DESC, student_id` **only for `NTILE`** so bucket assignment is deterministic.
- Use `ORDER BY score DESC` **for `PERCENT_RANK` and `CUME_DIST`** so students with the same score receive the same value.

Having two different `ORDER BY` clauses in the same query is **intentional**, not inconsistent. They serve two distinct requirements: deterministic row splitting vs preserving score ties.

### 8.3. Grouping without splitting ties

If the goal is "equal scores must receive the same classification label", consider basing the grouping on a function that respects peer groups:

~~~sql
SELECT
    cohort_code,
    student_id,
    score,
    PERCENT_RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS rank_position,
    CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cumulative_share
FROM exam_scores
ORDER BY cohort_code, score DESC, student_id;
~~~

Then apply business thresholds in an outer query rather than forcing strictly 25% of rows into every group at all costs.

Note: threshold-based grouping on `PERCENT_RANK` or `CUME_DIST` **does not guarantee nearly equal headcount per group**. That is a deliberate trade-off driven by requirements, not a calculation bug.

## 9. "Top 25%" can mean three different things

Consider cohort A with 8 students and scores `95, 90, 90, 80, 75, 75, 60, 40`.

We can interpret "top 25%" under three different policies:

### Policy A — NTILE(4) = 1: pick a row count closest to 25%

~~~sql
WITH ranked AS (
    SELECT
        student_id,
        student_name,
        cohort_code,
        score,
        NTILE(4) OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC, student_id
        ) AS bucket4
    FROM exam_scores
)
SELECT student_id, student_name, score
FROM ranked
WHERE cohort_code = 'A'
  AND bucket4 = 1
ORDER BY score DESC, student_id;
~~~

Result: **An (95), Binh (90)**.

Total `2/8 = 25%` of students. Yet Chi also scored 90 and was excluded due to the bucket boundary. If a scholarship policy forbids splitting tied scorers, this approach fails the fairness requirement.

### Policy B — PERCENT_RANK() ≤ 0.25: keep everyone whose relative rank is within threshold

~~~sql
WITH ranked AS (
    SELECT
        student_id,
        student_name,
        cohort_code,
        score,
        PERCENT_RANK() OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC
        ) AS pr
    FROM exam_scores
)
SELECT student_id, student_name, score, pr
FROM ranked
WHERE cohort_code = 'A'
  AND pr <= 0.25
ORDER BY score DESC, student_id;
~~~

Result: **An (95), Binh (90), Chi (90)**.

Three people selected, i.e., `3/8 = 37.5%` of rows. This **never splits ties**, though headcount can exceed 25%.

### Policy C — CUME_DIST() ≤ 0.25: take only tie groups whose cumulative share stays within threshold

~~~sql
WITH ranked AS (
    SELECT
        student_id,
        student_name,
        cohort_code,
        score,
        CUME_DIST() OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC
        ) AS cd
    FROM exam_scores
)
SELECT student_id, student_name, score, cd
FROM ranked
WHERE cohort_code = 'A'
  AND cd <= 0.25
ORDER BY score DESC, student_id;
~~~

Result: **only An (95)**, because:

- An has `CUME_DIST = 1/8 = 0.125`.
- Binh and Chi both scored 90 and have `CUME_DIST = 3/8 = 0.375`, exceeding 0.25.

Only `1/8 = 12.5%` of rows are selected.

### Comparing the three policies

| Policy | Cohort A students selected | Headcount | Can it split equal scores? |
| --- | --- | ---: | --- |
| `NTILE(4) = 1` | An, Binh | 2 | **Yes, possibly** |
| `PERCENT_RANK() <= 0.25` | An, Binh, Chi | 3 | No, if `ORDER BY score` |
| `CUME_DIST() <= 0.25` | An | 1 | No, if `ORDER BY score` |

All three results are **valid SQL**, yet they implement **three different policy definitions**.

When a business requirement merely says "top 25%", clarify whether priority goes to **exact headcount**, **not splitting ties**, or **admitting a full tie group only when it does not exceed the cap**. If you need a **score value at the 25th, 50th, or 75th percentile**, you may need percentile functions such as `PERCENTILE_CONT`/`PERCENTILE_DISC` where supported — those are **not synonymous with `NTILE`**.

## 10. Quantiles, ranks, and cumulative distributions are not the same quantity

Several terms are easily confused:

- **Rank:** ordinal position in an ordering.
- **Percent rank:** normalized rank via `(rank - 1) / (N - 1)`.
- **Cumulative distribution:** fraction of rows preceding or tied in the defined ordering.
- **Quantile / percentile threshold:** a cutoff value splitting a distribution by interpolation or selecting an observed point.
- **NTILE bucket:** a group label from 1 to `k` created by dividing **sorted rows**, not directly returning a percentile cutoff score.

### Example at the same score level

In cohort A, consider score `90`:

~~~text
Scores sorted DESC: 95 | 90 90 | 80 | 75 75 | 60 | 40

RANK(90) = 2
PERCENT_RANK(90) = (2 - 1) / (8 - 1) = 1/7
CUME_DIST(90) = 3 / 8
NTILE(4): the two 90-point rows land in buckets 1 and 2
~~~

You cannot summarize all of these as "90 is in the 14% group" or "90 is at the 37.5th percentile" without stating the **sort direction** and **metric definition**.

If a stakeholder wants a **score distribution chart**, `CUME_DIST` ordered by `score ASC` is easy to explain as "proportion of students scoring ≤ this level". If they want **headcount-balanced groups** by sales, `NTILE` is often handier. If they want **relative leaderboard position**, `PERCENT_RANK` fits well.

## 11. Filtering at the right time: before or after the window function?

### 11.1. Never place window functions directly in same-level WHERE

A query like:

~~~sql
-- Invalid in standard SQL:
SELECT student_id, score
FROM exam_scores
WHERE NTILE(4) OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC
) = 1;
~~~

is invalid in mainstream DBMSs: `WHERE` is semantically evaluated before the window function stage.

The proper pattern is computing the window inside a **CTE or derived table** `SELECT`, then filtering in the outer query:

~~~sql
WITH ranked AS (
    SELECT
        student_id,
        student_name,
        cohort_code,
        score,
        NTILE(4) OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC, student_id
        ) AS bucket4
    FROM exam_scores
)
SELECT
    student_id,
    student_name,
    cohort_code,
    score
FROM ranked
WHERE bucket4 = 1
ORDER BY cohort_code, score DESC, student_id;
~~~

Here partitions A, B, and C are evaluated in full before filtering buckets in the **outer query**.

### 11.2. Filtering data before the window changes denominators and buckets

Compare two goals:

**Goal 1:** "Among students **scoring 70 or above**, divide them into buckets."

~~~sql
SELECT
    cohort_code,
    student_id,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id
    ) AS bucket_among_passing
FROM exam_scores
WHERE score >= 70
ORDER BY cohort_code, score DESC, student_id;
~~~

`WHERE score >= 70` removes low-scoring rows **before `NTILE` is computed**. Cohort A drops to 6 people; B to 3; C stays at 1. Buckets reflect **passing students**, not the original full cohort.

**Goal 2:** "Compute buckets across **the entire cohort**, then display only students scoring 70 or above."

~~~sql
WITH all_ranked AS (
    SELECT
        cohort_code,
        student_id,
        score,
        NTILE(4) OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC, student_id
        ) AS bucket_among_all
    FROM exam_scores
)
SELECT *
FROM all_ranked
WHERE score >= 70
ORDER BY cohort_code, score DESC, student_id;
~~~

Here buckets are computed over all 8/5/1 students before filtering the output. For instance, a 75-point student in cohort A keeps `bucket4 = 3` in Goal 2, whereas after filtering down to 6 passing students and recomputing `NTILE(4)`, their bucket can shift.

**Rule:** a `WHERE` clause in the same `SELECT` as a window function **changes the population being measured**, whereas a condition in an outer query **only filters already-computed results**. This also applies to the denominator `N` of `PERCENT_RANK` and `CUME_DIST`.

### 11.3. HAVING, GROUP BY, and window functions

Window functions evaluate over **rows remaining at the analytical stage**, which may already be aggregated if the query has `GROUP BY`. For example, to split **team revenues** into four buckets, aggregate to team level first and then run the window function over **one row per team**.

Conceptual template:

~~~sql
WITH revenue_by_team AS (
    SELECT
        team_id,
        SUM(amount) AS total_revenue
    FROM sales
    GROUP BY team_id
)
SELECT
    team_id,
    total_revenue,
    NTILE(4) OVER (
        ORDER BY total_revenue DESC, team_id
    ) AS revenue_bucket
FROM revenue_by_team;
~~~

`sales` is merely a **hypothetical example table name** here; it is not part of the `exam_scores` schema created earlier. The goal is illustrating the right **granularity (grain)**: one row represents one team when assigning buckets. Applying `NTILE` directly to raw sales transactions would bucket **transactions**, not teams.

## 12. Handling NULL in the ORDER BY key

Our sample table defines `score NOT NULL`, so the earlier analyses were unaffected by missing scores. In real data, exams may be ungraded and `score` can be `NULL`.

### 12.1. Whether NULL sorts first or last depends on the DBMS

When writing:

~~~sql
ORDER BY score DESC
~~~

the placement of `NULL` values **differs across DBMSs**. For example, PostgreSQL puts `NULL`s first by default under `DESC`, whereas other engines use different rules. Without controlling this, **ungraded** students could land in the highest-scoring bucket on one DBMS.

In PostgreSQL, you can write explicitly:

~~~sql
ORDER BY score DESC NULLS LAST
~~~

However, `NULLS LAST` does not share uniform syntax support across all SQL engines. A fairly portable way to force missing scores to the bottom is:

~~~sql
ORDER BY
    CASE WHEN score IS NULL THEN 1 ELSE 0 END ASC,
    score DESC
~~~

When computing `NTILE` and breaking ties among equal scores:

~~~sql
NTILE(4) OVER (
    PARTITION BY cohort_code
    ORDER BY
        CASE WHEN score IS NULL THEN 1 ELSE 0 END,
        score DESC,
        student_id
)
~~~

To ensure `PERCENT_RANK` and `CUME_DIST` still treat equal scores (including `NULL`s if policy dictates) as tied, **omit `student_id`** from their ordering:

~~~sql
CUME_DIST() OVER (
    PARTITION BY cohort_code
    ORDER BY
        CASE WHEN score IS NULL THEN 1 ELSE 0 END,
        score DESC
)
~~~

In distribution window functions, peer rows are determined by the **sort expressions**, not by whether `NULL = NULL` evaluates to `TRUE` in `WHERE`.

### 12.2. Should ungraded students be included?

This is a business decision:

- If `NULL` means **not yet graded**, you may want to **exclude them from the percentile population**.
- If `NULL` means **missing data that must still be displayed**, you can keep the rows in the report while excluding them from the distribution.
- If policy treats `NULL` as **0 points**, confirm that explicitly before using `COALESCE(score, 0)`, since doing so treats unknown data as an actual zero.

To rank **only scored rows** while still displaying ungraded students, compute the windows in a CTE filtered by `score IS NOT NULL` and `LEFT JOIN` back on `student_id`. Do not turn missing scores into 0 merely to dodge `NULL` handling.

## 13. Single-row partitions, all-tied partitions, and tiny datasets

Three edge cases to understand before deploying reports into production:

### 13.1. Single row in a partition

Cohort C demonstrated:

~~~text
N = 1
NTILE(4) = 1
PERCENT_RANK() = 0
CUME_DIST() = 1
~~~

A student having `PERCENT_RANK = 0` **does not mean the student did poorly**; it simply reflects that the partition has only one top rank slot.

### 13.2. Everyone has the same score

Suppose another cohort has four students, all scoring 80:

~~~text
Score:        80  80  80  80
RANK:          1   1   1   1
PERCENT_RANK:  0   0   0   0
CUME_DIST:     1   1   1   1
NTILE(4):      1   2   3   4
~~~

With `NTILE(4)`, the ordering among equal-score students must include a deterministic tiebreaker if you need to know exactly who gets which bucket. Meanwhile, `PERCENT_RANK` and `CUME_DIST` ordered solely by `score` keep everyone tied.

### 13.3. Fewer students than buckets

If there are only two students and you call `NTILE(10)`, the two rows receive buckets 1 and 2; buckets 3–10 have no rows. Therefore, do not label bucket 1 as "top decile" representing 10% of people on tiny partitions. With `N = 2`, one person already represents 50% of the partition.

### 13.4. Empty partitions produce no rows

If cohort `D` has no students in the table:

~~~sql
SELECT
    student_id,
    NTILE(4) OVER (
        ORDER BY score DESC, student_id
    ) AS bucket4
FROM exam_scores
WHERE cohort_code = 'D';
~~~

the result is **0 rows**. Window functions never fabricate summary rows or empty buckets. If a report must show "Cohort D — 0 students", start from a cohort dimension table and outer-join accordingly.

## 14. Comparison with ROW_NUMBER, RANK, and DENSE_RANK

All of these are window functions, yet each serves a distinct purpose:

| Function | Calculation | Tie behavior |
| --- | --- | --- |
| `ROW_NUMBER()` | Sequential row numbering `1, 2, 3...` | One number per row; needs a tiebreaker for stability |
| `RANK()` | Rank of tie group; gaps after ties | Two 90s get rank 2, next person gets rank 4 |
| `DENSE_RANK()` | Rank of **distinct score levels**, no gaps | Two 90s get rank 2, next person gets rank 3 |
| `NTILE(k)` | Splits ordered rows into `k` nearly equal-sized buckets | Can split tied rows across two buckets |
| `PERCENT_RANK()` | `(RANK - 1)/(N - 1)` | Identical value across the same peer group |
| `CUME_DIST()` | Rows through **end of peer group** / `N` | Identical value across the same peer group |

For cohort A:

~~~text
Score       95  90  90  80  75  75  60  40
ROW_NUMBER   1   2   3   4   5   6   7   8
RANK         1   2   2   4   5   5   7   8
DENSE_RANK   1   2   2   3   4   4   5   6
~~~

**Do not compute `PERCENT_RANK` from `DENSE_RANK`.** By definition, `PERCENT_RANK` is based on `RANK`, so both the `N-1` denominator and the gaps after ties carry meaning.

If the business cares about **distinct score tiers**, `DENSE_RANK` fits better. If it cares about **dividing headcount**, `NTILE` usually fits better. If it cares about **cumulative share of headcount**, `CUME_DIST` is the primary choice.

## 15. Applied scenarios: result reporting and segmentation

### 15.1. Full cohort report with bucket labels

~~~sql
WITH scored AS (
    SELECT
        cohort_code,
        student_id,
        student_name,
        score,
        NTILE(4) OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC, student_id
        ) AS bucket4
    FROM exam_scores
)
SELECT
    cohort_code,
    student_id,
    student_name,
    score,
    bucket4,
    CASE bucket4
        WHEN 1 THEN 'NHOM_1'
        WHEN 2 THEN 'NHOM_2'
        WHEN 3 THEN 'NHOM_3'
        ELSE 'NHOM_4'
    END AS bucket_code
FROM scored
ORDER BY cohort_code, score DESC, student_id;
~~~

Here `CASE` simply **assigns business labels** to the computed buckets. Avoid attaching qualitative labels like "excellent / weak" without absolute criteria: `NTILE(4)` is **relative within each cohort**, so it can place a 70-point student in bucket 1 if everyone else in that cohort scored lower.

### 15.2. Counting students in each bucket

~~~sql
WITH bucketed AS (
    SELECT
        cohort_code,
        student_id,
        NTILE(4) OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC, student_id
        ) AS bucket4
    FROM exam_scores
)
SELECT
    cohort_code,
    bucket4,
    COUNT(*) AS student_count
FROM bucketed
GROUP BY cohort_code, bucket4
ORDER BY cohort_code, bucket4;
~~~

On our sample data:

| Cohort | Bucket | student_count |
| --- | ---: | ---: |
| A | 1 | 2 |
| A | 2 | 2 |
| A | 3 | 2 |
| A | 4 | 2 |
| B | 1 | 2 |
| B | 2 | 1 |
| B | 3 | 1 |
| B | 4 | 1 |
| C | 1 | 1 |

In cohort C, there are no rows for buckets 2, 3, or 4; `GROUP BY` does not automatically generate zero-count rows.

### 15.3. Thresholding with CUME_DIST

Suppose we want to flag **scores where the cumulative share of people at or above that score has not exceeded 50%**:

~~~sql
WITH measured AS (
    SELECT
        cohort_code,
        student_id,
        student_name,
        score,
        CUME_DIST() OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC
        ) AS cd
    FROM exam_scores
)
SELECT
    cohort_code,
    student_id,
    student_name,
    score,
    cd
FROM measured
WHERE cd <= 0.5
ORDER BY cohort_code, score DESC, student_id;
~~~

In cohort A, selected students scored `95, 90, 90, 80`: exactly `4/8 = 50%`. In cohort B, the two 88-point students have `cd = 0.4`; the 70-point student has `cd = 0.6` and is excluded. Cohort C has `cd = 1`, so nobody is selected.

This implements a policy that **keeps peer groups intact without exceeding the cumulative cap**. It does **not** guarantee every cohort will have at least one selected student.

### 15.4. Comparing exam-wide rank vs within-cohort rank

~~~sql
SELECT
    cohort_code,
    student_id,
    score,
    PERCENT_RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS within_cohort,
    PERCENT_RANK() OVER (
        ORDER BY score DESC
    ) AS across_all_cohorts
FROM exam_scores
ORDER BY cohort_code, score DESC, student_id;
~~~

- `within_cohort` uses the `N` of each individual cohort `A/B/C`.
- `across_all_cohorts` uses all `14` rows.
- A score can have a very different relative standing compared against **cohort peers** vs against **all students**.

When displaying both metrics side by side, clearly label the **comparison population** so users do not confuse them.

## 16. Floating-point precision, percentage formatting, and data types

`PERCENT_RANK()` and `CUME_DIST()` typically return a **proportion between 0 and 1**, not a string from `0%` to `100%`.

Example:

~~~sql
SELECT
    student_id,
    score,
    PERCENT_RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS pr,
    CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cd
FROM exam_scores;
~~~

If `cd = 0.375`, that represents **37.5%** when formatted as a percentage. The standard practice is:

- Keep `cd` numeric in SQL and API payloads.
- Format it as a localized percentage string like "37.5%" in the reporting or UI layer.

If you want SQL to output a percentage number directly, multiply by 100:

~~~sql
SELECT
    student_id,
    100.0 * CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cume_percent
FROM exam_scores;
~~~

The result is a **numeric value** representing percent, e.g., `37.5`, without a `%` symbol.

Fractions like `1/7` cannot be represented exactly in finite decimal digits. Therefore:

- Do not expect floating-point outputs to have strictly **6 decimal places** as shown in illustrative tables.
- When comparing against a threshold like `0.25`, understand your DBMS's rounding rules and numeric precision if boundary sensitivity matters.
- For display, round in the **presentation layer** or use `ROUND` according to your DBMS syntax and type; do not round first and filter afterward if that alters which rows qualify.

For instance, when a theoretical fraction sits right near a cutoff, rounding to `0.25` before checking `<= 0.25` can yield a different set than comparing the unrounded value. Keep boundaries and evaluation rules crisp.

## 17. Performance and execution plans

### 17.1. Functions require a meaningful ordering

To evaluate `NTILE`, `PERCENT_RANK`, and `CUME_DIST`, the DBMS must process rows by partition and order:

~~~sql
PARTITION BY cohort_code
ORDER BY score DESC
~~~

On large datasets, this can require **sorting**, memory buffers, and a window processing step (*WindowAgg* or the DBMS's equivalent operator). Cost depends on partition sizes, column widths, number of functions, number of distinct sort orders, and available indexes.

Not all windows in the same query can share one physical sort order. For example:

~~~sql
NTILE(4) OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC, student_id
)

CUME_DIST() OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC
)
~~~

have different `ORDER BY` lists. Optimizers may share work in some plans, yet you should never assume a single sort pass or fixed execution sequence.

### 17.2. Indexes can help

On a large table frequently ranked by cohort:

~~~sql
CREATE INDEX idx_exam_scores_cohort_score
ON exam_scores (
    cohort_code,
    score DESC,
    student_id
);
~~~

This is a reasonable **index candidate**:

- `cohort_code` aligns with the partition key.
- `score DESC` aligns with the score ordering.
- `student_id` provides a deterministic tiebreaker when needed.

However, there is no guarantee the DBMS will always use that index for all functions, because plan selection also depends on selectivity, extra columns needed, and sort cost. Indexes also add write and storage overhead.

### 17.3. Measuring with EXPLAIN

Example in PostgreSQL:

~~~sql
EXPLAIN
SELECT
    cohort_code,
    student_id,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id
    ) AS bucket4
FROM exam_scores;
~~~

You can also run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    cohort_code,
    student_id,
    score,
    CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cd
FROM exam_scores;
~~~

`ANALYZE` **actually executes the query**. For this illustrative `SELECT`, it is read-only; exercise caution with data-modifying statements. Our 14-row dataset is tiny, so PostgreSQL will likely choose a sequential scan and sort; do not draw conclusions about million-row performance from this small table.

### 17.4. Skewed large partitions and tiny partitions

If you `PARTITION BY cohort_code` and 99% of rows sit in a single cohort, that partition remains huge. Depending on the engine, the query may consume significant memory and spill to disk. Conversely, if each cohort has 1–2 rows, `NTILE(10)` yields buckets that are misleading to interpret as "top 10%".

Therefore, performance tuning and report design must examine **row distribution across partitions**, not just total table row count.

## 18. Support and differences across DBMSs

`NTILE`, `PERCENT_RANK`, and `CUME_DIST` exist in many modern SQL engines, though you should check **versions and syntax details**.

| DBMS | Typical status | Notes |
| --- | --- | --- |
| PostgreSQL | Supports all three window functions | Supports `PARTITION BY`, `ORDER BY`, `NULLS FIRST/LAST`; ratio return type is typically `double precision` |
| SQL Server | Supports all three in modern versions | Uses `OVER` with `ORDER BY`; many ranking functions forbid `ROWS/RANGE`; `NULL` has its own ordering rules |
| MySQL 8.0+ | Supports all three | Requires a MySQL version with window functions; do not assume MySQL 5.7 has them |
| MariaDB | Supported in versions with window functions | Check MariaDB documentation for version, syntax, and behavior rather than assuming parity with MySQL |
| SQLite 3.25.0+ | Supports window functions including these | Supported from window-capable versions onward; some window syntax has specific rules |
| Oracle Database | Supports corresponding analytic functions | Has Oracle-specific rules for data types, `NULL` ordering, and analytic function constraints |

Structurally compatible example across most supporting engines:

~~~sql
SELECT
    cohort_code,
    student_id,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id
    ) AS quartile_id,
    PERCENT_RANK() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS pr,
    CUME_DIST() OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC
    ) AS cd
FROM exam_scores
ORDER BY cohort_code, score DESC, student_id;
~~~

Checklist when porting SQL:

1. **Does the engine version support window functions?** Especially check legacy MySQL/SQLite installations.
2. **Parameter type of `NTILE(k)`:** accepts only valid positive integers and may restrict dynamic expressions.
3. **Return type of `PERCENT_RANK`/`CUME_DIST`:** do not infer arbitrary-precision decimal behavior merely from how a client formats numbers.
4. **Default `NULL` ordering:** differences can invert buckets when scores are missing.
5. **Ties depend on all `ORDER BY` expressions:** adding an ID changes `PERCENT_RANK` and `CUME_DIST`.
6. **Window frames:** these three functions do not use sliding aggregate frames the way `SUM`/`AVG` do. Some DBMSs forbid specifying `ROWS`/`RANGE` on them; do not blindly attach a frame clause across all three.
7. **Column names and aliases:** to filter on window function outputs, use a CTE/subquery or a DBMS-specific clause if available; do not assume an alias works directly in a same-level `WHERE`.

## 19. Common mistakes

| Query / misconception | Problem | How to handle |
| --- | --- | --- |
| "`NTILE(4)` means 4 equal **score** intervals." | The function splits **row count**, not score range width | Use score thresholds or quantile functions if splitting by value |
| "Two people with the same score always share a bucket." | `NTILE` can cut right through a tied group | Define tie policy; consider `PERCENT_RANK`/`CUME_DIST` |
| `NTILE(4) OVER (ORDER BY score DESC)` with ties and no tiebreaker | Who lands on a bucket boundary can fluctuate | Add a tiebreaker to `NTILE` when determinism is needed |
| Adding `student_id` to `PERCENT_RANK`'s `ORDER BY` just for stability | Breaks peer groups and alters distribution values | Order only by the criteria that actually define ties |
| Reading `PERCENT_RANK = 0` as "0% score" | It is relative rank position, not percentage of points | Document the formula and sort direction |
| Reading `CUME_DIST = 0.375` as "37.5% scored lower" under `DESC` | Under `DESC`, it counts rows with score **≥** current score | Check `ASC/DESC` direction and cumulative definition |
| Expecting the top scorer's `CUME_DIST` to always be `1/N` | When multiple people tie for 1st, it equals tied count / N | Account for the full peer group |
| Expecting `PERCENT_RANK` to always reach `1` | When bottom rows tie, the last rank can be less than N | Follow `(RANK-1)/(N-1)` |
| Splitting a 3-row group into 10 buckets and expecting 10 rows | `NTILE` does not generate rows for empty buckets | Generate a separate bucket dimension if needed |
| Using a window function directly in `WHERE` | Invalid at the same query level | Compute in a CTE/derived table, then filter outside |
| Filtering `WHERE score >= 70` before the window while wanting full-cohort ranks | Population and denominator changed | Rank first, filter later in an outer query |
| Omitting `PARTITION BY` yet calling it a per-cohort rank | Function evaluates across all rows | Partition explicitly by cohort/unit |
| Omitting outer `ORDER BY` yet expecting rows sorted by score | Output order is not guaranteed | Add an outermost `ORDER BY` |
| Assuming `NULL` ranks highest across all DBMSs | Default `NULL` ordering varies | Order `NULL`s explicitly or separate ungraded rows |
| Formatting/ROUNDing ratios before threshold comparisons | Can change results right at cutoffs | Filter on raw ratios, format afterward |
| Assuming an index eliminates all window sorts | Plan depends on many factors | Inspect `EXPLAIN` and measure on real data |

## 20. Practice exercises

Use the original `exam_scores` table. Any exercise asking to predict results is based on the **14 rows** in Section 2. If you modified the data while experimenting, restore it before checking answers.

### Exercise 1 — Write NTILE(4) per cohort

Write a query returning student ID, cohort, score, and quartile bucket; higher scores first, and smaller student ID first on ties.

**Answer:**

~~~sql
SELECT
    cohort_code,
    student_id,
    score,
    NTILE(4) OVER (
        PARTITION BY cohort_code
        ORDER BY score DESC, student_id ASC
    ) AS bucket4
FROM exam_scores
ORDER BY cohort_code, score DESC, student_id;
~~~

In cohort A, buckets are `1, 1, 2, 2, 3, 3, 4, 4`. Cohort B is `1, 1, 2, 3, 4`. Cohort C is `1`.

### Exercise 2 — Why do two people with 90 points get different buckets?

Cohort A has eight rows and `NTILE(4)` with `ORDER BY score DESC, student_id ASC`. Binh (ID 102) and Chi (ID 103) both have 90 points. Why is one in bucket 1 and the other in bucket 2?

**Answer:** buckets hold two **ordered rows**, not two **score levels**. Binh sits at position 2 (end of bucket 1), Chi at position 3 (start of bucket 2); the secondary ID key decides order when scores tie.

### Exercise 3 — Calculate PERCENT_RANK by hand

In cohort A with `N = 8`, Dung's score of 80 has `RANK = 4`. Calculate `PERCENT_RANK`.

**Answer:**

\[
\frac{4-1}{8-1}=\frac37\approx0.428571
\]

Not `4/8 = 0.5`, because `PERCENT_RANK` uses denominator `N-1` and numerator `RANK-1`.

### Exercise 4 — Calculate CUME_DIST by hand

Cohort A has two people at 75 points and six people total scoring **at least** 75. Calculate `CUME_DIST` for both.

**Answer:**

\[
\frac68=0.75
\]

Both Ha and Lan receive `0.75` because they share the same peer group under `ORDER BY score DESC`.

### Exercise 5 — Single-student partition

For Trang in cohort C, state `NTILE(4)`, `PERCENT_RANK()`, and `CUME_DIST()`.

**Answer:** **1**, **0**, and **1** respectively. `PERCENT_RANK` has a special rule when `N=1`; `CUME_DIST` counts one row out of one total row.

### Exercise 6 — Two "top 25%" policies

In cohort A, compare:

~~~sql
-- Policy A: top bucket.
NTILE(4) OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC, student_id
)

-- Policy B: relative rank <= 0.25.
PERCENT_RANK() OVER (
    PARTITION BY cohort_code
    ORDER BY score DESC
)
~~~

**Answer:** Policy A selects **An and Binh** (2 people); Policy B selects **An, Binh, and Chi** (3 people). A can split tied scorers, while B keeps ties intact when ordered solely by `score`.

### Exercise 7 — Who does CUME_DIST ≤ 0.25 select?

In cohort A, which students have `CUME_DIST() <= 0.25` under `score DESC`?

**Answer:** **only An (95)** has `CUME_DIST = 1/8 = 0.125`. Binh and Chi tied at 90 have `CUME_DIST = 3/8 = 0.375` and are excluded.

### Exercise 8 — Distinguishing ASC and DESC

If you change every function from:

~~~sql
ORDER BY score DESC
~~~

to:

~~~sql
ORDER BY score ASC
~~~

does `PERCENT_RANK() = 0` correspond to the cohort's highest or lowest score?

**Answer:** the **lowest** score. `ASC` places low scores first; `PERCENT_RANK` for rank 1 is 0. `CUME_DIST` under ASC represents the fraction of rows with score **≤** the current value, assuming ordering solely by `score` and no `NULL`s.

### Exercise 9 — Filtering the top bucket properly

Write SQL to fetch bucket-1 students for **each cohort**, without putting `NTILE` directly in a same-level `WHERE` clause.

**Answer:**

~~~sql
WITH bucketed AS (
    SELECT
        cohort_code,
        student_id,
        student_name,
        score,
        NTILE(4) OVER (
            PARTITION BY cohort_code
            ORDER BY score DESC, student_id
        ) AS bucket4
    FROM exam_scores
)
SELECT
    cohort_code,
    student_id,
    student_name,
    score
FROM bucketed
WHERE bucket4 = 1
ORDER BY cohort_code, score DESC, student_id;
~~~

Result: cohort A has `101, 102`; B has `201, 202`; C has `301`.

### Exercise 10 — Predicting the impact of pre-filtering

Cohort A has 8 people. If you add `WHERE score >= 70` at the same query level as `NTILE(4)`, how many people remain in partition A to be split into buckets?

**Answer:** **6 people** (95, 90, 90, 80, 75, 75). The 4 buckets on the new partition will have sizes **2, 2, 1, 1**, no longer the 2–2–2–2 sizes of full cohort A.

### Exercise 11 — Partition B with two tied top scorers

Cohort B has scores `88, 88, 70, 65, 50`. Compute `PERCENT_RANK` and `CUME_DIST` for the two 88-point students.

**Answer:** both have `RANK = 1`, so `PERCENT_RANK = (1-1)/(5-1) = 0`; the number of rows scoring at least 88 is 2, so `CUME_DIST = 2/5 = 0.4`.

### Exercise 12 — Why does adding ID change PERCENT_RANK?

Compare:

~~~sql
PERCENT_RANK() OVER (ORDER BY score DESC)

PERCENT_RANK() OVER (ORDER BY score DESC, student_id ASC)
~~~

If two students share a score but have different IDs, why do the results differ?

**Answer:** peer groups are determined by **all `ORDER BY` expressions**. Once unique `student_id` is included, the two rows no longer tie, changing `RANK` and `PERCENT_RANK`. To express "same score = same rank", use only `score` in relative ranking functions.

### Exercise 13 — A cohort where everyone scored 80

A new cohort has four students, all scoring 80. Predict `NTILE(4)`, `PERCENT_RANK`, and `CUME_DIST`.

**Answer:** `NTILE(4)` assigns `1,2,3,4` per the tiebreaker; `PERCENT_RANK = 0` for all rows; `CUME_DIST = 1` for all rows. Never assume the two distribution functions return the same value just because everyone tied.

### Exercise 14 — Defining policy before writing SQL

A scholarship program requires: "Never split two students with the same score into different scholarship tiers, even if tier headcounts end up unequal." Should you use pure `NTILE(4)` or an approach based on peer groups?

**Answer hint:** pure `NTILE(4)` **cannot guarantee this** because it may slice across a tie group at a bucket boundary. You can use `PERCENT_RANK`, `CUME_DIST`, or ranking over **distinct score tiers**, then apply explicit business cutoffs. Decide whether a tied group straddling a cutoff is admitted in full or excluded in full, and accept that headcounts may deviate from target percentages.

## 21. Summary

All three functions rely on `OVER (PARTITION BY ... ORDER BY ...)`, yet they are not interchangeable:

- **`NTILE(k)`**: splits **ordered rows** into `k` buckets of nearly equal size. Useful for grouping by headcount or transaction count, though it **can split tied rows**.
- **`PERCENT_RANK()`**: normalizes `RANK` via `(RANK - 1) / (N - 1)`; a single-row partition yields `0`. Useful for expressing **relative rank position**, not percentage of points.
- **`CUME_DIST()`**: returns the fraction of rows **preceding or in the same peer group** in the ordering. Under `score DESC`, that is the fraction of rows with score **≥ current score**; a single-row partition yields `1`.

When applying them in production, clarify the **comparison partition**, **sort direction**, **tie rule**, **`NULL` handling**, **data granularity**, and **meaning of percentage cutoffs** before picking a function. When filtering on window outputs, compute the function in a CTE or subquery and filter in the outer layer. For optimization, check indexes and execution plans on real data.

**The deciding question is:** "Do we want to split **rows** into nearly equal groups, measure **rank position**, or measure **cumulative share**?" Answering that question accurately points you directly to `NTILE`, `PERCENT_RANK`, or `CUME_DIST`.

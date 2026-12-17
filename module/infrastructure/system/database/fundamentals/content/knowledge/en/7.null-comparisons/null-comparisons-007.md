# NULL in Aggregate Functions and Row Counting

## 1. Why Are Counting Rows and Summing Easy to Get Wrong with NULL?

A learning platform wants to know:

> “How many submissions does each course have, how many have received a score, what is the average score, and which courses have received no submissions yet?”

If the score column of an ungraded submission contains `NULL`, the questions above **cannot** be answered by using the same `COUNT` expression for every metric. In particular, you must distinguish **whether a data row exists**, **whether a value is non-NULL**, and **whether the number 0 is a valid score**.

Within the **NULL and Comparisons** chapter of the **DATABASE_FUNDAMENTALS** module, this lesson focuses on the behavior of `NULL` when using aggregate functions and counting rows in SQL. These rules are foundational for writing reports, checking missing data, joining tables with `JOIN`, and handling business information accurately.

After this lesson, learners will be able to:

- Distinguish `COUNT(*)`, `COUNT(column)`, `COUNT(expression)`, and `COUNT(DISTINCT column)`.
- Explain how `SUM`, `AVG`, `MIN`, and `MAX` handle `NULL` values.
- Recognize the differences among an **empty dataset**, a **NULL-only group**, and a **group with value 0**.
- Use `GROUP BY`, `HAVING`, `FILTER`, `CASE`, and `COALESCE` in line with business meaning.
- Avoid miscounting when `LEFT JOIN` produces unmatched rows, or when `JOIN` multiplies rows from the “one” side.
- Choose appropriate query patterns for submission counts, graded counts, average scores, and completion rates.

Examples use **PostgreSQL**. Most principles for `COUNT` and aggregate functions are standard SQL behavior, though syntax such as `FILTER (WHERE ...)`, `NULLS LAST`, type casts, and NULL-handling operators can differ across DBMSs.

## 2. What Is NULL — and What Is It Not?

`NULL` is a SQL marker expressing an **unavailable/undetermined value** in the data model. Depending on business context, that may mean unknown, not yet provided, or not applicable. These meanings must be **defined by data design**; merely seeing `NULL` does not reveal the cause.

| Value | Possible Meaning in a Scores Table | Are They the Same? |
| --- | --- | --- |
| `score = 0` | Submission graded and scored 0 points | **Not the same as NULL:** 0 is a known value |
| `score = 80` | Submission graded and scored 80 points | Known numeric value |
| `score IS NULL` | Submission has no score yet | Cannot be treated as 0 unless business rules specify so |
| No `submissions` row | No submissions yet | **Different from a submitted row with a NULL score** |
| `score = ''` | Empty string, suitable only for text columns | Neither NULL nor a numeric score |

With an integer `score` column, storing `NULL` for “ungraded” and `0` for “graded but earned zero points” lets reports distinguish the two situations accurately.

### 2.1. NULL and Three-Valued Logic

Many comparisons in SQL have three outcomes: **TRUE**, **FALSE**, or **UNKNOWN**.

```sql
SELECT
    (NULL = 0)   AS a,
    (NULL <> 0)  AS b,
    (NULL = NULL) AS c;
-- All three expressions evaluate to UNKNOWN
-- (typically displayed as NULL in query output).
```

Even when both sides are `NULL`, ordinary `=` **does not yield TRUE**. To check for missing values, use:

```sql
SELECT
    NULL IS NULL     AS is_missing,     -- TRUE
    0 IS NULL        AS zero_missing,   -- FALSE
    0 IS NOT NULL    AS zero_present;   -- TRUE
```

In a `WHERE` clause, only rows whose condition is **TRUE** are retained; rows resulting in `FALSE` or `UNKNOWN` are excluded. This rule has a major impact when filtering before aggregation.

### 2.2. Two Things to Remember Before Learning Aggregate Functions

1. **NULL is not equal to 0.** The number 0 must be included in `COUNT(score)` and `AVG(score)` if it is a valid score.
2. **A row with NULL is still a row.** `COUNT(*)` counts it; `COUNT(score)` does not count it if the `score` expression itself is `NULL`.

## 3. Dataset Used Throughout the Lesson

We will use a system managing courses, learners, and submissions. Each submission has status `GRADED` or `PENDING` (awaiting grading).

### 3.1. Creating Tables and Data Constraints

```sql
CREATE TABLE courses (
    course_id   INTEGER PRIMARY KEY,
    course_name TEXT NOT NULL
);

CREATE TABLE learners (
    learner_id INTEGER PRIMARY KEY,
    full_name  TEXT NOT NULL
);

CREATE TABLE submissions (
    submission_id INTEGER PRIMARY KEY,
    course_id     INTEGER NOT NULL
                  REFERENCES courses(course_id),
    learner_id    INTEGER NOT NULL
                  REFERENCES learners(learner_id),
    status        TEXT NOT NULL
                  CHECK (status IN ('GRADED', 'PENDING')),
    score         INTEGER
                  CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT score_matches_status
      CHECK (
        (status = 'GRADED' AND score IS NOT NULL)
        OR
        (status = 'PENDING' AND score IS NULL)
      )
);
```

Design notes:

- Primary key `submission_id` identifies each submission.
- Foreign keys `course_id` and `learner_id` ensure submissions link to existing courses and learners.
- `score` **allows NULL** because pending submissions do not have a score yet.
- Score `0` is valid, because the value domain allows 0 to 100.
- The `score_matches_status` constraint specifies in **this example**: `GRADED` items must have a score; `PENDING` items have no score yet.

**Note:** in SQL, `CHECK` ordinarily rejects only expressions evaluating to `FALSE`; an `UNKNOWN` result is not rejected automatically. Therefore, when a field is required, declare `NOT NULL` or an explicit `IS NOT NULL` check. In the example above, `status NOT NULL` and `IS NULL/IS NOT NULL` allow the status rule to be evaluated deterministically.

### 3.2. Inserting Illustrative Data

```sql
INSERT INTO courses (course_id, course_name) VALUES
    (101, 'SQL cơ bản'),
    (102, 'Mô hình quan hệ'),
    (103, 'Cơ sở dữ liệu NoSQL');

INSERT INTO learners (learner_id, full_name) VALUES
    (1, 'An'),
    (2, 'Bình'),
    (3, 'Chi'),
    (4, 'Dũng');

INSERT INTO submissions
    (submission_id, course_id, learner_id, status, score)
VALUES
    (1, 101, 1, 'GRADED',  90),
    (2, 101, 2, 'PENDING', NULL),
    (3, 101, 3, 'GRADED',   0),
    (4, 102, 1, 'GRADED',  80),
    (5, 102, 4, 'PENDING', NULL);
```

The `submissions` table after insertion:

| submission_id | course_id | learner_id | status | score |
| ---: | ---: | ---: | --- | ---: |
| 1 | 101 | 1 | GRADED | 90 |
| 2 | 101 | 2 | PENDING | NULL |
| 3 | 101 | 3 | GRADED | 0 |
| 4 | 102 | 1 | GRADED | 80 |
| 5 | 102 | 4 | PENDING | NULL |

We have **three key cases**:

- Course 101 has three submissions: two scored (90 and **0**), one ungraded (`NULL`).
- Course 102 has two submissions: one scored 80, one `NULL`.
- Course 103 **has no submissions yet**; no `submissions` row exists with `course_id = 103`.

The difference between “has a row with NULL score” and “no row exists” will be especially important with `COUNT` and `LEFT JOIN`.

## 4. COUNT(*) — Counts Rows, Including Rows with NULL

`COUNT(*)` counts the **number of input rows to the aggregation**. The `*` does not mean selecting a specific column; it states that counting **does not depend on NULL values in any column**.

```sql
SELECT COUNT(*) AS total_submissions
FROM submissions;
-- 5
```

The two rows with `score IS NULL` are still counted, because they are two submissions existing in the table.

Counting rows per course:

```sql
SELECT
    course_id,
    COUNT(*) AS submission_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | submission_count |
| ---: | ---: |
| 101 | 3 |
| 102 | 2 |

**Why is course 103 missing?** Because the `submissions` table has no row with `course_id = 103`. `GROUP BY` on this table only forms groups for course IDs **present in the input data**; to list courses with no submissions as well, start from `courses` and `LEFT JOIN`.

### 4.1. COUNT(*) Still Depends on WHERE

```sql
SELECT COUNT(*) AS graded_submissions
FROM submissions
WHERE status = 'GRADED';
-- 3
```

`COUNT(*)` counts all rows **after the `WHERE` filter has been applied**. It does not count every row in the table if the query has already filtered data out.

```sql
SELECT COUNT(*) AS has_no_score
FROM submissions
WHERE score IS NULL;
-- 2
```

The two examples above express two different metrics: number of graded submissions and number of submissions without a score.

## 5. COUNT(column) — Counts Non-NULL Values

`COUNT(expression)` counts the number of rows where **the expression's result is non-NULL**. If a column name is given, it counts the non-NULL values of that column.

```sql
SELECT
    COUNT(*)          AS all_rows,
    COUNT(score)      AS scored_rows,
    COUNT(course_id)  AS rows_with_course_id
FROM submissions;
```

| all_rows | scored_rows | rows_with_course_id |
| ---: | ---: | ---: |
| 5 | 3 | 5 |

Explanation:

- `COUNT(*) = 5` because there are five rows.
- `COUNT(score) = 3` because three rows have scores 90, 0, and 80; two `NULL`s are not counted.
- `COUNT(course_id) = 5` because the `course_id` column is declared `NOT NULL`.

**Score 0 is still counted by COUNT(score).** Confusing 0 with “no data” causes wrong results: course 101 has **2** graded items, not 1.

Counting both rows and scores by course:

```sql
SELECT
    course_id,
    COUNT(*) AS all_submissions,
    COUNT(score) AS graded_with_score,
    COUNT(*) - COUNT(score) AS missing_score_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | all_submissions | graded_with_score | missing_score_count |
| ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 |
| 102 | 2 | 1 | 1 |

In the sample data, because the constraint ties `GRADED` to a non-NULL score, `COUNT(score)` also equals the graded count. In real databases, if other statuses exist or graded items can have NULL scores, **`COUNT(score)` only measures the presence of a score value**, not by itself proving business status.

### 5.1. COUNT(expression), COUNT(1), and COUNT(*)

```sql
SELECT
    COUNT(*)           AS count_all,
    COUNT(1)           AS count_constant,
    COUNT(score + 10)  AS count_expression
FROM submissions;
```

- `COUNT(*)` and `COUNT(1)` both return 5 in this query, because the constant `1` is never NULL.
- `COUNT(score + 10)` returns 3, because adding to `NULL` yields `NULL`, and only three rows have scores.
- `COUNT(NULL)` returns 0 on this dataset because the expression is always NULL.

`COUNT(*)` is the clearest way to express the goal of **counting rows**. Using `COUNT(1)` does not guarantee a faster query; the DBMS optimizes depending on the engine and execution plan.

## 6. COUNT(DISTINCT ...) — Counts Distinct Values, Excluding NULL

`DISTINCT` in `COUNT(DISTINCT expression)` eliminates duplicate values **and** does not count `NULL`.

Example:

```sql
SELECT
    COUNT(*) AS submission_rows,
    COUNT(learner_id) AS learner_id_occurrences,
    COUNT(DISTINCT learner_id) AS distinct_learners,
    COUNT(DISTINCT score) AS distinct_non_null_scores
FROM submissions;
```

| submission_rows | learner_id_occurrences | distinct_learners | distinct_non_null_scores |
| ---: | ---: | ---: | ---: |
| 5 | 5 | 4 | 3 |

Because learner **An** submitted in two courses, `learner_id = 1` appears twice yet counts as one person in `COUNT(DISTINCT learner_id)`. The distinct non-NULL scores are 90, 0, and 80, giving three distinct score values.

Another count: how many **learners have at least one score**?

```sql
SELECT COUNT(DISTINCT learner_id) AS learners_with_scores
FROM submissions
WHERE score IS NOT NULL;
-- 2: An and Chi
```

In the sample, An has two graded items, Chi has one, while Bình and Dũng have no scores yet. This metric differs from **number of scored submissions = 3**.

**Note on multi-column syntax:** syntax such as `COUNT(DISTINCT a, b)` or `COUNT(DISTINCT (a, b))` and how pairs containing NULL are handled differ across DBMSs. When needing to count unique **key pairs**, examine constraints and behavior of your specific DBMS or use a `SELECT DISTINCT a, b` subquery followed by `COUNT(*)`, rather than assuming every syntax is equivalent.

## 7. How Do SUM, AVG, MIN, and MAX Ignore NULL?

For the common aggregate functions `SUM`, `AVG`, `MIN`, `MAX`, **NULL values of the input expression are ignored**.

```sql
SELECT
    course_id,
    COUNT(*)    AS attempts,
    COUNT(score) AS graded_count,
    SUM(score)  AS total_points,
    AVG(score)  AS mean_score,
    MIN(score)  AS min_score,
    MAX(score)  AS max_score
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | attempts | graded_count | total_points | mean_score | min_score | max_score |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 90 | 45 | 0 | 90 |
| 102 | 2 | 1 | 80 | 80 | 80 | 80 |

For course **101**:

- `SUM(score) = 90 + 0 = 90`, because the `NULL` row is not added.
- `AVG(score) = (90 + 0) / 2 = 45`, because there are **two** non-NULL score values.
- `MIN(score) = 0` and `MAX(score) = 90`; the NULL value does not replace the extrema.
- `COUNT(*) = 3`, whereas `COUNT(score) = 2`.

This behavior can be illustrated by the conceptual formula:

\[
\operatorname{AVG}(x)
=
\frac{\operatorname{SUM}(x)}{\operatorname{COUNT}(x)}
\]

Applicable when there is **at least one non-NULL value**. When there is no such value, `COUNT(x) = 0`, and `AVG(x)` returns `NULL`; no division by zero occurs.

### 7.1. AVG(score) Differs from AVG(COALESCE(score, 0))

`COALESCE` picks the first non-NULL argument. Therefore:

```sql
SELECT
    course_id,
    AVG(score) AS avg_existing_scores,
    AVG(COALESCE(score, 0)) AS avg_missing_as_zero
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | avg_existing_scores | avg_missing_as_zero |
| ---: | ---: | ---: |
| 101 | 45 | 30 |
| 102 | 80 | 40 |

In course 101, the second expression puts the **ungraded** item into the denominator as a 0: `(90 + 0 + 0) / 3 = 30`. If school policy does **not** treat pending submissions as 0, using `AVG(COALESCE(score, 0))` produces semantically incorrect reports.

Specifically, a **graded 0** is still included in both expressions. `COALESCE` replaces only `NULL`, not 0.

**Principle:** Decide **whether NULL means “no score yet” or “counted as 0”** before choosing the SQL formula. Substituting NULL with 0 is a **business rule**, not a technical step you should always perform.

### 7.2. SUM Does Not Automatically Turn All-Empty Results into 0

For a group with at least one score, `SUM(score)` adds known values. Yet when **there are no non-NULL values**, `SUM` returns **NULL** — unlike `COUNT` which returns 0.

Example:

```sql
SELECT
    COUNT(*)     AS rows_found,
    COUNT(score) AS scored_rows,
    SUM(score)   AS total_score,
    AVG(score)   AS mean_score,
    MIN(score)   AS lowest,
    MAX(score)   AS highest
FROM submissions
WHERE status = 'PENDING';
```

| rows_found | scored_rows | total_score | mean_score | lowest | highest |
| ---: | ---: | --- | --- | --- | --- |
| 2 | 0 | NULL | NULL | NULL | NULL |

The query finds **two rows**, yet both have `score = NULL`. Aggregates other than `COUNT` have no score values to combine.

## 8. Empty Sets, All-NULL Sets, and Zero Values

These three situations look nearly alike in the UI yet **differ in the data**.

### 8.1. Situation A — No Rows

Course 103 has no submissions yet:

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(score) AS scored_count,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM submissions
WHERE course_id = 103;
```

| row_count | scored_count | total_score | average_score |
| ---: | ---: | --- | --- |
| 0 | 0 | NULL | NULL |

For a query containing only aggregate functions and **no `GROUP BY`**, SQL returns **one aggregate row** even when the input set is empty.

### 8.2. Situation B — Rows Exist, But All Scores Are NULL

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(score) AS scored_count,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM submissions
WHERE status = 'PENDING';
```

| row_count | scored_count | total_score | average_score |
| ---: | ---: | --- | --- |
| 2 | 0 | NULL | NULL |

This represents **two submissions without scores yet**, not “no submissions”.

### 8.3. Situation C — Actual Score of 0

```sql
SELECT
    COUNT(*) AS row_count,
    COUNT(score) AS scored_count,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM submissions
WHERE submission_id = 3;
```

| row_count | scored_count | total_score | average_score |
| ---: | ---: | ---: | ---: |
| 1 | 1 | 0 | 0 |

From these three examples, we can build display rules:

| Data Condition | Suggested Interpretation |
| --- | --- |
| `COUNT(*) = 0` | No submissions yet |
| `COUNT(*) > 0 AND COUNT(score) = 0` | Submissions exist, but no scores yet |
| `COUNT(score) > 0 AND SUM(score) = 0` | Has scores, total score equals 0 |
| `COUNT(score) > 0 AND SUM(score) > 0` | Has scores with positive total |

**Do not rely solely on `COALESCE(SUM(score), 0)` to distinguish these states**, because both “no scores” and “sum of scores is 0” can display 0.

### 8.4. No Groups When Using GROUP BY on Empty Input

Compare:

```sql
-- Returns one aggregate row: 0.
SELECT COUNT(*) FROM submissions WHERE course_id = 103;

-- Returns zero result rows: no course_id = 103 group.
SELECT course_id, COUNT(*)
FROM submissions
WHERE course_id = 103
GROUP BY course_id;
```

The first query has no `GROUP BY`, so the entire input, even when empty, is treated as one aggregate group. The second query needs `course_id` values to form groups; when there are no rows, **no groups** are returned.

This difference matters when an API expects always receiving one result row.

## 9. GROUP BY with NULL: One Group for Missing Values

In ordinary comparison functions, `NULL = NULL` yields `UNKNOWN`. However, when **grouping**, rows sharing a `NULL` grouping expression are placed into **one NULL group**.

```sql
SELECT
    score,
    COUNT(*) AS submission_count
FROM submissions
GROUP BY score
ORDER BY score NULLS LAST;
```

| score | submission_count |
| ---: | ---: |
| 0 | 1 |
| 80 | 1 |
| 90 | 1 |
| NULL | 2 |

The two rows with `NULL` score appear **together in one group** even though `NULL = NULL` in `WHERE` is not TRUE. This is a **grouping rule**, not a claim that two NULL values become numeric or known values.

### 9.1. What Does the NULL Group Mean?

Suppose a table has a nullable `department_id` column and needs employee counts by department:

```sql
SELECT department_id, COUNT(*) AS employee_count
FROM employees
GROUP BY department_id;
```

If rows with `department_id IS NULL` exist, they are grouped into one NULL group. This group may mean “not yet assigned a department”; if `NULL` data has multiple distinct causes, you cannot assert that all belong to one real department.

*This is a standalone syntax example; the `employees` table is not part of the `courses`/`submissions` dataset created above.*

### 9.2. HAVING Filters Groups After Aggregation

`WHERE` filters **rows** before aggregation; `HAVING` filters **groups** based on aggregate metrics.

Example finding courses with at least two **scored** submissions:

```sql
SELECT
    course_id,
    COUNT(score) AS graded_count
FROM submissions
GROUP BY course_id
HAVING COUNT(score) >= 2
ORDER BY course_id;
-- Only course_id = 101, graded_count = 2.
```

If `HAVING COUNT(*) >= 2` were used, course 102 would also appear because it has two submissions, even though only one is graded.

## 10. LEFT JOIN: The Trap of Counting Unmatched Rows

A common requirement is **displaying even courses with no submissions**. With a `LEFT JOIN` from `courses` to `submissions`:

```sql
SELECT
    c.course_id,
    c.course_name,
    s.submission_id,
    s.score
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
ORDER BY c.course_id, s.submission_id;
```

Conceptual result:

| course_id | course_name | submission_id | score |
| ---: | --- | ---: | ---: |
| 101 | SQL cơ bản | 1 | 90 |
| 101 | SQL cơ bản | 2 | NULL |
| 101 | SQL cơ bản | 3 | 0 |
| 102 | Mô hình quan hệ | 4 | 80 |
| 102 | Mô hình quan hệ | 5 | NULL |
| 103 | Cơ sở dữ liệu NoSQL | NULL | NULL |

**The last row is critical:** course 103 has no submissions, yet `LEFT JOIN` retains one row from `courses` and fills `submissions` columns with NULL. This is a **row generated by the JOIN**, not an actual submission.

### 10.1. Why Does COUNT(*) Give 1 for a Course with No Submissions?

```sql
SELECT
    c.course_id,
    COUNT(*) AS rows_after_left_join,
    COUNT(s.submission_id) AS actual_submissions,
    COUNT(s.score) AS submissions_with_score
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | rows_after_left_join | actual_submissions | submissions_with_score |
| ---: | ---: | ---: | ---: |
| 101 | 3 | 3 | 2 |
| 102 | 2 | 2 | 1 |
| 103 | 1 | 0 | 0 |

- `COUNT(*)` counts the single row retained by `LEFT JOIN` for course 103.
- `COUNT(s.submission_id)` returns 0 because the right table's PK column is **NULL** on the unmatched row.
- `COUNT(s.score)` returns 0 because there are no score values.

**Practical rule:** When counting records **that actually exist in the right-hand table** of a `LEFT JOIN`, use `COUNT(right_table.primary_key)` or a right-side column **guaranteed NOT NULL**. Avoid using `COUNT(*)` for that purpose.

Also do not use `COUNT(s.score)` to count all submissions, because two pending submissions have `score NULL`. Name metrics clearly, such as `submission_count` and `scored_submission_count`.

### 10.2. A Complete Report for All Courses

```sql
SELECT
    c.course_id,
    c.course_name,
    COUNT(s.submission_id) AS submission_count,
    COUNT(s.score) AS scored_submission_count,
    SUM(s.score) AS score_sum,
    AVG(s.score) AS score_avg
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id, c.course_name
ORDER BY c.course_id;
```

| course_id | submission_count | scored_submission_count | score_sum | score_avg |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 90 | 45 |
| 102 | 2 | 1 | 80 | 80 |
| 103 | 0 | 0 | NULL | NULL |

The query retains course 103. This is a foundational pattern when designing reports that include parent entities **with no child events yet**.

### 10.3. Putting Conditions in ON or WHERE?

Suppose you want to count **graded submissions** across all courses. The following query easily drops course 103:

```sql
-- Course 103 is excluded from the result.
SELECT
    c.course_id,
    COUNT(s.submission_id) AS graded_count
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
WHERE s.status = 'GRADED'
GROUP BY c.course_id
ORDER BY c.course_id;
```

The unmatched row for course 103 has `s.status NULL`; `s.status = 'GRADED'` yields `UNKNOWN` and is excluded by `WHERE`.

If you want to keep courses without graded submissions as well, place the condition in `ON`:

```sql
SELECT
    c.course_id,
    COUNT(s.submission_id) AS graded_count
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
   AND s.status = 'GRADED'
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | graded_count |
| ---: | ---: |
| 101 | 2 |
| 102 | 1 |
| 103 | 0 |

Not every condition belongs in `ON`. The key is **understanding the difference between filtering records for matching** and **filtering result rows after matching**.

## 11. Conditional Counting: FILTER and CASE

Many reports need to count **over the same set of rows** under different conditions: how many graded, how many pending, and how many scored 0.

### 11.1. FILTER (WHERE ...) in PostgreSQL

```sql
SELECT
    course_id,
    COUNT(*) AS total_submissions,
    COUNT(*) FILTER (WHERE status = 'GRADED') AS graded_count,
    COUNT(*) FILTER (WHERE status = 'PENDING') AS pending_count,
    COUNT(*) FILTER (WHERE score = 0) AS zero_score_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

| course_id | total_submissions | graded_count | pending_count | zero_score_count |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 | 1 |
| 102 | 2 | 1 | 1 | 0 |

`FILTER` applies a filter to **a specific aggregate function**, allowing metrics to have separate conditions over the same dataset.

**Be careful when applying with `LEFT JOIN`:** if you write

```sql
COUNT(*) FILTER (WHERE s.score IS NULL)
```

then the unmatched row generated by `LEFT JOIN` for course 103 also satisfies `IS NULL` and will be counted as **one submission without a score**, even though there are actually no submissions.

To count **real submissions** with NULL scores, use an existence marker from the right table:

```sql
COUNT(s.submission_id) FILTER (WHERE s.score IS NULL)
```

Because `s.submission_id` is a non-NULL primary key in the source table, unmatched rows will not be counted.

### 11.2. CASE WHEN — Flexible Conditional Expression

Where `FILTER` is not used, `CASE` can be used:

```sql
SELECT
    course_id,
    COUNT(CASE WHEN status = 'GRADED' THEN 1 END)
        AS graded_count,
    SUM(CASE WHEN status = 'PENDING' THEN 1 ELSE 0 END)
        AS pending_count
FROM submissions
GROUP BY course_id
ORDER BY course_id;
```

With `COUNT(CASE WHEN ... THEN 1 END)`, when the condition is not true, `CASE` returns `NULL` (since there is no `ELSE`), so `COUNT` ignores it. With `SUM(CASE WHEN ... THEN 1 ELSE 0 END)`, each row contributes 1 or 0.

**Do not write `COUNT(CASE WHEN condition THEN 1 ELSE 0 END)` to count rows matching a condition:** both `1` and `0` are **non-NULL**, so this expression counts **all rows**.

Additionally, `SUM(...)` over a completely empty set can still be `NULL`; if 0 is required for display, apply `COALESCE` outside the aggregate after understanding the meaning.

### 11.3. Counting Statuses in a LEFT JOIN Without Distortion from Unmatched Rows

```sql
SELECT
    c.course_id,
    COUNT(s.submission_id) AS all_submissions,
    COUNT(s.submission_id) FILTER (
        WHERE s.status = 'GRADED'
    ) AS graded_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.status = 'PENDING'
    ) AS pending_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.score IS NULL
    ) AS missing_score_submissions
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | all_submissions | graded_count | pending_count | missing_score_submissions |
| ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 | 1 |
| 102 | 2 | 1 | 1 | 1 |
| 103 | 0 | 0 | 0 | 0 |

This is a safe pattern to distinguish **no child records** from **a child record with a NULL field**.

## 12. COALESCE, NULLIF, and Denominators When Computing Rates

### 12.1. COALESCE Outside or Inside the Aggregate Function?

The following two expressions have different meanings:

```sql
-- Replace a NULL SUM result with 0 for presentation:
COALESCE(SUM(score), 0)

-- Replace each NULL score with 0 before summing:
SUM(COALESCE(score, 0))
```

In a **group with at least one row**, they usually yield the same sum when only numbers or NULL exist. Yet when the **input has zero rows**, `SUM(COALESCE(score,0))` still returns `NULL`, whereas `COALESCE(SUM(score),0)` returns 0.

For averages, the two approaches differ **as soon as any row has NULL**:

```sql
AVG(score)                   -- Computes only known scores.
AVG(COALESCE(score, 0))      -- Includes all submissions, treating missing score as 0.
COALESCE(AVG(score), 0)      -- Replaces only the final NULL result for display.
```

`COALESCE(AVG(score),0)` preserves the denominator of non-NULL scores, yet on groups with no scores it turns an “unknown” result into 0 at display time. If viewers must distinguish “no scores” from “true average of 0”, keep `NULL` or include `COUNT(score)`.

### 12.2. Avoiding Division by Zero When Counting

To compute the percentage of scored submissions out of total submissions:

\[
\text{Scored rate (\%)} =
100 \times
\frac{\text{scored submissions}}{\text{total submissions}}
\]

For course 103, the denominator is 0. Use `NULLIF` to turn a 0 denominator into NULL:

```sql
SELECT
    c.course_id,
    COUNT(s.submission_id) AS total_submissions,
    COUNT(s.score) AS scored_submissions,
    ROUND(
        100.0 * COUNT(s.score)
        / NULLIF(COUNT(s.submission_id), 0),
        1
    ) AS scored_percent
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

| course_id | total_submissions | scored_submissions | scored_percent |
| ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 66.7 |
| 102 | 2 | 1 | 50.0 |
| 103 | 0 | 0 | NULL |

`NULLIF(a, b)` returns NULL when `a = b` under applicable comparison; here it prevents division by zero. The rate for a course without submissions is **undetermined**, not obviously 0%.

In some UIs, business teams may ask to display “0%” when there are no submissions. If so, clearly separate **display rules** from the computed metric and agree on the meaning with viewers.

## 13. NULL Inside Expressions Before Aggregation

Aggregate functions typically ignore **a NULL result of the entire input expression**, not only a standalone column. Example:

```sql
-- If quantity or unit_price_vnd is NULL,
-- the multiplication result on that row is also NULL and skipped by SUM.
SELECT SUM(quantity * unit_price_vnd) AS goods_value_vnd
FROM order_items;
```

*This is a standalone example; the `order_items` table is not created in this lesson's course dataset.*

If an order has three lines and one line lacks `unit_price_vnd`, `SUM(quantity * unit_price_vnd)` may return a result **smaller than reality** without warning that data is missing. Therefore, for financial data:

- Declare `quantity NOT NULL`, `unit_price_vnd NOT NULL`, and appropriate `CHECK` constraints when business rules require both fields to always exist.
- If missing data is a valid temporary state, track the missing-row count and do not publish the sum as if it were complete.
- You can check using `COUNT(*) - COUNT(quantity * unit_price_vnd)` over the target row set, or explicit `IS NULL` conditions.

`SUM` is not an automatic data-error detector: it **sums the existing non-NULL expression values**.

### 13.1. COUNT of an Expression Differs from COUNT of Valid Records

```sql
SELECT
    COUNT(*) AS all_items,
    COUNT(quantity * unit_price_vnd) AS calculable_items
FROM order_items;
```

The two counts differ if any row has `quantity` or `unit_price_vnd` equal to NULL. Yet even with both values present, “computable” does not mean “business-valid”: negative quantity, negative price, or wrong currency can still produce a number. Integrity constraints and validation workflows must address those conditions.

## 14. Common Mistakes When Aggregating with NULL

| Pattern or Assumption | Problem | Right Approach |
| --- | --- | --- |
| `COUNT(score)` to count all submissions | Does not count submissions with NULL score | Use `COUNT(*)` on `submissions` or `COUNT(s.submission_id)` after `LEFT JOIN` |
| `COUNT(*)` after `LEFT JOIN` to count child records | Counts 1 for a course with zero submissions | Use `COUNT(s.submission_id)` |
| Treating `score = 0` as no score yet | Loses the meaning of a valid 0 score | Use `score IS NULL` to detect absence |
| `WHERE score = NULL` | Yields UNKNOWN, finds no NULL rows | Use `score IS NULL` |
| Defaulting to `AVG(COALESCE(score,0))` | Ungraded items treated as 0 | Use `AVG(score)` if averaging only scored items |
| `COALESCE(SUM(score),0)` and treating 0 as “fully summed” | Fails to distinguish no scores from a true sum of 0 | Also return `COUNT(score)` and row count |
| `COUNT(CASE WHEN ... THEN 1 ELSE 0 END)` | Counts both true and false conditions | Use `COUNT(CASE WHEN ... THEN 1 END)` or `SUM(CASE...)` |
| `COUNT(*) FILTER (WHERE s.score IS NULL)` after `LEFT JOIN` | Also counts unmatched rows | Count `s.submission_id` with the same condition |
| Placing `WHERE s.status = 'GRADED'` after `LEFT JOIN` | Drops courses with no matching rows | Place condition in `ON` or use conditional aggregation |
| `COUNT(order_id)` after joining order with multiple line items | One order counted multiple times | `COUNT(DISTINCT order_id)` or aggregate at the right grain |
| `SUM(quantity * price)` when columns allow NULL | Skips uncomputable rows, understating total | Design `NOT NULL`/check missing data |
| `COUNT(DISTINCT score)` to count graded items | Two items with the same score count as one | Use `COUNT(score)` for count of scored items |
| Integer division `COUNT(score) / COUNT(*)` in some DBMSs | May perform integer division, losing decimals | Cast appropriately and guard against 0 denominator |

## 15. Process for Choosing the Right Aggregate Function

When receiving a reporting request, before writing `SELECT`, clarify five steps:

1. **What does each input row represent?** A learner, a submission, an order line, or an event? If `JOIN` produces multiple rows for one entity, counts will change.
2. **Does the metric need to count rows or count values?** Submission count must count **existing records**; scored count must count **non-NULL score values**.
3. **What is the business meaning of NULL?** Ungraded, unknown, not applicable, or data error? Should it be replaced with 0?
4. **Do parent entities without child records need to be preserved?** If yes, start from the parent table and use `LEFT JOIN`; count child records via a non-NULL key.
5. **How should empty-data results be displayed?** `COUNT` is 0; `SUM/AVG` can be NULL; rates with denominator 0 should usually remain NULL or “no data”.

An aggregate query covering the example scenario fairly completely:

```sql
SELECT
    c.course_id,
    c.course_name,
    COUNT(s.submission_id) AS submission_count,
    COUNT(s.score) AS scored_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.status = 'PENDING'
    ) AS pending_count,
    COUNT(s.submission_id) FILTER (
        WHERE s.score = 0
    ) AS zero_score_count,
    SUM(s.score) AS score_sum,
    ROUND(AVG(s.score), 2) AS score_avg,
    ROUND(
        100.0 * COUNT(s.score)
        / NULLIF(COUNT(s.submission_id), 0),
        1
    ) AS scored_percent
FROM courses AS c
LEFT JOIN submissions AS s
    ON s.course_id = c.course_id
GROUP BY c.course_id, c.course_name
ORDER BY c.course_id;
```

| course_id | submission_count | scored_count | pending_count | zero_score_count | score_sum | score_avg | scored_percent |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 101 | 3 | 2 | 1 | 1 | 90 | 45.00 | 66.7 |
| 102 | 2 | 1 | 1 | 0 | 80 | 80.00 | 50.0 |
| 103 | 0 | 0 | 0 | 0 | NULL | NULL | NULL |

**Note:** this formula counts **submissions**. If a learner is allowed to submit multiple times for the same course, `submission_count` does not equal the number of learners; to count learners, use `COUNT(DISTINCT s.learner_id)` per reporting goal. If you only want to count **each learner's latest submission**, you must define an additional record-selection rule before aggregating.

## 16. Practice Exercises

### Exercise 1 — Distinguishing Row Count and Score Count

A table has a `score` column with values: `NULL`, `0`, `10`, `10`, `NULL`.

**Question:** Predict the results of `COUNT(*)`, `COUNT(score)`, `COUNT(DISTINCT score)`, `SUM(score)`, and `AVG(score)`.

**Hint:** **5**, **3**, **2**, **20**, and **20/3 ≈ 6.67**, respectively. Score 0 is a valid value; duplicate 10s affect only `DISTINCT`.

### Exercise 2 — Course with No Submissions

With the three courses in the sample dataset, the query:

```sql
SELECT c.course_id, COUNT(*) AS n
FROM courses c
LEFT JOIN submissions s ON s.course_id = c.course_id
GROUP BY c.course_id
ORDER BY c.course_id;
```

**Question:** Why does course 103 have `n = 1` even though no one submitted? What should the count function be replaced with?

**Hint:** `LEFT JOIN` creates one row for the unmatched left side; use `COUNT(s.submission_id)` to get 0.

### Exercise 3 — Average After Replacing NULL with 0

Course 101 has scores `90, NULL, 0`. Compare `AVG(score)` and `AVG(COALESCE(score,0))`.

**Hint:** The values are **45** and **30**, respectively. Which formula to use depends on whether “ungraded” is scored as 0.

### Exercise 4 — An All-NULL Group

A course has two submissions, both with `score = NULL`. Predict the result:

```sql
SELECT COUNT(*), COUNT(score), SUM(score), AVG(score)
FROM submissions
WHERE course_id = :course_id;
```

**Hint:** If both rows exist, the result is **2, 0, NULL, NULL**. `:course_id` is a parameter placeholder supplied by the application, not a concrete value in the sample dataset.

### Exercise 5 — Conditional Counting

A query uses:

```sql
COUNT(CASE WHEN status = 'GRADED' THEN 1 ELSE 0 END)
```

**Question:** Why does this query not count only graded items? Write two ways to fix it.

**Hint:** `COUNT` also counts 0 because 0 is not NULL. Use `COUNT(CASE WHEN status = 'GRADED' THEN 1 END)` or `COUNT(*) FILTER (WHERE status = 'GRADED')` in PostgreSQL.

### Exercise 6 — JOIN Increases Row Count

An order has three product line items. After `JOIN orders` with `order_items`, `COUNT(orders.order_id)` returns 3 for that order.

**Question:** If you want the number of orders, how should you count?

**Hint:** Distinguish the grain; use `COUNT(DISTINCT orders.order_id)`, aggregate to one row per order, or count from `orders` if no line-item table conditions are needed.

### Exercise 7 — Report for Classes Without Submissions

A manager wants a table for all courses, including courses with no submissions yet, showing: submission count, graded count, pending count, average score, and graded rate.

**Requirement:** From the `courses` and `submissions` model, write a query with `LEFT JOIN`, `COUNT(s.submission_id)`, `COUNT(s.score)`, `FILTER/CASE`, `AVG(s.score)`, and `NULLIF`. Compare your result with the table in Section 15.

### Exercise 8 — Finding Anomalies in Financial Data

An order line table has three records:

| quantity | unit_price_vnd |
| ---: | ---: |
| 2 | 100000 |
| 1 | NULL |
| 3 | 50000 |

**Question:** What does `SUM(quantity * unit_price_vnd)` return? Can it be published as the “complete value of the order”?

**Hint:** `SUM` returns **350000 VND** because the second row yields a NULL expression and is ignored. It cannot be treated as a complete total when a row is missing unit price. Check source data and business rules.

## 17. Key Takeaways

**`COUNT(*)` counts rows; `COUNT(expression)` counts rows where the expression is non-NULL; `COUNT(DISTINCT expression)` counts distinct non-NULL values.** Meanwhile, `SUM`, `AVG`, `MIN`, and `MAX` ignore NULL in their inputs and usually return `NULL` if there are no non-NULL values to aggregate.

The three situations **no rows**, **rows exist with NULL values**, and **value 0 exists** must be distinguished. `LEFT JOIN` also produces an unmatched row with NULL right-table columns, so counting child records must use a non-NULL identifying column from the child side. `COALESCE` helps adjust display formatting yet can also alter statistical meaning; `NULLIF` helps handle a zero denominator in rate calculations.

To produce trustworthy reports, first determine **the data grain, the meaning of NULL, the type of record to count, how tables are joined, and how no-data cases should be presented**. That bridges data types, SQL queries, integrity constraints, and analytical metrics in **DATABASE_FUNDAMENTALS**.

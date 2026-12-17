# Three-Valued Logic: TRUE, FALSE, and UNKNOWN

> **Chapter:** NULL and Comparisons  
> **Scope:** `DATABASE_FUNDAMENTALS` — foundations of database management systems, relational and non-relational models, table structures, keys and integrity constraints, normalization, basic SQL, transactions, concurrency, indexing, and principles for selecting, joining, and operating data.

## 1. Why Can a SQL Condition Be Neither True Nor False?

Suppose a training center stores candidate assessment scores. Some candidates have been graded, while others do not have results yet:

| candidate_id | full_name | score |
|---:|---|---:|
| 101 | Linh | 85 |
| 102 | An | 70 |
| 103 | Bình | `NULL` |
| 104 | Chi | 95 |
| 105 | Dũng | `NULL` |

How does the condition `score >= 80` answer for Bình? We **do not have a score yet**, so we cannot assert that the condition is true, nor can we assert that it is false. In SQL, the result of this comparison is **UNKNOWN**.

This is the foundation of **three-valued logic** (*3VL*): besides `TRUE` and `FALSE`, a SQL conditional expression can evaluate to `UNKNOWN`. `UNKNOWN` is not synonymous with `FALSE`: the difference directly affects `WHERE`, `JOIN`, `HAVING`, `CHECK`, `NOT IN`, negations, and reports.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why ordinary comparisons with `NULL` produce `UNKNOWN`.
2. Correctly use the truth tables for `NOT`, `AND`, and `OR` with three values.
3. Distinguish `=`, `<>`, `IS NULL`, `IS NOT NULL`, and `NULL`-aware comparisons.
4. Accurately predict which rows are retained in `WHERE`, `ON`, `HAVING`, and `CHECK` conditions.
5. Avoid the `NOT IN` trap with `NULL`, use `NOT EXISTS` when appropriate, and count missing data properly.
6. Write queries that clearly express the business meanings of “unknown”, “absent”, “not entered”, and real values.

## 2. Understanding `NULL` Correctly Before Making Comparisons

`NULL` is a **marker indicating the absence of a data value** in a cell/column. Depending on the business model, this can mean unknown, not yet recorded, not applicable, or currently unavailable. SQL does not automatically distinguish among these causes: the application must define the meaning of each column.

For example, `score = NULL` in the illustrative data can be designed to mean **no grading result yet**. It does not mean the score is 0, does not mean the score is below 80, and does not mean the candidate failed.

| Value of `score` | Can `score >= 80` be concluded? | Reason |
|---|---|---|
| `85` | `TRUE` | Score exists and 85 is greater than or equal to 80 |
| `70` | `FALSE` | Score exists and 70 is less than 80 |
| `NULL` | `UNKNOWN` | No value to compare |

**`NULL` differs from zero, an empty string, and the text `'NULL'`.** For instance, in many DBMSs, `''` is a genuine empty string; `'NULL'` is a four-letter string; `0` is a number. Some DBMSs have specific rules for empty strings, so when migrating systems you must verify how missing data is represented.

At the logic level, `UNKNOWN` is the **result of a conditional expression**. In systems with a `BOOLEAN` type, an undetermined conditional expression can be represented by the SQL `NULL` value of boolean type; there is no need to create a “third data type” named UNKNOWN for columns.

## 3. Ordinary Comparisons Encountering `NULL`

Operators such as `=`, `<>` (not equal), `<`, `<=`, `>`, `>=` compare values. For ordinary data types and standard SQL semantics, if an operand is `NULL`, the comparison result is `UNKNOWN`.

| Conditional Expression | Truth Value |
|---|---|
| `85 >= 80` | `TRUE` |
| `70 >= 80` | `FALSE` |
| `NULL >= 80` | `UNKNOWN` |
| `NULL = 80` | `UNKNOWN` |
| `NULL <> 80` | `UNKNOWN` |
| `NULL = NULL` | `UNKNOWN` |
| `NULL <> NULL` | `UNKNOWN` |

The most common pitfall is that **`NULL = NULL` does not yield `TRUE`**. Two positions both lacking a value are insufficient to assert whether the two values are equal. Likewise, `NULL <> NULL` does not yield `TRUE`.

### 3.1. Do Not Test for `NULL` Using the Equals Sign

Semantically wrong:

```sql
-- Cannot find rows with NULL score this way.
SELECT candidate_id, full_name
FROM candidates
WHERE score = NULL;
```

Correct:

```sql
SELECT candidate_id, full_name
FROM candidates
WHERE score IS NULL;
```

To find rows that already have a score:

```sql
SELECT candidate_id, full_name
FROM candidates
WHERE score IS NOT NULL;
```

`IS NULL` and `IS NOT NULL` are **missing-value state predicates**, each returning `TRUE` or `FALSE`. They do not use the ordinary equality operator to compare against a “value named NULL”.

### 3.2. Be Careful with Negating Comparisons

With a `NULL` score:

```text
score >= 80          → UNKNOWN
NOT (score >= 80)    → UNKNOWN
score < 80           → UNKNOWN
```

Therefore, `NOT (score >= 80)` is **not equivalent to “all candidates who have not reached 80 points, including ungraded ones”**. It only finds those who have a score and fail `score >= 80`. If business rules require including ungraded candidates, state that explicitly in the condition.

## 4. Three Truth Tables to Memorize

In the truth tables, abbreviations are `T` = `TRUE`, `F` = `FALSE`, `U` = `UNKNOWN`.

### 4.1. The `NOT` Operator

| P | `NOT P` |
|---|---|
| T | F |
| F | T |
| U | U |

Negation **does not eliminate indeterminacy**. When we do not know whether a condition is true or false, we also do not know whether its negation is true or false.

### 4.2. The `AND` and `OR` Operators

| P | Q | `P AND Q` | `P OR Q` |
|---|---|---|---|
| T | T | T | T |
| T | F | F | T |
| T | U | U | T |
| F | T | F | T |
| F | F | F | F |
| F | U | F | U |
| U | T | U | T |
| U | F | F | U |
| U | U | U | U |

Two very useful rules:

- **`FALSE AND UNKNOWN = FALSE`**: just one definitely false condition makes the entire `AND` definitely false.
- **`TRUE OR UNKNOWN = TRUE`**: just one definitely true condition makes the entire `OR` definitely true.

Conversely, **`TRUE AND UNKNOWN = UNKNOWN`** and **`FALSE OR UNKNOWN = UNKNOWN`**, because the final outcome still depends on the unknown part.

### 4.3. Example from Candidate Scores

For Bình with `score = NULL`:

```text
P: score >= 80                  → UNKNOWN
Q: score IS NULL                → TRUE

P AND Q                         → UNKNOWN
P OR Q                          → TRUE
NOT P                           → UNKNOWN
```

Do not equate “cannot prove P true” with “P is false”. That is precisely why SQL needs three-valued logic.

### 4.4. Two-Valued Logic Laws Requiring Caution

In two-valued logic, `P OR NOT P` is always true. But if `P = UNKNOWN`:

```text
P OR NOT P   = UNKNOWN OR UNKNOWN  = UNKNOWN
P AND NOT P  = UNKNOWN AND UNKNOWN = UNKNOWN
```

Consequently, `WHERE P OR NOT P` does not necessarily retrieve all rows. If `P` compares against a nullable column, unknown rows may be excluded from both branches.

In SQL, never automatically apply ordinary true/false logic deductions while forgetting the `UNKNOWN` case.

## 5. Creating Sample Data for Testing

SQL statements from here on use syntax close to PostgreSQL. Examples are designed to be runnable sequentially on a test database. For other DBMSs, adjust syntax and functions according to product documentation.

```sql
CREATE TABLE candidates (
    candidate_id INTEGER PRIMARY KEY,
    full_name VARCHAR(80) NOT NULL,
    score INTEGER CHECK (score BETWEEN 0 AND 100),
    review_note TEXT
);

INSERT INTO candidates (candidate_id, full_name, score, review_note)
VALUES
    (101, 'Linh', 85, NULL),
    (102, 'An',   70, 'Thiếu giấy tờ'),
    (103, 'Bình', NULL, 'Chưa chấm'),
    (104, 'Chi',  95, ''),
    (105, 'Dũng', NULL, NULL);
```

The `score` column allows `NULL` because it does not have `NOT NULL`. The constraint `CHECK (score BETWEEN 0 AND 100)` only rejects known values outside the range; why `NULL` passes `CHECK` will be explained in detail later.

Once the sample data is loaded, the query:

```sql
SELECT candidate_id, full_name, score
FROM candidates
ORDER BY candidate_id;
```

returns the exact five rows shown at the beginning of the lesson.

### 5.1. Viewing What Conditions Evaluate To

In PostgreSQL, an undetermined boolean expression displays as a `NULL` value in results. To clearly categorize the three values without relying on how `NULL` is displayed, we use `CASE`:

```sql
SELECT
    candidate_id,
    full_name,
    score,
    CASE
        WHEN score >= 80 THEN 'TRUE'
        WHEN score < 80 THEN 'FALSE'
        ELSE 'UNKNOWN'
    END AS at_least_80
FROM candidates
ORDER BY candidate_id;
```

| candidate_id | full_name | score | at_least_80 |
|---:|---|---:|---|
| 101 | Linh | 85 | TRUE |
| 102 | An | 70 | FALSE |
| 103 | Bình | `NULL` | UNKNOWN |
| 104 | Chi | 95 | TRUE |
| 105 | Dũng | `NULL` | UNKNOWN |

`CASE WHEN` enters a branch only when that branch's condition is `TRUE`. When `score` is `NULL`, both `score >= 80` and `score < 80` are UNKNOWN, so it falls into `ELSE`. Here `'UNKNOWN'` is merely a **readable text label**, distinct from the actual `UNKNOWN` truth value.

## 6. `WHERE`: Keeps Only Rows Where the Condition Is TRUE

This is the most important practical rule of 3VL:

| Result of `WHERE` Condition | Is the Row Returned? |
|---|---|
| `TRUE` | Yes |
| `FALSE` | No |
| `UNKNOWN` | No |

Example finding candidates scoring at least 80:

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE score >= 80
ORDER BY candidate_id;
```

The result contains only **101 (Linh) and 104 (Chi)**. Bình and Dũng have `NULL` scores, so the comparison yields UNKNOWN and they are not returned.

### 6.1. `NOT` Does Not Automatically Recover Rows Excluded Due to UNKNOWN

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE NOT (score >= 80)
ORDER BY candidate_id;
```

The result contains only **102 (An)**, not 103 or 105. Reason:

```text
Linh: score >= 80 = TRUE     → NOT TRUE    = FALSE   → excluded
An:   score >= 80 = FALSE    → NOT FALSE   = TRUE    → kept
Bình: score >= 80 = UNKNOWN  → NOT UNKNOWN = UNKNOWN → excluded
Chi:  score >= 80 = TRUE     → NOT TRUE    = FALSE   → excluded
Dũng: score >= 80 = UNKNOWN  → NOT UNKNOWN = UNKNOWN → excluded
```

If the requirement is “those who **did not pass** or **have not been graded yet**”, write both branches explicitly:

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE score < 80 OR score IS NULL
ORDER BY candidate_id;
```

Result: **102, 103, 105**.

### 6.2. A Condition That Seems to Cover All Numbers Still Skips NULL

```sql
SELECT candidate_id
FROM candidates
WHERE score >= 80 OR score < 80
ORDER BY candidate_id;
```

Result: **101, 102, 104**. The two ungraded candidates are not in the result, because `UNKNOWN OR UNKNOWN` remains `UNKNOWN`. If you want all candidates, omit this condition; if you need to describe grading status, classify `NULL` explicitly.

### 6.3. `IS TRUE`, `IS FALSE`, `IS UNKNOWN`

SQL and several DBMSs, including PostgreSQL, support direct predicates on truth values:

```sql
SELECT candidate_id
FROM candidates
WHERE (score >= 80) IS UNKNOWN
ORDER BY candidate_id;
```

Result: **103, 105**. For the comparison expression `score >= 80` in the example, this is equivalent to `score IS NULL`.

```sql
-- PostgreSQL: keeps rows where the comparison is not TRUE,
-- i.e., FALSE or UNKNOWN.
SELECT candidate_id
FROM candidates
WHERE (score >= 80) IS NOT TRUE
ORDER BY candidate_id;
```

Result: **102, 103, 105**.

`IS NOT TRUE` differs from `NOT (...)`: the former checks that the condition **is not in the TRUE state**, thus including UNKNOWN; the latter is 3VL negation and leaves UNKNOWN unchanged.

## 7. `AND`, `OR` in Business Filters

Suppose a manager wants to select candidates **with a score of 80 or above, or ungraded**:

```sql
SELECT candidate_id, full_name, score
FROM candidates
WHERE score >= 80 OR score IS NULL
ORDER BY candidate_id;
```

Result: **101, 103, 104, 105**. For ungraded rows, `score >= 80` is UNKNOWN, but `score IS NULL` is TRUE, so the entire expression is TRUE.

If `AND` is used:

```sql
SELECT candidate_id
FROM candidates
WHERE score >= 80 AND score IS NULL;
```

No rows are returned. For candidates with scores, `score IS NULL` is FALSE; for ungraded candidates, we get `UNKNOWN AND TRUE = UNKNOWN`. No case evaluates to TRUE.

### 7.1. Use Parentheses When Combining Multiple Conditions

In SQL, `NOT` has higher precedence than `AND`, followed by `OR`. Thus:

```sql
WHERE score >= 80 OR score IS NULL AND candidate_id > 103
```

is interpreted as:

```sql
WHERE score >= 80
   OR (score IS NULL AND candidate_id > 103)
```

If the requirement is “consider only candidates with ID > 103, while accepting passing or ungraded scores”, you need:

```sql
WHERE (score >= 80 OR score IS NULL)
  AND candidate_id > 103
```

In conditions involving multiple `NULL`s, parentheses clarify business intent and prevent unexpected results.

**Do not rely on the written order of conditions to guarantee SQL evaluates them in that order per row.** The DBMS may optimize or reorder how expressions are executed. Especially when one branch might divide by 0 or cause a cast error, handle edge cases safely within the expression itself or by normalizing input data.

## 8. `JOIN ... ON`: UNKNOWN Also Produces No Match

In an `INNER JOIN` using an `ON` condition, only row pairs whose join condition evaluates to **TRUE** match. Pairs resulting in `FALSE` or `UNKNOWN` are not considered matches.

Create two illustrative tables:

```sql
CREATE TABLE departments (
    department_id INTEGER PRIMARY KEY,
    department_name VARCHAR(50) NOT NULL
);

CREATE TABLE employees (
    employee_id INTEGER PRIMARY KEY,
    employee_name VARCHAR(50) NOT NULL,
    department_id INTEGER REFERENCES departments(department_id)
);

INSERT INTO departments VALUES
    (1, 'Kỹ thuật'),
    (2, 'Kế toán');

INSERT INTO employees VALUES
    (11, 'Mai', 1),
    (12, 'Nam', NULL),
    (13, 'Lan', 2);
```

With `INNER JOIN`:

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
JOIN departments AS d
  ON e.department_id = d.department_id
ORDER BY e.employee_id;
```

Result: **Mai – Kỹ thuật** and **Lan – Kế toán**. Nam has `department_id = NULL`, so `NULL = 1` and `NULL = 2` are both UNKNOWN; no department matches.

### 8.1. `LEFT JOIN` Preserves Unmatched Left Rows

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
LEFT JOIN departments AS d
  ON e.department_id = d.department_id
ORDER BY e.employee_id;
```

| employee_name | department_name |
|---|---|
| Mai | Kỹ thuật |
| Nam | `NULL` |
| Lan | Kế toán |

`LEFT JOIN` includes a row for Nam; unmatched right-side columns receive `NULL`. This is **the result of an outer join**, not proof that a department record named NULL exists.

### 8.2. Conditions in `ON` and `WHERE` Can Produce Different Results

Example:

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
LEFT JOIN departments AS d
  ON e.department_id = d.department_id
WHERE d.department_name = 'Kỹ thuật';
```

Returns only **Mai**. For Nam, `d.department_name = 'Kỹ thuật'` is UNKNOWN and is filtered out by `WHERE`. For Lan, the condition is FALSE.

If the department name condition is placed in `ON`:

```sql
SELECT e.employee_name, d.department_name
FROM employees AS e
LEFT JOIN departments AS d
  ON e.department_id = d.department_id
 AND d.department_name = 'Kỹ thuật'
ORDER BY e.employee_id;
```

The result has **all three employees**: Mai has `Kỹ thuật`, while Nam and Lan have `NULL` for department name in the joined output. `ON` decides **which rows match**, whereas `WHERE` filters **the post-join result**.

This is a distinction to check when writing reports that must include records without linked information.

## 9. `IN`, `NOT IN`, and the NULL Trap

`x IN (a, b, ...)` checks whether any value in the list equals `x`. When one element is `NULL`, the result can be undetermined.

```sql
-- PostgreSQL: results displayed as boolean or NULL.
SELECT
    7 IN (7, NULL)       AS a,
    42 IN (7, NULL)      AS b,
    7 NOT IN (7, NULL)   AS c,
    42 NOT IN (7, NULL)  AS d;
```

| Expression | Truth Value |
|---|---|
| `7 IN (7, NULL)` | TRUE (a matching element exists) |
| `42 IN (7, NULL)` | UNKNOWN (does not match 7, but cannot compare against NULL) |
| `7 NOT IN (7, NULL)` | FALSE |
| `42 NOT IN (7, NULL)` | UNKNOWN |

**`NOT IN` is especially error-prone:** if a subquery returns a `NULL`, values that do not match specific values may evaluate to UNKNOWN and be filtered out by `WHERE`. This contradicts the intuition of “not among the IDs I see”.

### 9.1. Example of a Subquery Containing NULL

Suppose there is a list of blocked candidates, but one record has an unknown ID:

```sql
CREATE TABLE exclusions (candidate_id INTEGER);
INSERT INTO exclusions VALUES (102), (NULL);
```

Query:

```sql
SELECT c.candidate_id
FROM candidates AS c
WHERE c.candidate_id NOT IN (
    SELECT e.candidate_id
    FROM exclusions AS e
);
```

Returns no rows:

- Candidate 102 matches blocked ID 102, so `NOT IN` is FALSE.
- Candidates 101, 103, 104, 105 do not match 102, but the list still has `NULL`; `NOT IN` evaluates to UNKNOWN.
- `WHERE` excludes both FALSE and UNKNOWN.

### 9.2. Using `NOT EXISTS` When Checking for No Matching Rows

```sql
SELECT c.candidate_id
FROM candidates AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM exclusions AS e
    WHERE e.candidate_id = c.candidate_id
)
ORDER BY c.candidate_id;
```

Result: **101, 103, 104, 105**.

`EXISTS` checks whether **at least one row** satisfies the condition in the subquery. `EXISTS` itself returns TRUE/FALSE based on row existence; the row `e.candidate_id = NULL` does not match any known candidate ID, so it does not turn every outcome into UNKNOWN as `NOT IN` does.

Another approach is filtering `NULL` out of the `NOT IN` set:

```sql
WHERE c.candidate_id NOT IN (
    SELECT e.candidate_id
    FROM exclusions AS e
    WHERE e.candidate_id IS NOT NULL
)
```

In this example, both approaches yield the same result. However, when the left-hand column can also be `NULL`, or when business logic changes, check the exact semantics. **`NOT EXISTS` generally expresses “no related record” more directly** and reduces risks from `NULL` in the subset.

## 10. `CHECK` Accepts UNKNOWN: Why?

One of the most surprising differences in 3VL is:

- **`WHERE`** keeps a row if the condition is TRUE; excludes FALSE and UNKNOWN.
- **`CHECK`**, per SQL semantics, accepts a row if the condition is **not FALSE**; that is, TRUE or UNKNOWN. Only FALSE violates a `CHECK` constraint.

With the `candidates` schema:

```sql
score INTEGER CHECK (score BETWEEN 0 AND 100)
```

`score = NULL` causes `score BETWEEN 0 AND 100` to become UNKNOWN. Because `CHECK` does not consider UNKNOWN a violation, rows 103 and 105 can be inserted successfully.

| `score` Value | `score BETWEEN 0 AND 100` | Does `CHECK` Allow It? |
|---:|---|---|
| 85 | TRUE | Yes |
| 0 | TRUE | Yes |
| 101 | FALSE | No |
| -1 | FALSE | No |
| `NULL` | UNKNOWN | Yes, if column is not forbidden by `NOT NULL` |

To require **always having a score and that score being valid**, add `NOT NULL`:

```sql
CREATE TABLE final_scores (
    candidate_id INTEGER PRIMARY KEY,
    score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)
);
```

Then `NULL` violates `NOT NULL`; numbers outside 0–100 violate `CHECK`. The two constraints address **two different requirements**.

### 10.1. Nullable Foreign Keys and UNIQUE Also Need Separate Understanding

A foreign key column can allow `NULL` if `NOT NULL` is not declared; in typical single-column foreign keys, a `NULL` value is not required to reference a specific row in the target table. That differs from having a “row with a NULL key”.

For `UNIQUE`, handling of multiple `NULL`s is not completely identical across DBMSs. Many systems allow multiple `NULL` values in a unique column; some systems or configurations have different rules. You cannot rely solely on `NULL = NULL` being UNKNOWN to deduce that every DBMS allows unlimited `NULL`s in a unique constraint.

When designing keys and uniqueness, always determine **whether data is allowed to be missing** and verify the exact behavior of the DBMS.

## 11. `COUNT`, Aggregate Functions, and `GROUP BY` with NULL

SQL has specific rules for aggregations:

- `COUNT(*)` counts **every row**, including rows with `NULL` values.
- `COUNT(column)` counts rows where the `column` expression is **not `NULL`**.
- `SUM(column)`, `AVG(column)`, `MIN(column)`, `MAX(column)` typically ignore `NULL` inputs.
- `COUNT(DISTINCT column)` counts the number of distinct **non-NULL** values.
- When there are no non-`NULL` input values, many aggregate functions such as `SUM` and `AVG` return `NULL`, while `COUNT` returns 0.

With the `candidates` table:

```sql
SELECT
    COUNT(*) AS all_candidates,
    COUNT(score) AS scored_candidates,
    COUNT(DISTINCT score) AS distinct_scores,
    SUM(score) AS total_score,
    AVG(score) AS average_score
FROM candidates;
```

Result:

| all_candidates | scored_candidates | distinct_scores | total_score | average_score |
|---:|---:|---:|---:|---:|
| 5 | 3 | 3 | 250 | Approx. 83.33 |

`AVG(score)` divides only by the **three people who have scores**, not all five. If business rules want to report the graded rate, divide the graded count by the total number of candidates; do not silently treat `NULL` scores as 0.

### 11.1. `GROUP BY` Groups NULL Values Together

```sql
SELECT score, COUNT(*) AS occurrences
FROM candidates
GROUP BY score
ORDER BY score NULLS LAST;
```

In PostgreSQL, the result has four groups: scores 70, 85, 95 (one row each) and the `NULL` group (two input rows). Grouping `NULL` values into the same group does **not** prove `NULL = NULL` is TRUE. SQL defines separate grouping/deduplication rules, generally based on values being **not distinct** for grouping purposes.

`SELECT DISTINCT score FROM candidates` also returns each of 70, 85, 95 once and **NULL once**.

### 11.2. `HAVING` Also Keeps Only Groups Where the Condition Is TRUE

```sql
SELECT
    (score IS NULL) AS unscored,
    COUNT(*) AS number_of_candidates,
    AVG(score) AS average_score
FROM candidates
GROUP BY (score IS NULL)
HAVING AVG(score) >= 80;
```

The group `score IS NULL = FALSE` has three score values averaging around 83.33 and satisfies `HAVING`. The group `score IS NULL = TRUE` has two rows, but `AVG(score)` is `NULL`; comparing with 80 yields UNKNOWN, so the group is excluded.

Thus, like `WHERE`, `HAVING` keeps only groups where the filter expression evaluates to TRUE.

## 12. `COALESCE` Replaces NULL, But Can Change Meaning

`COALESCE(a, b, ...)` returns the **first non-`NULL`** value in the list. It is useful for displaying labels or applying fallback values **when business rules allow**:

```sql
SELECT
    candidate_id,
    COALESCE(review_note, 'Chưa ghi chú') AS note_display
FROM candidates
ORDER BY candidate_id;
```

In the sample data:

- 101 and 105 have `review_note = NULL`, so they display `Chưa ghi chú`.
- 104 has `review_note = ''`, so `COALESCE` returns **the empty string**, not `Chưa ghi chú`.

If you want to treat empty strings as missing too, you can use `NULLIF` to convert empty strings specifically to `NULL`, then use `COALESCE`:

```sql
SELECT
    candidate_id,
    COALESCE(NULLIF(review_note, ''), 'Chưa ghi chú') AS note_display
FROM candidates;
```

However, **do not default ungraded scores to 0**:

```sql
-- This calculation assumes ungraded candidates have a score of 0.
-- Only use when business policy truly specifies this.
SELECT AVG(COALESCE(score, 0))
FROM candidates;
```

The query returns **50** because it computes `(85 + 70 + 0 + 95 + 0) / 5`; different from `AVG(score)` at about 83.33. Both results are computed accurately according to the SQL expressions written, but **their business interpretations are completely different**.

### 12.1. NULL-Aware Comparison: `IS DISTINCT FROM`

When you need to see whether two values differ **including missing-data cases**, some DBMSs support:

```sql
-- PostgreSQL (and some other DBMSs).
SELECT
    NULL IS DISTINCT FROM NULL     AS different_1,
    NULL IS DISTINCT FROM 80       AS different_2,
    80 IS NOT DISTINCT FROM 80     AS same_1,
    NULL IS NOT DISTINCT FROM NULL AS same_2;
```

| Expression | Result |
|---|---|
| `NULL IS DISTINCT FROM NULL` | FALSE |
| `NULL IS DISTINCT FROM 80` | TRUE |
| `80 IS NOT DISTINCT FROM 80` | TRUE |
| `NULL IS NOT DISTINCT FROM NULL` | TRUE |

Unlike `=` and `<>`, these two operations provide **TRUE/FALSE results even when NULL is present** under missing-value-aware comparison semantics. They are useful when reconciling old/new data or detecting changes in nullable columns.

**Compatibility:** operator names and support scope vary by product and version. For example, PostgreSQL supports `IS DISTINCT FROM`; MySQL has the `NULL`-safe equality operator `<=>`. When writing cross-DBMS SQL, check the equivalent representation on the target DBMS.

## 13. Designing Missing-Data States According to Business Meaning

SQL has one general `NULL` marker, whereas business logic often has multiple distinct states:

| Context | What Must Be Distinguished? | Possible Modeling Choice |
|---|---|---|
| Candidate score | Ungraded / graded / not applicable | Nullable `score` combined with explicit grading status if needed |
| Payment date | Unpaid / paid / free / refunding | Separate payment status; actual date can be nullable |
| Phone number | Unknown / customer declined to provide / verified | Phone number column and verification/declaration status |
| Secondary address | Not applicable / not entered | Can use `NULL`; add status only if product needs to distinguish |
| Discount amount | No discount / not calculated / 0% | Clear conventions on value 0, `NULL`, and calculation status |

Do not use `0`, `-1`, `''`, or `'N/A'` strings to represent every type of missing data if those values can carry real meaning. Unclear **sentinel values** distort statistics, constraints, and queries.

### 13.1. When Should NULL Be Allowed?

Allow `NULL` when a missing value is an accepted state of the data. Example:

```sql
CREATE TABLE interviews (
    interview_id INTEGER PRIMARY KEY,
    candidate_id INTEGER NOT NULL REFERENCES candidates(candidate_id),
    scheduled_at TIMESTAMP,
    completed_at TIMESTAMP
);
```

Completion time may not exist before the interview takes place, so a nullable `completed_at` column can be reasonable. However, if you need to distinguish “cancelled”, “not yet occurred”, and “occurred but forgot to enter time”, looking only at `completed_at IS NULL` is insufficient. You need an appropriate status field and consistent rules.

### 13.2. Conditional Constraints Must Account for UNKNOWN

Suppose the problem states: once a record is graded, `score` must have a value. If you only write `CHECK (status <> 'SCORED' OR score BETWEEN 0 AND 100)`, the case `status = 'SCORED'` and `score = NULL` produces `FALSE OR UNKNOWN = UNKNOWN`, so `CHECK` **still accepts it**.

More accurately, check presence explicitly:

```sql
CREATE TABLE assessments (
    assessment_id INTEGER PRIMARY KEY,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('PENDING', 'SCORED')),
    score INTEGER
        CHECK (score BETWEEN 0 AND 100),
    CONSTRAINT scored_must_have_score
        CHECK (status <> 'SCORED' OR score IS NOT NULL)
);
```

With `status = 'SCORED'`, if `score IS NULL` then the right-hand side is FALSE and the constraint is violated. With `PENDING`, the left-hand side condition is TRUE, so the score can be missing. If business rules also dictate that `PENDING` records **must not have a score**, add the corresponding condition; do not assume it is implied by this constraint.

## 14. Common Misconceptions

**“NULL equals NULL, because both are empty.”** In ordinary `=` comparisons, `NULL = NULL` yields UNKNOWN. Use `IS NULL` to check for absence or a NULL-aware comparison when reconciling two values.

**“UNKNOWN is just FALSE.”** No. `NOT UNKNOWN = UNKNOWN`; `TRUE OR UNKNOWN = TRUE`; `FALSE AND UNKNOWN = FALSE`. `WHERE` happens to exclude both FALSE and UNKNOWN, but the two truth values are not the same.

**“NOT(score >= 80) will also return NULL scores.”** No. With `score = NULL`, both the comparison and its negation are UNKNOWN. You must add `score IS NULL` when wanting ungraded individuals.

**“NOT IN is a sure way to get all IDs not in the list.”** If the list contains NULL, non-matching comparisons can become UNKNOWN. Evaluate `NOT EXISTS` or filter NULL out of the list.

**“CHECK(score > 0) guarantees score is always entered.”** No. `CHECK` allows UNKNOWN; `NOT NULL` must be added to require a value.

**“Filtering on the right column in WHERE after LEFT JOIN still preserves all left rows.”** Incorrect if the filter expression eliminates NULL values generated by the outer join. Distinguish matching conditions in `ON` from filtering conditions in `WHERE`.

**“COUNT(score) counts all candidates.”** It counts only rows with non-NULL `score`. `COUNT(*)` counts all rows.

**“AVG(COALESCE(score,0)) is always more reasonable than AVG(score).”** These are two different metric definitions. Replacing NULL with 0 is only reasonable if business logic genuinely treats no score as score 0.

**“Two NULL values landing in the same GROUP BY group means NULL = NULL is TRUE.”** Grouping/deduplication uses SQL's own rules; that does not change the result of the ordinary `=` operator.

## 15. Self-Practice

### Exercise 1: Fill in the Truth Table

Given `P = UNKNOWN`, `Q = FALSE`. Compute:

1. `NOT P`
2. `P AND Q`
3. `P OR Q`
4. `NOT (P OR Q)`

*Answer:* **UNKNOWN, FALSE, UNKNOWN, UNKNOWN**, respectively. Note that `FALSE` determines the result of `AND`, but does not determine the result of `OR` when the other side is UNKNOWN.

### Exercise 2: Read the WHERE Result

Given the `candidates` table with scores 85, 70, NULL, 95, NULL, predict the returned IDs:

```sql
SELECT candidate_id
FROM candidates
WHERE NOT (score < 80)
ORDER BY candidate_id;
```

*Answer:* **101, 104**. Score 70 is excluded because `score < 80` is TRUE and its negation is FALSE; the two NULL scores are excluded because negating UNKNOWN remains UNKNOWN.

### Exercise 3: Find Both Non-Passing and Ungraded Candidates

Write a condition to retrieve people with `score < 80` **or** without a score yet.

*Answer:*

```sql
WHERE score < 80 OR score IS NULL
```

Result: **102, 103, 105**.

### Exercise 4: CHECK and NULL

DDL snippet:

```sql
CREATE TABLE tests (
    id INTEGER PRIMARY KEY,
    mark INTEGER CHECK (mark BETWEEN 0 AND 10)
);
```

Can a row `(1, NULL)` be inserted? How do you force `mark` to always have a value?

*Answer:* **Yes**, that row can be inserted because the CHECK condition evaluates to UNKNOWN and `mark` lacks `NOT NULL`. To require a value, declare `mark INTEGER NOT NULL CHECK (mark BETWEEN 0 AND 10)`.

### Exercise 5: The NOT IN Trap

Why does the condition `candidate_id NOT IN (102, NULL)` not return 101 even though 101 differs from 102?

*Answer:* `101 <> 102` is TRUE, but `101 <> NULL` is UNKNOWN; the entire `NOT IN` check becomes UNKNOWN, so `WHERE` excludes the row. When checking for no related rows, consider `NOT EXISTS`.

### Exercise 6: JOIN and Unlinked Results

There are three employees: Mai belongs to department 1, Nam has no department (`NULL`), Lan belongs to department 2. How many rows does a `LEFT JOIN` to the departments table return? If `WHERE d.department_name = 'Kỹ thuật'` is added, how many rows remain?

*Answer:* The initial `LEFT JOIN` returns **3 rows**. Adding the `WHERE` condition keeps only **Mai** because Nam gets UNKNOWN on the comparison and Lan gets FALSE.

### Exercise 7: Counting Candidates Properly

With the five sample candidates where three are graded, predict:

```sql
SELECT COUNT(*), COUNT(score), AVG(score)
FROM candidates;
```

*Answer:* **5**, **3**, and average **250/3 ≈ 83.33**. The two NULL scores do not participate in AVG.

### Exercise 8: Writing Constraints to Avoid UNKNOWN

A design has `status` and `score` columns; when `status = 'SCORED'`, `score` must exist. Why is `CHECK (status <> 'SCORED' OR score >= 0)` insufficient? Write the fix.

*Answer:* When graded but score is NULL, the condition becomes `FALSE OR UNKNOWN = UNKNOWN` and CHECK accepts it. You need `CHECK (status <> 'SCORED' OR score IS NOT NULL)`, along with a score domain constraint like `CHECK (score BETWEEN 0 AND 100)`.

## 16. Key Takeaways

- `NULL` is a missing-value marker; ordinary comparisons involving `NULL` usually yield **UNKNOWN**, including `NULL = NULL`.
- SQL logic has three values: **TRUE, FALSE, UNKNOWN**. `NOT UNKNOWN` remains UNKNOWN; both sides of `AND`/`OR` follow dedicated truth tables.
- **`WHERE` and `HAVING` keep only TRUE**. In `INNER JOIN`, an `ON` condition produces a match only when TRUE.
- **`CHECK` rejects only FALSE**, so `NOT NULL` and presence checks may be necessary.
- Use `IS NULL` / `IS NOT NULL` to test for missing values; consider `IS [NOT] DISTINCT FROM` when NULL-aware comparison is needed.
- `NOT IN` can produce unwanted results when the list contains `NULL`; `NOT EXISTS` is usually clearer for “no matching row”.
- `COUNT(*)` and `COUNT(column)` count different things; `AVG(column)` ignores NULL while `AVG(COALESCE(column,0))` changes the calculation.
- Always explicitly specify **the business meaning of missing data**, instead of implicitly treating NULL as 0, FALSE, or an empty string.

Understanding three-valued logic helps you write accurate SQL queries, design reliable integrity constraints, read JOIN and aggregation results properly, and avoid hard-to-spot data bugs in database applications.

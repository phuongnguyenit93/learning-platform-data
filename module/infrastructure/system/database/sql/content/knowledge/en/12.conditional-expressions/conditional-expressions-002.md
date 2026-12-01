# Branch Order, ELSE, and Results When No Branch Matches in SQL

In SQL, **`CASE`** lets an expression return **different values depending on conditions**. You can use `CASE` to classify scores, display status names, calculate discounts, group data, define custom sort priorities, or update values based on business rules.

What makes `CASE` confusing is not the `WHEN ... THEN` syntax, but three rules:

1. **Branches are evaluated in order from top to bottom.**
2. **The first matching branch determines the result; later matching branches do not override it.**
3. **If no branch matches, `ELSE` determines the result. Without `ELSE`, the result is `NULL`.**

This lesson belongs to the **Conditional Branching in SQL** chapter of the Database SQL module. Examples run on **PostgreSQL**, accompanied by notes on how they apply in MySQL, SQL Server, Oracle Database, and SQLite.

## 1. CASE is a value-selection expression, not a statement controlling all SQL lines

Common pattern:

```sql
CASE
    WHEN condition_1 THEN result_1
    WHEN condition_2 THEN result_2
    WHEN condition_3 THEN result_3
    ELSE fallback_result
END
```

This is an **expression**: it produces a single value. Therefore, it can appear in `SELECT`, `ORDER BY`, `GROUP BY`, `UPDATE ... SET`, or other valid expressions.

Self-contained example without a table:

```sql
SELECT
    CASE
        WHEN 85 >= 90 THEN 'Excellent'
        WHEN 85 >= 80 THEN 'Good'
        WHEN 85 >= 65 THEN 'Pass'
        ELSE 'Needs improvement'
    END AS classification;
```

The result is `Good` because:

- `85 >= 90` is **FALSE**.
- `85 >= 80` is **TRUE**, so `'Good'` is chosen.
- `'Pass'` is not chosen next, even though `85 >= 65` is also true.

Note that `CASE` **does not have `END IF`** in this SQL expression syntax. A `CASE` expression ends with `END`, and if it is part of a complete SQL query, the semicolon `;` normally goes **after** the query.

```text
CASE
  WHEN condition A?
      TRUE  → value A → END
      not TRUE
  WHEN condition B?
      TRUE  → value B → END
      not TRUE
  WHEN condition C?
      TRUE  → value C → END
      not TRUE
  ELSE fallback value → END
```

**A “matching” condition in searched `CASE WHEN` is one that evaluates to `TRUE`.** Both `FALSE` and `UNKNOWN` skip that branch.

## 2. Branch order: the first true branch wins

### 2.1. When conditions overlap

Consider a grading scale:

- 90 or above: `Excellent`.
- 80 or above: `Good`.
- 65 or above: `Pass`.
- Below 65: `Fail`.

A correct way to write this:

```sql
SELECT
    score,
    CASE
        WHEN score >= 90 THEN 'Excellent'
        WHEN score >= 80 THEN 'Good'
        WHEN score >= 65 THEN 'Pass'
        ELSE 'Fail'
    END AS grade
FROM (
    VALUES (95), (85), (70), (55)
) AS sample_scores(score);
```

Result:

| score | grade |
|---:|---|
| 95 | Excellent |
| 85 | Good |
| 70 | Pass |
| 55 | Fail |

Each high score also satisfies one or more lower thresholds. Ordering **from highest threshold to lowest** ensures each row is assigned to the right tier.

### 2.2. Changing the order can produce wrong results

```sql
SELECT
    score,
    CASE
        WHEN score >= 65 THEN 'Pass'
        WHEN score >= 80 THEN 'Good'
        WHEN score >= 90 THEN 'Excellent'
        ELSE 'Fail'
    END AS grade
FROM (
    VALUES (95), (85), (70), (55)
) AS sample_scores(score);
```

In this example, 95, 85, and 70 all receive `Pass`. As soon as `score >= 65` is true, that branch is selected. The two subsequent branches **never have a chance to become the result** for any score ≥ 65.

This is a **branch-ordering bug**, not a syntax error. The DBMS still executes the query and returns data, but the results violate the business requirement.

### 2.3. Two ways to make conditions clear

**Approach 1 — Order conditions from most specific to most general:**

```sql
CASE
    WHEN score >= 90 THEN 'Excellent'
    WHEN score >= 80 THEN 'Good'
    WHEN score >= 65 THEN 'Pass'
    ELSE 'Fail'
END
```

**Approach 2 — Write non-overlapping intervals:**

```sql
CASE
    WHEN score >= 90 THEN 'Excellent'
    WHEN score >= 80 AND score < 90 THEN 'Good'
    WHEN score >= 65 AND score < 80 THEN 'Pass'
    WHEN score < 65 THEN 'Fail'
    ELSE 'No score'
END
```

Approach 2 is longer but explicitly documents the boundaries of each interval. Notably, the `ELSE 'No score'` branch here also handles `score IS NULL`.

With **non-overlapping** conditions that together cover the data domain, changing their order may not alter the result. Even so, order remains part of `CASE` semantics; present branches in a priority order that readers can verify easily.

## 3. How ELSE works when no branch is selected

`ELSE` provides the **fallback value** when none of the `WHEN` conditions evaluate to `TRUE`.

```sql
SELECT
    CASE
        WHEN 42 >= 90 THEN 'Excellent'
        WHEN 42 >= 65 THEN 'Pass'
        ELSE 'Fail'
    END AS result;
```

The result is `Fail`.

If `ELSE` is omitted:

```sql
SELECT
    CASE
        WHEN 42 >= 90 THEN 'Excellent'
        WHEN 42 >= 65 THEN 'Pass'
    END AS result;
```

The result is **`NULL`**, not an empty string, 0, or the last branch's value.

Semantically, the two expressions below are equivalent:

```sql
CASE
    WHEN score >= 90 THEN 'Excellent'
    WHEN score >= 65 THEN 'Pass'
END
```

```sql
CASE
    WHEN score >= 90 THEN 'Excellent'
    WHEN score >= 65 THEN 'Pass'
    ELSE NULL
END
```

### 3.1. Choosing ELSE based on business meaning

There are three distinct situations:

| Requirement | Appropriate `ELSE` | Meaning |
|---|---|---|
| Every score below 65 is a fail and the score column is non-NULL | `ELSE 'Fail'` | Classifies the full valid score domain |
| A score might not have been entered yet | `WHEN score IS NULL THEN 'No score'` and `ELSE 'Fail'` | Distinguishes missing data from a low score |
| You do not want to assign a result when no rule applies | Omit `ELSE` or use `ELSE NULL` | Preserves the undetermined state |

**There is no single “correct” `ELSE` value for every problem.** The key is not conflating “no data”, “no valid status”, and “falls into the lowest bucket”.

### 3.2. ELSE is not another WHEN condition

`ELSE` does not accept a condition:

```sql
-- Invalid CASE syntax.
CASE
    WHEN score >= 65 THEN 'Pass'
    ELSE score < 65 THEN 'Fail'
END
```

Correct version:

```sql
CASE
    WHEN score >= 65 THEN 'Pass'
    ELSE 'Fail'
END
```

If you need to distinguish `score IS NULL`, add another `WHEN` before `ELSE` instead of placing a condition after `ELSE`.

## 4. No ELSE: how NULL appears

`NULL` in SQL generally represents **the absence of a defined value**, not the string `'NULL'`.

Example:

```sql
SELECT
    CASE
        WHEN 10 < 0 THEN 'Negative'
    END AS classification;
```

No condition is true and there is no `ELSE`, so `classification` is `NULL`.

To observe this in PostgreSQL, you can use `IS NULL`:

```sql
SELECT
    (
        CASE
            WHEN 10 < 0 THEN 'Negative'
        END
    ) IS NULL AS no_branch_matched;
```

The result is `TRUE`.

If a `CASE` expression appears inside string concatenation or arithmetic, `NULL` can propagate:

```sql
SELECT
    'Result: ' ||
    CASE
        WHEN 10 < 0 THEN 'Negative'
    END AS display_text;
```

In PostgreSQL, `display_text` evaluates to `NULL`, because `'Result: ' || NULL` produces `NULL`.

One way to supply an inline fallback label:

```sql
SELECT
    'Result: ' ||
    CASE
        WHEN 10 < 0 THEN 'Negative'
        ELSE 'Not negative'
    END AS display_text;
```

The result is `Result: Not negative`.

You can also use `COALESCE` if you want to handle a `CASE` expression that may return `NULL`:

```sql
SELECT
    COALESCE(
        CASE
            WHEN 10 < 0 THEN 'Negative'
        END,
        'No label'
    ) AS classification;
```

Still, consider this: adding `ELSE` directly inside `CASE` usually communicates the rule more clearly when the fallback value belongs to the classification logic itself.

## 5. NULL and UNKNOWN in WHEN conditions

In SQL, a condition can take **three-valued logic**:

- `TRUE`: selects the branch.
- `FALSE`: skips the branch.
- `UNKNOWN`: also skips the branch.

`UNKNOWN` typically arises when standard comparisons involve `NULL`.

### 5.1. NULL scores do not satisfy comparisons

```sql
SELECT
    score,
    CASE
        WHEN score >= 80 THEN 'High'
        WHEN score < 80 THEN 'Low'
        ELSE 'Unspecified'
    END AS result
FROM (
    VALUES (90), (60), (NULL::INTEGER)
) AS t(score);
```

Result:

| score | result |
|---:|---|
| 90 | High |
| 60 | Low |
| `NULL` | Unspecified |

For the `NULL` row, both `score >= 80` and `score < 80` evaluate to `UNKNOWN`; neither branch is selected.

**Do not assume that because a value is not in the “high” group, it automatically belongs to the “low” group.** In SQL's three-valued logic, unknown data is a separate case.

### 5.2. Using IS NULL for a missing-data branch

```sql
CASE
    WHEN score IS NULL THEN 'No score'
    WHEN score >= 90 THEN 'Excellent'
    WHEN score >= 80 THEN 'Good'
    WHEN score >= 65 THEN 'Pass'
    ELSE 'Fail'
END
```

Although `WHEN score IS NULL` could be placed after comparisons if there are no overlapping conditions, putting it first usually helps readers spot the **missing-data rule** immediately.

Do not write:

```sql
-- Does not detect NULL using ordinary comparison.
WHEN score = NULL THEN 'No score'
```

Write:

```sql
WHEN score IS NULL THEN 'No score'
```

`NULL` is not compared as a regular value with the `=` operator.

## 6. Two forms of CASE: searched CASE and simple CASE

SQL has two most commonly used `CASE` expression forms.

### 6.1. Searched CASE — each WHEN is a condition

```sql
CASE
    WHEN score IS NULL THEN 'No score'
    WHEN score >= 90 THEN 'Excellent'
    WHEN score >= 65 THEN 'Pass'
    ELSE 'Fail'
END
```

This form fits when branches contain:

- Comparison operators like `>`, `>=`, `<`, `<=`.
- Multiple conditions with `AND`/`OR`.
- `IS NULL` or `IS NOT NULL` checks.
- `EXISTS`, `IN`, `BETWEEN`, `LIKE`, and other logical predicates.

### 6.2. Simple CASE — comparing one expression against WHEN values

```sql
CASE status_code
    WHEN 'APPROVED' THEN 'Approved'
    WHEN 'PENDING' THEN 'Pending'
    WHEN 'REJECTED' THEN 'Rejected'
    ELSE 'Unspecified'
END
```

This form fits when comparing **the same expression** `status_code` against several specific values using equality comparison.

You can think of it as:

```sql
CASE
    WHEN status_code = 'APPROVED' THEN 'Approved'
    WHEN status_code = 'PENDING' THEN 'Pending'
    WHEN status_code = 'REJECTED' THEN 'Rejected'
    ELSE 'Unspecified'
END
```

The two expressions correspond in intent when normal values are compared for equality.

### 6.3. Simple CASE and NULL: an easy trap

Try:

```sql
SELECT
    CASE CAST(NULL AS VARCHAR(20))
        WHEN NULL THEN 'Matched NULL'
        ELSE 'Not matched'
    END AS simple_case_result;
```

The result in PostgreSQL is `Not matched`, because `NULL = NULL` does not evaluate to `TRUE`.

To check for `NULL`, use **searched CASE**:

```sql
SELECT
    CASE
        WHEN CAST(NULL AS VARCHAR(20)) IS NULL
            THEN 'Matched NULL'
        ELSE 'Not matched'
    END AS searched_case_result;
```

The result is `Matched NULL`.

Simple `CASE expr WHEN value` is not syntax for safely checking `NULL` by equality. When a requirement involves missing data, choose searched `CASE` with `IS NULL`.

## 7. Preparing the practice table

Create a table storing evaluation scores, statuses, and amounts. The following example is for PostgreSQL; run it only in a practice database and execute `CREATE TABLE`/`INSERT` once.

```sql
CREATE TABLE lesson152_applications (
    application_id INTEGER PRIMARY KEY,
    applicant_name VARCHAR(100) NOT NULL,
    score INTEGER,
    status_code VARCHAR(20),
    is_verified BOOLEAN,
    order_amount NUMERIC(12, 2),
    CONSTRAINT lesson152_score_range
        CHECK (score BETWEEN 0 AND 100)
);

INSERT INTO lesson152_applications (
    application_id,
    applicant_name,
    score,
    status_code,
    is_verified,
    order_amount
)
VALUES
    (1, 'An',   95, 'APPROVED', TRUE,  300000.00),
    (2, 'Bình', 85, 'APPROVED', FALSE,      0.00),
    (3, 'Chi',  75, 'PENDING',  TRUE,  120000.00),
    (4, 'Dũng', 60, 'REJECTED', FALSE,  50000.00),
    (5, 'Hà', NULL, 'PENDING',  NULL,       NULL),
    (6, 'Lan',  40, 'OTHER',    TRUE,  200000.00),
    (7, 'Minh', 90, NULL,       TRUE,  180000.00);
```

The sample table intentionally includes:

- Scores at various thresholds: 95, 90, 85, 75, 60, 40.
- A missing score: `score IS NULL`.
- Known and unknown statuses: `APPROVED`, `PENDING`, `REJECTED`, `OTHER`, `NULL`.
- `order_amount = 0` and `order_amount IS NULL` as **two distinct situations**.

The constraint `CHECK (score BETWEEN 0 AND 100)` rejects out-of-range scores, yet by itself still permits `score NULL` due to the three-valued logic of `CHECK`. That is intentional for this practice dataset.

## 8. Practicing branch order with scores

### 8.1. Complete classification

```sql
SELECT
    application_id,
    applicant_name,
    score,
    CASE
        WHEN score IS NULL THEN 'No score'
        WHEN score >= 90 THEN 'Excellent'
        WHEN score >= 80 THEN 'Good'
        WHEN score >= 65 THEN 'Pass'
        ELSE 'Fail'
    END AS grade
FROM lesson152_applications
ORDER BY application_id;
```

Result:

| ID | Name | Score | Grade |
|---:|---|---:|---|
| 1 | An | 95 | Excellent |
| 2 | Bình | 85 | Good |
| 3 | Chi | 75 | Pass |
| 4 | Dũng | 60 | Fail |
| 5 | Hà | `NULL` | No score |
| 6 | Lan | 40 | Fail |
| 7 | Minh | 90 | Excellent |

Note that **90 belongs to `Excellent`** because the operator used is `>= 90`. When writing threshold rules, always check **values sitting right on the boundary**.

### 8.2. When ELSE is omitted

```sql
SELECT
    application_id,
    applicant_name,
    CASE
        WHEN score >= 90 THEN 'Excellent'
        WHEN score >= 80 THEN 'Good'
        WHEN score >= 65 THEN 'Pass'
    END AS grade_without_else
FROM lesson152_applications
ORDER BY application_id;
```

Rows with scores 60, 40, and `NULL` all receive **`NULL`** in `grade_without_else`. Not because all three share the same business status, but because **no branch returned a value**.

If this column is later used for aggregation or filtering, `NULL` can skew results. Therefore, when a business rule expects exhaustive grouping, declare `ELSE` explicitly or add a dedicated branch for missing data.

## 9. Branch order also defines business priority

Many problems do not classify using just one column, but apply **priority rules**.

Suppose processing priority is defined as follows:

1. Applications with `status_code = 'REJECTED'`: `Do not process`.
2. Applications with `score >= 90`: `Very high priority`.
3. Approved applications: `Standard priority`.
4. All other applications: `Pending review`.

```sql
SELECT
    application_id,
    applicant_name,
    status_code,
    score,
    CASE
        WHEN status_code = 'REJECTED'
            THEN 'Do not process'
        WHEN score >= 90
            THEN 'Very high priority'
        WHEN status_code = 'APPROVED'
            THEN 'Standard priority'
        ELSE 'Pending review'
    END AS handling_priority
FROM lesson152_applications
ORDER BY application_id;
```

If an application has both `score >= 90` and `status_code = 'APPROVED'`, the high-score branch **comes first** and determines the value.

Another example: suppose an application has a score of 95 but status `REJECTED`. With the order above, it gets `Do not process`. If you moved `score >= 90` to the top, that application would be classified as `Very high priority`, violating the “rejected applications are not processed” rule.

**With overlapping conditions, `WHEN` order is policy priority order.** Place blocking rules or critical exceptions before general conditions.

## 10. CASE in SELECT, ORDER BY, and GROUP BY

### 10.1. SELECT: converting codes to display labels

```sql
SELECT
    application_id,
    applicant_name,
    status_code,
    CASE status_code
        WHEN 'APPROVED' THEN 'Approved'
        WHEN 'PENDING' THEN 'Pending'
        WHEN 'REJECTED' THEN 'Rejected'
        ELSE 'Other or no status'
    END AS status_label
FROM lesson152_applications
ORDER BY application_id;
```

Both `OTHER` and `NULL` fall into `ELSE` in this example. If business logic needs to separate them, use searched `CASE`:

```sql
CASE
    WHEN status_code IS NULL THEN 'No status'
    WHEN status_code = 'APPROVED' THEN 'Approved'
    WHEN status_code = 'PENDING' THEN 'Pending'
    WHEN status_code = 'REJECTED' THEN 'Rejected'
    ELSE 'Unrecognized status'
END
```

### 10.2. ORDER BY: sorting by priority

Suppose you want `APPROVED` first, then `PENDING`, then all remaining statuses:

```sql
SELECT
    application_id,
    applicant_name,
    status_code,
    score
FROM lesson152_applications
ORDER BY
    CASE
        WHEN status_code = 'APPROVED' THEN 1
        WHEN status_code = 'PENDING' THEN 2
        ELSE 3
    END,
    score DESC NULLS LAST,
    application_id;
```

The `CASE` expression here returns a **numeric sort key**, not a display label. The `ELSE 3` branch ensures other statuses or `NULL` still have a deterministic sort group.

`NULLS LAST` is PostgreSQL (and some other DBMSs') syntax and is not supported identically across every DBMS. For cross-DBMS SQL, adjust how `NULL` is handled in `ORDER BY`.

### 10.3. GROUP BY: grouping by CASE results

Example counting applications by score bucket:

```sql
WITH categorized AS (
    SELECT
        application_id,
        CASE
            WHEN score IS NULL THEN 'No score'
            WHEN score >= 80 THEN '80 or above'
            WHEN score >= 65 THEN '65 to under 80'
            ELSE 'Under 65'
        END AS score_group
    FROM lesson152_applications
)
SELECT
    score_group,
    COUNT(*) AS application_count
FROM categorized
GROUP BY score_group
ORDER BY score_group;
```

The `categorized` CTE is an intermediate query within **the same SQL statement** and does not create a persistent table. Separating it this way avoids repeating a long `CASE` expression in both `SELECT` and `GROUP BY`.

**Note:** If `ELSE` is omitted, unmatched rows receive `NULL`, and `GROUP BY` creates a `NULL` group instead of a clearly labeled bucket. That is valid syntax, but may be undesirable for reporting.

## 11. CASE in statistics and aggregate functions

### 11.1. Conditional counting with SUM(CASE ...)

A common pattern:

```sql
SELECT
    COUNT(*) AS all_applications,
    SUM(
        CASE
            WHEN status_code = 'APPROVED' THEN 1
            ELSE 0
        END
    ) AS approved_count,
    SUM(
        CASE
            WHEN status_code = 'PENDING' THEN 1
            ELSE 0
        END
    ) AS pending_count
FROM lesson152_applications;
```

With the sample data:

- `all_applications = 7`.
- `approved_count = 2`.
- `pending_count = 2`.

Here, `ELSE 0` serves a **very specific role**: each row that does not satisfy the condition contributes 0 to the sum.

If `ELSE` is omitted:

```sql
SELECT
    SUM(
        CASE
            WHEN status_code = 'APPROVED' THEN 1
        END
    ) AS approved_count
FROM lesson152_applications;
```

When at least one approved application exists, the sum is still 2 because `SUM` ignores `NULL` values. **However, if no rows match**, the result can be `NULL` instead of 0. Therefore, `ELSE 0` or `COALESCE(SUM(...), 0)` expresses the report's intent clearly.

### 11.2. COUNT(CASE ...) and the difference ELSE makes

`COUNT(expression)` counts **non-`NULL`** results.

```sql
SELECT
    COUNT(
        CASE
            WHEN status_code = 'APPROVED' THEN 1
        END
    ) AS approved_count,
    COUNT(
        CASE
            WHEN status_code = 'APPROVED' THEN 1
            ELSE 0
        END
    ) AS count_every_row
FROM lesson152_applications;
```

The results are **2** and **7**, respectively:

- The first expression returns `1` for the 2 approved rows and `NULL` for the rest, so `COUNT` only counts 2.
- The second expression returns `1` or `0` for every row; both 1 and 0 are **non-`NULL`**, so `COUNT` counts all 7.

This is a very common statistical mistake: **`ELSE 0` is right for `SUM(CASE...)`, but usually wrong if you want `COUNT(CASE...)` to count only the matching branch.**

PostgreSQL also allows:

```sql
SELECT
    COUNT(*) FILTER (
        WHERE status_code = 'APPROVED'
    ) AS approved_count
FROM lesson152_applications;
```

`FILTER` is another way to write conditional aggregation, though its syntax is not uniform across all DBMSs. `CASE` remains useful when complex value-selection logic is needed.

### 11.3. Conditional averages

```sql
SELECT
    AVG(
        CASE
            WHEN status_code = 'APPROVED' THEN score
        END
    ) AS approved_average_score
FROM lesson152_applications;
```

The `CASE` expression returns `score` for approved applications and `NULL` otherwise. `AVG` ignores `NULL`, so it computes the average score only over approved applications.

By contrast:

```sql
SELECT
    AVG(
        CASE
            WHEN status_code = 'APPROVED' THEN score
            ELSE 0
        END
    ) AS different_average
FROM lesson152_applications;
```

This treats **every unapproved row as a score of 0**, changing the denominator and the statistical meaning. Do not add `ELSE 0` mechanically to every aggregate.

## 12. CASE in WHERE: filtering by branching results

`CASE` can also construct conditions in `WHERE`. Suppose the selection rules are:

- If approved, include only when score ≥ 80.
- If pending, include only when verified.
- Exclude all other statuses.

In PostgreSQL:

```sql
SELECT
    application_id,
    applicant_name,
    status_code,
    score,
    is_verified
FROM lesson152_applications
WHERE CASE
    WHEN status_code = 'APPROVED'
        THEN score >= 80
    WHEN status_code = 'PENDING'
        THEN is_verified IS TRUE
    ELSE FALSE
END
ORDER BY application_id;
```

Here the `CASE` expression returns a Boolean value. When `status_code = 'APPROVED'` but `score IS NULL`, the branch evaluates to `UNKNOWN`; `WHERE` keeps only rows where the result is `TRUE`.

However, if the goal is simply filtering data, writing the condition directly is usually easier to read:

```sql
SELECT
    application_id,
    applicant_name
FROM lesson152_applications
WHERE (
        status_code = 'APPROVED'
        AND score >= 80
      )
   OR (
        status_code = 'PENDING'
        AND is_verified IS TRUE
      )
ORDER BY application_id;
```

On the sample data, both approaches select **An, Bình, and Chi**. When `CASE` merely rewrites simple `AND`/`OR` logic, consider avoiding `CASE`; direct predicates express the condition and assist query optimization more clearly.

## 13. CASE in UPDATE: modifying only qualifying rows

`CASE` can be used on the right-hand side of `SET` to pick a new value based on existing data. Example test status update based on score:

```sql
BEGIN;

UPDATE lesson152_applications
SET status_code = CASE
    WHEN score IS NULL THEN 'PENDING'
    WHEN score >= 80 THEN 'APPROVED'
    ELSE 'REJECTED'
END
WHERE application_id BETWEEN 1 AND 7;

SELECT
    application_id,
    applicant_name,
    score,
    status_code
FROM lesson152_applications
ORDER BY application_id;

ROLLBACK;
```

This snippet demonstrates the update inside a PostgreSQL transaction and then runs **`ROLLBACK`** so changes are not persisted during practice.

Note:

- `CASE` chooses **the value to write**.
- `WHERE` chooses **which rows are allowed to be updated**.
- If `WHERE` is omitted, `UPDATE` can affect **the entire table**.
- If `ELSE` is omitted and no condition matches, the `CASE` expression can return `NULL`. If the target column is `NOT NULL`, the statement may fail; if the column allows `NULL`, existing data may be overwritten with `NULL` unintentionally.

When you need to **keep the existing value** if no condition matches, use `ELSE` to return the column itself:

```sql
UPDATE lesson152_applications
SET status_code = CASE
    WHEN score >= 90 THEN 'PRIORITY'
    ELSE status_code
END
WHERE application_id = 1;
```

The final snippet actually updates a row if run standalone. Use it only in a practice database or wrap it in a transaction and roll back if you only want to observe the result. Never treat omitting `ELSE` as equivalent to “keep unchanged”.

## 14. Data types of THEN and ELSE results

`CASE` returns **a single value with a single SQL data type** according to the DBMS's type resolution rules. Therefore, the results in `THEN` and `ELSE` must be **compatible or convertible** to a common result type.

PostgreSQL example:

```sql
SELECT
    CASE
        WHEN TRUE THEN 10
        ELSE 20
    END AS numeric_result,
    CASE
        WHEN FALSE THEN 'Pass'
        ELSE 'Fail'
    END AS text_result;
```

In the first expression both branches are numbers; in the second both are text.

### 14.1. Mixing numbers and strings can cause errors

```sql
-- In PostgreSQL, not a valid expression
-- if the text branch cannot be converted to the chosen numeric type.
SELECT
    CASE
        WHEN TRUE THEN 100
        ELSE 'No number'
    END AS mixed_result;
```

Even when the `ELSE` branch is not selected at runtime, the DBMS still needs to determine the **result type** of the expression. In PostgreSQL, attempting to convert `'No number'` to a number causes an error.

If the goal is a **display string**, explicitly cast the number to text:

```sql
SELECT
    CASE
        WHEN TRUE THEN CAST(100 AS TEXT)
        ELSE 'No number'
    END AS display_result;
```

If the goal is a **numeric result**, keep the other branch numeric or a typed `NULL`:

```sql
SELECT
    CASE
        WHEN FALSE THEN 100::NUMERIC
        ELSE NULL::NUMERIC
    END AS numeric_or_null;
```

When further calculation is needed, it is better to keep the result column numeric rather than converting the entire column to text just to display a message. The application presentation layer can format `NULL` values itself.

### 14.2. ELSE NULL must still fit the type context

Example:

```sql
SELECT
    CASE
        WHEN score >= 65 THEN score
        ELSE NULL
    END AS qualifying_score
FROM lesson152_applications;
```

In PostgreSQL, because `THEN` returns `score INTEGER`, `ELSE NULL` is resolved with the appropriate type. If an expression contains only `NULL` branches or appears in a context requiring a specific type, you can use `CAST(NULL AS INTEGER)` or `NULL::INTEGER` to make the intent explicit.

## 15. Does CASE always evaluate only the selected branch?

In terms of **logical result**, searched `CASE` chooses the first `WHEN` branch whose condition is `TRUE` and returns its `THEN` expression. This is often described as “short-circuit” behavior.

However, **do not rely on `CASE` as a guarantee that the DBMS will never evaluate any part of an unselected branch**. The optimizer may:

- Pre-evaluate constant expressions during query planning.
- Evaluate aggregate expressions before the enclosing `CASE` expression.
- Apply expression transformations permitted under SQL semantics and DBMS-specific rules.

Example of row-level division-by-zero avoidance in PostgreSQL:

```sql
SELECT
    x,
    CASE
        WHEN x = 0 THEN NULL
        ELSE 100.0 / x
    END AS ratio
FROM (
    VALUES (0), (2), (5)
) AS sample(x);
```

When `x = 0`, `ratio` is `NULL`; the other values yield 50 and 20.

In many data-processing scenarios, this can be written more concisely with `NULLIF`:

```sql
SELECT
    x,
    100.0 / NULLIF(x, 0) AS ratio
FROM (
    VALUES (0), (2), (5)
) AS sample(x);
```

`NULLIF(x, 0)` turns a zero denominator into `NULL`, avoiding standard division by zero.

**Practical note:** `CASE` is not a reliable mechanism for controlling function **side effects** or exact execution order of all expressions across all DBMSs. If processing can raise errors or requires sequential steps, use explicit data conditions, controlled type casts, and appropriate DBMS mechanisms. Do not rely on a branch “not being selected” to hide mistyped expressions or invalid constant expressions.

## 16. Nested CASE and readable formatting

You can place a `CASE` expression inside the `THEN` or `ELSE` of another `CASE`:

```sql
SELECT
    application_id,
    applicant_name,
    CASE
        WHEN status_code = 'APPROVED' THEN
            CASE
                WHEN score >= 90 THEN 'Approved - high priority'
                ELSE 'Approved - standard'
            END
        WHEN status_code = 'PENDING' THEN 'Pending'
        ELSE 'Other'
    END AS handling_group
FROM lesson152_applications
ORDER BY application_id;
```

Nesting is valid, but becomes hard to read with multiple levels. If the rules can be expressed using **ordered searched CASE branches**, flattening them is usually cleaner:

```sql
CASE
    WHEN status_code = 'APPROVED' AND score >= 90
        THEN 'Approved - high priority'
    WHEN status_code = 'APPROVED'
        THEN 'Approved - standard'
    WHEN status_code = 'PENDING'
        THEN 'Pending'
    ELSE 'Other'
END
```

Here, the `APPROVED` + high-score branch must appear **before** the general `APPROVED` branch. If reversed, high-score applications would always enter the standard branch.

Prefer to:

1. Place exception or specific conditions first.
2. Place general conditions afterward.
3. End with a clearly meaningful `ELSE`.
4. Choose column aliases that reflect the output meaning, such as `handling_group` or `grade`.
5. Write comments explaining the **business rule** rather than restating the syntax.

If branching logic is long, changes frequently, or needs reuse across multiple services, consider a rules/lookup table, CTE, or appropriate application business layer rather than repeating a huge `CASE` expression in many places.

## 17. Comparing CASE, COALESCE, and NULLIF

All three constructs can involve `NULL`, but they serve different purposes:

| Expression | Purpose | Example |
|---|---|---|
| `CASE WHEN ... THEN ... ELSE ... END` | Chooses a value based on **arbitrary conditions** and priority order | Classifying by score and status |
| `COALESCE(a, b, c)` | Returns **the first non-NULL value** | Preferring work email, personal email, then default label |
| `NULLIF(a, b)` | Returns `NULL` if both expressions are equal; otherwise returns `a` | Converting a zero denominator to `NULL` before division |

Example displaying a nickname if available, otherwise falling back to full name:

```sql
SELECT COALESCE(nickname, full_name) AS display_name
FROM members;
```

This is a case where `COALESCE` is more concise than `CASE` (assuming a `members` table exists).

If you need to choose the nickname **only when approved**, `CASE` is more flexible:

```sql
SELECT
    CASE
        WHEN nickname_is_approved IS TRUE
             AND nickname IS NOT NULL
            THEN nickname
        ELSE full_name
    END AS display_name
FROM members;
```

`COALESCE` only checks for `NULL`; `CASE` can express any other business condition. Also, `CASE` does not automatically treat an empty string as `NULL`; to treat empty strings as missing data, combine with `NULLIF(TRIM(nickname), '')` as supported by your DBMS.

## 18. Differences across DBMSs

**The `CASE` expression** is a standard SQL construct supported by PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite. The core rules “first matching branch wins” and “no `ELSE` returns `NULL`” apply broadly.

However, there are differences to watch out for:

| DBMS | `CASE` in expressions | Points to check further |
|---|---|---|
| PostgreSQL | Supports searched/simple `CASE` | `NULL` logic, type inference, planner may pre-evaluate some expressions |
| MySQL | Supports searched/simple `CASE` | Result types and coercion rules; distinguish from branching statements/functions in stored programs |
| SQL Server | Supports `CASE` expression | Data type precedence rules, nesting limits; `IIF` is a different syntax |
| Oracle Database | Supports searched/simple `CASE` | Type conversion, empty-string handling, and proprietary functions like `DECODE` |
| SQLite | Supports searched/simple `CASE` | Dynamic type system, coercion rules; `iif()` in supported versions |

### 18.1. SQL Server: IIF does not replace every CASE use case

SQL Server provides `IIF(condition, true_value, false_value)`:

```sql
SELECT IIF(85 >= 80, 'Pass', 'Fail') AS result;
```

For two branches, this syntax can be shorter. But when there are **multiple prioritized conditions**, `CASE` is clearer and far more portable across DBMSs. `IIF` is not standard SQL supported uniformly everywhere.

### 18.2. MySQL: IF and CASE have different roles

MySQL provides `IF(condition, value_if_true, value_if_false)`:

```sql
SELECT IF(85 >= 80, 'Pass', 'Fail') AS result;
```

Inside stored programs, MySQL also has procedural control statements `IF ... THEN ... END IF` and `CASE ... END CASE`. **Procedural control statements** do not always share the same syntax or result rules as the **`CASE ... END` expression** studied here. In particular, the `CASE` statement in stored programs behaves differently when no branch matches and `ELSE` is omitted; do not apply the “expression returns `NULL`” rule to every procedural construct of the same name.

### 18.3. Oracle Database: empty strings and NULL

Oracle Database generally treats empty character strings `''` as `NULL` in many common string contexts. As a result, a `CASE` expression involving empty strings and `NULL` can behave differently from PostgreSQL.

When distinguishing missing values from empty strings, understand the storage and comparison rules of **the DBMS you are using**, rather than reading the `CASE` code alone.

### 18.4. SQLite: flexible result data types

SQLite uses a more dynamic type system. A `CASE` expression can return values with different storage classes depending on which branch is chosen. When porting a query to PostgreSQL or SQL Server, branches mixing numbers and strings may fail due to stricter type resolution rules.

Therefore, for cross-DBMS SQL, keep `THEN` and `ELSE` branches semantically aligned in data type and use `CAST` when needed.

## 19. Common mistakes

### Mistake 1: Placing a general condition before a specific one

```sql
-- Wrong for score grading.
CASE
    WHEN score >= 60 THEN 'Pass'
    WHEN score >= 90 THEN 'Excellent'
    ELSE 'Fail'
END
```

A score of 95 enters the first branch and gets `Pass`. Fix by putting `score >= 90` first.

### Mistake 2: Omitting ELSE while expecting a default label

```sql
CASE
    WHEN status_code = 'APPROVED' THEN 'Approved'
END
```

Any other status or `NULL` returns `NULL`, not `'Not approved'`. If the business rule expects a default label, add `ELSE`.

### Mistake 3: Using = NULL instead of IS NULL

```sql
-- Fails to detect NULL score.
WHEN score = NULL THEN 'Missing score'
```

Correct:

```sql
WHEN score IS NULL THEN 'Missing score'
```

### Mistake 4: Using simple CASE to compare NULL

```sql
CASE score
    WHEN NULL THEN 'Missing score'
    ELSE 'Has score'
END
```

Does not match `NULL` under normal equality comparison. Use searched `CASE WHEN score IS NULL THEN ...`.

### Mistake 5: Using COUNT(CASE ... ELSE 0 END) to count matching rows

```sql
COUNT(CASE WHEN status_code = 'APPROVED' THEN 1 ELSE 0 END)
```

Because 0 is still non-`NULL`, `COUNT` counts unmatched rows too. Use `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` or `COUNT(CASE WHEN ... THEN 1 END)` as required.

### Mistake 6: Mixing numeric THEN and text ELSE

```sql
CASE WHEN score >= 65 THEN score ELSE 'None yet' END
```

May fail on DBMSs requiring compatible result types, or cause unwanted type conversion. Keep the entire expression numeric, or explicitly `CAST` to text if it is strictly for display.

### Mistake 7: Thinking CASE modifies rows when used in SELECT

```sql
SELECT CASE WHEN score >= 65 THEN 'Pass' ELSE 'Fail' END
FROM lesson152_applications;
```

A `CASE` expression in `SELECT` only generates **values in the query result**. It does not update any table column. To change stored data, you must run `UPDATE` with the proper scope and permissions.

### Mistake 8: Using CASE to mask invalid expressions

`CASE` does not guarantee that type errors, constant expressions, or aggregate operations in unselected branches will go unnoticed during planning or execution. Choose proper types, guard denominators, and write safe data logic instead of relying on `WHEN` conditions as a general exception-handling mechanism.

### Mistake 9: Failing to define ELSE explicitly for unexpected statuses

If the application introduces a new status code like `SUSPENDED`, a `CASE` that only handles `APPROVED` and `PENDING` may lump it into `ELSE` alongside `NULL`. When you need to distinguish “unknown/missing status” from “unsupported status”, write separate branches and track unmapped codes.

## 20. Self-check exercises

Exercises use PostgreSQL and the `lesson152_applications` table from section 7 when `FROM` is present. Predict the output before reading the solution.

### Exercise 1. Which branch is selected?

```sql
SELECT
    CASE
        WHEN 92 >= 60 THEN 'Pass'
        WHEN 92 >= 90 THEN 'Excellent'
        ELSE 'Fail'
    END AS classification;
```

**Answer:** `Pass`, because `>= 60` is the first `TRUE` branch. If `Excellent` is desired, place `>= 90` first.

### Exercise 2. Without ELSE

```sql
SELECT
    CASE
        WHEN 40 >= 90 THEN 'Excellent'
        WHEN 40 >= 65 THEN 'Pass'
    END AS classification;
```

**Answer:** `NULL`. No branch matches and no `ELSE` is declared.

### Exercise 3. Distinguishing NULL from low scores

```sql
SELECT
    score,
    CASE
        WHEN score >= 65 THEN 'Pass'
        WHEN score < 65 THEN 'Fail'
        ELSE 'No score'
    END AS result
FROM (VALUES (70), (40), (NULL::INTEGER)) AS scores(score);
```

**Answer:** 70 → `Pass`; 40 → `Fail`; `NULL` → `No score`. Neither comparison against `NULL` evaluates to `TRUE`.

### Exercise 4. Simple CASE with NULL input

```sql
SELECT
    CASE CAST(NULL AS TEXT)
        WHEN NULL THEN 'Missing'
        ELSE 'Not matched'
    END AS result;
```

**Answer:** `Not matched`. To handle `NULL` values, use `WHEN expression IS NULL` in searched `CASE`.

### Exercise 5. Fixing a grading expression

Requirements:

- `score IS NULL` → `Not graded`.
- `score >= 90` → `A`.
- `score >= 75` → `B`.
- `score >= 60` → `C`.
- Remainder → `D`.

**One solution:**

```sql
SELECT
    application_id,
    score,
    CASE
        WHEN score IS NULL THEN 'Not graded'
        WHEN score >= 90 THEN 'A'
        WHEN score >= 75 THEN 'B'
        WHEN score >= 60 THEN 'C'
        ELSE 'D'
    END AS grade
FROM lesson152_applications
ORDER BY application_id;
```

Overlapping branches are ordered by descending threshold; `ELSE` applies to scores below 60.

### Exercise 6. How do SUM and COUNT differ?

```sql
SELECT
    SUM(
        CASE WHEN status_code = 'APPROVED' THEN 1 ELSE 0 END
    ) AS a,
    COUNT(
        CASE WHEN status_code = 'APPROVED' THEN 1 END
    ) AS b,
    COUNT(
        CASE WHEN status_code = 'APPROVED' THEN 1 ELSE 0 END
    ) AS c
FROM lesson152_applications;
```

**Answer:** `a = 2`, `b = 2`, `c = 7`. `SUM` adds 1/0; `COUNT` only skips `NULL`, not 0.

### Exercise 7. Prioritizing processing order

Requirement: if `status_code = 'REJECTED'`, return `'Stop'` **regardless of score**; otherwise, score ≥ 90 returns `'High priority'`; otherwise, return `'Standard'`.

**One solution:**

```sql
SELECT
    application_id,
    CASE
        WHEN status_code = 'REJECTED' THEN 'Stop'
        WHEN score >= 90 THEN 'High priority'
        ELSE 'Standard'
    END AS priority
FROM lesson152_applications;
```

The `REJECTED` branch must stand **before** the high-score branch so the exclusion rule takes precedence.

### Exercise 8. Preserving data in UPDATE when unmatched

What risk does the statement below carry?

```sql
UPDATE lesson152_applications
SET status_code = CASE
    WHEN score >= 90 THEN 'PRIORITY'
END;
```

**Answer:** Rows with `score < 90` or `score IS NULL` will have the `CASE` expression return `NULL`, and `UPDATE` can write `NULL` into `status_code` (if nullable). The statement also lacks a `WHERE` clause, affecting every row.

It can be fixed as:

```sql
UPDATE lesson152_applications
SET status_code = CASE
    WHEN score >= 90 THEN 'PRIORITY'
    ELSE status_code
END
WHERE application_id = 1;
```

Or more simply when you only need to update qualifying rows:

```sql
UPDATE lesson152_applications
SET status_code = 'PRIORITY'
WHERE score >= 90;
```

The two fixes illustrate **different** update scopes; choose according to business requirements and test only on practice data.

### Exercise 9. CASE result data type

Why should the following expression not be used if you want numeric data for further calculations?

```sql
CASE
    WHEN score IS NOT NULL THEN CAST(score AS TEXT)
    ELSE 'No score'
END
```

**Answer:** The result is **text** for display, no longer a numeric column suitable for arithmetic. If you still need `AVG`, `SUM`, or numeric comparisons, keep `score` numeric, return an additional status label, or format in the application.

### Exercise 10. Nested CASE or a flat CASE?

Given the rules:

1. Status `APPROVED`, score ≥ 90 → `Priority A`.
2. Status `APPROVED`, other scores → `Priority B`.
3. Status `PENDING` → `Pending`.
4. Otherwise → `Other`.

**Flat solution:**

```sql
SELECT
    application_id,
    CASE
        WHEN status_code = 'APPROVED' AND score >= 90
            THEN 'Priority A'
        WHEN status_code = 'APPROVED'
            THEN 'Priority B'
        WHEN status_code = 'PENDING'
            THEN 'Pending'
        ELSE 'Other'
    END AS priority
FROM lesson152_applications
ORDER BY application_id;
```

The `APPROVED` + high-score branch precedes the general `APPROVED` branch. If swapped, no `APPROVED` row would ever receive `Priority A`.

## 21. Summary table

| Situation | Rule to remember |
|---|---|
| Multiple `WHEN` conditions are true | **Only the value of the first true branch** is returned |
| No `WHEN` is true and `ELSE` is present | Takes the value after `ELSE` |
| No `WHEN` is true and no `ELSE` is present | The result is **`NULL`** |
| `WHEN` condition evaluates to `UNKNOWN` | That branch is not selected |
| Need to detect `NULL` | Use `IS NULL` in searched `CASE` |
| Simple `CASE expr WHEN value` | Compares one expression to each value; `WHEN NULL` does not match `NULL` under normal equality |
| Grading by thresholds | Order thresholds **high to low** or use non-overlapping intervals |
| Important exception rules | Place exception branches **before** general branches |
| Counting matching branches | `SUM(CASE WHEN ... THEN 1 ELSE 0 END)` or `COUNT(CASE WHEN ... THEN 1 END)` |
| `COUNT(CASE ... ELSE 0 END)` | Counts unmatched rows too because 0 is not `NULL` |
| Multiple `THEN`/`ELSE` result types | Choose a compatible common type; use `CAST` when needed |
| `CASE` in `UPDATE` | Mind both `ELSE` and the `WHERE` scope |

**Conclusion:** `CASE` selects by **priority order**, not by picking the “best matching branch” in a human reader's mind. To write it correctly, determine **which branch must win when conditions overlap**, **which values can be `NULL`**, and **what output is expected when no branch matches**. In particular, if you omit `ELSE`, do so **intentionally**, because the default result is `NULL` — a value that can affect aggregations, sorting, display, and data updates.

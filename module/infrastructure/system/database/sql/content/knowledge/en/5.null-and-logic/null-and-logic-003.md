# Comparing with NULL Using IS NULL and IS NOT NULL

In SQL, `NULL` represents **no known or stored value at that position**. To find records with a `NULL` value, use `IS NULL`; to find records with a non-`NULL` value, use `IS NOT NULL`.

This is an important difference from comparing ordinary values. `column = NULL` is not equivalent to `column IS NULL`, and `column <> NULL` is not equivalent to `column IS NOT NULL`. Both `=` and `<>` comparisons against `NULL` produce *UNKNOWN* in SQL's three-valued logic, causing the `WHERE` filter to exclude rows that learners expected to be selected.

This lesson belongs to the topic **Database SQL → NULL and Logic**, focusing on the syntax, meaning, query results, and common mistakes of the two operators `IS NULL` and `IS NOT NULL`.

## 1. Understanding the True Meaning of NULL

Consider a tasks table with columns `assignee` and `finished_at` (completion date):

- `assignee = 'An'`: recorded that the assignee is An.
- `assignee = NULL`: no assignee value is stored in this column yet. This could be because it is unassigned, unknown, or not yet entered; the exact meaning depends on business rules.
- `assignee = ''`: an **empty string** is stored, which differs from `NULL` in PostgreSQL and most SQL DBMSs.
- `finished_at = NULL`: no completion date is stored yet. This does not necessarily prove the task is *unfinished*, unless the system explicitly defines that rule.

The following cases should not be conflated either:

| Value | Data Meaning | Is It NULL? |
| --- | --- | --- |
| `NULL` | Missing/unknown value | Yes |
| `0` | Number zero | No |
| `''` | Empty string | No, in PostgreSQL |
| `' '` | String containing a single space | No |
| `FALSE` | Boolean false value | No |
| `'NULL'` | String consisting of four characters N-U-L-L | No |

For example, a price statistics query must distinguish "price equals 0" from "no price yet". Similarly, in a student table, "no grade yet" does not mean the grade is 0.

**DBMS note:** practical examples in this lesson use **PostgreSQL**. Notably, Oracle Database traditionally treats zero-length character strings as `NULL` in many string contexts. Do not assume PostgreSQL's empty-string behavior applies to every database.

## 2. Creating Practice Data

Open a PostgreSQL test database and run the following SQL snippet **once**. The table name `null_lab_tasks` was chosen specifically for this lesson; if a table with the same name already exists, do not blindly re-run the table creation and insert statements.

~~~sql
CREATE TABLE null_lab_tasks (
    task_id INTEGER PRIMARY KEY,
    task_name VARCHAR(80) NOT NULL,
    assignee VARCHAR(40),
    finished_at DATE,
    priority INTEGER NOT NULL
);

INSERT INTO null_lab_tasks
    (task_id, task_name, assignee, finished_at, priority)
VALUES
    (1, 'Write docs',        'An',   NULL,              2),
    (2, 'Test API',          NULL,   DATE '2026-11-10', 1),
    (3, 'Design database',   'Binh', NULL,              3),
    (4, 'Update dashboard',  NULL,   NULL,              2),
    (5, 'Clean up data',     '',     DATE '2026-11-12', 1);
~~~

The two columns `assignee` and `finished_at` **are allowed to contain `NULL`** because their declarations omit `NOT NULL`. The `task_name` and `priority` columns require values. Unquoted `NULL` in `INSERT` is a SQL keyword; `'NULL'` in quotes would be a string.

To view the data:

~~~sql
SELECT task_id, task_name, assignee, finished_at, priority
FROM null_lab_tasks
ORDER BY task_id;
~~~

| task_id | task_name | assignee | finished_at | priority |
| ---: | --- | --- | --- | ---: |
| 1 | Write docs | An | `NULL` | 2 |
| 2 | Test API | `NULL` | 2026-11-10 | 1 |
| 3 | Design database | Binh | `NULL` | 3 |
| 4 | Update dashboard | `NULL` | `NULL` | 2 |
| 5 | Clean up data | `''` (empty) | 2026-11-12 | 1 |

Depending on your database management tool, a cell containing `NULL` may display as the text `NULL`, a shaded background, or a blank cell. **Do not rely solely on a blank-looking UI cell to conclude it is `NULL`**: the cell might hold an empty string. Verify using a SQL expression.

## 3. Syntax and Meaning of IS NULL

General syntax:

~~~sql
<expression> IS NULL
~~~

`IS NULL` is a **null predicate** (*null check*). It returns `TRUE` when the expression evaluates to `NULL`; it returns `FALSE` when the expression has a non-`NULL` value.

For example, find tasks with no stored assignee:

~~~sql
SELECT task_id, task_name, assignee
FROM null_lab_tasks
WHERE assignee IS NULL
ORDER BY task_id;
~~~

Result:

| task_id | task_name | assignee |
| ---: | --- | --- |
| 2 | Test API | `NULL` |
| 4 | Update dashboard | `NULL` |

Only the two rows `task_id = 2` and `task_id = 4` satisfy the condition. Row 5 has `assignee = ''`, so it is **not** selected.

Another example: find tasks without a recorded completion date:

~~~sql
SELECT task_id, task_name
FROM null_lab_tasks
WHERE finished_at IS NULL
ORDER BY task_id;
~~~

The result includes `task_id` values **1, 3, 4**. Note: this means "no completion date stored yet"; if the application wants to call them "incomplete", a data rule must guarantee that relationship.

`IS NULL` can also be used in a `SELECT` expression, for example:

~~~sql
SELECT
    task_id,
    assignee,
    assignee IS NULL AS thieu_nguoi_phu_trach
FROM null_lab_tasks
ORDER BY task_id;
~~~

In PostgreSQL, the `thieu_nguoi_phu_trach` column returns Boolean `TRUE` on rows 2 and 4, and `FALSE` on rows 1, 3, and 5. Depending on the client tool, Boolean results may be displayed as `t/f` or another representation.

### IS NULL Can Test an Expression

The left-hand side does not have to be just a column name. For example:

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE NULLIF(assignee, '') IS NULL
ORDER BY task_id;
~~~

In PostgreSQL, `NULLIF(assignee, '')` returns `NULL` if `assignee` equals the empty string `''`, while preserving any existing `NULL`. Therefore this query selects **2, 4, 5**: two rows missing an assignee and one row with an empty string.

That is an **intentionally broadened** check rule; do not implicitly treat every empty string as `NULL`. If the data contains whitespace like `'   '`, `NULLIF(assignee, '')` still does not treat it as an empty string.

## 4. Syntax and Meaning of IS NOT NULL

General syntax:

~~~sql
<expression> IS NOT NULL
~~~

`IS NOT NULL` returns `TRUE` when the expression **has a non-`NULL` value**, and `FALSE` when the expression is `NULL`. You can think of it as the negation of `IS NULL` on the same expression:

~~~sql
NOT (assignee IS NULL)
~~~

For example, find tasks that have a value in the assignee column:

~~~sql
SELECT task_id, task_name, assignee
FROM null_lab_tasks
WHERE assignee IS NOT NULL
ORDER BY task_id;
~~~

Result:

| task_id | task_name | assignee |
| ---: | --- | --- |
| 1 | Write docs | An |
| 3 | Design database | Binh |
| 5 | Clean up data | `''` (empty) |

**Row 5 is still present**, because `IS NOT NULL` only checks whether a non-`NULL` value exists; it does not check whether the name has meaningful content.

Find tasks with a stored completion date:

~~~sql
SELECT task_id, task_name, finished_at
FROM null_lab_tasks
WHERE finished_at IS NOT NULL
ORDER BY task_id;
~~~

The result includes tasks **2 and 5**. The two operators `IS NULL` and `IS NOT NULL` partition the data into two disjoint sets covering all rows for **a single expression** in this example.

If you need "has a non-empty name" in PostgreSQL, the condition must be stricter:

~~~sql
SELECT task_id, assignee
FROM null_lab_tasks
WHERE assignee IS NOT NULL
  AND assignee <> ''
ORDER BY task_id;
~~~

Only **1 (An)** and **3 (Binh)** remain. If whitespace should also be treated as an invalid name, define a normalization rule, such as `TRIM(assignee) <> ''` combined with `IS NOT NULL`.

## 5. Why Not Use = NULL or <> NULL?

With ordinary values, `=` asks "are they equal?", while `<>` asks "are they different?". However, `NULL` is not an ordinary value that can be compared directly that way.

In SQL, expressions such as:

~~~sql
SELECT
    5 = NULL      AS so_sanh_bang,
    5 <> NULL     AS so_sanh_khac,
    NULL = NULL   AS hai_null_bang_nhau;
~~~

all produce **UNKNOWN**; PostgreSQL typically displays this unknown Boolean result as `NULL`. This does **not** mean the three expressions return `FALSE`.

Compare with standard checks:

~~~sql
SELECT
    NULL IS NULL         AS mot,   -- TRUE
    NULL IS NOT NULL     AS hai,   -- FALSE
    'An' IS NULL         AS ba,    -- FALSE
    'An' IS NOT NULL     AS bon;   -- TRUE
~~~

### Common Mistake When Filtering in WHERE

~~~sql
-- WRONG: fails to find rows where assignee is NULL.
SELECT task_id
FROM null_lab_tasks
WHERE assignee = NULL;
~~~

On the sample data, this query returns **0 rows**, even though the table has two `NULL` assignees. The reason is that `assignee = NULL` yields `UNKNOWN` for every row; the `WHERE` clause only keeps rows that evaluate to `TRUE`.

Fix:

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE assignee IS NULL
ORDER BY task_id;
~~~

The result is **2, 4**.

Similarly, the following query **fails** to find rows with non-`NULL` values:

~~~sql
-- WRONG: UNKNOWN is not kept by WHERE.
SELECT task_id
FROM null_lab_tasks
WHERE assignee <> NULL;
~~~

Fix:

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE assignee IS NOT NULL
ORDER BY task_id;
~~~

The result is **1, 3, 5**.

### Three-State Truth Table

In SQL conditions, the result can be:

- **TRUE** — the condition holds.
- **FALSE** — the condition does not hold.
- **UNKNOWN** — neither TRUE nor FALSE can be concluded from the current value.

For an example checking a column `x`:

| Value of x | `x = 'An'` | `x <> 'An'` | `x = NULL` | `x IS NULL` | `x IS NOT NULL` |
| --- | --- | --- | --- | --- | --- |
| `'An'` | TRUE | FALSE | UNKNOWN | FALSE | TRUE |
| `'Binh'` | FALSE | TRUE | UNKNOWN | FALSE | TRUE |
| `NULL` | UNKNOWN | UNKNOWN | UNKNOWN | TRUE | FALSE |
| `''` | FALSE | TRUE | UNKNOWN | FALSE | TRUE |

**Key rule:** `IS NULL` and `IS NOT NULL` produce clear TRUE/FALSE results, whereas `= NULL` and `<> NULL` produce UNKNOWN. Thus, syntax using the `IS` keyword cannot be replaced by equality or inequality operators.

## 6. How Does UNKNOWN Interact with WHERE, NOT, AND, and OR?

`WHERE` only keeps rows whose final condition evaluates to **TRUE**. Rows yielding `FALSE` or `UNKNOWN` are excluded.

~~~sql
SELECT task_id, assignee
FROM null_lab_tasks
WHERE assignee = 'An'
ORDER BY task_id;
~~~

Only row **1** is selected. Rows 2 and 4 have `assignee = NULL`, yielding UNKNOWN, so they are not kept.

The following negated condition also does **not** automatically bring NULL back:

~~~sql
-- Only returns values other than 'An' and not NULL.
SELECT task_id, assignee
FROM null_lab_tasks
WHERE NOT (assignee = 'An')
ORDER BY task_id;
~~~

Result: **3, 5**. Because `NOT UNKNOWN` is still `UNKNOWN`, not TRUE. If the requirement is "all tasks not assigned to An, **including unassigned ones**", write it explicitly:

~~~sql
SELECT task_id, assignee
FROM null_lab_tasks
WHERE assignee <> 'An'
   OR assignee IS NULL
ORDER BY task_id;
~~~

Result: **2, 3, 4, 5**.

Some three-valued logic rules:

| Expression | Result |
| --- | --- |
| `NOT UNKNOWN` | UNKNOWN |
| `TRUE AND UNKNOWN` | UNKNOWN |
| `FALSE AND UNKNOWN` | FALSE |
| `TRUE OR UNKNOWN` | TRUE |
| `FALSE OR UNKNOWN` | UNKNOWN |

Therefore, when combining multiple conditions, specify the exact target dataset rather than relying on the intuition that "not An" includes rows whose assignee is unknown.

### Combining Two Nullable Columns

Find tasks **missing both an assignee and a completion date**:

~~~sql
SELECT task_id, task_name
FROM null_lab_tasks
WHERE assignee IS NULL
  AND finished_at IS NULL
ORDER BY task_id;
~~~

Only row **4**.

Find tasks **missing at least one of the two pieces of information**:

~~~sql
SELECT task_id, task_name
FROM null_lab_tasks
WHERE assignee IS NULL
   OR finished_at IS NULL
ORDER BY task_id;
~~~

Result: **1, 2, 3, 4**; row 5 does not match because its assignee is an empty string (non-NULL) and it has a completion date.

When combining `AND` with `OR`, add parentheses to express the requirement precisely, such as "priority 2 tasks missing either an assignee **or** a completion date":

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE priority = 2
  AND (assignee IS NULL OR finished_at IS NULL)
ORDER BY task_id;
~~~

Result: **1, 4**. Removing the parentheses can let `AND` precedence over `OR` pull in rows outside priority 2.

## 7. IS NULL and IS NOT NULL in Practical Tasks

### 7.1. Counting Present and Missing Values

`COUNT(*)` counts all rows; `COUNT(column)` counts only **non-NULL** values in that column:

~~~sql
SELECT
    COUNT(*) AS tong_cong_viec,
    COUNT(assignee) AS co_gia_tri_assignee
FROM null_lab_tasks;
~~~

Result:

| tong_cong_viec | co_gia_tri_assignee |
| ---: | ---: |
| 5 | 3 |

`COUNT(assignee)` also counts row 5's empty string because it is not `NULL`. You can count the two groups with filters:

~~~sql
SELECT
    COUNT(*) AS thieu_nguoi_phu_trach
FROM null_lab_tasks
WHERE assignee IS NULL;
~~~

Result: **2**.

~~~sql
SELECT
    COUNT(*) AS da_co_gia_tri
FROM null_lab_tasks
WHERE assignee IS NOT NULL;
~~~

Result: **3**. The two numbers add up to the total row count **5**.

In PostgreSQL, both groups can be counted in a single query using `FILTER`:

~~~sql
SELECT
    COUNT(*) FILTER (WHERE assignee IS NULL) AS so_null,
    COUNT(*) FILTER (WHERE assignee IS NOT NULL) AS so_khac_null
FROM null_lab_tasks;
~~~

The result is `so_null = 2` and `so_khac_null = 3`. `FILTER` is not supported identically across all DBMSs; the two `WHERE` queries above are more portable.

### 7.2. Labeling Display Status with CASE

When displaying data status, you can use `CASE` to combine both checks:

~~~sql
SELECT
    task_id,
    assignee,
    CASE
        WHEN assignee IS NULL THEN 'No value yet'
        WHEN assignee = '' THEN 'Empty string'
        ELSE 'Has name'
    END AS tinh_trang_assignee
FROM null_lab_tasks
ORDER BY task_id;
~~~

Corresponding result:

| task_id | tinh_trang_assignee |
| ---: | --- |
| 1 | Has name |
| 2 | No value yet |
| 3 | Has name |
| 4 | No value yet |
| 5 | Empty string |

The order of `WHEN` branches is useful here: you check `NULL` first, then distinguish empty strings from populated strings.

### 7.3. Using COALESCE to Display a Fallback Value

`COALESCE` returns the first non-`NULL` argument. This lets you display a default label while keeping `NULL` stored in the table:

~~~sql
SELECT
    task_id,
    COALESCE(assignee, '[Unassigned]') AS hien_thi_assignee
FROM null_lab_tasks
ORDER BY task_id;
~~~

Rows 2 and 4 show `[Unassigned]`, while row 5 still displays an empty string. `COALESCE` does not alter stored data and is **not equivalent** to an `IS NULL` check when the goal is filtering rows.

### 7.4. Checking NULL Before UPDATE

If the requirement is to assign a person only to tasks that currently have no value in that column, verify the target row with `SELECT` first:

~~~sql
SELECT task_id, assignee
FROM null_lab_tasks
WHERE task_id = 4
  AND assignee IS NULL;
~~~

The result has one row, `task_id = 4`. In a PostgreSQL test database, you can test the update inside a transaction and then roll back:

~~~sql
BEGIN;

UPDATE null_lab_tasks
SET assignee = 'Chi'
WHERE task_id = 4
  AND assignee IS NULL;

SELECT task_id, assignee
FROM null_lab_tasks
WHERE task_id = 4;

ROLLBACK;
~~~

Between `UPDATE` and `ROLLBACK`, row 4 has assignee Chi **within the current transaction**. After `ROLLBACK`, the uncommitted change is undone and the sample data returns to its initial state.

The `assignee IS NULL` condition narrows the operation as intended, though it does not by itself enforce all business rules or handle every concurrency issue. For `DELETE`, checking with `SELECT` and verifying the affected scope is even more critical.

### 7.5. Checking NULL on JOIN Results

Suppose you want to list tasks with no completion date yet:

~~~sql
SELECT task_id, task_name
FROM null_lab_tasks
WHERE finished_at IS NULL
ORDER BY task_id;
~~~

Here `IS NULL` inspects an **actual nullable column**. In a `LEFT JOIN` query, `IS NULL` is also commonly used to find rows that **failed to match** the right table:

~~~sql
-- General structural example; no need to create new tables to learn the syntax.
SELECT p.parent_id
FROM parent_table AS p
LEFT JOIN child_table AS c
    ON c.parent_id = p.parent_id
WHERE c.child_id IS NULL;
~~~

This pattern means "get parent records with no matching child records", **provided** `c.child_id` is a key column that cannot be `NULL` when an actual child row exists, and the join condition is right. If you check a nullable non-key column on the child table, an existing child row whose column happens to be `NULL` could be mistaken for "no child row".

## 8. Common Mistakes and How to Fix Them

| Common Mistake | Problem | Proper Approach |
| --- | --- | --- |
| `WHERE assignee = NULL` | Comparison with NULL yields UNKNOWN, fails to select target rows | `WHERE assignee IS NULL` |
| `WHERE assignee <> NULL` | Fails to select non-NULL rows | `WHERE assignee IS NOT NULL` |
| `WHERE NOT (assignee = 'An')` intending to include unassigned tasks | NULL yields UNKNOWN, negation remains UNKNOWN | `WHERE assignee <> 'An' OR assignee IS NULL` |
| Assuming `IS NOT NULL` means "non-empty" | Empty string `''` is still not NULL in PostgreSQL | Add `assignee <> ''`, and optionally a whitespace check |
| Counting `COUNT(assignee)` and assuming it is the number of distinct people | Counts non-NULL cells, including empty strings and duplicates | Clarify goal: `COUNT(DISTINCT assignee)` for distinct non-NULL values; account for empty strings |
| Using `COALESCE` as if it filled missing data in the table | `COALESCE` only returns an expression's value | Use for presentation, or conditional `UPDATE` if actually modifying data |
| Concluding "unfinished" from `finished_at IS NULL` without a rule | NULL only states no date is stored | Verify data conventions, or use a dedicated business status column |

A related NULL-logic pitfall is `NOT IN` when a list or subquery can contain `NULL`. For example in PostgreSQL:

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE task_id NOT IN (1, NULL);
~~~

This query does **not** return IDs other than 1 as ordinary intuition suggests: for IDs other than 1, the comparison involves `NULL` and yields UNKNOWN; ID 1 yields FALSE. If you genuinely only want to exclude ID 1, use `task_id <> 1`. With subqueries, consider `NOT EXISTS` or filtering out `NULL` according to the data's meaning. This is why you must think about potential `NULL` values when combining operators.

## 9. Practice Exercises and Answers

The following exercises use the original five-row dataset from Section 2. If you committed any experimental changes, row counts may differ; reset the sample data when verifying.

**Exercise 1 — Find tasks without a completion date**

Write a `SELECT` query returning `task_id` and `task_name` for rows where `finished_at` is `NULL`, ordered by ID ascending.

**Answer to Exercise 1**

~~~sql
SELECT task_id, task_name
FROM null_lab_tasks
WHERE finished_at IS NULL
ORDER BY task_id;
~~~

Result IDs: **1, 3, 4**.

**Exercise 2 — Find tasks with an assignee in the sense of non-NULL**

Return the IDs where `assignee` is not `NULL`. Does the row with an empty string appear?

**Answer to Exercise 2**

~~~sql
SELECT task_id, assignee
FROM null_lab_tasks
WHERE assignee IS NOT NULL
ORDER BY task_id;
~~~

Result IDs: **1, 3, 5**. Row 5 still appears because `''` differs from `NULL` in PostgreSQL.

**Exercise 3 — Find tasks missing both an assignee and a completion date**

Write a condition using both `IS NULL` and `AND`.

**Answer to Exercise 3**

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE assignee IS NULL
  AND finished_at IS NULL;
~~~

Result ID: **4**.

**Exercise 4 — Fix a query returning zero rows**

The query below fails to retrieve unassigned tasks:

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE assignee = NULL;
~~~

Why? Fix exactly one operator.

**Answer to Exercise 4**

`= NULL` produces UNKNOWN for each row, whereas `WHERE` keeps only TRUE. Fix with:

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE assignee IS NULL;
~~~

Result IDs: **2, 4**.

**Exercise 5 — Select all tasks not assigned to An, including unknown assignees**

Specific requirement: include names other than An, empty strings, and `NULL`, but exclude rows assigned to An.

**Answer to Exercise 5**

~~~sql
SELECT task_id
FROM null_lab_tasks
WHERE assignee <> 'An'
   OR assignee IS NULL
ORDER BY task_id;
~~~

Result IDs: **2, 3, 4, 5**. Using `<> 'An'` alone drops rows 2 and 4 because comparing against NULL evaluates to UNKNOWN.

**Exercise 6 — Checking counts**

With the sample data, predict the following three numbers before running:

~~~sql
SELECT
    COUNT(*) AS tong,
    COUNT(assignee) AS khac_null,
    COUNT(*) FILTER (WHERE assignee IS NULL) AS null_count
FROM null_lab_tasks;
~~~

**Answer to Exercise 6**

`tong = 5`, `khac_null = 3`, `null_count = 2`. The `assignee` column has three non-NULL cells (including the empty string) and two NULL cells.

## 10. Summary and Application

| What You Want to Check | SQL Condition | Meaning |
| --- | --- | --- |
| Value is currently NULL | `expression IS NULL` | TRUE only when the expression is NULL |
| Value is not NULL | `expression IS NOT NULL` | TRUE only when the expression is non-NULL |
| Not equal to a specific value, **excluding NULL** | `column <> 'An'` | NULL rows evaluate to UNKNOWN and are dropped by WHERE |
| Not equal to a specific value, **including NULL** | `column <> 'An' OR column IS NULL` | Includes NULL rows via an explicit predicate |
| Has non-empty content (PostgreSQL) | `column IS NOT NULL AND column <> ''` | Excludes NULL and empty strings, does not yet exclude whitespace-only strings |

When encountering `NULL`, ask: **"Do we need records missing a value, records that have a value, or a normal comparison between two values?"** If you need to test for presence or absence, choose `IS NULL` or `IS NOT NULL`. Also remember that **UNKNOWN is not retained by the WHERE filter**, and "not NULL" does not automatically mean "complete and business-valid data".

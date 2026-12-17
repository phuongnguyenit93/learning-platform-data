# Distinguishing NULL, Empty Strings, Zero, and Unassigned Values

> **Chapter:** NULL and Comparisons  
> **Module:** DATABASE_FUNDAMENTALS

A learning platform records learners' display names, accumulated points, and quiz results. Looking at the data, we encounter four seemingly similar situations: display name is `NULL`, display name is `''`, score equals `0`, and the quiz **has not been assigned** to the learner yet. If the application treats all of them as “blank”, reports can be wrong: **having no score because it is ungraded** differs from **being graded and receiving 0 points**.

In SQL, these cases have **different meanings and handling**. Understanding them clearly helps you design tables and integrity constraints, write `WHERE` conditions, compute aggregations, handle transactions, and exchange data accurately between the application and the database.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **`NULL`**, **empty string `''`**, **zero `0`**, and the business state **“not assigned”**.
2. Explain why comparisons with `NULL` usually yield **UNKNOWN** in SQL's three-valued logic.
3. Use `IS NULL`, `IS NOT NULL`, `COALESCE`, `NULLIF`, and `CASE` in accordance with data meaning.
4. Analyze how `NULL` affects `WHERE`, `COUNT`, `SUM`, `AVG`, `JOIN`, and constraints.
5. Understand the difference between **omitting a column on `INSERT`**, **writing `NULL` explicitly**, and **using `DEFAULT`**.
6. Choose how to model unknown, not applicable, unprocessed, and populated states in real-world systems.

## 1. Four Distinct Concepts

| Case | Common Representation | Primary Meaning | Example |
|---|---|---|---|
| **`NULL`** | `score IS NULL` | No SQL value recorded for that field; the reason must be determined by business logic | Results not graded yet, so score is unknown |
| **Empty string** | `nickname = ''` | A string-typed value exists, with length **0 characters** | Display name field stored as an empty string |
| **Zero** | `score = 0` | A **known** numeric value, equal to 0 | Quiz was graded and the learner earned 0 points |
| **“Not assigned”** | E.g., `grading_status = 'NOT_ASSIGNED'` | **Workflow/business status**, not a special SQL data type | Quiz has not been assigned to the learner yet |

**`NULL` is not synonymous with `0` or `''`.** `NULL` generally indicates that a value is **absent**, possibly because it is **unknown**, **not yet available**, **not applicable**, or **not recorded**. The `NULL` marker itself **does not state which reason applies**. To distinguish the causes, the system needs rules or an additional status field.

Conversely, the number `0` is a definite value. For example, having **0 items** in warehouse inventory is concrete information; inventory that has not been counted yet is **unknown** information and should not be arbitrarily treated as 0.

### Empty String Differs from Whitespace-Only Strings

| Text Value | Length | Technical Meaning |
|---|---:|---|
| `''` | 0 | Empty string |
| `' '` | 1 | One space character |
| `'   '` | 3 | Three space characters |
| `'0'` | 1 | One **digit character 0** as text |
| `NULL` | Not a string | Absence of a SQL value |

For example, PostgreSQL lets you verify:

```sql
SELECT
    LENGTH(''::TEXT) AS do_dai_rong,       -- 0
    LENGTH(' '::TEXT) AS do_dai_khoang_trang, -- 1
    LENGTH(NULL::TEXT) AS do_dai_null;    -- NULL
```

The string `'0'` may look like the number 0 on screen, but **their data types and meanings differ**. Do not rely on a DBMS possibly performing implicit type casting in certain expressions to treat text and numeric data as equivalent.

## 2. “Not Assigned” Is Not a Fourth SQL Value

“Not assigned” is a description of the **data lifecycle**; one must ask clearly “not assigned **what**, by **whom**, and at **which step**?”.

For example, a learner's quiz may go through these states:

```mermaid
flowchart LR
    A["NOT_ASSIGNED: quiz not assigned"] --> B["WAITING: assigned, ungraded"]
    B --> C["GRADED: graded, has score"]
    C --> D["Result can be 0 or greater than 0"]
```

We can specify:

- `NOT_ASSIGNED`: quiz has not been assigned yet; `score` is `NULL`.
- `WAITING`: quiz has been assigned but not yet graded; `score` remains `NULL`.
- `GRADED`: grading completed; `score` is a **specific number from 0 to 100**, where **0 is a valid result**.

If only `score = NULL` is stored, we **cannot distinguish** “not assigned” from “assigned but ungraded”. Adding `grading_status` resolves the ambiguity in business state.

There is another case: **no record exists yet**. If learner `HV99` has no row in the results table, that is **different** from having a results row whose `score` column is `NULL`. A `LEFT JOIN` may show `NULL` in both situations, so you must check **the identifying key of the joined row** to know whether a real row exists.

## 3. Running Example: Learner Assessments Table

We use PostgreSQL for SQL examples. Field meanings are explicitly defined to avoid guesswork:

| Field | Interpretation |
|---|---|
| `learner_id` | Learner ID, always present and unique |
| `nickname` | Optional display name; can be `NULL` or `''` in the example |
| `points` | Accumulated points, always present; defaults to 0 |
| `grading_status` | Assignment/grading status, always present |
| `score` | Quiz score, from 0–100 once graded; `NULL` if ungraded |

### 3.1. Schema and Constraint Declarations

```sql
CREATE TABLE learner_assessments (
    learner_id VARCHAR(12) PRIMARY KEY,
    nickname   VARCHAR(80),

    points INTEGER NOT NULL DEFAULT 0
           CHECK (points >= 0),

    grading_status VARCHAR(16) NOT NULL DEFAULT 'NOT_ASSIGNED'
                   CHECK (grading_status IN
                          ('NOT_ASSIGNED', 'WAITING', 'GRADED')),

    score NUMERIC(5,2)
          CHECK (score BETWEEN 0 AND 100),

    CONSTRAINT ck_grading_score_consistent CHECK (
        (grading_status = 'GRADED' AND score IS NOT NULL)
        OR
        (grading_status IN ('NOT_ASSIGNED', 'WAITING')
         AND score IS NULL)
    )
);
```

Several points to note:

- `nickname` and `score` **do not have `NOT NULL`**, so they are allowed to contain `NULL`.
- `points` has `NOT NULL DEFAULT 0`: every valid row has accumulated points, where 0 is a valid value.
- `grading_status` describes learning progress; it is **not replaced** by a convention of score 0.
- The `ck_grading_score_consistent` constraint requires **`GRADED` to have a score** and the other two states to **have no score yet**.
- `CHECK (score BETWEEN 0 AND 100)` validates the range when a score is present. `NULL` alone is **not rejected by this constraint**, because `CHECK` in PostgreSQL rejects **FALSE** conditions; **UNKNOWN** conditions are still accepted. The combined constraint above controls the meaning of `NULL` by status.

### 3.2. Inserting Four Sample Rows

```sql
INSERT INTO learner_assessments
    (learner_id, nickname, points, grading_status, score)
VALUES
    ('HV01', NULL,   0, 'NOT_ASSIGNED', NULL),
    ('HV02', '',     0, 'WAITING',      NULL),
    ('HV03', 'Bình', 10, 'GRADED',      0),
    ('HV04', 'Chi',  25, 'GRADED',      85);
```

In the tables and queries that follow, we examine **these exact four sample rows**:

| learner_id | nickname | points | grading_status | score |
|---|---|---:|---|---:|
| HV01 | `NULL` | 0 | NOT_ASSIGNED | `NULL` |
| HV02 | `''` | 0 | WAITING | `NULL` |
| HV03 | Bình | 10 | GRADED | 0.00 |
| HV04 | Chi | 25 | GRADED | 85.00 |

The four values represent different situations:

1. `HV01` has no recorded display name value; has not been assigned the quiz yet.
2. `HV02` has a display name that is an **empty string**; has been assigned the quiz but not graded yet.
3. `HV03` **has been graded** and received **0 points**, which is a valid result.
4. `HV04` **has been graded** and received **85 points**.

The data does not explain *why* `HV02`'s `nickname` is empty. The user may have left it blank, an import bug may have occurred, or legacy data may use a different convention. You need to know the input rules before assigning business meaning.

## 4. Comparing with NULL: SQL's Three-Valued Logic

In ordinary logic, conditions are **TRUE** or **FALSE**. SQL additionally uses **UNKNOWN** for many expressions involving `NULL`.

Example:

```sql
SELECT
    NULL::INTEGER = 0              AS null_bang_0,
    NULL::INTEGER = NULL::INTEGER  AS null_bang_null,
    NULL::INTEGER <> 0             AS null_khac_0,
    0 = 0                          AS so_0_bang_0;
```

Conceptual results:

| Expression | Truth Value |
|---|---|
| `NULL = 0` | UNKNOWN |
| `NULL = NULL` | UNKNOWN |
| `NULL <> 0` | UNKNOWN |
| `0 = 0` | TRUE |
| `0 <> 0` | FALSE |

In PostgreSQL, the **UNKNOWN** result of the above comparisons is represented by the boolean `NULL` value. That does not mean `NULL = NULL` is `TRUE`.

### 4.1. AND, OR, and NOT with UNKNOWN

| Expression | Result |
|---|---|
| `TRUE AND UNKNOWN` | UNKNOWN |
| `FALSE AND UNKNOWN` | FALSE |
| `TRUE OR UNKNOWN` | TRUE |
| `FALSE OR UNKNOWN` | UNKNOWN |
| `NOT UNKNOWN` | UNKNOWN |

Two easy rules to remember: `FALSE AND ...` is always false; `TRUE OR ...` is always true. Other combinations can preserve **UNKNOWN** when there is insufficient information.

**The `WHERE` clause keeps only rows where the condition is `TRUE`**. Rows with `FALSE` **or** `UNKNOWN` do not appear in the result.

For instance, the following query **does not select row `HV01`**, even though the learner's nickname is `NULL`:

```sql
-- WRONG if the goal is to find NULL nicknames:
SELECT learner_id
FROM learner_assessments
WHERE nickname = NULL;
-- Returns no rows in the sample data.
```

Similarly, `WHERE nickname <> ''` **does not select `HV01`**, because `NULL <> ''` is UNKNOWN. It only selects rows whose `nickname` is not the empty string **and has a non-NULL value**, which here are `HV03` and `HV04`.

### 4.2. Using IS NULL and IS NOT NULL

```sql
-- Learners without a recorded display name:
SELECT learner_id
FROM learner_assessments
WHERE nickname IS NULL;
-- HV01

-- Learners with a recorded quiz score:
SELECT learner_id
FROM learner_assessments
WHERE score IS NOT NULL
ORDER BY learner_id;
-- HV03, HV04
```

`IS NULL` and `IS NOT NULL` are **tests for value absence**: they return `TRUE` or `FALSE`, without producing UNKNOWN the way ordinary `=` comparisons do.

### 4.3. Checking Empty Strings and Zero

```sql
-- Display name equal to the empty string:
SELECT learner_id
FROM learner_assessments
WHERE nickname = '';
-- HV02

-- Accumulated points definitely equal to 0:
SELECT learner_id
FROM learner_assessments
WHERE points = 0
ORDER BY learner_id;
-- HV01, HV02

-- Graded quiz score equal to 0:
SELECT learner_id
FROM learner_assessments
WHERE score = 0;
-- HV03
```

The query `score = 0` does **not** automatically select ungraded rows where `score IS NULL`. This is the most important distinction when measuring pass rates, average scores, and incomplete counts.

### 4.4. To Find Both NULL and Empty Strings, Write It Explicitly

```sql
SELECT learner_id
FROM learner_assessments
WHERE nickname IS NULL OR nickname = ''
ORDER BY learner_id;
-- HV01, HV02
```

If you want to treat whitespace-only strings as “no content” as well, add a whitespace handling rule:

```sql
SELECT learner_id
FROM learner_assessments
WHERE nickname IS NULL OR TRIM(nickname) = '';
```

This is an **input normalization rule decided by the application**, not the default meaning of `NULL` or empty string. `TRIM` in the example strips whitespace from both ends according to the function's rules; Unicode data has many types of whitespace characters, so check if strict sanitization is required.

## 5. Omitted Columns, DEFAULT, and Explicit NULL When Writing Data

**“Not assigned” when an application creates an object** is not a state of an unformed SQL cell. When a row is written to a table, each column is processed by the DBMS according to the statement and schema: it receives an **explicit value**, receives **`DEFAULT`**, receives `NULL` if allowed, or the operation is rejected.

### 5.1. Omitting Columns in INSERT

With the schema from Section 3:

```sql
BEGIN;

INSERT INTO learner_assessments (learner_id)
VALUES ('HV05');

SELECT learner_id, nickname, points, grading_status, score
FROM learner_assessments
WHERE learner_id = 'HV05';

ROLLBACK; -- Roll back example to keep the 4-row sample dataset intact.
```

In the newly created `HV05` row **inside the transaction**, the result is:

| learner_id | nickname | points | grading_status | score |
|---|---|---:|---|---|
| HV05 | `NULL` | 0 | NOT_ASSIGNED | `NULL` |

Explanation:

- `nickname` has no default value declared and allows `NULL`, so it receives `NULL`.
- `points` has `DEFAULT 0`, so it receives **0**.
- `grading_status` has `DEFAULT 'NOT_ASSIGNED'`, so it receives the not-assigned status.
- `score` has no default and allows `NULL`, so it receives `NULL`.
- `ROLLBACK` cancels the creation of `HV05`; subsequent aggregation queries continue using the **four rows `HV01`–`HV04`**.

### 5.2. Writing NULL Differs from Requesting DEFAULT

```sql
-- The following fails because points is NOT NULL:
INSERT INTO learner_assessments (learner_id, points)
VALUES ('HV06', NULL);
```

Declaring `DEFAULT 0` **does not automatically replace an explicit `NULL` with 0**. If you want to receive the default value, you can **omit the column** or use the `DEFAULT` keyword:

```sql
-- Syntax example; if running for real, use an unused learner ID.
INSERT INTO learner_assessments (learner_id, points)
VALUES ('HV06', DEFAULT);
```

**Note on execution order:** the two `INSERT` statements above are **alternatives** to each other. The first statement intentionally causes an error; inside a failed PostgreSQL transaction, you must `ROLLBACK` before running the next statement. Avoid running both as a consecutive successful script.

### 5.3. No Row Differs from a Row with NULL

Suppose `HV99` does not yet have a record in `learner_assessments`:

```sql
SELECT *
FROM learner_assessments
WHERE learner_id = 'HV99';
-- 0 rows
```

That is **no row existing** in the table, not “a row with `score = NULL`”. When designing the application, the two situations require different handling: one state might be “no assessment record”, while the other is “record exists but has no score yet”.

In a `LEFT JOIN`, columns on the unmatched table side are usually returned as `NULL` even though there is no real source row. If you need to distinguish them, check a **non-nullable key** on the joined table side rather than looking only at an optional column.

## 6. How Do COUNT, SUM, and AVG Handle NULL?

Aggregate functions do not treat `NULL` as 0. Using the initial four sample rows:

```sql
SELECT
    COUNT(*)            AS tong_so_hang,
    COUNT(nickname)     AS nickname_khong_null,
    COUNT(score)        AS so_bai_da_cham,
    COUNT(points)       AS so_hang_co_points,
    SUM(score)          AS tong_diem_da_cham,
    AVG(score)          AS diem_trung_binh_da_cham
FROM learner_assessments;
```

Results on the sample data:

| Metric | Value | Why? |
|---|---:|---|
| `COUNT(*)` | 4 | Counts every row |
| `COUNT(nickname)` | 3 | Skips `HV01`'s `NULL`; **still counts `HV02`'s `''`** |
| `COUNT(score)` | 2 | Only `HV03` and `HV04` have scores |
| `COUNT(points)` | 4 | `points` always has a value, including 0 |
| `SUM(score)` | 85 | Ignores the two `NULL`s; computes `0 + 85` |
| `AVG(score)` | 42.5 | Computes `(0 + 85) / 2`, **does not divide by 4** |

Thus, `COUNT(*)` and `COUNT(column)` measure **two different things**. If you want “number of graded quizzes”, `COUNT(score)` is accurate in this model because the constraint requires `GRADED` to have a score; you can also count by status condition. If you want “number of learners”, you need `COUNT(*)` (assuming one row per learner), not `COUNT(nickname)`.

### 6.1. All-NULL Sets or Zero Rows

When there are no non-NULL `score` values in the aggregated set:

- `COUNT(score)` returns **0**.
- `SUM(score)` returns **NULL** in SQL/PostgreSQL.
- `AVG(score)` returns **NULL**.

Example:

```sql
SELECT
    COUNT(score) AS so_diem,
    SUM(score)   AS tong_diem,
    AVG(score)   AS diem_tb
FROM learner_assessments
WHERE grading_status = 'WAITING';
-- so_diem = 0, tong_diem = NULL, diem_tb = NULL
```

Do not assume “no graded quizzes” means “average equals 0”: the average is **undefined** when there are no observed scores.

### 6.2. Be Careful with COALESCE in Reports

`COALESCE(expr, value)` returns the first **non-NULL** argument:

```sql
SELECT
    learner_id,
    score,
    COALESCE(score, 0) AS diem_thay_the
FROM learner_assessments
ORDER BY learner_id;
```

If `COALESCE(score, 0)` is displayed without a label, `HV01` (not assigned) will look like `HV03` (graded 0). **COALESCE does not recover unknown values**; it only substitutes a value when evaluating an expression.

A display approach that preserves clearer meaning:

```sql
SELECT
    learner_id,
    grading_status,
    CASE
        WHEN grading_status = 'NOT_ASSIGNED' THEN 'Chưa giao bài'
        WHEN grading_status = 'WAITING' THEN 'Đã giao, chưa chấm'
        ELSE score::TEXT
    END AS ket_qua_hien_thi
FROM learner_assessments
ORDER BY learner_id;
```

Here `HV03` is displayed as `0.00` (or equivalent numeric representation) and is not mistakenly labeled “ungraded”.

## 7. NULLIF and Text Data Normalization

`NULLIF(a, b)` returns `NULL` when `a = b` is TRUE; otherwise, it returns `a`. This function is useful when **explicitly deciding that a value should be treated as absent**.

For example, if product rules consider whitespace-only names as “no name declared”:

```sql
SELECT
    learner_id,
    NULLIF(TRIM(nickname), '') AS nickname_da_chuan_hoa
FROM learner_assessments
ORDER BY learner_id;
```

Then:

- `HV01`: `nickname` was originally `NULL`, result remains `NULL`.
- `HV02`: `nickname = ''`, result becomes `NULL`.
- `HV03`, `HV04`: keep the name after trimming leading/trailing spaces.

If you want to count **names with content after normalization**:

```sql
SELECT COUNT(NULLIF(TRIM(nickname), '')) AS so_ten_co_noi_dung
FROM learner_assessments;
-- 2: HV03 and HV04
```

**Trade-off:** after normalization, you can no longer distinguish an original `NULL` from an original `''` if only the normalized value is retained. Apply this only when business logic genuinely treats the two cases as equivalent; if you need source auditing or to distinguish “user chose to leave blank”, keep the input state separate.

## 8. Common Traps in SQL Conditions

### 8.1. NOT IN and Sets Containing NULL

Consider the query:

```sql
SELECT learner_id
FROM learner_assessments
WHERE learner_id NOT IN ('HV01', NULL);
-- Returns no rows with the sample dataset.
```

Because the list contains `NULL`, for IDs other than `HV01`, the condition must check “is it equal to `NULL`?” and the result is **UNKNOWN**. `WHERE` filters them out. For `HV01`, the condition is FALSE because the ID matched. No rows pass the filter.

Therefore, if a subquery used in `NOT IN` can return `NULL`, the result can be **far from expectations**. You usually need to ensure the comparison list **contains no NULLs** or use `NOT EXISTS` with an appropriate matching condition. Do not simply swap one query for another without checking the data semantics.

### 8.2. JOIN with Two NULL Values

With an `=` join condition, `NULL = NULL` is UNKNOWN. Thus, two rows with `NULL` join keys **do not automatically match each other** in an `INNER JOIN` under `a.key = b.key`.

If you genuinely need comparison semantics where “two NULLs are considered equal”, PostgreSQL supports:

```sql
SELECT
    NULL::INTEGER IS NOT DISTINCT FROM NULL::INTEGER AS hai_null_tuong_duong,
    NULL::INTEGER IS DISTINCT FROM 0 AS null_khac_0;
-- true, true
```

`IS [NOT] DISTINCT FROM` is a comparison **that produces TRUE/FALSE even when NULL is present**. This does not mean `NULL` becomes zero or an empty string; it is simply the **chosen matching rule**.

### 8.3. CHECK with UNKNOWN Expressions

In PostgreSQL:

```sql
CREATE TABLE demo_check (
    quantity INTEGER CHECK (quantity >= 0)
);
```

This table **still allows `quantity = NULL`**: the condition `NULL >= 0` is UNKNOWN and `CHECK` does not reject UNKNOWN. If the column is required to have a value and be non-negative, declare:

```sql
CREATE TABLE demo_check_required (
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
```

These two statements merely illustrate standalone constructs and are unrelated to the `learner_assessments` sample data. `CHECK` guards the **value range**; `NOT NULL` guards **presence**.

### 8.4. UNIQUE Does Not Replace NOT NULL

In PostgreSQL, a standard `UNIQUE` constraint **allows multiple `NULL` values** because `NULL`s are not considered equal by default. The empty string `''`, however, is **a specific value**, so multiple rows with `''` can violate the unique constraint.

DBMSs can differ in how they handle `UNIQUE` and `NULL`. If business rules require codes not to be absent or empty, explicitly declare `NOT NULL`, a rule forbidding empty strings, and an appropriate unique constraint, rather than assuming `UNIQUE` solves everything.

## 9. Choosing a Representation That Fits Business Logic

Ask **“why is there no value yet?”** before deciding to use `NULL`, zero, an empty string, or a separate status:

| Situation | Potentially Suitable Representation | What to Confirm |
|---|---|---|
| Warehouse has exactly **0 items** | `stock_quantity = 0` | Has inventory been counted, or is it just using a default value? |
| Inventory quantity unknown | `stock_quantity IS NULL` or status `NOT_COUNTED` | Is there a need to distinguish “not counted” from “not applicable”? |
| Quiz graded and received 0 points | `grading_status = 'GRADED'`, `score = 0` | Is score 0 a valid value? |
| Quiz not assigned | `grading_status = 'NOT_ASSIGNED'`, `score IS NULL` | Can records be created before quiz assignment? |
| Quiz assigned, ungraded | `grading_status = 'WAITING'`, `score IS NULL` | What is the rule for transitioning to `GRADED`? |
| User has not declared display name | `nickname IS NULL` | Does the application use empty string for the same meaning? |
| User declared an empty name | `nickname = ''` if contract allows | Does the difference from not provided need to be kept? |
| No assessment row for learner | No row in `learner_assessments` | Does the app create the record upon learner creation or upon quiz assignment? |

In particular, **a default value of `0` can mask a “not measured/not entered” state**. If the application needs to know whether the user entered a number or whether the system merely defaulted it, a status or data-source field may be needed. This cannot be deduced back from `quantity = 0` alone.

### Constraint Design Tips

- Use `NOT NULL` for data that is **required to exist**, but only when a real valid value is available.
- Use `DEFAULT` for data that has a **business-valid initial value**, such as accumulated points starting at 0.
- Use `CHECK`, primary keys, foreign keys, and combined rules to prevent contradictory states.
- Use **explicitly named statuses** when needing to distinguish “not assigned”, “in progress”, “pending review”, and “completed”.
- Do not turn `0`, `''`, or sentinel codes like `-1` into “unknown” if they can be valid values.
- When multiple tables or operations update state together, use **transactions and appropriate concurrency control mechanisms** to avoid partially updated states.

## 10. NULL in Non-Relational Systems, JSON, and Data Integration

The following independent JSON lines illustrate four different documents (each line is one JSON document):

```jsonl
{"learner_id": "HV01", "nickname": null}
{"learner_id": "HV02", "nickname": ""}
{"learner_id": "HV03"}
{"learner_id": "HV04", "points": 0}
```

Key differences:

- `"nickname": null` is a **present field** in the JSON document with the JSON value `null`.
- `"nickname": ""` is a **present field** with an empty string.
- Document `HV03` **does not have the `nickname` key**. “Missing field” and “field with `null`” may be handled differently by applications or document databases.
- `"points": 0` is an explicitly declared **numeric value 0**.

**JSON `null`, SQL `NULL`, and a missing JSON field do not always map one-to-one.** For example, when placing JSON into a JSON column of an RDBMS, a JSON `null` value can exist **inside** a JSON value that is not SQL `NULL`. How missing paths are queried, how JSON is compared, and how it converts to SQL depend on the DBMS and functions used.

### Differences Across DBMSs

Most popular relational systems such as **PostgreSQL, MySQL, and SQL Server** distinguish empty strings from `NULL` in regular text columns. However, **Oracle Database typically treats zero-length character strings as `NULL`** in relevant character string types. Therefore, `WHERE nickname = ''` or input normalization logic must be verified against the actual DBMS.

When integrating services or importing data from CSV, APIs, spreadsheets, or data warehouses, clearly specify:

1. What does an **absent** field mean?
2. What does a field passed as an **explicit `null`** mean?
3. Are empty strings and whitespace-only strings accepted?
4. Does 0 mean “measured as 0” or is it an initial default value?
5. When aggregating, should `NULL` be replaced with 0 or reported as “no data”?

If sources use different conventions, **intentional normalization** must be done before calculating. A revenue or completion rate report can be severely wrong if all “blanks” are treated as 0.

## 11. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| “`NULL` means zero.” | `NULL` is the absence of a value; 0 is a known numeric value. |
| “`NULL` is an empty string.” | In many DBMSs, `NULL` and `''` are different; check the characteristics of the DBMS in use. |
| “To find `NULL`, use `= NULL`.” | Use `IS NULL`. Ordinary comparisons with `NULL` usually yield UNKNOWN. |
| “`NULL = NULL` is TRUE because both have no data.” | `NULL = NULL` evaluates to UNKNOWN; use a null-safe comparison when genuinely needed. |
| “`WHERE NOT (nickname = '')` will also return `NULL` nicknames.” | `NOT UNKNOWN` remains UNKNOWN; those rows do not pass `WHERE`. |
| “`COUNT(column)` counts every row.” | It ignores `NULL` values; `COUNT(*)` counts every row. |
| “`AVG(score)` treats ungraded scores as 0.” | `AVG` ignores `NULL`, while **keeping actual 0 scores**. |
| “`DEFAULT 0` turns an explicit `NULL` into 0.” | When `INSERT` writes `NULL` explicitly, `DEFAULT` does not automatically apply; `NOT NULL` can reject it. |
| “`CHECK (x >= 0)` also forbids `NULL`.” | In PostgreSQL, an UNKNOWN `CHECK` condition is accepted; `NOT NULL` must be added. |
| “Not assigned is a SQL data type.” | It is a business state; a separate status field may be required. |
| “A missing JSON field is always the same as SQL `NULL`.” | The mapping depends on the data model, DBMS, and read/write operations. |

## 12. Self-Check

**Question 1.** How does a score of `0` differ from a score of `NULL` if a quiz might be ungraded?

**Question 2.** With the initial sample data, who does `WHERE nickname IS NULL` return? Who does `WHERE nickname = ''` return?

**Question 3.** Why does `WHERE score = NULL` fail to select rows `HV01` and `HV02`?

**Question 4.** With the four sample rows, what are `COUNT(*)`, `COUNT(nickname)`, and `COUNT(score)` respectively?

**Question 5.** What is the average score of `HV03` (0) and `HV04` (85)? Should it be divided across all four learners?

**Question 6.** Why can `COALESCE(score, 0)` be misleading when displaying scores?

**Question 7.** If you only run `INSERT INTO learner_assessments (learner_id) VALUES ('HV05')`, what values do `points`, `grading_status`, and `score` receive according to the DDL?

**Question 8.** Why is an `INSERT` writing `points = NULL` rejected even though `points` has `DEFAULT 0`?

**Question 9.** Does `CHECK (quantity >= 0)` ensure `quantity` cannot be `NULL`? What must be added if `quantity` is required to have a value?

**Question 10.** An application has three states: “not assigned”, “assigned, ungraded”, and “graded 0 points”. Should you store only a `score` column and establish a convention that all cases without a score are 0?

**Question 11.** Are a JSON document without a `nickname` property and a document with `"nickname": null` necessarily equivalent across all DBMSs?

### Suggested Answers

1. `0` is a **known score**; `NULL` means no score value is stored yet. A status is needed to know whether it is ungraded, not assigned, or another reason.
2. `IS NULL` returns **HV01**; `= ''` returns **HV02**.
3. The comparison `= NULL` yields UNKNOWN, and `WHERE` keeps only TRUE. `IS NULL` must be used.
4. **4, 3, 2**, respectively. The empty string `''` is still counted by `COUNT(nickname)`.
5. `(0 + 85) / 2 = 42.5`. **Do not** divide by 4 because the other two learners do not have scores yet.
6. Because it turns unknown scores into 0 when displayed, which can easily be interpreted as “graded and scored 0”.
7. `points = 0`; `grading_status = 'NOT_ASSIGNED'`; `score = NULL` according to `DEFAULT` and nullability.
8. `DEFAULT` applies only when using the default or omitting the column; an explicit `NULL` violates `NOT NULL`.
9. **No.** In PostgreSQL, `CHECK` allows UNKNOWN; `NOT NULL` is needed if a value is required.
10. **No.** Business states should be distinguished using an appropriate column/status; using 0 distorts learning outcomes.
11. **No.** A missing field and a field carrying JSON `null` are two different representations; how they map to SQL depends on the DBMS and query.

## Key Takeaways

- **`NULL` is the absence of a value**, `''` is an empty string, **`0` is zero**, and **“not assigned” is a business state**.
- Comparing with `NULL` using `=` or `<>` typically produces **UNKNOWN**; use `IS NULL` and `IS NOT NULL` to test.
- `WHERE` keeps only rows with **TRUE** conditions; `COUNT(column)`, `SUM`, and `AVG` handle `NULL` differently from zero or an empty string.
- **`DEFAULT`**, **`NOT NULL`**, and **`CHECK`** serve different roles. Omitting a column, passing an explicit `NULL`, and writing 0 are different actions.
- When multiple business states lead to a `NULL` score, use an **explicit status field and consistent constraints** instead of inferring meaning from `NULL`.
- Clearly defining **unknown, absent, unprocessed, and populated data** helps avoid errors in queries, calculations, reporting, and system integration.

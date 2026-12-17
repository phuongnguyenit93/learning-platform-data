# NOT NULL and the Meaning of Mandatory Data

In a learner management system, the **learner ID** must identify each record; the **display name** should not be left blank; while the **contact email** might not yet be provided at registration time. These three fields have different levels of mandatory presence. If validation happens only in an application form, a data import script, another API, or a background job can still write invalid records. Therefore, a database management system (DBMS) provides **integrity constraints** to check data right at the storage layer.

**`NOT NULL`** is a constraint requiring that every row in a column **does not contain the SQL `NULL` value**. It is the most fundamental tool for representing a **mandatory attribute** in the relational model.

This lesson belongs to the **Integrity Constraints** chapter of **DATABASE_FUNDAMENTALS**. Beyond learning the syntax, we will examine how `NOT NULL` relates to table structure, primary/foreign keys, `UNIQUE`, `CHECK`, three-valued SQL logic, schema normalization, transactions, and operational workflows when changing data. The primary SQL examples use **PostgreSQL**; foundational ideas apply broadly, while schema-altering syntax and certain behaviors depend on the DBMS.

## 1. What Does `NOT NULL` Actually Guarantee?

Suppose the `full_name` column has the constraint:

```sql
full_name TEXT NOT NULL
```

The DBMS requires every stored row to have a **non-SQL `NULL` value** in the `full_name` column. If an `INSERT` or `UPDATE` operation tries to set this column to SQL `NULL`, the statement is rejected. This rule applies to write operations across multiple applications and connections using the same table, within the effective scope of the constraint.

However, we must distinguish several questions:

| Question | Does `NOT NULL` Guarantee This? | Explanation |
| --- | --- | --- |
| Does the row have a non-SQL `NULL` value in that column? | **Yes** | This is precisely what the constraint checks. |
| Did the user manually type a value into the form? | **No** | `DEFAULT`, auto-generated columns, the application, or triggers can populate the value. |
| Is the value valid in terms of business meaning? | **No, if `NOT NULL` is used alone** | `''`, `'   '`, or dummy values are still non-`NULL`. Data types, `CHECK`, and additional validation rules are required. |
| Is the value unique? | **No** | `UNIQUE` and `PRIMARY KEY` handle identification/uniqueness rules. |
| Does the value reference a real record? | **No** | `FOREIGN KEY` is needed when that relationship must be verified. |
| Is there at least one row in the table? | **No** | An empty table still satisfies all `NOT NULL` constraints on its rows. |
| Did a multi-step business workflow complete properly? | **No** | Transactions, state-transition rules, locking, concurrency control, etc. are also required. |

Therefore, saying a column "requires data" at the schema level actually means **you cannot store a row with `NULL` in that column while the constraint is active**. Do not equate this with the UI rule "the user must type into the input box".

### What Is `NULL`?

In SQL, `NULL` represents **the absence of a value or an unknown value** in context. It is not the number `0`, boolean `FALSE`, empty string `''`, or the literal character string `'NULL'`.

| Value | Nature | Rejected by `NOT NULL`? |
| --- | --- | --- |
| `NULL` | SQL missing value | **Yes** |
| `''` | Empty string on PostgreSQL and many other systems | No, if the column type allows it |
| `'   '` | String consisting of spaces | No |
| `0` | Numeric zero | No |
| `FALSE` | Boolean false | No |
| `'NULL'` | Four characters N, U, L, L | No |
| `'Unknown'` | String describing an unknown status | No |

Note on DBMS differences: **Oracle Database** treats zero-length character strings as `NULL` for common character types. Therefore, the fact that `''` is accepted into a `TEXT NOT NULL` column in PostgreSQL **cannot be assumed unchanged** across all database systems.

## 2. Choosing Mandatory Fields from Business Meaning

A good practice for schema design is to specify each attribute's rules **before** writing `CREATE TABLE`.

Learning platform example:

| Attribute | Required Immediately at Creation? | Why? | Suggested Modeling |
| --- | --- | --- | --- |
| `learner_id` | Yes | Every learner needs a stable identifier | `PRIMARY KEY`; can be auto-generated |
| `full_name` | Yes | A display name is needed | `NOT NULL` plus non-empty check |
| `school_email` | No | Some people have not yet been issued a school email | Allow `NULL`, apply `UNIQUE` when present |
| `joined_at` | Yes in stored row | The system must record creation time | `NOT NULL DEFAULT CURRENT_TIMESTAMP` |
| `active` | Yes in stored row | Needs a clear default state | `BOOLEAN NOT NULL DEFAULT TRUE` |
| `enrollment.learner_id` | Yes | Every enrollment must belong to a learner | `NOT NULL` and `FOREIGN KEY` |
| `grade_percent` | Not yet required at enrollment | Score only exists after grading | Allow `NULL`, constrain based on status |
| `graded_at` | Only required if graded | Cannot have a grading timestamp before grading | Conditional on status, instead of unconditional `NOT NULL` |

Two questions help make the right decision:

1. **Must every record in every state have this value?** If yes, `NOT NULL` is a suitable candidate.
2. **Does the value only exist after a specific event/state?** If yes, keep the column nullable and add a state-based rule, or separate the model by data lifecycle.

An overly strict design can force the application to assign dummy values. For example, putting `graded_at NOT NULL` at learner enrollment might force the application to write `'1970-01-01'` as an "ungraded" marker; that obscures data meaning and causes errors in analytics.

## 3. Creating Sample Tables with `NOT NULL`

For practice, we use three tables in PostgreSQL: `cohorts`, `learners`, and `enrollments`. Primary keys identify rows, and foreign keys protect relationships between tables.

```sql
CREATE TABLE cohorts (
    cohort_id BIGINT PRIMARY KEY,
    code      TEXT NOT NULL UNIQUE,
    CONSTRAINT cohorts_code_not_blank
        CHECK (btrim(code) <> '')
);

CREATE TABLE learners (
    learner_id   BIGINT PRIMARY KEY,
    full_name    TEXT NOT NULL,
    school_email TEXT UNIQUE,
    joined_at    TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    active       BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT learners_name_not_blank
        CHECK (btrim(full_name) <> '')
);

CREATE TABLE enrollments (
    enrollment_id BIGINT PRIMARY KEY,
    learner_id    BIGINT NOT NULL REFERENCES learners(learner_id),
    cohort_id     BIGINT NOT NULL REFERENCES cohorts(cohort_id),
    status        TEXT NOT NULL DEFAULT 'pending'
                  CHECK (status IN ('pending', 'graded')),
    grade_percent NUMERIC(5, 2)
                  CHECK (grade_percent BETWEEN 0 AND 100),

    -- When grading is complete, a score must be present.
    CONSTRAINT graded_requires_score
        CHECK (status <> 'graded' OR grade_percent IS NOT NULL)
);
```

In these three tables:

- `PRIMARY KEY` requires the key to be **unique** and **non-`NULL`**. There is no need to repeat `NOT NULL` to enforce primary key behavior in PostgreSQL.
- `cohorts.code` and `learners.full_name` are declared `NOT NULL`; `CHECK (btrim(...) <> '')` is added to block empty or whitespace-only strings per the example's intent.
- `school_email` does not have `NOT NULL` because it may be missing. In PostgreSQL with default `UNIQUE`, **multiple `NULL` rows are allowed** in a unique column; non-null emails must still be unique according to DBMS/collation comparison rules.
- `joined_at` and `active` have both `NOT NULL` and `DEFAULT`; the application can omit both columns on `INSERT` so the DBMS fills them automatically.
- `enrollments.learner_id` and `cohort_id` have both `NOT NULL` and `FOREIGN KEY`. `NOT NULL` prevents missing values; the foreign key ensures any provided value references an existing row.
- `grade_percent` initially allows `NULL`, but has a `CHECK` requiring a score when `status = 'graded'`. This is an example of **conditional requirement**.

### 3.1. Loading Valid Data

```sql
INSERT INTO cohorts (cohort_id, code)
VALUES (10, 'DB-FOUND-01');

INSERT INTO learners (learner_id, full_name, school_email)
VALUES
    (1, 'An', NULL),
    (2, 'Bình', 'binh@example.test');

-- joined_at and active are populated via DEFAULT.
SELECT learner_id, full_name, school_email, active
FROM learners
ORDER BY learner_id;
```

Selected column output:

| `learner_id` | `full_name` | `school_email` | `active` |
| ---: | --- | --- | --- |
| 1 | An | `NULL` | `TRUE` |
| 2 | Bình | binh@example.test | `TRUE` |

Both rows have `joined_at`, even though we did not pass a value for that column during `INSERT`.

```sql
INSERT INTO enrollments (
    enrollment_id, learner_id, cohort_id
) VALUES (501, 1, 10);

INSERT INTO enrollments (
    enrollment_id, learner_id, cohort_id, status, grade_percent
) VALUES (502, 2, 10, 'graded', 92.50);

SELECT enrollment_id, learner_id, status, grade_percent
FROM enrollments
ORDER BY enrollment_id;
```

Result:

| `enrollment_id` | `learner_id` | `status` | `grade_percent` |
| ---: | ---: | --- | ---: |
| 501 | 1 | pending | `NULL` |
| 502 | 2 | graded | 92.50 |

Enrollment 501 has no grade yet, but is **still valid**. Enrollment 502 is graded so it must have a score; `NOT NULL` is not applied unconditionally to the entire `grade_percent` column.

## 4. Operations Rejected by `NOT NULL`

`NOT NULL` operates when creating new rows or updating existing rows. The error examples below are **commented out** so you can read and practice each statement individually without interrupting the entire script.

### 4.1. Inserting Explicit `NULL`

```sql
-- Invalid: full_name cannot be NULL.
-- INSERT INTO learners (learner_id, full_name)
-- VALUES (3, NULL);
```

PostgreSQL will report a `NOT NULL` violation on `full_name`. This rule is checked even if `learner_id = 3` has never been used.

### 4.2. Omitting a `NOT NULL` Column Without `DEFAULT`

```sql
-- Invalid: omitting full_name when there is no DEFAULT.
-- INSERT INTO learners (learner_id)
-- VALUES (3);
```

Omitting `full_name` does not make it an empty string or a guessed value. Because the column has no `DEFAULT` and is not populated by another mechanism, the resulting value would be `NULL` and is rejected by the DBMS.

### 4.3. Updating a Known Value to `NULL`

```sql
-- Invalid: existing rows must also maintain NOT NULL.
-- UPDATE learners
-- SET full_name = NULL
-- WHERE learner_id = 1;
```

`NOT NULL` is an invariant of **stored row state**, not merely a check at initial row creation.

### 4.4. You Cannot Clear a "Mandatory Value" Using `NULL`

When a user wants to clear a mandatory field, the application must explain the rule: it can request a valid replacement value, transition the record to a state with a different model, or reject the request. You should not blindly send `NULL` hoping the DBMS ignores it just because it is an `UPDATE` operation.

### 4.5. Are Transactions Affected?

PostgreSQL checks `NOT NULL` on the manipulated data; a statement violating a constraint inside a transaction usually puts the transaction into an aborted state, requiring `ROLLBACK` or rolling back to an appropriate savepoint before continuing.

Safe practice example using a savepoint:

```sql
BEGIN;

SAVEPOINT before_invalid_name;

-- If uncommented, this will fail with a NOT NULL error:
-- UPDATE learners SET full_name = NULL WHERE learner_id = 1;

-- After running an actual failing statement:
-- ROLLBACK TO SAVEPOINT before_invalid_name;

-- If not testing the failing statement, you can end the transaction like this:
ROLLBACK;
```

Key takeaway: rejecting a statement protects the data, but the application still must manage transactions and return appropriate error responses. You should not rely on repeated failing writes as a substitute for input validation.

## 5. `DEFAULT` and the Meaning of "Mandatory Data"

`DEFAULT` specifies **the value used when the application does not supply a value for the column** in applicable cases; `NOT NULL` requires **the final stored value to be non-`NULL`**. They solve two separate problems.

In the `learners` table:

```sql
joined_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
active    BOOLEAN NOT NULL DEFAULT TRUE
```

The following operations behave differently:

```sql
-- Valid: joined_at and active are taken from DEFAULT.
INSERT INTO learners (learner_id, full_name)
VALUES (3, 'Chi');

-- Valid: explicitly requests DEFAULT.
INSERT INTO learners (learner_id, full_name, active)
VALUES (4, 'Dũng', DEFAULT);

-- Invalid: sends explicit NULL for active NOT NULL.
-- INSERT INTO learners (learner_id, full_name, active)
-- VALUES (5, 'Hà', NULL);
```

Comparison table:

| How `active` Is Sent | Value Used by DBMS | Result |
| --- | --- | --- |
| Column omitted in `INSERT` | `DEFAULT TRUE` | Valid |
| Explicit `DEFAULT` keyword | `TRUE` | Valid |
| Sent `TRUE` | `TRUE` | Valid |
| Sent `FALSE` | `FALSE` | Valid: `FALSE` is not `NULL` |
| Sent `NULL` | SQL `NULL` | Rejected by `NOT NULL` |

**`DEFAULT` does not automatically replace every explicit `NULL` with the default value.** This is a common issue when an API sends an object containing `active: null` instead of omitting the `active` field.

### Auto-Generated Values

A system can generate identifiers using identity columns:

```sql
CREATE TABLE system_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_name TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO system_events (event_name)
VALUES ('learner_created')
RETURNING event_id, event_name, created_at;
```

The application does not pass `event_id` or `created_at` in the `INSERT` statement, yet the row still has both mandatory values. `PRIMARY KEY` guarantees `event_id` is non-`NULL`; the identity mechanism and `DEFAULT` supply the values. Do not interpret `NOT NULL` as "every mandatory field must be manually typed by the user".

Triggers or computed/generated columns in supporting DBMSs can also participate in generating data. However, actual behavior depends on **execution order, return values, and DBMS capabilities**, so do not build designs assuming a trigger will always fix every `NULL` before constraints run.

## 6. `NOT NULL` and `CHECK`: Checking Two Different Rules

`NOT NULL` determines **whether a value is present**, whereas `CHECK` determines **whether the value satisfies a condition**. They frequently need to be combined.

Example:

```sql
CREATE TABLE invoice_lines (
    line_id BIGINT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price NUMERIC(12, 2) NOT NULL CHECK (unit_price >= 0)
);
```

Each invoice line must have `quantity` and `unit_price`; quantity must be positive, unit price non-negative. `NOT NULL` alone still allows `quantity = -10`; `CHECK` alone may not block `NULL`.

### 6.1. Why Is `CHECK (quantity > 0)` Not Enough?

In SQL, comparing with `NULL` can evaluate to **`UNKNOWN`**, not `FALSE`. In PostgreSQL, `CHECK` only rejects a row when the expression evaluates to `FALSE`; if the expression evaluates to `TRUE` or `UNKNOWN`, `CHECK` itself does not reject it.

```sql
CREATE TABLE weak_quantities (
    line_id BIGINT PRIMARY KEY,
    quantity INTEGER CHECK (quantity > 0)
);

-- Both rows are valid in PostgreSQL:
INSERT INTO weak_quantities (line_id, quantity)
VALUES (1, 5), (2, NULL);
```

`quantity = NULL` is not a positive number, yet `NULL > 0` evaluates to `UNKNOWN`, so `CHECK (quantity > 0)` does not block row 2.

Relevant truth table:

| `quantity` | `quantity > 0` | Standard `CHECK` | `NOT NULL` |
| --- | --- | --- | --- |
| 5 | `TRUE` | Allowed | Allowed |
| 0 | `FALSE` | Rejected | Allowed |
| −3 | `FALSE` | Rejected | Allowed |
| `NULL` | `UNKNOWN` | Allowed | Rejected |

Therefore, when data is both **mandatory** and subject to domain limits, declare **both `NOT NULL` and `CHECK`**.

### 6.2. Can `CHECK (column IS NOT NULL)` Replace `NOT NULL`?

In PostgreSQL, a `CHECK (col IS NOT NULL)` condition can be used to reject `NULL`, because `IS NOT NULL` returns `FALSE` when the column is missing. However, **`NOT NULL` expresses this domain constraint accurately and directly**, and is recognized by the DBMS and many introspection tools and ORMs as a column property.

Example:

```sql
-- Clearer and preferred:
full_name TEXT NOT NULL

-- Can block NULL, but not the preferred expression:
-- full_name TEXT CHECK (full_name IS NOT NULL)
```

Do not write `CHECK (full_name <> NULL)`: normal comparison with `NULL` produces `UNKNOWN` and fails to achieve the goal.

## 7. `NOT NULL`, `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY`

Constraints often work together, but do not replace each other.

| Constraint | What Does It Protect? | Automatically Prevents `NULL`? |
| --- | --- | --- |
| `NOT NULL` | Every row must have a value in the column | **Yes** |
| `UNIQUE` | Prevents duplicate values per DBMS rules | **Not necessarily** |
| `PRIMARY KEY` | Uniquely identifies each row | **Yes**, for all components of the key |
| `FOREIGN KEY` | Referenced value (when checked) has a valid target row | **No**, if the FK column allows `NULL` |
| `CHECK` | Value/row must satisfy declared condition | **Not always**, as expression can be `UNKNOWN` |
| `DEFAULT` | Supplies a value when omitted in an applicable operation | **No**, if default or explicit value is still `NULL` |

### Primary Key and `NOT NULL`

```sql
CREATE TABLE course_modules (
    module_id BIGINT PRIMARY KEY,
    module_name TEXT NOT NULL
);
```

`module_id` already cannot be `NULL` because it is a `PRIMARY KEY`, even without explicitly writing `NOT NULL`.

With a composite key:

```sql
CREATE TABLE learner_module_progress (
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    module_id BIGINT NOT NULL REFERENCES course_modules(module_id),
    completed BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (learner_id, module_id)
);
```

`PRIMARY KEY (learner_id, module_id)` already implies both key columns are non-`NULL`; adding `NOT NULL` here makes the intent explicit, without creating a separate type of guarantee.

### `UNIQUE` and Nullable Columns

In the `learners` table, `school_email TEXT UNIQUE` allows missing emails. With PostgreSQL defaults, **multiple learners with `school_email = NULL`** do not violate the unique constraint, while two learners with the same **non-`NULL`** email will conflict.

If email is required when creating a learner, write `school_email TEXT NOT NULL UNIQUE` and validate format according to business rules. If email is only required after a verification phase, represent the rule by state instead of forcing every record in every state to have an email upfront.

**DBMS differences:** SQL Server's standard nullable single-column `UNIQUE` typically allows only one `NULL`; PostgreSQL, MySQL, and SQLite commonly allow multiple `NULL`s, and PostgreSQL 15+ offers `NULLS NOT DISTINCT`. This does not change the meaning of `NOT NULL` but affects optional column design when migrating between systems.

### Nullable Foreign Keys

`enrollments.learner_id` has `NOT NULL REFERENCES learners(learner_id)`: every enrollment must belong to a real learner.

Conversely, in an `employees` table you can declare:

```sql
CREATE TABLE employees (
    employee_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL,
    manager_id BIGINT REFERENCES employees(employee_id)
);
```

An employee without a manager yet is allowed to have `manager_id = NULL`. When a `manager_id` value is present, the foreign key protects the reference to an existing employee. **`NULL` in a foreign key does not mean referencing a row "with a `NULL` primary key".**

If a business rule states every employee must have a manager, a self-referencing `manager_id NOT NULL` creates a problem for the top-most manager; a hierarchy model, roles, or explicit business exception may be needed.

## 8. When Data Is Only Required in a Certain State

For example, a learner is enrolled first and graded later. If you declare:

```sql
-- Unsuitable design if ungraded enrollments are still allowed:
-- grade_percent NUMERIC(5,2) NOT NULL
```

then the application would have to assign a dummy score to create an enrollment. Instead, the `enrollments` table in section 3 keeps `grade_percent` nullable and requires a score **when `status = 'graded'`**:

```sql
CONSTRAINT graded_requires_score
CHECK (status <> 'graded' OR grade_percent IS NOT NULL)
```

Because `status` is `NOT NULL` and only accepts `pending` or `graded`, the condition means:

| `status` | `grade_percent` | Valid? | Reason |
| --- | --- | --- | --- |
| pending | `NULL` | Yes | Not yet graded |
| pending | 75 | Yes | Current example does not forbid draft scores |
| graded | 92.50 | Yes | Graded, has score |
| graded | `NULL` | **No** | Graded but missing score |

**Detail to note:** the rule only says "if graded then must have a score", not "if pending then must not have a score". If the business wants the two states to be mutually exclusive, a stronger constraint must be written:

```sql
-- Alternative option, applied when explicitly required by business rules:
CHECK (
    (status = 'pending' AND grade_percent IS NULL)
    OR
    (status = 'graded' AND grade_percent IS NOT NULL)
)
```

Do not apply the stronger option arbitrarily if the system needs to save draft grades in the `pending` state.

### 8.1. Valid State Transition in One Statement

If you want to mark enrollment 501 as graded with a score of 88:

```sql
UPDATE enrollments
SET status = 'graded',
    grade_percent = 88.00
WHERE enrollment_id = 501;
```

The statement updates both columns simultaneously so the resulting row state satisfies `CHECK`.

If you run:

```sql
-- Invalid: switching to graded without a score.
-- UPDATE enrollments
-- SET status = 'graded'
-- WHERE enrollment_id = 501;
```

the constraint rejects it. Because the data rule is protected by the DBMS, there is no need to accept a temporary "graded without a score" state in the table.

This is the difference between an **always-mandatory single-column constraint** (`NOT NULL`) and a **multi-column conditional constraint** (`CHECK`). When conditions span multiple tables, model changes, transactions, or additional mechanisms may be needed; a simple `CHECK` is not the only option.

## 9. SQL `NULL` in Queries and Statistics

`NOT NULL` directly affects how applications write `SELECT` queries and interpret data.

### 9.1. Use `IS NULL` Instead of `= NULL`

```sql
-- Correct: find learners who have not provided an email.
SELECT learner_id, full_name
FROM learners
WHERE school_email IS NULL
ORDER BY learner_id;

-- Semantically wrong: fails to find rows missing an email.
-- SELECT learner_id FROM learners WHERE school_email = NULL;
```

`= NULL` produces `UNKNOWN` using regular comparison; `WHERE` only keeps rows where the condition evaluates to `TRUE`.

### 9.2. `COUNT(*)` Differs from `COUNT(column)`

Suppose the `learners` table has the four learners added in sections 3 and 5: An, Bình, Chi, Dũng. Only Bình has an email.

```sql
SELECT
    COUNT(*) AS total_learners,
    COUNT(school_email) AS learners_with_email
FROM learners;
```

The result is **4** and **1** for the sample data. `COUNT(*)` counts all rows, whereas `COUNT(school_email)` only counts rows where email is **non-`NULL`**.

To find the number of rows missing an email:

```sql
SELECT COUNT(*) AS missing_email
FROM learners
WHERE school_email IS NULL;
```

The result is **3**. For a column declared `NOT NULL` with valid data, `COUNT(column)` is semantically equal to `COUNT(*)`, though execution plans and costs may differ; do not rely on such counts to replace constraint checking.

### 9.3. `COALESCE` Is for Display, Not Fixing Source Data

```sql
SELECT
    learner_id,
    COALESCE(school_email, '(not provided)') AS email_display
FROM learners
ORDER BY learner_id;
```

`COALESCE` returns the first non-`NULL` value. It can help display information, but **does not turn the `school_email` column in the table into `NOT NULL`** and does not write the display string into the table.

You should not store `'(not provided)'` in the email column to "solve" `NULL`, because it is a dummy value and can distort statistics or unique constraints.

## 10. Constraints and Application-Layer Validation Complement Each Other

A form may show an asterisk * for mandatory fields, mark `required` in HTML, or define required fields in an API schema. Those checks improve user experience and provide early error feedback, but do not protect the whole system if data also arrives from import jobs, partner integrations, maintenance scripts, or other write paths.

```mermaid
flowchart TD
    UI["Form / API receives data"] --> V["UX validation:<br/>missing fields, length, format"]
    V --> APP["Application builds parameterized SQL operation"]
    APP --> DB["DBMS executes statement"]
    DB --> NN["NOT NULL: required columns have values"]
    DB --> CK["CHECK / UNIQUE / FOREIGN KEY"]
    NN --> RESULT["Accept row or report error"]
    CK --> RESULT
    RESULT --> RESP["Application handles result and responds"]
```

Reasonable division of responsibilities:

- **UI:** clearly indicate which fields must be entered, display understandable errors, and optionally perform preliminary empty-string and format checks.
- **API/Application:** validate business rules, distinguish omitted fields from explicit `NULL`, normalize data according to rules, and use parameterized SQL.
- **DBMS:** enforce `NOT NULL`, keys, `UNIQUE`, `CHECK`, `FOREIGN KEY` across all write paths; maintain statement atomicity and transactions per product mechanisms.
- **Observability/Operations:** monitor constraint errors, identify error-producing write sources, and manage schema and historical data changes.

### 10.1. Missing Property in JSON/API vs. Sending `null`

A learner-creation API may receive two payloads:

```json
{
  "learner_id": 3,
  "full_name": "Chi"
}
```

```json
{
  "learner_id": 3,
  "full_name": "Chi",
  "active": null
}
```

If the server maps the first payload to an `INSERT` statement **omitting the `active` column**, `DEFAULT TRUE` can apply. If it maps the second payload to `active = NULL`, `NOT NULL` rejects it. **JSON `null`, omitted fields, and SQL `NULL` must be handled explicitly at the translation layer**; they do not always behave the same way.

Some ORMs have specific behaviors when `undefined`, `null`, or object default values are sent to the DBMS. Do not guess: inspect the generated SQL and write test cases covering omitted fields, `null`, and valid values.

### 10.2. Value Present but Inaccurate

`NOT NULL` still permits strings like `'Unknown'`, `'N/A'`, or `'---'` because these are non-`NULL` values. If an API sends business-invalid data, the constraint cannot infer what is a "dummy value". It is better to design the model properly: allow `NULL` when information is genuinely unavailable, or add a status explaining the reason it is missing.

For example, a school email might not exist yet; forcing `NOT NULL` by storing `'no-email@example.test'` for everyone breaks both `UNIQUE` rules and data meaning.

## 11. Adding `NOT NULL` to a Table with Existing Data

At initial launch, an attribute might be optional. Later, business processes require every learner to have a school email. If the column currently contains `NULL`, you cannot simply alter the schema and ignore existing data.

### 11.1. Check Before Altering

```sql
SELECT
    COUNT(*) AS all_learners,
    COUNT(*) FILTER (WHERE school_email IS NULL) AS missing_email
FROM learners;
```

`FILTER` on aggregates is syntax supported by PostgreSQL. If `missing_email > 0`, applying `ALTER COLUMN ... SET NOT NULL` will fail because existing data violates it.

You should also inspect values that look empty even though they are not `NULL`:

```sql
SELECT learner_id, full_name, school_email
FROM learners
WHERE school_email IS NULL
   OR btrim(school_email) = ''
ORDER BY learner_id;
```

`NULL` and empty strings are two distinct cases; a new rule requiring "a real email" may need to check both, depending on the DBMS and business rules.

### 11.2. Phased Migration Workflow

A business-safe process:

1. **Finalize requirements:** as of when is email mandatory? Are there historical records or exception account types?
2. **Update write paths:** API/application starts requiring valid emails for applicable cases, preventing new missing data.
3. **Identify legacy data:** count `NULL` rows, blank values, malformed data, and duplicates after normalization.
4. **Backfill substantiated values:** collect real emails or transition records to a state/model allowed to omit them. Do not fabricate emails just to pass `NOT NULL`.
5. **Run DBMS migration:** only once data satisfies the new invariant, add `NOT NULL`.
6. **Verify and monitor:** test create/update operations, monitor errors, and confirm all write channels enforce the new rule.

The example below **assumes verification** that `an@example.test` belongs to learner 1, and learners 3 and 4 also provided real emails beforehand. It illustrates syntax, not a license to invent fake emails:

```sql
BEGIN;

-- Use only verified emails.
UPDATE learners SET school_email = 'an@example.test'
WHERE learner_id = 1;
UPDATE learners SET school_email = 'chi@example.test'
WHERE learner_id = 3;
UPDATE learners SET school_email = 'dung@example.test'
WHERE learner_id = 4;

-- Once no NULL rows remain, NOT NULL can be enabled.
ALTER TABLE learners
    ALTER COLUMN school_email SET NOT NULL;

COMMIT;
```

If even one row still has `school_email IS NULL`, the `ALTER TABLE` statement in PostgreSQL fails. On large tables, altering constraints may require locks and/or scanning to verify data, impacting deployment time; test on production-like volumes and plan changes and rollback capabilities. Do not assume all DBMSs share the same syntax or locking behavior.

**Design lesson:** adding `NOT NULL` changes the **data contract** between the application and the database. Migration is not just editing one line of DDL; historical data and active write paths must be handled.

### 11.3. Dropping `NOT NULL` When Rules Change

PostgreSQL allows:

```sql
ALTER TABLE learners
    ALTER COLUMN school_email DROP NOT NULL;
```

This statement makes the column allow `NULL` again; it does not automatically drop `UNIQUE` or other separate constraints. During exercises, use this only when reverting to the original model; do not alter production data contracts without aligning with dependent systems.

## 12. Designing Mandatory Levels to Fit the Data Lifecycle

There are three common requirement patterns:

| Pattern | Example | Appropriate Protection |
| --- | --- | --- |
| **Always mandatory** | ID, meaningful name, row creation timestamp | `PRIMARY KEY` / `NOT NULL`; add `CHECK`/`DEFAULT` when needed |
| **Permanently optional** | Secondary email, second phone number, notes | Nullable, define meaning of `NULL`, validate when present |
| **State-dependent mandatory** | Delivery date when delivered, score when graded | Nullable plus state-based constraint, or separate event table |

Order delivery example:

```sql
CREATE TABLE deliveries (
    delivery_id BIGINT PRIMARY KEY,
    status TEXT NOT NULL
           CHECK (status IN ('pending', 'delivered')),
    delivered_at TIMESTAMPTZ,
    CONSTRAINT delivered_needs_timestamp
        CHECK (status <> 'delivered' OR delivered_at IS NOT NULL)
);
```

When `status = 'pending'`, `delivered_at` can be `NULL`. When `status = 'delivered'`, a timestamp must be present. A stronger rule could forbid `delivered_at` in the `pending` state if that is an actual requirement.

Do not use a dummy date like `1900-01-01` to "satisfy" `NOT NULL` before an order is delivered. Dummy dates leak into delivery-time reports, statistics, and data warehouses, producing corrupted metrics that queries fail to recognize.

## 13. `NOT NULL` in Normalization, Transactions, and Operations

### 13.1. Relationship to the Relational Model and Normalization

In the relational model, each table describes an entity/event type and each column describes an attribute. The `NOT NULL` constraint helps express **attribute mandatory presence**, but does not solve every schema design problem alone.

For example, `enrollments` should keep `learner_id` as a mandatory foreign key rather than duplicating the learner's name. If the name is needed, queries can `JOIN` with `learners`. This reduces data duplication and ensures changing a learner's name does not require updating every enrollment.

Conversely, an attribute that only applies to a few subtypes might not suit `NOT NULL` on a general table. You can split out a detail table with a foreign key or store flexible attributes depending on query and constraint needs. Rules for choosing tables, data types, and mandatory conditions must start from business meaning.

### 13.2. Relationship to Transactions and Concurrency

If two processes modify the same row simultaneously, `NOT NULL` still protects the non-`NULL` rule on the constrained column. However, it **does not** protect invariants spanning multiple rows or multiple steps.

For example, updating stock quantity requires non-negativity, conditional updates, and transactions:

```sql
-- Illustrated on a separately designed inventory table.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 10
  AND stock_qty >= 1
RETURNING product_id, stock_qty;
```

This statement assumes an `inventory` table and appropriate constraints already exist in the application; it **does not run on the learner tables in this lesson**. `NOT NULL` on `stock_qty` only blocks missing values; it does not ensure non-negative quantities or prevent two buyers from purchasing the last item. That requires `CHECK`, conditional updates, inspecting the returned row count, and proper transactions.

### 13.3. Relationship to Indexes and Queries

If a column is guaranteed non-`NULL`, the DBMS optimizer can leverage that constraint information for certain query transformations and estimations. However, you should not claim "adding `NOT NULL` always makes queries faster".

Indexes must be chosen based on actual filter, `JOIN`, and `ORDER BY` patterns; `NOT NULL` serves integrity, not as an automatic index substitute. When tuning performance, inspect `EXPLAIN`/equivalent tools and measure on appropriately sized data.

### 13.4. Relationship to Data Warehouses

In ETL/ELT pipelines, a field declared `NOT NULL` at the source does not mean all staging and analytical tables have already validated data types, ingestion errors, or missing mappings. When combining multiple sources, you must distinguish values that have not arrived yet, values that do not apply, and data quality errors.

For example, if a data warehouse requires `event_date` to always be present, a policy is needed for event rows missing timestamps: reject them, route to an error table, or fix using reliable source data. Assigning the current date to every event missing a timestamp creates inaccurate reports. Source constraints help, but do not replace end-to-end pipeline quality checks.

## 14. Common Misconceptions

| Misconception | Accurate Explanation |
| --- | --- |
| "`NOT NULL` forces users to type a value." | The DBMS only checks that the column does not contain SQL `NULL`; `DEFAULT` or identity can generate values. |
| "`NOT NULL` guarantees text is non-empty." | `''` or `'   '` can still be valid; business-specific `CHECK`/validation is needed. |
| "`0` and `FALSE` are treated as missing." | These are meaningful values, distinct from `NULL`. |
| "With `DEFAULT`, sending `NULL` gets replaced by the default." | Explicit `NULL` normally does not trigger `DEFAULT`; if the column is `NOT NULL`, it is rejected. |
| "`CHECK (quantity > 0)` automatically forbids `NULL`." | `CHECK` can accept `UNKNOWN`; `NOT NULL` is needed if quantity is mandatory. |
| "A primary key needs `NOT NULL` added to ensure identification." | `PRIMARY KEY` already requires key columns to be non-`NULL`. |
| "`UNIQUE` makes email mandatory." | `UNIQUE` controls uniqueness, and does not forbid `NULL` by default across all systems. |
| "Foreign keys are always mandatory." | A nullable FK can represent an unlinked state; add `NOT NULL` when every row must have a reference. |
| "If a column is optional at first, it can never become mandatory later." | Migration is possible, but real data cleanup/backfilling and application coordination are needed before setting `NOT NULL`. |
| "Setting `NOT NULL` on every column is the safest design." | Attributes that appear only in certain states or subtypes may need to be nullable or modeled differently. |
| "A row not violating `NOT NULL` means business logic is valid." | Domain rules, relationships, uniqueness, and transactions still need validation. |
| "The client already validated the form, so the DBMS doesn't need constraints." | Multiple write paths bypass forms; DBMS constraints protect the shared storage point. |

## 15. Scenario-Based Practice

The exercises below are based on the `cohorts`, `learners`, and `enrollments` tables created in section 3, and sample data in sections 3 and 5. Run them in a dedicated learning database to avoid name collisions and affecting real data.

### Exercise 1 — Identify Forbidden Values

Predict the outcome of each statement:

```sql
-- Statement A: creates a valid row.
INSERT INTO learners (learner_id, full_name, active)
VALUES (6, 'Hòa', FALSE);

-- Statement B: invalid because full_name is NULL.
-- INSERT INTO learners (learner_id, full_name)
-- VALUES (7, NULL);

-- Statement C: invalid because name is all spaces.
-- INSERT INTO learners (learner_id, full_name)
-- VALUES (8, '   ');

-- Statement D: invalid because active is explicitly NULL.
-- INSERT INTO learners (learner_id, full_name, active)
-- VALUES (9, 'Lan', NULL);
```

**Suggested answer:** A succeeds because `FALSE` is not `NULL`. B is rejected by `NOT NULL`. C is rejected by `CHECK (btrim(full_name) <> '')` even though the name is non-`NULL`. D is rejected by `active NOT NULL`, even though the column has `DEFAULT TRUE`.

### Exercise 2 — Compare Omitting a Column vs. Sending `NULL`

Are these two statements equivalent?

```sql
-- Statement 1: uses default.
INSERT INTO learners (learner_id, full_name)
VALUES (10, 'Mai');

-- Statement 2: sends explicit NULL.
-- INSERT INTO learners (learner_id, full_name, active)
-- VALUES (11, 'Nam', NULL);
```

**Answer:** Different. Statement 1 uses `DEFAULT TRUE` for `active`; Statement 2 does not use the default and is rejected.

### Exercise 3 — Is `CHECK` Enough?

Create:

```sql
CREATE TABLE practice_scores (
    row_id BIGINT PRIMARY KEY,
    score INTEGER CHECK (score BETWEEN 0 AND 100)
);

INSERT INTO practice_scores VALUES
    (1, 70),
    (2, NULL);
```

Are both rows valid? To require every row to have a score from 0–100, what constraint must be added?

**Answer:** Both are valid in PostgreSQL; update to `score INTEGER NOT NULL CHECK (score BETWEEN 0 AND 100)`.

### Exercise 4 — State-Dependent Mandatory Constraint

Using the `enrollments` table with row `501` currently `pending` and without a score:

```sql
-- Valid:
UPDATE enrollments
SET status = 'graded',
    grade_percent = 88
WHERE enrollment_id = 501;

-- Invalid if trying to remove score while status remains graded:
-- UPDATE enrollments
-- SET grade_percent = NULL
-- WHERE enrollment_id = 501;
```

Why is the second statement rejected even though `grade_percent` does not have `NOT NULL`?

**Answer:** `CHECK (status <> 'graded' OR grade_percent IS NOT NULL)` requires a score when the status is `graded`.

### Exercise 5 — Primary Key, Unique, and Foreign Key

Is inserting an enrollment with `learner_id = NULL` valid? What if `learner_id = 9999` when no learner 9999 exists? What if two learners both lack an email?

**Answer:** `learner_id = NULL` is rejected by `NOT NULL`; referencing nonexistent 9999 is rejected by the FK; multiple `NULL` emails are valid under PostgreSQL's default `UNIQUE`. These three outcomes correspond to three different rules.

### Exercise 6 — Migration Plan

Suppose the organization decides email is mandatory for active learners, while inactive learners may still lack an email.

Should `school_email NOT NULL` be placed on **the whole table**? Propose a `CHECK` based on the `active` column and a workflow for handling existing data.

**Hint:** if the rule is "if `active = TRUE` then email must be present", you can use:

```sql
ALTER TABLE learners
ADD CONSTRAINT active_requires_email
CHECK (NOT active OR school_email IS NOT NULL);
```

**Note:** this command only succeeds when all existing rows satisfy the constraint; the sample data has a learner with `active = TRUE` and `school_email = NULL`, so data or status must first be adjusted per business rules. Because `active` has `NOT NULL`, the expression `NOT active OR school_email IS NOT NULL` will not fall into `UNKNOWN` due to a missing `active`. Recommend not forcing inactive learners to have an email.

### Exercise 7 — Distinguish Blank Data vs. Dummy Values

If a learner's name is `''`, `'   '`, `'Unknown'`, and `NULL`, which condition filters out each case? What should be done if business rules forbid dummy names?

**Hint:** `NOT NULL` blocks `NULL`; `CHECK (btrim(full_name) <> '')` blocks empty/whitespace-only strings; values like `'Unknown'` require dedicated business rules/validation or a different data model if the name is genuinely missing.

### Exercise 8 — Designing Your Own Table

A scheduling API has an appointments table with `appointment_id`, `customer_id`, `scheduled_at`, `cancelled_at`, `status`, `notes`. Decide which columns are mandatory, which are nullable, and which conditions depend on status. Also specify appropriate FK/UNIQUE constraints.

**Criteria:** do not force `cancelled_at NOT NULL` for active appointments; a cancelled appointment should typically have a cancellation timestamp per business rules. `customer_id` needs an FK and can be `NOT NULL` if every appointment must have a customer. `notes` is usually optional.

## 16. Checklist Before Declaring `NOT NULL`

Before finalizing a schema or changing a nullable column to mandatory, confirm:

- [ ] Must the value genuinely exist **in every row and every applicable state**?
- [ ] If information is not yet available, is there a valid business state or a different table model that should be used?
- [ ] Does the column need `DEFAULT` or an auto-generated value? Does the default value make business sense?
- [ ] Do you also need to block empty strings, whitespace, negative numbers, invalid formats, or dummy values alongside `NULL`?
- [ ] Are `PRIMARY KEY`, `UNIQUE`, or `FOREIGN KEY` needed to further protect uniqueness and relationships?
- [ ] When adding the constraint to an existing table, have `NULL` rows, invalid data, and active write paths been addressed?
- [ ] Have you tested `INSERT` omitting the column, sending `NULL`, `UPDATE` setting `NULL`, and transaction behavior on error?
- [ ] Have you tested against the actual DBMS in use, including differences in empty strings, constraints, and migration syntax?

## 17. Summary

**`NOT NULL` is a guarantee that a mandatory column holds a non-`NULL` SQL value in every stored row.** It protects minimum data completeness in the DBMS, even when multiple applications and write paths exist. However, "having a value" does not mean "having valid meaning": empty strings, spaces, and dummy values require separate rules.

A responsible design coordinates:

1. **`NOT NULL`** for attributes that are always mandatory.
2. **`DEFAULT` or identity** when values can be validly generated without direct user input.
3. **`CHECK` and type validation** for domain conditions or state-dependent requirements.
4. **`PRIMARY KEY`, `UNIQUE`, and `FOREIGN KEY`** for identification, uniqueness, and links.
5. **Transactions, validation, and migrations** to maintain invariants across concurrent updates and changing requirements.

The most important question is not "should all columns be set to `NOT NULL`?", but rather **"in which records and at which business moments is this attribute required to exist, and what combination of rules is sufficient to protect valid data?"**. Answering that question enables a database design that is both rigorous and faithful to reality.

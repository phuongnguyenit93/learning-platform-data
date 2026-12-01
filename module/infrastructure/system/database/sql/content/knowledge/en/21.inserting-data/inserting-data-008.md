# Handling Constraint Errors and Statement Atomicity

When inserting data into a database, an `INSERT` statement can be rejected for many reasons: the record key already exists, a required column receives `NULL`, a foreign key references a non-existent record, or a value fails a `CHECK` condition. Understanding **constraint violations** does more than fix a single SQL query—it shapes how you design data-entry features, APIs, bulk-loading jobs, and error recovery.

A very common question is:

> “If an `INSERT` has 100 rows and row 80 fails, are the first 79 rows already saved?”

In **PostgreSQL**, for a standard `INSERT` statement, the answer is **no**: when an error causes the statement to fail, data modifications for the **entire statement** are rolled back. That is **statement atomicity**. However, that **does not mean** a sequence of multiple `INSERT` statements automatically rolls back together, nor does it mean external side effects outside the database can be undone.

This lesson belongs to the **Inserting Data** chapter of the **Database SQL** module. Examples run in **PostgreSQL** and focus on:

1. Recognizing `PRIMARY KEY`, `UNIQUE`, `NOT NULL`, `CHECK`, and `FOREIGN KEY` errors.
2. Distinguishing **a single multi-row statement**, **multiple statements**, **transactions**, and **`SAVEPOINT`s**.
3. Knowing when to use `ON CONFLICT DO NOTHING`/`DO UPDATE` versus fixing source data.
4. Designing safe ingestion workflows without silently swallowing errors, leaving half-written records, or misreporting success.

## 1. Constraints Are the Final Safeguard for Data Integrity

An employees table might carry these business rules:

- Each employee has **one unique ID**.
- Contact email is **required** and **unique**.
- Each employee must belong to a declared department.
- Salary cannot be negative.
- Status must belong to an allowed list of values.

We can encode them directly in the schema using constraints:

| Constraint | Question Guarded | Example |
|---|---|---|
| `PRIMARY KEY` | Does each record have a unique identifier? | `employee_id` |
| `UNIQUE` | Are unique values duplicated? | `email` |
| `NOT NULL` | Is a required value missing? | `email`, `department_id` |
| `CHECK` | Does the value satisfy a logical condition? | `salary >= 0` |
| `FOREIGN KEY` | Does the referenced value exist in the parent table? | `department_id` |

Constraints are not mere “suggestions” for UI forms. The DBMS enforces them at defined moments and **rejects the statement** whenever data violates them.

### 1.1. Why Are Constraints Needed Even If the Application Validates?

Application validation helps give users friendly feedback. Yet data can still arrive from:

- Direct SQL scripts.
- ETL jobs loading CSV files.
- Other applications sharing the same database.
- Concurrent processes writing simultaneously.
- Stale payloads or APIs called out of expected order.

An application check like “does this email already exist?” cannot stop **two concurrent requests** from claiming the same available email. A database `UNIQUE` constraint is what preserves uniqueness under concurrent writes.

> **Principle:** validate in the application to help users; enforce constraints in the database to protect data invariants even when a write path skips checks.

## 2. PostgreSQL Practice Dataset

We use two temporary tables: `constraint_lab_departments` as the department directory, and `constraint_lab_employees` for employees, one row per employee.

### 2.1. Create Tables and Constraints

```sql
CREATE TEMP TABLE constraint_lab_departments (
    department_id INTEGER PRIMARY KEY,
    department_name TEXT NOT NULL UNIQUE
);

CREATE TEMP TABLE constraint_lab_employees (
    employee_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    department_id INTEGER NOT NULL,
    salary NUMERIC(12, 2) NOT NULL,
    employment_status TEXT NOT NULL DEFAULT 'ACTIVE',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_lab_employee_department
        FOREIGN KEY (department_id)
        REFERENCES constraint_lab_departments(department_id),

    CONSTRAINT ck_lab_employee_salary
        CHECK (salary >= 0),

    CONSTRAINT ck_lab_employee_status
        CHECK (employment_status IN ('ACTIVE', 'PAUSED'))
);
```

`TEXT`, `NUMERIC`, `TIMESTAMPTZ`, `CURRENT_TIMESTAMP`, and this constraint syntax fit PostgreSQL. In other DBMSs, type names and timestamp syntax may differ.

### 2.2. Seed Valid Initial Data

```sql
INSERT INTO constraint_lab_departments
    (department_id, department_name)
VALUES
    (10, 'Engineering'),
    (20, 'Sales');

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (1, 'an@example.test',   10, 1500.00),
    (2, 'binh@example.test', 20, 1200.00);

SELECT
    employee_id, email, department_id,
    salary, employment_status
FROM constraint_lab_employees
ORDER BY employee_id;
```

Initial state:

| employee_id | email | department_id | salary | employment_status |
|---:|---|---:|---:|---|
| 1 | an@example.test | 10 | 1500.00 | ACTIVE |
| 2 | binh@example.test | 20 | 1200.00 | ACTIVE |

Because `employment_status` and `created_at` were omitted, PostgreSQL applied their declared **`DEFAULT`** values.

**How to practice error examples:** the SQL snippets in upcoming sections **intentionally trigger errors**. Run **each block separately**, inspect the error code, and proceed—do not paste all error statements into one open transaction. If you ran `BEGIN` and hit an error, run `ROLLBACK` or `ROLLBACK TO SAVEPOINT` before continuing. Successful examples alter temporary data; to reset to the initial two-employee state shown above, open a fresh session and re-run the table-creation and seed blocks.

## 3. `PRIMARY KEY` Errors: Duplicate Identifiers

`employee_id` is the primary key, so each value can belong to only **one row**:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (1, 'chi@example.test', 10, 1800.00);
```

In the initial data, `employee_id = 1` already belongs to An. PostgreSQL reports an error like:

```text
ERROR: duplicate key value violates unique constraint
DETAIL: Key (employee_id)=(1) already exists.
SQLSTATE: 23505
```

The actual message may include PostgreSQL's generated constraint/index name; do not depend on exact wording. **`SQLSTATE 23505`** is the structured signal applications use to detect a **unique violation**.

### 3.1. How Does `PRIMARY KEY` Differ from `UNIQUE`?

In PostgreSQL, a primary key enforces both **uniqueness** and **non-`NULL`**. A table can have at most **one primary key**, whereas it can have multiple `UNIQUE` constraints.

In our example:

```sql
employee_id INTEGER PRIMARY KEY,
email TEXT NOT NULL UNIQUE
```

both columns are unique, yet `employee_id` is each employee's official identifier. Duplicating either column raises error `23505`.

### 3.2. Composite Primary Keys

In a course enrollment table, the identifier might be **a pair**:

```sql
CREATE TEMP TABLE constraint_lab_enrollments (
    student_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id)
);
```

One student can take many courses, and one course can hold many students, yet **the same `(student_id, course_id)` pair cannot be inserted twice**.

```sql
INSERT INTO constraint_lab_enrollments (student_id, course_id)
VALUES (100, 500), (100, 501);   -- Valid.

INSERT INTO constraint_lab_enrollments (student_id, course_id)
VALUES (100, 500);               -- Duplicate pair, error 23505.
```

Do not confuse a composite key with two separate `UNIQUE` constraints: `UNIQUE(student_id, course_id)` lets one `student_id` appear across multiple `course_id`s; a standalone `UNIQUE(student_id)` does not.

## 4. `UNIQUE` Errors: Duplicate Email or Business Key

Unlike employee ID, `email` is a business key required to be unique:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (3, 'an@example.test', 10, 1700.00);
```

ID 3 does not exist yet, yet the email is already taken by employee 1. The statement fails with **`SQLSTATE 23505`**, this time violating `UNIQUE(email)`.

### 4.1. One Error Code Can Map to Multiple Constraints

Code `23505` alone does not tell you **which column** collided. Applications should inspect structured diagnostic metadata such as **constraint name** (when exposed by the driver), rather than parsing English message substrings to choose user messages.

Example:

- Duplicate `employee_id`: “Employee ID already exists.”
- Duplicate `email`: “This email is already registered.”

In production applications, never dump raw database error messages, internal values, or sensitive keys directly to end users.

### 4.2. `UNIQUE` and `NULL`

Under PostgreSQL's standard default behavior, a `UNIQUE` constraint allows **multiple `NULL` values**, because `NULL`s are not considered equal by default. In our lesson table, `email TEXT NOT NULL UNIQUE` **disallows `NULL`**, closing that loophole.

Recent PostgreSQL versions add `NULLS NOT DISTINCT` when `NULL` values should be treated as duplicates in a unique constraint. Support and syntax vary across DBMSs. When a column must be both present and unique, the clearest pattern remains **`NOT NULL` combined with `UNIQUE`**.

### 4.3. Normalize Keys Before Enforcing Uniqueness

`an@example.test` and `AN@example.test` may compare as different or identical depending on data type, collation, and system rules. Never assume `UNIQUE(email)` is automatically case-insensitive.

If business rules treat normalized emails as identical, define an explicit **normalization function**, expression index, or constraint, plus clear display rules. That does not alter statement atomicity: violating the unique constraint still fails the statement.

## 5. `NOT NULL` Errors: Missing Required Values

Example intentionally supplying `NULL` for email:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (4, NULL, 10, 1300.00);
```

PostgreSQL rejects it because `email` is declared `NOT NULL`:

```text
SQLSTATE: 23502  -- not_null_violation
```

### 5.1. Omitting a Column vs. Passing `NULL`

Given:

```sql
employment_status TEXT NOT NULL DEFAULT 'ACTIVE'
```

these two statements are **not equivalent**:

```sql
-- Omit the column: DBMS applies DEFAULT 'ACTIVE'.
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (5, 'hoa@example.test', 10, 1400.00);
```

```sql
-- Explicitly pass NULL: violates NOT NULL.
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary, employment_status)
VALUES
    (6, 'giang@example.test', 10, 1400.00, NULL);
```

To request the default inside a `VALUES` list, PostgreSQL allows:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary, employment_status)
VALUES
    (7, 'huy@example.test', 10, 1400.00, DEFAULT);
```

**Practice note:** the inserts for employees 5 and 7 are **valid** examples and will add rows to your temp table if executed. They illustrate `DEFAULT` and are not part of the initial state containing only employees 1 and 2.

### 5.2. `DEFAULT` Can Also Be Invalid

`DEFAULT` does not bypass constraints. If a `DEFAULT` evaluates to something violating `CHECK`, `FOREIGN KEY`, or another rule, the insert fails. The final row values after defaults apply must still satisfy every constraint.

## 6. `CHECK` Errors: Data Fails an Expression

The schema declares:

```sql
CONSTRAINT ck_lab_employee_salary CHECK (salary >= 0)
```

Example:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (8, 'khanh@example.test', 10, -5.00);
```

With negative salary, `salary >= 0` evaluates to `FALSE` and PostgreSQL raises:

```text
SQLSTATE: 23514  -- check_violation
```

The status check can fail too:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary, employment_status)
VALUES
    (9, 'lan@example.test', 20, 2000.00, 'UNKNOWN');
-- 'UNKNOWN' is not in ('ACTIVE', 'PAUSED'), CHECK error.
```

### 6.1. The `CHECK` Trap with `NULL`

In PostgreSQL, `CHECK` rejects a row only when the condition evaluates to **`FALSE`**. If it evaluates to **`TRUE`** or **`UNKNOWN`**, `CHECK` alone accepts the row.

```sql
CREATE TEMP TABLE constraint_lab_check_demo (
    amount NUMERIC CHECK (amount > 0)
);

INSERT INTO constraint_lab_check_demo (amount)
VALUES (NULL);
-- Accepted by CHECK in this example.
```

Because `NULL > 0` yields `UNKNOWN`, `CHECK(amount > 0)` **does not require `amount` to be present**. If business rules require both:

```sql
amount NUMERIC NOT NULL CHECK (amount > 0)
```

`NOT NULL` forbids missing values; `CHECK` enforces the valid domain.

### 6.2. `CHECK` Is Not Suited for Cross-Table Rules

A rule like “this department must exist” requires a **`FOREIGN KEY`**, not an arbitrary `CHECK` querying another table. In PostgreSQL, `CHECK` constraints are not designed to reference other rows/tables to maintain time-varying invariants. Pick the right constraint type so the DBMS enforces it safely under concurrency.

## 7. `FOREIGN KEY` Errors: Non-Existent Reference

`constraint_lab_employees.department_id` must point to `constraint_lab_departments.department_id`.

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (10, 'minh@example.test', 999, 1500.00);
```

There is no department 999, so PostgreSQL raises:

```text
SQLSTATE: 23503  -- foreign_key_violation
```

### 7.1. Foreign Keys Protect Both Inserts and Related Updates/Deletes

During `INSERT`, FK errors arise when a **child row** references a non-existent parent key. Yet an FK also prevents **deleting or altering a parent key** while child rows still point to it, depending on `ON DELETE` and `ON UPDATE` actions.

Example:

```sql
DELETE FROM constraint_lab_departments
WHERE department_id = 10;
```

If employees belong to department 10 and no cascade rule applies, deleting that department is rejected. That is the exact same **referential integrity** safeguard, even though this lesson focuses on inserting data.

### 7.2. Never Fix FK Errors by Inventing “Ghost” Parent Records

If source data contains a non-existent `department_id = 999`, a dangerous workaround is automatically inserting department 999 named “Unknown” without business authorization. That lets `INSERT` pass the FK while polluting reference data.

Better approaches:

- Verify the department code with the data source.
- Load **valid parent reference tables** before loading employees.
- Quarantine failed rows for operator correction.
- If “unassigned department” is a real business state, design the schema intentionally (e.g., nullable FK or a formally managed `UNASSIGNED` department).

### 7.3. When Are Constraints Checked?

By default in PostgreSQL, standard constraints are checked **immediately according to their constraint-checking rules**. Certain types such as `FOREIGN KEY`, `UNIQUE`, `PRIMARY KEY`, and `EXCLUDE` can be declared **`DEFERRABLE`** to defer checking by design; PostgreSQL `NOT NULL` and `CHECK` constraints are not deferred like foreign keys.

Therefore, “an `INSERT` statement finished without error” is not always proof that every constraint **deferred until `COMMIT`** will pass. Section 14 illustrates this.

## 8. Statement Atomicity of a **Multi-Row `INSERT`**

This is the core of the lesson.

Suppose the table holds employees 1 and 2 from the seed data. We try to insert **two employees in a single SQL statement**:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (11, 'oanh@example.test', 10, 1800.00),  -- Valid.
    (12, 'phuc@example.test', 20, -10.00);   -- Fails CHECK.
```

Employee 11 is valid, while employee 12 has a negative salary. When this statement fails `CHECK`, PostgreSQL **does not keep employee 11**. All modifications made by the `INSERT` statement are undone.

Checking right after the failed command **in normal autocommit mode** (not inside an aborted transaction):

```sql
SELECT employee_id, email
FROM constraint_lab_employees
WHERE employee_id IN (11, 12)
ORDER BY employee_id;
-- Zero rows returned.
```

### 8.1. “All or Nothing” Applies Per **SQL Statement**

```text
One INSERT proposing 2 rows
          │
          ├── Row 11 → valid
          │
          └── Row 12 → CHECK fails
                        │
                        ▼
             Entire INSERT fails
                        │
                        ▼
           Neither row 11 nor 12 is saved
```

There is no default mode that “inserts valid rows first, keeps them, and errors only on the remaining rows.”

In principle, the same holds for:

```sql
INSERT INTO target_table (...)
SELECT ...
FROM source_table;
```

If one source row causes `INSERT ... SELECT` to fail, **not only that single source row** is rejected—the statement never partially commits the valid subset.

### 8.2. Internal Collisions Inside a Single Multi-Row Statement

Rows do not even have to collide with pre-existing data: **two new rows** can collide with each other:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (13, 'duplicate@example.test', 10, 1600),
    (14, 'duplicate@example.test', 20, 1700);
-- Violates UNIQUE(email); the entire INSERT fails.
```

What matters is that the **final post-statement state** satisfies all constraints. With two duplicate emails in a plain `INSERT`, there is no rule saying “keep the first row and ignore the second.”

### 8.3. Not All Statement Failures Are Constraint Errors

An `INSERT` can also fail due to:

- Invalid type casts, e.g., non-numeric text cast to a number.
- Runtime expression errors, such as division by zero.
- Exceptions raised by user-defined functions.
- Errors thrown inside triggers.
- System/execution errors mid-statement.

PostgreSQL statement atomicity is not limited to SQLSTATE class `23` constraint codes. Regardless of cause, when a statement aborts, its transactional data changes are discarded.

### 8.4. “Rows Processed” Is Not “Rows Saved”

The executor may evaluate expressions, check earlier rows, or invoke functions before hitting an error on a later row. That **never means** those earlier rows were **committed** or survive the failed statement.

Never assume from `VALUES` order that the leading portion of a failed statement was persisted.

## 9. Statement Atomicity vs. **Transaction** Atomicity

Distinguish three levels:

| Level | Example | Key Rule |
|---|---|---|
| **Single statement** | One `INSERT ... VALUES (...), (...)` | On failure, no partial rows are kept in standard inserts |
| **Single transaction** | `BEGIN; INSERT ...; INSERT ...; COMMIT;` | Multiple statements commit or roll back as one unit |
| **Application workflow** | Read file, call API, insert DB, send email | Not automatically atomic just because SQL or a transaction ran |

### 9.1. Two Separate `INSERT`s Under Autocommit

Suppose your SQL client has **autocommit enabled**, so each successful statement commits individually outside an explicit transaction:

```sql
-- Statement 1: succeeds and commits on its own.
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (15, 'quynh@example.test', 10, 1900);

-- Statement 2: fails.
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (16, 'son@example.test', 20, -20);
```

Under autocommit, **employee 15 still exists** after statement 2 fails. Statement 2's atomicity does not roll back statement 1, which already committed.

### 9.2. Two Statements Inside One Transaction

If both steps must succeed or fail together:

```sql
BEGIN;

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (17, 'trang@example.test', 10, 1900);

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (18, 'uyen@example.test', 20, -20);
-- CHECK error on the second statement.

ROLLBACK;
```

After `ROLLBACK`, **neither employee 17 nor 18 exists from this transaction**, even though inserting 17 succeeded before 18 failed.

**PostgreSQL nuance:** once any statement fails inside an explicit transaction, the transaction enters an **aborted** state. Subsequent normal SQL statements are rejected until you issue `ROLLBACK` or roll back to a valid `SAVEPOINT`. Never keep firing new `INSERT`s inside a broken transaction expecting errors to vanish.

### 9.3. Do Not Just Run `COMMIT` After an Error

In PostgreSQL, once a transaction is aborted, trying to continue or sending `COMMIT` **does not revive the failed work**. Handle the transaction state properly; without a savepoint, the safe action is **`ROLLBACK`**.

When an application must persist multiple business steps together (creating an order and its line items), **open the transaction before the first step**, `COMMIT` only after all steps pass, and `ROLLBACK` if any mandatory step fails.

## 10. Transaction State After Errors in PostgreSQL

Example:

```sql
BEGIN;

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (19, 'viet@example.test', 10, -1);
-- SQLSTATE 23514: check_violation.

SELECT COUNT(*) FROM constraint_lab_employees;
-- Inside an aborted transaction, PostgreSQL reports:
-- SQLSTATE 25P02: in_failed_sql_transaction.

ROLLBACK;

SELECT COUNT(*) FROM constraint_lab_employees;
-- Queries work normally again.
```

### 10.1. Why Does Even `SELECT` Fail?

Once a transaction errors and enters the aborted state, PostgreSQL refuses to execute subsequent queries as if nothing happened. It requires you to explicitly discard or recover the failed scope.

In `psql`, the prompt changes to signal an errored transaction. In drivers, you receive error `25P02`. Always inspect the **first error** (`23514`, `23505`, `23503`, etc.)—that is the root cause, not the secondary `25P02`.

### 10.2. Autocommit Is Not Always Enabled in Every Client

Many SQL editors default to autocommit per statement, yet drivers, frameworks, and app configs often manage transactions explicitly. Never assume “the previous statement definitely committed” without verifying:

- Whether autocommit is enabled on the client.
- Whether `BEGIN` or a framework-managed transaction is active.
- Whether `COMMIT` actually completed without error.
- Whether any constraints are deferred until commit.

**Use explicit transactions** whenever multi-statement business operations must succeed together.

## 11. `SAVEPOINT`: Partial Recovery Without Dropping the Whole Transaction

Not every error inside a transaction requires discarding **all** earlier work. PostgreSQL supports `SAVEPOINT`, letting you roll back to a marked checkpoint.

Suppose the requirements are:

- Insert employee 20.
- Try inserting employee 21, whose salary is invalid.
- Discard **attempt 21** after recording the error, then insert employee 22.
- Finally commit the valid steps per policy.

```sql
BEGIN;

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (20, 'worker20@example.test', 10, 2000);

SAVEPOINT before_employee_21;

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (21, 'worker21@example.test', 20, -50);
-- CHECK error: transaction needs recovery.

ROLLBACK TO SAVEPOINT before_employee_21;

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (22, 'worker22@example.test', 20, 1700);

RELEASE SAVEPOINT before_employee_21;
COMMIT;
```

After `COMMIT` succeeds:

- Employee **20** is present.
- Employee **22** is present.
- Employee **21** is absent.

Here `ROLLBACK TO SAVEPOINT` restores **the transaction state to when the savepoint was created**—it is not a magic way to “undo only the bad row while keeping valid rows inside the same failed `INSERT`.”

### 11.1. A Transaction Still Has Only One Final Commit

`SAVEPOINT` does not commit data prior to the savepoint. If the outer transaction later runs `ROLLBACK`, **both employees 20 and 22** are undone too.

```text
BEGIN
  INSERT 20 succeeds           ← uncommitted
  SAVEPOINT
    INSERT 21 fails
  ROLLBACK TO SAVEPOINT        ← discards everything after savepoint
  INSERT 22 succeeds           ← uncommitted
COMMIT                         ← 20 and 22 finally commit together
```

### 11.2. When Should You Use `SAVEPOINT`?

Useful when business logic **intentionally allows item-by-item handling** inside a batch, such as:

- Recording valid items.
- Logging failed items for operator repair.
- Not discarding valid items approved earlier in the session.

However, if the rule is “every batch must load 100/100 rows,” **never silently use `SAVEPOINT` to skip 1 broken row**. Roll back the entire transaction and report the batch failure.

### 11.3. Key Example: `SAVEPOINT` Cannot Rescue Half of One `INSERT`

```sql
BEGIN;
SAVEPOINT before_batch;

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (23, 'worker23@example.test', 10, 2000),
    (24, 'worker24@example.test', 10, -1);
-- Entire INSERT fails.

ROLLBACK TO SAVEPOINT before_batch;
COMMIT;
```

After this snippet, **neither employee 23 nor 24 exists** because the `INSERT` failed as a whole. `SAVEPOINT` keeps the outer transaction alive and lets you recover operations after the checkpoint; it **does not turn a multi-row statement into a row-by-row error-skipping loop**.

## 12. `ON CONFLICT`: Explicitly Defining Duplicate Handling

Sometimes duplicate keys are not bugs—they are **expected scenarios**, such as an API sync resending the same email. PostgreSQL provides `INSERT ... ON CONFLICT` to resolve specific **unique conflicts** by declared rules.

### 12.1. `ON CONFLICT (email) DO NOTHING`

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (30, 'chi@example.test',  10, 1800),
    (31, 'an@example.test',   10, 1600)
ON CONFLICT (email) DO NOTHING
RETURNING employee_id, email;
```

Against the seed data:

- `chi@example.test` does not exist yet, so record 30 is inserted.
- `an@example.test` already belongs to employee 1, so proposed record 31 is **skipped**.
- `RETURNING` outputs **only the actually inserted row**, employee 30.

**The statement succeeds intentionally with one row skipped**—completely different from a multi-row `INSERT` failing due to an unhandled error.

### 12.2. “Ignore Conflicts” Is Not “Ignore All Errors”

`ON CONFLICT (email) DO NOTHING` handles **conflicts on the specified `email` unique key**. It does not allow:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (32, 'new32@example.test', 999, 1500)
ON CONFLICT (email) DO NOTHING;
-- Still fails FOREIGN KEY: department_id 999 does not exist.
```

Likewise, a row violating `NOT NULL` or `CHECK` still causes **the entire statement to fail**. Never treat `ON CONFLICT` as “ignore any error.”

**Note:** in PostgreSQL, you can write `ON CONFLICT DO NOTHING` **without specifying a column** to catch any eligible unique/exclusion conflict PostgreSQL recognizes. When you specify `(email)`, conflicts on **columns other than email** (like duplicate `employee_id`) are not caught by that target. Always know your exact **conflict target**.

### 12.3. Why `DO NOTHING` Can Be Dangerous

If a 1,000-row file inserts only 930 rows because 70 emails already existed, `INSERT` finishes cleanly. If the system checks only “no SQL error” and reports “imported 1,000 employees,” the report lies.

When using `DO NOTHING`, track:

- **How many source rows** were submitted?
- **How many rows were actually inserted**?
- **How many rows were skipped**, and why?
- Was skipping **permitted**, or must the operator be alerted?

`RETURNING` or driver affected-row counts tell you how many rows inserted; explaining skipped rows requires lineage data and reconciliation rules.

## 13. `ON CONFLICT DO UPDATE`: Upsert

*Upsert* means “insert if absent; update if a conflict occurs on the chosen key.”

Example: `email` is the business key; when new data arrives for an existing email, **update salary and department** while preserving the existing employee ID.

```sql
INSERT INTO constraint_lab_employees AS dest
    (employee_id, email, department_id, salary)
VALUES
    (33, 'an@example.test', 10, 1750)
ON CONFLICT (email)
DO UPDATE SET
    department_id = EXCLUDED.department_id,
    salary = EXCLUDED.salary
RETURNING
    dest.employee_id,
    dest.email,
    dest.department_id,
    dest.salary;
```

In PostgreSQL, `EXCLUDED` represents the **values from the row proposed for insertion** inside the conflict handler. Here `an@example.test` already exists, so:

- Employee 1's row has its salary **updated** to `1750`.
- Proposed ID 33 **does not replace the existing ID**; we did not update `employee_id`.
- `RETURNING` outputs the updated row with `employee_id = 1`.

### 13.1. `ON CONFLICT` Must Still Respect Data Integrity

If `EXCLUDED.department_id = 999`, the `DO UPDATE` branch violates the **foreign key** and the statement **fails**. `ON CONFLICT` specifies unique-conflict behavior; it never disables other constraints.

### 13.2. Update Only When Data Actually Changed

```sql
INSERT INTO constraint_lab_employees AS dest
    (employee_id, email, department_id, salary)
VALUES
    (34, 'an@example.test', 10, 1750)
ON CONFLICT (email)
DO UPDATE SET
    salary = EXCLUDED.salary
WHERE dest.salary IS DISTINCT FROM EXCLUDED.salary
RETURNING dest.employee_id, dest.email, dest.salary;
```

In PostgreSQL, `IS DISTINCT FROM` treats `NULL` cleanly in comparisons, detecting whether values truly differ. If An's salary is already `1750`, the `DO UPDATE` `WHERE` condition is false, so PostgreSQL skips the update; `RETURNING` returns **zero rows** in that case.

### 13.3. Duplicates Inside the Source List of `DO UPDATE`

PostgreSQL forbids a single `ON CONFLICT DO UPDATE` statement from **affecting the same target row more than once**. Example:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (35, 'same@example.test', 10, 1500),
    (36, 'same@example.test', 10, 1600)
ON CONFLICT (email)
DO UPDATE SET salary = EXCLUDED.salary;
```

This raises a **cardinality violation** (`SQLSTATE 21000`) because two proposed rows collide on the same email inside one `DO UPDATE`; PostgreSQL will not pick a winner arbitrarily. For batch upserts, **deduplicate conflicting keys in the source beforehand** using a deterministic rule.

### 13.4. Limits of `ON CONFLICT`

- A `DO UPDATE` target must resolve to a **compatible unique index/constraint**; not every constraint can be an upsert arbiter.
- Unique constraints declared **`DEFERRABLE`** cannot serve as `ON CONFLICT` arbiters in PostgreSQL.
- `ON CONFLICT` does not replace `FOREIGN KEY`, `CHECK`, `NOT NULL`, or source validation.
- Upserts are still atomic: if an unhandled error fails the statement, partial changes are not kept.

## 14. Deferrable Constraints

An important subtlety: statement atomicity does not mean every constraint **must finish checking before the statement returns**. PostgreSQL lets certain constraints be declared deferrable.

### 14.1. Example: `DEFERRABLE INITIALLY DEFERRED` Foreign Key

```sql
CREATE TEMP TABLE constraint_lab_parent (
    parent_id INTEGER PRIMARY KEY
);

CREATE TEMP TABLE constraint_lab_child (
    child_id INTEGER PRIMARY KEY,
    parent_id INTEGER NOT NULL,
    CONSTRAINT fk_lab_child_parent
        FOREIGN KEY (parent_id)
        REFERENCES constraint_lab_parent(parent_id)
        DEFERRABLE INITIALLY DEFERRED
);
```

With `INITIALLY DEFERRED`, foreign-key checks wait until **the end of the transaction** by default, unless switched to immediate mode earlier.

```sql
BEGIN;

INSERT INTO constraint_lab_child (child_id, parent_id)
VALUES (1, 10);
-- Temporarily, parent_id=10 does not exist in the parent table yet.

INSERT INTO constraint_lab_parent (parent_id)
VALUES (10);
-- Satisfies the reference before commit.

COMMIT;
-- Succeeds because at transaction end, parent 10 exists.
```

### 14.2. When `INSERT` Succeeds Yet `COMMIT` Fails

Consider:

```sql
BEGIN;

INSERT INTO constraint_lab_child (child_id, parent_id)
VALUES (2, 999);
-- INSERT succeeds temporarily due to deferred FK.

COMMIT;
-- FOREIGN KEY error because parent 999 still does not exist at commit.
```

This transaction fails to commit; all its transactional changes roll back when `COMMIT` errors. This proves **a successful `INSERT` does not guarantee data is durably committed**.

### 14.3. Using `SET CONSTRAINTS` to Check Early

Inside a transaction with deferrable constraints, PostgreSQL lets you force immediate checking:

```sql
BEGIN;

INSERT INTO constraint_lab_child (child_id, parent_id)
VALUES (3, 999);

SET CONSTRAINTS fk_lab_child_parent IMMEDIATE;
-- Switching to IMMEDIATE evaluates pending deferred violations
-- and throws the error right here.

ROLLBACK;
```

If `SET CONSTRAINTS` fails, roll back appropriately; the PostgreSQL transaction enters an aborted state. Never try to `COMMIT` a violating transaction.

### 14.4. Deferring Constraints Does Not Bypass Constraints

The purpose of `DEFERRABLE` is allowing **temporary intermediate states** during multi-step updates, provided the **final state** is valid. It never “turns off” integrity; it only changes **when evaluation occurs**.

In PostgreSQL, do not assume `CHECK` or `NOT NULL` can be declared `DEFERRABLE`, and never try to use a deferred unique constraint as an `ON CONFLICT` arbiter.

## 15. Important Note: Rollback Does Not Undo Every Side Effect

When we say “a failed `INSERT` rolls back,” we mean **transactional database row changes**. Other effects follow different rules.

### 15.1. Sequence Values Can Be Consumed Even After Rollback

In PostgreSQL, `SERIAL` and `GENERATED ... AS IDENTITY` rely on **sequences**. Calls like `nextval()` **do not roll back to return allocated numbers**.

Standalone example:

```sql
CREATE TEMP TABLE constraint_lab_identity_demo (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    label TEXT NOT NULL UNIQUE
);

INSERT INTO constraint_lab_identity_demo (label)
VALUES ('first');

BEGIN;
INSERT INTO constraint_lab_identity_demo (label)
VALUES ('will_rollback');
ROLLBACK;

INSERT INTO constraint_lab_identity_demo (label)
VALUES ('after_rollback');

SELECT id, label
FROM constraint_lab_identity_demo
ORDER BY id;
```

The ID of `after_rollback` **may skip** the number consumed inside the rolled-back transaction. That **does not mean** `will_rollback` was saved; sequences simply are not designed to be gapless.

**Never build business rules assuming auto-increment IDs are always contiguous.**

### 15.2. External Effects Outside the Database Do Not Roll Back

Suppose a trigger or application calls an external service to send an email **before the transaction commits**. If the transaction later rolls back, the sent email cannot be unsent.

In PostgreSQL, **normal table changes made by triggers inside the same transaction** roll back with the transaction. External side effects—HTTP calls, emails, file writes, or remote systems—require separate architectural handling.

A common pattern writes an **event record** into an outbox table **inside the same transaction**, then lets an independent worker dispatch it only after commit. That pattern still requires deduplication/idempotency and retries; SQL transactions alone do not span external HTTP services.

### 15.3. `RETURNING` Is Not Proof of Commit

```sql
BEGIN;

INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (40, 'temp40@example.test', 10, 1800)
RETURNING employee_id, email;

ROLLBACK;
```

`RETURNING` outputs `employee_id = 40` inside the transaction, yet after `ROLLBACK` the row **does not exist**. `RETURNING` reports **what the statement produced during execution**, not whether the transaction ultimately committed.

## 16. `INSERT ... SELECT` Also Enforces Constraints and Atomicity

Bulk loads frequently insert from a source table:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
SELECT
    source_employee_id,
    source_email,
    source_department_id,
    source_salary
FROM another_source_table;
```

If any proposed row triggers an unhandled constraint error, the entire `INSERT ... SELECT` is rejected atomically in PostgreSQL.

### 16.1. `INSERT ... SELECT` from a `VALUES` Set

```sql
WITH incoming(employee_id, email, department_id, salary) AS (
    VALUES
        (41, 'new41@example.test', 10, 1600::numeric),
        (42, 'new42@example.test', 999, 1700::numeric)
)
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
SELECT employee_id, email, department_id, salary
FROM incoming;
-- FOREIGN KEY error because department_id=999.
-- Even the valid row 41 is not saved by this INSERT.
```

### 16.2. `WHERE` Filters Can Silently Drop Source Rows

```sql
WITH incoming(employee_id, email, department_id, salary) AS (
    VALUES
        (43, 'new43@example.test', 10, 1600::numeric),
        (44, 'new44@example.test', 999, 1700::numeric)
)
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
SELECT i.employee_id, i.email, i.department_id, i.salary
FROM incoming AS i
JOIN constraint_lab_departments AS d
    ON d.department_id = i.department_id;
```

This statement only proposes rows matching an existing department (row 43 here). It is **not** an “ignore constraint errors” feature—it is a **source query filter**.

Stay alert: if business rules require importing 2/2 rows, **silently filtering out one row** is a business bug even though `INSERT` succeeds. When filtering for partial ingestion, always report excluded rows and their reasons.

### 16.3. Source Data Types Are Also Part of Validity

If CSV input contains `salary = 'abc'`, casting to `NUMERIC` fails **before `CHECK(salary >= 0)` even runs**. Never assume every import failure produces `23514`. In real pipelines, staging stores raw text and runs controlled type-conversion and validation steps.

## 17. Identifying Errors with SQLSTATE

In PostgreSQL, every error carries a **five-character SQLSTATE code**, far more reliable than text messages that vary across locales, versions, and configurations.

| SQLSTATE | PostgreSQL Error Name | Typical Scenario |
|---|---|---|
| `23505` | `unique_violation` | Duplicate primary key or `UNIQUE` key |
| `23502` | `not_null_violation` | Required column received `NULL` |
| `23503` | `foreign_key_violation` | Non-existent reference key or operation breaking a reference |
| `23514` | `check_violation` | `CHECK` expression failed |
| `23***` | *integrity constraint violation* class | Family of data-integrity violations |
| `25P02` | `in_failed_sql_transaction` | Continuing to run SQL inside an aborted transaction |
| `21000` | `cardinality_violation` | E.g., `ON CONFLICT DO UPDATE` hitting the same target row twice |
| `40001` | `serialization_failure` | Isolation conflict requiring transaction retry |

`23***` denotes the **class of codes starting with `23`**, not a literal SQLSTATE string to compare verbatim in code.

### 17.1. Error-Handling Decision Table

| Error | Usually Appropriate Action |
|---|---|
| Primary key duplicate | Check whether it is a new insert, duplicate retry, or bad key; apply idempotency/upsert per spec |
| Duplicate email | Ask user for another email, or merge/update per policy |
| Missing required column | Fix input or use allowed `DEFAULT` |
| `CHECK` failure | Fix value; never drop valid business rules |
| Foreign key failure | Fix code, create valid parent first, or quarantine row |
| Transaction `25P02` | Inspect root error; `ROLLBACK` or roll back to savepoint |
| Serialization failure | Retry the **entire transaction** with backoff and idempotency |

For constraint errors, **retrying the exact same statement unchanged simply repeats the exact same error**. Unlike transient concurrency failures, bad `CHECK` values or missing FKs require fixing the data or pipeline.

### 17.2. Do Not Leak Sensitive SQL Details

Operator diagnostics might show:

```text
Batch B-104: source row 18 failed
Error type: FOREIGN_KEY
Field: department_id
Submitted value: 999
Action: verify department directory
```

Public user screens, however, must never expose raw SQL, schema names, internal keys, or sensitive values. Log technical error codes, correlation IDs, and role-appropriate diagnostics securely for troubleshooting.

## 18. Batch Ingestion Workflows: All-or-Nothing vs. Partial Acceptance

Two very different policies:

### 18.1. **All-or-Nothing**: The Whole Batch Must Be Valid

For example, a **financial ledger import requiring all 100 rows**. If one row fails:

- Reject/roll back the entire batch.
- Return an actionable list of fixable errors.
- Never report “import succeeded” when rows are missing.

Pattern:

```sql
BEGIN;

-- Step 1: record batch metadata (if needed).
-- Step 2: INSERT all prepared rows.
-- Step 3: update batch status to COMPLETE.

COMMIT;
```

The application must `ROLLBACK` if any mandatory step fails. `BEGIN`/`COMMIT` wraps **multiple statements**; a single multi-row `INSERT` is already statement-atomic on its own data modifications.

### 18.2. **Partial Acceptance**: Import Valid Rows, Quarantine Invalid Ones

For a contact list merged from various sources, policy may allow:

- Saving valid rows.
- Logging invalid rows to an errors table with reasons.
- Reporting exact counts of succeeded vs. fixable rows.

This typically combines:

- A **staging table** holding raw inputs.
- Pre-write format/domain validation rules.
- Clear separation of accepted vs. rejected rows.
- `SAVEPOINT` or separate statements when per-item handling is required.
- `ON CONFLICT` for **intentionally permitted** duplicates.

**Never label a partial batch as completely successful.** Report at minimum:

```text
source_count = 1000
inserted_count = 920
updated_count = 30
skipped_duplicate_count = 20
rejected_invalid_count = 30
```

These numbers illustrate reporting format only, not output from our lab script.

### 18.3. Policy Must Align with Transactions

If all-or-nothing is required yet the app loops under autocommit:

```text
FOR each row:
    try INSERT row
    on error: log and continue
```

the result is very likely a **partially saved batch**. Atomicity of **each individual `INSERT`** does not turn a loop into a single transaction.

When partial acceptance is intentional, rows or groups must be accepted or rejected under an explicit policy—never “SQL happened to save whatever didn't crash.”

## 19. Staging Pattern to Catch Invalid Rows Before Writing

A staging table preserves **source line numbers** and candidate values before loading into main tables.

```sql
CREATE TEMP TABLE constraint_lab_stage (
    source_row INTEGER PRIMARY KEY,
    employee_id INTEGER,
    email TEXT,
    department_id INTEGER,
    salary NUMERIC(12, 2)
);

INSERT INTO constraint_lab_stage
    (source_row, employee_id, email, department_id, salary)
VALUES
    (1, 50, 'valid50@example.test', 10, 1600),
    (2, 51, 'wrong51@example.test', 999, 1700),
    (3, 52, 'valid50@example.test', 20, 1800),
    (4, 53, NULL, 10, 1500),
    (5, 54, 'an@example.test', 10, 1450),
    (6, 55, 'negative55@example.test', 20, -15);
```

Staging intentionally **omits some target constraints** so invalid rows can still land for inspection. Because `salary` is already `NUMERIC` here, non-numeric text would fail at staging load; real CSV pipelines typically stage raw text first and parse safely afterward.

### 19.1. Diagnosing Errors by Source Row

We can classify common failures:

```sql
WITH ranked AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY s.email
            ORDER BY s.source_row
        ) AS email_occurrence
    FROM constraint_lab_stage AS s
),
classified AS (
    SELECT
        r.*,
        CASE
            WHEN r.employee_id IS NULL THEN 'MISSING_EMPLOYEE_ID'
            WHEN r.email IS NULL THEN 'MISSING_EMAIL'
            WHEN r.department_id IS NULL THEN 'MISSING_DEPARTMENT'
            WHEN r.salary IS NULL THEN 'MISSING_SALARY'
            WHEN r.salary < 0 THEN 'NEGATIVE_SALARY'
            WHEN NOT EXISTS (
                SELECT 1
                FROM constraint_lab_departments AS d
                WHERE d.department_id = r.department_id
            ) THEN 'UNKNOWN_DEPARTMENT'
            WHEN r.email_occurrence > 1 THEN 'DUPLICATE_EMAIL_IN_STAGE'
            WHEN EXISTS (
                SELECT 1
                FROM constraint_lab_employees AS e
                WHERE e.employee_id = r.employee_id
            ) THEN 'EMPLOYEE_ID_ALREADY_EXISTS'
            WHEN EXISTS (
                SELECT 1
                FROM constraint_lab_employees AS e
                WHERE e.email = r.email
            ) THEN 'EMAIL_ALREADY_EXISTS'
            ELSE NULL
        END AS issue
    FROM ranked AS r
)
SELECT
    source_row, employee_id, email, department_id, salary, issue
FROM classified
ORDER BY source_row;
```

In `CASE` order: row 1 is valid; row 2 has an unknown department; row 3 duplicates an email within staging; row 4 lacks an email; row 5 collides with an existing email; row 6 has negative salary. Column `issue` illustrates **one prioritized reason**; real validators often collect all issues per row.

### 19.2. Do Not Treat Staging Checks as a Substitute for Constraints

When `classified` runs, an email might not exist in the target table yet. Yet **another transaction could insert that email** before your transfer from staging runs—a classic *time-of-check to time-of-use* (TOCTOU) race.

Therefore, even after staging validation:

- Keep `PRIMARY KEY`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` on the main table.
- Handle late-arriving conflicts in the write path.
- If duplicates may be skipped, use `ON CONFLICT` on the exact key and log row counts.
- If all-or-nothing is required, let constraint errors roll back the transaction—never drop constraints “just to finish.”

### 19.3. `ROW_NUMBER()` to Resolve Duplicate Keys in Staging

Suppose two rows share an email in the source, and business rules keep **the first occurrence** by `source_row`:

```sql
WITH numbered AS (
    SELECT
        s.*,
        ROW_NUMBER() OVER (
            PARTITION BY email
            ORDER BY source_row
        ) AS rn
    FROM constraint_lab_stage AS s
)
SELECT
    source_row, employee_id, email, department_id, salary
FROM numbered
WHERE rn = 1
  AND email IS NOT NULL
ORDER BY source_row;
```

This is merely an illustrative **deduplication selector**, **not an insert verified against all constraints**. If business rules require the **newest row**, **latest updated timestamp**, or **rejecting the whole duplicate group**, change the rule. Never blindly assume “first line in the file wins.”

## 20. Counting Actually Inserted Rows with `RETURNING`

PostgreSQL provides `RETURNING` to inspect rows **actually inserted or updated by the statement**.

Example on a fresh session holding only the seed data:

```sql
WITH inserted AS (
    INSERT INTO constraint_lab_employees
        (employee_id, email, department_id, salary)
    VALUES
        (60, 'valid60@example.test', 10, 1600),
        (61, 'an@example.test', 10, 1800)
    ON CONFLICT (email) DO NOTHING
    RETURNING employee_id, email
)
SELECT COUNT(*) AS inserted_count
FROM inserted;
-- inserted_count = 1.
```

This uses a PostgreSQL CTE wrapping `INSERT ... RETURNING`. To see **which rows inserted**, replace `SELECT COUNT(*)` with:

```sql
-- Inside the same WITH inserted AS (...) query:
SELECT employee_id, email
FROM inserted
ORDER BY employee_id;
```

Do not mistake `RETURNING` for a list of **all submitted source rows**. With `DO NOTHING`, skipped rows **do not appear in `RETURNING`**. With `DO UPDATE`, updated rows are returned, so distinguish **inserts vs. updates** explicitly in your workflow rather than guessing from emails.

### 20.1. What If a Statement Hits an Unhandled Error?

If another row in the same statement violates `CHECK` or `FOREIGN KEY`, `ON CONFLICT (email) DO NOTHING` cannot save it, and **no partial subset of inserted rows commits** from the failed statement. The application must catch the error and clean up transaction state.

### 20.2. Count Source Rows and Target Outcomes Separately

In real pipelines, log:

```text
source_rows
accepted_rows
inserted_rows
updated_rows
ignored_duplicate_rows
rejected_rows
```

Your metrics must reconcile cleanly under your classification rules. Never infer inserted counts simply from total row counts in the target table, which may hold older data or concurrent writes.

## 21. Idempotency: Retries Must Not Create Bad Duplicate Data

In distributed systems, an app may send `INSERT` and lose connectivity before receiving the response, leaving it **uncertain** whether the server committed.

Blindly retrying with a new key can create **two duplicate business records**. This is **idempotency**: repeating the same logical request must not trigger unintended extra side effects.

### 21.1. Use a Unique Request Key

For instance, a payments table with a client-supplied unique `payment_request_id`:

```sql
CREATE TEMP TABLE constraint_lab_payments (
    payment_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payment_request_id TEXT NOT NULL UNIQUE,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount > 0)
);
```

If policy says **each request ID is processed at most once**:

```sql
INSERT INTO constraint_lab_payments
    (payment_request_id, amount)
VALUES
    ('request-001', 500.00)
ON CONFLICT (payment_request_id) DO NOTHING
RETURNING payment_id, payment_request_id, amount;
```

Resending `'request-001'` hits the conflict and does not create a second payment row.

### 21.2. Never Ignore Same-Key Retries with Different Payloads

If a retry sends the same `payment_request_id` with a **different amount**, `DO NOTHING` skips it without flagging the payload mismatch.

In financial workflows, compare the **incoming request payload against the stored record**; reject mismatches with a conflict error rather than silently returning success. Store a canonical payload hash and verify it inside a transaction.

### 21.3. Idempotency Does Not Replace Transactions

A unique request key prevents duplicating the request row. Yet if a payment spans multiple tables (payments, ledger entries, outbox), you still need a transaction so all related writes **commit or roll back together**.

## 22. Foreign Keys, `ON CONFLICT`, and Concurrency

A query pattern that looks safe:

```sql
-- Warning: this separate pre-check has a race condition.
SELECT 1
FROM constraint_lab_employees
WHERE email = 'new@example.test';

-- If absent, the app decides to INSERT.
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (70, 'new@example.test', 10, 1800);
```

Clients A and B can both check “not found,” then both insert. One succeeds while the other receives `23505`. That is **`UNIQUE` working properly** in the database to prevent duplicates.

If duplicates are normal under business rules, use one atomic statement:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (71, 'new@example.test', 10, 1800)
ON CONFLICT (email) DO NOTHING;
```

Still, understand that:

- `employee_id=71` can still collide with another row's primary key and fail if the conflict arbiter is only `email`.
- `department_id` must still exist.
- Salary must still pass `CHECK`.
- If skipped because the email existed, no employee 71 is created.

**Never disable constraints to avoid race conditions; design statements and retry rules around your constraints.**

### 22.1. Isolation Levels and Retryable Errors

Transactions under stricter isolation levels can encounter `serialization_failure` (`SQLSTATE 40001`). That is not an input data bug; the application should retry the **entire transaction**, not just the final `INSERT`.

Bound retry attempts, use appropriate backoff, and keep external effects idempotent. By contrast, retrying a `23514` negative-salary error without fixing the input is pointless.

## 23. Logging and Error Responses in Applications

A sound approach separates **expected user-fixable errors** from **system errors requiring engineering attention**.

Example flow in an employee-ingestion API service:

```text
receive request
    ↓
validate required fields and format
    ↓
BEGIN transaction
    ↓
INSERT or UPSERT with declared conflict policy
    ↓
if all required steps succeed:
    COMMIT
    return confirmed result
else:
    ROLLBACK / ROLLBACK TO SAVEPOINT if allowed
    map SQLSTATE and constraint to safe error
    return validation/conflict/system response
```

### 23.1. Never Signal Success Before `COMMIT`

If an application runs `INSERT ... RETURNING` and returns HTTP 200 **before committing**, the client assumes data is persisted even if `COMMIT` subsequently fails on a deferred FK or error. Only confirm durable success after `COMMIT` completes.

If the connection drops right on `COMMIT`, the outcome is **uncertain** to the app—reconcile via idempotency keys and status queries instead of guessing.

### 23.2. Never Swallow Errors Just to Silence Alerts

Code like:

```text
try:
    INSERT ...
catch:
    ignore
return SUCCESS
```

hides every failure: duplicates, broken FKs, failed `CHECK`s, dropped connections, timeouts. Users believe data was saved while the database rejected it.

Classify recoverable business errors properly and **always** report true status.

### 23.3. Use Constraint Names Purposefully

Clear constraint naming:

```sql
CONSTRAINT ck_lab_employee_salary CHECK (salary >= 0)
```

lets applications log structured errors like:

```text
SQLSTATE=23514
CONSTRAINT=ck_lab_employee_salary
REQUEST_ID=...
```

Still, constraint names are schema details that can change across migrations. If your API exposes stable public error codes, maintain an explicit **mapping layer** between constraint names and public business error codes.

## 24. Common Misconceptions

| Misconception | What Actually Happens | Right Approach |
|---|---|---|
| `INSERT` 100 rows, row 80 fails, so first 79 stay | Standard PostgreSQL `INSERT` cancels the **entire statement** | Fix data or design explicit partial acceptance |
| `BEGIN` is unnecessary across multiple `INSERT`s | Autocommit commits each successful statement separately | Use explicit transactions for multi-step all-or-nothing work |
| After an error inside a transaction, SQL can continue | PostgreSQL puts the transaction in an aborted state | `ROLLBACK` or `ROLLBACK TO SAVEPOINT` |
| `SAVEPOINT` keeps valid rows inside the **same** failed `INSERT` | `SAVEPOINT` rolls back at statement granularity, not per row | Split statements if partial acceptance is permitted |
| `DEFAULT` activates when passing `NULL` | Explicit `NULL` does not convert to `DEFAULT` | Omit the column or write `DEFAULT` |
| `CHECK(x > 0)` also forbids `NULL` | `CHECK` permits `UNKNOWN` | Add `NOT NULL` if required |
| `UNIQUE(email)` is always case-insensitive | Depends on type, collation, and comparison rules | Define explicit normalized keys |
| On FK error, just insert a dummy parent key | Corrupts reference tables with bad business data | Load valid parent catalog first or fix source |
| `ON CONFLICT DO NOTHING` ignores all errors | Only resolves matching unique conflicts | Still validate FKs, `CHECK`, `NOT NULL`, and other keys |
| `ON CONFLICT` always inserts every source row | `DO NOTHING` skips conflicting rows | Count and reconcile `RETURNING` / import metrics |
| `DO UPDATE` with duplicate source keys picks the last row | PostgreSQL throws `21000` | Deduplicate source rows by deterministic rule first |
| `RETURNING` means the transaction committed | Transaction can still `ROLLBACK` after `RETURNING` | Confirm persistence only after `COMMIT` |
| `ROLLBACK` rewinds identity sequences | PostgreSQL sequences do not roll back like row data | Accept ID gaps as normal |
| App validation makes DB constraints unnecessary | Races and other write paths still happen | Keep constraints in the database |
| `23505` tells you which column collided | Same code covers PK and all `UNIQUE` constraints | Inspect constraint name diagnostics |
| Missing data and zero mean the same thing | Distinct business meanings | Keep `NULL` and `0` distinct |
| Atomic SQL makes emails/HTTP calls atomic | External side effects do not roll back | Use outbox, idempotency, and compensation |
| `INSERT` succeeding guarantees FKs passed | Deferred FKs wait until `COMMIT` | Understand `DEFERRABLE` and wait for commit |

## 25. Self-Practice Questions

The exercises below start from the **initial state in Section 2** of `constraint_lab_departments` and `constraint_lab_employees` (only employees 1 and 2) unless stated otherwise. Run each error exercise **individually** in its own session/transaction; to prevent prior exercises from affecting later ones, open a fresh session and recreate the temp tables.

### Exercise 1 — One `INSERT` with Two Rows

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (100, 'first100@example.test', 10, 1800),
    (101, 'second101@example.test', 20, -1);
```

How many rows from this statement are kept? Which constraint fails? Explain why `employee_id=100` is not saved.

### Exercise 2 — Duplicate Primary Key

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (1, 'other@example.test', 10, 1400);
```

Which error occurs, and what is the SQLSTATE? How does it differ from a duplicate email?

### Exercise 3 — Duplicate Email

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (102, 'an@example.test', 20, 1500);
```

Is the statement valid because employee ID 102 does not exist yet? Why or why not?

### Exercise 4 — `NOT NULL` and `DEFAULT`

Do these two statements produce the same result?

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (103, 'valid103@example.test', 10, 1900);
```

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary, employment_status)
VALUES
    (104, 'invalid104@example.test', 10, 1900, NULL);
```

### Exercise 5 — `CHECK` with `NULL`

A column has `CHECK(amount > 0)` without `NOT NULL`. Can `amount = NULL` be inserted? How should it be declared if the value must be both present and positive?

### Exercise 6 — Foreign Key

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (105, 'wrong105@example.test', 999, 2000);
```

Where does the error occur? Name two ways to handle the source data **without breaking integrity**.

### Exercise 7 — Two Autocommit Statements

A client has autocommit enabled. The first statement inserts a valid row and succeeds; the second inserts a negative salary and fails. Does the first row still exist? Why doesn't the second failure undo the first statement?

### Exercise 8 — A Two-Step Transaction

Write `BEGIN`/`COMMIT`/`ROLLBACK` to satisfy: save the employee and related profile only if **both `INSERT` statements** succeed. If the second fails, what happens to the first?

### Exercise 9 — Failed Transaction and `25P02`

After a `CHECK` error inside `BEGIN`, even `SELECT COUNT(*)` raises `25P02`. Explain why and give two ways to recover.

### Exercise 10 — `SAVEPOINT`

Inside one transaction:

1. Insert valid employee 110.
2. Create a `SAVEPOINT`.
3. Try inserting employee 111 with negative salary, hitting an error.
4. Roll back to the savepoint.
5. Insert valid employee 112.
6. `COMMIT`.

Which rows are saved? If step 6 is replaced with `ROLLBACK`, how does the result change?

### Exercise 11 — `ON CONFLICT DO NOTHING`

Seed data already contains `an@example.test`. Write SQL inserting two rows—one new email and one existing email—using `ON CONFLICT (email) DO NOTHING RETURNING employee_id, email`. Predict how many rows `RETURNING` returns.

### Exercise 12 — Does `ON CONFLICT` Save a Foreign Key?

Write `ON CONFLICT (email) DO NOTHING` with a non-existent email yet `department_id=999`. Does the statement succeed or fail? Why?

### Exercise 13 — Upsert

Write SQL updating `salary=2000` for `an@example.test` if it exists, or inserting a new record if it does not. Why must you be careful with the proposed `employee_id` when the email already exists?

### Exercise 14 — Duplicate Keys Inside an Upsert Source

A single statement proposes two rows with the same new email `same@example.test` using `ON CONFLICT (email) DO UPDATE`. What error can PostgreSQL raise? Propose a way to handle the source before upserting.

### Exercise 15 — Deferred FK

Inside a transaction, you insert a child row referencing `parent_id=999` with a `DEFERRABLE INITIALLY DEFERRED` foreign key, then:

- Case A: insert parent `999`, then `COMMIT`.
- Case B: do not insert parent, then `COMMIT`.

When does the child insert temporarily succeed, and when does the transaction fail to commit?

### Exercise 16 — Sequences and Rollback

A table has an `IDENTITY` key. After inserting a row inside a transaction and rolling back, must the next ID be contiguous with the pre-transaction ID? Why or why not?

### Exercise 17 — Check-Then-Insert Race

Two clients both check that an email does not exist and both try to insert. Which constraint protects the data? What should the application do when one client receives `23505`?

### Exercise 18 — All-or-Nothing or Partial?

An import file has 200 rows, 10 of which have invalid foreign keys. Describe two appropriate designs for:

1. A system requiring **all 200/200** to pass.
2. A system allowing the **190 valid rows** in while quarantining the 10 bad rows for repair.

In each case, what should be reported to the user?

<details>
<summary>Suggested Answers</summary>

**Exercise 1:** `CHECK(salary >= 0)` fails with `23514`; **0 rows** from the SQL statement are kept. PostgreSQL aborts the **entire standard `INSERT`** when any row fails.

**Exercise 2:** Duplicate `PRIMARY KEY(employee_id)` on ID 1, error `23505`. `23505` also covers `UNIQUE(email)`, though the **violated constraint** differs.

**Exercise 3:** Invalid. Email already belongs to employee 1, so `UNIQUE(email)` fails with `23505` even though ID 102 is unused.

**Exercise 4:** The first succeeds, setting `employment_status` to default `'ACTIVE'`. The second passes explicit `NULL` to a `NOT NULL` column, failing with `23502`.

**Exercise 5:** `NULL` can be inserted because `CHECK(amount > 0)` evaluates to `UNKNOWN`, not `FALSE`. To require a positive value: `amount NUMERIC NOT NULL CHECK (amount > 0)`.

**Exercise 6:** The FK to `constraint_lab_departments` cannot find ID 999, raising `23503`. Fix the ID against the valid catalog or insert a **genuinely valid** parent row beforehand; if unknown, quarantine the row.

**Exercise 7:** The first statement committed on its own, so it remains. Statement 2's atomicity undoes only **statement 2's changes**, not earlier committed statements.

**Exercise 8:** Wrap both steps in a transaction:

```sql
BEGIN;
-- INSERT valid employee.
-- INSERT related profile.
-- Only if all succeed:
COMMIT;
```

If any mandatory step fails, run `ROLLBACK` instead of `COMMIT`. In PostgreSQL, an error aborts the transaction and rolls back prior uncommitted work.

**Exercise 9:** `25P02` indicates the transaction already aborted on an earlier statement. Without a savepoint, run `ROLLBACK`. With a `SAVEPOINT` created prior to the error, run `ROLLBACK TO SAVEPOINT` to recover partially and continue.

**Exercise 10:**

```sql
BEGIN;
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES (110, 'worker110@example.test', 10, 1500);

SAVEPOINT before_bad_row;
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES (111, 'worker111@example.test', 20, -1);
-- CHECK error.

ROLLBACK TO SAVEPOINT before_bad_row;
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES (112, 'worker112@example.test', 20, 1600);
COMMIT;
```

After `COMMIT`, 110 and 112 are saved, and 111 is absent. Replacing `COMMIT` with a full `ROLLBACK` cancels 110 and 112 as well.

**Exercise 11:**

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (120, 'fresh120@example.test', 10, 1400),
    (121, 'an@example.test', 10, 1500)
ON CONFLICT (email) DO NOTHING
RETURNING employee_id, email;
```

Against seed data, returns **one row** for ID 120; proposed row 121 is skipped due to duplicate email.

**Exercise 12:** Fails with `23503` because `ON CONFLICT (email)` does not handle `FOREIGN KEY` violations. It does not ignore all errors.

**Exercise 13:** Example:

```sql
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES (122, 'an@example.test', 10, 2000)
ON CONFLICT (email)
DO UPDATE SET salary = EXCLUDED.salary;
```

Against seed data, employee 1's row is updated; proposed ID 122 is only for the **insert branch** and does not overwrite employee 1's key. If the email were new, ID 122 would be inserted, so the application must ensure the proposed ID is valid and conflict-free.

**Exercise 14:** Raises `21000` because one `ON CONFLICT DO UPDATE` attempts to affect the same target row twice. Deduplicate keys in staging beforehand—keep latest, keep first, or reject the duplicate group before upserting.

**Exercise 15:** With a deferred FK, the child `INSERT` temporarily succeeds despite the missing parent. Case A adds the parent before commit so the transaction succeeds; Case B never fixes the reference so **`COMMIT` fails the FK and rolls back the transaction**.

**Exercise 16:** No. Sequences do not roll back allocated numbers like table rows; IDs can have gaps with no matching record. Never use auto-increment IDs as strictly contiguous business sequence numbers.

**Exercise 17:** `UNIQUE(email)` guards data under concurrent writes. The failing client should catch `23505`, check whether it is a valid retry or a business collision, and use idempotency keys/upserts where specified.

**Exercise 18:** (1) All-or-nothing: wrap the batch in one transaction; the 10 errors **roll back all 200 rows**, rejecting the file and returning the error list. (2) Partial acceptance: load into staging, diagnose and quarantine the 10 rows, insert/upsert only the 190 valid rows in controlled writes, report `190 accepted / 10 rejected` with reasons, while keeping DB constraints active against races.

</details>

## 26. Decision Flow When an `INSERT` Fails

When an error occurs, answer in order:

1. **Which SQL statement failed?** One multi-row `INSERT`, or statement N inside a transaction?
2. **What was the root error?** `23505`, `23502`, `23503`, `23514`, cast error, or concurrency conflict?
3. **Is the transaction still runnable?** In PostgreSQL, after an error inside `BEGIN`, you must `ROLLBACK` or roll back to a `SAVEPOINT`.
4. **Is business policy all-or-nothing or partial?** Never swallow errors just to make SQL pass.
5. **Can the conflict be resolved with `ON CONFLICT`?** Remember it does not cover every constraint.
6. **Can the data be repaired?** E.g., fix FKs, required fields, negative amounts, or duplicate keys.
7. **Could a retry create duplicates?** Use unique/idempotency keys and reconciliation queries.
8. **Did any step trigger external side effects?** Emails/API calls do not roll back; use outbox or compensation.
9. **Did `COMMIT` actually succeed?** `RETURNING` or “INSERT OK” logs before commit are not enough.
10. **Did you reconcile row counts?** With `DO NOTHING` or staging filters, a clean SQL return does not guarantee every source row landed.

Mental model:

```text
An INSERT hits a constraint error
              │
              ▼
   Identify SQLSTATE and failure scope
              │
              ├── Single INSERT, autocommit?
              │       └── Failed statement commits none of its rows
              │
              ├── Inside BEGIN?
              │       ├── No SAVEPOINT → ROLLBACK
              │       └── Has SAVEPOINT → ROLLBACK TO if continuing is allowed
              │
              └── Business policy?
                      ├── All-or-nothing → fix source, retry whole batch safely
                      └── Partial → report rejects, insert valid rows intentionally
```

## 27. Conclusion

**Statement atomicity** in PostgreSQL ensures a standard `INSERT` never leaves **half-committed results** when the statement fails: a single bad row causes every row of a multi-row `INSERT` to be rejected. Yet **multiple independent SQL statements**, **transactions**, **savepoints**, and **workflows with external services** operate at distinct boundaries and must be designed explicitly.

Three patterns to remember:

```sql
-- 1. Multiple rows in one INSERT: if one row fails an unhandled CHECK,
--    the entire INSERT fails; valid rows are not kept separately.
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (130, 'good130@example.test', 10, 1500),
    (131, 'bad131@example.test',  20, -1);
```

```sql
-- 2. Multiple statements that must succeed together: explicit transaction.
BEGIN;
-- INSERT into parent table...
-- INSERT into child table...
COMMIT;
-- If a mandatory step fails: ROLLBACK instead of COMMIT.
```

```sql
-- 3. Duplicate email intentionally skipped per business policy:
--    handle the specific unique conflict, never bypass FK/CHECK.
INSERT INTO constraint_lab_employees
    (employee_id, email, department_id, salary)
VALUES
    (132, 'an@example.test', 10, 1500)
ON CONFLICT (email) DO NOTHING
RETURNING employee_id, email;
```

Keep **database constraints** as your final safeguard, choose the right **atomicity scope**, treat `ON CONFLICT` as an **explicit business decision**, and **confirm success only after the expected state is durably committed**. Doing so ensures your inserts don't just “run,” but remain **recoverable, explainable, and reconcilable** when things go wrong.

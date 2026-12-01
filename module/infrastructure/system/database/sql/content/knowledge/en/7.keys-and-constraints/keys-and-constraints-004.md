# NOT NULL and Enforcing Mandatory Data

In an account registration system, a user record might not yet have an avatar or phone number, but it **must not lack a username**. The database needs to express the difference between **mandatory** and **optional** information. The `NOT NULL` constraint is the fundamental tool for enforcing this requirement on individual columns.

In SQL, `NULL` indicates that a value is absent or unknown in the corresponding column. When a column is declared `NOT NULL`, the database rejects operations that would set that column to `NULL`. However, `NOT NULL` **does not automatically check empty strings, whitespace, email formats, business-valid numeric ranges, or relationships across multiple columns**. To properly enforce mandatory data, you need to understand both what this constraint protects and its limits.

This lesson belongs to **Database SQL → Keys and Constraints**, using PostgreSQL as the primary DBMS in examples. The general principles apply broadly, though table alteration syntax and empty-string handling may differ in MySQL, SQL Server, SQLite, or Oracle.

## 1. What Is NULL and Why Do We Need NOT NULL?

Suppose a table stores user data:

| username | email | display_name |
| --- | --- | --- |
| `an` | `an@example.test` | `NULL` |
| `binh` | `binh@example.test` | `''` |
| `chi` | `chi@example.test` | `Chi` |

The `display_name` column allows users who have not entered a display name yet, so An's row can contain `NULL`. However, if `username` or `email` is mandatory data, the system must prevent them from being left blank in the `NULL` sense.

The following values have different meanings:

| Value | Meaning | What does `IS NULL` return? |
| --- | --- | --- |
| `NULL` | No value stored / unknown value | TRUE |
| `''` | Zero-length string | FALSE in PostgreSQL |
| `'   '` | String containing spaces | FALSE |
| `0` | Numeric value zero | FALSE |
| `FALSE` | Boolean false value | FALSE |
| `'NULL'` | String containing the text "NULL" | FALSE |

In PostgreSQL, `NULL` is distinct from both empty strings and whitespace strings. In Oracle Database, empty strings are normally treated as `NULL` in character columns, so examples involving `''` cannot be applied verbatim to Oracle.

The `NOT NULL` constraint helps the database enforce a **data invariant**: every valid row in the table must have a value in that column. The rule resides in the schema and applies to all write operations accepted by the database, regardless of whether they come from a website, a Java application, a SQL client, or a data import script.

## 2. Declaring NOT NULL When Creating a Table

### 2.1. Basic Syntax

In `CREATE TABLE`, place `NOT NULL` after the data type:

~~~sql
CREATE TABLE ten_bang (
    cot_bat_buoc VARCHAR(100) NOT NULL,
    cot_tuy_chon VARCHAR(100)
);
~~~

Here, `cot_bat_buoc` cannot accept `NULL`, while `cot_tuy_chon` can accept `NULL` by default in PostgreSQL. Explicitly writing the `NULL` keyword in a column definition is sometimes used to emphasize "nullable," though it is unnecessary in this example.

### 2.2. Sample Table with Both Mandatory and Optional Columns

Create the following table in the **practice PostgreSQL database**, where `lab_registrations_93` does not yet exist:

~~~sql
CREATE TABLE lab_registrations_93 (
    registration_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(40) NOT NULL,
    email VARCHAR(150) NOT NULL,
    display_name VARCHAR(80),
    status VARCHAR(12) NOT NULL DEFAULT 'PENDING',
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uq_lab_registrations_93_email UNIQUE (email),
    CONSTRAINT ck_lab_registrations_93_status
        CHECK (status IN ('PENDING', 'ACTIVE', 'LOCKED'))
);
~~~

Explanation:

| Column | Key Declaration | What Is Protected |
| --- | --- | --- |
| `registration_id` | `GENERATED ALWAYS AS IDENTITY PRIMARY KEY` | Auto-generated identifier, cannot be `NULL` due to primary key |
| `username` | `VARCHAR(40) NOT NULL` | Every row must have a non-`NULL` value |
| `email` | `VARCHAR(150) NOT NULL` | Mandatory value; separate `UNIQUE` prevents duplicate emails |
| `display_name` | `VARCHAR(80)` | May not have a display name yet |
| `status` | `NOT NULL DEFAULT 'PENDING'` | Disallows `NULL`; when omitted, uses the default status |
| `created_at` | `NOT NULL DEFAULT CURRENT_TIMESTAMP` | When not provided, server supplies creation time; disallows `NULL` |

`NOT NULL` and `UNIQUE` have different responsibilities: `NOT NULL` forbids missing values; `UNIQUE` prevents duplicates. PostgreSQL allows multiple `NULL` values in a standard `UNIQUE` column if that column is not `NOT NULL`, so when an email is both mandatory and unique, declare **both**.

`PRIMARY KEY` also requires key values to be non-`NULL`, so repeating `NOT NULL` on the primary key column is unnecessary in this example. For a composite primary key, **every component column** must have a non-`NULL` value.

### 2.3. Inserting Valid Data

Run:

~~~sql
INSERT INTO lab_registrations_93
    (username, email, display_name, status)
VALUES
    ('an',   'an@example.test',   NULL, 'ACTIVE'),
    ('binh', 'binh@example.test', '',   'PENDING'),
    ('chi',  'chi@example.test',  'Chi', DEFAULT);
~~~

In PostgreSQL, `DEFAULT` in the third row tells the DBMS to use the default value `'PENDING'`. Each row has non-`NULL` `username` and `email`; `display_name` is permitted to be `NULL` or an empty string because there is no `NOT NULL` on that column.

Inspect the data using a deterministic query order:

~~~sql
SELECT username, email, display_name, status
FROM lab_registrations_93
ORDER BY username;
~~~

| username | email | display_name | status |
| --- | --- | --- | --- |
| an | an@example.test | `NULL` | ACTIVE |
| binh | binh@example.test | `''` | PENDING |
| chi | chi@example.test | Chi | PENDING |

The two columns `registration_id` and `created_at` were populated automatically by the database because the `INSERT` statement omitted them. This is the result of `IDENTITY` and `DEFAULT`, **not `NOT NULL` auto-generating values**.

## 3. How NOT NULL Works on INSERT

### 3.1. Explicitly Inserting NULL into a Mandatory Column

~~~sql
-- INVALID: email is declared NOT NULL.
INSERT INTO lab_registrations_93 (username, email)
VALUES ('dung', NULL);
~~~

PostgreSQL rejects this with `null value in column ... violates not-null constraint`. The SQLSTATE code is typically **`23502`**. The `INSERT` does not add a new row to the table.

If replaced with a valid email value matching the type and existing rules, the statement can succeed:

~~~sql
-- Run only if you want to add practice data.
INSERT INTO lab_registrations_93 (username, email)
VALUES ('dung', 'dung@example.test');
~~~

### 3.2. Omitting a Mandatory Column Without DEFAULT

~~~sql
-- INVALID: email is omitted and has no DEFAULT value.
INSERT INTO lab_registrations_93 (username)
VALUES ('em');
~~~

When omitted, `email` has no default value so it evaluates to `NULL`; `NOT NULL` blocks the operation. **Not every omitted column gets auto-filled**: the outcome depends on a `DEFAULT` declaration or a dedicated auto-generation mechanism on the column.

### 3.3. Omitting a Mandatory Column That Has DEFAULT

~~~sql
-- VALID: status and created_at have DEFAULT.
INSERT INTO lab_registrations_93 (username, email)
VALUES ('ha', 'ha@example.test');
~~~

If you run this statement on the sample table, `status` becomes `'PENDING'` and `created_at` receives the timestamp. However, note:

~~~sql
-- INVALID: explicit NULL does NOT trigger DEFAULT.
INSERT INTO lab_registrations_93 (username, email, status)
VALUES ('lan', 'lan@example.test', NULL);
~~~

**Omitting a column** or writing `DEFAULT` is different from explicitly passing **`NULL`**. PostgreSQL does not substitute `DEFAULT` for an explicit `NULL` when a column is `NOT NULL`. If an application sends `NULL` because it forgot to set the field, the database raises an error instead of assuming "use the default."

### 3.4. Explicitly Using DEFAULT

~~~sql
INSERT INTO lab_registrations_93 (username, email, status)
VALUES ('minh', 'minh@example.test', DEFAULT);
~~~

This statement is valid if no other constraint is violated. The `status` value is taken from `DEFAULT 'PENDING'`. If the default definition changes later, the result of subsequent inserts may change accordingly.

**Note for the lab:** the valid insert statements in this section perform actual writes. To keep the table at exactly the original three users for later exercises, either just read the examples or test inside a transaction and `ROLLBACK`. Intentionally invalid inserts can put PostgreSQL's current transaction into an error state; you must `ROLLBACK` before running another statement in the same transaction.

## 4. How NOT NULL Works on UPDATE

Checks are not limited to `INSERT`. Any operation attempting to turn a mandatory column into `NULL` is also rejected.

~~~sql
-- INVALID: email is NOT NULL.
UPDATE lab_registrations_93
SET email = NULL
WHERE username = 'an';
~~~

`WHERE` matched a single record, yet the statement is still rejected because the **new value** violates the table definition. If an `UPDATE` omits `WHERE`, many rows may be affected; constraints are still checked, though a statement succeeding does not mean it updated the intended business entity.

Conversely, updating an optional column to `NULL` is valid:

~~~sql
BEGIN;

UPDATE lab_registrations_93
SET display_name = NULL
WHERE username = 'chi';

SELECT username, display_name
FROM lab_registrations_93
WHERE username = 'chi';

ROLLBACK;
~~~

This example only observes the temporary value inside a transaction. After `ROLLBACK`, Chi's record returns to its prior state. In PostgreSQL, an errored transaction must be rolled back before continuing; do not place an intentionally failing statement between commands you expect to run normally.

When resetting `status` to its default value, PostgreSQL supports:

~~~sql
BEGIN;

UPDATE lab_registrations_93
SET status = DEFAULT
WHERE username = 'an';

SELECT username, status
FROM lab_registrations_93
WHERE username = 'an';

ROLLBACK;
~~~

Inside the transaction, An gets `'PENDING'`; `ROLLBACK` undoes the update. `SET status = DEFAULT` differs from `SET status = NULL` because the column's default definition is used.

## 5. NOT NULL Does Not Check Every Meaning of "Required"

A non-`NULL` column can still contain unusable data. Consider `username VARCHAR(40) NOT NULL`:

~~~sql
-- Can be accepted by the current schema:
INSERT INTO lab_registrations_93 (username, email)
VALUES ('', 'empty-username@example.test');
~~~

In PostgreSQL, `''` is an empty string **distinct from `NULL`**. Because the schema has not declared a rule forbidding empty strings, `NOT NULL` alone does not reject this data. The following statement can also be accepted:

~~~sql
-- Whitespace is not NULL.
INSERT INTO lab_registrations_93 (username, email)
VALUES ('   ', 'spaces-username@example.test');
~~~

To distinguish levels of enforcement:

| Requirement | Is `NOT NULL` alone enough? | Additional rule typically needed |
| --- | --- | --- |
| Username must have a non-NULL value | Yes | — |
| Username must not be an empty string | No | `CHECK (username <> '')` or equivalent check |
| Username must not be all spaces | No | `CHECK (length(btrim(username)) > 0)` in PostgreSQL |
| Email must be properly formatted | No | Format validation per system rules |
| Email must be unique | No | `UNIQUE` |
| Age must be non-negative | No | `CHECK (age >= 0)` |
| Amount must be positive | No | `CHECK (amount > 0)` |
| Order must reference a real customer | No | `FOREIGN KEY` |

### 5.1. Combining NOT NULL with CHECK to Forbid Blank Strings

For a **new** table requiring non-blank usernames, you can declare:

~~~sql
CREATE TABLE lab_usernames_strict_93 (
    user_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username VARCHAR(40) NOT NULL,
    CONSTRAINT ck_lab_usernames_strict_93_nonblank
        CHECK (length(btrim(username)) > 0)
);
~~~

In PostgreSQL, `btrim(username)` strips ordinary spaces from both ends; `length(...) > 0` requires characters to remain after trimming. Special whitespace characters outside the character set `btrim` handles by default may require dedicated normalization rules.

The two constraints work together as follows:

- `NOT NULL` blocks `NULL` values.
- `CHECK` blocks empty strings and strings consisting only of spaces handled by `btrim`.

Do not rely **only** on `CHECK (length(btrim(username)) > 0)` to guarantee non-`NULL`. Under SQL's three-valued logic, `CHECK` accepts **TRUE** and also does not reject **UNKNOWN**. If `username` is `NULL`, the expression evaluates to `UNKNOWN` and can slip past `CHECK` alone. Hence the `NOT NULL` constraint is required.

### 5.2. Numeric 0 and Boolean FALSE Are Valid Data

An application may have `quantity INTEGER NOT NULL` and `is_active BOOLEAN NOT NULL`. In that case, `0` and `FALSE` are **real values**, not "missing data." If business rules forbid negative quantities, add `CHECK (quantity >= 0)`. If business rules require a user to agree to terms, `consent BOOLEAN NOT NULL` still permits `FALSE`; an appropriate rule is needed if consent is a precondition for an action.

Therefore, "must have data" should not be confused with "any value other than 0 or FALSE is valid."

## 6. How Are NULL, DEFAULT, PRIMARY KEY, UNIQUE, and FOREIGN KEY Related?

Constraints are layered rules that work together, not substitutes for one another.

### 6.1. NOT NULL and DEFAULT

`DEFAULT` answers **"if no value is provided, what should be used?"** `NOT NULL` answers **"is NULL accepted?"**

~~~sql
status VARCHAR(12) NOT NULL DEFAULT 'PENDING'
~~~

This allows omitting `status` in `INSERT`, while protecting the column from explicit `NULL`. A `DEFAULT NULL` or having no default does not automatically satisfy `NOT NULL`.

### 6.2. NOT NULL and PRIMARY KEY

A primary key guarantees each row has a unique, non-`NULL` identifier; multiple columns can form a composite primary key. Example:

~~~sql
CREATE TABLE lab_enrollments_93 (
    student_id INTEGER,
    course_id INTEGER,
    enrolled_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (student_id, course_id)
);
~~~

In PostgreSQL, neither `student_id` nor `course_id` can accept `NULL` because of `PRIMARY KEY`, even without writing `NOT NULL` on each column line. This is a property of primary keys, not an automatic rule of all keys.

### 6.3. NOT NULL and UNIQUE

`UNIQUE` primarily prevents duplicate values according to DBMS semantics. In PostgreSQL, a `UNIQUE` column **can contain multiple `NULL`s** by default, unless configured with a different rule (PostgreSQL supports the `NULLS NOT DISTINCT` option). Therefore:

~~~sql
email VARCHAR(150) NOT NULL UNIQUE
~~~

is a suitable choice when an email must exist and be unique. Whereas:

~~~sql
email VARCHAR(150) UNIQUE
~~~

allows unknown emails to be stored as `NULL`, fitting cases where email is optional and unique once provided.

### 6.4. NOT NULL and FOREIGN KEY

Suppose an order **must** have a customer:

~~~sql
CREATE TABLE lab_orders_93 (
    order_id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    amount NUMERIC(12, 2) NOT NULL CHECK (amount >= 0),
    CONSTRAINT fk_lab_orders_93_customer
        FOREIGN KEY (customer_id)
        REFERENCES lab_customers_93(customer_id)
);
~~~

This example **assumes the table `lab_customers_93` already exists** with a valid `customer_id` key, so use it as a schema template rather than running it standalone without creating the referenced table first.

`NOT NULL` ensures each order has a `customer_id` value; `FOREIGN KEY` ensures that value references a valid customer. If `NOT NULL` is omitted, many DBMSs allow a single-column foreign key to hold `NULL` to represent an optional relationship. Thus, **having a foreign key does not mean the relationship is mandatory**.

## 7. Inspecting Which Columns Are Mandatory in the Schema

Do not look only at sample data and guess column properties. In PostgreSQL, you can query standard metadata via `information_schema.columns`:

~~~sql
SELECT
    column_name,
    data_type,
    is_nullable,
    column_default,
    is_identity
FROM information_schema.columns
WHERE table_schema = current_schema()
  AND table_name = 'lab_registrations_93'
ORDER BY ordinal_position;
~~~

`is_nullable = 'NO'` indicates the column disallows `NULL`; `'YES'` indicates it can accept `NULL` according to column metadata. `column_default` and `is_identity` describe whether values are supplied when omitted by a statement; they are not synonymous with mandatory presence.

To accurately observe missing vs. populated rows:

~~~sql
SELECT
    COUNT(*) AS tong_hang,
    COUNT(display_name) AS co_display_name_khac_null,
    COUNT(*) FILTER (WHERE display_name IS NULL) AS thieu_display_name,
    COUNT(*) FILTER (WHERE display_name = '') AS display_name_rong
FROM lab_registrations_93;
~~~

If the original three sample rows are still intact, the result is:

| tong_hang | co_display_name_khac_null | thieu_display_name | display_name_rong |
| ---: | ---: | ---: | ---: |
| 3 | 2 | 1 | 1 |

`COUNT(*)` counts all rows; `COUNT(column)` skips `NULL` while still counting `''`. This is a useful way to distinguish **missing values** from **present values that are meaningless in the business domain**.

## 8. Adding NOT NULL to a Table That Already Has Data

In real applications, a column may initially allow `NULL` and later become mandatory due to a business change. You cannot simply alter the DDL while ignoring existing rows.

### 8.1. Example of an Old Table Containing NULL Data

Create a dedicated table for the migration scenario:

~~~sql
CREATE TABLE lab_tasks_legacy_93 (
    task_id INTEGER PRIMARY KEY,
    title VARCHAR(100) NOT NULL,
    task_status VARCHAR(20)
);

INSERT INTO lab_tasks_legacy_93 (task_id, title, task_status)
VALUES
    (1, 'Viet tai lieu', 'OPEN'),
    (2, 'Kiem thu', NULL),
    (3, 'Trien khai', 'DONE');
~~~

Currently `task_status` allows `NULL`. If you run:

~~~sql
-- INVALID while the table still has NULL task_status rows.
ALTER TABLE lab_tasks_legacy_93
ALTER COLUMN task_status SET NOT NULL;
~~~

PostgreSQL rejects this because at least one row violates the new rule.

### 8.2. Controlled Migration Process

**Step 1 — Count missing values:**

~~~sql
SELECT COUNT(*) AS so_hang_null
FROM lab_tasks_legacy_93
WHERE task_status IS NULL;
~~~

Result: **1**.

**Step 2 — Decide on a business-valid resolution.** You may re-verify the source data, have an administrator fill it in, or assign a default status **if the business confirms that is accurate**. Never arbitrarily assign `'DONE'` or `'OPEN'` when the true status is unknown.

Suppose the approved rule is "tasks without a status shall be treated as `PENDING`"; you can write:

~~~sql
UPDATE lab_tasks_legacy_93
SET task_status = 'PENDING'
WHERE task_status IS NULL;
~~~

**Step 3 — Verify no violating rows remain:**

~~~sql
SELECT COUNT(*) AS so_hang_null
FROM lab_tasks_legacy_93
WHERE task_status IS NULL;
~~~

Result: **0**.

**Step 4 — Add the constraint:**

~~~sql
ALTER TABLE lab_tasks_legacy_93
ALTER COLUMN task_status SET NOT NULL;
~~~

**Step 5 — If needed, define a DEFAULT for new inserts:**

~~~sql
ALTER TABLE lab_tasks_legacy_93
ALTER COLUMN task_status SET DEFAULT 'PENDING';
~~~

Note that `SET DEFAULT` **does not automatically update existing rows that already had `NULL`**. It only supplies a value when an `INSERT` or `UPDATE ... SET column = DEFAULT` triggers the default at the appropriate time.

### 8.3. Adding a NOT NULL Column to a Table That Already Has Rows

The following statement in PostgreSQL normally fails if the table already has data and the new column has no way to generate a value:

~~~sql
-- INVALID if the table is non-empty and the new column has no default value.
ALTER TABLE lab_tasks_legacy_93
ADD COLUMN source_code VARCHAR(30) NOT NULL;
~~~

If business rules allow all existing rows to carry the source `'LEGACY'`, you can do:

~~~sql
ALTER TABLE lab_tasks_legacy_93
ADD COLUMN source_code VARCHAR(30) NOT NULL DEFAULT 'LEGACY';
~~~

Or roll it out in stages: add a nullable column, verify/backfill appropriate data, confirm no `NULL`s remain, then `SET NOT NULL`. The choice depends on historical data and online schema change capabilities in the live system.

**Operational impact:** altering constraints on large tables may require scanning data, waiting on locks, and affecting concurrent write sessions. For production systems, plan the migration, deploy application code that already supplies the mandatory value, monitor errors, and prepare an operational rollout plan. The examples above are for small tables in a practice environment.

## 9. When the Mandatory Requirement Is Conditional

Sometimes a column is required only in a specific state. For example, **only when a request is approved (`APPROVED`) must it have a reviewer**.

`reviewer` cannot be declared `NOT NULL` if pending requests are allowed not to have a reviewer yet. A conditional `CHECK` rule fits better:

~~~sql
CREATE TABLE lab_approvals_93 (
    approval_id INTEGER PRIMARY KEY,
    approval_status VARCHAR(12) NOT NULL
        CHECK (approval_status IN ('PENDING', 'APPROVED', 'REJECTED')),
    reviewer VARCHAR(80),
    CONSTRAINT ck_lab_approvals_93_reviewer_required
        CHECK (
            approval_status <> 'APPROVED'
            OR reviewer IS NOT NULL
        )
);
~~~

When `approval_status = 'APPROVED'`, the expression on the left of `OR` is FALSE; thus `reviewer IS NOT NULL` must be TRUE. For `PENDING` or `REJECTED`, `reviewer` is allowed to be `NULL`.

If the reviewer name must also be non-blank, you can add an empty-string check or normalize it in the application. This case shows that **mandatory** can be a table-wide rule for a column or a rule restricted to **a subset of rows**.

## 10. Database NOT NULL vs. Application Input Validation

Suppose an API receives a user creation request:

~~~json
{
  "username": "an",
  "email": null,
  "displayName": "An"
}
~~~

The application can validate early and return a friendly message such as "Email is required." Yet if an application check is bypassed or data arrives from another script or service, the `NOT NULL` constraint in the database still protects the table's invariant.

Three layers can be distinguished:

| Layer | Role | Example |
| --- | --- | --- |
| User interface | Guides input, flags errors immediately in forms | Email field marked as required |
| API / business logic | Explains input conditions and contextual rules | Username must not be all spaces |
| Database / schema | Enforces core data rules across all write paths | `email NOT NULL`, `UNIQUE`, `CHECK`, `FOREIGN KEY` |

In practice, a JSON field may be **omitted**, explicitly sent as `null`, or contain an empty string. The application's data mapping layer decides how those three cases become SQL values. If the application inserts an empty string instead of `NULL`, the database may accept it even though the user entered no useful data. If the application always includes `status = NULL` in an insert, `DEFAULT 'PENDING'` will not be used.

When encountering a `NOT NULL` error, trace the actual source of the `NULL`: client omitted the field, mapper assigned `null`, an `UPDATE` cleared the value, or a migration missed backfilling data. **Fix the input data and validation at the right layer** rather than dropping the constraint just to make the error disappear.

## 11. Differences Across SQL DBMSs

Major DBMSs all support the `NOT NULL` column concept, but column-alteration syntax and certain value rules differ.

| DBMS | Declaration at Table Creation | Typical Way to Alter an Existing Column to NOT NULL | Notes |
| --- | --- | --- | --- |
| PostgreSQL | `name VARCHAR(50) NOT NULL` | `ALTER TABLE t ALTER COLUMN name SET NOT NULL;` | Existing NULL data must be handled first; provides `information_schema.columns` |
| MySQL | `name VARCHAR(50) NOT NULL` | `ALTER TABLE t MODIFY COLUMN name VARCHAR(50) NOT NULL;` | `MODIFY COLUMN` must restate the full column definition; behavior depends on version/SQL mode |
| SQL Server | `name VARCHAR(50) NOT NULL` | `ALTER TABLE t ALTER COLUMN name VARCHAR(50) NOT NULL;` | Must specify column type; existing NULL data blocks conversion |
| SQLite | `name TEXT NOT NULL` | Usually requires rebuilding the table to change a column constraint | `ALTER TABLE` supports limited operations; migrations must copy and verify data |
| Oracle | `name VARCHAR2(50) NOT NULL` | `ALTER TABLE t MODIFY (name NOT NULL);` | Empty character strings are generally treated as NULL, so `''` examples differ from PostgreSQL |

The commands in the table **are not a single cross-DBMS script**. Choose the exact syntax for the database and version you are using.

For MySQL specifically, SQL mode and default settings can affect how missing or invalid values are handled. Do not rely on compatibility-mode auto-filling or warnings as a substitute for clear data definitions. In SQLite, `PRIMARY KEY` on standard rowid tables has some historical exceptions regarding `NULL`; if you must guarantee non-`NULL` identifiers in every case, check the table type and explicit declarations.

## 12. Practice Exercises and Answers

Assume `lab_registrations_93` is still in its initial state with three users: An, Bình, and Chi. Predict the output **before running** any command, especially statements that modify data. For statements with side effects, use a separate test database and `ROLLBACK` where appropriate.

### Exercise 1 — Classifying Mandatory Columns

Given the DDL:

~~~sql
CREATE TABLE lab_bookings_93 (
    booking_id INTEGER PRIMARY KEY,
    customer_name VARCHAR(80) NOT NULL,
    customer_note TEXT,
    seats INTEGER NOT NULL DEFAULT 1
);
~~~

Which columns cannot accept `NULL`? Can `customer_note` accept `NULL`? If only `booking_id` and `customer_name` are inserted, what value does `seats` get?

**Answer:** `booking_id` cannot be `NULL` due to the primary key; `customer_name` and `seats` have `NOT NULL`; `customer_note` can be `NULL`. If `seats` is omitted, it receives `DEFAULT 1`.

### Exercise 2 — Why Is the INSERT Rejected?

~~~sql
INSERT INTO lab_registrations_93 (username, email, status)
VALUES ('nam', 'nam@example.test', NULL);
~~~

**Answer:** `status` is `NOT NULL`. Even though it has `DEFAULT 'PENDING'`, an **explicit** `NULL` violates the constraint. You can omit `status` or write `DEFAULT` instead of `NULL`.

### Exercise 3 — How Does NULL Differ from an Empty String?

~~~sql
SELECT
    COUNT(*) FILTER (WHERE display_name IS NULL) AS so_null,
    COUNT(*) FILTER (WHERE display_name = '') AS so_rong
FROM lab_registrations_93;
~~~

**Answer:** `so_null = 1` (An), `so_rong = 1` (Bình), assuming the table has not been modified. `display_name IS NOT NULL` still selects Bình because an empty string is not `NULL` in PostgreSQL.

### Exercise 4 — Adding a Constraint to Existing Data

The `lab_tasks_legacy_93` table has one row with `task_status IS NULL`. Can you immediately run `ALTER COLUMN task_status SET NOT NULL`? If business rules confirm all missing statuses should become `PENDING`, what needs to be done?

**Answer:** You cannot add the constraint while violating rows remain. You must inspect `NULL` rows, update them according to business rules, confirm no `NULL` rows remain, and then run `ALTER TABLE ... ALTER COLUMN ... SET NOT NULL`. Depending on needs, you can also add `DEFAULT 'PENDING'` for future operations.

### Exercise 5 — Choosing Constraints Based on Requirements

An accounts table has these requirements:

1. `email` must always have a value.
2. Two accounts must not share the same email.
3. `age` may be unknown; when provided, it must not be negative.
4. `username` must not contain only spaces.

**Reference solution (PostgreSQL):**

~~~sql
CREATE TABLE lab_accounts_checked_93 (
    account_id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    email VARCHAR(150) NOT NULL UNIQUE,
    age INTEGER CHECK (age >= 0),
    username VARCHAR(40) NOT NULL
        CHECK (length(btrim(username)) > 0)
);
~~~

`age` is not `NOT NULL` because the requirement allows it to be unknown; `CHECK (age >= 0)` validates supplied values. `username` needs both `NOT NULL` and `CHECK` to prevent `NULL`, empty strings, and ordinary all-whitespace strings.

### Exercise 6 — Conditional Mandatory Rule by Status

Requirement: "When `order_status = 'SHIPPED'`, `shipped_at` must be non-`NULL`; other statuses are allowed to have no shipping timestamp yet." Should `shipped_at` be declared `NOT NULL` for all rows?

**Answer:** No, because that would forbid `NULL` even on unshipped orders. You can set `order_status NOT NULL` and write a conditional constraint:

~~~sql
CHECK (
    order_status <> 'SHIPPED'
    OR shipped_at IS NOT NULL
)
~~~

This rule checks for the presence of a shipping timestamp when the status is `SHIPPED`. If there are additional requirements on timestamps or state transitions, add corresponding rules.

## 13. Key Takeaways

- **`NOT NULL` ensures a column never contains `NULL`** in valid rows, enforced on both inserts and updates.
- **`NULL` is distinct from `''`, `0`, and `FALSE`** in PostgreSQL. To validate string contents, format, or value ranges, use dedicated rules such as `CHECK` and business validation.
- **`DEFAULT` and `NOT NULL` serve two different roles.** Omitting a column or using `DEFAULT` triggers the default value; passing an explicit `NULL` is still blocked if the column is `NOT NULL`.
- **`PRIMARY KEY` implies non-`NULL`; `UNIQUE` and `FOREIGN KEY` do not automatically make a column mandatory.**
- **Adding `NOT NULL` to a table with existing data requires handling `NULL` rows first.** Agree on the replacement data semantics; never invent dummy values just to bypass the constraint.
- **Application and database should enforce "mandatory" at their respective layers.** The application gives user-facing feedback; the schema protects core data invariants.

When designing a column, ask yourself: **"Can this value be unknown? If it cannot be missing, is the rule merely non-NULL, or does it also require valid content, range, and relationships?"** Answering both parts clearly will help you choose `NOT NULL` and its companion constraints accurately.

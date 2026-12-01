# BEFORE, AFTER, and INSTEAD OF Across DBMSs

A **trigger** is a block of logic automatically fired by a database management system when a defined event occurs on a table, view, or supported object. For DML, the three common timing modes are **BEFORE**, **AFTER**, and **INSTEAD OF**:

- **BEFORE**: runs before the corresponding write operation, suitable in engines that allow normalizing or validating `NEW` values before the row is written.
- **AFTER**: runs after the corresponding write operation has been performed within the context of the statement and transaction, commonly used for auditing or maintaining dependent data.
- **INSTEAD OF**: runs **in place of the direct DML operation** on the defined object, very useful when defining how writes behave through a complex view.

A foundational difference: **not every DBMS supports all three timings or the same firing granularity**. PostgreSQL supports `BEFORE`/`AFTER` per row or per statement on tables and `INSTEAD OF` per row on views; SQL Server primarily has statement-level `AFTER` and `INSTEAD OF` DML triggers; MySQL has `BEFORE` and `AFTER` per row on tables, with no `INSTEAD OF`; Oracle and SQLite each have their own options and limitations.

This lesson belongs to **Database SQL → Trigger → BEFORE, AFTER, and INSTEAD OF Across DBMSs**. The goal is to accurately understand timing, scope, old/new data, transaction effects, and implementation per DBMS, rather than forcing one trigger template onto every product.

## 1. Intuitive Example: Three Intervention Points

Suppose there is a staff table:

```text
staff_id | email                 | monthly_salary
---------+-----------------------+---------------
101      | An@Example.Test       | 1000.00
102      | Binh@Example.Test     | 1500.00
```

The application executes:

```sql
UPDATE staff
SET monthly_salary = 1200.00
WHERE staff_id = 101;
```

A trigger can participate at different stages:

```text
Application sends UPDATE
        │
        ▼
  BEFORE trigger
  - checks salary limits/rules
  - normalizes new columns if the DBMS allows
        │
        ▼
  Table UPDATE operation
  - checks related constraints
  - writes version/values per DBMS mechanics
        │
        ▼
  AFTER trigger
  - writes audit record
  - updates dependent data
        │
        ▼
  End of statement and transaction
  - COMMIT or ROLLBACK
```

If the application updates through a **view**, `INSTEAD OF` can replace the default write behavior:

```text
Application: UPDATE v_staff_directory
        │
        ▼
INSTEAD OF UPDATE on view
        │
        ├─ locates corresponding base-table row
        ├─ checks which columns are editable
        └─ executes UPDATE on base table
                 │
                 ├─ BEFORE UPDATE on base table
                 └─ AFTER UPDATE on base table
```

The diagram only illustrates the conceptual flow. Each specific DBMS has its own rules for row/statement scope, when AFTER is processed, constraints, and nested triggers.

## 2. Three Questions You Must Answer Before Writing a Trigger

A complete trigger definition must specify at least:

1. **Which event?** `INSERT`, `UPDATE`, `DELETE`, or another DBMS-supported event.
2. **Which timing?** `BEFORE`, `AFTER`, or `INSTEAD OF`.
3. **Which level?** **Per row** (`FOR EACH ROW`) or **per statement** (`FOR EACH STATEMENT`/set-based model).

PostgreSQL example:

```sql
CREATE TRIGGER trg_staff_before
BEFORE INSERT OR UPDATE ON staff
FOR EACH ROW
EXECUTE FUNCTION normalize_staff();
```

Here:

- The triggering operation is `INSERT` or `UPDATE`.
- It runs before the row is written.
- It runs once for **each affected row**, not just once for the entire statement.

Do not read the word `BEFORE` in isolation and assume it carries the same semantics in SQL Server. SQL Server has no `BEFORE` DML trigger with this syntax.

## 3. Quick Comparison Table Across DBMSs

| DBMS | BEFORE DML | AFTER DML | INSTEAD OF DML | Notable firing scope |
| --- | --- | --- | --- | --- |
| **PostgreSQL** | Yes on tables, per row/statement | Yes on tables, per row/statement | Yes on views, **per row** | Has `NEW`/`OLD`, trigger functions; transition tables for certain AFTER triggers |
| **SQL Server** | **No** standard DML BEFORE trigger | Yes on tables | Yes on **tables or views** | DML triggers are **statement-level**, using `inserted`/`deleted` row sets |
| **MySQL** | Yes on tables | Yes on tables | **No** | **FOR EACH ROW** only for DML triggers |
| **Oracle Database** | Yes on tables, per row/statement | Yes on tables, per row/statement | Yes on views via supported mechanism | Has `:NEW`/`:OLD`, compound triggers, mutating-table restrictions |
| **SQLite** | Yes, on tables | Yes, on tables | Yes, on views | DML triggers are **per row**, no statement-level DML triggers |
| **MariaDB** | Yes, on tables | Yes, on tables | **No** under common MySQL/MariaDB model | Row-level; syntax/privilege details vary by version |

This table lists primary DML capabilities. Some products also support **DDL triggers**, database/logon triggers, constraint triggers, triggers on special objects, or alternative mechanisms. Do not extrapolate from other trigger types to infer DML `BEFORE`/`AFTER`/`INSTEAD OF` syntax.

## 4. BEFORE: Validate or Transform Before Writing

With a PostgreSQL `BEFORE ... FOR EACH ROW` trigger, a trigger function can receive the proposed new row via `NEW`, modify it, and return `NEW` to proceed with the operation.

Business examples:

- Lowercase an email and trim leading/trailing whitespace.
- Populate an updated timestamp when writing.
- Validate new data and reject it if invalid.
- Apply a consistent transformation before data enters the table.

However, **triggers are not a default substitute for constraints**. Simple conditions like `salary >= 0` belong in a `CHECK` constraint or appropriate schema structure; triggers should only supplement logic that direct constraints cannot conveniently express.

### BEFORE Does Not Mean "Transaction Hasn't Started Yet"

A trigger executes within the statement/transaction context of the firing command. It does not run outside the transaction merely because it is named BEFORE.

If the transaction subsequently executes `ROLLBACK`, database changes performed by a BEFORE trigger are also rolled back according to the transactional storage engine's atomicity.

### BEFORE Does Not Necessarily See a Final Validated Record

Other mechanisms such as DEFAULTs, generated columns, other BEFORE triggers, constraints, or DBMS modifications can affect processing order. Do not assume a single BEFORE trigger can inspect every final state while ignoring constraints and trigger interactions.

## 5. AFTER: Record What Happened, Not That COMMIT Occurred

`AFTER` is commonly used when reacting to a change already performed at the corresponding DBMS processing stage:

- Writing an in-database audit entry.
- Updating a summary table or dependent relationship.
- Writing an event into an **outbox table** for the application to dispatch after commit.
- Checking an aggregate condition when supported by the DBMS and trigger design.
- Synchronizing metadata or child tables under a clear rule.

Crucial point:

**An AFTER trigger is not an "AFTER COMMIT trigger."**

Example:

```text
BEGIN
  UPDATE staff SET monthly_salary = 1200 WHERE staff_id = 101
    └─ AFTER UPDATE trigger inserts audit record
ROLLBACK
```

If both the staff table and audit table reside in the same transactional database/transaction, rolling back undoes both the salary update and the audit record.

An audit meant to track **committed changes** can rely on this consistent rollback behavior. However, if you want to record every **failed attempt** or rolled-back operation, a standard transactional audit **does not satisfy that goal on its own**; you need an appropriate logging mechanism independent of rollback and carefully designed.

### AFTER Does Not Allow Arbitrarily Modifying NEW

In PostgreSQL, the return value from an `AFTER ROW` trigger function is ignored for row modification; it is not the place to edit `NEW` like `BEFORE ROW`. In Oracle, `:NEW` cannot be assigned in `AFTER ROW` as in `BEFORE ROW`. Engines differ in their respective rules.

If data must be normalized **before storage**, use BEFORE where supported by the DBMS, or implement explicit normalization in the application/write layer.

## 6. INSTEAD OF: Define How DML Executes in Place of the Target Object

`INSTEAD OF` plays a very different role: it does not simply run earlier than AFTER; it **replaces the standard DML action on the object the trigger is attached to**.

Suppose a view joins staff and departments:

```sql
CREATE VIEW staff_directory AS
SELECT s.staff_id, s.email, s.monthly_salary, d.department_name
FROM staff AS s
JOIN departments AS d
  ON d.department_id = s.department_id;
```

The application wants to run:

```sql
UPDATE staff_directory
SET monthly_salary = 1200
WHERE staff_id = 101;
```

A join view generally lacks an unambiguous rule to update columns coming from multiple base tables. An `INSTEAD OF UPDATE` trigger can define:

1. Which source table is permitted to be updated.
2. Which key uniquely identifies a staff member.
3. Which view columns are read-only.
4. Conditions for rejecting an invalid update.
5. How affected row counts are reported.

If the trigger does not execute the required update operations itself, **the DBMS will not automatically perform the base-table UPDATE for you** just because the trigger ran.

### INSTEAD OF Is Not Equivalent to BEFORE

A `BEFORE` trigger on a table participates in the default write path. An `INSTEAD OF` trigger takes responsibility for **performing the work** the DML intended. Thus, a buggy definition can make a statement "succeed" without changing any base-table data.

---

## 7. Row-Level vs. Statement-Level: An Axis Independent of Timing

A statement:

```sql
UPDATE staff
SET monthly_salary = monthly_salary * 1.05
WHERE department_id = 10;
```

may modify **500 rows**.

### Row-Level

A `FOR EACH ROW` trigger can fire **500 times** for those 500 rows. Each invocation receives that row's context such as `OLD` and `NEW`, depending on event and DBMS.

### Statement-Level

A statement-level trigger fires **once** for that statement, not 500 times. If it needs to inspect the affected rows, engines like SQL Server provide `inserted`/`deleted`, while PostgreSQL provides **transition tables** for certain AFTER triggers.

| Scenario | Row-level | Statement-level |
| --- | --- | --- |
| UPDATE affects 500 rows | Can run 500 times | Runs once for the UPDATE statement |
| UPDATE affects 0 rows | No rows to fire row trigger | Statement trigger can still run per DBMS semantics |
| Normalize each email individually | Usually fits BEFORE ROW | Requires set-based design or other logic |
| Write one audit entry for the whole batch | Can create 500 rows unless controlled | Can aggregate the batch if the engine exposes the row set |
| SQL Server | No row-level DML triggers | Has statement-level DML triggers |

**An `AFTER` trigger does not state by itself whether it is row-level or statement-level.** You must check the syntax and DBMS.

## 8. OLD, NEW, and Trigger Logical Temp Tables

To inspect before/after values, each engine has its own mechanism:

| Product / context | Old row | New row |
| --- | --- | --- |
| PostgreSQL ROW | `OLD.column` | `NEW.column` |
| Oracle ROW | `:OLD.column` | `:NEW.column` |
| MySQL ROW | `OLD.column` | `NEW.column` |
| SQLite ROW | `OLD.column` | `NEW.column` |
| SQL Server DML | Logical table `deleted` | Logical table `inserted` |

### Relationship with DML Operations

| Operation | Old data | New data |
| --- | --- | --- |
| `INSERT` | No old row for the new row | New row present |
| `UPDATE` | Row before edit | Row after edit |
| `DELETE` | Deleted row | No new row |

Do not attempt to access `OLD` as a meaningful row in `INSERT` or `NEW` as a meaningful row in `DELETE`.

For SQL Server, `inserted` and `deleted` are **row sets**, not two scalar variables. A single statement can modify many rows or zero rows.

### Did a Column's Value Actually Change?

`UPDATE salary = salary` is still an UPDATE statement. A trigger can fire even when the assigned value equals the old value.

To act only when data truly differs, compare old and new values. PostgreSQL has:

```sql
OLD.monthly_salary IS DISTINCT FROM NEW.monthly_salary
```

This handles `NULL` cleanly compared to `OLD.value <> NEW.value`. Syntax and NULL-comparison behavior vary across DBMSs.

---

## 9. PostgreSQL Practice: Preparing Tables and Data

The examples in Sections 9–20 use **PostgreSQL**. Run them in a **separate lab schema/database**, never on production tables.

To observe triggers, we create:

- `lab_departments_351`: departments.
- `lab_staff_351`: staff members.
- `lab_staff_audit_351`: data audit log.
- A **BEFORE ROW trigger** to normalize email and update the timestamp.
- An **AFTER ROW trigger** to write audits.
- An **INSTEAD OF UPDATE trigger** on a join view.

Create tables:

```sql
CREATE TABLE lab_departments_351 (
    department_id   INTEGER PRIMARY KEY,
    department_name TEXT NOT NULL UNIQUE
);

CREATE TABLE lab_staff_351 (
    staff_id       INTEGER PRIMARY KEY,
    department_id  INTEGER NOT NULL
                   REFERENCES lab_departments_351(department_id),
    email          TEXT NOT NULL UNIQUE,
    monthly_salary NUMERIC(12, 2) NOT NULL
                   CHECK (monthly_salary >= 0),
    active         BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

CREATE TABLE lab_staff_audit_351 (
    audit_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    staff_id    INTEGER NOT NULL,
    operation   TEXT NOT NULL,
    old_salary  NUMERIC(12, 2),
    new_salary  NUMERIC(12, 2),
    changed_at  TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);

INSERT INTO lab_departments_351 (
    department_id, department_name
)
VALUES
    (10, 'Engineering'),
    (20, 'Operations');
```

The audit table **has no foreign key requiring `staff_id` to still exist**. This is intentional in the example: audit records for deleted staff members can still be retained per retention policy. In a real system, you must define security and retention responsibilities for this data.

## 10. PostgreSQL BEFORE INSERT OR UPDATE FOR EACH ROW

Trigger function written in PL/pgSQL:

```sql
CREATE OR REPLACE FUNCTION lab_staff_normalize_fn_351()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.email := lower(btrim(NEW.email));

    IF NEW.email = '' THEN
        RAISE EXCEPTION
            'Email cannot be empty after normalization';
    END IF;

    NEW.updated_at := clock_timestamp();

    RETURN NEW;
END;
$$;
```

Trigger definition:

```sql
CREATE TRIGGER lab_staff_before_write_351
BEFORE INSERT OR UPDATE ON lab_staff_351
FOR EACH ROW
EXECUTE FUNCTION lab_staff_normalize_fn_351();
```

### Explanation

- `BEFORE INSERT OR UPDATE`: runs before inserting or updating.
- `FOR EACH ROW`: invokes the function separately for each affected row.
- `NEW.email`: the email value the row is about to receive.
- `lower(btrim(...))`: lowercases and trims leading/trailing spaces.
- `NEW.updated_at`: records the trigger execution timestamp.
- `RETURN NEW`: tells PostgreSQL to continue processing the row with the modified values.

### What Do RETURN NEW, OLD, or NULL Mean?

In PostgreSQL, in a **BEFORE ROW trigger** for `INSERT`/`UPDATE`, `RETURN NEW` is normally the right choice to continue with the modified operation.

Returning `NULL` from a BEFORE ROW trigger **skips the operation for that row**. This is a powerful behavior that can result in fewer updated rows than expected and affect downstream triggers.

For BEFORE DELETE, the function usually returns `OLD` to proceed with the deletion, or `NULL` to skip that row. Do not use `RETURN NEW` as a blind template across all events without checking `TG_OP`.

### When Should You Reject with RAISE?

A `RAISE EXCEPTION` fails the statement and puts the transaction into an aborted state per PostgreSQL rules (requiring rollback or rolling back to a suitable savepoint). This differs from **`RETURN NULL`**, which skips the row via trigger mechanics rather than throwing an exception.

If a value must be valid, a **constraint or exception** is usually far more transparent than silently dropping bad rows.

---

## 11. PostgreSQL AFTER INSERT/UPDATE/DELETE FOR EACH ROW

Create the audit-writing function:

```sql
CREATE OR REPLACE FUNCTION lab_staff_audit_fn_351()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO lab_staff_audit_351 (
            staff_id, operation, old_salary, new_salary
        )
        VALUES (
            NEW.staff_id, 'INSERT', NULL, NEW.monthly_salary
        );

    ELSIF TG_OP = 'UPDATE' THEN
        INSERT INTO lab_staff_audit_351 (
            staff_id, operation, old_salary, new_salary
        )
        VALUES (
            NEW.staff_id, 'UPDATE',
            OLD.monthly_salary, NEW.monthly_salary
        );

    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO lab_staff_audit_351 (
            staff_id, operation, old_salary, new_salary
        )
        VALUES (
            OLD.staff_id, 'DELETE', OLD.monthly_salary, NULL
        );
    END IF;

    -- For PostgreSQL AFTER ROW triggers,
    -- the return value is not used to alter the target row.
    RETURN NULL;
END;
$$;
```

Register the trigger:

```sql
CREATE TRIGGER lab_staff_after_write_351
AFTER INSERT OR UPDATE OR DELETE ON lab_staff_351
FOR EACH ROW
EXECUTE FUNCTION lab_staff_audit_fn_351();
```

### What Is TG_OP?

Inside a PostgreSQL trigger function, `TG_OP` indicates the firing operation: `INSERT`, `UPDATE`, `DELETE`, or `TRUNCATE` in appropriate contexts.

By branching on it, we avoid accessing `OLD` during `INSERT` or `NEW` during `DELETE`.

### AFTER Means Values Have Already Been Normalized

A row inserted into `lab_staff_351` passes through the BEFORE trigger that normalizes its email, then is written; the AFTER trigger observes the updated state within that processing context.

However, an AFTER trigger is not proof that the transaction committed. If the transaction rolls back, audit records in the same transaction roll back as well.

### Audit Every UPDATE or Only Salary UPDATEs?

The function above logs an audit on **every row UPDATE**, even if only `active` changed or the same `monthly_salary` was reassigned. If business requirements only want to audit actual salary changes, you can create **another trigger** or add a condition:

```sql
WHEN (OLD.monthly_salary IS DISTINCT FROM NEW.monthly_salary)
```

Example:

```sql
-- Illustrative template; do not add a duplicate trigger
-- on the lab table currently in use.
CREATE TRIGGER salary_change_only
AFTER UPDATE ON some_staff_table
FOR EACH ROW
WHEN (OLD.monthly_salary IS DISTINCT FROM NEW.monthly_salary)
EXECUTE FUNCTION some_salary_audit_function();
```

You must distinguish **an UPDATE event running** from **a column value actually changing**.

---

## 12. Executing INSERT and UPDATE in the PostgreSQL Lab

Insert two staff members after registering the BEFORE/AFTER triggers:

```sql
INSERT INTO lab_staff_351 (
    staff_id, department_id, email, monthly_salary, active
)
VALUES
    (101, 10, '  AN@EXAMPLE.TEST  ', 1000.00, TRUE),
    (102, 20, 'Binh@Example.Test', 1500.00, TRUE);
```

Read the table:

```sql
SELECT staff_id, department_id, email,
       monthly_salary, active, updated_at
FROM lab_staff_351
ORDER BY staff_id;
```

Employee 101's email becomes `an@example.test` and 102's becomes `binh@example.test`.

Check the audit table:

```sql
SELECT staff_id, operation, old_salary, new_salary
FROM lab_staff_audit_351
ORDER BY audit_id;
```

Since there were two INSERTs, the audit table has two `INSERT` rows assuming no other operations ran.

### UPDATE Inside a Test Transaction

```sql
BEGIN;

UPDATE lab_staff_351
SET monthly_salary = 1200.00
WHERE staff_id = 101;

SELECT staff_id, email, monthly_salary
FROM lab_staff_351
WHERE staff_id = 101;

SELECT staff_id, operation, old_salary, new_salary
FROM lab_staff_audit_351
ORDER BY audit_id;

ROLLBACK;
```

Within the transaction, the audit table gains an `UPDATE` row for 101 with `old_salary=1000` and `new_salary=1200`. After `ROLLBACK`, both the salary edit and the audit entry generated by the UPDATE are reverted.

### Checking Constraints

```sql
-- DO NOT run inside a transaction with other uncommitted work:
-- This statement intentionally triggers a CHECK error.
--
-- INSERT INTO lab_staff_351
--     (staff_id, department_id, email, monthly_salary)
-- VALUES
--     (103, 10, 'bad@example.test', -5);
```

`CHECK (monthly_salary >= 0)` protects the data even though an equivalent check is absent from the BEFORE trigger.

---

## 13. PostgreSQL INSTEAD OF UPDATE on a Join View

Join views generally do not have automatic rules for updating base tables in all cases. We will define an explicit policy:

- Allow changing `email`, `monthly_salary`, and `active`.
- Disallow changing `staff_id`, `department_id`, or `department_name` through the view.
- Locate the staff member via `OLD.staff_id`.
- Run an UPDATE on the base table so that the **base table's** BEFORE/AFTER triggers still fire.

Create the view:

```sql
CREATE VIEW lab_staff_directory_351 AS
SELECT
    s.staff_id,
    s.department_id,
    d.department_name,
    s.email,
    s.monthly_salary,
    s.active
FROM lab_staff_351 AS s
JOIN lab_departments_351 AS d
  ON d.department_id = s.department_id;
```

Create the INSTEAD OF function:

```sql
CREATE OR REPLACE FUNCTION lab_staff_directory_update_fn_351()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.staff_id IS DISTINCT FROM OLD.staff_id
       OR NEW.department_id IS DISTINCT FROM OLD.department_id
       OR NEW.department_name IS DISTINCT FROM OLD.department_name
    THEN
        RAISE EXCEPTION
            'Cannot change staff/department keys through view';
    END IF;

    UPDATE lab_staff_351 AS s
    SET email          = NEW.email,
        monthly_salary = NEW.monthly_salary,
        active         = NEW.active
    WHERE s.staff_id = OLD.staff_id;

    IF NOT FOUND THEN
        RETURN NULL;
    END IF;

    RETURN NEW;
END;
$$;
```

Attach the trigger to the **view**:

```sql
CREATE TRIGGER lab_staff_directory_instead_update_351
INSTEAD OF UPDATE ON lab_staff_directory_351
FOR EACH ROW
EXECUTE FUNCTION lab_staff_directory_update_fn_351();
```

### Test Run

```sql
BEGIN;

UPDATE lab_staff_directory_351
SET email = '  AN.NEW@EXAMPLE.TEST  ',
    monthly_salary = 1250.00
WHERE staff_id = 101;

SELECT staff_id, email, monthly_salary
FROM lab_staff_351
WHERE staff_id = 101;

SELECT staff_id, operation, old_salary, new_salary
FROM lab_staff_audit_351
WHERE staff_id = 101
ORDER BY audit_id;

ROLLBACK;
```

Inside the transaction:

1. The UPDATE on the view fires `INSTEAD OF UPDATE`.
2. The function executes an UPDATE on `lab_staff_351`.
3. The **table's** BEFORE trigger normalizes the email to `an.new@example.test`.
4. The **table's** AFTER trigger inserts an audit row for 101.
5. `ROLLBACK` reverts changes to both the base table and audit table.

### What RETURN NEW Means in PostgreSQL INSTEAD OF

For `INSTEAD OF ROW`, returning a non-`NULL` row (typically `NEW` on INSERT/UPDATE; `OLD` on DELETE) signals that the row was processed, affecting reported row counts and certain `RETURNING` behavior. Returning `NULL` indicates no operation was performed for that view row.

**Note:** `RETURN NEW` from the view function does not necessarily carry every final normalized value altered by a BEFORE trigger on the base table. If you need to return exact persisted values, design appropriate `RETURNING`/re-read logic rather than assuming the view's returned row always reflects base-table normalization.

### Why Must Editing department_name Be Prevented?

`department_name` comes from `lab_departments_351`. Allowing a department rename through a single employee row could accidentally rename the department for **every employee in that department**. The trigger must clearly specify editable columns and the target base-table keys.

---

## 14. PostgreSQL: Statement-Level BEFORE/AFTER

PostgreSQL supports **statement-level triggers**. Suppose we want to emit a notice whenever an UPDATE statement runs on `lab_staff_351`, even if the statement matches zero rows.

```sql
CREATE OR REPLACE FUNCTION lab_staff_update_statement_fn_351()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE NOTICE
        'UPDATE statement was executed on %',
        TG_TABLE_NAME;

    RETURN NULL;
END;
$$;

CREATE TRIGGER lab_staff_after_update_stmt_351
AFTER UPDATE ON lab_staff_351
FOR EACH STATEMENT
EXECUTE FUNCTION lab_staff_update_statement_fn_351();
```

Test it:

```sql
UPDATE lab_staff_351
SET monthly_salary = monthly_salary
WHERE staff_id = -1;
```

There is no staff member `-1`, so:

- **Row-level UPDATE** triggers on staff do not run for any row.
- The **statement-level AFTER UPDATE** trigger still runs for the statement event.

This matters when a trigger signals "a change occurred" or tracks batches: **an UPDATE statement does not guarantee at least one row was modified**.

### Do Not Use Statement Triggers to Infer Row Counts via TG_OP

`TG_OP = 'UPDATE'` only identifies the operation type; **it does not reveal how many rows were affected**.

To inspect the set of changed rows, PostgreSQL offers **transition relations** on eligible AFTER triggers, explained in the next section.

---

## 15. PostgreSQL Transition Tables for AFTER Triggers

Where supported by PostgreSQL, `REFERENCING OLD TABLE` or `NEW TABLE` lets an **AFTER trigger** access **the set of old/new rows** of the statement, instead of ambiguously re-querying the source table.

UPDATE example:

```sql
CREATE OR REPLACE FUNCTION lab_staff_update_batch_fn_351()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
DECLARE
    updated_count BIGINT;
BEGIN
    SELECT COUNT(*)
    INTO updated_count
    FROM new_rows;

    RAISE NOTICE
        'Number of staff rows in transition table: %',
        updated_count;

    RETURN NULL;
END;
$$;

CREATE TRIGGER lab_staff_after_update_batch_351
AFTER UPDATE ON lab_staff_351
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION lab_staff_update_batch_fn_351();
```

If an UPDATE affects 20 rows, `new_rows` represents the new row set associated with that statement.

### Notes on Limitations

- Transition tables are only available on eligible AFTER triggers and objects per PostgreSQL rules.
- For `UPDATE` triggers using transition relations, do not combine them with a column list `UPDATE OF col1,...` on the same trigger per PostgreSQL restrictions.
- This pattern does not apply uniformly to all constraint triggers, views, or foreign tables.
- Other trigger kinds and versions carry specific restrictions.

### Are Both Statement Triggers in Sections 14–15 Needed?

No. They were created separately to illustrate two distinct purposes. In real systems, avoid attaching multiple triggers merely to report the same event without clear necessity.

---

## 16. PostgreSQL: Multiple Triggers of the Same Type and Execution Order

If multiple PostgreSQL triggers **of the same kind and same event** exist on one object, PostgreSQL executes them **in alphabetical order by trigger name** per engine rules.

Example:

```text
BEFORE UPDATE:
  a_normalize_email
  b_set_updated_at
  c_validate_business_rule
```

One may notice that naming order affects logic when one trigger transforms `NEW` and another validates `NEW`.

However, relying on trigger naming order to coordinate a complex business sequence creates fragile dependencies. When steps belong together and order is a business requirement, consider **combining them into one function with explicit step order**, or orchestrating the write flow in the application/transaction layer.

**Do not carry PostgreSQL's alphabetical ordering rule over to MySQL, Oracle, or SQL Server.** Each engine has its own ordering mechanisms and options; some support `FOLLOWS`/`PRECEDES` or "first/last" with corresponding restrictions.

## 17. PostgreSQL Constraint Triggers and Deferred Timing

PostgreSQL offers **constraint triggers** in supported cases. This is a specialized form:

- It is an `AFTER ROW` trigger on a table.
- It can be configured as **DEFERRABLE** to defer execution until the end of the transaction or when constraint mode switches.
- It suits certain complex constraint checks that need to inspect broader state.

It differs from standard `AFTER` triggers, which must not be mistaken for "triggers that always run at COMMIT."

Conceptual example:

```sql
-- Illustrative PostgreSQL syntax; the trigger function must exist:
--
-- CREATE CONSTRAINT TRIGGER check_business_rule
-- AFTER INSERT OR UPDATE ON some_table
-- DEFERRABLE INITIALLY DEFERRED
-- FOR EACH ROW
-- EXECUTE FUNCTION validate_cross_row_rule();
```

Not every multi-table logic check can be safely implemented with a custom constraint trigger; concurrency and isolation must be evaluated. Whenever rules can be expressed using **FOREIGN KEY, UNIQUE, CHECK, EXCLUDE**, or other built-in database constraints, prefer declarative mechanisms.

---

## 18. SQL Server: No BEFORE DML Triggers, Only AFTER and INSTEAD OF

In SQL Server, DML trigger syntax generally takes the form:

```sql
CREATE TRIGGER trigger_name
ON schema_name.table_name
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    -- set-based logic
END;
```

or:

```sql
CREATE TRIGGER trigger_name
ON schema_name.view_or_table_name
INSTEAD OF UPDATE
AS
BEGIN
    -- perform replacement operation manually
END;
```

**SQL Server has no `BEFORE INSERT/UPDATE/DELETE` DML trigger syntax comparable to PostgreSQL/MySQL.**

If values must be checked before being persisted, options include:

- `CHECK`, `UNIQUE`, `FOREIGN KEY`, and data types.
- Validation in the application or write-handling stored procedures.
- `INSTEAD OF` triggers when you genuinely want to intercept the default DML path and control writes yourself.
- Table design and write permissions ensuring all modification paths pass through approved rules.

Never assume `INSTEAD OF` is an identical translation of `BEFORE`: it shifts responsibility for executing the DML itself.

## 19. SQL Server inserted and deleted Are **Row Sets**

Assume SQL Server tables:

```sql
-- SQL Server: run in a test database.
CREATE TABLE dbo.lab_staff_351 (
    staff_id INT NOT NULL PRIMARY KEY,
    email NVARCHAR(320) NOT NULL UNIQUE,
    monthly_salary DECIMAL(12, 2) NOT NULL
);
GO

CREATE TABLE dbo.lab_staff_audit_351 (
    audit_id BIGINT IDENTITY(1, 1) NOT NULL PRIMARY KEY,
    staff_id INT NOT NULL,
    operation NVARCHAR(10) NOT NULL,
    old_salary DECIMAL(12, 2) NULL,
    new_salary DECIMAL(12, 2) NULL
);
GO
```

Create an AFTER trigger handling multiple rows at once:

```sql
CREATE OR ALTER TRIGGER dbo.lab_staff_after_351
ON dbo.lab_staff_351
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.lab_staff_audit_351 (
        staff_id, operation, old_salary, new_salary
    )
    SELECT
        COALESCE(i.staff_id, d.staff_id),
        CASE
            WHEN i.staff_id IS NOT NULL
             AND d.staff_id IS NOT NULL THEN N'UPDATE'
            WHEN i.staff_id IS NOT NULL THEN N'INSERT'
            ELSE N'DELETE'
        END,
        d.monthly_salary,
        i.monthly_salary
    FROM inserted AS i
    FULL OUTER JOIN deleted AS d
      ON i.staff_id = d.staff_id;
END;
GO
```

### Meaning of the Logical Tables

- For `INSERT`: `inserted` holds the new rows; `deleted` is empty.
- For `DELETE`: `deleted` holds the old rows; `inserted` is empty.
- For `UPDATE`: `deleted` holds the pre-update row images; `inserted` holds the post-update row images.

In this example, `staff_id` is assumed **immutable**. If the application allows updating the identifier key, joining old and new sets on that changing key is no longer generally safe; separate audit and key-update rules are required.

### Why Not SELECT into a Scalar Variable?

An unsafe pattern:

```sql
-- DO NOT use for multi-row auditing:
-- DECLARE @staff_id INT;
-- SELECT @staff_id = staff_id FROM inserted;
-- INSERT INTO audit (...) VALUES (@staff_id, ...);
```

When an `UPDATE` modifies 500 employees, `inserted` contains 500 rows. Assigning to a scalar variable like that fails to process each row and silently drops data.

**SQL Server DML triggers execute at the statement level.** Write **set-based** logic, always assuming `inserted`/`deleted` can contain 0, 1, or many rows.

### UPDATE Affecting 0 Rows

A SQL Server DML trigger can fire for a statement even when zero rows were modified. In that case, `inserted` and `deleted` are empty; the `INSERT ... SELECT` in the example inserts 0 audit rows.

If the trigger performs other costly work, check for empty sets early:

```sql
IF NOT EXISTS (SELECT 1 FROM inserted)
   AND NOT EXISTS (SELECT 1 FROM deleted)
    RETURN;
```

Do not treat a trigger firing as guaranteed proof that rows were modified.

---

## 20. SQL Server INSTEAD OF on Views and Tables

SQL Server allows `INSTEAD OF` DML triggers on **both views and tables**, not just on views like the PostgreSQL mechanism covered earlier.

View example on the demo table:

```sql
CREATE VIEW dbo.lab_staff_public_351
AS
SELECT staff_id, email, monthly_salary
FROM dbo.lab_staff_351;
GO
```

Create INSTEAD OF UPDATE:

```sql
CREATE OR ALTER TRIGGER dbo.lab_staff_public_update_351
ON dbo.lab_staff_public_351
INSTEAD OF UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF UPDATE(staff_id)
        THROW 50001, 'Cannot update staff_id through view', 1;

    UPDATE s
    SET s.email = i.email,
        s.monthly_salary = i.monthly_salary
    FROM dbo.lab_staff_351 AS s
    JOIN inserted AS i
      ON i.staff_id = s.staff_id;
END;
GO
```

Key points to remember:

- `inserted` represents the proposed value set for the **entire statement**.
- `UPDATE(staff_id)` checks whether the column was **referenced in SET**; **it does not guarantee the value actually changed**.
- The trigger explicitly runs UPDATE on the base table; without that statement, no default base-table update occurs.
- Rules for trigger nesting, recursion, constraints, and DML behavior through views depend on SQL Server and must be reviewed during implementation.

The example uses a simple view to highlight the essence of `INSTEAD OF`. For complex join views, fully verify column-to-base-table mappings and one-to-many relationships before performing updates.

### SQL Server AFTER on Views?

In SQL Server, **AFTER DML triggers cannot be placed on views** like on tables; for views, the typical mechanism is `INSTEAD OF`.

Therefore, attempting to "create `AFTER UPDATE ON view`" is a common error when transferring a generic trigger mental model to SQL Server.

---

## 21. MySQL: BEFORE/AFTER FOR EACH ROW, No INSTEAD OF

MySQL supports DML triggers on tables at `BEFORE` or `AFTER` timing, and exclusively at **`FOR EACH ROW`** granularity.

MySQL example with test tables:

```sql
CREATE TABLE lab_staff_mysql_351 (
    staff_id INT NOT NULL PRIMARY KEY,
    email VARCHAR(320) NOT NULL UNIQUE,
    monthly_salary DECIMAL(12, 2) NOT NULL
) ENGINE = InnoDB;

CREATE TABLE lab_staff_audit_mysql_351 (
    audit_id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    staff_id INT NOT NULL,
    operation VARCHAR(10) NOT NULL,
    old_salary DECIMAL(12, 2) NULL,
    new_salary DECIMAL(12, 2) NULL
) ENGINE = InnoDB;
```

### MySQL BEFORE INSERT: Assigning NEW

In the MySQL CLI or tools supporting `DELIMITER`:

```sql
DELIMITER $$

CREATE TRIGGER lab_staff_before_insert_mysql_351
BEFORE INSERT ON lab_staff_mysql_351
FOR EACH ROW
BEGIN
    SET NEW.email = LOWER(TRIM(NEW.email));

    IF NEW.monthly_salary < 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Salary cannot be negative';
    END IF;
END$$

DELIMITER ;
```

`DELIMITER` is a **client-side command** to change the statement terminator when entering multi-statement triggers, not SQL executed by the server like ordinary DML. APIs/drivers can send the full trigger definition without this client command.

In a MySQL BEFORE trigger, you can assign `NEW.email` per product rules; `OLD` holds the prior values on UPDATE/DELETE and cannot be modified similarly.

### MySQL AFTER INSERT: Writing Audits

```sql
DELIMITER $$

CREATE TRIGGER lab_staff_after_insert_mysql_351
AFTER INSERT ON lab_staff_mysql_351
FOR EACH ROW
BEGIN
    INSERT INTO lab_staff_audit_mysql_351 (
        staff_id, operation, old_salary, new_salary
    )
    VALUES (
        NEW.staff_id, 'INSERT', NULL, NEW.monthly_salary
    );
END$$

DELIMITER ;
```

Test it:

```sql
INSERT INTO lab_staff_mysql_351 (
    staff_id, email, monthly_salary
)
VALUES (
    101, '  AN@EXAMPLE.TEST  ', 1000.00
);

SELECT * FROM lab_staff_mysql_351;
SELECT * FROM lab_staff_audit_mysql_351;
```

The email is normalized prior to insertion; the audit table receives one INSERT row if the statement succeeds.

### UPDATE Requires Its Own Trigger

A `BEFORE INSERT` definition **does not automatically run on UPDATE**. To normalize emails during UPDATE, create a separate `BEFORE UPDATE` trigger or enforce another write rule.

### MySQL Has No INSTEAD OF for Views

MySQL supports **updatable views** when eligible under MySQL's rules, but **has no DML INSTEAD OF triggers** to implement custom update behavior on a complex join view like PostgreSQL/SQL Server.

If writes through a complex view are needed, design stored procedures/APIs or controlled base-table write paths instead of trying to port `INSTEAD OF UPDATE ON view`.

---

## 22. MySQL: Important Trigger Limitations

### 22.1. No Statement-Level DML Triggers

In:

```sql
UPDATE lab_staff_mysql_351
SET monthly_salary = monthly_salary + 100;
```

if 100 rows are modified, `BEFORE/AFTER UPDATE FOR EACH ROW` triggers execute per row; MySQL DML triggers have no `FOR EACH STATEMENT` syntax.

### 22.2. Do Not Update the Triggering Table Itself

MySQL restricts triggers or stored functions from modifying a table already in use by the calling statement, raising an error about not being able to update a table referenced in the triggering statement. Conceptual anti-pattern:

```sql
-- Do not follow this pattern in AFTER UPDATE on staff:
-- UPDATE staff SET ... WHERE staff_id = NEW.staff_id;
```

If you only need to adjust values on the row being inserted/updated, `BEFORE ROW` with `SET NEW.col = ...` is generally the proper approach.

### 22.3. Triggers and Transactions

For InnoDB tables, trigger DML participates in the statement's transaction; errors inside a trigger can fail the statement. MySQL triggers also disallow explicit transaction control statements like `COMMIT`/`ROLLBACK` inside triggers.

Never write a trigger that dispatches emails directly expecting external actions to automatically roll back if the statement fails.

### 22.4. INSERT ... ON DUPLICATE KEY UPDATE

With MySQL upserts, BEFORE INSERT phases and conflict-handling UPDATE branches can invoke corresponding triggers per engine rules. Never assume an upsert executes **strictly either INSERT triggers or UPDATE triggers** in all cases.

Especially when triggers write audits or mutate data, test **key-conflict upserts**, including multi-row batches, rather than testing INSERT and UPDATE in isolation.

### 22.5. TRUNCATE Is Not Row-by-Row DELETE

`TRUNCATE TABLE` in MySQL has different semantics from `DELETE FROM table` and **does not fire DELETE triggers like a row-by-row DELETE**. If auditing relies on DELETE triggers, define an explicit policy for TRUNCATE.

---

## 23. MariaDB: Similar to MySQL, Verify Version Specifics

MariaDB supports `BEFORE` and `AFTER` row-level DML triggers on tables, with `OLD`/`NEW` per operation. In common releases, MariaDB does not provide `INSTEAD OF` DML triggers like PostgreSQL/SQL Server.

However, MariaDB and MySQL are **two distinct products**. Details such as:

- Creating multiple triggers with the same timing/event.
- `FOLLOWS`/`PRECEDES` clauses.
- DDL, DEFINER privileges, and metadata.
- Syntax, execution order, and behavior of UPSERT/REPLACE statements.

must be verified on the deployed version. Never assume "sharing MySQL syntax" guarantees identical trigger behavior.

---

## 24. Oracle: BEFORE and AFTER per Row or Statement

Oracle Database supports `BEFORE` and `AFTER` DML triggers at either the **statement level** or **row level**. The `FOR EACH ROW` clause specifies row-level granularity.

Oracle example assuming table `staff` already exists:

```sql
CREATE OR REPLACE TRIGGER staff_normalize_351
BEFORE INSERT OR UPDATE ON staff
FOR EACH ROW
BEGIN
    :NEW.email := LOWER(TRIM(:NEW.email));

    IF :NEW.monthly_salary < 0 THEN
        RAISE_APPLICATION_ERROR(
            -20001,
            'Salary cannot be negative'
        );
    END IF;
END;
/
```

In Oracle:

- `:NEW.email` and `:OLD.email` are **correlation pseudorecord fields** for row triggers.
- `:NEW` values can be modified in **BEFORE ROW** for permitted cases.
- PL/SQL operators, error-raising calls, and the `/` client execution delimiter differ from PostgreSQL.

### Oracle AFTER ROW Audit

```sql
CREATE OR REPLACE TRIGGER staff_audit_351
AFTER INSERT OR UPDATE OR DELETE ON staff
FOR EACH ROW
BEGIN
    IF INSERTING THEN
        INSERT INTO staff_audit (
            staff_id, operation, old_salary, new_salary
        )
        VALUES (
            :NEW.staff_id, 'INSERT', NULL, :NEW.monthly_salary
        );

    ELSIF UPDATING THEN
        INSERT INTO staff_audit (
            staff_id, operation, old_salary, new_salary
        )
        VALUES (
            :NEW.staff_id, 'UPDATE',
            :OLD.monthly_salary, :NEW.monthly_salary
        );

    ELSIF DELETING THEN
        INSERT INTO staff_audit (
            staff_id, operation, old_salary, new_salary
        )
        VALUES (
            :OLD.staff_id, 'DELETE', :OLD.monthly_salary, NULL
        );
    END IF;
END;
/
```

The `staff` and `staff_audit` tables here are **hypothetical** Oracle objects with matching columns; Oracle examples cannot be run directly against the PostgreSQL schema created in Section 9.

### Oracle Statement Triggers

Omitting `FOR EACH ROW` creates a statement-level DML trigger. Inside a statement-level context, `:NEW.column`/`:OLD.column` cannot be used as for an individual row; a different processing design is needed.

---

## 25. Oracle: INSTEAD OF Triggers on Views

For complex views, Oracle provides row-level `INSTEAD OF` triggers to define DML behavior.

Hypothetical Oracle schema example:

```sql
CREATE OR REPLACE VIEW v_staff_directory_351 AS
SELECT
    s.staff_id,
    s.email,
    s.monthly_salary,
    d.department_name
FROM staff s
JOIN departments d
  ON d.department_id = s.department_id;
```

Define updates restricted to staff columns:

```sql
CREATE OR REPLACE TRIGGER v_staff_directory_update_351
INSTEAD OF UPDATE ON v_staff_directory_351
FOR EACH ROW
BEGIN
    UPDATE staff
    SET email = :NEW.email,
        monthly_salary = :NEW.monthly_salary
    WHERE staff_id = :OLD.staff_id;
END;
/
```

In a real system, the trigger should also validate against changing `staff_id` or `department_name` through the view, check matched source rows, and enforce privileges. This example is minimal to highlight syntax and replacement behavior.

### INSTEAD OF Does Not Automatically Become BEFORE on Base Tables

The view trigger acts as the DML entry point. It is the `UPDATE` on `staff` executed **inside the trigger** that subsequently fires `staff`'s own DML triggers.

Oracle has specific rules regarding view types, editioning views, and INSTEAD OF trigger eligibility. Do not generalize that every Oracle view permits every trigger form with identical syntax.

---

## 26. Oracle Mutating Tables and Compound Triggers

A major Oracle pitfall is the **mutating-table error**, commonly seen as `ORA-04091`.

Conceptual example: a row trigger on `staff` attempts to query `staff` itself to sum salaries for the whole department while a multi-row UPDATE is running:

```sql
-- Pattern prone to issues in an Oracle row trigger:
-- SELECT SUM(monthly_salary)
-- INTO some_total
-- FROM staff
-- WHERE department_id = :NEW.department_id;
```

Depending on operation type and Oracle rules, reading or modifying the table currently undergoing statement-level mutation inside a row trigger may be rejected to prevent viewing inconsistent intermediate state.

Oracle provides **compound triggers**, allowing you to combine sections such as:

- `BEFORE STATEMENT`
- `BEFORE EACH ROW`
- `AFTER EACH ROW`
- `AFTER STATEMENT`

in one trigger definition sharing statement-scoped state when supported.

### What Do Compound Triggers Solve?

A common pattern is:

1. Collect affected keys in the row-level section.
2. After the statement finishes modifying rows, process the collected keys in `AFTER STATEMENT`.
3. Avoid querying the mutating table improperly at the row level.

However, compound triggers do not automatically resolve race conditions, performance issues, or business invariants. If the task is simply per-row validation, `CHECK` or a BEFORE ROW trigger may be far simpler.

---

## 27. SQLite: BEFORE, AFTER, and INSTEAD OF, Only Row-Level

SQLite supports DML triggers at `BEFORE`, `AFTER`, and `INSTEAD OF` timings. However, SQLite supports **`FOR EACH ROW`**, without general statement-level DML triggers like PostgreSQL or Oracle.

SQLite example:

```sql
CREATE TABLE lab_staff_sqlite_351 (
    staff_id INTEGER PRIMARY KEY,
    email TEXT NOT NULL,
    monthly_salary NUMERIC NOT NULL
);

CREATE TABLE lab_staff_audit_sqlite_351 (
    staff_id INTEGER NOT NULL,
    operation TEXT NOT NULL,
    old_salary NUMERIC,
    new_salary NUMERIC
);

CREATE TRIGGER lab_staff_after_insert_sqlite_351
AFTER INSERT ON lab_staff_sqlite_351
FOR EACH ROW
BEGIN
    INSERT INTO lab_staff_audit_sqlite_351 (
        staff_id, operation, old_salary, new_salary
    )
    VALUES (
        NEW.staff_id, 'INSERT', NULL, NEW.monthly_salary
    );
END;
```

### SQLite INSTEAD OF on Views

```sql
CREATE VIEW lab_staff_public_sqlite_351 AS
SELECT staff_id, email
FROM lab_staff_sqlite_351;

CREATE TRIGGER lab_staff_public_insert_sqlite_351
INSTEAD OF INSERT ON lab_staff_public_sqlite_351
FOR EACH ROW
BEGIN
    INSERT INTO lab_staff_sqlite_351 (
        staff_id, email, monthly_salary
    )
    VALUES (
        NEW.staff_id,
        lower(trim(NEW.email)),
        0
    );
END;
```

Test it:

```sql
INSERT INTO lab_staff_public_sqlite_351 (
    staff_id, email
)
VALUES (
    101, '  AN@EXAMPLE.TEST  '
);

SELECT staff_id, email, monthly_salary
FROM lab_staff_sqlite_351
WHERE staff_id = 101;
```

Result: the row is inserted into the **base table**, with a lowercase email and default salary 0 per the trigger rule.

### SQLite BEFORE Cannot Assign NEW Like PostgreSQL/MySQL

SQLite provides `NEW.column`/`OLD.column` for **reading values** in trigger expressions, but does not support `SET NEW.email = ...` like MySQL or `NEW.email := ...` like PL/pgSQL.

To automatically transform incoming values, consider:

- Default/generated columns where sufficient.
- Validation via `CHECK` or trigger `RAISE()`.
- Requiring the application to pass normalized values.
- An `INSTEAD OF` trigger on a view inserting transformed data into the base table.
- Another explicit write pattern.

SQLite also warns about undefined behavior in certain cases where a BEFORE trigger **modifies or deletes the very row** the parent statement is about to modify. Per SQLite guidance, prefer AFTER when you do not strictly need to intercept before the operation.

---

## 28. SQLite: Rejecting Data with RAISE

BEFORE INSERT example checking salary:

```sql
CREATE TRIGGER lab_staff_salary_check_sqlite_351
BEFORE INSERT ON lab_staff_sqlite_351
FOR EACH ROW
WHEN NEW.monthly_salary < 0
BEGIN
    SELECT RAISE(ABORT, 'Salary cannot be negative');
END;
```

If an INSERT supplies a negative salary, the trigger fails the statement per `RAISE(ABORT, ...)` rules.

In a real schema, however, consider declaring:

```sql
monthly_salary NUMERIC NOT NULL CHECK (monthly_salary >= 0)
```

to protect values across all write paths. Triggers are more useful for contextual logic or checks not concisely expressible via CHECK.

### SQLite and Affected Row Counts

With `INSTEAD OF` triggers on views, SQLite's row-change reporting API has specific behaviors; do not naively rely on `sqlite3_changes()`/`changes()` to infer how view rows were persisted into base tables.

For systems requiring auditing, observe base-table changes directly and design explicit business outcomes.

---

## 29. Comparing the "Normalize Email" Example Across DBMSs

Same requirement: when saving a staff member, trim and lowercase the email.

| DBMS | Appropriate approach | Notes |
| --- | --- | --- |
| PostgreSQL | `BEFORE INSERT OR UPDATE FOR EACH ROW`, edit `NEW.email` and return `NEW` | Uses a PL/pgSQL trigger function |
| MySQL | Separate `BEFORE INSERT` and `BEFORE UPDATE FOR EACH ROW`, `SET NEW.email = ...` | Each event requires its own trigger; no view INSTEAD OF |
| Oracle | `BEFORE INSERT OR UPDATE FOR EACH ROW`, assign `:NEW.email := ...` | Uses PL/SQL and correlation fields |
| SQLite | Application or view `INSTEAD OF`, generated/constraint per requirements; BEFORE can reject | Do not use MySQL's `NEW` assignment syntax |
| SQL Server | Validation/normalization in write layer or `INSTEAD OF` trigger/set-based logic | No DML BEFORE triggers; `inserted` is multi-row |

**There is no single "works on every DBMS" SQL snippet for BEFORE triggers.** Choose the semantics and tools specific to the target engine.

---

## 30. One Trigger Can Fire Other Triggers

PostgreSQL example:

```text
UPDATE view
  └─ INSTEAD OF UPDATE ON view
       └─ UPDATE staff
            ├─ BEFORE UPDATE ON staff
            └─ AFTER UPDATE ON staff
                 └─ INSERT staff_audit
                      └─ AFTER INSERT ON staff_audit (if present)
```

This is a **nested trigger chain**. If logic loops back to the starting table without a stopping condition, it can cause **recursion**, multiply operations, or trigger errors.

### Risks

- Trigger A updates table B; trigger B updates table A back.
- A single UPDATE turns into repeated UPDATE waves.
- Audit triggers get audited by yet another trigger.
- Deadlocks when two transactions acquire nested lock chains in opposite orders.
- A trigger branch reads uncommitted transient data or checks without proper locks.
- Transaction duration balloons due to excessive synchronous work.

### Mitigations

- Avoid recursive update steps wherever possible.
- Design clear **dependency directions** between business tables and audit/outbox tables.
- Use deterministic keys and business-level conditions to prevent repeated firing.
- Keep triggers short, predictable, and equipped with clear error handling.
- If the DBMS has a toggle for recursive triggers, enable/disable it only after understanding the entire write flow.

Do not merely test "this trigger runs once on one row" while ignoring interactions with other triggers or multi-row DML.

---

## 31. Triggers and Transactions: Same Statement Does Not Mean Post-Commit

A consistent mental model across transactional DBMSs:

```text
Transaction T
  BEGIN
    UPDATE staff
      BEFORE / write operation / AFTER
      INSERT outbox_event (from trigger)
  ...
  COMMIT or ROLLBACK
```

If the UPDATE and outbox INSERT belong to the same transaction, they succeed or roll back together according to the database/storage engine's capabilities.

### Why Not Send Emails Directly Inside an AFTER Trigger?

If a trigger calls an external service to send an email or HTTP request prior to COMMIT:

1. The external service may already receive/send it successfully.
2. The database transaction may later roll back.
3. The email was sent, yet the data change never existed.

The database cannot automatically roll back a sent email or HTTP response.

### Transactional Outbox

A common design:

1. An AFTER trigger or application code inserts an **outbox event** in the same transaction as the data change.
2. The transaction COMMITs.
3. An independent worker reads committed events and sends them to external systems.
4. The worker marks completion, using retries and an **idempotency key**.

This avoids emitting non-transactional external messages from triggers and improves failure handling, though duplicate deliveries caused by retries must still be handled.

### Auditing Failed Operations

If requirements demand logging **rejected commands** (e.g., an attempt to set a negative salary), an audit insert inside the same transaction will also roll back. You need a dedicated **security/application logging** strategy rather than relying solely on an AFTER DML trigger.

---

## 32. BEFORE, AFTER, and Data Constraints

A key question: "Should I use a trigger or a constraint?"

| Requirement | Usually preferred tool |
| --- | --- |
| Unique staff ID | `PRIMARY KEY`/`UNIQUE` |
| Non-negative salary | `CHECK` and `NOT NULL` where appropriate |
| Department must exist | `FOREIGN KEY` |
| Non-empty email | `NOT NULL` with appropriate CHECK/validation |
| Normalize email on write | Write layer / BEFORE trigger if supported by DBMS |
| Log old/new salary on change | AFTER audit trigger or dedicated auditing mechanism |
| DML on join view with custom policy | INSTEAD OF trigger on supporting DBMSs |
| Complex multi-row invariant | Transaction design, suitable constraints, isolation/locking; triggers may assist |

### Why Is CHECK Usually Better Than a Trigger for Simple Conditions?

- Managed by the engine as part of the schema.
- Harder to accidentally miss a separate INSERT/UPDATE branch.
- Expresses data requirements declaratively.
- Minimizes hidden logic that surprises application developers.

However, declarative constraints have limits. In most DBMSs, a `CHECK` constraint cannot arbitrarily query sums across another table; that falls under broader invariant and concurrency design.

### Never Let a Trigger Silently "Fix" Bad Data

For example, silently changing a negative salary to 0 without raising an error. This makes the system report success even though invalid data was submitted. In strict business domains, **reject** invalid values and return a clear error.

---

## 33. When Triggers Run on Multi-Row INSERT, UPDATE, and DELETE

A single SQL statement often modifies many rows, not just one:

```sql
UPDATE lab_staff_351
SET monthly_salary = monthly_salary * 1.10
WHERE department_id = 10;
```

### PostgreSQL / MySQL / Oracle / SQLite ROW Triggers

Each affected row can produce one trigger invocation per engine rules. If a statement edits 10,000 rows, the trigger logic may execute 10,000 times.

If every row invocation runs:

```sql
SELECT SUM(monthly_salary) FROM staff;
```

the cost can explode. In Oracle, this also risks mutating-table errors.

### SQL Server

A statement fires the trigger once with `inserted`/`deleted` holding **10,000 rows**. A SQL trigger written to handle only one row from `inserted` misses the remaining changes.

### PostgreSQL AFTER Transition Tables

Can process the row set at AFTER statement in eligible cases, reducing per-row overhead.

### Conceptual Cost Table

| UPDATE volume | Row-level trigger | Statement-level / set-based trigger |
| ---: | --- | --- |
| 1 row | Usually simple | Relatively simple |
| 100 rows | 100 per-row logic invocations | One set-based processing pass |
| 100,000 rows | Easily incurs massive loop overhead | Supports set-based processing, still requires indexing, memory, and transaction sizing |
| 0 rows | No row trigger runs | Statement trigger may still run |

**Set-based is not automatically fast in all scenarios**; it enables more efficient bulk aggregation/writes, but still requires good execution plans and accurate semantics.

---

## 34. Triggers, Auditing, and Traceability

An audit table might record:

```text
audit_id | operation | staff_id | old_salary | new_salary | changed_at
---------+-----------+----------+------------+------------+----------------
1        | INSERT    | 101      | NULL       | 1000       | ...
2        | UPDATE    | 101      | 1000       | 1200       | ...
3        | DELETE    | 102      | 1500       | NULL       | ...
```

Reliable auditing also requires several design decisions:

- Record **who acted**: database role, application user, request ID?
- Retain which **transaction ID or correlation ID**?
- Record **which values**: before/after, changed columns only, version?
- Is there sensitive data? Is encryption or restricted access needed?
- Must the audit capture rolled-back operations or only committed changes?
- How are permissions to alter/delete audit records restricted?
- If a trigger is disabled or DML uses a special write path, is auditing bypassed?
- When columns are added to the schema, is auditing updated accordingly?

An audit-writing AFTER trigger is a good starting point for committed changes **on a specific write path**, but does not by itself constitute a complete legal compliance auditing system.

### Do Not Rely Solely on System Timestamps for Strict Ordering

Two audit entries can have nearly identical timestamps; one transaction might start earlier yet commit later. If reliable commit ordering is needed, design around metadata/commit logs or appropriate mechanisms rather than inferring directly from `clock_timestamp()` or a sequence ID.

---

## 35. Triggers and Special Operations: UPSERT, MERGE, TRUNCATE

### UPSERT

PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` or MySQL `INSERT ... ON DUPLICATE KEY UPDATE` can invoke a **combination of INSERT/UPDATE trigger stages** per product semantics. Never assume that because the final effect was an UPDATE, **no BEFORE INSERT trigger executed**.

In PostgreSQL, `BEFORE INSERT ROW` logic can alter `EXCLUDED` values used in the conflict branch. Meanwhile, statement-level triggers on INSERT/UPDATE follow distinct firing rules.

### MERGE

`MERGE` can execute multiple operation types against the same target based on conditions. Trigger rules differ by DBMS. In SQL Server, never assume the firing order among AFTER triggers for different `MERGE` actions represents a guaranteed business sequence.

If auditing relies on triggers, explicitly test **each INSERT/UPDATE/DELETE branch of MERGE**, row sets, and execution order.

### TRUNCATE

`TRUNCATE` is not row-by-row `DELETE`. PostgreSQL provides dedicated **statement-level TRUNCATE triggers** (`BEFORE/AFTER TRUNCATE`), rather than firing every DELETE ROW trigger.

In MySQL and SQL Server, `TRUNCATE TABLE` does not fire DELETE triggers like a standard `DELETE`. Check the corresponding rules on other DBMSs.

If auditing, replication, or business rules must capture full-table deletion, explicitly define **whether TRUNCATE is permitted** and enforce dedicated permissions and write paths.

---

## 36. Triggers and Ordering of Multiple Operations Within a Statement

A multi-row UPDATE does not guarantee processing rows in `staff_id ASC` order just because an index is sorted that way. Therefore:

- Never write ROW trigger logic assuming "employee 101 will be processed before 102."
- Never use `MAX(audit_id)` to infer a predetermined business order within a multi-row update.
- If rows must be processed in a specific sequence, build an explicit ordered workflow and transaction design rather than relying on scan order.
- Statement-level triggers receive a set of rows, and **a row set has no inherent order** without an explicit `ORDER BY` when querying that set where supported.
- Multiple triggers on the same event follow DBMS-specific ordering rules; avoid implicit dependencies whenever possible.

### When Event Numbering Is Needed

If an application requires event ordering, use a sequence/version mechanism with a clear contract, and understand the difference between **ID allocation order** and **commit order**. An increasing sequence does not necessarily reflect commit order.

---

## 37. Triggers and Concurrency Issues

Suppose an AFTER trigger maintains a department salary total table:

```text
department_id | total_salary
--------------+-------------
10            | 100000
```

When 100 employees are updated concurrently, every transaction may have to lock **the exact same summary row** for department 10. This creates **hot-row contention**, even though each transaction is updating a different employee row.

### Risks

- Increased lock waits and transaction duration.
- Deadlocks when triggers touch multiple tables in differing orders.
- Increased WAL/redo and write volume.
- Wrong aggregate totals if delta logic mishandles UPDATE/DELETE/department transfers.
- Retries duplicating side effects if the application has non-transactional side effects.

### Design Approaches

- Only use triggers to maintain totals when strong synchronicity is required and costs are acceptable.
- Compute **old → new** deltas accurately across all operations.
- Use atomic aggregate UPDATEs and synchronized transactions.
- Shard/throttle hot keys if necessary.
- For reporting that tolerates lag, consider materialized views or batch aggregation pipelines.
- Measure p95/p99 write latency, lock waits, deadlocks, and trigger overhead.

Triggers cannot fix inadequate isolation levels or missing business constraints on their own. They are simply automatic SQL execution hooks.

---

## 38. Avoiding Hidden Mutations and Maintenance Problems

Triggers have the benefit of **enforcing logic in the database** even when multiple applications write to it. However, they also obscure the write flow from application code.

A developer may see:

```sql
INSERT INTO staff (staff_id, email, monthly_salary)
VALUES (101, 'An@Example.Test', 1000);
```

without immediately seeing that:

- The email gets normalized.
- The updated timestamp gets overwritten.
- An audit row gets inserted.
- A summary table gets updated.
- Another trigger issues a follow-up UPDATE.
- The statement can be rejected by a hidden SQL/PLSQL rule.

### Making Triggers Maintainable

1. Name triggers using **table + timing + event + purpose**, e.g., `trg_staff_bi_normalize_email`.
2. Store trigger definitions in system migrations/version control.
3. Document which tables are written to and which conditions raise errors.
4. Document multi-row, `NULL`, and rollback handling explicitly.
5. Keep logic brief; avoid network calls and long-running work.
6. Track metrics/alerts for trigger failures and write latency.
7. Never rely on unguaranteed ordering behavior.
8. Audit function/trigger execution privileges and privilege escalation risks.

### PostgreSQL SECURITY DEFINER

A PostgreSQL trigger function can be declared `SECURITY DEFINER` to run with the owner's privileges. This is useful in certain access-control setups, but introduces security risks if `search_path` is not safely pinned or the function accesses unintended objects.

Never enable `SECURITY DEFINER` merely to "make trigger permission errors go away" without designing roles and privileges cleanly.

---

## 39. Questions to Ask When Migrating Triggers Between DBMSs

A PostgreSQL definition:

```sql
CREATE TRIGGER trg_normalize
BEFORE INSERT OR UPDATE ON staff
FOR EACH ROW
EXECUTE FUNCTION normalize_staff();
```

cannot simply be copied to SQL Server. To migrate properly, ask:

- **Does BEFORE exist?** SQL Server: no DML BEFORE triggers.
- **Is it row-level?** SQL Server: DML triggers run once per statement and must handle `inserted`/`deleted` set-based.
- **Can NEW be modified directly?** PostgreSQL/MySQL/Oracle support this in BEFORE ROW; SQLite/SQL Server do not work the same way.
- **Do views support INSTEAD OF?** PostgreSQL, Oracle, SQL Server, and SQLite do, with differing scopes and targets; MySQL does not.
- **When does AFTER run and has it committed?** Not synonymous with COMMIT; understand transactions and deferred mechanisms.
- **How do constraints, trigger nesting, recursion, and privileges differ?**
- **How do UPSERT/MERGE/TRUNCATE affect triggers?**
- **Does every statement modify only one row?** This is often the single most dangerous assumption when porting code to SQL Server.

The right way to migrate is to port **the business and data contract**, not translate keywords line-by-line.

---

## 40. Summary Table: Choosing Timing by Goal

| Goal | Usually appropriate timing | Why |
| --- | --- | --- |
| Normalize `NEW.email` before writing | **BEFORE ROW**, if the DBMS allows modifying NEW | Ensures final persisted data is consistent before DML |
| Reject values violating simple rules | **Constraint**; BEFORE/INSTEAD OF if extra logic is required | Constraints form a declarative data contract |
| Record old/new audit after changes | **AFTER** on the table | Captures old/new images in the trigger context |
| Maintain summary table per large statement | **AFTER statement/transition table**, if supported, or batch design | Avoids repetitive per-row execution |
| Update a join view with custom rules | **INSTEAD OF** on the view in supporting DBMSs | Default DML cannot infer the desired write path |
| Intercept a write path and perform multi-step logic | **INSTEAD OF** on table/view if supported and justified | Must take over executing the actual writes |
| Send email **after commit** | **Outbox + worker** or dedicated post-commit mechanism | AFTER DML does not mean COMMITted |
| Validate multi-table invariant at transaction end | Constraints/transactions/isolation, possibly constraint triggers | Changing trigger timing alone is insufficient |
| Audit rolled-back attempts as well | Dedicated logging mechanism by design | Transactional audits normally roll back together |
| Speed up writes with heavy triggers | Refactor trigger logic, batching/architecture | Timing alone does not make triggers faster |

---

## 41. Common Errors

| Error | Explanation | How to fix |
| --- | --- | --- |
| Writing `BEFORE UPDATE` on SQL Server | SQL Server has no DML BEFORE triggers | Use constraints, controlled write paths, or intentional INSTEAD OF |
| Writing `INSTEAD OF UPDATE ON view` in MySQL | MySQL does not support INSTEAD OF triggers on views | Use stored procedures/APIs or eligible updatable views |
| Assuming SQL Server `inserted` has one row | DML triggers are statement-level | Write set-based logic for 0/1/many rows |
| Using `NEW.email := ...` in SQLite | SQLite does not support PL/pgSQL-style NEW assignment | Use validation/app logic/view INSTEAD OF |
| Using `SET NEW.email=...` in PostgreSQL | MySQL syntax, not PL/pgSQL | `NEW.email := ...; RETURN NEW` |
| Using `:OLD` in Oracle INSERT | Old row has no meaning on INSERT | Branch on `INSERTING/UPDATING/DELETING` |
| Using `NEW` in PostgreSQL DELETE | No new row exists on DELETE | Use `OLD` |
| Returning `NULL` unintentionally in PostgreSQL BEFORE | Skips processing that row | Return `NEW`/`OLD` appropriately or raise an explicit error |
| Thinking AFTER means committed | AFTER DML is still inside the transaction | Use an outbox or separate post-commit mechanism |
| Modifying NEW in AFTER trigger to update the row | AFTER ROW is not where NEW is modified in PG/Oracle | Use BEFORE ROW or an explicit UPDATE design |
| Writing audit in trigger expecting survival after rollback | Audit participates in the transaction | Distinguish committed-change audits from attempt logging |
| 0-row UPDATE logging "rows modified" | Statement-level triggers can still fire | Check affected row set counts |
| 500-row UPDATE writing only one audit entry | Assigning a single scalar from SQL Server `inserted` | Use set-based `INSERT...SELECT` |
| Aggregate trigger re-scanning table per row | N × expensive queries; Oracle mutating-table risk | Use transition tables/compound triggers/batching |
| View INSTEAD OF runs but base data stays unchanged | Trigger failed to execute base-table DML | Write explicit UPDATE/INSERT/DELETE against base tables |
| View allows editing `department_name`, altering whole department | Failed to define read-only columns/grain | Reject unauthorized column modifications |
| Trigger A updates B, and B updates A | Recursion / nested write loops | Design clear dependencies and stopping conditions |
| Using TRUNCATE expecting DELETE ROW audit | TRUNCATE uses different mechanics | Establish separate TRUNCATE policies and logging |
| UPSERT causing duplicate or unexpected audits | Trigger semantics across INSERT/UPDATE branches | Test UPSERT explicitly on each DBMS |
| Creating triggers instead of UNIQUE/CHECK | Redundant logic, race risks, incomplete coverage | Prefer declarative constraints |
| Triggers slowing down write transactions | Extra I/O, locks, and DML statements | Measure, simplify, move async where suitable |
| Porting trigger code verbatim across engines | Firing granularity and OLD/NEW differ | Translate the business contract, not keywords |

---

## 42. Practice Exercises

Exercises 1–13 use the PostgreSQL dataset from Sections 9–15. The remaining exercises ask you to distinguish behavior across DBMSs. Predict invocation counts, old/new values, and audit records before reading the solutions.

### Exercise 1. Identifying BEFORE

A PostgreSQL table has a `BEFORE INSERT FOR EACH ROW` trigger that assigns `NEW.email := lower(btrim(NEW.email))` and calls `RETURN NEW`. Given input `'  AN@EXAMPLE.TEST  '`, what email gets stored?

### Exercise 2. Effect of RETURN NULL

A PostgreSQL `BEFORE INSERT ROW` function returns `NULL` instead of `NEW` without raising an exception. What happens to that row? Why is this not a good default validation pattern?

### Exercise 3. AFTER Is Not COMMIT

Inside a transaction, PostgreSQL updates employee 101's salary from 1000 to 1200; an AFTER ROW trigger writes an audit record. Then the transaction executes ROLLBACK. What do the staff and audit tables retain?

### Exercise 4. OLD/NEW

Write the values of `OLD.monthly_salary` and `NEW.monthly_salary` in AFTER UPDATE for employee 101 when salary changes from 1000 to 1200. For DELETE, should you read the employee from OLD or NEW?

### Exercise 5. Trigger Logging Only Real Changes

Propose a `WHEN` condition for a PostgreSQL AFTER UPDATE ROW trigger so it only logs audits when salary actually changes, even when one side is NULL in another schema.

### Exercise 6. Row or Statement?

`UPDATE lab_staff_351 SET active = FALSE WHERE department_id=10` affects a hypothetical 500 rows. How many times do a BEFORE ROW trigger and an AFTER STATEMENT trigger run?

### Exercise 7. Non-Matching UPDATE

In PostgreSQL, `UPDATE ... WHERE staff_id=-1` affects 0 rows. Which ROW/STATEMENT triggers can still fire?

### Exercise 8. View INSTEAD OF

Why must `UPDATE lab_staff_directory_351` map back to `lab_staff_351`? What happens if the INSTEAD OF function merely does `RETURN NEW` without running a base-table UPDATE?

### Exercise 9. From View to Base Table

Order the execution stages when `INSTEAD OF UPDATE` on a PostgreSQL view executes `UPDATE lab_staff_351`, given the base table has BEFORE UPDATE and AFTER UPDATE triggers.

### Exercise 10. Writing a PostgreSQL BEFORE Trigger

Write a PostgreSQL email-normalization function and trigger using `LOWER(BTRIM(...))` and `RETURN NEW`.

### Exercise 11. Auditing on DELETE

Write the `TG_OP='DELETE'` branch for the PostgreSQL audit function storing `staff_id`, `operation='DELETE'`, and the old salary.

### Exercise 12. Transition Table

In PostgreSQL, to count all new rows of an UPDATE statement inside an AFTER STATEMENT trigger, which `REFERENCING` clause is required? Why can't `TG_OP` tell you the row count?

### Exercise 13. Triggers and Constraints

If `monthly_salary >= 0` is required, why should you still define a `CHECK` constraint even if a BEFORE trigger exists?

### Exercise 14. SQL Server Has No BEFORE

A SQL Server application wants to normalize emails automatically before saving. Name at least two valid approaches instead of `BEFORE INSERT`.

### Exercise 15. SQL Server inserted/deleted

An `UPDATE staff SET monthly_salary=monthly_salary+100` statement modifies 200 rows. In SQL Server, how many times does the AFTER UPDATE trigger run, and how many rows do `inserted`/`deleted` contain?

### Exercise 16. Fixing a Broken SQL Server Audit

What is wrong with `SELECT @id = staff_id FROM inserted` followed by writing one audit row? Sketch the set-based replacement query.

### Exercise 17. MySQL BEFORE ROW

Write a MySQL `BEFORE INSERT` trigger that lowercases and trims incoming emails. Why is a separate `BEFORE UPDATE` trigger needed if emails are edited later?

### Exercise 18. MySQL and SQLite INSTEAD OF

Between MySQL and SQLite, which one supports `INSTEAD OF INSERT` on views? Illustrate inserting into the base table through a view in the supporting engine.

### Exercise 19. Oracle :NEW and Compound Triggers

In Oracle, does `:NEW.monthly_salary := ...` belong in BEFORE ROW or AFTER ROW? Why can querying the table currently being updated from a row trigger lead to `ORA-04091`?

### Exercise 20. Triggers vs. Outbox

An AFTER UPDATE trigger tries to send an email to a customer immediately when order status changes. After the trigger runs, the transaction rolls back. What is the risk, and what design is safer?

### Exercise 21. TRUNCATE and DELETE

Why shouldn't you expect `TRUNCATE TABLE` to fire all `AFTER DELETE FOR EACH ROW` triggers? Which trigger type does PostgreSQL offer specifically for TRUNCATE?

### Exercise 22. UPSERT and Trigger Firing

A MySQL application uses `INSERT ... ON DUPLICATE KEY UPDATE`. Is it safe for auditing to assume this statement invokes strictly one trigger type (either INSERT or UPDATE)? Explain.

### Exercise 23. Trigger Performance

A row-level trigger computes `SUM(monthly_salary)` over an entire 1-million-row table on every employee UPDATE. When updating 10,000 employees, what is the risk? Propose two alternatives.

### Exercise 24. Permissions

A PostgreSQL trigger function is marked `SECURITY DEFINER`, reads a sensitive table, and writes audits. Name two categories of risk that must be reviewed.

### Exercise 25. Cross-Engine Porting

Consider the requirement: "Normalize email before saving, write audit after saving, allow UPDATE through a join view." Build a short table for PostgreSQL, SQL Server, MySQL, Oracle, and SQLite showing which features are native and which require alternatives.

---

## 43. Solution Hints

### Exercise 1

The email is stored as **`an@example.test`**. `BTRIM` removes leading/trailing spaces and `LOWER` converts to lowercase; `RETURN NEW` proceeds to write the row with the updated value.

### Exercise 2

In PostgreSQL BEFORE ROW, `RETURN NULL` **skips the operation for that row**. If invalid data must be rejected, silently skipping rows can mislead the application into thinking the statement succeeded; use a constraint or `RAISE EXCEPTION` with a clear error message instead.

### Exercise 3

If both writes happen in the same PostgreSQL transaction, `ROLLBACK` reverts both the salary UPDATE and the trigger-inserted audit row. Employee 101 still has salary **1000**, and the rolled-back audit row is gone; audits committed prior to the transaction remain.

### Exercise 4

`OLD.monthly_salary=1000`, `NEW.monthly_salary=1200`. For DELETE, read `OLD.staff_id` and `OLD.monthly_salary`; do not rely on `NEW` for a deleted row.

### Exercise 5

```sql
CREATE TRIGGER lab_salary_changed_example
AFTER UPDATE ON some_staff_table
FOR EACH ROW
WHEN (OLD.monthly_salary IS DISTINCT FROM NEW.monthly_salary)
EXECUTE FUNCTION some_audit_function();
```

`IS DISTINCT FROM` compares meaningfully even when one side is `NULL`.

### Exercise 6

If 500 rows are affected:

- BEFORE ROW: **500 times**.
- AFTER STATEMENT: **1 time** for that statement.

These counts assume no other triggers cause additional nested statements.

### Exercise 7

Since zero rows are affected, **no row-level UPDATE trigger** runs for any row. Statement-level UPDATE triggers can still be invoked per PostgreSQL semantics.

### Exercise 8

A join view combines columns from `staff` and `departments`; there is no general rule inferring which columns are writable and onto which table. The INSTEAD OF function must explicitly UPDATE the base table. If it only executes `RETURN NEW` without performing DML, the view operation reports completion at the trigger level, yet **the base table does not change**.

### Exercise 9

Logical sequence:

1. DML on the view fires the view's **INSTEAD OF UPDATE**.
2. The view function executes **UPDATE on `lab_staff_351`**.
3. On the base table, **BEFORE UPDATE ROW** processes `NEW`.
4. The database performs the base-table update.
5. **AFTER UPDATE ROW** on the base table writes the audit within the statement/transaction context.
6. The transaction may COMMIT or ROLLBACK.

Do not interpret AFTER as already COMMITted.

### Exercise 10

```sql
CREATE OR REPLACE FUNCTION normalize_email_example()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.email := LOWER(BTRIM(NEW.email));
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_normalize_email_example
BEFORE INSERT OR UPDATE ON some_staff_table
FOR EACH ROW
EXECUTE FUNCTION normalize_email_example();
```

This is a PostgreSQL template; `some_staff_table` must exist with a suitable `email` column.

### Exercise 11

```sql
IF TG_OP = 'DELETE' THEN
    INSERT INTO lab_staff_audit_351 (
        staff_id, operation, old_salary, new_salary
    )
    VALUES (
        OLD.staff_id, 'DELETE', OLD.monthly_salary, NULL
    );
END IF;
```

This must reside in a trigger function invoked in an appropriate context.

### Exercise 12

```sql
CREATE TRIGGER update_batch_example
AFTER UPDATE ON some_staff_table
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION some_batch_function();
```

Inside the function, run `SELECT COUNT(*) FROM new_rows`. `TG_OP='UPDATE'` only identifies the statement kind, not row counts.

### Exercise 13

`CHECK (monthly_salary >= 0)` is a declarative constraint enforced across all INSERT/UPDATE paths by the DBMS engine, avoiding duplicating checks across trigger branches. Triggers can enforce extra business rules, but should not replace simple CHECK constraints.

### Exercise 14

Approaches:

- Normalize in the application or stored procedures controlling write paths.
- Use `INSTEAD OF INSERT/UPDATE` on a table/view with set-based logic executing the underlying DML.
- Combine appropriate constraints and schema design for validation.

SQL Server has no DML `BEFORE INSERT` equivalent to PostgreSQL/MySQL.

### Exercise 15

A SQL Server **AFTER UPDATE DML trigger runs once per statement**. When updating 200 rows, `inserted` holds 200 new row images and `deleted` holds 200 old row images.

### Exercise 16

It reads only a single variable across the entire `inserted` set, risking logging only one out of 200 employees. Proper approach:

```sql
INSERT INTO staff_audit (
    staff_id, old_salary, new_salary
)
SELECT i.staff_id,
       d.monthly_salary,
       i.monthly_salary
FROM inserted AS i
JOIN deleted AS d
  ON d.staff_id = i.staff_id;
```

This assumes `staff_id` does not change and table/column names match SQL Server.

### Exercise 17

```sql
DELIMITER $$

CREATE TRIGGER trg_staff_before_insert_example
BEFORE INSERT ON staff
FOR EACH ROW
BEGIN
    SET NEW.email = LOWER(TRIM(NEW.email));
END$$

DELIMITER ;
```

This trigger only listens to INSERT events. If an UPDATE changes `email`, a matching `BEFORE UPDATE` trigger or another normalization path is required.

### Exercise 18

**SQLite** supports `INSTEAD OF INSERT` on views; **MySQL does not**.

```sql
-- SQLite
CREATE TRIGGER insert_staff_through_view
INSTEAD OF INSERT ON staff_public_view
FOR EACH ROW
BEGIN
    INSERT INTO staff (staff_id, email)
    VALUES (NEW.staff_id, lower(trim(NEW.email)));
END;
```

This assumes `staff_public_view` and `staff` have matching schemas.

### Exercise 19

In Oracle, assigning `:NEW.monthly_salary := ...` belongs in **BEFORE ROW** when modifying new column values is permitted. AFTER ROW is not where `:NEW` is modified. A row trigger reading the table currently being modified by the statement can trigger a **mutating-table restriction**, such as `ORA-04091`. Consider a compound trigger with post-statement processing or an alternative design.

### Exercise 20

The email could be sent **before the transaction rolls back**, broadcasting a notification for a change that never existed. A safer solution is usually a **transactional outbox**: write the event in the same transaction, COMMIT, and let a worker send it with retries and idempotency.

### Exercise 21

`TRUNCATE` is fundamentally different from row-by-row `DELETE`, so it cannot be relied upon to fire `AFTER DELETE FOR EACH ROW`. PostgreSQL provides `BEFORE TRUNCATE` or `AFTER TRUNCATE` **statement-level triggers** on eligible objects.

### Exercise 22

No. MySQL upserts can pass through **BEFORE INSERT** and then execute the UPDATE branch on key conflict, following corresponding trigger rules. Test the exact flow, especially when auditing, normalizing, or updating aggregates.

### Exercise 23

Risk: **10,000 full scans** of a million-row table, spiking CPU/I/O, prolonging transactions, and increasing contention. On Oracle, it also risks mutating-table errors.

Two alternatives:

- Use **AFTER STATEMENT/transition tables** (where supported) or Oracle compound triggers for set-based processing.
- Maintain old/new deltas or move to summary tables/batch pipelines if business latency allows, avoiding per-row full-table SUMs.

### Exercise 24

Evaluate:

- **Privileges and sensitive data access:** the function owner may hold broader rights than the caller; restrict readable/writable objects, audit logs, and execute privileges.
- **SQL object resolution / `search_path`:** prevent hijacking via unqualified object names or unsafe search paths; review function code and privilege grants.

Also consider transaction scope, data leakage via errors/logs, and audit-table tampering controls.

### Exercise 25

| DBMS | Normalize before write | Audit after change | UPDATE via join view |
| --- | --- | --- | --- |
| PostgreSQL | BEFORE ROW edits NEW | AFTER ROW/STATEMENT | INSTEAD OF ROW view |
| SQL Server | Validation/set-based INSTEAD OF; no BEFORE | AFTER statement using `inserted`/`deleted` | INSTEAD OF on view |
| MySQL | BEFORE ROW edits NEW | AFTER ROW | No view INSTEAD OF; use another write path |
| Oracle | BEFORE ROW edits `:NEW` | AFTER ROW/statement | INSTEAD OF ROW view when eligible |
| SQLite | Validation/app/view INSTEAD OF; no MySQL-style NEW assignment | AFTER ROW | INSTEAD OF ROW view |

Confirm **how triggers handle rows/statements** and DBMS-specific constraints before porting code.

---

## 44. Trigger Selection Process for Production Systems

Before writing a trigger, answer in order:

1. **Is a trigger truly needed?** Would a constraint, generated column, or explicit write code be simpler and easier to control?
2. **Which events must be captured?** INSERT, UPDATE, DELETE, UPSERT, MERGE, TRUNCATE; which paths remain uncovered?
3. **What does the timing mean?** BEFORE to alter/check NEW, AFTER to record affected data, INSTEAD OF to replace the DML path?
4. **Does the DBMS support it?** SQL Server lacks DML BEFORE; MySQL lacks INSTEAD OF; SQLite lacks statement-level DML triggers.
5. **Per row or per statement?** DML can modify 0, 1, or many rows.
6. **How are OLD/NEW accessed?** PostgreSQL `NEW`/`OLD`, Oracle `:NEW`/`:OLD`, SQL Server `inserted`/`deleted`.
7. **Can NEW be modified?** Never infer from being able to read NEW that you can assign to it in every engine/timing.
8. **Which tables does the trigger modify?** Can it cause trigger chains or recursion?
9. **Is rollback consistent?** Do audits/outboxes share the same transaction? Are there external side effects?
10. **Are constraints protecting invariants?** Triggers are not default replacements for PK/UNIQUE/FK/CHECK.
11. **Is processing order part of the business rule?** Never depend on unguaranteed row ordering or trigger names.
12. **How does it perform on large batches?** Row-level triggers can multiply expensive queries N times.
13. **Are there lock, deadlock, mutating-table, or privilege escalation risks?**
14. **Are audit and retention policies defined?** Who can view, modify, or delete audit entries?
15. **When porting DBMSs, does the logic need redesign?** Port the data contract, not keywords.

## 45. Summary

The three trigger timings cannot be understood apart from **the DBMS and firing level**:

- **BEFORE** participates prior to the write operation; in PostgreSQL, MySQL, and Oracle, BEFORE ROW provides engine-specific syntax to transform new values. SQLite does not allow assigning NEW that way, and SQL Server has no standard DML BEFORE triggers.
- **AFTER** records or updates dependent state after the DML operation, but **does not mean the transaction has COMMITted**. PostgreSQL/Oracle offer row and statement variants, SQL Server uses statement-level `inserted`/`deleted` sets, and MySQL/SQLite are primarily row-level.
- **INSTEAD OF** defines custom DML execution replacing the target object's default behavior, particularly valuable for **complex views**. PostgreSQL, Oracle, and SQLite support it per row on views; SQL Server supports it on tables/views at statement level; MySQL has no equivalent INSTEAD OF syntax.

When choosing a trigger, always pair **"when does it run?"** with **"how many times does it run?", "what data can it read/edit?", "does it issue DML itself?", and "what happens on rollback?"**. Mastering these four dimensions helps you design accurate triggers, avoid multi-row bugs, and migrate applications safely across SQL database engines.

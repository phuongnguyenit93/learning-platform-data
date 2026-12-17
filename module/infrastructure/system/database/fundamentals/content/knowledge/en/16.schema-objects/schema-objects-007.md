# Triggers: Execution Timing, Benefits, and Risks of Hidden Logic

A class enrollment system needs to record **who changed an enrollment status**, **what it changed from and to**, and **when the change happened**. If every application has to remember to write that audit log manually, it takes only one admin screen or one data import job forgetting that step for the history to be incomplete.

A database can automatically execute a piece of logic when a data event occurs. That mechanism is called a **trigger**. Triggers allow attaching behavior to events such as inserting, updating, or deleting rows; depending on the DBMS, triggers can also run before/after a statement or replace operations on a view.

Triggers are useful when consistent behavior must be enforced at the data layer, yet they can also introduce **hidden logic**: a seemingly simple `INSERT` silently writes audit logs, updates another table, or aborts a transaction. Therefore, you must understand **firing timing, row-level vs. statement-level scope, OLD/NEW data, transaction effects, and testing practices** before adopting them.

This lesson belongs to the **Schema Objects** chapter of the **DATABASE_FUNDAMENTALS** module. It uses **PostgreSQL** as the illustrative DBMS; trigger syntax and behavior differ across PostgreSQL, MySQL, SQL Server, Oracle Database, and other systems.

After this lesson, you will be able to:

- Explain what a trigger is, which events it binds to, and when it executes.
- Distinguish `BEFORE`, `AFTER`, `INSTEAD OF`, row-level triggers, and statement-level triggers.
- Use `OLD` and `NEW` appropriately to validate or adjust data.
- Write PostgreSQL triggers to automatically maintain update timestamps and record change history.
- Distinguish triggers from `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, defaults, and application logic.
- Recognize risks around hidden logic, recursion, execution order, transactions, concurrency, performance, and security.
- Decide when to use triggers versus constraints, procedures, application logic, or outbox patterns.

## 1. What Is a Trigger?

A **trigger** is a schema object attached to a table, view, or DBMS-supported event. When the declared event occurs, the DBMS automatically invokes the trigger according to defined rules.

Examples of events:

- A new row is inserted into `enrollments`.
- An enrollment status is updated.
- A row is deleted from a table.
- A `TRUNCATE` statement empties a table (on DBMSs supporting triggers for this event).
- Some DBMSs also support schema-level or database-level triggers for DDL events such as creating, altering, or dropping objects.

Triggers are commonly used to:

- Record **audit logs** (change history).
- Normalize or populate values before saving.
- Validate complex data rules.
- Maintain summary data or auxiliary tables.
- Implement custom write logic through views.

A trigger is not a statement that an application calls directly like an ordinary function. The application executes an operation that raises an event; the DBMS decides whether the corresponding trigger fires.

### How does a trigger differ from an ordinary function?

An ordinary function is invoked explicitly by the application:

```sql
SELECT calculate_discount(100000);
```

A trigger is invoked **by an event**:

```sql
UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;
```

If an `AFTER UPDATE` trigger exists on `enrollments`, the DBMS automatically calls the trigger function after the update within the declared scope. The writer of the `UPDATE` statement does not manually call the audit function.

**Key point:** triggers often give write operations side effects that are not immediately visible at the SQL call site.

## 2. Components That Define How a Trigger Behaves

When reading a trigger definition, look for six elements:

| Component | Question | Example |
| --- | --- | --- |
| **Target object** | Which table, view, or event is the trigger attached to? | `ON enrollments` |
| **Event** | Which operation triggers it? | `INSERT`, `UPDATE`, `DELETE` |
| **Timing** | Does it run before, after, or instead of the operation? | `BEFORE`, `AFTER`, `INSTEAD OF` |
| **Granularity** | Once per row or once per statement? | `FOR EACH ROW`, `FOR EACH STATEMENT` |
| **Condition** | Is there a filter controlling when it fires? | `WHEN (OLD.status IS DISTINCT FROM NEW.status)` |
| **Handler function** | Which logic executes? | `EXECUTE FUNCTION audit_status_change()` |

A trigger definition only makes sense when reading **all of its elements**, not just the trigger name.

For instance, one `AFTER UPDATE` trigger may run once per affected row while another on the same event runs once for the entire statement. Those two triggers have vastly different impacts and costs.

## 3. Three Timings: BEFORE, AFTER, and INSTEAD OF

PostgreSQL provides three primary firing timings for data triggers.

### 3.1. BEFORE: before the row write completes

A `BEFORE` trigger runs before the DBMS performs the corresponding row operation. The trigger can:

- Validate incoming data.
- Normalize or modify fields of the row about to be written.
- Reject the row by raising an exception.
- In a PostgreSQL row-level trigger, return `NULL` to skip the operation for that specific row.

Example: automatically setting `updated_at` before saving a row:

```sql
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := statement_timestamp();
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_students_set_updated_at
BEFORE UPDATE ON students
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();
```

When a `students` row is updated, the trigger sets `NEW.updated_at` to the current statement's start timestamp and returns `NEW` so the DBMS writes the adjusted row.

### 3.2. AFTER: after the row/statement operation has occurred

An `AFTER` trigger runs after the corresponding event. It fits tasks that need to see the resulting row state produced by the operation, such as:

- Writing change audit logs.
- Updating auxiliary tables.
- Recording domain events in an outbox table.
- Validating or processing post-operation outcomes.

Example: after an enrollment status changes, insert an audit row. A full hands-on example appears in section 8.

**Note:** `AFTER` does not mean the data has already been committed and is visible to all other transactions. In PostgreSQL, triggers still run within the statement's transaction; if the transaction rolls back, both the operation and any audit rows written by the trigger roll back as well.

### 3.3. INSTEAD OF: replacing operations on a view

`INSTEAD OF` is commonly used on **views** to define how an `INSERT`, `UPDATE`, or `DELETE` against the view translates into operations on underlying base tables.

For example, a view combining student details and contact info may not be automatically updatable as desired. An `INSTEAD OF` trigger can intercept writes on the view and update the appropriate base tables.

In PostgreSQL, `INSTEAD OF` triggers are **row-level** triggers on views. They must return `NEW` if the row was handled or `NULL` if skipped by trigger logic.

This is an advanced feature; do not use view triggers simply to mask a confusing data model.

### Comparing the three timings

| Timing | Common purpose | Can modify NEW? | Typical use cases |
| --- | --- | --- | --- |
| `BEFORE` | Validate, normalize, or adjust rows before writing. | Yes, in eligible row-level triggers. | Setting `updated_at`, normalizing codes. |
| `AFTER` | Record or react based on changes that already took place. | Not used to alter the base row via `NEW`; requires another statement if updating tables. | Auditing, outbox, auxiliary tables. |
| `INSTEAD OF` | Perform alternative write handling on a view. | Can build/adjust rows processed through the view. | Making complex views writable via triggers. |

## 4. Row-Level Triggers vs. Statement-Level Triggers

Beyond timing, you must determine **how many times** the trigger runs.

### 4.1. Row-level trigger (FOR EACH ROW)

The trigger is invoked for **every affected row**.

If one statement updates 100 rows and has a `FOR EACH ROW` trigger, the trigger can be invoked 100 times.

Example:

```sql
CREATE TRIGGER trg_students_set_updated_at
BEFORE UPDATE ON students
FOR EACH ROW
EXECUTE FUNCTION set_updated_at();
```

If an `UPDATE` modifies three students, the trigger function executes once per student, each with its own `NEW` record.

### 4.2. Statement-level trigger (FOR EACH STATEMENT)

The trigger is invoked **once for the entire statement**, regardless of how many rows the statement affects. In PostgreSQL, statement-level triggers even execute when the statement affects zero rows.

Trigger skeleton example:

```sql
CREATE OR REPLACE FUNCTION log_student_update_statement()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE NOTICE 'Một câu lệnh UPDATE đã chạy trên students';
    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_students_update_statement
AFTER UPDATE ON students
FOR EACH STATEMENT
EXECUTE FUNCTION log_student_update_statement();
```

This trigger has no per-row `OLD`/`NEW` variables. It only knows that **the statement event** occurred; to inspect the specific set of changed rows, PostgreSQL offers transition tables on eligible `AFTER` triggers.

### 4.3. Comparison

| Criterion | Row-level | Statement-level |
| --- | --- | --- |
| Execution count | Once per affected row. | Once per SQL statement. |
| `OLD`/`NEW` data | Has the current corresponding row records. | No single row pair. |
| Suitable for | Per-row adjustments, detailed per-record auditing. | Statement-level event logging, set-based delta processing. |
| Overhead | Can grow substantially during bulk updates. | Fewer invocations, though it does not automatically expose row details without transition tables. |
| PostgreSQL | Supports `FOR EACH ROW`. | Supports `FOR EACH STATEMENT`. |

**Do not confuse:** `FOR EACH STATEMENT` does not mean it only fires when at least one row actually changed. In PostgreSQL, statement-level triggers fire whenever the statement event executes, even when zero rows matched.

## 5. Common Trigger Events

Data triggers typically bind to one or more events:

- `INSERT`: inserting rows.
- `UPDATE`: modifying rows; PostgreSQL also supports `UPDATE OF column_name` to narrow firing to statements listing specific columns in `SET`.
- `DELETE`: deleting rows.
- `TRUNCATE`: rapidly emptying a table; PostgreSQL supports `TRUNCATE` triggers only at the statement level.

Example multi-event trigger:

```sql
CREATE TRIGGER trg_enrollments_change_audit
AFTER INSERT OR UPDATE OR DELETE ON enrollments
FOR EACH ROW
EXECUTE FUNCTION audit_enrollment_change();
```

The trigger function must handle each case explicitly:

- On `INSERT`, typically read `NEW`.
- On `UPDATE`, typically compare `OLD` and `NEW`.
- On `DELETE`, typically read `OLD`.

You cannot assume every record variable is meaningful across all events. In PostgreSQL, `OLD` has no prior row on `INSERT`, and `NEW` has no new row on `DELETE`.

### UPDATE OF column: columns listed in SET

Example:

```sql
CREATE TRIGGER trg_enrollments_status_audit
AFTER UPDATE OF status ON enrollments
FOR EACH ROW
EXECUTE FUNCTION audit_enrollment_status();
```

The trigger is considered whenever an `UPDATE` statement lists `status` in its `SET` clause. That alone **does not prove the value actually changed**.

Example:

```sql
UPDATE enrollments
SET status = status
WHERE enrollment_id = 501;
```

`status` is still listed in `SET` even though old and new values are identical. If you only want to write audit entries when the value truly differs, add a `WHEN` clause or compare `OLD` and `NEW` inside the function.

## 6. OLD and NEW: Reading Before and After States

In PostgreSQL row-level triggers:

- `OLD` is the row **before the operation** for `UPDATE` and `DELETE`.
- `NEW` is the **new row** for `INSERT` and `UPDATE`.
- For `DELETE`, there is no `NEW` because the row is being removed.
- For `INSERT`, there is no `OLD` because no prior row existed.

| Event | OLD | NEW |
| --- | --- | --- |
| `INSERT` | No old row. | Row about to be inserted. |
| `UPDATE` | Row before update. | New row after update. |
| `DELETE` | Row about to be deleted. | No new row. |

### Example: rejecting non-positive capacity

```sql
CREATE OR REPLACE FUNCTION validate_class_capacity()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.capacity <= 0 THEN
        RAISE EXCEPTION
            'Sức chứa phải lớn hơn 0, giá trị nhận được: %',
            NEW.capacity;
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_class_capacity_positive
BEFORE INSERT OR UPDATE OF capacity ON class_offerings
FOR EACH ROW
EXECUTE FUNCTION validate_class_capacity();
```

The trigger inspects `NEW.capacity` before the row is written. If invalid, `RAISE EXCEPTION` aborts the operation.

However, this rule **should be declared using `NOT NULL` and `CHECK`** when it is strictly a single-row condition:

```sql
capacity INTEGER NOT NULL CHECK (capacity > 0)
```

Using a trigger here is solely to demonstrate `NEW`, not the preferred design choice. Declarative constraints are clearer, easier to inspect, and generally better optimized by the DBMS.

## 7. BEFORE UPDATE Trigger for Auto-Updating updated_at

A common requirement is that whenever a row is modified, its `updated_at` column reflects the most recent modification timestamp.

Create sample table:

```sql
CREATE TABLE student_profiles (
    student_id BIGINT PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Create trigger function:

```sql
CREATE OR REPLACE FUNCTION touch_updated_at()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.updated_at := statement_timestamp();
    RETURN NEW;
END;
$$;
```

Attach function to event:

```sql
CREATE TRIGGER trg_student_profiles_touch
BEFORE UPDATE ON student_profiles
FOR EACH ROW
EXECUTE FUNCTION touch_updated_at();
```

Test update:

```sql
UPDATE student_profiles
SET display_name = 'Tên mới'
WHERE student_id = 101;

SELECT student_id, display_name, updated_at
FROM student_profiles
WHERE student_id = 101;
```

`updated_at` updates automatically. Applications do not have to remember to include this column in every `UPDATE`.

### Why use statement_timestamp()?

In PostgreSQL:

- `CURRENT_TIMESTAMP` / `transaction_timestamp()` reflects the start of the **transaction**.
- `statement_timestamp()` reflects the start of the **current statement**.
- `clock_timestamp()` reads the actual wall clock at function call time and can advance mid-statement.

Pick whichever timestamp matches your intended semantics. When multiple rows update in one statement, `statement_timestamp()` assigns the same statement timestamp to all of them, whereas `clock_timestamp()` can vary between rows.

**Note:** This trigger runs whenever an `UPDATE` touches a row, even if `display_name` is reassigned to its existing value. If you only want to bump the timestamp when specific columns actually change, add a `WHEN` condition or compare `OLD` and `NEW`.

## 8. AFTER UPDATE Trigger for Recording Change History

An audit log answers: how did enrollment status change? Which DB role performed it? When did it happen?

Suppose we have:

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_code VARCHAR(20) NOT NULL,
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled', 'completed'))
);
```

Audit table:

```sql
CREATE TABLE enrollment_status_audit (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    enrollment_id BIGINT NOT NULL,
    old_status VARCHAR(12),
    new_status VARCHAR(12),
    changed_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp(),
    changed_by TEXT NOT NULL DEFAULT CURRENT_USER
);
```

The audit table here intentionally **omits a foreign key to `enrollments`** so history survives even if retention policies allow deleting enrollment rows. In production systems, choose retention policies and history links per audit requirements; you might use `RESTRICT` FKs, store snapshots, or design dedicated event tables.

Trigger function:

```sql
CREATE OR REPLACE FUNCTION audit_enrollment_status()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO enrollment_status_audit (
        enrollment_id,
        old_status,
        new_status
    )
    VALUES (
        OLD.enrollment_id,
        OLD.status,
        NEW.status
    );

    RETURN NEW;
END;
$$;
```

Trigger definition:

```sql
CREATE TRIGGER trg_enrollments_status_audit
AFTER UPDATE OF status ON enrollments
FOR EACH ROW
WHEN (OLD.status IS DISTINCT FROM NEW.status)
EXECUTE FUNCTION audit_enrollment_status();
```

Test:

```sql
UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;
```

If status actually changed, the trigger writes an audit row capturing old status, new status, timestamp, and executing DB role.

### Why use IS DISTINCT FROM?

Standard equality checks with `NULL` can yield `UNKNOWN`. PostgreSQL's `IS DISTINCT FROM` provides a null-safe comparison:

- Two equal values—even if both are `NULL`—are not distinct.
- One `NULL` and one non-null value are distinct.
- Two different non-null values are distinct.

In this example `status` is `NOT NULL`, yet this phrasing clearly states intent and remains safe for nullable columns.

### Is auditing inside a trigger atomic?

Yes. The enrollment update and the audit insert run in the **same transaction**. If inserting the audit row fails, the original update cannot complete as a successful transaction either. If the transaction rolls back, both changes are undone.

This helps when the requirement is **never update status without recording an audit entry**. However, it also means a broken audit table or trigger will block the primary write path—a deliberate trade-off you must accept.

## 9. Statement-Level Triggers and Transition Tables in PostgreSQL

Row-level triggers expose `OLD`/`NEW` per row. If a single statement updates thousands of records and you want to process **the changed row set**, PostgreSQL supports **transition relations** (transition tables) in eligible statement-level `AFTER` triggers.

Conceptual example:

```sql
CREATE OR REPLACE FUNCTION log_updated_enrollments()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO enrollment_update_batches (
        enrollment_id,
        new_status
    )
    SELECT enrollment_id, status
    FROM new_rows;

    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_enrollments_update_batch
AFTER UPDATE ON enrollments
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION log_updated_enrollments();
```

This example assumes an `enrollment_update_batches` table with matching columns already exists. `new_rows` is a transition table holding the new row versions from the update statement; it is not a persistent storage table.

Transition tables carry restrictions by DBMS and trigger type. In PostgreSQL, they work with eligible `AFTER` triggers and cannot be freely combined with every trigger form or `UPDATE OF column` the way row-level triggers in section 5 can.

To compare old and new states across the entire batch, PostgreSQL allows declaring both `OLD TABLE` and `NEW TABLE` on eligible statement-level triggers. Verify exact syntax against your PostgreSQL version's documentation.

**Use statement-level triggers only when set-based processing genuinely pays off.** Complex trigger functions relying on transition tables can be harder to follow than explicit queries or procedures.

## 10. Triggers vs. Data Constraints: Choosing the Right Tool

Do not use triggers for every rule. SQL already provides direct declarative mechanisms.

| Need | Usually preferred mechanism | Example |
| --- | --- | --- |
| A column cannot be missing | `NOT NULL` | `full_name NOT NULL` |
| Values must be unique | `PRIMARY KEY` or `UNIQUE` | `UNIQUE(email)` |
| Value must reference an existing row | `FOREIGN KEY` | `student_id REFERENCES students` |
| Condition within a single row | `CHECK` | `capacity > 0` |
| Default value when omitted | `DEFAULT` | `created_at DEFAULT CURRENT_TIMESTAMP` |
| Log audits on changes | Trigger or controlled app/procedure | Record `OLD.status`, `NEW.status` |
| Multi-step logic called intentionally | Stored procedure or app transaction | Enroll in class and record payment |
| External notifications / email / events | Outbox + worker or message broker | Send notification after commit |

### Why are constraints generally better than triggers?

- Constraints state **intent** visibly right in the schema.
- The DBMS can apply appropriate optimizations and integrity enforcement.
- Anyone reading the schema sees the rule without hunting for hidden trigger functions.
- Migration tools, ORMs, and tests inspect declarative constraints more easily.

For instance, `capacity > 0` should be written:

```sql
ALTER TABLE class_offerings
ADD CONSTRAINT ck_class_offerings_capacity_positive
CHECK (capacity > 0);
```

There is no reason to write a trigger just to validate a simple single-row predicate.

### When are triggers justified?

Triggers can fit when:

- An invariant must be enforced across **every write path to the database**, including apps, ETL jobs, and admin tools.
- Auditing must be captured centrally.
- Per-row preprocessing is required before saving and declarative constraints cannot express it.
- Writes through a view need custom mapping.
- There is a clear technical case for auxiliary summary tables or transition tables.

Even then, triggers must be documented, tested, and monitored as critical application logic.

## 11. Triggers Do Not Automatically Solve Concurrency Contention

A classic design bug is writing a trigger that checks remaining seats by counting active enrollments:

```text
If active enrollment count >= capacity:
    reject
Else:
    allow INSERT
```

It sounds logical, yet **two concurrent transactions** can both see one remaining seat:

1. Transaction A checks and sees one seat left.
2. Transaction B also checks and sees one seat left.
3. A inserts an enrollment.
4. B inserts an enrollment.
5. The class exceeds capacity.

Putting that count inside a trigger does not eliminate the race condition. A trigger is just a place where code runs; it does not replace locking, isolation levels, or proper constraints.

### How to handle it

Depending on the model, you can:

- Lock the class row with `SELECT ... FOR UPDATE` inside the same transaction before counting and inserting, serializing requests for that class.
- Maintain a seat counter via a conditional `UPDATE` and verify the affected row count.
- Use an appropriate transaction isolation level and retry on serialization failures.
- Declare unique constraints for duplicate conditions expressible via `UNIQUE`.

If using a trigger for seat allocation, ensure **every write path** touching enrollments and capacity follows the exact same locking strategy. Test with concurrent sessions, not just sequential single-session commands.

## 12. Triggers Execute Inside Transactions: Benefits and Limits

In PostgreSQL, triggers are fired by write statements and execute within that operation's **transaction context**.

Diagram:

```mermaid
flowchart TD
    A["Application sends UPDATE enrollments"]
    B["DBMS begins processing statement"]
    C["BEFORE trigger if any"]
    D["Execute row update"]
    E["AFTER trigger if any"]
    F["Statement completes"]
    G["COMMIT transaction"]
    H["ROLLBACK on error"]
    A --> B --> C --> D --> E --> F --> G
    C --> H
    D --> H
    E --> H
```

If a trigger raises an error, the statement fails and the transaction may have to roll back. This preserves atomicity for changes inside the DBMS.

### Do not send emails directly from a trigger

Suppose a trigger calls an external email service immediately upon class enrollment. Problems arise:

- The email succeeds, yet the DB transaction rolls back afterward.
- The DB transaction commits, yet the email service fails.
- Retries can send the email twice.
- External network calls keep the DB transaction and locks open longer.

A safer design is usually a **transactional outbox**:

1. Within the same transaction as the enrollment, insert a row into `outbox_events`.
2. The transaction commits; the enrollment and the outbox event either persist together or roll back together.
3. A separate worker reads the outbox and dispatches notifications to external systems.
4. The worker marks events processed and handles retries/idempotency.

A trigger may insert an outbox row if that fits the architecture, but **never turn a trigger into a place for network calls, emails, or long-running workflows**.

## 13. Hidden Logic Risk: A Simple Statement Can Cause Many Effects

Suppose a developer reads:

```sql
UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;
```

They might assume only one column on one row changes. Yet triggers might simultaneously:

- Write an audit entry.
- Update remaining seat counts.
- Insert an outbox event.
- Trigger notifications (if poorly designed to call external services).
- Update summary tables or class status.

Without knowing triggers exist, it is hard to explain why one statement triggers widespread writes.

### Common risks

| Risk | Symptom | Consequence |
| --- | --- | --- |
| **Hidden side effects** | `INSERT` on one table modifies another table. | Maintainers struggle to trace impacts. |
| **Recursion** | Trigger updates the very table that fired it. | Repeated calls, depth errors, or infinite logic loops. |
| **Multiple trigger firings** | Both row-level and statement-level triggers attached. | Audits or counters recorded multiple times. |
| **Order dependency** | Multiple triggers with same timing/event mutate data. | Unpredictable results if DBMS rules are unknown. |
| **Cascading effects** | FK cascades trigger further operations. | A delete operation fans out into many other triggers. |
| **Hard to test** | Tests mock app methods without testing DB triggers. | Missed side effects or rollback bugs. |
| **Write overhead** | Every written row drags along extra processing. | Bulk statements slow down drastically. |
| **DBMS lock-in** | Logic relies on proprietary syntax. | Hard to migrate DBMSs or run multi-DBMS tests. |

Triggers can improve consistency, yet creating too much implicit behavior raises maintenance costs.

## 14. Recursion and Mutually Triggering Chains

A trigger can issue another `UPDATE`/`INSERT` statement. That new statement can fire another trigger, including triggers on the original table itself.

Conceptual bug example:

```text
AFTER UPDATE ON students
  -> UPDATE students SET updated_at = ...
      -> AFTER UPDATE trigger on students fires again
          -> UPDATE students ...
              -> repeats indefinitely
```

How to avoid this:

- If you only need to adjust `NEW` before saving, prefer `BEFORE UPDATE` and assign `NEW.updated_at` directly.
- Avoid writing `AFTER` triggers that update the same row solely to modify columns editable in `BEFORE`.
- Map out trigger chains across tables clearly.
- Test write paths that can trigger one another.
- If using stop conditions, base them on **actual state changes**, not arbitrary flags alone.

PostgreSQL offers `pg_trigger_depth()` to inspect trigger nesting depth, though using it to paper over a cyclic design is rarely a good fix. Fix the root cause of recursion first.

## 15. Execution Order Across Multiple Triggers

A single table can have multiple triggers for the same event. For example:

- A `BEFORE UPDATE` trigger normalizing codes.
- A `BEFORE UPDATE` trigger updating timestamps.
- An `AFTER UPDATE` trigger logging audits.

When multiple triggers share timing and event, firing order depends on the DBMS.

**In PostgreSQL**, triggers of the same kind fire in **alphabetical order by trigger name**. Therefore, naming affects execution order. Never assume this rule holds identically across all DBMSs.

If two triggers both modify `NEW.code`, the final value can depend on firing order. A better approach is usually consolidating tightly coupled steps into one clear `BEFORE` function or designing them so order does not alter outcomes.

For systems with multiple triggers, maintain an inventory:

| Trigger | Event | Timing | Granularity | Effect |
| --- | --- | --- | --- | --- |
| `trg_students_normalize` | `INSERT`, `UPDATE` | `BEFORE` | `ROW` | Normalizes code |
| `trg_students_touch` | `UPDATE` | `BEFORE` | `ROW` | Sets `updated_at` |
| `trg_students_audit` | `UPDATE` | `AFTER` | `ROW` | Writes audit log |

This table lets readers see **actual side effects** without hunting through every migration file before editing a column.

## 16. Triggers and Cascading Deletes

Foreign keys can specify referential actions like `ON DELETE CASCADE`. When a parent row is deleted, the DBMS can automatically delete related child rows.

Example:

```sql
FOREIGN KEY (course_id)
REFERENCES courses(course_id)
ON DELETE CASCADE
```

If child table `enrollments` has triggers, understand that cascading deletes can generate delete events and fire attached triggers per DBMS behavior. PostgreSQL fires corresponding triggers for rows affected by referential actions.

This is why caution is needed when combining:

- `ON DELETE CASCADE`.
- Audit triggers.
- Counter-maintenance triggers.
- Triggers across multiple linked tables.

If the goal is to **preserve enrollment history**, physical cascading deletes may conflict with business rules. You may need to block deletes (`RESTRICT`), use soft deletes, or store audit/snapshot records under an explicit policy.

## 17. Performance: Triggers Increase Write Costs

Every trigger adds work to write statements. Row-level triggers in particular can add significant overhead during bulk updates.

Example:

```sql
UPDATE students
SET is_active = FALSE
WHERE registered_at < TIMESTAMPTZ '2020-01-01 00:00:00+07:00';
```

If this statement affects 100,000 rows and three `FOR EACH ROW` triggers are attached, the DBMS can execute hundreds of thousands of trigger function calls, plus any sub-queries inside those functions.

Ways to keep overhead in check:

- Fire only when needed: `UPDATE OF status`, `WHEN (...)`.
- Avoid re-querying large tables per row when set-based processing is possible.
- Use statement-level triggers and transition tables where appropriate in PostgreSQL.
- Index queries executed inside trigger functions if benchmarks show it is needed.
- Avoid expensive function calls or external services on each firing.
- Benchmark under realistic write volumes, including bulk operations.

**Do not assume statement-level is always faster.** When row-by-row semantics are genuinely required, a statement-level trigger may complicate code or force awkward set reconstruction. Choose by semantics and measure performance.

## 18. Security and Execution Privileges

Triggers run in an execution privilege context with security implications. PostgreSQL distinguishes `SECURITY INVOKER` and `SECURITY DEFINER` functions; execution rights, function ownership, and `search_path` determine which objects a trigger can access.

Principles:

- Restrict `CREATE`, `ALTER`, `DROP TRIGGER`, and privileges to modify trigger functions.
- Audit `SECURITY DEFINER` functions carefully; prevent users from hijacking object resolution via `search_path`.
- When using `SECURITY DEFINER`, set a safe `search_path` and reference tables/functions with schema-qualified names where appropriate.
- Do not assume `CURRENT_USER` always reflects the application end user; connection pools typically share one DB role.
- If you need to log the application user, use a trusted application-set session context and restrict who can modify it.
- Verify interactions among triggers, row-level security (RLS), table grants, and function grants on your exact PostgreSQL version.

An audit trigger can be disabled or altered by a role with sufficient administrative privileges. Hence, **in-database auditing alone cannot protect against fully privileged DB administrators**. If tamper resistance is a strict compliance requirement, consider independent logging systems, separation of duties, and dedicated archival workflows.

## 19. Debugging and Testing Triggers

When a write statement produces unexpected side effects, inspect in order:

1. Which triggers are attached to the table/view?
2. Which events and timings do they use?
3. Are they row-level or statement-level?
4. Are there `WHEN` or `UPDATE OF` filters?
5. How does the trigger function read `OLD`/`NEW`?
6. Which functions or tables does the trigger touch?
7. Can it trigger downstream triggers?
8. Did the transaction commit or roll back?
9. Are FK cascades or bulk operations involved?
10. Do execution privileges and RLS interact?

### Minimal test matrix

| Test case | What to verify |
| --- | --- |
| `INSERT` one row | Which trigger fires; are `NEW` values right? |
| `UPDATE` changing actual value | Did audit/side logic run exactly once? |
| `UPDATE` assigning identical value | Did `WHEN` prevent unnecessary audit entries? |
| `DELETE` one row | Was `OLD` recorded accurately? |
| Statement affecting 0 rows | Did statement-level triggers behave as expected? |
| Statement affecting many rows | Any duplicate writes or severe slowdowns? |
| Transaction rollback | Did both base data and audit entries roll back together? |
| FK cascade | Did affected child triggers behave properly? |
| Two concurrent write sessions | Any race conditions or deadlocks? |
| Unprivileged user | Do triggers/functions obey security policies? |

### Testing rollback with an audit trigger

In a test environment:

```sql
BEGIN;

UPDATE enrollments
SET status = 'cancelled'
WHERE enrollment_id = 501;

SELECT *
FROM enrollment_status_audit
WHERE enrollment_id = 501;

ROLLBACK;
```

Inside the transaction, the newly written audit row is visible. After `ROLLBACK`, neither the status update nor that audit row exists in committed data.

This is a critical check to confirm **audit triggers do not write to an independent system**; they belong to the same DB transaction.

## 20. Safe Deployment, Modification, and Removal of Triggers

Triggers are part of the schema and belong in migrations/version control alongside tables, indexes, and functions.

Example removing a PostgreSQL trigger:

```sql
DROP TRIGGER IF EXISTS trg_enrollments_status_audit
ON enrollments;
```

If the function is no longer used:

```sql
DROP FUNCTION IF EXISTS audit_enrollment_status();
```

**Never drop a function before checking whether other triggers still reference it.** The DBMS may reject it due to dependencies; avoid using `CASCADE` carelessly.

A migration process should include:

1. Reviewing existing triggers and functions.
2. Writing reviewable DDL changes in migrations.
3. Establishing creation ordering for tables, functions, triggers, and grants.
4. Testing against a representative schema/data copy.
5. Testing single-row writes, bulk writes, rollbacks, and concurrency.
6. Benchmarking performance impact.
7. Deploying in a recoverable sequence.
8. Monitoring trigger errors and write latency post-deployment.

`CREATE OR REPLACE FUNCTION` can update a function body in PostgreSQL, whereas changing trigger definitions or attached tables requires explicit migration steps. Avoid editing production directly without history and rollback plans.

## 21. Differences Across DBMSs

Triggers are not completely uniform in syntax and behavior across products.

| DBMS | Key points to verify |
| --- | --- |
| **PostgreSQL** | PL/pgSQL trigger functions, `BEFORE`/`AFTER`/`INSTEAD OF`, row/statement triggers, transition tables, `TRUNCATE` event triggers. |
| **MySQL** | Triggers are normally row-level; supports `BEFORE`/`AFTER` for `INSERT`, `UPDATE`, `DELETE`; syntax and restrictions differ from PostgreSQL. |
| **SQL Server** | Uses set-based `inserted` and `deleted` tables; DML triggers normally fire per statement, so code must handle multi-row sets. |
| **Oracle Database** | Supports multiple timing/row/statement triggers, compound triggers, and PL/SQL-specific features. |
| **SQLite** | Supports triggers with its own syntax and scope; cannot copy PL/pgSQL trigger functions verbatim to SQLite. |

An example using per-row `NEW` and `OLD` in PostgreSQL/MySQL cannot be pasted verbatim into SQL Server, where DML triggers normally operate on multi-row `inserted` and `deleted` virtual tables.

**When switching DBMSs, read official docs for the exact version**, especially regarding trigger ordering, statement/row semantics, recursion, cascades, privileges, and bulk operations.

## 22. When Should You Use Triggers?

Use the following decision table:

| Question | Preferred direction |
| --- | --- |
| Condition checks only a single row, like positive quantity? | `CHECK`, `NOT NULL`. |
| Need to prevent duplicates? | `PRIMARY KEY`, `UNIQUE`, or unique index. |
| Need to reference an existing row? | `FOREIGN KEY`. |
| Need a default value? | `DEFAULT`. |
| Need consistent `updated_at` across all write paths? | `BEFORE UPDATE` trigger or standardized application handling; weigh maintainability. |
| Need auditing for every change regardless of writer? | Audit trigger is a strong candidate. |
| Need a clear multi-step workflow called intentionally? | Stored procedure or service-layer transaction. |
| Need to send emails, webhooks, or call external APIs? | Transactional outbox + post-commit worker. |
| Need cross-row invariants under concurrent writes? | Appropriate constraints, locking/transactions, and concurrency strategy; triggers alone are insufficient. |

### Pre-creation trigger checklist

- [ ] Clearly defined the triggering event and target object.
- [ ] Selected the right `BEFORE`, `AFTER`, or `INSTEAD OF` timing.
- [ ] Selected `ROW` or `STATEMENT` based on processing grain.
- [ ] Understood `OLD`/`NEW` availability for each event.
- [ ] Evaluated declarative constraints as an alternative first.
- [ ] Trigger function has a clear name, purpose, and transparent side effects.
- [ ] No unintended trigger recursion or cascading trigger loops.
- [ ] Concurrency logic uses proper locking/transactions.
- [ ] Rollback and failure behavior tested.
- [ ] Tested bulk statements, cascades, and 0-row statements.
- [ ] Reviewed privileges, `SECURITY DEFINER`, `search_path`, and RLS.
- [ ] Assessed performance and migration sequencing.
- [ ] Documented the trigger so maintainers know what side effects writes carry.

## 23. Self-Check Exercises

### Exercise 1 — Choosing timing

You want to automatically populate `updated_at` on a row before saving. Should you use a `BEFORE` or `AFTER` trigger?

**Hint:** Use a **row-level `BEFORE` trigger** to assign `NEW.updated_at` and `RETURN NEW`. `AFTER` fits post-change logging better than mutating the original row's `NEW`.

### Exercise 2 — OLD and NEW

In a `DELETE` trigger, you need to log the name of the deleted student. Which record variable should you read?

**Hint:** Read **`OLD`**, because `NEW` does not exist during a delete event.

### Exercise 3 — Row-level or statement-level?

An `UPDATE` modifies 500 rows. You want to record a log entry **for every changed row**. Which granularity fits?

**Hint:** **`FOR EACH ROW`**. If you only want one record for the entire statement, consider a statement-level trigger and appropriate transition data.

### Exercise 4 — Does UPDATE OF mean the value changed?

A trigger is declared `AFTER UPDATE OF status`. Can `SET status = status` still cause the trigger to be considered?

**Hint:** **Yes**, because `status` is listed in `SET`. Add `WHEN (OLD.status IS DISTINCT FROM NEW.status)` to run only when the value actually differs.

### Exercise 5 — Does a trigger replace CHECK?

Should `capacity > 0` on a single row be enforced by a trigger or `CHECK`?

**Hint:** Prefer **`CHECK (capacity > 0)` combined with `NOT NULL`** if required. Declarative constraints are simpler and clearer.

### Exercise 6 — Audit rollback

An `AFTER UPDATE` trigger inserts a row into an audit table. Afterward, the transaction rolls back. Does the audit row remain?

**Hint:** **No**, if the audit table lives in the same PostgreSQL database/transaction. Both the base change and the audit row roll back together.

### Exercise 7 — Race condition

A trigger counts active enrollments and allows inserting if a seat remains. Two concurrent transactions both see one seat left. Does the trigger automatically ensure only one gets the seat?

**Hint:** **No**. You need row locking on the class, atomic slot updates, or proper isolation levels, plus multi-session concurrency tests.

### Exercise 8 — Recursive trigger

An `AFTER UPDATE ON students` trigger runs `UPDATE students` to set `updated_at`. What is the risk and what is a better design?

**Hint:** It can re-trigger itself and cause recursion. Using `BEFORE UPDATE` to assign `NEW.updated_at` directly is usually much better.

### Exercise 9 — Sending email inside a trigger

A trigger sends an email immediately when someone enrolls. The DB transaction later rolls back. What can happen?

**Hint:** The email was sent even though enrollment never committed. Use a **transactional outbox** to record the event in the transaction and let a worker send after commit.

### Exercise 10 — Statement-level in PostgreSQL

An `UPDATE` statement matches zero rows. Does a statement-level trigger still execute?

**Hint:** **Yes** in PostgreSQL: statement-level triggers run for the statement event even when zero rows are affected.

### Exercise 11 — Trigger ordering

Two `BEFORE UPDATE` triggers on the same table both alter `NEW.code`. Can you assume creation order determines firing order in PostgreSQL?

**Hint:** No. PostgreSQL fires same-kind triggers in **alphabetical order by trigger name**. Other DBMSs may follow different rules.

### Exercise 12 — Choosing the right tool

An application must ensure email addresses are unique. Should you create a trigger that searches for existing emails and rejects duplicates?

**Hint:** Prefer **`UNIQUE(email)`** (combined with `NOT NULL` if required). Unique constraints handle concurrent conflicts properly, unlike a naive trigger query.

### Exercise 13 — Triggers and cascading deletes

An audit trigger fires after deleting an enrollment row. To retain audit history even when enrollments are physically deleted, must the audit table declare an `ON DELETE CASCADE` FK to enrollments?

**Hint:** No. Cascading would wipe out the audit records too. Pick an audit retention design—for instance, storing snapshot IDs without cascading deletes on logs.

### Exercise 14 — Triggers calling external systems

A trigger invokes an external webhook and succeeds, yet the DB statement fails afterward. What is this issue?

**Hint:** External side effects do not participate atomically in DB transactions. Recording an outbox row inside the transaction and dispatching the webhook post-commit supports retries and reconciliation.

---

**Key Takeaways:** Triggers are logic automatically invoked by the DBMS when events occur. To understand any trigger, inspect its **event, timing, row/statement scope, `OLD`/`NEW` access, and handler function**. Triggers are valuable for auditing, data normalization, and consistent database-level rules, yet they introduce hidden side effects, write overhead, recursion risks, and concurrency pitfalls. Prefer `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, `NOT NULL`, and `DEFAULT` whenever rules can be expressed declaratively; add triggers only with clear justification, documentation, rollback/concurrency tests, and proper schema management.

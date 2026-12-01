# Referencing Old Data, New Data, and Affected Row Sets

## 1. Why Do Triggers Need to Distinguish OLD, NEW, and Row Sets?

A single SQL statement can modify one row or thousands of rows:

~~~sql
UPDATE demo_orders
SET amount = amount + 20,
    order_status = 'PAID'
WHERE order_id IN (101, 102);
~~~

If we want to log **before and after changes**, we need to know:

- What were the **old** and **new** values for row 101?
- What were the **old** and **new** values for row 102?
- Were both rows part of the same UPDATE statement?
- If the UPDATE statement matches zero rows, does the trigger still run?
- When inserting a row, is there an "old row"? When deleting a row, is there a "new row"?
- If only one column changes, how do we avoid logging spurious or redundant entries?
- When an identifier key is updated, which key can pair OLD and NEW?

This is the heart of **Referencing Old Data, New Data, and Affected Row Sets** in **Database SQL → Trigger**.

A trigger is a block of logic automatically called by the database when a matching event occurs on a table or supported object. Although they all attach to `INSERT`, `UPDATE`, and `DELETE`, DBMSs have different trigger models:

- **Row-level triggers**: run individually for each row affected by the event. PostgreSQL uses `OLD`/`NEW` records; MySQL uses `OLD.column`/`NEW.column`; Oracle uses `:OLD`/`:NEW`; SQLite supports `OLD`/`NEW`.
- **Statement-level triggers**: run for the SQL statement, which does not mean running once **per row**. PostgreSQL has `FOR EACH STATEMENT` and can use **transition tables** to read old/new row sets in eligible cases.
- **SQL Server** provides two logical tables, `deleted` and `inserted`, inside DML triggers. Each logical table can hold **0, 1, or many rows**; never write triggers as if they held only a single row.

Three key points to remember:

1. **`OLD`** describes the value **before** the operation; **`NEW`** describes the value **after or proposed to be written**, depending on trigger timing.
2. **Row scope differs from statement scope**: updating 100 rows can fire a row trigger 100 times, yet fire a statement trigger only once for that statement.
3. **Transition row sets have no implicit ordering or positional pairing**: comparing OLD/NEW for each entity across two sets requires a sufficiently stable correlation key.

This lesson uses **PostgreSQL PL/pgSQL** as the primary system for complete examples. Dedicated sections compare SQL Server, MySQL, Oracle, and SQLite. Never copy syntax verbatim from one engine to another.

## 2. Map of OLD and NEW by Operation

### 2.1. What Does an INSERT Row Have?

~~~text
Before INSERT: no row exists in the target table
                    |
                    v
         INSERT (order_id=105, amount=90)
                    |
                    v
After INSERT: NEW = (105, 90, ...)
              No corresponding OLD row
~~~

A row-level `INSERT` trigger has a `NEW` record; there is **no `OLD` record for that row**, because the row did not previously exist in the target table.

### 2.2. What Does an UPDATE Row Have?

~~~text
OLD: (order_id=101, amount=100, status=NEW)
                            |
                    UPDATE amount + 20,
                           status=PAID
                            |
NEW: (order_id=101, amount=120, status=PAID)
~~~

Both records are useful:

- `OLD.amount` = 100;
- `NEW.amount` = 120;
- `OLD.order_status` = NEW;
- `NEW.order_status` = PAID.

### 2.3. What Does a DELETE Row Have?

~~~text
Before DELETE: OLD = (order_id=104, amount=50, status=CANCELLED)
                          |
                        DELETE
                          |
After DELETE: row no longer exists in the target table
              NEW does not exist
~~~

A row-level `DELETE` trigger has `OLD` but has no `NEW` for the deleted row.

### 2.4. Availability Table

| Event | Pre-operation image | Post/proposed image | Row-level PostgreSQL |
| --- | --- | --- | --- |
| INSERT | No old target row | New row | `NEW`; `OLD` unavailable |
| UPDATE | Row before edit | Row after/during edit | Both `OLD` and `NEW` |
| DELETE | Row before deletion | No new row | `OLD`; `NEW` unavailable |
| TRUNCATE | Table-level operation | No standard DML OLD/NEW set | TRUNCATE triggers follow separate rules, not row-level DELETE triggers |

Never assume `TRUNCATE` is equivalent to thousands of `DELETE`s and will generate `OLD` records for each row. PostgreSQL permits statement-level triggers on TRUNCATE, but **does not** provide row-level TRUNCATE triggers with per-row `OLD` like DELETE.

## 3. PostgreSQL Sample Dataset

### 3.1. Creating the Orders Table

~~~sql
CREATE TABLE demo_orders (
    order_id       BIGINT PRIMARY KEY,
    customer_id    BIGINT NOT NULL,
    amount         NUMERIC(12, 2) NOT NULL,
    order_status   TEXT NOT NULL,
    updated_at     TIMESTAMPTZ NOT NULL
                   DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT chk_demo_amount CHECK (amount >= 0),
    CONSTRAINT chk_demo_order_status CHECK (
        order_status IN (
            'NEW', 'PAID', 'CANCELLED', 'REFUNDED'
        )
    )
);
~~~

Load sample data:

~~~sql
INSERT INTO demo_orders (
    order_id, customer_id, amount, order_status
)
VALUES
    (101, 1, 100.00, 'NEW'),
    (102, 1, 250.00, 'NEW'),
    (103, 2, 400.00, 'PAID'),
    (104, 3,  50.00, 'CANCELLED');
~~~

Initial state:

| order_id | customer_id | amount | order_status |
| ---: | ---: | ---: | --- |
| 101 | 1 | 100.00 | NEW |
| 102 | 1 | 250.00 | NEW |
| 103 | 2 | 400.00 | PAID |
| 104 | 3 | 50.00 | CANCELLED |

Suppose business requirements call for logging whenever amount or status changes. We will implement two approaches, each writing to **its own log table** for comparison:

- `demo_order_row_audit`: row trigger using `OLD`/`NEW`.
- `demo_order_set_audit`: statement trigger using `OLD TABLE`/`NEW TABLE`.

You do not necessarily want both in production: having two tables here primarily serves to teach different ways of accessing trigger data.

### 3.2. Row-Level Audit Table

~~~sql
CREATE TABLE demo_order_row_audit (
    audit_id       BIGINT GENERATED ALWAYS AS IDENTITY
                   PRIMARY KEY,
    operation      TEXT NOT NULL,
    order_id       BIGINT NOT NULL,
    old_amount     NUMERIC(12, 2),
    new_amount     NUMERIC(12, 2),
    old_status     TEXT,
    new_status     TEXT,
    logged_at      TIMESTAMPTZ NOT NULL
                   DEFAULT CURRENT_TIMESTAMP
);
~~~

Do not add a foreign key from `demo_order_row_audit.order_id` to `demo_orders.order_id`: a **DELETE** log record needs to survive after the source order is deleted. In real systems, decisions on storing identifiers, partitioning, read permissions, retention periods, and sensitive fields in audits must follow explicit policies.

### 3.3. Set-Based Audit Table

~~~sql
CREATE TABLE demo_order_set_audit (
    audit_id       BIGINT GENERATED ALWAYS AS IDENTITY
                   PRIMARY KEY,
    order_id       BIGINT NOT NULL,
    old_amount     NUMERIC(12, 2),
    new_amount     NUMERIC(12, 2),
    old_status     TEXT,
    new_status     TEXT,
    logged_at      TIMESTAMPTZ NOT NULL
                   DEFAULT CURRENT_TIMESTAMP
);
~~~

The second table logs sets of rows before and after UPDATEs. Once the triggers in later sections are created, the same UPDATE can write to both log tables. We will always state clearly which table is being queried.

### 3.4. Practicing Inside a Transaction

An UPDATE/DELETE statement can modify real data. For the PostgreSQL exercises, test safely:

~~~sql
BEGIN;

-- Example INSERT, UPDATE, or DELETE here.

SELECT *
FROM demo_orders
ORDER BY order_id;

ROLLBACK;
~~~

If a trigger raises an exception, the PostgreSQL transaction enters an aborted state; execute `ROLLBACK` or roll back to an appropriate savepoint before running another example.

**Expected outputs below assume each example starts from the initial sample dataset**, unless stated otherwise. Never run these commands arbitrarily in production.

## 4. PostgreSQL: OLD and NEW in FOR EACH ROW Triggers

### 4.1. Creating the Trigger Function

In PostgreSQL, a function used by a trigger declares `RETURNS trigger` and is then registered via `CREATE TRIGGER`.

~~~sql
CREATE OR REPLACE FUNCTION demo_log_order_row()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'INSERT' THEN
        INSERT INTO demo_order_row_audit (
            operation, order_id,
            old_amount, new_amount,
            old_status, new_status
        )
        VALUES (
            'INSERT', NEW.order_id,
            NULL, NEW.amount,
            NULL, NEW.order_status
        );

    ELSIF TG_OP = 'UPDATE' THEN
        IF OLD.amount IS DISTINCT FROM NEW.amount
           OR OLD.order_status IS DISTINCT FROM NEW.order_status
        THEN
            INSERT INTO demo_order_row_audit (
                operation, order_id,
                old_amount, new_amount,
                old_status, new_status
            )
            VALUES (
                'UPDATE', NEW.order_id,
                OLD.amount, NEW.amount,
                OLD.order_status, NEW.order_status
            );
        END IF;

    ELSIF TG_OP = 'DELETE' THEN
        INSERT INTO demo_order_row_audit (
            operation, order_id,
            old_amount, new_amount,
            old_status, new_status
        )
        VALUES (
            'DELETE', OLD.order_id,
            OLD.amount, NULL,
            OLD.order_status, NULL
        );
    END IF;

    -- For AFTER triggers, the return value is ignored.
    RETURN NULL;
END;
$$;
~~~

Points to note:

- `TG_OP` is a special variable indicating the firing event, typically `'INSERT'`, `'UPDATE'`, or `'DELETE'`.
- `NEW` holds the new/proposed row data on INSERT or UPDATE.
- `OLD` holds the old row data on UPDATE or DELETE.
- The function checks `TG_OP` before accessing the corresponding record variables.
- `IS DISTINCT FROM` compares safely even when `NULL` is present.
- The UPDATE branch only logs when a **value actually differs** in one of the two tracked columns.
- `RETURN NULL` is valid in an `AFTER` trigger because the return value is not used to alter or skip the row. In a **BEFORE row trigger**, `RETURN NULL` has a special effect; see Section 7.

### 4.2. Attaching the Function to the Table

~~~sql
CREATE TRIGGER trg_demo_order_row_audit
AFTER INSERT OR UPDATE OR DELETE
ON demo_orders
FOR EACH ROW
EXECUTE FUNCTION demo_log_order_row();
~~~

Because it is `FOR EACH ROW`:

- INSERT 1 row → function runs 1 time.
- UPDATE 2 rows → function runs 2 times.
- DELETE 3 rows → function runs 3 times.
- UPDATE 0 rows → function has zero row-level invocations.

Trigger **invocation** and **writing a log** are two separate concepts: if an UPDATE reassigns the exact same values, the function still runs, but the `IS DISTINCT FROM` condition skips writing an UPDATE log entry.

### 4.3. INSERT Example: Only NEW Is Available

~~~sql
BEGIN;

INSERT INTO demo_orders (
    order_id, customer_id, amount, order_status
)
VALUES (105, 4, 90.00, 'NEW');

SELECT operation, order_id,
       old_amount, new_amount, old_status, new_status
FROM demo_order_row_audit
WHERE order_id = 105
ORDER BY audit_id;

ROLLBACK;
~~~

Log table inside the transaction:

| operation | order_id | old_amount | new_amount | old_status | new_status |
| --- | ---: | --- | ---: | --- | --- |
| INSERT | 105 | NULL | 90.00 | NULL | NEW |

`OLD` carries no prior row. We explicitly insert `NULL` into the old log columns.

### 4.4. UPDATE Example: OLD and NEW for the Same Row

~~~sql
BEGIN;

UPDATE demo_orders
SET
    amount = 120.00,
    order_status = 'PAID'
WHERE order_id = 101;

SELECT
    operation, order_id,
    old_amount, new_amount,
    old_status, new_status
FROM demo_order_row_audit
WHERE order_id = 101
ORDER BY audit_id;

ROLLBACK;
~~~

One new UPDATE log row appears:

| order_id | old_amount | new_amount | old_status | new_status |
| ---: | ---: | ---: | --- | --- |
| 101 | 100.00 | 120.00 | NEW | PAID |

Note that `OLD.amount` is the amount **before updating the row**, whereas `NEW.amount` is the amount **after updating / being processed** in the AFTER trigger context.

### 4.5. DELETE Example: Only OLD Is Available

~~~sql
BEGIN;

DELETE FROM demo_orders
WHERE order_id = 104;

SELECT operation, order_id,
       old_amount, new_amount, old_status, new_status
FROM demo_order_row_audit
WHERE order_id = 104
ORDER BY audit_id;

ROLLBACK;
~~~

One new audit row appears:

| operation | order_id | old_amount | new_amount | old_status | new_status |
| --- | ---: | ---: | --- | --- | --- |
| DELETE | 104 | 50.00 | NULL | CANCELLED | NULL |

You cannot read `NEW.amount` of a deleted row as an "after-deletion" value. After DELETE, the row no longer exists in the target table.

## 5. Multi-Row UPDATE and Row Triggers

### 5.1. One Statement, Multiple Row-Trigger Invocations

~~~sql
BEGIN;

UPDATE demo_orders
SET
    amount = amount + 20,
    order_status = 'PAID'
WHERE order_id IN (101, 102)
RETURNING order_id, amount, order_status;

SELECT operation, order_id,
       old_amount, new_amount,
       old_status, new_status
FROM demo_order_row_audit
WHERE operation = 'UPDATE'
ORDER BY audit_id;

ROLLBACK;
~~~

Two rows are updated:

| order_id | amount before | amount after | status before | status after |
| ---: | ---: | ---: | --- | --- |
| 101 | 100.00 | 120.00 | NEW | PAID |
| 102 | 250.00 | 270.00 | NEW | PAID |

The row-level audit function is invoked **twice**. It does not have an `OLD` variable "containing an array of two rows"; on each call, `OLD` and `NEW` correspond to **one specific row**.

### 5.2. Do Not Infer Processing Order from Output Order

With:

~~~sql
UPDATE demo_orders
SET amount = amount + 20
WHERE order_id IN (101, 102);
~~~

there is no guarantee that the row trigger for 101 always executes before the row trigger for 102. The DBMS may choose a different access plan. The `audit_id` sequence reflects log creation order in one execution, not a guaranteed business rule for row order across all runs.

If you want ordered reports, put `ORDER BY` in the **SELECT query reading the logs**. Never treat trigger firing order as a guaranteed "ID processing order."

### 5.3. An UPDATE Reassigning the Same Value Is Still an UPDATE

~~~sql
BEGIN;

UPDATE demo_orders
SET amount = amount
WHERE order_id = 101;

SELECT COUNT(*)
FROM demo_order_row_audit
WHERE operation = 'UPDATE'
  AND order_id = 101;

ROLLBACK;
~~~

The UPDATE statement **matches one row** and the row-level UPDATE trigger fires. However, our function only inserts a log when `OLD.amount IS DISTINCT FROM NEW.amount` or status differs; since neither changed, **no new UPDATE log row** is written by this statement.

Therefore, distinguish between:

- Rows **targeted by the UPDATE statement**;
- Trigger **invocations**;
- Data values **actually changed**;
- Whether the audit **writes a new record** per its own condition.

### 5.4. Zero-Row UPDATE

~~~sql
BEGIN;

UPDATE demo_orders
SET amount = amount + 20
WHERE order_id = 999;

ROLLBACK;
~~~

There is no row 999, so **the row trigger runs zero times**. However, statement triggers can still fire; the next section demonstrates this.

## 6. PostgreSQL: Transition Tables OLD TABLE and NEW TABLE

### 6.1. Why Do Transition Tables Exist?

In a row-level trigger, the database invokes logic separately per row. When performing batch auditing, however, we may want **a single `INSERT ... SELECT` statement** over the entire set of updated rows.

PostgreSQL provides **transition relations**, commonly called **transition tables**, via the syntax:

~~~sql
REFERENCING OLD TABLE AS old_rows
            NEW TABLE AS new_rows
~~~

With `AFTER UPDATE`, `old_rows` holds the **set of rows before the UPDATE**, and `new_rows` holds the **set of rows after the UPDATE** for the statement in supported cases.

Diagram:

~~~text
UPDATE demo_orders
SET amount = amount + 20
WHERE order_id IN (101, 102)
            |
            v
OLD TABLE                 NEW TABLE
+----------+--------+     +----------+--------+
| order_id | amount |     | order_id | amount |
+----------+--------+     +----------+--------+
| 101      | 100    |     | 101      | 120    |
| 102      | 250    |     | 102      | 270    |
+----------+--------+     +----------+--------+
            \              /
             \  JOIN by   /
              \ stable ID/
                |
                v
       One INSERT ... SELECT
         into audit table
~~~

These are **relational sets**, not two arrays indexed in parallel. Never pair the first old row with the first new row by position; you must have a **correlation key**.

### 6.2. Creating the Set-Based Audit Function

~~~sql
CREATE OR REPLACE FUNCTION demo_log_order_set()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO demo_order_set_audit (
        order_id,
        old_amount, new_amount,
        old_status, new_status
    )
    SELECT
        n.order_id,
        o.amount, n.amount,
        o.order_status, n.order_status
    FROM old_rows AS o
    JOIN new_rows AS n
      ON n.order_id = o.order_id
    WHERE o.amount IS DISTINCT FROM n.amount
       OR o.order_status IS DISTINCT FROM n.order_status;

    RETURN NULL;
END;
$$;
~~~

Inside the trigger function, `old_rows` and `new_rows` are bound to the transition relations by the `CREATE TRIGGER` statement below. They are not pre-existing permanent tables in the schema.

### 6.3. Creating the Statement-Level AFTER UPDATE Trigger

~~~sql
CREATE TRIGGER trg_demo_order_set_audit
AFTER UPDATE ON demo_orders
REFERENCING
    OLD TABLE AS old_rows
    NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION demo_log_order_set();
~~~

Here:

- `AFTER UPDATE`: the trigger runs after the UPDATE step per PostgreSQL rules.
- `REFERENCING OLD TABLE ... NEW TABLE ...`: exposes both transition row sets.
- `FOR EACH STATEMENT`: the function is called **once per statement**, not once per row.
- The function uses **a single `INSERT ... SELECT`** to log all rows whose values changed.

PostgreSQL only supports transition tables on eligible trigger types and contexts—specifically **AFTER triggers** on regular tables with certain restrictions. They are **not** automatically available on `BEFORE` triggers, constraint triggers, foreign tables, or TRUNCATE triggers. When using transition tables with `UPDATE`, do not include a column list like `AFTER UPDATE OF amount` on the same trigger, as PostgreSQL restricts that combination.

### 6.4. Testing a Two-Row UPDATE

~~~sql
BEGIN;

UPDATE demo_orders
SET
    amount = amount + 20,
    order_status = 'PAID'
WHERE order_id IN (101, 102);

SELECT
    order_id, old_amount, new_amount,
    old_status, new_status
FROM demo_order_set_audit
ORDER BY order_id;

ROLLBACK;
~~~

Two rows appear in the set-level log:

| order_id | old_amount | new_amount | old_status | new_status |
| ---: | ---: | ---: | --- | --- |
| 101 | 100.00 | 120.00 | NEW | PAID |
| 102 | 250.00 | 270.00 | NEW | PAID |

The function `demo_log_order_set` executes only once for the UPDATE statement, while the `INSERT ... SELECT` inside inserts **two log rows**.

Now both the row trigger (Section 4) and the statement trigger (Section 6) are attached to `demo_orders`. Because we used **two separate log tables**, we can observe both approaches. In a real system, having both write the same events to one audit stream risks **duplicate logs**; choose one model or clearly partition responsibilities.

### 6.5. Statement Triggers Still Run When an UPDATE Affects 0 Rows

~~~sql
BEGIN;

UPDATE demo_orders
SET amount = amount + 10
WHERE order_id = 999;

SELECT COUNT(*) AS set_audit_rows
FROM demo_order_set_audit;

ROLLBACK;
~~~

If `demo_order_set_audit` was initially empty, the row count remains **0**. Do not conclude from this that the function wasn't called:

- The `UPDATE` statement occurred and `AFTER ... FOR EACH STATEMENT` still executed.
- `old_rows` and `new_rows` are **two empty sets**.
- `INSERT ... SELECT ... JOIN ...` over two empty sets inserts **0 rows**.

To observe statement-trigger invocations, you can maintain a summary table that writes **one row per statement**, even when the affected count is 0.

### 6.6. Logging Affected Row Counts, Including 0 Rows

Create an independent summary table:

~~~sql
CREATE TABLE demo_order_stmt_summary (
    summary_id     BIGINT GENERATED ALWAYS AS IDENTITY
                   PRIMARY KEY,
    operation      TEXT NOT NULL,
    affected_rows  BIGINT NOT NULL,
    logged_at      TIMESTAMPTZ NOT NULL
                   DEFAULT CURRENT_TIMESTAMP
);
~~~

Summary function:

~~~sql
CREATE OR REPLACE FUNCTION demo_count_updated_orders()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_count BIGINT;
BEGIN
    SELECT COUNT(*)
    INTO v_count
    FROM new_rows;

    INSERT INTO demo_order_stmt_summary (
        operation, affected_rows
    )
    VALUES ('UPDATE', v_count);

    RETURN NULL;
END;
$$;
~~~

Attach the trigger:

~~~sql
CREATE TRIGGER trg_demo_count_updated_orders
AFTER UPDATE ON demo_orders
REFERENCING NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION demo_count_updated_orders();
~~~

Example:

~~~sql
BEGIN;

UPDATE demo_orders
SET amount = amount
WHERE order_id = 999;

SELECT operation, affected_rows
FROM demo_order_stmt_summary
ORDER BY summary_id;

ROLLBACK;
~~~

The UPDATE matches zero rows, yet the statement-level summary trigger records:

| operation | affected_rows |
| --- | ---: |
| UPDATE | 0 |

If an UPDATE matches two rows, the summary shows `affected_rows=2`, even if columns were assigned their existing values. `COUNT(*)` over the transition table counts **rows processed by the UPDATE**, not the number of columns modified or rows filtered as "actually changed."

### 6.7. INSERT and DELETE Have Only One Side of the Transition Set

In PostgreSQL:

- `AFTER INSERT ... REFERENCING NEW TABLE AS inserted_rows`: accesses the set of inserted rows.
- `AFTER DELETE ... REFERENCING OLD TABLE AS deleted_rows`: accesses the set of deleted rows.
- `AFTER UPDATE ... REFERENCING OLD TABLE ... NEW TABLE ...`: exposes both before and after sets.

Example summary trigger for INSERT:

~~~sql
CREATE OR REPLACE FUNCTION demo_count_inserted_orders()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_count BIGINT;
BEGIN
    SELECT COUNT(*) INTO v_count
    FROM inserted_rows;

    INSERT INTO demo_order_stmt_summary (
        operation, affected_rows
    )
    VALUES ('INSERT', v_count);

    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_demo_count_inserted_orders
AFTER INSERT ON demo_orders
REFERENCING NEW TABLE AS inserted_rows
FOR EACH STATEMENT
EXECUTE FUNCTION demo_count_inserted_orders();
~~~

Test it:

~~~sql
BEGIN;

INSERT INTO demo_orders (
    order_id, customer_id, amount, order_status
)
VALUES
    (105, 4, 90.00, 'NEW'),
    (106, 4, 20.00, 'NEW');

SELECT operation, affected_rows
FROM demo_order_stmt_summary
WHERE operation = 'INSERT'
ORDER BY summary_id;

ROLLBACK;
~~~

One INSERT statement adding two rows writes summary `INSERT, 2`.

Similarly, a DELETE function can run `SELECT COUNT(*) FROM deleted_rows` with `REFERENCING OLD TABLE AS deleted_rows`; there is no `NEW TABLE` for DELETE.

### 6.8. Transition Tables Are Scoped per Statement, Not per Transaction

A transaction with two UPDATE statements:

~~~sql
BEGIN;

UPDATE demo_orders
SET amount = amount + 10
WHERE order_id = 101;

UPDATE demo_orders
SET amount = amount + 20
WHERE order_id = 102;

ROLLBACK;
~~~

There are **two UPDATE statements**, so statement-level UPDATE triggers execute **twice**, each with its own transition set for the corresponding statement.

Transition relations **do not automatically accumulate all changes from the start to the end of a transaction**. If auditing per transaction or request ID is required, design a dedicated correlation key/transaction metadata and log at the proper scope instead of equating one trigger call with one transaction.

## 7. BEFORE vs. AFTER: When Can NEW Be Modified?

### 7.1. BEFORE ROW Trigger: Validating or Editing NEW

PostgreSQL allows `BEFORE INSERT` or `BEFORE UPDATE` row triggers to modify fields of `NEW` before the row is written.

Example automatically setting a timestamp when business data actually changes:

~~~sql
CREATE OR REPLACE FUNCTION demo_stamp_order_update()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.amount IS DISTINCT FROM NEW.amount
       OR OLD.order_status IS DISTINCT FROM NEW.order_status
    THEN
        NEW.updated_at := statement_timestamp();
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_demo_stamp_order_update
BEFORE UPDATE ON demo_orders
FOR EACH ROW
EXECUTE FUNCTION demo_stamp_order_update();
~~~

`NEW.updated_at := statement_timestamp()` modifies the record **about to be written**. `RETURN NEW` tells PostgreSQL to continue processing the row with that data.

If a subsequent `AFTER UPDATE` trigger logs the row, its `NEW` reflects the state after eligible `BEFORE` triggers have modified the row per engine rules. Do not infer from this example that every DBMS allows assigning directly to `NEW` inside AFTER triggers.

### 7.2. BEFORE UPDATE: OLD Is Readable, Not a Target for Editing

In PostgreSQL, on UPDATE:

- `OLD` represents the pre-update row, used for inspection and comparison.
- `NEW` is the proposed row and can be modified by a `BEFORE ROW` trigger.
- Only the returned `RETURN NEW` determines what gets written.
- Modifying fields on `OLD` does not update the target row.

MySQL and Oracle also have their own rules treating old values as read-only and allowing modifications to new values in BEFORE row triggers; never copy PostgreSQL's `NEW.field := ...` assignment syntax directly into MySQL, which uses `SET NEW.field = ...`.

### 7.3. RETURN NULL in BEFORE ROW Can Skip the Row

Illustrative example—**do not use to silently discard important transactions**:

~~~sql
CREATE OR REPLACE FUNCTION demo_skip_zero_insert()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.amount = 0 THEN
        RETURN NULL;
    END IF;

    RETURN NEW;
END;
$$;
~~~

If attached as `BEFORE INSERT ... FOR EACH ROW`, `RETURN NULL` makes PostgreSQL **skip the INSERT operation for the current row**. Other rows in the same statement may still be processed per SQL/trigger rules.

This differs completely from `RETURN NULL` in an `AFTER ROW` trigger, where the return value is **ignored**. To reject invalid inputs, prefer `NOT NULL`, `CHECK`, or `RAISE EXCEPTION` with a clear reason instead of silently dropping rows.

### 7.4. BEFORE DELETE: Return OLD to Permit Deletion

A PostgreSQL `BEFORE DELETE FOR EACH ROW` function normally needs `RETURN OLD;` to proceed with deleting the row. `RETURN NULL;` in a BEFORE row trigger suppresses the operation on that row.

Skeleton example:

~~~sql
CREATE OR REPLACE FUNCTION demo_before_delete_guard()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.order_status = 'PAID' THEN
        RAISE EXCEPTION
            'Cannot delete PAID order: %', OLD.order_id;
    END IF;

    RETURN OLD;
END;
$$;
~~~

This function is not attached to the sample table; if attached as BEFORE DELETE, deleting a PAID order raises an exception per the illustrated policy. Never write `RETURN NEW` for DELETE when there is no NEW record.

### 7.5. AFTER Suits Auditing Changes That Passed BEFORE Steps

An `AFTER` trigger is well suited for DML logging in the same transaction because it executes after the corresponding write step per engine mechanics and observes `NEW` values finalized by BEFORE triggers.

However, **"AFTER" does not mean "after COMMIT"**:

- If the transaction later executes `ROLLBACK`, audit records written via standard SQL in the same transaction roll back too.
- Using an AFTER trigger does not mean you can send an email/webhook externally and be sure the transaction will commit.
- Trigger-written audit rows and the main transaction still share the same transaction; for external side effects, use the **transactional outbox** pattern or a worker dispatching events after data has committed.

### 7.6. Be Careful When Updating the Same Table Inside a Trigger

An anti-pattern:

~~~sql
-- Inside an AFTER UPDATE trigger, issuing another UPDATE on demo_orders:
UPDATE demo_orders
SET updated_at = CURRENT_TIMESTAMP
WHERE order_id = NEW.order_id;
~~~

The inner UPDATE can fire the table's UPDATE trigger again, causing **trigger recursion**, loops, contention, and redundant audit entries.

In PostgreSQL, to update a column on the current row being updated, use `BEFORE UPDATE FOR EACH ROW` to assign `NEW.updated_at` and `RETURN NEW`. If you genuinely must update other rows, design clear recursion guards and transaction logic.

## 8. Comparing OLD and NEW Properly, Including NULL

### 8.1. Do Not Blindly Use <> with Nullable Columns

Suppose a nullable column has:

~~~text
OLD.note = NULL
NEW.note = 'Delivered'
~~~

The expression:

~~~sql
OLD.note <> NEW.note
~~~

evaluates to **NULL/UNKNOWN**, not TRUE. Inside an `IF`, execution will not enter the branch as expected.

PostgreSQL supports:

~~~sql
OLD.note IS DISTINCT FROM NEW.note
~~~

which evaluates to TRUE when one side is NULL and the other is non-NULL.

### 8.2. Four Comparison Cases

| OLD.x | NEW.x | `OLD.x <> NEW.x` | `OLD.x IS DISTINCT FROM NEW.x` |
| --- | --- | --- | --- |
| 10 | 10 | FALSE | FALSE |
| 10 | 20 | TRUE | TRUE |
| NULL | 10 | NULL | TRUE |
| NULL | NULL | NULL | FALSE |

In SQL Server, modern versions support null-safe `IS DISTINCT FROM`, while for compatibility with older versions you can use an `EXCEPT` pattern or explicit NULL expressions. MySQL has the null-safe equality operator `<=>`; SQLite uses `IS`/`IS NOT` per engine syntax and rules.

### 8.3. Do Not Confuse "Column Listed in UPDATE" with "Column Actually Changed"

PostgreSQL allows column-targeted triggers, for example:

~~~sql
CREATE TRIGGER trg_demo_amount_update
AFTER UPDATE OF amount
ON demo_orders
FOR EACH ROW
EXECUTE FUNCTION demo_log_order_row();
~~~

This is an **illustrative standalone trigger**; do not add it on top of an already-audited table. `UPDATE OF amount` fires whenever `amount` is listed as a target in the `SET` clause—**it does not prove the value actually changed**.

Example:

~~~sql
UPDATE demo_orders
SET amount = amount
WHERE order_id = 101;
~~~

`amount` still appears in the `SET` list. To run logic only when the amount truly changed, compare `OLD.amount` and `NEW.amount` in a null-safe manner.

### 8.4. PostgreSQL WHEN Filtering Row-Trigger Invocations

You can tell an `AFTER UPDATE ROW` trigger to invoke its function only when tracked values change:

~~~sql
CREATE TRIGGER trg_demo_amount_changed
AFTER UPDATE ON demo_orders
FOR EACH ROW
WHEN (OLD.amount IS DISTINCT FROM NEW.amount)
EXECUTE FUNCTION demo_log_order_row();
~~~

This snippet is an **illustrative example of `WHEN`**; do not install it alongside the other audit triggers or it will produce duplicate logs. In PostgreSQL, `WHEN` on a row-level trigger can reference `OLD`/`NEW` for applicable events. On a statement-level trigger using transition tables with `FOR EACH STATEMENT`, do not reference `OLD.amount` as if OLD were a single row.

### 8.5. Multi-Column Comparison Expressions

You can write:

~~~sql
IF OLD.amount IS DISTINCT FROM NEW.amount
   OR OLD.order_status IS DISTINCT FROM NEW.order_status
THEN
    -- Write one audit record for this row.
END IF;
~~~

If the business also tracks `updated_at`, decide whether a timestamp automatically altered by a trigger should count as a change worth logging. Including too many technical columns in the check can cause business no-op UPDATEs to generate excess logs.

## 9. Joining OLD TABLE with NEW TABLE Using a Stable Key

### 9.1. Why Does Joining on order_id Work in the Example?

In the example:

~~~sql
FROM old_rows AS o
JOIN new_rows AS n
  ON n.order_id = o.order_id
~~~

we assumed `order_id` **does not change during the UPDATE**. Because it is the primary key and isn't edited, there is exactly one before/after pair per updated order.

However, a `PRIMARY KEY` does not automatically forbid an UPDATE from changing the key value. If the system allows updating `order_id` from 101 to 201:

~~~text
OLD TABLE: order_id = 101
NEW TABLE: order_id = 201
~~~

those two rows **cannot join on `old.order_id = new.order_id`**. The set-based audit will miss the pair if it relies on an INNER JOIN like that.

### 9.2. When Keys Can Change

You need an **immutable identifier** to correlate OLD and NEW pairs, such as a surrogate key column that is never updated:

~~~text
internal_row_id = 7829  (immutable)
business_code   = BK-001 → BK-202
~~~

Joining on `internal_row_id` preserves accurate correlation. If all candidate keys are mutable, the two OLD/NEW sets **do not provide automatic positional pairing**. You may need a row-level trigger, a different identifier design, or a DBMS-specific mechanism.

### 9.3. Never Use ROW_NUMBER to Pair Two Sets

Dangerous pattern:

~~~text
OLD row #1 ↔ NEW row #1
OLD row #2 ↔ NEW row #2
~~~

There is no guarantee that both transition tables store rows in the same physical order. Adding `ROW_NUMBER() OVER (ORDER BY amount)` independently to OLD and NEW also fails if `amount` changed and reordered the rows.

**A stable correlation key is required**, never an inferred sort order.

### 9.4. Affected Rows and Changed Columns Are Two Distinct Metrics

An UPDATE:

~~~sql
UPDATE demo_orders
SET amount = amount,
    order_status = order_status
WHERE order_id IN (101, 102);
~~~

produces transition tables with **two rows**, even though their values didn't change. Metrics:

- `COUNT(*) FROM new_rows` = 2 (rows processed by the UPDATE statement as a set);
- Rows matching `IS DISTINCT FROM` on the two columns = 0;
- Columns named in SET = 2.

Do not lump these three numbers together under a vague "actual changes" label.

## 10. SQL Server: inserted and deleted Are Always Row Sets

### 10.1. A Different Model from PostgreSQL

In **SQL Server DML triggers**, two logical tables are exposed:

- `inserted` contains **newly inserted** rows or **post-UPDATE** values.
- `deleted` contains **deleted** rows or **pre-UPDATE** values.

They are **row sets** even when an UPDATE touches only a single row. SQL Server has no `FOR EACH ROW` trigger equivalent to PostgreSQL/MySQL.

| SQL Server DML | `inserted` | `deleted` |
| --- | --- | --- |
| INSERT | New rows | Empty |
| UPDATE | Rows after update | Rows before update |
| DELETE | Empty | Rows before deletion |

Never write:

~~~sql
-- Unsafe if the statement affects multiple rows:
SELECT @order_id = order_id
FROM inserted;
~~~

assuming `@order_id` represents **every** inserted/updated row. When `inserted` holds multiple rows, scalar assignment retains only an arbitrary value with no useful business guarantee.

### 10.2. Set-Based Audit Example in SQL Server

Assume tables `dbo.demo_orders` and `dbo.demo_order_audit` exist with matching columns. T-SQL:

~~~sql
-- SQL Server: run in a database with the corresponding schema.
CREATE OR ALTER TRIGGER dbo.trg_demo_order_audit
ON dbo.demo_orders
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.demo_order_audit (
        order_id,
        old_amount, new_amount,
        old_status, new_status
    )
    SELECT
        i.order_id,
        d.amount, i.amount,
        d.order_status, i.order_status
    FROM inserted AS i
    INNER JOIN deleted AS d
      ON d.order_id = i.order_id
    WHERE
        i.amount <> d.amount
        OR i.order_status <> d.order_status;
END;
GO
~~~

This example assumes `amount` and `order_status` are `NOT NULL` as in the sample table; for nullable columns, use **NULL-safe** comparisons. `GO` is a batch separator in SQL Server tools like SSMS/sqlcmd, not a SQL statement sent verbatim by all drivers.

Crucially, `INSERT ... SELECT` processes **the entire `inserted` and `deleted` sets**, so no rows are dropped whether the UPDATE edits 2, 200, or 2,000 rows.

### 10.3. NULL-Safe Change Detection in T-SQL

A technique compatible with SQL Server versions lacking `IS DISTINCT FROM` is using `EXCEPT` to compare row tuples. SQL Server's `EXCEPT` treats two NULL values as equivalent for set operations:

~~~sql
-- Used in the WHERE clause of a JOIN between inserted/deleted.
WHERE EXISTS (
    SELECT
        i.amount,
        i.order_status
    EXCEPT
    SELECT
        d.amount,
        d.order_status
)
~~~

If both tuples match, `EXCEPT` returns empty. If they differ—including NULL on one side—it returns a row. When comparing multiple columns, data types on both sides must be compatible per SQL Server rules.

On versions supporting `IS DISTINCT FROM`, you can use it directly per column.

### 10.4. INSERT/DELETE in SQL Server

For an AFTER INSERT trigger:

~~~sql
CREATE OR ALTER TRIGGER dbo.trg_demo_order_inserted
ON dbo.demo_orders
AFTER INSERT
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.demo_insert_audit (
        order_id, amount
    )
    SELECT order_id, amount
    FROM inserted;
END;
GO
~~~

`dbo.demo_insert_audit` is a hypothetical table you would create to run this example.

Similarly, a DELETE trigger reads `deleted`:

~~~sql
CREATE OR ALTER TRIGGER dbo.trg_demo_order_deleted
ON dbo.demo_orders
AFTER DELETE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.demo_delete_audit (
        order_id, old_amount
    )
    SELECT order_id, amount
    FROM deleted;
END;
GO
~~~

These two audit tables are hypothetical examples illustrating the data source. Never expect `inserted` to contain deleted rows or `deleted` to contain inserted rows.

### 10.5. SQL Server Triggers Can Run When 0 Rows Are Affected

A SQL Server trigger attached to a DML statement can fire even when the statement affects **0 rows**. In that case, `inserted`/`deleted` are empty for the relevant operation.

You can check:

~~~sql
IF NOT EXISTS (SELECT 1 FROM inserted)
   AND NOT EXISTS (SELECT 1 FROM deleted)
BEGIN
    RETURN;
END;
~~~

inside eligible triggers to skip unnecessary work when both sets are empty. However, never check "`inserted` is empty" alone to conclude no DELETE occurred: on DELETE, `deleted` holds the rows.

### 10.6. UPDATE(column) and COLUMNS_UPDATED Do Not Mean Values Changed

In SQL Server:

~~~sql
IF UPDATE(amount)
BEGIN
    -- The amount column appeared as a target of the operation.
END;
~~~

`UPDATE(amount)` does not compare `deleted.amount` against `inserted.amount`. It can evaluate to TRUE when the column appears in SET even if the final value did not change.

`COLUMNS_UPDATED()` is a bitmask of columns targeted by DML and likewise does not replace comparing old and new values. If audits should only record actual value changes, compare `inserted`/`deleted` with appropriate operators.

### 10.7. SQL Server OUTPUT Differs from inserted/deleted in Triggers

T-SQL also has the DML `OUTPUT` clause:

~~~sql
UPDATE dbo.demo_orders
SET amount = amount + 20
OUTPUT
    DELETED.order_id,
    DELETED.amount AS old_amount,
    INSERTED.amount AS new_amount
WHERE order_id IN (101, 102);
~~~

`OUTPUT` on an UPDATE directly returns old/new row details. The names `DELETED`/`INSERTED` in `OUTPUT` share the same row-image concept, but **the context differs**: one is a DML result-returning clause, while the other refers to the two logical tables read inside a trigger.

There are restrictions around triggers and `OUTPUT INTO` depending on schema and version; do not treat this as PostgreSQL syntax.

## 11. MySQL: Row-Level Triggers Only with OLD and NEW

### 11.1. MySQL Has No PostgreSQL-Style Statement Triggers

MySQL supports `BEFORE`/`AFTER` triggers on `INSERT`/`UPDATE`/`DELETE` with `FOR EACH ROW`. When an UPDATE edits 100 rows, the trigger executes 100 times—**there are no statement-level `OLD TABLE`/`NEW TABLE` transition tables equivalent to PostgreSQL**.

References:

- INSERT: `NEW.column`.
- UPDATE: `OLD.column` and `NEW.column`.
- DELETE: `OLD.column`.

### 11.2. BEFORE UPDATE Can Modify NEW in MySQL

MySQL syntax example, assuming a corresponding `demo_orders` table exists:

~~~sql
DELIMITER //

CREATE TRIGGER trg_demo_orders_stamp
BEFORE UPDATE ON demo_orders
FOR EACH ROW
BEGIN
    IF NOT (OLD.amount <=> NEW.amount)
       OR NOT (OLD.order_status <=> NEW.order_status)
    THEN
        SET NEW.updated_at = CURRENT_TIMESTAMP;
    END IF;
END//

DELIMITER ;
~~~

`<=>` is MySQL's **NULL-safe equality** operator. `NOT (OLD.amount <=> NEW.amount)` means the two values differ, even when one side is NULL.

In MySQL:

- `OLD.column` is the old value and is read-only.
- `NEW.column` in a BEFORE trigger can be assigned per supported rules.
- Never assign `NEW.column` inside an AFTER trigger as done in BEFORE.
- `DELIMITER` is a command used by certain SQL clients to change the statement delimiter, not universal server-side SQL syntax.

### 11.3. Per-Row AFTER UPDATE Audit

~~~sql
DELIMITER //

CREATE TRIGGER trg_demo_orders_audit
AFTER UPDATE ON demo_orders
FOR EACH ROW
BEGIN
    IF NOT (OLD.amount <=> NEW.amount)
       OR NOT (OLD.order_status <=> NEW.order_status)
    THEN
        INSERT INTO demo_order_row_audit (
            operation, order_id,
            old_amount, new_amount,
            old_status, new_status
        )
        VALUES (
            'UPDATE', NEW.order_id,
            OLD.amount, NEW.amount,
            OLD.order_status, NEW.order_status
        );
    END IF;
END//

DELIMITER ;
~~~

This is **MySQL syntax**; the audit/identity schema must be adapted for MySQL (for example, PostgreSQL's identity syntax cannot be copied verbatim).

If DML modifies multiple rows, the trigger body processes each OLD/NEW pair separately. To aggregate across an entire statement, use another design (such as set-based processing in the application or staging tables) rather than assuming a multi-row `inserted` variable exists.

### 11.4. Conditions and Transactions Still Matter

With InnoDB, changes performed by triggers within the same transaction roll back along with the DML. Do not assume the same holds across non-transactional storage engines or external side effects. An audit-writing trigger does not emit a "committed" event before the transaction commits.

If a trigger must reject data, MySQL supports `SIGNAL SQLSTATE` in appropriate contexts:

~~~sql
SIGNAL SQLSTATE '45000'
SET MESSAGE_TEXT = 'Invalid value';
~~~

This raises an error rather than silently skipping rows.

## 12. SQLite: OLD and NEW in Row Triggers

### 12.1. SQLite Uses Row-Level Triggers

SQLite supports `BEFORE`, `AFTER`, and `INSTEAD OF` triggers by object/event type, referencing row data via `OLD.column` and `NEW.column` where applicable. SQLite **does not have statement-level triggers** equivalent to PostgreSQL's `FOR EACH STATEMENT` with transition tables.

SQLite AFTER UPDATE example for the `amount` column:

~~~sql
CREATE TRIGGER trg_demo_order_amount_audit
AFTER UPDATE OF amount ON demo_orders
FOR EACH ROW
WHEN OLD.amount IS NOT NEW.amount
BEGIN
    INSERT INTO demo_order_row_audit (
        operation, order_id,
        old_amount, new_amount,
        old_status, new_status
    )
    VALUES (
        'UPDATE', NEW.order_id,
        OLD.amount, NEW.amount,
        OLD.order_status, NEW.order_status
    );
END;
~~~

This snippet assumes the corresponding audit table exists in SQLite. `IS NOT` distinguishes differing values under SQLite's NULL-aware semantics. Never use PostgreSQL's `OLD TABLE` or `REFERENCING ... TABLE` syntax in SQLite.

### 12.2. Do Not Assign NEW in SQLite Using PostgreSQL Syntax

Never copy:

~~~sql
NEW.updated_at := CURRENT_TIMESTAMP;
~~~

into a SQLite trigger expecting it to modify the new row. SQLite has no direct `NEW` assignment like PL/pgSQL's `:=` or MySQL's `SET NEW.col = ...`.

If timestamps must auto-update, consider defaults, application logic, or a SQLite-compatible trigger/UPDATE pattern designed against recursion. Review `recursive_triggers`, row-change scope, and side effects before choosing.

### 12.3. WHEN Filters Trigger Firing

SQLite allows a `WHEN` clause in trigger definitions to conditionally execute the body, such as logging only when the amount changed. However, that **does not turn SQLite triggers into statement-level triggers** or alter transaction guarantees.

## 13. Oracle PL/SQL: :OLD and :NEW in Row Triggers

### 13.1. Oracle Syntax with Colons

Oracle row-level triggers use `:OLD` and `:NEW`:

~~~sql
-- Oracle PL/SQL, assumes demo_orders exists.
CREATE OR REPLACE TRIGGER trg_demo_orders_check
BEFORE UPDATE OF amount
ON demo_orders
FOR EACH ROW
BEGIN
    IF :NEW.amount IS NULL OR :NEW.amount < 0 THEN
        RAISE_APPLICATION_ERROR(
            -20001,
            'Amount must be non-negative and not NULL'
        );
    END IF;
END;
/
~~~

`/` executes the PL/SQL block in certain clients and is not standard SQL sent verbatim by all drivers.

Key points to remember:

- `:OLD.amount`: value before UPDATE.
- `:NEW.amount`: proposed value after UPDATE in a row trigger.
- In a BEFORE row trigger, `:NEW` can be modified per Oracle rules.
- In an AFTER row trigger, `:NEW` cannot be modified.
- Statement-level triggers have no single-row `:OLD`/`:NEW` record.

### 13.2. REFERENCING OLD AS/NEW AS Is Not a Transition TABLE

Oracle lets you declare correlation names for row values:

~~~sql
-- Conceptual Oracle syntax:
REFERENCING OLD AS old_row NEW AS new_row
~~~

This aliases **row pseudorecords** in a row trigger; it is **not equivalent** to PostgreSQL's `REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows`.

Colons inside the PL/SQL body bind correlation values. Never attempt to use Oracle `REFERENCING OLD AS ...` to read a statement-wide row set.

### 13.3. Compound Triggers When Coordinating Multiple Timings

Oracle supports **compound triggers** with sections such as:

- `BEFORE STATEMENT`;
- `BEFORE EACH ROW`;
- `AFTER EACH ROW`;
- `AFTER STATEMENT`.

A compound trigger can maintain statement-shared state to collect per-row details and then execute set-based logic in a later section, within Oracle's limits. This is a specialized technique, not SQL Server's built-in `inserted`/`deleted` tables.

Pay special attention to **mutating-table restrictions** when an Oracle row trigger reads or modifies the table currently being mutated. A well-designed compound trigger can resolve certain aggregation needs, though multi-row behavior, stable keys, and transactions still require careful handling.

## 14. BEFORE, AFTER, INSTEAD OF, and Execution Scope

### 14.1. BEFORE

Use when you need to:

- Validate incoming data;
- Normalize `NEW` values where supported by the engine;
- Reject invalid data;
- Avoid issuing another UPDATE on the same row in AFTER.

Remember: `OLD` is the pre-change image, and `NEW` is the **proposed** image; some DBMSs allow editing `NEW` in BEFORE row triggers, though not every trigger type permits it.

### 14.2. AFTER

Use when you need to:

- Write audits within the same transaction;
- Write internal/outbox events after DML;
- Count statement rows via transition relations;
- React after the row operation completes per engine semantics.

Do not treat AFTER as synonymous with **after COMMIT**.

### 14.3. INSTEAD OF

DBMSs like SQL Server, Oracle, and SQLite support `INSTEAD OF` triggers in suitable contexts, typically involving **views** or replacing default DML behavior.

For example, a multi-table join view that cannot be updated directly can use an INSTEAD OF trigger to specify how changes propagate to the underlying base tables.

Check the semantics of `OLD`/`NEW` or `inserted`/`deleted` in INSTEAD OF per DBMS, since the target operation **does not happen automatically like an AFTER trigger**. Never assume every INSTEAD OF trigger provides a "newly written row" in the base table by default.

### 14.4. Trigger Level and Timing Are Two Independent Axes

In PostgreSQL, we can visualize:

| Timing | FOR EACH ROW | FOR EACH STATEMENT |
| --- | --- | --- |
| BEFORE | Yes, with corresponding OLD/NEW | Yes, without per-row OLD/NEW pairs |
| AFTER | Yes, with corresponding OLD/NEW | Yes; transition tables in eligible contexts |
| INSTEAD OF | Supported on suitable object types, e.g., views | Not freely available on all objects |
| TRUNCATE | No row-level TRUNCATE triggers | Has BEFORE/AFTER TRUNCATE statement triggers |

Do not automatically assume MySQL or SQLite shares the same timing × level matrix as PostgreSQL or SQL Server.

## 15. Multi-Row DML, CTEs, UPSERT, and MERGE: What Gets Logged?

### 15.1. INSERT ... SELECT Can Insert Multiple Rows

~~~sql
INSERT INTO demo_orders (
    order_id, customer_id, amount, order_status
)
SELECT
    1000 + x,
    10,
    x * 10,
    'NEW'
FROM generate_series(1, 3) AS g(x);
~~~

This PostgreSQL statement inserts three rows if no keys/constraints are violated. Row INSERT triggers execute per row, while statement INSERT triggers with `NEW TABLE` see all three rows.

Never write triggers assuming `INSERT` adds only one row simply because the UI usually creates one order at a time.

### 15.2. UPDATE ... FROM Can Update Multiple Rows

~~~sql
UPDATE demo_orders AS o
SET amount = o.amount * 1.10
FROM (
    VALUES
        (101::BIGINT),
        (102::BIGINT)
) AS selected(order_id)
WHERE o.order_id = selected.order_id;
~~~

Row triggers run for each updated row. Statement transition tables contain the statement's before/after sets. If source `selected` has multiple rows matching the same target row, you must ensure source uniqueness and verify DBMS semantics; triggers do not fix a non-deterministic UPDATE JOIN.

### 15.3. UPSERT Can Trigger Multiple Event Types

PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` can take the INSERT branch for some rows and the UPDATE branch for conflicting rows; row-level and statement-level triggers follow specific rules by event type and timing.

Never look at a SQL statement **starting with INSERT** and assume all row audits must record `operation = 'INSERT'`. With `DO UPDATE`, conflicting rows undergo an **UPDATE** with respect to the relevant triggers. Statement-level trigger firing also has PostgreSQL-specific rules, including the possibility of both INSERT and UPDATE statement-level triggers firing in one UPSERT.

When a row hits `DO NOTHING`, do not assume a row-level INSERT succeeded. Auditing should distinguish "attempted insert," "inserted," "updated," and "skipped due to conflict" using returned data or application logic, not merely by inspecting the statement keyword.

### 15.4. MERGE Does Not Guarantee One Single Action for the Whole Statement

In DBMSs supporting `MERGE`, a single statement can perform different INSERT/UPDATE/DELETE actions depending on source data and conditions. Trigger firing semantics, row sets, and execution order **vary by engine and version**.

For example, SQL Server uses `inserted`/`deleted` with specific MERGE rules; PostgreSQL added MERGE in version 15 with its own trigger semantics. Never extrapolate SQL Server MERGE behavior to PostgreSQL MERGE without checking version documentation.

For auditing, first determine **what operation each row actually performed**, then log accurately according to your contract.

### 15.5. TRUNCATE Is Not a Multi-Row DELETE

Example:

~~~sql
TRUNCATE TABLE demo_orders;
~~~

In PostgreSQL, this statement has distinct behavior, locking, FK constraints, transaction rules, and triggers. It is not processed as a DELETE with an `OLD TABLE` of all deleted rows.

**Never rely on a row-level DELETE trigger as your sole audit source if applications can TRUNCATE the table.** If history must be preserved, enforce appropriate permissions, migrations, and administrative procedures.

## 16. Auditing, Consistency, and Transactions

### 16.1. Auditing in the Same Transaction

With a PostgreSQL trigger writing via `INSERT INTO demo_order_row_audit`, when the source DML and transaction succeed, the log is part of the database change. If the transaction later rolls back, both the order data and standard transactional SQL logs **are reverted**.

~~~sql
BEGIN;

UPDATE demo_orders
SET amount = amount + 20
WHERE order_id = 101;

SELECT *
FROM demo_order_row_audit
WHERE order_id = 101;

ROLLBACK;
~~~

Inside the transaction, the new log row is visible; after ROLLBACK, it is gone (per the transactional nature of the audit table).

Thus, this audit trigger is ideal for recording **committed changes**, but does not retain rolled-back update attempts. If an organization must record rejected or rolled-back attempts too, you need a separate logging channel outside the transaction or a properly designed observability system.

### 16.2. Do Not Emit External Side Effects Without a Commit Plan

An AFTER trigger calling an HTTP API, sending an email, or publishing a message directly creates external side effects that **do not roll back with the database** if the transaction later fails. A common pattern:

1. The DML and trigger/application insert an **outbox event** into a transactional table.
2. Commit both data and outbox in the same transaction.
3. A separate worker reads committed events and dispatches them externally.
4. Use idempotency/event IDs to handle retries without duplicating effects.

Never treat an AFTER trigger as a "committed event" simply because it fires after the DML step.

### 16.3. Audit Triggers Do Not Guarantee Business Validity of Source Data

If an application runs:

~~~sql
UPDATE demo_orders
SET order_status = 'PAID'
WHERE order_id = 101;
~~~

a trigger can accurately log `OLD=NEW, NEW=PAID`. Yet that **does not prove payment actually occurred**. Triggers only see database state and coded rules; business invariants still need enforcement at the proper layer.

### 16.4. Can You Log Old/New Using RETURNING or OUTPUT?

Yes, in DBMSs supporting the syntax:

- PostgreSQL has `RETURNING` to return post-DML values, and newer versions add syntax for accessing old/new images; verify your exact version.
- SQL Server has `OUTPUT DELETED... INSERTED...` for old/new values.
- Applications can also write audits/events in the same transaction via business logic.

Do not assume triggers are the only way to record history. Triggers excel at covering multiple database write paths, at the cost of maintenance, debugging complexity, and privilege management.

## 17. Concurrency: Do Trigger OLD/NEW Values Prevent Lost Updates?

### 17.1. OLD/NEW Show What Was Modified

If client A updates the amount from 100 to 120 and client B subsequently updates it from 120 to 140, the two UPDATEs log:

~~~text
Event A: OLD 100 → NEW 120
Event B: OLD 120 → NEW 140
~~~

Audits help **observe history**, but do not stop B from overwriting data submitted from a stale form unless the UPDATE includes a guard predicate.

### 17.2. Conditional Predicates Are Still Required in UPDATEs

Example table with a version column:

~~~sql
-- Hypothetical table orders_with_version having version_no.
UPDATE orders_with_version
SET
    amount = :new_amount,
    version_no = version_no + 1
WHERE order_id = :order_id
  AND version_no = :expected_version;
~~~

Triggers can record OLD/NEW after a successful UPDATE, while **`WHERE version_no = :expected_version`** prevents overwriting based on a stale version.

If the UPDATE matches 0 rows, row triggers have no rows to process. Statement triggers may still run with empty transition tables. Therefore, **never use "whether a row audit was created" as the sole signal** to tell an API that an optimistic update succeeded; check the operation's row count or `RETURNING` output.

### 17.3. Logging Multiple Rows Does Not Share a Transaction-Wide Snapshot

A transition table captures the **row set for a single statement**. It does not automatically combine all changes from two UPDATE statements in the same transaction. To reconcile across statements or compare with another table, account for transaction isolation and snapshot timing.

### 17.4. Triggers Can Cause Lock Contention

An UPDATE affecting 10,000 rows can entail:

- 10,000 row-trigger invocations;
- Many audit INSERTs;
- Index updates on the audit table;
- Transactional locks and WAL/logging;
- Longer lock retention on the source table;
- More complex lock ordering and deadlock risk if triggers update other tables.

A statement trigger using `INSERT ... SELECT` can reduce per-row procedural overhead on some workloads, though it is **not guaranteed to always be faster** and may consume memory/temp space to materialize transition relations. Benchmark on realistic data and plan maintenance accordingly.

## 18. Security, Privileges, and Observability

### 18.1. Under Whose Privileges Does a Trigger Function Run?

In PostgreSQL, trigger functions obey function execution privilege rules and can be declared `SECURITY DEFINER` when required. This lets them write to audit tables that ordinary users lack direct INSERT access to.

However, a `SECURITY DEFINER` function without a controlled `search_path` or safe dynamic SQL creates privilege risks. When using elevated privileges for auditing:

- Restrict which schemas/tables the function accesses;
- Qualify object names explicitly;
- Pin `search_path`;
- Never grant arbitrary audit edit/delete privileges;
- Ensure unprivileged roles cannot replace the function or audit table.

### 18.2. Do Not Log All Sensitive Data Just Because OLD/NEW Exposes It

`OLD`/`NEW` can contain personal data, tokens, secrets, or financial details. Never dump `ROW(OLD.*)`/`to_jsonb(OLD)` unconditionally into logs without a data policy.

A sound audit design decides:

- Which columns genuinely need to be stored;
- Whether sensitive fields must be masked or encrypted;
- Who is allowed to read the log table;
- Retention periods and deletion policies;
- Whether to include `request_id`, actor, or trace ID;
- Whether automated updates must be distinguished from user actions.

### 18.3. Do Not Treat audit_id Order as Global Commit Order

Audit IDs generated from sequences/identities can be allocated across concurrent transactions. Sequences can have gaps, and ID allocation order does not necessarily match the **commit order** of concurrent transactions.

If strict event ordering is required, design an appropriate ordering/synchronization mechanism. `logged_at` also has DBMS-specific precision and clock behavior; do not treat it as a strictly unique global total order.

### 18.4. Trigger Logs Do Not Automatically Capture End-User Context

Database triggers can see `current_user` or session settings, but cannot inherently know "which end user clicked the button" when the application uses a shared database account. To audit the business actor:

- Pass and authenticate actor/request metadata in the application tier;
- Use session-local transaction metadata with a clear contract;
- Never trust an arbitrary session variable set by an untrusted client;
- Manage connection pooling carefully so metadata from a previous request does not leak into the next.

## 19. Common Errors

| Misconception or error | Consequence | Correct approach |
| --- | --- | --- |
| Treating OLD/NEW as tables inside a PostgreSQL row trigger | Invalid semantics | ROW triggers see one pair of records per invocation |
| Treating a transition table as a single OLD/NEW record | Misses bulk-updated rows | Use set-based SQL and a correlation key |
| Thinking statement triggers only run when rows match | Misses the 0-row UPDATE case | Statement triggers can run with empty sets |
| Thinking row triggers run on a 0-row UPDATE | Wrong invocation count | 0 rows → 0 row-trigger runs |
| Reading OLD in INSERT or NEW in DELETE | No meaningful image exists | Check event type and use valid OLD/NEW |
| Assuming TRUNCATE runs DELETE row triggers | Loses row-deletion audits | Design separate TRUNCATE permissions/triggers |
| Pairing OLD TABLE and NEW TABLE by row position | Mismatches entities | JOIN on an immutable identifier |
| Joining on a mutable key | Drops rows when the key changes | Use a stable key or row-level correlation |
| Using `<>` on nullable columns | Misses NULL ↔ value changes | Use `IS DISTINCT FROM` / null-safe comparisons |
| Thinking `UPDATE OF col` fires only when the value changes | Fires even on `SET col=col` | Compare OLD and NEW |
| Returning NULL in BEFORE row thinking it's harmless | Silently skips rows | Return `NEW`/`OLD` properly to proceed |
| Returning NEW in AFTER expecting to modify the row | AFTER return value is ignored | Edit `NEW` in an appropriate BEFORE trigger |
| Updating the same table in AFTER without guards | Causes recursion and duplicate logs | Use BEFORE `NEW` or anti-recursion design |
| Thinking AFTER means after COMMIT | Side effects occur before rollback | Use transactional outbox + worker |
| Writing a SQL Server trigger reading `inserted` into one variable | Drops multi-row changes | Use `INSERT ... SELECT` across all `inserted`/`deleted` |
| Using SQL Server `UPDATE(col)` as a changed-value check | Fires on `SET col=col` | Compare `inserted` and `deleted` |
| Using PostgreSQL `OLD TABLE` in MySQL/SQLite | Syntax error | Both engines use row-level OLD/NEW |
| Treating Oracle `REFERENCING OLD AS` like `OLD TABLE` | Confuses row pseudorecords with transition sets | Understand `:OLD`/`:NEW` and compound triggers |
| Auditing every row even when values are unchanged | Bloated logs | Add null-safe conditions on business columns |
| Thinking audit triggers prevent lost updates | Stale updates still overwrite | Use CAS/version predicates and transaction guards |
| Thinking transition relations persist across the transaction | Incorrectly merges multiple statements | Transition data is scoped per statement |
| Thinking `audit_id` reflects commit order | Wrong ordering under concurrency | Use an appropriate ordering mechanism |
| Auditing every sensitive column blindly | Data leak risk | Apply data minimization and access controls |
| Calling external APIs directly in triggers | Unrollbackable side effects | Use outbox + worker after commit |
| Assuming `INSERT ... ON CONFLICT DO UPDATE` is always just INSERT | Misclassifies row operations | Inspect actual operation and trigger rules |

## 20. Practice Exercises with Solutions

Exercises use `demo_orders` from Section 3 and the triggers created in Sections 4–6. For data-modifying exercises, run inside `BEGIN ... ROLLBACK`; if earlier examples were committed, reset the sample data before comparing results.

### Exercise 1 — OLD and NEW on INSERT

Insert a row:

~~~sql
INSERT INTO demo_orders (
    order_id, customer_id, amount, order_status
)
VALUES (105, 4, 90.00, 'NEW');
~~~

What can a row INSERT trigger read?

**Answer:** `NEW.order_id=105`, `NEW.amount=90`, `NEW.order_status='NEW'`. There is no OLD record for this row because it did not exist prior to INSERT.

### Exercise 2 — OLD and NEW on UPDATE

Initially order 101 has `amount=100` and `order_status='NEW'`. Update to 120/PAID. What are old and new?

**Answer:**

~~~text
OLD.order_id       = 101
OLD.amount         = 100
OLD.order_status   = NEW

NEW.order_id       = 101
NEW.amount         = 120
NEW.order_status   = PAID
~~~

Use these values to write the audit; do not confuse OLD with a customer record or another table.

### Exercise 3 — OLD and NEW on DELETE

Delete order 104. Which values should be logged?

**Answer:** `OLD.order_id=104`, `OLD.amount=50`, `OLD.order_status='CANCELLED'`. There is no NEW record for the deleted row.

### Exercise 4 — Row Trigger and Multi-Row UPDATE

~~~sql
UPDATE demo_orders
SET amount = amount + 20
WHERE order_id IN (101, 102);
~~~

How many times does a PostgreSQL row-level AFTER UPDATE trigger run?

**Answer:** **twice**, once for each updated row. The OLD/NEW pair for 101 is 100→120, and for 102 is 250→270.

### Exercise 5 — Statement Trigger and Multi-Row UPDATE

For the same UPDATE in Exercise 4, how many times does a PostgreSQL `AFTER UPDATE FOR EACH STATEMENT` trigger run?

**Answer:** **once** for that statement. If transition tables are used, `old_rows` and `new_rows` each contain two rows.

### Exercise 6 — Statement Trigger on a Zero-Row UPDATE

~~~sql
UPDATE demo_orders
SET amount = amount + 20
WHERE order_id = 999;
~~~

How do row triggers and statement triggers behave?

**Answer:** the row trigger runs **0 times**. The statement trigger can run **1 time**, with empty transition tables; the summary function from Section 6.6 records `affected_rows=0`.

### Exercise 7 — UPDATE SET col=col

~~~sql
UPDATE demo_orders
SET amount = amount
WHERE order_id = 101;
~~~

Does this automatically skip the row UPDATE trigger?

**Answer:** no. The row is still targeted by the UPDATE statement and the row UPDATE trigger fires. However, `OLD.amount IS DISTINCT FROM NEW.amount` is FALSE, so a conditional "only when amount changed" audit skips inserting a log row.

### Exercise 8 — Detecting a Change from NULL

Suppose the table has a nullable `note` column changing from NULL to `'Delivered'`. Why is `OLD.note <> NEW.note` insufficient?

**Answer:** comparisons against NULL yield UNKNOWN/NULL. In PostgreSQL, use:

~~~sql
OLD.note IS DISTINCT FROM NEW.note
~~~

which evaluates to TRUE when one side is NULL and the other is non-NULL.

### Exercise 9 — BEFORE or AFTER to Set updated_at?

You want to automatically set `NEW.updated_at` on the row before it is written. Which trigger do you choose in PostgreSQL?

**Answer:** **`BEFORE UPDATE FOR EACH ROW`**; assign `NEW.updated_at := statement_timestamp();` and `RETURN NEW;`. Do not use an AFTER trigger attempting to modify NEW via its return value; AFTER trigger return values are ignored.

### Exercise 10 — RETURN NULL in BEFORE

A PostgreSQL BEFORE INSERT row trigger returns `NULL` for a row. What can happen?

**Answer:** the INSERT operation for **that row is skipped**, unlike `RETURN NULL` in an AFTER trigger. Do not use this behavior to silently drop critical invalid data.

### Exercise 11 — Joining Two Transition Tables

Write the set-based audit SELECT when `order_id` is guaranteed immutable.

**Answer:**

~~~sql
SELECT
    n.order_id,
    o.amount AS old_amount,
    n.amount AS new_amount
FROM old_rows AS o
JOIN new_rows AS n
  ON n.order_id = o.order_id
WHERE o.amount IS DISTINCT FROM n.amount;
~~~

This SQL runs inside a trigger function registered with `REFERENCING OLD TABLE AS old_rows NEW TABLE AS new_rows`; outside the trigger context, those two relations do not exist.

### Exercise 12 — Mutable Primary Key

If an UPDATE changes `order_id=101` to `201`, can you join `old_rows` and `new_rows` on `order_id`?

**Answer:** not reliably. `old_rows.order_id=101` and `new_rows.order_id=201` will not match. You need a separate immutable identifier, a row trigger with paired OLD/NEW records, or an explicit correlation design.

### Exercise 13 — Counting a Transition Table

Write the conceptual logic to count updated rows in PostgreSQL's `new_rows` transition table.

**Answer:**

~~~sql
SELECT COUNT(*)
INTO v_count
FROM new_rows;
~~~

`v_count` is a variable declared in the PL/pgSQL trigger function. For a 2-row UPDATE, it equals 2; for a 0-row UPDATE, it equals 0. Do not confuse row count with changed column count.

### Exercise 14 — SQL Server inserted/deleted

A SQL Server UPDATE changes `amount` from 100 to 120 for order 101. Where are the old and new values?

**Answer:** `deleted.amount=100` and `inserted.amount=120` for row 101. These logical tables can contain multiple rows; join by key and write set-based SQL rather than assuming a single scalar row.

### Exercise 15 — Why SQL Server UPDATE(amount) Is Not Enough

A trigger uses `IF UPDATE(amount)` to log "price changed." `UPDATE ... SET amount=amount` runs. Can it write a false log entry?

**Answer:** yes. `UPDATE(amount)` checks whether the column appeared in the update operation, not whether the value changed. Compare `inserted.amount` and `deleted.amount` using a NULL-safe comparison.

### Exercise 16 — MySQL OLD/NEW

A MySQL BEFORE UPDATE row trigger needs to determine whether `amount` actually changed, including NULLs. Write the condition.

**MySQL Answer:**

~~~sql
IF NOT (OLD.amount <=> NEW.amount) THEN
    -- Execute when values differ.
END IF;
~~~

`<=>` is MySQL's null-safe equality operator. Do not copy PostgreSQL's `IS DISTINCT FROM` verbatim if your MySQL engine/version does not support that syntax.

### Exercise 17 — SQLite BEFORE/AFTER

Someone writes `NEW.amount := 100` in a SQLite trigger expecting it to edit the row. Is this valid?

**Answer:** not with that syntax. SQLite lacks PL/pgSQL-style `NEW` assignment. Design using SQL/mechanisms appropriate to SQLite while avoiding uncontrolled self-update trigger loops.

### Exercise 18 — Oracle :OLD/:NEW

In an Oracle row trigger, what syntax reads the pre-UPDATE value? Can `:OLD.amount` be used in a statement-level trigger as a single row?

**Answer:** row triggers use `:OLD.amount`/`:NEW.amount`. Statement-level triggers have no single-row pseudorecord pair; to collect multiple rows, use a suitable mechanism like a compound trigger.

### Exercise 19 — Does AFTER Mean After COMMIT?

A PostgreSQL AFTER UPDATE trigger writes an audit record, and the main transaction subsequently executes ROLLBACK. Does the audit record survive?

**Answer:** an audit INSERT in the same transaction rolls back along with the source data. AFTER means after the DML event within the trigger context, **not after COMMIT**.

### Exercise 20 — External Side Effects

An AFTER trigger sends an HTTP request directly, and the transaction then rolls back. What can go wrong?

**Answer:** the HTTP request may have succeeded even though the database changes were rolled back. Use a transactional outbox and a post-commit worker with idempotency handling.

### Exercise 21 — Which Trigger Type Does UPSERT Fire?

`INSERT ... ON CONFLICT DO UPDATE` hits a duplicate SKU and performs an UPDATE. Can you automatically assign `operation=INSERT` to that row's audit merely because the SQL statement starts with INSERT?

**Answer:** no. A row taking the UPDATE branch must be handled under the appropriate trigger event; statement-level firing also has specific nuances. Audits must reflect the actual operation and DBMS rules.

### Exercise 22 — When Should You Use a Transition Table?

An UPDATE modifies 50,000 rows and must write to an audit table from all OLD/NEW values in PostgreSQL. Should you evaluate row-level triggers or statement transition tables?

**Answer:** you should **evaluate statement triggers with transition tables** and a single set-based `INSERT ... SELECT` if the problem fits and an immutable correlation key exists. Row triggers remain valid and are sometimes necessary when processing individual OLD/NEW pairs; base your decision on semantics and benchmarks rather than assuming one is always faster.

### Exercise 23 — Are Row Sets Ordered?

Someone computes `ROW_NUMBER() OVER (ORDER BY amount)` on OLD and NEW and joins by row number. What is wrong with this?

**Answer:** changing `amount` values can alter the sort order between the two sets, and transition relations do not guarantee positional correlation. Always JOIN on a stable key or use row-level OLD/NEW pairs.

### Exercise 24 — TRUNCATE and DELETE

If an application uses TRUNCATE, can you rely on a row-level DELETE audit trigger to log every deleted row?

**Answer:** no. TRUNCATE uses separate trigger mechanics; in PostgreSQL, row DELETE triggers do not fire per row for TRUNCATE. To protect history, enforce permissions or dedicated handling.

### Exercise 25 — Lost Updates and Auditing

A table has an AFTER UPDATE audit trigger, while the API writes via `UPDATE ... WHERE id=?` without a version guard. Does that prevent lost updates?

**Answer:** no. Triggers record **changes that occurred**, without rejecting updates from stale data. Use optimistic locking/version guards, transactions, or an appropriate concurrency strategy.

### Exercise 26 — Designing a Clean Audit for Amount/Status Changes

Propose a PostgreSQL design to store OLD/NEW for `amount`/`order_status` across multi-row updates, avoid logging when neither column changes, and preserve history when orders are deleted.

**Suggested Answer:**

1. Create an independent audit table **without a direct FK to target rows that might be deleted**.
2. For small operations or when exact per-pair correlation is needed, use `AFTER UPDATE FOR EACH ROW`, compare with `IS DISTINCT FROM`, and log OLD/NEW.
3. For multi-row updates, consider `AFTER UPDATE FOR EACH STATEMENT` + `OLD TABLE`/`NEW TABLE`, joining on an **immutable identifier** and filtering for differing values.
4. For INSERT/DELETE, capture NEW/OLD for the respective event.
5. Keep audit writes transactional, enforce least privilege, and never emit external side effects prior to commit.
6. If actor/request IDs are needed, pass controlled metadata and manage connection pooling carefully.
7. Test 0/1/N rows, all DML write paths, UPSERT, DELETE, and TRUNCATE per policy.
8. To prevent stale overwrites, add CAS/version predicates to UPDATE statements rather than relying solely on audit triggers.

## 21. Implementation Checklist

Before deploying a trigger using OLD/NEW or transition relations to a database, check:

1. **Events:** INSERT, UPDATE, DELETE, or TRUNCATE? Any UPSERT/MERGE?
2. **Timing:** BEFORE, AFTER, or INSTEAD OF? Is `NEW` proposed or already processed per timing?
3. **Level:** Row-level or statement-level? Which levels does your DBMS support?
4. **Scope:** A single OLD/NEW pair or a set of 0/1/N rows?
5. **Zero rows:** Do statement triggers run when DML matches zero rows?
6. **Available data:** INSERT has NEW; DELETE has OLD; UPDATE has both as applicable.
7. **Actual value changes:** Are you comparing OLD/NEW or merely checking columns in SET?
8. **NULLs:** Is the changed-value condition null-safe?
9. **Join keys:** Do transition tables have an immutable identifier?
10. **Ordering:** Are you accidentally relying on row order or audit sequence order?
11. **Return values:** Does BEFORE row return NEW/OLD properly? Is AFTER return ignored?
12. **Recursion:** Does the trigger update the same table and re-fire itself?
13. **Transactions:** Do audits roll back with data? Are there external side effects?
14. **Concurrency:** Is the trigger being mistaken for lost-update protection?
15. **Bulk operations:** Is it compatible with INSERT SELECT, multi-row UPDATE, and multi-row DELETE?
16. **Privileges:** Are function owner/definer, audit table permissions, and `search_path` secure?
17. **Sensitive data:** Is it logging unnecessary columns or exposing personal information?
18. **Performance:** Do audit indexes, inserts, or transition materialization increase write/lock costs?
19. **Portability:** Does the syntax match PostgreSQL, SQL Server, MySQL, Oracle, or SQLite accurately?
20. **Operations:** Are migrations, versioning, monitoring, and failure recovery procedures in place?

## 22. Summary

A trigger can observe data **before** and **after** an operation, provided you understand its **granularity** and **execution timing**:

- In PostgreSQL `FOR EACH ROW`, `OLD`/`NEW` are two **single-row records**; INSERT has only NEW, DELETE has only OLD, and UPDATE has both.
- In PostgreSQL `AFTER ... FOR EACH STATEMENT` in supported contexts, `REFERENCING OLD TABLE`/`NEW TABLE` creates **transition row sets** for the whole statement, enabling auditing via a single `INSERT ... SELECT`.
- In SQL Server, `deleted`/`inserted` are **0/1/N-row logical tables**, not scalar variables; SQL Server triggers must be written set-based.
- MySQL and SQLite primarily use **row-level OLD/NEW**, lacking PostgreSQL-style statement-level transition tables. Oracle uses `:OLD`/`:NEW` for row triggers and provides compound triggers for multi-timing coordination.
- `BEFORE` in supporting engines can adjust `NEW`; `AFTER` suits auditing, though **it is not a post-COMMIT event**.
- `IS DISTINCT FROM` or equivalent null-safe expressions separate **rows touched by UPDATE** from **rows whose business values actually changed**.
- When joining two OLD/NEW sets, use a **stable correlation key**: never pair rows by position or assumed order.

**Core rule to remember:** *OLD/NEW answers "what did this individual row change from and to?", whereas transition tables/`inserted`/`deleted` answer "how did the entire set of rows in this statement change?"*. Choose the right scope, compare NULLs safely, manage transactions properly, and never treat an audit trigger as a substitute for concurrency control.

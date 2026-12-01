# Recording Change History and the Limitations of Trigger-Based Auditing in SQL

A data table typically stores only **current state**. After updating an order from `NEW` to `PAID`, the application sees the new value without inherently knowing the old value, who performed the change, or which transaction it belonged to. An **audit trigger** is one way to record a data-change trail: when the source table receives `INSERT`, `UPDATE`, or `DELETE`, the trigger writes a row into a history table.

~~~text
Order before                           Order after
id = 101                               id = 101
status = NEW           UPDATE          status = PAID
amount = 100000       ───────►         amount = 100000
                          │
                          ▼
                  AFTER UPDATE trigger
                          │
                          ▼
                 Table order_history
        record_id = 101, operation = UPDATE
        old_data = {"status":"NEW",...}
        new_data = {"status":"PAID",...}
        actor, time, transaction_id
~~~

Such a log is useful for tracing recorded changes, yet **it is not an infallible surveillance device**. In PostgreSQL, an `INSERT` into a history table executed by a trigger normally runs **inside the same transaction** as the source-table change. If the transaction rolls back, the history row rolls back too. DML triggers do not track `SELECT` queries, do not capture all DDL or `TRUNCATE` per row, and do not prevent highly privileged users from altering or deleting audit data.

This lesson belongs to the **Database SQL** module, chapter **Trigger**, covering **Recording Change History and the Limitations of Trigger-Based Auditing**. The primary examples use PostgreSQL and test data, followed by comparisons with MySQL/MariaDB, SQL Server, Oracle, and SQLite.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what an audit trail is and distinguish **row change history** from **access logs**, **business events**, and **backups**.
2. Distinguish `BEFORE`/`AFTER` and `FOR EACH ROW`/`FOR EACH STATEMENT` triggers.
3. Understand `OLD`, `NEW`, `TG_OP`, and `TG_TABLE_NAME` in PostgreSQL triggers.
4. Create an audit table capturing record keys, action types, before/after snapshots, timestamps, actors, and transaction IDs.
5. Write a `RETURNS TRIGGER` function and attach `AFTER INSERT OR UPDATE OR DELETE` to a table.
6. Practice INSERT/UPDATE/DELETE to inspect JSONB `OLD`/`NEW` data.
7. Understand why **ROLLBACK discards both changes and history** and why logs do not capture uncommitted operations.
8. Distinguish an UPDATE affecting 0 rows from an UPDATE reassigning the same values.
9. Analyze limitations with `SELECT`, `TRUNCATE`, DDL, bulk operations, disabled triggers, and modifications on other tables.
10. Recognize the limits of `current_user`, `session_user`, custom session variables, and `SECURITY DEFINER` when attributing actors.
11. Weigh access control, log tamper-resistance, sensitive data, retention, write overhead, and schema evolution.
12. Know when to supplement with **CDC**, **server audit logs**, **temporal tables**, **application logs**, or a **transactional outbox**.
13. Complete exercises on audit triggers and real-world scenarios.

## 2. What Questions Must an Audit Log Answer?

A history record should describe:

| Component | Question | Example |
|---|---|---|
| Source table | Which object was affected? | `orders` |
| Record key | Which row was affected? | `101` |
| Action | Which DML occurred? | `UPDATE` |
| Old data | What did the row look like before? | `status = NEW` |
| New data | What did the row look like after? | `status = PAID` |
| Timestamp | When did the trigger execute? | Timestamp with time zone |
| Actor | Which user/context was recorded? | `employee-17` |
| Database role | Under which role did the connection run? | `app_service` |
| Transaction | Which logs belong to the same transaction? | `txid` |
| Business reason | Why was the change made? | `request_id`, `reason` |

Not every column is natively available inside a trigger. `OLD` and `NEW` reflect the data row; business reasons and end-user identities must come from the calling system or a controlled request table.

### 2.1. Common History Formats

**Old/new snapshot:** each audit row stores the entire row before and after. Easy to implement with JSONB, though it duplicates data and risks storing secrets.

**Changed columns only:** stores column names alongside old/new values; reduces storage when UPDATEs touch few columns, at the cost of more complex queries and NULL handling.

**Business events:** stores `ORDER_PAID`, `ORDER_CANCELLED`, approver, and reason. Richer in business meaning than "status column changed," though usually emitted by services or workflows.

A system may run multiple formats side by side depending on purpose. Row change history **is not** a financial ledger, login log, or automated backup plan.

## 3. When Does a Trigger Execute?

In PostgreSQL, a trigger attaches to a table and event. A trigger function returning `TRIGGER` is automatically invoked when the corresponding operation occurs.

~~~text
INSERT/UPDATE/DELETE on source table
                 │
                 ▼
        PostgreSQL processes DML
                 │
                 ▼
       AFTER FOR EACH ROW
                 │
            What is TG_OP?
        ┌────────┼────────┐
        ▼        ▼        ▼
      INSERT   UPDATE    DELETE
       NEW    OLD+NEW     OLD
        └────────┼────────┘
                 ▼
            INSERT audit
                 │
                 ▼
        Same database transaction
~~~

### 3.1. OLD and NEW

| Event | `OLD` | `NEW` |
|---|---|---|
| INSERT | No old record | Inserted row |
| UPDATE | Row before update | Row after update |
| DELETE | Row before deletion | No new row |
| TRUNCATE | No per-row data via row trigger | No per-row data via row trigger |

In PL/pgSQL, do not read `OLD.id` in the INSERT branch or `NEW.id` in the DELETE branch without checking the operation type.

### 3.2. BEFORE and AFTER

**BEFORE ROW** suits validating, normalizing, or modifying `NEW` prior to writing; a BEFORE ROW trigger can return `NULL` to skip the operation on that row per PostgreSQL semantics.

**AFTER ROW** suits recording a trace of rows actually processed, including modifications made by BEFORE triggers. However, AFTER does not mean data is committed. If the transaction rolls back or a deferred constraint fails, both source data and audits are discarded together.

### 3.3. FOR EACH ROW and FOR EACH STATEMENT

If an UPDATE affects 100 rows:

- `FOR EACH ROW` runs **100 times**, writing 100 log entries.
- `FOR EACH STATEMENT` runs once for **the statement**, even when the statement touches zero rows in applicable cases.

Row triggers fit when you need one history entry per row. Statement triggers fit when you need to record that a command ran, or use transition tables to process many rows as a set.

## 4. Creating the PostgreSQL Practice Dataset

This lesson uses **TEMP TABLE** objects inside a test PostgreSQL connection. Tables are prefixed with `lab355_`. Never run DELETE/TRUNCATE examples on production data.

### 4.1. Orders Table

~~~sql
CREATE TEMP TABLE lab355_orders (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED')),
    amount NUMERIC(12,2) NOT NULL CHECK (amount >= 0),
    note TEXT
);
~~~

Load data before attaching the trigger so sample rows do not generate audit entries:

~~~sql
INSERT INTO lab355_orders
    (id, customer_id, status, amount, note)
VALUES
    (101, 1, 'NEW',       100000, NULL),
    (102, 2, 'PAID',      250000, 'Delivered'),
    (103, 1, 'CANCELLED',  80000, NULL),
    (104, 3, 'NEW',       120000, 'Pending approval');
~~~

Result:

| ID | Customer | Status | Amount | Note |
|---:|---:|---|---:|---|
| 101 | 1 | NEW | 100000 | NULL |
| 102 | 2 | PAID | 250000 | Delivered |
| 103 | 1 | CANCELLED | 80000 | NULL |
| 104 | 3 | NEW | 120000 | Pending approval |

**Note:** data existing prior to creating a trigger will not automatically receive historical logs. Production systems must decide how to mark the **initial baseline** and audit start time.

### 4.2. Audit Table

~~~sql
CREATE TEMP TABLE lab355_order_history (
    audit_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    table_name TEXT NOT NULL,
    record_id INTEGER NOT NULL,
    action TEXT NOT NULL
        CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    old_data JSONB,
    new_data JSONB,
    actor_hint TEXT,
    session_role TEXT NOT NULL,
    effective_role TEXT NOT NULL,
    transaction_id BIGINT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp()
);
~~~

Column meanings:

- `audit_id` identifies the audit row; it does not prove COMMIT order.
- `table_name` and `record_id` identify the source row. When PKs are mutable, store the old key too.
- `action` records INSERT/UPDATE/DELETE.
- `old_data` and `new_data` store JSONB snapshots.
- `actor_hint` is application-supplied metadata, **not tamper-proof identity**.
- `session_role` and `effective_role` record the PostgreSQL role context.
- `transaction_id` groups changes within the same database transaction.
- `recorded_at` is when the trigger wrote the row, not the commit timestamp.

Because this lesson's audit table is a TEMP table, it does not persist beyond the session; production audits must use durable tables with appropriate permissions, indexes, backups, and retention.

## 5. Creating One Trigger Function for Three Events

This function branches on `TG_OP`:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab355_capture_change()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
DECLARE
    v_id INTEGER;
    v_old JSONB;
    v_new JSONB;
    v_actor TEXT;
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_id := NEW.id;
        v_old := NULL;
        v_new := to_jsonb(NEW);

    ELSIF TG_OP = 'UPDATE' THEN
        v_id := NEW.id;
        v_old := to_jsonb(OLD);
        v_new := to_jsonb(NEW);

    ELSIF TG_OP = 'DELETE' THEN
        v_id := OLD.id;
        v_old := to_jsonb(OLD);
        v_new := NULL;

    ELSE
        RAISE EXCEPTION 'Unsupported operation: %', TG_OP;
    END IF;

    v_actor := NULLIF(
        current_setting('app.actor_id', TRUE),
        ''
    );

    INSERT INTO lab355_order_history (
        table_name,
        record_id,
        action,
        old_data,
        new_data,
        actor_hint,
        session_role,
        effective_role,
        transaction_id
    )
    VALUES (
        TG_TABLE_NAME,
        v_id,
        TG_OP,
        v_old,
        v_new,
        v_actor,
        session_user,
        current_user,
        txid_current()
    );

    -- The RETURN value of an AFTER ROW trigger is not used
    -- to replace the source row.
    RETURN NULL;
END;
$fn$;
~~~

Attach to the table:

~~~sql
CREATE TRIGGER lab355_audit_orders
AFTER INSERT OR UPDATE OR DELETE
ON lab355_orders
FOR EACH ROW
EXECUTE FUNCTION pg_temp.lab355_capture_change();
~~~

PostgreSQL does not have a `CREATE TEMP FUNCTION` syntax analogous to `CREATE TEMP TABLE`. This lesson uses explicit `pg_temp` schema qualification for session-scoped examples; if your environment or privileges disallow this, place the function in a managed sandbox schema and clean up after practicing.

### 5.1. Special Trigger Variables

| Variable | Value |
|---|---|
| `TG_OP` | Operation name: INSERT, UPDATE, DELETE… |
| `TG_TABLE_NAME` | Name of the table that fired the trigger |
| `OLD` | Old record, when applicable to the event |
| `NEW` | New record, when applicable to the event |
| `TG_WHEN` | BEFORE, AFTER, or INSTEAD OF |
| `TG_LEVEL` | ROW or STATEMENT |

For AFTER ROW here, `RETURN NULL` does not skip the INSERT/UPDATE/DELETE: an AFTER row trigger's return value is ignored per PostgreSQL semantics. This **differs** from a BEFORE ROW trigger, where returning `NULL` suppresses the operation on that row.

### 5.2. Initial Check

~~~sql
SELECT COUNT(*) AS audit_rows
FROM lab355_order_history;
~~~

The result is **0** because the trigger was created **after** loading the four sample orders.

## 6. INSERT: Capturing NEW with No OLD

~~~sql
BEGIN;

SET LOCAL app.actor_id = 'employee-17';

INSERT INTO lab355_orders
    (id, customer_id, status, amount, note)
VALUES
    (105, 2, 'NEW', 130000, 'Sample order');

SELECT
    audit_id,
    record_id,
    action,
    old_data,
    new_data,
    actor_hint
FROM lab355_order_history
ORDER BY audit_id;

ROLLBACK;
~~~

Inside the transaction, **one row** appears:

| record_id | action | old_data | new_data |
|---:|---|---|---|
| 105 | INSERT | SQL NULL | Snapshot of order 105 |

`new_data` includes `id`, `customer_id`, `status`, `amount`, and `note` of the new record. `old_data` is SQL NULL because INSERT has no prior row.

`SET LOCAL app.actor_id` sets a custom setting scoped strictly to the current transaction. It helps pass actor context from a service, though any client with SQL access on the connection could overwrite it; verify actor provenance before treating it as legal evidence.

After `ROLLBACK`, both order 105 **and its history row** vanish.

## 7. UPDATE: Capturing Both OLD and NEW

~~~sql
BEGIN;

SET LOCAL app.actor_id = 'employee-18';

UPDATE lab355_orders
SET
    status = 'PAID',
    note = 'Payment confirmed'
WHERE id = 101
RETURNING id, status, note;

SELECT
    audit_id,
    record_id,
    action,
    old_data ->> 'status' AS status_cu,
    new_data ->> 'status' AS status_moi,
    old_data ->> 'note' AS note_cu,
    new_data ->> 'note' AS note_moi
FROM lab355_order_history
WHERE record_id = 101;

ROLLBACK;
~~~

Result before ROLLBACK:

| record_id | action | status_cu | status_moi | note_cu | note_moi |
|---:|---|---|---|---|---|
| 101 | UPDATE | NEW | PAID | NULL | Payment confirmed |

**Important distinction:** `OLD` and `NEW` hold the full row before and after the operation, not merely the columns named in `SET`. Even though `amount` didn't change, both snapshots retain `amount = 100000`.

### 7.1. JSONB Operators

- `old_data -> 'status'`: extracts the value as JSONB.
- `old_data ->> 'status'`: extracts the value as TEXT.
- `(new_data ->> 'amount')::NUMERIC`: casts numeric text back to NUMERIC for calculations.
- A missing key and a JSON null value must be carefully distinguished when querying audits across schema versions.

## 8. DELETE: Capturing OLD with No NEW

~~~sql
BEGIN;

SET LOCAL app.actor_id = 'employee-19';

DELETE FROM lab355_orders
WHERE id = 103
RETURNING id, status;

SELECT
    record_id,
    action,
    old_data,
    new_data
FROM lab355_order_history
WHERE record_id = 103;

ROLLBACK;
~~~

Result: one `DELETE` row with `old_data` holding order 103's snapshot and `new_data` equal to SQL NULL. After ROLLBACK, both order 103 and the DELETE audit row revert to their pre-transaction state.

This is one reason DELETE history is so useful: once a DELETE commits, the source row is gone, yet the old snapshot in the audit table preserves what values it held.

## 9. One Transaction Creating Multiple History Records

~~~sql
BEGIN;

SET LOCAL app.actor_id = 'batch-operator-01';

UPDATE lab355_orders
SET status = 'PAID'
WHERE id = 101;

INSERT INTO lab355_orders
    (id, customer_id, status, amount, note)
VALUES
    (105, 2, 'NEW', 130000, 'Batch load');

DELETE FROM lab355_orders
WHERE id = 103;

SELECT
    audit_id,
    record_id,
    action,
    actor_hint,
    transaction_id,
    recorded_at
FROM lab355_order_history
ORDER BY audit_id;

ROLLBACK;
~~~

Before ROLLBACK, three audit rows exist:

- UPDATE order 101.
- INSERT order 105.
- DELETE order 103.

Because all three occurred in the same transaction, they share the same PostgreSQL transaction ID. However, `transaction_id` is **database-technical metadata**, not a global request ID or business identifier.

To correlate operations back to an application request, usually add a `request_id` supplied under control by the application.

## 10. ROLLBACK Discards Both Data and Audits

Consider:

~~~sql
BEGIN;

UPDATE lab355_orders
SET amount = amount + 10000
WHERE id = 101;

-- Trigger INSERTs a log row inside the same transaction.

ROLLBACK;
~~~

After ROLLBACK:

- Order 101's `amount` reverts to its original value.
- The audit row for this UPDATE disappears as well.

This demonstrates **atomicity**. In PostgreSQL, a trigger inserting into a regular audit table within the same transaction does not create an independent transaction.

### 10.1. Benefits of Sharing the Transaction

When an UPDATE commits successfully, its audit row commits too; if the UPDATE fails and rolls back, no bogus audit row remains claiming a change was confirmed.

For auditing **committed data history**, this behavior is desirable.

### 10.2. Limitation: Failed Attempts Are Not Retained

If someone tries to modify data and the transaction rolls back or fails a constraint, the history table generally retains no record of that attempt.

Requirements like "who tried to modify data and was rejected?", "who read the data?", or "who tried to delete logs?" call for **out-of-transaction statement/access logging**, audit extensions/server logs, application logs, or an independent log store.

### 10.3. CHECK Constraint Error Example

~~~sql
BEGIN;

UPDATE lab355_orders
SET amount = -1
WHERE id = 101;

ROLLBACK;
~~~

Column `amount` has `CHECK (amount >= 0)`. PostgreSQL rejects the invalid update; the transaction enters an aborted state and must roll back. No committed audit row exists for the failed attempt.

### 10.4. Sequences Do Not Necessarily Roll Back

`audit_id` uses an identity sequence. PostgreSQL does not reclaim sequence numbers allocated during rolled-back transactions, causing `audit_id` to **have gaps**. ID gaps do not automatically prove logs were deleted or a change committed.

## 11. Zero-Row UPDATE vs. No-Op UPDATE

### 11.1. UPDATE Matching Zero Rows

~~~sql
BEGIN;

UPDATE lab355_orders
SET status = 'PAID'
WHERE id = 999;

SELECT COUNT(*) AS count_audit
FROM lab355_order_history;

ROLLBACK;
~~~

There is no row 999, so the row-level trigger **does not run** for this command. If history was initially empty, COUNT is 0.

### 11.2. UPDATE Reassigning the Same Old Value

~~~sql
BEGIN;

UPDATE lab355_orders
SET status = status
WHERE id = 101;

SELECT
    action,
    old_data = new_data AS khong_doi
FROM lab355_order_history
WHERE record_id = 101;

ROLLBACK;
~~~

The UPDATE statement still affects row 101 per statement semantics; our AFTER UPDATE row trigger **inserts one row** under the current design. With unchanged data and no BEFORE trigger editing the row, `old_data = new_data` evaluates to TRUE.

This is a crucial distinction between:

- **Logging every UPDATE operation executed on a row**, including no-ops.
- **Logging only actual value changes**, writing only when before and after differ.

### 11.3. Logging UPDATE Only When the Row Actually Changes

You can declare a separate UPDATE trigger:

~~~sql
CREATE TRIGGER lab355_changed_update_only
AFTER UPDATE ON lab355_orders
FOR EACH ROW
WHEN (OLD IS DISTINCT FROM NEW)
EXECUTE FUNCTION pg_temp.lab355_capture_change();
~~~

**Treat this strictly as an alternative configuration.** Do not enable it alongside the combined trigger from Section 5 if you want exactly one audit row per UPDATE, as both would log when a row changes.

`IS DISTINCT FROM` handles NULL comparisons deterministically, outperforming three-valued `<>` comparisons in many cases.

Trade-off: if someone submits an UPDATE whose final values match the old values, a changed-only log does not record that attempt.

## 12. Querying History for a Specific Record

In an environment with committed transactions, to view changes for order 101:

~~~sql
SELECT
    audit_id,
    table_name,
    record_id,
    action,
    actor_hint,
    session_role,
    transaction_id,
    recorded_at,
    old_data ->> 'status' AS old_status,
    new_data ->> 'status' AS new_status
FROM lab355_order_history
WHERE record_id = 101
ORDER BY audit_id;
~~~

### 12.1. Audit ID Is Not Commit Order

Audit IDs are usually allocated from a sequence. Between two concurrent transactions, transaction A may obtain an audit ID earlier yet COMMIT **after** transaction B.

`recorded_at` here is likewise the trigger execution time, **not the COMMIT timestamp**. If exact commit ordering is required for replay or reconciliation, use a mechanism anchored in transaction/LSN/CDC rather than relying solely on `audit_id` or timestamps.

### 12.2. Primary Key Updates Affect Traceability

Our function sets `record_id := NEW.id` on UPDATE. If someone changes key 101 to 201, the new UPDATE log gets `record_id = 201` while `old_data` holds id 101.

Filtering strictly by `record_id = 101` will miss the post-rename history. Options:

- Forbid updating PRIMARY KEYs so they remain stable identifiers.
- Store both `old_record_id` and `new_record_id`.
- Correlate history using an immutable business/surrogate key.

Never assume mutable IDs will still link history cleanly on their own.

## 13. Finding Which Columns Differ Between OLD and NEW

With JSONB snapshots, you can report the exact fields that changed in an UPDATE row:

~~~sql
SELECT
    h.audit_id,
    h.record_id,
    k.key AS column_name,
    h.old_data -> k.key AS old_value,
    h.new_data -> k.key AS new_value
FROM lab355_order_history AS h
CROSS JOIN LATERAL jsonb_object_keys(
    COALESCE(h.old_data, '{}'::JSONB)
    ||
    COALESCE(h.new_data, '{}'::JSONB)
) AS k(key)
WHERE h.action = 'UPDATE'
  AND h.old_data -> k.key
      IS DISTINCT FROM h.new_data -> k.key
ORDER BY h.audit_id, k.key;
~~~

The query extracts all JSONB keys across both snapshots and keeps only keys whose before/after values differ.

For example, changing `status` NEW → PAID and `note` NULL → "Confirmed" yields two rows: **status** and **note**.

### 13.1. SQL NULL and JSON null Are Not Identical

`old_data IS NULL` means there is no old snapshot (as on INSERT). By contrast, a snapshot containing `"note": null` is **an existing JSONB object** whose `note` field holds a JSON null.

Across schema changes, a missing key and a key holding JSON null may require distinct handling. If strict data reconstruction is needed, define exact semantics before comparing JSONB objects.

### 13.2. Snapshots or Deltas?

Full-row snapshots make point-in-time state lookups simple, at the expense of storage and potentially capturing sensitive fields.

Storing only changed-column deltas saves space when UPDATEs touch few columns, yet reconstructing full row state becomes harder without a baseline snapshot. A hybrid approach—periodic snapshots plus deltas—is often used.

## 14. What This Row Trigger CANNOT Record

| Scenario | Does this AFTER ROW trigger log it? | Explanation |
|---|---|---|
| INSERT one row | Yes, if trigger is enabled and transaction commits | Row DML INSERT |
| UPDATE matching row | Yes, including no-ops under current design | Row UPDATE event |
| DELETE matching row | Yes | Row DELETE event |
| UPDATE matching 0 rows | No | No row trigger is invoked |
| SELECT reading table | No | Not INSERT/UPDATE/DELETE |
| TRUNCATE | Does not log per-row OLD | TRUNCATE event differs from DELETE |
| ALTER/CREATE/DROP TABLE | No | DDL is not row DML |
| Failed/rolled-back operation | No committed log | Same-transaction audit is rolled back |
| Changes on other untriggered tables | No | Triggers do not automatically cover other tables |
| Trigger disabled | Not guaranteed | Collection mechanism was turned off |
| Logs edited/deleted by privileged role | Not self-detected | Audit table is not inherently tamper-proof |

### 14.1. SELECT Is a Major Blind Spot

Someone can query:

~~~sql
SELECT *
FROM lab355_orders
WHERE customer_id = 1;
~~~

No DML trigger runs. If the goal is tracking **who viewed data** or **who attempted to query a table**, you need PostgreSQL server logging, properly configured `pgAudit`, API/service logging, proxies, or a SIEM system.

### 14.2. DDL Requires Different Tools

~~~sql
ALTER TABLE lab355_orders
ADD COLUMN channel TEXT;
~~~

produces no per-row INSERT/UPDATE/DELETE audit entries. PostgreSQL offers **event triggers** for certain DDL events, which are a separate mechanism with distinct privilege and semantic rules; typically this is paired with migration management, schema reviews, and server auditing.

## 15. TRUNCATE Does Not Fire DELETE Row Triggers

`DELETE FROM lab355_orders` selects and deletes rows per DML semantics, so AFTER DELETE row triggers record history for each row.

Conversely:

~~~sql
TRUNCATE TABLE lab355_orders;
~~~

is a separate operation and does not invoke row-level DELETE triggers per row. PostgreSQL supports **`FOR EACH STATEMENT`** triggers for `TRUNCATE` events.

**Never run an actual TRUNCATE on a table you need to keep** just to test this behavior.

### 15.1. Blocking TRUNCATE with a Trigger

To forbid TRUNCATE on an audited table, you can use:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab355_reject_truncate()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    RAISE EXCEPTION
        'TRUNCATE is forbidden on table %', TG_TABLE_NAME;
END;
$fn$;

CREATE TRIGGER lab355_no_truncate
BEFORE TRUNCATE ON lab355_orders
FOR EACH STATEMENT
EXECUTE FUNCTION pg_temp.lab355_reject_truncate();
~~~

Thereafter:

~~~sql
TRUNCATE TABLE lab355_orders;
~~~

raises an error while the trigger is enabled. If executed inside a transaction, roll back or handle the aborted transaction state per PostgreSQL rules.

### 15.2. Logging a TRUNCATE Command Has No Per-Row OLD

An AFTER TRUNCATE statement trigger can record "a TRUNCATE occurred," but **has no access to individual row data** via OLD/NEW. To preserve rows before bulk removal, archive/snapshot beforehand, forbid TRUNCATE, or rely on backups.

Never treat a statement-level TRUNCATE log as an equivalent replacement for per-row DELETE auditing.

## 16. Bulk Operations: Invocation Counts and Cost

~~~sql
BEGIN;

UPDATE lab355_orders
SET status = 'PAID'
WHERE status = 'NEW';

SELECT record_id, action
FROM lab355_order_history
ORDER BY audit_id;

ROLLBACK;
~~~

In our sample data, orders 101 and 104 are NEW. The UPDATE modifies **two rows**, and the row trigger writes **two UPDATE audit logs**.

On a 100,000-row update, this executes 100,000 trigger calls and 100,000 audit INSERTs. Consequences:

- CPU cost converting rows to JSONB.
- Extra WAL generation and disk I/O.
- History table and index bloat.
- Longer transactions, heavier VACUUM and backup load.
- Potential contention when many concurrent writers insert into the audit table.

Triggers can noticeably affect latency across INSERT, UPDATE, and DELETE. Never benchmark a tiny SELECT on a small table and conclude "auditing has zero overhead."

### 16.1. INSERT ... ON CONFLICT

In PostgreSQL, `INSERT ... ON CONFLICT DO NOTHING` inserts no row upon conflict; an AFTER INSERT row trigger does not write a "successful INSERT" log for the skipped row.

`ON CONFLICT DO UPDATE` takes the UPDATE branch and fires AFTER UPDATE row triggers for rows actually updated per PostgreSQL trigger semantics. In certain cases, statement-level INSERT/UPDATE triggers may also fire; distinguish row-level from statement-level behavior.

### 16.2. Flawed JOIN in UPDATE FROM

If an `UPDATE` joins multiple source rows onto one target row, the trigger records the resulting target state but **cannot fix logic bugs** in the UPDATE itself. Audits answer "what value was written?", not "did the original query update the intended rows with the right formula?".

## 17. Statement Triggers and Transition Tables

PostgreSQL provides **transition relations** so AFTER statement triggers can inspect old/new row sets for certain DML commands. This is an alternative to inserting one audit row per row-trigger call.

Example for UPDATE:

~~~sql
CREATE OR REPLACE FUNCTION pg_temp.lab355_capture_update_set()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $fn$
BEGIN
    INSERT INTO lab355_order_history (
        table_name,
        record_id,
        action,
        old_data,
        new_data,
        actor_hint,
        session_role,
        effective_role,
        transaction_id
    )
    SELECT
        TG_TABLE_NAME,
        n.id,
        'UPDATE',
        to_jsonb(o),
        to_jsonb(n),
        NULLIF(current_setting('app.actor_id', TRUE), ''),
        session_user,
        current_user,
        txid_current()
    FROM before_rows AS o
    JOIN after_rows AS n
        ON n.id = o.id;

    RETURN NULL;
END;
$fn$;

CREATE TRIGGER lab355_update_statement
AFTER UPDATE ON lab355_orders
REFERENCING
    OLD TABLE AS before_rows
    NEW TABLE AS after_rows
FOR EACH STATEMENT
EXECUTE FUNCTION pg_temp.lab355_capture_update_set();
~~~

**Do not enable this alongside the row-level UPDATE trigger from Section 5** unless duplicate logging is intended. This snippet is an **alternative design pattern**, not a mandatory continuation of the lab setup.

### 17.1. Benefits and Limitations

- A single `INSERT ... SELECT` writes multiple audit entries instead of many individual INSERTs.
- PostgreSQL still materializes and maintains transition relations, so actual speedups must be measured.
- `JOIN n.id = o.id` assumes the ID key **is immutable** during the UPDATE. If IDs change, pairing old and new by ID fails or drops rows.
- Transition tables carry restrictions by event, trigger type, partitioning, and PostgreSQL version; check documentation before deploying.

Thus, statement-level triggers are not automatically superior to row-level triggers in every case.

## 18. Timestamps and Event Ordering

A log might involve three different clock functions:

| PostgreSQL | Meaning |
|---|---|
| `transaction_timestamp()` / `CURRENT_TIMESTAMP` | Start time of the current transaction |
| `statement_timestamp()` | Start time of the current statement |
| `clock_timestamp()` | Current wall clock at the moment the function is called |
| `audit_id` identity | Sequence number, not a timestamp |

Our lesson stores `recorded_at TIMESTAMPTZ DEFAULT clock_timestamp()`. If a transaction runs for 30 seconds, its logs can carry distinct timestamps—yet those still are not the COMMIT timestamp.

Example:

~~~text
Transaction A: trigger writes at 10:00, COMMITs at 10:05
Transaction B: trigger writes at 10:01, COMMITs at 10:02
~~~

A logged earlier yet committed later than B. Neither `audit_id` nor `clock_timestamp()` guarantees reliable commit order.

If strict commit order is needed for replay or reconciliation, use a mechanism defined around transactions/LSN/CDC and handle concurrent transactions explicitly.

## 19. Who Performed the Action? Database Role vs. Application User

A Java application typically uses a connection pool where all requests connect under a shared role `app_service`.

~~~text
Application user: employee-17
                    │
                    ▼
             Java API service
                    │
                    ▼
    PostgreSQL connection role: app_service
                    │
                    ▼
      Trigger:
        session_user = app_service
        current_user = app_service (usually)
        app.actor_id = employee-17 (if set)
~~~

### 19.1. current_user and session_user

- `session_user` normally identifies the role that initiated the session.
- `current_user` is the currently active role, which changes via `SET ROLE` or inside `SECURITY DEFINER` functions.
- Neither field automatically knows which web user logged in when all requests share a single DB role.

### 19.2. SET LOCAL app.actor_id

~~~sql
BEGIN;

SET LOCAL app.actor_id = 'employee-17';

UPDATE lab355_orders
SET note = 'Checked'
WHERE id = 101;

ROLLBACK;
~~~

This is useful for correlating requests with logs, though **it can be spoofed** if any untrusted client can execute arbitrary SQL on the connection. Authenticate actors in the service tier, restrict DB access, protect request tokens, and consider independent logs.

### 19.3. SECURITY DEFINER

A `SECURITY DEFINER` function runs with the privileges of its owner. Inside it, `current_user` reflects **the role owning the audit function**, not the role executing the UPDATE or the end user.

When designing production audits with `SECURITY DEFINER`, never treat `current_user` as definitive proof of the end actor. Model login role, effective role, authenticated actor, and controlled request ID clearly.

### 19.4. The Reason for a Change Is Not in OLD/NEW

An UPDATE:

~~~sql
UPDATE lab355_orders SET status = 'PAID' WHERE id = 101;
~~~

does not include "which payment method the user used" or "why the order was approved," unless stored on a business table or passed via trusted context.

Row-change audits should be paired with **application/business event logs** when the goal is explaining business decisions.

## 20. Protecting the Audit Table with Privileges

A user permitted to write to the main table **should not automatically have permission to update or delete history**.

In production, consider:

1. Placing the history table in a separate schema without the same write grants as business tables.
2. Granting the application role needed rights on source tables, with **no direct UPDATE/DELETE** on history.
3. Owning the trigger function by a separate privileged role with INSERT rights on the audit table.
4. Restricting audit reader roles to necessary data with sensitive fields excluded or masked.
5. Monitoring all DBA/admin changes to triggers and schemas.

Conceptual example (roles and schemas must exist and be configured completely):

~~~sql
REVOKE UPDATE, DELETE
ON audit.order_history
FROM app_role;

GRANT SELECT
ON audit.order_history
TO audit_reader;
~~~

This is an illustration, **not a complete privilege setup**: consider `PUBLIC` grants, table ownership, schema `USAGE`, role inheritance, and other roles.

### 20.1. SECURITY DEFINER Must Pin search_path

If a trigger needs elevated privileges to write audits above the application role, consider a `SECURITY DEFINER` function with a trusted owner, pinned `search_path`, and schema-qualified table/function names.

Security attribute template:

~~~sql
CREATE OR REPLACE FUNCTION audit.capture_row()
RETURNS TRIGGER
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = audit, app_schema, pg_temp
AS $fn$
BEGIN
    -- Illustrative template for security attributes;
    -- actual audit body must be implemented separately.
    RETURN NULL;
END;
$fn$;
~~~

Never deploy this empty function as a real audit trigger. In production:

- Never allow untrusted roles to alter the function or create objects in searched schemas.
- Schema-qualify sensitive objects.
- Never build dynamic SQL by concatenating untrusted inputs into table/column names.
- Grant least-privilege rights to the owner and `EXECUTE` permissions.
- Distinguish `current_user` inside `SECURITY DEFINER` from the real actor.

### 20.2. Audits Inside the Same Database Are Not Completely Tamper-Proof

Table owners, DBAs/superusers, or attackers holding broad privileges can replace functions, disable triggers, alter audit tables, or delete logs depending on actual rights.

When strong tamper-evidence is required, ship logs to an **external log store with separated privileges**, appropriate append-only/WORM storage, integrity verification, and configuration-change monitoring. Even a hash chain stored solely inside the same database can be recomputed or rewritten by a fully privileged insider without an external trust anchor.

## 21. Triggers Can Be Disabled or Bypassed

PostgreSQL syntax example:

~~~sql
ALTER TABLE lab355_orders
DISABLE TRIGGER lab355_audit_orders;

-- While disabled, DML on the source table
-- is not logged by this trigger.

ALTER TABLE lab355_orders
ENABLE TRIGGER lab355_audit_orders;
~~~

**This is a risk scenario, not a recommendation to disable triggers.** Never do this in production without monitoring, approval, and historical reconciliation procedures.

Causes to watch for:

- Owners or privileged roles disabling triggers.
- Migrations, restores, or replication altering trigger firing behavior.
- PostgreSQL `session_replication_role` changing which triggers fire based on enabled mode and privileges.
- Newly added tables or partitions missing trigger coverage.
- Operations on other untriggered tables missing from logs.

You can inspect trigger metadata:

~~~sql
SELECT
    tgname,
    tgenabled
FROM pg_trigger
WHERE tgrelid = 'pg_temp.lab355_orders'::REGCLASS
  AND NOT tgisinternal
ORDER BY tgname;
~~~

Monitoring metadata is a useful control layer, though it does not prove every historical change was captured.

## 22. Sensitive Data in JSONB Audits

`to_jsonb(OLD)` and `to_jsonb(NEW)` capture every column. If a table holds personal data, addresses, phone numbers, password hashes, payment tokens, API secrets, or health information, full-row snapshots **duplicate sensitive data** inside the history table.

Example stripping two keys when building a snapshot:

~~~sql
to_jsonb(NEW) - 'payment_token' - 'api_secret'
~~~

Apply the same to `OLD`.

Some systems instead whitelist only approved attributes:

~~~sql
jsonb_build_object(
    'status', NEW.status,
    'amount', NEW.amount
)
~~~

These are illustrative expressions, not a complete masking framework. Designers must define which fields to retain, who may read them, retention periods, and deletion/anonymization/encryption policies.

### 22.1. Retention and Schema Evolution

Keeping full snapshots indefinitely causes unbounded data growth, driving up storage/backup costs and compliance exposure.

When the source table undergoes `ALTER TABLE ADD COLUMN`, newer snapshots contain the new key while older snapshots lack it. History readers must distinguish:

- Column did not exist yet.
- Column existed and was NULL.
- Column was renamed.
- Column was dropped in a later migration.

Consider storing a `schema_version` or migration version to interpret payloads accurately over time.

## 23. Performance and Availability

A row trigger writing dual JSONB snapshots can consume significant resources on high-churn tables.

Costs include:

- Invoking PL/pgSQL per row.
- Serializing OLD/NEW into JSONB.
- Inserting into history and maintaining its indexes.
- WAL, I/O, MVCC, VACUUM, replication, and backups.
- Longer transactions holding locks and resources longer.
- Storage growth requiring partitioning and retention cleanup.

### 23.1. Audit Write Failures Can Break Business Operations

If the trigger function lacks INSERT permission on history, the audit table hits a storage limit, or an audit constraint fails, **the primary data statement fails**, because both share the same transaction.

This enforces a strict "no un-audited changes" invariant, while simultaneously introducing an availability risk. Plan monitoring, capacity alerts, and explicit fail-closed vs. fail-open policies.

### 23.2. Indexing for History Queries

If a production audit table holds millions of rows and frequently answers "history of order 101," consider:

~~~sql
CREATE INDEX lab355_history_lookup
ON lab355_order_history (
    table_name,
    record_id,
    recorded_at DESC
);
~~~

This speeds up reads, yet slows down every audit INSERT. Evaluate against real workloads and consider time-based partitioning, archiving, query limits, and pagination.

### 23.3. When Should You Store Deltas?

If UPDATEs usually change only `status`, snapshotting a wide row with dozens of columns or large text fields is expensive. Storing deltas or business-critical fields lowers cost. In return, reconstructing full row state requires baseline snapshots or schema-versioned interpretation.

## 24. Recursive Triggers and Cascading Effects

A trigger can execute SQL that fires other triggers.

~~~text
UPDATE orders
   └── trigger orders
          └── UPDATE summary
                 └── trigger summary
                        └── INSERT history
~~~

This can be valid logic. However, if table A's trigger updates A back without a stopping condition, it triggers **infinite recursion/loops**, contention, or resource exhaustion errors.

Our lesson's audit function only INSERTs into `lab355_order_history`, which has no trigger updating the source table back, avoiding direct recursion in the example.

Never attach the same audit trigger to **the audit table itself** if the function inserts into it; keep source tables and log target tables clearly separated.

### 24.1. pg_trigger_depth Is Not a Default Cure-All

PostgreSQL provides `pg_trigger_depth()` to inspect trigger nesting depth. However, skipping triggers above a fixed depth can silently drop legitimate changes generated by valid cascading business triggers. Prefer non-recursive designs, clear data flow, and bounded impact.

### 24.2. Foreign Key Cascades

If deleting a parent row triggers `ON DELETE CASCADE` on child rows, child modifications fire triggers on **the child table** where applicable. For complete auditing, attach and verify triggers on every related table, not just parent tables.

## 25. Audits Do Not Replace Backups or Point-in-Time Recovery

History rows with OLD/NEW aid investigations and compensating actions, yet you cannot assume replaying or reversing logs restores a full database cleanly:

- DELETE/TRUNCATE or DDL events may not be fully captured.
- Foreign keys, other triggers, and cross-table invariants affect validity.
- Schemas evolve over time.
- Timestamps and sequences do not guarantee commit order.
- Privileged roles may have edited or purged logs.
- Sensitive fields may be masked or omitted.
- State in external systems is absent from DB history.

**Backups, PITR, WAL archiving, and recovery drills** solve disaster recovery—a separate goal from audit trails.

## 26. Trigger Audits and Related Mechanisms

| Mechanism | Best suited for recording | Pros | Limitations |
|---|---|---|---|
| Trigger + history table | DML row OLD/NEW inside transaction | Close to DB; logs committed changes | Misses SELECT/failures; high privileges can bypass; write overhead |
| CDC (WAL/binlog) | Committed changes from transaction log | Streams downstream cleanly | Requires connectors/replication; often lacks business actor |
| Server audit / pgAudit | Statements and access per config | Can capture reads and failed attempts | Large logs requiring protection/retention; no automatic OLD/NEW snapshots |
| Application audit | Actor, reason, request context | Rich user context | Can miss direct SQL edits |
| Temporal tables | Time-versioned row states | Convenient as-of queries when supported | Does not track SELECTs or business intent |
| Transactional outbox | Events to emit after commit | Binds event record to DB change | Not a full column audit; consumers need retry/idempotency |
| External immutable logs | Trails shipped to isolated storage | Stronger tamper-resistance | Requires transport, verification, and storage management |

### 26.1. CDC

**Change Data Capture** reads transaction logs to capture committed changes without attaching row triggers to every table. However, application actor, update reason, and request ID won't appear in WAL/binlogs unless the application stores or propagates them inside captured data.

CDC also does not log rejected SELECTs or rolled-back attempts.

### 26.2. Server Audit Logs

Database server auditing logs queries or actions at statement level depending on settings. It excels at answering **who tried to read or run which command**, though it does not automatically yield clean OLD/NEW row snapshots like trigger history tables.

### 26.3. Outbox

An outbox stores events like `ORDER_PAID` in a table within the order transaction, and a worker dispatches them to a message broker after commit. It solves **post-commit event publishing**, not full column-by-column order history.

When both history and integration events are needed, combine separate mechanisms, each with clear scope and limits.

## 27. SQL Dialect Differences

| DBMS | DML trigger model | Before/after data | Notes |
|---|---|---|---|
| PostgreSQL | `RETURNS TRIGGER` function + `CREATE TRIGGER` | `OLD`, `NEW`, and `TG_OP` | Row/statement triggers, JSONB, transition tables |
| MySQL / MariaDB | `CREATE TRIGGER ... FOR EACH ROW` | `OLD.column`, `NEW.column` | `BEGIN/END` syntax; transactional engines |
| SQL Server | Statement-level triggers | `inserted`, `deleted` tables | Must process row sets; never assume single row |
| Oracle | Row trigger `FOR EACH ROW` | `:OLD.column`, `:NEW.column` | PL/SQL and mutating-table rules |
| SQLite | Per-row `CREATE TRIGGER` | `OLD.column`, `NEW.column` | No PL/pgSQL like PostgreSQL |

### 27.1. MySQL

Syntax example assuming `orders` and `orders_history` tables already exist:

~~~sql
DELIMITER //

CREATE TRIGGER orders_after_update
AFTER UPDATE ON orders
FOR EACH ROW
BEGIN
    INSERT INTO orders_history(
        order_id,
        old_status,
        new_status
    )
    VALUES (
        OLD.id,
        OLD.status,
        NEW.status
    );
END//

DELIMITER ;
~~~

`DELIMITER` is a MySQL/MariaDB SQL client directive, not universal SQL accepted identically by every JDBC driver. For transactional engines like InnoDB, trigger writes participate in the statement's transaction; verify your exact storage engine.

### 27.2. SQL Server

SQL Server provides logical tables **`inserted`** and **`deleted`**, which can hold **multiple rows** because DML triggers run per statement.

~~~sql
CREATE TRIGGER dbo.orders_after_update
ON dbo.Orders
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.OrdersHistory (
        OrderId,
        OldStatus,
        NewStatus
    )
    SELECT
        i.Id,
        d.Status,
        i.Status
    FROM inserted AS i
    JOIN deleted AS d
        ON d.Id = i.Id;
END;
~~~

Joining on `Id` assumes `Id` does not change; if UPDATE modifies `Id`, design another mapping. SQL Server also offers **system-versioned temporal tables** for time-travel queries, though their goals and constraints differ from a full custom audit trigger.

### 27.3. Oracle

Oracle references row values inside row triggers using `:OLD.column` and `:NEW.column`, differing from PL/pgSQL syntax. DDL behavior, transaction options, and mutating-table restrictions also differ from PostgreSQL.

### 27.4. SQLite

SQLite supports triggers and `OLD`/`NEW`, without PostgreSQL's `LANGUAGE plpgsql` or `RETURNS TRIGGER`. SQLite applications can combine triggers, SQL statements, and application-tier logging according to architecture needs.

## 28. Practice Exercises with Solutions

Exercises use `lab355_orders` and `lab355_order_history` created earlier. Data-modifying exercises should run inside `BEGIN ... ROLLBACK` so subsequent exercises stay accurate. If changes were committed, reset the initial data in your session.

### Exercise 1. Which Snapshots Does INSERT Capture?

**Prompt:** Insert order 105 into a table with an AFTER INSERT trigger. What are OLD and NEW?

**Answer:** `OLD` has no old row; `NEW` holds row 105. The log records action INSERT, `old_data` as SQL NULL, and `new_data` as the JSONB snapshot of order 105.

### Exercise 2. Observing UPDATE

~~~sql
BEGIN;

UPDATE lab355_orders
SET status = 'PAID'
WHERE id = 101;

SELECT
    old_data ->> 'status' AS old_status,
    new_data ->> 'status' AS new_status
FROM lab355_order_history
WHERE record_id = 101;

ROLLBACK;
~~~

**Answer:** before ROLLBACK, we see NEW → PAID. After ROLLBACK, both the source row and this UPDATE's log entry are reverted.

### Exercise 3. Where Does DELETE Get Old Data?

~~~sql
BEGIN;

DELETE FROM lab355_orders
WHERE id = 103;

SELECT action, old_data, new_data
FROM lab355_order_history
WHERE record_id = 103;

ROLLBACK;
~~~

**Answer:** action DELETE, `old_data` contains row 103 before deletion, and `new_data` is SQL NULL.

### Exercise 4. Why Is There No Log When Updating ID 999?

**Answer:** `WHERE id = 999` selects zero rows. With `FOR EACH ROW`, there are no rows to invoke the trigger, even though the UPDATE statement succeeds syntactically.

### Exercise 5. Does a No-Op UPDATE Write a Log?

~~~sql
BEGIN;

UPDATE lab355_orders
SET status = status
WHERE id = 101;

SELECT action, old_data = new_data AS same_data
FROM lab355_order_history
WHERE record_id = 101;

ROLLBACK;
~~~

**Answer:** one UPDATE row appears with `same_data = TRUE`. If only actual changes should be logged, use an UPDATE trigger with `WHEN (OLD IS DISTINCT FROM NEW)` as an alternative configuration.

### Exercise 6. Inserting Three Rows

~~~sql
BEGIN;

INSERT INTO lab355_orders
    (id, customer_id, status, amount)
VALUES
    (201, 1, 'NEW', 10000),
    (202, 2, 'NEW', 20000),
    (203, 3, 'NEW', 30000);

SELECT COUNT(*)
FROM lab355_order_history
WHERE record_id IN (201, 202, 203);

ROLLBACK;
~~~

**Answer:** COUNT equals **3** inside the transaction because three rows were inserted. After ROLLBACK, both source and audit rows are discarded.

### Exercise 7. Zero-Row DELETE?

**Answer:** `DELETE WHERE id = 999` affects 0 rows, producing no row-level DELETE audit. To log who issued the command, use statement or application logging.

### Exercise 8. Two UPDATEs in One Transaction

**Prompt:** Update order 101, update order 104, then roll back. How many new committed audit rows remain?

**Answer:** **0** because rollback reverts both source and history tables. Before rollback, two temporary rows are visible in the same connection.

### Exercise 9. Role of TG_OP

**Answer:** `TG_OP` selects the right branch for INSERT (NEW), UPDATE (OLD+NEW), and DELETE (OLD). Unconditionally accessing OLD on INSERT or NEW on DELETE causes errors.

### Exercise 10. Reading Actor from SET LOCAL

~~~sql
BEGIN;

SET LOCAL app.actor_id = 'user-42';

UPDATE lab355_orders
SET note = 'Checked'
WHERE id = 104;

SELECT actor_hint
FROM lab355_order_history
WHERE record_id = 104;

ROLLBACK;
~~~

**Answer:** returns `user-42`. However, because this value is supplied by the client/application, it **does not independently prove** end-user identity.

### Exercise 11. SQL NULL vs. JSON null

**Prompt:** On INSERT, `old_data` is SQL NULL; inside `new_data`, `"note": null` appears. Do they mean the same thing?

**Answer:** no. One means **no old snapshot exists**, while the other means **a snapshot exists and its `note` column value is NULL**.

### Exercise 12. Tracking SELECT

**Prompt:** Does an `AFTER INSERT/UPDATE/DELETE` trigger log `SELECT * FROM lab355_orders`?

**Answer:** no. Use database access/statement logging or application logging when read auditing is required.

### Exercise 13. TRUNCATE or DELETE?

**Answer:** DELETE fires row DELETE triggers; TRUNCATE does not call row DELETE triggers. You can block TRUNCATE with a `BEFORE TRUNCATE` statement trigger or manage separate archiving.

### Exercise 14. Why Does audit_id Skip Numbers?

**Answer:** identity sequences can allocate IDs inside rolled-back transactions without reclaiming them. Non-contiguous IDs alone do not prove logs were deleted.

### Exercise 15. Audit INSERT Failure

**Prompt:** A valid UPDATE fires a history trigger, and the history INSERT fails due to permissions. Can the UPDATE still commit?

**Answer:** no, if the trigger error is unhandled and both share the same transaction. The statement/transaction fails—providing consistency while posing an availability risk.

### Exercise 16. Who Is current_user Under SECURITY DEFINER?

**Answer:** it can be the trigger function's owner, not the DML caller or web user. Distinguish session role, effective role, and application actor.

### Exercise 17. Sensitive Data

**Prompt:** A table has `payment_token`; what is the risk of `to_jsonb(NEW)`?

**Answer:** the audit stores the token too, expanding data-exposure scope and retention liability. Restrict columns, strip tokens or protect appropriately, and lock down read access to history/backups.

### Exercise 18. Disabled Trigger

**Prompt:** A privileged role disables the audit trigger, runs an UPDATE, and re-enables it. Does the trigger retroactively log that UPDATE?

**Answer:** no. Enforce strict configuration/privilege controls and an independent audit channel if bypass detection is required.

### Exercise 19. Auditing Rolled-Back Transactions

**Prompt:** An organization wants to log rejected UPDATEs, rollbacks, and SELECTs on confidential data. Is a row audit trigger enough?

**Answer:** no. Same-transaction triggers lose rolled-back logs and never see SELECTs. Combine server/database audit logs, application logging, an isolated log store, and proper access policies.

### Exercise 20. Querying History of a Deleted Order

**Prompt:** After a DELETE commits, how do you read `old_data` if the row no longer exists in the source table?

**Answer:** query the history table directly by `record_id`. Never use a mandatory `INNER JOIN` to the source table that would filter out deleted orders' history.

### Exercise 21. Primary Key Changed from 101 to 201

**Answer:** the example function stores `record_id = NEW.id = 201`. Querying solely for 101 will miss logs after the key change. Forbid PK updates or store both `old_id`/`new_id` or a stable key.

### Exercise 22. Choosing Architectural Mechanisms

**Prompt:** A system needs committed order-state history, read access audits on profiles, and event streaming to analytics. Is one trigger enough?

**Answer:** no. Use row audit triggers/history for committed changes, server/application auditing for read access, and CDC/outbox for event streaming—each with its own privileges, retention, retries, and monitoring.

## 29. Checklist Before Deploying Audit Triggers in Production

1. **Goal:** committed change history only, or failed attempts and data reads too?
2. **Scope:** which objects are tracked, including new tables and partitions?
3. **Format:** full-row **OLD/NEW** snapshots or deltas only?
4. **Key stability:** are primary key edits allowed, requiring old/new IDs?
5. **Timestamps:** trigger execution time or COMMIT order?
6. **Actor provenance:** who can set `actor_id`, and is the identity source trusted?
7. **Context:** are correlation IDs and business reasons captured?
8. **Rollback behavior:** is discarding logs on rollback aligned with requirements?
9. **Edge DML:** how should 0-row and no-op UPDATEs be interpreted?
10. **Uncovered actions:** do SELECT, DDL, and TRUNCATE need separate mechanisms?
11. **Bypass controls:** who can `DISABLE TRIGGER` or alter functions?
12. **Privilege separation:** how are read/write/edit/delete permissions on history isolated?
13. **SECURITY DEFINER:** is `search_path` pinned safely if used?
14. **Sensitive fields:** are there columns that must be excluded from snapshots?
15. **Lifecycle:** how are retention, archiving, deletion/anonymization, and backups handled?
16. **Scale:** have bulk UPDATE volumes been benchmarked on representative data?
17. **Interactions:** have trigger recursion, cascades, and other triggers been checked?
18. **Error policy:** should history INSERT failures abort the source DML, or is another design needed?
19. **Indexing:** are there indexes for table/id/time history lookups?
20. **Schema evolution:** should payload `schema_version` be stored?
21. **Recovery:** is auditing clearly separated from backups and point-in-time recovery?
22. **Complements:** are CDC, temporal tables, outbox, pgAudit, or external logs needed?

## 30. Summary

Triggers are a convenient way to automatically record change history for **`INSERT`/`UPDATE`/`DELETE` rows** on configured tables:

~~~text
DML on source table
      │
      ▼
AFTER ROW trigger
      │
      ├── INSERT → NEW
      ├── UPDATE → OLD + NEW
      └── DELETE → OLD
      │
      ▼
Audit table
      │
      ▼
Same transaction
  COMMIT   → data and history are committed together
  ROLLBACK → data and history are discarded together
~~~

Key takeaways:

- **`OLD`, `NEW`, and `TG_OP`** capture row changes, though they do not automatically capture business reasons.
- **AFTER ROW** logs per row, so bulk DML can generate substantial audit entries, storage growth, and WAL overhead.
- **0-row UPDATEs** do not fire row triggers; **no-op UPDATEs reassigning identical values** still can.
- **ROLLBACK removes history written in the same transaction**, so triggers alone cannot track all failed attempts.
- DML triggers **do not track SELECT or DDL**, and **TRUNCATE does not fire row-level DELETE triggers**.
- **Actors passed via custom settings**, `session_user`, or `current_user` do not inherently prove end-user identity; `SECURITY DEFINER` also changes `current_user`.
- An audit table in the same database **is not fully tamper-proof** against privileged users; enforce strict privileges, monitoring, and external log stores when high assurance is required.
- JSONB snapshots are convenient yet carry risks around **sensitive data**, schema evolution, storage size, and performance.
- When stronger guarantees are needed, combine **database audit logging, CDC, temporal tables, application logs, outboxes, and independent log stores** appropriately.

Good audit design starts with **the questions you need to investigate, what must be stored, who is trusted, what limitations are acceptable, and how completeness is verified**, rather than assuming a single trigger automatically captures every change and access.

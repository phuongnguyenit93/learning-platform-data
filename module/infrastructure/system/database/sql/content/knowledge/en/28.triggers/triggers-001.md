# Suitable Problems for Triggers and the Cost of Implicit Logic in SQL

A SQL statement can look very simple:

~~~sql
UPDATE don_hang
SET trang_thai = 'DA_GIAO'
WHERE ma_don = 'DH349-002';
~~~

A reader might think the database only needs to change one column of one row. However, if the `don_hang` table has multiple **triggers**, that UPDATE statement may also automatically: validate state transition rules, update timestamps, write a history record, append an event to an outbox, update summary tables, touch other tables, and acquire additional locks. The SQL sent by the application only shows the **direct effect**; it does not reveal all the operations that will be triggered inside the database.

That is the **two-edged nature of triggers**:

- **Benefit:** enforces logic close to the data, across multiple write paths, within the same transaction boundary when supported by the DBMS mechanism. Triggers are very useful for invariants, metadata, or derived events that **must accompany** a data change.
- **Cost:** introduces **implicit logic** (*hidden/implicit logic*): effects that are hard to see from the calling SQL, extra I/O and CPU, increased locking, more complex debugging, potential recursion, or unexpected DML failures.

This lesson belongs to **Database SQL → Trigger**. We will answer: **When is a trigger the right tool? When are CHECK/FOREIGN KEY/DEFAULT/GENERATED COLUMN, direct SQL, stored procedures, application code, CDC, or asynchronous jobs more suitable? How do we identify and control the cost of implicit logic?**

The primary examples use **PostgreSQL**, followed by comparisons with MySQL/MariaDB, SQL Server, Oracle, and SQLite. The goal is not to write triggers at all costs, but to **design a database that is understandable, measurable, debuggable, and safe to operate**.

## 1. What Is a Trigger, and What Does "Implicit Logic" Mean?

A **trigger** is a block of logic automatically invoked by the database when a **declared event** occurs on the corresponding object or system. For typical DML triggers, the events are:

- `INSERT`: inserting rows;
- `UPDATE`: modifying rows;
- `DELETE`: deleting rows.

Depending on the DBMS, there are also triggers for `TRUNCATE`, DDL, logon, system events, or other contexts.

A simple flow:

~~~mermaid
flowchart TD
    A["Application sends UPDATE don_hang"] --> B["BEFORE trigger\nvalidates / modifies NEW"]
    B --> C["Database executes UPDATE"]
    C --> D["AFTER trigger\nhistory / outbox"]
    D --> E["UPDATE statement succeeds or fails"]
    E --> F{"Transaction"}
    F -->|"COMMIT"| G["Data and trigger changes are committed together"]
    F -->|"ROLLBACK"| H["Data and trigger changes in the transaction are rolled back"]
~~~

**Implicit logic** is not necessarily bad. It means the person writing `UPDATE` **does not see every step** solely from that UPDATE statement itself. When reading a DML statement, you must remember that the schema may contain triggers, foreign key cascades, generated columns, and other constraints.

### 1.1. A Trigger Is Not a Directly Called Stored Procedure

Stored procedures are typically invoked intentionally:

~~~sql
CALL xac_nhan_don(101);
~~~

Triggers run automatically when an event occurs:

~~~sql
UPDATE don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE id = 101;
-- If the table has associated triggers, they may execute automatically.
~~~

In PostgreSQL, a trigger usually executes a **trigger function** with return type `trigger`, which users **do not call via SELECT like a regular function**. The database invokes it in the event context, providing `NEW`, `OLD`, `TG_OP`, and context variables.

### 1.2. A Trigger Does Not Automatically Mean "Runs in the Background"

A common misconception is that an AFTER trigger runs after the transaction has committed. With **standard PostgreSQL AFTER triggers**, the logic still executes as part of transaction processing, **not as an automatic asynchronous job after COMMIT**. If a trigger executes an INSERT into another table, both changes can commit together or roll back together.

The name **AFTER** here means after the associated data operation in the trigger firing sequence, **not** after the transaction has durably succeeded. The exact ordering of triggers, constraint checks, and deferred triggers depends on the DBMS.

## 2. Decision Framework Before Creating a Trigger

Do not start with "Can we write a trigger?"—start with the **nature of the rule**:

| Question | If the answer is "yes" | Way of thinking |
| --- | --- | --- |
| Must the rule always hold even if data is written from multiple applications? | Yes | Prefer constraints; consider a trigger if constraints cannot express it |
| Does the rule only check a single column/row with a static expression? | Yes | `NOT NULL`, `CHECK`, data types, and `DEFAULT` are usually simpler |
| Is the rule a relationship between rows via keys? | Yes | `UNIQUE`, `PRIMARY KEY`, and `FOREIGN KEY` first |
| Need to record history in the same transaction as the source change? | Yes | An AFTER trigger may fit, but audit design and permissions are required |
| Need to emit messages to external systems after COMMIT? | Yes | Transactional outbox + worker/CDC; **do not send emails directly from a trigger** |
| Need to modify `NEW` before writing the row? | Yes | A BEFORE row trigger may fit |
| Need to process large batches of rows? | Yes | Set-based SQL, statement triggers/transition tables, or batch jobs are usually more efficient than row triggers |
| Is the logic long-running, dependent on external APIs, and needing independent retries? | Yes | Usually let the application or a separate job handle it |
| Must the logic be easy to discover in business call sites? | Yes | An explicit stored procedure or service may be better |
| Is write frequency very high on a hot table? | Yes | Carefully evaluate I/O, locks, WAL, replication, and trigger impact |

### 2.1. Problems That Are Generally a Reasonable Fit

- **Database-level auditing:** recording who/what/when/changes into a history table within the same transaction.
- **Maintaining metadata:** updating modified timestamps, versions, or derived values when no better declarative mechanism exists.
- **Guarding state transitions:** for example, preventing a delivered order from reverting to "new", if the rule truly must be enforced across all update paths.
- **Transactional outbox:** creating an event record in the same transaction so a worker publishes it **after commit**.
- **Enforcing a complex rule that cannot be expressed with pure constraints**, provided a concurrency-safe design is in place.
- **Synchronizing small auxiliary structures** within a scope proven correct and fast enough, such as a simple reporting table; evaluate whether batch queries/aggregations can replace it.

### 2.2. Problems That Are Generally Not Suitable

- Sending emails, SMS, making HTTP calls, or waiting on APIs directly inside a trigger.
- Executing complex logic taking seconds or minutes per row.
- Using triggers to hide entire business workflows that should be explicit calls.
- Using triggers in place of simple constraints.
- Recomputing large totals by querying the entire child table **for every single row** without considering write load.
- Relying on triggers to "patch" poor foreign key or permission design.
- Assuming a trigger can strictly control every write path—including bulk loads, replication, TRUNCATE, DDL, and out-of-band DB edits—without checking engine/version semantics.

**Selection criterion:** does the rule **need to be tightly bound to the data change**, is the blast radius **small and predictable**, and are its cost and operation **observable**?

## 3. PostgreSQL Practice Dataset

The examples use schema `bai349` in a **test database**. Appropriate `CREATE SCHEMA`/`CREATE TABLE` privileges are required. Only run this in an environment where you are permitted to create and modify data.

~~~sql
CREATE SCHEMA bai349;

CREATE TABLE bai349.don_hang (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_don TEXT NOT NULL UNIQUE,
    to_chuc_id INTEGER NOT NULL,
    ten_khach TEXT NOT NULL,
    trang_thai TEXT NOT NULL DEFAULT 'MOI'
        CHECK (trang_thai IN (
            'MOI', 'DA_XAC_NHAN', 'DA_GIAO', 'DA_HUY'
        )),
    tong_tien NUMERIC(12,2) NOT NULL
        CHECK (tong_tien >= 0),
    tao_luc TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    cap_nhat_luc TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE bai349.san_pham (
    id INTEGER PRIMARY KEY,
    ten TEXT NOT NULL,
    gia_hien_tai NUMERIC(12,2) NOT NULL
        CHECK (gia_hien_tai >= 0),
    ton_kho INTEGER NOT NULL CHECK (ton_kho >= 0)
);

CREATE TABLE bai349.chi_tiet_don (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    don_hang_id BIGINT NOT NULL
        REFERENCES bai349.don_hang(id),
    san_pham_id INTEGER NOT NULL
        REFERENCES bai349.san_pham(id),
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    don_gia NUMERIC(12,2) NOT NULL CHECK (don_gia >= 0)
);

CREATE INDEX idx_chi_tiet_don_don_id
ON bai349.chi_tiet_don (don_hang_id);

INSERT INTO bai349.don_hang
    (ma_don, to_chuc_id, ten_khach, trang_thai, tong_tien)
VALUES
    ('DH349-001', 10, 'An',   'MOI',           250000),
    ('DH349-002', 10, 'Binh', 'DA_XAC_NHAN',   650000),
    ('DH349-003', 10, 'Chi',  'DA_GIAO',       450000),
    ('DH349-004', 20, 'Dung', 'MOI',           310000);

INSERT INTO bai349.san_pham
    (id, ten, gia_hien_tai, ton_kho)
VALUES
    (1, 'Notebook', 50000, 100),
    (2, 'Pen',      20000, 200),
    (3, 'Backpack', 250000, 20);

SELECT id, ma_don, to_chuc_id, trang_thai, tong_tien
FROM bai349.don_hang
ORDER BY ma_don;
~~~

Order codes `DH349-001` through `DH349-004` serve as **human-readable business keys** in the examples. The `id` column is database-generated; do not assume IDs always start at 1 in every environment.

**Cleanup after practice:** after verifying the schema belongs only to this lesson and is safe to remove, you can use:

~~~sql
-- ONLY for the demo schema on a test database:
-- DROP SCHEMA bai349 CASCADE;
~~~

`DROP SCHEMA ... CASCADE` is destructive; do not run it if the schema contains real objects outside this exercise.

## 4. BEFORE, AFTER, INSTEAD OF: What Does Trigger Timing Mean?

In PostgreSQL, triggers can be declared at different timings:

| Type | Common purpose | Things to note |
| --- | --- | --- |
| `BEFORE INSERT/UPDATE/DELETE` on a table | Validate or modify the row before the operation | BEFORE ROW can alter `NEW` or skip the row via its return value |
| `AFTER INSERT/UPDATE/DELETE` | Audit, outbox, side effects that need the data change step to have occurred | Still inside the transaction; can cause the statement to fail |
| `INSTEAD OF` on a suitable view | Replace DML behavior on a view with custom logic | Different semantics from table triggers |
| `BEFORE/AFTER ... FOR EACH STATEMENT` | Execute once per SQL statement | Does not automatically have per-row `NEW`/`OLD`; can use transition tables where supported |
| Deferred constraint trigger | Check conditions at an appropriate deferred point | Has specific syntax and limitations; not a regular AFTER trigger |

### 4.1. FOR EACH ROW vs. FOR EACH STATEMENT

~~~sql
CREATE TRIGGER trg_vi_du_row
AFTER UPDATE ON mot_bang
FOR EACH ROW
EXECUTE FUNCTION mot_trigger_function();

CREATE TRIGGER trg_vi_du_statement
AFTER UPDATE ON mot_bang
FOR EACH STATEMENT
EXECUTE FUNCTION mot_trigger_function();
~~~

This is a **syntax template** and cannot be executed directly because the example objects do not exist.

If an UPDATE modifies **10,000 rows**:

- A row trigger can fire **10,000 times**.
- A standard statement trigger fires **once for the UPDATE statement**, even if the UPDATE affects 0 rows.
- A statement trigger does not automatically know all the changed IDs; an appropriate mechanism such as **transition tables** in PostgreSQL is needed.

### 4.2. NEW, OLD, and TG_OP

In a PostgreSQL PL/pgSQL trigger function:

- `NEW`: the new row for INSERT/UPDATE in a row-level trigger.
- `OLD`: the old row for UPDATE/DELETE in a row-level trigger.
- `TG_OP`: name of the firing operation, e.g., `INSERT`, `UPDATE`, `DELETE`.
- `TG_TABLE_SCHEMA` and `TG_TABLE_NAME`: metadata of the triggering object.
- `TG_WHEN` and `TG_LEVEL`: timing and firing level in context.

In `BEFORE INSERT/UPDATE FOR EACH ROW`, the function usually does **RETURN NEW** to proceed with the potentially modified row. In `BEFORE DELETE`, it usually does **RETURN OLD** to proceed with the deletion. Returning `RETURN NULL` in BEFORE ROW can cause the operation on that row to be **silently skipped**, creating behavior changes not visible in the DML.

For AFTER ROW and STATEMENT triggers, PostgreSQL **ignores the return value** of the trigger function; by convention, write `RETURN NULL`.

## 5. Suitable Problem 1: Automatically Recording the Updated Timestamp

The `bai349.don_hang` table already has a `cap_nhat_luc` column. If multiple applications edit orders, we want the update timestamp to be managed centrally inside the database.

### 5.1. BEFORE UPDATE Trigger

~~~sql
CREATE FUNCTION bai349.fn_set_cap_nhat_luc()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF (
        NEW.ma_don,
        NEW.to_chuc_id,
        NEW.ten_khach,
        NEW.trang_thai,
        NEW.tong_tien
    ) IS DISTINCT FROM (
        OLD.ma_don,
        OLD.to_chuc_id,
        OLD.ten_khach,
        OLD.trang_thai,
        OLD.tong_tien
    ) THEN
        NEW.cap_nhat_luc := statement_timestamp();
    END IF;

    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_set_cap_nhat_luc
BEFORE UPDATE ON bai349.don_hang
FOR EACH ROW
EXECUTE FUNCTION bai349.fn_set_cap_nhat_luc();
~~~

How it works:

1. When updating a row, the database calls the function **before writing the new row**.
2. The function only updates `cap_nhat_luc` if the **listed business columns** actually changed.
3. `RETURN NEW` allows the UPDATE to proceed.
4. `statement_timestamp()` reflects the start time of the current statement in PostgreSQL; it is not a strictly unique or monotonic global clock across all operations.

Test it:

~~~sql
BEGIN;

SELECT ma_don, cap_nhat_luc
FROM bai349.don_hang
WHERE ma_don = 'DH349-001';

UPDATE bai349.don_hang
SET tong_tien = tong_tien + 10000
WHERE ma_don = 'DH349-001';

SELECT ma_don, tong_tien, cap_nhat_luc
FROM bai349.don_hang
WHERE ma_don = 'DH349-001';

ROLLBACK;
~~~

This is a **reasonable use of a trigger** because multiple update paths need to enforce a small, uniform metadata rule.

### 5.2. Costs and Blind Spots Even in a Simple Trigger

- Every updated row invokes the function once.
- PostgreSQL may still produce a new row version for the UPDATE even if business values did not change; the trigger does not make a no-op UPDATE free.
- `cap_nhat_luc` should not be used as an "exact absolute version key" for optimistic locking if two operations fall within the same timestamp resolution.
- If an application needs to control timestamps for historical data imports, a trigger that **unconditionally overwrites** them may not be appropriate.
- If a new column is added to the table without being added to the comparison list, the trigger above **will not treat changes to that column as business changes**; this is a maintenance burden.

### 5.3. When DEFAULT or a Generated Value Is Enough

`DEFAULT CURRENT_TIMESTAMP` only assigns a value on INSERT when none is supplied; it **does not automatically update the timestamp on UPDATE** in PostgreSQL. Therefore, a BEFORE UPDATE trigger can make sense.

However, if the requirement is a value **always computed from columns of the same row via an allowed expression**, consider a **generated column** instead of creating a trigger just to replicate a formula. Generated columns have varying scopes and limitations depending on the DBMS.

## 6. Suitable Problem 2: Enforcing Business State Transitions

`CHECK (trang_thai IN (...))` restricts the **set of valid statuses**, but **cannot see the OLD value** to know whether a transition like `MOI → DA_GIAO` is allowed.

Suppose the state transition rules are:

| Old status | Allowed new statuses |
| --- | --- |
| `MOI` | `DA_XAC_NHAN`, `DA_HUY` |
| `DA_XAC_NHAN` | `DA_GIAO`, `DA_HUY` |
| `DA_GIAO` | No further transitions |
| `DA_HUY` | No further transitions |
| Status unchanged | Allowed |

### 6.1. BEFORE UPDATE Guard

~~~sql
CREATE FUNCTION bai349.fn_kiem_tra_chuyen_trang_thai()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.trang_thai IS NOT DISTINCT FROM OLD.trang_thai THEN
        RETURN NEW;
    END IF;

    IF (
        OLD.trang_thai = 'MOI'
        AND NEW.trang_thai IN ('DA_XAC_NHAN', 'DA_HUY')
    ) OR (
        OLD.trang_thai = 'DA_XAC_NHAN'
        AND NEW.trang_thai IN ('DA_GIAO', 'DA_HUY')
    ) THEN
        RETURN NEW;
    END IF;

    RAISE EXCEPTION
        'Invalid status transition: % -> % (order %)',
        OLD.trang_thai, NEW.trang_thai, OLD.ma_don;
END;
$$;

CREATE TRIGGER trg_kiem_tra_chuyen_trang_thai
BEFORE UPDATE OF trang_thai ON bai349.don_hang
FOR EACH ROW
EXECUTE FUNCTION bai349.fn_kiem_tra_chuyen_trang_thai();
~~~

A valid update:

~~~sql
BEGIN;

UPDATE bai349.don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE ma_don = 'DH349-001';

SELECT ma_don, trang_thai
FROM bai349.don_hang
WHERE ma_don = 'DH349-001';

ROLLBACK;
~~~

An **intentionally failing** update:

~~~sql
-- Run separately on a test database:
-- UPDATE bai349.don_hang
-- SET trang_thai = 'MOI'
-- WHERE ma_don = 'DH349-003';
--
-- Because DH349-003 is initially DA_GIAO, the trigger rejects it.
~~~

### 6.2. Why Might a Trigger Fit Here?

The rule requires **comparing OLD and NEW of the same row**. If the database is written to by multiple programs, a database-level guard protects all regular UPDATE paths rather than relying on every application to remember to check.

However, triggers should not **replace all validation**. Applications still need to check authorization for confirming/delivering orders, present clear error messages, and may expose procedures like `xac_nhan_don` or `giao_don` as explicit business APIs.

### 6.3. Limitations When Rules Span Multiple Rows

If the rule is "total ordered quantity must not exceed available stock," naively running `SELECT SUM(...)` inside a trigger can be **unsafe when two concurrent transactions** both see the stock before each other's updates.

Additional design is required:

- Lock the shared rows/resources properly;
- Use atomic conditional DML, e.g., `UPDATE san_pham SET ton_kho = ton_kho - :n WHERE id=:id AND ton_kho >= :n RETURNING ...`;
- Use database constraints where expressible;
- Apply appropriate isolation levels/retries;
- Follow a consistent lock ordering rule to reduce deadlocks.

**A trigger does not automatically guarantee serializability or eliminate race conditions** just because it runs inside the database.

## 7. Suitable Problem 3: Auditing Data Changes Within the Same Transaction

When an order changes status or amount, we want evidence of **before/after values**. An AFTER row trigger can write to a history table whenever the source table receives regular INSERT, UPDATE, or DELETE operations.

### 7.1. Creating the Audit Table

~~~sql
CREATE TABLE bai349.lich_su_don (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_don TEXT NOT NULL,
    thao_tac TEXT NOT NULL
        CHECK (thao_tac IN ('INSERT', 'UPDATE', 'DELETE')),
    truoc JSONB,
    sau JSONB,
    nguoi_thuc_thi TEXT NOT NULL,
    thay_doi_luc TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_lich_su_don_ma_luc
ON bai349.lich_su_don (ma_don, thay_doi_luc DESC, id DESC);
~~~

### 7.2. AFTER ROW Trigger Function

~~~sql
CREATE FUNCTION bai349.fn_audit_don_hang()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    v_ma_don TEXT;
    v_truoc JSONB;
    v_sau JSONB;
BEGIN
    IF TG_OP = 'INSERT' THEN
        v_ma_don := NEW.ma_don;
        v_truoc := NULL;
        v_sau := to_jsonb(NEW);

    ELSIF TG_OP = 'UPDATE' THEN
        v_ma_don := NEW.ma_don;
        v_truoc := to_jsonb(OLD);
        v_sau := to_jsonb(NEW);

    ELSIF TG_OP = 'DELETE' THEN
        v_ma_don := OLD.ma_don;
        v_truoc := to_jsonb(OLD);
        v_sau := NULL;
    END IF;

    INSERT INTO bai349.lich_su_don
        (ma_don, thao_tac, truoc, sau,
         nguoi_thuc_thi, thay_doi_luc)
    VALUES
        (v_ma_don, TG_OP, v_truoc, v_sau,
         CURRENT_USER, clock_timestamp());

    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_audit_don_hang
AFTER INSERT OR UPDATE OR DELETE
ON bai349.don_hang
FOR EACH ROW
EXECUTE FUNCTION bai349.fn_audit_don_hang();
~~~

The trigger was created **after** the four initial demo rows, so those rows **have no prior INSERT history**. Triggers do not retroactively audit data that existed before they were enabled.

Test it:

~~~sql
BEGIN;

UPDATE bai349.don_hang
SET tong_tien = tong_tien + 5000
WHERE ma_don = 'DH349-001';

SELECT
    id, ma_don, thao_tac,
    truoc->>'tong_tien' AS tong_truoc,
    sau->>'tong_tien' AS tong_sau,
    nguoi_thuc_thi, thay_doi_luc
FROM bai349.lich_su_don
WHERE ma_don = 'DH349-001'
ORDER BY id DESC;

ROLLBACK;
~~~

Inside the transaction, a corresponding audit row appears. After `ROLLBACK`, **both the order UPDATE and the history INSERT are discarded**.

### 7.3. Strengths of Audit Triggers

- Applies across multiple standard DML paths without requiring every endpoint to manually INSERT history.
- Can capture **before/after** states within the same transaction.
- An audit write failure can block the source operation, if the policy is "do not allow changes unless they can be audited."
- History resides in the same DB, making it easy to JOIN by key and query over time.

### 7.4. Costs and Limitations of the Audit Example

Using `to_jsonb(OLD/NEW)` illustrates the concept, but it is **not a default production policy**:

1. **Sensitive data:** snapshots may include names, addresses, tokens, or unneeded fields. You should **explicitly list audited fields**, mask/encrypt data appropriately, and set retention policies.
2. **Storage growth:** every UPDATE writes an additional history row, plus indexes, WAL, backups, and replication.
3. **No-op UPDATEs:** a statement like `SET tong_tien=tong_tien` can still fire row audits even though business values did not change.
4. **Permissions:** `CURRENT_USER` is usually a **database role**, not necessarily the end user's identity. You need an authenticated actor identity passed securely from the application, never trusting arbitrary user input.
5. **Tamper risk:** users with privileges to modify/delete the audit table or disable triggers can undermine audit integrity. Tamper-resistant auditing requires strict permissions, immutable/tamper-evident logs, backups, and independent channels.
6. **Transaction boundaries:** a rolled-back transaction **will not produce a durable audit row**, which is right for auditing **committed changes**, but does not capture **failed update attempts**.
7. **Special write paths:** TRUNCATE, replication, bulk loads, or administrative operations have different trigger semantics; verify actual coverage.

### 7.5. When You Need to Audit "Who Tried to Do What, Including Failures"

A rolled-back transaction also discards its audit row. If compliance requires recording **rejected attempts**, you cannot rely solely on a transactionally coupled audit table as shown above. You may need **access/statement/audit logging at the database server level or an independent system**, with clear security and integrity policies.

## 8. Suitable Problem 4: Transactional Outbox, Not Sending Emails in Triggers

Suppose when an order transitions to `DA_GIAO`, the system must emit an event so another service updates shipping status. If the trigger **calls an API directly**:

~~~text
UPDATE order → Trigger calls HTTP → API returns success
                 ↓
              SQL transaction later executes ROLLBACK
~~~

the external system may have already received the notification, while the database **did not commit** the change. If HTTP is slow, the transaction holds resources/locks for too long. If HTTP times out after the receiver processed it, duplicate events may be emitted.

### 8.1. The Outbox Table

A better approach is for the trigger to **write an event row within the same database transaction**, while a worker sends it **after the outbox row has committed**.

~~~sql
CREATE TABLE bai349.outbox_su_kien (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    khoa_su_kien TEXT NOT NULL UNIQUE,
    loai_su_kien TEXT NOT NULL,
    ma_don TEXT NOT NULL,
    payload JSONB NOT NULL,
    tao_luc TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,
    gui_luc TIMESTAMPTZ
);

CREATE INDEX idx_outbox_chua_gui
ON bai349.outbox_su_kien (id)
WHERE gui_luc IS NULL;
~~~

### 8.2. AFTER UPDATE Trigger for the "Delivered" Event

~~~sql
CREATE FUNCTION bai349.fn_ghi_outbox_da_giao()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO bai349.outbox_su_kien
        (khoa_su_kien, loai_su_kien, ma_don, payload)
    VALUES (
        'DON_DA_GIAO:' || NEW.ma_don,
        'DON_DA_GIAO',
        NEW.ma_don,
        jsonb_build_object(
            'ma_don', NEW.ma_don,
            'to_chuc_id', NEW.to_chuc_id,
            'trang_thai', NEW.trang_thai
        )
    )
    ON CONFLICT (khoa_su_kien) DO NOTHING;

    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_outbox_don_da_giao
AFTER UPDATE OF trang_thai
ON bai349.don_hang
FOR EACH ROW
WHEN (
    OLD.trang_thai IS DISTINCT FROM NEW.trang_thai
    AND NEW.trang_thai = 'DA_GIAO'
)
EXECUTE FUNCTION bai349.fn_ghi_outbox_da_giao();
~~~

The trigger only creates **outbox data**. It does not publish messages, make network calls, or COMMIT inside the trigger.

Test on a confirmed order:

~~~sql
BEGIN;

UPDATE bai349.don_hang
SET trang_thai = 'DA_GIAO'
WHERE ma_don = 'DH349-002';

SELECT id, khoa_su_kien, loai_su_kien, payload
FROM bai349.outbox_su_kien
WHERE ma_don = 'DH349-002'
ORDER BY id;

ROLLBACK;
~~~

While the transaction is open, the outbox row appears alongside the DA_GIAO status. After ROLLBACK, **both are discarded**. On COMMIT, another worker can read the committed event and dispatch it.

### 8.3. Why Is This a Reasonable Use of a Trigger?

The "order just transitioned to DA_GIAO" event is a **mandatory consequence of the state change** and must be recorded **in the same transaction**. A trigger helps ensure regular update paths do not forget to create the outbox row.

However, sometimes it is better for a **stored procedure or service to explicitly write both the order and the outbox** if all write paths are standardized through one controlled API. A trigger is not strictly required to implement the transactional outbox pattern.

### 8.4. An Outbox Does Not Automatically Guarantee Exactly-Once Delivery

The example uses key `DON_DA_GIAO:ma_don` to limit duplicate event creation under a specific rule. However:

- The worker may send successfully and crash before marking `gui_luc` → re-sends.
- The receiving system may receive duplicates.
- If a business workflow allows multiple transitions to DA_GIAO after returns/redeliveries, keying the event by **ma_don** is no longer accurate; you need to key by **event id or version**.
- Workers need retry/backoff, idempotent consumers, dead-letter queues, or policy-based status checks.
- Do not "mark as sent first, then send later" if doing so would drop events when a worker crashes.

**Transactional outbox typically provides at-least-once delivery**, giving better DB consistency while still requiring **deduplication and ordering** to be handled.

## 9. Potentially Suitable Problem: Statement-Level Logging with Transition Tables

A row trigger executes **once per row**. For an INSERT adding thousands of order line items, if the goal is merely to log **total rows and total quantity of a statement**, inserting one log row per item would be wasteful.

PostgreSQL supports **transition tables** in appropriate AFTER triggers, allowing inspection of the set of rows inserted/updated/deleted by the statement.

### 9.1. Creating the Line-Item Batch Log Table

~~~sql
CREATE TABLE bai349.nhat_ky_lenh_chi_tiet (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_dong INTEGER NOT NULL,
    tong_so_luong BIGINT NOT NULL,
    ghi_luc TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP
);
~~~

### 9.2. AFTER INSERT FOR EACH STATEMENT

~~~sql
CREATE FUNCTION bai349.fn_ghi_lo_chi_tiet()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO bai349.nhat_ky_lenh_chi_tiet
        (so_dong, tong_so_luong, ghi_luc)
    SELECT
        COUNT(*)::INTEGER,
        COALESCE(SUM(so_luong), 0)::BIGINT,
        statement_timestamp()
    FROM chi_tiet_moi
    HAVING COUNT(*) > 0;

    RETURN NULL;
END;
$$;

CREATE TRIGGER trg_ghi_lo_chi_tiet
AFTER INSERT ON bai349.chi_tiet_don
REFERENCING NEW TABLE AS chi_tiet_moi
FOR EACH STATEMENT
EXECUTE FUNCTION bai349.fn_ghi_lo_chi_tiet();
~~~

### 9.3. Testing an INSERT Adding Two Line Items

~~~sql
BEGIN;

INSERT INTO bai349.chi_tiet_don
    (don_hang_id, san_pham_id, so_luong, don_gia)
SELECT
    d.id,
    p.id,
    x.so_luong,
    p.gia_hien_tai
FROM (
    VALUES
        ('DH349-001', 1, 2),
        ('DH349-001', 2, 3)
) AS x(ma_don, san_pham_id, so_luong)
JOIN bai349.don_hang AS d
  ON d.ma_don = x.ma_don
JOIN bai349.san_pham AS p
  ON p.id = x.san_pham_id;

SELECT id, so_dong, tong_so_luong
FROM bai349.nhat_ky_lenh_chi_tiet
ORDER BY id DESC;

ROLLBACK;
~~~

In a clean run, **one INSERT statement of two rows** produces **one log row**: `so_dong = 2` and `tong_so_luong = 5`. If executed as two separate INSERT statements instead, the statement trigger would record two log rows.

### 9.4. Details About Transition Tables

- In PostgreSQL, they are declared with `REFERENCING NEW TABLE AS ...` or `OLD TABLE AS ...` on supported **AFTER** triggers.
- Not all combinations of events, tables, trigger types, or `UPDATE OF col` syntax can be arbitrarily combined with transition tables.
- A statement trigger still fires even when an INSERT affects **0 rows**; the example uses `HAVING COUNT(*) > 0` to avoid inserting an empty log row.
- A transition table represents the row set scoped to a **specific event/statement** per PostgreSQL semantics. It is not a persistent table you can query after the transaction.
- If row-by-row auditing is required, a summary table with counts alone **does not replace** per-row OLD/NEW auditing.

**Performance perspective:** replacing N row-trigger inserts with **one aggregated statement-level insert** can reduce overhead, though not every row-level rule translates easily into a statement trigger.

## 10. Hidden Cost 1: Write Amplification

One DML statement can generate far more physical writes than the caller expects.

For example, a valid status UPDATE on a single order:

~~~sql
UPDATE bai349.don_hang
SET trang_thai = 'DA_GIAO'
WHERE ma_don = 'DH349-002';
~~~

With the demo triggers created above:

1. The BEFORE status guard checks OLD/NEW.
2. The BEFORE metadata function may update `cap_nhat_luc`.
3. The database updates the row in `don_hang` and its related indexes.
4. The AFTER audit function INSERTs a row into `lich_su_don`.
5. The AFTER outbox function INSERTs a row into `outbox_su_kien` on transition to DA_GIAO.
6. Indexes on the history and outbox tables must be updated.
7. WAL, buffers, locks, and replication all bear the cost of those extra modifications.

**One logical UPDATE can lead to multiple row writes.** If a batch modifies 100,000 orders, auditing can add 100,000 rows; the outbox can add up to 100,000 rows for the corresponding event. This is **write amplification**, which is invisible from the calling SQL alone.

### 10.1. Mental Accounting Table

| Component | When 1 order changes DA_XAC_NHAN → DA_GIAO | When 10,000 orders change |
| --- | ---: | ---: |
| Source rows updated | 1 | 10,000 |
| BEFORE status guard | 1 invocation | 10,000 invocations |
| BEFORE updated timestamp | 1 invocation | 10,000 invocations |
| AFTER audit | 1 invocation + 1 audit row | 10,000 invocations + 10,000 audit rows |
| AFTER outbox | 1 invocation + up to 1 event row | 10,000 invocations + up to 10,000 event rows |
| Index maintenance | Per affected index | Scales with write volume |
| WAL/redo/undo | Yes | Can increase substantially |

These numbers only illustrate the **logical scale of operations in the demo design**, not fixed execution times or WAL byte counts. If many rows fail conditions, are skipped by triggers, or are rolled back by the transaction, actual numbers differ.

### 10.2. "Hidden Costs" Still Live Inside Transaction Latency

In PostgreSQL, synchronous triggers normally run inside the same statement/transaction. If a trigger performs 300 ms of work, the caller usually experiences that slowdown on the DML statement or transaction. Triggers **do not magically offload work to the background** simply because they aren't written in the UPDATE statement's source code.

## 11. Hidden Cost 2: N+1 and Full Re-Aggregation on Every Row

A dangerous pattern is: whenever an order line item is inserted, a trigger **re-scans all line items of that order** to recompute the total and update the parent order.

Pseudo-SQL:

~~~sql
-- PSEUDOCODE illustrating an anti-pattern, not a complete function:
-- AFTER INSERT FOR EACH ROW ON chi_tiet_don
--   UPDATE don_hang
--   SET tong_tien = (
--       SELECT COALESCE(SUM(so_luong * don_gia), 0)
--       FROM chi_tiet_don
--       WHERE don_hang_id = NEW.don_hang_id
--   )
--   WHERE id = NEW.don_hang_id;
~~~

If 100 line items for the same order are inserted in one statement, the row trigger can run 100 times and repeatedly re-aggregate the related line items. As more rows are added, cost can escalate sharply and cause contention on the same parent order row.

### 11.1. Even "Delta Updates" Require Concurrency Design

A variation is adding the delta:

~~~sql
-- Conceptual pattern for INSERT of a line item:
-- UPDATE don_hang
-- SET tong_tien = tong_tien + NEW.so_luong * NEW.don_gia
-- WHERE id = NEW.don_hang_id;
~~~

This avoids re-summing everything, but several cases must be handled:

- Updating a line item's unit price or quantity: the delta is **NEW − OLD**.
- Deleting a line item: must subtract OLD.
- Updating a line item to move it from order A to order B: must adjust **both orders**.
- Other triggers also updating total amount risk double-counting/subtracting.
- Updating multiple orders in different lock orders can cause deadlocks.
- Two concurrent transactions adding items to the same order contend on the same summary row; you must understand isolation/locking and protect invariants.
- If someone edits `tong_tien` directly, derived data can drift.
- Periodic reconciliation of summary tables against line-item sources is required if denormalization is accepted.

### 11.2. Alternative Options

| Option | Pros | Cons |
| --- | --- | --- |
| `SELECT SUM(...) GROUP BY don_hang_id` on demand | No derived value stored | Read queries can be expensive on large datasets |
| View for totals | Clear, reusable logic | Still incurs aggregation cost |
| Materialized view / batch summary table | Fast reads, batched cost | Refresh lag and consistency contract |
| Row-level delta trigger | Totals are near real-time | Hot-row locks, many UPDATE/DELETE edge cases |
| Statement trigger with transition table | Can batch changes per statement | More complex and not always applicable |
| Stored procedure updating items + total in one transaction | Explicit business flow | Must ensure all write paths go through the procedure |

**There is no universally right choice.** Design around read/write frequency, consistency requirements, and testability.

## 12. Hidden Cost 3: Locks and Deadlocks

A trigger can cause a transaction to acquire extra locks **outside the table the caller is modifying**.

Example:

~~~text
Transaction A:
  UPDATE don_hang(id=1)                  -- locks order 1
  Trigger UPDATE tong_ket                -- wants to lock org 10 summary

Transaction B:
  UPDATE tong_ket org 10                 -- locks org 10 summary
  Trigger/app UPDATE don_hang(id=1)      -- wants to lock order 1
~~~

Both transactions can wait on each other's locks and create a **deadlock**. The DBMS may detect it and abort one transaction, but the application still must roll back and retry appropriately.

### 12.1. Lock Footprint Can Exceed What the SQL Shows

A statement:

~~~sql
UPDATE bai349.don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE ma_don = 'DH349-001';
~~~

may require:

- Locking the `don_hang` row;
- Locking rows/tables inserted or updated by triggers;
- Checking foreign key, unique, and index constraints;
- Writing WAL/redo/undo;
- Waiting on other transactions for resources the application wouldn't anticipate from the UPDATE statement alone.

Triggers do not create deadlocks on their own, but they **expand the lock dependency graph**.

### 12.2. Ways to Reduce Risk

- Keep triggers short and ensure queries are properly indexed.
- Avoid updating **hot** summary rows on every minor operation.
- Maintain a consistent lock acquisition order across write paths.
- Never make network calls or sleep inside a transaction.
- Use timeouts, monitor lock waits, and inspect deadlock logs.
- Retry retryable errors across the **entire transaction**, with backoff and idempotency.
- Consider moving statistics that don't require instant accuracy to batch jobs or CDC.

Never resolve deadlocks by casually disabling triggers in production.

## 13. Hidden Cost 4: Recursive Triggers and Cascading Chains

If a trigger updates **the very table that fired it**, an endless loop can occur:

~~~text
UPDATE don_hang
 → AFTER UPDATE trigger
    → UPDATE don_hang
       → AFTER UPDATE trigger
          → UPDATE don_hang
             → ...
~~~

Anti-pattern example:

~~~sql
-- DO NOT run:
-- CREATE FUNCTION bai349.fn_loi_de_quy()
-- RETURNS trigger LANGUAGE plpgsql AS $$
-- BEGIN
--     UPDATE bai349.don_hang
--     SET cap_nhat_luc = CURRENT_TIMESTAMP
--     WHERE id = NEW.id;
--     RETURN NULL;
-- END;
-- $$;
--
-- CREATE TRIGGER trg_de_quy
-- AFTER UPDATE ON bai349.don_hang
-- FOR EACH ROW EXECUTE FUNCTION bai349.fn_loi_de_quy();
~~~

### 13.1. A Better Solution for updated_at

Instead of an AFTER UPDATE running another UPDATE on the **same row**, use **BEFORE UPDATE** and modify it directly:

~~~sql
NEW.cap_nhat_luc := statement_timestamp();
RETURN NEW;
~~~

The change happens in the NEW record of the same UPDATE operation, avoiding an extra UPDATE that triggers a new chain.

### 13.2. Guards and WHEN Clauses to Curb Unnecessary Firing

The outbox trigger example includes:

~~~sql
WHEN (
    OLD.trang_thai IS DISTINCT FROM NEW.trang_thai
    AND NEW.trang_thai = 'DA_GIAO'
)
~~~

As a result, an UPDATE that doesn't change the status **will not invoke the outbox function**. Evaluating `WHEN` still has a small cost, but it is far lighter than executing an outbox INSERT on every UPDATE.

For guard triggers, rely on old/new state conditions or **genuinely derived columns** rather than updating the same table and suppressing recursion with a hidden flag.

### 13.3. pg_trigger_depth() Is Not a Universal Cure

PostgreSQL provides `pg_trigger_depth()`, which reports the current trigger nesting depth. Some codebases use it as a condition to "run only at depth 1." However, **skipping triggers by depth** can accidentally bypass business checks when valid DML is issued from another trigger.

If the mechanism requires "no circular updates," design **one-way** dependencies, modify NEW in BEFORE triggers, write clear WHEN conditions, or move the logic into an explicit procedure. Only use depth guards after thoroughly analyzing the entire call chain.

## 14. Hidden Cost 5: Trigger Ordering and Subtle Dependencies

When multiple triggers are declared on the same table/event, execution order can affect the outcome.

In PostgreSQL, **triggers of the same kind on the same event fire in alphabetical order by trigger name** according to DBMS rules. However, designing business logic around someone naming triggers "a_", "b_" to orchestrate a multi-step pipeline is **fragile**.

### 14.1. Interaction Between BEFORE Triggers

If there are two BEFORE UPDATE triggers:

1. Trigger A normalizes `NEW.trang_thai`.
2. Trigger B validates the status transition based on OLD/NEW.

B will see the NEW value already modified by A under that firing order. Renaming a trigger or adding a new one can alter how data gets evaluated.

**Recommendation:** if steps must be tightly coordinated, consider merging them into one function with explicit ordering, or using a procedure/service. Do not split a business workflow into several small triggers that implicitly rely on naming order.

### 14.2. AFTER Triggers and Data Modified by BEFORE Triggers

An AFTER ROW audit trigger usually sees row values after BEFORE triggers have run; if a BEFORE trigger updates a timestamp, the audit log records the new timestamp too. This is helpful, though it can cause more differing fields between OLD and NEW snapshots than expected.

### 14.3. Do Not Assume Trigger Ordering Is Identical Across DBMSs

SQL Server, MySQL, Oracle, and SQLite have different mechanisms and constraints for specifying trigger ordering. Some support declaring first/last or FOLLOWS/PRECEDES, while others follow their own rules. Do not port designs dependent on PostgreSQL trigger ordering to another DBMS without re-evaluating.

## 15. How Much Logic Can One Multi-Row UPDATE Trigger?

Example:

~~~sql
UPDATE bai349.don_hang
SET tong_tien = tong_tien * 1.05
WHERE to_chuc_id = 10;
~~~

If organization 10 has 3 orders, three row-level BEFORE updated_at triggers and three AFTER audit triggers may run. If the table has 100,000 orders for that organization, each corresponding trigger may run **100,000 times**.

### 15.1. Avoid Writing Triggers as If Only One Row Exists

Some DBMSs provide row-level NEW/OLD directly; others use `inserted/deleted` transition tables representing **multiple rows**. Handling multi-row DML correctly is mandatory.

### 15.2. When an UPDATE Affects 0 Rows

In PostgreSQL, a **FOR EACH STATEMENT** trigger can still fire even when the SQL statement modifies zero rows; a **FOR EACH ROW** trigger will not run because no rows were affected.

If a statement trigger has side effects such as logging "processed 100 orders," it must **count the actual row set** or check conditions rather than assuming the statement affected rows simply because it ran.

### 15.3. Warning About DELETE vs. TRUNCATE

In PostgreSQL:

~~~sql
DELETE FROM bai349.don_hang
WHERE ma_don = 'DH349-004';
~~~

is DML DELETE and fires the corresponding DELETE triggers.

Whereas:

~~~sql
-- Do not run on the practice table due to foreign key references:
-- TRUNCATE TABLE bai349.don_hang;
~~~

is **TRUNCATE**, not a "bulk DELETE" in terms of trigger events. PostgreSQL has separate statement-level TRUNCATE triggers, but **row-level DELETE triggers are not invoked per row by TRUNCATE**. Therefore, per-row DELETE auditing may **fail to capture** a TRUNCATE executed by an administrator.

This is why you must verify all data-modification paths and privileged operations when auditing is a strict requirement.

## 16. Bulk Loads, COPY, Cascades, Partitions, and Replication

Triggers can be affected by write paths that look different from regular application INSERT/UPDATE statements.

### 16.1. COPY Does Not Mean Triggers Are Disabled

In PostgreSQL, standard `COPY FROM` performs inserts through the mechanism that fires applicable triggers and constraints. Thus, loading millions of rows can incur substantial trigger overhead even though the SQL is a single COPY command.

Never assume "bulk load = triggers skipped" without verifying the exact load mechanism, permissions, and DBMS behavior.

### 16.2. Foreign Key Cascades

A DELETE/UPDATE on a parent table can propagate changes to child tables via `ON DELETE CASCADE` or `ON UPDATE CASCADE`. Those changes can invoke triggers on the child table according to DBMS rules.

For instance, deleting **one parent row** can trigger many DELETEs in child tables, plus child audit triggers. Hence, the cost of a SQL statement **does not depend solely on the number of rows matching WHERE on the parent table**.

### 16.3. Partitioned Tables

With partitioned tables, how triggers are created/cloned onto partitions, how rows move across partitions, and how statement/row triggers behave depend on PostgreSQL version details. Do not assume a trigger defined on a parent table automatically behaves identically across all partition operations.

### 16.4. Logical Replication and Replica Roles

In PostgreSQL, user triggers follow specific firing rules when changes are applied by logical replication on a subscriber, governed by trigger configuration and replication role. **Do not assume audit/outbox triggers on a subscriber behave identically to the publisher.**

In physical replication, WAL replay is not a stream of new application DML statements re-running row triggers operation by operation. When designing events and audits, you must define **which node is the source of truth for firing triggers**.

### 16.5. Do Not Disable Triggers to Bypass Constraints

Capabilities like `ALTER TABLE ... DISABLE TRIGGER` or replication-role settings affect both data integrity and auditing. These are sensitive administrative actions, not "quick optimizations" to avoid errors. After disabling triggers for controlled maintenance, a reconciliation and data validation process is required per organizational policy.

## 17. When Declarative Constraints Are Better Than Triggers

Before creating a validation trigger, ask yourself: **can a simple constraint express this rule?**

### 17.1. NOT NULL, CHECK, and DEFAULT

~~~sql
CREATE TABLE bai349.yeu_cau_mau (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_luong INTEGER NOT NULL CHECK (so_luong > 0),
    trang_thai TEXT NOT NULL DEFAULT 'MOI'
        CHECK (trang_thai IN ('MOI', 'DA_XU_LY'))
);
~~~

There is no need for a BEFORE INSERT trigger just to default status to MOI or reject `so_luong <= 0`. Constraints and DEFAULTs are clearer in the schema, easier to read, and enforced directly by the engine with proper semantics.

### 17.2. UNIQUE and FOREIGN KEY

~~~sql
CREATE TABLE bai349.ma_dinh_danh_mau (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma TEXT NOT NULL UNIQUE
);
~~~

If the rule is "codes must not be duplicated," a **UNIQUE constraint** is far better than a trigger:

~~~text
BEFORE INSERT:
  SELECT COUNT(*) FROM bang WHERE ma=NEW.ma
  If COUNT>0 then block
~~~

Checking uniqueness manually via SELECT can **race** when two concurrent transactions both observe no existing code. A UNIQUE index/constraint is built by the DBMS to enforce uniqueness safely under concurrency.

For parent–child relationships, prefer `FOREIGN KEY`; do not write manual triggers to check "whether the parent ID exists" if a constraint can express it.

### 17.3. Generated Columns

If a column is a pure function of other columns in the same row, such as `thanh_tien = so_luong * don_gia`, DBMSs provide generated columns under supported versions and conditions. Writing BEFORE INSERT/UPDATE triggers just to recompute formulas adds unnecessary maintenance overhead.

Not every sum computed across **multiple child rows** can be placed into a generated column; that is a separate class of problem.

## 18. When Direct SQL or Stored Procedures Are Better Than Triggers

Suppose "confirm order" includes:

1. Checking permissions and status.
2. Checking inventory.
3. Deducting stock.
4. Recording the order status.
5. Writing an outbox event.
6. Completing the transaction.

This is a **multi-step business workflow** with ordering and multiple failure modes. Hiding all of it inside a trigger on `UPDATE don_hang SET trang_thai='DA_XAC_NHAN'` makes it difficult for callers to realize everything critical that is happening.

### 18.1. Explicit Pattern

~~~sql
-- Conceptual PostgreSQL pattern, not a complete transaction:
BEGIN;

UPDATE bai349.san_pham
SET ton_kho = ton_kho - 2
WHERE id = 1
  AND ton_kho >= 2
RETURNING id, ton_kho;

-- The application/procedure MUST check the number of RETURNING rows.
-- Proceed only if the inventory invariant holds.

UPDATE bai349.don_hang
SET trang_thai = 'DA_XAC_NHAN'
WHERE ma_don = 'DH349-001'
  AND trang_thai = 'MOI'
RETURNING id, trang_thai;

-- Check actual row counts and other conditions.
-- ROLLBACK if any required step fails.
ROLLBACK;
~~~

The example uses ROLLBACK to leave the demo unchanged. A procedure or service can explicitly orchestrate each step, classify errors, verify row counts, and COMMIT intentionally. Triggers can still supplement **small, consistent, mandatory** audit/outbox tasks.

### 18.2. Clear Division of Responsibilities

- **Constraints:** protect simple invariants and relational integrity.
- **Direct SQL / procedures / services:** execute intentional, multi-step workflows.
- **Triggers:** enforce mandatory logic bound closely to table operations that is hard to guarantee across multiple write paths.
- **Workers / outbox / CDC:** interact with external systems, handle slow tasks, and manage retries.
- **Reports / materialized views:** compute aggregates and analytical queries where lag is acceptable to the business.

You do not need to force **one single tool across the entire system**.

## 19. Do Triggers Keep Data Synchronized with External Systems?

Not automatically. If a trigger writes directly to another database via an external mechanism, or calls HTTP/SMTP, nothing guarantees both systems will COMMIT or ROLLBACK together unless a true distributed transaction protocol is designed and supported by all participants.

### 19.1. Three Easily Confused Event States

| State | Meaning |
| --- | --- |
| Trigger has executed | Trigger logic ran in the statement/transaction context |
| Transaction has COMMITted | Database changes in the transaction are durable |
| Consumer has processed the event | Another system received and successfully processed it under its own contract |

These three states are **not identical**.

### 19.2. Failure Scenario

~~~text
UPDATE order
 → Trigger INSERTs outbox
 → Database COMMITs
 → Worker sends message
 → Consumer receives message
 → Worker crashes before marking as sent
 → Worker sends again
~~~

No outbox data is lost, but **duplicate delivery** can occur. Consumers need idempotency and event identifiers. A trigger is one piece of a reliable eventing pipeline, **not the entire system**.

## 20. Trigger Security and Execution Privileges

Triggers run at the DB layer and can access tables beyond what the direct DML reveals. This is useful for encapsulation, but also creates a **security surface**.

### 20.1. PostgreSQL SECURITY DEFINER Trigger Functions

A trigger function can be declared to execute with the privileges of its definer under appropriate conditions. This enables writing audit logs even when the caller lacks direct write access to the audit table, but requires careful review:

- Which tables does the function owner have access to?
- Is a safe `search_path` pinned?
- Does the function use dynamic SQL or unprotected schema objects?
- Which DB identity does `CURRENT_USER` reflect when running under definer rights?
- Can callers spoof actor or tenant metadata?
- Which roles hold `ALTER TABLE` or `DISABLE TRIGGER` privileges?
- How does row-level security apply inside the routine context?

Do not grant trigger creation/modification, function creation, or audit modification rights to ordinary application roles unnecessarily.

### 20.2. Attributing End Users in Audits

A connection pool may use a single shared DB role for thousands of users. In that case, `CURRENT_USER` is just the service role and **does not identify the real end user**.

If the application passes an actor ID via a session variable or parameter, you must protect the trustworthiness of that source and the connection lifecycle; never let users supply an arbitrary string and treat the audit log as tamper-proof evidence.

### 20.3. SQL Injection Is Still Possible

A trigger function using dynamic SQL by directly concatenating input into table names or values can introduce SQL injection. Prefer static SQL; when dynamic SQL is unavoidable, quote identifiers via `format('%I', ...)` and bind values with `USING` per PL/pgSQL syntax.

Storing SQL inside a database trigger does not automatically make it safe.

## 21. Observing Triggers: Don't Just EXPLAIN the Main SQL

One challenge with implicit logic is that you cannot optimize what you **don't know is running**.

### 21.1. Listing Existing Triggers on a PostgreSQL Table

~~~sql
SELECT
    t.tgname AS ten_trigger,
    t.tgenabled AS trang_thai_bat,
    pg_get_triggerdef(t.oid, true) AS dinh_nghia
FROM pg_trigger AS t
WHERE t.tgrelid = 'bai349.don_hang'::regclass
  AND NOT t.tgisinternal
ORDER BY t.tgname;
~~~

`pg_trigger` is a system catalog. `NOT t.tgisinternal` filters out internal system-generated triggers from the list. `tgenabled` should be interpreted according to PostgreSQL's documented states; do not assume every non-default state simply means "completely disabled."

You can inspect the trigger function body via administration tools or the `pg_proc` system catalog, given appropriate privileges.

### 21.2. EXPLAIN ANALYZE on an UPDATE

~~~sql
BEGIN;

EXPLAIN (ANALYZE, BUFFERS)
UPDATE bai349.don_hang
SET tong_tien = tong_tien + 1000
WHERE ma_don = 'DH349-001';

ROLLBACK;
~~~

**Critically important:** `EXPLAIN ANALYZE` **actually executes** the UPDATE statement. It can run triggers, create audit rows, advance sequences, and call functions with side effects. Wrapping it in ROLLBACK on a test database reverts transactional data changes, **but does not guarantee undoing external side effects**.

In PostgreSQL, DML plan output may include timing lines like:

~~~text
Trigger trg_audit_don_hang: time=... calls=...
Trigger trg_set_cap_nhat_luc: time=... calls=...
~~~

This is a **pattern that can appear**, not a fixed measurement from this lesson. Depending on context, plans or formatting may vary.

### 21.3. Measuring Total Time Alone Is Not Enough

You should observe:

- End-to-end statement and transaction duration;
- Number of row-trigger invocations;
- Time spent per trigger/function;
- Number of row writes to secondary tables;
- WAL volume and buffer reads/writes;
- Lock waits, deadlocks, and hot-row contention;
- Audit/outbox table sizes and index growth rates;
- Replication lag;
- Number of events pending for workers;
- Trigger error, retry, and timeout rates.

If 1 million orders are inserted per day, audit rows can also grow by 1 million per day. Retention, backups, and storage costs must be planned upfront.

### 21.4. Function Statistics and Logs

PostgreSQL offers mechanisms such as `pg_stat_user_functions` when `track_functions` is configured appropriately, `pg_stat_statements` with the proper extension/privileges, statement/lock logging, and other monitoring tools.

However, queries executed inside PL/pgSQL may be aggregated or recorded differently depending on the tool and configuration; do not assume an application-level SQL dashboard automatically exposes every query triggered inside functions.

## 22. Testing Triggers Across Transactions and Multi-Row Operations

Triggers are part of the **data contract**, so both success and failure paths must be tested.

### 22.1. Rollback Tests for Audit/Outbox

~~~sql
BEGIN;

UPDATE bai349.don_hang
SET trang_thai = 'DA_GIAO'
WHERE ma_don = 'DH349-002';

SELECT COUNT(*) AS so_audit
FROM bai349.lich_su_don
WHERE ma_don = 'DH349-002';

SELECT COUNT(*) AS so_outbox
FROM bai349.outbox_su_kien
WHERE ma_don = 'DH349-002';

ROLLBACK;
~~~

Inside the transaction, rows inserted by triggers are visible; after ROLLBACK, all transactional changes are reverted.

**Do not only test after a successful UPDATE; test after ROLLBACK, after constraint errors, and after retries.**

### 22.2. Multi-Row Tests

~~~sql
BEGIN;

UPDATE bai349.don_hang
SET tong_tien = tong_tien + 1000
WHERE to_chuc_id = 10;

SELECT ma_don, thao_tac, COUNT(*) AS so_ban_audit
FROM bai349.lich_su_don
GROUP BY ma_don, thao_tac
ORDER BY ma_don, thao_tac;

ROLLBACK;
~~~

If committed logs from earlier exercises exist, counts in this example include prior logs; accurate testing requires **isolating test data** or recording baselines before the statement.

### 22.3. Testing No-Op UPDATEs

~~~sql
BEGIN;

UPDATE bai349.don_hang
SET tong_tien = tong_tien
WHERE ma_don = 'DH349-001';

SELECT id, thao_tac
FROM bai349.lich_su_don
WHERE ma_don = 'DH349-001'
ORDER BY id DESC;

ROLLBACK;
~~~

The sample audit row trigger **can still write an UPDATE history entry**, because the UPDATE statement touched the row even though the business value didn't change. If you only want to audit real changes, add appropriate OLD/NEW comparisons, accounting for metadata columns and NULLs.

### 22.4. Testing Whether Trigger Errors Abort Statements

A trigger can call `RAISE EXCEPTION` when data violates a rule. The error puts the PostgreSQL statement and transaction into an aborted state; the application must roll back properly.

Do not silently swallow critical errors in a trigger and `RETURN NEW` as though the data were valid. For mandatory audit triggers, an audit write failure should typically fail the source operation according to the contract.

### 22.5. Testing Concurrent Sessions

Two sessions concurrently changing statuses or modifying auxiliary tables must be tested for:

- Competing lock paths;
- Varying lock orders;
- Timeouts, deadlocks, and retries;
- Consistency of aggregates/stock;
- Idempotency when workers dispatch outbox events;
- Actual DBMS transaction isolation behavior.

**A single-session test does not prove a trigger is correct under concurrency.**

## 23. Why Do Triggers Make Debugging Harder?

Errors can surface in unexpected places:

~~~text
Application:
  UPDATE don_hang SET trang_thai='DA_XAC_NHAN' ...

Database:
  BEFORE trigger validates status
  AFTER trigger writes audit
  AFTER trigger updates summary table
  Summary table violates UNIQUE or CHECK
  → Entire UPDATE fails
~~~

From the application's perspective, the error happens on a simple UPDATE, yet the root cause lies inside a **trigger or secondary table**.

### 23.1. A Systematic Debugging Process

1. Capture the **DML statement and parameters** causing the error, without exposing sensitive data.
2. Identify the DBMS, version, isolation level, and transaction boundaries.
3. List **the table's triggers** as well as triggers on secondary tables that might fire downstream.
4. Read the trigger definitions and trigger functions.
5. Determine which tables, columns, indexes, and constraints are modified implicitly.
6. Reproduce on test data that can be rolled back.
7. Safely use EXPLAIN/ANALYZE, and monitor lock waits and trigger execution counts.
8. Fix logic where the **business rule belongs**; do not patch the application to mask the error.
9. Add regression tests for single-row, multi-row, 0-row, rollback, and concurrency scenarios.
10. Reconcile historical data if a trigger bug existed in production.

### 23.2. Versioning and Schema Changes

A trigger function references columns like `trang_thai`. When a migration renames or alters the column type, the function can fail at runtime if not updated and tested. Schema changes must therefore be deployed together with trigger versions and dependent objects.

Triggers also affect backfills: a massive UPDATE can fire audits/outbox events for **millions of historical rows**, even when the goal was only to populate a technical column. Migration/backfill plans must explicitly account for these side effects.

## 24. Comparing PostgreSQL and MySQL/MariaDB

MySQL supports DML triggers with `BEFORE/AFTER INSERT/UPDATE/DELETE` syntax, but its execution model differs from PostgreSQL.

### 24.1. MySQL Row Trigger

MySQL example, assuming `don_hang` already has the corresponding columns:

~~~sql
-- In the MySQL CLI, DELIMITER is a client-side command for entering
-- multi-statement blocks; it is not a server SQL keyword.
DELIMITER $$

CREATE TRIGGER trg_don_hang_cap_nhat_luc
BEFORE UPDATE ON don_hang
FOR EACH ROW
BEGIN
    IF NOT (NEW.trang_thai <=> OLD.trang_thai)
       OR NOT (NEW.tong_tien <=> OLD.tong_tien) THEN
        SET NEW.cap_nhat_luc = CURRENT_TIMESTAMP;
    END IF;
END$$

DELIMITER ;
~~~

`<=>` is MySQL's **NULL-safe equality operator**, avoiding `UNKNOWN` when comparing two NULLs. `FOR EACH ROW` is the primary granularity of MySQL DML triggers; MySQL does not have statement-level DML trigger syntax equivalent to PostgreSQL's `FOR EACH STATEMENT` in standard usage.

### 24.2. Do Not Copy PostgreSQL Trigger Functions to MySQL

PostgreSQL:

~~~sql
CREATE FUNCTION ... RETURNS trigger LANGUAGE plpgsql ...;
CREATE TRIGGER ... EXECUTE FUNCTION ...;
~~~

MySQL:

~~~sql
CREATE TRIGGER ...
BEFORE/AFTER UPDATE ON ...
FOR EACH ROW
BEGIN
   -- Stored program body valid for MySQL.
END;
~~~

MySQL does not use `RETURNS trigger LANGUAGE plpgsql`. MySQL also imposes restrictions on a trigger modifying **the same table already being used by the triggering statement**, transaction control, and other operations.

### 24.3. Engine and Rollback Behavior

With InnoDB transactional tables, operations inside triggers generally participate in the DML transaction. However, if a non-transactional storage engine is used, you cannot rely on rollback semantics like PostgreSQL/InnoDB. Never generalize that "MySQL triggers roll back everything across every engine."

### 24.4. Row-Level Overhead

Because MySQL triggers typically run **per row**, an UPDATE of 100,000 rows can invoke the trigger 100,000 times. With audit or outbox tables, carefully evaluate write overhead and hot-table contention.

## 25. SQL Server: inserted and deleted Are Sets of Rows

SQL Server supports `AFTER` and `INSTEAD OF` DML triggers; it does not have a direct PL/pgSQL `BEFORE ROW` model like PostgreSQL. Crucially, **`inserted` and `deleted` are logical tables holding multiple rows**, not single-row NEW/OLD variables.

### 25.1. Set-Based Audit for UPDATE

SQL Server example (assuming the corresponding tables exist):

~~~sql
CREATE OR ALTER TRIGGER dbo.trg_AuditDonHang
ON dbo.DonHang
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.LichSuDonHang
        (DonHangId, TrangThaiTruoc, TrangThaiSau,
         ThoiDiem)
    SELECT
        i.Id,
        d.TrangThai,
        i.TrangThai,
        SYSUTCDATETIME()
    FROM inserted AS i
    JOIN deleted AS d
      ON d.Id = i.Id
    WHERE
        i.TrangThai <> d.TrangThai
        OR (i.TrangThai IS NULL AND d.TrangThai IS NOT NULL)
        OR (i.TrangThai IS NOT NULL AND d.TrangThai IS NULL);
END;
~~~

This is T-SQL syntax and will not run verbatim on PostgreSQL. The example uses explicit NULL comparisons for clarity; SQL Server versions supporting `IS DISTINCT FROM` can write this more concisely.

If an UPDATE affects 500 rows, `inserted` and `deleted` can contain **500 rows** respectively. Never write:

~~~sql
-- T-SQL anti-pattern:
-- SELECT @Id = Id FROM inserted;
-- UPDATE ... WHERE Id = @Id;
~~~

and assume `inserted` always contains exactly one row. Scalar assignment like that processes **only an arbitrary single ID** from a multi-row set, causing missing audits or corrupted data.

### 25.2. SQL Server Triggers Do Not Run After COMMIT

Standard SQL Server AFTER triggers still execute within the transaction and can abort the DML statement. They are not post-commit workers.

Features such as Service Broker, CDC, SQL Server Audit, or Change Tracking serve different purposes; choose based on auditing, integration, latency, and observability requirements.

### 25.3. Trigger Ordering and Recursion

SQL Server provides configuration for recursion/nested triggers and allows limited trigger ordering adjustments, but PostgreSQL rules around `TG_OP`, `NEW`, and `OLD` do not translate directly to T-SQL.

## 26. Oracle: Row Triggers, Statement Triggers, and Compound Triggers

Oracle PL/SQL supports row-level and statement-level triggers, as well as **compound triggers** where appropriate.

### 26.1. Oracle Row Trigger

~~~sql
CREATE OR REPLACE TRIGGER trg_don_hang_cap_nhat
BEFORE UPDATE ON don_hang
FOR EACH ROW
BEGIN
    :NEW.cap_nhat_luc := SYSTIMESTAMP;
END;
/
~~~

This Oracle pattern assumes the corresponding table exists. In Oracle, row values are referenced via `:NEW` and `:OLD` in row triggers; `/` is the block execution terminator in Oracle clients like SQL*Plus/SQLcl, not PostgreSQL syntax.

### 26.2. Mutating Tables

A classic Oracle issue is the **mutating-table error** such as `ORA-04091` when a row-level trigger queries or modifies the table currently undergoing mutation in disallowed contexts.

This underscores that "a trigger runs inside the DB" does not mean it is allowed to read/write any table in any manner. You must design within the engine's semantics.

### 26.3. Compound Triggers Can Consolidate Logic

Oracle compound triggers can use phases like BEFORE STATEMENT, BEFORE EACH ROW, AFTER EACH ROW, and AFTER STATEMENT to accumulate state per statement in supported contexts. They can help address set-based requirements or avoid problematic row-trigger designs.

However, compound triggers do not make multi-row rules **concurrency-safe** on their own; locking, isolation, and business invariants must still be addressed.

### 26.4. Autonomous Transactions Are Not the Default Audit Solution

Oracle offers autonomous transactions for specialized needs. If a trigger uses an autonomous transaction to write audit logs, the audit row can **commit independently** even when the source transaction rolls back. That can be right for logging "attempted actions," but wrong for auditing "committed data changes."

Do not enable autonomous transactions just to "make sure logs are saved" without clarifying audit requirements and consistency impacts.

## 27. SQLite: Triggers on Tables/Views and RAISE

SQLite supports `CREATE TRIGGER` for DML; execution is generally **per row**, without a standard statement-level trigger equivalent to PostgreSQL.

### 27.1. SQLite AFTER UPDATE Audit

~~~sql
-- SQLite; assumes don_hang and lich_su_don already exist:
CREATE TRIGGER trg_don_hang_audit
AFTER UPDATE ON don_hang
FOR EACH ROW
WHEN OLD.trang_thai IS NOT NEW.trang_thai
BEGIN
    INSERT INTO lich_su_don
        (don_hang_id, trang_thai_truoc, trang_thai_sau)
    VALUES
        (NEW.id, OLD.trang_thai, NEW.trang_thai);
END;
~~~

In SQLite, `IS NOT` has NULL-safe inequality semantics suitable for this example; it is not an operator that can be copied verbatim to every DBMS.

### 27.2. BEFORE UPDATE and NEW

SQLite has important caveats regarding BEFORE trigger behavior, particularly when a trigger modifies or deletes the row currently being operated on. Do not assume you can directly assign `NEW.cap_nhat_luc := ...` as in PostgreSQL or Oracle. Maintaining `updated_at` may require a different design, such as an AFTER trigger with guards and recursion settings, or explicit updates in the application.

### 27.3. RAISE in Triggers

SQLite provides `RAISE(ABORT, 'message')` and other variants inside triggers to reject operations when conditions fail:

~~~sql
-- Conceptual SQLite pattern:
CREATE TRIGGER trg_khong_quay_lai_moi
BEFORE UPDATE OF trang_thai ON don_hang
FOR EACH ROW
WHEN OLD.trang_thai = 'DA_GIAO'
 AND NEW.trang_thai <> OLD.trang_thai
BEGIN
    SELECT RAISE(ABORT, 'Delivered order cannot change status');
END;
~~~

In real usage, check the SQLite version and the conflict resolution/rollback behavior of each RAISE form.

### 27.4. SQLite Is Not a Mini PostgreSQL

SQLite trigger bodies have distinct syntactic constraints and execution rules; applications typically own transactions. Do not assume `LANGUAGE plpgsql` trigger functions, transition tables, or PostgreSQL-style statement-level triggers exist.

## 28. Trigger Comparison Table Across Dialects

| Topic | PostgreSQL | MySQL/MariaDB | SQL Server | Oracle | SQLite |
| --- | --- | --- | --- | --- | --- |
| Basic DML triggers | BEFORE/AFTER/INSTEAD OF (view) | BEFORE/AFTER | AFTER/INSTEAD OF | BEFORE/AFTER/INSTEAD OF and specialized types | BEFORE/AFTER/INSTEAD OF (view) |
| FOR EACH ROW | Yes | Yes | Set-based logic on inserted/deleted; not PG's ROW model | Yes | Yes |
| FOR EACH STATEMENT | Yes | No equivalent standard syntax | Once per statement; inserted/deleted are sets | Yes | No standard equivalent model |
| Old/new rows | `OLD`/`NEW` | `OLD`/`NEW` | `deleted`/`inserted` | `:OLD`/`:NEW` | `OLD`/`NEW` |
| Code body | Trigger function (PL/pgSQL, etc.) | Trigger stored program body | T-SQL trigger body | PL/SQL | SQL statements in trigger |
| Transition tables | `REFERENCING OLD/NEW TABLE` where supported | Not like PG | `inserted/deleted` are built-in logical tables | Compound triggers/collections by design | Not like PG |
| Transactional audit | Yes | With suitable transactional engines | Yes | Yes; autonomous is a special exception | Per SQLite transaction |
| Notable risks | Row overhead, recursive DML, trigger order, replication | Row overhead, self-update/engine limits | Assuming inserted has only one row | Mutating table, autonomous transactions | BEFORE semantics and recursive triggers |

All systems require distinguishing **events, firing granularity, transaction scope, and concurrency**. Never port trigger code verbatim from one DBMS to another just because they share `CREATE TRIGGER`.

## 29. Common Mistakes

| Mistake | Why it is dangerous | How to address it |
| --- | --- | --- |
| "AFTER trigger means it runs after COMMIT." | Most DBMSs execute it inside the transaction. | Distinguish DML timing from commit. |
| "A single-row UPDATE only writes one row." | Audits/outbox/summaries and indexes create extra writes. | Map side effects; measure write amplification. |
| "Triggers are always fast because they're inside the DB." | They still consume real CPU, I/O, locks, and WAL. | Use EXPLAIN/monitoring; keep logic minimal. |
| "Multi-row DML only needs a single ID variable." | SQL Server inserted/deleted hold multiple rows; PG row triggers run multiple times. | Use set-based logic or proper row-level handling. |
| "Use a trigger to enforce UNIQUE instead of a constraint." | Checking via SELECT can race. | Use a UNIQUE constraint/index. |
| "COUNT/SUM in a row trigger is always concurrency-safe." | Causes race conditions and hot-row contention. | Use proper locking/isolation or other aggregation patterns. |
| "Send HTTP calls in a trigger to guarantee delivery." | External side effects don't roll back and hold transactions open. | Transactional outbox + worker. |
| "Audit triggers capture rolled-back attempts too." | Audit rows in the same transaction also roll back. | Separate attempt-auditing if needed. |
| "CURRENT_USER is the end customer." | Connection pools use a shared DB role. | Pass authenticated actor context. |
| "Full-row JSON auditing is always reasonable." | Captures PII, increases storage cost, complicates retention. | Record only needed fields; manage access/retention. |
| "Row triggers automatically avoid recursion." | Triggers updating the same table can loop infinitely. | Use BEFORE to modify NEW, or one-way design. |
| "pg_trigger_depth() always solves recursion." | May skip valid business triggers invoked indirectly. | Use explicit logic guards and clear dependencies. |
| "Trigger names don't matter." | Some DBMSs order execution by name/configuration. | Avoid relying on implicit ordering. |
| "COPY/bulk loads definitely skip triggers." | Semantics depend on DBMS; PostgreSQL COPY FROM fires applicable triggers. | Verify actual write paths. |
| "TRUNCATE is equivalent to deleting every row." | Row DELETE triggers do not cover TRUNCATE. | Set separate permissions/triggers for TRUNCATE. |
| "Triggers run identically on logical subscribers and publishers." | Replica-role/replication semantics differ. | Define the event source of truth. |
| "Catch all trigger errors and RETURN NEW." | Can bypass invariants and leave corrupt state. | Classify errors; let critical failures propagate. |
| "Disabling triggers for fast imports is always safe." | Can lose audits and break invariants. | Use controlled import and reconciliation procedures. |
| "Triggers can replace access control." | Definer rights/dynamic SQL can open vulnerabilities. | Apply least privilege; validate tenant and search_path. |
| "Testing a single-row INSERT is enough." | Multi-row UPDATEs, rollbacks, and concurrency behave differently. | Test multi-row, 0-row, rollback, retry, and DDL. |
| "Triggers are always the best place for workflows." | Can hide important multi-step processes. | Use explicit procedures/services for orchestration. |
| "One outbox record guarantees exactly-once." | Workers/consumers can still duplicate work. | Use event IDs and idempotency. |
| "EXPLAIN ANALYZE only simulates the UPDATE." | It actually executes the UPDATE and triggers. | Test inside a transaction/test database. |
| "Adding a trigger doesn't affect migrations or docs." | Creates hidden dependencies and backfill risks. | Maintain versioning, docs, runbooks, and regression tests. |

## 30. Decision Scenarios: Choosing the Right Tool

### Scenario A: Every order needs a creation date

**Requirement:** on INSERT, if no timestamp is provided, assign the creation time.

**Preferred solution:** `DEFAULT CURRENT_TIMESTAMP`. No BEFORE INSERT trigger is needed for something DEFAULT expresses cleanly.

### Scenario B: Update the modified date when business columns change

**Requirement:** multiple systems write to the same table and need the same timestamp rule.

**Suitable option:** BEFORE UPDATE trigger setting `NEW.cap_nhat_luc`. Account for no-op updates, historical imports, and timestamp precision.

### Scenario C: Enforce quantity > 0

**Preferred solution:** `CHECK (so_luong > 0)` with `NOT NULL`. Constraints form an explicit contract without needing triggers.

### Scenario D: Valid status transitions

**Suitable option:** BEFORE UPDATE trigger comparing OLD/NEW if enforcement is required at the database level. At the same time, explicit business APIs/procedures remain valuable for authorization and workflows.

### Scenario E: Record before/after history for every UPDATE

**Suitable option:** AFTER ROW audit trigger. Factor in history storage cost, permissions, PII, rollbacks, and special write paths. If strict forensic/tamper-evident guarantees are required, add supplementary audit mechanisms.

### Scenario F: Notify the shipping system when an order is delivered

**Avoid:** making HTTP calls inside a trigger. **Suitable:** write to an outbox in the transaction and have a worker dispatch after commit. Or have the application write the outbox explicitly in the same transaction if all write paths are controlled.

### Scenario G: Each order has 10,000 line items and needs an instant total

**Requires analysis:** compute on read, summary table with deltas, statement transition tables, materialized views, or procedures. A row trigger re-summing all items 10,000 times easily becomes prohibitively expensive.

### Scenario H: Normalize data with lower/trim on INSERT

**Depends on requirements:** if normalized values must always be stored in the DB across multiple write paths, a BEFORE trigger can fit. However, consider data types, collations, expression indexes, generated columns, or explicit validation first.

## 31. Practice Exercises with Solutions

The PostgreSQL exercises below are based on schema `bai349` from Section 3 and the triggers defined above. Exercises involving DML should be run on a **test database**. To preserve sample data, use `BEGIN ... ROLLBACK`. New trigger examples in some exercises are illustrative templates for appropriate objects; do not assume you should install all of them at once.

### Exercise 1. Identifying Implicit Logic

**Question:** An order status UPDATE has three triggers: BEFORE guard, AFTER audit, AFTER outbox. How many additional operations can that UPDATE trigger?

**Solution:** At least three conditional trigger logic executions; potentially one audit row and one outbox row (if the new status is DA_GIAO), plus index updates, WAL writes, and locking. Actual counts depend on trigger conditions and the number of updated rows.

### Exercise 2. What Does AFTER Timing Mean?

**Question:** Does an AFTER UPDATE trigger sending an email guarantee the email is only sent after COMMIT?

**Solution:** No. AFTER does not mean after transaction commit; sending email inside a trigger risks notifying about a change that is subsequently rolled back.

### Exercise 3. Constraint or Trigger?

**Requirement:** ensure `tong_tien >= 0`.

**Solution:**

~~~sql
-- Already present in the demo schema:
-- tong_tien NUMERIC(12,2) NOT NULL CHECK (tong_tien >= 0)
~~~

Use CHECK and NOT NULL rather than a trigger reading NEW.tong_tien and calling RAISE EXCEPTION.

### Exercise 4. Blocking Invalid Status Transitions

**Requirement:** a DA_GIAO order cannot revert to MOI.

**Solution:** The BEFORE UPDATE trigger `fn_kiem_tra_chuyen_trang_thai` comparing OLD/NEW already expresses this rule. Use it as part of the policy while still enforcing caller authorization.

### Exercise 5. Auditing No-Op UPDATEs

**Question:** Can `UPDATE ... SET tong_tien = tong_tien` generate an audit log entry?

**Solution:** Yes, with the sample AFTER UPDATE ROW audit trigger because it fires on the DML operation without comparing all business values itself. If you only want to log actual changes, add appropriate OLD/NEW/WHEN checks.

### Exercise 6. Writing Metadata onto the New Row

**Requirement:** automatically set `cap_nhat_luc` on UPDATE.

**Solution:** A BEFORE ROW trigger modifying `NEW.cap_nhat_luc` and returning `RETURN NEW`. Do not use an AFTER ROW trigger to run another UPDATE on the same table just to set a timestamp.

### Exercise 7. Transaction Rollback

**Requirement:** UPDATE an order, inspect the audit inside the transaction, then roll back.

~~~sql
BEGIN;

UPDATE bai349.don_hang
SET tong_tien = tong_tien + 1000
WHERE ma_don = 'DH349-001';

SELECT id, ma_don, thao_tac
FROM bai349.lich_su_don
WHERE ma_don = 'DH349-001'
ORDER BY id DESC;

ROLLBACK;
~~~

**Solution:** The audit row inside the transaction is also rolled back and does not remain durable after ROLLBACK.

### Exercise 8. Transactional Outbox

**Question:** When a trigger inserts an outbox row, should the worker send before or after commit?

**Solution:** An independent worker should read **committed outbox rows**, send them, and manage delivery/retry state. Sending before commit risks broadcasting a change that never ends up existing.

### Exercise 9. Exactly Once?

**Question:** Does an outbox key `DON_DA_GIAO:ma_don` guarantee the consumer receives the event exactly once?

**Solution:** No. The key can prevent duplicate event rows under a business rule, but a worker can still re-send after a crash. Consumers need idempotency by event ID and a retry policy.

### Exercise 10. Row vs. Statement

**Question:** An UPDATE modifies 500 rows; how many times do a row trigger and a statement trigger fire for the same event?

**Solution:** The row trigger can run 500 times; the statement trigger runs once for the UPDATE statement. On a 0-row UPDATE, the row trigger does not run, while the statement trigger can still fire.

### Exercise 11. Transition Table

**Question:** Why does `fn_ghi_lo_chi_tiet` use `REFERENCING NEW TABLE`?

**Solution:** The statement trigger needs to inspect the **actual set of inserted rows** to count and SUM once for the entire statement, rather than writing one log row per item.

### Exercise 12. Inserting Two Line Items

**Requirement:** practice inserting two line items from the demo data and check the statement log.

**Solution:** Run the INSERT...SELECT block in Section 9.3; within the transaction, one log row appears with `so_dong = 2` and `tong_so_luong = 5`, assuming both rows succeed.

### Exercise 13. N+1 in Aggregations

**Question:** Why can a row trigger re-summing all order items for every new item be very slow?

**Solution:** A multi-row statement triggers repeated scans/aggregations, plus parent order updates and lock contention. Consider safe deltas, statement triggers, batch aggregation, or computing on read.

### Exercise 14. Delta on UPDATE

**Requirement:** a line item changes from 2 units × 50,000 to 3 units × 50,000. What is the delta?

**Solution:** Old value 100,000, new value 150,000; **delta = +50,000**. Simply adding the NEW value (150,000) would overstate the total by 100,000. When an UPDATE also changes the parent ID, you must subtract from the old parent and add to the new parent.

### Exercise 15. Inventory Contention

**Question:** Two transactions both read `ton_kho=5` and each orders 4 units. Is checking via SELECT inside a trigger sufficient?

**Solution:** No. Atomic conditional locking/UPDATEs and proper isolation/retries are needed. If both rely on stale reads without synchronization, inventory can be oversold.

### Exercise 16. Recursion

**Question:** What is the risk of an AFTER UPDATE trigger running an UPDATE on the same row?

**Solution:** It re-fires the AFTER UPDATE trigger repeatedly, risking infinite loops or excessive row versions. Prefer BEFORE triggers modifying NEW, or conditional guards with clear dependency design.

### Exercise 17. pg_trigger_depth()

**Question:** Should `IF pg_trigger_depth()>1 THEN RETURN NULL; END IF` be added to every trigger?

**Solution:** No. It can cause valid write paths invoked by another trigger to **skip auditing or validation**. Fix the recursion design and clarify the rules first.

### Exercise 18. SQL Server inserted/deleted

**Question:** Why shouldn't you assign `SELECT @Id = Id FROM inserted` and audit a single ID?

**Solution:** `inserted` can contain multiple rows for a single statement. Scalar assignment fails to process the entire set; use a set-based INSERT...SELECT joining `inserted` and `deleted`.

### Exercise 19. How Does MySQL Differ from PostgreSQL?

**Question:** Does MySQL use `CREATE FUNCTION ... RETURNS trigger LANGUAGE plpgsql`?

**Solution:** No. MySQL defines the body directly inside `CREATE TRIGGER ... FOR EACH ROW ...` using MySQL's stored program syntax.

### Exercise 20. Oracle Mutating Table

**Question:** How does error ORA-04091 relate to triggers?

**Solution:** An Oracle row-level trigger may be disallowed from querying or modifying the table currently being mutated, throwing this error. You must adjust the design, potentially using a compound trigger or appropriate SQL/constraints.

### Exercise 21. SQLite BEFORE/AFTER

**Question:** Can you write `NEW.cap_nhat_luc := now()` inside a SQLite BEFORE trigger just like PostgreSQL?

**Solution:** Not with PostgreSQL syntax. SQLite has different BEFORE trigger semantics and restrictions and must be designed for SQLite rather than copying PL/pgSQL snippets.

### Exercise 22. Auditing and PII

**Question:** Should `to_jsonb(NEW)` be used to audit tables containing passwords, tokens, and addresses?

**Solution:** Not by default. Select only allowed fields, mask/encrypt sensitive data, define retention, enforce access controls, and account for backups/replicas.

### Exercise 23. Bulk Loads

**Question:** Does running PostgreSQL COPY FROM for one million rows automatically skip all triggers?

**Solution:** No. Standard COPY FROM fires applicable INSERT triggers and constraints, so its cost must be budgeted. Do not disable triggers just for speed without controlled validation and reconciliation procedures.

### Exercise 24. TRUNCATE

**Question:** Does auditing solely via AFTER DELETE FOR EACH ROW record every row if an administrator runs TRUNCATE?

**Solution:** No. PostgreSQL TRUNCATE is a separate event and does not fire row-level DELETE triggers for each row. Separate permissions or TRUNCATE triggers are needed to restrict or log it.

### Exercise 25. Debugging a Slow UPDATE

**Requirement:** describe how to discover related triggers without reading the application's source code.

**Solution:** Query `pg_trigger` with `pg_get_triggerdef` as in Section 21.1, inspect the trigger functions, measure with EXPLAIN (ANALYZE, BUFFERS) on a test database, and observe call counts, lock waits, WAL, and secondary row writes.

### Exercise 26. Is EXPLAIN ANALYZE Safe by Default?

**Question:** Does `EXPLAIN ANALYZE DELETE ...` actually delete rows?

**Solution:** Yes. EXPLAIN ANALYZE **executes** DML. Run it in a controlled environment, wrap in transaction/rollback when appropriate, and remember that side effects outside the transaction may not be reversible.

### Exercise 27. Versioning Triggers During Migrations

**Scenario:** renaming column `trang_thai` to `tinh_trang`. What needs to change besides the application's UPDATE statement?

**Solution:** Inspect trigger definitions/functions referencing OLD/NEW, predicates, indexes/constraints, outbox payloads, audit schemas, documentation, and tests. Migrations that leave triggers un-updated can break DML at runtime.

### Exercise 28. Choosing Tools for Business Rules

**Scenario:** confirm an order, deduct stock, write to an outbox, verify permissions, and then call an external shipping API.

**Suggestion:** Use an explicit transaction/procedure/service for mandatory steps and authorization checks; use constraints and atomic conditional DML for inventory; write the outbox in the same transaction (via a small trigger or explicit code); have a worker handle external shipping calls after commit with retries and idempotency.

## 32. Trigger Design and Operations Checklist

Before creating or modifying a trigger on a table with production load, answer:

1. **Which layer does the rule belong to?** Constraint, generated column, SQL query, procedure, application, CDC, or trigger?
2. **Why must the rule live in a trigger?** Are there multiple write paths requiring strict coupling to data changes?
3. **What is the exact event?** INSERT, UPDATE, DELETE, or TRUNCATE/DDL?
4. **What timing?** BEFORE to adjust NEW/guard, AFTER to record consequences within the transaction?
5. **What granularity?** ROW or STATEMENT; are transition tables needed?
6. **Does multi-row DML behave properly?** Across 0, 1, and very many rows?
7. **Have all implicitly written tables and indexes been accounted for?**
8. **Does the trigger re-query a large dataset on every row?**
9. **Does it update the same table or form a call chain causing recursion?**
10. **Do triggers on the same event depend on ordering?**
11. **Does it lock additional hot rows or alter lock ordering?**
12. **Does concurrency preserve invariants?** Are locks/isolation configured properly?
13. **When the trigger fails, what state are the caller and transaction left in?**
14. **Do you need to audit committed changes only, or failed attempts as well?**
15. **Are there side effects outside the database?** If so, use an outbox/worker properly.
16. **Does the outbox have event IDs, retries, and idempotent consumers?**
17. **Are PII and retention in audits/outboxes properly controlled?**
18. **Are trigger function privileges, SECURITY DEFINER, and search_path secure?**
19. **Do bulk loads, cascades, partitioning, and replication have the expected semantics?**
20. **Are TRUNCATE or DISABLE TRIGGER allowed?** Who holds those privileges?
21. **Have rollbacks and repeated requests been tested?**
22. **Have concurrency, locks, and deadlocks been tested?**
23. **Are trigger duration, call counts, WAL, and latency monitored?**
24. **Are there versioning, migration, backfill, and recovery procedures?**
25. **If someone only reads the DML statement, where can they find documentation of side effects?**

### 32.1. Documentation Guidelines

Every important trigger should at least document:

- Trigger name and target table/triggering events;
- Business rule protected and why a simpler constraint wasn't used;
- Secondary tables/objects read or modified;
- WHEN conditions and skipped cases;
- Transaction and rollback expectations;
- Estimated cost by row count;
- Concurrency constraints, lock ordering, and idempotency;
- Deployment, disable/re-enable, and reconciliation procedures;
- Representative test suite and logic owner.

If these points cannot be clearly documented, the trigger risks becoming **"database magic"** that no team can safely maintain.

## 33. Official References

When implementing, always check the **exact DBMS and version**:

- **PostgreSQL:** [CREATE TRIGGER](https://www.postgresql.org/docs/current/sql-createtrigger.html), [PL/pgSQL Trigger Functions](https://www.postgresql.org/docs/current/plpgsql-trigger.html), [Triggers](https://www.postgresql.org/docs/current/triggers.html), [CREATE FUNCTION](https://www.postgresql.org/docs/current/sql-createfunction.html), [EXPLAIN](https://www.postgresql.org/docs/current/sql-explain.html), [Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html), [Logical Replication](https://www.postgresql.org/docs/current/logical-replication.html).
- **MySQL:** [CREATE TRIGGER](https://dev.mysql.com/doc/refman/8.4/en/create-trigger.html), [Stored Program Restrictions](https://dev.mysql.com/doc/refman/8.4/en/stored-program-restrictions.html).
- **SQL Server:** [CREATE TRIGGER](https://learn.microsoft.com/en-us/sql/t-sql/statements/create-trigger-transact-sql), [Use the inserted and deleted tables](https://learn.microsoft.com/en-us/sql/relational-databases/triggers/use-the-inserted-and-deleted-tables), [Create DML Triggers to Handle Multiple Rows of Data](https://learn.microsoft.com/en-us/sql/relational-databases/triggers/create-dml-triggers-to-handle-multiple-rows-of-data).
- **Oracle:** [PL/SQL Triggers](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/plsql-triggers.html), [CREATE TRIGGER](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/CREATE-TRIGGER-statement.html).
- **SQLite:** [CREATE TRIGGER](https://www.sqlite.org/lang_createtrigger.html), [Transactions](https://www.sqlite.org/lang_transaction.html).

These are resources for learning and verifying semantics; there is no single "standard SQL trigger syntax" portable verbatim across all database management systems.

## 34. Conclusion

Triggers are best suited when a rule **truly must be bound to data changes inside the database**, especially when multiple write paths must enforce it and the side-effect cost is **small, predictable, and measurable**. Classic examples include updating metadata, validating state transitions requiring OLD/NEW, transactionally coupled auditing, and writing outbox messages in the same transaction.

However, triggers carry a **subtle architectural cost**:

1. **A single DML statement can do far more than the caller sees**: inserting audit/outbox rows, modifying other tables, acquiring locks, and generating WAL.
2. **Row triggers multiply costs by row count**; updating 100,000 rows can invoke a function 100,000 times.
3. **Implicit logic can make SQL fail or stall** due to secondary tables, foreign keys, locks, or deadlocks.
4. **Recursion and trigger ordering** introduce hard-to-spot dependencies.
5. **Bulk loads, TRUNCATE, cascades, partitioning, and replication** cannot be assumed to behave like ordinary DML.
6. **Triggers do not replace constraints, transaction ownership, security, idempotency, or asynchronous workers**.
7. **Side effects must be observed and documented**, backed by thorough tests covering single-row, multi-row, rollback, concurrency, and migrations.

**The most important design question is not "Can we write a trigger?" but "If someone else only sees the INSERT/UPDATE/DELETE statement, can they understand everything the database will automatically do, what it costs, and how to recover when it fails?"**. A good trigger has clear responsibility, minimal side effects, and tight control; a bad trigger buries business workflows where nobody can predict them.

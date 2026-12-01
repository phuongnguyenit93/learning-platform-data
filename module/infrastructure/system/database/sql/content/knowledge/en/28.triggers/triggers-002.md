# Row-Level and Statement-Level Triggers in SQL

> **Module:** Database SQL  
> **Chapter:** Trigger  
> **Lesson:** Row-Level and Statement-Level Triggers

An UPDATE statement might modify exactly one row, one million rows, or zero rows. If the table has a trigger, how many times will that trigger be invoked? Can it inspect the old and new values of each row, or the entire set of rows at once? Does an UPDATE matching zero rows generate a log entry? And why is the exact same requirement written differently across PostgreSQL, Oracle, SQL Server, MySQL, and SQLite?

That is the core of the two trigger models: **row-level triggers** and **statement-level triggers**.

- **Row-level trigger:** runs separately for each row affected by a DML event, typically able to inspect the corresponding OLD and NEW values.
- **Statement-level trigger:** runs once per statement event, regardless of whether that statement affects 0, 1, or many rows, according to the supporting DBMS semantics. To inspect the specific affected rows, you must use transition tables or an equivalent mechanism.

Note right from the start: **BEFORE, AFTER, and INSTEAD OF** describe **the timing or replacement of the operation**; **FOR EACH ROW and FOR EACH STATEMENT** describe **the firing granularity**. They are not two synonymous pairs.

---

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what a trigger is, what events fire it, and how it differs from procedures, constraints, and jobs.
2. Distinguish row-level triggers from statement-level triggers using INSERT, UPDATE, and DELETE examples.
3. Correctly count trigger invocations when a DML statement affects 0, 1, 100, or one million rows.
4. Distinguish a single multi-row UPDATE from multiple individual UPDATE statements.
5. Read OLD/NEW in row-level triggers, and avoid mistakenly applying them to statement triggers.
6. Understand the role of transition tables in PostgreSQL and the `inserted`/`deleted` pseudo-tables in SQL Server.
7. Know that Oracle supports row/statement triggers and compound triggers, along with mutating-table risks.
8. Know that MySQL and SQLite do not have general statement-level DML triggers like PostgreSQL/Oracle.
9. Design BEFORE ROW triggers to validate/modify NEW where the DBMS allows, and AFTER triggers to record audits.
10. Design audits that write one row per change or one row per statement.
11. Distinguish rows targeted by an UPDATE from rows whose values actually changed.
12. Understand impacts on transactions, rollbacks, locking, concurrency, recursion, and sensitive data.
13. Analyze UPSERT, MERGE, DELETE, TRUNCATE, cascades, and triggers on views.
14. Write SQL examples with clear conditions that handle 0-row and multi-row cases properly.
15. Test and benchmark triggers before using them on large-scale data operations.

## 2. What Is a Trigger?

A **trigger** is a program or block of statements stored in the database that automatically executes when a specific event occurs on a table, view, or other supported object.

DML examples:

~~~sql
INSERT INTO san_pham (...);
UPDATE san_pham SET gia_ban = gia_ban * 1.05 WHERE trang_thai = 'ACTIVE';
DELETE FROM san_pham WHERE ma_san_pham = 'P09';
~~~

If a matching trigger exists, the DBMS executes the trigger logic according to its rules. A trigger can:

- Validate data.
- Normalize values before saving.
- Record OLD/NEW change history.
- Generate an activity log entry.
- Maintain a summary table.
- Write an outbox event within the same transaction.
- Reject operations that violate conditions.

Triggers **do not require the application to call them directly**. This is both useful and risky: a seemingly simple UPDATE statement can execute many hidden side operations. Therefore, triggers require schema documentation and thorough testing procedures.

### 2.1. Triggers Differ from Stored Procedures

- **Stored procedure/function:** invoked directly or from another program; has explicit parameters and a clear call contract.
- **Trigger:** fired by an event; context data is supplied by the DBMS.
- **Constraint:** expresses data invariants such as NOT NULL, UNIQUE, CHECK, and FOREIGN KEY.
- **Scheduled job:** runs on a schedule or orchestration condition, not on every INSERT/UPDATE/DELETE.
- **Application service:** orchestrates workflows, transactions, authorization, and external system interactions.

An audit-logging trigger can be appropriate, whereas a non-negative inventory rule should still use CHECK whenever possible.

## 3. Dataset Used Throughout This Lesson

Assume a product table:

~~~sql
CREATE TABLE san_pham (
    ma_san_pham VARCHAR(20) PRIMARY KEY,
    ten_san_pham VARCHAR(100) NOT NULL,
    so_luong_ton INTEGER NOT NULL,
    gia_ban DECIMAL(14,2) NOT NULL,
    trang_thai VARCHAR(20) NOT NULL,
    phien_ban INTEGER NOT NULL DEFAULT 1,
    CONSTRAINT ck_stock CHECK (so_luong_ton >= 0),
    CONSTRAINT ck_price CHECK (gia_ban >= 0)
);
~~~

Sample data:

| Code | Name | Stock | Price | Status |
|---|---|---:|---:|---|
| P01 | Ballpoint Pen | 10 | 100000 | ACTIVE |
| P02 | Notebook | 5 | 200000 | ACTIVE |
| P03 | Ruler | 0 | 50000 | ACTIVE |
| P04 | Pencil Case | 20 | 80000 | STOP |
| P05 | Paper | 8 | 30000 | ACTIVE |

In the example:

~~~sql
UPDATE san_pham
SET gia_ban = gia_ban * 1.10
WHERE trang_thai = 'ACTIVE';
~~~

four rows—P01, P02, P03, and P05—belong to the updated set.

If there is a **FOR EACH ROW** trigger, it executes for each of those rows. If there is a **FOR EACH STATEMENT** trigger, it executes once for the UPDATE event, even though four rows are modified.

**Convention:** Each standalone example is assumed to start from the initial sample data, unless a sequence of multiple statements is explicitly stated. Never run data-modifying examples directly in production.

## 4. Three Axes for Reading a Trigger Definition

Read a trigger in order:

**First — the event:**
- INSERT.
- UPDATE.
- DELETE.
- Other events may include TRUNCATE, DDL, LOGON, etc., depending on the DBMS.

**Second — the timing:**
- BEFORE: before the described operation.
- AFTER: after the operation step per trigger rules, though **not necessarily after COMMIT**.
- INSTEAD OF: executes custom logic replacing the default DML action, typically on a view.

**Third — the granularity:**
- ROW: per row.
- STATEMENT: once per statement/event.

Combinations like BEFORE ROW, AFTER ROW, BEFORE STATEMENT, and AFTER STATEMENT exist in some systems, but **not every DBMS supports all of them**.

### 4.1. Naming Examples

- AFTER UPDATE FOR EACH ROW: after each row is updated according to engine rules.
- AFTER UPDATE FOR EACH STATEMENT: after an UPDATE statement, runs once.
- BEFORE INSERT FOR EACH ROW: processes NEW values before insertion.
- INSTEAD OF UPDATE ON view: replaces an UPDATE on a view with custom logic; row/statement scope depends on the DBMS.

**Do not call every AFTER trigger a statement-level trigger.** This is a common misconception when moving from SQL Server to PostgreSQL.

## 5. Row-Level Triggers: Operating on Each Affected Row

Consider the statement:

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton + 5
WHERE trang_thai = 'ACTIVE';
~~~

The logical outcome on the sample data is:

~~~text
P01: OLD.stock=10  NEW.stock=15
P02: OLD.stock=5   NEW.stock=10
P03: OLD.stock=0   NEW.stock=5
P05: OLD.stock=8   NEW.stock=13
~~~

If an AFTER UPDATE FOR EACH ROW trigger applies, the body is called **four times**. Each invocation processes **one pair of rows**: OLD and NEW.

### 5.1. Key Caveats

A row-level trigger does not automatically see the full DML result of the statement. Each invocation sees one corresponding row along with whatever context the DBMS provides.

To count an entire batch or sum changes across all rows, you need:
- A statement-level mechanism with transition tables.
- A compound trigger that accumulates state across the statement.
- Or orchestration in a stored procedure/service with an appropriate batch interface.

### 5.2. Row Processing Order Must Not Be Assumed

Never assume P01, then P02, then P03, then P05 will always be the row-trigger execution order. Order depends on the execution plan, storage writes, and DBMS; if business logic requires event ordering, you must explicitly add a sequence/timestamp/event identity or process sequentially under control.

### 5.3. When Is It Appropriate?

Row triggers are typically suitable for:
- Checking OLD/NEW of an individual entity.
- Rejecting invalid state transitions.
- Normalizing per-row data.
- Recording old/new audit entries by product_id.
- Writing small derived updates tied to a single row.

However, updating one million rows can invoke the body one million times, so cost must be measured.

## 6. Statement-Level Triggers: Once per DML Statement

If the DBMS supports:

~~~sql
CREATE TRIGGER ...
AFTER UPDATE ON san_pham
FOR EACH STATEMENT
...
~~~

then the body executes **once for the UPDATE statement**, regardless of how many rows were updated.

Example:

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton + 5
WHERE trang_thai = 'ACTIVE';
~~~

produces one statement event even though four rows are modified.

Whereas:

~~~sql
UPDATE san_pham SET so_luong_ton = so_luong_ton + 5 WHERE ma_san_pham = 'P01';
UPDATE san_pham SET so_luong_ton = so_luong_ton + 5 WHERE ma_san_pham = 'P02';
UPDATE san_pham SET so_luong_ton = so_luong_ton + 5 WHERE ma_san_pham = 'P03';
UPDATE san_pham SET so_luong_ton = so_luong_ton + 5 WHERE ma_san_pham = 'P05';
~~~

are **four UPDATE statements**, so they can fire a statement trigger **four times**.

### 6.1. Statement Differs from Transaction

One transaction can contain 20 UPDATE statements. A statement trigger can run 20 times; it does not automatically coalesce to once per transaction. If the business requires **one record for the entire request or transaction**, use `request_id`, `batch_id`, and an appropriate logging mechanism.

### 6.2. No Single Scalar OLD/NEW Represents the Entire Statement

If an UPDATE touches 100 rows, no single OLD and single NEW row can represent the entire set. DBMSs provide different mechanisms to access the changed set:
- PostgreSQL: transition tables when supported.
- SQL Server: `inserted`/`deleted` pseudo-tables.
- Oracle: compound triggers or appropriate state collection.
- MySQL/SQLite: no general equivalent statement-level DML trigger.

## 7. The Zero-Row Case

Consider:

~~~sql
UPDATE san_pham
SET gia_ban = 99999
WHERE ma_san_pham = 'P99';
~~~

If P99 does not exist, **0 rows are affected**.

- Row trigger: **0 times**, as there are no rows to process.
- PostgreSQL/Oracle statement trigger: typically **1 time** for the DML statement even when no rows match.
- SQL Server DML trigger: fires per statement and can execute with empty `inserted`/`deleted` sets.
- MySQL/SQLite: only have row-level DML triggers in the standard model, so **no row trigger runs**.

This is a critical test case. An audit system that wants to log even UPDATE requests that matched no rows may need statement-level auditing. A system that only wants to log **actual value changes** must avoid writing spurious change events on 0-row UPDATEs.

### 7.1. Invocation Count Table

| Operation | Row count | Row trigger | Statement trigger |
|---|---:|---:|---:|
| UPDATE one existing code | 1 | 1 | 1 |
| UPDATE four ACTIVE rows | 4 | 4 | 1 |
| UPDATE non-existent P99 | 0 | 0 | 1, if the engine supports these semantics |
| Single INSERT adding 100 rows | 100 | 100 | 1 |
| Single DELETE removing 20 rows | 20 | 20 | 1 |
| 10 separate single-row UPDATEs | 10 total | 10 total | 10 total |

With UPSERT, MERGE, partitions, cascades, other triggers, and special operations, exceptions apply; the table above describes standard DML.

## 8. OLD and NEW: What Data Is Available?

Row-level pseudo-records typically contain:

| Operation | OLD | NEW |
|---|---|---|
| INSERT | No old row | New row |
| UPDATE | Row before update | Row after/proposed update |
| DELETE | Deleted row | No new row |

Syntax varies:

| DBMS | Reading old value | Reading new value |
|---|---|---|
| PostgreSQL | OLD.col | NEW.col |
| Oracle | :OLD.col | :NEW.col |
| MySQL | OLD.col | NEW.col |
| SQLite | OLD.col | NEW.col |
| SQL Server | deleted (row set) | inserted (row set) |

### 8.1. Do Not Access NEW in DELETE or OLD in INSERT

If a trigger handles multiple DML types, check the event type before accessing the corresponding record. Never assume an inapplicable pseudo-record is a row filled with NULLs.

### 8.2. UPDATE Assigning Equal Values

~~~sql
UPDATE san_pham
SET gia_ban = gia_ban
WHERE ma_san_pham = 'P01';
~~~

The row can still be part of the UPDATE set and fire row triggers, even though the final price did not change. If auditing should only log **actual price changes**, compare OLD.gia_ban against NEW.gia_ban using proper NULL-safe semantics.

### 8.3. UPDATE OF Column Does Not Mean the Value Changed

Some DBMSs allow `UPDATE OF gia_ban` triggers or an `UPDATE(gia_ban)` function. This usually checks whether the column appeared in the SET list/event, rather than comparing OLD and NEW values.

## 9. BEFORE ROW and AFTER ROW

**BEFORE ROW** can be suitable when you need to:
- Validate incoming data.
- Normalize names.
- Populate default metadata.
- Reject an invalid state transition.

**AFTER ROW** is generally suitable when you need to:
- Log OLD/NEW values.
- Create an audit record corresponding to a row that has undergone processing.
- Execute logic dependent on the DML action that just happened within the same transaction.

### 9.1. BEFORE Does Not Mean Outside a Transaction

BEFORE triggers execute during DML processing. They can read/write other objects per engine rules, raise errors, hold locks, and obey transaction semantics.

### 9.2. AFTER Does Not Mean Data Is Committed

AFTER triggers generally run **before transaction COMMIT**. A subsequent ROLLBACK can undo both the UPDATE and any audit rows written by triggers in the same transaction.

### 9.3. Modifying NEW in BEFORE ROW Is Not Universal

- PostgreSQL PL/pgSQL: can modify NEW and RETURN NEW in BEFORE ROW.
- MySQL: can `SET NEW.col` in BEFORE INSERT/UPDATE per engine rules.
- Oracle: can modify `:NEW` in BEFORE ROW within allowed limits.
- SQLite: lacks a freeform `SET NEW.col` model like MySQL.
- SQL Server: has no BEFORE ROW trigger in this model.

Therefore, never copy trigger code verbatim across database management systems.

## 10. INSTEAD OF Differs from ROW/STATEMENT

INSTEAD OF is a timing/mechanism that **replaces the default action**, commonly used when updating through a multi-table JOIN view lacks an automatic mapping.

Example:

~~~sql
CREATE VIEW v_nhan_vien_phong AS
SELECT n.ma_nv, n.ten_nv, n.luong, p.ten_phong
FROM nhan_vien n
JOIN phong_ban p ON p.ma_phong = n.ma_phong;
~~~

Allowing updates only to `luong` through the view may require an INSTEAD OF trigger to redirect the UPDATE to `nhan_vien`.

Granularity depends on the engine:
- PostgreSQL, Oracle, SQLite: INSTEAD OF triggers on views are typically **row-level**.
- SQL Server: INSTEAD OF DML triggers operate **per statement**, using `inserted`/`deleted`.
- MySQL: has no equivalent view INSTEAD OF trigger.

Never conclude that INSTEAD OF automatically implies a statement-level trigger.

## 11. PostgreSQL: FOR EACH ROW

PostgreSQL supports trigger functions returning type `trigger`, attached to a table via `CREATE TRIGGER`.

Example log table:

~~~sql
CREATE TABLE log_ton_pg (
    log_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ma_san_pham VARCHAR(20) NOT NULL,
    old_stock INTEGER,
    new_stock INTEGER,
    recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Trigger function:

~~~sql
CREATE OR REPLACE FUNCTION fn_log_ton_pg()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.so_luong_ton IS DISTINCT FROM NEW.so_luong_ton THEN
        INSERT INTO log_ton_pg (
            ma_san_pham, old_stock, new_stock
        )
        VALUES (
            NEW.ma_san_pham,
            OLD.so_luong_ton,
            NEW.so_luong_ton
        );
    END IF;

    RETURN NEW;
END;
$$;
~~~

Trigger definition:

~~~sql
CREATE TRIGGER trg_log_ton_pg
AFTER UPDATE OF so_luong_ton ON san_pham
FOR EACH ROW
EXECUTE FUNCTION fn_log_ton_pg();
~~~

If an UPDATE changes stock on four products, there will be four invocations and four corresponding log rows.

### 11.1. IS DISTINCT FROM

PostgreSQL supports `IS DISTINCT FROM` to compare two values with NULL-safe semantics. For `x=NULL` and `y=NULL`, `x IS DISTINCT FROM y` is FALSE; when one side is NULL and the other is non-NULL, it is TRUE.

Using `OLD.col <> NEW.col` when NULLs are present evaluates to UNKNOWN, skipping the IF branch. Even though `so_luong_ton` is NOT NULL in the sample, choosing `IS DISTINCT FROM` demonstrates the general safe way to detect value changes.

### 11.2. UPDATE OF so_luong_ton

Declaring `UPDATE OF so_luong_ton` fires based on the column being targeted in the UPDATE statement. It does not guarantee `OLD.stock` differs from `NEW.stock`. The `IF` inside the function checks for **an actual value change**.

### 11.3. RETURN NEW in an AFTER Trigger

For AFTER ROW triggers, the return value is normally not used to alter the already-updated row. `RETURN NEW` is a common convention (or `RETURN NULL`). Do not confuse this with BEFORE ROW, where the returned record affects what gets written.

## 12. PostgreSQL: BEFORE ROW Modifying NEW

~~~sql
CREATE OR REPLACE FUNCTION fn_trim_ten_pg()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    NEW.ten_san_pham := TRIM(NEW.ten_san_pham);
    RETURN NEW;
END;
$$;

CREATE TRIGGER trg_trim_ten_pg
BEFORE INSERT OR UPDATE OF ten_san_pham ON san_pham
FOR EACH ROW
EXECUTE FUNCTION fn_trim_ten_pg();
~~~

Here, every new or renamed row has its product name normalized before being stored.

### 12.1. How Dangerous Is RETURN NULL in BEFORE ROW?

In PostgreSQL, a BEFORE ROW trigger returning NULL causes the DBMS to **skip the operation for that row**. An application might think the UPDATE processed every matched row while the trigger silently dropped some. Only use this when it matches policy and row counts/audits are accounted for.

### 12.2. Do Not Modify NEW in AFTER Hoping to Affect the Table

AFTER triggers are for observing/logging, not for altering NEW before persistence. If input data must be trimmed, use a BEFORE trigger or appropriate application logic/constraints.

## 13. PostgreSQL: FOR EACH STATEMENT

Create a statement-level audit table:

~~~sql
CREATE TABLE log_statement_pg (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    action VARCHAR(10) NOT NULL,
    table_name VARCHAR(100) NOT NULL,
    recorded_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
~~~

Function:

~~~sql
CREATE OR REPLACE FUNCTION fn_log_statement_pg()
RETURNS trigger
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO log_statement_pg (action, table_name)
    VALUES (TG_OP, TG_TABLE_NAME);

    RETURN NULL;
END;
$$;
~~~

Trigger:

~~~sql
CREATE TRIGGER trg_log_statement_pg
AFTER UPDATE ON san_pham
FOR EACH STATEMENT
EXECUTE FUNCTION fn_log_statement_pg();
~~~

An UPDATE matching either 0 or 4 rows writes a single log entry: "UPDATE on san_pham." This is a **statement audit**, not an assertion that four rows actually changed.

### 13.1. No Scalar OLD/NEW

A statement trigger has no single row's OLD or NEW, because one UPDATE can modify thousands of rows. Reading the changed set requires transition tables where supported by PostgreSQL.

### 13.2. RETURN NULL Is Appropriate in Statement Triggers

The return value in a PostgreSQL statement-level trigger is normally ignored. `RETURN NULL` here does not skip the entire UPDATE statement the way `RETURN NULL` in BEFORE ROW skips a row.

## 14. PostgreSQL: Transition Tables

PostgreSQL allows certain AFTER triggers to reference old and new row sets using **REFERENCING OLD TABLE AS ... NEW TABLE AS ...**.

Example summary table:

~~~sql
CREATE TABLE log_batch_pg (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    affected_rows BIGINT NOT NULL,
    total_old_stock BIGINT NOT NULL,
    total_new_stock BIGINT NOT NULL,
    recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
~~~

Function:

~~~sql
CREATE OR REPLACE FUNCTION fn_log_batch_pg()
RETURNS trigger
LANGUAGE plpgsql
AS $$
DECLARE
    n BIGINT;
    sum_old BIGINT;
    sum_new BIGINT;
BEGIN
    SELECT COUNT(*), COALESCE(SUM(so_luong_ton), 0)
      INTO n, sum_new
      FROM new_rows;

    SELECT COALESCE(SUM(so_luong_ton), 0)
      INTO sum_old
      FROM old_rows;

    INSERT INTO log_batch_pg (
        affected_rows, total_old_stock, total_new_stock
    )
    VALUES (n, sum_old, sum_new);

    RETURN NULL;
END;
$$;
~~~

Trigger:

~~~sql
CREATE TRIGGER trg_log_batch_pg
AFTER UPDATE ON san_pham
REFERENCING OLD TABLE AS old_rows
            NEW TABLE AS new_rows
FOR EACH STATEMENT
EXECUTE FUNCTION fn_log_batch_pg();
~~~

If four rows are updated, the transition tables hold the corresponding row sets; `COUNT(*)=4`. If the UPDATE touches zero rows, `COUNT(*)=0` and SUM over an empty set coalesces to 0.

### 14.1. Transition Tables Are Not Persistent Tables

The names `old_rows` and `new_rows` are only valid within the trigger context; no separate CREATE TABLE is needed, and they cannot be used as durable staging tables after the event completes.

### 14.2. Syntax Restrictions

PostgreSQL enforces rules on trigger types, events, timing, and `REFERENCING` usage. For UPDATEs with transition tables, you cannot arbitrarily combine them with **UPDATE OF column_list** triggers. Check the exact documentation for your version and distinguish triggers needing the changed set from column-specific triggers.

### 14.3. Do Not JOIN old/new Using a Mutable Key

If an UPDATE modifies `ma_san_pham`, joining `old_rows` to `new_rows` on that key will fail to match. The example above computes independent aggregates rather than pairing rows. When per-row old/new pairing is needed, rely on an immutable identifier or another guaranteed approach.

### 14.4. Why Are Transition Tables Useful?

Instead of a row trigger firing 100,000 individual INSERT audit statements, one AFTER STATEMENT trigger can run a single **INSERT ... SELECT** over `new_rows`/`old_rows`, leveraging set-based processing. Performance still depends on data, plans, and WAL; never assume every statement trigger is automatically faster.

## 15. Oracle: FOR EACH ROW and Statement Triggers

Oracle PL/SQL syntax:

Row-level:

~~~sql
CREATE OR REPLACE TRIGGER trg_oracle_row
AFTER UPDATE ON san_pham
FOR EACH ROW
BEGIN
    NULL;
END;
/
~~~

Statement-level:

~~~sql
CREATE OR REPLACE TRIGGER trg_oracle_statement
AFTER UPDATE ON san_pham
BEGIN
    NULL;
END;
/
~~~

In standard DML triggers, **omitting FOR EACH ROW** creates a statement-level trigger. The **`/`** character is used by many Oracle clients to execute the PL/SQL block, not as part of SQL expressions.

### 15.1. Oracle Uses :OLD and :NEW

~~~text
:OLD.so_luong_ton
:NEW.so_luong_ton
~~~

is the syntax inside row triggers. Statement triggers do not have a single `:OLD`/`:NEW` pair because they do not represent a single row.

### 15.2. BEFORE ROW Validating Values

~~~sql
CREATE OR REPLACE TRIGGER trg_oracle_check_ton
BEFORE INSERT OR UPDATE OF so_luong_ton ON san_pham
FOR EACH ROW
BEGIN
    IF :NEW.so_luong_ton < 0 THEN
        RAISE_APPLICATION_ERROR(
            -20001, 'Stock cannot be negative'
        );
    END IF;
END;
/
~~~

This example illustrates accessing `:NEW` and raising an error. If the only check is `>= 0`, a CHECK constraint on the base table is much simpler than a trigger and should be the primary defense.

## 16. Oracle: Compound Triggers

Oracle supports **compound triggers**, allowing statement-level and row-level timing sections to share state within a single statement execution.

Create log table:

~~~sql
CREATE TABLE log_batch_oracle (
    id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    so_hang NUMBER NOT NULL,
    ghi_luc TIMESTAMP DEFAULT SYSTIMESTAMP
);
~~~

Trigger:

~~~sql
CREATE OR REPLACE TRIGGER trg_dem_batch_oracle
FOR UPDATE ON san_pham
COMPOUND TRIGGER

    g_so_hang PLS_INTEGER := 0;

    BEFORE STATEMENT IS
    BEGIN
        g_so_hang := 0;
    END BEFORE STATEMENT;

    AFTER EACH ROW IS
    BEGIN
        g_so_hang := g_so_hang + 1;
    END AFTER EACH ROW;

    AFTER STATEMENT IS
    BEGIN
        INSERT INTO log_batch_oracle (so_hang)
        VALUES (g_so_hang);
    END AFTER STATEMENT;

END trg_dem_batch_oracle;
/
~~~

If four rows are updated, `AFTER EACH ROW` increments `g_so_hang` four times; `AFTER STATEMENT` inserts one log entry with `so_hang=4`. On a 0-row UPDATE, the row section does not run and the statement section logs 0.

### 16.1. Compound Trigger State Is Not a Forever Global Variable

`g_so_hang` maintains state scoped to the corresponding trigger execution. Do not replace it with an unprotected package global variable assuming it will automatically reset across all sessions and statements.

### 16.2. Benefits

Compound triggers are useful when:
- Collecting per-row IDs/data to process once at statement end.
- Aggregating batch logs.
- Mitigating certain issues caused by row triggers querying the mutating table.
- Combining per-row validation with aggregate processing.

They do not automatically resolve races between concurrent transactions or guarantee every table-wide aggregate is concurrency-safe.

## 17. Oracle: Mutating Tables and ORA-04091

An Oracle row trigger attempting to SELECT from **the same table currently being updated** can raise **ORA-04091: table is mutating**, depending on context.

Risky conceptual example:

~~~sql
CREATE OR REPLACE TRIGGER trg_oracle_mutating
AFTER UPDATE ON san_pham
FOR EACH ROW
DECLARE
    n NUMBER;
BEGIN
    SELECT COUNT(*) INTO n
    FROM san_pham
    WHERE trang_thai = 'ACTIVE';
END;
/
~~~

While processing row-by-row, Oracle may forbid the trigger from querying back into the table currently undergoing statement-level mutation.

### 17.1. Approaches

- Use `:OLD`/`:NEW` when only data from the current row is needed.
- Use CHECK, UNIQUE, and FK when the business rule can be expressed as a constraint.
- Use a compound trigger to collect row data and process it in `AFTER STATEMENT` per Oracle rules.
- When checking conditions across concurrent transactions, locking/isolation and proper constraint design are still required; moving a SELECT to `AFTER STATEMENT` does not prevent races by itself.

Never apply a mutating-table workaround mechanically if the underlying business logic remains flawed.

## 18. SQL Server: Statement-Level DML Triggers

SQL Server does not have **FOR EACH ROW** DML trigger syntax like PostgreSQL or Oracle. DML triggers fire per statement event and provide **two set-based pseudo-tables**:

- **inserted**: new row values after INSERT/UPDATE.
- **deleted**: old row values before UPDATE/DELETE.

If four rows are updated, `inserted` holds the four new rows and `deleted` holds the four corresponding old rows within the event scope.

### 18.1. Proper Multi-Row Auditing

Assume a SQL Server log table:

~~~sql
CREATE TABLE dbo.log_ton_sqlserver (
    log_id BIGINT IDENTITY(1,1) PRIMARY KEY,
    ma_san_pham VARCHAR(20) NOT NULL,
    old_stock INT,
    new_stock INT,
    logged_at DATETIME2 DEFAULT SYSUTCDATETIME()
);
~~~

Trigger:

~~~sql
CREATE TRIGGER dbo.trg_log_ton_sqlserver
ON dbo.san_pham
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.log_ton_sqlserver (
        ma_san_pham, old_stock, new_stock
    )
    SELECT
        d.ma_san_pham,
        d.so_luong_ton,
        i.so_luong_ton
    FROM inserted AS i
    INNER JOIN deleted AS d
        ON d.ma_san_pham = i.ma_san_pham
    WHERE d.so_luong_ton <> i.so_luong_ton;
END;
~~~

**Important condition:** this example assumes `ma_san_pham` does not change during the UPDATE. If the key can be modified, joining the two sets on that key will fail to match. You need an immutable identifier or another audit mechanism.

### 18.2. Do Not Use a Scalar Variable Assuming inserted Has One Row

Flawed approach:

~~~sql
DECLARE @id VARCHAR(20);
SELECT @id = ma_san_pham FROM inserted;
-- Only logs or updates for a single @id.
~~~

If `inserted` contains 100 rows, scalar assignment captures only one arbitrary row and silently drops the rest. Write set-based logic using `INSERT ... SELECT`, `JOIN`, or `UPDATE ... FROM` as needed.

### 18.3. SET NOCOUNT ON

`SET NOCOUNT ON` suppresses extra "rows affected" messages emitted by statements inside the trigger, preventing client noise. It does not turn a trigger into a row-level trigger or handle auditing logic on its own.

### 18.4. SQL Server Has No Scalar OLD/NEW Row

Do not write `NEW.gia_ban` or `OLD.gia_ban` in T-SQL triggers as in PostgreSQL/SQLite/MySQL. All references to changed rows must use `inserted`/`deleted`.

## 19. SQL Server and Zero-Row UPDATEs

With the statement:

~~~sql
UPDATE dbo.san_pham
SET gia_ban = gia_ban * 1.10
WHERE ma_san_pham = 'P99';
~~~

the AFTER UPDATE trigger can still fire even though zero rows matched. Both `inserted` and `deleted` are empty.

To process only when rows are present:

~~~sql
IF NOT EXISTS (SELECT 1 FROM inserted)
    RETURN;
~~~

If you want to log **once for every UPDATE statement**, including 0-row ones, omit `RETURN` and select `COUNT_BIG(*)` from `inserted` to record 0.

### 19.1. Single-Count Example

~~~sql
CREATE TRIGGER dbo.trg_dem_update_sqlserver
ON dbo.san_pham
AFTER UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.log_batch_sqlserver (
        table_name, affected_rows
    )
    SELECT
        'san_pham',
        COUNT_BIG(*)
    FROM inserted;
END;
~~~

This example assumes `log_batch_sqlserver` already exists. `COUNT_BIG(*)` from `inserted` accurately reflects the number of rows in the UPDATE's new set. Do not assume `@@ROWCOUNT` after running additional SQL statements inside the trigger body still holds the original statement's row count.

### 19.2. The UPDATE(column) Function

~~~sql
IF UPDATE(so_luong_ton)
BEGIN
    -- Handle according to column policy
END;
~~~

indicates whether the column was referenced in the operation per SQL Server semantics; **it does not assert that the column's value actually changed**. To audit actual changes, compare `deleted` and `inserted`.

### 19.3. AFTER and INSTEAD OF

SQL Server supports AFTER triggers on tables per engine rules and INSTEAD OF triggers on tables/views in supported contexts. Both operate on the `inserted`/`deleted` sets and do not become `FOR EACH ROW` simply because only one row was touched.

## 20. MySQL: Row-Level DML Triggers Only

MySQL supports:

~~~sql
CREATE TRIGGER ...
BEFORE INSERT ON ... FOR EACH ROW ...
~~~

or:

~~~sql
CREATE TRIGGER ...
AFTER UPDATE ON ... FOR EACH ROW ...
~~~

MySQL **does not support general statement-level DML triggers** like PostgreSQL/Oracle's `FOR EACH STATEMENT`.

### 20.1. Stock Audit via AFTER ROW

~~~sql
DELIMITER //

CREATE TRIGGER trg_mysql_log_ton
AFTER UPDATE ON san_pham
FOR EACH ROW
BEGIN
    IF OLD.so_luong_ton <> NEW.so_luong_ton THEN
        INSERT INTO log_ton_mysql (
            ma_san_pham, old_stock, new_stock
        )
        VALUES (
            NEW.ma_san_pham,
            OLD.so_luong_ton,
            NEW.so_luong_ton
        );
    END IF;
END//

DELIMITER ;
~~~

**DELIMITER** is a common MySQL client command for entering multi-semicolon trigger bodies, not a standard server SQL clause handled identically everywhere.

### 20.2. BEFORE ROW Modifying NEW

~~~sql
DELIMITER //

CREATE TRIGGER trg_mysql_trim_ten
BEFORE INSERT ON san_pham
FOR EACH ROW
BEGIN
    SET NEW.ten_san_pham = TRIM(NEW.ten_san_pham);
END//

DELIMITER ;
~~~

`SET NEW` works in BEFORE triggers per MySQL rules; AFTER triggers cannot use `SET NEW` to modify rows already written.

### 20.3. Trigger Preventing Negative Stock

~~~sql
DELIMITER //

CREATE TRIGGER trg_mysql_check_ton
BEFORE UPDATE ON san_pham
FOR EACH ROW
BEGIN
    IF NEW.so_luong_ton < 0 THEN
        SIGNAL SQLSTATE '45000'
            SET MESSAGE_TEXT = 'Stock cannot be negative';
    END IF;
END//

DELIMITER ;
~~~

If you only need to prevent negative stock, prefer a CHECK constraint on versions/engines that enforce it properly. The trigger here illustrates `SIGNAL`.

### 20.4. Updating the Triggering Table

MySQL restricts triggers and stored functions from modifying the same table currently used by the triggering statement. A trigger on `san_pham` attempting to UPDATE `san_pham` can fail with errors like **ERROR 1442**. To normalize values on the new row, use `SET NEW` in a BEFORE trigger when appropriate or adjust the original UPDATE statement.

### 20.5. Need One Log Entry per Statement?

You cannot rely on `FOR EACH STATEMENT` in MySQL. Use a stored procedure/service, transaction, and a batch log table with `request_id`; or group row audits by `batch_id` and process downstream. **The number of row-trigger invocations is not the number of business requests.**

## 21. SQLite: Row Triggers and INSTEAD OF on Views

SQLite only supports row-level DML triggers in the standard model, with no general `FOR EACH STATEMENT`.

Example:

~~~sql
CREATE TABLE log_ton_sqlite (
    log_id INTEGER PRIMARY KEY,
    ma_san_pham TEXT,
    old_stock INTEGER,
    new_stock INTEGER
);
~~~

~~~sql
CREATE TRIGGER trg_sqlite_log_ton
AFTER UPDATE OF so_luong_ton ON san_pham
FOR EACH ROW
WHEN OLD.so_luong_ton IS NOT NEW.so_luong_ton
BEGIN
    INSERT INTO log_ton_sqlite (
        ma_san_pham, old_stock, new_stock
    )
    VALUES (
        NEW.ma_san_pham,
        OLD.so_luong_ton,
        NEW.so_luong_ton
    );
END;
~~~

### 21.1. WHEN Checking Changed Values

SQLite supports `WHEN` and `IS`/`IS NOT` operators with NULL-safe semantics. For NOT NULL columns like `so_luong_ton`, `<>` also works. If an UPDATE targets 4 rows, the trigger is evaluated for all 4 rows, though `WHEN` skips the body when `OLD=NEW`.

### 21.2. RAISE for Signaling Errors

~~~sql
CREATE TRIGGER trg_sqlite_check_ton
BEFORE UPDATE OF so_luong_ton ON san_pham
FOR EACH ROW
WHEN NEW.so_luong_ton < 0
BEGIN
    SELECT RAISE(ABORT, 'Stock cannot be negative');
END;
~~~

SQLite provides several `RAISE` forms with different rollback/conflict consequences; here `RAISE(ABORT, ...)` illustrates rejecting the operation.

### 21.3. SQLite Views Are Read-Only by Default

To INSERT/UPDATE/DELETE through a SQLite view, an **INSTEAD OF trigger** is typically required. That trigger still processes per row according to view logic, not as a statement trigger.

### 21.4. Row Counts on Views

SQLite's change-reporting API has specific behavior for DML through INSTEAD OF triggers on views. Do not assume `sqlite3_changes()` automatically reflects every UPDATE inside the trigger the same way as a direct base-table update; inspect the underlying data or designed audit records when exact counts matter.

## 22. Comparing Scope Across Five DBMSs

| Aspect | PostgreSQL | Oracle | SQL Server | MySQL | SQLite |
|---|---|---|---|---|---|
| Row-level DML trigger | Yes | Yes | No equivalent syntax | Yes | Yes |
| Statement-level DML trigger | Yes | Yes | Yes, DML triggers are statement-based by default | No | No |
| BEFORE ROW | Yes | Yes | Not in this model | Yes | Yes |
| AFTER ROW | Yes | Yes | Not in this model | Yes | Yes |
| AFTER STATEMENT | Yes | Yes | AFTER trigger processes set per statement | No | No |
| Per-row values | OLD/NEW | :OLD/:NEW | Set-based inserted/deleted | OLD/NEW | OLD/NEW |
| Changed row set | Transition tables under conditions | Compound trigger/collection | inserted/deleted | No statement transition tables | No statement transition tables |
| INSTEAD OF view | Yes, per row | Yes, per row | Yes, per statement | No equivalent | Yes, per row |
| 0-row DML statement | Statement trigger can run | Statement trigger can run | Trigger can run with empty sets | Row trigger does not run | Row trigger does not run |
| Specific risk | RETURN/transition restrictions | Mutating table | Missing rows from inserted | Modifying triggering table | Read-only views/row triggers |

This table is an overview. Scenarios such as MERGE, ON CONFLICT, partitioning, foreign tables, cascading actions, disabled triggers, and different versions can have specific nuances.

## 23. When Should You Use a Row Trigger?

Use it when the action is **a property of each individual entity**:

1. Log an audit entry only when `old_price` differs from `new_price`.
2. Prevent status transitions from CANCELLED to ACTIVE.
3. Normalize product names before saving.
4. Populate a metadata field on the row itself.
5. Write one log record per customer record modification.
6. Validate a condition based on the OLD/NEW pair.

### 23.1. Row Triggers Do Not Automatically Solve Multi-Row Rules

If business logic requires "the total credit limit across all orders of the same customer must not exceed 100 million," a row trigger reading the sum can suffer concurrency races or mutating-table restrictions. Proper transaction/locking/constraint or counter designs are required, not just putting a trigger around the table.

## 24. When Should You Use a Statement Trigger?

Use it when the action attaches to **the entire statement**:

1. Write one audit event "ran an UPDATE."
2. Aggregate the row count of a batch update.
3. Record total stock delta from a transition set.
4. Perform a single `INSERT ... SELECT` from `changed_rows`.
5. Write one outbox event per batch if the batch is a single SQL statement.
6. Run post-processing logic once after changing many rows.

### 24.1. Statement Triggers Are Not Automatically More Efficient

If the body performs a massive JOIN or a full-table `SELECT COUNT(*)`, execution can take longer than many simple row triggers. Running once does not equate to negligible cost.

### 24.2. Statement Trigger Does Not Mean Once per Business Operation

If a service splits a 10,000-row batch into 100 UPDATE statements, the statement trigger fires 100 times. To emit **one event for the entire business request**, use `request_id`/batch tables/service orchestration.

## 25. Row-Level vs. Statement-Level Auditing

Suppose stock increases by 5 for four ACTIVE products.

**Row-level audit:**

| Code | Old stock | New stock |
|---|---:|---:|
| P01 | 10 | 15 |
| P02 | 5 | 10 |
| P03 | 0 | 5 |
| P05 | 8 | 13 |

**Statement-level audit:**

~~~text
action = UPDATE_STOCK
affected_rows = 4
sum_old_stock = 23
sum_new_stock = 43
delta = +20
~~~

These two forms answer **two different questions**. Row auditing tracks each entity; statement auditing tracks overall activity.

### 25.1. An UPDATE Assigning the Same Value

If 100 rows are targeted, but only 40 values actually change:
- "Rows targeted/affected" may be reported as 100 depending on the mechanism.
- "Changed values" is 40 based on the defined OLD/NEW comparison.
- Distinguish matched rows, changed rows, and row counts per DBMS/driver.

### 25.2. Auditing at Both Levels

PostgreSQL can use a row trigger for details and a statement trigger for totals, or a statement trigger with transition tables to write both logs. SQL Server can use one set-based trigger for both detail and summary logs. Oracle can use a compound trigger. MySQL/SQLite may need API/batch logging outside row triggers.

## 26. Triggers and Transactions

DML, triggers, and any INSERT/UPDATE executed by triggers normally share the same transaction per DBMS semantics, barring special mechanisms.

Example:

~~~text
BEGIN TRANSACTION
   UPDATE san_pham
      -> trigger writes audit
   INSERT don_hang
   COMMIT if all steps succeed
   ROLLBACK if an error occurs
~~~

If the transaction rolls back, transactional audit rows also roll back. **AFTER does not mean after COMMIT.**

### 26.1. Trigger Errors Can Abort Operations

DBMSs raise errors through different mechanisms:
- PostgreSQL: `RAISE EXCEPTION`.
- Oracle: `RAISE_APPLICATION_ERROR`.
- SQL Server: `THROW` or appropriate error mechanisms.
- MySQL: `SIGNAL`.
- SQLite: `RAISE(ABORT,...)`.

When a trigger errors, rollback scope and transaction state depend on the DBMS, configuration, and error form. Applications must handle exceptions and transaction states properly; never assume only a single row is skipped.

### 26.2. Triggers Should Not Directly Send HTTP/Email/Payments

If a trigger sends an email and a subsequent INSERT/UPDATE fails and rolls back, the email **cannot be recalled**. When external integration is required:

1. Write an outbox row inside the same business transaction.
2. Commit both business data and the outbox row.
3. An external worker dispatches the message.
4. Use idempotency keys, retries, and consumer deduplication.

That ensures external signals follow durable data, though the system must still handle cases where the worker sends successfully before failing to record the acknowledgment.

## 27. Concurrency and Locking

Triggers do not automatically solve concurrent update anomalies. Two transactions can both read stock = 10, compute absolute targets 8 and 7, and overwrite each other.

Prefer conditional relative UPDATEs in the DB:

~~~sql
UPDATE san_pham
SET so_luong_ton = so_luong_ton - :qty,
    phien_ban = phien_ban + 1
WHERE ma_san_pham = :id
  AND so_luong_ton >= :qty
  AND phien_ban = :expected_version;
~~~

In the application:
- Validate `qty > 0`.
- Check affected row counts.
- Enforce `CHECK stock>=0`.
- Use transactions and retry appropriately on deadlock/serialization failure.
- Record audits via triggers if desired.

### 27.1. Triggers Reading Multiple Rows Do Not Enforce Global Invariants Automatically

If a trigger computes `SUM` over unpaid orders to enforce a credit limit, two transactions can both observe the sum before either commits and exceed the limit. Proper isolation/locks or schema/counter designs are needed to guarantee invariants.

### 27.2. Triggers Extend Lock Hold Duration

If every UPDATE triggers multiple log inserts or queries on other tables, transactions stay open longer, increasing contention and deadlocks. For critical workloads, benchmark under realistic concurrency.

## 28. Recursion and Nested Triggers

An AFTER UPDATE trigger on `san_pham` that issues another UPDATE on `san_pham` can cause a loop:

~~~text
UPDATE san_pham
 -> AFTER UPDATE trigger
    -> UPDATE san_pham
       -> AFTER UPDATE trigger
          -> ...
~~~

DBMS policies vary: some limit recursion/nesting, MySQL restricts updating the triggering table, Oracle enforces mutating-table rules, and PostgreSQL may need guards/proper layering.

### 28.1. Better Design Patterns

- To adjust `NEW.ten_san_pham`, use BEFORE ROW where supported.
- To increment `phien_ban`, include it in the business UPDATE or a reliable versioning mechanism.
- To audit, write to a **separate audit table**, avoiding audit triggers modifying the source table.
- If nested triggers are genuinely required, add explicit guards and test recursion depth and rollbacks.

## 29. Constraints First, Triggers Second

Many requirements are solved directly by constraints:

| Requirement | Generally preferred solution |
|---|---|
| Non-negative stock | CHECK |
| Non-negative price | CHECK |
| Unique product code | PRIMARY KEY/UNIQUE |
| Customer ID exists | FOREIGN KEY |
| Required field | NOT NULL |
| Value derived from other columns | Generated/computed column when suitable |
| Row-by-row change history | Row trigger or statement trigger with changed set |
| One event per DML statement | Statement trigger/API |
| Sending events to external systems | Outbox + worker |
| Multi-step approval workflow | Service/procedure |
| Tenant authorization | GRANT/RLS/server identity |

Triggers can add behavior constraints cannot express, but should never replace simple invariants with custom logic prone to concurrency bugs.

### 29.1. UNIQUE Cannot Be Replaced by SELECT in a Trigger

Two transactions can both SELECT "no code P01 yet" and both INSERT. A trigger checking `EXISTS` can still hit a race without external protection. A UNIQUE constraint is the proper layer to prevent duplicate keys.

## 30. Triggers on Views

When a view joins multiple tables, an UPDATE through the view may lack an automatic mapping back to base tables. An INSTEAD OF trigger can intercept the operation and update the underlying tables.

However, one view row in a JOIN does not always correspond to one base-table row. If an employee joins with multiple detail rows, that employee appears multiple times. An INSTEAD OF ROW trigger may fire repeatedly for the same employee; updating the employee repeatedly yields wrong logic.

In SQL Server, `inserted`/`deleted` hold the **affected view row set**; use proper joins/keys and handle duplicates intentionally.

### 30.1. Do Not Silently Ignore Unsupported Columns

If a view trigger only permits updating `luong`, yet a client sets `ten_phong`, the trigger should **explicitly reject** it or implement valid updates—never succeed silently while discarding changes.

## 31. Multi-Row INSERT and Multi-Row DELETE

An `INSERT ... SELECT` inserting 100 rows in one SQL statement:
- Row INSERT trigger can run 100 times.
- Statement INSERT trigger can run once.
- SQL Server `inserted` holds 100 rows.

A DELETE removing 20 rows:
- Row DELETE trigger sees OLD for each deleted row.
- Statement DELETE trigger can access the OLD/`deleted` set per DBMS mechanism.

### 31.1. Zero-Row Cases Must Be Tested for INSERT/DELETE

An `INSERT ... SELECT` returning 0 rows or a `DELETE WHERE` matching nothing can still fire statement triggers on supporting engines. Row triggers have no rows to act upon. For per-row change logs, avoid writing data-change audits for an empty set.

### 31.2. TRUNCATE Is Not DELETE

TRUNCATE has distinct semantics and typically does not fire DELETE row triggers like row-by-row DELETE. PostgreSQL offers statement-level TRUNCATE triggers; SQL Server and MySQL TRUNCATE do not fire standard DELETE triggers. When deletion auditing is mandatory, enforce separate TRUNCATE permissions and procedures.

### 31.3. Cascades

`FOREIGN KEY ON DELETE/UPDATE CASCADE` propagates modifications to child tables. Triggers on parent/child tables fire according to DBMS rules; never assume a parent DELETE only triggers a single trigger on the parent table itself.

## 32. MERGE/UPSERT and Invocation Counts

An UPSERT statement may take a **proposed INSERT** path, detect a conflict, and switch to an **UPDATE**. MERGE statements can mix INSERT/UPDATE/DELETE branches. Thus, trigger firing counts cannot be guessed solely from the visible SQL statement.

### 32.1. PostgreSQL ON CONFLICT DO UPDATE

PostgreSQL has specific firing rules for row and statement triggers on `INSERT ... ON CONFLICT DO UPDATE`. Both INSERT and UPDATE triggers can be involved in the same statement, even when one branch ends up modifying zero rows. Test conflict paths, RETURNING, and auditing on your exact version.

### 32.2. MySQL ON DUPLICATE KEY UPDATE

MySQL fires specific combinations of INSERT and UPDATE triggers when a proposed insert encounters a unique conflict. Never assume "one input row → only one UPDATE trigger event" without verifying.

### 32.3. SQL Server MERGE

MERGE can fire AFTER triggers corresponding to INSERT/UPDATE/DELETE actions; never rely on the firing order between actions to orchestrate sequential business rules.

### 32.4. Oracle MERGE

Oracle MERGE combines conditional INSERT and UPDATE, firing associated triggers per Oracle rules and data, and can raise unstable source errors when multiple source rows match one target row. Test invocation counts and event types in a real environment.

### 32.5. Minimal UPSERT Test Suite

- Insert a new key.
- Conflict resulting in UPDATE.
- Conflict where values remain unchanged.
- Duplicate keys in source data.
- Statement modifying zero rows.
- Retry of the same request.
- Rollback.
- Interactions with other triggers on the same events.

## 33. Triggers on Partitioned Tables

When a table is partitioned, triggers declared on the parent table versus child partitions can behave differently. An UPDATE moving a row from one partition to another may also be implemented internally via operations with specific trigger rules.

Do not assume from regular tables that:
- Every statement trigger on child partitions runs when DML targets the parent table.
- Moving a row across partitions emits only a single UPDATE event.
- Triggers attached to views/partitions share identical OLD/NEW semantics with regular tables.

Always verify:
1. Which object receives the DML.
2. Whether triggers are defined on parent, child, or view.
3. Which tables are actually affected by DML.
4. Which events fire during row movement.
5. Your DBMS version and partitioning policies.

## 34. Ordering of Multiple Triggers

A table can have multiple BEFORE UPDATE triggers and multiple AFTER UPDATE triggers. Ordering rules differ across DBMSs; some rely on alphabetical names or configuration mechanisms, while others offer explicit ordering options.

Example:
- Trigger A normalizes email addresses.
- Trigger B writes email audit logs.

If both share the same timing, does the audit observe before or after normalization? Never guess without verifying order and semantics.

### 34.1. Reducing Order Dependencies

- Modify NEW in BEFORE ROW, and audit finalized OLD/NEW in AFTER.
- If two steps must follow a strict order, consider merging them into one trigger or procedure.
- Use constraints instead of circularly dependent triggers.
- Test with multiple triggers registered on the same event.
- Never rely on the processing order of **rows** within a single UPDATE statement.

## 35. Performance When Triggers Run on Large Batches

Suppose:

~~~sql
UPDATE san_pham
SET gia_ban = gia_ban * 1.02
WHERE trang_thai = 'ACTIVE';
~~~

and this statement affects 500,000 rows.

### 35.1. Per-Row Costs

If a per-row trigger:
- Reads OLD/NEW.
- SELECTs from another table.
- INSERTs an audit row.
- Calls a computation function.
- Holds locks and writes transaction logs.

the total secondary workload grows massive. An N+1 query pattern can emerge right inside the database.

### 35.2. Set-Based Auditing

PostgreSQL AFTER STATEMENT with transition tables or SQL Server with `inserted`/`deleted` can execute:

~~~sql
INSERT INTO audit_table (...)
SELECT ...
FROM changed_rows
WHERE old_value <> new_value;
~~~

This is an illustrative pattern, not copy-paste SQL for all DBMSs. The benefit is avoiding repeated body invocations and leveraging set-based execution, though I/O and logging costs still apply.

### 35.3. Statement Triggers Are Not Free

A statement-level trigger running a full-table `SELECT COUNT(*)` or an unindexed JOIN across millions of rows can still be very expensive. Body invocation count is only one factor, **not the total cost**.

### 35.4. Optimizing in the Right Direction

- Audit only the required columns.
- Filter OLD/NEW for actual value changes.
- Avoid redundant queries inside each row invocation.
- Avoid oversized JSON payloads and sensitive data.
- Place appropriate indexes on audit tables.
- Measure actual runtime, CPU, I/O, WAL/redo, and contention.
- When switching to statement triggers, verify the logic still covers every row properly.

## 36. What Fields Does an Audit Need?

A sensible audit record may include:

~~~text
audit_id
event_type
table_name
business_key
old_value
new_value
actor_or_service
request_id
transaction_or_batch_id
recorded_at
schema_version
~~~

Not every audit needs full OLD/NEW JSON snapshots. Balance:
- Investigation and recovery capability.
- Storage footprint.
- Write overhead.
- Sensitive data and retention policies.
- Audit table access privileges.
- Consistency with committed data.

### 36.1. Actor Identity

In applications sharing a single DB account, `CURRENT_USER` inside a trigger may just be the service account rather than the end operator. If a business actor is needed, pass trusted context through the application/session or use a separate audit mechanism without letting clients spoof it.

### 36.2. Auditing Inside the Transaction

If audits are inserted by triggers within the same transaction, rollback reverts the audit. This is right for logging **committed changes**, but unsuitable if the goal is recording every rejected update attempt; use another security/audit channel for unsuccessful attempts.

## 37. Java/JDBC and Triggers

A Java application executes:

~~~java
String sql = """
    UPDATE san_pham
    SET so_luong_ton = so_luong_ton - ?,
        phien_ban = phien_ban + 1
    WHERE ma_san_pham = ?
      AND so_luong_ton >= ?
      AND phien_ban = ?
    """;

int qty = 2;
String productId = "P01";
int expectedVersion = 3;

if (qty <= 0) {
    throw new IllegalArgumentException("Quantity must be positive");
}

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, qty);
    ps.setString(2, productId);
    ps.setInt(3, qty);
    ps.setInt(4, expectedVersion);

    int count = ps.executeUpdate();
    if (count != 1) {
        throw new IllegalStateException(
            "Insufficient stock, not found, or version mismatch"
        );
    }
}
~~~

Triggers on `san_pham`, if any, are executed automatically by the DBMS; Java does not invoke them explicitly.

### 37.1. Never Ignore Row Counts

An UPDATE may match 0 rows due to insufficient stock, wrong version, or non-existent ID. Absence of a SQL error does not imply business success.

Reported row counts can carry matched vs. changed semantics depending on DBMS/driver, and triggers/views can complicate responses. Validate row-count expectations against your exact SQL statement and environment.

### 37.2. Multi-Step Transactions

If deducting stock must accompany inserting an order, both operations should live in the same DB transaction when sharing the data source. An audit trigger cannot replace transaction boundaries.

### 37.3. JDBC Batching

A Java `executeBatch()` call may be executed by the driver as multiple SQL statements or rewritten/batched, depending on driver and configuration. Statement-level triggers fire according to the actual DML statements executed by the DBMS, not always strictly once per Java API call.

## 38. Triggers and Multi-Tenant Data

Suppose two tenants both have product code `P01`. An audit trigger must capture the full key:

~~~text
tenant_id
ma_san_pham
old_stock
new_stock
~~~

Recording only `ma_san_pham` risks mixing changes from `T1/P01` and `T2/P01`.

Similarly, triggers updating related data must use the **full business key**, not just the product code. Authorization and tenant scoping via server logic/RLS must be enforced properly; triggers do not inherently prevent a client from tampering across tenants.

### 38.1. SECURITY DEFINER/INVOKER and Privileges

DBMSs differ in owner/definer/invoker execution models; trigger/function execution rights and audit table access may differ from the user issuing the UPDATE. Check least-privilege principles, `search_path`/schema resolution, and privilege escalation risks.

## 39. Mandatory Test Suite

| Case | Verification |
|---|---|
| Single-row UPDATE | Row=1, statement=1 |
| Four-row UPDATE | Row=4, statement=1 |
| Non-matching UPDATE | Row=0, statement-level handles empty set |
| Four single-row UPDATEs | Statement trigger fires four times |
| 100-row INSERT | Row=100, statement=1 |
| Multi-row DELETE | OLD/`deleted` accurate |
| UPDATE assigning old price | Trigger fires, check whether audit is desired |
| UPDATE OF column | Distinct from value-changed check |
| BEFORE ROW modifying NEW | Written row matches expectation |
| AFTER ROW audit | Accurate OLD/NEW |
| PostgreSQL transition tables | Accurate row counts and sums |
| Oracle compound trigger | Counter correct for 0/1/n |
| Oracle mutating table | No invalid SELECT on mutating table |
| SQL Server multi-row inserted | Never uses scalar assignment for one row |
| SQL Server 0 rows | `IF RETURN` or log zero per policy |
| MySQL no FOR EACH STATEMENT | Uses API/batch if needed |
| MySQL same table in trigger | No recursion/ERROR 1442 |
| SQLite WHEN | Skips logging when unchanged |
| SQLite view INSTEAD OF | Base table actually updates |
| Trigger error | Proper rollback/transaction state |
| Nested triggers | No infinite loops |
| Two concurrent transactions | No lost updates |
| Request retry | No duplicate side effects |
| MERGE/UPSERT | Correct trigger branches fire |
| TRUNCATE | No unintended audit gaps |
| FK cascade | Related triggers behave properly |
| Multi-tenant | Keys never cross-contaminate |
| Sensitive data | Audits never leak beyond policy |
| 100k-row batch | Benchmark CPU/IO/log/locks |
| Disable/enable trigger | Controlled operational procedure |
| Schema change | Triggers remain valid |

## 40. Common Mistakes

| Mistake | Consequence | Solution |
|---|---|---|
| Thinking an UPDATE always edits one row | Miscounting trigger fires | Think in SQL sets |
| Thinking AFTER means statement-level | Confuses timing and scope | Keep the two axes separate |
| Thinking a statement trigger runs n times | Duplicate audit assumptions | Once per statement |
| Forgetting the 0-row case | Missing logs or wrong counts | Test empty sets |
| Assuming MySQL has statement triggers | Unsupported SQL | Use row triggers or API |
| Using scalar OLD/NEW on SQL Server | Ignores `inserted`/`deleted` sets | Write set-based SQL |
| Selecting a scalar from `inserted` | Drops multiple rows | Use `INSERT SELECT`/`JOIN` |
| Using COUNT after extra SQL in a trigger | Wrong row count | Count the appropriate pseudo-table |
| Accessing OLD in INSERT | No old row exists | Use NEW |
| Accessing NEW in DELETE | No new row exists | Use OLD |
| Skipping OLD/NEW comparison in audits | Logs unchanged values | Use NULL-safe comparison |
| Thinking UPDATE OF means value changed | Spurious logs | Compare old vs. new |
| Returning NULL arbitrarily in PG BEFORE | Silently drops rows | RETURN NEW when writing |
| Oracle row trigger selecting mutating table | ORA-04091 | Use compound trigger/constraints |
| MySQL trigger updating triggering table | ERROR 1442 / flawed design | Use SET NEW or adjust source DML |
| Self-calling triggers | Recursion/deadlocks | Add guards/avoid loops |
| Relying on row processing order | Non-deterministic behavior | Use sequences/set logic |
| Sending HTTP from triggers | Non-rollbackable side effects | Use outbox |
| Auditing all sensitive fields | Data exposure | Whitelist and enforce retention |
| Replacing UNIQUE with triggers | Race conditions | Use UNIQUE constraint |
| Replacing optimistic locking with triggers | Lost updates | Use version predicates |
| Statement trigger counting 0 as 1 change | Misleading audit | COUNT the changed set |
| Confusing statement with transaction | Miscounting business events | Use request/batch IDs |
| Treating TRUNCATE like DELETE | Skips DELETE triggers | Separate process |
| Not testing MERGE | Unexpected trigger events | Test every branch |
| Not benchmarking large batches | Long transactions | Use set-based/optimization |
| View trigger ignoring columns | Client assumes success | Reject explicitly |
| No documentation | Hidden side effects | Publish diagrams/policies |

## 41. Practice Exercises with Answers

Each exercise is independent and starts from the initial data and model unless noted otherwise. Run DML commands only in a test environment.

### Exercise 1 — One Row

UPDATE exactly P01. How many times do row and statement triggers run?

<details>
<summary>Answer</summary>

Row=**1**, statement=**1** on a DBMS that has both types.

</details>

### Exercise 2 — Four Rows

One UPDATE matches four ACTIVE products. How many times do row and statement triggers run?

<details>
<summary>Answer</summary>

Row=**4**; statement=**1**.

</details>

### Exercise 3 — Zero Rows

`UPDATE WHERE ma_san_pham='P99'` matches no data. Compare row vs. statement triggers.

<details>
<summary>Answer</summary>

Row=**0**; statement-level triggers can run **1** time on PostgreSQL/Oracle/SQL Server, even though the changed set is empty.

</details>

### Exercise 4 — Four UPDATE Statements

Four separate UPDATE statements, one row each. Does a statement trigger run once or four times?

<details>
<summary>Answer</summary>

**Four times**, once per DML statement.

</details>

### Exercise 5 — BEFORE vs. ROW

Does BEFORE indicate invocation count or timing?

<details>
<summary>Answer</summary>

**Timing.** FOR EACH ROW / FOR EACH STATEMENT determines granularity.

</details>

### Exercise 6 — UPDATE OLD/NEW

P01 has stock 10, updated down to 8. What do row triggers see for OLD/NEW?

<details>
<summary>Answer</summary>

OLD.stock=10, NEW.stock=8 (exact syntax varies by DBMS).

</details>

### Exercise 7 — INSERT OLD

In a row INSERT trigger, is there an OLD record for the non-existent row?

<details>
<summary>Answer</summary>

**No.** NEW is available for the inserted record.

</details>

### Exercise 8 — DELETE NEW

In a row DELETE trigger, is there a NEW record for the deleted row?

<details>
<summary>Answer</summary>

**No.** Use OLD.

</details>

### Exercise 9 — Setting the Same Price

Can `UPDATE SET gia_ban=gia_ban` fire a row UPDATE trigger?

<details>
<summary>Answer</summary>

**Yes**, if the row is in the UPDATE set. If you only want to log actual changes, compare `OLD.gia_ban` and `NEW.gia_ban`.

</details>

### Exercise 10 — PostgreSQL Row Trigger

Write a skeleton `CREATE TRIGGER AFTER UPDATE` per row.

<details>
<summary>Answer</summary>

~~~sql
CREATE TRIGGER trg_example
AFTER UPDATE ON san_pham
FOR EACH ROW
EXECUTE FUNCTION fn_example();
~~~

`fn_example` must be a valid trigger function.

</details>

### Exercise 11 — PostgreSQL Statement Trigger

Write a skeleton statement-level `AFTER UPDATE` trigger.

<details>
<summary>Answer</summary>

~~~sql
CREATE TRIGGER trg_example_stmt
AFTER UPDATE ON san_pham
FOR EACH STATEMENT
EXECUTE FUNCTION fn_example_stmt();
~~~

</details>

### Exercise 12 — PostgreSQL RETURN NULL

What effect can returning NULL from a BEFORE ROW trigger have?

<details>
<summary>Answer</summary>

It can **skip the operation for that row**. Return `RETURN NEW` to proceed with writing the validated/modified new row.

</details>

### Exercise 13 — PostgreSQL Transition Tables

What syntax lets a statement trigger inspect all OLD/NEW rows of an UPDATE?

<details>
<summary>Answer</summary>

~~~sql
REFERENCING OLD TABLE AS old_rows
            NEW TABLE AS new_rows
FOR EACH STATEMENT
~~~

in a valid `AFTER UPDATE` trigger per PostgreSQL rules.

</details>

### Exercise 14 — Empty Transition Table

If an UPDATE matches zero rows, what does `COUNT(*) FROM new_rows` return?

<details>
<summary>Answer</summary>

**0**, even though the statement trigger still runs.

</details>

### Exercise 15 — Oracle OLD/NEW

What prefix does Oracle use before OLD/NEW in row triggers?

<details>
<summary>Answer</summary>

Use **:OLD.col** and **:NEW.col**.

</details>

### Exercise 16 — Oracle Statement Trigger

In Oracle, a DML trigger omitting FOR EACH ROW is typically which type?

<details>
<summary>Answer</summary>

**Statement-level trigger**, in the standard DML model.

</details>

### Exercise 17 — Compound Trigger

To count 4 rows in AFTER EACH ROW and log once in AFTER STATEMENT, which Oracle feature is used?

<details>
<summary>Answer</summary>

A **compound trigger** with a counter variable shared within a single DML statement.

</details>

### Exercise 18 — Mutating Table

An Oracle row trigger running SELECT on `san_pham` while it is being updated can trigger which error?

<details>
<summary>Answer</summary>

**ORA-04091 (mutating table)**; use `:OLD`/`:NEW`, constraints, or an appropriate compound trigger.

</details>

### Exercise 19 — SQL Server Pseudo-Tables

What names does SQL Server use for old and new value sets?

<details>
<summary>Answer</summary>

**deleted** for old values, **inserted** for new values.

</details>

### Exercise 20 — SQL Server Multi-Row

Why is `SELECT @id=ma_san_pham FROM inserted` followed by logging only `@id` wrong?

<details>
<summary>Answer</summary>

Because `inserted` can contain multiple rows. A scalar variable holds only one value and can miss other rows. Use set-based `INSERT ... SELECT`/`JOIN`.

</details>

### Exercise 21 — SQL Server Zero Rows

To skip logging when `inserted` is empty, what do you write?

<details>
<summary>Answer</summary>

~~~sql
IF NOT EXISTS (SELECT 1 FROM inserted)
    RETURN;
~~~

Use only if 0-row statements do not need auditing.

</details>

### Exercise 22 — SQL Server UPDATE(column)

Does `IF UPDATE(so_luong_ton)` guarantee stock actually changed?

<details>
<summary>Answer</summary>

**No.** It reflects whether the column was targeted in the statement, without comparing old and new values. You must compare `inserted` against `deleted`.

</details>

### Exercise 23 — MySQL Statement Triggers

Does MySQL have general `FOR EACH STATEMENT` DML triggers?

<details>
<summary>Answer</summary>

**No.** MySQL has `FOR EACH ROW` DML triggers; use procedures/services/batch logging when one event per statement is needed.

</details>

### Exercise 24 — MySQL SET NEW

In a MySQL BEFORE INSERT trigger, how do you normalize the product name?

<details>
<summary>Answer</summary>

~~~sql
SET NEW.ten_san_pham = TRIM(NEW.ten_san_pham);
~~~

</details>

### Exercise 25 — MySQL Same Table

What risk does a trigger on `san_pham` updating `san_pham` carry?

<details>
<summary>Answer</summary>

It may be rejected by MySQL with **ERROR 1442**; modify NEW in a BEFORE trigger or perform the update in the original statement.

</details>

### Exercise 26 — SQLite

Does SQLite have `FOR EACH STATEMENT` DML triggers?

<details>
<summary>Answer</summary>

**No**, standard DML triggers are row-level. Use application services/procedures for statement-level auditing.

</details>

### Exercise 27 — SQLite WHEN

To log only when stock differs, what condition do you use?

<details>
<summary>Answer</summary>

~~~sql
WHEN OLD.so_luong_ton IS NOT NEW.so_luong_ton
~~~

using SQLite's null-safe syntax.

</details>

### Exercise 28 — INSTEAD OF

Do INSTEAD OF triggers always run once per SQL statement?

<details>
<summary>Answer</summary>

**No.** PostgreSQL/Oracle/SQLite run INSTEAD OF view triggers per row; SQL Server processes them per statement.

</details>

### Exercise 29 — AFTER and COMMIT

Once an AFTER trigger finishes, has the data been COMMITted?

<details>
<summary>Answer</summary>

**Not necessarily.** Triggers generally run inside the transaction before commit; a rollback can undo both the audit and DML within that transaction.

</details>

### Exercise 30 — Trigger Sending Email

Why shouldn't you send emails directly from an AFTER trigger?

<details>
<summary>Answer</summary>

Because ROLLBACK cannot recall a sent email. Use a transactional outbox and a worker dispatching after commit, with retries and idempotency.

</details>

### Exercise 31 — Constraint or Trigger?

To enforce `stock>=0`, choose CHECK or a trigger?

<details>
<summary>Answer</summary>

Prefer **CHECK(stock>=0)** when enforced properly by your DBMS/version; triggers can supplement other business rules but are unnecessary for simple invariants.

</details>

### Exercise 32 — Lost Update

Does an OLD/NEW audit trigger prevent two transactions from overwriting stock?

<details>
<summary>Answer</summary>

**No.** You need relative UPDATEs, `WHERE stock>=qty`/version predicates, proper transactions/isolation, and conflict handling.

</details>

### Exercise 33 — Multi-Statement Transaction

A transaction runs three UPDATEs. How many times does a statement trigger log?

<details>
<summary>Answer</summary>

Typically **three times** across the three UPDATE statements, not once for the transaction.

</details>

### Exercise 34 — TRUNCATE

Should you TRUNCATE a table when auditing relies on a DELETE ROW trigger?

<details>
<summary>Answer</summary>

**No**, unless another audit mechanism exists; TRUNCATE generally does not fire DELETE row triggers like regular DELETE.

</details>

### Exercise 35 — UPSERT

Why can one UPSERT fire multiple INSERT/UPDATE trigger types?

<details>
<summary>Answer</summary>

Because it involves a proposed insert branch and a conflict update branch per DBMS mechanics. Trigger firing depends on execution path, timing, and trigger kind; test on your exact version.

</details>

### Exercise 36 — Performance

Updating one million rows when a row trigger runs a SELECT on another table for every row—what is the risk?

<details>
<summary>Answer</summary>

Excessive CPU/I/O, locking, transaction log growth, and latency. Consider set-based processing, indexes, reducing per-row SQL, and benchmarking actual workloads.

</details>

### Exercise 37 — Recursion

What issue does an AFTER UPDATE on `san_pham` updating `san_pham` cause?

<details>
<summary>Answer</summary>

It can cause recursion, deadlocks, or DBMS errors. Use BEFORE to modify NEW when appropriate, or include versioning/formulas in the original DML.

</details>

### Exercise 38 — Audit Security

Why shouldn't you indiscriminately record every OLD/NEW column?

<details>
<summary>Answer</summary>

It can expose PII/secrets, waste storage, and complicate retention. Audit a whitelisted set of columns with least privilege and data protection policies.

</details>

### Exercise 39 — View Triggers

Why can an INSTEAD OF trigger on a JOIN view update the same base row multiple times?

<details>
<summary>Answer</summary>

Because one base row can appear across multiple rows in the JOIN output. Use unique keys, avoid duplicate effects, and handle sets properly per DBMS.

</details>

### Exercise 40 — Architecture Choice by DBMS

You need to log every old/new stock change plus one summary log with row count per UPDATE. What should you do on PostgreSQL and SQL Server?

<details>
<summary>Answer</summary>

**PostgreSQL:** a row trigger for detailed logs and a statement trigger with transition tables for totals; or handle both from the changed set inside a suitable statement trigger.

**SQL Server:** one AFTER UPDATE trigger using `inserted`/`deleted` to `INSERT SELECT` detailed logs and `COUNT_BIG(*)` for the summary log. Handle empty sets and unchanged values per policy.

</details>

### Exercise 41 — Mandatory Tests

What are the three minimum row counts to test when verifying a trigger?

<details>
<summary>Answer</summary>

**0, 1, and many rows**. Include INSERT/UPDATE/DELETE, unchanged values, errors, rollbacks, UPSERT, concurrent transactions, and retries.

</details>

### Exercise 42 — Capstone Problem

A batch updates 100 products, stock must never go negative, old/new audits are required, after commit one summary message per `batch_id` must be sent, and clients may retry. How do you design it?

<details>
<summary>Answer</summary>

1. `CHECK(stock>=0)` and validate `qty>0`.
2. Conditional stock/version UPDATE inside a transaction.
3. Audit each row using a row trigger or set-based statement trigger depending on the DBMS.
4. Write one outbox event keyed by `batch_id` within the same transaction.
5. Use a UNIQUE idempotency key to prevent duplicate processing.
6. Commit data + audit + outbox; a worker dispatches after commit.
7. Test rollbacks, mid-batch failures, retries, 0/1/100 rows, concurrent contention, and duplicate deliveries.

</details>

## 42. Controlled Trigger Design Process

**Step 1 — Define what the event means.** "An UPDATE ran" differs from "rows were targeted," "values changed," and "the business request committed."

**Step 2 — Choose granularity.** Per row if individual OLD/NEW values are needed; per statement if aggregates are needed; per request if a business event is needed. Do not conflate these scopes.

**Step 3 — Choose timing.** BEFORE to validate/modify NEW where supported; AFTER for auditing; INSTEAD OF for complex views.

**Step 4 — Account for the DBMS.** PostgreSQL/Oracle have row and statement triggers, SQL Server has statement-level DML triggers with `inserted`/`deleted`, and MySQL/SQLite are primarily row-level.

**Step 5 — Use constraints/transactions for invariants.** Audit triggers do not replace CHECK/UNIQUE/FOREIGN KEY/optimistic locking.

**Step 6 — Design set-based logic.** When using statement triggers, process the entire changed set—never fetch a single scalar and drop the rest.

**Step 7 — Control side effects.** No infinite self-updates, no direct HTTP calls, and no logging secrets.

**Step 8 — Test edge cases.** 0/1/n rows, NULLs, unchanged values, MERGE/UPSERT, TRUNCATE, FK cascades, rollbacks, and errors.

**Step 9 — Measure under load.** CPU, logical reads, log growth, transaction duration, locks, and deadlocks.

**Step 10 — Write operational documentation.** Which triggers attach to which tables/views, firing semantics, changed-column policy, log tables, privileges, error behavior, and authorized disable/enable procedures.

## 43. Key Takeaways

1. **Row-level triggers** fire once per affected row, not per UPDATE statement.
2. **Statement-level triggers** fire once per statement, potentially even when zero rows are affected on supporting DBMSs.
3. **One multi-row UPDATE** differs from **multiple individual UPDATEs** in statement-trigger firing counts.
4. **BEFORE/AFTER/INSTEAD OF** indicate timing/action replacement; **ROW/STATEMENT** indicate scope.
5. **OLD/NEW** belong to row context in PostgreSQL, Oracle, MySQL, and SQLite; SQL Server uses set-based **deleted/inserted**.
6. **PostgreSQL** provides FOR EACH ROW/STATEMENT, trigger functions, RETURN semantics, and transition tables.
7. **Oracle** provides `:OLD`/`:NEW`, statement triggers, and compound triggers; watch out for mutating-table/ORA-04091 errors.
8. **SQL Server** DML triggers operate per statement; process `inserted`/`deleted` set-based and never assume one row.
9. **MySQL** supports row-level DML triggers without general statement triggers, and restricts modifying the triggering table.
10. **SQLite** supports row triggers and INSTEAD OF triggers on views, without general statement-level DML triggers.
11. **An UPDATE reassigning the same value** can still fire UPDATE triggers. Compare OLD and NEW to audit actual changes.
12. **AFTER does not mean COMMIT**; triggers usually execute inside the transaction and can be rolled back.
13. **Triggers do not replace constraints, version predicates, locking, idempotency, or access control**.
14. **One business request** may execute multiple statements; a statement trigger is not automatically a per-request event.
15. **Triggers can slow down DML and extend lock duration**; pay special attention to row triggers on large batches.
16. **Never trigger external side effects directly** when consistency matters; use a transactional outbox.
17. **UPSERT, MERGE, TRUNCATE, FK cascades, partitions, and views** have distinct firing rules that must be verified per DBMS/version.
18. When designing, always answer: **"How many times does the trigger run, which rows does it see, what does it modify, and what do rollback/retry leave behind?"**

### Official Documentation by DBMS

When implementing in practice, consult the **exact version's** documentation:

- **PostgreSQL Documentation:** CREATE TRIGGER, Trigger Procedures, PL/pgSQL Trigger Functions, Transition Tables, Trigger Behavior, Partitioned Tables.
- **Oracle Database SQL Language Reference / PL/SQL Language Reference:** CREATE TRIGGER, DML Triggers, Compound Triggers, Mutating-Table Restrictions.
- **Microsoft Learn — SQL Server:** CREATE TRIGGER, DML Triggers, Use the inserted and deleted Tables, Trigger Nesting/Recursion, MERGE Trigger Behavior.
- **MySQL Reference Manual:** CREATE TRIGGER, Trigger Syntax, Stored Program Restrictions, SIGNAL, ON DUPLICATE KEY UPDATE.
- **SQLite Documentation:** CREATE TRIGGER, INSTEAD OF Triggers, RAISE(), Recursive Triggers, Transactions.
- **Java JDBC:** PreparedStatement, executeUpdate, batch execution, transaction management and row count.

**Final takeaway:** Do not choose a trigger simply because you see an INSERT, UPDATE, or DELETE statement. Choose based on **the scope you need to observe—a single row, a whole statement, or an entire business workflow**, use the right DBMS mechanism, and test 0-, 1-, and multi-row change sets. That is the foundation for accurate, controllable triggers that scale safely with data volume.

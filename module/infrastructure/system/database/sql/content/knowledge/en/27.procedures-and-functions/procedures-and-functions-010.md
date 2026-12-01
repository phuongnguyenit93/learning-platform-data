# Transaction Boundaries in Stored Procedures Across DBMSs

A stored procedure can execute multiple SQL statements: checking balances, updating two accounts, writing audit logs, and creating notifications. Yet the question that determines data consistency is not only "did the procedure write the right SQL?", but also **who is allowed to start, end, or roll back a transaction**.

Suppose the application invokes:

```text
BEGIN transaction in the application
    ├── UPDATE table A
    ├── CALL procedure that updates table B
    └── UPDATE table C
COMMIT transaction in the application
```

If the procedure **does not self-commit**, the application can expect A, B, and C to **succeed together or roll back together**. If instead the procedure executes `COMMIT` in the middle, the outcome varies significantly by DBMS:

- PostgreSQL may **reject transaction-termination statements** when `CALL` runs inside the caller's transaction block.
- SQL Server lets the procedure increment/decrement `@@TRANCOUNT`; an "inner" `COMMIT` does not necessarily commit durably if the caller still has an outer transaction open.
- MySQL may **implicitly end the caller's open transaction** when the procedure executes `START TRANSACTION`.
- Oracle may let a `COMMIT` inside a procedure **commit the caller's prior uncommitted changes on the same session**.
- Core SQLite **does not provide native SQL stored procedures like `CREATE PROCEDURE`**; transactions are managed by the application.

This lesson belongs to the **Database SQL** module, chapter **Procedures and Functions**. The examples explain per-DBMS mechanics, the boundary between procedures and functions, common bugs when the application owns the transaction, and how to design workflows that can be retried safely.

> **Key principle:** a stored procedure is **not automatically** a separate, independent, atomic transaction. The commit/rollback scope depends on **how it is invoked, the procedural language, the DBMS, and transaction ownership**.

The illustrative SQL snippets use **each engine's specific syntax**. Do not copy PostgreSQL's `CREATE PROCEDURE` syntax verbatim into MySQL, SQL Server, or Oracle.

## 1. Concepts to Distinguish

### 1.1. Procedures and Functions

A function is typically used to return a scalar value or a result set and can sometimes appear inside a `SELECT` expression. A procedure is typically invoked with a dedicated statement such as `CALL` or `EXEC` to execute a unit of work.

However, transaction-management capability **does not depend on the name alone**. Each DBMS enforces different rules:

| DBMS | Common procedure invocation | Transaction control capability inside a procedure |
|---|---|---|
| PostgreSQL | `CALL procedure_name(...)` | Supports `COMMIT`/`ROLLBACK` in **eligible call contexts**, with strict restrictions |
| SQL Server | `EXEC dbo.procedure_name ...` | Supports `BEGIN TRAN`, `COMMIT`, `ROLLBACK`; shares **the connection's transaction context** |
| MySQL | `CALL procedure_name(...)` | Supports `START TRANSACTION`, `COMMIT`, `ROLLBACK` in procedures, but **has no true nested transactions** |
| Oracle Database | PL/SQL block or `CALL` | Procedures can generally `COMMIT`/`ROLLBACK`; share the session transaction unless using an autonomous transaction |
| SQLite | No native SQL stored procedures | Application manages `BEGIN`/`COMMIT`/`ROLLBACK`; triggers are not stored procedures |

Whether a "function can or cannot commit" also depends on the DBMS, execution context, and special exceptions such as Oracle autonomous transactions. Never extrapolate PostgreSQL's rules to assume every function in every DBMS has the same permissions.

### 1.2. Transactions Live on the Connection, Not Per Procedure by Default

In most standard models, a procedure's SQL statements execute within the **current connection/transaction context**. For example:

```text
Connection C
  └── Transaction T
        ├── UPDATE accounts
        ├── CALL transfer_once(...)
        │    ├── UPDATE accounts
        │    └── INSERT ledger
        └── INSERT request_log
```

If the procedure does not end the transaction itself and all transactional DML statements run within the same transaction T, the caller can commit or roll back all of T according to DBMS rules.

**A procedure call does not automatically open an independent transaction**. To design atomicity, you must explicitly define who the **transaction owner** is.

### 1.3. Transaction Boundaries vs. Block Boundaries

In many procedural languages, the keyword `BEGIN` starts a **code block**, not a transaction.

For example, in PL/pgSQL:

```sql
CREATE OR REPLACE PROCEDURE example_proc()
LANGUAGE plpgsql
AS $$
BEGIN
    -- This is the BEGIN of a PL/pgSQL block.
    NULL;
END;
$$;
```

In MySQL, `BEGIN ... END` similarly wraps statements inside a stored procedure, while the statement that starts a transaction is `START TRANSACTION`.

In Oracle, `BEGIN ... END;` is ordinarily a PL/SQL block; Oracle starts a transaction implicitly upon the first transactional DML statement, not because of the block's `BEGIN` keyword.

SQL Server uses `BEGIN ... END` to group statements and `BEGIN TRANSACTION` to start a transaction. **Always read the full syntax**, not just the word BEGIN.

### 1.4. COMMIT, ROLLBACK, and SAVEPOINT

- `COMMIT`: confirms the changes of the current transaction according to the DBMS semantics.
- `ROLLBACK`: undoes the transaction or an explicitly permitted scope.
- `SAVEPOINT`: creates a marker allowing a **partial** rollback within a transaction, though it is not an independently committed transaction.
- `AUTOCOMMIT`: a client/connection or engine mode governing whether individual statements are committed automatically when no explicit transaction is active.

A **savepoint** does not guarantee that the work inside it is persisted independently of the outer transaction. If the outer transaction rolls back, uncommitted changes after the savepoint are rolled back as well.

## 2. Two Transaction Ownership Contracts

Before writing a procedure, choose one of two explicit contracts.

### 2.1. Caller-Owned: The Procedure Does Not Commit

```text
Application:
  BEGIN
  UPDATE A
  CALL procedure (UPDATE B, INSERT C)
  UPDATE D
  COMMIT

On error: ROLLBACK all of A, B, C, and D.
```

Best suited for:

- A request that must modify multiple tables atomically.
- Coordinating multiple repository/DAO operations.
- Application transactions already managed by JDBC, an ORM, or a framework.
- Workflows that retry from the beginning after a deadlock or serialization failure.

Advantage: the application controls the **business unit to commit**.

Drawback: if the caller holds the transaction open too long or forgets to roll back on error, the procedure can hold locks longer and increase contention.

### 2.2. Procedure-Owned: The Procedure Actively Commits/Rolls Back

```text
Application:
  CALL batch_procedure

Procedure:
  process batch 1
  COMMIT
  process batch 2
  COMMIT
```

Suitable for certain standalone batch processes, administrative jobs, or checkpoint-based processing when allowed by the DBMS.

Drawbacks:

- The caller cannot treat the entire call as **one single transaction** if the procedure commits incrementally.
- A failure in a later batch does not undo already-committed batches.
- Some DBMSs or invocation contexts prohibit transaction control inside procedures.
- Difficult to integrate with an application that has already opened an outer transaction.
- Requires checkpoints, idempotency, and safe recovery on rerun.

### 2.3. Do Not Mix Contracts Implicitly

A helper written to "just insert one auxiliary row" that executes `COMMIT` internally can break the caller's atomicity guarantee, depending on the DBMS.

A batch procedure containing `COMMIT` invoked inside an ORM transaction can cause a runtime error or prematurely terminate the outer transaction unexpectedly.

**The transaction contract is part of a procedure's API** and should be documented just as clearly as parameter types, outputs, and exceptions.

## 3. PostgreSQL: A Function Cannot End a Transaction

In PostgreSQL, a **PL/pgSQL function** cannot use `COMMIT` or `ROLLBACK` to terminate the caller's transaction.

Sample table:

```sql
CREATE TABLE lesson344_pg_log (
    log_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    message TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
```

A valid function that **writes data without committing**:

```sql
CREATE OR REPLACE FUNCTION lesson344_pg_write_log(
    p_message TEXT
)
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson344_pg_log (message)
    VALUES (p_message);
END;
$$;
```

The caller can manage the transaction:

```sql
BEGIN;

INSERT INTO lesson344_pg_log (message)
VALUES ('before function');

SELECT lesson344_pg_write_log('inside function');

ROLLBACK;

SELECT message
FROM lesson344_pg_log
WHERE message IN ('before function', 'inside function');
```

Assuming neither row existed before the test and all changes in this transaction are rolled back, the final query **sees neither inserted row**.

### 3.1. Why Do Functions Lack Their Own Transaction?

`SELECT lesson344_pg_write_log(...)` runs inside the calling statement's transaction. A function may perform modifications permitted by its language/volatility semantics, but it **does not own the authority to terminate the transaction**.

Do not write patterns like:

```sql
-- Do not use as a valid function to commit.
CREATE OR REPLACE FUNCTION lesson344_pg_bad()
RETURNS VOID
LANGUAGE plpgsql
AS $$
BEGIN
    COMMIT;
END;
$$;
```

A function like this may pass initial definition/parsing checks in some cases, yet it **cannot perform valid transaction control when invoked as a function** and will fail at runtime.

### 3.2. Triggers Cannot Self-COMMIT Either

A PostgreSQL trigger executes within the transaction of the statement that fired it. A trigger function cannot run `COMMIT`/`ROLLBACK` to isolate a subset of changes.

If the caller's transaction rolls back, transactional database changes performed by the trigger roll back along with it.

**PostgreSQL does not provide native autonomous transactions like Oracle's `PRAGMA AUTONOMOUS_TRANSACTION`.** If you need logging that survives transaction rollback, you must design a separate mechanism with careful risk assessment; never treat a trigger as a separate transaction.

## 4. PostgreSQL: PROCEDURE and CALL Can Control Transactions

PostgreSQL supports `CREATE PROCEDURE` and `CALL`. Unlike a function, a procedure can control transactions **when invoked in an eligible context**.

### 4.1. Two-Step Commit Procedure

```sql
CREATE OR REPLACE PROCEDURE lesson344_pg_commit_steps()
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson344_pg_log (message)
    VALUES ('pg-step-1');

    COMMIT;

    INSERT INTO lesson344_pg_log (message)
    VALUES ('pg-step-2');

    COMMIT;
END;
$$;
```

Invoked at top level when the client does not wrap `CALL` in an explicit transaction block:

```sql
CALL lesson344_pg_commit_steps();
```

In a valid context, after the first `COMMIT`, PostgreSQL automatically starts a new transaction so the procedure can continue executing subsequent statements. After the second `COMMIT`, any further work belongs to the next corresponding transaction.

**Environment note:** some clients, ORMs, or migration tools automatically wrap statements in a transaction even though the user only sees `CALL`. When that happens, `COMMIT` inside the procedure may be rejected.

### 4.2. CALL Inside a Caller's Transaction Block: Cannot Self-Commit

In PostgreSQL, the following pattern is problematic:

```sql
BEGIN;

CALL lesson344_pg_commit_steps();

ROLLBACK;
```

Because `CALL` is executed inside an explicit transaction block, executing `COMMIT` **inside the procedure** is disallowed, typically raising an `invalid transaction termination` error.

Do not expect `COMMIT` inside a procedure to "commit only an inner subtransaction"—PostgreSQL has no such nested transaction commit model in PL/pgSQL.

**Important point:** PostgreSQL **still allows calling** a procedure inside a transaction block as long as the procedure does not attempt transaction control. It is specifically `COMMIT`/`ROLLBACK` inside the procedure that is restricted.

### 4.3. A Non-Committing Procedure for Caller-Owned Transactions

```sql
CREATE OR REPLACE PROCEDURE lesson344_pg_write_only(
    p_message TEXT
)
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson344_pg_log (message)
    VALUES (p_message);
END;
$$;
```

Caller:

```sql
BEGIN;

INSERT INTO lesson344_pg_log (message)
VALUES ('caller-change');

CALL lesson344_pg_write_only('procedure-change');

ROLLBACK;
```

Both inserted rows live in the caller's transaction, so rolling back undoes both of them.

**This is usually the easiest contract to integrate with application-managed transactions.**

## 5. PostgreSQL: Conditions Limiting COMMIT/ROLLBACK in Procedures

Declaring `CREATE PROCEDURE` **does not automatically allow** `COMMIT` from every call site or execution path.

### 5.1. CALL Must Match the Transaction Context

PostgreSQL permits transaction control inside a procedure when invoked from a **top-level `CALL` or `DO` block** in an appropriate context, outside an explicit client transaction block.

Likewise, an unbroken chain of nested `CALL`/`DO` invocations under eligible conditions can retain transaction-control capability.

However, a call stack with an intermediate disallowing construct removes that capability.

Conceptual illustration:

```text
CALL proc1()
  └── CALL proc2()
       └── COMMIT inside proc2  [valid if conditions hold]

CALL proc1()
  └── SELECT helper_function()
       └── CALL proc2()
            └── COMMIT          [no longer valid]
```

**Merely having a `CALL` somewhere in the call stack is not enough**. The invocation chain and transaction context determine eligibility.

### 5.2. PL/pgSQL BEGIN Is Not BEGIN TRANSACTION

In:

```sql
CREATE OR REPLACE PROCEDURE lesson344_pg_example()
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson344_pg_log (message)
    VALUES ('hello');
END;
$$;
```

`BEGIN` opens a **PL/pgSQL block**, not a standalone transaction. Do not interpret `BEGIN` inside PL/pgSQL as equivalent to a client-side `BEGIN TRANSACTION`.

Transactions are started by the `CALL` context and active transaction-control statements.

### 5.3. Cannot Terminate Transactions Inside a Block with an EXCEPTION Handler

PL/pgSQL implements blocks containing an `EXCEPTION` clause using subtransactions for error handling. While inside the scope of a block that has an exception handler, you **cannot terminate the transaction** with `COMMIT`/`ROLLBACK`.

Pattern to avoid:

```sql
-- Invalid illustration: do not run as a valid committing procedure.
CREATE OR REPLACE PROCEDURE lesson344_pg_bad_exception()
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson344_pg_log (message)
    VALUES ('inside guarded block');

    COMMIT; -- Not allowed inside a block with EXCEPTION.
EXCEPTION WHEN OTHERS THEN
    NULL;
END;
$$;
```

To commit in batches, restructure the exception-handling scope and **never place COMMIT inside an active EXCEPTION block**.

### 5.4. SECURITY DEFINER Procedures Cannot Control Transactions

A PostgreSQL procedure declared with `SECURITY DEFINER` **cannot execute transaction-control statements** inside its body.

Additionally, a procedure with a **`SET` configuration clause attached to `CREATE PROCEDURE`** also has restrictions prohibiting transaction control.

This is easy to overlook when promoting a procedure from test to production and adding security or session-parameter clauses.

### 5.5. COMMIT AND CHAIN, ROLLBACK AND CHAIN

PostgreSQL allows:

```sql
COMMIT AND CHAIN;
```

or:

```sql
ROLLBACK AND CHAIN;
```

where transaction control is permitted. The `AND CHAIN` variant immediately starts the next transaction preserving the transaction characteristics, unlike default termination behavior.

**This does not bypass call-context restrictions:** if `COMMIT` is disallowed because `CALL` runs inside an outer transaction block, switching to `COMMIT AND CHAIN` will not make it valid.

### 5.6. Cursor Loops When Using COMMIT

In PostgreSQL, committing inside a `FOR ... IN SELECT ... LOOP` causes the cursor to be converted into a **holdable cursor** on the first commit; the query results may be materialized rather than streamed incrementally as expected.

Furthermore, transaction control is restricted when a cursor loop is driven by a non-read-only command, such as DML with `RETURNING`.

For very large batches, do not assume:

```sql
FOR rec IN SELECT ... LOOP
    -- Process one row.
    COMMIT;
END LOOP;
```

is a safe, zero-memory streaming pattern. Consider cursor mechanics, locking, and batch sizing carefully.

## 6. PostgreSQL: Handling an Exception Does Not Roll Back the Entire Transaction

PL/pgSQL supports:

```sql
CREATE OR REPLACE PROCEDURE lesson344_pg_exception_demo()
LANGUAGE plpgsql
AS $$
BEGIN
    INSERT INTO lesson344_pg_log (message)
    VALUES ('outer-before');

    BEGIN
        INSERT INTO lesson344_pg_log (message)
        VALUES ('inner-before-error');

        RAISE EXCEPTION 'demo error';
    EXCEPTION WHEN OTHERS THEN
        INSERT INTO lesson344_pg_log (message)
        VALUES ('caught-error');
    END;

    INSERT INTO lesson344_pg_log (message)
    VALUES ('outer-after');
END;
$$;
```

Invocation:

```sql
BEGIN;

CALL lesson344_pg_exception_demo();

SELECT message
FROM lesson344_pg_log
WHERE message IN (
    'outer-before',
    'inner-before-error',
    'caught-error',
    'outer-after'
);

ROLLBACK;
```

Within the transaction **before rollback**:

- `outer-before` is written in the outer scope.
- `inner-before-error` belongs to the failing block that gets caught, so that block's changes are undone.
- `caught-error` is written inside the handler after the failing block is rolled back.
- `outer-after` continues executing and is written.

After the caller's `ROLLBACK`, all new transactional rows in the test are undone.

**An `EXCEPTION` block boundary is different from a `COMMIT` boundary.** A handler catches and isolates errors locally, but it does not turn any prior work into a committed transaction.

## 7. PostgreSQL: Batch Commits Mean Partial Success

Let us create a progress table to observe each independent commit:

```sql
CREATE TABLE lesson344_pg_batch_log (
    batch_no INTEGER PRIMARY KEY,
    completed_at TIMESTAMPTZ NOT NULL
        DEFAULT clock_timestamp()
);
```

Sample procedure:

```sql
CREATE OR REPLACE PROCEDURE lesson344_pg_commit_batches()
LANGUAGE plpgsql
AS $$
DECLARE
    v_batch INTEGER;
BEGIN
    FOR v_batch IN 1..3 LOOP
        INSERT INTO lesson344_pg_batch_log (batch_no)
        VALUES (v_batch)
        ON CONFLICT (batch_no) DO NOTHING;

        COMMIT;
    END LOOP;
END;
$$;
```

Invoke **at top level** outside any explicit transaction block:

```sql
CALL lesson344_pg_commit_batches();
```

Each `COMMIT` finishes one batch. If an unhandled error occurs **before batch 3 commits**:

- Batches 1 and 2, already committed, **are not rolled back just because batch 3 failed**.
- Uncommitted work in batch 3 may be rolled back.
- Retrying requires idempotency design and knowing which batches already completed.

### 7.1. Batch Commits Are Not Equivalent to Whole-Operation Atomicity

If the business requirement says "all three batches must succeed together or fail together," a procedure that commits per batch **is inappropriate**. Instead, let the caller own one larger transaction or design a dedicated, controlled compensation mechanism.

### 7.2. Checkpoints Should Commit in the Same Transaction as Batch Data

If a batch updates 5,000 rows and commits, while the "batch completed" marker is written **in a separate transaction**, two hazards arise:

- Data is committed, but the checkpoint is not recorded.
- A retry reprocesses all 5,000 rows.
- Updates or cumulative adjustments are applied twice if not idempotent.

Therefore, the data and progress checkpoint of **the same batch** should be protected within a properly designed transaction boundary.

## 8. SQL Server: Session Transactions and @@TRANCOUNT

SQL Server uses `BEGIN TRANSACTION`, `COMMIT TRANSACTION`, `ROLLBACK TRANSACTION`, and the `@@TRANCOUNT` counter.

`@@TRANCOUNT` reports the number of active, unbalanced `BEGIN TRANSACTION` statements in the current session.

The following examples are **T-SQL** and do not run in PostgreSQL.

### 8.1. Creating a Table and Non-Committing Procedure

```sql
CREATE TABLE dbo.lesson344_log (
    log_id INT IDENTITY(1,1) PRIMARY KEY,
    message NVARCHAR(200) NOT NULL
);
GO

CREATE OR ALTER PROCEDURE dbo.lesson344_write_log
    @message NVARCHAR(200)
AS
BEGIN
    SET NOCOUNT ON;

    INSERT INTO dbo.lesson344_log (message)
    VALUES (@message);
END;
GO
```

**`GO` is not a transactional SQL statement**. It is a client-side batch separator recognized by tools such as SSMS or `sqlcmd`. It never executes `COMMIT`.

Caller:

```sql
BEGIN TRANSACTION;

INSERT INTO dbo.lesson344_log (message)
VALUES (N'caller');

EXEC dbo.lesson344_write_log
    @message = N'procedure';

ROLLBACK TRANSACTION;

SELECT *
FROM dbo.lesson344_log
WHERE message IN (N'caller', N'procedure');
```

Assuming no matching pre-existing rows and normal statement execution, rollback undoes both changes.

### 8.2. Nested BEGIN TRAN Is Not an Independent Nested Commit

SQL Server allows:

```sql
BEGIN TRANSACTION;  -- @@TRANCOUNT = 1

BEGIN TRANSACTION;  -- @@TRANCOUNT = 2

COMMIT TRANSACTION; -- @@TRANCOUNT = 1

-- Changes still belong to the uncommitted outer transaction.
ROLLBACK TRANSACTION; -- Undoes the entire outer transaction.
```

Key takeaway:

> An inner `COMMIT` primarily decrements `@@TRANCOUNT`; actual durable commitment happens only at the outermost level when the counter reaches 0.

If a procedure calls `BEGIN TRAN` and `COMMIT TRAN` while the caller already has an open transaction, the `COMMIT` inside the procedure **is not an autonomous transaction**.

### 8.3. Procedure with BEGIN/COMMIT When Caller Also Calls BEGIN

Conceptual example:

```sql
CREATE OR ALTER PROCEDURE dbo.lesson344_inner_transaction
AS
BEGIN
    BEGIN TRANSACTION;

    INSERT INTO dbo.lesson344_log (message)
    VALUES (N'inner transaction');

    COMMIT TRANSACTION;
END;
GO
```

Caller:

```sql
BEGIN TRANSACTION;            -- @@TRANCOUNT = 1

EXEC dbo.lesson344_inner_transaction;
-- Inside proc, @@TRANCOUNT rises to 2 then drops to 1.

SELECT @@TRANCOUNT AS transaction_depth; -- 1

ROLLBACK TRANSACTION;         -- Rolls back the proc's INSERT too.
```

**The procedure has not persisted its data permanently** because the outer transaction remains open. Never treat an inner `COMMIT` as a durable checkpoint.

### 8.4. ROLLBACK Does Not Merely Decrement the Counter by One

In SQL Server, `ROLLBACK TRANSACTION` is not the symmetric inverse of `COMMIT`. A rollback without a savepoint name generally rolls back the entire transaction and resets `@@TRANCOUNT` to 0.

This can **undo the caller's own work** when a procedure "rolls back itself" underneath an outer transaction.

Consequently, shared procedures must explicitly specify whether they accept an active outer transaction and who is responsible for rolling back on failure.

## 9. SQL Server: TRY/CATCH and XACT_STATE()

SQL Server provides `TRY...CATCH` and `XACT_STATE()` to inspect transaction state after an error.

| `XACT_STATE()` | Meaning |
|---:|---|
| `0` | No active transaction |
| `1` | Active transaction that is still committable |
| `-1` | Active transaction that is **uncommittable**; must be rolled back completely per rules |

### 9.1. Example of a Procedure Owning Its Transaction

The following example is **only for standalone calls with no outer transaction**:

```sql
CREATE OR ALTER PROCEDURE dbo.lesson344_atomic_write
    @message NVARCHAR(200)
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;

    BEGIN TRY
        BEGIN TRANSACTION;

        INSERT INTO dbo.lesson344_log (message)
        VALUES (@message);

        COMMIT TRANSACTION;
    END TRY
    BEGIN CATCH
        IF XACT_STATE() <> 0
            ROLLBACK TRANSACTION;

        THROW;
    END CATCH
END;
GO
```

`SET XACT_ABORT ON` makes runtime errors terminate the transaction more decisively, though not every error class shares identical semantics. `THROW` re-raises the error so the caller knows the operation failed.

**Outer-transaction warning:** if the caller already opened a transaction before invoking this procedure, the inner `BEGIN TRAN` only increments `@@TRANCOUNT`; upon failure, `ROLLBACK` does not just undo the "inner transaction"—it can **roll back the caller's entire transaction**.

### 9.2. Designing to Support Ambient Transactions

When a stored procedure may be invoked both standalone and inside a caller's transaction, the general pattern is:

1. Read `@@TRANCOUNT` on entry.
2. If `@@TRANCOUNT = 0`, the procedure **opens its own transaction and owns commit/rollback**.
3. If `@@TRANCOUNT > 0`, the procedure **enlists in the outer transaction**, considering a savepoint for partial rollback where valid.
4. In `CATCH`, inspect `XACT_STATE()`.
5. If the transaction is at `-1`, **you cannot merely roll back to a savepoint** and proceed normally. Let the owner roll back the full transaction.
6. Never `COMMIT` the caller's transaction when the procedure is not the owner.

T-SQL savepoint syntax example:

```sql
SAVE TRANSACTION lesson344_save;

-- DML that may fail.

ROLLBACK TRANSACTION lesson344_save;
```

`ROLLBACK TRANSACTION savepoint_name` behaves differently from a bare `ROLLBACK TRANSACTION` without a savepoint name.

**Do not build shared transaction helpers around a naive "BEGIN TRAN at the top, COMMIT at the bottom" pattern.** You must handle ownership and error state, especially when the application already manages transactions.

### 9.3. Why @@TRANCOUNT Alone Is Not Enough

`@@TRANCOUNT > 0` indicates a transaction exists, but not whether that transaction **is still committable**. A transaction with `XACT_STATE() = -1` must follow uncommittable rules; attempting to commit or roll back to a savepoint is not valid.

That is why T-SQL commonly inspects both `@@TRANCOUNT` and `XACT_STATE()`, each answering a distinct question.

## 10. MySQL/InnoDB: START TRANSACTION Inside a Procedure

MySQL permits transaction control inside stored **procedures** under supported conditions, but behaves very differently from SQL Server.

MySQL example:

```sql
CREATE TABLE lesson344_mysql_log (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    message VARCHAR(200) NOT NULL
) ENGINE = InnoDB;
```

### 10.1. Procedure Opening Its Own Transaction

The snippet below uses `DELIMITER`, a familiar MySQL CLI/Workbench client directive; `DELIMITER` **is not a server-executed transactional SQL statement**.

```sql
DELIMITER //

CREATE PROCEDURE lesson344_mysql_atomic(
    IN p_message VARCHAR(200)
)
BEGIN
    DECLARE EXIT HANDLER FOR SQLEXCEPTION
    BEGIN
        ROLLBACK;
        RESIGNAL;
    END;

    START TRANSACTION;

    INSERT INTO lesson344_mysql_log (message)
    VALUES (p_message);

    COMMIT;
END //

DELIMITER ;
```

Invoked with no outer transaction open:

```sql
CALL lesson344_mysql_atomic('standalone call');
```

If the insert succeeds, the procedure commits. If an SQL error occurs and the handler catches it, it rolls back the transaction the procedure started and runs `RESIGNAL` to propagate the error to the caller.

### 10.2. MySQL Does Not Support Independent Nested Transactions

This is a major pitfall:

```sql
START TRANSACTION;

INSERT INTO lesson344_mysql_log (message)
VALUES ('caller-before');

CALL lesson344_mysql_atomic('inner');

ROLLBACK;
```

Do not assume the outer `ROLLBACK` will undo both `caller-before` and `inner`.

In MySQL, **`START TRANSACTION` starts a new transaction and implicitly commits any previously active transaction**. Because `lesson344_mysql_atomic` contains `START TRANSACTION`, calling it from a caller with an active transaction can **unexpectedly commit the caller's pre-CALL work**.

Then `COMMIT` inside the procedure commits the procedure's work. The outer `ROLLBACK` afterward **cannot undo what was already committed**.

**Never use `START TRANSACTION` inside a helper designed to participate in a caller's transaction.**

### 10.3. MySQL BEGIN Inside Stored Programs Is a Compound Statement Block

In MySQL:

```sql
CREATE PROCEDURE example()
BEGIN
    -- BEGIN here opens a program block, not
    -- a transaction started via BEGIN WORK.
END;
```

To begin a transaction inside a stored procedure when appropriate by design, use `START TRANSACTION`.

### 10.4. Non-Committing Procedure for Caller-Owned Transactions

```sql
DELIMITER //

CREATE PROCEDURE lesson344_mysql_write_only(
    IN p_message VARCHAR(200)
)
BEGIN
    INSERT INTO lesson344_mysql_log (message)
    VALUES (p_message);
END //

DELIMITER ;
```

Caller:

```sql
START TRANSACTION;

INSERT INTO lesson344_mysql_log (message)
VALUES ('mysql-caller');

CALL lesson344_mysql_write_only('mysql-procedure');

ROLLBACK;
```

With an `InnoDB` table and no implicit-commit statements, both new rows roll back together.

### 10.5. MySQL Stored Functions and Triggers

MySQL restricts transaction control inside **stored functions** and **triggers**: they cannot execute explicit or implicit commit/rollback statements forbidden in those contexts. This restriction also applies if a function or trigger invokes a stored procedure containing transaction-control statements.

Never assume that "wrapping COMMIT inside a procedure and calling it from a function" bypasses the rule.

## 11. MySQL: Autocommit, Handlers, and DDL Implicit Commit

### 11.1. Session Autocommit

MySQL defaults to `autocommit` mode when no explicit transaction is open, automatically committing each successful DML statement according to session settings.

When an application runs:

```sql
START TRANSACTION;
-- DML
COMMIT;
```

it establishes an explicit boundary around multiple related statements.

**Do not toggle `autocommit` arbitrarily on shared sessions**: with connection pooling, changing session state can affect subsequent calls if not cleanly restored.

### 11.2. A Handler's ROLLBACK Can Affect the Caller's Transaction

A procedure containing:

```sql
DECLARE EXIT HANDLER FOR SQLEXCEPTION
BEGIN
    ROLLBACK;
    RESIGNAL;
END;
```

rolls back the **session's current transaction**. If the procedure is invoked under a caller-owned transaction without checking ownership, the handler can roll back work beyond its intended scope.

Never assume a handler only undoes "just the statements inside the procedure."

### 11.3. DDL Implicit Commit

In MySQL, many DDL statements such as `CREATE TABLE`, `ALTER TABLE`, and `TRUNCATE TABLE` trigger an **implicit commit** per engine/server rules, even when issued inside what looks like a transaction.

Example **for warning only—do not run as a safe transaction**:

```sql
START TRANSACTION;

INSERT INTO lesson344_mysql_log (message)
VALUES ('before ddl');

CREATE TABLE lesson344_mysql_new_table (
    id INT PRIMARY KEY
);

ROLLBACK;
```

Do not assume the trailing `ROLLBACK` will undo either the pre-DDL insert or the table creation itself.

Some DDL operations in MySQL support **atomic DDL** for crash safety, but **that does not mean DDL participates in a rollbackable user transaction as in PostgreSQL**.

## 12. Oracle Database: Session Transactions and COMMIT in Procedures

Oracle implicitly starts a transaction upon the first DML statement requiring one; there is no need for a `BEGIN TRANSACTION` statement like PostgreSQL or MySQL.

In PL/SQL, `BEGIN ... END;` defines a program block.

### 12.1. Creating a Table and Write-Only Procedure

Oracle example:

```sql
CREATE TABLE lesson344_oracle_log (
    log_id NUMBER GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    message VARCHAR2(200) NOT NULL
);
```

Non-committing procedure:

```sql
CREATE OR REPLACE PROCEDURE lesson344_oracle_write(
    p_message IN VARCHAR2
)
AS
BEGIN
    INSERT INTO lesson344_oracle_log (message)
    VALUES (p_message);
END;
/
```

The `/` character terminates and executes the block in Oracle clients such as SQL*Plus or SQLcl; it is not a transaction boundary marker.

Caller:

```sql
INSERT INTO lesson344_oracle_log (message)
VALUES ('caller-before');

BEGIN
    lesson344_oracle_write('inside-procedure');
END;
/

ROLLBACK;
```

When run in the same session with no implicit commits in between, rollback undoes both inserted rows.

### 12.2. COMMIT Inside a Procedure Affects the Caller's Transaction

This Oracle procedure self-commits:

```sql
CREATE OR REPLACE PROCEDURE lesson344_oracle_commit
AS
BEGIN
    INSERT INTO lesson344_oracle_log (message)
    VALUES ('procedure-committed');

    COMMIT;
END;
/
```

Caller with uncommitted changes:

```sql
INSERT INTO lesson344_oracle_log (message)
VALUES ('caller-pending');

BEGIN
    lesson344_oracle_commit;
END;
/

ROLLBACK;
```

With a standard transaction in the same session:

- `caller-pending` is inserted before the call and remains uncommitted.
- The procedure inserts `procedure-committed`.
- `COMMIT` inside the procedure **commits the current session transaction**, including the caller's changes.
- The subsequent `ROLLBACK` **cannot undo either committed row**.

This stands in sharp contrast to the misconception that "COMMIT only saves rows inserted by the procedure itself."

**Do not run this example on real business data**. It is designed specifically to demonstrate transaction-wide commit behavior.

### 12.3. Oracle Does Not Create Independent Nested Transactions Per Procedure

A normal Oracle procedure executes within the session's current transaction. `COMMIT` or `ROLLBACK` inside it affects caller work done before the procedure began.

The procedure does not need to know which tables the caller modified; the commit acts at the **transaction** level, not at the "lines of code inside the procedure" level.

## 13. Oracle: PRAGMA AUTONOMOUS_TRANSACTION

Oracle provides a dedicated mechanism for **autonomous transactions**.

Example:

```sql
CREATE OR REPLACE PROCEDURE lesson344_oracle_audit(
    p_message IN VARCHAR2
)
AS
    PRAGMA AUTONOMOUS_TRANSACTION;
BEGIN
    INSERT INTO lesson344_oracle_log (message)
    VALUES (p_message);

    COMMIT;
END;
/
```

This procedure executes an independent transaction isolated from the caller's transaction.

### 13.1. Illustrative Behavior

```sql
INSERT INTO lesson344_oracle_log (message)
VALUES ('outer-uncommitted');

BEGIN
    lesson344_oracle_audit('autonomous-audit');
END;
/

ROLLBACK;
```

After the outer `ROLLBACK`:

- `outer-uncommitted` is rolled back.
- `autonomous-audit` **remains persisted**, because the autonomous procedure committed its own transaction.

That behavior is the exact purpose of an autonomous transaction.

### 13.2. Why Autonomous Transactions Easily Cause Business Bugs

An autonomous log might record "transfer succeeded" before the caller's transfer transaction fails and rolls back. The committed log then **misrepresents the true business outcome**.

An autonomous transaction can also block or deadlock when trying to read or modify resources locked by the outer transaction, so it must not be treated as a cure-all for concurrency issues.

Use this mechanism only when an independent operation is genuinely required—such as appropriate diagnostic logging whose wording does not prematurely claim outer business success.

### 13.3. Oracle Functions and Triggers Have Specific Exceptions

Oracle restricts functions called from SQL statements when attempting DML or transaction control, though certain contexts can use autonomous transactions via specific rules.

Therefore, never state unconditionally that "every Oracle function/trigger can COMMIT" or "every Oracle function/trigger is forbidden to COMMIT" without checking the **context and pragma**.

### 13.4. Oracle DDL and Implicit Commits

Many Oracle DDL statements such as `CREATE TABLE` or `ALTER TABLE` issue implicit commits per DBMS rules. They cannot be treated like ordinary INSERT statements that the caller can freely roll back.

Any procedure mixing DDL and DML requires a dedicated transaction-boundary review.

## 14. Oracle: Exceptions and Savepoints

Oracle supports savepoints:

```sql
SAVEPOINT before_optional_step;

-- DML for an optional step.

ROLLBACK TO before_optional_step;
```

A procedure with an exception handler can choose to:

- `ROLLBACK TO savepoint` for a partial undo.
- `ROLLBACK` the full transaction if it owns the transaction and intends to do so.
- `RAISE` to propagate the error to the caller so the caller decides on rollback.

**Catching an exception does not automatically roll back all prior DML in the session.** You must understand statement-level atomicity, transaction scope, and how errors propagate through PL/SQL blocks.

Shared application procedures should follow a clear contract: "the procedure does not commit/rollback; on unhandled error it raises for the caller to manage," unless there is an explicit reason otherwise.

## 15. SQLite: No Native SQL Stored Procedures

Core SQLite supports:

- Transactions with `BEGIN`, `COMMIT`, `ROLLBACK`.
- `SAVEPOINT`, `ROLLBACK TO`, and `RELEASE`.
- Triggers in SQLite's SQL dialect.
- Application-registered extension functions.

However, it **has no native `CREATE PROCEDURE ... CALL ...` syntax like the client/server DBMSs above**.

Accordingly, the transaction boundary of a "procedure-like" business flow is written at the **application layer** by executing a group of SQL statements over the same connection.

### 15.1. Application-Controlled SQLite Transaction Example

```sql
CREATE TABLE lesson344_sqlite_accounts (
    account_id INTEGER PRIMARY KEY,
    balance INTEGER NOT NULL CHECK (balance >= 0)
);

INSERT INTO lesson344_sqlite_accounts (account_id, balance)
VALUES (10, 1000), (20, 1000);
```

Test transaction:

```sql
BEGIN IMMEDIATE;

UPDATE lesson344_sqlite_accounts
SET balance = balance - 100
WHERE account_id = 10
  AND balance >= 100;

UPDATE lesson344_sqlite_accounts
SET balance = balance + 100
WHERE account_id = 20;

ROLLBACK;
```

For an actual transfer, the application must verify affected row counts, confirm both accounts exist, enforce business rules, and only then `COMMIT`. The `ROLLBACK` above leaves data unchanged.

### 15.2. BEGIN DEFERRED/IMMEDIATE/EXCLUSIVE

SQLite offers transaction modes such as `BEGIN DEFERRED` or `BEGIN IMMEDIATE`, which govern when write locks are acquired and how `SQLITE_BUSY` arises under contention.

Exact behavior also depends on the journal mode, such as WAL. Never assume SQLite uses the same locking and MVCC model as PostgreSQL.

### 15.3. SAVEPOINT Is Not an Independent Nested COMMIT

```sql
BEGIN;

SAVEPOINT unit_1;

UPDATE lesson344_sqlite_accounts
SET balance = balance + 1
WHERE account_id = 10;

RELEASE unit_1;

ROLLBACK;
```

`RELEASE unit_1` **does not make inner changes independently durable** while an outer transaction remains active; the outer `ROLLBACK` still undoes the update.

When using an outermost savepoint with no other enclosing transaction, `RELEASE` can end the corresponding transaction under SQLite rules, but never generalize that every `RELEASE` acts like an independent `COMMIT`.

### 15.4. SQLite Triggers Are Not Transaction-Controlling Procedures

SQLite triggers have their own semantics, including `RAISE(...)` conflict actions. They are not stored procedures where you can place arbitrary `BEGIN TRANSACTION` or `COMMIT` statements.

For SQLite applications, **caller-managed transactions** are the primary model.

## 16. Cross-DBMS Behavior Comparison Table

| Question | PostgreSQL | SQL Server | MySQL/InnoDB | Oracle Database | SQLite |
|---|---|---|---|---|---|
| Native stored procedures? | Yes | Yes | Yes | Yes | Not in core SQL |
| Procedure invocation | `CALL` | `EXEC` | `CALL` | PL/SQL call or `CALL` | Application |
| Regular function can COMMIT? | No | Not in T-SQL UDFs | No | Context-restricted, autonomous exception | No equivalent stored SQL function |
| Regular procedure can commit? | **Conditional on invocation context** | Yes | Yes | Yes | Not applicable |
| Can procedure commit when caller opened a transaction? | Transaction control blocked inside explicit transaction block | Inner COMMIT typically only decrements `@@TRANCOUNT` | `START TRANSACTION` can commit existing transaction; `COMMIT` ends session transaction | `COMMIT` typically commits caller's session transaction | Caller decides |
| Independent nested commit by default? | No | No, uses counter | No | No, except explicit autonomous mechanism | No |
| Savepoints | SQL transactions and `EXCEPTION` blocks; PL/pgSQL lacks direct client-style savepoint statements | `SAVE TRANSACTION` | `SAVEPOINT` | `SAVEPOINT` | `SAVEPOINT` |
| Native autonomous transactions? | Not in standard PL/pgSQL | Not in standard procedure model | Not in standard procedure model | Yes, `PRAGMA AUTONOMOUS_TRANSACTION` | No native stored procedures |
| Can DDL cause implicit commit? | Most DDL is transactional, with command/config exceptions | Depends on DDL/context | **Most DDL implicitly commits** | **Most DDL implicitly commits** | Generally transactional in explicit transactions per SQLite rules |
| Who should own a multi-step request transaction? | Caller for one atomic unit | Caller or proc per explicit contract | Caller to avoid implicit commits from helpers | Caller to avoid proc committing caller state | Application |

This table summarizes general rules. Always verify **engine version, storage engine, transaction settings, and driver behavior** before porting code across DBMSs.

## 17. Business Example: A Transfer Must Be Atomic

Transferring 100 from account 10 to account 20 involves two updates:

```sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 10
  AND balance >= 100;

UPDATE accounts
SET balance = balance + 100
WHERE account_id = 20;
```

If each statement commits separately:

- The debit may succeed.
- The credit may fail.
- Only one side changes.

To make the entire transfer atomic, you must:

1. Check preconditions and affected row counts.
2. Verify both source and destination accounts.
3. Write both updates inside the **same transaction**.
4. Record the ledger/marker entry in the same transaction.
5. Commit only when every step succeeds.
6. Roll back everything if any step fails.

### 17.1. Caller-Owned Simplifies Protecting Multi-Table Invariants

Architectural example:

```text
Service.transfer(request_key, from, to, amount)
  BEGIN transaction
    validate_account(...)
    CALL debit_without_commit(...)
    CALL credit_without_commit(...)
    CALL record_transfer_without_commit(...)
  COMMIT

On error:
  ROLLBACK entire request
```

Helpers should only apply changes and raise errors—never self-commit or self-rollback—under a **caller-owned contract**.

### 17.2. Why You Must Not Call Batch-Committing Procedures Here

If `CALL debit` already committed the deduction and `CALL credit` fails, the caller cannot roll back the debit. This is a **transaction-boundary defect** far more severe than syntactic differences.

## 18. Nested Counter Transactions, Savepoints, and Autonomous Transactions Are Three Distinct Concepts

### 18.1. Counter-Based Nested Transactions

SQL Server permits multiple `BEGIN TRAN` calls tracked via `@@TRANCOUNT`, yet does not provide independent inner commits.

### 18.2. Savepoints

A savepoint marks a position within the **same transaction** to allow partial rollback when supported by the DBMS and error state. Uncommitted work remains subject to rollback if the outer transaction aborts.

### 18.3. Autonomous Transactions

Oracle's `PRAGMA AUTONOMOUS_TRANSACTION` creates an independent transaction that can commit separately from the outer transaction. It is neither a savepoint nor a counter-nested `BEGIN TRAN`.

### 18.4. Illustrating the Difference

```text
Outer transaction T:
  INSERT A

  Savepoint S:
    INSERT B
    RELEASE S

  ROLLBACK T
Result: Both A and B roll back.
```

In Oracle autonomous transactions:

```text
Outer T:
  INSERT A

  Autonomous U:
    INSERT B
    COMMIT U

  ROLLBACK T
Result: A rolls back, B remains persisted.
```

This distinction is critical when designing auditing, batching, and system integration.

## 19. Errors and Rollback Scope

### 19.1. PostgreSQL: Aborted Transactions and EXCEPTION

When a statement fails inside a transaction, PostgreSQL normally places the transaction into an aborted state; subsequent statements fail with `25P02` until rollback.

PL/pgSQL `EXCEPTION` uses a subtransaction mechanism to roll back statements inside the failing block, allowing local recovery under the rules described earlier.

**However, catching an exception does not commit anything.**

### 19.2. SQL Server: Transactions Can Become Uncommittable

Certain errors and `XACT_ABORT` can move a transaction into `XACT_STATE() = -1`. In that state, calling `COMMIT` or `ROLLBACK TO SAVEPOINT` is invalid; the owner must roll back the entire transaction.

### 19.3. MySQL: Handlers Do Not Create Separate Transactions

A `DECLARE HANDLER` runs in the current session/transaction context. If the handler invokes `ROLLBACK`, its rollback scope applies to the open transaction, not automatically scoped to the procedure alone.

### 19.4. Oracle: Exceptions Do Not Automatically Roll Back the Entire Caller

In PL/SQL, an error may be caught, propagated, or fail only the calling statement/block depending on context. Never assume all prior DML in the session is automatically undone.

Establish an explicit caller/procedure contract covering `COMMIT`, `ROLLBACK`, `SAVEPOINT`, and exception propagation.

### 19.5. SQLite: Error Behavior Depends on Conflict Resolution

Mechanisms such as `RAISE(ABORT)` or `RAISE(ROLLBACK)` inside SQLite triggers have different blast radii. Never equate every trigger error with full transaction rollback without checking the action and context.

## 20. COMMIT in a Loop: Pros and Cons

Suppose you need to process 1,000,000 events.

**Single transaction:**

```text
BEGIN
  process 1,000,000 events
COMMIT
```

Pros:

- Can enforce an invariant across the entire batch when properly designed.
- Simple "all-or-nothing" semantics.

Cons:

- Holds locks and snapshots for a long duration.
- A failure near the end forces redoing almost all work.
- Places heavy pressure on WAL/redo logs, memory, and vacuum/maintenance.

**Chunked commits of 10,000 events:**

```text
Batch 1: process → COMMIT
Batch 2: process → COMMIT
...
Batch 100: process → COMMIT
```

Pros:

- Limits individual transaction size.
- Establishes recovery checkpoints.
- Reduces lock hold durations for some locks.

Cons:

- Already-committed batches cannot be rolled back if a later batch fails.
- Retries must skip or idempotently handle finished batches.
- Data can be observed in a **partially completed** state between batches.
- Availability of transaction control inside stored procedures depends on the DBMS.

### 20.1. Checkpoints and Data Belong in the Same Transaction

If batch 1 updates data and commits, while the "batch 1 done" checkpoint is saved in a separate transaction, two failure states arise:

- Data committed, checkpoint missing → retry duplicates work.
- Checkpoint saved, data missing → retry skips work.

Good design therefore persists both batch data and checkpoint **in the same batch transaction**, keyed by a clear idempotency identifier.

### 20.2. Batching Cannot Override Business Atomicity

Never split a two-sided transfer into an independent "debit batch" and "credit batch" with separate commits unless you build an explicit compensation model or accept eventual consistency per business requirements.

## 21. Transactions in Java/JDBC and Connection Pools

A Java application typically writes:

```java
try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try {
        // Call procedures that DO NOT manage transactions themselves.
        try (CallableStatement cs = connection.prepareCall(
                "{call lesson344_pg_write_only(?)}")) {
            cs.setString(1, "from-jdbc");
            cs.execute();
        }

        // Perform additional DML on the same connection.

        connection.commit();
    } catch (SQLException ex) {
        try {
            connection.rollback();
        } catch (SQLException rollbackError) {
            ex.addSuppressed(rollbackError);
        }
        throw ex;
    }
}
```

This illustrates a PostgreSQL procedure **with no `COMMIT`/`ROLLBACK`**.

### 21.1. PostgreSQL: autocommit=false Usually Opens an Outer Transaction

If the application disables autocommit and calls a PostgreSQL procedure containing `COMMIT`, the call can fail because the procedure cannot terminate a transaction inside a caller-controlled transaction block.

To invoke a batch-committing procedure legitimately, use a connection/call mode that satisfies top-level `CALL` rules. **Do not try to work around the error by having the application issue another BEGIN.**

### 21.2. MySQL: Helpers with START TRANSACTION Can Break JDBC Transactions

JDBC sets `autoCommit=false`, then invokes a MySQL stored procedure containing `START TRANSACTION`. Under MySQL rules, that statement can implicitly commit the prior open transaction, breaking the expectation that "the service rolls back the entire request on error."

Design caller-owned procedures **without `START TRANSACTION`/`COMMIT`** when called inside application transactions.

### 21.3. Oracle: Helper COMMIT Can Commit Earlier DAO Changes

A JDBC application updates table A, then invokes an Oracle procedure containing `COMMIT`. The procedure confirms the entire session transaction, including A.

A subsequent `connection.rollback()` **cannot undo those already-committed changes**.

### 21.4. SQL Server: Understand @@TRANCOUNT and XACT_STATE at the Procedure Layer

When the application manages transactions, stored procedures must avoid committing or rolling back the caller's transaction unintentionally.

An inner `COMMIT` in SQL Server may not commit externally while `@@TRANCOUNT > 0`, whereas an inner `ROLLBACK` without a savepoint can abort the outer transaction. Never assume SQL Server is "safe" just because of its nesting counter.

### 21.5. Connection Pools Must Return Clean Connections

When using a pool:

- Always finish open transactions before returning connections.
- Restore session settings per pool contract.
- Never retain broken/aborted connections for subsequent requests.
- Never mix helpers with conflicting transaction contracts on the same connection without strict control.
- Never hold transactions open across unrelated network API calls.

## 22. Framework @Transactional and Stored Procedures

In Spring or similar frameworks, `@Transactional` normally creates a transaction at the service/DAO boundary via a transaction manager.

If a method like:

```java
@Transactional
public void checkout(Order order) {
    inventoryRepository.reserve(order);
    paymentRepository.record(order);
    procedureRepository.callUpdateSummary(order);
}
```

expects all modifications to form one atomic transaction, the called procedure **must not self-COMMIT** in a way that violates that contract.

### 22.1. @Transactional Does Not Impose Identical Server Semantics Across DBMSs

A Java annotation does not alter DBMS server rules:

- PostgreSQL can reject self-committing procedures inside a transaction block.
- MySQL can implicitly commit upon `START TRANSACTION` in a procedure.
- Oracle can commit the caller's transaction.
- SQL Server requires accounting for nested depth and rollback scope.

**Simply annotating `@Transactional` cannot force a self-committing procedure to become a safe participant in an application transaction.**

### 22.2. Retries Must Wrap the Real Transaction Boundary

If a transaction fails due to a deadlock or serialization conflict, retry **reading, validation, updates, procedure calls, and commit together** inside a fresh transaction according to DBMS policy.

Never blindly retry a procedure that already committed earlier chunks while assuming the first attempt had no lasting effect.

### 22.3. Self-Invocation and Proxies

In standard Spring proxy setups, calling a `@Transactional`-annotated method via `this.method()` within the same bean bypasses the transaction proxy. That is a common reason application-layer transaction boundaries do not behave as expected.

Transaction ownership must always be verified along the **actual call path**, not just by reading annotation names.

## 23. Deadlocks, Serialization Failures, and Partial Commits

A multi-step procedure may encounter:

- Deadlocks.
- Serialization failures.
- Unique/FK/check constraint violations.
- Timeouts.
- Dropped connections.
- Business errors.

### 23.1. Single Transaction

If all uncommitted work fails inside one transaction, all transactional changes can be rolled back according to DBMS rules.

On retry, re-read current state and rerun the full logic for retryable failures.

### 23.2. Multi-Commit Procedures

Suppose:

```text
Batch 1 → COMMIT succeeded
Batch 2 → COMMIT succeeded
Batch 3 → deadlock and rollback
```

You cannot treat the procedure invocation as an untouched request. Batches 1 and 2 **already finished**.

Retries must:

- Inspect checkpoints.
- Skip or idempotently reapply finished batches.
- Resume from the appropriate point.
- Avoid double-crediting, double-debiting, or duplicate event emission.

### 23.3. Connection Drop at COMMIT: Uncertain Outcome

If the client sends `COMMIT` and loses the network connection before receiving a response, the DBMS may or may not have committed. Never assume rollback solely because the client caught a socket exception.

A stable `request_key`/`batch_id` backed by a unique constraint and result table allows checking status before deciding whether to retry.

### 23.4. Keep External Side Effects Out of Blind Retry Loops

A procedure might call external extensions or integrations, or the application might send an SMS before `COMMIT`.

If the transaction rolls back after sending the SMS, retrying sends duplicates. Use idempotency keys or an outbox/consumer pattern instead.

## 24. Transactional Outbox for Procedures

The **transactional outbox** pattern separates "recording an event that needs publishing" from "actually delivering that event externally."

Inside the same transaction owned by either caller or procedure:

1. Update business tables.
2. Record the request/batch key.
3. Insert the outbox row.
4. Commit.

A separate post-commit worker dispatches events from the outbox.

```text
Transaction T:
  UPDATE orders
  INSERT order_events_outbox
  COMMIT

Dispatcher:
  SELECT unsent outbox rows
  send message/API call
  mark row as sent
```

If T rolls back, the transactional outbox row rolls back too. However, if the dispatcher sends an event and crashes before marking it sent, the event may be redelivered. **Consumers must be idempotent**; an outbox alone does not guarantee end-to-end exactly-once delivery.

In batch-committing procedures, ensure each batch's outbox rows commit alongside **that batch's** data. Never record an outbox event as published before the business change commits.

## 25. Security and Transaction Management Privileges

A procedure may run with invoker rights or definer rights as configured in the DBMS. That privilege model does not grant unrestricted license to terminate transactions.

For example:

- PostgreSQL prohibits transaction control inside `SECURITY DEFINER` procedures.
- SQL Server supports security execution contexts, yet `COMMIT`/`ROLLBACK` still affects the session transaction.
- Oracle autonomous transactions write independently, so their permissions and data exposure must be tightly controlled.
- MySQL `SQL SECURITY DEFINER` does not turn `START TRANSACTION` into an independent nested transaction.

**Procedure execution privileges and transaction ownership are two distinct concerns.**

Never attempt to use elevated privileges to bypass transaction-boundary rules enforced by the DBMS.

## 26. Observing and Verifying Transaction Boundaries

When a procedure call exhibits unexpected transaction behavior, ask:

1. What autocommit mode is the caller using?
2. Does the client/ORM wrap `CALL`/`EXEC` in an explicit transaction?
3. Does the procedure contain `COMMIT`, `ROLLBACK`, or `START TRANSACTION`?
4. Are nested procedures called underneath?
5. Is there any DDL causing an implicit commit?
6. Does an exception handler perform a rollback?
7. Are savepoints, autonomous transactions, or nesting counters involved?
8. Did the failure occur before or after a commit?
9. Was the connection dropped during commit or before commit?
10. Is there a request/batch key to prevent duplicate processing?

### 26.1. PostgreSQL: Inspecting Transaction State

You can observe active transactions and sessions through views like `pg_stat_activity` or transaction ID functions when permissions and diagnostic goals permit.

Do not conclude "the procedure has its own independent transaction" simply because different log rows show different transaction IDs in a batch procedure; that reflects multiple commits inside a valid top-level `CALL`.

### 26.2. SQL Server: Inspecting @@TRANCOUNT and XACT_STATE

```sql
SELECT
    @@TRANCOUNT AS transaction_depth,
    XACT_STATE() AS transaction_state;
```

Check these before and after calls to verify whether a procedure leaves unexpected transaction depth behind. Remember that `@@TRANCOUNT` is a **counter**, not a list of independent transactions.

### 26.3. MySQL: Checking Autocommit and Statements

```sql
SELECT @@autocommit;
```

This value only reveals the session mode—it does not guarantee statements inside the procedure avoid implicit commits. You must inspect the procedure body, `START TRANSACTION`, and any DDL executed.

### 26.4. Oracle: Tracking Where COMMIT Occurs

If the caller has an open transaction, a procedure's `COMMIT` can terminate it. Inspect procedure bodies, nested calls, autonomous pragmas, and DDL.

### 26.5. Never Infer Rollback from Gaps in Sequential IDs

In many DBMSs, identity/sequence/auto-increment generators do not roll back allocated values when a transaction aborts. **Gaps in generated IDs are not proof of whether a transaction committed or failed.**

## 27. Designing Integration-Friendly Procedure APIs

Use an explicit contract specification table:

| Attribute | What to document |
|---|---|
| Procedure name | `process_order_once` |
| DBMS/version | PostgreSQL X, MySQL Y, etc. |
| Who owns the transaction? | Caller or procedure |
| Internal commit/rollback? | Yes/No, and where |
| Callable inside outer transaction? | Yes/No, restrictions |
| Partial commits possible on error? | None, or specific batches |
| Idempotency key? | Key definition and uniqueness scope |
| External side effects | Yes/No, via outbox or API |
| Retry mechanism | Whole transaction or checkpoint-based |
| Uses DDL or autonomous transactions? | State explicitly |
| Privileges | Invoker/definer and required grants |

### 27.1. Sample Caller-Owned Contract

> The procedure only reads/writes within the active transaction; it never executes `COMMIT`/`ROLLBACK`; unhandled errors propagate to the caller. The caller owns transaction management, idempotency, and retries.

### 27.2. Sample Procedure-Owned Contract

> The procedure manages its own transactions and commits in batches; invoke only in contexts supported by the DBMS and never assume safety inside an outer transaction. The caller must account for partial completion and checkpointed retries.

The second contract must be documented with special care on PostgreSQL, MySQL, and Oracle due to the differences covered above.

## 28. Common Pitfalls

### Pitfall 1. Assuming BEGIN in a Procedure Means BEGIN TRANSACTION

`BEGIN ... END` in PL/pgSQL, PL/SQL, or MySQL compound statements opens a code block. Never equate it with `BEGIN TRANSACTION`/`START TRANSACTION`.

### Pitfall 2. Assuming Every Procedure Has Its Own Transaction

A procedure normally runs in the connection's active transaction context. Splitting code into a procedure does not create an automatic atomic boundary.

### Pitfall 3. Calling a Self-Committing PostgreSQL Procedure Under Caller BEGIN

`CALL` starts executing, but the inner `COMMIT` is rejected in an ineligible transaction block context. Use a non-committing procedure if the caller needs one atomic transaction.

### Pitfall 4. Assuming a PostgreSQL Function Can COMMIT Like a Procedure

PostgreSQL functions cannot terminate transactions. Never convert `CALL` to `SELECT function()` while keeping `COMMIT` inside.

### Pitfall 5. Placing COMMIT Inside a PL/pgSQL EXCEPTION Block

Blocks with `EXCEPTION` carry subtransaction semantics; transactions cannot be terminated inside their scope.

### Pitfall 6. Overlooking PostgreSQL SECURITY DEFINER / SET Restrictions

Adding `SECURITY DEFINER` or a `SET` clause to a procedure definition strips its transaction-control capability.

### Pitfall 7. Thinking an Inner SQL Server COMMIT Persists Durably

While an outer transaction remains active, an inner `COMMIT` merely decrements `@@TRANCOUNT` without durable commit.

### Pitfall 8. Calling Bare ROLLBACK in a SQL Server Helper Without Considering the Caller

`ROLLBACK TRAN` without a savepoint normally aborts the entire transaction, including the caller's prior changes.

### Pitfall 9. Checking @@TRANCOUNT While Ignoring XACT_STATE

`@@TRANCOUNT > 0` does not tell you whether the transaction is committable. `XACT_STATE() = -1` demands special handling.

### Pitfall 10. Running START TRANSACTION in a MySQL Procedure Under an Outer Transaction

`START TRANSACTION` can implicitly commit the prior transaction. It is not a nested transaction.

### Pitfall 11. Using MySQL Stored-Program BEGIN to Open a Transaction

`BEGIN ... END` is a compound statement block. Use `START TRANSACTION` when a procedure legitimately owns its transaction.

### Pitfall 12. Assuming MySQL and Oracle DDL Rolls Back Like Normal DML

Many DDL statements cause implicit commits. Never place DDL inside transactional flows without verifying engine semantics.

### Pitfall 13. Using COMMIT in an Oracle Procedure Assuming It Only Commits Procedure Rows

Standard Oracle `COMMIT` commits the entire session transaction, including the caller's preceding modifications.

### Pitfall 14. Misusing Oracle Autonomous Transactions for "Success" Audits

The outer transaction may roll back after the autonomous audit already committed, leaving logs that falsely report business success.

### Pitfall 15. Assuming SQLite Supports Native CREATE PROCEDURE

Core SQLite lacks PostgreSQL/MySQL-style SQL stored procedures; transaction boundaries belong in application code.

### Pitfall 16. Assuming RELEASE SAVEPOINT Equals an Independent COMMIT

Inside an outer transaction, `RELEASE` does not stop an outer rollback from undoing those changes.

### Pitfall 17. Batch-Committing Without Recording Checkpoints

If failure happens mid-run, retries can reprocess already-committed data. Add checkpoints and idempotency.

### Pitfall 18. Recording Checkpoints in a Different Transaction from Batch Data

Data and checkpoints can drift out of sync. Commit both together as one atomic batch unit.

### Pitfall 19. Sending Emails or External API Calls Before COMMIT and Retrying Blindly

Database rollback cannot unsend external requests. Use an outbox and idempotency instead of blind retries.

### Pitfall 20. Using @Transactional Hoping to "Disable" Server-Side COMMIT

Application framework annotations do not alter DBMS stored-procedure transaction semantics.

### Pitfall 21. Assuming Connection Loss at COMMIT Means Rollback

The client may simply have lost visibility into a commit that succeeded. Preserve the request key and reconcile state rather than resubmitting under a new key.

### Pitfall 22. Sharing One Procedure Across Two Conflicting Transaction Contracts

Having one helper serve both "caller rolls back everything" and "partial commits" creates contradictions. Split the API or formalize one clear contract.

## 29. Practice Exercises with Solutions

Use these exercises for discussion or testing on the **corresponding sandbox database**. Each DBMS snippet uses engine-specific syntax; do not execute across engines.

### Exercise 1. Is BEGIN a Block or a Transaction?

In PostgreSQL:

```sql
CREATE OR REPLACE PROCEDURE p()
LANGUAGE plpgsql
AS $$
BEGIN
    NULL;
END;
$$;
```

**Question:** Does `BEGIN` open a new transaction for `p()`?

**Answer:** No. That is the `BEGIN` of a PL/pgSQL block, not a client-side `BEGIN TRANSACTION`.

### Exercise 2. PostgreSQL Function Writing Data

```sql
BEGIN;

SELECT lesson344_pg_write_log('function-call');

ROLLBACK;
```

**Answer:** The function writes within the caller's transaction. Rolling back undoes the new row. Functions cannot commit independently.

### Exercise 3. Calling a Committing PostgreSQL Procedure Inside BEGIN

```sql
BEGIN;
CALL lesson344_pg_commit_steps();
ROLLBACK;
```

**Answer:** Because the procedure tries to execute `COMMIT` while `CALL` is inside an explicit transaction block, PostgreSQL rejects the transaction control. It is not a nested transaction.

### Exercise 4. Calling a Non-Committing PostgreSQL Procedure Inside BEGIN

```sql
BEGIN;
CALL lesson344_pg_write_only('hello');
ROLLBACK;
```

**Answer:** Valid call, because the procedure does not terminate transactions. The `'hello'` row rolls back along with the caller.

### Exercise 5. Why Not Place COMMIT Inside EXCEPTION?

**Answer:** A PL/pgSQL block with `EXCEPTION` uses a subtransaction mechanism. PostgreSQL forbids terminating transactions inside that block scope. Separate the scope and exception-handling contract.

### Exercise 6. COMMIT After Batch 1, Failure in Batch 2

A top-level PostgreSQL procedure executes:

```text
INSERT batch 1
COMMIT
INSERT batch 2
ERROR
```

**Answer:** Batch 1 is already committed and is not undone because batch 2 failed. Retrying requires checkpoints and idempotency; the procedure as a whole is no longer all-or-nothing.

### Exercise 7. SQL Server @@TRANCOUNT

```sql
BEGIN TRAN;
BEGIN TRAN;
COMMIT TRAN;

SELECT @@TRANCOUNT;
ROLLBACK TRAN;
```

**Answer:** Before rollback, `@@TRANCOUNT = 1`. The outer transaction remains active; the final rollback aborts the entire transaction.

### Exercise 8. SQL Server Rollback Inside a Helper

Caller ran `BEGIN TRAN`, and a helper executes `ROLLBACK TRAN` with no savepoint.

**Answer:** It aborts the caller's entire transaction as well, not just the helper's changes. Define an explicit contract and appropriate savepoint/`XACT_STATE` handling.

### Exercise 9. XACT_STATE Equals -1

**Question:** Can you routinely roll back to a savepoint and commit the remaining work?

**Answer:** No. The transaction is uncommittable and must be rolled back completely per SQL Server rules; savepoints are not an escape hatch.

### Exercise 10. MySQL START TRANSACTION Inside a Procedure

Caller:

```sql
START TRANSACTION;
INSERT INTO lesson344_mysql_log(message) VALUES('caller');
CALL lesson344_mysql_atomic('procedure');
ROLLBACK;
```

**Answer:** `START TRANSACTION` inside the procedure can implicitly commit the caller's active transaction; `COMMIT` inside the procedure then commits the procedure's row. The final `ROLLBACK` cannot undo either committed change.

### Exercise 11. MySQL Helper Without Transaction Control

```sql
START TRANSACTION;
CALL lesson344_mysql_write_only('part-of-caller');
ROLLBACK;
```

**Answer:** With an InnoDB table and no implicit commits elsewhere, the helper's change participates in the caller's transaction and rolls back.

### Exercise 12. MySQL DELIMITER

**Question:** Does `DELIMITER //` commit a transaction?

**Answer:** No. It is a client directive used to send stored-program definitions containing multiple semicolons; it neither commits nor starts a transaction.

### Exercise 13. MySQL DDL Inside a Transaction

Caller runs `START TRANSACTION`, `INSERT`, `CREATE TABLE`, `ROLLBACK`.

**Answer:** Many MySQL DDL statements cause an implicit commit, so do not assume the `INSERT` and `CREATE TABLE` will both roll back. Verify specific statement and engine rules.

### Exercise 14. Oracle COMMIT Inside a Procedure

Caller inserts A, procedure inserts B and runs COMMIT, caller runs ROLLBACK.

**Answer:** Standard Oracle `COMMIT` inside a procedure commits the session transaction containing both A and B. The caller's subsequent rollback cannot undo the two committed rows.

### Exercise 15. Oracle Autonomous Transaction

Outer inserts A, autonomous procedure inserts B and runs COMMIT, outer runs ROLLBACK.

**Answer:** A rolls back; B remains persisted because it committed inside an autonomous transaction. It is not a savepoint.

### Exercise 16. Autonomous Audit Recording DONE Before Outer Rollback

**Question:** Does the DONE log accurately reflect the business outcome?

**Answer:** Not necessarily. The outer transaction may still fail; a committed autonomous log does not guarantee the business transaction succeeded. Design audit messages or use an outbox carefully.

### Exercise 17. SQLite RELEASE Inside an Outer Transaction

```sql
BEGIN;
SAVEPOINT s;
UPDATE lesson344_sqlite_accounts
SET balance = balance + 1
WHERE account_id = 10;
RELEASE s;
ROLLBACK;
```

**Answer:** The change still rolls back because the outer transaction never committed. `RELEASE` is not an independent commit.

### Exercise 18. Does SQLite Have CREATE PROCEDURE?

**Answer:** Core SQLite lacks native SQL stored procedures like `CREATE PROCEDURE`/`CALL`; applications coordinate multiple statements and transactions over the connection.

### Exercise 19. One Request Updating Three Tables Atomically

**Question:** Should the caller commit once, or should three helpers each commit?

**Answer:** Normally the caller should own one transaction and the helpers **should not commit or roll back**, unless the design deliberately uses a different pattern. That keeps all three updates atomic together.

### Exercise 20. Retrying After a Partial-Commit Procedure

A procedure commits batches 1 and 2, then fails on batch 3. The caller retries the request.

**Answer:** Do not rerun everything from scratch as if nothing happened; inspect checkpoints and skip or idempotently handle already-committed work.

### Exercise 21. Connection Loss Right at COMMIT

**Answer:** The outcome is uncertain. Preserve the same `request_key`, check recorded status, and enforce idempotency rather than generating a fresh request key and duplicating work.

### Exercise 22. Comparing Models

| Model | Key takeaway |
|---|---|
| Caller-owned | One transaction wraps non-committing helpers |
| Procedure-owned batch | Multiple commits, partial completion possible |
| SQL Server nested counter | Inner commit is not durable while outer stays open |
| MySQL START TRANSACTION in proc | Can implicitly commit preceding transaction |
| Oracle autonomous | Commits independently of the caller |
| SQLite savepoint | Partial rollback, not a separate transaction |

**Answer:** Each model defines a distinct boundary; never apply a universal assumption that "commit inside a procedure only commits the procedure."

### Exercise 23. What Work Must Stay Out of Long Transactions?

**Answer:** Slow network API calls, waiting on user input, or retry sleeps—these prolong lock retention. Keep transaction boundaries short while still enclosing the full invariant.

### Exercise 24. Does an Outbox Automatically Guarantee Exact Once-Only Delivery?

**Answer:** Not automatically. The dispatcher can publish a message and crash before marking it sent; consumers need idempotency/deduplication.

## 30. Checklist for Choosing Procedure Transaction Boundaries

1. **Identify invariants:** which rows/tables must commit together?
2. **Choose the transaction owner:** caller or procedure?
3. **Check DBMS/version:** understand `CALL`, transaction-control, and DDL rules.
4. **Separate blocks from transactions:** `BEGIN ... END` does not mean start transaction.
5. **Define helper APIs:** do helpers commit/rollback, or only write and raise?
6. **Account for outer transactions:** could the procedure be called under JDBC/ORM `@Transactional`?
7. **Design error handling:** who rolls back on failure, and are savepoints or exception handlers used?
8. **Avoid accidental implicit commits:** watch MySQL/Oracle DDL and self-committing helpers.
9. **When batch-committing:** persist checkpoint and batch data in the same transaction with idempotency.
10. **When integrating outside the DB:** use an outbox or idempotency keys rather than external side effects inside blind retries.
11. **Test failure paths:** error before commit, error after one commit, and connection drop at commit.
12. **Document the contract:** callers must know whether partial commits are possible.

## 31. Quick Reference Table

| Question | Short answer |
|---|---|
| Does a stored procedure have its own transaction by default? | **No** |
| Is PL/pgSQL/MySQL/PLSQL block `BEGIN` a `BEGIN transaction`? | No |
| Can a PostgreSQL function `COMMIT`? | No |
| Can a PostgreSQL procedure `COMMIT`? | Yes, in eligible `CALL`/`DO` contexts |
| Can a PostgreSQL `CALL` inside explicit `BEGIN` let the procedure `COMMIT`? | No |
| Can a PostgreSQL `EXCEPTION` block contain `COMMIT`? | No |
| Can a PostgreSQL `SECURITY DEFINER` procedure control transactions? | No |
| What does SQL Server `@@TRANCOUNT` reflect? | Nesting depth of open `BEGIN TRAN` calls |
| Does a SQL Server inner `COMMIT` commit independently? | No while an outer transaction is active |
| What does SQL Server `ROLLBACK` without a savepoint affect? | Usually rolls back the whole transaction |
| What is SQL Server `XACT_STATE() = -1`? | Uncommittable transaction |
| What can MySQL `START TRANSACTION` inside a proc do? | Implicitly commit an already-open transaction |
| Can MySQL stored functions/triggers control transactions? | Restricted/prohibited |
| Can MySQL DDL inside a transaction implicitly commit? | Yes, in many cases |
| Who does Oracle `COMMIT` inside a proc affect? | Usually the entire session/caller transaction |
| What is an Oracle autonomous transaction? | A separate transaction able to commit independently |
| Does SQLite have native SQL stored procedures? | No |
| Does SQLite `RELEASE SAVEPOINT` under an outer transaction commit independently? | No |
| Do savepoints replace commits? | No |
| If batch 2 fails after batch 1 commits, does batch 1 roll back? | No |
| What must a transaction retry boundary cover? | Reads, checks, writes, and commit |
| What if connection drops at `COMMIT`? | Outcome may be unknown |
| What does an idempotency key provide? | Identifies the same logical request across retries |
| What does an outbox provide? | Persists event state in-transaction for post-commit dispatch |
| Which design integrates best with ORMs? | Non-committing helpers under one caller-managed transaction |

## 32. Conclusion

**A procedure's transaction boundary is a contract governing commit and rollback authority, not merely where `BEGIN`/`END` appear.** The very same `COMMIT` keyword can:

- Be rejected by PostgreSQL because the procedure was called inside a caller's transaction block.
- Merely decrement `@@TRANCOUNT` in SQL Server without committing the outer transaction.
- End a MySQL procedure-opened transaction after `START TRANSACTION` implicitly committed the prior one.
- Commit all uncommitted work on an Oracle session, including the caller's changes.
- Not exist as a native SQL stored-procedure feature in SQLite.

Before deploying a procedure, answer clearly:

> **Who owns the transaction? Does the procedure self-commit or roll back? If an error occurs after a commit, what has already been persisted? How does it behave when called inside an outer transaction?**

When a business flow requires **all-or-nothing** consistency across multiple tables, prefer a caller-owned contract with helpers that never terminate transactions themselves, unless a different architecture is deliberately designed end to end. If you choose **batch commits**, explicitly expose partial completion, checkpoints, retries, and idempotency.

Above all, **never port stored procedures across DBMSs while assuming identical transaction-boundary behavior**. These differences can silently alter persisted data even without changing any high-level business logic.

## References

- [PostgreSQL — Transaction Management in PL/pgSQL](https://www.postgresql.org/docs/current/plpgsql-transactions.html): transaction control in `CALL`/`DO`, nested calls, cursors, and `EXCEPTION` blocks.
- [PostgreSQL — CREATE PROCEDURE](https://www.postgresql.org/docs/current/sql-createprocedure.html): `SECURITY DEFINER` and transaction-control restrictions when procedures specify `SET`.
- [PostgreSQL — CALL](https://www.postgresql.org/docs/current/sql-call.html): conditions for invoking procedures and transaction control.
- [PostgreSQL — PL/pgSQL Errors and Messages](https://www.postgresql.org/docs/current/plpgsql-errors-and-messages.html): exception handling and error messages.
- [Microsoft Learn — BEGIN TRANSACTION](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/begin-transaction-transact-sql): nested transactions in SQL Server.
- [Microsoft Learn — @@TRANCOUNT](https://learn.microsoft.com/en-us/sql/t-sql/functions/trancount-transact-sql): session transaction nesting counter.
- [Microsoft Learn — XACT_STATE](https://learn.microsoft.com/en-us/sql/t-sql/functions/xact-state-transact-sql): checking whether a transaction is committable.
- [Microsoft Learn — TRY...CATCH](https://learn.microsoft.com/en-us/sql/t-sql/language-elements/try-catch-transact-sql): error handling and transactions in T-SQL.
- [MySQL — START TRANSACTION, COMMIT, and ROLLBACK](https://dev.mysql.com/doc/refman/8.4/en/commit.html): transaction control, autocommit, and nested transactions.
- [MySQL — Stored Program Restrictions](https://dev.mysql.com/doc/refman/8.4/en/stored-program-restrictions.html): restrictions on transaction control inside functions and triggers.
- [MySQL — Statements That Cause an Implicit Commit](https://dev.mysql.com/doc/refman/8.4/en/implicit-commit.html): implicit commits caused by DDL and special statements.
- [Oracle Database — AUTONOMOUS_TRANSACTION Pragma](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/AUTONOMOUS_TRANSACTION-pragma.html): autonomous transactions and interaction with callers.
- [Oracle Database — Transaction Processing and Control](https://docs.oracle.com/en/database/oracle/oracle-database/19/lnpls/transaction-processing-and-control.html): commit, rollback, and savepoints in PL/SQL.
- [SQLite — Transaction](https://www.sqlite.org/lang_transaction.html): `BEGIN`, `COMMIT`, and `ROLLBACK`.
- [SQLite — SAVEPOINT](https://www.sqlite.org/lang_savepoint.html): `SAVEPOINT`, `RELEASE`, and `ROLLBACK TO`.

# Reproducing Dirty Read, Non-Repeatable Read, and Phantom Read with Two SQL Server Sessions

Two-session experiments let you directly observe how transaction isolation levels control what a query can read while another transaction is writing. In SQL Server, three classic phenomena can be reproduced:

- **Dirty read:** reading a value written by an uncommitted transaction that may later roll back.
- **Non-repeatable read:** reading the same row twice within a single transaction and receiving two different values because another transaction committed an update in between.
- **Phantom read:** running the same query predicate twice and getting a different set or count of rows because another transaction inserted or deleted matching rows in between.

The examples below use SQL Server Management Studio (SSMS) or an equivalent SQL client. Open **two separate query windows**, connected to the same SQL Server instance and the same database. Run the setup section once, then perform each exercise in exact order. In each exercise, Session A holds a transaction open with `WAITFOR`; execute Session B's statements while Session A is waiting.

## 1. Preparing the Experiment Environment

Choose a test database where you have permission to create tables. For example:

```sql
USE YourTestDatabase;
GO

-- Table for dirty read and non-repeatable read.
IF OBJECT_ID(N'dbo.IsolationLabAccount', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.IsolationLabAccount
    (
        AccountId INT NOT NULL
            CONSTRAINT PK_IsolationLabAccount PRIMARY KEY,
        Balance DECIMAL(12, 2) NOT NULL
    );
END;
GO

IF NOT EXISTS
(
    SELECT 1
    FROM dbo.IsolationLabAccount
    WHERE AccountId = 1
)
BEGIN
    INSERT INTO dbo.IsolationLabAccount (AccountId, Balance)
    VALUES (1, 1000.00);
END;
GO

-- Table for phantom read.
IF OBJECT_ID(N'dbo.IsolationLabSlot', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.IsolationLabSlot
    (
        SlotId INT IDENTITY(1, 1) NOT NULL
            CONSTRAINT PK_IsolationLabSlot PRIMARY KEY,
        RoomId INT NOT NULL,
        SlotNo INT NOT NULL,
        Label NVARCHAR(50) NULL
    );
END;
GO

IF NOT EXISTS
(
    SELECT 1
    FROM sys.indexes
    WHERE object_id = OBJECT_ID(N'dbo.IsolationLabSlot')
      AND name = N'IX_IsolationLabSlot_Room_Slot'
)
BEGIN
    CREATE INDEX IX_IsolationLabSlot_Room_Slot
        ON dbo.IsolationLabSlot (RoomId, SlotNo);
END;
GO

IF NOT EXISTS
(
    SELECT 1
    FROM dbo.IsolationLabSlot
    WHERE RoomId = 1 AND SlotNo = 10
)
    INSERT INTO dbo.IsolationLabSlot (RoomId, SlotNo, Label)
    VALUES (1, 10, N'Seat 10');

IF NOT EXISTS
(
    SELECT 1
    FROM dbo.IsolationLabSlot
    WHERE RoomId = 1 AND SlotNo = 20
)
    INSERT INTO dbo.IsolationLabSlot (RoomId, SlotNo, Label)
    VALUES (1, 20, N'Seat 20');
GO

-- Check isolation configuration of the current database.
SELECT
    name,
    is_read_committed_snapshot_on,
    snapshot_isolation_state_desc
FROM sys.databases
WHERE database_id = DB_ID();
GO
```

Replace `YourTestDatabase` with your test database name. The `IsolationLabSlot` table has an index on `(RoomId, SlotNo)` so SQL Server can seek a specific key range in the phantom exercise. This index is especially important when observing `SERIALIZABLE` and key-range locks.

Configuration check results:

- `is_read_committed_snapshot_on = 0`: `READ COMMITTED` typically uses shared locks when reading.
- `is_read_committed_snapshot_on = 1`: `READ COMMITTED` uses statement-level row versioning (RCSI).
- `snapshot_isolation_state_desc = ON`: `SNAPSHOT` isolation can be used if the account and session meet the requirements.

Do not toggle database-wide isolation options on a shared database just to run an exercise. Commands that alter database configuration are mentioned in the optional section; run them only in a test database and when authorized.

## 2. Rules for Running Two Sessions

In each exercise:

1. Paste and run the **Session A** script first. Script A opens a transaction, executes its first read or write, and waits 20 seconds using `WAITFOR DELAY`.
2. While A is waiting, switch to the **Session B** window and run script B.
3. Observe whether B runs immediately or blocks, then return to A to inspect the subsequent read result.
4. If you do not manage to run B within 20 seconds, re-run A. You can increase the `WAITFOR` interval to 30 or 60 seconds.

Each window must be a separate connection. Two tabs sharing the same connection do not produce two independent transaction sessions. Also make sure both windows target the same database on the same SQL Server instance.

## 3. Experiment 1: Reproducing Dirty Read

The goal is for Session B to read an uncommitted value written by Session A. Afterwards, A rolls back, proving that the value B read never became committed data.

Before starting, ensure the initial balance is `1000.00`:

```sql
UPDATE dbo.IsolationLabAccount
SET Balance = 1000.00
WHERE AccountId = 1;
```

### Session A — Write Without Committing

Run in Window A:

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

UPDATE dbo.IsolationLabAccount
SET Balance = 500.00
WHERE AccountId = 1;

SELECT N'Session A: uncommitted value' AS Message,
       AccountId, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;

-- Switch to Session B during this wait window.
WAITFOR DELAY '00:00:20';

ROLLBACK TRANSACTION;

SELECT N'Session A: value after ROLLBACK' AS Message,
       AccountId, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;
```

For 20 seconds, A holds the transaction open with the uncommitted value `500.00`. A will roll back after the delay expires.

### Session B — Read Under READ UNCOMMITTED

Run in Window B while A is in `WAITFOR`:

```sql
USE YourTestDatabase;
GO
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT N'Session B: read while A is uncommitted' AS Message,
       AccountId, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;
```

**Expected outcome:**

- B can read `500.00` even though A has not committed.
- Afterwards A runs `ROLLBACK`; the persisted value reverts to `1000.00`.
- B read a value that was never committed. This is a dirty read.

For comparison, re-run part A, but in Session B use `READ COMMITTED`:

```sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT AccountId, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;
```

With locking `READ COMMITTED` (RCSI off), B waits for A to finish its transaction. Once A rolls back, B reads `1000.00`. If RCSI is on, B reads the previously committed version without waiting on the write lock and never sees `500.00`.

`READ UNCOMMITTED` can also be applied to a single query via the `WITH (NOLOCK)` table hint, but `NOLOCK` does not mean a query never waits: it can still require schema-stability locks and can read inconsistent results while data is being moved or structurally altered. Do not use it for financial data or business decisions requiring accuracy.

## 4. Experiment 2: Reproducing Non-Repeatable Read

The goal is for Session A to read the same row twice within one transaction and receive different values because Session B committed an update between the two reads.

Reset the data before the experiment:

```sql
UPDATE dbo.IsolationLabAccount
SET Balance = 1000.00
WHERE AccountId = 1;
```

### Session A — Read Twice Under READ COMMITTED

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT N'Read 1' AS ReadStep,
       AccountId, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;

WAITFOR DELAY '00:00:20';

SELECT N'Read 2' AS ReadStep,
       AccountId, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;

COMMIT TRANSACTION;
```

### Session B — Update and Commit While A Waits

```sql
USE YourTestDatabase;
GO
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

UPDATE dbo.IsolationLabAccount
SET Balance = 900.00
WHERE AccountId = 1;

COMMIT TRANSACTION;
```

Run B while A is waiting. B can update and commit because the shared lock from the first `SELECT` under locking `READ COMMITTED` was released as soon as the statement finished. When A executes its second `SELECT`, A sees `900.00`.

Expected outcome:

| Session | Read step | Value |
|---|---|---:|
| A | SELECT #1 | 1000.00 |
| B | UPDATE then COMMIT | 900.00 |
| A | SELECT #2 | 900.00 |

Two reads of the same row inside a single transaction yield different results. That is a non-repeatable read.

### Comparison with REPEATABLE READ

Reset the balance to `1000.00`, then re-run A with:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
```

Session B still runs the `UPDATE` above. This time, A's shared lock is held until the transaction ends. B must wait to update the row. A's second read remains `1000.00`; only after A commits can B proceed and commit `900.00`.

`REPEATABLE READ` prevents modifications to rows already read by A within the transaction, but as the next experiment shows, it does not yet prevent new rows from appearing within the query predicate.

## 5. Experiment 3: Reproducing Phantom Read Under REPEATABLE READ

A phantom read occurs when a predicate-based query returns a different set of rows on a subsequent execution. A new row may be inserted, or an existing row may be updated to start or stop matching the predicate.

In this experiment, Session A counts seats with `RoomId = 1` and `SlotNo` between 10 and 20. Initially there are only two rows: seat 10 and seat 20. Session B inserts seat 15 into that range.

Reset the data before the experiment:

```sql
DELETE FROM dbo.IsolationLabSlot
WHERE RoomId = 1 AND SlotNo = 15;

SELECT SlotId, RoomId, SlotNo, Label
FROM dbo.IsolationLabSlot
WHERE RoomId = 1 AND SlotNo BETWEEN 10 AND 20
ORDER BY SlotNo;
```

The initial result has two rows.

### Session A — Read the Range Twice Under REPEATABLE READ

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

BEGIN TRANSACTION;

SELECT N'Read 1' AS ReadStep,
       COUNT_BIG(*) AS SlotCount
FROM dbo.IsolationLabSlot
     WITH (INDEX(IX_IsolationLabSlot_Room_Slot))
WHERE RoomId = 1
  AND SlotNo BETWEEN 10 AND 20;

WAITFOR DELAY '00:00:20';

SELECT N'Read 2' AS ReadStep,
       COUNT_BIG(*) AS SlotCount
FROM dbo.IsolationLabSlot
     WITH (INDEX(IX_IsolationLabSlot_Room_Slot))
WHERE RoomId = 1
  AND SlotNo BETWEEN 10 AND 20;

COMMIT TRANSACTION;
```

### Session B — Insert a Matching Row

Run while A is waiting:

```sql
USE YourTestDatabase;
GO

INSERT INTO dbo.IsolationLabSlot (RoomId, SlotNo, Label)
VALUES (1, 15, N'Seat 15');
```

Under `REPEATABLE READ`, A holds shared locks on the rows it read, but does not lock the entire gap between them. Therefore B can insert the new row with `SlotNo = 15` and commit. A's second count returns 3 instead of 2.

This is a phantom read: the exact same query within the same transaction returns a different row set or count because a new row became a member of the result set.

## 6. Preventing Phantoms with SERIALIZABLE and Key-Range Locks

SQL Server `SERIALIZABLE` holds the locks needed to protect the entire queried key range. With index `(RoomId, SlotNo)`, the range query in Session A can acquire key-range locks to prevent another transaction from inserting a new key into that range before A finishes.

Delete row 15 before re-running:

```sql
DELETE FROM dbo.IsolationLabSlot
WHERE RoomId = 1 AND SlotNo = 15;
```

### Session A — Range Query Under SERIALIZABLE

```sql
USE YourTestDatabase;
GO
SET NOCOUNT ON;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

BEGIN TRANSACTION;

SELECT N'Read 1' AS ReadStep,
       COUNT_BIG(*) AS SlotCount
FROM dbo.IsolationLabSlot
     WITH (INDEX(IX_IsolationLabSlot_Room_Slot))
WHERE RoomId = 1
  AND SlotNo BETWEEN 10 AND 20;

WAITFOR DELAY '00:00:20';

SELECT N'Read 2' AS ReadStep,
       COUNT_BIG(*) AS SlotCount
FROM dbo.IsolationLabSlot
     WITH (INDEX(IX_IsolationLabSlot_Room_Slot))
WHERE RoomId = 1
  AND SlotNo BETWEEN 10 AND 20;

COMMIT TRANSACTION;
```

### Session B — Attempt to Insert Seat 15

```sql
USE YourTestDatabase;
GO

INSERT INTO dbo.IsolationLabSlot (RoomId, SlotNo, Label)
VALUES (1, 15, N'Seat 15');
```

Run B while A is in `WAITFOR`. This time, B's `INSERT` blocks waiting on the key-range lock held by A. A's second read still sees two rows and commits. Only after A commits can B complete its insert. A subsequent query will then see three rows.

Key difference:

| Session A isolation level | B inserts `SlotNo = 15` | Session A second read |
|---|---|---:|
| `REPEATABLE READ` | Can complete before A commits | 3 — phantom occurs |
| `SERIALIZABLE` | Blocked until A finishes | 2 — no phantom inside transaction A |

Key-range locks depend on the execution plan and indexes. This lab uses `INDEX(IX_IsolationLabSlot_Room_Slot)` so SQL Server accesses the range index directly. In production systems, do not add index hints arbitrarily; inspect the execution plan and locking behavior against actual schema, statistics, and data.

## 7. SNAPSHOT and READ_COMMITTED_SNAPSHOT in SQL Server

SQL Server also provides row versioning mechanisms. Two modes are frequently confused:

- **READ_COMMITTED_SNAPSHOT (RCSI):** when enabled on a database, `READ COMMITTED` reads consistent versions at the statement level. Two separate `SELECT` statements in the same transaction can receive two different snapshots; therefore non-repeatable reads and phantoms can still occur across statements.
- **SNAPSHOT isolation:** each transaction reads from a transaction-level consistent snapshot. Changes committed by other transactions after the snapshot do not appear in subsequent reads of the current transaction. Dirty reads, non-repeatable reads, and phantom reads by standard definitions do not occur within that snapshot.

`SNAPSHOT` requires `ALLOW_SNAPSHOT_ISOLATION` to be enabled on the database. In a test database, an authorized user can enable it with:

```sql
ALTER DATABASE YourTestDatabase
SET ALLOW_SNAPSHOT_ISOLATION ON;
```

This is a database-level configuration change. Run it only when permitted and in a test environment; do not enable it on a shared database without assessing its impact.

### Testing Non-Repeatable Read Under SNAPSHOT

Once `ALLOW_SNAPSHOT_ISOLATION` is `ON`, reset the balance to `1000.00`.

Session A:

```sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT N'Read 1' AS ReadStep, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;

WAITFOR DELAY '00:00:20';

SELECT N'Read 2' AS ReadStep, Balance
FROM dbo.IsolationLabAccount
WHERE AccountId = 1;

COMMIT TRANSACTION;
```

Session B, run while A waits:

```sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRANSACTION;

UPDATE dbo.IsolationLabAccount
SET Balance = 900.00
WHERE AccountId = 1;

COMMIT TRANSACTION;
```

A sees the same value in both reads because the transaction continues reading its snapshot. B can update and commit without waiting on a read shared lock from A as it would under locking `READ COMMITTED`.

Snapshot isolation is not synonymous with serializable. Two transactions can read the same snapshot and update different rows, leading to write skew if a business invariant spans multiple rows. When two transactions update the same row that has changed since their snapshot, SQL Server can abort one transaction with an update conflict error (typically error 3960). Choose `SERIALIZABLE` or an appropriate invariant-protection mechanism when strict serializability is required.

## 8. Phenomenon Matrix by Isolation Level in SQL Server

The following table summarizes general behavior across standard SQL Server isolation levels:

| Isolation level | Dirty read | Non-repeatable read | Phantom read |
|---|---:|---:|---:|
| `READ UNCOMMITTED` | Possible | Possible | Possible |
| `READ COMMITTED` (locking or RCSI) | No | Possible | Possible |
| `REPEATABLE READ` | No | No | Possible |
| `SERIALIZABLE` | No | No | No |
| `SNAPSHOT` | No | No within snapshot transaction | No within snapshot transaction |

Note on RCSI: it changes how `READ COMMITTED` reads data from shared locks to statement-level row versioning, but it does not turn `READ COMMITTED` into `SNAPSHOT`. Each statement gets its own snapshot, so two queries in the same transaction can still observe different committed states.

## 9. Interpreting Results and Distinguishing the Three Phenomena

| Phenomenon | What do the two sessions do? | Sign to observe |
|---|---|---|
| Dirty read | A updates without committing; B reads at `READ UNCOMMITTED` | B sees A's new value; A rolls back, making that value disappear |
| Non-repeatable read | A reads a row twice; B updates and commits in between | Values for the same primary key differ between the two reads |
| Phantom read | A runs the same range query twice; B inserts a matching row | Row set or `COUNT(*)` changes on the second read |

Do not confuse non-repeatable read with phantom read:

- Non-repeatable read usually refers to **a row already read** whose values change.
- Phantom read refers to **the set of rows matching a predicate** changing; a new row appears or an existing row starts/stops matching the predicate.

## 10. Reasons an Experiment May Not Produce Expected Results

- **Running B too late:** A's `WAITFOR` already expired and the transaction committed/rolled back. Re-run A and execute B within the wait window.
- **Two windows sharing one connection:** open two query windows with two separate sessions and verify distinct `@@SPID` values:

  ```sql
  SELECT @@SPID AS SessionId, DB_NAME() AS DatabaseName;
  ```

- **Two sessions on different databases:** verify `DB_NAME()` is identical in both A and B.
- **Data altered from a previous exercise:** reset the balance or delete row seat 15 before each trial.
- **Old transaction left open:** check the Messages/Results pane and run `COMMIT` or `ROLLBACK` as appropriate before starting a new exercise.
- **RCSI is enabled:** `READ COMMITTED` still prevents dirty reads, but how it avoids lock waits differs from locking `READ COMMITTED`. Check `is_read_committed_snapshot_on`.
- **Missing range index:** `SERIALIZABLE` still protects the predicate, though lock types and granularity may differ. Keep the index from the lab to observe key-range behavior more easily.
- **B using a different hint or isolation level:** ensure B is not inadvertently running `READ UNCOMMITTED`, `NOLOCK`, or inside an older transaction.
- **Query timeout/cancellation:** increase `WAITFOR` or client query timeouts, but do not keep test transactions open longer than necessary.

You can inspect the current session with:

```sql
SELECT
    @@SPID AS SessionId,
    DB_NAME() AS DatabaseName,
    SESSIONPROPERTY('ANSI_NULLS') AS AnsiNulls;
```

When investigating locks, DBAs can use DMVs such as `sys.dm_tran_locks`, `sys.dm_exec_requests`, and `sys.dm_os_waiting_tasks`. Querying DMVs requires appropriate permissions and should be filtered to the specific lab sessions.

## 11. Cleanup After Experiments

If you only want to restore data to the initial state:

```sql
UPDATE dbo.IsolationLabAccount
SET Balance = 1000.00
WHERE AccountId = 1;

DELETE FROM dbo.IsolationLabSlot
WHERE RoomId = 1 AND SlotNo = 15;
```

If you no longer need the lab tables, you can drop them in the test database:

```sql
DROP TABLE IF EXISTS dbo.IsolationLabSlot;
DROP TABLE IF EXISTS dbo.IsolationLabAccount;
```

Do not run `DROP TABLE` if these tables are being used for other purposes.

## 12. Key Takeaways

- SQL Server `READ UNCOMMITTED` permits dirty reads; `READ COMMITTED` prevents dirty reads.
- `READ COMMITTED` does not guarantee that a row keeps the same value across two statements in the same transaction.
- `REPEATABLE READ` holds shared locks on rows read until the end of the transaction, but does not protect the full key range so phantoms can still appear.
- `SERIALIZABLE` protects predicates with appropriate range locks, preventing inserts or modifications that introduce phantoms inside the transaction.
- `READ_COMMITTED_SNAPSHOT` uses statement-level snapshots; it does not provide a fixed transaction-wide snapshot.
- `SNAPSHOT` uses transaction-level row versioning and requires `ALLOW_SNAPSHOT_ISOLATION ON`.
- Snapshot isolation prevents the read anomalies above within the snapshot, but is not equivalent to serializable; write skew remains possible.
- For meaningful two-session experiments, use two connections, the same database, and run Session B while Session A holds its transaction open.
- Only enable database-level isolation options in authorized test environments.

Two-session experiments turn isolation level names into observable behavior. Start with `READ UNCOMMITTED` to see a dirty read, use `READ COMMITTED` to see a non-repeatable read, and compare `REPEATABLE READ` against `SERIALIZABLE` to see phantoms allowed or blocked by key-range locks. Finally, contrast RCSI and `SNAPSHOT` to understand how row versioning changes read behavior in SQL Server.

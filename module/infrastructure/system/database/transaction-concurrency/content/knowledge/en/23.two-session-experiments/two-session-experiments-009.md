# Testing the Same Execution Schedule Under Different Isolation Levels

The easiest way to understand isolation levels is to run the exact same scenario across two database sessions, change only the isolation level, and observe the outcome. One session holds a transaction open; the other reads or writes the same data before the first transaction finishes. That makes it clear when an operation blocks, when it sees an older version, when read results change, and when the database aborts a transaction.

This lab uses **SQL Server** syntax as its primary environment so you can observe `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, `SERIALIZABLE`, and `SNAPSHOT`. Each experiment is followed by guidance on interpreting the results and notes on differences in PostgreSQL, MySQL InnoDB, and Oracle. Identically named levels across DBMSs do not always share identical implementations.

The goal is not to memorize a theoretical matrix. The goal is to know how to coordinate two sessions, predict outcomes, run experiments, explain why the observed behavior occurs, and choose the right protection mechanism for a business invariant.

## 1. Setting Up the Two-Session Lab

Open two independent query windows, called **Session A** and **Session B**. Each window must use its own connection to the same database. Do not run both sides of a scenario on the same connection because they will no longer act as two independent transactions.

In SQL Server Management Studio, open two query windows. In Azure Data Studio or another client, open two separate connection tabs. Verify that both connect to the right database.

The examples use the current database and the `dbo` schema. Create the test tables once:

~~~sql
DROP TABLE IF EXISTS dbo.LabBooking;
DROP TABLE IF EXISTS dbo.LabAccount;
DROP TABLE IF EXISTS dbo.LabDoctorOnCall;
GO

CREATE TABLE dbo.LabAccount
(
    AccountId int NOT NULL PRIMARY KEY,
    Balance int NOT NULL
        CONSTRAINT CK_LabAccount_Balance CHECK (Balance >= 0)
);

INSERT INTO dbo.LabAccount(AccountId, Balance)
VALUES (1, 1000);

CREATE TABLE dbo.LabBooking
(
    BookingId int IDENTITY(1,1) NOT NULL PRIMARY KEY,
    RoomId int NOT NULL,
    BookingStatus varchar(20) NOT NULL,
    Note varchar(100) NULL
);

CREATE INDEX IX_LabBooking_Room_Status
ON dbo.LabBooking(RoomId, BookingStatus);

CREATE TABLE dbo.LabDoctorOnCall
(
    ShiftId int NOT NULL,
    DoctorId int NOT NULL,
    IsOnCall bit NOT NULL,
    CONSTRAINT PK_LabDoctorOnCall
        PRIMARY KEY (ShiftId, DoctorId)
);

INSERT INTO dbo.LabDoctorOnCall(ShiftId, DoctorId, IsOnCall)
VALUES (10, 1, 1), (10, 2, 1);
GO
~~~

`LabAccount` serves dirty read, non-repeatable read, and lost update exercises. `LabBooking` is used to test phantoms. `LabDoctorOnCall` illustrates write skew: every shift requires at least one doctor remaining on call.

### 1.1. Rules for Running Two Sessions

Blocks using `WAITFOR` create a time window for the other session to run. When executing:

1. Run Session A's part first.
2. While A is waiting on `WAITFOR` or holding its transaction open, run Session B's part.
3. Observe whether B returns immediately, waits, or throws an error.
4. Wait for both A and B to finish before moving to the next scenario.
5. If a session errors, inspect and close any open transaction before continuing.

Do not re-run the table creation script between sessions. Do not close a window while a transaction is open unless you intentionally want to test disconnect-induced rollback behavior.

### 1.2. Checking and Closing Open Transactions

In SQL Server, you can check the current transaction state:

~~~sql
SELECT @@TRANCOUNT AS OpenTransactionCount,
       XACT_STATE() AS TransactionState;
~~~

If a transaction remains open from a prior experiment, roll it back before proceeding:

~~~sql
IF XACT_STATE() <> 0
    ROLLBACK TRANSACTION;
~~~

Common `XACT_STATE` values:

- `1`: an active transaction exists and can still commit.
- `0`: no active transaction.
- `-1`: transaction is uncommittable; full rollback is required.

The isolation level is scoped to the connection and persists across subsequent statements. Explicitly set the required level at the start of each scenario. When using connection pooling in applications, ensure session state is properly reset before returning a connection to another request.

## 2. Experiment 1: Dirty Read with READ UNCOMMITTED

A dirty read happens when a transaction reads uncommitted changes made by another transaction. If the writer later rolls back, the data the reader saw never actually became committed state.

Reset the balance before testing:

~~~sql
UPDATE dbo.LabAccount
SET Balance = 1000
WHERE AccountId = 1;
~~~

### Session A — Update Without Committing

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

UPDATE dbo.LabAccount
SET Balance = 900
WHERE AccountId = 1;

-- Hold the transaction open for 15 seconds.
WAITFOR DELAY '00:00:15';

ROLLBACK TRANSACTION;
~~~

### Session B — Read While A Is Still Open

Run B immediately after A begins `WAITFOR`:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ UNCOMMITTED;

SELECT AccountId, Balance
FROM dbo.LabAccount
WHERE AccountId = 1;
~~~

**Expected outcome:** Session B can read `Balance = 900` even though A has not committed. After 15 seconds, A rolls back and the balance returns to 1000. The value 900 seen by B was dirty data.

Now repeat the same schedule, switching Session B to `READ COMMITTED`:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT AccountId, Balance
FROM dbo.LabAccount
WHERE AccountId = 1;
~~~

In a SQL Server configuration using locking `READ COMMITTED`, B must wait on A's write lock. When A rolls back, B resumes and reads 1000. B never sees 900.

If the database has `READ_COMMITTED_SNAPSHOT` enabled, plain `READ COMMITTED` uses row versioning for `SELECT` and can read the previously committed version without waiting on A. The value is still not 900; B normally reads 1000 from the committed version.

### What to Observe

| Session B | Behavior while A is open | Value observed |
|---|---|---:|
| READ UNCOMMITTED | Can read without waiting on write lock | Uncommitted 900 |
| READ COMMITTED, locking | Waits for A to commit/roll back | 1000 after rollback |
| READ COMMITTED, RCSI | Reads committed version, typically without waiting on writer | 1000 |

`READ UNCOMMITTED` reduces blocking by accepting uncommitted reads. That can cause reports, limit checks, or business decisions to rely on data that will be rolled back.

Do not use `READ UNCOMMITTED` or `NOLOCK` just to make queries faster when accuracy matters. A dirty read is not a consistent read.

## 3. Experiment 2: Non-Repeatable Read with READ COMMITTED

A non-repeatable read occurs when the same transaction re-reads a row and receives a different value because another transaction committed an update between the two reads.

Reset the balance:

~~~sql
UPDATE dbo.LabAccount
SET Balance = 1000
WHERE AccountId = 1;
~~~

### Session A — Read Twice in One Transaction

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT Balance AS FirstRead
FROM dbo.LabAccount
WHERE AccountId = 1;

WAITFOR DELAY '00:00:15';

SELECT Balance AS SecondRead
FROM dbo.LabAccount
WHERE AccountId = 1;

COMMIT TRANSACTION;
~~~

### Session B — Update Between the Two Reads

Run B while A is in `WAITFOR`:

~~~sql
UPDATE dbo.LabAccount
SET Balance = 1200
WHERE AccountId = 1;
~~~

Under locking `READ COMMITTED`, the shared lock of a plain `SELECT` is released after the statement completes. Thus, B can update and commit while A waits. A's second `SELECT` starts after B commits and can return 1200.

A read 1000 and then 1200 within the same transaction. This is a non-repeatable read.

### Repeat with REPEATABLE READ

Reset `Balance = 1000`. Update Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

BEGIN TRANSACTION;

SELECT Balance AS FirstRead
FROM dbo.LabAccount
WHERE AccountId = 1;

WAITFOR DELAY '00:00:15';

SELECT Balance AS SecondRead
FROM dbo.LabAccount
WHERE AccountId = 1;

COMMIT TRANSACTION;
~~~

Session B still runs `UPDATE Balance = 1200` as before. Under `REPEATABLE READ`, A holds its shared lock on the read row until the transaction finishes. B must wait for A to commit. A's second read remains 1000; only after A commits can B perform its update.

### Repeat with SNAPSHOT

SQL Server must have snapshot support enabled before testing. An administrator can enable it once if no other database state constraints apply:

~~~sql
ALTER DATABASE CURRENT
SET ALLOW_SNAPSHOT_ISOLATION ON;
~~~

Once configured, reset `Balance = 1000`. Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;

BEGIN TRANSACTION;

SELECT Balance AS FirstRead
FROM dbo.LabAccount
WHERE AccountId = 1;

WAITFOR DELAY '00:00:15';

SELECT Balance AS SecondRead
FROM dbo.LabAccount
WHERE AccountId = 1;

COMMIT TRANSACTION;
~~~

Session B updates `Balance = 1200` and commits while A waits. `SNAPSHOT` maintains a transaction-level snapshot so A continues reading 1000, while B can commit without waiting on a plain read shared lock from A.

### Comparison Results

| Session A level | First read | B's behavior on UPDATE | A's second read |
|---|---:|---|---:|
| READ COMMITTED, locking | 1000 | Can commit between the two SELECTs | 1200 |
| REPEATABLE READ | 1000 | Waits for A's shared lock | 1000 |
| SNAPSHOT | 1000 | Can commit independently | 1000 |
| SERIALIZABLE | 1000 | UPDATE on read row must wait for A | 1000 |

`REPEATABLE READ` and `SERIALIZABLE` hold read locks via locking. `SNAPSHOT` uses row versions to keep read results stable. The values read match in this example, yet writer coordination differs.

## 4. Experiment 3: Phantom Read and Range Protection

A phantom read happens when the set of rows matching a predicate changes between two queries. Here Session A counts open bookings for room 10; Session B inserts a new booking for the same room.

Clear old test data and confirm there are initially no bookings:

~~~sql
DELETE FROM dbo.LabBooking
WHERE RoomId = 10;
~~~

### Session A — Query a Range of Data

First test with `READ COMMITTED`:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT COUNT(*) AS FirstCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

WAITFOR DELAY '00:00:15';

SELECT COUNT(*) AS SecondCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

COMMIT TRANSACTION;
~~~

### Session B — Insert a New Row Matching the Predicate

Run while A waits:

~~~sql
INSERT INTO dbo.LabBooking(RoomId, BookingStatus, Note)
VALUES (10, 'OPEN', 'Inserted by Session B');
~~~

A typically reads 0 on the first query and 1 on the second. A phantom row appeared in the result set.

### Repeat with REPEATABLE READ

Delete the test booking and re-run Session A at `REPEATABLE READ`:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;

BEGIN TRANSACTION;

SELECT COUNT(*) AS FirstCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

WAITFOR DELAY '00:00:15';

SELECT COUNT(*) AS SecondCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

COMMIT TRANSACTION;
~~~

Session B again inserts an `OPEN` row for `RoomId = 10`. `REPEATABLE READ` holds locks on rows already read, but does not protect the entire gap where a new row can appear. When no matching rows existed initially, there may be no keys to lock at all. B's `INSERT` can commit and A's second `SELECT` can see the phantom.

This is a major distinction between `REPEATABLE READ` and `SERIALIZABLE` in SQL Server.

### Repeat with SERIALIZABLE

Delete the test booking. Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

BEGIN TRANSACTION;

SELECT COUNT(*) AS FirstCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

WAITFOR DELAY '00:00:15';

SELECT COUNT(*) AS SecondCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

COMMIT TRANSACTION;
~~~

Session B attempts to `INSERT` matching the same predicate while A waits. With index `IX_LabBooking_Room_Status` and a suitable query plan, SQL Server uses key-range locks to protect the relevant index region. B's `INSERT` must wait for A to finish. A reads the same count both times; only after A commits can B proceed.

Without a suitable index, SQL Server still has to protect the predicate under the actual execution plan, though the lock scope may be wider and cause broader blocking. The index clarifies the range; it does not replace the isolation level.

### Repeat with SNAPSHOT

Delete the test booking. Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;

BEGIN TRANSACTION;

SELECT COUNT(*) AS FirstCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

WAITFOR DELAY '00:00:15';

SELECT COUNT(*) AS SecondCount
FROM dbo.LabBooking
WHERE RoomId = 10
  AND BookingStatus = 'OPEN';

COMMIT TRANSACTION;
~~~

Session B runs while A waits:

~~~sql
INSERT INTO dbo.LabBooking(RoomId, BookingStatus, Note)
VALUES (10, 'OPEN', 'Inserted during SNAPSHOT');
~~~

A reads the same count twice because the whole transaction uses one snapshot. Unlike `SERIALIZABLE`, `SNAPSHOT` does not lock ranges to block `INSERT`; it lets B commit while A continues reading its old snapshot.

### Comparison Results

| Session A level | B INSERTs matching row | A's second count |
|---|---|---:|
| READ COMMITTED | Can commit | Sees phantom |
| REPEATABLE READ | Can commit because empty range is unprotected | Can see phantom |
| SNAPSHOT | Can commit | No phantom inside A's snapshot |
| SERIALIZABLE | Blocked by appropriate key-range lock | No phantom before A ends |

Both phantoms and non-repeatable reads change query results, yet their scopes differ. Non-repeatable read concerns a row already read; phantom read concerns the set of rows matching a query predicate.

## 5. Experiment 4: Lost Update When Applications Write Absolute Values

A lost update occurs when two transactions read the same stale value, compute independently, and write absolute values. The later write overwrites the earlier write's result.

Set `Balance = 1000`:

~~~sql
UPDATE dbo.LabAccount
SET Balance = 1000
WHERE AccountId = 1;
~~~

Suppose two customers withdraw concurrently: A withdraws 100, B withdraws 200. If both read balance 1000 and compute in the application:

- A computes new balance 900.
- B computes new balance 800.
- If A writes 900 and then B writes 800, the final result is 800.
- The correct result if both withdrawals are accepted must be 700.

### Session A — Read and Hold Transaction

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT Balance
FROM dbo.LabAccount
WHERE AccountId = 1;

-- Suppose the application computes newBalance = 900.
WAITFOR DELAY '00:00:10';

UPDATE dbo.LabAccount
SET Balance = 900
WHERE AccountId = 1;

COMMIT TRANSACTION;
~~~

### Session B — Read the Same Value Before A Writes

While A waits, run:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT Balance
FROM dbo.LabAccount
WHERE AccountId = 1;

-- Suppose the application computes newBalance = 800.
WAITFOR DELAY '00:00:15';

UPDATE dbo.LabAccount
SET Balance = 800
WHERE AccountId = 1;

COMMIT TRANSACTION;
~~~

For the schedule to match, B must read 1000 before A executes `UPDATE`. A updates and commits first; then B writes 800 calculated from stale data. The final result is 800, losing the effect of the 100 withdrawal.

In your test environment, adjust `WAITFOR` or step through statements manually to ensure both `SELECT`s finish before A runs `UPDATE`. You can omit `WAITFOR` before the `UPDATE` and execute each statement manually in sequence.

### Fixing via Atomic Relative Update

Instead of sending an application-computed absolute value, let the database perform the subtraction against the current value:

~~~sql
UPDATE dbo.LabAccount
SET Balance = Balance - @amount
WHERE AccountId = 1
  AND Balance >= @amount;
~~~

Check the affected row count. If 1, the withdrawal was accepted; if 0, funds are insufficient or the account does not exist.

This eliminates lost updates for simple same-row deductions because each `UPDATE` evaluates on the latest version after lock coordination. If business logic requires checking multiple rows or multiple conditions, add transactions, constraints, or appropriate isolation.

## 6. Experiment 5: Write Skew Under SNAPSHOT

Snapshot isolation keeps reads stable and minimizes reader blocking of writers, but it is not synonymous with `SERIALIZABLE`. Write skew can happen when two transactions read the same invariant and then update different rows.

Suppose every shift must have at least one on-call doctor. Initially both doctor 1 and doctor 2 are on call:

~~~sql
SELECT *
FROM dbo.LabDoctorOnCall
WHERE ShiftId = 10;
~~~

The initial result has two rows with `IsOnCall = 1`.

Enable `SNAPSHOT` if not already enabled:

~~~sql
ALTER DATABASE CURRENT
SET ALLOW_SNAPSHOT_ISOLATION ON;
~~~

### Session A

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;

BEGIN TRANSACTION;

SELECT COUNT(*) AS OnCallCount
FROM dbo.LabDoctorOnCall
WHERE ShiftId = 10
  AND IsOnCall = 1;

-- A decides doctor 1 can go off call because 2 doctors remain.
WAITFOR DELAY '00:00:15';

UPDATE dbo.LabDoctorOnCall
SET IsOnCall = 0
WHERE ShiftId = 10
  AND DoctorId = 1;

COMMIT TRANSACTION;
~~~

### Session B

Run B while A waits:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;

BEGIN TRANSACTION;

SELECT COUNT(*) AS OnCallCount
FROM dbo.LabDoctorOnCall
WHERE ShiftId = 10
  AND IsOnCall = 1;

-- B also sees 2 doctors and decides doctor 2 can go off call.
WAITFOR DELAY '00:00:20';

UPDATE dbo.LabDoctorOnCall
SET IsOnCall = 0
WHERE ShiftId = 10
  AND DoctorId = 2;

COMMIT TRANSACTION;
~~~

Both transactions update different rows. SQL Server `SNAPSHOT` detects write conflicts when two transactions update the same row, yet in this schedule each writes its own row. Thus, both can commit, leaving zero doctors on call.

This is write skew: each decision is valid against its own snapshot, yet the combined decisions violate the invariant.

### Repeat with SERIALIZABLE

Restore the data:

~~~sql
UPDATE dbo.LabDoctorOnCall
SET IsOnCall = 1
WHERE ShiftId = 10;
~~~

Run the same two-session schedule after switching both to `SERIALIZABLE`. Both transactions read the on-call doctor set and hold locks protecting those rows/ranges. When each attempts to update a row whose read lock is held by the other, a deadlock can occur. SQL Server chooses one transaction as the victim; the other can complete. Afterwards, the full logic of the aborted transaction must be retried to re-read the remaining on-call count.

Exact behavior depends on timing and execution plan, yet both transactions cannot commit a schedule violating the invariant when `SERIALIZABLE` is applied properly across all write paths.

Another approach is to create a guard row per `ShiftId` and require every operation changing on-call status to lock that guard row before counting and updating. A guard row makes serialization explicit; all writers must adhere to the same protocol.

## 7. Summary of Experiment Outcomes

The table below describes typical SQL Server behavior with default locking `READ COMMITTED` and `SNAPSHOT` enabled. RCSI is a separate option that alters `READ COMMITTED` read behavior.

| Anomaly | READ UNCOMMITTED | READ COMMITTED | REPEATABLE READ | SNAPSHOT | SERIALIZABLE |
|---|---|---|---|---|---|
| Dirty read | Possible | No | No | No | No |
| Non-repeatable read | Possible | Possible | Prevented | Prevented | Prevented |
| Phantom read | Possible | Possible | Possible | Prevented within snapshot | Prevented via range protection |
| Lost update with absolute writes | Possible | Possible | May deadlock on lock conversion | Conflict if same row | Locks/aborts, handling required |
| Write skew on distinct rows | Possible | Possible | Possible | Possible | Prevented if applied properly |
| Plain reader blocks writer | Usually no | Possible, depends on RCSI | Yes | No for snapshot reads | Possible |
| Writer blocks plain reader | Usually no | Possible, depends on RCSI | Possible | Usually no | Possible |

Do not treat this table as a universal guarantee for all DBMSs. For example, PostgreSQL disallows dirty reads even when `READ UNCOMMITTED` is requested; PostgreSQL `REPEATABLE READ` prevents phantom reads via snapshots; MySQL InnoDB uses snapshot reads and next-key locking; SQL Server has its own row-versioning options.

## 8. Differences Running the Same Schedule on PostgreSQL

PostgreSQL uses MVCC and differs significantly from the SQL Server lab:

- `READ UNCOMMITTED` is accepted syntactically but behaves as `READ COMMITTED`. The dirty read experiment cannot observe uncommitted values in PostgreSQL.
- `READ COMMITTED` takes a new snapshot for each statement. Non-repeatable reads and phantoms can appear when another transaction commits between two statements.
- `REPEATABLE READ` uses a single snapshot for the entire transaction and in PostgreSQL prevents both non-repeatable reads and phantom reads. However, write skew can still occur.
- `SERIALIZABLE` uses SSI and SIREAD predicate locks. Rather than always blocking `INSERT` with range locks, PostgreSQL tracks dependencies and can abort a transaction with SQLSTATE `40001`.
- When receiving `40001` or deadlock `40P01`, applications typically must roll back and retry the entire transaction.

To test on PostgreSQL, transaction start syntax is:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;
-- or REPEATABLE READ / SERIALIZABLE

SELECT ...;

COMMIT;
~~~

For write skew, run two `SERIALIZABLE` transactions reading the same predicate and updating two different rows. PostgreSQL can let one transaction commit and abort the other with a serialization failure. Never assume which transaction will always be chosen as victim.

## 9. Differences Running the Same Schedule on MySQL InnoDB

InnoDB typically defaults to `REPEATABLE READ`. A plain `SELECT` is a consistent read using an MVCC snapshot; locking reads such as `SELECT ... FOR UPDATE` have different locking semantics.

- `READ UNCOMMITTED` can permit dirty reads.
- `READ COMMITTED` creates a fresh snapshot per consistent read statement.
- `REPEATABLE READ` maintains a consistent snapshot for consistent reads across the transaction.
- Locking reads and range operations under `REPEATABLE READ` can use gap/next-key locks to block inserts into protected ranges.
- `SERIALIZABLE` changes read behavior to coordinate more strictly with writes; verify exact behavior per transaction and statement type.

Locking read example:

~~~sql
START TRANSACTION;

SELECT *
FROM booking
WHERE room_id = 10
  AND booking_status = 'OPEN'
FOR UPDATE;

COMMIT;
~~~

Do not confuse a plain `SELECT` with `SELECT ... FOR UPDATE`. A plain `SELECT` reads a snapshot without locking rows; a locking read acquires locks to coordinate updates.

On deadlock, InnoDB typically rolls back the entire victim transaction. Lock wait timeout by default usually rolls back only the timed-out statement unless configured otherwise; applications must know what state the transaction remains in.

## 10. Differences Running the Same Schedule on Oracle

Oracle provides statement-level read consistency under `READ COMMITTED`: each statement sees data committed as of the start of that statement. Oracle never allows dirty reads.

Under `SERIALIZABLE`, transactions use a transaction-level snapshot and can receive `ORA-08177` when another transaction modifies required data after the snapshot. The application must roll back and retry the whole transaction.

Oracle implements undo-based read consistency to reconstruct earlier row versions. Plain readers normally do not block writers, though DML still coordinates locks on modified rows. `SELECT ... FOR UPDATE` locks selected rows.

Do not infer Oracle semantics solely from the names `READ COMMITTED` or `SERIALIZABLE`. Re-test with two sessions on your target Oracle version and configuration.

## 11. Organizing a Repeatable Lab Session

A good experiment must control initial state, execution order, and commit timing.

### 11.1. Write Down Your Hypothesis Before Running

For each scenario, note:

- Which rows does Session A read or write?
- How long does Session A keep its transaction open?
- Which statement does Session B run during that window?
- What is each session's isolation level?
- Is B expected to block, read an older version, read uncommitted data, or commit normally?
- What is the final state after both transactions finish?

Recording predictions beforehand separates what you think happens from what the database actually does.

### 11.2. Change One Variable at a Time

When comparing isolation levels, keep initial data, SQL statements, step order, indexes and execution plans where possible, wait durations, and database settings fixed. Change only the isolation level or row-versioning option under test.

If you change queries, indexes, and isolation levels simultaneously, it becomes hard to tell what caused the behavioral shift.

### 11.3. Use Controlled Wait Times

`WAITFOR DELAY` is handy in SQL Server because it creates a window for the second session to execute. However, too short a delay causes Session B to miss the window; too long a delay holds locks unnecessarily and disrupts others.

In test environments:

- Use a dedicated database or tables prefixed with `Lab`.
- Choose a delay long enough to run the second session comfortably.
- Avoid running scenarios while others use the same test tables.
- If a session gets stuck, inspect blocking and close transactions as planned.
- Reset data before every run.

In real application code, never use `WAITFOR` or sleep to coordinate transactions. Use transaction boundaries and proper business protocols.

## 12. Observing Blocking and Transaction State in SQL Server

When Session B blocks, open a third query window or use an administrative connection to inspect requests:

~~~sql
SELECT
    session_id,
    blocking_session_id,
    status,
    wait_type,
    wait_time,
    wait_resource,
    command
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
~~~

To view held or requested locks:

~~~sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status,
    resource_description
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID();
~~~

Key observations:

- Being blocked does not mean an error; it may be normal behavior under `REPEATABLE READ` or `SERIALIZABLE`.
- Wait types starting with `LCK_M` generally indicate the session is waiting on a lock.
- `SERIALIZABLE` over an index range can acquire key-range locks.
- Deadlock differs from blocking: the database detects a wait cycle and selects a victim.
- `SNAPSHOT` may return an update conflict error instead of waiting when two transactions modify the same row.

Not every DMV query requires the highest admin privileges, though server-state permissions depend on SQL Server version and configuration. If access is denied, use an account granted appropriate monitoring permissions.

## 13. Common Lab Mistakes

| Symptom | Common cause | Resolution |
|---|---|---|
| Session B does not see dirty value | A already committed/rolled back before B read, or B is not using READ UNCOMMITTED | Run B while A still holds the transaction open and verify isolation |
| Session B hangs for a long time | A holds a lock on the row or range B needs | Inspect blockers; end A's transaction per schedule |
| No phantom observed under REPEATABLE READ | Wrong initial data or execution order, or a different row-versioning/snapshot mode is active | Reset table and ensure B inserts after A's first read |
| SERIALIZABLE blocks INSERTs too broadly | Missing/unsuitable index or wide scan plan | Inspect execution plan and index design |
| Two SNAPSHOT transactions commit but invariant breaks | Write skew across different rows | Use SERIALIZABLE, a guard row, or constraints |
| SNAPSHOT reports update conflict | Another transaction updated the same row after snapshot | Roll back and retry the entire transaction |
| Unable to reproduce deadlock | Execution order did not form a wait cycle | Synchronize read and write timing across both sessions |
| Subsequent run yields strange results | Stale data or isolation setting left over from prior run | Reset data, roll back open transactions, and reset isolation levels |

## 14. Practice Exercises

After finishing the main experiments, change one detail and predict the outcome before executing:

1. In the dirty read experiment, replace A's `ROLLBACK` with `COMMIT`. What value does B read, and does that value become permanent data?
2. In the non-repeatable read experiment, run A under `SNAPSHOT` and have B update twice. Does A see the second update?
3. In the phantom experiment, insert a booking for `RoomId = 11` instead of `RoomId = 10`. Does A's `SERIALIZABLE` query block the `INSERT` if the index supports seeking the `RoomId` range?
4. In the lost update experiment, replace absolute writes with an atomic subtraction. Do two concurrent withdrawals still lose an update?
5. In write skew, have both transactions update the same `DoctorId`. How does `SNAPSHOT` handle this differently compared to updating two separate rows?
6. Under `SERIALIZABLE`, replace `COUNT` with a query including an additional `Status` predicate. Which index narrows the protected key range?
7. Enable `READ_COMMITTED_SNAPSHOT` in a dedicated lab database and compare `READ COMMITTED` against locking `READ COMMITTED`. Do readers still wait on writers?
8. Keep a `REPEATABLE READ` transaction open for a long time, update the same table from another session, and observe transaction age and dead tuple/version metrics.

For each exercise, record both query results and post-run transaction states. Returning the same data from a `SELECT` does not mean two isolation levels used the same mechanism; also observe blocking, locks, and serialization errors.

## 15. Checklist for Interpreting Results

When reviewing the outcome of a two-session schedule, answer in order:

- **Visibility:** Did Session B see A's uncommitted changes?
- **Snapshot:** Was the snapshot taken per statement or held until transaction end?
- **Locking:** Did the reader hold shared/range locks? Did the writer have to wait?
- **Conflict detection:** Did the database block, detect a deadlock, report an update conflict, or raise a serialization failure?
- **Invariant:** After both sessions finish, does the business rule still hold?
- **Recovery:** If a transaction was aborted, must the application retry a statement or the entire transaction?
- **Side effects:** Were any emails, payments, or messages executed outside the database that require idempotency?

In particular, never judge isolation solely by whether queries return identical values. Two levels can yield the same query output while one achieves it via locking and the other via snapshots. Under higher load, differences in blocking, connection usage, and retries will significantly impact the system.

## 16. Principles to Remember

- Use two independent connections to observe transaction interaction; one connection cannot simulate two sessions.
- `READ UNCOMMITTED` can read uncommitted data; `READ COMMITTED` prevents dirty reads.
- `READ COMMITTED` normally uses a fresh snapshot per statement, allowing non-repeatable reads and phantoms.
- `REPEATABLE READ` keeps read results stable per DBMS mechanism; SQL Server can still experience phantoms, whereas PostgreSQL `REPEATABLE READ` prevents phantoms via snapshots.
- `SNAPSHOT` uses row versioning to maintain a transaction snapshot; it does not automatically prevent write skew across distinct rows.
- `SERIALIZABLE` aims to prevent schedules not equivalent to a valid serial order; observable mechanisms and errors depend on the DBMS, so verify product-specific semantics.
- Identical isolation level names do not guarantee identical semantics across SQL Server, PostgreSQL, MySQL InnoDB, and Oracle.
- Atomic `UPDATE`s and constraints typically protect simple invariants better than a `SELECT`-then-write-absolute-value pattern.
- On deadlock, update conflict, or serialization failure, understand the rollback scope and retry the entire logic depending on the read data.
- Use `WAITFOR` only for lab synchronization; production transactions must stay short and never wait on users or external services.
- Record initial state, operation schedule, isolation levels, read values, blocking, and final state so experiments remain reproducible.

Two-session experiments turn isolation concepts into observable behavior. The exact same read-and-write schedule can yield different outcomes as snapshots, locks, and conflict-detection rules change. When you can predict which session waits, which version each session sees, and which transaction may be aborted, choosing an isolation level for real business logic rests on solid footing.

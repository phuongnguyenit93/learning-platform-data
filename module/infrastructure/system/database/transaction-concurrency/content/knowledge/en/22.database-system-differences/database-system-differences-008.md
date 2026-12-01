# SQL Server: Locking Reads, READ_COMMITTED_SNAPSHOT, and SNAPSHOT

SQL Server supports both lock-based reads (locking reads) and row-versioned reads. Three modes commonly need to be distinguished: locking READ COMMITTED, READ COMMITTED with READ_COMMITTED_SNAPSHOT (RCSI) enabled, and SNAPSHOT isolation.

All three provide ways to read committed data, yet they establish different consistency scopes and interact differently with write operations:

- **Locking READ COMMITTED:** read queries acquire shared locks when needed to avoid reading uncommitted data. Read locks are normally released once the read operation completes; it does not establish a fixed snapshot for the entire transaction.
- **READ COMMITTED with RCSI:** ordinary read queries retrieve row versions committed as of the start of the statement. Each statement has its own snapshot.
- **SNAPSHOT:** queries within the same transaction read from a transaction-level consistent snapshot. The snapshot is established when the transaction first accesses data under SQL Server's mechanism.

RCSI and SNAPSHOT can reduce blocking between readers and writers, but they do not eliminate write locks, deadlocks between writers, schema locks, or all forms of conflict. Choosing the right mode requires considering business consistency scope, write behavior, version store overhead, and how the application handles errors.

## 1. Two Read Mechanisms: Locks and Row Versions

### 1.1. Lock-Based Reads

In the locking model, the database grants locks compatible with the operation being executed. For reads under READ COMMITTED, SQL Server typically uses shared locks to prevent queries from seeing uncommitted data.

Example:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;

COMMIT TRANSACTION;
~~~

When the SELECT reads a row, shared locks are used according to READ COMMITTED rules. Another transaction trying to update the same row requires an incompatible write lock and may have to wait while the read lock is held.

Under lock-based READ COMMITTED, shared locks are generally released once reading the corresponding data finishes, rather than being held until the end of the transaction like REPEATABLE READ or SERIALIZABLE. Therefore, if a transaction runs two SELECTs separated by time, the second can see a newer value committed in between.

### 1.2. Row-Versioned Reads

SQL Server can store prior row versions when data is updated. Readers can retrieve the version matching their snapshot instead of waiting for write locks on the current row.

Conceptual example:

~~~text
Current row: balance = 900
Previous version: balance = 1000

Reader with snapshot before writer commits:
    reads version 1000

Reader starting after writer commits:
    reads version 900
~~~

Writers must still acquire the necessary locks to modify current data. Row versioning primarily changes how readers view data and reduces the need for shared locks on data rows.

### 1.3. Both Mechanisms Can Coexist

SQL Server does not force the entire database into a single model. Database configuration and session isolation level determine default query behavior.

Even when RCSI is enabled or SNAPSHOT is used, a query can request locks via table hints such as UPDLOCK or READCOMMITTEDLOCK. Write operations also continue using locks to protect modifications.

Therefore, verify simultaneously:

- Session/transaction isolation level.
- Database option READ_COMMITTED_SNAPSHOT.
- Database option ALLOW_SNAPSHOT_ISOLATION.
- Table hints and query hints.
- Operation type: SELECT, UPDATE, DELETE, INSERT, or locking read.
- Execution plan and actual resources accessed.

## 2. Default Locking READ COMMITTED

### 2.1. Shared Locks During Reads

When READ_COMMITTED_SNAPSHOT is OFF, ordinary READ COMMITTED uses shared locks to protect reads.

One shared lock is compatible with another shared lock, so multiple readers can read the same row concurrently. A shared lock is incompatible with the exclusive lock required for writes, so readers and writers can block each other.

Simplified compatibility table:

| Held Lock | Requested S Lock | Requested X Lock |
|---|---:|---:|
| S | Can be granted | Must wait |
| X | Must wait | Must wait |

SQL Server has more lock types and granularities than basic S/X, including intent locks, update locks, and key-range locks. The table illustrates the basic principle only.

### 2.2. Readers Can Block Writers

Suppose T1 reads a row while the statement is reading:

~~~sql
-- Session A
BEGIN TRANSACTION;

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;

-- Simulate subsequent work inside the transaction.
WAITFOR DELAY '00:00:05';

COMMIT TRANSACTION;
~~~

Session B wants to update that row:

~~~sql
-- Session B
UPDATE dbo.Account
SET balance = balance + 100
WHERE AccountId = 10;
~~~

Under lock-based READ COMMITTED, if A's shared lock is still held when B requests a conflicting lock, B must wait. Exact duration and lock granularity depend on the execution plan, index structure, and how the statement executes.

Do not conclude that every SELECT holds row locks until COMMIT under READ COMMITTED. That is a major difference from REPEATABLE READ and SERIALIZABLE.

### 2.3. Writers Can Also Block Readers

If T1 has updated a row without committing yet, T2 reading that row under lock-based READ COMMITTED must wait for T1 to finish to avoid reading uncommitted data.

~~~sql
-- Session A
BEGIN TRANSACTION;

UPDATE dbo.Account
SET balance = 900
WHERE AccountId = 10;

-- Not yet COMMITted.
~~~

~~~sql
-- Session B
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;
~~~

B may wait on A. If A COMMITs, B reads the new value; if A ROLLBACKs, B reads the old value.

This is reader-writer blocking. RCSI is designed to alter this READ COMMITTED read behavior by reading committed versions instead.

### 2.4. READ COMMITTED Does Not Provide a Stable Snapshot Across Statements

A transaction can read the same row twice and see two different values:

~~~sql
BEGIN TRANSACTION;

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;

-- Another transaction updates and COMMITs.

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;

COMMIT TRANSACTION;
~~~

Under lock-based READ COMMITTED, the first read's shared lock is not necessarily held until the second read. Another transaction can update in between. The second read sees the newly committed value.

This prevents dirty reads while still permitting non-repeatable reads and phantoms per the definition of READ COMMITTED.

## 3. Enabling READ_COMMITTED_SNAPSHOT

### 3.1. RCSI Is a Database Option

RCSI is not a new isolation level chosen by a session via a separate SET statement. It is a database-level option.

When enabled:

- Sessions at READ COMMITTED use row versioning for ordinary read queries.
- Each statement reads a snapshot of data committed as of the start of that statement.
- Ordinary readers do not need shared locks on the data rows they read.
- Write operations still use locks to protect updates.

You can check its status:

~~~sql
SELECT
    name,
    is_read_committed_snapshot_on,
    snapshot_isolation_state_desc,
    is_accelerated_database_recovery_on
FROM sys.databases
WHERE name = DB_NAME();
~~~

Available columns depend on the SQL Server version. If querying metadata from a different database, replace DB_NAME() with the target database name.

### 3.2. Enabling RCSI

Configuration command:

~~~sql
ALTER DATABASE YourDatabase
SET READ_COMMITTED_SNAPSHOT ON;
~~~

Changing this option may wait on active connections or transactions. During a maintenance window, a DBA may use:

~~~sql
ALTER DATABASE YourDatabase
SET READ_COMMITTED_SNAPSHOT ON
WITH ROLLBACK IMMEDIATE;
~~~

WITH ROLLBACK IMMEDIATE terminates other sessions and rolls back active transactions in the database. This is a high-impact operational action; schedule, announce, and verify applications are ready.

To disable RCSI:

~~~sql
ALTER DATABASE YourDatabase
SET READ_COMMITTED_SNAPSHOT OFF;
~~~

Do not toggle options on production just to test a query. Assess version store capacity, connection behavior, and workload first.

### 3.3. Sessions Still Use READ COMMITTED

After RCSI is enabled, applications can continue running:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
~~~

The difference is that READ COMMITTED in that database uses row versioning for ordinary reads. There is no need to rewrite every SELECT or change the isolation level in every method.

However, query hints can alter a specific query's behavior. Therefore, enabling RCSI does not guarantee every SELECT uses row versioning.

## 4. RCSI Provides Statement-Level Consistency

### 4.1. Snapshot as of Statement Start Time

With RCSI, each READ COMMITTED statement sees data committed before the statement started.

Example:

~~~text
t0: Session A begins SELECT.
t1: Session B UPDATEs balance and COMMITs.
t2: Session A is still reading remaining rows.

Session A continues using the snapshot established at t0.
Session A's next statement can see data committed by B at t1.
~~~

A long-running statement does not see half pre-commit data and half post-commit data just because a writer committed mid-scan. It reads a consistent view as of statement start.

### 4.2. Two Statements in the Same Transaction Can See Different Snapshots

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;

-- Another transaction updates and COMMITs.

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;

COMMIT TRANSACTION;
~~~

With RCSI enabled, the first SELECT has a snapshot as of when it started. The second has a fresh snapshot as of when it started. Thus, the two statements can see different values even inside the same transaction.

RCSI addresses blocking and dirty reads at the statement level, but does not guarantee repeatable reads across multiple statements.

### 4.3. Example of Reading Summary and Detail Lists

A transaction reads the total order count and then reads the list:

~~~sql
BEGIN TRANSACTION;

SELECT COUNT(*)
FROM dbo.Orders
WHERE CustomerId = 42;

SELECT OrderId, TotalAmount
FROM dbo.Orders
WHERE CustomerId = 42;

COMMIT TRANSACTION;
~~~

With RCSI, if a new order commits between the two SELECTs, the second query can see the new order while the first COUNT excluded it.

If business logic requires both results to reflect the exact same snapshot, RCSI is insufficient. Consider a SNAPSHOT transaction or designing a single query returning the required data in one statement.

### 4.4. RCSI and Phantoms

RCSI guarantees each statement reads a consistent snapshot. Within a single statement, rows added by other transactions after the snapshot time do not appear in that statement's results.

However, a later statement in the same transaction can see the new rows if they committed before the later statement began. Thus, RCSI does not prevent phantoms across multiple statements in a transaction.

## 5. SNAPSHOT Isolation

### 5.1. SNAPSHOT Is a Transaction-Level Isolation Level

To use SNAPSHOT, the database must allow it:

~~~sql
ALTER DATABASE YourDatabase
SET ALLOW_SNAPSHOT_ISOLATION ON;
~~~

Then the session selects the isolation level:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;

BEGIN TRANSACTION;

SELECT balance
FROM dbo.Account
WHERE AccountId = 10;

-- Subsequent statements read the same transaction snapshot.

COMMIT TRANSACTION;
~~~

A SNAPSHOT transaction sees data committed as of when the transaction's snapshot was established. Read statements within the same transaction share the same historical view, even while other transactions commit changes concurrently.

SQL Server establishes the snapshot point when the transaction first accesses data under snapshot semantics. Start transactions and perform work with clear boundaries; do not rely on merely issuing BEGIN TRAN to immediately pin all data versions.

### 5.2. SNAPSHOT Differs from RCSI in Time Scope

| Characteristic | READ COMMITTED + RCSI | SNAPSHOT |
|---|---|---|
| Snapshot scope | Per statement | Entire transaction |
| Two SELECTs in one transaction | Can see new commits between statements | Same snapshot view |
| Dirty read | No | No |
| Reader/writer blocking on data rows | Greatly reduced for ordinary SELECTs | Greatly reduced for ordinary SELECTs |
| Writer/writer conflict | Can still wait on locks | Can wait and encounter update conflicts |
| Database configuration | READ_COMMITTED_SNAPSHOT ON | ALLOW_SNAPSHOT_ISOLATION ON |
| Session selection | READ COMMITTED | SNAPSHOT |

Both options can be enabled in the same database. In that setup, READ COMMITTED sessions use RCSI, while sessions selecting SNAPSHOT use transaction-level snapshots.

### 5.3. SNAPSHOT Is Not SERIALIZABLE

SNAPSHOT provides a consistent view, yet does not automatically guarantee all execution schedules are equivalent to a serial order.

One transaction can read a dataset from its snapshot while another updates a different row in the same logical set. If two transactions write different rows, there may be no write-write conflict for SQL Server to detect, even though a multi-row invariant is broken.

Example:

- At least one doctor must always remain on call.
- A reads that both Doctor 1 and Doctor 2 are on call.
- B also reads the same snapshot.
- A updates Doctor 1 to OFF.
- B updates Doctor 2 to OFF.
- Both transactions write different rows and can both commit under SNAPSHOT.
- As a result, nobody is left on call.

This is write skew. If this invariant must be protected, use appropriate constraints, lock a representative row, use locking hints over an appropriate scope, or use SERIALIZABLE.

## 6. Update Conflicts in SNAPSHOT

### 6.1. Two Transactions Modifying the Same Row

SNAPSHOT does not allow one transaction to silently overwrite a row modified by another transaction after its snapshot began.

Example:

~~~text
Initially: Account 10 has balance = 1000, logical version = V1

T1 SNAPSHOT reads V1
T2 SNAPSHOT reads V1

T1 updates balance = 900 and COMMITs
T2 attempts to update balance = 800

T2 detects the row changed since its snapshot
T2 receives an update conflict and the transaction is aborted
~~~

SQL Server typically raises error 3960 for a SNAPSHOT update conflict. The application must roll back and, if business rules permit, re-run the entire transaction with a new snapshot.

### 6.2. First Updater Wins

When two SNAPSHOT transactions both modify the same row based on an old snapshot, the transaction that updates first can commit; the other is prevented from writing based on a stale version.

This prevents lost updates when two writers modify the same row. It does not mean every multi-row or predicate conflict is automatically detected.

### 6.3. Distinguishing Update Conflicts from Deadlocks

- **Update conflict:** a SNAPSHOT transaction tries to modify a row changed by another transaction after its snapshot. SQL Server can return error 3960.
- **Deadlock:** a lock wait cycle occurred. SQL Server typically chooses a victim and returns error 1205.
- **Lock timeout:** a lock request waited past the configured timeout, typically returning error 1222.
- **Constraint violation:** data violates UNIQUE, FOREIGN KEY, or CHECK.

These errors have different recovery policies. Never catch all errors and retry them identically.

### 6.4. Update Conflicts Require Retrying the Entire Transaction

Suppose T2 read a balance, computed derived values, and then issued UPDATE. Upon receiving error 3960, retrying only the final UPDATE would reuse calculations based on the stale snapshot.

Safe workflow:

1. Roll back the conflicted transaction.
2. Start a new SNAPSHOT transaction.
3. Re-read the data.
4. Recompute results from the fresh snapshot.
5. Apply changes.
6. Commit.
7. If conflict recurs, apply bounded retries.

If the operation has side effects outside the database, use idempotency or a transactional outbox so retries do not duplicate emails, charges, or messages.

## 7. Locking Hints in SQL Server

Row versioning does not eliminate the need for locking reads. SQL Server provides table hints to request that a query use specific lock modes.

### 7.1. UPDLOCK

UPDLOCK requests update locks when reading accessed rows. Update locks are compatible with shared locks in certain cases but incompatible with other update locks on the same resource.

Example:

~~~sql
BEGIN TRANSACTION;

SELECT Quantity
FROM dbo.Inventory WITH (UPDLOCK)
WHERE Sku = 'BOOK-01';

-- Check and compute.
UPDATE dbo.Inventory
SET Quantity = Quantity - 1
WHERE Sku = 'BOOK-01';

COMMIT TRANSACTION;
~~~

UPDLOCK is useful for read-then-update patterns because it reduces the risk of two transactions both acquiring S locks and then deadlocking when upgrading to X locks on the same row. Update locks are held for the transaction duration rather than only during the read itself.

It also increases blocking: other transactions wanting an update/exclusive lock on the same resource must wait. If the transaction needs multiple rows, still acquire them in a consistent order to avoid deadlocks.

### 7.2. HOLDLOCK

HOLDLOCK is equivalent to SERIALIZABLE for the specified table reference. It holds read locks until the end of the transaction and can use key-range locks to prevent phantom inserts within the read range.

Example of checking for a non-existent entry and then inserting:

~~~sql
BEGIN TRANSACTION;

IF NOT EXISTS (
    SELECT 1
    FROM dbo.Reservation WITH (UPDLOCK, HOLDLOCK)
    WHERE RoomId = 10
      AND StartTime = '2026-12-01T10:00:00'
)
BEGIN
    INSERT INTO dbo.Reservation (RoomId, StartTime)
    VALUES (10, '2026-12-01T10:00:00');
END;

COMMIT TRANSACTION;
~~~

This example illustrates predicate protection conceptually. Real scheduling checks typically require overlapping interval checks, suitable indexes, and additional constraints. A query lacking a suitable index can lock a far wider range than expected.

If the rule can be expressed via a UNIQUE or appropriate exclusion constraint, constraints are usually the more direct protection layer.

### 7.3. READCOMMITTEDLOCK

When RCSI is enabled, ordinary READ COMMITTED queries use row versioning. READCOMMITTEDLOCK forces a specific query to use locking READ COMMITTED instead.

Example:

~~~sql
SELECT AccountId, Balance
FROM dbo.Account WITH (READCOMMITTEDLOCK)
WHERE AccountId = 10;
~~~

This hint is useful when an application needs locking-read behavior for one specific query in an RCSI-enabled database.

It does not convert the whole transaction to SERIALIZABLE and does not hold shared locks until the end of the transaction like REPEATABLE READ. To retain locks or protect ranges, choose appropriate isolation levels/hints such as UPDLOCK or HOLDLOCK and understand their impact.

### 7.4. NOLOCK and READUNCOMMITTED

NOLOCK requests READ UNCOMMITTED behavior for the referenced table. It can read uncommitted data and return inconsistent results.

Example:

~~~sql
SELECT *
FROM dbo.Account WITH (NOLOCK)
WHERE AccountId = 10;
~~~

Risks include:

- Dirty reads: reading changes that may roll back.
- Non-repeatable reads.
- Phantoms.
- Missing rows or duplicate rows under certain concurrent access scenarios.
- Results unsuitable for balances, inventory, or business decisions.

NOLOCK does not mean "zero locks acquired." SQL Server can still acquire a schema stability lock (Sch-S) during compilation and execution. Queries can still be blocked by a schema modification lock (Sch-M).

NOLOCK/READUNCOMMITTED is not a general fix for blocking. SQL Server also restricts using these hints as a valid way to alter target table reading in UPDATE/DELETE; support on target tables is restricted and subject to removal in future versions.

### 7.5. READPAST

READPAST instructs SQL Server to skip locked rows rather than waiting on them in supported cases. It is commonly used in queue patterns so multiple workers claim different tasks.

Illustrative example for a database using locking READ COMMITTED:

~~~sql
BEGIN TRANSACTION;

SELECT TOP (1) QueueId, Payload
FROM dbo.WorkQueue WITH (UPDLOCK, READPAST, ROWLOCK)
WHERE Status = 'READY'
ORDER BY CreatedAt, QueueId;

-- Mark or process the claimed row inside the transaction.

COMMIT TRANSACTION;
~~~

READPAST has limitations:

- Primarily skips row-level locks; it does not guarantee skipping page locks.
- Results can be incomplete because locked rows are skipped.
- Unsuitable for queries requiring an exact full dataset.
- Behavior depends on isolation level and RCSI.
- When RCSI is enabled and the session is at READ COMMITTED, appropriate locking semantics are required; rules for combining READPAST with READCOMMITTEDLOCK/UPDLOCK must be verified against your SQL Server version and supported table hint syntax.

Never use READPAST to mask contention in business queries needing complete data. For queues, also implement lease/visibility timeouts, claim states, retries, and worker-crash recovery.

### 7.6. ROWLOCK, PAGLOCK, and TABLOCK

These hints suggest lock granularity:

- ROWLOCK: prefer row/key locks.
- PAGLOCK: prefer page locks.
- TABLOCK: lock at the table level in an appropriate mode.

They are not absolute guarantees that the engine will only use that exact lock granularity. SQL Server can choose another granularity or perform lock escalation depending on conditions and configuration.

Do not add ROWLOCK to every query expecting higher concurrency. A large number of row locks creates CPU and lock-memory overhead; page or table locks are sometimes more efficient.

## 8. When Does RCSI Still Acquire Locks?

### 8.1. Schema Stability Locks

Read queries under RCSI still acquire Sch-S locks to protect metadata during compilation and execution. DDL requiring Sch-M locks can wait for Sch-S, and vice versa.

Therefore, a SELECT using row versioning can still be blocked by schema modification operations.

### 8.2. Locking Hints

Hints such as UPDLOCK, HOLDLOCK, and READCOMMITTEDLOCK can force data locks even when RCSI is enabled.

If an RCSI query experiences lock waits, check for hints and isolation levels before concluding row versioning is broken.

### 8.3. DML Still Locks Data

UPDATE, DELETE, and INSERT must protect modifications. SQL Server still uses exclusive/update locks, index key locks, and constraint-related locks.

RCSI mainly reduces reader-writer conflicts. Two writers modifying the same row still wait on each other. Deadlocks between writers can still occur.

### 8.4. Key-Range Locks When SERIALIZABLE Is Requested

If a session uses SERIALIZABLE or a query specifies HOLDLOCK, SQL Server can use key-range locks to protect predicates. Database-level row versioning does not disable range protection requested by locking hints or isolation levels.

## 9. Row Version Store and Operational Cost

### 9.1. Old Versions Must Be Stored

When a writer updates a row, SQL Server may need to store the prior version so readers using snapshots continue seeing point-in-time data.

This adds overhead:

- Storage space for versions.
- Additional data and log writes.
- CPU to generate and look up versions.
- Cleanup work for unneeded versions.
- Pressure on tempdb or the persistent version store.

RCSI and SNAPSHOT reduce certain lock-wait costs by trading part of the cost into version management.

### 9.2. Version Store in tempdb

In many traditional SQL Server setups, row versions serving RCSI/SNAPSHOT live in the tempdb version store.

Monitor tempdb free space, version store growth rate, I/O, and file growth headroom. If tempdb fills up or suffers I/O pressure, queries using row versioning can be impacted.

### 9.3. Persistent Version Store When ADR Is Enabled

When Accelerated Database Recovery (ADR) is enabled, SQL Server uses the Persistent Version Store (PVS) inside the user database instead of the traditional tempdb version store for ADR-managed versions. This changes where capacity and cleanup must be monitored.

Never assume all row versions always live in tempdb. Verify ADR status and the versioning architecture of your deployed SQL Server version.

### 9.4. Long SNAPSHOT Transactions Hold Versions Longer

A long-lived SNAPSHOT transaction may still require old versions to preserve its consistent view. This delays cleanup of versions still referenced by open transactions.

For instance, a report that opens a transaction and processes data for 30 minutes can keep the version store far larger than a short query.

Avoid keeping SNAPSHOT transactions open while:

- Waiting for user input.
- Calling external HTTP services.
- Running long CPU tasks that do not need the database.
- Waiting on queues or semaphores.
- Processing large files.

### 9.5. Monitoring the Version Store

Inspect version store usage per database:

~~~sql
SELECT
    DB_NAME(database_id) AS database_name,
    reserved_page_count,
    reserved_space_kb
FROM sys.dm_tran_version_store_space_usage;
~~~

Inspect version store space in tempdb:

~~~sql
SELECT
    version_store_reserved_page_count,
    version_store_reserved_page_count * 8.0 / 1024 AS version_store_mb
FROM tempdb.sys.dm_db_file_space_usage;
~~~

Available DMVs and columns depend on version and permissions. If ADR uses PVS, monitor PVS space inside the database via the corresponding DMVs, such as persistent version store/ADR views exposed by your version.

### 9.6. Finding Active Snapshot Transactions

Inspect transactions holding snapshots:

~~~sql
SELECT
    transaction_id,
    transaction_sequence_num,
    first_snapshot_sequence_num,
    elapsed_time_seconds,
    session_id,
    is_snapshot
FROM sys.dm_tran_active_snapshot_database_transactions;
~~~

This identifies long-lived transactions that may prevent version store cleanup. Join with sys.dm_exec_sessions, sys.dm_exec_requests, and SQL text to pinpoint the application/workflow creating them.

## 10. Comparing the Three Read Modes on a Timeline

### 10.1. Lock-Based READ COMMITTED

~~~text
T1: SELECT reads row A and acquires S
T2: UPDATE A needs X -> waits if S is still held
T1: finishes reading relevant data, S is released
T2: proceeds with UPDATE and COMMITs
~~~

Readers can block writers while read locks remain active. A later statement in T1 can see data committed by T2.

### 10.2. READ COMMITTED with RCSI

~~~text
T1: starts SELECT, snapshot S1
T2: UPDATEs A and COMMITs
T1: continues SELECT, still sees snapshot S1
T1: statement finishes

T1: starts second SELECT, snapshot S2
T1: can see T2's changes
~~~

Ordinary readers do not wait on writers for row data because they read versions. Two different statements can see two different committed states.

### 10.3. SNAPSHOT

~~~text
T1: starts transaction and establishes snapshot S1
T1: SELECTs A from S1

T2: UPDATEs A and COMMITs

T1: SELECTs A again, still reads S1
T1: if attempting to UPDATE A modified by T2, may receive update conflict
~~~

Read statements within T1 share the same view. If T1 writes a row modified since its snapshot, the transaction may be aborted.

## 11. Examples of Choosing by Business Need

### 11.1. Dashboards Needing Reads Without Blocking Updates

A dashboard reads metrics frequently while an API updates data. If the dashboard tolerates statement-level snapshot consistency, RCSI reduces reader-writer blocking.

If the dashboard runs multiple SELECTs and requires every result from the exact same point in time, SNAPSHOT may fit better. Weigh long transactions and version store overhead.

### 11.2. Read-Then-Update Flow on a Single Row

An application reads inventory, checks a condition, and then updates:

~~~sql
BEGIN TRANSACTION;

SELECT Quantity
FROM dbo.Inventory
WHERE Sku = 'BOOK-01';

-- Check and update.
UPDATE dbo.Inventory
SET Quantity = Quantity - 1
WHERE Sku = 'BOOK-01';

COMMIT TRANSACTION;
~~~

If multiple requests run concurrently, merely reading under RCSI and updating afterward may not protect the condition as expected. Use a single atomic conditional UPDATE:

~~~sql
UPDATE dbo.Inventory
SET Quantity = Quantity - 1
WHERE Sku = 'BOOK-01'
  AND Quantity >= 1;
~~~

Or use UPDLOCK inside the transaction when you must read and decide on the same row. Pick the simplest approach that expresses the invariant directly.

### 11.3. Reports Requiring Multiple SELECTs on the Same Snapshot

If business requirements demand that detail, summary, and list queries all reflect the exact same data state, a SNAPSHOT transaction provides a consistent view across multiple statements.

RCSI does not guarantee this because each statement gets its own snapshot.

### 11.4. Queue Workers Claiming Tasks

Queue workers typically want to claim a row while skipping rows another worker is processing. READPAST combined with locking hints can fit SQL Server queue patterns.

However, the queue must manage claim state and leases. If a worker crashes after claiming, the row must become eligible again after a timeout. READPAST is only one piece of job distribution.

### 11.5. Multi-Row Invariants

If a rule depends on multiple rows or a predicate, such as limiting total registrants, SNAPSHOT may be insufficient due to write skew. Consider:

- A UNIQUE/filtered unique index if expressible.
- SERIALIZABLE when predicate protection is required.
- UPDLOCK/HOLDLOCK over an appropriately indexed range.
- A guard row updated by every writer.
- Redesigning the data model to turn the rule into a single-row condition.

## 12. Locking Reads with UPDLOCK and HOLDLOCK

### 12.1. Avoiding Two Transactions Both Reading and Upgrading Locks

A common scenario:

~~~text
T1: SELECT row A with S
T2: SELECT row A with S
T1: wants UPDATE, requests X and waits on T2
T2: wants UPDATE, requests X and waits on T1
~~~

Both initial shared locks are compatible, yet two requests to upgrade to exclusive locks can create a conversion deadlock.

If a transaction knows it will update the row, UPDLOCK can acquire an update lock right at the read step:

~~~sql
BEGIN TRANSACTION;

SELECT Quantity
FROM dbo.Inventory WITH (UPDLOCK)
WHERE Sku = 'BOOK-01';

UPDATE dbo.Inventory
SET Quantity = Quantity - 1
WHERE Sku = 'BOOK-01';

COMMIT TRANSACTION;
~~~

Two transactions cannot simultaneously hold U locks on the same resource in a way that triggers that conversion deadlock; one transaction must wait right from the read step.

### 12.2. Protecting Non-Existent Rows

UPDLOCK on a non-existent row does not automatically create a row lock for that value. If the rule is "no record exists in this range," predicate/range protection is required.

HOLDLOCK or SERIALIZABLE can use key-range locks when a suitable access path exists. A UNIQUE constraint remains the better option for simple uniqueness.

### 12.3. Limitations of Locking Hints

Locking hints alter concurrency. They can:

- Increase blocking.
- Cause deadlocks if lock ordering is inconsistent.
- Diminish RCSI benefits.
- Cause a query to lock more keys/ranges than expected if the plan scans broadly.
- Produce confusing interactions when multiple hints are combined.

Apply hints narrowly, with clear business justification, and test under concurrent load.

## 13. Distinguishing Row Versioning Isolation from the rowversion Column

SQL Server has a rowversion data type (historically often called timestamp). It is a database-incrementing binary value updated whenever a row containing a rowversion column is INSERTed or UPDATEd.

Example:

~~~sql
CREATE TABLE dbo.Product (
    ProductId INT PRIMARY KEY,
    Price DECIMAL(12, 2) NOT NULL,
    RowVer ROWVERSION
);
~~~

Applications can use this value for optimistic concurrency:

~~~sql
UPDATE dbo.Product
SET Price = 120.00
WHERE ProductId = 501
  AND RowVer = @ExpectedRowVer;
~~~

If row count is 0, the row may have changed or no longer exist.

The rowversion column is not the RCSI/SNAPSHOT row version store mechanism:

| Concept | Purpose |
|---|---|
| Row versioning isolation | Stores data versions so readers get snapshots |
| rowversion column | Token detecting whether a row changed between read and write |
| RCSI | Statement-level snapshot for READ COMMITTED |
| SNAPSHOT | Transaction-level snapshot |

A database can use RCSI/SNAPSHOT without having any rowversion columns in tables. Conversely, a table with a rowversion column does not automatically enable row-versioned reads.

## 14. Limitations and Interactions to Know

### 14.1. RCSI Does Not Eliminate Writer-Writer Blocking

Two transactions updating the same row must still coordinate via locks. One transaction can wait for the other to commit or roll back.

RCSI reduces ordinary SELECTs blocking UPDATEs and UPDATEs blocking SELECTs, but does not make writes lock-free.

### 14.2. SNAPSHOT Can Still Deadlock

Even though snapshot reads do not acquire ordinary data shared locks, transactions still acquire locks for UPDATE/DELETE, index maintenance, constraints, schemas, and locking hints.

Two writers updating multiple tables in opposite orders can still deadlock.

### 14.3. DDL and Schema Locks

SELECTs under RCSI/SNAPSHOT still require schema stability locks. A DDL operation needing a schema modification lock can wait on running queries.

### 14.4. Queries Using Hints May Skip Versioned Reads

If a query uses READCOMMITTEDLOCK, UPDLOCK, or HOLDLOCK, it may request locks instead of default row-versioned behavior. Inspect the plan and lock waits to confirm.

### 14.5. SNAPSHOT and Constraints

SQL Server still enforces UNIQUE, FOREIGN KEY, and CHECK according to constraint semantics. However, a complex multi-row business invariant is not automatically protected merely because the transaction uses SNAPSHOT.

### 14.6. Snapshots Do Not Replace Optimistic Versions in APIs

A SNAPSHOT transaction protects the view inside a database transaction. If a user keeps a form open for 30 minutes and then submits an update in a new request, the new transaction does not retain the snapshot from when the form was opened.

If you need to detect whether data changed since the user read it, use a rowversion column/ETag or a business version token in the API.

## 15. Diagnosing Lock Waits and Row Versioning

### 15.1. Check Isolation and Database Configuration

Check a session's isolation level via:

~~~sql
DBCC USEROPTIONS;
~~~

Check database options:

~~~sql
SELECT
    name,
    is_read_committed_snapshot_on,
    snapshot_isolation_state_desc
FROM sys.databases
WHERE name = DB_NAME();
~~~

Do not inspect only connection strings. Isolation level can be changed inside a session or transaction; database options determine whether READ COMMITTED uses row versioning.

### 15.2. Inspect Waiting Requests

~~~sql
SELECT
    session_id,
    blocking_session_id,
    wait_type,
    wait_time,
    wait_resource,
    status,
    command
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
~~~

Wait types such as LCK_M_S, LCK_M_U, and LCK_M_X indicate lock waits. Combine session info, SQL text, and execution plans to identify the blocker.

If RCSI is enabled yet a query still waits on LCK, check whether it uses locking hints, executes DML, waits on schema locks, or waits on another lock resource.

### 15.3. Inspect Held Locks

~~~sql
SELECT
    request_session_id,
    resource_type,
    resource_description,
    request_mode,
    request_status
FROM sys.dm_tran_locks
ORDER BY request_session_id, resource_type;
~~~

Correlate with requests/sessions to understand resources and modes. A lock may be an intent, key, page, object, or application lock.

### 15.4. Inspect Active Snapshot Transactions

~~~sql
SELECT
    transaction_id,
    transaction_sequence_num,
    first_snapshot_sequence_num,
    elapsed_time_seconds,
    session_id,
    is_snapshot
FROM sys.dm_tran_active_snapshot_database_transactions;
~~~

Long-lived transactions can retain needed versions. Find applications keeping transactions open too long or failing to close them properly.

### 15.5. Inspect Version Store Usage

For the tempdb version store:

~~~sql
SELECT
    version_store_reserved_page_count * 8.0 / 1024 AS version_store_mb
FROM tempdb.sys.dm_db_file_space_usage;
~~~

Per database:

~~~sql
SELECT
    DB_NAME(database_id) AS database_name,
    reserved_page_count,
    reserved_space_kb
FROM sys.dm_tran_version_store_space_usage;
~~~

If using ADR/PVS, also consult PVS/ADR-related DMVs supported in your running version.

### 15.6. Read the Execution Plan

Plans show which indexes/keys a query reads or locks. A wide scan can:

- Increase statement duration.
- Increase locked row counts in locking reads.
- Expand key-range areas protected under SERIALIZABLE.
- Increase version-lookup work.
- Prolong how long a transaction holds write locks.

RCSI does not make a full-table-scan query free. It reduces certain lock waits, yet CPU, I/O, and version-store lookups remain.

## 16. Migrating from Locking READ COMMITTED to RCSI

### 16.1. Potential Benefits

RCSI can be a good fit when:

- Workloads have many readers and writers accessing the same tables.
- Ordinary SELECTs are frequently blocked by UPDATEs.
- Readers do not need shared locks held until the end of the transaction.
- Each statement needs only its own consistent snapshot.
- The application does not rely on SELECT self-locking to guard read-then-write flows.

RCSI often reduces reader/writer lock waits and improves concurrency for read-heavy workloads.

### 16.2. Risks and Pre-Checks

Before enabling:

- Identify transactions relying on locking READ COMMITTED.
- Find SELECT-then-UPDATE flows lacking atomic conditional UPDATEs or UPDLOCK.
- Audit code using NOLOCK/READPAST/READCOMMITTEDLOCK.
- Measure tempdb or PVS capacity.
- Identify long transactions and statements.
- Audit triggers, stored procedures, and batch jobs.
- Evaluate behavior changes in multi-statement reports.
- Verify tests and monitoring after enabling.

Some applications may have inadvertently relied on blocking to serialize parts of an operation. Once RCSI removes shared locks from ordinary SELECTs, race conditions in application logic can surface. Protect invariants with atomic UPDATEs, constraints, or intentional locking hints.

### 16.3. Migration Plan

A practical workflow:

1. Measure baseline: lock waits, deadlocks, query latency, tempdb, throughput.
2. Inventory read-then-write transactions and predicate checks.
3. Update operations needing atomic conditional UPDATEs or explicit locking.
4. Audit queries using hints that may interact with RCSI.
5. Estimate version store usage and size tempdb/PVS.
6. Enable RCSI during a planned change window.
7. Run functional and concurrent load tests.
8. Compare lock waits, CPU, I/O, version store, latency, and deadlocks.
9. Monitor long transactions and version cleanup.
10. Prepare a configuration rollback plan in case issues arise.

### 16.4. Do Not Switch Every Transaction to SNAPSHOT by Default

SNAPSHOT is valuable when transaction-level consistency is needed, but it brings update conflicts and longer version retention for long transactions.

If the goal is solely reducing reader/writer blocking per SELECT, RCSI can be simpler. If multiple statements must observe the same state, SNAPSHOT is worth considering. If predicates and multi-row invariants must be protected, SERIALIZABLE or constraint/locking designs may be more appropriate.

## 17. Mechanism Selection Matrix

| Need | Mechanism to Consider | Notes |
|---|---|---|
| Read committed data, brief blocking acceptable | Locking READ COMMITTED | Shared locks can block writers |
| Reduce reader/writer blocking, per-statement snapshot | READ COMMITTED + RCSI | Two statements can see different snapshots |
| Multiple statements needing the same snapshot | SNAPSHOT | Long transactions retain versions longer; update conflicts |
| Read then update the same row | UPDLOCK or atomic UPDATE | Intentionally increases blocking |
| Protect intervals/conditions with no rows | SERIALIZABLE/HOLDLOCK or constraints | Requires indexes and range-lock analysis |
| Queue workers skipping busy rows | READPAST with locking pattern | Can skip rows; needs lease/recovery |
| Non-critical data, dirty reads acceptable | READ UNCOMMITTED/NOLOCK only in very specific cases | Results can be wrong; not a general solution |
| Detect clients writing based on stale data | rowversion/ETag/optimistic concurrency | Distinct from row-versioned isolation |

## 18. Example: The Same Query Under Three Modes

### 18.1. Locking READ COMMITTED

~~~sql
-- Session A
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRANSACTION;

SELECT Balance
FROM dbo.Account
WHERE AccountId = 10;

WAITFOR DELAY '00:00:05';

COMMIT TRANSACTION;
~~~

~~~sql
-- Session B
UPDATE dbo.Account
SET Balance = Balance + 100
WHERE AccountId = 10;
~~~

Depending on when B runs and how long the read lock stays held, B may have to wait. If B commits before A's second SELECT, the second read can see the new value.

### 18.2. READ COMMITTED with RCSI

Enable RCSI on the database, then run the same Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
BEGIN TRANSACTION;

SELECT Balance
FROM dbo.Account
WHERE AccountId = 10;

WAITFOR DELAY '00:00:05';

SELECT Balance
FROM dbo.Account
WHERE AccountId = 10;

COMMIT TRANSACTION;
~~~

If B updates and commits while A waits, the first SELECT still sees the snapshot as of when it started. The second SELECT gets a fresh snapshot and can see the updated Balance.

A does not need to hold shared row locks to read committed data.

### 18.3. SNAPSHOT

Enable ALLOW_SNAPSHOT_ISOLATION on the database:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;
BEGIN TRANSACTION;

SELECT Balance
FROM dbo.Account
WHERE AccountId = 10;

WAITFOR DELAY '00:00:05';

SELECT Balance
FROM dbo.Account
WHERE AccountId = 10;

COMMIT TRANSACTION;
~~~

Both SELECTs in A read from the same snapshot. If B commits changes between the two statements, A still sees the old value throughout the transaction.

If A attempts to update a row modified by B since A's snapshot, A can receive an update conflict.

## 19. Common Misconceptions

**"Enabling RCSI means the database no longer has locks."**

Incorrect. DML still acquires locks; schema locks and explicit locking hints still exist. RCSI primarily eliminates shared locks on ordinary READ COMMITTED SELECTs.

**"RCSI and SNAPSHOT are the same thing."**

Incorrect. RCSI creates a separate snapshot per statement; SNAPSHOT holds one snapshot across the entire transaction.

**"SNAPSHOT is equivalent to SERIALIZABLE."**

Incorrect. SNAPSHOT does not automatically prevent all write skew or predicate anomalies. SERIALIZABLE provides stronger schedule guarantees and can use key-range locks.

**"SELECT under RCSI is never blocked."**

Incorrect. It can still wait on schema modification locks, explicit locks, or other resources; query hints can force locking reads.

**"UPDLOCK locks only during the SELECT."**

Incorrect. Update locks are held for the duration of the transaction, protecting the read-then-update step at the cost of longer blocking.

**"NOLOCK acquires zero locks."**

Incorrect. It can still acquire schema stability locks and be blocked by Sch-M. It also permits dirty and inconsistent reads.

**"READPAST always returns the very first row in the queue."**

Incorrect. It skips locked rows and picks subsequent rows per plan/order; page locks and other conditions still affect outcomes. Design explicit queue semantics.

**"Having a rowversion column means SNAPSHOT is enabled."**

Incorrect. rowversion is a row-level token for optimistic concurrency; it is not the isolation row version store.

**"RCSI solves lost updates in every read-then-write flow."**

Incorrect. RCSI only changes how SELECT reads. Use atomic conditional UPDATEs, UPDLOCK, or other mechanisms to protect update decisions.

**"A SNAPSHOT transaction can always commit as long as it writes different rows."**

Not necessarily. Constraints and other conflicts can still cause failures; meanwhile, multi-row invariants remain vulnerable to write skew unless protected.

**"Growing tempdb is the only way to handle version store growth."**

Incorrect. Identify long transactions, heavy version-generating workloads, cleanup issues, ADR/PVS, and I/O. Increasing capacity may be needed, but it does not replace fixing the root cause.

## 20. Troubleshooting Workflow for a Blocked Query in SQL Server

When a SELECT or DML query slows down due to blocking, follow this sequence:

1. Identify the waiting session, blocker, and wait type in sys.dm_exec_requests.
2. Check the session isolation level with DBCC USEROPTIONS.
3. Verify whether the database has RCSI and ALLOW_SNAPSHOT_ISOLATION enabled.
4. Inspect SQL text and table hints for UPDLOCK, HOLDLOCK, READCOMMITTEDLOCK, NOLOCK, or READPAST.
5. Inspect sys.dm_tran_locks to determine resource type and lock mode.
6. Check transaction age to locate long-lived or idle-in-transaction sessions.
7. Read the actual execution plan to identify index seeks/scans and accessed row counts.
8. If using RCSI/SNAPSHOT, inspect the version store and active snapshot transactions.
9. Distinguish lock waits, deadlocks, update conflicts, and serialization/constraint errors.
10. Remediate as needed: RCSI, SNAPSHOT, atomic UPDATEs, explicit locking, indexes, or transaction boundaries.
11. Re-run concurrency tests and compare latency, blocking, deadlocks, tempdb/PVS usage, and business correctness.

## 21. Pre-Selection Checklist for RCSI or SNAPSHOT

- Does the application need a snapshot per statement or across the entire transaction?
- Are there multi-statement read transactions requiring consistent data throughout?
- Are any SELECT-then-UPDATE flows relying on shared locks?
- Can the logic be rewritten as an atomic conditional UPDATE?
- Are there multi-row or predicate invariants needing SERIALIZABLE or constraints?
- Do any table hints force locking reads or alter semantics?
- Does the workload contain long transactions holding snapshots?
- Do tempdb or PVS have adequate space and I/O throughput?
- Can writers produce update conflicts or deadlocks?
- Does the application distinguish errors 3960, 1205, and 1222?
- Do retries re-run the entire transaction and safely handle side effects?
- Is monitoring in place for lock waits, active snapshots, and the version store?

SQL Server offers multiple read options to balance blocking and consistency. Lock-based READ COMMITTED protects reads with shared locks; RCSI replaces ordinary READ COMMITTED reads with statement-level snapshots; SNAPSHOT maintains a stable view for the entire transaction. When choosing a mode, start from business consistency requirements, then evaluate locking hints, write behavior, update conflicts, and version store overhead. Row versioning lets readers and writers interfere with each other far less, yet every invariant must still be explicitly protected via constraints, atomic updates, or deliberate locking.

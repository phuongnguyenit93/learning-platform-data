# SQL Server: Update Locks, Lock Escalation, and Row Versioning

SQL Server uses several coordination mechanisms to protect data when transactions run concurrently. Locks coordinate conflicting operations; update locks reduce certain deadlocks caused when multiple transactions upgrade read locks to write locks; lock escalation combines many fine-grained locks into a coarser lock to control lock-management overhead. Alongside these, row versioning allows certain queries to read committed row versions without waiting for write locks.

These mechanisms solve different problems. An update lock is not a separate isolation level. Lock escalation does not mean the DBMS merges data. Row versioning does not eliminate writer locks and does not automatically turn transactions into SERIALIZABLE.

To understand SQL Server behavior accurately, distinguish three areas: how SQL Server grants and converts locks; how the engine broadens lock scope when needed; and how RCSI/SNAPSHOT use row versions to serve read queries.

## 1. Important Lock Types in SQL Server

SQL Server has many lock modes and lock resources. Common modes include:

- **S (Shared)**: shared lock, normally used when reading under locking reads.
- **U (Update)**: update lock, used when reading a resource with the intent of possibly updating it later.
- **X (Exclusive)**: exclusive lock, used when modifying data.
- **IS (Intent Shared)**: signals that a transaction intends to acquire S locks at a lower granularity.
- **IX (Intent Exclusive)**: signals that a transaction intends to acquire X locks at a lower granularity.
- **IU (Intent Update)**: signals intent to use update locks at a lower granularity in certain scenarios.

Locks can be applied to many resource types: index keys, heap row RIDs, pages, HoBTs (heaps or B-trees), tables/objects, and other resources.

### How Do S, U, and X Differ?

| Lock Mode | Purpose | General Compatibility |
|---|---|---|
| S | Reading data via locking reads | Compatible with S; compatible with U |
| U | Reading with intent to update later | Compatible with S, yet only one U allowed on the same resource |
| X | Modifying data | Incompatible with S, U, or X on the same resource |

This is a simplified summary for learning common scenarios. The full compatibility matrix depends on lock modes and resources; SQL Server also uses intent locks to coordinate across row/key, page, and table levels.

### Intent Locks

When a transaction acquires a lock on a key or row, SQL Server normally places an intent lock at parent levels such as page or table. An intent lock indicates that lower-level locks are held or intended.

For instance, a transaction holding an X lock on a key normally requires an IX lock on parent resources. This lets another transaction seeking a table lock inspect the table-level intent lock instead of scanning every key.

An intent lock does not mean the entire table is exclusively locked. It indicates the intent and presence of lower-level locks.

## 2. What Is an Update Lock (U) Used For?

A common pattern is a transaction reading a row to decide whether to update it. If two transactions both acquire an S lock on the row and then both try to convert S to X, they can deadlock during lock conversion.

Update locks are designed to reduce this scenario. A U lock indicates a transaction is reading a resource with the intent to potentially update it. U is compatible with S, so ordinary readers can still read; however, only one transaction can hold a U lock on the same resource at a time. When the transaction needs to modify data, it converts U to X.

### Example of Two Transactions Both Upgrading S to X

Suppose both A and B use locking reads and hold S locks until transaction end, such as under REPEATABLE READ:

~~~text
Transaction A                    Transaction B
--------------                    --------------
BEGIN                             BEGIN
SELECT row 1                      SELECT row 1
Holds S lock                      Holds S lock
                                  Holds S lock
Wants UPDATE row 1                Wants UPDATE row 1
Requests S -> X                   Requests S -> X
Waits for B to release S          Waits for A to release S
~~~

Each transaction holds an S lock the other needs released before upgrading to X. A wait cycle forms and SQL Server chooses one transaction as the deadlock victim.

If reading with UPDLOCK, one transaction acquires the U lock first. The second transaction cannot acquire a U lock on the same resource and must wait. The first transaction converts U to X, updates, and commits. Then the second transaction proceeds.

~~~text
Transaction A                    Transaction B
--------------                    --------------
BEGIN                             BEGIN
SELECT WITH UPDLOCK               SELECT WITH UPDLOCK
Holds U lock                      Waits for U lock
UPDATE: U -> X
COMMIT
                                  Acquires U lock
                                  Reads latest state
                                  UPDATE: U -> X
                                  COMMIT
~~~

This coordinates update intent earlier, reducing the chance of two transactions holding S and simultaneously requesting X on one resource.

## 3. Using UPDLOCK in T-SQL

SQL Server example:

~~~sql
BEGIN TRANSACTION;

SELECT AccountId, Balance
FROM dbo.Accounts WITH (UPDLOCK)
WHERE AccountId = @AccountId;

-- Inspect data and decide on update.

UPDATE dbo.Accounts
SET Balance = Balance - @Amount
WHERE AccountId = @AccountId;

COMMIT TRANSACTION;
~~~

UPDLOCK instructs SQL Server to use update locks for resources read by that table reference. The lock is held until the transaction ends, rather than being released right after the statement like a shared lock in standard READ COMMITTED.

An example checking stock and reserving inventory:

~~~sql
BEGIN TRANSACTION;

SELECT AvailableQuantity
FROM dbo.Inventory WITH (UPDLOCK)
WHERE ProductId = @ProductId;

-- Application or stored procedure checks quantity.

UPDATE dbo.Inventory
SET AvailableQuantity = AvailableQuantity - @Quantity
WHERE ProductId = @ProductId
  AND AvailableQuantity >= @Quantity;

IF @@ROWCOUNT <> 1
BEGIN
    ROLLBACK TRANSACTION;
    THROW 50001, 'Insufficient inventory or product not found', 1;
END;

COMMIT TRANSACTION;
~~~

In practice, when business logic can be expressed as a single conditional UPDATE, prefer an atomic UPDATE and check @@ROWCOUNT. SELECT WITH (UPDLOCK) is useful when you must read additional state or make multiple decisions within the same transaction.

### UPDLOCK Is Not a Default for Every SELECT

Do not add UPDLOCK to every read query. It reduces read concurrency because only one transaction can hold a U lock on the same resource. For read-only queries, shared locks or row versioning are usually better depending on isolation level and configuration.

Use UPDLOCK when a transaction genuinely intends to read and then update the same resource and must coordinate that intent. If you only need to update a value atomically, a conditional UPDATE statement is usually shorter and clearer.

## 4. Lock Conversion and Lock Escalation Are Distinct Concepts

**Lock conversion** changes an existing held lock to a stronger or different mode, such as U to X or S to X. It occurs when a transaction shifts access intent from reading to writing.

**Lock escalation** replaces many fine-grained locks with a single coarser lock, typically promoting many row/key locks into a table lock or partition-level lock depending on configuration. Its goal is reducing lock-management overhead.

| Concept | What Changes? | Example |
|---|---|---|
| Lock conversion | Mode of the lock on a resource | U lock converts to X lock |
| Lock escalation | Scope/resource being locked | Many key locks replaced by a table lock |
| Conversion deadlock | Multiple transactions waiting on each other to upgrade modes | A and B both hold S and request X |
| Escalation impact | Broader lock can make many other transactions wait | A large UPDATE triggers a table lock |

Do not refer to converting S to X as lock escalation. Both concepts can occur within the same transaction, yet they address different problems.

## 5. SQL Server Lock Escalation

Every lock consumes memory and management overhead. A statement updating hundreds of thousands of records can create a huge number of key/row locks. When lock counts grow large or lock memory pressure increases, SQL Server can escalate to a coarser scope.

Example:

~~~sql
BEGIN TRANSACTION;

UPDATE dbo.Orders
SET ArchiveFlag = 1
WHERE CreatedAt < '2020-01-01';

COMMIT TRANSACTION;
~~~

If the predicate matches very many rows, SQL Server may initially acquire many fine-grained locks, then escalate to a table lock or partition lock as appropriate. Once a table lock is acquired, other transactions needing conflicting locks on rows in that table must wait even if they are updating completely different rows.

Escalation is an engine decision driven by internal conditions, lock counts, and resource pressure. Never rely on a fixed magic number to predict exact escalation timing across all workloads.

### Why Does Escalation Exist?

- Reduces the number of lock objects to manage.
- Reduces memory consumed by locks.
- Reduces CPU cost of tracking huge volumes of fine-grained locks.
- Lets the engine bound lock overhead at a coarser granularity.

In return, coarser locks can reduce concurrency. A transaction processing a large dataset may inadvertently block unrelated operations that happen to fall within the locked table or partition.

### Partition-Level Escalation

For partitioned tables with appropriate configuration, SQL Server can escalate to the partition level instead of the full table. You can configure LOCK_ESCALATION per table, such as AUTO to permit partition-level escalation when supported.

Example:

~~~sql
ALTER TABLE dbo.LargeOrders
SET (LOCK_ESCALATION = AUTO);
~~~

Evaluate this option based on partitioning scheme and actual workload. Partition-level escalation does not guarantee every statement always locks only the partition being modified; observe lock resources and engine behavior.

## 6. Does ROWLOCK Prevent Lock Escalation?

No. The ROWLOCK hint tells SQL Server to prefer row/key-level locks where possible, but it is not an absolute guarantee against page/table locks or escalation.

Example:

~~~sql
SELECT OrderId, Status
FROM dbo.Orders WITH (ROWLOCK, UPDLOCK)
WHERE OrderId = @OrderId;
~~~

ROWLOCK can be helpful when hinting finer granularity, yet using it on a query scanning hundreds of thousands of records can create massive numbers of fine-grained locks, raising memory and lock-management overhead. It does not substitute for proper indexes or batching.

Never add ROWLOCK blindly to "fix a deadlock" without knowing which resources are contending. Inspect the deadlock graph, execution plan, and lock resources before deciding.

### When Should You Batch Updates?

If an UPDATE affects a massive number of rows, split it into small batches if business semantics permit batches committing independently:

~~~sql
WHILE 1 = 1
BEGIN
    UPDATE TOP (1000) dbo.Orders
    SET ArchiveFlag = 1
    WHERE ArchiveFlag = 0
      AND CreatedAt < '2020-01-01';

    IF @@ROWCOUNT = 0
        BREAK;
END;
~~~

This pattern only illustrates limiting rows per statement. In production, define a stable ordering or key range, explicit transaction boundaries per batch, index support for the predicate, and resume handling. If the entire change must be atomic, splitting it into multiple commits changes business semantics.

## 7. What Is Row Versioning?

Row versioning is a mechanism where SQL Server retains prior row versions so read queries can see committed data as of a point in time without waiting for writers holding X locks on those rows.

When a transaction updates a row, SQL Server records old-version metadata via the version store. A query running under a row-versioned isolation level can fetch the version matching its snapshot instead of waiting on a row currently being modified.

This reduces reader-writer blocking. However:

- Writers still need locks to coordinate with other writers.
- Row versioning does not automatically prevent two transactions from updating the same row in conflicting ways.
- The version store consumes space and requires cleanup.
- Long-running read transactions can force old versions to be retained longer.
- Row versioning is not synonymous with a SERIALIZABLE transaction.

SQL Server provides two major modes based on row versioning: READ_COMMITTED_SNAPSHOT (RCSI) and SNAPSHOT isolation.

## 8. READ_COMMITTED_SNAPSHOT (RCSI)

When RCSI is enabled at the database level, the READ COMMITTED isolation level uses row versioning for read queries. Each statement reads a consistent snapshot as of the start of that statement.

Enabling the option in SQL Server:

~~~sql
ALTER DATABASE MyDatabase
SET READ_COMMITTED_SNAPSHOT ON;
~~~

Changing this database option carries permission and connection-state requirements. In deployment environments, plan the configuration change carefully; certain transition options may require exclusive access or wait for/terminate active connections.

### What Does RCSI Change?

Without RCSI enabled:

- READ COMMITTED typically uses shared locks for locking reads.
- Readers can wait on writers holding X locks.
- Writers can wait on readers holding shared locks in certain scenarios and isolation levels.

With RCSI enabled:

- An ordinary READ COMMITTED SELECT reads committed versions valid as of statement start.
- Readers normally do not need S locks on data rows and rarely block writers.
- Writers still acquire write locks and can block other writers.
- Different statements in the same transaction can see different snapshots because snapshots are per statement.

Example:

~~~sql
SET TRANSACTION ISOLATION LEVEL READ COMMITTED;

BEGIN TRANSACTION;

SELECT Balance
FROM dbo.Accounts
WHERE AccountId = 1;

-- Another transaction can commit changes here.

SELECT Balance
FROM dbo.Accounts
WHERE AccountId = 1;

COMMIT TRANSACTION;
~~~

With RCSI, the two SELECTs can return two different values if another transaction commits between them. This is statement-level snapshot READ COMMITTED, not a fixed snapshot for the whole transaction.

### RCSI Does Not Eliminate Schema Locks

Row versioning primarily alters how row data is read. Queries still acquire schema stability locks (Sch-S) during compilation and execution. DDL requiring schema modification locks (Sch-M) can still block or be blocked by running queries.

Thus, enabling RCSI does not mean queries never wait on locks. It mainly reduces reader-writer contention on row data.

## 9. SNAPSHOT Isolation

SNAPSHOT isolation provides a transaction-level consistent snapshot. Read queries in the transaction see data committed as of when the transaction's snapshot was established, even if other transactions commit changes afterward.

ALLOW_SNAPSHOT_ISOLATION must be enabled at the database level:

~~~sql
ALTER DATABASE MyDatabase
SET ALLOW_SNAPSHOT_ISOLATION ON;
~~~

Then select the isolation level in the session:

~~~sql
SET TRANSACTION ISOLATION LEVEL SNAPSHOT;

BEGIN TRANSACTION;

SELECT Balance
FROM dbo.Accounts
WHERE AccountId = 1;

-- Subsequent statements continue reading the transaction's snapshot.

COMMIT TRANSACTION;
~~~

Unlike RCSI, the snapshot does not change between statements in the transaction. This avoids non-repeatable reads from concurrent commits after the snapshot, but introduces an important consequence for writes.

### Update Conflicts in SNAPSHOT

If transaction A establishes a snapshot, transaction B updates a row and commits, and then A attempts to update that same row, SQL Server can abort A with an update conflict (typically error 3960).

Example:

~~~text
Transaction A (SNAPSHOT)          Transaction B
------------------------          -------------
BEGIN
SELECT Account 1 = 100
                                  BEGIN
                                  UPDATE Account 1 = 110
                                  COMMIT
UPDATE Account 1 = 120
Error 3960: update conflict
ROLLBACK
~~~

A is not allowed to blindly overwrite changes committed after its snapshot. The application must roll back transaction A and, if business logic permits, re-run the entire transaction inside a new transaction reading a fresh snapshot.

Do not retry only the final UPDATE statement. Prior business decisions were derived from the stale snapshot and must be recomputed.

## 10. How Do RCSI and SNAPSHOT Differ?

| Criterion | READ_COMMITTED_SNAPSHOT | SNAPSHOT |
|---|---|---|
| Database configuration | READ_COMMITTED_SNAPSHOT ON | ALLOW_SNAPSHOT_ISOLATION ON |
| Session isolation level | READ COMMITTED | SNAPSHOT |
| Snapshot scope | Per statement | Entire transaction |
| Two SELECTs in one transaction | Can see two different snapshots | See the same transaction snapshot |
| Reader-writer blocking | Greatly reduced for ordinary reads | Greatly reduced for ordinary reads |
| Writer-writer conflict | Still requires write locks; writer coordination | Can produce update conflicts |
| Transaction retry | Not every read requires retry; still handle write/lock errors | Update conflicts normally require rollback and full-transaction retry |
| SERIALIZABLE? | No | No |

RCSI is typically well suited for read-heavy workloads seeking lower blocking while preserving statement-level READ COMMITTED semantics. SNAPSHOT fits when a transaction needs consistent reads across multiple statements. Both require verifying business invariants and actual write paths.

## 11. Row Versioning Is Not the Same as the rowversion Data Type

SQL Server also has a rowversion data type, historically known as timestamp. It is an 8-byte database-generated binary value that changes whenever a row with a rowversion column is updated.

Example:

~~~sql
CREATE TABLE dbo.Documents (
    DocumentId BIGINT PRIMARY KEY,
    Body NVARCHAR(MAX) NOT NULL,
    VersionToken ROWVERSION
);
~~~

An application can read VersionToken and then perform a conditional update:

~~~sql
UPDATE dbo.Documents
SET Body = @NewBody
WHERE DocumentId = @DocumentId
  AND VersionToken = @VersionRead;
~~~

If @@ROWCOUNT = 0, the row does not exist or the token changed. This is an application-level optimistic concurrency token.

Distinguish clearly:

- **Row versioning isolation**: mechanism storing and reading prior row versions for RCSI/SNAPSHOT.
- **rowversion data type**: binary token changing whenever a row is updated.
- **Wall-clock timestamp**: date/time values such as datetime2/datetimeoffset.

rowversion stores no date or time, is not a calendar timestamp, and is not the RCSI/SNAPSHOT version store mechanism. Nor does it inherently enforce commit ordering across transactions.

## 12. Where Does the Version Store Live and What Should You Monitor?

In traditional setups, SQL Server stores row versions in tempdb's version store. For databases using Accelerated Database Recovery (ADR), row versions serving related mechanisms can be stored in the database's Persistent Version Store (PVS) instead of relying solely on the tempdb version store. Exact storage details depend on the SQL Server version and ADR configuration.

The version store must retain versions that might still be referenced by active transactions. Long-running snapshot transactions or queries can prevent old versions from being cleaned up.

Operational consequences:

- tempdb or PVS can grow in size.
- Cleanup cannot remove versions still needed by active snapshots.
- Overly long read transactions extend version lifetimes.
- Enabling row versioning adds write and storage overhead.
- Monitor space usage, version generation rate, and oldest active transaction age.

Never enable RCSI/SNAPSHOT without monitoring the version store. A workload with many long-running reads can increase storage pressure even while lock waits drop.

### Metrics and Observation Tools

Depending on version, you can use DMVs and views such as:

- sys.dm_tran_version_store_space_usage to inspect version store space per database in tempdb.
- sys.dm_db_file_space_usage to observe tempdb space, including the version store.
- sys.dm_tran_active_snapshot_database_transactions to view active snapshot transactions.
- sys.dm_tran_active_transactions and sys.dm_exec_requests to investigate long transactions/requests.
- sys.dm_tran_persistent_version_store_stats on versions supporting ADR/PVS to monitor the persistent version store.

DMV access depends on version and server/database permissions. When diagnosing issues, correlate version store metrics with transaction duration, blocking, and throughput rather than relying on a single capacity metric.

## 13. Does Row Versioning Prevent Lost Updates?

Not automatically in all application patterns.

Suppose two clients read balance = 100 under RCSI. Client A computes 110, client B computes 120. Then A writes 110 and B writes 120. If both send absolute values without a version check or appropriate predicate, one update overwrites the other. RCSI only ensures each SELECT reads committed versions per statement; it has no awareness of application calculations derived from older reads.

If the intent is incremental adjustment, use an atomic update:

~~~sql
UPDATE dbo.Accounts
SET Balance = Balance + @Delta
WHERE AccountId = @AccountId;
~~~

If a client edits a document with optimistic locking, use a rowversion token:

~~~sql
UPDATE dbo.Documents
SET Body = @NewBody
WHERE DocumentId = @DocumentId
  AND VersionToken = @VersionRead;
~~~

If you must read and then decide within the same transaction, consider UPDLOCK or an appropriate locking mechanism. With SNAPSHOT, handle update conflicts. The right choice depends on business semantics and the scope of data to protect.

## 14. SNAPSHOT Is Not Equivalent to SERIALIZABLE

SNAPSHOT provides a consistent view of data as of when the transaction's snapshot began, yet it does not automatically prevent all write skew or predicate-related anomalies.

For example, two staff members are on call. The rule requires at least one person on call at all times. A reads both people on call and sets person 1 off call. B reads the same snapshot showing both on call and sets person 2 off call. Because A and B modify different rows, there may be no same-row update conflict; both can commit and violate the invariant.

This is write skew. If an invariant depends on a predicate or multiple rows, you may need:

- SERIALIZABLE so SQL Server uses appropriate key-range locking.
- A guard row locked by all participating transactions.
- A constraint or data model representing the rule directly.
- An atomic update protocol protecting the invariant.

Example enabling SERIALIZABLE for a transaction:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

BEGIN TRANSACTION;

SELECT EmployeeId
FROM dbo.OnCallRoster
WHERE IsOnCall = 1;

-- Verify the rule and update within the same transaction.

COMMIT TRANSACTION;
~~~

SQL Server can use key-range locks to protect predicates along the index access path. A suitable index can make lock ranges more precise, though you must inspect actual execution plans and lock resources.

## 15. When to Combine HOLDLOCK and UPDLOCK?

HOLDLOCK applies SERIALIZABLE semantics to the specified table reference in the statement. It can hold locks and protect key ranges to prevent phantoms matching the predicate. UPDLOCK requests update locks instead of shared locks for read resources.

Example checking for a non-existent booking before creating one:

~~~sql
BEGIN TRANSACTION;

SELECT BookingId
FROM dbo.Bookings WITH (UPDLOCK, HOLDLOCK)
WHERE ResourceId = @ResourceId
  AND BookingDate = @BookingDate;

IF @@ROWCOUNT = 0
BEGIN
    INSERT INTO dbo.Bookings (ResourceId, BookingDate, Status)
    VALUES (@ResourceId, @BookingDate, 'ACTIVE');
END;

COMMIT TRANSACTION;
~~~

This illustrates the range-locking pattern when predicate protection is required. To enforce uniqueness reliably, still add a UNIQUE constraint on the business key whenever possible:

~~~sql
CREATE UNIQUE INDEX UX_Bookings_Resource_Date
ON dbo.Bookings (ResourceId, BookingDate);
~~~

UPDLOCK/HOLDLOCK does not replace constraints. When two transactions concurrently check a non-existent key, range locks and the index access path dictate how they coordinate. A UNIQUE constraint is the final line of defense for uniqueness, even if another write path skips the application protocol.

Do not add HOLDLOCK to every query because it holds range locks longer and reduces concurrency. Use it when business logic genuinely requires predicate protection across the transaction.

## 16. When to Use READCOMMITTEDLOCK?

When RCSI is enabled, ordinary READ COMMITTED uses row versioning for reads. If a query needs locking reads under READ COMMITTED semantics, use the READCOMMITTEDLOCK hint on the table reference:

~~~sql
SELECT OrderId, Status
FROM dbo.Orders WITH (READCOMMITTEDLOCK)
WHERE OrderId = @OrderId;
~~~

This hint requests locking reads instead of row-versioned reads for that table reference. It may be necessary when using certain lock-based patterns or other hints, yet it can reintroduce readers waiting on writers.

Do not confuse READCOMMITTEDLOCK with NOLOCK. READCOMMITTEDLOCK still obeys READ COMMITTED and disallows dirty reads. NOLOCK corresponds to READ UNCOMMITTED for data and can return uncommitted data or inconsistent results; nor does it eliminate all schema locks.

## 17. Observing Locks, Blocking, and Escalation

When a request slows down, determine whether it is:

- Waiting on another transaction holding locks.
- Waiting on other internal resources such as latches.
- Reading data via row versioning.
- Blocked by schema modifications.
- Running long due to scans/sorts/I/O without major lock waits.
- Hit by a deadlock victim selection or snapshot update conflict.

Common diagnostic tools:

### sys.dm_tran_locks

View held or requested locks:

~~~sql
SELECT
    request_session_id,
    resource_type,
    resource_database_id,
    resource_associated_entity_id,
    request_mode,
    request_status
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID();
~~~

### sys.dm_exec_requests

Observe running requests, wait states, and blockers:

~~~sql
SELECT
    session_id,
    status,
    command,
    wait_type,
    wait_time,
    blocking_session_id,
    transaction_isolation_level
FROM sys.dm_exec_requests
WHERE session_id <> @@SPID;
~~~

### Extended Events

Use Extended Events to capture deadlock graphs, lock escalations, and version-supported events. Deadlock graphs reveal sessions, resources, lock modes, and SQL statements involved. That provides far better evidence than merely seeing error 1205 in application logs.

Grant appropriate permissions for DMVs/XEvents and avoid overly broad capture that adds overhead. Attach application names, correlation IDs, and session IDs to link application logs with the database.

## 18. Choosing a Mechanism by Scenario

| Scenario | Mechanism to Consider | Key Considerations |
|---|---|---|
| Readers blocking writers and vice versa | RCSI | Statement-level snapshots; version store growth |
| One transaction needing a stable snapshot across SELECTs | SNAPSHOT | Update conflicts; transaction retries; write skew remains possible |
| Read then update same row within a transaction | UPDLOCK | U lock coordinates update intent; do not overuse |
| Protect predicates or non-existent keys | SERIALIZABLE/HOLDLOCK and suitable indexes | Range locks can lower concurrency |
| Single statement updating too many rows | Batching if business logic allows | Each batch committing separately alters atomicity |
| Lock escalation causing wide blocking | Optimize indexes, batching, transaction scope, partitioning | ROWLOCK does not guarantee escalation is blocked |
| Client edits data based on previously read version | rowversion token or version column | Check affected row count and report conflict |
| Multiple writers updating the same row | Atomic UPDATE, redesign hotspot, appropriate locks | RCSI does not eliminate writer-writer contention |

## 19. Common Misconceptions

### UPDLOCK is an exclusive lock

No. U locks differ from X locks. They are compatible with shared locks in certain cases, yet prevent another transaction from also acquiring U on the same resource.

### RCSI removes all locks from the database

No. Writers still use write locks; schema locks and many other resource locks remain. RCSI mainly reduces reader-writer blocking on row data.

### SNAPSHOT always prevents lost updates and write skew

SNAPSHOT detects certain update conflicts on the same row, but does not automatically protect all multi-row invariants. Write skew can still occur.

### Lock escalation always triggers at a fixed row count

Never rely on a single fixed threshold. Escalation depends on lock counts, memory pressure, configuration, and how the engine processes the workload.

### ROWLOCK guarantees only row locks are used

No. It is a granularity hint, not an absolute guarantee, and does not prevent all escalations.

### rowversion is an update timestamp

No. rowversion is an 8-byte binary token, not a date/time value and not the row-version store used by RCSI/SNAPSHOT.

### Enabling RCSI eliminates the need for indexes

No. Indexes remain vital for reducing scans, I/O, and writer overhead. Row versioning does not make a full table scan cheap.

## 20. Implementation and Verification Workflow

1. **Measure baseline**: record blocking, deadlocks, query latency, throughput, tempdb, and transaction durations.
2. **Classify workload**: identify reader-writer blocking, writer-writer contention, conversion deadlocks, or escalation.
3. **Pick the right mechanism**: UPDLOCK for read-then-update; RCSI for low-blocking READ COMMITTED reads; SNAPSHOT for transaction snapshots; SERIALIZABLE for predicate invariants.
4. **Verify indexes and plans**: confirm access paths, scanned row counts, key-range locks, and write costs.
5. **Audit transaction scope**: shorten transactions and avoid network calls while holding locks.
6. **Run two-session tests**: control read/write interleavings, update conflicts, and lock waits using synchronization barriers.
7. **Enable configuration under control**: RCSI or ALLOW_SNAPSHOT_ISOLATION requires a rollout and config-rollback plan.
8. **Monitor the version store**: tempdb/PVS, long snapshot transactions, and cleanup throughput.
9. **Handle retries**: separate error 3960, deadlock 1205, and other transient errors; retry the full transaction appropriately.
10. **Verify invariants**: check final state and business outcomes after commits/aborts.
11. **Monitor post-deployment**: compare blocking, deadlocks, latency, throughput, and version store space against baseline.

SQL Server combines locking and row versioning to balance consistency with concurrency. U locks coordinate transactions intending to update the same resource early; lock conversion changes modes when operations shift from reading to writing; lock escalation merges many fine-grained locks into a broader scope when the engine must contain overhead. RCSI and SNAPSHOT let readers read committed versions, yet writers still need locks and multi-row invariants still need proper protection. Choosing the right mechanism requires understanding snapshot scope, lock modes, transaction boundaries, the version store, and retry behavior under your exact running SQL Server configuration.

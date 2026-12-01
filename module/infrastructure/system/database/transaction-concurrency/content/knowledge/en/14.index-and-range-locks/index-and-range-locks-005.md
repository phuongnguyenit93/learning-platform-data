# Concurrent Inserts into a Protected Range

When a transaction queries a range of data—such as all open orders or all room bookings overlapping a time slot—the transaction may need to protect **the query predicate**, not just existing rows. If another transaction inserts a new matching row while the first transaction is checking, the query result can change. This newly appearing row is commonly called a **phantom row**.

Some DBMSs prevent phantoms using range locks, gap locks, or next-key locks. PostgreSQL uses Serializable Snapshot Isolation (SSI) to track read/write dependencies and may abort a transaction when a non-serializability risk is detected. Therefore, the concept of "protecting a range" does not always mean blocking the INSERT statement.

Indexes strongly influence how the DBMS determines the range to protect. A suitable index helps the database locate keys in the range and control the associated insertion region. Without a suitable index, the lock scope or tracking scope can be wider, increasing blocking or transaction aborts.

## 1. What Is a Phantom Row?

Suppose the Booking table stores room reservations. Transaction T1 checks whether room 10 has any reservation overlapping the requested time interval:

~~~sql
SELECT BookingId
FROM Booking
WHERE RoomId = 10
  AND StartTime < '2026-12-01 11:00'
  AND EndTime > '2026-12-01 10:00';
~~~

T1 sees no rows. While T1 is still processing, T2 adds a matching room booking and COMMITs. If T1 re-runs the SELECT statement and sees the new row, the result has changed even though T1 modified none of the rows in the initial result set.

~~~text
Initially: no booking overlaps 10:00–11:00

T1                                  T2
--                                  --
BEGIN
SELECT range 10:00–11:00
Result: 0 rows
                                    INSERT booking 10:30–11:30
                                    COMMIT
Re-SELECT same condition
A new row appears
COMMIT
~~~

The row inserted by T2 is a phantom with respect to T1's query. A phantom differs from a non-repeatable read:

- **Non-repeatable read:** a row already read is updated or deleted by another transaction; re-reading the same row yields a different value or the row is gone.
- **Phantom read:** the set of rows satisfying a query condition changes because another transaction inserts or updates a row causing it to join the result set, or deletes a row causing it to leave the set.

Phantoms are typically tied to predicates or key ranges. A transaction may need to ensure no new row appears within the checked scope before it completes its business operation.

### 1.1. Why Can Phantoms Break Business Rules?

Consider the rule: the same room must not have two overlapping bookings.

Two concurrent requests both check the 10:00–11:00 slot:

- T1 sees no overlapping booking and prepares to create Booking A.
- T2 also sees no overlapping booking and prepares to create Booking B.
- T1 inserts Booking A.
- T2 inserts Booking B.

If the two transactions lack an appropriate predicate-protection mechanism or constraint, both can commit. The result is two bookings occupying the same room during the same time span.

~~~text
T1                                  T2
--                                  --
Check: no booking                   Check: no booking
INSERT Booking A                    INSERT Booking B
COMMIT                              COMMIT

Result: two overlapping bookings
~~~

Each transaction sees its own decision as valid on its own snapshot. Yet the rule to preserve applies to the entire set of bookings for that room, including the row the other transaction just inserted.

## 2. Protecting Existing Rows vs. Protecting a Range

A lock on an existing row protects that row's values. It does not necessarily prevent another transaction from inserting a new row satisfying the query condition.

For example, if T1 locks all existing bookings for RoomId 10, but there are currently no bookings in the requested interval, there are no rows to lock. T2 can still insert a new booking into that interval if the DBMS has no corresponding range-protection mechanism.

~~~text
Locking only existing rows

Index by time:
... 09:00          12:00 ...
       [ empty space ]
          ^
          |
      T1 finds no rows to lock

T2 can insert a new key into the empty space
if the isolation/lock strategy does not protect the predicate.
~~~

To prevent phantoms, the DBMS needs to protect the region between index keys or track the query predicates read. How this is done depends on the DBMS:

- SQL Server has key-range locks at the SERIALIZABLE isolation level.
- MySQL InnoDB uses gap locks and next-key locks in appropriate locking operations.
- PostgreSQL SERIALIZABLE uses SIREAD predicate locks and SSI to detect dependencies; SIREAD does not block INSERTs like a traditional range lock.

Do not assume an ordinary SELECT always protects a range. Identify the isolation level, query type, index used, and the specific DBMS mechanism.

## 3. How Indexes Determine the Protected Range Scope

Range locks are usually tied to key ordering in an index. An index orders values into a sequence, helping the DBMS identify keys before, inside, and after the query range.

Suppose there is an index on (RoomId, StartTime):

~~~text
Index keys for RoomId = 10

(10, 09:00)
(10, 09:30)
(10, 11:30)
(10, 13:00)

A query filtering RoomId = 10 and StartTime in 10:00–12:00
can locate the key region between adjacent values.
~~~

Depending on the DBMS, a transaction can lock or track the empty space between keys where a new key could be inserted.

A suitable index can help:

- Limit the number of pages and keys that must be scanned.
- Define clear range boundaries.
- Narrow the lock scope or the predicate scope that must be tracked.
- Avoid forcing a query to scan the whole table and inadvertently protect a wide scope.

An index does not by itself create a serializable guarantee. If the isolation level does not require range protection, an index seek can still allow phantoms. Conversely, when using SERIALIZABLE without a suitable index, the database must still protect the query condition another way, potentially creating a wide lock scope and reducing concurrency.

### 3.1. Column Order in the Index

With the query:

~~~sql
WHERE RoomId = @roomId
  AND StartTime < @requestedEnd
  AND EndTime > @requestedStart
~~~

An index such as:

~~~sql
CREATE INDEX IX_Booking_Room_Start
ON Booking (RoomId, StartTime);
~~~

can support the equality condition on RoomId and the range on StartTime. The EndTime condition can still be evaluated after locating candidates. This is an illustrative example; index usage also depends on statistics, data types, selectivity, and the optimizer.

If the predicate contains multiple conditions, a single index does not always represent the exact shape of the range. The DBMS may protect a region wider than what the query ultimately returns. Read the execution plan to see the actual index scan/seek and the scope of resources accessed.

### 3.2. No Suitable Index

Without an index on filter columns, the database may have to scan many rows. In SERIALIZABLE mode, phantom protection may require locking or tracking a wider scope, even nearly the whole table depending on the DBMS and execution plan.

Consequences can include:

- INSERTs for values that do not actually conflict in business logic still get blocked.
- Many independent transactions wait on each other.
- Deadlocks or serialization failures increase.
- Lock hold duration and dependency-checking overhead increase.

Therefore, indexes are part of concurrency design, not just a tool to speed up SELECTs. However, extra indexes also add INSERT/UPDATE overhead because the database must maintain additional index structures.

## 4. SQL Server: Key-Range Locks Under SERIALIZABLE

SQL Server uses **key-range locks** to protect key ranges in an index when a transaction runs at the SERIALIZABLE isolation level. This mechanism prevents another transaction from inserting new keys into a range the current transaction needs to keep stable.

Important difference:

- REPEATABLE READ holds locks on rows that were read, but does not protect the entire range to prevent phantom inserts.
- SERIALIZABLE adds key-range protection, ensuring new rows satisfying the predicate cannot appear in the protected scope before the transaction finishes.

### 4.1. Two-Session Example

Suppose the Booking table has an index supporting lookups by RoomId and StartTime:

~~~sql
CREATE INDEX IX_Booking_Room_Start
ON dbo.Booking (RoomId, StartTime);
~~~

Session A starts a SERIALIZABLE transaction and checks the range:

~~~sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT BookingId
FROM dbo.Booking
WHERE RoomId = 10
  AND StartTime >= '2026-12-01 10:00'
  AND StartTime <  '2026-12-01 11:00';

-- Keep the transaction open to observe the range lock.
~~~

Before A COMMITs, Session B tries to insert a key within the range:

~~~sql
INSERT INTO dbo.Booking
    (BookingId, RoomId, StartTime, EndTime)
VALUES
    (9001, 10, '2026-12-01 10:30', '2026-12-01 11:30');
~~~

If A's execution plan and lock scope cover the new key, B's INSERT must wait until A COMMITs or ROLLBACKs. After A finishes, B can proceed if no other conflict remains.

~~~text
Session A (SERIALIZABLE)             Session B
-------------------------             ---------
SELECT range
Hold key-range lock
                                      INSERT key in range
                                      WAIT
COMMIT
Release range lock
                                      INSERT proceeds
                                      COMMIT
~~~

This example illustrates behavior when the query uses the index and the range lock actually covers the inserted key. Exact locking behavior depends on indexes, execution plans, isolation level, and other existing locks.

### 4.2. Some Key-Range Lock Modes

SQL Server represents range locks using modes that combine a range lock type and a key lock. Some names you may see in diagnostic tools:

| Mode | General meaning |
|---|---|
| RangeS-S | Shared lock on the range and key |
| RangeS-U | Shared lock on the range with an update lock on the key |
| RangeI-N | Insert range-check lock on the range |
| RangeX-X | Exclusive lock on the range and key |

You do not manually select a mode in normal queries. SQL Server decides the lock type based on the statement, isolation level, hints, and execution plan. These names are useful when reading DMVs or deadlock graphs.

### 4.3. Check-Then-Insert and Deadlock Risk

A common pattern is two transactions both checking an empty slot and then both inserting. Both can acquire compatible range read locks, and then both try to convert to write access. That lock conversion process can create a deadlock.

If business logic needs to serialize check/insert sequences, UPDLOCK combined with HOLDLOCK can be used in SQL Server to acquire an update range lock on the queried region:

~~~sql
BEGIN TRANSACTION;

IF NOT EXISTS
(
    SELECT 1
    FROM dbo.Booking WITH (UPDLOCK, HOLDLOCK)
    WHERE RoomId = @roomId
      AND StartTime < @requestedEnd
      AND EndTime > @requestedStart
)
BEGIN
    INSERT INTO dbo.Booking
        (BookingId, RoomId, StartTime, EndTime)
    VALUES
        (@bookingId, @roomId, @requestedStart, @requestedEnd);
END
ELSE
BEGIN
    THROW 50010, 'The requested time range is unavailable.', 1;
END;

COMMIT TRANSACTION;
~~~

HOLDLOCK applies SERIALIZABLE semantics to the table reference; UPDLOCK requests an update lock rather than just a shared lock during the check. This can help serialize check-then-insert transactions, though suitable indexes and deadlock handling are still required. Do not add hints out of habit without inspecting the query plan and other access flows.

If the scope to protect is a specific room, a simpler approach is sometimes locking the representative Room row before checking bookings. Every operation creating or modifying a booking for the same room must lock the same guard row. This explicitly serializes per room, at the cost that bookings for the same room wait on one another.

## 5. MySQL InnoDB: Gap Locks and Next-Key Locks

InnoDB uses clustered/secondary indexes to locate records and manage locks. For appropriate locking operations under REPEATABLE READ, InnoDB can use:

- **Record lock:** locks an existing record/index entry.
- **Gap lock:** locks the empty space between index records, preventing keys from being inserted into that space.
- **Next-key lock:** combines a record lock with the gap lock immediately preceding that record, protecting a segment of index order.

The goal of gap/next-key locks is to prevent phantom inserts in scopes that need protection from locking reads or write operations.

### 5.1. Locking Reads vs. Consistent Reads

In InnoDB, a normal SELECT under REPEATABLE READ is typically an MVCC consistent read. It reads a snapshot and does not acquire row/gap locks like a locking read.

To lock a range, a locking read is typically needed:

~~~sql
START TRANSACTION;

SELECT BookingId
FROM Booking
WHERE RoomId = 10
  AND StartTime >= '2026-12-01 10:00'
  AND StartTime <  '2026-12-01 11:00'
FOR UPDATE;

-- Perform checks/inserts within the same transaction.
COMMIT;
~~~

If an index supports the predicate, InnoDB can take next-key locks on the corresponding index records and gaps. Another transaction's INSERT into a locked gap may have to wait.

Under REPEATABLE READ, next-key locking is commonly used for locking reads and range UPDATE/DELETE operations. Under READ COMMITTED, gap locking for searches/index scans is generally disabled, except for certain cases needed to protect foreign-key constraints or duplicate-key checks. Details depend on version and statement type.

### 5.2. Two-Session Example

Session A:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT BookingId
FROM Booking FORCE INDEX (idx_booking_room_start)
WHERE RoomId = 10
  AND StartTime >= '2026-12-01 10:00'
  AND StartTime <  '2026-12-01 11:00'
FOR UPDATE;
~~~

Session B:

~~~sql
INSERT INTO Booking
    (BookingId, RoomId, StartTime, EndTime)
VALUES
    (9002, 10, '2026-12-01 10:30', '2026-12-01 11:30');
~~~

If the index range A locked includes B's insertion position, B waits until A COMMITs or ROLLBACKs. Once A finishes, B can proceed.

FORCE INDEX in the example is only meant to make the index used explicit for illustration. In real applications, only force an index after measuring and confirming the optimizer needs guidance; normally design appropriate indexes and inspect EXPLAIN.

### 5.3. Gap Locks Can Cause Deadlocks

Gap locks behave differently from record locks: multiple transactions can simultaneously hold gap locks on an interval, yet one transaction's insert intention is still blocked by another transaction's gap lock.

If T1 and T2 both lock a gap and then both try to INSERT into it, they can create a deadlock where each waits for the other to release the gap. InnoDB detects the deadlock and chooses one transaction as the victim; the application must roll back and retry the entire transaction if business logic permits.

If a single logical resource needs protection, locking a parent/guard row can be easier to reason about than letting multiple transactions acquire gap locks and then transition into inserts.

## 6. PostgreSQL: Predicate Tracking with SSI

PostgreSQL uses MVCC and protects SERIALIZABLE differently from traditional range locks.

At the SERIALIZABLE isolation level, PostgreSQL uses **Serializable Snapshot Isolation (SSI)** and SIREAD read markers to track predicates a transaction has read. When another transaction INSERTs or UPDATEs a row that changes the result set, PostgreSQL can record a read-write antidependency.

Key points:

- SIREAD does not block INSERTs like InnoDB gap locks or SQL Server key-range locks.
- Writing transactions can proceed.
- PostgreSQL tracks rw-dependencies between transactions.
- If dependencies form a dangerous structure risking a serialization anomaly, PostgreSQL aborts one transaction.
- The application receives SQLSTATE 40001 and must retry the entire transaction on a fresh snapshot.

### 6.1. Example of Two Transactions Checking an Empty Interval

Suppose each room must have no overlapping bookings. Both transactions run under SERIALIZABLE:

Session A:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT BookingId
FROM Booking
WHERE RoomId = 10
  AND StartTime < TIMESTAMP '2026-12-01 11:00'
  AND EndTime > TIMESTAMP '2026-12-01 10:00';

-- No overlapping rows.

INSERT INTO Booking
    (BookingId, RoomId, StartTime, EndTime)
VALUES
    (9003, 10, TIMESTAMP '2026-12-01 10:00',
             TIMESTAMP '2026-12-01 11:00');

COMMIT;
~~~

Session B runs concurrently with a similar interval but a different BookingId:

~~~sql
BEGIN TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT BookingId
FROM Booking
WHERE RoomId = 10
  AND StartTime < TIMESTAMP '2026-12-01 11:00'
  AND EndTime > TIMESTAMP '2026-12-01 10:00';

-- B's snapshot also does not yet see the row A just inserted.

INSERT INTO Booking
    (BookingId, RoomId, StartTime, EndTime)
VALUES
    (9004, 10, TIMESTAMP '2026-12-01 10:15',
             TIMESTAMP '2026-12-01 11:15');

COMMIT;
~~~

Each transaction reads the predicate and the other inserts a row making that predicate true. Two opposing rw-edges can form. If both were allowed to commit, both would believe the slot was still free, resulting in two overlapping bookings. SSI detects the write skew risk and one transaction may be aborted with a serialization failure.

Do not claim one specific session always fails. Which one fails depends on execution schedule and commit timing. The application must handle error 40001 at the whole-transaction boundary.

### 6.2. REPEATABLE READ Is Not Synonymous with SERIALIZABLE

In PostgreSQL, REPEATABLE READ maintains a stable transaction snapshot and prevents phantom reads under the standard isolation definition. However, it can still suffer from write skew and other serialization anomalies.

SERIALIZABLE adds SSI to detect dangerous dependencies. Therefore, if business logic requires guaranteeing no two concurrent transactions both conclude a predicate is empty and write conflicting data, choose SERIALIZABLE or another invariant-protection mechanism.

## 7. Comparing Range Protection Across DBMSs

| DBMS | Relevant mechanism | When another transaction inserts into the range |
|---|---|---|
| SQL Server | Key-range locks under SERIALIZABLE | INSERT into the locked region may wait until the protecting transaction ends |
| MySQL InnoDB | Gap/next-key locks in locking reads and appropriate range operations | INSERT into a locked gap may wait; contention can lead to deadlocks |
| PostgreSQL | SIREAD predicate locks and SSI under SERIALIZABLE | INSERT is not directly blocked by SIREAD; a transaction may be aborted if a dangerous structure forms |
| PostgreSQL REPEATABLE READ | Transaction-level snapshot | Re-reads still use the old snapshot; no SSI to prevent all write skew |
| MySQL InnoDB READ COMMITTED | Statement-level MVCC snapshot; gap locking restricted for searches/index scans | Do not rely on a normal SELECT to lock a range |

Identical isolation level names do not guarantee DBMSs implement the same mechanism. When migrating an application from SQL Server to PostgreSQL or InnoDB, re-verify how predicates are protected and how aborted transactions are handled.

## 8. When Should Constraints Be Used Instead of Relying Only on Range Locks?

If a rule can be expressed as a constraint, let the database enforce it where data is written. Constraints apply to every write path that follows the schema, including APIs, batch jobs, and admin tools.

### 8.1. Unique-Key Cases

If the requirement is simply no two rows share the same RoomId and StartTime, a unique index can be used:

~~~sql
CREATE UNIQUE INDEX UX_Booking_Room_Start
ON dbo.Booking (RoomId, StartTime);
~~~

Two transactions inserting the same key cannot both commit successfully. One side may wait or receive a duplicate-key error depending on timing and DBMS.

A unique index does not solve every overlapping-schedule case. For example, 10:00–11:00 and 10:30–11:30 have different StartTimes yet still overlap.

### 8.2. Non-Overlapping Time Intervals

PostgreSQL offers exclusion constraints with range types and GiST, well suited to expressing that booking intervals must not overlap:

~~~sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE booking (
    booking_id bigint PRIMARY KEY,
    room_id    integer NOT NULL,
    during     tstzrange NOT NULL,
    EXCLUDE USING gist
        (room_id WITH =, during WITH &&)
);
~~~

The && operator checks whether two ranges overlap. The exclusion constraint enforces the rule in the database when concurrent transactions insert conflicting intervals. One transaction may have to wait for the other and then receive a constraint error if the intervals collide.

This is a PostgreSQL example; syntax, range types, and extensions depend on the environment. On DBMSs without an equivalent constraint, use SERIALIZABLE, a guard row locked by RoomId, or a different data model.

### 8.3. When Using a Guard Row

If the rule pertains to a room, account, shift, or resource group, a representative parent row can be created. Every transaction needing to check/insert within that scope locks the same row before reading:

~~~sql
-- PostgreSQL example
BEGIN;

SELECT room_id
FROM room
WHERE room_id = 10
FOR UPDATE;

-- Check for overlapping bookings.
-- If none exist, INSERT booking.

COMMIT;
~~~

With SQL Server, UPDLOCK can be used on the Room row inside the transaction. With InnoDB, SELECT ... FOR UPDATE can be used. The key requirement is that all write paths capable of causing a conflict follow the same protocol.

A guard row simplifies serializing on a business key, at the cost of reduced concurrency: two bookings for the same room must check one after another. If the system has many independent rooms, locking per RoomId lets different rooms proceed in parallel.

## 9. How Deadlocks, Blocking, and Serialization Failures Differ

When inserting into a protected range, the application may observe different outcomes:

- **Blocking:** INSERT must wait on a transaction holding a range lock. Once that transaction ends, INSERT can proceed.
- **Deadlock:** two or more transactions wait on each other in a cycle. The database picks a victim transaction and rolls it back.
- **Serialization failure:** the DBMS detects an execution schedule that risks being non-serializable and aborts a transaction. No session is necessarily waiting on a lock.
- **Constraint violation:** a transaction tries to write data violating UNIQUE, exclusion, or another constraint. This is a data/constraint error, not necessarily a deadlock.

The application must classify errors to handle them properly:

| Outcome | Typical handling |
|---|---|
| Lock wait/blocking | Wait within a reasonable timeout; inspect the lock-holding transaction |
| Deadlock victim | Roll back and retry the entire transaction if the operation is safe to retry |
| Serialization failure | Roll back and retry the entire transaction on a fresh snapshot |
| Unique/exclusion violation | Return a business outcome such as resource already booked; only retry if there is a specific reason |

Do not retry infinitely. If many requests retry immediately at the same time, they can keep colliding and create a new load spike.

## 10. Diagnosing Range Locks and Predicate Scopes

### 10.1. SQL Server

Current locks in the database can be viewed with:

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

When investigating key-range locking, pay attention to resource type KEY and request modes starting with Range. Correlate the waiting session with the blocking session and the query's execution plan.

To find which transaction is blocking an INSERT, query:

~~~sql
SELECT
    session_id,
    blocking_session_id,
    wait_type,
    wait_time,
    wait_resource,
    status
FROM sys.dm_exec_requests
WHERE blocking_session_id <> 0;
~~~

DMVs are point-in-time snapshots when queried. If incidents are brief, capture Extended Events or appropriate logs.

### 10.2. MySQL InnoDB

In versions supporting Performance Schema data lock tables, current locks can be viewed with:

~~~sql
SELECT
    ENGINE_TRANSACTION_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks;
~~~

To find wait relationships between requesters and blockers, inspect the data_lock_waits table:

~~~sql
SELECT *
FROM performance_schema.data_lock_waits;
~~~

Combine this with EXPLAIN to identify the index used and the index scan region. When deadlocks occur, inspect InnoDB engine status or corresponding logs.

### 10.3. PostgreSQL

SIREAD markers can be viewed with:

~~~sql
SELECT
    pid,
    locktype,
    relation::regclass AS relation,
    page,
    tuple,
    mode,
    granted
FROM pg_locks
WHERE mode = 'SIReadLock';
~~~

SIREAD is not a lock that blocks INSERTs. If a transaction is aborted with SQLSTATE 40001, examine application logs, the transactions' SELECT/INSERT/UPDATE statements, and execution order to understand rw-dependencies. pg_locks does not display a complete serialization graph.

## 11. Workflow for Designing Check-Then-Insert Operations

When business logic needs to check a range before an INSERT, clarify these steps:

1. **Define the predicate.** List every condition determining whether a row belongs to the range, such as RoomId, start and end times, and booking status.
2. **Choose the protection mechanism.** Use key-range locks, gap/next-key locks, SERIALIZABLE SSI, constraints, or a guard row according to the DBMS and invariant.
3. **Design the index.** Choose a column order supporting the filter predicates and verify the execution plan. Avoid unnecessarily wide scans.
4. **Place the check and INSERT in the same transaction.** Never check in one transaction and insert in another without a re-validation mechanism.
5. **COMMIT early.** Avoid network calls or waiting for user input while holding range locks or guard locks.
6. **Handle contention.** Distinguish blocking, deadlocks, serialization failures, and constraint violations.
7. **Retry properly.** If a transaction is aborted due to deadlock or serialization failure, roll back and re-run the entire check-and-insert logic.
8. **Protect every write path.** APIs, workers, batch jobs, and admin tools must all uphold the same invariant.

## 12. Principles to Remember

- Phantoms occur when the set of rows matching a predicate changes due to an INSERT or UPDATE from another transaction.
- Locking existing rows does not necessarily protect the empty space where a new row may appear.
- SQL Server SERIALIZABLE uses key-range locks to prevent inserts into the protected range.
- InnoDB uses gap/next-key locks in locking reads and appropriate range operations; normal consistent-read SELECTs do not automatically lock gaps.
- PostgreSQL SERIALIZABLE uses SIREAD and SSI to detect dependencies; INSERTs may not block, yet a transaction may be aborted.
- Indexes determine the index range scanned and affect the lock scope or tracked predicate scope.
- REPEATABLE READ does not share identical semantics across DBMSs; check product-specific documentation.
- Unique or exclusion constraints are strong choices when rules can be expressed directly in the schema.
- Guard rows serialize access by business resource, at the cost of operations in the same group waiting on one another.
- On deadlock or serialization failure, retry the entire transaction and re-read current state.

Concurrent insertion into a range being checked is a predicate-protection problem, not just locking rows already found. Indexes help the database locate the relevant data region; the isolation level and DBMS mechanism determine whether another transaction is blocked, allowed to continue, or forced to retry to preserve the business rule.

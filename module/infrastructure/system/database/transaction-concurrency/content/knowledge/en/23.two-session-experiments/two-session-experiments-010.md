# Verifying Locks on Non-Existent Rows and Range Conditions

When a transaction queries a non-existent row, many assume `SELECT ... FOR UPDATE` locks the spot where that row would live. That assumption does not hold across every database management system. A row lock generally locks rows that were actually found; if the query returns empty, there are no rows to lock. Some engines add index gap locks, next-key locks, or key-range locks to prevent another transaction from inserting new rows matching the condition. Those mechanisms depend on the DBMS, isolation level, indexes, and execution plan.

This lab uses two independent database sessions to verify what happens when one transaction reads a non-existent key or an empty range while another transaction attempts to insert data there. The goal is to directly observe three distinct outcomes: the insert is allowed to proceed, the insert waits on a range lock, or a transaction is aborted due to Serializable conflict detection.

Key idea throughout these experiments: **locking existing rows, locking index gaps, and tracking predicates are distinct mechanisms**. You cannot deduce one mechanism merely from the `FOR UPDATE` syntax or an empty query result.

## 1. Distinguishing Non-Existent Rows and Range Conditions

Suppose a table has primary key `id` with two rows:

| id | note |
|---:|---|
| 10 | lower boundary |
| 20 | upper boundary |

There is no row with `id = 15`. Nor is there any row in the open interval `(10, 20)`.

Query looking up an exact key:

```sql
SELECT *
FROM range_lock_lab
WHERE id = 15
FOR UPDATE;
```

Query looking up a range:

```sql
SELECT *
FROM range_lock_lab
WHERE id > 10
  AND id < 20
FOR UPDATE;
```

Both can return 0 rows. Yet they express two different conditions:

- Equality lookup asks whether a specific key has a row.
- Range lookup asks whether any rows exist within a key span.

If a transaction only locks returned rows, an empty result means zero row locks are acquired by that query. If the engine protects index ranges, it may lock the interval covering the insertion position of `id = 15` even though no row with that ID exists yet.

### 1.1. Row Lock

A row lock protects an existing row. If T1 locks row `id = 10` with a locking read, T2 attempting to update or delete that row may have to wait until T1 finishes.

```text
T1: locks row id = 10
T2: UPDATE row id = 10 -> waits
T1: COMMIT -> releases lock
T2: proceeds
```

A row lock does not automatically mean the DBMS has locked every key that might be inserted near that row.

### 1.2. Gap Lock and Next-Key Lock

A gap lock protects the open interval between index keys to block certain inserts into that gap. MySQL InnoDB can use gap locks for qualifying locking reads and write operations.

A next-key lock combines a lock on an index record with the gap immediately preceding that record. Thus, the engine can protect both existing rows and intervals between index values.

```text
B-tree index on id:

... | 10 | ---------- gap ----------- | 20 | ...
                       ^
                 id = 15 could be inserted
```

### 1.3. Key-Range Lock

SQL Server uses key-range locks at the `SERIALIZABLE` isolation level to protect the queried index key range. Another transaction attempting to insert a new key into the protected range may have to wait.

### 1.4. Predicate Locks in PostgreSQL Serializable

PostgreSQL uses Serializable Snapshot Isolation (SSI). Reads can create SIREAD predicate locks recording the data region read. These are not blocking locks like gap locks: inserts do not necessarily wait; PostgreSQL tracks read/write dependencies and can abort a transaction if the schedule risks non-serializability.

All of these mechanisms aim to protect a query condition against concurrent changes, yet how they operate and what you observe differ.

## 2. Preparing the Experiment Environment

Each experiment requires two independent connection sessions, called **Session A** and **Session B**. Do not run both flows on the same connection or the same ORM session, as that cannot produce two truly competing transactions.

Create the test table and two boundary rows. The syntax below is close to PostgreSQL and MySQL:

```sql
CREATE TABLE range_lock_lab (
    id   integer PRIMARY KEY,
    note varchar(100)
);

INSERT INTO range_lock_lab(id, note)
VALUES (10, 'lower boundary'),
       (20, 'upper boundary');
```

Before each trial, confirm the data:

```sql
SELECT id, note
FROM range_lock_lab
ORDER BY id;
```

The initial result must contain `id = 10` and `id = 20`, with no `id = 15`.

### 2.1. Two-Session Coordination Rules

1. Open Session A and Session B using two separate connections.
2. Run Session A's statements first, keeping the transaction open at the instructed point.
3. Run Session B's statements while A has not committed or rolled back yet.
4. Observe whether B completes immediately, blocks, or hits a timeout error.
5. Return to A and commit/roll back as instructed.
6. Verify the final data, then clean the table before the next run.

Do not leave a hanging transaction unintentionally. A waiting query can hold connections and locks, skewing subsequent runs. If you need to stop an experiment, cancel the query in the corresponding session and roll back the transaction.

### 2.2. Why Include Boundary Rows 10 and 20?

The two boundary rows give the engine index keys surrounding position `15`. For InnoDB and SQL Server, this makes the index gap needing protection clear and makes lock diagnostics easier to read. Outcomes still depend on the chosen index and execution plan; therefore confirm the actual execution plan instead of judging solely from SQL text.

## 3. Experiment 1: Locking an Existing Row

This is a control experiment confirming both sessions actually target the same table and row locking works.

### Session A

```sql
BEGIN;

SELECT id, note
FROM range_lock_lab
WHERE id = 10
FOR UPDATE;

-- Keep transaction open, do not COMMIT yet.
```

### Session B

```sql
BEGIN;

UPDATE range_lock_lab
SET note = 'updated by B'
WHERE id = 10;

-- Observe: typically waits on the lock held by A.
```

### Completion

Switch back to Session A:

```sql
COMMIT;
```

Session B can now proceed. Then commit B:

```sql
COMMIT;
```

Expected result: B is blocked when trying to modify the exact row A locked. This confirms row locking on an existing row; it says nothing yet about locking a non-existent row.

## 4. Experiment 2: PostgreSQL Does Not Lock Non-Existent Rows with FOR UPDATE

PostgreSQL `SELECT ... FOR UPDATE` locks rows found by the query. It does not take a general gap lock for a non-existent key. When a query returns 0 rows, no row lock is acquired from that result to block a new insert.

Reset data from a session with no open transaction:

```sql
DELETE FROM range_lock_lab WHERE id = 15;
```

### Session A — Read Committed

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT id, note
FROM range_lock_lab
WHERE id = 15
FOR UPDATE;

-- Empty result. Keep transaction open.
```

### Session B

```sql
BEGIN;

INSERT INTO range_lock_lab(id, note)
VALUES (15, 'inserted by B');

COMMIT;
```

In PostgreSQL, B's insert does not wait on a row lock for `id = 15` held by A, because A found no such row. B can commit.

Return to A and run a new statement:

```sql
SELECT id, note
FROM range_lock_lab
WHERE id = 15
FOR UPDATE;
```

Under Read Committed, the new statement normally sees the row B committed before the statement started. Then:

```sql
COMMIT;
```

**Observation:** `FOR UPDATE` protects existing rows that were found; it does not pre-lock a future row with that primary key.

### 4.1. Testing a Range Condition on PostgreSQL

Delete `id = 15`, then in Session A:

```sql
BEGIN;

SELECT id
FROM range_lock_lab
WHERE id > 10
  AND id < 20
FOR UPDATE;

-- No rows in range. Keep transaction open.
```

Session B:

```sql
BEGIN;

INSERT INTO range_lock_lab(id, note)
VALUES (15, 'inside the range');

COMMIT;
```

The insert can complete without waiting on any gap lock from A's query. PostgreSQL does not use InnoDB-style gap locks for plain `SELECT FOR UPDATE`.

That does not mean PostgreSQL cannot protect predicates. If a transaction needs Serializable semantics, use the `SERIALIZABLE` isolation level; SSI tracks read/write dependencies and can abort a transaction when a dangerous conflict structure arises.

## 5. Experiment 3: PostgreSQL Repeatable Read Keeps a Snapshot Without Blocking Inserts

This experiment distinguishes **not seeing new rows** from **blocking new rows from being inserted**. Those two are not identical.

Delete `id = 15` before starting.

### Session A

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT id
FROM range_lock_lab
WHERE id > 10
  AND id < 20;

-- Empty result; A's snapshot is established.
```

### Session B

```sql
BEGIN;

INSERT INTO range_lock_lab(id, note)
VALUES (15, 'inserted while A is open');

COMMIT;
```

B's insert can commit because A's plain read query holds no gap lock. Switch back to A:

```sql
SELECT id
FROM range_lock_lab
WHERE id > 10
  AND id < 20;
```

Under PostgreSQL Repeatable Read, A keeps using the transaction snapshot created before B committed, so the subsequent read still returns empty. A does not see the new row in its snapshot, yet B successfully inserted that row.

```text
Session A (Repeatable Read)       Session B
--------------------------------  ------------------------------
BEGIN; establish snapshot S1
SELECT range -> empty
                                  INSERT id=15
                                  COMMIT
SELECT range under S1 -> empty
COMMIT

New transaction in A:
SELECT range -> sees id=15
```

This is an important example: a stable snapshot can hide new changes from an open transaction without locking the inserting transaction. Never conclude "A saw no phantom, so A prevented phantoms with locks".

## 6. PostgreSQL Serializable: Tracking Predicates Rather Than Blocking Inserts with Gap Locks

PostgreSQL Serializable uses SSI. A query reading a predicate can create SIREAD locks recording the read region. SIREAD does not behave like a standard blocking row/gap lock; a transaction writing into that region can still proceed. PostgreSQL checks dependencies and aborts a transaction if the schedule could produce a non-serializable outcome.

A simple pair of operations with only one reader and one inserter can still serialize cleanly: the reader is ordered before the inserter. Thus, do not expect every insert into a queried predicate to automatically block or always raise an error.

To create a clearer conflict scenario, have both sessions read an empty predicate and then each insert a different row matching that predicate. That pattern can produce two opposing read–write dependencies.

Delete `id = 15` and `id = 16` before the run.

### Session A

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM range_lock_lab
WHERE id > 10
  AND id < 20;

-- Result is 0. Do not commit yet.
```

### Session B

```sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM range_lock_lab
WHERE id > 10
  AND id < 20;

-- Also sees 0. Do not commit yet.
```

### Continue A Then B

Session A:

```sql
INSERT INTO range_lock_lab(id, note)
VALUES (15, 'inserted by A');

COMMIT;
```

Session B:

```sql
INSERT INTO range_lock_lab(id, note)
VALUES (16, 'inserted by B');

COMMIT;
```

Because both transactions read the same predicate and each wrote a row altering that predicate, PostgreSQL SSI can detect a dangerous dependency structure and abort one transaction with SQLSTATE `40001`. Which transaction is aborted and when detection occurs depend on the exact schedule; record actual results on your running version.

If a transaction encounters a serialization failure, roll back and re-run **the entire transaction**. Do not retry only the `INSERT`, because the `count(*)` read and business decision must be re-evaluated in the new transaction.

## 7. Experiment 4: MySQL InnoDB Gap Lock at Repeatable Read

InnoDB can protect index intervals using gap locks or next-key locks in qualifying locking reads. In standard configurations, the default isolation level is Repeatable Read. However, results depend on indexes and access paths; ensure `id` is the index actually used.

Create the InnoDB table and two boundary rows:

```sql
CREATE TABLE range_lock_lab (
    id   INT NOT NULL,
    note VARCHAR(100),
    PRIMARY KEY (id)
) ENGINE = InnoDB;

INSERT INTO range_lock_lab(id, note)
VALUES (10, 'lower boundary'),
       (20, 'upper boundary');
```

### Session A — Repeatable Read

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT id, note
FROM range_lock_lab
WHERE id > 10
  AND id < 20
FOR UPDATE;

-- Empty result. Keep transaction open.
```

Because this is a locking read over an index range, InnoDB can acquire gap/next-key locks protecting the span between 10 and 20, even though zero rows were returned.

### Session B

```sql
START TRANSACTION;

INSERT INTO range_lock_lab(id, note)
VALUES (15, 'inserted by B');

-- Observe: insert may wait for A to release the gap lock.
```

Switch back to Session A:

```sql
COMMIT;
```

After A commits, Session B can proceed and commit:

```sql
COMMIT;
```

**Observation:** in InnoDB, a locking read over a properly indexed range under Repeatable Read can lock the empty gap and block inserts into that gap. This is a key difference from PostgreSQL's `SELECT FOR UPDATE`.

### 7.1. Plain SELECT Is Not the Same as SELECT FOR UPDATE

Repeat the experiment with Session A using a plain consistent read:

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT id, note
FROM range_lock_lab
WHERE id > 10
  AND id < 20;
```

In InnoDB, a plain consistent read uses a read view and does not take gap locks merely because the predicate was read. Session B can insert `id = 15` and commit. Session A may still not see the new row inside its Repeatable Read snapshot.

This highlights two distinct concepts: stable snapshot reads versus range-protecting locking reads.

### 7.2. READ COMMITTED Experiment

Repeat the locking read in Session A:

```sql
SET SESSION TRANSACTION ISOLATION LEVEL READ COMMITTED;
START TRANSACTION;

SELECT id
FROM range_lock_lab
WHERE id > 10
  AND id < 20
FOR UPDATE;
```

Under InnoDB Read Committed, gap locking for normal searches and index scans is largely disabled, except for cases such as foreign-key checking and duplicate-key checking. Therefore, B's insert of `id = 15` is normally not blocked by a gap lock from this query. Confirm via lock diagnostics because other locks may still arise from constraints or additional operations.

## 8. Equality Lookups on Unique Keys and Non-Existent Keys

A query `WHERE id = 15` on a unique index differs from a range query in access path. When the row exists and the DBMS performs a unique lookup, the lock can usually target just that record. When the row does not exist, InnoDB can protect the gap where that key would be inserted during a locking read, depending on isolation level and search predicates.

InnoDB experiment:

Session A:

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT id
FROM range_lock_lab
WHERE id = 15
FOR UPDATE;

-- If id=15 does not exist, result is empty.
```

Session B:

```sql
START TRANSACTION;
INSERT INTO range_lock_lab(id, note)
VALUES (15, 'exact key insert');
```

Under matching conditions, B may wait on the gap lock A took over key position 15. After A commits, B proceeds.

Do not generalize this outcome to all predicates or all DBMSs. Unique indexes, composite indexes, equality vs. range conditions, isolation levels, and the optimizer all affect lock scope.

## 9. Experiment 5: SQL Server Key-Range Locks Under Serializable

SQL Server can use key-range locks to prevent inserts into a predicate range when a transaction runs under `SERIALIZABLE`. To observe this clearly, create a table with a clustered primary key on `id`:

```sql
CREATE TABLE dbo.range_lock_lab (
    id   int NOT NULL,
    note varchar(100) NULL,
    CONSTRAINT PK_range_lock_lab PRIMARY KEY CLUSTERED (id)
);

INSERT INTO dbo.range_lock_lab(id, note)
VALUES (10, 'lower boundary'),
       (20, 'upper boundary');
```

### Session A

```sql
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
BEGIN TRANSACTION;

SELECT id, note
FROM dbo.range_lock_lab
WHERE id > 10
  AND id < 20;

-- Empty result. Keep transaction open.
```

With a suitable index and access plan, SQL Server can hold key-range locks protecting the key span between 10 and 20.

### Session B

```sql
BEGIN TRANSACTION;

INSERT INTO dbo.range_lock_lab(id, note)
VALUES (15, 'inserted by B');

-- Observe: INSERT may wait on A's key-range lock.
```

Switch back to Session A:

```sql
COMMIT TRANSACTION;
```

Session B can proceed, then:

```sql
COMMIT TRANSACTION;
```

### 9.1. Comparison with Repeatable Read

SQL Server Repeatable Read holds locks on rows that were read to prevent them from being modified or deleted before transaction end, but does not protect the entire interval against phantoms like Serializable does.

Repeat Session A at Repeatable Read:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
BEGIN TRANSACTION;

SELECT id
FROM dbo.range_lock_lab
WHERE id > 10
  AND id < 20;
```

Session B can insert `id = 15` because no matching rows existed to hold row locks and Repeatable Read does not provide the same range protection as Serializable. If A re-runs the query before committing, it can see the new row under SQL Server's Read Committed/Repeatable Read phantom semantics.

### 9.2. Inspecting the Execution Plan and Index

Key-range locks are placed on index keys. If the optimizer chooses a broad scan or a different index, the locked range may be wider than intended. Inspect the actual execution plan and verify the predicate performs a seek on the clustered primary key.

Do not force indexes in production just to make an experiment behave a certain way. If hints are needed to isolate a test, document the hint explicitly and compare against the optimizer's natural plan.

## 10. Oracle: SELECT FOR UPDATE Does Not Create Row Locks for Empty Results

Oracle uses multiversion read consistency and row-level locking. A `SELECT ... FOR UPDATE` locks rows found by the query for update. If the query returns 0 rows, no row is locked by that statement to block a future row from being inserted.

Create a similar table and data:

```sql
CREATE TABLE range_lock_lab (
    id   NUMBER PRIMARY KEY,
    note VARCHAR2(100)
);

INSERT INTO range_lock_lab(id, note)
VALUES (10, 'lower boundary');

INSERT INTO range_lock_lab(id, note)
VALUES (20, 'upper boundary');

COMMIT;
```

Session A:

```sql
SELECT id, note
FROM range_lock_lab
WHERE id > 10
  AND id < 20
FOR UPDATE;

-- Empty result; no row lock on a non-existent row.
```

Session B:

```sql
INSERT INTO range_lock_lab(id, note)
VALUES (15, 'inserted by B');

COMMIT;
```

The insert is not blocked by any row lock from an empty result set. If an invariant per room/group/interval must be protected, use appropriate constraints, lock an existing guard row, or use Serializable transactions under Oracle semantics. Never rely on an empty `SELECT FOR UPDATE` as a range lock.

## 11. When Preventing Duplicate Keys, Use a UNIQUE Constraint

A common pattern is an application wanting to create a user if an email does not exist yet. A race-prone approach is:

```sql
SELECT user_id
FROM app_user
WHERE email = 'a@example.com';

-- If no row exists, INSERT.
```

Two sessions can both see no row and then both insert. Do not rely on `SELECT FOR UPDATE` on a non-existent row to guard uniqueness if the DBMS does not lock gaps as needed.

Let a unique constraint be the final guarantee:

```sql
CREATE TABLE app_user (
    user_id bigint PRIMARY KEY,
    email   varchar(320) NOT NULL,
    CONSTRAINT uq_app_user_email UNIQUE (email)
);
```

Two sessions concurrently inserting the same email are coordinated by the DBMS via the unique index/constraint. One operation may wait on the other; ultimately only one row can commit with that unique key. The other transaction receives a unique violation error or the DBMS's corresponding upsert outcome.

This is a key example of not needing to manually lock a non-existent row to protect uniqueness. A dedicated constraint handles it more safely.

## 12. When Preventing Overlapping Intervals, Simple Uniqueness Is Not Enough

A unique constraint on `(room_id, starts_at)` only prevents two reservations from sharing the exact same start time. It does not prevent two different intervals from overlapping:

```text
Reservation A: 09:00 -------- 11:00
Reservation B:       10:00 -------- 12:00
                     ^ overlap
```

In PostgreSQL, you can use an exclusion constraint over a range:

```sql
CREATE EXTENSION IF NOT EXISTS btree_gist;

CREATE TABLE room_reservation (
    reservation_id bigint PRIMARY KEY,
    room_id        bigint NOT NULL,
    starts_at      timestamptz NOT NULL,
    ends_at        timestamptz NOT NULL,
    CONSTRAINT ck_reservation_time CHECK (ends_at > starts_at),
    CONSTRAINT ex_room_no_overlap
        EXCLUDE USING gist (
            room_id WITH =,
            tstzrange(starts_at, ends_at, '[)') WITH &&
        )
);
```

An exclusion constraint ensures no two rows for the same room have overlapping time ranges under the declared operators. This is a mechanism the DBMS natively understands and enforces under concurrency.

In DBMSs lacking an equivalent exclusion constraint, you can lock a guard row representing `room_id` before checking and inserting. Every transaction booking, canceling, or editing reservations for that room must acquire the same guard lock within one transaction. Alternatively, use Serializable if predicate scopes are complex and the application handles retries properly.

## 13. Guard Row: Protecting a Logical Range with an Always-Existing Row

When you need to coordinate all modifications for a logical resource, create a guard row with a stable primary key. For example:

```sql
CREATE TABLE room_guard (
    room_id bigint PRIMARY KEY
);
```

Every transaction booking room 8 must lock the same guard row before checking existing reservations:

```sql
BEGIN;

SELECT room_id
FROM room_guard
WHERE room_id = 8
FOR UPDATE;

SELECT count(*)
FROM room_reservation
WHERE room_id = 8
  AND starts_at < :requested_end
  AND ends_at > :requested_start;

-- Only INSERT if no overlapping reservation exists.

COMMIT;
```

T1 acquires the guard lock first. T2 must wait on the same guard row. Only after T1 commits can T2 acquire the lock and re-check state under the appropriate snapshot.

A guard row is valid only if every write path capable of affecting the invariant obeys the protocol. An admin script or background job bypassing the guard can still break the rule. Additionally, the guard row must already exist; `SELECT FOR UPDATE` on a not-yet-created guard row still fails to lock future rows. Create and maintain the guard row whenever creating the parent resource.

### 13.1. Beware of Snapshots When Using a Guard Lock

In PostgreSQL Read Committed, each statement gets a fresh snapshot. If a transaction waits on the guard lock and then runs the count query in a subsequent statement after acquiring the lock, the count query sees the previous transaction's just-committed changes.

Under Repeatable Read, the snapshot stays fixed across the transaction. Merely locking the guard row without causing a write conflict on the guard row can leave a waiting transaction reading an older snapshot. You can maintain a counter/version column on the guard so competing transactions update the same row, or use Serializable and handle serialization failures. Verify the exact semantics of your target DBMS.

## 14. Observing Locks in PostgreSQL

PostgreSQL provides `pg_locks` to inspect held or awaited locks. Under Serializable, SIREAD predicate locks appear with mode `SIReadLock`.

```sql
SELECT
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name,
    page,
    tuple,
    virtualtransaction,
    pid
FROM pg_locks
WHERE relation = 'range_lock_lab'::regclass
ORDER BY pid, locktype, mode;
```

In a Serializable experiment, you can filter specifically for:

```sql
SELECT
    mode,
    relation::regclass AS relation_name,
    page,
    tuple,
    pid
FROM pg_locks
WHERE mode = 'SIReadLock';
```

`SIReadLock` can be recorded at tuple, page, or relation granularity depending on the query and predicate-lock management. It is not a normal blocking wait lock; `granted` and wait graphs must be interpreted according to PostgreSQL semantics.

To find blockers and waiters:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.query AS blocked_query,
    blocker.pid AS blocker_pid,
    blocker.query AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS p(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = p.blocker_pid;
```

If Session B's insert does not wait during the PostgreSQL `FOR UPDATE` empty-result experiment, that is the expected behavior. Do not go looking for a gap lock that this mechanism does not create.

## 15. Observing Gap Locks in MySQL InnoDB

MySQL 8.0 provides `performance_schema.data_locks` and `data_lock_waits` to inspect InnoDB locks. Reading Performance Schema requires appropriate configuration and account privileges.

```sql
SELECT
    ENGINE_TRANSACTION_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks
WHERE OBJECT_NAME = 'range_lock_lab';
```

To view wait relationships:

```sql
SELECT
    req.ENGINE_TRANSACTION_ID AS waiting_trx,
    req.INDEX_NAME,
    req.LOCK_MODE AS waiting_mode,
    req.LOCK_DATA AS waiting_data,
    blk.ENGINE_TRANSACTION_ID AS blocking_trx,
    blk.LOCK_MODE AS blocking_mode,
    blk.LOCK_DATA AS blocking_data
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS req
  ON req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blk
  ON blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
```

Look for locks on the `PRIMARY` index or the index used by the query and observe the corresponding lock mode and lock data. Exact display formatting may vary by version. `SHOW ENGINE INNODB STATUS` is also useful for inspecting the latest deadlock.

## 16. Observing Key-Range Locks in SQL Server

SQL Server exposes active locks in the dynamic management view `sys.dm_tran_locks`. Appropriate permissions are required, typically `VIEW SERVER STATE` or the version's equivalent permission.

```sql
SELECT
    request_session_id,
    resource_type,
    request_mode,
    request_status,
    resource_description
FROM sys.dm_tran_locks
WHERE resource_database_id = DB_ID()
ORDER BY request_session_id, resource_type, request_mode;
```

In the Serializable experiment, you may see resource type `KEY` with range modes such as `RangeS-S`, `RangeS-U`, or other modes depending on the operation. If Session B is inserting into a locked range, its request status will be `WAIT`.

Combine this with the execution plan to confirm the index and seek predicate. If the query scans the entire index, SQL Server may need to protect a wider range than intended.

## 17. Observing Locks in Oracle

Oracle exposes waiting sessions, blockers, and locks via views such as `V$SESSION`, `V$LOCK`, `DBA_BLOCKERS`, and `DBA_WAITERS` (access privileges depend on environment).

Example for viewing waiting sessions:

```sql
SELECT
    sid,
    serial#,
    username,
    event,
    blocking_session,
    seconds_in_wait
FROM v$session
WHERE blocking_session IS NOT NULL;
```

Oracle row locks are managed at the level of existing rows and transactions; an empty `SELECT FOR UPDATE` query creates no row lock for a non-existent row. If you need to protect a range condition or composite invariant, use constraints, a guard row, or appropriate transaction mechanisms rather than assuming Oracle locks gaps like InnoDB.

## 18. Factors That Change Experiment Outcomes

If actual results differ from predictions, check each factor in order:

### 18.1. Index Used

Range locks typically tie directly to index access paths. If an index does not exist or the optimizer ignores the expected index, the engine may scan more broadly or protect a different scope.

### 18.2. Equality vs. Range Predicates

An exact unique-key lookup, a missing-key lookup, a composite-index prefix lookup, and a range scan do not share the same lock footprint. For an index `(tenant_id, id)`, filtering only `id` without `tenant_id` may fail to pinpoint a narrow range.

### 18.3. Isolation Level

InnoDB gap locking changes markedly between Repeatable Read and Read Committed. SQL Server applies key-range protection only under Serializable. PostgreSQL SSI applies only when transactions run at Serializable. Explicitly set isolation levels per session rather than relying on defaults.

### 18.4. Statement Type

Plain `SELECT`, `SELECT FOR UPDATE`, `UPDATE`, `DELETE`, and `INSERT` can acquire different locks. A snapshot read is not equivalent to a locking read.

### 18.5. Whether the Row Already Exists

If the row exists, a row lock can protect it. If it does not exist, verify whether the engine protects gaps/ranges/predicates. Always confirm the table's data state before every trial.

### 18.6. Constraints and Uniqueness Checks

An insert may wait on a unique index or foreign-key check even when an earlier query did not lock any row. Do not confuse an insert waiting on a constraint with a gap lock created by `SELECT FOR UPDATE`.

### 18.7. Lock Timeouts and Statement Timeouts

If Session B times out, inspect which lock it was waiting on. A timeout alone does not prove a specific range lock without checking lock diagnostics. After a timeout, the transaction may remain open or be partially/fully rolled back depending on the DBMS.

## 19. Outcome Matrix to Record

When running the labs, record results in a matrix rather than simply writing "locked" or "not locked".

| DBMS/configuration | A's query | A's result | Typical B insert behavior | Mechanism to observe |
|---|---|---|---|---|
| PostgreSQL Read Committed | `SELECT ... FOR UPDATE` on missing key/empty range | 0 rows | B can insert and commit | No row lock for non-existent rows |
| PostgreSQL Repeatable Read | Read empty range in snapshot | 0 rows | B can insert; A continues not seeing the new row in its snapshot | Snapshot isolation, not a gap lock |
| PostgreSQL Serializable | Read predicate | 0 rows | Insert does not necessarily wait; a transaction may abort on dangerous structure | SIREAD/SSI and serialization failure |
| MySQL InnoDB Repeatable Read | Locking read on index range | May be 0 rows | Insert into gap may wait | Gap/next-key lock |
| MySQL InnoDB Read Committed | Locking read on range | May be 0 rows | Gap lock usually does not block insert, barring constraint exceptions | Lock diagnostics and isolation setting |
| SQL Server Serializable | Read indexed range | May be 0 rows | Insert into range may wait | Key-range lock |
| SQL Server Repeatable Read | Read range | May be 0 rows | Insert can proceed and produce a phantom | Row/key locks on existing rows, no full gap protection |
| Oracle | `SELECT FOR UPDATE` on empty range | 0 rows | Insert can proceed | No row lock for non-existent rows |

These are typical expectations, not guarantees across all versions and execution plans. Document the version, isolation level, indexes, SQL statements, and lock diagnostics alongside your results.

## 20. Using Two Sessions to Verify a Business Invariant

Lock experiments are most meaningful when tied to the business rule you need to protect. For example, a booking system forbids two overlapping reservations for the same room.

Suppose there are currently no reservations for room 8 between 09:00 and 10:00.

### Session A

```sql
BEGIN;

SELECT count(*)
FROM reservation
WHERE room_id = 8
  AND starts_at < TIMESTAMP '2026-11-14 10:00:00'
  AND ends_at > TIMESTAMP '2026-11-14 09:00:00';

-- Result is 0. Keep transaction open.
```

### Session B

```sql
BEGIN;

INSERT INTO reservation(room_id, starts_at, ends_at)
VALUES (8,
        TIMESTAMP '2026-11-14 09:30:00',
        TIMESTAMP '2026-11-14 10:30:00');

COMMIT;
```

If Session A used only a non-locking consistent read, Session B can insert and commit. Session A must never deduce that `count = 0` reserved that time slot.

To protect the invariant, choose a mechanism with clear semantics:

- PostgreSQL: exclusion constraint on `room_id` and time range.
- SQL Server: Serializable with key-range locks on an appropriate index, or a guard row.
- MySQL InnoDB: locking read over an indexed range at a verified isolation/configuration, or a guard row.
- Oracle: guard row or Serializable aligned with Oracle's design and semantics.

Then repeat the experiment with both sessions checking and inserting overlapping intervals concurrently. The desired outcome is that only one reservation commits, or the second transaction blocks/aborts and must retry cleanly.

## 21. When Should Each Mechanism Be Used?

| Requirement | Mechanism to consider | Rationale |
|---|---|---|
| Lock an existing row for update | Row lock / `SELECT FOR UPDATE` | There is a concrete row to lock |
| Guarantee a key value is unique | `UNIQUE` constraint/index | DBMS coordinates competing inserts on unique keys |
| Prevent inserts into an index span within a transaction | Gap/next-key lock or key-range lock per DBMS | Protects the range against phantoms |
| Protect complex predicates in PostgreSQL | `SERIALIZABLE` with SSI | Tracks dependencies and aborts non-serializable schedules |
| Prevent overlapping intervals | Exclusion constraint or guard/Serializable | Rule relies on interval relationships, not simple equality |
| Protect a logical resource that always has a representative row | Guard row | Provides a stable synchronization point |
| Read reports without blocking writers | Appropriate snapshot/MVCC read | Accepts freshness trade-offs per isolation/replication semantics |

Never pick a locking mechanism solely by syntax name. Start from the invariant: what must never happen, which transactions could cause it, and which mechanism in your target DBMS protects that exact condition.

## 22. Common Mistakes When Running the Experiments

- **Using one connection for both A and B.** Fails to create two independent transactions and fails to reproduce real contention.
- **Committing A too early.** B runs after locks are released, so no wait state is observed.
- **Forgetting to reset data.** Row 15 left over from an earlier run keeps the query from returning empty.
- **Confusing snapshots with locks.** A not seeing new rows does not mean B was blocked.
- **Not verifying indexes.** Lock ranges depend on indexes and access paths; missing indexes can broaden locked scopes.
- **Relying on unclear default isolation.** Each DBMS and session may default to different levels.
- **Concluding from a single run.** Schedules and optimizer plans can shift; record configurations and repeat runs.
- **Confusing unique/FK insert waits with gap locks.** Inspect lock diagnostics and relevant constraints.
- **Not rolling back after errors.** A session may retain an aborted transaction or unreleased locks.
- **Using SELECT check then INSERT as a guarantee.** Without constraints or synchronization, two sessions can both observe an empty result.
- **Assuming Serializable always blocks.** PostgreSQL SSI can allow operations to run and abort one transaction rather than blocking inserts via gap locks.

## 23. Practice Workflow and Result Logging

For each DBMS, follow this sequence:

1. Record engine version, isolation level, and relevant configuration.
2. Create the table with a clear primary key/index and two boundary rows.
3. Confirm the target key or range currently contains no rows.
4. Open Session A, begin the transaction, and run the locking query or predicate read.
5. Keep A open, and run the insert or update in Session B.
6. Record whether B completes immediately, waits, times out, or fails a constraint check.
7. Check lock diagnostics to identify the actual resource causing any wait.
8. Commit/roll back A and observe how B proceeds.
9. Re-run under different isolation levels or query forms.
10. Verify final data and clean up state before the next trial.

Record at least the following details:

| Field | Example |
|---|---|
| DBMS/version | PostgreSQL 17.x, MySQL 8.0.x, SQL Server 2022, Oracle 19c |
| Isolation | READ COMMITTED, REPEATABLE READ, SERIALIZABLE |
| Index | `PRIMARY KEY` on `id`; index chosen by optimizer |
| Session A statement | Predicate, locking clause, and start timestamp |
| Session B statement | INSERT/UPDATE and start timestamp |
| Outcome B | Completed immediately, waited, timed out, constraint error |
| Lock evidence | Lock type/mode, index key/range, blocker/waiter |
| Transaction outcome | Commit, rollback, serialization failure |
| Final data | Which rows exist and which values committed |

## 24. Key Takeaways

- `SELECT FOR UPDATE` generally locks rows that were found; an empty result provides no rows to lock.
- Locking an existing row does not mean locking the position of a row that may be inserted later.
- InnoDB can use gap/next-key locks for range locking reads under Repeatable Read; Read Committed largely disables gap locking except in certain constraint checks.
- SQL Server Serializable can use key-range locks to prevent phantom inserts inside a predicate range.
- PostgreSQL does not use gap locks for `SELECT FOR UPDATE`; Serializable SSI tracks predicates and may abort a transaction instead of blocking inserts.
- Oracle `SELECT FOR UPDATE` locks found rows; empty results create no row locks for non-existent rows.
- Stable snapshots and range locks are two different mechanisms. A transaction can hide new rows even when another transaction inserted them successfully.
- Lock scope depends on isolation level, indexes, equality/range predicates, and execution plans.
- Use `UNIQUE` for uniqueness; use exclusion constraints, guard rows, range locks, or Serializable for interval invariants as appropriate.
- Practice with two independent sessions and inspect lock diagnostics; never infer mechanisms solely from whether a statement waited.

When verifying locks on non-existent rows, observe three things together: which predicate transaction A read, what transaction B was able to insert, and which rows/index ranges/predicates the DBMS actually protected. This approach separates row locks from gap/next-key locks, key-range locks, and SSI, and shows why an empty query alone does not automatically protect a business invariant.

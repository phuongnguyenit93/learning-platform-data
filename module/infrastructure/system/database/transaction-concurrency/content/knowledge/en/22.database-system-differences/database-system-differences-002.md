# PostgreSQL: MVCC, Snapshots, and Isolation Levels

PostgreSQL uses **Multi-Version Concurrency Control (MVCC)** to allow multiple transactions to read and write data concurrently. Instead of forcing every reader to wait for writers to finish, PostgreSQL maintains multiple versions of a row and selects the version matching the snapshot of each statement or transaction.

This mechanism helps normal read queries avoid being blocked by write operations. In return, the database must manage old versions, determine which version is visible, and reclaim versions that are no longer needed. The isolation level determines when snapshots are taken and how a transaction can see changes made by other transactions.

The three levels most important to understand are **READ COMMITTED**, **REPEATABLE READ**, and **SERIALIZABLE**. In PostgreSQL, REPEATABLE READ provides a stable transaction-level snapshot and prevents phantom reads; SERIALIZABLE adds Serializable Snapshot Isolation (SSI) to detect dependencies that could produce a non-serializable outcome.

## 1. What Problem Does MVCC Solve?

In a system that stores only a single current version of each row, readers may have to wait for writers or writers may have to wait for readers to avoid reading data mid-modification. Under high concurrency, waiting on locks can reduce throughput.

MVCC allows the database to retain an old version while another transaction creates a new version. Readers select the version matching their snapshot; writers make changes without necessarily waiting for ordinary read queries to finish.

For example, an account has an initial balance of 1,000:

~~~text
Time
  |
  | T1 starts reading snapshot S1
  | T1 reads balance = 1,000
  |
  | T2 updates balance = 1,200
  | T2 COMMITs
  |
  | T1 reads balance again
  | T1 still sees 1,000 if T1's snapshot has not changed
  |
  +------------------------------------>

Versions:
  V1: balance = 1,000  <- seen by T1
  V2: balance = 1,200  <- seen by new transactions
~~~

T1 does not read T2's uncommitted data. After T2 commits, a new transaction can see V2. T1 continues to see V1 if its isolation level retains the old snapshot.

MVCC does not create a full physical copy of the entire database for every transaction. PostgreSQL stores row versions inside the table and uses transaction metadata to decide which version is visible.

## 2. How Does PostgreSQL Store Row Versions?

In PostgreSQL, each INSERT, UPDATE, or DELETE can modify tuple metadata or create a new tuple version.

Conceptually, a tuple has important metadata fields:

- **xmin:** the transaction ID that created that tuple version.
- **xmax:** the transaction ID associated with deleting or superseding that version; in some cases row-locking metadata can also be represented via headers and related infomask flags.
- **ctid:** the physical location of the tuple within the current page. UPDATE typically creates a new version, so ctid can change.

Do not use xmin, xmax, or ctid as business keys or application version tokens. These are internal implementation details; their values can change due to vacuum, freeze, updates, and PostgreSQL versions.

### 2.1. INSERT Creates a New Version

When transaction T1 INSERTs a row:

~~~sql
BEGIN;

INSERT INTO account(account_id, balance)
VALUES (10, 1000);

COMMIT;
~~~

PostgreSQL creates a tuple with xmin set to the inserting transaction. The tuple becomes visible to other transactions only once the creating transaction commits and satisfies the reader's snapshot rules.

If T1 rolls back, that tuple never becomes a visible committed row. The physical tuple may still exist temporarily until vacuum reclaims it.

### 2.2. UPDATE Creates a New Version

With a normal UPDATE, PostgreSQL generally creates a new tuple version instead of overwriting the old version's contents in place:

~~~sql
UPDATE account
SET balance = 1200
WHERE account_id = 10;
~~~

You can picture it as:

~~~text
Before UPDATE:
  V1: balance = 1000
      xmin = transaction that created V1
      xmax = not yet superseded

After UPDATE and COMMIT:
  V1: balance = 1000
      xmax = transaction that updated V1

  V2: balance = 1200
      xmin = transaction that created V2
      xmax = not yet superseded
~~~

Readers with an older snapshot can continue seeing V1. Readers with a newer snapshot see V2. Once no active snapshot needs V1 anymore, vacuum can reclaim the old version.

PostgreSQL has the HOT (Heap-Only Tuple) optimization for certain UPDATEs when indexed columns do not change and the page has enough free space. HOT can reduce index update overhead, though it remains part of the versioning mechanism.

### 2.3. DELETE Marks a Version as No Longer Current

DELETE typically marks the tuple with the deleting transaction ID in the xmax metadata. The tuple is not necessarily physically removed immediately. A transaction with an older snapshot may still need to see the version from before the DELETE committed.

Therefore, "DELETEd" at the SQL level and "completely reclaimed from data files" are two different points in time.

## 3. What Is a Snapshot and How Does PostgreSQL Determine Visibility?

A **snapshot** is a set of information that lets PostgreSQL determine which transactions have completed, which transactions are still active, and which versions are visible at a logical point in time.

A snapshot can be described by three main components:

- **xmin:** the oldest transaction ID boundary still active when the snapshot was taken.
- **xmax:** the next new transaction ID boundary at the time of the snapshot.
- The list of transaction IDs active within that range (often referred to as **xip**).

When inspecting a tuple, PostgreSQL combines the snapshot with the commit/abort status of the transactions that created or deleted the tuple to decide whether the tuple is visible.

At a simplified level:

- A version created by a transaction committed before the snapshot can be visible.
- A version created by a transaction still active when the snapshot was taken is not visible to other readers.
- A version created after the snapshot point is not visible in that snapshot.
- A version deleted by a transaction committed before the snapshot is no longer visible.
- A transaction generally sees changes it created itself, following read-your-own-writes semantics.

The real rules include additional details regarding subtransactions, transaction ID wraparound, hint bits, and commit status. Never write custom application logic based on comparing xmin/xmax; let PostgreSQL perform the visibility check.

### 3.1. A Snapshot Is Not Exact Wall-Clock Time

A snapshot defines a logical state of transactions, not necessarily a capture taken at a single wall-clock timestamp. Transaction IDs and active states are used to determine version visibility.

Therefore, snapshots are not a substitute for business timestamps or commit timestamps. If an application needs order creation time, request arrival time, or event ordering, store the corresponding business data or use CDC/logs with appropriate semantics.

### 3.2. A Transaction Sees Its Own Changes

A transaction can read back data that it just INSERTed or UPDATEd, even when those changes have not yet committed. This is read-your-own-writes behavior.

Example:

~~~sql
BEGIN;

INSERT INTO account(account_id, balance)
VALUES (20, 500);

SELECT balance
FROM account
WHERE account_id = 20;

-- The current transaction sees the newly created row.

ROLLBACK;
~~~

Other transactions do not see this row before T1 commits. If T1 rolls back, the row never becomes committed data.

## 4. READ COMMITTED: A New Snapshot per Statement

READ COMMITTED is PostgreSQL's default isolation level. Each ordinary SQL statement starts with a fresh snapshot. Therefore, two SELECT statements within the same transaction can see different committed states if another transaction commits in between.

~~~text
Transaction T1 (READ COMMITTED)       Transaction T2
--------------------------------       -------------
BEGIN
SELECT balance -> 1000
                                       UPDATE balance = 1200
                                       COMMIT
SELECT balance -> 1200
COMMIT
~~~

T1 does not read uncommitted data, yet the second read can return a newer value than the first. This is non-repeatable read behavior.

### 4.1. Two-Session Example

Assume the table:

~~~sql
CREATE TABLE account
(
    account_id bigint PRIMARY KEY,
    balance numeric(14, 2) NOT NULL
);

INSERT INTO account(account_id, balance)
VALUES (1, 1000);
~~~

Session A:

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account
WHERE account_id = 1;

-- Pause here so Session B can update.

SELECT balance
FROM account
WHERE account_id = 1;

COMMIT;
~~~

Session B runs between Session A's two SELECTs:

~~~sql
BEGIN;

UPDATE account
SET balance = 1200
WHERE account_id = 1;

COMMIT;
~~~

If B commits before A's second SELECT begins, A's second SELECT can see 1,200. Each SELECT has its own snapshot.

### 4.2. Advantages and Limitations

READ COMMITTED generally suits short operations that do not require every statement in the transaction to see the exact same snapshot.

Advantages:

- Ordinary readers are rarely blocked by writers.
- Transactions can see newly committed data on the next statement.
- Short-lived snapshots reduce how long old versions must be retained.
- It is the familiar default for many CRUD applications.

Limitations:

- Repeated reads can yield different results.
- An aggregate query run twice can return different results.
- Separate SELECT-then-UPDATE steps may make decisions based on data that has already changed.
- Invariants spanning multiple statements must be protected with atomic UPDATEs, locks, constraints, or stronger isolation.

### 4.3. READ UNCOMMITTED in PostgreSQL

PostgreSQL accepts the READ UNCOMMITTED syntax, but executes it with behavior equivalent to READ COMMITTED. PostgreSQL does not allow dirty reads in the way some other DBMSs may support.

Therefore, do not expect:

~~~sql
BEGIN ISOLATION LEVEL READ UNCOMMITTED;
~~~

to let a transaction read uncommitted data. In PostgreSQL, it still uses READ COMMITTED semantics.

### 4.4. UPDATE Can Re-Evaluate Conditions After Waiting

Under READ COMMITTED, if an UPDATE or DELETE finds a row that another transaction is currently updating, the statement may have to wait for that other transaction. Once the other transaction commits, PostgreSQL attempts the operation on the newer version and re-evaluates the WHERE condition on that row.

Example:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 10
  AND quantity > 0;
~~~

If two transactions simultaneously try to update the same row, PostgreSQL coordinates write access on the row. The second transaction can wait and then evaluate the condition against the newer version. This makes a conditional UPDATE safer than the pattern of SELECTing a quantity and sending a precomputed absolute value.

However, with complex statements involving joins or multiple rows, the other parts of the statement are still evaluated against the statement's initial snapshot. PostgreSQL may use the EvalPlanQual mechanism to re-check the target row; outcomes in certain complex queries can be hard to reason about if you assume the entire query sees a unified snapshot after waiting. For complex invariants, use appropriate isolation or explicit locks/constraints.

## 5. REPEATABLE READ: One Stable Snapshot for the Transaction

In PostgreSQL, REPEATABLE READ holds a consistent snapshot for the entire transaction. The snapshot is established when the first eligible statement begins executing, not necessarily at BEGIN itself.

Subsequent SELECT statements continue reading the same snapshot state, even if other transactions have committed newer versions.

~~~text
Transaction T1 (REPEATABLE READ)       Transaction T2
--------------------------------       -------------
BEGIN
SELECT balance -> 1000
                                       UPDATE balance = 1200
                                       COMMIT
SELECT balance -> still 1000
COMMIT
~~~

This prevents both non-repeatable reads and phantom reads in PostgreSQL REPEATABLE READ. That is stronger than the minimum REPEATABLE READ behavior defined by the SQL standard.

### 5.1. Two-Session Example

Session A:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT balance
FROM account
WHERE account_id = 1;

-- Pause so Session B can update and COMMIT.

SELECT balance
FROM account
WHERE account_id = 1;

COMMIT;
~~~

Session B:

~~~sql
BEGIN;

UPDATE account
SET balance = 1500
WHERE account_id = 1;

COMMIT;
~~~

If A's snapshot was established before B committed, A's second SELECT still sees version 1,000. After A finishes, new transactions can see 1,500.

### 5.2. Phantom Reads in PostgreSQL REPEATABLE READ

Suppose T1 queries all bookings for a room within a time range. T2 INSERTs a new booking matching that predicate and commits.

Under PostgreSQL REPEATABLE READ, T1 continues using its old snapshot, so a repeated query does not see the new row. Thus, PostgreSQL prevents phantom reads at this level.

However, that **does not mean REPEATABLE READ guarantees serializability**. Two transactions can still read related data and then write different rows, producing write skew.

### 5.3. Conflict When Updating a Row That Has Already Changed

If T1 runs at REPEATABLE READ and attempts to UPDATE a row that another transaction updated after T1's snapshot was established, PostgreSQL does not silently switch T1 to the newer version. T1 normally receives a serialization failure with SQLSTATE **40001**.

Example:

~~~text
T1 (REPEATABLE READ)                T2
---------------------                --
BEGIN
SELECT balance = 1000
                                     UPDATE balance = 1200
                                     COMMIT
UPDATE balance = 900
May receive error 40001
ROLLBACK
~~~

T1 must roll back and re-run the entire transaction on a fresh snapshot if business rules permit. Re-running only the UPDATE with the value 900 could preserve a decision computed from a balance of 1,000 and corrupt business logic.

### 5.4. When Should You Use REPEATABLE READ?

Suitable when multiple SELECT statements in the same transaction must see the same data state, for example:

- Generating reports that read multiple tables on a consistent snapshot.
- Computing multiple values without allowing other transactions to alter results between SELECTs.
- Processing a dataset that must remain stable for the duration of the transaction.
- Reading data prior to updating while being prepared to handle error 40001 if a row was modified by another transaction.

Do not choose REPEATABLE READ just to "avoid concurrency errors." It can detect conflicts by aborting transactions, and it still allows write skew across different rows.

## 6. SERIALIZABLE: Snapshot Isolation Plus Dependency Checking

PostgreSQL SERIALIZABLE uses Serializable Snapshot Isolation (SSI). Transactions read from a snapshot just like REPEATABLE READ, while PostgreSQL tracks read/write dependencies that could make the execution schedule non-equivalent to any valid serial order.

If it detects a dangerous structure that risks creating a serialization anomaly, PostgreSQL aborts one transaction and returns a serialization failure error.

~~~text
T1 reads A, writes B
T2 reads B, writes A

Separate snapshots can let both see the initial state.
SSI tracks read/write dependencies.
If there is a risk of write skew:
  one transaction is aborted
  the application retries the entire transaction
~~~

### 6.1. Why Is SERIALIZABLE Different from REPEATABLE READ?

REPEATABLE READ guarantees that a transaction keeps reading the same snapshot, and PostgreSQL prevents phantom reads. Yet a stable snapshot does not automatically ensure concurrent transactions can be ordered into an equivalent serial execution.

SERIALIZABLE adds SSI to detect dangerous dependencies. This is a stronger guarantee, in exchange for requiring the application to handle serialization failures.

### 6.2. Write Skew Example

An on-call shift has two doctors A and B, and at least one person must always be on call. Initially, both are on call.

~~~text
T1 (SERIALIZABLE)                  T2 (SERIALIZABLE)
------------------                  ------------------
Reads: both A and B on call         Reads: both A and B on call
Takes A off call                    Takes B off call
UPDATE A = FALSE                    UPDATE B = FALSE
COMMIT                              COMMIT
~~~

The two transactions update two different rows. Pure snapshot isolation would let both commit and violate the rule. PostgreSQL SSI tracks rw-dependencies and aborts one transaction if it detects a risk of non-serializability.

### 6.3. SIREAD Predicate Locks Do Not Block Writers Like S Locks

PostgreSQL uses SIREAD read-tracking markers to record rows, pages, relations, or predicates read by a SERIALIZABLE transaction.

SIREAD:

- Helps detect when another transaction writes into a region that was read.
- Is not a regular shared lock that blocks INSERT/UPDATE.
- Can be retained to track dependencies even after the reading transaction finishes, if other concurrent transactions can still form a relevant dependency structure.
- Can be promoted from fine-grained scopes to coarser scopes to bound memory usage.

If dependencies form a dangerous structure, PostgreSQL can abort a transaction. Thus, SERIALIZABLE does not mean all conflicts are handled via blocking; some are detected via abort.

### 6.4. Retrying SQLSTATE 40001

When encountering a serialization failure, the application must:

1. Roll back the old transaction.
2. Start a new transaction.
3. Re-read data on the new snapshot.
4. Re-check invariants.
5. Recompute and perform writes.
6. Commit if no conflict remains.

Do not merely re-run the final UPDATE with old parameters. If the transaction sends emails, calls a payment gateway, or publishes messages, idempotency/outbox mechanisms are required so retries do not duplicate side effects.

### 6.5. Read-Only Transactions and DEFERRABLE

PostgreSQL supports:

~~~sql
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE
    READ ONLY
    DEFERRABLE;

SELECT ...
FROM orders;

COMMIT;
~~~

A SERIALIZABLE READ ONLY DEFERRABLE transaction may wait before acquiring its snapshot until the database finds a safe snapshot. Once a safe snapshot is obtained, the read-only transaction can run without risk of being aborted by a serialization failure.

This mode is useful for long reports or read-only analytical jobs that can tolerate waiting at startup. It is not intended for transactions that perform writes.

## 7. Comparing Isolation Levels in PostgreSQL

| Isolation level | Snapshot | Dirty read | Non-repeatable read | Phantom read | Serialization anomaly |
|---|---|---|---|---|---|
| READ UNCOMMITTED | Equivalent to READ COMMITTED | No | Possible | Possible | Possible |
| READ COMMITTED | Per statement | No | Possible | Possible | Possible |
| REPEATABLE READ | One snapshot per transaction | No | No | No in PostgreSQL | Possible |
| SERIALIZABLE | Transaction snapshot + SSI | No | No | No | Prevented by aborting conflicting transactions |

This table describes PostgreSQL behavior. Do not apply this table directly to SQL Server, MySQL InnoDB, or Oracle based solely on isolation level names. Products implement snapshots and locking differently.

### 7.1. Choosing a Level Based on Requirements

**READ COMMITTED** fits many short CRUD operations where each statement can see the latest committed data when that statement begins. Use conditional UPDATEs and constraints to protect critical modifications.

**REPEATABLE READ** fits cases where multiple reads within the same transaction need the same snapshot. Be ready to handle serialization failures when updating rows modified since the snapshot.

**SERIALIZABLE** fits cases where a transaction must protect multi-row or predicate invariants and cannot tolerate write skew. Measure the 40001 rate and design full-transaction retries.

Do not promote every transaction to SERIALIZABLE without measuring. Stronger isolation can increase abort rates and processing overhead, especially when many transactions read and write the same predicates.

## 8. When Is a Snapshot Established?

In PostgreSQL, when a snapshot is created depends on the isolation level:

- READ COMMITTED: each statement gets a new snapshot.
- REPEATABLE READ: the transaction snapshot is established when the first eligible statement executes.
- SERIALIZABLE: similar transaction-level snapshot, combined with SSI dependency tracking.

Example:

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

-- Snapshot is not necessarily taken just because BEGIN ran.
-- The first eligible read statement establishes the snapshot.

SELECT count(*) FROM orders;

-- Subsequent SELECTs use the same snapshot.
~~~

If the application needs to change the isolation level, it must do so before the transaction executes statements requiring a snapshot:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;

SELECT ...
FROM orders;

COMMIT;
~~~

You cannot arbitrarily change the isolation level after the transaction has started executing statements that require a snapshot. Configure it at the start of the transaction or via the transaction manager.

You can check the default:

~~~sql
SHOW default_transaction_isolation;
~~~

Set the isolation level for a session:

~~~sql
SET SESSION CHARACTERISTICS AS TRANSACTION
ISOLATION LEVEL REPEATABLE READ;
~~~

Changing the session default does not alter an already open transaction. Be mindful that connection pools reuse sessions; the application should configure/reset settings properly so isolation settings do not leak into other requests.

## 9. MVCC and Locks: Readers Rarely Block Writers, Yet Locks Still Exist

A common misconception is that MVCC eliminates locks in PostgreSQL. In reality, PostgreSQL still uses several kinds of locks:

- Row-level locks coordinate UPDATEs/DELETEs and locking reads.
- Table-level locks protect table access and structural changes.
- SIREAD predicate locks support SSI.
- Advisory locks allow applications to coordinate logical resources if used.
- DDL may require strong table locks and block other access.

The difference is that a plain SELECT does not acquire a row-level shared lock merely to read a tuple. Thus, readers usually do not block writers and writers usually do not block ordinary readers. However:

- Two transactions updating the same row must wait on each other.
- SELECT ... FOR UPDATE/SHARE can wait for a transaction holding a row lock.
- DDL can block SELECT or DML depending on lock type.
- Foreign key checks, unique index checks, and constraints can cause waits.
- SERIALIZABLE can abort a transaction due to dependencies even without a direct lock wait.

### 9.1. Locking Reads Differ from Snapshot Reads

Plain SELECT:

~~~sql
SELECT *
FROM account
WHERE account_id = 1;
~~~

Reads the version matching the snapshot and does not lock the row like SELECT FOR UPDATE.

Locking read:

~~~sql
SELECT *
FROM account
WHERE account_id = 1
FOR UPDATE;
~~~

Requests a row lock to coordinate with other writers. Under READ COMMITTED, if it must wait for another transaction updating the row, PostgreSQL can return the latest version after waiting if the row still matches the condition. Under REPEATABLE READ or SERIALIZABLE, if the row has changed since the snapshot, the transaction may receive a serialization failure.

Use FOR UPDATE when you need to protect a row that will be updated or serialize operations on that row. Do not add locking reads to every query because that increases blocking.

## 10. Vacuum and the Lifecycle of Old Versions

MVCC creates multiple tuple versions. After an UPDATE or DELETE, an old version cannot be reclaimed immediately if an open transaction can still see it in its snapshot.

**VACUUM** cleans up tuple versions that are no longer needed and makes space available for reuse. Autovacuum runs automatically based on configured thresholds and table statistics.

~~~text
Updating a row multiple times

V1 -> V2 -> V3 -> V4

Does an old transaction still need V1?
  Yes -> cannot reclaim V1 yet
  No  -> VACUUM can reclaim V1

Versions no longer needed:
  marked so space can be reused
~~~

VACUUM generally makes space inside the relation reusable for new tuples; it does not necessarily shrink operating system files immediately. VACUUM FULL behaves differently, rewrites the table, and typically requires stronger locks.

### 10.1. Long Transactions Hold Back Old Snapshots

A long-running REPEATABLE READ or SERIALIZABLE transaction can hold an old snapshot. While it remains open, vacuum must keep versions that snapshot could still see.

Example:

1. T1 opens a REPEATABLE READ transaction and reads data.
2. T2 repeatedly updates the same table and commits.
3. T1 still holds the old snapshot.
4. Autovacuum cannot reclaim certain versions still needed by T1.
5. Dead tuples accumulate, bloating tables and indexes.

**Idle in transaction** sessions deserve special attention: the application sent SQL statements but never committed or rolled back, while the connection keeps the transaction open.

### 10.2. Impact of Replication Slots

A replication slot can retain WAL or restrict vacuum cleanup to serve logical decoding or replicas. An abandoned slot or slow consumer can cause WAL usage to grow and hold back xmin/catalog_xmin longer than necessary.

Therefore, when investigating bloat or vacuum failing to clean up old tuples, inspect both long-running transactions and replication slots, not just autovacuum logs.

### 10.3. XID Wraparound and VACUUM FREEZE

PostgreSQL transaction IDs have a finite range and must be managed to prevent wraparound. VACUUM can freeze sufficiently old tuples, allowing the system to manage transaction age safely.

If vacuum freeze falls behind, the database can approach the wraparound limit and be forced to run emergency vacuuming. This is a key operational reason never to leave transactions open too long and never to disable or starve autovacuum of resources.

## 11. Diagnosing Snapshots, Transactions, and Vacuum

### 11.1. Inspecting Long-Running Transactions

~~~sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    backend_xmin,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Useful columns:

- **xact_start:** when the current transaction started.
- **transaction_age:** age of the transaction at query time.
- **backend_xmin:** the xmin held by the backend, which can affect vacuum's ability to reclaim old versions.
- **state:** distinguishes active, idle, idle in transaction, and other states.
- **wait_event_type/wait_event:** shows what the backend is waiting on.

A long-running transaction does not always cause an incident, but you need to know whether it is holding an old snapshot, locks, or valuable connections.

### 11.2. Inspecting Dead Tuples and Vacuum Activity

~~~sql
SELECT
    schemaname,
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    vacuum_count,
    autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC;
~~~

n_dead_tup is a statistical estimate, not an exact count at every moment. Use it to identify tables to investigate, then combine it with relation size, autovacuum logs, and transaction age.

You can monitor running vacuum progress on PostgreSQL versions that support this view:

~~~sql
SELECT *
FROM pg_stat_progress_vacuum;
~~~

### 11.3. Inspecting Locks and Blocking

~~~sql
SELECT
    a.pid,
    a.state,
    a.wait_event_type,
    a.wait_event,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.query
FROM pg_stat_activity AS a
WHERE cardinality(pg_blocking_pids(a.pid)) > 0;
~~~

This query helps locate blocked sessions. If there are no blockers yet the application still receives error 40001, the cause may be an SSI serialization conflict rather than a lock wait.

### 11.4. Checking the Isolation Level

~~~sql
SHOW transaction_isolation;
SHOW default_transaction_isolation;
~~~

The first command shows the isolation level of the current transaction; the second shows the session default. When using a connection pool, inspect settings on the exact connection used by requests.

## 12. Practical Patterns for Choosing Isolation and Writing Safe Transactions

Several common patterns in PostgreSQL:

### Ordinary reads where each statement can see new data

~~~sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance
FROM account
WHERE account_id = 1;

UPDATE account
SET balance = balance + 100
WHERE account_id = 1;

COMMIT;
~~~

This suits many short CRUD operations. If logic depends on a condition, place that condition directly in the UPDATE or use a constraint rather than relying on an earlier SELECT.

### Reading multiple tables on the same snapshot

~~~sql
BEGIN ISOLATION LEVEL REPEATABLE READ;

SELECT ...
FROM orders
JOIN order_items USING (order_id);

SELECT ...
FROM customers;

COMMIT;
~~~

The SELECT statements share the same snapshot, allowing a report to read multiple datasets from a consistent state. If the transaction writes to a row modified by another transaction since the snapshot, it can receive 40001.

### Protecting multi-row invariants

~~~sql
BEGIN ISOLATION LEVEL SERIALIZABLE;

SELECT count(*)
FROM doctor_on_call
WHERE shift_id = 10
  AND on_call;

-- Check the invariant and update within the same transaction.

COMMIT;
~~~

The application must roll back and retry the entire transaction upon receiving SQLSTATE 40001. If the invariant can be protected more simply with a constraint or guard row, consider that approach to reduce abort rates.

### Using atomic UPDATE for a single-row condition

~~~sql
UPDATE inventory
SET quantity = quantity - $2
WHERE product_id = $1
  AND $2 > 0
  AND quantity >= $2
RETURNING quantity;
~~~

If UPDATE returns a row, the quantity was deducted. If no row is returned, the product does not exist or lacks sufficient stock. Check the returned row count and handle the outcome in the same transaction as related business updates.

## 13. Common Pitfalls When Working with MVCC

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Two SELECTs in one transaction return different results | READ COMMITTED creates a new snapshot per statement | Use REPEATABLE READ if a stable transaction snapshot is needed |
| REPEATABLE READ receives 40001 on UPDATE | Row was modified by another transaction after snapshot | Roll back and retry the entire transaction |
| Both transactions commit yet invariant is violated | Write skew under snapshot isolation | Use SERIALIZABLE, a guard row, or an appropriate constraint |
| Plain SELECT does not wait for UPDATE | MVCC lets readers see an appropriate version | Normal behavior; use a locking read if a lock is required |
| Transaction stays idle in transaction for long | Application failed to end transaction | End transactions promptly, inspect connection lifecycle |
| Table grows despite DELETEs | Old tuples awaiting vacuum or space only reused internally | Check vacuum, transaction age, and replication slots |
| Autovacuum fails to reclaim dead tuples | Old snapshot or xmin horizon held open | Find transactions/replication slots holding xmin |
| SERIALIZABLE yields frequent 40001 errors | Overlapping transactions forming dangerous dependencies | Retry with backoff/limits, narrow read scope, shorten transactions |

## 14. Key Principles to Remember

- PostgreSQL uses MVCC to maintain multiple tuple versions and select the version matching a transaction's snapshot.
- xmin and xmax are internal version-lifecycle metadata; never use them as business IDs.
- UPDATE typically creates a new tuple version; DELETE marks the old version for visibility and vacuum cleanup.
- READ COMMITTED creates a fresh snapshot for each statement, so repeated reads can observe newly committed data.
- PostgreSQL READ UNCOMMITTED behaves identically to READ COMMITTED; dirty reads do not occur.
- REPEATABLE READ holds one snapshot for the transaction and in PostgreSQL prevents phantom reads too, yet write skew can still occur.
- SERIALIZABLE uses SSI and SIREAD to detect dangerous dependencies; transactions can be aborted with SQLSTATE 40001.
- Upon receiving a serialization failure, roll back and re-execute the entire transaction on a fresh snapshot.
- Plain SELECTs rarely block writers, but UPDATEs, locking reads, DDL, and constraints can still create blocking.
- Long-running transactions holding old snapshots can prevent vacuum from reclaiming tuple versions, increasing bloat and operational pressure.
- Autovacuum, VACUUM FREEZE, and replication slot management are all essential to maintaining the MVCC lifecycle.
- Choose the isolation level according to business invariants; combine atomic UPDATEs, constraints, locks, and retries where appropriate.

MVCC enables PostgreSQL to serve concurrent reads and writes by giving each transaction a data view consistent with its snapshot. The isolation level governs whether the snapshot remains fixed across statements and which dependencies the database must detect before allowing commit. Understanding how snapshots, tuple versions, and vacuum work together enables you to pick the right isolation level, handle conflicts intentionally, and prevent long transactions from inflating version-retention overhead.

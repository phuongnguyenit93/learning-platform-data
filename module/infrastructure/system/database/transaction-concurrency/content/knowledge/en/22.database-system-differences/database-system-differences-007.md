# MySQL InnoDB: Effects of Isolation Level, Indexes, and Autocommit

In MySQL InnoDB, the isolation level, indexes, and `autocommit` mode together govern how a transaction views data, which records or index gaps can be locked, and how long locks are held. These three factors are closely intertwined yet answer three distinct questions:

- **Isolation level:** which data versions is a transaction permitted to see, and what lock types does InnoDB use to protect specific operations?
- **Indexes and execution plan:** which entries must InnoDB scan to locate rows, and what record/gap ranges can be locked along the way?
- **Autocommit and transaction boundaries:** do locks and snapshots end with each statement, or remain held until `COMMIT`/`ROLLBACK`?

An `UPDATE` may modify only one row yet scan many index records if a suitable index is missing. An ordinary `SELECT` may lock no rows yet still read an old snapshot inside a `REPEATABLE READ` transaction. A connection sitting in `Sleep` may still hold locks because `autocommit=0` and the transaction has not ended. Effective troubleshooting requires inspecting all three factors together.

This guide focuses on MySQL InnoDB. Details can vary across MySQL versions and other storage engines. SQL examples assume tables use InnoDB and the application manages transactions explicitly.

## 1. Distinguishing the Three Configuration Axes

Do not treat `autocommit`, isolation level, and indexes as three names for the same mechanism.

| Factor | Question It Answers | Example Impact |
|---|---|---|
| Isolation level | Which versions does the transaction see? Do range reads require gap/next-key phantom protection? | `REPEATABLE READ` typically retains one read view for consistent reads in a transaction; range locking reads can use next-key locks. |
| Index/access path | Which entries must the engine traverse to find and modify rows? | A suitable index narrows range scans; a full scan widens the locked record set. |
| Autocommit/transaction boundary | When does the transaction end and release its locks? | `autocommit=1` ends the transaction after each statement; an explicit transaction can hold locks across statements. |

You can visualize this as:

```text
                  SQL Statement
                        |
          +-------------+-------------+
          |             |             |
          v             v             v
      Isolation       Index      Autocommit
          |             |             |
          v             v             v
    Snapshot &     Access path   Transaction
   locking rules    & range      boundaries
          |             |             |
          +-------------+-------------+
                        |
                        v
        Visible data, lock footprint,
         wait times, and lock duration
```

Changing any single axis can alter concurrency behavior. When investigating an incident, record all three instead of examining the SQL query in isolation.

## 2. Autocommit Defines Transaction Boundaries

MySQL normally enables `autocommit` by default. When `autocommit=1`, each SQL statement executes as its own standalone transaction unless an explicit transaction is opened. When the statement finishes successfully, the transaction commits automatically; if the statement fails, rollback behavior depends on the error and statement type.

Check the configuration:

```sql
SELECT @@autocommit;
SELECT @@transaction_isolation;
```

### Autocommit Enabled

```sql
SELECT *
FROM accounts
WHERE id = 10;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;
```

These two statements are two independent transactions. Once the `UPDATE` completes, its transaction commits automatically and write locks are released. The application cannot assume a lock acquired in one statement remains held when executing the next statement.

An ordinary consistent-read `SELECT` also terminates its autocommit transaction upon completion. That read's snapshot is not retained for reuse by the next `SELECT`.

### Autocommit Disabled

When running:

```sql
SET autocommit = 0;

SELECT balance
FROM accounts
WHERE id = 10;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

-- Transaction stays open until COMMIT or ROLLBACK.
COMMIT;
```

Each statement starts a new transaction if none is active, yet the transaction does not end automatically after each statement. Subsequent operations belong to the same transaction until `COMMIT` or `ROLLBACK`.

If the application forgets to end the transaction, the connection can sit in `Sleep` while still holding acquired locks or a read view. This is a common source of blocking and retained undo history.

### Explicit Transactions with Autocommit Enabled

You do not need to disable autocommit session-wide to group multiple statements into one transaction:

```sql
START TRANSACTION;

SELECT balance
FROM accounts
WHERE id = 10;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

COMMIT;
```

`START TRANSACTION` opens an explicit transaction even when `autocommit=1`. Statements inside the transaction share the same commit boundary. After `COMMIT`, the session returns to its configured autocommit mode.

### Inspecting Open Transactions

```sql
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS age_seconds,
    trx_state,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Cross-reference `connection_id` with `SHOW FULL PROCESSLIST`. A transaction can still be open even when `trx_query` is empty and the process list shows `Sleep`.

## 3. Isolation Level Governs Snapshots and Locking Reads

InnoDB supports the four standard isolation levels:

- `READ UNCOMMITTED`
- `READ COMMITTED`
- `REPEATABLE READ`
- `SERIALIZABLE`

MySQL InnoDB's usual default is `REPEATABLE READ`, though applications and sessions can configure something else. Inspect the effective value rather than assuming the default:

```sql
SELECT @@global.transaction_isolation;
SELECT @@session.transaction_isolation;
```

The isolation level controls how data is read and several locking rules. Distinguish **consistent reads** from **current/locking reads**:

- An ordinary `SELECT` is normally a consistent read: it reads from a read view and can reconstruct old versions via undo logs.
- `SELECT ... FOR UPDATE`, `SELECT ... FOR SHARE`, `UPDATE`, and `DELETE` require current data to lock or modify; these are current-read operations under InnoDB rules.

Do not assume every `SELECT` uses the same snapshot or that every read locks rows.

## 4. READ UNCOMMITTED

`READ UNCOMMITTED` allows a transaction to read uncommitted changes from another transaction. This is a dirty read.

Example:

```text
Session A                         Session B
---------                         ---------
BEGIN
UPDATE accounts
SET balance = 0
WHERE id = 10
                                  SET SESSION TRANSACTION
                                  ISOLATION LEVEL READ UNCOMMITTED;
                                  SELECT balance FROM accounts
                                  WHERE id = 10;
                                  May see 0
ROLLBACK
```

If A rolls back, the value 0 was never committed, yet B could already read it. This is generally unsuitable for balances, inventory, or business state requiring confirmed data.

InnoDB still uses locks for write operations and locking reads. `READ UNCOMMITTED` does not mean all locks disappear; it primarily relaxes visibility rules for consistent reads.

## 5. READ COMMITTED

Under `READ COMMITTED`, each ordinary consistent read acquires a fresh read view when the read begins. Two `SELECT`s in the same transaction can observe different committed states if another transaction commits between them.

```text
Transaction A (READ COMMITTED)       Transaction B
------------------------------       -------------
BEGIN
SELECT balance -> 500
                                     UPDATE balance = 700
                                     COMMIT
SELECT balance -> 700
COMMIT
```

This produces a non-repeatable read: re-running the same query can return a newer value.

### Impact on Gap Locks

In InnoDB, `READ COMMITTED` generally disables gap locking for ordinary searches and index scans. Consequently, range locking reads can hold record locks on matched rows while providing less gap protection than `REPEATABLE READ`.

Gap locks can still appear for foreign-key and duplicate-key checks. Never interpret `READ COMMITTED` as "gap locks never exist."

### Locking of Non-Matching Rows

In certain `UPDATE` operations under `READ COMMITTED`, InnoDB can use a semi-consistent read to return the latest committed version to MySQL for evaluating the `WHERE` condition. If a row does not match, the lock on that row can be released. This reduces blocking compared to retaining all locks on scanned rows, though exact details depend on the statement and execution path.

## 6. REPEATABLE READ

`REPEATABLE READ` is InnoDB's common default. For consistent reads, a read view is typically established on the first consistent read in the transaction and reused for subsequent consistent reads.

```text
Transaction A (REPEATABLE READ)      Transaction B
--------------------------------      -------------
BEGIN
SELECT balance -> 500
(read view created)
                                      UPDATE balance = 700
                                      COMMIT
SELECT balance -> 500
(reuses old read view)
COMMIT
```

A's ordinary reads continue seeing the old snapshot even after B commits. InnoDB uses undo records to reconstruct the version visible to A's read view.

### Phantoms and Next-Key Locking

For locking reads or range writes, InnoDB can use next-key locks: a record lock on an index record combined with a gap lock on the interval preceding the record. This mechanism prevents other transactions from inserting a new key into the protected range and curbs phantoms in locked range operations.

Example:

```sql
START TRANSACTION;

SELECT id, amount
FROM orders
WHERE amount BETWEEN 100 AND 200
FOR UPDATE;

-- Other transactions may be blocked when inserting keys into locked gaps.
```

The actual locked range depends on the index chosen, range scan, boundary values, and execution plan. `REPEATABLE READ` does not mean every ordinary `SELECT` locks gaps; ordinary consistent reads use an MVCC snapshot. Gap/next-key locking applies specifically to locking reads, `UPDATE`, and `DELETE` over ranges.

### WITH CONSISTENT SNAPSHOT

If you need a read view created immediately when the transaction begins, use:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION WITH CONSISTENT SNAPSHOT;

SELECT COUNT(*) FROM orders;
SELECT SUM(total_amount) FROM orders;

COMMIT;
```

`WITH CONSISTENT SNAPSHOT` applies to `REPEATABLE READ`. It establishes a consistent snapshot immediately at transaction start rather than waiting for the first consistent read. The snapshot remains held for the transaction's lifetime; long-running transactions can retain undo history longer.

## 7. SERIALIZABLE

`SERIALIZABLE` requires concurrent transactions to yield results equivalent to some serial execution order. InnoDB strengthens protection by turning ordinary consistent reads into locking reads under appropriate transaction conditions.

In MySQL, when `autocommit` is disabled, ordinary `SELECT` statements in a `SERIALIZABLE` transaction are treated like `SELECT ... FOR SHARE` if no other locking clause is specified. When `autocommit=1`, each `SELECT` is its own transaction and can execute as a standalone consistent read. Therefore, the impact of `SERIALIZABLE` must be understood alongside transaction boundaries.

Example:

```sql
SET SESSION TRANSACTION ISOLATION LEVEL SERIALIZABLE;
SET autocommit = 0;

SELECT balance
FROM accounts
WHERE id = 10;

-- A SELECT inside a serializable transaction can acquire shared locks.
COMMIT;
```

Shared locks can block transactions trying to write the same row and can cause deadlocks if transactions acquire shared locks and later upgrade to exclusive locks in conflicting orders. `SERIALIZABLE` typically carries higher concurrency overhead; choose it only when business requirements demand that guarantee.

## 8. Indexes Determine Scan Paths and Lock Scope

InnoDB normally locks the index records that a statement must access to perform a locking read or write. Thus, the index selected by the optimizer directly impacts lock scope.

Suppose:

```sql
CREATE TABLE inventory (
    id BIGINT PRIMARY KEY,
    warehouse_id BIGINT NOT NULL,
    sku VARCHAR(50) NOT NULL,
    quantity INT NOT NULL,
    status VARCHAR(20) NOT NULL,
    KEY ix_inventory_wh_sku (warehouse_id, sku)
) ENGINE = InnoDB;
```

Query:

```sql
START TRANSACTION;

SELECT id, quantity
FROM inventory
WHERE warehouse_id = 5
  AND sku = 'SKU-100'
FOR UPDATE;
```

The index `(warehouse_id, sku)` matches the equality predicates. InnoDB can locate a narrow range in the secondary index and look up the clustered record. Without an index, if the engine performs a full table scan, many more records can be accessed and locked.

### Unsuitable Indexes Widen Scan Scope

Suppose only an index on `warehouse_id` exists:

```sql
KEY ix_inventory_wh (warehouse_id)
```

A query also filtering by `sku` may scan all entries belonging to warehouse 5 before filtering by SKU. If the warehouse holds hundreds of thousands of SKUs, a locking read may traverse many entries before reaching the target row.

A well-suited index does more than reduce query runtime. It can also shrink the number of scanned records, lock hold duration, and blocking probability.

## 9. Unique Lookups and Range Lookups Produce Different Locks

### Finding a Single Row via Full Unique Key

```sql
SELECT *
FROM users
WHERE email = 'an@example.test'
FOR UPDATE;
```

If `email` is a unique index and the query uses the entire unique key to find an existing row, InnoDB normally needs only a record lock on the found record, without a surrounding gap lock.

### Searching via Non-Unique Key or Range

```sql
SELECT *
FROM orders
WHERE status = 'PENDING'
FOR UPDATE;
```

If `status` is non-unique, the engine can scan multiple entries. Under `REPEATABLE READ`, matched records and adjacent intervals can be protected with next-key locks. Other transactions may be blocked when updating those rows or inserting into locked gaps.

An equality predicate does not automatically guarantee record-only locks. What matters is whether the condition uses a full unique index and whether a matching record exists. Searching on a prefix of a composite unique index or a non-unique condition may require range locking.

## 10. Secondary Indexes and the Clustered Index

In InnoDB, the clustered index is normally the PRIMARY KEY and its leaf pages store row data. Secondary indexes store indexed columns together with the primary key to locate clustered records.

When a locking read traverses a secondary index, InnoDB can place locks on both the secondary index entry and the corresponding record in the clustered index. A single logical row can therefore appear across multiple lock entries in `performance_schema.data_locks`.

Example:

```sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    email VARCHAR(200) NOT NULL,
    status VARCHAR(20) NOT NULL,
    KEY ix_users_status (status)
) ENGINE = InnoDB;

START TRANSACTION;

SELECT id
FROM users
WHERE status = 'ACTIVE'
FOR UPDATE;
```

If the optimizer uses `ix_users_status`, the engine finds rows via the secondary index and protects the corresponding clustered rows. If the range scan is wide, the lock footprint can include more entries than the final rows the application cares about.

## 11. UPDATE and DELETE Are Also Affected by Indexes

The `WHERE` clause of `UPDATE`/`DELETE` determines the lookup path. Lacking an appropriate index can force the engine to scan many records.

```sql
UPDATE orders
SET status = 'EXPIRED'
WHERE created_at < '2026-01-01'
  AND status = 'PENDING';
```

Without an index suited to the predicates, the engine may scan a large region. With locking statements, accessed records can be locked during execution. A statement that ultimately modifies only a handful of rows can still cause broader blocking than expected if the access path is not selective.

When a statement modifies a column belonging to a secondary index, InnoDB must also maintain both old and new index entries. For example, changing `status` alters entries in `(status, created_at)`. Unique-key and foreign-key checks can also acquire additional locks.

## 12. Combining Isolation Level and Indexes: Range Locking Example

Suppose the `orders` table has the index:

```sql
CREATE INDEX ix_orders_status_created
ON orders (status, created_at, id);
```

A query fetching pending orders within a time window:

```sql
SELECT id
FROM orders
WHERE status = 'PENDING'
  AND created_at >= '2026-11-01'
  AND created_at < '2026-11-08'
ORDER BY created_at, id
FOR UPDATE;
```

Under `REPEATABLE READ`, InnoDB can perform an index range scan and use next-key locks to protect records and gaps within the scanned range. Another transaction inserting a new order with `status='PENDING'` and `created_at` inside that range may have to wait.

Under `READ COMMITTED`, gap locking for ordinary searches/index scans is reduced/disabled, so inserting into the interval may not be blocked by this query's gap locks. However, row locks on matched rows still exist, and unique/foreign-key checks can still use gap locks.

If the index does not exist or the optimizer chooses a less selective index, the scan widens and the lock footprint changes. `LIMIT` or the count of returned rows is not enough to infer lock scope.

## 13. Autocommit Changes How Long Locks Are Held

Consider the same locking read:

```sql
SELECT id, balance
FROM accounts
WHERE id = 10
FOR UPDATE;
```

For the lock to persist through a subsequent read/write operation, the application needs an explicit transaction or appropriate autocommit settings. If each statement runs in its own autocommit transaction, the transaction ends when the statement finishes; the application cannot rely on the lock to protect the window between two statements.

Safe read-modify-write pattern:

```sql
START TRANSACTION;

SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

COMMIT;
```

The lock is held for the scope of the transaction, from the locking read until commit. Never call external services or wait for user input between the two statements while holding the transaction open.

Even with a single `UPDATE` under autocommit, InnoDB still acquires locks while executing the statement to ensure atomicity. Locks are released once the statement transaction commits. Autocommit does not mean writes skip locking; it simply shortens the transaction boundary.

## 14. Interaction Matrix Across the Three Factors

| Isolation Level | Index/Access Path | Autocommit/Transaction | Typical Outcome |
|---|---|---|---|
| `READ COMMITTED` | Unique equality lookup | Single autocommit statement | Fast lookup; DML row locks held only until end of the statement transaction. |
| `READ COMMITTED` | Range scan on non-unique index | Explicit transaction | Matched records can be locked; fewer ordinary gap locks than `REPEATABLE READ`; locks held until commit. |
| `REPEATABLE READ` | Range scan on non-unique index | Explicit transaction | Consistent reads use a repeatable snapshot; locking reads/range DML can use next-key locks held until commit. |
| `REPEATABLE READ` | Full scan due to missing index | Explicit transaction | Engine may scan and lock more records than needed; long transactions extend blocking duration. |
| `SERIALIZABLE` | Selective index | Autocommit off / explicit transaction | Plain SELECTs can become shared locking reads; read/write contention may increase. |
| Any level | Suitable index | `autocommit=0`, forgotten COMMIT | Idle transaction can still hold locks/snapshots and block other sessions. |

This table describes tendencies, not a replacement for execution plans and lock instrumentation. Statement type, unique predicates, gaps, foreign keys, triggers, and data state can still change outcomes.

## 15. Diagnostics: Checking Isolation, Autocommit, and Indexes

### Step 1: Confirm session configuration

```sql
SELECT
    @@session.transaction_isolation AS isolation_level,
    @@session.autocommit AS autocommit_mode,
    @@session.innodb_lock_wait_timeout AS innodb_lock_wait_timeout,
    @@session.lock_wait_timeout AS metadata_lock_wait_timeout;
```

Do not check only global settings. A connection pool may set different session isolation or autocommit modes when lending a connection.

### Step 2: Find open transactions

```sql
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS transaction_age_seconds,
    trx_state,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Cross-reference `connection_id` with:

```sql
SHOW FULL PROCESSLIST;
```

A `Sleep` connection with an open transaction can still hold locks. Trace which code path opened the transaction and whether any branch forgot to commit or roll back.

### Step 3: Inspect the execution plan

```sql
EXPLAIN FORMAT=JSON
SELECT id
FROM orders
WHERE status = 'PENDING'
  AND created_at >= '2026-11-01'
  AND created_at < '2026-11-08'
ORDER BY created_at, id
FOR UPDATE;
```

Observe `key`, `access_type`, `rows`, `filtered`, `used_key_parts`, `attached_condition`, and filesort indicators. The plan reflects optimizer estimates, not an exact inventory of runtime locks.

### Step 4: Inspect data locks

```sql
SELECT
    ENGINE_TRANSACTION_ID,
    THREAD_ID,
    OBJECT_SCHEMA,
    OBJECT_NAME,
    INDEX_NAME,
    LOCK_TYPE,
    LOCK_MODE,
    LOCK_STATUS,
    LOCK_DATA
FROM performance_schema.data_locks
WHERE OBJECT_SCHEMA = DATABASE()
  AND OBJECT_NAME = 'orders';
```

Check both secondary indexes and `PRIMARY`, record/gap/next-key modes, granted/waiting states, and relevant keys. Combine with:

```sql
SELECT *
FROM performance_schema.data_lock_waits;
```

to map waiting transactions to blocking transactions.

### Step 5: Identify metadata locks if DDL is blocked

```sql
SELECT
    OBJECT_SCHEMA,
    OBJECT_NAME,
    LOCK_TYPE,
    LOCK_DURATION,
    LOCK_STATUS,
    OWNER_THREAD_ID
FROM performance_schema.metadata_locks
WHERE OBJECT_SCHEMA = DATABASE()
  AND OBJECT_NAME = 'orders';
```

`data_locks` focuses on InnoDB data locks; DDL can be blocked by metadata locks. Inspect each type of wait in its corresponding source.

## 16. Testing Isolation Level and Autocommit Changes

You can use a small table in a test database to observe differences. Never run lock-holding experiments on production.

```sql
CREATE TABLE isolation_demo (
    id INT PRIMARY KEY,
    category INT NOT NULL,
    value INT NOT NULL,
    KEY ix_category_value (category, value)
) ENGINE = InnoDB;

INSERT INTO isolation_demo VALUES
(1, 10, 100),
(2, 10, 200),
(3, 10, 300),
(4, 20, 100);
```

### Testing READ COMMITTED vs. REPEATABLE READ Snapshots

Session A:

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT value FROM isolation_demo WHERE id = 1;
```

Session B:

```sql
UPDATE isolation_demo
SET value = 150
WHERE id = 1;
COMMIT;
```

Session A reads again:

```sql
SELECT value FROM isolation_demo WHERE id = 1;
COMMIT;
```

Under `REPEATABLE READ`, the second consistent read normally still sees the old snapshot. Repeat with `READ COMMITTED`; the second read can see the newly committed value.

### Testing Gap Locks with Range Locking Reads

Session A:

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT *
FROM isolation_demo
WHERE category = 10
  AND value BETWEEN 100 AND 250
FOR UPDATE;
```

Session B attempts to insert a row with a key inside the corresponding range:

```sql
INSERT INTO isolation_demo(id, category, value)
VALUES (5, 10, 180);
```

Observe whether Session B waits, then repeat with Session A using `READ COMMITTED`. Gap locking for ordinary searches/index scans differs between the two levels; exact outcomes also depend on indexes and how the optimizer executes the query.

### Testing Autocommit and Lock Duration

Session A:

```sql
SET autocommit = 0;

UPDATE isolation_demo
SET value = value + 1
WHERE id = 1;

-- Do not commit; keep the session open.
```

Session B:

```sql
UPDATE isolation_demo
SET value = value + 1
WHERE id = 1;
```

Session B must wait for the lock held by A. When A runs `COMMIT` or `ROLLBACK`, B proceeds. Repeat with a standalone `UPDATE` when `autocommit=1`; the write lock is held during statement execution and released once the statement transaction ends.

## 17. Common Design Mistakes

### Disabling autocommit in a connection pool without managing transactions

If the pool returns connections with `autocommit=0` and code forgets to commit/roll back, a transaction can span multiple requests or return to the pool in a dirty state. Ensure every connection checkout establishes clear transaction boundaries and resets state before returning to the pool.

### Holding transactions open while calling external services

A transaction that finishes reading/writing data and then makes an HTTP call before committing continues holding locks. If the external service slows down, blocking duration stretches with it. Limit transactions strictly to the database operations needing atomicity; use an outbox for events sent after commit.

### Inferring lock footprint solely from returned row count

`LIMIT 1` does not guarantee only one record is scanned or locked. If no suitable index exists or filter conditions are evaluated after scanning, the engine may visit many entries. Inspect the execution plan and `data_locks`.

### Changing isolation level as a cure-all for blocking

Switching to `READ COMMITTED` may reduce gap locking on some range scans, but it alters snapshot semantics and does not eliminate row locks, metadata locks, or long-running transactions. Diagnose the wait type before changing settings.

### Adding indexes without accounting for write overhead

Adding secondary indexes can make read queries more selective, yet INSERT/UPDATE/DELETE operations must maintain more index structures. Excessive indexes increase I/O, write cost, and conflict surface. Design based on workload and measurement.

## 18. How to Choose Configuration and Design Properly

1. Define visibility requirements: do statements need the same snapshot throughout the transaction, or can each read see fresh committed data?
2. Choose the isolation level matching those requirements; never pick one out of habit or as a knee-jerk reaction to a recent lock error.
3. Identify which statements require locking reads and use `FOR UPDATE`/`FOR SHARE` inside explicit transactions.
4. Design indexes around equality predicates, range predicates, and required ordering; verify access paths with `EXPLAIN`.
5. Evaluate unique lookups versus range/non-unique lookups to understand gap/next-key locking.
6. Keep transactions short and terminate every transaction with commit or rollback.
7. Verify the actual `autocommit` setting on sessions handed out by the connection pool.
8. Monitor `data_locks`, `data_lock_waits`, `innodb_trx`, and metadata locks when blocking occurs.
9. Test concurrency using multiple sessions against representative data.
10. After changing isolation, indexes, or autocommit, re-verify both business outcomes and lock footprint.

## 19. Self-Check

**Does autocommit determine which version a transaction sees?**

Autocommit primarily governs transaction boundaries. Isolation level governs visibility and concurrency rules inside a transaction. Still, transaction boundaries dictate how long a snapshot persists and whether it is reused across statements.

**Why can the same SELECT see different data under READ COMMITTED vs. REPEATABLE READ?**

READ COMMITTED normally creates a new read view for every consistent read. REPEATABLE READ normally reuses the read view created on the transaction's first read.

**Why can a suitable index reduce blocking?**

An index lets the engine pinpoint the target data region with fewer scanned entries. For locking reads or DML, a narrower scan typically reduces the number of involved records and gaps as well as lock hold times.

**Does REPEATABLE READ mean every SELECT locks rows?**

No. Ordinary SELECTs are consistent reads using an MVCC snapshot. Only locking reads and write operations use row/gap/next-key locking along the access path.

**Does READ COMMITTED eliminate all gap locks?**

No. Gap locking for ordinary searches/index scans is generally disabled, yet gap locks can still appear for foreign-key and duplicate-key checks.

**Can a Sleep connection hold locks?**

Yes. If a transaction was opened via `autocommit=0` or `START TRANSACTION` without committing or rolling back, the connection can sit idle while still holding acquired locks.

**Why doesn't LIMIT 1 guarantee only one row is locked?**

LIMIT restricts the number of returned rows. The scanned index, filter conditions, gap/next-key locking, and execution plan determine the actual access and lock scope.

When investigating InnoDB, connect three questions: **what data does the transaction see, what regions does the index cause the engine to scan and lock, and when does the transaction end**. Isolation level explains snapshots and locking rules; indexes explain access paths; autocommit explains transaction lifetimes. Only by examining all three can you explain why a query blocks another session or why identical SQL behaves differently across two environments.

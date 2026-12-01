# MySQL InnoDB: Record Locks, Gap Locks, and Next-Key Locks

MySQL InnoDB uses locks to coordinate transactions accessing indexes and data concurrently. Beyond locking a specific record, InnoDB can also lock the gap between index keys to prevent another transaction from inserting a new record into a range protected by the current transaction.

Three lock types must be distinguished:

- **Record lock:** locks an existing record in an index.
- **Gap lock:** locks the gap between index records, preventing other transactions from inserting new keys into that gap.
- **Next-key lock:** combines a record lock with the gap lock immediately preceding that record.

These mechanisms help InnoDB protect locking reads, UPDATEs, DELETEs, and range queries, especially at the REPEATABLE READ isolation level. Actual behavior depends on the isolation level, the index chosen by the optimizer, query predicates, and the MySQL version.

## 1. Locks in InnoDB Are Tied to Indexes

A common point of confusion is that InnoDB does not simply lock an abstract physical row independently of indexes. **An InnoDB record lock locks a record within an index.**

If a table has a clustered index, row data is organized according to that index. Normally, the primary key is the clustered index. If no primary key is declared, InnoDB chooses an appropriate unique index or creates a hidden clustered index.

Example:

~~~sql
CREATE TABLE employees (
    employee_id BIGINT NOT NULL,
    department_id BIGINT NOT NULL,
    salary DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (employee_id),
    KEY idx_department (department_id)
) ENGINE = InnoDB;
~~~

The table has:

- A clustered index on employee_id.
- A secondary index on department_id.

When a query uses a secondary index, InnoDB can locate entries in the secondary index and then access the clustered index to retrieve the remaining columns. For locking statements, the engine can place locks on the accessed secondary index entries as well as the corresponding clustered index records.

Consequently, a single logical row can involve multiple index records. This is why lock waits or deadlocks sometimes reference an index not explicitly mentioned in the SQL statement.

The index chosen in the execution plan also affects lock scope. If a query must scan more entries than necessary, it may process and lock a wider index range.

## 2. Record Locks: Locking an Index Record

A record lock is a lock on an existing index record. It prevents other transactions from performing conflicting operations on that record until the lock is released.

Suppose we have a table:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT NOT NULL,
    balance DECIMAL(12, 2) NOT NULL,
    PRIMARY KEY (account_id)
) ENGINE = InnoDB;

INSERT INTO accounts (account_id, balance)
VALUES
    (10, 1000000),
    (20, 2000000),
    (30, 3000000);
~~~

Transaction T1 locks account 20:

~~~sql
START TRANSACTION;

SELECT account_id, balance
FROM accounts
WHERE account_id = 20
FOR UPDATE;
~~~

Because account_id is the primary key and the search condition is an equality comparison across the entire unique key, InnoDB can use a record lock on the index record corresponding to account 20.

Transaction T2 can still operate on account 10 if there is no other conflict:

~~~sql
START TRANSACTION;

UPDATE accounts
SET balance = balance - 100000
WHERE account_id = 10;
~~~

However, if T2 attempts to update account 20:

~~~sql
UPDATE accounts
SET balance = balance - 50000
WHERE account_id = 20;
~~~

T2 may have to wait for T1 to release the lock.

Execution flow:

~~~text
T1                                  T2
|                                   |
|-- SELECT account 20 FOR UPDATE   |
|-- Acquire record lock on key 20  |
|                                   |
|                                   |-- UPDATE account 20
|                                   |-- Wait for lock
|                                   |
|-- COMMIT                          |
|-- Release lock                    |
|                                   |-- UPDATE proceeds
|                                   |-- COMMIT
~~~

Record locks are appropriate when a transaction needs to protect an existing record. For example:

- Updating an account balance.
- Transitioning an order status.
- Editing product details.
- Locking a record to check and then update within the same transaction.

### Record Locks Do Not Mean Every SELECT Locks Rows

An ordinary SELECT in InnoDB is normally a **consistent read** using MVCC. It reads the version matching its snapshot without placing shared record locks on every row read.

To request locks explicitly, the application uses a locking read:

~~~sql
SELECT *
FROM accounts
WHERE account_id = 20
FOR UPDATE;
~~~

Or:

~~~sql
SELECT *
FROM accounts
WHERE account_id = 20
FOR SHARE;
~~~

FOR UPDATE requests a lock for updating; FOR SHARE requests a shared lock. Specific lock modes and compatibility depend on the engine.

## 3. Gap Locks: Locking the Space Between Index Records

A gap lock protects an interval between index records. It does not lock an existing record; rather, it prevents other transactions from inserting new keys into that interval.

Suppose an index has the values:

~~~text
10        20        30
|---------|---------|
  gap       gap
~~~

You can visualize the intervals as:

~~~text
(-infinity, 10)
(10, 20)
(20, 30)
(30, +infinity)
~~~

If a transaction holds a gap lock on (10, 20), another transaction cannot INSERT a key whose value falls inside this interval, such as 15, while the lock remains active.

Table creation example:

~~~sql
CREATE TABLE measurements (
    measurement_id BIGINT NOT NULL,
    score INT NOT NULL,
    PRIMARY KEY (measurement_id),
    KEY idx_score (score)
) ENGINE = InnoDB;

INSERT INTO measurements (measurement_id, score)
VALUES
    (1, 10),
    (2, 20),
    (3, 30);
~~~

Under REPEATABLE READ, a locking read over an index range can acquire next-key/gap locks across scanned entries:

~~~sql
-- Transaction T1
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT *
FROM measurements
WHERE score > 10
  AND score < 20
FOR UPDATE;
~~~

Depending on the predicates and execution plan, InnoDB can protect the corresponding gap on index idx_score. Another transaction inserting score = 15 may have to wait:

~~~sql
-- Transaction T2
START TRANSACTION;

INSERT INTO measurements (measurement_id, score)
VALUES (4, 15);
~~~

If the INSERT must enter a locked gap, T2 must wait until T1 finishes or releases the lock.

### Gap Locks Protect Empty Space, Not Existing Rows

Here is the core distinction:

- A record lock locks an existing index record.
- A gap lock prevents inserting a new index record into an interval.
- A gap lock is not a mechanism for locking the contents of an existing row.

Gap locks help prevent phantom inserts in queries and isolation levels that require range protection. They are especially important when a transaction reads a dataset under a range predicate and must ensure no new rows appear in that range before the transaction ends.

### Gap Locks Can Exist Where No Rows Exist

Suppose an index contains keys 10 and 20. A query searching for values between those two keys may return zero rows:

~~~sql
SELECT *
FROM measurements
WHERE score > 10
  AND score < 20
FOR UPDATE;
~~~

Even with an empty result, a locking read under REPEATABLE READ can still protect the corresponding gap so another transaction cannot insert a value that changes a subsequent read's result.

This is a crucial point when troubleshooting: an application may see a SELECT return 0 rows, yet another transaction still gets blocked when trying to INSERT into that range.

The exact gap scope depends on the index used and how InnoDB executes the range scan. Never deduce lock scope solely from the WHERE clause without checking the execution plan.

## 4. Next-Key Locks: Combining Record Locks and Gap Locks

A next-key lock is the combination:

\[
\text{Next-key lock} = \text{Record lock} + \text{Gap lock before the record}
\]

In other words, it locks an index record and the gap immediately preceding that record.

With an index:

~~~text
10        20        30
|---------|---------|
~~~

A next-key lock on record 20 can be pictured as the half-open interval (10, 20]. It includes:

- Gap (10, 20).
- The record with key 20.

The square bracket on the right indicates that record 20 is part of the locked scope. This is a conceptual model; the actual lock scope depends on query predicates and the entries scanned by the execution plan.

A next-key lock serves two purposes together:

1. Protecting the existing record against conflicting writes.
2. Protecting the gap before the record against phantom INSERTs in that interval.

In InnoDB, next-key locking is a key mechanism for executing locking reads and write operations under REPEATABLE READ.

### Range Query Example

Suppose a query searches for employees with salaries in a range:

~~~sql
START TRANSACTION;

SELECT employee_id, salary
FROM employees
WHERE salary >= 5000000
  AND salary < 10000000
FOR UPDATE;
~~~

If there is an index on salary, InnoDB can scan an index region and place next-key locks on the relevant records. Gaps inside the protected range can also prevent other transactions from inserting a new salary in that interval.

For example, T2 attempts to insert an employee with salary = 7000000:

~~~sql
INSERT INTO employees (employee_id, department_id, salary)
VALUES (100, 5, 7000000);
~~~

T2 may have to wait for T1 to commit or roll back if the target index position falls inside a locked gap.

### The Supremum Pseudo-Record

In InnoDB, next-key locking also uses a pseudo-record named **supremum** to represent the upper end of the index, beyond the largest existing key.

Example:

~~~text
10        20        30        supremum
|---------|---------|------------->
~~~

The gap before supremum represents the interval from the highest key to positive infinity. When a range scan reaches the end of the index, a lock on supremum can protect this trailing interval.

Supremum is not an actual data row in the table. It is a sentinel element in the index structure used to represent the upper boundary.

## 5. Comparing the Three Lock Types

| Characteristic | Record Lock | Gap Lock | Next-Key Lock |
|---|---|---|---|
| Target | Existing index record | Space between index records | Index record and the gap preceding it |
| Blocks UPDATE on record | Yes, if conflicting | Does not directly lock existing records | Yes |
| Blocks INSERT into gap | Not via record lock alone | Yes | Yes, within the protected gap |
| Phantom protection | Insufficient if locking only records | Can protect gap ranges | Can protect both records and gaps |
| Common occurrence | Unique equality lookup on an existing record | Range locking and certain key-check cases | Locking reads/UPDATE/DELETE under REPEATABLE READ |
| Index-dependent | Yes | Yes | Yes |

A single SQL statement can acquire multiple locks of different types across multiple indexes. Never map a SELECT FOR UPDATE statement to only a single lock type.

## 6. Why Does InnoDB Need Gap Locks and Next-Key Locks?

If the database locked only existing records, another transaction could still insert a new record into the middle of a range the current transaction is reading.

Suppose T1 reads orders with status = 'PENDING' and must ensure no new orders appear in that key range until the transaction ends.

If T1 locked only existing rows, T2 could insert a new order with status = 'PENDING'. When T1 reads again, it could see an extra row. That is a phantom row.

Gap locks and next-key locks allow InnoDB to protect entire index key intervals, preventing new keys from being inserted into the protected range.

### Phantom Insert Example

~~~text
Initially:
The status index contains keys:
CANCELLED, PAID

T1:
SELECT ... WHERE status = 'PENDING' FOR UPDATE
Result: 0 rows

T2:
INSERT a row with status = 'PENDING'

If the gap is not protected:
    T1 reading again may see a new row.

If the gap is protected:
    T2's INSERT must wait.
~~~

This example illustrates the goal of range locking. Actual locks still depend on indexes, predicates, and isolation level. If status lacks a suitable index, InnoDB's scan and lock scope can be far broader than the logical range intended by the application.

## 7. Unique Indexes and Searching by Full Unique Key

InnoDB can use a record lock instead of a next-key lock in an important special case: a query searching via an equality comparison across an entire unique index that finds a matching record.

Example:

~~~sql
SELECT *
FROM accounts
WHERE account_id = 20
FOR UPDATE;
~~~

Because account_id is the primary key and the query looks up a single existing value, InnoDB only needs to lock the matching record for this unique lookup; it does not need to lock the preceding gap to guard a range scan.

Conversely, a range query:

~~~sql
SELECT *
FROM accounts
WHERE account_id >= 20
  AND account_id < 30
FOR UPDATE;
~~~

may require next-key locks because the transaction is protecting a range.

Important details to note:

- All columns of the unique key must be specified.
- If only a prefix of a composite unique index is used, the query is no longer a full unique equality lookup.
- If a range condition is used, next-key/gap locking can be applied.
- If the query finds no matching record, protection scope depends on the isolation level and search method; do not generalize the unique-lookup exception to cases returning 0 rows.

Composite unique key example:

~~~sql
CREATE TABLE reservations (
    room_id BIGINT NOT NULL,
    reservation_date DATE NOT NULL,
    status VARCHAR(20) NOT NULL,
    UNIQUE KEY uq_room_date (room_id, reservation_date)
) ENGINE = InnoDB;
~~~

An equality query on both room_id and reservation_date can use a unique lookup. A query filtering only room_id or filtering a range of reservation_date has a different access scope and may require gap/next-key locks.

## 8. Insert Intention Locks and Their Relationship with Gap Locks

When inserting a new index record, InnoDB typically uses an **insert intention lock** on the gap where the new record will be placed.

An insert intention lock is a gap-related lock indicating a transaction's intent to insert at a specific position within a gap. It allows different transactions to insert keys into different positions within the same gap without necessarily waiting for each other.

For example, an index has keys 10 and 20:

~~~text
10 ---------------------- 20
       ^           ^
     insert 14   insert 17
~~~

Two transactions inserting 14 and 17 can proceed concurrently because their insertion positions differ and do not conflict with each other.

However, if another transaction already holds a gap lock on (10,20), the insert intention lock of a transaction attempting to insert into that gap may have to wait.

### Example of an INSERT Blocked by a Gap Lock

~~~sql
-- Transaction T1
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT *
FROM measurements
WHERE score > 10
  AND score < 20
FOR UPDATE;
~~~

While T1 remains open:

~~~sql
-- Transaction T2
START TRANSACTION;

INSERT INTO measurements (measurement_id, score)
VALUES (4, 15);
~~~

T2 may have to wait because score = 15 falls within the gap protected by T1.

### Gap Locks Can Be Compatible with Other Gap Locks

A detail that often surprises engineers: pure gap locks are **purely inhibitive**, meaning their purpose is to block INSERTs into the gap. Gap locks held by multiple transactions can coexist, even when displayed lock modes show shared or exclusive flags.

This differs from standard intuition about shared/exclusive record locks. Never use the S/X compatibility matrix for record locks to directly infer all gap lock interactions.

Conflicts arise when a transaction needs to insert into a gap protected by a gap lock. An insert intention lock may have to wait on an existing gap lock.

## 9. How Can Gap Locks Lead to Deadlocks?

Because gap locks can coexist across multiple transactions, a deadlock can occur when two transactions both lock a gap and then both attempt to INSERT.

Conceptual example:

~~~text
T1                                      T2
----------------------------------      ----------------------------------
BEGIN                                   BEGIN
Acquire gap lock on the same gap        Acquire gap lock on the same gap

INSERT key 15                           INSERT key 17
Needs insert intention lock             Needs insert intention lock
Waits on T2's gap lock                  Waits on T1's gap lock

T1 waits for T2                         T2 waits for T1
                 DEADLOCK
~~~

The database detects the wait cycle and selects one transaction as the victim. The remaining transaction can proceed once the locks are released.

This is one reason never to assume gap locks only block INSERTs without causing deadlocks. Transactions that protect a range and then transition to INSERTing can form a wait cycle.

Ways to reduce risk:

- Avoid holding transactions open for long while waiting on other work.
- Design consistent access and insertion ordering.
- Identify which indexes/ranges locking statements protect.
- Use unique constraints to enforce uniqueness rather than checking and inserting manually when appropriate.
- Handle deadlocks with bounded full-transaction retries.
- Choose an isolation level and locking strategy matching actual phantom-protection needs.

## 10. How Isolation Levels Affect Gap and Next-Key Locks

InnoDB defaults to REPEATABLE READ in many MySQL configurations. Gap locks and next-key locks play a major role at this level to prevent phantom inserts in locking reads and range writes.

### REPEATABLE READ

Under REPEATABLE READ:

- Ordinary SELECTs are normally consistent reads using an MVCC snapshot.
- SELECT ... FOR UPDATE and SELECT ... FOR SHARE are locking/current reads.
- Range locking reads and UPDATE/DELETE statements can use next-key locks.
- Gap locks protect index intervals and prevent phantom inserts within the relevant range.

Example:

~~~sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT *
FROM measurements
WHERE score BETWEEN 10 AND 20
FOR UPDATE;

-- Other transactions may be blocked when inserting
-- index keys into the protected gap.

COMMIT;
~~~

### READ COMMITTED

Under READ COMMITTED:

- Each consistent read generally acquires a fresh statement-level snapshot.
- Gap locking for ordinary searches/index scans is generally disabled.
- Record locks are still used to protect rows being updated or locked.
- Gap locks can still be used in special cases, such as foreign-key checks and duplicate-key checks.

With reduced gap locking, INSERTs into gaps experience fewer blocks. In return, phantom rows can appear between statements in the same transaction under that isolation level's semantics.

### Comparison Table

| Aspect | REPEATABLE READ | READ COMMITTED |
|---|---|---|
| Consistent read | Snapshot typically stable across transaction | Fresh snapshot per statement |
| Record lock for writes | Yes | Yes |
| Gap lock for normal range scans | Can be used | Generally disabled |
| Next-key lock | Widely used for range protection | Used less often in normal searches |
| Phantom inserts | Prevented within appropriate locking scopes | Can occur between statements |
| Gap lock for FK/duplicate checks | Yes | Still possible |

Do not interpret this table to mean every query at REPEATABLE READ takes next-key locks or every query at READ COMMITTED takes only record locks. Query type, indexes, constraints, and actual access paths still determine specific locks.

READ UNCOMMITTED and other cases have their own semantics. Consult the documentation for your deployed MySQL version if the application relies on specific locking behaviors.

## 11. Consistent Reads and Locking Reads Are Not the Same

A major source of confusion is assuming every SELECT takes record/gap/next-key locks.

In InnoDB:

A **consistent read** is an ordinary SELECT using MVCC. It reads the data version matching its snapshot and normally does not place row locks on read rows.

Example:

~~~sql
START TRANSACTION;

SELECT *
FROM measurements
WHERE score BETWEEN 10 AND 20;

COMMIT;
~~~

A **locking read** is a SELECT requesting locks:

~~~sql
START TRANSACTION;

SELECT *
FROM measurements
WHERE score BETWEEN 10 AND 20
FOR UPDATE;

COMMIT;
~~~

Or a shared lock:

~~~sql
START TRANSACTION;

SELECT *
FROM measurements
WHERE score BETWEEN 10 AND 20
FOR SHARE;

COMMIT;
~~~

Locking reads are typically current reads: they operate on current data per engine rules and acquire appropriate locks. Consistent reads, meanwhile, read from a snapshot and do not hold record locks in the same way.

Points to remember:

- FOR UPDATE is typically used when the transaction intends to modify data.
- FOR SHARE is used when reading while retaining shared access over data.
- Locking reads must sit inside a transaction if locks must persist across statements.
- When autocommit = 1, a single statement's transaction ends as soon as the statement completes, releasing locks immediately afterward.
- Locking reads do not automatically enforce every business invariant if the query does not lock the proper scope.

## 12. UPDATE and DELETE Can Also Acquire Next-Key Locks

Gap and next-key locks do not appear only with SELECT FOR UPDATE. UPDATE and DELETE statements can also lock the index records and ranges they access.

Example:

~~~sql
UPDATE measurements
SET score = score + 1
WHERE score >= 10
  AND score < 20;
~~~

InnoDB must locate matching records and lock the resources needed for the update. When using a range scan under REPEATABLE READ, next-key locks can be applied across the scanned index region.

Similarly:

~~~sql
DELETE FROM measurements
WHERE score >= 10
  AND score < 20;
~~~

The DELETE statement protects the deleted records and may lock the associated range.

A query with a broad WHERE condition or lacking a suitable index can force the engine to scan far more records than expected. This increases lock counts, lock waits, and deadlocks.

Do not estimate lock footprint solely by counting modified rows. Inspect the scanned index and active isolation level.

## 13. Indexes Directly Determine Lock Scope

InnoDB locks index records and gaps associated with the access path. Therefore, indexes are an essential part of concurrency design.

Example:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
  AND status = 'PENDING'
FOR UPDATE;
~~~

If the table has the index:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
~~~

The optimizer can narrow the locked region by both customer_id and status.

If only an index on customer_id exists, the engine may have to read many entries for that customer and filter status afterward.

Without a suitable index, the engine may scan a large portion or all of the clustered index. For locking statements, the number of accessed and locked records can rise dramatically.

That can cause:

- More transactions waiting.
- Blocked INSERTs due to wide gap locks.
- Longer lock hold times.
- Higher deadlock probability.
- Higher lock management overhead.

### Composite Indexes and Column Order

Composite indexes should reflect critical filter conditions:

~~~sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at);
~~~

For the query:

~~~sql
SELECT *
FROM orders
WHERE customer_id = 42
  AND status = 'PENDING'
  AND created_at >= '2026-01-01'
FOR UPDATE;
~~~

The index helps narrow the scan scope compared to a single-column index.

Column order affects how effectively a B-tree index is used. Equality columns are commonly placed before range columns, though choices should depend on workload, cardinality, and other queries.

Do not create indexes solely to reduce locks without accounting for write overhead. Every additional index must be maintained on INSERT, UPDATE, and DELETE.

## 14. Locking Reads Finding Zero Rows Still Require Range Analysis

A surprising case is when a query returns 0 rows yet another transaction still gets blocked on INSERT.

For instance, an application checks for a non-existent reservation code:

~~~sql
START TRANSACTION;

SELECT *
FROM reservations
WHERE reservation_code = 'R-2026-100'
FOR UPDATE;
~~~

If no matching record exists, the application might assume nothing is locked. Yet under REPEATABLE READ, depending on indexes and search method, InnoDB can place a gap lock to protect the spot where the new key could be inserted.

Another transaction attempts:

~~~sql
INSERT INTO reservations (reservation_code, room_id)
VALUES ('R-2026-100', 10);
~~~

The INSERT may have to wait.

This helps when the application genuinely needs to guard an empty slot, yet it can also cause unwanted contention if code simply checks existence before inserting.

If the goal is guaranteeing unique reservation_code values, declare a UNIQUE constraint:

~~~sql
ALTER TABLE reservations
ADD CONSTRAINT uq_reservation_code
UNIQUE (reservation_code);
~~~

Then perform the INSERT and handle duplicate-key errors per business rules. Constraints provide reliable uniqueness protection under concurrency.

## 15. Booking Example and Time-Range Protection

Suppose a room booking system has the table:

~~~sql
CREATE TABLE room_bookings (
    booking_id BIGINT NOT NULL,
    room_id BIGINT NOT NULL,
    start_at DATETIME NOT NULL,
    end_at DATETIME NOT NULL,
    PRIMARY KEY (booking_id),
    KEY idx_room_start (room_id, start_at)
) ENGINE = InnoDB;
~~~

The application checks whether room 10 has any booking overlapping the requested interval:

~~~sql
START TRANSACTION;

SELECT booking_id, start_at, end_at
FROM room_bookings
WHERE room_id = 10
  AND start_at < '2026-11-15 11:00:00'
  AND end_at > '2026-11-15 10:00:00'
FOR UPDATE;

-- If no conflicting booking exists, insert a new booking.

COMMIT;
~~~

The query can use the index on (room_id, start_at) to locate candidate bookings. However, enforcing non-overlapping time intervals is not as simple as locking only the rows found.

If no overlapping rows exist yet, two transactions can both see an empty result and both INSERT two overlapping bookings. Gap locks only protect the index range actually scanned by the engine; an overlap condition spans two time columns and is not necessarily represented completely by a contiguous range on one index.

Design options to consider:

- Lock a guard row keyed by room_id before checking and creating bookings.
- Use a representative resource per room/date/slot to serialize bookings.
- Model fixed time slots with a unique constraint on room_id and slot.
- Use an appropriate isolation level and indexes after verifying behavior on InnoDB.
- Validate with concurrency tests to guarantee two overlapping bookings cannot both commit.

This example illustrates that gap/next-key locks protect index ranges, but do not automatically express every complex business invariant.

## 16. Observing Locks in MySQL

When a transaction waits, determine:

- Which transaction holds the lock.
- Which transaction requests the lock.
- Which table and index are involved.
- The lock type and lock mode.
- Which record or index gap is locked.
- The SQL statement and transaction age.
- The isolation level and execution plan.

### 16.1. performance_schema.data_locks

MySQL 8 exposes lock information in performance_schema.data_locks.

Example:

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

Useful columns:

- OBJECT_NAME: table involved.
- INDEX_NAME: index being locked.
- LOCK_TYPE: locked object category, such as TABLE or RECORD.
- LOCK_MODE: displayed mode, which may contain indicators like X, S, GAP, REC_NOT_GAP, or INSERT_INTENTION.
- LOCK_STATUS: GRANTED or WAITING.
- LOCK_DATA: key data if the engine can supply it.

Examples of interpretation:

| Displayed Lock Mode | General Meaning |
|---|---|
| X,REC_NOT_GAP | Exclusive record lock, without locking the gap before the record |
| S,REC_NOT_GAP | Shared record lock, without locking the gap before the record |
| X,GAP | Gap lock as displayed by InnoDB |
| S,GAP | Shared gap lock as displayed by InnoDB |
| X | Can be a next-key lock or record mode depending on context |
| X,GAP,INSERT_INTENTION | Insert intention lock on a gap |

Displayed names and details can vary across versions. Combine LOCK_MODE, INDEX_NAME, LOCK_DATA, and running transactions to interpret accurately.

### 16.2. performance_schema.data_lock_waits

Join data_lock_waits with data_locks to map waiting transactions to blocking transactions:

~~~sql
SELECT
    w.REQUESTING_ENGINE_TRANSACTION_ID AS waiting_trx,
    req.OBJECT_SCHEMA AS waiting_schema,
    req.OBJECT_NAME AS waiting_table,
    req.INDEX_NAME AS waiting_index,
    req.LOCK_MODE AS waiting_lock_mode,
    w.BLOCKING_ENGINE_TRANSACTION_ID AS blocking_trx,
    blk.LOCK_MODE AS blocking_lock_mode,
    blk.LOCK_DATA AS blocking_lock_data
FROM performance_schema.data_lock_waits AS w
JOIN performance_schema.data_locks AS req
  ON req.ENGINE = w.ENGINE
 AND req.ENGINE_LOCK_ID = w.REQUESTING_ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blk
  ON blk.ENGINE = w.ENGINE
 AND blk.ENGINE_LOCK_ID = w.BLOCKING_ENGINE_LOCK_ID;
~~~

This query links lock requests to the locks blocking them. Verify exact table and column structure against your specific MySQL version.

### 16.3. SHOW ENGINE INNODB STATUS

The command:

~~~sql
SHOW ENGINE INNODB STATUS;
~~~

reports InnoDB engine status, including the TRANSACTIONS and LATEST DETECTED DEADLOCK sections.

The deadlock section typically shows:

- Transactions involved in the deadlock.
- Related SQL statements.
- Locks held.
- Locks waited for.
- The transaction chosen as the victim.

This is a key source for investigating InnoDB deadlocks. For continuous monitoring, use Performance Schema and monitoring tools rather than relying only on point-in-time snapshots.

## 17. Reading Execution Plans to Understand Lock Footprint

Because locks attach to index records and gaps, the execution plan matters greatly.

Use EXPLAIN:

~~~sql
EXPLAIN
SELECT *
FROM measurements
WHERE score >= 10
  AND score < 20
FOR UPDATE;
~~~

Inspect:

- key: the index chosen by the optimizer.
- type: access type, such as range, ref, or ALL.
- rows: estimated rows to examine.
- Extra: additional execution details.

If the query uses idx_score with a range scan, the accessed index region can be relatively narrow. If the optimizer picks a full table scan, the query may read more records and widen the locked range.

On supported MySQL versions, you can use:

~~~sql
EXPLAIN ANALYZE
SELECT *
FROM measurements
WHERE score >= 10
  AND score < 20;
~~~

EXPLAIN ANALYZE actually executes the SELECT query to collect runtime metrics. For locking reads or queries with side effects, test in a safe environment and understand the transaction context first.

Never judge lock footprint solely from estimated rows. Combine the actual plan, data_locks, data_lock_waits, and the isolation level.

## 18. How to Reduce Gap Locks and Lock Contention

There are several ways to shrink unnecessary lock scopes.

### 18.1. Add Appropriate Indexes

If queries frequently filter by customer_id and status:

~~~sql
CREATE INDEX idx_orders_customer_status
ON orders (customer_id, status);
~~~

The index narrows range scans, reducing how many records the engine must access.

### 18.2. Keep Transactions Short

Locks are normally held until COMMIT or ROLLBACK. Avoid keeping transactions open while:

- Calling HTTP APIs.
- Sending emails.
- Waiting for user confirmation.
- Processing large files.
- Running computations that do not require lock protection.

### 18.3. Choose the Right Isolation Level

If the application does not need gap-lock phantom protection for every query, consider READ COMMITTED. However, understand the impact on consistency and queries that rely on snapshots.

Never lower the isolation level just to reduce blocking without verifying the business invariants that must hold.

### 18.4. Use Unique Constraints Instead of Check-Then-Insert

For example, protecting reservation codes:

~~~sql
CREATE UNIQUE INDEX uq_reservation_code
ON reservations (reservation_code);
~~~

The application performs INSERT directly and handles duplicate-key errors instead of running a SELECT check followed by INSERT. A unique index enforces uniqueness even when many requests race concurrently.

### 18.5. Use Conditional UPDATEs

For inventory:

~~~sql
UPDATE inventory
SET available_quantity = available_quantity - 1
WHERE product_id = 42
  AND available_quantity > 0;
~~~

Inspect affected rows to determine whether a unit was reserved. An atomic UPDATE eliminates the gap between reading and writing.

### 18.6. Consider NOWAIT and SKIP LOCKED

MySQL 8 supports locking-read options:

~~~sql
SELECT *
FROM jobs
WHERE status = 'READY'
ORDER BY job_id
LIMIT 10
FOR UPDATE SKIP LOCKED;
~~~

SKIP LOCKED skips records currently locked by other transactions, fitting multi-worker job queues backed by a database table.

NOWAIT causes the query to fail immediately if the lock cannot be acquired right away:

~~~sql
SELECT *
FROM accounts
WHERE account_id = 20
FOR UPDATE NOWAIT;
~~~

These options alter waiting behavior; they do not eliminate the underlying contention. SKIP LOCKED can also return an incomplete view compared to normal queries, so restrict it to workloads like job queues or task distribution where those semantics fit.

## 19. Common Misconceptions

**"A record lock locks a physical row independently of indexes."**

No. InnoDB locks index records. A single row can involve both the clustered index and secondary indexes.

**"A gap lock locks records lying inside the interval."**

No. A gap lock protects empty space to prevent inserts into that interval. Record locks are what lock existing index records.

**"A next-key lock is just a record lock."**

No. A next-key lock includes both the record and the gap immediately preceding that record.

**"Every ordinary SELECT acquires record locks."**

No. Consistent-read SELECTs normally use MVCC and do not place shared row locks on read rows. Only locking reads such as FOR UPDATE or FOR SHARE request explicit locks.

**"SELECT FOR UPDATE locks only the returned rows."**

You cannot always assume that. InnoDB can lock scanned index records and surrounding gaps depending on isolation level, indexes, and execution plan. A query returning few rows can still produce a large lock footprint.

**"Gap locks exist only under REPEATABLE READ."**

Not entirely. Gap locking for ordinary searches/index scans is usually disabled under READ COMMITTED, yet gap locks can still appear in cases such as foreign-key and duplicate-key checks.

**"Finding zero rows means zero locks."**

Not necessarily. A locking range search can still protect a gap even when returning no records.

**"Adding an index eliminates all deadlocks."**

No. Appropriate indexes can narrow scan ranges, yet deadlocks can still happen due to lock acquisition ordering, multiple indexes, foreign keys, or transactions updating the same resources.

## 20. Troubleshooting Workflow for InnoDB Lock Waits

When an INSERT, UPDATE, or SELECT FOR UPDATE waits, follow these steps:

1. Identify the waiting transaction and the blocking transaction.
2. Inspect the table, index, lock mode, and lock data via Performance Schema.
3. Check the isolation levels of the involved transactions.
4. Capture the SQL statements along with actual parameters.
5. Run EXPLAIN to inspect the chosen index and range scan.
6. Check whether gap locks, next-key locks, or insert intention locks are involved.
7. Check whether transactions stay open too long or perform external I/O.
8. Inspect deadlock reports if a wait cycle occurred.
9. Evaluate indexes, predicates, and opportunities for unique lookups.
10. Test query or isolation adjustments in a test environment and re-measure lock waits.

When reading data_locks, pay close attention to INDEX_NAME and LOCK_MODE. Looking only at the table name is not enough to tell whether a transaction holds a record lock or a gap lock. With secondary indexes, check both the secondary index entry and the associated clustered record.

## Conclusion

Record locks, gap locks, and next-key locks are three foundational concepts in MySQL InnoDB locking. Record locks protect existing index records. Gap locks protect intervals so other transactions cannot insert new keys into that region. Next-key locks combine a record lock with the preceding gap lock, allowing InnoDB to protect read ranges and prevent phantom inserts when needed.

Under REPEATABLE READ, next-key locking plays a central role for locking reads and range writes. Under READ COMMITTED, gap locking for ordinary searches is reduced, though exceptions remain for foreign-key and duplicate-key checks. Consistent reads using MVCC behave differently from locking reads.

When investigating blocking, identify the actual index scanned, the isolation level, the lock types, and the transactions holding resources. Proper indexes, short transactions, unique constraints, and conditional UPDATEs reduce contention. Always verify with execution plans, Performance Schema, and deadlock reports rather than guessing from SQL text or returned row counts alone.

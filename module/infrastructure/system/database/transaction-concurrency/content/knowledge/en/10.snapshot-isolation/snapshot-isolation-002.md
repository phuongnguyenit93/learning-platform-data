# Write-Write Conflicts and DBMS-Dependent Handling Policies

MVCC (Multi-Version Concurrency Control) allows a transaction to read a version matching its snapshot while another transaction is updating data. However, when two transactions modify the same row, the DBMS must still decide who gets to write, whether the other transaction must wait or be aborted, and whether the update condition is re-evaluated against the new version.

There is no single identical concurrent write policy across all database management systems. PostgreSQL, MySQL InnoDB, SQL Server, and Oracle all use data versions and locks in different ways. Even the same isolation level name such as REPEATABLE READ does not guarantee the same behavior across DBMSs.

The key point to grasp is: **the snapshot determines which version a transaction sees when reading; the write conflict policy determines what happens when a transaction wants to update a row already modified by another transaction.**

## 1. What Is a Write-Write Conflict?

A write-write conflict occurs when two transactions simultaneously attempt to modify the same row or data resource in a way that cannot be applied independently. For example, two transactions both update the balance of account id 1.

Suppose initially:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 100.00);
~~~

Transaction A wants to add 10, and transaction B wants to add 20. Both read balance 100 before writing:

| Time | Transaction A | Transaction B |
|---|---|---|
| 1 | Reads balance = 100 | |
| 2 | | Reads balance = 100 |
| 3 | Computes result 110 | Computes result 120 |
| 4 | Writes balance = 110 | |
| 5 | Commit | |
| 6 | | Attempts to write balance = 120 |
| 7 | | Commits or receives an error, depending on DBMS and isolation level |

At the moment B wants to write, the row may already have been changed by A. The DBMS must handle this situation according to its policy. Two common outcomes are that B waits and then proceeds to write, or B is aborted because the version B relied on is stale.

Three related issues must be distinguished:

- **Write-write conflict**: two transactions contend for the right to update the same row.
- **Lost update**: an update is overwritten by a value computed from stale data, causing the earlier change to disappear.
- **Write skew**: two transactions read the same dataset but update different rows; each write operation does not touch the same row, yet the combined result violates a business rule.

A write-write conflict is a situation the DBMS must coordinate. A lost update is an erroneous outcome that can occur if the application's read-and-write pattern fails to preserve update intent. Write skew is a different problem: locking or checking conflicts on the same row alone may not be enough to prevent it.

## 2. Two Common Handling Policies

When a transaction attempts to write a row already modified by another transaction, two groups of policies are commonly seen.

### Policy 1: Wait for the Preceding Transaction, Then Continue on the New Version

The DBMS uses write locks to ensure only one transaction holds conflicting update rights on a row at a time. A later transaction must wait.

If the preceding transaction commits, the DBMS can resume the subsequent write statement on the latest version and re-evaluate the WHERE condition. If the preceding transaction rolls back, the waiting transaction can proceed on the remaining state.

This approach is commonly seen in InnoDB DML operations and in PostgreSQL at the READ COMMITTED level. How conditions and update expressions are re-evaluated must be understood according to the exact semantics of each DBMS.

Crucial point: **waiting and continuing does not mean the DBMS knows the business calculation the application intended to perform.** If B already precomputed 120 from an old snapshot and sent an UPDATE setting a fixed 120, the DBMS cannot automatically infer that B meant to add 20 to the latest value.

### Policy 2: Abort the Transaction with a Stale Snapshot

Under snapshot isolation, a transaction typically reads from a stable snapshot. If another transaction has already committed a change to the same row the current transaction wants to write, the DBMS may reject the operation to prevent the transaction from continuing based on a stale snapshot.

This is often described as a first-updater-wins or first-committer-wins policy, depending on the algorithm and DBMS:

- The winning transaction gets the right to write the row and commit.
- The other transaction detects that the row has changed since its snapshot.
- The DBMS aborts the transaction or returns a serialization/update conflict error.
- The application must roll back and rerun the entire transaction if business logic permits.

PostgreSQL REPEATABLE READ, SQL Server SNAPSHOT, and Oracle SERIALIZABLE each implement snapshot conflict detection in their own ways. Isolation level names and exact details differ, so they should not be treated as a single uniform protocol.

## 3. PostgreSQL: READ COMMITTED Can Wait and Update the New Version

PostgreSQL uses MVCC. Under READ COMMITTED, each statement typically has its own snapshot. When an UPDATE statement encounters a row currently being updated by another transaction, it may have to wait for the row lock.

After the lock-holding transaction commits, PostgreSQL finds the new row version and re-evaluates the WHERE condition on that version. If the row still satisfies the condition, the UPDATE proceeds. The SET expression is applied to the new row version.

For example, two transactions execute:

~~~sql
-- Transaction A
BEGIN;

UPDATE accounts
SET balance = balance + 10
WHERE account_id = 1;

COMMIT;
~~~

~~~sql
-- Transaction B
BEGIN;

UPDATE accounts
SET balance = balance + 20
WHERE account_id = 1;

COMMIT;
~~~

If B has to wait for A, after A commits, B's addition is applied to the new balance. The final result is 130.

However, if B sends an absolute value computed from a previous read:

~~~sql
-- B previously read balance = 100.
UPDATE accounts
SET balance = 120
WHERE account_id = 1;
~~~

B may wait for A and then write 120 onto the new version, losing A's +10 addition. The DBMS serialized the two writes, yet the application still supplied a value based on stale state.

### PostgreSQL REPEATABLE READ

In PostgreSQL, REPEATABLE READ provides a stable transaction-level snapshot. If a transaction attempts to update a row already modified by another transaction after its snapshot was established, PostgreSQL aborts the operation with a serialization error, typically SQLSTATE **40001**.

For example:

1. A and B start transactions and both see `balance = 100`.
2. A updates balance to 110 and commits.
3. B attempts to update that same row.
4. Because the row has changed since B's snapshot, PostgreSQL rejects B's update.
5. B must roll back; if the business action is still valid, the application starts a new transaction, re-reads the balance 110, and computes again.

This policy prevents B from silently writing based on an old version within the same snapshot transaction. The application must handle the error and retry the entire transaction, including prior SELECT statements and business decisions.

### PostgreSQL SERIALIZABLE

SERIALIZABLE adds the Serializable Snapshot Isolation (SSI) mechanism. The DBMS tracks read/write dependencies that could produce a schedule not equivalent to any serial order. A transaction can be aborted with a serialization error even when two transactions do not update the same row.

This matters for write skew. For example, a business rule requires at least one doctor to always be on call. Two transactions both read that two doctors are on call, then each updates a different doctor's status to off call. Because they write different rows, same-row write conflict detection misses the issue. SERIALIZABLE can detect the dangerous dependency cycle and abort one transaction.

## 4. MySQL InnoDB: Consistent Read and Current Read Have Different Roles

InnoDB combines MVCC with locking. Under REPEATABLE READ, a regular SELECT statement is a consistent read: it reads the version matching the transaction's read view. Subsequent regular SELECTs in the same transaction can continue seeing the established snapshot.

Update statements and locking reads such as SELECT ... FOR UPDATE use current-read behavior: they operate on the current version appropriate for the lock operation, rather than simply reusing the old version seen by a regular SELECT.

For example:

~~~sql
-- Transaction A
START TRANSACTION;

UPDATE accounts
SET balance = balance + 10
WHERE account_id = 1;

-- Not committed yet.
~~~

~~~sql
-- Transaction B
START TRANSACTION;

UPDATE accounts
SET balance = balance + 20
WHERE account_id = 1;

-- If A holds the write lock, B must wait.
~~~

When A commits, B can proceed to update the current row. With the expression **balance = balance + 20**, the result can add onto the latest value.

However, if B read `balance = 100` using a consistent read, computed 120 in the application, and sent an absolute value:

~~~sql
UPDATE accounts
SET balance = 120
WHERE account_id = 1;
~~~

B may write 120 after waiting for A, overwriting A's update. The snapshot of the earlier SELECT does not automatically turn into a version check condition for the subsequent UPDATE.

When business logic must read and then decide how to update, a locking read can be used:

~~~sql
START TRANSACTION;

SELECT balance
FROM accounts
WHERE account_id = 1
FOR UPDATE;

-- Read the state after acquiring the lock.
-- Check business rules and update within the same transaction.

UPDATE accounts
SET balance = balance - 20
WHERE account_id = 1;

COMMIT;
~~~

InnoDB also has locking details such as record locks, gap locks, and next-key locks. These locks affect how conflicts and phantoms are prevented in specific queries. Behavior depends on the isolation level, indexes, and query predicates; do not infer it solely from the fact that the table uses MVCC.

## 5. SQL Server: Locking READ COMMITTED, RCSI, and SNAPSHOT

SQL Server has several versioned read modes that must be clearly distinguished:

- **Locking READ COMMITTED**: the traditional mode using locks to protect reads and writes for the required duration. A writer updating the same row may have to wait for the previous writer's exclusive lock.
- **READ_COMMITTED_SNAPSHOT (RCSI)**: when enabled at the database level, SELECT statements under READ COMMITTED read consistent versions as of statement start time. Write operations still coordinate with locks; RCSI does not let two writers modify the same row without coordination.
- **SNAPSHOT isolation**: a transaction reads from a stable transaction-level snapshot. If the transaction attempts to update a row changed by another transaction since the snapshot, SQL Server can abort the transaction with an update conflict, typically error 3960.

The difference between RCSI and SNAPSHOT can be summarized as follows:

| Mode | Snapshot applies to | Handling writers modifying the same row |
|---|---|---|
| Locking READ COMMITTED | Does not use row versioning for normal reads | Writers wait on conflicting locks |
| READ_COMMITTED_SNAPSHOT | Each SELECT statement | Writers still coordinate via locks; readers use versions |
| SNAPSHOT | Entire transaction | A transaction writing to a modified version can be aborted due to an update conflict |

RCSI primarily changes how readers and writers interact. It does not turn write operations into lock-free updates. SNAPSHOT provides a more stable snapshot, while requiring the application to handle update conflicts.

If the application needs to read a row and update based on that data, it can use a locking hint such as **UPDLOCK** inside an appropriate transaction, or design optimistic concurrency with a **rowversion** column. SQL Server's `rowversion` column is a DBMS-generated binary value identifying row modifications; it is not a date/time timestamp and does not automatically prevent updates unless the UPDATE compares the previously read value.

## 6. Oracle: Statement-Level READ COMMITTED, Transaction-Level SERIALIZABLE

Oracle uses undo-based consistent reads to provide a consistent snapshot for queries. READ COMMITTED is the default isolation level; a statement sees committed data as of the moment the statement began. Another transaction updating the same row may have to wait on a row lock.

When a transaction needs to read a row and ensure it is not modified by another transaction before updating, it can lock the row with SELECT FOR UPDATE:

~~~sql
SELECT balance
FROM accounts
WHERE account_id = 1
FOR UPDATE;
~~~

The transaction holds the lock until commit or rollback. Other transactions wanting to update that row must wait or use WAIT, NOWAIT, or SKIP LOCKED options according to processing needs.

Under SERIALIZABLE, Oracle provides a transaction-level snapshot. If a transaction needs to update a row already changed by another transaction since the current transaction started, Oracle can return **ORA-08177: can't serialize access for this transaction**. The application must roll back and re-execute the transaction on the new state.

As in other DBMSs, SERIALIZABLE does not mean all transactions are queued to run strictly sequentially. The DBMS can still execute them concurrently and reject a transaction when serializable semantics cannot be guaranteed.

## 7. Comparing Handling Policies Across DBMSs

The table below describes common tendencies with default configurations or the named modes. Database configuration, isolation level, query type, and version can alter exact behavior.

| DBMS / mode | Reader sees snapshot | Writers modifying the same row | When a transaction relies on a stale snapshot |
|---|---|---|---|
| PostgreSQL READ COMMITTED | Statement-level snapshot | Later writer can wait, then re-evaluate WHERE on the new version | Can continue on the new row; absolute values sent by the app can still cause lost updates |
| PostgreSQL REPEATABLE READ | Stable transaction-level snapshot | Conflicting writer can be rejected | Serialization failure; must roll back and retry the whole transaction |
| PostgreSQL SERIALIZABLE | Transaction snapshot and SSI | Can wait or be aborted due to dangerous dependencies | Serialization failure to preserve serializability |
| MySQL InnoDB REPEATABLE READ | Regular SELECT uses consistent read view | DML uses current read and write locks; later writer can wait and update current version | Can overwrite if sending an absolute value computed from a stale consistent read |
| SQL Server READ COMMITTED | Usually uses locking reads unless RCSI is enabled | Writers wait on conflicting locks | Locks coordinate writers; application calculations still need protection |
| SQL Server READ_COMMITTED_SNAPSHOT | Snapshot per SELECT statement | Writers still use locks to coordinate writes | Readers block writers less, but write conflict rules remain unchanged |
| SQL Server SNAPSHOT | Stable transaction-level snapshot | Transaction updating a modified version can be aborted | Update conflict, typically error 3960 |
| Oracle READ COMMITTED | Statement-level snapshot | Writers wait on conflicting row locks | Must check conditions and design updates against current data |
| Oracle SERIALIZABLE | Stable transaction-level snapshot | Can reject updating rows modified after transaction start | ORA-08177; must roll back and retry if appropriate |

Do not rely solely on the names READ COMMITTED or REPEATABLE READ to predict the policy. For instance, PostgreSQL REPEATABLE READ exhibits snapshot isolation behavior and aborts a transaction when updating a modified row. InnoDB REPEATABLE READ allows DML statements to use current reads to wait and update the current version in many cases. Identical isolation level names can have significantly different policies.

## 8. Why Wait-Then-Update Can Still Cause Lost Updates

Suppose both A and B read `balance = 100`. A adds 10 and B adds 20. If both send absolute values, the corresponding UPDATE statements are:

~~~sql
-- A
UPDATE accounts
SET balance = 110
WHERE account_id = 1;

-- B
UPDATE accounts
SET balance = 120
WHERE account_id = 1;
~~~

In a DBMS using wait-then-continue, B may wait for A to commit and then write 120. The DBMS coordinated both writes according to locking rules, but the application turned addition into two absolute value assignments.

If the business intent is addition, express that intent directly in SQL:

~~~sql
-- A
UPDATE accounts
SET balance = balance + 10
WHERE account_id = 1;

-- B
UPDATE accounts
SET balance = balance + 20
WHERE account_id = 1;
~~~

With this atomic update, the DBMS computes against the current row value according to its update semantics. In DBMSs using a waiting policy, B can add onto the value A just committed.

If business logic needs to write a value edited by a user on a screen kept open for a long time, do not automatically add to the new value. Detect that the version has changed and ask the user to reload or resolve the conflict.

## 9. Strategies Applications Can Use

### Atomic Update via Expression

Use when business logic is adding, subtracting, incrementing a counter, or changing a value based on current state:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity > 0;
~~~

The DBMS coordinates writing the row and evaluating the condition within the statement. The application must check the affected row count to know whether the item was reserved.

### Lock the Row Before Reading

Use when multiple fields must be read and rules checked before updating:

~~~sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 1
FOR UPDATE;

-- Check and update within the same transaction.

COMMIT;
~~~

Locking syntax and details vary across DBMSs. Use the proper locking read for the DBMS in operation and keep transactions short.

### Optimistic Locking with Version

Add a version column or use an equivalent DBMS mechanism. On read, the application records the version; on update, allow the write only if the version still matches:

~~~sql
UPDATE accounts
SET balance = 120,
    version = version + 1
WHERE account_id = 1
  AND version = 7;
~~~

If the updated row count is 0, the data has changed or the row no longer exists. The application must re-read and resolve the conflict. Every relevant write path must increment the version; if any write path skips this step, optimistic locking is no longer reliable.

SQL Server can use the **rowversion** type as a version token. On other DBMSs, an application-incremented integer column or equivalent version token can be used.

### SERIALIZABLE When Rules Span Multiple Rows

Use when business outcomes depend on multiple reads and writes that cannot easily be locked or expressed in a single statement. The DBMS may abort transactions to guarantee serializability. The application must recognize serialization errors and retry the entire transaction.

SERIALIZABLE has contention and retry overhead. Measure realistic load, identify queries creating dependencies, and keep transactions short.

## 10. Error Handling and Retrying at the Right Boundary

A transaction aborted due to conflict cannot be treated as partially completed. When the DBMS reports a serialization failure or update conflict, the application typically must roll back and start a new transaction.

The retry workflow should follow these principles:

1. Classify the error. Serialization failure, deadlock, lock timeout, and optimistic version mismatch mean different things.
2. Roll back the current transaction. Do not continue using a transaction marked in an error state.
3. Rerun the entire read, validation, and write logic in a new transaction. A fresh snapshot may yield different results.
4. Bound retry attempts, using backoff and jitter to avoid repeated collisions across concurrent requests.
5. Protect external side effects such as sending emails, calling payment APIs, or publishing messages. These actions do not automatically roll back with the database transaction; use idempotency, an outbox, or appropriate post-commit execution.

Some common error codes:

| DBMS | Error code | Common meaning |
|---|---|---|
| PostgreSQL | SQLSTATE 40001 | Serialization failure |
| PostgreSQL | SQLSTATE 40P01 | Deadlock detected |
| SQL Server | Error 3960 | Snapshot update conflict |
| Oracle | ORA-08177 | Cannot serialize transaction |
| MySQL InnoDB | Error 1213 | Deadlock found; transaction rolled back |
| MySQL InnoDB | Error 1205 | Lock wait timeout exceeded |

Error codes may depend on version, driver, and context. Applications should classify using error codes provided by the driver rather than only matching message strings. In particular, lock wait timeout does not always have the same rollback scope as deadlock; verify the configuration and behavior of the DBMS version in use.

## 11. How to Reproduce and Observe Conflicts

You can open two independent connections to observe your DBMS's write policy.

**Connection A**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 10
WHERE account_id = 1;

-- Do not commit yet to hold the write lock.
~~~

**Connection B**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 20
WHERE account_id = 1;

-- Observe whether the statement waits or returns an error.
~~~

Return to Connection A:

~~~sql
COMMIT;
~~~

Observe Connection B:

- If B proceeds after A commits, the DBMS allows the write to continue on the new state under the current isolation level.
- If B receives a serialization/update conflict, the DBMS rejects the transaction based on a stale snapshot.
- If B receives a deadlock or lock timeout, inspect other transactions and lock acquisition order; two writers waiting on a single row usually only cause waiting, not a deadlock by themselves.

To distinguish lost updates, repeat the test with B using **SET balance = 120** after previously reading 100. Compare the outcome with the atomic addition **SET balance = balance + 20**.

When observing in a real environment, check which transaction holds locks, which is waiting, wait duration, isolation level, and the exact SQL statement. A SELECT statement may be reading an old version without waiting, while an UPDATE on the same row is waiting on a write lock. This is normal behavior in systems combining MVCC with locking.

## 12. Choosing a Policy per Business Need

| Need | Approach |
|---|---|
| Add/subtract quantity or balance relative to current value | Atomic UPDATE using SQL expressions and conditions |
| Read a row then perform multi-step decisions on it | Locking read such as SELECT FOR UPDATE in a short transaction |
| User edits data from a potentially stale screen | Optimistic locking with version; report conflict on version mismatch |
| Rule depends on multiple rows or multiple reads/writes | Consider SERIALIZABLE and whole-transaction retry |
| Only one business job may run on a resource | Can add an advisory lock, while still keeping proper constraints and data locks |
| Ensure data always satisfies rules | Use UNIQUE, CHECK, foreign keys, or DBMS update conditions |

Before implementing, verify the actual DBMS and isolation level in use; check settings like RCSI or snapshot isolation on SQL Server; determine whether SELECT is a consistent read or locking read in InnoDB; and check whether the transaction is safe to retry.

Write-write conflicts are a normal part of concurrency processing. What matters is knowing whether the DBMS waits to update the new version or aborts the transaction for having a stale snapshot, while ensuring the application never overwrites data with results computed from a stale read. By choosing the right policy for each use case and retrying at the transaction boundary, applications can leverage MVCC while preserving data correctness.

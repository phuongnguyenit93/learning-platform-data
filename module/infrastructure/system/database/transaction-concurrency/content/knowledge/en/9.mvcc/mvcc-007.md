# Conflicts Between Transactions Writing to the Same Row

MVCC allows multiple transactions to read different versions of data without blocking each other in every case. However, when two transactions simultaneously want to update **the same row**, the database must still coordinate write conflicts. A row cannot concurrently accept two new versions based on the same old state without a rule determining which version is accepted.

Exact handling depends on the DBMS and isolation level. Some DBMSs make the second writer wait for the first writer and then continue on the newest version; in some cases, the second writer may be aborted with a serialization error. If an application reads an old value and then sends back an absolute value to write, it can still cause a **lost update**, even when the DBMS has serialized the two write statements.

## 1. Why Does MVCC Still Need Writer Coordination?

MVCC (Multi-Version Concurrency Control) retains multiple versions of a row so read transactions can see the version matching their snapshot. For example, when transaction A updates a balance from 100 to 110, the DBMS creates or records a new version. Another read transaction can continue seeing the old version according to its snapshot.

That does not mean two transactions can freely write two new versions from the same old version and both commit. For write operations, the DBMS must determine:

- Which transaction gets the right to create the new version first.
- Whether the other transaction must wait, apply its change onto the new version, or be aborted.
- Whether the condition in the `UPDATE` statement still holds after the other transaction finishes.

Therefore, MVCC usually works alongside write locks or a conflict-detection mechanism. Write locks coordinate writers targeting the same row; MVCC helps readers keep reading appropriate versions without necessarily waiting for writers.

Two concepts must be distinguished:

- **Write-write conflict**: two transactions concurrently want to write to the same row while their operations conflict.
- **Lost update**: an earlier valid update is overwritten by a value calculated from stale data, causing the result of the earlier update to vanish.

A write-write conflict is a situation the DBMS must coordinate. A lost update is a faulty outcome that can occur if the application's read, compute, and write flow fails to preserve update intent.

## 2. Two Transactions Concurrently Updating the Same Row

Suppose an accounts table has one row:

~~~sql
CREATE TABLE accounts (
    account_id BIGINT PRIMARY KEY,
    balance DECIMAL(18, 2) NOT NULL
);

INSERT INTO accounts (account_id, balance)
VALUES (1, 100.00);
~~~

Two requests both read balance 100. Request A wants to add 10; request B wants to add 20. If the application reads the balance, calculates the result in memory, and sends an absolute value in the `UPDATE` statement, the execution schedule can look like this:

| Time | Transaction A | Transaction B | Committed Value |
|---|---|---|---:|
| 1 | Read balance = 100 | | 100 |
| 2 | | Read balance = 100 | 100 |
| 3 | Write balance = 110 | | Uncommitted |
| 4 | Commit | | 110 |
| 5 | | Write balance = 120, based on value read at time 2 | 120 |
| 6 | | Commit | 120 |

B wrote 120 based on the stale balance 100. The final result is 120, whereas if both additions had been applied, the result should be 130. A's addition of 10 was lost.

SQL example illustrating how the application sends absolute values:

~~~sql
-- A read 100 and computed 100 + 10 on the application side.
UPDATE accounts
SET balance = 110.00
WHERE account_id = 1;

-- B also read 100 and computed 100 + 20 on the application side.
UPDATE accounts
SET balance = 120.00
WHERE account_id = 1;
~~~

In PostgreSQL under `READ COMMITTED`, if B runs `UPDATE` while A holds a write lock on the row, B will wait for A to finish. If A commits, PostgreSQL finds the new row version and re-evaluates the `WHERE` condition on that version. However, the hardcoded assignment `120` in B's statement is still `120`; the DBMS cannot infer that the application wanted to add 20 to the latest balance. Consequently, B can overwrite the result 110 with 120.

This is a critical point: the DBMS forcing two write operations to happen one after another does not automatically guarantee that a calculation performed by the application from an earlier read remains valid.

## 3. Expression-Based UPDATEs Help Prevent Lost Updates in Additions

If the business operation is adding or subtracting an amount from the current value, let the computation happen inside the `UPDATE` statement itself:

~~~sql
-- A: add 10 to the row's current value.
UPDATE accounts
SET balance = balance + 10.00
WHERE account_id = 1;

-- B: add 20 to the row's current value.
UPDATE accounts
SET balance = balance + 20.00
WHERE account_id = 1;
~~~

In PostgreSQL under `READ COMMITTED`, if B must wait for A, once A commits, B's `UPDATE` operation is applied to the newest row version. The result is 130 instead of overwriting with a value computed from an old snapshot.

This is an atomic update on the DBMS side: reading the current value, computing, and writing the new version occur inside a single statement coordinated as one update operation. The application does not need to pull the old value out and send back an absolute result.

Business conditions can be combined right into the statement:

~~~sql
UPDATE accounts
SET balance = balance - 20.00
WHERE account_id = 1
  AND balance >= 20.00;
~~~

The application needs to check the number of affected rows:

- One row updated: the account had sufficient balance and the operation was performed.
- Zero rows updated: the account does not exist or the balance condition no longer holds.

The condition must be inside the `UPDATE` statement so the DBMS evaluates it when performing the update. If the application merely runs a `SELECT` to check the balance and then sends an `UPDATE` without the corresponding condition, another transaction can still change the balance between the two operations.

For critical invariants, add constraints in the DBMS. For example:

~~~sql
ALTER TABLE accounts
ADD CONSTRAINT accounts_balance_nonnegative
CHECK (balance >= 0);
~~~

A conditional `UPDATE` expresses the operation's rule; a `CHECK` constraint protects the data against any write path that might push the balance negative.

## 4. How Does the DBMS Handle Write Conflicts?

There is no single identical handling mechanism across all DBMSs. Common mechanisms include:

1. **Waiting on write locks**: the second writer waits for the transaction holding the row lock to finish. Afterward, the DBMS may proceed on the newest version according to the system's isolation semantics.
2. **Conflict detection and transaction abort**: the DBMS rejects the update if the row has changed since the snapshot the transaction is using. The application receives an error and can rerun the entire transaction.
3. **Application-managed version checks**: the `UPDATE` statement succeeds only if the version still equals the value the application read. If it no longer matches, zero rows are updated.

These approaches share the goal of preventing two writers from silently producing an invalid state. They differ in when waiting occurs, conditions for proceeding, and how errors are reported to the application.

### Example with PostgreSQL

PostgreSQL clearly demonstrates the difference between `READ COMMITTED` and `REPEATABLE READ` when two transactions update the same row.

**READ COMMITTED**

Each statement has its own snapshot. When `UPDATE` encounters a row currently being updated by another transaction, the statement may have to wait. If the other transaction commits, PostgreSQL continues with the new row version and re-evaluates the `WHERE` condition. This allows the statement to update on top of the latest state, though it cannot fix an absolute value already computed by the application from a stale read.

**REPEATABLE READ**

The transaction continues seeing its stable snapshot. If another transaction has already updated the row that the current transaction wants to modify after its snapshot was established, PostgreSQL aborts the current operation with a serialization error, typically with a message like "could not serialize access due to concurrent update". The transaction must roll back and be rerun from the beginning by the application to read the fresh state.

**SERIALIZABLE**

PostgreSQL adds detection for read/write dependencies that could produce outcomes not equivalent to a serial ordering. The DBMS may abort a transaction with a serialization error even when each individual statement looks valid. The application must be prepared to retry the entire transaction.

The descriptions above are PostgreSQL-specific behaviors. Other DBMSs may define `REPEATABLE READ`, snapshot isolation, write locks, and conflict detection timing differently. When designing or diagnosing, consult the documentation for the exact DBMS and isolation level running.

## 5. Four Ways to Protect Updates

Choose a protection approach based on whether business logic needs to compute from the latest value, needs to read multiple pieces of data before deciding, or wants to detect whether data has changed.

### Approach 1: Atomic Update with a Single SQL Statement

This is usually the simplest option for additions, subtractions, or incrementing/decrementing counters:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 101
  AND quantity > 0;
~~~

The DBMS coordinates writers on the row. The `quantity > 0` condition is evaluated during the update operation, preventing two requests from both selling the last item based on the same stale read.

This approach fits when the entire rule can be expressed in a single statement. The application must check the affected row count and handle the case where no row is updated.

### Approach 2: Locking the Row Before Reading and Deciding

When business logic must read multiple columns and check multiple conditions before deciding how to update, you can lock the row explicitly inside a transaction:

~~~sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 1
FOR UPDATE;

-- Check and compute based on the value just read.
-- Execute UPDATE within the same transaction.

UPDATE accounts
SET balance = balance - 20.00
WHERE account_id = 1;

COMMIT;
~~~

`SELECT ... FOR UPDATE` requests locking the selected rows according to the DBMS semantics. Another writer needing a conflicting lock on that row will have to wait. The application reads data after acquiring the lock, so it can make decisions based on state protected within the transaction.

Keep transactions short and do not call external services while holding locks. If a transaction stays open too long, other writers may wait a long time and concurrency decreases.

### Approach 3: Optimistic Locking with a Version Column

If conflicts are infrequent and the application wants to detect whether data has changed since it was read, a version column can be added:

~~~sql
ALTER TABLE inventory
ADD COLUMN version BIGINT NOT NULL DEFAULT 0;
~~~

When reading the row, the application fetches both `quantity` and `version`. When writing, it updates only if `version` still matches:

~~~sql
UPDATE inventory
SET quantity = 9,
    version = version + 1
WHERE product_id = 101
  AND version = 7;
~~~

If one row is updated, the version matched and the operation succeeded. If zero rows are updated, another transaction changed the version or the row does not exist. The application must re-read the new state and decide whether it can retry or needs to report a conflict to the user.

A version column does not automatically create an optimistic locking mechanism. The application must always increment `version` across every relevant update path and must check the affected row count. If any write path modifies the data but forgets to increment `version`, conflict detection can be bypassed.

### Approach 4: Using SERIALIZABLE and Retrying Transactions

When business logic involves multiple reads and writes that cannot be safely expressed in a simple SQL statement, `SERIALIZABLE` can help ensure results equivalent to a serial execution order.

In return, the DBMS may abort transactions to break an unsafe execution schedule. The application must recognize serialization errors, roll back, and rerun the entire transaction. Rerunning only a single `UPDATE` statement is usually insufficient because earlier decisions may have relied on stale data.

Serializable does not mean every transaction runs sequentially from start to finish. The DBMS can still allow many transactions to execute concurrently and abort only those causing unacceptable conflicts.

## 6. Comparing the Strategies

| Strategy | Detection / Coordination Method | Suitable When | Key Points to Note |
|---|---|---|---|
| Atomic `UPDATE` | DBMS coordinates writes and computes on the current row | Additions, subtractions, quantity increments/decrements | Business conditions must be inside the SQL statement |
| `SELECT FOR UPDATE` | Acquires lock before reading and deciding | Workflows needing multi-step reads/writes on the same row | Keep transactions and locks as short as possible |
| Optimistic locking | Compares `version` in the `UPDATE` condition | Low contention, need to detect modified data | Must increment `version` in every write path and check row count |
| `SERIALIZABLE` | DBMS detects non-serializable execution schedules | Business rules depend on multiple reads/writes | Must retry the entire transaction on serialization errors |

Strategies can be combined. For example, a transaction running under `SERIALIZABLE` can still use an atomic `UPDATE` to express data modification intent clearly. An application using a version column should still have `CHECK` or `UNIQUE` constraints to protect data invariants.

## 7. How Does a Write Conflict Differ from a Deadlock?

Two transactions writing to the same row normally create a situation where one transaction must wait for the other. Plain waiting is not a deadlock yet.

A deadlock occurs when transactions form a wait cycle. For example:

~~~text
Transaction A                         Transaction B
-------------                         -------------
Locks account row 1                   Locks account row 2
Needs lock on account row 2           Needs lock on account row 1
Waits for B                           Waits for A
             \                       /
              \_____ Wait Cycle ____/
~~~

The DBMS detects the wait cycle and aborts one transaction to unblock the system. The aborted transaction must roll back; the application may retry if business logic permits.

To reduce deadlocks when updating multiple rows, transactions should acquire locks in the same consistent order, such as always by ascending `account_id`. Also, avoid holding locks while waiting on the network, calling APIs, or performing time-consuming tasks.

## 8. Retrying After Conflicts Must Be Designed Carefully

Retries are a normal part of applications running under isolation levels that can abort transactions. However, retries must preserve business boundaries:

- **Rerun the entire transaction** when the DBMS reports a serialization failure. All `SELECT` statements, calculations, and `UPDATE`s must be re-executed against a new snapshot.
- **Distinguish retryable errors from business errors**. A version mismatch might mean a user is editing stale data and needs to reload the screen, not necessarily overwrite automatically.
- **Limit retry counts and add jittered backoff** so multiple requests do not repeatedly collide at the exact same moment.
- **Ensure external side effects are not duplicated**. Sending emails, charging via a provider, or calling APIs outside the DB transaction may already have happened even if the transaction later rolls back. Trigger side effects only after commit or use appropriate outbox/idempotency patterns.
- **Log necessary details** such as error type, isolation level, row keys or business identifiers, and retry count to identify contention hotspots.

In PostgreSQL, SQLSTATE `40001` indicates `serialization_failure`; SQLSTATE `40P01` indicates `deadlock_detected`. Applications can use error codes to classify errors and decide on retries. Check error codes according to the driver and DBMS in use rather than relying on plain-text error messages.

## 9. How to Observe and Reproduce a Write-Write Conflict

A simple test can use two independent connections to the same database.

**Connection A**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 10
WHERE account_id = 1;

-- Do not COMMIT yet.
~~~

**Connection B**

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance + 20
WHERE account_id = 1;

-- In a DBMS using write locks, this statement may be waiting for A.
~~~

Switch back to Connection A:

~~~sql
COMMIT;
~~~

Then observe whether Connection B proceeds or receives an error depending on the DBMS and isolation level. If B succeeds with two atomic additions, re-reading the row after both commit will show a total change of 30. If B is changed to an absolute value calculated from an earlier read, the result can differ.

When testing, use two genuinely independent connections. Two statements executed sequentially on the same connection do not reproduce write conflicts between concurrent transactions.

Useful signs when observing:

- A waiting `UPDATE` statement may be waiting for another transaction to release a write lock.
- A transaction receiving a serialization failure must be rolled back before retrying.
- An `UPDATE` statement affecting 0 rows may be because the `WHERE` condition no longer holds, the version changed, or the row does not exist.
- Increasing lock wait times often indicate many transactions contending for the same set of rows.

Views, commands, and lock inspection tools differ across PostgreSQL, MySQL, SQL Server, and Oracle. Use your running DBMS's monitoring tools to identify the lock-holding transaction, waiting transaction, and contended object.

## 10. Key Things to Remember When Designing with MVCC

- MVCC lets readers see a version matching their snapshot; it does not eliminate coordinating two writers updating the same row.
- When two writers conflict, the DBMS may force waiting, apply the change onto a new version, or abort one transaction. Behavior depends on the DBMS and isolation level.
- Serializing two `UPDATE` statements is not enough to prevent lost updates if the application sends back an absolute value calculated from a stale read.
- For additions/subtractions, prefer atomic `UPDATE`s and place business conditions inside the statement.
- When you must read and then decide, lock rows with `SELECT FOR UPDATE` or use a version column to detect modified data.
- `SERIALIZABLE` can abort transactions; the application needs to retry the entire transaction and control side effects.
- Constraints remain necessary to protect data invariants across all write paths.

When analyzing a conflict between two transactions writing to the same row, trace the version each transaction read, when they requested the write, the isolation level, and how the DBMS resolves conflicts. Then check whether the application sent an update relative to the current value or overwrote with a result computed from stale data. These two steps help distinguish DBMS writer coordination from a business-layer lost update bug.

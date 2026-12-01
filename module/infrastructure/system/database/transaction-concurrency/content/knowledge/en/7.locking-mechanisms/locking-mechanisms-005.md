# Lock Conversion and Deadlock Risk During Upgrades

When a transaction reads data and then decides to modify that same data, the database management system (DBMS) may have to **upgrade** the held lock from a read mode to a write mode. This operation is called *lock conversion*. If multiple transactions simultaneously hold read locks on a resource and then concurrently request write locks, each transaction may end up waiting for the other to release its lock. When these wait relationships form a closed cycle, the system encounters a **lock-upgrade deadlock**.

Understanding this mechanism helps explain why an `UPDATE` statement sometimes hangs even after a transaction has already read the row, and how to structure read–modify operations to reduce contention.

## 1. What Is Lock Conversion?

A *lock* protects a resource that a transaction is accessing. The resource can be a row, a data page, a table, or a key range on an index. Depending on the DBMS and execution plan, the system can place locks at one or more levels.

Two common fundamental modes are:

- **Shared lock (S):** a shared lock, typically used for locking reads. Multiple transactions can simultaneously hold S on a resource because they do not modify that resource.
- **Exclusive lock (X):** an exclusive lock, required when modifying data. An X lock typically prevents other transactions from acquiring conflicting S or X locks on the same resource.

If a transaction holds S on row `Account(10)` and then executes an `UPDATE` on that row, the system must ensure the transaction has write privileges. It requests converting S into X. This is lock conversion from S to X, commonly called a *lock upgrade*.

Lock conversion is different from acquiring a new lock on another resource:

- **Lock conversion:** changing the lock mode on the same resource, such as S → X.
- **Acquiring additional locks:** a transaction holds a lock on resource A and then requests a lock on resource B.
- **Lock escalation:** the system replaces many fine-grained locks, such as row or page locks, with a single coarser-grained lock such as a table lock. This is a change in lock granularity, not upgrading S to X on the same row.

When a conversion request cannot yet be granted, the system usually retains the current lock and places the new request into a waiting state. Keeping the old lock preserves the transaction's isolation guarantees. If S were released voluntarily before acquiring X, another transaction could modify the data in that gap and corrupt the result of the read–modify operation. Specific queuing rules and conversion request handling depend on the DBMS.

## 2. Compatibility Between Read Locks and Write Locks

In the basic S/X model, requests on the same resource have the following relationship:

| Currently Held Lock | New S Request | New X Request |
|---|---:|---:|
| S | Granted | Must wait |
| X | Must wait | Must wait |

Multiple transactions can read concurrently using S. However, if a transaction holding S requests X, it must wait for all incompatible held locks to be released.

For example, T1 holds S and requests X. If T2 only holds S, the two S locks are compatible with each other, but the X that T1 needs conflicts with T2's S. Therefore, T1 must wait for T2 to finish or release its lock. If T2 also requests X while still holding S, T2 will wait on T1. From there, a deadlock can form.

The table above only describes the simple S/X rule. Real DBMSs may also use intention locks, update locks, range locks, and additional compatibility rules.

## 3. Classic Deadlock When Two Transactions Upgrade S to X Together

Suppose two transactions both read an account using a shared-locking read operation. After checking the balance, both want to update that row.

The illustrative example below uses `FOR SHARE` syntax to represent a locking read. Syntax and lock-retention duration can vary across DBMSs; the essential condition of the example is that both transactions hold S on the same row until the transaction ends.

**Transaction T1:**

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 10
FOR SHARE;

-- T1 inspects the data and decides to update.
UPDATE account
SET balance = balance + 100
WHERE account_id = 10;

COMMIT;
~~~

**Concurrent Transaction T2:**

~~~sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 10
FOR SHARE;

-- T2 also inspects the data and decides to update.
UPDATE account
SET balance = balance - 50
WHERE account_id = 10;

COMMIT;
~~~

The execution can unfold in the following order:

| Step | Transaction T1 | Transaction T2 | Lock State on Row 10 |
|---|---|---|---|
| 1 | Locking read, acquires S | | T1 holds S |
| 2 | | Locking read, acquires S | T1 and T2 both hold S |
| 3 | Requests S → X upgrade, must wait for T2 | | T1 waits for T2 to release S |
| 4 | | Requests S → X upgrade, must wait for T1 | T2 waits for T1 to release S |

At this point:

- T1 can acquire X only when T2 releases S.
- T2 can acquire X only when T1 releases S.
- Both are waiting for the other transaction to finish.

Neither transaction can advance to `COMMIT` on its own to release its lock. This is a closed wait cycle.

The *wait-for graph* can be represented as follows:

~~~mermaid
flowchart LR
    T1["T1: holds S, waits for X"] -->|"waits for T2 to release S"| T2["T2: holds S, waits for X"]
    T2 -->|"waits for T1 to release S"| T1
~~~

When a deadlock is detected, the DBMS typically selects one transaction as the *deadlock victim* and aborts or rolls back that transaction to release its locks. The remaining transaction can then proceed. Victim selection criteria and rollback scope depend on the DBMS.

**Not every S-to-X upgrade causes a deadlock.** If only one transaction holds S, or if other transactions have already released their locks before the X request is processed, the conversion merely waits and is then granted. A deadlock occurs when there is a wait cycle, not simply because a transaction has to wait for a lock.

## 4. Why Do Read-Then-Write Operations Easily Cause Deadlocks?

This risky pattern typically consists of three conditions:

1. Multiple transactions read the same resource using locks that can be held for a long time.
2. Each transaction retains its read lock while requesting a write lock on the same resource.
3. The write requests conflict, and each transaction needs the other to release its lock before proceeding.

The longer locks are held, the higher the chance that transactions overlap. A transaction that reads data, calls an external service, waits for user confirmation, and then updates may hold locks much longer than necessary if all that work is inside the same transaction.

Deadlocks can also occur when transactions lock multiple resources in different orders. For example:

- T1 locks account 10 and then requests a lock on account 20.
- T2 locks account 20 and then requests a lock on account 10.

This is a lock-ordering deadlock, even without an S → X conversion. In real systems, a wait cycle can combine both lock conversion requests and new lock acquisition requests.

## 5. Distinguishing How Different DBMSs Create Locks

Do not assume that every `SELECT` statement acquires an S lock and holds it until `COMMIT`. Many DBMSs use MVCC (*Multi-Version Concurrency Control*) to allow ordinary read operations to fetch a data version without needing a shared row lock.

| DBMS | Ordinary Read | Locking Read and Notable Details |
|---|---|---|
| PostgreSQL | Ordinary `SELECT` reads the appropriate version under MVCC and does not place shared row locks in the manner of the S → X example. | `SELECT ... FOR SHARE` and `SELECT ... FOR UPDATE` place row locks. Update operations may have to wait on conflicting row locks. |
| MySQL InnoDB | Ordinary consistent reads typically read from an MVCC read view without locking rows. | `SELECT ... FOR SHARE` and `SELECT ... FOR UPDATE` are locking reads. Depending on the isolation level and indexes, gap locks or next-key locks may also appear. |
| SQL Server | Under locking `READ COMMITTED`, S locks are usually released when the read statement finishes; `REPEATABLE READ` and `SERIALIZABLE` hold read locks longer. When `READ_COMMITTED_SNAPSHOT` is enabled, reads use row versions. | `UPDLOCK` requests an update lock (U) for reads that intend to update. U locks have their own compatibility rules. |

Therefore, when analyzing a deadlock, determine the DBMS, isolation level, MVCC or locking mode, whether statements use locking hints, and the actual deadlock report. The `FOR SHARE` example above illustrates an execution schedule with shared locks; it does not mean every `SELECT` statement on every DBMS produces that lock schedule.

## 6. Update Locks: Reducing Upgrade Deadlocks in SQL Server

SQL Server has an **Update lock (U)** mode. This lock is designed for scenarios where a transaction reads data with the intent of possibly updating it later.

Key characteristics:

- U is compatible with S, so ordinary readers can still hold S concurrently.
- U is incompatible with another U on the same resource; thus only one transaction can hold U at a time.
- U is incompatible with X.
- When the transaction performs the update, U can be converted to X once no conflicting locks remain.

If both transactions use U right from the initial read with update intent, the second transaction must wait to acquire U rather than both holding S and simultaneously requesting X. This avoids the common S → X upgrade deadlock pattern.

SQL Server example:

~~~sql
BEGIN TRANSACTION;

SELECT Balance
FROM dbo.Account WITH (UPDLOCK)
WHERE AccountId = 10;

UPDATE dbo.Account
SET Balance = Balance + 100
WHERE AccountId = 10;

COMMIT TRANSACTION;
~~~

`UPDLOCK` is SQL Server-specific syntax. It informs the DBMS that the transaction intends to update the data being read. It should not be applied indiscriminately to every read query because U locks can reduce concurrency.

PostgreSQL and MySQL InnoDB provide `SELECT ... FOR UPDATE` to request a lock suited for updating right at the read step. The similar goal is to acquire a sufficiently strong lock upfront, though the internal locking mechanism is not identical to SQL Server's U lock.

Using an update lock early does not eliminate all deadlocks. Transactions can still deadlock when accessing multiple rows in different orders, holding locks too long, or contending with another type of lock.

## 7. Ways to Mitigate Lock-Upgrade Deadlocks

### 7.1. Choose the Right Lock Mode Upfront When Updates Are Known

If a transaction is certain to modify the row it reads, consider using an update-oriented locking read such as `SELECT ... FOR UPDATE` in PostgreSQL/MySQL InnoDB, or `UPDLOCK` in SQL Server.

This makes transactions contend for write access earlier, rather than holding read locks concurrently and upgrading later. The trade-off is that other transactions may wait longer. Only lock the rows that truly need to be updated.

### 7.2. Combine Read and Check into a Single Conditional Write Statement

If the goal is to check a condition and update a single row, a conditional `UPDATE` statement is often simpler than reading first, deciding in the application, and then writing.

Example of deducting inventory without allowing negative stock:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :product_id
  AND available >= :quantity;
~~~

After the statement, the application checks the number of affected rows:

- One row updated: the condition held and the operation succeeded.
- Zero rows updated: the product does not exist or remaining stock does not satisfy the condition; the application handles it according to business rules.

A conditional write statement lets the DBMS evaluate the condition and update within the same operation. It eliminates the gap between a separate read and a separate write. For more complex business logic, appropriate transactions and locks are still needed.

### 7.3. Always Acquire Locks in a Consistent Order

When a transaction needs to update multiple accounts or multiple rows, enforce a consistent access order, such as ascending primary key order.

For example, every transfer transaction locks the account with the smaller ID first and then locks the account with the larger ID. If T1 and T2 both process accounts 10 and 20, both must acquire locks in the order 10 → 20. This prevents one transaction from holding lock 10 and waiting for 20 while the other holds 20 and waits for 10.

For multi-row queries, inspect the DBMS's actual locking behavior and execution plan; do not assume that the order appearing in the SQL text guarantees lock acquisition order across all systems.

### 7.4. Keep Transactions Short

Put only operations that require atomicity inside the transaction. Complete checks and data writes and then `COMMIT` early.

Avoid keeping a transaction open while:

- Making HTTP calls or calling external services.
- Waiting for user input or confirmation.
- Performing time-consuming processing that does not require database locks.
- Running queries broader than the scope of data that needs modification.

Short transactions reduce how long locks are held and lower the probability of transactions overlapping in ways that form wait cycles.

### 7.5. Limit the Scope of Locked Data

Access only the rows needed and use filter predicates backed by appropriate indexes. Queries scanning large ranges can force the DBMS to lock more rows or wider ranges than expected. At isolation levels such as `SERIALIZABLE`, range locks or gap locks may also be used to prevent phantom phenomena.

Optimizing indexes and query predicates can reduce the number of locked resources, but does not replace proper lock ordering and reasonable transaction duration design.

### 7.6. Keep an Isolation Level Appropriate for Business Requirements

Do not lower the isolation level just to make deadlocks disappear if doing so causes the business logic to accept inconsistent data. First, define what the transaction must guarantee: repeatable reads of the same result, phantom prevention, or simply atomic update of a single row.

Choose the appropriate isolation level, then use locking reads or conditional write statements at points requiring synchronization. MVCC can reduce read–write contention, but does not eliminate deadlocks between write operations or range locks.

### 7.7. Retry the Entire Transaction on Deadlock Errors

Deadlocks are typically retryable errors: the DBMS aborts one transaction to break the wait cycle, after which the application can re-run that transaction.

A retry procedure should:

1. Accurately identify the deadlock error from the DBMS error code or exception type.
2. Roll back or close the current transaction as required by the driver/framework.
3. Start a new transaction and re-execute the entire business unit of work.
4. Bound the retry count; optionally add exponential backoff with random jitter (*backoff with jitter*).
5. Ensure side effects outside the database are idempotent or coordinated separately so retries do not send duplicate emails, charge money twice, or emit duplicate messages.

Do not simply re-run the failed `UPDATE` statement inside a transaction that the DBMS has already marked for rollback or invalidated. Restart the entire transaction according to its proper business boundary.

## 8. Distinguishing Blocking and Deadlock During Investigation

**Blocking** is when a transaction must wait for a lock held by another transaction. Once the lock-holding transaction finishes, the waiting transaction can proceed. A single wait relationship is not yet a deadlock.

**Deadlock** is a wait cycle: each transaction in the cycle needs a resource currently held by another transaction in the cycle. None can advance on its own to release resources.

During investigation, gather:

- Error codes and deadlock reports provided by the DBMS.
- Participating transactions, currently executing statements, and execution order.
- Locked resources, held lock modes, and requested lock modes.
- Isolation levels, locking hints, and MVCC settings.
- Execution plans and indexes used.
- Transaction open duration and where the application begins/commits transactions.

Do not conclude that a slow query is a deadlock merely because it is waiting for a lock. Look for a cycle in the wait-for graph or deadlock report. A lock wait timeout can terminate a prolonged wait, but a timeout by itself does not prove a deadlock cycle exists.

## 9. Example of Choosing an Implementation Approach

Suppose a service needs to read an account balance, check a condition, and then add funds.

| Implementation Approach | Possible Locking Behavior | Notes |
|---|---|---|
| Read with shared lock, then update | Multiple transactions may hold S simultaneously and then request X | Risk of S → X upgrade deadlock |
| Read with update or write lock upfront | Transactions contending for write access are serialized earlier | Reduces upgrade deadlock pattern; may increase wait times |
| Use a single conditional `UPDATE` | DBMS checks the condition and writes within one statement | Often eliminates the gap between read and write |
| Update multiple rows in consistent order | Transactions acquire locks in the same sequence | Reduces deadlocks caused by reversed resource ordering |

There is no single choice suitable for every business workflow. If large amounts of data must be read for computation, clearly identify which data needs locking, which locks must be acquired upfront, and how short the transaction can be. If only checking and updating a single row is needed, prefer an atomic conditional write statement.

## 10. Checklist When Designing Read–Modify Operations

Before deploying a read-then-update flow to production, check:

- [ ] Does the read operation actually acquire row locks, or is it reading via MVCC?
- [ ] If there is a read lock, is it held until the end of the statement or until the end of the transaction?
- [ ] Can multiple transactions read simultaneously and then upgrade locks on the same resource?
- [ ] Can an update lock be acquired upfront, or can a single conditional write statement be used?
- [ ] If multiple resources are needed, do all flows acquire locks in the same order?
- [ ] Does the transaction hold locks while calling external services or waiting on users?
- [ ] Does the application detect deadlocks and safely retry the entire transaction?

Lock conversion is a necessary mechanism to protect data when a transaction transitions from reading to writing. Deadlocks emerge when multiple incompatible lock requests form a wait cycle. By understanding your DBMS's actual locking behavior, acquiring locks at the right time, standardizing access order, and keeping transactions short, you can significantly reduce this type of contention while preserving data correctness.

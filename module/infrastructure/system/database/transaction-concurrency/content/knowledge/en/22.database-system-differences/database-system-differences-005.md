# MySQL InnoDB: Consistent Reads and Locking Reads

## Two Ways to Read Data in InnoDB

InnoDB allows multiple transactions to access a table concurrently by combining MVCC (multi-version concurrency control) with locking. When reading data, an application must distinguish between two mechanisms:

- **Consistent read** is a nonlocking read, typically performed by an ordinary `SELECT` statement. InnoDB uses a read view to determine which data version the transaction is permitted to see. These reads normally do not have to wait for other transactions holding write locks on records.
- **Locking read** is a read with locks, requested via `SELECT ... FOR UPDATE` or `SELECT ... FOR SHARE`. InnoDB reads the appropriate current version and places locks on the index records or ranges accessed by the query.

Two `SELECT` statements can query the same row yet see different versions, because they serve different purposes. Consistent reads let a transaction read a stable snapshot; locking reads let a transaction coordinate with concurrent writers and protect a read-then-write decision.

This distinction is especially critical when using MySQL InnoDB at its default `REPEATABLE READ` isolation level. Mixing consistent reads and locking reads within the same transaction can cause the application to observe two different versions of the same row. That is intentional InnoDB behavior, not a data read bug.

## Consistent Reads and MVCC

### Read Views and Row Versions

When a transaction updates a row, InnoDB stores the information needed to reconstruct the older version in the undo log. As a result, a reading transaction can reconstruct the version matching its snapshot without blocking the writing transaction.

For example, an `accounts` table has one row:

| id | balance |
| --- | ---: |
| 10 | 1000000 |

Transaction A begins reading while the balance is `1000000`. Transaction B subsequently updates the balance to `900000` and commits. If A is still using the old snapshot, A's ordinary `SELECT` can continue returning `1000000`. InnoDB retrieves the older version from the undo version chain to satisfy that snapshot.

A consistent read does not place shared row locks on the rows it reads. Therefore, transaction B can update and commit while A is reading from its snapshot. This is how MVCC allows readers and writers to make progress concurrently.

### When Is a Snapshot Created?

When the read view is created depends on the isolation level:

- Under `REPEATABLE READ`, the transaction's read view is typically created on the first consistent read. Subsequent consistent reads in the transaction reuse that same read view.
- Under `READ COMMITTED`, each consistent read creates a fresh read view at the start of the statement. Two `SELECT`s in the same transaction can see different committed states.

Simply calling `START TRANSACTION` does not necessarily create a snapshot immediately in the normal case. If you need a snapshot created immediately upon starting a transaction under `REPEATABLE READ`, MySQL supports `START TRANSACTION WITH CONSISTENT SNAPSHOT`.

Example:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

-- The first consistent read creates the read view.
SELECT balance
FROM accounts
WHERE id = 10;

-- Subsequent consistent reads continue using the transaction's read view.
SELECT balance
FROM accounts
WHERE id = 10;

COMMIT;
```

In this example, if another transaction updates and commits the balance after the first `SELECT`, the current transaction's second `SELECT` still reads the version from the old snapshot.

### Behavior by Isolation Level

| Isolation level | Ordinary Consistent Read in InnoDB |
| --- | --- |
| `READ UNCOMMITTED` | Can read uncommitted versions; does not provide consistent snapshots like higher levels. |
| `READ COMMITTED` | Each `SELECT` creates a fresh snapshot, seeing only data committed before the statement started. |
| `REPEATABLE READ` | Consistent reads within one transaction share the snapshot created on the first consistent read. This is InnoDB's default level. |
| `SERIALIZABLE` | Enforces stricter isolation semantics and can convert plain `SELECT`s into shared locking reads in explicit transactions when autocommit is disabled. Both transaction mode and actual statement must be considered. |

`START TRANSACTION WITH CONSISTENT SNAPSHOT` takes effect immediately under `REPEATABLE READ`; at other isolation levels, this option does not produce the same repeatable snapshot guarantee. Set the isolation level before starting the transaction if you want to control that transaction's behavior.

## Locking Reads: Reading Current Data and Acquiring Locks

A consistent read answers "what does the transaction's snapshot show?". A locking read answers "what current version exists and what locks do I need to coordinate with other transactions?".

InnoDB provides two common forms of locking reads:

```sql
-- Read and place exclusive locks on accessed records.
SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;

-- Read and place shared locks on accessed records.
SELECT balance
FROM accounts
WHERE id = 10
FOR SHARE;
```

`FOR UPDATE` is typically used before a transaction modifies the rows it just read. The exclusive lock prevents other transactions from acquiring conflicting locks to modify or lock that row until the current transaction ends.

`FOR SHARE` allows multiple transactions to hold shared locks on a row simultaneously, while preventing other transactions from acquiring an exclusive lock to modify that row until all shared locks are released. The `FOR SHARE` syntax was introduced in MySQL 8.0; older versions typically used `LOCK IN SHARE MODE`.

A locking read is a current read: it reads the appropriate current data rather than being forced to use the older read view of a consistent read. If a row was updated and committed by another transaction after the current transaction's snapshot was created, `SELECT ... FOR UPDATE` can return the latest committed value.

If the row is currently locked by another transaction with a conflicting lock, the locking read normally waits. After the other transaction commits, InnoDB proceeds to read the current version and acquire the requested lock; if the other transaction rolls back, it proceeds against the remaining state. Waiting behavior can be altered with `NOWAIT` or `SKIP LOCKED` where appropriate.

### How Long Are Locks Held?

Inside an explicit transaction, locks acquired by a locking read are normally held until `COMMIT` or `ROLLBACK`. Keep transactions short and perform only the work requiring protection inside them.

If `autocommit=1` is enabled and you run a standalone `SELECT ... FOR UPDATE`, that statement's transaction ends immediately after the statement; the lock is released when the transaction finishes. To lock a row for reading and then update it in a subsequent statement, both must be placed inside the same transaction:

```sql
START TRANSACTION;

SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;

UPDATE accounts
SET balance = balance - 100000
WHERE id = 10;

COMMIT;
```

If the application uses a connection pool, ensure the transaction actually remains open on the same connection between the locking read and the write statement. Never return the connection to the pool or end the transaction midway through the workflow.

## Consistent Reads and Locking Reads Can See Two Different Versions

This is the most common source of confusion under `REPEATABLE READ`. Consider two sessions accessing `accounts`:

**Session A**

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

-- Creates snapshot and reads balance = 100.
SELECT balance FROM accounts WHERE id = 10;
```

**Session B**

```sql
START TRANSACTION;

UPDATE accounts
SET balance = 150
WHERE id = 10;

COMMIT;
```

**Session A continues**

```sql
-- Consistent read: still reads old snapshot, balance = 100.
SELECT balance FROM accounts WHERE id = 10;

-- Locking read: reads current committed version, balance = 150.
SELECT balance FROM accounts WHERE id = 10 FOR UPDATE;

COMMIT;
```

Within the same transaction A, the two `SELECT` statements can return `100` and `150` respectively. The plain `SELECT` continues using the old read view; `SELECT ... FOR UPDATE` reads the current version and acquires a lock. This is why you should not mix the two read styles arbitrarily when implementing business logic.

Even after the locking read has seen `150`, a subsequent plain `SELECT` in transaction A can still return `100` under `REPEATABLE READ`, because it still uses the old read view. Performing a current read does not refresh the consistent-read snapshot.

Under `READ COMMITTED`, the second plain `SELECT` after B commits creates a fresh snapshot and sees `150`. Even so, a locking read is still required if the application must protect the row against subsequent concurrent updates.

## Using Locking Reads for Read-Then-Write Workflows

### Inventory Check Example

Suppose an application must verify sufficient stock before deducting inventory. If two requests both read quantity `5` using a plain `SELECT`, both could conclude there is enough stock for an order needing `4` items. If they then write values computed in the application layer based on what they read, the result can be wrong.

One approach using a locking read:

```sql
START TRANSACTION;

SELECT quantity
FROM inventory
WHERE product_id = 42
FOR UPDATE;

-- Application verifies quantity >= requested amount.

UPDATE inventory
SET quantity = quantity - 4
WHERE product_id = 42;

COMMIT;
```

`FOR UPDATE` locks the inventory row while the application checks and updates it. Concurrent requests wanting a conflicting lock must wait. Once the first transaction commits, the next request reads the decremented current value and can reject the order if stock is no longer sufficient.

The insufficient-stock branch must end the transaction without updating. In the application, roll back or commit the read-only transaction depending on implementation; the key is not holding the lock any longer once you know the order cannot be placed.

### Conditional Updates Can Be Simpler

Not every read-then-write operation requires a `SELECT ... FOR UPDATE`. If the business rule can be expressed as an atomic `UPDATE` statement, consider letting the database perform the check and update together:

```sql
UPDATE inventory
SET quantity = quantity - 4
WHERE product_id = 42
  AND quantity >= 4;
```

Then inspect the affected row count:

- One row updated: inventory reservation succeeded.
- Zero rows updated: the product does not exist or stock is insufficient; the application determines the appropriate branch via an extra query if needed.

This statement evaluates the condition against the database's value and modifies it in a single locked operation. It eliminates the window between reading the quantity in the application and writing back a value calculated from stale data.

For funds transfers, a conditional update can ensure the source account has enough balance while updating both accounts in the same transaction:

```sql
START TRANSACTION;

UPDATE accounts
SET balance = balance - 500000
WHERE id = 10
  AND balance >= 500000;

-- Application must verify ROW_COUNT() = 1 before crediting the destination account.
UPDATE accounts
SET balance = balance + 500000
WHERE id = 20;

COMMIT;
```

If the source account update does not affect exactly one row, the application must roll back instead of continuing to credit the destination. Real systems must also verify that the destination account exists, the amount is valid, and any other business constraints hold.

### When to Choose Locking Reads, Atomic UPDATEs, or Optimistic Locking?

| Approach | Best Suited When | Considerations |
| --- | --- | --- |
| `SELECT ... FOR UPDATE` | Multiple attributes must be read or multiple conditions checked before deciding to update. | Holds locks while processing; transactions must stay short. |
| `UPDATE ... WHERE condition` | The rule can be expressed in a single conditional update statement. | Check affected row count and handle cases where the condition fails. |
| Optimistic locking with a `version` column | Conflicts are rare and the application can retry when detecting data has changed. | Must check updated row count; conflicts must be handled in business logic. |

Optimistic locking example:

```sql
UPDATE inventory
SET quantity = quantity - 4,
    version = version + 1
WHERE product_id = 42
  AND version = :version_read
  AND quantity >= 4;
```

If the affected row count is `0`, either the version changed or stock was insufficient. The application can re-read and retry per business rules. This approach avoids holding locks while the application processes read data, yet still uses a conditional update to detect contention.

## Record Locks, Gap Locks, and Next-Key Locks

Locking reads in InnoDB do not simply lock an abstract "row." InnoDB places locks on the index records accessed by the execution plan. For queries using a secondary index, locking can also involve the corresponding record in the clustered index.

Three common concepts:

- **Record lock:** locks a specific index record.
- **Gap lock:** locks the gap between index records, preventing other transactions from inserting new index keys into that gap.
- **Next-key lock:** combines a record lock with the gap lock preceding that index record; this is the mechanism commonly used to protect ranges during range scans.

### Locking Based on Search Conditions

Suppose there is a unique index on `id`:

```sql
SELECT *
FROM orders
WHERE id = 100
FOR UPDATE;
```

When the query finds a single matching record via an exact match on a unique index, InnoDB normally needs only a record lock on that record, without locking the preceding gap. This narrows the lock scope.

A range query:

```sql
SELECT *
FROM orders
WHERE created_at >= '2026-01-01'
  AND created_at < '2026-02-01'
FOR UPDATE;
```

When run under `REPEATABLE READ`, InnoDB can use next-key locks across scanned index ranges to prevent other transactions from inserting new values into the protected range. This helps locking reads and writes avoid certain phantoms within the query range.

The actual lock scope depends on the chosen index, search predicates, matched rows, and isolation level. A query lacking an appropriate index can scan and lock far more records than intended. Therefore, inspect execution plans and design indexes for locking queries.

### Effect of READ COMMITTED

Under `READ COMMITTED`, InnoDB generally disables gap locking for searches and range scans, except where needed such as foreign key checks and duplicate key checks. Consequently, statements can encounter phantom rows that `REPEATABLE READ` prevents via next-key locks in corresponding cases.

This does not mean `READ COMMITTED` eliminates all locks. Record locks are still used to protect records being updated or locked via `FOR UPDATE`/`FOR SHARE`. Exact rules also depend on statement type and indexes.

## Locking Reads in Queue Queries

A worker application may need to claim a batch of pending jobs without other workers claiming the same jobs. MySQL 8.0 supports `SKIP LOCKED`:

```sql
START TRANSACTION;

SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY id
LIMIT 10
FOR UPDATE SKIP LOCKED;

-- Application updates the claimed IDs to RUNNING.
UPDATE jobs
SET status = 'RUNNING'
WHERE id IN (101, 102, 103);

COMMIT;
```

In this example, the IDs in `UPDATE` represent the actual list returned by the `SELECT`; illustrative lists must not be hard-coded in the application. `FOR UPDATE` locks the selected jobs. `SKIP LOCKED` causes the worker to skip rows currently locked by another transaction and pick other rows if available.

`SKIP LOCKED` fits job queues because workers do not wait on jobs currently handled by other workers. However, the result is an inconsistent view of the dataset: locked rows are skipped, so never use this syntax for reporting queries or workflows requiring the complete result set.

`NOWAIT` is another option:

```sql
SELECT id, status
FROM jobs
WHERE id = 101
FOR UPDATE NOWAIT;
```

If the row is locked, the statement returns an error immediately instead of waiting. The application can return a busy message or retry later. Both `NOWAIT` and `SKIP LOCKED` are locking-read options in MySQL versions that support them; verify your running MySQL version before using them.

## Deadlocks and Lock Waits When Using Locking Reads

Locks coordinate concurrent writes but can also cause deadlocks. Example:

```text
Transaction A                     Transaction B
--------------                     --------------
Locks account row 10               
                                   Locks account row 20
Waits for account row 20           
                                   Waits for account row 10
```

Each transaction holds a lock needed by the other, forming a wait cycle. InnoDB detects the deadlock and chooses one transaction as the victim to roll back. The application must catch deadlock errors and can retry the entire transaction with appropriate backoff.

Ways to reduce risk:

1. Access multiple rows in the same consistent order across all code paths, such as always locking lower account IDs first.
2. Keep transactions short; never make HTTP calls, send emails, or wait for user input while holding locks.
3. Create appropriate indexes so locking reads scan as few records as possible.
4. Lock only the rows necessary and choose the right isolation level for the business logic.
5. Treat deadlocks and lock waits as normal events in concurrent systems rather than assuming they cannot occur.

Deadlocks and lock wait timeouts are two different error classes. A deadlock causes InnoDB to roll back the victim transaction. A lock wait timeout occurs when waiting for a lock exceeds the limit; by default, InnoDB typically rolls back only the timed-out statement rather than the entire transaction, unless `innodb_rollback_on_timeout` changes that behavior. The application must know what state the transaction remains in and explicitly roll back or retry per policy.

## Common Misconceptions

| Misconception | Actual Behavior |
| --- | --- |
| `START TRANSACTION` always creates a snapshot immediately. | For ordinary consistent reads under `REPEATABLE READ`, the read view is normally created on the first consistent read; early creation can be requested with `WITH CONSISTENT SNAPSHOT`. |
| Plain `SELECT` always reads the latest committed data. | Under `REPEATABLE READ`, it reads the version from the transaction's snapshot. |
| `SELECT ... FOR UPDATE` also uses the old snapshot. | It is a current read that reads appropriate current data while acquiring locks. |
| `SELECT ... FOR UPDATE` blocks all other readers. | It blocks operations requesting conflicting locks; plain consistent reads normally still read snapshot versions via MVCC. |
| `FOR SHARE` allows other transactions to update immediately. | Shared locks conflict with the exclusive locks required for update operations. |
| A standalone locking read keeps locks after finishing. | With autocommit enabled, the transaction ends after the statement and locks are released. |
| `SKIP LOCKED` returns all matching rows. | It skips currently locked rows, so the result is not a complete consistent view. |
| Having `FOR UPDATE` alone locks the exact intended scope. | Indexes and the execution plan determine which index records are scanned and locked; broad queries can lock more than expected. |
| Transaction rollback can undo everything the transaction invoked. | Rollback only undoes transactional resources; it cannot recall HTTP requests, emails, or external filesystem operations. |

## Workflow for Choosing a Read Mode

Before writing a query, identify your goal:

1. If you only need to read data for display or calculation against a snapshot, use a plain `SELECT` and understand the isolation level's snapshot rules.
2. If you need to read and then decide how to modify those exact rows, consider `SELECT ... FOR UPDATE` within a short transaction.
3. If you only need to modify data under a condition expressible in SQL, prefer a conditional `UPDATE ... WHERE ...` and check affected rows.
4. If contention is rare and changes can be detected, consider optimistic locking with a version column.
5. If processing a multi-worker queue, consider `FOR UPDATE SKIP LOCKED` alongside a lease/stuck-job recovery mechanism.
6. If a query locks a range, inspect indexes and next-key locks to understand the impact on concurrent transactions.

Keep operations requiring shared consistency within the same transaction, verify the connection's effective isolation level, and never hold locks longer than necessary.

## Practice Exercise

Suppose an `inventory` table has `product_id` as primary key, `quantity` as remaining stock, and `version` as version number. Two concurrent requests attempt to buy 4 items while current stock is 5.

1. If both requests use plain `SELECT quantity` under `REPEATABLE READ`, why can both read quantity 5?
2. If each request uses `SELECT quantity ... FOR UPDATE`, at what point will the second transaction observe the data after the first transaction commits?
3. Write a conditional `UPDATE` statement that deducts stock only when `quantity >= 4`, and explain how to use the affected row count.
4. Write an `UPDATE` statement using `version` to detect that another request updated first.
5. If workers claim jobs via `FOR UPDATE SKIP LOCKED`, why is the result unsuitable for a reporting screen that must count all `READY` jobs?

One solution uses `UPDATE inventory SET quantity = quantity - 4 WHERE product_id = ? AND quantity >= 4` and checks that exactly one row was updated. If more data must be read and rows held while deciding, use `SELECT ... FOR UPDATE` in the same transaction. If using optimistic locking, add `version = :expectedVersion` to the condition and increment version in the update. Every approach must handle contention cases based on the actual outcome returned by the database.

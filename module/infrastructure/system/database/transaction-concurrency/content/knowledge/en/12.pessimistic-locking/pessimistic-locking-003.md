# SELECT FOR UPDATE and Variants to Cross-Check by DBMS

When a transaction needs to read data and then decide whether to update it, reading a consistent snapshot alone may not suffice. Another transaction can modify the row after we read it but before we write. `SELECT ... FOR UPDATE` solves this common scenario by reading rows and requesting write locks on the selected rows, forcing other transactions to wait when they attempt to update or acquire conflicting locks on them.

However, `SELECT FOR UPDATE` does not behave identically across every DBMS. PostgreSQL, MySQL/InnoDB, and Oracle support locking reads with their own syntax. SQL Server uses table hints in the `SELECT` statement, whereas SQLite does not provide row locking via `SELECT FOR UPDATE`. Lock scope, waiting behavior, the ability to skip locked rows, and handling of non-existent rows also differ.

This lesson focuses on active locking within a transaction and the aspects you must check when porting statements across database management systems.

## 1. What Problem Does `SELECT FOR UPDATE` Solve?

Suppose an account has a balance of 100. Two concurrent requests attempt to withdraw money. If both transactions read the balance of 100 without locking the row, both may decide the balance is sufficient and write results based on the same stale value.

A problematic execution schedule:

```text
T1: read balance = 100
T2: read balance = 100
T1: compute balance after withdrawing 80 = 20
T2: compute balance after withdrawing 70 = 30
T1: write balance = 20, COMMIT
T2: write balance = 30, COMMIT
```

The final balance is 30, even though the two withdrawals totaled 150. One update was overwritten. This is a lost update caused by an unsynchronized read-then-write workflow.

With a locking read, T1 locks the account row before checking the balance. T2 must wait to acquire the conflicting lock. Only after T1 commits does T2 continue and inspect the data according to the DBMS's current-read behavior. T2 will observe the new balance or receive a conflict/serialization error depending on the isolation level and product.

Conceptual SQL example:

```sql
BEGIN;

SELECT balance
FROM account
WHERE account_id = 42
FOR UPDATE;

-- The application checks balance and executes UPDATE if funds are sufficient.
UPDATE account
SET balance = balance - 80
WHERE account_id = 42;

COMMIT;
```

The crucial point is that `SELECT ... FOR UPDATE` and `UPDATE` must belong to the same transaction. If the transaction ends immediately after the `SELECT`, the lock is released before the update runs and synchronization is no longer guaranteed.

## 2. Which Locks Are Acquired and How Long Are They Held?

In the row-locking model, `FOR UPDATE` requests an exclusive lock on the selected rows. Internal lock names and implementations vary, but the general meaning is that another transaction cannot simultaneously acquire a conflicting lock to update the same row.

Typically:

1. The transaction begins.
2. The locking read finds matching rows and requests locks.
3. If a row already has a conflicting lock held by another transaction, the statement waits or returns an error depending on options.
4. The transaction reads values, validates business rules, and performs modifications.
5. `COMMIT` or `ROLLBACK` ends the transaction and releases the corresponding locks.

Another transaction can still read the row using a non-locking read mechanism, depending on isolation level and MVCC. `FOR UPDATE` primarily coordinates operations that require conflicting locks; do not assume every other `SELECT` must wait.

Locks typically persist until the end of the transaction, though details regarding savepoints, cursors, autocommit, and isolation levels vary. In particular, if autocommit is enabled and a locking read is executed as a standalone statement, the transaction may end right after the statement, leaving no lock held for subsequent steps. Explicitly open a transaction whenever a lock must span multiple statements.

## 3. PostgreSQL

PostgreSQL supports multiple row lock levels via locking clauses:

```sql
SELECT ...
FOR UPDATE;

SELECT ...
FOR NO KEY UPDATE;

SELECT ...
FOR SHARE;

SELECT ...
FOR KEY SHARE;
```

These modes differ in strength:

- **`FOR UPDATE`:** strong lock; prevents other transactions from locking the row in conflicting modes, updating, or deleting it.
- **`FOR NO KEY UPDATE`:** weaker update lock than `FOR UPDATE`; suitable when an update does not modify key columns referenced by foreign keys.
- **`FOR SHARE`:** allows other transactions to also acquire shared locks, while blocking operations requiring conflicting update locks.
- **`FOR KEY SHARE`:** lighter lock; mainly protects identifier keys from deletion or changes affecting foreign key references.

You can specify which table to lock in a join query using `OF`:

```sql
BEGIN;

SELECT o.order_id, o.status, c.customer_name
FROM orders AS o
JOIN customer AS c ON c.customer_id = o.customer_id
WHERE o.order_id = 9001
FOR UPDATE OF o;

UPDATE orders
SET status = 'PROCESSING'
WHERE order_id = 9001;

COMMIT;
```

`FOR UPDATE OF o` restricts row locking to the `orders` table aliased as `o`. Without `OF`, the locking clause may apply to rows from every applicable table in the query. Locking only the table being updated avoids blocking unrelated operations on joined tables.

### Not Waiting or Skipping Locked Rows

PostgreSQL supports `NOWAIT` and `SKIP LOCKED`:

```sql
-- Return an error immediately if the row to lock is held by another transaction.
SELECT *
FROM inventory
WHERE item_id = 12
FOR UPDATE NOWAIT;
```

```sql
-- Skip locked rows and return rows that can be locked.
SELECT job_id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at
FOR UPDATE SKIP LOCKED;
```

- `NOWAIT` fits when the application wants immediate feedback that a resource is busy instead of waiting.
- `SKIP LOCKED` is useful for multiple workers pulling jobs from a queue. Each worker can grab rows not already locked by other workers.

`SKIP LOCKED` deliberately produces an inconsistent view of the row set because it skips some rows. This behavior is suitable for queues or work-distribution tasks, but usually inappropriate for reporting queries or business condition checks that must inspect the entire dataset.

PostgreSQL locks the rows returned by the query. Locking clauses cannot be applied directly to certain query forms such as queries with `GROUP BY`, aggregates, `DISTINCT`, or set operations. If you need to lock source rows, design a query that selects specific rows first, or lock an appropriate coordinator row.

At the `SERIALIZABLE` level, PostgreSQL also uses Serializable Snapshot Isolation (SSI) to track read/write dependencies. This mechanism can detect schedules at risk of non-serializability and abort a transaction, rather than relying solely on `FOR UPDATE`. Explicit row locking and SSI address related concerns but do not completely replace each other.

## 4. MySQL with InnoDB

In MySQL using InnoDB, a locking read typically takes the form:

```sql
START TRANSACTION;

SELECT balance
FROM account
WHERE account_id = 42
FOR UPDATE;

UPDATE account
SET balance = balance - 80
WHERE account_id = 42;

COMMIT;
```

For shared locking reads, MySQL 8.0 supports the syntax:

```sql
SELECT *
FROM product
WHERE product_id = 12
FOR SHARE;
```

`LOCK IN SHARE MODE` is the older syntax still seen in legacy code and documentation. When writing new code on a supported version, `FOR SHARE` is the form to consider. Verify the actual MySQL version before using newer options.

### `NOWAIT` and `SKIP LOCKED`

MySQL 8.0 supports these two options for locking reads:

```sql
SELECT *
FROM inventory
WHERE item_id = 12
FOR UPDATE NOWAIT;
```

```sql
SELECT job_id, payload
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

`NOWAIT` returns an error if the lock cannot be acquired immediately. `SKIP LOCKED` skips rows currently locked by other transactions. Like PostgreSQL, the `SKIP LOCKED` pattern fits multi-worker queues, not computing sums or drawing conclusions that must cover all matching rows.

### Index Record Locks, Gap Locks, and Next-Key Locks

InnoDB has an important distinction: the lock scope can be broader than the returned rows. Locking reads lock index records traversed during query execution. For a range query at the default `REPEATABLE READ` isolation level, InnoDB may use **next-key locks**, combining an index record lock with a lock on the preceding gap. Gap locks help prevent other transactions from inserting a new index key into the protected gap.

Example:

```sql
START TRANSACTION;

SELECT *
FROM reservation
WHERE room_id = 7
  AND start_time >= '2026-11-15 10:00:00'
  AND start_time <  '2026-11-15 11:00:00'
FOR UPDATE;

-- Check and create the reservation within the same transaction.
COMMIT;
```

Actual lock scope depends on indexes, search predicates, the execution plan, and the isolation level. A suitable index helps InnoDB bound the records scanned and locked. If a query scans a large range or cannot use an appropriate index, it may lock far more records than expected.

At `READ COMMITTED`, InnoDB generally disables gap locking for ordinary index searches and scans; exceptions remain, such as foreign key checks and duplicate key checks. Therefore, do not assume a locking read on a predicate will always block every matching insert. Check the isolation level and documentation for the running version.

A locking read in InnoDB is also a **current read**: it reads the current version according to locking rules, unlike a consistent nonlocking read that reads a snapshot. This matters when a transaction has already executed a snapshot query earlier and then runs `FOR UPDATE`.

### Lock Scope in Nested Queries

In MySQL, an outer query's locking clause does not automatically lock rows read inside a subquery. If the subquery also needs locking, place the locking clause in the subquery itself. Similarly, when joining multiple tables, verify clearly which tables are locked and which are merely read.

## 5. Oracle Database

Oracle uses `SELECT ... FOR UPDATE` syntax with its own waiting options:

```sql
SELECT balance
FROM account
WHERE account_id = 42
FOR UPDATE;
```

By default, the statement can wait when a row is locked by another transaction. Oracle supports:

```sql
-- Do not wait if the row is locked.
SELECT *
FROM inventory
WHERE item_id = 12
FOR UPDATE NOWAIT;
```

```sql
-- Wait at most the specified number of seconds.
SELECT *
FROM inventory
WHERE item_id = 12
FOR UPDATE WAIT 5;
```

```sql
-- Skip locked rows.
SELECT *
FROM job_queue
WHERE status = 'READY'
FOR UPDATE SKIP LOCKED;
```

Oracle also supports `FOR UPDATE OF ...` to specify a column belonging to the table whose rows should be locked in a join query:

```sql
SELECT o.order_id, o.status, c.customer_name
FROM orders o
JOIN customer c ON c.customer_id = o.customer_id
WHERE o.order_id = 9001
FOR UPDATE OF o.status NOWAIT;
```

The list after `OF` identifies the table whose rows are locked; it does not mean locking only the `status` column value. When working with joins, use this syntax to clarify the target table.

Oracle imposes restrictions on `FOR UPDATE`. You cannot arbitrarily combine a locking clause with constructs such as `DISTINCT`, aggregate functions, `GROUP BY`, set operators, or certain complex views. If a query needs to aggregate data, separate the computation from locking the source rows, or lock a coordinator row.

`SKIP LOCKED` is often used to build multi-consumer queues. Each consumer selects and locks ready rows, skipping rows currently handled by other consumers. Update the status and commit within the same transaction so another worker does not pick up the same job again.

## 6. SQL Server: Using Table Hints Instead of `FOR UPDATE`

SQL Server does not support `SELECT ... FOR UPDATE` syntax. The equivalent approach commonly uses table hints in the `FROM` clause:

```sql
BEGIN TRANSACTION;

SELECT balance
FROM dbo.Account WITH (UPDLOCK, ROWLOCK)
WHERE account_id = 42;

UPDATE dbo.Account
SET balance = balance - 80
WHERE account_id = 42;

COMMIT TRANSACTION;
```

- **`UPDLOCK`:** requests update locks when reading. Update locks prevent certain deadlocks caused by multiple transactions acquiring shared locks and simultaneously attempting to upgrade to exclusive locks. Locks are held for the transaction scope.
- **`ROWLOCK`:** requests preferring row-level locks. This is a hint to the lock manager, not an absolute guarantee that only row locks are taken.
- **`HOLDLOCK`:** holds locks with `SERIALIZABLE` semantics on the hinted table for the duration of the transaction. It can produce key-range locks to protect predicates when indexes and query plans support them.
- **`READPAST`:** skips certain locked rows, often used for queues; it does not skip every kind of lock, such as page locks.
- **`NOWAIT`:** returns an error immediately if it must wait on a lock for the hinted table; `SET LOCK_TIMEOUT 0` can also configure waiting behavior at the session level.

Example of pulling a job from a queue:

```sql
BEGIN TRANSACTION;

;WITH next_job AS (
    SELECT TOP (1) job_id, status
    FROM dbo.JobQueue WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE status = 'READY'
    ORDER BY created_at
)
UPDATE next_job
SET status = 'PROCESSING'
OUTPUT inserted.job_id;

COMMIT TRANSACTION;
```

This pattern uses an update lock so other workers cannot simultaneously claim the selected row, `READPAST` to skip locked rows, and updates the status immediately within the transaction. Syntax and table hint combinations must be verified against the SQL Server version and actual query structure.

If a condition over a range must be protected, consider `HOLDLOCK` or the `SERIALIZABLE` isolation level. Simply adding `UPDLOCK` on existing rows does not automatically protect non-existent rows. Key-range locks depend on the search predicate and the indexes used.

## 7. SQLite: No Row Locking via `SELECT FOR UPDATE`

SQLite does not support `SELECT ... FOR UPDATE` syntax and does not provide row-level locking like PostgreSQL or InnoDB. SQLite coordinates writes at the database/file level; only one writer can write at a time.

If a transaction knows ahead of time that it will read and then write, it can begin with:

```sql
BEGIN IMMEDIATE;

SELECT balance
FROM account
WHERE account_id = 42;

UPDATE account
SET balance = balance - 80
WHERE account_id = 42;

COMMIT;
```

`BEGIN IMMEDIATE` requests permission to start a write transaction right from the beginning. If another writer is active, the statement may wait according to the busy timeout or return `SQLITE_BUSY`. This avoids the situation where a transaction begins reading in deferred mode and later fails to upgrade to a writer because another transaction already claimed the write lock.

SQLite also has `BEGIN EXCLUSIVE`. The difference from `BEGIN IMMEDIATE` depends on the journal mode: in rollback-journal mode, an exclusive transaction blocks other readers too; in WAL mode, `IMMEDIATE` and `EXCLUSIVE` behave similarly with respect to claiming writer access. Regardless of mode, this is database-level writer coordination, not locking an individual row.

## 8. Quick Comparison by DBMS

| DBMS | Common explicit locking method | Non-waiting / skip rows | Key caveats |
| --- | --- | --- | --- |
| PostgreSQL | `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, `FOR KEY SHARE` | `NOWAIT`, `SKIP LOCKED` | `OF table` limits which table is locked; SSI in Serializable detects dangerous dependencies; row locks do not lock non-existent rows |
| MySQL/InnoDB | `FOR UPDATE`, `FOR SHARE` | `NOWAIT`, `SKIP LOCKED` on supported versions | Locking reads require a transaction; current read; lock scope depends on indexes, isolation level, and next-key/gap locks |
| Oracle | `FOR UPDATE` and `OF` | `NOWAIT`, `WAIT n`, `SKIP LOCKED` | Has restrictions when combined with aggregates, `DISTINCT`, `GROUP BY`, and certain views |
| SQL Server | `UPDLOCK`, combined with `ROWLOCK`, `HOLDLOCK`, or `READPAST` depending on goal | `NOWAIT`, `READPAST` | No `FOR UPDATE` syntax; table hints and key-range locks depend on transaction, isolation, and indexes |
| SQLite | `BEGIN IMMEDIATE` before reading/writing | Busy timeout / `SQLITE_BUSY` | No row locks; only one writer at a time |

Do not copy statements verbatim between DBMSs merely because they share keywords like `UPDATE` or `LOCK`. Cross-check syntax, isolation levels, lock scope, and lock release conditions.

## 9. Non-Existent Rows and Search Predicates

A common misconception is believing `SELECT ... FOR UPDATE` locks the search predicate itself. In practice, across many DBMSs, a locking read locks the rows actually found. If the result is empty, there is no row lock on any specific row.

Email check example:

```sql
BEGIN;

SELECT user_id
FROM app_user
WHERE email = 'mai@example.com'
FOR UPDATE;

-- If no row exists, the application inserts a new user.
INSERT INTO app_user(email)
VALUES ('mai@example.com');

COMMIT;
```

Two transactions can both observe no row for that email and both attempt to insert. The proper protection is a `UNIQUE(email)` constraint paired with handling duplicate/unique violation errors. `FOR UPDATE` on an empty result does not replace a unique constraint.

Gap locking is a major difference across engines:

- PostgreSQL row locks do not lock a non-existent value. At `SERIALIZABLE`, SSI can detect predicate dependencies and abort a transaction; SSI's predicate locks are not row locks that block inserts in the usual sense.
- InnoDB may use gap or next-key locks for range scans, especially at `REPEATABLE READ`, depending on indexes and execution plans. This is not a universal guarantee for every query and every isolation level.
- Oracle `FOR UPDATE` locks selected rows; if there are no rows, there is no row lock for a future row. Constraints or other coordination mechanisms may be needed.
- SQL Server `SERIALIZABLE`/`HOLDLOCK` can use key-range locks to prevent inserts matching a predicate when the query and indexes allow it.
- SQLite acquires writer access at the database level via `BEGIN IMMEDIATE`, so another writer transaction must wait, but there is no row-level predicate lock.

If a business rule depends on a time interval, row count, or dataset, consider predicate and aggregate problems as well. You may need Serializable isolation, suitable constraints, or a shared coordinator row rather than locking only existing rows.

## 10. Safe Usage Patterns in Applications

### Reading and Updating a Single Row

Basic pattern for an existing row:

```sql
BEGIN;

SELECT quantity
FROM inventory
WHERE product_id = 501
FOR UPDATE;

-- The application confirms quantity is large enough.
UPDATE inventory
SET quantity = quantity - 2
WHERE product_id = 501;

COMMIT;
```

If no row exists, the application must handle the missing-product case. If the rule forbids negative quantities, add a constraint such as `CHECK (quantity >= 0)` if the DBMS supports and can express the condition.

### Locking Multiple Rows in the Same Order

If a transaction needs to lock multiple accounts, all transfer flows should lock in a consistent order, such as ascending account ID:

```sql
BEGIN;

SELECT account_id, balance
FROM account
WHERE account_id IN (100, 200)
ORDER BY account_id
FOR UPDATE;

-- Check and update both accounts.
COMMIT;
```

Consistent lock ordering reduces the risk of two transactions holding locks in opposite orders and waiting on each other. How to express this and how strongly lock ordering is guaranteed depend on the engine; if strict control is needed, rows can be locked one by one in order within the transaction.

### Using `SKIP LOCKED` for Queues

For a queue, a worker can fetch one ready row, lock it, transition its status, and commit:

```sql
BEGIN;

SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at
FOR UPDATE SKIP LOCKED;

UPDATE job_queue
SET status = 'PROCESSING'
WHERE job_id = :job_id;

COMMIT;
```

This is a general pattern for PostgreSQL, MySQL/InnoDB, or Oracle with syntax and single-row limiting adjustments per engine. SQL Server typically uses `UPDLOCK` combined with `READPAST`; SQLite requires a different queue model since it allows only one writer.

Update the status inside the same transaction that locks the row. If you only read the ID and commit, another worker could pick the same ID after the lock is released. After committing, process the job outside the transaction if possible; avoid holding locks while calling slow services or waiting on users.

## 11. Lock Waits, Timeouts, Deadlocks, and Retries

Active locking increases the predictability of read-then-write operations, but it also creates wait times. The longer a transaction holds locks, the more other transactions can be blocked.

Some practical guidelines:

1. Open the transaction right before the read/write section requiring synchronization and commit promptly upon completion.
2. Never hold locks while calling APIs, sending emails, waiting on users, or doing time-consuming work outside the database.
3. Lock rows in the same order across all processing paths to reduce deadlocks.
4. Choose appropriate indexes so queries lock only the necessary scope, especially in InnoDB and SQL Server.
5. Use `NOWAIT` when the application can immediately report busy; use `SKIP LOCKED` for queues when skipping rows in progress is valid business behavior.
6. Monitor lock waits, long-running transactions, deadlocks, and timeouts in production.

Deadlocks can still happen. For example, T1 locks row A and then needs B, while T2 locks B and then needs A. The DBMS usually detects the wait cycle and selects one transaction as a rollback victim. Applications should handle deadlock or serialization failures by rolling back and retrying the entire transaction when the operation can be safely retried.

Do not retry infinitely. Use a bounded retry count and appropriate backoff. For side effects outside the database, ensure idempotency or post-commit event emission so retries do not produce duplicate side effects.

## 12. Checklist When Porting Across DBMSs

Before porting a flow that uses `SELECT FOR UPDATE` to another engine, answer these questions:

- Does the target engine support `FOR UPDATE` syntax, or does it require table hints or a different transaction mode?
- Is a transaction actually kept open across the entire read, check, and update flow? Does autocommit release locks prematurely?
- Which rows does the query lock in a join? Do you need `OF table` or hints on the exact target table?
- If the result is empty, is there any mechanism protecting the predicate or gap? Are `UNIQUE`, exclusion constraints, Serializable, or a guard row needed?
- What is the current isolation level? How does the engine use snapshot reads, current reads, row locks, gap/next-key locks, or key-range locks?
- When a lock cannot be acquired, should the application wait, fail immediately, or skip rows? Are `NOWAIT`, `WAIT n`, `SKIP LOCKED`, `READPAST`, or timeouts needed?
- Does the query use aggregates, `DISTINCT`, `GROUP BY`, subqueries, or views that restrict locking clauses?
- How are deadlocks, lock timeouts, serialization failures, and unique violations translated into application behavior?

## 13. Key Takeaways

- `SELECT FOR UPDATE` is a locking read used to hold locks on selected rows within a transaction, typically supporting read-then-update workflows.
- Locks are retained across statements until the transaction commits or rolls back; avoid autocommit ending the transaction too early.
- PostgreSQL, MySQL/InnoDB, and Oracle share `FOR UPDATE` syntax but differ in lock modes, lock scope, timeouts, and query restrictions.
- SQL Server uses table hints such as `UPDLOCK`, `HOLDLOCK`, `READPAST`, and `ROWLOCK`; SQLite uses `BEGIN IMMEDIATE` and has no row-level `FOR UPDATE`.
- `NOWAIT` returns an error when a lock cannot be acquired immediately; `SKIP LOCKED` skips locked rows and typically fits queues.
- Locking existing rows does not automatically protect non-existent rows or arbitrary predicates. Gap/next-key locks and key-range locks depend on the engine, isolation level, indexes, and execution plans.
- Constraints, Serializable isolation, or a shared coordinator row may be necessary to enforce business conditions spanning multiple rows.
- Active locking does not eliminate deadlocks. Keep transactions short, keep lock ordering consistent, and handle bounded retries in the application.

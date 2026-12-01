# Locking Reads to Protect Read–Check–Update Sequences

A business operation often consists of more than a single write statement. The application may have to **read the current state, check a condition, and only then update the data**. For example, before deducting inventory to confirm an order, the system must read the remaining quantity and verify that it is sufficient to satisfy the request.

If two transactions execute this sequence concurrently, both may read the same stale value and both conclude that the condition still holds. As a result, the final writes can violate business rules. One way to protect against this is to use a **locking read**: the transaction acquires a lock on the data to be checked while reading it, holds the lock throughout the check and update, and only releases the lock when the transaction ends.

In SQL, the common syntax is `SELECT ... FOR UPDATE`. Its exact semantics and lock scope depend on the DBMS, isolation level, and indexes. Therefore, it is necessary to understand both the principle and how the specific database management system implements it.

## 1. The Problem: A Read–Check–Update Sequence Can Be Interleaved

Suppose the `inventory` table stores sellable product quantities:

| product_id | available |
|---:|---:|
| 42 | 5 |

Two customers almost simultaneously place orders for 4 units each. Every request must guarantee that inventory remains non-negative.

A naive implementation is:

1. Read `available`.
2. Check `available >= quantity`.
3. If sufficient, write `available = available - quantity`.

If both transactions read the value `5` before either updates it, both pass the check. Afterward, they can both confirm two orders even though total demand is 8 while inventory only has 5.

Illustrative execution schedule:

```text
T1: read available = 5
T2: read available = 5
T1: check 5 >= 4  → passes
T2: check 5 >= 4  → passes
T1: write available = 1
T2: write based on the previously read value
```

Depending on how the update statement is written and the DBMS's concurrency control mechanism, the outcome can be a lost update, two orders both being confirmed, or one transaction failing. Regardless of the specific symptom, the design flaw lies in the fact that **a business decision was made from a value that could become stale before the update completed**.

## 2. What Is a Locking Read?

An ordinary read query may simply retrieve data via snapshot/MVCC without holding a lock that prevents another transaction from updating that row. A locking read asks the DBMS to simultaneously lock the rows read according to the specified lock mode.

With the statement:

```sql
SELECT available
FROM inventory
WHERE product_id = 42
FOR UPDATE;
```

the transaction requests an appropriate lock to protect the inventory row from conflicting updates while the transaction is processing. Another transaction attempting to update or acquire a conflicting lock on that row usually must wait until the lock is released, or receive an error if the query uses a non-waiting mode.

Locks are held at the transaction level. The completion of the `SELECT` statement does not mean the lock has been released. The lock is generally released when the transaction finishes its `COMMIT` or `ROLLBACK`.

### Differences Between an Ordinary Read and a Locking Read

| Characteristic | Ordinary read | Locking read `FOR UPDATE` |
|---|---|---|
| Purpose | Observe data | Read data in preparation for modification or to protect a decision |
| Requests a conflicting lock on read rows? | Typically not in a way that blocks another transaction's writes in MVCC | Yes, according to the DBMS lock mode |
| Can writes to the same row be blocked? | Not necessarily | Usually must wait until the lock is released |
| Protection duration | Per DBMS snapshot or read rules | Typically lasts until the transaction ends |

Do not infer that every `SELECT` uses no locks or that every `SELECT ... FOR UPDATE` behaves identically across all DBMSs. The table above describes the general concept; details depend on the database engine and isolation level.

## 3. Protecting the Entire Read–Check–Update Sequence

A locking read is only useful when it resides in the same transaction as the check step and the update step. The processing pattern is:

1. Start a transaction.
2. Read the rows to check using a locking read.
3. Check the business condition based on the read value while the lock remains active.
4. If the condition holds, update the data.
5. Commit to publish the result and release the lock; if the condition fails or an error occurs, roll back.

Example in PostgreSQL at `READ COMMITTED`:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 42
FOR UPDATE;

-- The application reads the returned value.
-- If available >= 4, execute the UPDATE.

UPDATE inventory
SET available = available - 4
WHERE product_id = 42;

COMMIT;
```

The SQL snippet illustrates the order of operations; in a real application, the `UPDATE` is executed only when the read value satisfies the condition. If stock is insufficient, the application ends the transaction without deducting inventory.

The key point is that `SELECT ... FOR UPDATE`, the check step, and `UPDATE` must belong to **the same transaction**. If the application runs `SELECT ... FOR UPDATE` in one transaction and immediately commits, then opens another transaction to check and update, the lock was released too early and the sequence has a concurrency race window again.

### Two Transactions Ordering Concurrently

Suppose `available = 5`, and both `T1` and `T2` want to order 4 units.

| Step | Transaction T1 | Transaction T2 | Result |
|---:|---|---|---|
| 1 | `BEGIN` | | |
| 2 | `SELECT ... FOR UPDATE` | | T1 acquires lock on product 42 row |
| 3 | Read `available = 5` | `BEGIN` | |
| 4 | Check `5 >= 4` | `SELECT ... FOR UPDATE` | T2 must wait for T1's lock |
| 5 | Write `available = 1` | Waiting | |
| 6 | `COMMIT` | Waiting | T1 releases lock |
| 7 | | Resumes and reads current state per DBMS semantics | T2 sees `available = 1` in this example case |
| 8 | | Check `1 >= 4` fails; ends transaction | T2 does not confirm the order |

Because of the lock, the two transactions cannot simultaneously make decisions based on the same inventory state and modify that row concurrently. T1 finishes first; T2 proceeds afterward and must inspect the current value.

In PostgreSQL under `READ COMMITTED`, a locking read waiting on another transaction updating a row will lock the new row version after the other transaction finishes, provided the row still satisfies the query condition. Under other isolation levels or DBMSs, the transaction may receive a serialization error or require a retry. The application must handle errors according to the specific system's semantics.

## 4. Complete Example with Condition Handling

The following pseudocode makes the business branches explicit. It is not PL/SQL syntax or a specific language; its goal is to clarify transaction boundaries:

```text
BEGIN TRANSACTION

row = SELECT available
      FROM inventory
      WHERE product_id = 42
      FOR UPDATE

IF row does not exist:
    ROLLBACK
    report product does not exist

ELSE IF row.available < requested_quantity:
    ROLLBACK
    report insufficient stock

ELSE:
    UPDATE inventory
    SET available = available - requested_quantity
    WHERE product_id = 42

    INSERT INTO orders (...)
    COMMIT
```

In practice, deducting inventory and creating the order generally belong in the same transaction to avoid a state where stock is deducted without an order, or an order is created without deducting stock. If any step fails, a rollback undoes the changes inside the transaction.

If the application calls external services, sends emails, or performs non-rollbackable actions while holding locks, lock hold times can stretch out and reduce concurrency. Limit the transaction to the database work that needs protection; external side effects are typically handled via an outbox or another suitable mechanism after the transaction commits.

## 5. Which Rows Does the Lock Protect?

`SELECT ... FOR UPDATE` generally locks the actual rows queried and selected according to the DBMS's mechanism. It does not automatically mean that the entire table or every row that might appear in the future is locked.

For example:

```sql
SELECT available
FROM inventory
WHERE product_id = 42
FOR UPDATE;
```

This query targets locking the row with `product_id = 42`. Another query on `product_id = 99` can proceed normally if no other lock or constraint creates a conflict.

### When a Query Finds No Rows

Suppose an application wants to ensure each email can only be registered once:

1. Query the table to verify the email does not exist yet.
2. If no row is found, insert the new email.

If `SELECT ... FOR UPDATE` returns zero rows, you cannot assume it locked an "empty slot" so that another transaction cannot insert the same email. In PostgreSQL, row locking does not lock a non-existent row; in InnoDB, gap/next-key locking can protect a key range under certain conditions, depending on isolation level, indexes, and query shape.

For uniqueness rules, use a `UNIQUE` constraint/index as the final line of defense. The application can attempt the insert and handle a unique constraint violation error. If a broader workflow needs serialization, you can lock an existing parent/guard row or use an appropriate serializable mechanism.

### Querying a Set of Rows or a Range

A condition such as:

```sql
SELECT *
FROM booking
WHERE room_id = 7
  AND start_time < :new_end
  AND end_time > :new_start
FOR UPDATE;
```

can be used to lock existing bookings overlapping a new time slot. However, if zero rows are returned, or another transaction can insert a new row matching the condition, locking existing rows may not protect the invariant "no two bookings overlap in time."

This is the range/predicate lock and phantom problem. Depending on the DBMS, you may need range/gap locks, exclusion constraints, locking a row representing the room, or Serializable isolation. You must verify the specific mechanism rather than assuming `FOR UPDATE` always locks all future rows matching the predicate.

## 6. Locking Reads and MVCC

In a system using MVCC (Multi-Version Concurrency Control), an ordinary read query typically retrieves a consistent version without waiting on another transaction's write locks. This improves read concurrency.

A locking read serves a different purpose: a transaction reading in order to make an update decision needs to protect the row it just read from conflicting modifications until the decision completes. Therefore, `SELECT ... FOR UPDATE` is typically a form of **current/locking read** per DBMS semantics, rather than simply reading an unlocked older snapshot.

Example of the difference:

- Ordinary `SELECT`: reads data per snapshot/MVCC rules; another transaction can update the same row without necessarily waiting on the reader.
- `SELECT ... FOR UPDATE`: requests a row lock; another transaction wanting to update that row usually must wait, or the current transaction must handle conflicts.

MVCC and locking are not mutually exclusive. A DBMS can use MVCC for ordinary reads while still using locks to coordinate updates, locking reads, or other constraints.

## 7. Syntax and Differences Across DBMSs

### PostgreSQL

Example:

```sql
BEGIN;

SELECT available
FROM inventory
WHERE product_id = 42
FOR UPDATE;

UPDATE inventory
SET available = available - 4
WHERE product_id = 42;

COMMIT;
```

PostgreSQL supports multiple row lock modes, including `FOR UPDATE`, `FOR NO KEY UPDATE`, `FOR SHARE`, and `FOR KEY SHARE`. The appropriate mode depends on the kinds of changes to prevent. `FOR UPDATE` is the strong choice commonly used when preparing to update a row.

`NOWAIT` can request the query to fail immediately if the lock cannot be acquired; `SKIP LOCKED` skips currently locked rows. These two options are useful for certain queue-processing workflows, but do not replace protecting a business invariant that requires reading the full dataset.

### MySQL with InnoDB

InnoDB supports locking reads inside a transaction:

```sql
START TRANSACTION;

SELECT available
FROM inventory
WHERE product_id = 42
FOR UPDATE;

UPDATE inventory
SET available = available - 4
WHERE product_id = 42;

COMMIT;
```

InnoDB also supports `FOR SHARE` for shared locking reads. Row locks and range locks may be applied differently depending on isolation level, indexes, and search predicates. A query using an appropriate index typically helps the DBMS lock only the necessary scope and reduce the number of locked rows.

### SQL Server

SQL Server does not use `SELECT ... FOR UPDATE` syntax the way PostgreSQL/MySQL do. Applications typically control locking behavior with table hints such as `UPDLOCK`, sometimes combined with `HOLDLOCK` or an appropriate isolation level:

```sql
BEGIN TRANSACTION;

SELECT available
FROM dbo.inventory WITH (UPDLOCK, HOLDLOCK)
WHERE product_id = 42;

-- Check condition and update within the same transaction.

UPDATE dbo.inventory
SET available = available - 4
WHERE product_id = 42;

COMMIT TRANSACTION;
```

This is an illustrative example, not a locking formula applicable to every query. Table hints alter how SQL Server acquires and retains locks; verify lock scope, isolation level, and execution plans on the real system.

## 8. NOWAIT and SKIP LOCKED

These two options change how a query reacts when a row is currently locked by another transaction.

### NOWAIT

`NOWAIT` requests not waiting for locks. If a lock cannot be acquired immediately, the query returns an error so the application can decide how to proceed:

```sql
SELECT available
FROM inventory
WHERE product_id = 42
FOR UPDATE NOWAIT;
```

This option fits when the application wants fast feedback or to retry later. Lock acquisition failure must be handled at the transaction level; depending on the DBMS, the transaction may need a rollback before continuing.

### SKIP LOCKED

`SKIP LOCKED` skips rows that are currently locked:

```sql
SELECT job_id
FROM job_queue
WHERE status = 'READY'
ORDER BY created_at
LIMIT 1
FOR UPDATE SKIP LOCKED;
```

This pattern is useful when multiple workers pull independent tasks from a queue: one worker can select another row instead of waiting for a row currently handled by another worker.

However, `SKIP LOCKED` is inappropriate when business logic requires reading the complete dataset to check an aggregate condition. Skipping locked rows can cause the application to decide based on an incomplete dataset. For example, do not use it to check "whether at least one staff member is still on duty" if skipped rows could alter the conclusion.

## 9. Deadlocks and Lock Hold Duration

Locking reads make transactions coordinate more tightly, but can also create lock waits and deadlocks.

Example:

```text
T1: lock row A
T2: lock row B
T1: request lock on row B → wait for T2
T2: request lock on row A → wait for T1
```

The two transactions form a wait cycle. The DBMS can detect the deadlock and abort one transaction as the victim. The application must roll back and, if appropriate, retry the entire transaction.

Some principles to reduce risk:

- Keep transactions short; do not wait on users or make network service calls while holding locks.
- If multiple rows must be locked, acquire locks in a consistent order across all processing paths.
- Use appropriate query predicates and indexes to avoid unintentionally locking wide ranges.
- Lock only the rows necessary to protect the business condition.
- Treat deadlocks, lock timeouts, and serialization failures as retryable errors; retry the entire transaction from the beginning to re-read and re-check the data.

Do not catch every error and loop infinitely. Limit retry attempts, apply appropriate backoff, and distinguish transient errors from business errors such as insufficient stock.

## 10. When Can a Single Conditional UPDATE Be Used?

Not every read–check–update sequence needs to be split into three steps. If the condition and change can be expressed in a single statement, a conditional update is often shorter and more efficient:

```sql
UPDATE inventory
SET available = available - 4
WHERE product_id = 42
  AND available >= 4;
```

After the statement, the application checks the affected row count:

- `1` row: the condition still held and inventory was deducted successfully.
- `0` rows: the product does not exist or inventory is insufficient; the application can distinguish the two cases with an appropriate query if business logic requires it.

The DBMS coordinates updates on the row using its write mechanism. When multiple transactions update the same row concurrently, they cannot arbitrarily overwrite the same version simultaneously; the `available >= 4` condition is evaluated per the semantics of the `UPDATE` statement and the DBMS.

A conditional update fits when the rule can be encapsulated in a single statement. A locking read fits better when the application must read multiple values, apply complex logic, or update multiple tables based on the check result. Either way, changes must reside in an appropriate transaction if they must succeed or fail together.

## 11. Locking Reads and Optimistic Concurrency Control

Locking reads represent the pessimistic approach: a transaction locks data before deciding to modify it, anticipating that other transactions might contend for it.

Another approach is optimistic concurrency control: read the data along with its version, then perform a conditional update using that version. Example:

```sql
UPDATE inventory
SET available = :new_available,
    version = version + 1
WHERE product_id = 42
  AND version = :version_read;
```

If the number of updated rows is 0, the version changed or the row no longer matches; the application must re-read, re-check, and retry according to business rules.

| Criterion | Locking read | Optimistic update |
|---|---|---|
| When contention is detected | When acquiring or waiting on a lock | When the `UPDATE` checks version/condition |
| Under contention | Other transactions usually wait or fail | A transaction may fail to update and must re-read |
| Best fit when | Conflicts are relatively frequent or read–check logic is complex | Conflicts are rare, transactions are short, and retries are easy |
| Primary cost | Lock waiting, deadlocks, reduced concurrency | Retries and version conflict handling |

Both approaches can be combined. The choice depends on contention frequency, business rule complexity, and retry feasibility.

## 12. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Running `FOR UPDATE` outside a transaction or committing immediately after the read | Lock is released before the check/update step | Keep the read, check, and write inside the same transaction |
| Locking only the row to be written when the condition depends on multiple rows | Another transaction can modify related rows and break the invariant | Lock the entire required scope, lock a guard row, or use Serializable |
| Assuming a zero-row query locked an empty slot | Another transaction can still insert a row matching the condition | Use a unique constraint, lock a representative row, range/predicate lock, or Serializable |
| Using `SKIP LOCKED` when inspecting a complete dataset | Skips locked data and leads to wrong decisions | Use only for queues or tasks that allow skipping busy rows |
| Holding locks during API calls or user waits | Long transactions, increased lock contention and timeouts | Narrow the work inside the transaction |
| Retrying only the `UPDATE` after deadlock/serialization failure | The decision may still rest on stale data | Roll back and rerun the entire transaction |
| Not checking the updated row count | The application may report success even when the condition failed | Check affected row count or returned result |

## 13. Self-Check

**Scenario 1:** Inventory has 5 units. Both `T1` and `T2` want to order 4 units. `T1` runs `SELECT ... FOR UPDATE` and acquires the lock. `T2` runs the same query. Can `T2` proceed to check the row currently locked by `T1`?

**Answer:** Usually `T2` must wait or receive an error if using a non-waiting option. After `T1` commits and releases the lock, `T2` continues per DBMS semantics and must inspect the current state before deciding.

**Scenario 2:** An application runs `SELECT ... FOR UPDATE`, commits, and then runs the `UPDATE` in another transaction. Is the sequence protected?

**Answer:** No. Committing released the lock before the update. Another transaction could modify the data in the gap between the two transactions.

**Scenario 3:** A `SELECT ... FOR UPDATE` query does not find the email being checked. Can we conclude no other transaction can insert that email before we insert it?

**Answer:** No. A non-existent row may not be locked. Use a unique constraint/index to protect uniqueness; if a broader workflow needs serialization, use a guard lock or a mechanism suited to the DBMS.

**Scenario 4:** A worker uses `SKIP LOCKED` to claim a job from a queue. Why is this reasonable for a queue but potentially wrong when checking the total number of staff on duty?

**Answer:** A queue allows a worker to skip jobs being processed by other workers to pick a different job. However, an aggregate check must consider the full dataset; skipping locked rows can make the check result wrong.

**Scenario 5:** When can a conditional `UPDATE` replace a locking read?

**Answer:** When the check condition and modification can be expressed safely in a single statement, such as deducting inventory only when `available >= quantity`, and then checking the affected row count. If logic depends on multiple queries or multiple tables, an appropriate transaction and locking read/Serializable may be needed.

When designing a read–check–update sequence, identify exactly which data forms the business condition, which transactions can alter that data, and until what point the lock is held. Locking reads only protect decisions when the lock scope covers the relevant data and all read, check, and update steps reside inside the same transaction.

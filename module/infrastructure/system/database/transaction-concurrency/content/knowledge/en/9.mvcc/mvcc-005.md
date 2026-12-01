# Seeing Changes Created by the Transaction Itself

Under MVCC (*Multi-Version Concurrency Control*), a transaction normally reads data from a *snapshot* consisting of committed versions that satisfy its visibility rules. However, there is a special rule: **a transaction must see the changes it created itself earlier**.

This rule is commonly known as *read-your-own-writes*. It allows a transaction to execute multiple consecutive statements and use the results of earlier write statements in subsequent reads, even when the transaction has not yet committed.

A simple example: transaction `T1` reads a balance of `1,000`, subtracts `100`, and then reads the balance again. `T1`'s second read must return `900`. If it still received `1,000` merely because the new version is uncommitted, the transaction could not work consistently with the changes it made itself.

## 1. Why Does MVCC Need This Rule?

MVCC retains multiple versions of the same data row. When a transaction updates a row, the database management system can create a new version instead of immediately overwriting the version that other transactions are reading.

Suppose the `account` row has an initial balance of `1,000`:

```text
Version V1: balance = 1,000  (committed)
       |
       | T1 updates balance, creating a new version
       v
Version V2: balance = 900    (created by T1, uncommitted)
```

While `T1` has not committed, version `V2` is not yet committed data for all other transactions to see. However, `T1` must see `V2`, because it is the result of the very update statement it just executed.

Therefore, when determining the visible version, the system typically has to consider two factors:

- The snapshot and commit status of the version, to decide whether the transaction can see changes from other transactions.
- The identity of the transaction that created the version, so the current transaction can see its own changes.

The rule can be described conceptually as follows:

```text
If the version was created by the current transaction
and that change has not been rolled back:
    the version can be seen by the current transaction.
Otherwise:
    apply normal snapshot and commit-status rules.
```

This is an explanatory model. Each DBMS may implement it using transaction IDs, command IDs, write sets, version chains, or other internal mechanisms.

## 2. Reading Back a Newly INSERTed Row

When a transaction inserts a row, that row is not yet committed, so other transactions normally cannot see it. Nevertheless, the inserting transaction can query the newly created row back.

Example:

```sql
BEGIN;

INSERT INTO products (id, name, price)
VALUES (501, 'Keyboard', 750000);

SELECT id, name, price
FROM products
WHERE id = 501;

COMMIT;
```

The result of the `SELECT` statement within the same transaction must contain the newly `INSERT`ed row:

| id | name | price |
|---:|---|---:|
| 501 | Keyboard | 750000 |

If another transaction runs a query before `T1` commits, it normally does not see this row under standard snapshot reading mode. Only after `T1` commits can transactions whose snapshots include that commit see the committed version.

Key takeaway: the fact that `T1` can read the row it just added does not mean the row has been committed. It only means `T1`'s change is visible within the scope of `T1` itself.

## 3. Reading Back a Newly UPDATEd Row

This is the most common case. A transaction can update a row, then read the new value to perform calculations or check business conditions.

Suppose the `accounts` table contains:

| id | owner | balance |
|---:|---|---:|
| 10 | An | 1000 |

Transaction:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

SELECT balance
FROM accounts
WHERE id = 10;

COMMIT;
```

The result of the `SELECT` statement in the same transaction is `900`. If the transaction then updates by another `50`:

```sql
UPDATE accounts
SET balance = balance + 50
WHERE id = 10;

SELECT balance
FROM accounts
WHERE id = 10;
```

The subsequent read receives `950`. Statements within the same transaction operate on the state that the transaction itself has built through its earlier changes.

This rule also applies when changes affect filter conditions, joins, or aggregations. For example, after updating `status` from `PENDING` to `PAID`, a subsequent `SELECT` in the same transaction filtering `WHERE status = 'PAID'` can find that row. A subsequent `COUNT(*)` or `SUM(...)` query also reflects the current transaction's changes.

## 4. Reading After DELETE

When a transaction deletes a row, it must treat that row as deleted in its own subsequent reads, even though the old version may still be retained for other transactions reading against snapshots.

Example:

```sql
BEGIN;

DELETE FROM products
WHERE id = 501;

SELECT *
FROM products
WHERE id = 501;

COMMIT;
```

Within the same transaction, the `SELECT` after `DELETE` does not return row `501`. The system may not physically delete the old version immediately; MVCC needs to retain that version for other snapshots that are still permitted to see it.

If `T1` rolls back instead of committing, the delete operation is canceled. The row returns to a visible state for transactions according to their respective snapshot rules.

## 5. Own Changes vs. Other Transactions' Changes

The read-your-own-writes rule does not mean a transaction gets to see all uncommitted data. MVCC distinguishes versions created by the current transaction from versions created by other transactions.

Consider two transactions `T1` and `T2` both working on an account. Initially `balance = 1000`.

**T1:**

```sql
BEGIN;

UPDATE accounts
SET balance = 900
WHERE id = 10;

SELECT balance FROM accounts WHERE id = 10;
-- T1 sees 900
```

**T2**, while `T1` has not committed:

```sql
BEGIN;

SELECT balance FROM accounts WHERE id = 10;
-- T2 normally sees the committed version matching its snapshot,
-- such as 1000.
```

At this point, `T1` sees `900` because it is the transaction that created that change. `T2` does not automatically see `900`, because this version is still uncommitted and does not belong to `T2`'s standard read snapshot.

| Reading Transaction | Is the uncommitted version created by `T1` visible? | Reason |
|---|---|---|
| `T1` | Yes | It is a change made by the current transaction itself. |
| `T2` | Normally no | `T2`'s snapshot does not include uncommitted changes from other transactions. |

When `T1` commits, other transactions can see the new version according to their active snapshots and isolation levels. If `T1` rolls back, the new version never becomes committed data; other transactions continue seeing the old version if that version matches their snapshots.

## 6. Read-Your-Own-Writes When a Snapshot Has Already Been Created

A point that easily causes confusion is that a transaction's snapshot may already have been established before the transaction executes a write statement. That does not void the read-your-own-writes rule.

Example:

```sql
BEGIN;

-- Suppose the first read statement establishes snapshot S.
SELECT balance FROM accounts WHERE id = 10;

UPDATE accounts
SET balance = 900
WHERE id = 10;

-- Even though snapshot S was established before the UPDATE,
-- T1 still sees the change created by T1 itself.
SELECT balance FROM accounts WHERE id = 10;

COMMIT;
```

The snapshot determines which versions from other transactions `T1` is permitted to see. It does not force `T1` to ignore `T1`'s own valid changes.

This maintains two requirements simultaneously:

1. The transaction reads a consistent set of versions from other transactions according to snapshot rules.
2. The transaction still reads the state it created itself during execution.

## 7. Relationship with Transaction Isolation Levels

Read-your-own-writes is a visibility rule within the scope of a transaction. Isolation levels primarily govern how a transaction sees changes made by **other transactions**. These two concerns must be kept distinct.

### READ COMMITTED

At the `READ COMMITTED` level, each read statement typically uses a snapshot reflecting changes committed before the statement started. If a transaction updated a row in a previous statement, the transaction's next read statement still sees the value it just updated.

Other transactions can see the new value in read statements that begin after the write transaction commits. A read statement that started before the commit time may still see the old version.

### REPEATABLE READ or Snapshot Isolation

In systems that implement `REPEATABLE READ` with a fixed snapshot, a transaction normally continues reading the committed version matching its initial snapshot when considering changes from other transactions. However, changes created by the transaction itself remain visible in its own subsequent reads.

Therefore, a fixed snapshot does not mean a transaction always re-reads its exact initial state. A fixed snapshot governs visibility of external changes; the current transaction's write set must still be accounted for.

### SERIALIZABLE

`SERIALIZABLE` adds rules so that transaction outcomes are equivalent to a valid serial ordering. A system may detect conflicts and reject a commit with a serialization error. While a transaction remains valid, it must still see the changes it performed itself earlier.

Isolation level names and implementation details can vary across DBMSs. When an exact conclusion is needed for a specific product, consult that product's documentation, especially how it defines `REPEATABLE READ`, snapshots, and locking reads.

## 8. How Does Rollback Affect Changes a Transaction Has Seen?

Read-your-own-writes applies only to changes currently still in effect within the transaction. If a transaction rolls back, the canceled changes are no longer a state the transaction can continue reading.

Example:

```sql
BEGIN;

UPDATE accounts
SET balance = 900
WHERE id = 10;

SELECT balance FROM accounts WHERE id = 10;
-- 900

ROLLBACK;
```

After `ROLLBACK`, the `balance = 900` update is canceled. A new transaction reading the data will see the previously committed value, assuming no other transaction modified this row.

Savepoints also allow canceling part of the work:

```sql
BEGIN;

UPDATE accounts
SET balance = 900
WHERE id = 10;

SAVEPOINT after_debit;

UPDATE accounts
SET balance = 850
WHERE id = 10;

SELECT balance FROM accounts WHERE id = 10;
-- 850

ROLLBACK TO SAVEPOINT after_debit;

SELECT balance FROM accounts WHERE id = 10;
-- 900

COMMIT;
```

After rolling back to the savepoint, the change made after the savepoint is no longer in effect. The transaction's next read sees the remaining state: `900`.

## 9. Distinguishing from Dirty Reads

Two concepts are often confused because both involve uncommitted data:

- **Read-your-own-writes**: a transaction reads uncommitted changes created by itself. This is necessary behavior so a transaction can keep working on its own state.
- **Dirty read**: a transaction reads uncommitted changes created by another transaction. If the transaction that created the change later rolls back, the reading transaction has used data that was never committed.

Example:

```text
T1: UPDATE balance = 900
T1: uncommitted
T1: SELECT balance       -> T1 sees 900 (read-your-own-writes)
T2: SELECT balance       -> does not see 900 in standard snapshot read
T1: ROLLBACK
```

`T1` seeing `900` is not a dirty read, because `T1` is the transaction that created the change. The risk of a dirty read arises when `T2` reads `T1`'s uncommitted value.

## 10. How to Observe This Behavior in Practice

You can test this rule using two connection sessions to the same database. Use a test table and an existing row to avoid affecting production business data.

**Session A:**

```sql
BEGIN;

UPDATE mvcc_demo
SET value = 'A-uncommitted'
WHERE id = 1;

SELECT value
FROM mvcc_demo
WHERE id = 1;
```

Session A must read `A-uncommitted` within that same transaction.

**Session B, before session A commits:**

```sql
BEGIN;

SELECT value
FROM mvcc_demo
WHERE id = 1;
```

In standard snapshot reading mode, session B reads the committed version matching its snapshot. The result is typically the old value. Next:

**Session A:**

```sql
COMMIT;
```

A new read statement in session B under `READ COMMITTED` can see the new value if the statement starts after the commit. At an isolation level using a fixed snapshot, session B can continue seeing the old version until the transaction ends and creates a new snapshot.

Finally, roll back session B and start a new transaction to avoid confusion caused by the old snapshot:

```sql
ROLLBACK;
```

Observed results depend on the isolation level and DBMS details, but the core point to verify is that session A reads its own change before committing.

## 11. Key Takeaways

- A transaction sees valid changes it created itself earlier, even when those changes are not yet committed.
- This rule applies to rows that were `INSERT`ed, `UPDATE`d, or `DELETE`d; subsequent reads reflect the state the transaction has built.
- Snapshots control visibility of changes from other transactions. They do not force a transaction to ignore its own write set.
- Other transactions normally do not see uncommitted versions created by the current transaction in standard snapshot reading mode.
- `COMMIT` makes changes committed data; `ROLLBACK` cancels changes. Rolling back to a savepoint cancels only the work after that savepoint.
- Reading your own changes is not a dirty read. A dirty read is reading uncommitted changes from another transaction.

When analyzing an MVCC scenario, always ask two separate questions: **which transaction created this version?** and **does the reading transaction's snapshot allow seeing that version?** If the version was created by the current transaction itself and the change has not been rolled back, the transaction must be able to see its own state. That rule lets MVCC maintain appropriate snapshots with respect to other transactions while ensuring statements within one transaction build continuously on the changes that transaction has performed.

# Old Versions, Undo, and the Need to Retain Data History

MVCC (Multi-Version Concurrency Control) allows multiple transactions to read and write the same data without forcing every operation to wait on one another via read/write locks. To achieve this, the database management system must maintain sufficient information about earlier versions of a record. A read transaction may need to see the value that existed at the time its snapshot was created, even when another transaction has already updated and committed a new value.

In MySQL InnoDB, the **undo log** stores the information needed to undo changes and reconstruct old versions of a record. Old versions are not kept indefinitely. InnoDB can only remove them when no transaction holds a consistent snapshot that needs to read those versions. This cleanup work is performed by the **purge** mechanism.

Therefore, the lifetime of an old version depends on active transaction history. A long-open read transaction can hold onto an old snapshot and prevent InnoDB from cleaning up many undo records, even if the application finished running its `SELECT` statement long ago.

The examples in this lesson focus on MySQL InnoDB. Other DBMSs may also use MVCC and undo/version stores, though how versions are stored, history retention rules, and monitoring tools differ.

## 1. Why Must Old Versions Be Retained?

Suppose the `accounts` row has an initial balance of 500. Transaction A starts reading data and takes a consistent snapshot. Afterward, transaction B updates the balance to 700 and commits.

If InnoDB stored only the newest value of 700, transaction A could not consistently answer the question: "What was the balance at the time of A's snapshot?" For A to continue seeing 500, InnoDB must have a way to reconstruct the previous version.

MVCC solves this problem with two cooperating components:

- **Read view (read snapshot):** describes the visibility boundary of transactions at a point in time. It helps decide which version a consistent read is permitted to see.
- **Undo log:** retains the information needed to walk back from the current version to a previous version, if the current version is not visible in the read view.

A read transaction normally does not need an exclusive row lock just to preserve an old value. Instead, InnoDB uses version information and the read view to select the appropriate data. Write transactions still coordinate through InnoDB's locking mechanisms; MVCC does not eliminate all types of locks.

## 2. How Are Row Versions Stored in InnoDB?

For an InnoDB table, records in the clustered index contain system columns for version management. Two key columns are:

- `DB_TRX_ID`: the transaction ID of the most recent transaction that created or modified the current row version.
- `DB_ROLL_PTR`: pointer to the undo record containing information to reconstruct the previous version.

If a table declares no primary key or suitable unique key, InnoDB can generate an internal row ID (`DB_ROW_ID`) to identify rows. Row ID is not a component that determines MVCC visibility.

Picture a row that has been updated multiple times as follows:

```text
Clustered index: current version
┌────────────────────────────────────┐
│ id = 10, balance = 900             │
│ DB_TRX_ID = 305                    │
│ DB_ROLL_PTR ───────────────────────┼────┐
└────────────────────────────────────┘    │
                                          ▼
                                  Undo record of previous version
                                  ┌──────────────────────────────┐
                                  │ balance = 700                │
                                  │ old version metadata         │
                                  │ roll pointer ────────────────┼──┐
                                  └──────────────────────────────┘  │
                                                                  ▼
                                                          Older undo record
                                                          ┌──────────────────┐
                                                          │ balance = 500    │
                                                          └──────────────────┘
```

The diagram shows logical relationships. An undo record does not necessarily store a complete full copy of every column; it contains the information required to undo or reconstruct the previous version. When a consistent read needs an old value, InnoDB follows `DB_ROLL_PTR` down the undo chain to build the matching version.

If a row has been updated many times, many chained undo records may exist. An older read view may need to walk back across multiple versions before finding a visible one. Consequently, the cost of reading old versions can increase when the history chain grows long.

## 3. The Undo Log Serves Both Rollback and MVCC

The undo log does not exist solely for consistent reads. It also helps InnoDB undo uncommitted changes.

For example, a transaction executes:

```sql
START TRANSACTION;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;

-- A subsequent business step fails.
ROLLBACK;
```

InnoDB needs undo information to restore values before the transaction modified the row. When a transaction rolls back, undo records are applied to revert the changes. During crash recovery, InnoDB also needs to handle incomplete transactions and roll back their changes when necessary.

Broadly, two types of undo logs can be distinguished:

| Undo Type | Role | General Lifecycle |
|---|---|---|
| Insert undo | Reverts row inserts from uncommitted transactions | After the transaction commits, insert undo info is typically no longer needed for older consistent reads and can be freed. |
| Update undo | Reverts updates or deletes, while also supporting reconstruction of earlier versions for consistent reads | After commit, it may have to remain in history until no read view needs the old version anymore. |

The key point is that **committing does not mean every undo record is deleted immediately**. A committed transaction no longer needs undo for normal rollback, but its update undo may still be necessary for an older read transaction.

## 4. Read Views Determine Which Version Is Visible

A read view records the state of transactions at the moment the snapshot is created. It helps a consistent read determine which transactions finished before the snapshot, which are still active, and which started afterward.

Conceptually, when evaluating a version created by transaction X, InnoDB must determine:

1. Is X the reading transaction itself? A transaction normally sees its own changes.
2. Did X finish before the read view was created? If so, the version can be visible.
3. Was X still active at the time the read view was created? If so, X's version is not visible to that snapshot, even if X commits later.
4. Did X start after the snapshot time? If so, X's version does not belong to the snapshot.

If the current version is not visible, InnoDB follows the undo chain to reconstruct an older version and checks again. The process continues until a suitable version is found or it is determined that the row did not exist in the snapshot.

InnoDB's read view contains internal fields corresponding to the creating transaction's ID, the minimum active transaction ID and the next transaction ID boundary, along with the list of transactions active when the read view was created. Visibility rules can be understood through an example:

| Writing Transaction Status | Outcome for an Earlier Read View |
|---|---|
| Committed before the snapshot was created | Version can be visible. |
| Active when the snapshot was created | Version is not visible in that snapshot. |
| Started after the snapshot was created | Version is not visible in that snapshot. |
| Is the reading transaction itself | The transaction's own changes are handled under the read-your-own-writes rule. |

A transaction active when a read view is created continues to be treated as unfinished in that snapshot, even if it commits before the next `SELECT`. This is why two read statements within the same `REPEATABLE READ` transaction can keep seeing the same old value.

## 5. Statement-Level and Transaction-Level Snapshots

When a read view is created depends on the isolation level. In InnoDB, the most commonly examined distinction is between `READ COMMITTED` and `REPEATABLE READ`.

### READ COMMITTED: New Snapshot for Each Consistent Read

With `READ COMMITTED`, each standard consistent read creates a new read view when the read statement starts. Therefore, two `SELECT` statements in the same transaction can see different data if another transaction commits between the two statements.

Suppose the initial balance is 500:

```text
Time            Transaction A (READ COMMITTED)    Transaction B
---------       ------------------------------    -------------
t1              BEGIN
t2              SELECT balance -> 500
t3                                                UPDATE balance = 700
t4                                                COMMIT
t5              SELECT balance -> 700
t6              COMMIT
```

At the read at `t2`, the read view was created before B committed, so A sees 500. By the read at `t5`, A gets a new read view and can see the committed version 700.

### REPEATABLE READ: Consistent Reads Use the Same Snapshot

With InnoDB's default `REPEATABLE READ`, the read view for consistent reads is normally created at the transaction's first consistent read and reused for subsequent consistent reads in that transaction.

```text
Time            Transaction A (REPEATABLE READ)   Transaction B
---------       -------------------------------   -------------
t1              BEGIN
t2              SELECT balance -> 500
                (read view created)
t3                                                UPDATE balance = 700
t4                                                COMMIT
t5              SELECT balance -> 500
                (reuses old read view)
t6              COMMIT
```

Even though B committed before the second read, A still sees 500 because A's snapshot was created before B committed. After A commits, a subsequent transaction can create a new snapshot and see 700.

If an application needs a consistent snapshot established immediately upon starting a transaction rather than waiting for the first consistent read, MySQL supports:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION WITH CONSISTENT SNAPSHOT;

SELECT balance
FROM accounts
WHERE id = 10;

COMMIT;
```

`WITH CONSISTENT SNAPSHOT` is meaningful under `REPEATABLE READ`; at other isolation levels, this clause does not produce the same snapshot behavior. Check the documentation for the MySQL version you are running.

### Comparison Table

| Characteristic | READ COMMITTED | REPEATABLE READ (InnoDB) |
|---|---|---|
| Consistent read's read view | Newly created for each read statement | Reuses the transaction's read view once created |
| Two SELECTs in the same transaction | Can see two different committed states | Normally see the same snapshot for consistent reads |
| Typical read view creation time | When each consistent read starts | At the transaction's first consistent read |
| Impact on purge | Read views typically live shorter if the read statement finishes | A transaction holding a snapshot for a long time can pin history longer |

`autocommit=1` normally turns each statement into its own transaction. Therefore, a standalone `SELECT` normally does not retain a read view across to the next statement. However, applications may open explicit transactions or disable autocommit, causing read views to persist longer.

## 6. Consistent Reads and Current Reads Are Not the Same

Not every read statement in InnoDB uses a read view in the same way. You must distinguish consistent reads from locking/current reads.

A **consistent read** is a standard read, such as:

```sql
SELECT balance
FROM accounts
WHERE id = 10;
```

It uses a read view and can reconstruct old versions via undo to return data matching the snapshot.

A **current read** reads the current version needed for locking or writing operations. Statements commonly in this group include:

```sql
SELECT balance
FROM accounts
WHERE id = 10
FOR UPDATE;

SELECT balance
FROM accounts
WHERE id = 10
FOR SHARE;

UPDATE accounts
SET balance = balance - 100
WHERE id = 10;
```

Locking reads and write operations must inspect current data according to InnoDB's locking rules to avoid updating based on a stale version that is no longer valid. They may wait for other transactions and acquire row locks or range locks. Consequently, within the same `REPEATABLE READ` transaction, a normal `SELECT` can see an older snapshot while `SELECT ... FOR UPDATE` sees a newer current state.

Example:

```text
Transaction A (REPEATABLE READ)        Transaction B
--------------------------------        -------------
BEGIN
SELECT balance -> 500
(read view created)
                                        UPDATE balance = 700
                                        COMMIT
SELECT balance -> 500
SELECT balance FOR UPDATE -> 700
```

This example illustrates the difference between a consistent read and a current read. Locking read statements can also be affected by lock conflicts and statement-specific rules. You should not treat the results of the two read types as if they always represent the same snapshot.

## 7. Purge: When Are Old Versions Allowed to Disappear?

Undo history must be retained long enough for every existing read view to reconstruct the version it needs. If a transaction can still see an old version, InnoDB is not yet permitted to delete the undo record needed for that version.

Once no read view needs an old version anymore, InnoDB can clean up the corresponding history. This work is called **purge**. Purge runs in the background, processing committed undo logs and delete-marked records when they are no longer needed for MVCC.

For a `DELETE` operation, InnoDB normally marks the record as deleted first. The record and associated index entries can only be physically removed when purge determines that no read view needs to see the pre-deletion version anymore.

General cycle:

```text
Write transaction updates or deletes a row
                 |
                 v
       Generates required undo info
                 |
                 v
       Write transaction COMMITs
                 |
                 v
       Undo needed for old versions
       is retained in history
                 |
                 v
       Relevant read views end
                 |
                 v
       Purge determines versions are no longer needed
                 |
                 v
       Cleans up undo history and delete-marked records
```

Committing only finishes the write transaction. It does not guarantee every old version can be cleaned up immediately, because read transactions holding older snapshots may still exist.

## 8. Example: An Old Snapshot Retains Undo History

Suppose the `products` table has row `id = 1`, `price = 100`.

**Session A — open a read transaction:**

```sql
SET SESSION TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION;

SELECT price
FROM products
WHERE id = 1;
-- Result: 100. A's read view is created.
```

**Session B — update and commit:**

```sql
UPDATE products
SET price = 120
WHERE id = 1;

COMMIT;
```

InnoDB retains undo information so it can reconstruct `price = 100`. The current version is 120, but A still needs version 100.

**Session A — read again:**

```sql
SELECT price
FROM products
WHERE id = 1;
-- Still sees 100 in the old read view.
```

While A keeps its transaction and read view open, purge cannot remove the undo needed to reconstruct the value 100. After A finishes its transaction:

```sql
COMMIT;
```

If no other read view needs the old version, purge can clean up the corresponding undo history. Cleanup is background work, so it does not necessarily occur at the exact moment A's `COMMIT` returns.

## 9. How Do Long Transactions Grow History?

A long-running read transaction may not update a single row yet still hold onto an old read view. Meanwhile, other transactions keep updating and deleting data. Those write transactions generate new undo history, while purge must retain the historical portion needed by the old snapshot.

Outcomes can include:

- The history list grows because committed undo logs cannot be purged yet.
- Old versions of the same row remain alive longer.
- A consistent read may have to traverse a longer version chain to find a visible version.
- The undo tablespace may require more space; file size does not necessarily shrink immediately when history is purged.
- Purge must process a large backlog after the snapshot-holding transaction ends, creating extra I/O and CPU load.

A long-running write transaction also has its own impact: undo for uncommitted changes must be kept for potential rollback; that transaction has not yet moved its update undo into history as a committed transaction. When both snapshot-holding read transactions and long-running write transactions exist, multiple forms of undo retention demand can coexist.

Not every long-open transaction necessarily pins an old read view. With `REPEATABLE READ`, a standard consistent read view is created only upon the first consistent read, unless `WITH CONSISTENT SNAPSHOT` is requested. With `READ COMMITTED`, a read statement's read view normally ends with the statement. When investigating, check whether the transaction has created a snapshot yet, what the isolation level is, and which statements are running.

## 10. What Does History List Length Indicate?

InnoDB tracks the amount of undo history awaiting purge. In `SHOW ENGINE INNODB STATUS`, the `TRANSACTIONS` section typically displays info like:

```text
History list length 12345
```

`History list length` is a metric of the number of undo log pages in the history list—not the number of updated rows, not the number of open transactions, and not the exact number of row versions. It is most useful when tracking trends over time and correlating with the oldest transaction, write rate, and purge capacity.

A rising history list during a burst of heavy writes is not necessarily an incident. If purge cannot keep up or an old snapshot pins history too long, the value can grow continuously and stay elevated. After the snapshot-holding transaction ends, the history list can gradually decline as purge catches up.

Undo tablespace and history list are also two distinct concepts. Purge frees unneeded undo records so InnoDB can reuse the space; that does not mean the undo file size on the filesystem immediately shrinks. Shrinking or truncating undo tablespaces has its own mechanisms and conditions.

## 11. Monitoring Transactions and Purge in MySQL

### Finding Long-Open Transactions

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

Pay close attention to transactions with a large `age_seconds`. `trx_query` may be empty if the connection is idle between statements; the transaction can still be open. Cross-reference `connection_id` with the process list to identify the application or connection session owning the transaction.

### Viewing InnoDB Status

```sql
SHOW ENGINE INNODB STATUS\G
```

In the `TRANSACTIONS` section, inspect active transactions, start times, and `History list length`. This section provides a point-in-time snapshot when the command runs; sample multiple times to spot trends rather than concluding from a single number.

### Viewing the History List Metric

On MySQL versions that expose the corresponding metric in `INFORMATION_SCHEMA.INNODB_METRICS`, you can query:

```sql
SELECT NAME, COUNT
FROM information_schema.innodb_metrics
WHERE NAME = 'trx_rseg_history_len';
```

The metric may need to be enabled depending on configuration and version. If no rows are returned, use `SHOW ENGINE INNODB STATUS` and check metric status rather than assuming the system has no undo history.

When diagnosing, combine at least three facts:

1. Which transaction has been open the longest, and which application owns it?
2. Which isolation level is that transaction using, has it performed a consistent read, and is it still holding a read view?
3. Is `History list length` rising, stable, or falling? Did write rate and purge activity change at the same time?

## 12. Reducing the Risk of Holding History Too Long

### Closing Transactions on Time

- Open transactions right before the group of operations needing atomicity.
- Commit or roll back right after finishing the group of operations.
- Do not make HTTP/RPC calls, send emails, wait for users, or wait on tasks outside the database while holding a transaction open unless necessary.
- Ensure every exception branch rolls back or closes the transaction before returning the connection to the pool.
- Do not leave connections idle with an open transaction.

### Breaking Up Large Write Jobs

Batch-updating or deleting millions of records in a single transaction can keep that transaction's undo alive for a long time and create a huge backlog. You can break the work into smaller batches, commit per batch, and track business consistency. Each commit gives InnoDB a chance to move completed update undo into history for purge to process once no snapshots need it.

Batching requires stable key boundaries or pagination conditions to avoid skipping or duplicating rows. If business logic requires the entire batch to be atomic, weigh the trade-offs carefully before altering commit boundaries.

### Choosing Isolation Levels According to Business Needs

`READ COMMITTED` normally creates shorter-lived read views than `REPEATABLE READ`, so it can reduce how long a snapshot is held across a transaction. However, two read statements within the same transaction can see two different committed states. Switch isolation levels only when business logic accepts this difference; it is not a substitute for properly closing transactions.

### Monitoring Purge After Addressing the Root Cause

If the history list has grown high, first locate the transaction holding a snapshot or the long-running write transaction. Increasing purge thread count or tuning purge-related parameters will not free versions still needed by a read view. Only after the cause holding history has been resolved should you evaluate whether purge capacity is keeping up with the write rate.

Do not attempt to manually delete undo files or kill transactions based solely on a single history list number. InnoDB manages the undo lifecycle; improper intervention can cause loss of uncommitted data or disrupt application operations.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| When a write transaction commits, its undo is deleted immediately. | Update undo may have to be retained for older read views. Purge cleans up when history is no longer needed. |
| Only write transactions affect undo history. | A read transaction holding an old snapshot can prevent purge from cleaning undo created by other transactions. |
| A connection in `Sleep` state does not affect MVCC. | An idle connection with an open transaction can hold a read view and pin history. |
| History list length is the number of transactions or old rows. | It is the length of the history list measured in undo log pages, not row count or transaction count. |
| Once purge finishes, the undo tablespace immediately shrinks on the filesystem. | Space freed for reuse does not mean the undo file immediately shrinks on disk. |
| `SELECT ... FOR UPDATE` always reads the same snapshot as a normal `SELECT`. | A locking read is a current read, which can see a newer current version different from a consistent read. |
| Increasing purge threads will clear any history backlog. | If read views still need old versions, purge is not permitted to delete them. Handle snapshot-holding transactions first. |

## 14. Checklist for Investigating Rising History List

1. Run `SHOW ENGINE INNODB STATUS` and record `History list length`.
2. Query `information_schema.innodb_trx` to find long-open transactions.
3. Identify which transactions have executed a consistent read and may still hold a read view.
4. Check isolation level, snapshot start time, and connection state.
5. Correlate with write/delete workload to see how fast undo history is being generated.
6. Coordinate with application owners to close forgotten transactions or split long batches.
7. Monitor the history list across multiple samples after remediation; confirm purge is catching up.
8. Tune purge capacity or manage undo tablespaces only after understanding the root cause and measuring actual limits.

## 15. Self-Check

**Why does transaction A still see the value 100 after transaction B updated it to 120 and committed?**

Because A's consistent read uses a read view created before B committed. InnoDB uses undo records to reconstruct version 100 matching A's snapshot.

**What purpose does the undo log serve after a transaction has committed?**

Update undo may continue to be needed so older read views can read earlier versions. Only when no read view needs that history anymore can purge clean it up.

**Why can a read-only transaction still cause the history list to grow?**

If the transaction holds onto an old read view, purge must preserve versions that snapshot might need. Other transactions continue generating undo history as they update or delete data.

**How do READ COMMITTED and REPEATABLE READ differ regarding read views?**

READ COMMITTED normally creates a new read view for each consistent read. REPEATABLE READ normally reuses the transaction's read view after the first consistent read.

**Does History list length equal the number of deleted rows not yet purged?**

No. It is the history list length in undo log pages; it is not the exact number of rows, versions, or transactions.

When analyzing MVCC, connect three parts into one chain: **the read view determines which version must be seen, undo helps reconstruct that version, and purge only removes history when no read view needs it anymore**. This chain explains why a long-open read transaction can keep historical data alive far longer than the execution time of the last SQL statement.

# Statement-Level and Transaction-Level Snapshots

In a database using MVCC (*Multi-Version Concurrency Control*), a data row can have multiple versions. When a transaction reads data, the DBMS determines which version is permitted to be seen based on a **consistent snapshot** (or *read view*). The snapshot defines the time boundary of committed data that a read operation can observe.

A snapshot can be newly created for each statement or held stable throughout a transaction. These two approaches produce different behaviors when another transaction commits data between two reads:

- **Statement-level snapshot:** each read statement has its own snapshot. A later statement can see data committed after the previous statement.
- **Transaction-level snapshot:** consistent read statements within the same transaction share a single snapshot. The transaction continues to see the same external data state, even when other transactions have committed new changes.

This difference determines whether a transaction can see new data on its next read or must continue working with the state observed earlier.

## 1. How Does MVCC Create Consistent Snapshots?

MVCC allows the DBMS to retain multiple versions of a row rather than forcing every read operation to wait for write operations to complete. When a transaction updates a row, the DBMS creates or maintains a new version and stores the information needed so other transactions can see the version matching their snapshot.

To decide whether a version is visible, the DBMS typically tracks transaction information such as transaction IDs, start/end times, or commit order. Structural details vary across products, but the general rules are:

- A version committed before the snapshot boundary can be visible, provided it has not been replaced by a newer version within the same snapshot.
- A version committed after the snapshot boundary normally does not appear in that snapshot.
- A transaction normally sees changes created by itself, even if those changes are not yet committed for other transactions to see.
- Uncommitted versions of another transaction are not treated as confirmed data in a standard consistent read.

Old versions must be retained while transactions might still need them. Only after no active snapshot needs an old version can the DBMS clean up that version using mechanisms such as vacuum or purge. Thus, the lifetime of read transactions affects the volume of old versions that must be retained.

## 2. Statement-Level Snapshots

With a statement-level snapshot, each read statement begins with a new snapshot. The snapshot normally reflects changes committed before the time the statement starts taking its snapshot.

Suppose the `orders` table has 10 pending orders:

1. `T1` starts and runs a query counting orders. The result is 10.
2. `T2` inserts one pending order and commits.
3. `T1` reruns the exact same count query within the same transaction.
4. The second statement's new snapshot sees the order committed by `T2`, so the result is 11.

```text
Time ────────────────────────────────────────────────────────────────►

T1: BEGIN
    SELECT COUNT(*)  ───────────────► 10
                       │
                       │  T2 adds an order and COMMITs
                       ▼
    SELECT COUNT(*)  ───────────────► 11
    COMMIT

Snapshots:      [Statement 1]        [Statement 2]
                   sees 10              sees 11
```

Two statements belong to the same transaction yet observe two different committed states. This is the typical behavior of `READ COMMITTED` when a DBMS implements it using MVCC with statement-level snapshots.

A currently running statement usually continues using the snapshot taken when it started. If `T2` commits after that time, the running statement does not switch to a new snapshot mid-execution. New changes can only appear in a subsequent read statement with a new snapshot.

## 3. Transaction-Level Snapshots

With a transaction-level snapshot, a consistent snapshot is established for the transaction and reused in subsequent consistent reads. The snapshot boundary may be created at transaction start or at the first consistent read, depending on the DBMS and isolation level.

Reusing the example above:

1. `T1` starts and performs its first consistent read, receiving a result of 10. The transaction's snapshot is established.
2. `T2` inserts a new order and commits.
3. `T1` reruns the count query.
4. The second read still uses the old snapshot, so the result remains 10.

```text
Time ────────────────────────────────────────────────────────────────►

T1: BEGIN
    SELECT COUNT(*)  ───────────────► 10
                       │
                       │  T2 adds an order and COMMITs
                       ▼
    SELECT COUNT(*)  ───────────────► 10
    COMMIT

T1 Snapshot:  [──────────────────────────────]
              sees state at the same milestone
```

T1 still sees changes made by T1 itself within its own transaction. The fixed snapshot primarily governs visibility of changes committed by other transactions after the snapshot milestone.

Transaction-level snapshots keep consistent reads within the same transaction based on a single data state. However, this does not mean the entire system stops changing; other transactions can still write and commit new versions. T1 simply does not see those new versions through consistent reads using the old snapshot.

## 4. Direct Comparison of the Two Snapshot Approaches

| Criterion | Statement-Level Snapshot | Transaction-Level Snapshot |
|---|---|---|
| Snapshot scope | A single read statement | Multiple consistent reads within one transaction |
| Refresh timing | Usually when a new statement starts | A milestone held stable per DBMS rules |
| Other transaction commits between reads | Later statement can see the new changes | Subsequent reads usually still do not see the new changes |
| Cross-statement consistency | Can see different committed states | Consistent reads share the same external state |
| Common behavior | `READ COMMITTED` using MVCC | Snapshot isolation or certain `REPEATABLE READ` implementations |
| Main limitations | Non-repeatable reads, phantom reads, or read skew can occur across statements | Write conflicts and anomalies like write skew can occur; not inherently equivalent to `SERIALIZABLE` |

The isolation level name is only part of the answer. You need to know when the DBMS creates the snapshot and which types of read operations actually use that snapshot.

## 5. SQL Example with Two Sessions

Suppose the `orders` table already exists and has initial rows. Both sessions query the same condition:

```sql
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';
```

**Session A — read transaction:**

```sql
BEGIN;

-- First read
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

-- Pause so session B can insert data and COMMIT.

-- Second read, still the same query
SELECT COUNT(*)
FROM orders
WHERE status = 'PENDING';

COMMIT;
```

**Session B — write transaction:**

```sql
BEGIN;

INSERT INTO orders (order_id, status)
VALUES (2001, 'PENDING');

COMMIT;
```

Run the first read in session A, then run and commit session B, then run the second read in session A.

- If session A uses statement-level snapshots, the second read can count row `2001`.
- If session A uses a transaction-level snapshot and the snapshot was established before session B committed, the second read still does not count row `2001`.

To test accurately, configure the isolation level before executing the read statements and use transaction-start syntax appropriate for your DBMS. You cannot look only at `BEGIN` and `SELECT` to deduce the snapshot type; the active connection configuration and isolation level determine the behavior.

## 6. Impact on Read Anomalies

### 6.1. Non-Repeatable Read

With statement-level snapshots, a transaction can read the same row twice and receive two different values if another transaction updates that row and commits between the two statements. For example, the first read sees balance 500; another transaction transfers funds and commits; the next read sees balance 450.

Transaction-level snapshots keep the visible version stable for consistent reads. T1 continues to see balance 500 in the example, even though a new version has been committed.

### 6.2. Phantom Read

A phantom read occurs when a transaction reruns a conditional query and receives a different set of rows because matching data changed. With statement-level snapshots, a new row committed between two statements can appear in the later read. With transaction-level snapshots, that row normally does not appear in subsequent consistent reads of the same transaction.

### 6.3. Read Skew Across Multiple Statements

Statement-level snapshots can cause two related queries to see different data milestones. For instance, a transaction reads account A's balance before a transfer transaction commits, then reads account B's balance after the transfer commits. The combined result may not reflect a single consistent state of both accounts.

Transaction-level snapshots help consistent reads observe the same external data milestone, reducing this type of skew. However, locking or write operations may follow current-read rules that differ from standard snapshot reads.

## 7. Snapshot Isolation Is Not Equivalent to Serializable

A transaction holding a stable snapshot is often described as running under **snapshot isolation**. This mechanism prevents many read anomalies because consistent read statements observe a single version of the data. Yet two transactions can still read the same old state, then write to different rows and both commit in a way that breaks a business rule.

For example, suppose two doctors `A` and `B` are on duty. The rule is that at least one doctor must always be on duty:

1. `T1` and `T2` both take snapshots when both A and B are on duty.
2. `T1` checks and sees B is still on duty, so it turns off A's on-duty status.
3. `T2` checks and sees A is still on duty, so it turns off B's on-duty status.
4. The two transactions update different rows so they may not have a direct write conflict; both commit.
5. The final result is that no doctor remains on duty, violating the business rule.

This is **write skew**. Transaction snapshots give each transaction consistent reads, but do not automatically protect every multi-row condition. `SERIALIZABLE` provides a stronger guarantee: the outcome of concurrent transactions must be equivalent to some valid serial order. Depending on the DBMS, a transaction may have to wait or be aborted due to a serialization conflict and need to be retried.

If a business rule is a critical invariant, protect it with an appropriate isolation level, coordinating locks, database constraints, or controlled write design. Do not rely solely on reads sharing a snapshot.

## 8. Distinguishing Consistent Read from Current/Locking Read

In many MVCC DBMSs, a standard `SELECT` can read versions according to a snapshot. A locking read operation such as `SELECT ... FOR UPDATE`, or an update statement, may need to inspect the current state in order to lock and modify data accurately.

This is especially important when working with MySQL InnoDB: non-locking consistent reads typically use a read view according to the isolation level, while locking reads and write operations can use a *current read*. Therefore, you should not assume every statement inside a `REPEATABLE READ` transaction sees the same version under the same rule. You must distinguish operation types and consult the DBMS documentation.

Similarly, in other DBMSs, locking reads, update queries, and consistent read queries may have different visibility rules. A consistent snapshot does not replace locking mechanisms when a transaction needs to protect data for writing.

## 9. How DBMSs Implement Snapshots

Isolation level names may look alike, but snapshot creation timing and exact behavior differ. Some common examples:

| DBMS / Configuration | Snapshot Commonly Used | Notes |
|---|---|---|
| PostgreSQL `READ COMMITTED` | Statement-level | Each statement takes a new snapshot; later statements can see new commits |
| PostgreSQL `REPEATABLE READ` | Transaction-level | Snapshot is fixed for reads in the transaction; this implementation also prevents phantom reads per PostgreSQL behavior |
| MySQL InnoDB `READ COMMITTED` | Per consistent-read statement | Each consistent read gets a new read view |
| MySQL InnoDB `REPEATABLE READ` | Per consistent-read transaction | Read view is typically created at the first consistent read; locking reads and writes may use current read |
| Oracle `READ COMMITTED` | Statement-level | Each statement has consistency as of the time the statement starts |
| Oracle `SERIALIZABLE` or `READ ONLY` | Transaction-level | Read statements in the transaction rely on a transaction-level consistency milestone; write transactions may hit serialization errors |
| SQL Server with `READ_COMMITTED_SNAPSHOT` enabled | Statement-level | `READ COMMITTED` uses row versioning for statement-scoped snapshots |
| SQL Server with `SNAPSHOT` | Transaction-level | Requires enabling snapshot isolation database option; transactions use transaction-scoped snapshots |

The table above describes typical behaviors and does not replace version-specific documentation. For instance, SQL Server `READ COMMITTED` without `READ_COMMITTED_SNAPSHOT` enabled normally uses shared locks rather than MVCC snapshots; exact timing of read view creation and rules for locking queries depend on the product.

When migrating an application across DBMSs, do not merely keep the same isolation level name and assume read results will match. Verify MVCC settings, statement types, snapshot timing, and write-conflict behaviors.

## 10. Costs and Operational Considerations

Stable snapshots help transactions read consistently, but can increase the volume of old versions that must be retained. A long-lived transaction might still need to read a version from an older milestone, preventing cleanup mechanisms from removing those versions.

Common consequences include:

- **Increased version storage:** updates and deletes create old versions that must be kept as long as snapshots reference them.
- **Delayed cleanup:** long-running read transactions can block vacuum, purge, or equivalent cleanup mechanisms from reclaiming unneeded versions.
- **Write conflicts:** snapshot isolation does not guarantee all concurrent transactions can commit; two transactions updating the same row can force one to wait or fail.
- **Serialization errors:** strong isolation levels can abort a transaction when the DBMS detects non-serializable outcomes; applications need bounded, safe retries.
- **Potentially stale reads:** a transaction holding a snapshot for a long time can continue seeing an old state even though the system has many new commits.

Therefore, keep transactions short, avoid waiting on users or external services while a transaction is open, monitor long-running transactions, and handle conflict errors according to the DBMS guidelines.

## 11. How to Check When Read Results Are Unexpected

When two statements in the same transaction return different results or data appears stale, identify:

1. The actual isolation level of the connection session at the time the transaction ran.
2. Whether the DBMS uses statement-level or transaction-level snapshots at that isolation level.
3. Whether the snapshot was created at transaction start, first consistent read, or each statement start.
4. Whether the other transaction committed its changes before or after the snapshot was taken.
5. Whether the statement is a standard consistent read, a locking read, or a write operation using current read.
6. Whether the transaction is reading changes created by itself.
7. Whether write conflicts, serialization errors, or long-running transactions are holding onto old versions.

To reproduce, use two sessions and a controlled schedule: T1 reads first; T2 writes and commits; T1 reads a second time. Record the results, isolation level, and statement types. If you need to verify exact snapshot timing, consult the DBMS's own documentation and diagnostic tools.

## 12. Takeaways

- MVCC retains multiple versions so transactions can read an appropriate state without always waiting for write transactions.
- Statement-level snapshots are refreshed for each read statement; new commits can appear in the next statement.
- Transaction-level snapshots are held stable for consistent reads within the same transaction; changes committed after the snapshot milestone normally do not appear.
- Snapshot creation timing is not identical across all DBMSs; it can be tied to transaction start or the first consistent read.
- Snapshot isolation enables consistent reads, yet is not equivalent to `SERIALIZABLE`; write skew can still violate business invariants.
- Distinguish consistent reads from locking/current reads, especially when a transaction both reads via snapshot and updates data.
- Long-running transactions can keep old versions alive longer, increasing storage and cleanup costs.

When analyzing an MVCC transaction, ask: **Do this transaction's read statements share one common snapshot, or does each statement take a new snapshot, and at what point is the snapshot created?**

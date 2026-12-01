# Long Read-Only Transactions and Snapshot Protection Options

A read-only transaction is often assumed to be lightweight because it does not modify data. However, when a transaction needs to read a consistent dataset for a long duration, the database management system must protect the snapshot that the transaction is using. Older data versions may still be needed until the snapshot ends. Thus, a read-only report running for hours can still affect vacuum, purge, storage capacity, and the ability of other transactions to finish cleanly.

In serializability control, there is another aspect: a long-running read transaction at `SERIALIZABLE` must be guaranteed that its outcome fits into a serially equivalent execution order. Some DBMSs use conflict-tracking mechanisms to detect anomaly risks and may abort transactions. PostgreSQL provides the `SERIALIZABLE READ ONLY DEFERRABLE` option so a read-only transaction waits until a safe snapshot is available before beginning to read.

This article uses PostgreSQL to explain `DEFERRABLE` and snapshot tracking, while comparing with MySQL InnoDB to clarify the impact of read views and undo history. Syntax and internal details differ across DBMSs; apply them according to the specific system in use.

## 1. Read-Only Transactions Still Hold Resources

`READ ONLY` describes the transaction's intent: the application only reads data and does not perform ordinary write operations. This attribute does not mean the transaction holds no snapshot, acquires no locks, or has no impact on background database operations.

A reporting query may need to read millions of records while other transactions continue updating and deleting data. To return a consistent result, the DBMS must determine which versions are visible at the query's snapshot. If the current version was created after the snapshot, the system may need to retain or reconstruct the older version.

Possible impacts include:

- Old row versions must be retained longer because the snapshot may still need them.
- Old-data cleanup jobs such as PostgreSQL `VACUUM` or InnoDB `purge` cannot reclaim versions that are still needed.
- Undo history, dead tuples, or table size can grow while the transaction holds a long-lived snapshot.
- A `SERIALIZABLE` transaction can participate in read/write dependency chains and be aborted if the system detects its outcome cannot be arranged into a valid serial schedule.
- Connections, cursors, table locks, and other resources may be held longer than expected.

Therefore, when designing a long report, answer two questions: does the application genuinely require a single snapshot across the entire report, and if so, how long can that snapshot be held?

## 2. How Is a Snapshot Protected?

MVCC lets a transaction read a consistent data state while other transactions continue writing. A snapshot defines the visibility boundary of data: which versions committed early enough to be visible, and which versions are still in progress or created after the snapshot and thus not yet visible.

For example, the initial balance is 500. Transaction A starts a report and acquires a snapshot. Transaction B updates the balance to 700 and commits. A can still read 500 in its old snapshot, whereas a transaction starting afterward reads 700.

```text
Time            Transaction A (report)         Transaction B (update)
---------       ------------------------       ------------------------
t1              BEGIN
t2              SELECT balance -> 500
                snapshot A is created
t3                                             UPDATE balance = 700
t4                                             COMMIT
t5              SELECT balance -> 500
                still uses snapshot A
t6              COMMIT
```

Snapshots keep A's results unchanged across reads according to isolation level rules. In return, the database must keep enough history to return version 500 until A no longer needs that snapshot.

### Statement-Level vs. Transaction-Level Snapshots

When a snapshot is created depends on the isolation level and the DBMS.

| Read Mode | Typical Behavior | When Suitable |
|---|---|---|
| Statement-level snapshot | Each read statement receives a new snapshot; data committed between statements may appear in the next statement | Dashboards or independent queries that tolerate newer data per read |
| Transaction-level snapshot | Consistent reads within the same transaction continue using the same snapshot | Reports needing to aggregate multiple queries over one unified data state |
| Explicitly created snapshot | Application requests a snapshot at start time or coordinates multiple transactions to share one snapshot | Reporting or analytical workflows with an explicit point-in-time requirement |

In PostgreSQL, `READ COMMITTED` creates a new snapshot for each statement, while `REPEATABLE READ` and `SERIALIZABLE` keep the transaction's snapshot once taken. In MySQL InnoDB, consistent reads in `READ COMMITTED` typically acquire a new read view for each read statement; in `REPEATABLE READ`, consistent reads typically reuse the read view created on the first read. Do not assume all DBMSs share the exact same snapshot creation timing merely because they use identical isolation level names.

## 3. Impact of Long Read Transactions on Data Cleanup

### PostgreSQL: Old Snapshots Can Retain Dead Tuples

PostgreSQL uses MVCC and marks updated or deleted row versions as no longer current. An old version can be reclaimed by `VACUUM` only when no active transaction can still need to see it.

If a transaction holds an old snapshot for a long time, `VACUUM` may have to retain dead tuples that the snapshot could still see. While the workload continues updating and deleting data, dead tuples accumulate and tables or indexes can bloat. Autovacuum can run yet remain unable to reclaim versions pinned by an old snapshot.

A transaction executing a long `SELECT` can hold a snapshot for the duration of the statement. A `REPEATABLE READ` or `SERIALIZABLE` transaction can hold a snapshot across multiple statements until it finishes. Cursors or open transactions must also be checked because they can prolong snapshot lifetime or hold locks.

### MySQL InnoDB: Old Read Views Can Retain Undo History

InnoDB stores undo information to reconstruct prior versions for consistent reads. When a transaction holds an old read view, purge cannot remove undo records that the read view may need. If other transactions continuously update or delete, the history list can grow.

Thus, a read-only transaction in InnoDB can also cause undo history to persist for a long time. An idle connection with an open transaction can continue holding the read view it created. `SHOW ENGINE INNODB STATUS` and `information_schema.innodb_trx` are useful observation sources.

### Effects Differ Across Systems

| Issue | PostgreSQL | MySQL InnoDB |
|---|---|---|
| Retained old history | Dead tuples and versions needed for snapshots | Undo records / undo history needed for read views |
| Cleanup mechanism | `VACUUM` and autovacuum | Purge thread |
| Monitoring signals | `backend_xmin`, transaction age, dead tuples, vacuum progress | Transaction age, `History list length`, InnoDB status |
| Typical consequence | Table/index bloat, vacuum unable to reclaim old versions | History list grows, undo tablespace requires more space |

Metric names and data lifecycle details differ, but the general principle is the same: the database cannot remove a version that an active snapshot may still need to read.

## 4. `SERIALIZABLE` and the Risk of Serialization Failures

The `SERIALIZABLE` isolation level requires the result of concurrent transactions to be equivalent to some serial execution order. This is a stronger guarantee than merely holding a consistent snapshot.

PostgreSQL implements `SERIALIZABLE` via Serializable Snapshot Isolation (SSI). The system tracks read/write dependencies between transactions to detect conflict structures that could lead to non-serializable outcomes. Internal predicate locks, displayed as `SIReadLock`, record the data regions read; they do not act like ordinary exclusive locks that block writers.

When the system detects a dangerous dependency structure, a transaction may be aborted with a serialization failure error. The application must be ready to re-execute the entire transaction from the start. A long-running read transaction can span many concurrent writes, increasing the lifetime of dependencies SSI must track and increasing the likelihood that a transaction must retry.

A `READ ONLY` transaction can still participate in read/write dependencies. Simply not writing data does not automatically exempt it from `SERIALIZABLE` rules.

## 5. PostgreSQL `SERIALIZABLE READ ONLY DEFERRABLE`

PostgreSQL provides a specialized transaction mode for read-only work that requires serializability:

```sql
BEGIN TRANSACTION
    ISOLATION LEVEL SERIALIZABLE,
    READ ONLY,
    DEFERRABLE;

-- Report SELECT queries
SELECT count(*) FROM orders;
SELECT sum(total_amount) FROM orders;

COMMIT;
```

`DEFERRABLE` applies only when the transaction is both `SERIALIZABLE` and `READ ONLY`. When the transaction needs to acquire a snapshot, PostgreSQL may wait until a **safe snapshot** is available. A safe snapshot is one that a read-only transaction can use without risk of being aborted due to serialization failures caused by concurrent transactions.

Once a safe snapshot is obtained, the transaction can execute its reads without risk of aborting due to serialization failure. In return, the start of reading may be delayed. If the system has long-running or continuous write workloads, waiting for a safe snapshot can be significant.

General flow:

```text
Application starts transaction
             |
             v
SERIALIZABLE + READ ONLY + DEFERRABLE
             |
             v
PostgreSQL waits for safe snapshot if needed
             |
             v
Acquires safe snapshot
             |
             v
Executes consistent reads
             |
             v
COMMIT
```

This option suits reports or analytics requiring serializable consistency that can tolerate waiting before starting. It does not make the read queries run faster and does not eliminate the vacuum cost of holding a long-lived snapshot. Once a safe snapshot is acquired, if the report runs for hours, that snapshot can still pin old data versions for that entire duration.

### Comparison with Other Options

| PostgreSQL Configuration | Snapshot | Serialization Failure | Operational Characteristics |
|---|---|---|---|
| `READ COMMITTED READ ONLY` | Fresh per statement | SSI serializable not applied | Each read may see newer committed data; suitable when a single report-wide snapshot is unnecessary |
| `REPEATABLE READ READ ONLY` | One snapshot per transaction | Can encounter serialization errors in some cases such as concurrent updates preventing continuation on snapshot | Holds a stable snapshot; long transactions can pressure vacuum |
| `SERIALIZABLE READ ONLY` | Transaction snapshot plus SSI dependency tracking | Can be aborted by serialization failure | Provides serializability protection; application must handle retries |
| `SERIALIZABLE READ ONLY DEFERRABLE` | Waits for safe snapshot then uses it | Not aborted by serialization failure once safe snapshot is acquired | May have startup latency; suited for long read workloads needing serializability |

`REPEATABLE READ` in PostgreSQL can also raise serialization failures when a transaction attempts to update a row already modified by another transaction after its snapshot. The comparison column above highlights the difference of SSI and deferrable mode, not an exhaustive list of every possible error at each isolation level.

## 6. When to Use Each Option?

Before choosing a configuration, determine the level of consistency the report actually requires.

### Choose READ COMMITTED When Each Read Is Independent

If the report only shows near-real-time numbers and tolerates each statement reflecting slightly different points in time, `READ COMMITTED` generally avoids holding one snapshot across the entire transaction. In PostgreSQL, for example:

```sql
BEGIN TRANSACTION ISOLATION LEVEL READ COMMITTED READ ONLY;

SELECT count(*) FROM orders;
-- The next statement may receive a newer snapshot.
SELECT sum(total_amount) FROM orders;

COMMIT;
```

Do not use this approach if two figures must describe the exact same data state at the same point in time. If an explicit transaction remains open for long, still close it promptly and monitor cursors, locks, and held resources.

### Choose REPEATABLE READ When One Stable Snapshot Is Needed

If multiple queries must read the exact same data state, `REPEATABLE READ READ ONLY` can be suitable:

```sql
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT count(*) FROM orders;
SELECT sum(total_amount) FROM orders;
SELECT max(created_at) FROM orders;

COMMIT;
```

Reads inside the transaction share the same snapshot. This prevents related calculations from drifting across points in time, though the snapshot can persist until the transaction ends. Bound the report scope and do not let the application wait on external operations while the transaction remains open.

### Choose SERIALIZABLE READ ONLY DEFERRABLE When Serializable Safety Is Required

For financial reports or analyses that must guarantee outcomes equivalent to a serial transaction order, PostgreSQL `SERIALIZABLE READ ONLY DEFERRABLE` can be an appropriate choice. The application must tolerate initial latency while waiting for a safe snapshot and still set report execution timeouts.

### Run Reports on a Replica When Appropriate

A read replica can offload analytical queries from the primary. However, replicas typically have replication lag; read data may trail behind the primary. In PostgreSQL, hot standby can also cancel long queries when recovery conflicts force the replica to apply changes from the primary. Some settings allow delaying recovery conflicts, though that can cause the replica to fall further behind.

Replicas help separate read load, but do not automatically guarantee the latest snapshot or eliminate all impacts of long queries. Clarify requirements for data freshness, consistency, and behavior when queries are canceled.

### Build Dedicated Reporting Data When Snapshots Must Live Too Long

If a report takes hours or days to process, consider creating a dedicated data snapshot, summary tables, materialized views, or a point-in-time exported dataset. This shifts cost from keeping a transaction open long-term to creating and managing reporting data.

In return, you must manage refresh schedules, storage, access permissions, and communicate clearly what point in time the report reflects. This is often a better option when users repeatedly download or analyze the same large dataset.

## 7. Snapshots Shared Across Multiple Transactions

Some parallel jobs require multiple workers to read the exact same data state. PostgreSQL supports exporting and importing snapshots via `pg_export_snapshot()` and `SET TRANSACTION SNAPSHOT`.

The exporting transaction must remain open while other transactions import that snapshot. Receiving transactions must import it before executing their first query or changing transaction state in a way that disallows snapshot import.

Illustrative example:

```sql
-- Session A: create and export snapshot
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT pg_export_snapshot();
-- Suppose this returns snapshot string '00000003-0000001B-1'.
-- Keep session A open while workers import the snapshot.
```

```sql
-- Session B: import the snapshot exported by Session A
BEGIN TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY;

SET TRANSACTION SNAPSHOT '00000003-0000001B-1';

SELECT count(*) FROM orders;
COMMIT;
```

Session A must commit only after workers have imported the needed snapshot. Once the exporting transaction finishes, new transactions can no longer import that snapshot. This mechanism lets workers see the exact same data state, though the exporting transaction can hold a snapshot for a long time and force vacuum to retain corresponding history.

Do not export a snapshot and leave the source transaction open indefinitely. Establish clear coordination: which workers have imported, which failed, when the source transaction can end, and how to handle a stalled worker.

## 8. Splitting Reports While Preserving Data Semantics

A common technique is splitting a large report into many small queries to shorten each query's duration. This preserves the same data state only if the query chunks share a snapshot or the underlying data has been frozen beforehand.

For example, keyset pagination by primary key:

```sql
SELECT id, total_amount
FROM orders
WHERE id > :last_id
ORDER BY id
LIMIT 10000;
```

The application fetches the next page using `last_id`. This reduces result size per call and avoids large offset costs. However, if each page runs in a separate transaction under `READ COMMITTED`, rows inserted, updated, or deleted between pages can prevent the report totals from reflecting a single snapshot.

There are three options:

1. **Accept data changing between pages:** use short transactions per page, suited for operational listings where report-wide consistency is not mandatory.
2. **Keep a shared snapshot:** use one long snapshot transaction or a snapshot shared across workers, while limiting duration and monitoring vacuum/purge impact.
3. **Freeze reporting data:** create a snapshot table or exported dataset at a fixed point in time, then paginate over the frozen data.

If the report uses aggregations, pagination order or filter conditions must be stable. Avoid large `OFFSET` over a changing dataset where row insertions/deletions can cause records to be duplicated or skipped across pages.

## 9. Monitoring Long Read Transactions in PostgreSQL

### Finding Long Transactions and Snapshots

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    query_start,
    backend_xmin,
    wait_event_type,
    wait_event,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

Columns to examine:

- `xact_start`: when the current transaction started; an old timestamp indicates the transaction may have been open a long time.
- `query_start`: when the current statement started; may differ widely from `xact_start` if the transaction runs multiple statements.
- `state`: distinguishes `active` from `idle in transaction`.
- `backend_xmin`: the xmin horizon held by the backend; an old value can force vacuum to preserve old versions.
- `wait_event_type` and `wait_event`: help identify what resource the backend is waiting on.

`backend_xmin` can be `NULL` depending on transaction state and type; do not use a single column alone to conclude whether a snapshot is pinned. Combine state, transaction age, isolation level, and workload.

### Checking What Vacuum Is Doing

```sql
SELECT
    pid,
    relid::regclass AS table_name,
    phase,
    heap_blks_total,
    heap_blks_scanned,
    heap_blks_vacuumed
FROM pg_stat_progress_vacuum;
```

This view shows progress of active vacuum commands. If vacuum runs yet dead tuples are not reclaimed as expected, inspect transactions or replication slots holding an old xmin.

### Inspecting SSI Predicate Locks

```sql
SELECT
    locktype,
    relation::regclass AS relation_name,
    page,
    tuple,
    mode,
    pid
FROM pg_locks
WHERE mode = 'SIReadLock';
```

`SIReadLock` entries are SSI read-tracking markers. They are not like `FOR UPDATE` row locks and normally do not block writers like exclusive locks. The count and granularity of predicate locks can vary based on PostgreSQL configuration and lock promotion.

## 10. Monitoring Transactions and Undo History in MySQL InnoDB

### Finding Long-Open Transactions

```sql
SELECT
    trx_id,
    trx_mysql_thread_id AS connection_id,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS age_seconds,
    trx_isolation_level,
    trx_state,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

A read transaction may be idle between two SQL statements. An empty `trx_query` does not mean the transaction has ended. Cross-reference connection id with the process list and application info to identify who owns the transaction.

### Viewing History List Length

```sql
SHOW ENGINE INNODB STATUS\G
```

In the `TRANSACTIONS` section, check active transactions and `History list length`. This metric reflects the length of undo history awaiting purge, not the exact count of transactions or old rows. Sample over time to determine whether the history list is growing or shrinking.

In InnoDB, a `REPEATABLE READ` transaction holding a read view for a long time can block purge from removing undo needed for the snapshot. While the write workload continues, the history list can grow even though the snapshot-holding transaction writes nothing at all.

## 11. Managing the Lifecycle of Long Read Transactions

### Set Intentional Time Limits

- Set query or transaction timeouts aligned with the report's SLA.
- Configure limits in both the database and application; ensure that on timeout, the transaction is properly rolled back or closed.
- Monitor `idle in transaction` and idle connections still holding open transactions.
- Cancel queries or connections through controlled procedures to avoid accidentally terminating transactions serving critical business operations.

In PostgreSQL, `statement_timeout` limits single-statement duration and `idle_in_transaction_session_timeout` closes sessions sitting idle in transaction for too long. `transaction_timeout` is available in newer PostgreSQL versions; verify your deployed version before using it. Timeouts do not replace proper transaction design: applications must still handle errors and release resources.

### Keep the Consistent Read Portion as Short as Possible

If a report requires multiple calculations, consider combining them into a single query or a short transaction to reduce snapshot lifetime. However, SQL tuning is not enough if the application keeps the transaction open while streaming results over the network or waiting for a user to download a file.

For large reports, read in batches, write results to a staging area or intermediate file, and close the read transaction as soon as the data has been captured. File transfer and formatting should happen after the snapshot is released if business logic permits.

### Do Not Change Isolation Levels Just to Dodge Errors

Downgrading from `SERIALIZABLE` to `READ COMMITTED` can shorten snapshot retention or avoid certain serialization failures, but it also weakens consistency guarantees. Only do this when the business tolerates results reflecting multiple points in time and does not rely on serializability assumptions.

Similarly, `DEFERRABLE` can avoid serialization failures for PostgreSQL read-only serializable transactions once a safe snapshot is acquired, but does not eliminate the vacuum impact of a long-lived snapshot. Manage both the wait for a safe snapshot and report runtime.

## 12. Solution Selection Workflow

When designing a long-running read task, follow this sequence:

1. **Determine consistency requirements:** can independent read queries see newer data at different times, or must the entire report use one snapshot?
2. **Determine serializability requirements:** must the outcome be equivalent to a serial transaction order, or is a consistent snapshot enough?
3. **Choose the isolation level:** `READ COMMITTED` for independent reads; `REPEATABLE READ` for a transaction-level snapshot; `SERIALIZABLE` when serializability is required.
4. **Consider deferrable mode:** on PostgreSQL, choose `SERIALIZABLE READ ONLY DEFERRABLE` if waiting for a safe snapshot is acceptable and you want to avoid serialization failures during reads.
5. **Evaluate snapshot lifetime:** measure query time, transaction duration, idle time, and data volume to read.
6. **Choose execution target:** primary, replica, snapshot table, or materialized view depending on freshness and load requirements.
7. **Set limits and monitor:** track long transactions, xmin/history list, vacuum/purge, and retry or timeout behavior.
8. **Test under concurrent load:** verify the report produces accurate results while writers run concurrently, while measuring cleanup impact and application latency.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `READ ONLY` means the transaction has zero impact on the database. | The transaction can still hold snapshots, locks, and resources; it can delay vacuum or purge. |
| A consistent snapshot always means SERIALIZABLE. | A snapshot provides a consistent view; SERIALIZABLE additionally guarantees outcomes equivalent to a serial execution order. |
| `DEFERRABLE` makes queries run faster. | It may make the transaction wait before acquiring a safe snapshot; the benefit is avoiding serialization failures afterward. |
| `SERIALIZABLE READ ONLY` is always exempt from serialization failures. | PostgreSQL can still abort a read-only serializable transaction; `DEFERRABLE` with a safe snapshot provides that failure-avoidance once the snapshot is acquired. |
| Running reports on a replica eliminates all snapshot issues. | Replicas can lag and long queries can conflict with recovery. |
| Splitting a query into pages always preserves the same snapshot. | Separate transactions per page can see different data states. Sharing a snapshot or freezing data is required to keep the same snapshot. |
| If a transaction is idle, its snapshot has definitely been released. | This depends on isolation level, cursors, and DBMS; check actual state. Idle transactions can still hold locks or other resources. |

## 14. Self-Check

**Why can a read-only transaction prevent PostgreSQL autovacuum from reclaiming dead tuples?**

If a transaction holds an old snapshot, row versions that the snapshot could still see must be preserved. Vacuum cannot remove them until the snapshot is no longer needed.

**What does `SERIALIZABLE READ ONLY DEFERRABLE` do before starting to read?**

PostgreSQL may wait to acquire a safe snapshot. Once a safe snapshot is obtained, the read-only transaction can execute without risk of aborting due to serialization failure.

**Does deferrable mode eliminate the cost of long read transactions?**

No. It removes the risk of serialization failures for eligible transactions, but the snapshot still exists while the transaction runs and can continue pinning old data history.

**When should READ COMMITTED be used instead of REPEATABLE READ?**

When each read statement is independent and the business accepts statements seeing committed data from different points in time. If calculations must share one snapshot, a stronger isolation or snapshot mechanism is needed.

**Does paginating a report guarantee all results come from the same point in time?**

No, if each page runs in its own transaction and acquires a fresh snapshot. You must keep a shared snapshot, export/import a snapshot, or build a frozen reporting dataset.

When choosing how to run long reports, balance three requirements: **how consistent the results must be, how long the snapshot must stay alive, and at what cost the database can retain old history during that window**. Isolation level configuration is only part of the decision; transaction lifecycle, pagination strategy, execution target, and vacuum/purge monitoring also determine whether the system operates reliably.

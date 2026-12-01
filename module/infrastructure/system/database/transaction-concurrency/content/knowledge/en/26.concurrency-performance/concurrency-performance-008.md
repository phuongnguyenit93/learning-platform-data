# Impact of Long-Running Read-Only Transactions on Version Retention

In DBMSs using MVCC (Multi-Version Concurrency Control), a read-only query can still significantly impact write performance and data cleanup. When a read transaction holds an old snapshot for a long time, the database must preserve every row version that snapshot could still observe. Other transactions continue executing `UPDATE` or `DELETE`, producing new versions, while cleanup mechanisms cannot yet reclaim the old versions needed by that reader.

Consequences vary by DBMS: PostgreSQL accumulates dead tuples and restricts VACUUM via its visibility horizon; InnoDB retains undo history so purge falls behind; SQL Server retains row versions in its version store; Oracle needs undo longer to reconstruct consistent reads and throws `ORA-01555` if undo is overwritten before the query finishes.

The key point is that **read-only does not mean resource-free**. A transaction that writes nothing can still hold snapshots, row versions, or metadata locks. Distinguish the runtime of a single `SELECT` from the lifetime of its enclosing transaction, as each DBMS and isolation level follows different snapshot rules.

## 1. MVCC and Why Old Versions Must Be Retained

MVCC lets readers observe a consistent view of data while writers create new versions. Rather than forcing readers and writers to block each other constantly, the database retains needed versions so each snapshot sees the proper state for its point in time.

Example of an account starting with balance 100:

```text
Reader R takes snapshot S1 and reads balance = 100
                         |
Writer W1 updates balance = 90 and COMMITs
                         |
Writer W2 updates balance = 70 and COMMITs
                         |
Reader R still needs to see balance = 100
```

Reader R must continue seeing 100 under its old snapshot even though current state is 70. If the database deleted version 100 right after W1 committed, R could not reconstruct the right result. Therefore, the system retains old versions until it is certain no reader needs them anymore.

A snapshot typically tracks which transactions have committed, which remain active, and which started after the visibility boundary. From that metadata, the engine decides which versions are visible. **The older the snapshot, the larger the set of versions that may need retention**, especially under continuous writes on the same tables.

### 1.1. Readers Do Not Necessarily Lock Rows

An advantage of MVCC is that ordinary consistent reads generally do not acquire exclusive or blocking locks on the rows they read. Writers can keep updating while readers read versions matching their snapshot. This lowers direct blocking while shifting part of the cost to version storage and cleanup.

Do not assume readers hold no locks at all. For example, PostgreSQL still takes a table-level `ACCESS SHARE` lock for `SELECT`, typically held until transaction end; this is compatible with normal reads/writes yet conflicts with certain DDL requiring `ACCESS EXCLUSIVE`. InnoDB also acquires metadata locks on accessed tables. SQL Server takes schema stability locks during queries. Exact locks depend on the statement, isolation level, and DBMS.

### 1.2. Long-Running Statements and Long-Running Transactions Are Different Cases

- **Long-running statement:** a slow `SELECT` holds the snapshot needed for the entire statement execution.
- **Long-running transaction:** a transaction may hold a snapshot across multiple statements, depending on isolation level and engine.
- **Idle transaction:** no statement is running, yet the transaction stays open. It may pin a stable snapshot or metadata/table locks depending on DBMS and isolation.

A 20-minute `SELECT` can retain versions for 20 minutes even as a single statement. A `REPEATABLE READ` transaction open for 20 minutes can hold a snapshot across multiple statements, including intervals when the application runs no SQL at all. Measure both query age and transaction age.

## 2. Snapshot Lifetime by Isolation Level

Identical isolation level names do not guarantee identical snapshot retention across DBMSs.

| DBMS / Read Mode | How Long Is the Snapshot Typically Held? | Version Cleanup Risk |
|---|---|---|
| PostgreSQL `READ COMMITTED` | Each statement gets its own snapshot | A long-running SELECT holds its snapshot until the statement finishes; an idle transaction between statements usually does not pin the same snapshot |
| PostgreSQL `REPEATABLE READ` / `SERIALIZABLE` | Stable snapshot for the transaction | Prolonged transactions can pin an old `xmin` across multiple statements |
| MySQL InnoDB `READ COMMITTED` | Consistent reads typically take a fresh read view per statement | Long statements retain a read view while running |
| MySQL InnoDB `REPEATABLE READ` | Consistent-read view is typically held until transaction end | A transaction that reads once and sits idle can still pin undo history needed for its read view |
| SQL Server RCSI | Statement-level row-version snapshot | A long statement prevents needed versions from being cleaned up |
| SQL Server `SNAPSHOT` | Transaction-level snapshot | Prolonged read-only transactions can hold the version store open for a long time |
| Oracle ordinary read consistency | Consistent read per query statement/SCN | Long queries require undo retained long enough to reconstruct blocks at the start SCN |
| Oracle `SET TRANSACTION READ ONLY` | Transaction-level read consistency | Statements in the transaction share one view; older undo may need longer retention |

This is a general model. Check your DBMS version documentation, query types, cursors, and special snapshot options before deducing exact version retention behavior.

## 3. PostgreSQL: Old Snapshots Pin Dead Tuples

PostgreSQL stores tuple versions in the heap. When a row is updated or deleted, the old tuple is not physically removed immediately. VACUUM can only reclaim tuples once the visibility horizon shows no active snapshot can see them.

### 3.1. READ COMMITTED: Statement-Scoped Snapshots

Under `READ COMMITTED`, each ordinary statement takes a fresh snapshot. A transaction can remain open for a long time, yet once a `SELECT` completes and nothing else pins a snapshot, the next statement receives a newer snapshot.

```sql
BEGIN ISOLATION LEVEL READ COMMITTED;

SELECT balance FROM account WHERE account_id = 7;
-- Statement ends; this statement's snapshot is not retained
-- as a fixed snapshot for subsequent statements.

-- Application may sit idle in transaction here.

SELECT balance FROM account WHERE account_id = 7;
-- New statement acquires a new snapshot.

COMMIT;
```

This does not mean every idle `READ COMMITTED` transaction is harmless. It can still hold table locks until completion; cursors, exported snapshots, prior writes, or other backend states can affect cleanup. Inspect `backend_xmin` rather than relying solely on `xact_start`.

### 3.2. REPEATABLE READ: Snapshot Held Until Transaction End

Under `REPEATABLE READ`, PostgreSQL retains a stable transaction snapshot. If a reader takes a snapshot and then sits idle, writers can still update rows, yet VACUUM must preserve tuples visible to that old reader.

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT balance
FROM account
WHERE account_id = 7;

-- Keep transaction open; later statements continue using the old snapshot.
-- End with COMMIT or ROLLBACK.
```

`READ ONLY` only restricts allowed operations inside the transaction; it does not expire the snapshot any earlier. A read-only report can still pin an old `xmin` and block VACUUM from reclaiming tuples.

### 3.3. VACUUM and Table Bloat

Suppose a `REPEATABLE READ` report starts when a table holds version V1. Workers then create V2, V3, and V4. The reader still needs V1; VACUUM cannot reclaim versions needed by that snapshot. As writes continue, dead tuples accumulate, pages fill with dead versions, and the relation bloats.

Consequences:

- Heap/indexes grow larger than the live dataset.
- Sequential scans traverse more pages.
- Cache holds less useful live data.
- VACUUM faces a large backlog once the old snapshot ends.
- Autovacuum may run repeatedly without reclaiming tuples pinned by the horizon.
- Wraparound/freeze pressure rises if VACUUM cannot advance past old transaction IDs.

VACUUM normally frees space for reuse inside the relation; it does not necessarily shrink files on the filesystem. Do not reach for `VACUUM FULL` as a first reflex, since it rewrites the table under an aggressive lock.

### 3.4. Observing Snapshots and VACUUM

Find backends holding `xmin`:

```sql
SELECT pid,
       usename,
       application_name,
       state,
       xact_start,
       query_start,
       clock_timestamp() - xact_start AS transaction_age,
       backend_xmin,
       age(backend_xmin) AS xmin_age,
       left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY age(backend_xmin) DESC;
```

Find tables with high dead tuple counts:

```sql
SELECT schemaname,
       relname,
       n_live_tup,
       n_dead_tup,
       last_autovacuum,
       autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

Monitor active VACUUM runs:

```sql
SELECT pid,
       relid::regclass AS relation,
       phase,
       heap_blks_total,
       heap_blks_scanned,
       heap_blks_vacuumed
FROM pg_stat_progress_vacuum;
```

`n_dead_tup` is a statistical estimate. An old `backend_xmin` is a major clue, though not the only horizon holder; also check replication slots, prepared transactions, and standby feedback.

### 3.5. Standby Snapshots and `hot_standby_feedback`

Long queries on a hot standby can conflict with WAL replay when the primary needs to clean up tuples. When `hot_standby_feedback` is enabled, the standby reports its `xmin` back to the primary to reduce query cancellations; in return, the primary must retain dead tuples longer.

This trades primary bloat against standby query stability. Moving queries to a replica does not automatically eliminate version retention costs. Monitor standby query age, feedback `xmin`, primary dead tuples, and replication lag.

Replication slots can also pin `xmin` or `catalog_xmin`, while `restart_lsn` pins WAL. These are related retention mechanisms, not identical: tuple-version retention and WAL retention must be diagnosed separately.

## 4. MySQL InnoDB: Read Views Pin Undo History

InnoDB uses the undo log to reconstruct older row versions for consistent reads. When a transaction updates a row, prior values go into undo records. Readers holding an old read view may need those undo records to see the state matching their snapshot.

InnoDB's purge threads can remove undo history only when no active read view needs it. If a `REPEATABLE READ` transaction holds a snapshot open for long, purge cannot advance past versions needed by that snapshot. History list length grows, undo tablespaces expand, and cleanup faces heavier catch-up once the transaction ends.

### 4.1. READ COMMITTED and REPEATABLE READ

In InnoDB `READ COMMITTED`, each consistent read typically creates a new read view. In `REPEATABLE READ`, consistent reads within a transaction typically reuse the same read view once created. Hence, a read-only transaction can pin undo history even while no SQL statement is currently running.

Example:

```sql
SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;
START TRANSACTION READ ONLY;

SELECT balance
FROM account
WHERE account_id = 7;

-- Keep transaction open after SELECT completes.
-- UPDATEs from other sessions keep generating undo history.

COMMIT;
```

If you need a read view immediately at transaction start for a consistent snapshot, InnoDB supports `START TRANSACTION WITH CONSISTENT SNAPSHOT` under suitable isolation settings. Verify behavior and syntax for your MySQL version.

### 4.2. History List Length and Purge Lag

`SHOW ENGINE INNODB STATUS` includes a TRANSACTIONS section reporting `History list length`. Continuous growth can signal purge falling behind or an old read view pinning undo history. Never rely on one fixed threshold for every workload; watch trends, growth rate, DML volume, and undo size.

```sql
SHOW ENGINE INNODB STATUS\G
```

Find long-open transactions:

```sql
SELECT trx_id,
       trx_state,
       trx_started,
       TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS trx_age_seconds,
       trx_mysql_thread_id,
       trx_isolation_level,
       trx_is_read_only,
       trx_rows_locked,
       trx_rows_modified,
       trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

A read-only transaction can show `trx_rows_locked` equal to 0 yet still hold a read view and block purge. Searching only for transactions with high row locks will miss this class of reader.

### 4.3. Consequences and Mitigations

- Growing history list length and prolonged purge lag.
- Undo tablespace growth or failure to truncate/reuse space as expected.
- Higher version-management overhead and purge backlog impacting DML.
- Increased storage I/O as undo history expands.
- Long transactions delaying undo reclamation even without locking rows.

Common fixes include keeping transactions short, avoiding holding consistent reads across external waits, batching reports when separate snapshots are acceptable, and monitoring `innodb_trx` alongside InnoDB status. `innodb_lock_wait_timeout` governs lock waits—it does not resolve an old read view pinning undo. Increasing timeouts or adding purge threads cannot override an active snapshot's visibility requirements.

## 5. SQL Server: Row Version Store in tempdb or Persistent Version Store

SQL Server can use row versioning to serve readers without holding long shared row locks like classic locking reads. Two common modes:

- **READ_COMMITTED_SNAPSHOT (RCSI):** each statement reads a consistent snapshot as of statement start.
- **SNAPSHOT isolation:** the transaction reads from the snapshot established for the transaction.

Required row versions live in the version store. A long-running reader can prevent cleanup from deleting versions it still needs. Traditionally, the version store resides in `tempdb`; when Accelerated Database Recovery (ADR) is enabled, versions supporting ADR reside in the Persistent Version Store (PVS) inside the user database. Distinguish row-versioning version store from PVS according to SQL Server version and configuration.

### 5.1. RCSI and SNAPSHOT Differ in Snapshot Lifetime

Under RCSI, a long-running SELECT pins required versions for the duration of that statement. Once the statement finishes, its snapshot is no longer needed; the next statement in the same `READ COMMITTED` transaction can read a newer snapshot.

Under `SNAPSHOT`, a transaction can run multiple statements and keep seeing its initial snapshot. If a read-only transaction stays open long, the version store must retain versions needed by that snapshot until transaction end.

```sql
-- Database configuration (executed by DBA per separate plan):
ALTER DATABASE appdb SET ALLOW_SNAPSHOT_ISOLATION ON;
ALTER DATABASE appdb SET READ_COMMITTED_SNAPSHOT ON;
```

These two options serve different purposes. Changing them requires reviewing active transactions, connections, and application behavior; never toggle them casually while production workloads rely on current isolation semantics.

### 5.2. Monitoring Snapshot Transactions

```sql
SELECT session_id,
       transaction_id,
       transaction_sequence_num,
       first_snapshot_sequence_num,
       elapsed_time_seconds,
       is_snapshot
FROM sys.dm_tran_active_snapshot_database_transactions
ORDER BY elapsed_time_seconds DESC;
```

This view identifies active snapshot transactions and their lifetimes. DMV permissions depend on SQL Server version and server/database privileges.

Monitor version store space usage in tempdb:

```sql
SELECT DB_NAME(database_id) AS database_name,
       reserved_page_count,
       reserved_space_kb
FROM sys.dm_tran_version_store_space_usage
ORDER BY reserved_space_kb DESC;
```

Monitor total tempdb file space usage:

```sql
USE tempdb;

SELECT SUM(version_store_reserved_page_count) * 8 AS version_store_kb,
       SUM(unallocated_extent_page_count) * 8 AS unallocated_kb,
       SUM(user_object_reserved_page_count) * 8 AS user_object_kb,
       SUM(internal_object_reserved_page_count) * 8 AS internal_object_kb
FROM sys.dm_db_file_space_usage;
```

If ADR is enabled, monitor the Persistent Version Store using the appropriate version-specific DMV, such as `sys.dm_tran_persistent_version_store_stats`. Do not infer PVS growth solely from `tempdb` space or vice versa.

### 5.3. Consequences

- Version store expands and puts pressure on `tempdb`/PVS.
- Cleanup must keep old versions for long-lived snapshots.
- `tempdb` can run out of space or suffer heavy I/O.
- Prolonged snapshot transactions slow version reclamation.
- With multiple row-versioning workloads, one long reader can impact every database sharing the version store.

Mitigations include query duration limits, alerting on long snapshot transactions, optimizing reports, avoiding holding transactions across external work, and sizing `tempdb`/storage appropriately. Client command timeouts do not always guarantee transaction rollback; applications must handle cancellations and transaction state cleanly.

## 6. Oracle: Undo Retention and Consistent Reads

Oracle provides read consistency by reconstructing block versions as of a given SCN (System Change Number). When a transaction modifies a block, prior state is recorded in undo. A query starting at a given SCN may need undo to read data as it existed at that point.

A long-running SELECT may need old undo records throughout the query. If undo is overwritten before the query finishes, Oracle cannot reconstruct the consistent version and raises:

```text
ORA-01555: snapshot too old
```

### 6.1. Statement-Level and Transaction-Level Read Consistency

Ordinary SELECT statements use statement-level read consistency. If the application runs `SET TRANSACTION READ ONLY`, the transaction receives transaction-level read consistency: multiple statements inside the transaction see the same logical state. This helps multi-query reports needing one consistent point in time, yet can require retaining older undo for longer.

```sql
SET TRANSACTION READ ONLY;

SELECT SUM(amount) FROM invoice;
SELECT COUNT(*) FROM invoice WHERE status = 'OPEN';

COMMIT;
```

If the transaction stays open while writers continuously modify tables, Oracle must retain enough undo for reads to reconstruct the snapshot. `READ ONLY` does not reduce undo requirements.

### 6.2. Monitoring Undo and Long Queries

```sql
SELECT begin_time,
       end_time,
       undoblks,
       txncount,
       maxquerylen,
       maxqueryid,
       tuned_undoretention,
       ssolderrcnt,
       unxpstealcnt,
       nospaceerrcnt
FROM v$undostat
ORDER BY begin_time DESC;
```

Useful columns:

- `MAXQUERYLEN`: longest query duration in the statistics interval.
- `TUNED_UNDORETENTION`: retention target tuned by Oracle from workload and undo capacity.
- `SSOLDERRCNT`: snapshot-too-old errors recorded in the interval.
- `UNXPSTEALCNT`: unexpired undo extents stolen due to space pressure under relevant conditions.
- `NOSPACEERRCNT`: out-of-undo-space errors.

To inspect transactions actively consuming undo:

```sql
SELECT s.sid,
       s.serial#,
       s.username,
       s.status,
       s.module,
       s.sql_id,
       t.start_time,
       t.used_ublk,
       t.used_urec
FROM v$session s
JOIN v$transaction t ON t.addr = s.taddr
WHERE s.type = 'USER'
ORDER BY t.start_time;
```

A read-only reader may not appear in `V$TRANSACTION` as a transaction generating undo. Combine running SQL, query start time, SCN/snapshot info, and `V$UNDOSTAT`; never rely solely on `V$TRANSACTION` to locate every reader relying on undo.

### 6.3. `UNDO_RETENTION` Is Not an Absolute Guarantee in All Settings

`UNDO_RETENTION` is a retention target, yet actual retention depends on undo tablespace size, workload, and settings like retention guarantee. Without sufficient space and an appropriate guarantee, Oracle may reuse needed undo and long queries hit `ORA-01555`.

Raising `UNDO_RETENTION` without adequate disk space does not fix the issue. Estimate undo generation rate, longest query runtime, and undo tablespace size, and monitor `V$UNDOSTAT`.

## 7. Cross-DBMS Impact Comparison

| DBMS | Version Retention Mechanism | Common Symptoms | Primary Consequences |
|---|---|---|---|
| PostgreSQL | Heap tuple versions and visibility horizon | Old `backend_xmin`, rising dead tuples, autovacuum unable to reclaim | Table/index bloat, VACUUM backlog, freeze pressure |
| MySQL InnoDB | Undo records and read views | Rising history list length, long-lived transaction read views | Purge lag, undo growth, higher cleanup cost |
| SQL Server RCSI/SNAPSHOT | Row version store in tempdb; PVS with ADR | Long snapshot transactions, growing version store/PVS | tempdb/PVS growth, I/O and cleanup pressure |
| Oracle | Undo records for SCN-based consistent reads | Long queries, insufficient tuned retention, rising `SSOLDERRCNT` | `ORA-01555`, undo tablespace pressure |

Engines differ in how versions are stored, yet share the same rule: **old versions cannot be reclaimed while a valid reader still needs them**. Even a reader taking zero write locks can raise storage and cleanup costs for writers.

## 8. Performance Effects of Long Read-Only Transactions

### 8.1. Increased Version Storage Footprint

Writers keep creating new versions while readers pin old versions. Growth scales with write rate, modified row count, snapshot hold time, and engine cleanup speed. A long query on a static table has minor impact; an old snapshot on a table updating thousands of rows per second can be very costly.

### 8.2. Higher Cleanup CPU and I/O

Once the snapshot closes, the engine must work through the accumulated backlog: PostgreSQL VACUUM scanning heaps/indexes, InnoDB purging undo history, SQL Server cleaning the version store, Oracle managing undo extents. Cleanup competes with application workloads for CPU and I/O.

### 8.3. Indirect Latency Increases for Writers

MVCC readers rarely block writers row-by-row, yet version retention expands dataset footprint and management overhead. Writers can slow down due to extra I/O, cache misses, cleanup backlogs, or storage pressure. Never judge a long reader's impact purely by lock wait metrics.

### 8.4. Impact on DDL and Metadata

Some engines hold metadata/schema locks until transaction end. For instance, PostgreSQL `SELECT` holds an `ACCESS SHARE` table lock until transaction completion; it is compatible with normal DML yet blocks DDL requiring `ACCESS EXCLUSIVE`. InnoDB metadata locks can likewise stall DDL behind an open transaction that accessed the table. Thus a long read-only transaction can block schema changes even without row write locks.

### 8.5. Secondary Operational Risks

- Unexpected growth in disk, `tempdb`, or undo tablespaces.
- Extra load on backups, restores, replicas, and maintenance tasks.
- Autovacuum/purge/version cleanup falling behind.
- Late storage alerts if monitoring only total database size instead of version backlogs.
- Long reports on replicas feeding back to the primary via feedback or replication conflicts.

## 9. Identifying Long Readers Actually Pinning Versions

Do not simply hunt for the transaction open the longest. Separate three factors:

1. **Snapshot age:** the oldest snapshot or read view the engine must still honor.
2. **Write churn:** the rate of new version creation on relevant tables while that snapshot remains active.
3. **Cleanup backlog:** the volume of versions/dead tuples/undo awaiting reclamation.

A long transaction on an almost read-only table causes little bloat. Conversely, short back-to-back transactions or one long reader over heavily written tables can create heavy pressure. Correlate snapshot age with write rate and version-store metrics.

### 9.1. PostgreSQL

Inspect `pg_stat_activity.backend_xmin`, `xact_start`, `query_start`, isolation level (if captured at the app tier), `pg_stat_user_tables.n_dead_tup`, `pg_stat_progress_vacuum`, and replication slot `xmin`. `pg_stat_activity` does not expose an isolation level column for every session; record isolation in `application_name`/logs or application telemetry when needed.

### 9.2. MySQL

Join `information_schema.innodb_trx` with processlist; monitor `trx_started`, `trx_isolation_level`, `trx_is_read_only`, `trx_query`, and History list length in InnoDB status. A read-only transaction may hold zero row locks yet still pin a read view.

### 9.3. SQL Server

Monitor `sys.dm_tran_active_snapshot_database_transactions`, `sys.dm_tran_version_store_space_usage`, `sys.dm_db_file_space_usage`, and PVS DMVs when ADR is enabled. Locate the oldest snapshot transaction rather than looking only at active running requests.

### 9.4. Oracle

Monitor query age/SQL ID, `V$UNDOSTAT` (`MAXQUERYLEN`, `TUNED_UNDORETENTION`, `SSOLDERRCNT`), and undo tablespace usage. A consistent-read query can pin an SCN needing undo without showing up as an undo-generating transaction in `V$TRANSACTION`.

## 10. PostgreSQL Hands-On Lab: Read-Only Reader Pinning an Old Snapshot

This lab uses two independent PostgreSQL sessions and a dedicated table. The goal is observing a `REPEATABLE READ READ ONLY` reader continuing to see the old value while a writer updates rows and VACUUM must retain tuples needed for the snapshot.

### 10.1. Prepare Test Data

Run outside a transaction in an admin session:

```sql
DROP TABLE IF EXISTS mvcc_reader_demo;

CREATE TABLE mvcc_reader_demo (
    id INTEGER PRIMARY KEY,
    value INTEGER NOT NULL
);

INSERT INTO mvcc_reader_demo VALUES (1, 100);
ANALYZE mvcc_reader_demo;
```

Open session A (reader) and session B (writer/monitor). You can set distinct `application_name` values to tell them apart.

### 10.2. Session A: Acquire Snapshot and Read

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;

SELECT value
FROM mvcc_reader_demo
WHERE id = 1;
```

The result is 100. Keep transaction A open without committing.

### 10.3. Session B: Perform Multiple Updates

```sql
UPDATE mvcc_reader_demo SET value = 110 WHERE id = 1;
UPDATE mvcc_reader_demo SET value = 120 WHERE id = 1;
UPDATE mvcc_reader_demo SET value = 130 WHERE id = 1;
```

These statements auto-commit or run in separate transactions. Checking the current value in a new session returns 130.

### 10.4. Session A Reads Again

In session A:

```sql
SELECT value
FROM mvcc_reader_demo
WHERE id = 1;
```

A still sees 100 because the `REPEATABLE READ` transaction retains its initial snapshot. A fresh session sees 130.

### 10.5. Inspect `xmin` and Run VACUUM

In session B:

```sql
SELECT pid,
       application_name,
       state,
       xact_start,
       backend_xmin,
       age(backend_xmin) AS xmin_age
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY age(backend_xmin) DESC;
```

You can observe A's backend holding an old `backend_xmin`. Run VACUUM outside a transaction:

```sql
VACUUM (VERBOSE) mvcc_reader_demo;
```

VACUUM runs, yet cannot reclaim tuples still required by A's snapshot. Exact verbose output depends on PostgreSQL version and page/index state; do not require one specific log line as the sole pass criterion for this lab.

### 10.6. Close the Reader and Vacuum Again

In session A:

```sql
COMMIT;
```

Then in session B:

```sql
VACUUM (VERBOSE) mvcc_reader_demo;
```

Once no old snapshot needs those versions, VACUUM can reclaim them for reuse. `pg_stat_user_tables.n_dead_tup` is an estimate and may update with delay; the lab goal is observing the snapshot-to-version-retention link, not proving immediate file shrinkage.

## 11. Reducing Impact While Preserving Report Consistency

Large reports cannot always be compressed into a fast single SELECT. Choose strategies based on consistency requirements.

### 11.1. Batch the Report

Read via keyset pagination, process each chunk, and close the transaction after every chunk. This shrinks snapshot lifetime, though separate chunks may observe data at different points in time. If the report requires one unified snapshot, choose a different approach instead of silently altering semantics.

Keyset pagination example:

```sql
SELECT order_id, total_amount
FROM orders
WHERE order_id > :last_seen_id
ORDER BY order_id
LIMIT 1000;
```

Each batch runs in its own transaction. Decide how rows inserted or updated mid-export are handled and ensure pagination keys are deterministic.

### 11.2. Use Reporting Copies or Scheduled Snapshots

Build staging tables, materialized views, snapshot exports, or scheduled data copies. Reports query the frozen copy rather than holding long snapshots against hot transactional tables. Document data freshness lag and sync mechanics clearly.

Reading from a replica offloads query CPU from the primary, yet does not guarantee eliminating version retention: PostgreSQL standby feedback can pin tuples on the primary; SQL Server secondaries have their own versioning and redo interactions; Oracle standbys also carry read-consistency and undo considerations. Measure on both primary and replicas.

### 11.3. Close Cursors and Transactions Immediately After Fetching

Never leave server-side cursors or read-only transactions open while the application serializes output, compresses files, uploads objects, or waits on users. Once all rows are fetched, close the cursor and end the transaction before post-processing.

### 11.4. Use the Minimum Required Isolation Level

If a report only needs per-statement consistency, avoid holding a transaction-level snapshot open. If multiple statements must observe the exact same state, a transaction-level snapshot may genuinely be required; in that case, control runtime, version capacity, and execution schedule.

Never downgrade isolation solely to trim version retention if it causes a report to sum slices from different points in time when users expect a consistent snapshot.

### 11.5. Set Appropriate Timeouts

Timeouts bound forgotten queries or transactions, provided they match the workload:

- PostgreSQL `statement_timeout` bounds statement duration; `idle_in_transaction_session_timeout` terminates idle-in-transaction sessions without killing an actively running SELECT.
- MySQL offers execution time limits for certain SELECTs plus separate connection/lock timeouts; `innodb_lock_wait_timeout` does not limit read-view age.
- SQL Server relies on command timeouts/cancellations and application policies; ensure transactions end cleanly after cancellation.
- Oracle offers Resource Manager or profile limits; `IDLE_TIME` targets inactive sessions, not actively running long queries.

Overly aggressive timeouts can kill legitimate reports. Measure query runtimes, establish SLAs, and provide resume/retry flows before enforcing strict cutoffs.

## 12. Common Misconceptions

**Read-only transactions cannot affect writers.** False. They can pin snapshots that force the engine to keep old versions, and they can hold metadata/table locks.

**No row locks means no version retention.** False. MVCC readers may take zero row locks while still requiring old row versions.

**All long-open transactions pin old snapshots identically.** False. PostgreSQL `READ COMMITTED` differs from `REPEATABLE READ`; InnoDB `READ COMMITTED` differs from `REPEATABLE READ`; SQL Server RCSI uses statement snapshots while SNAPSHOT uses transaction snapshots.

**Running VACUUM or aggressive purge deletes versions still needed.** False. Cleanup must respect active readers; adding cleanup workers cannot override a valid snapshot.

**Moving reports to a replica always solves the problem.** False. Replicas can still introduce standby feedback, undo/version retention, or replay conflicts.

**Lock timeouts fix long read-only transactions.** False. Consistent reads may not wait on locks at all. You need query/transaction timeouts or better snapshot management.

**Raising undo retention always prevents ORA-01555.** False. Sufficient undo space and workload capacity are required; retention settings alone do not create physical space.

## 13. Operational Checklist

When version stores, undo history, or dead tuples grow, check:

1. Is any long-running SELECT pinning a statement snapshot?
2. Is any transaction-level snapshot open (PostgreSQL `REPEATABLE READ`, InnoDB `REPEATABLE READ`, SQL Server `SNAPSHOT`, Oracle read-only transaction)?
3. How long has the transaction been idle and how long has the query been running?
4. Does the reader hold an open cursor or exported snapshot?
5. How high is write churn on the affected tables while that reader lives?
6. Do PostgreSQL `backend_xmin`, dead tuples, autovacuum, or replication slots indicate a pinned horizon?
7. Are InnoDB History list length and purge lag rising continuously?
8. Is SQL Server version store/PVS growing, and which snapshot transaction is oldest?
9. In Oracle `V$UNDOSTAT`, are `SSOLDERRCNT`, `UNXPSTEALCNT`, or `NOSPACEERRCNT` increasing?
10. Does the reader truly require a unified multi-statement snapshot, or can it be batched?
11. Can the workload move to a snapshot export, staging table, or materialized report?
12. Are transactions, cursors, and connections closed right after reading finishes?
13. Are timeouts tuned properly, with resume/lookup workflows if aborted?

## 14. Conclusion

Long-running read-only transactions can still impose heavy concurrency overhead because MVCC must preserve row versions required by active snapshots. PostgreSQL retains old heap tuples until the visibility horizon advances; InnoDB retains undo history for read views; SQL Server retains row versions in `tempdb` or PVS depending on configuration; Oracle relies on undo to reconstruct SCN-consistent reads.

Effects show up as table bloat, vacuum/purge backlogs, version-store or undo growth, elevated I/O, and snapshot errors. Measure query and transaction ages, determine snapshot lifetimes by isolation level, correlate with write churn and cleanup backlogs, and either shorten snapshot lifetimes or isolate reporting onto dedicated snapshots. A read-only transaction is still an active participant in the concurrency system and needs lifecycle management just like a write transaction.

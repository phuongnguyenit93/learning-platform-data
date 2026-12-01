# Monitoring Old Versions, Undo, and Garbage Collection Pressure

Database engines supporting MVCC (Multi-Version Concurrency Control) retain multiple versions of the same row over a period of time. When a transaction updates or deletes data, older versions may still be needed by transactions reading an earlier snapshot. The database is only allowed to reclaim an old version once no reader can possibly need it anymore.

If long-running read transactions, long-open cursors, replicas, or replication slots hold back an old data horizon, cleanup can fall behind. When that happens, the system accumulates dead tuples, undo history, version store entries, or WAL. Common consequences include storage growth, slower queries, checkpoints/purges/vacuums failing to keep up, and occasional errors such as snapshot too old or out of space.

To diagnose accurately, monitor three factors simultaneously: **who is pinning old versions, how fast new versions are being generated, and how fast cleanup is processing them**. Version storage mechanisms and metric names differ across PostgreSQL, MySQL/InnoDB, Oracle, and SQL Server, so never apply one universal threshold across all engines.

## 1. Why Are Old Versions Created?

Under MVCC, a transaction reads data according to a snapshot defined by its isolation level. Another transaction may update the same row and commit while the reader is still running. To prevent the reader from seeing a half-old, half-new state, the database must retain the version visible to the reader's snapshot.

Example with an account row having balance `100`:

```text
Time 1: R1 starts reading and sees balance = 100.
Time 2: W1 updates balance = 80 and COMMITs.
Time 3: R1 continues querying under its old snapshot.

R1 may still need the balance = 100 version.
New reader R2 sees balance = 80.
```

The database cannot remove version `100` immediately when W1 commits if R1 may still need it. An old version becomes eligible for collection only when no active snapshot or recovery mechanism can reference it.

### General Lifecycle

```text
UPDATE / DELETE
       |
       v
Create new version or store before-image
       |
       v
Old version still needed by active snapshots
       |
       v
Old snapshot ends / retention horizon advances
       |
       v
VACUUM / PURGE / VERSION CLEANUP
       |
       v
Old version no longer needed
       |
       v
Space can be reused or reclaimed
```

Collection does not necessarily shrink database files on disk right away. Many engines simply mark space inside the file as reusable for future writes. Returning space to the filesystem may require a table rewrite, shrink, or dedicated operation and is often expensive.

## 2. Sources That Can Pin Old Versions

An old version can remain needed for several reasons:

- **Long-running read transactions:** a transaction holds an old snapshot while data is continuously updated.
- **Open but idle transactions:** an application read data and left the connection idle in transaction.
- **Cursors or streaming results:** an application reads results incrementally over a long duration, keeping the transaction/snapshot open.
- **Snapshot isolation:** a transaction must see the same snapshot across its entire lifetime, even across multiple statements.
- **Replication or logical decoding:** a subscriber or replication slot can pin a data horizon or WAL position to guarantee resumable synchronization.
- **Backups or consistent read jobs:** certain backup, export, or reporting workflows require a stable snapshot over an extended period.
- **Application-stalled transactions:** a thread waits on a lock, calls an HTTP API, or waits for user input while keeping a transaction open.

Not every long transaction necessarily pins an old snapshot. For example, in PostgreSQL, an old `xact_start` is a signal to investigate, while `backend_xmin` shows whether the backend holds an `xmin` horizon relevant to cleanup. Combine multiple metrics rather than concluding from transaction age alone.

## 3. How Does Garbage Collection Pressure Build Up?

You can model it simply:

```text
Old version generation rate > Cleanup rate
                    |
                    v
              Backlog grows
                    |
                    v
      Storage / I/O / CPU pressure rises
                    |
                    v
   Queries, commits, or checkpoints slow down
```

Three signal groups to monitor:

| Group | Question to Answer | Example Metrics |
|---|---|---|
| Retention horizon | Which snapshot or oldest transaction is pinning the horizon? | Transaction age, oldest snapshot, `xmin`, read view, snapshot transaction sequence |
| Generation rate | How fast is the database creating old versions? | `UPDATE`/`DELETE` rate, undo bytes, WAL bytes, version store growth |
| Cleanup throughput | How much work is the collector completing? | `VACUUM` progress, purge history, checkpoint progress, version store cleanup |

A large backlog number alone does not prove an incident. What matters is the trend: is the backlog growing steadily, is an old transaction pinning the horizon, is cleanup making progress, and is remaining capacity sufficient for expected workload?

## 4. Common Symptoms

Old-version retention pressure can manifest in several ways:

- Rapid growth of database files, undo tablespaces, `tempdb`, or WAL.
- Shrinking free filesystem space even though logical application data has barely grown.
- Vacuum or purge running continuously without reducing backlog.
- Slower read queries due to traversing long version chains or dead versions.
- Checkpoints unable to complete or WAL unable to recycle.
- `ORA-01555: snapshot too old` when Oracle can no longer retain undo needed for a consistent read.
- Sustained growth in MySQL/InnoDB `History list length`.
- High dead tuples, lagging autovacuum, or transaction ID wraparound warnings in PostgreSQL.
- Growing version store in `tempdb` or growing Persistent Version Store (PVS) when Accelerated Database Recovery is enabled in SQL Server.
- Slower write transactions due to I/O, lock waits, or cleanup competing for resources with application workloads.

Not every instance of file growth is caused by old versions. Index bloat, genuine data growth, log retention, replication lag, backups, and preallocated files can also consume disk. Identify exactly what kind of data is being retained.

## 5. PostgreSQL: Dead Tuples, VACUUM, and xmin Horizon

PostgreSQL implements MVCC using tuple versions stored directly in the heap. An `UPDATE` normally creates a new tuple and marks the old tuple as no longer current; a `DELETE` marks the tuple as deleted. Old versions are not removed immediately because active snapshots may still see them.

PostgreSQL does not use a centralized undo log like InnoDB or Oracle for normal MVCC reads. Old row versions live in the heap; `VACUUM` cleans up obsolete tuples and manages free space reuse.

### Key Metrics

- `n_dead_tup`: estimated count of dead tuples in a table.
- `last_autovacuum`, `autovacuum_count`: timestamps and counts of recent autovacuum runs.
- `backend_xmin`: `xmin` horizon held by a backend, which can prevent vacuum from removing old tuples.
- `age(datfrozenxid)`: transaction ID age relative to the database freeze horizon, critical for monitoring wraparound risk.
- `pg_stat_progress_vacuum`: progress of currently running `VACUUM` operations.
- `pg_replication_slots.xmin` and `catalog_xmin`: slots can pin regular or catalog tuples.
- `restart_lsn`: WAL position still needed by a replication slot; can retain WAL segments on disk.

### Finding Long Transactions and Old Snapshots

```sql
SELECT
    pid,
    usename,
    application_name,
    state,
    xact_start,
    now() - xact_start AS transaction_age,
    backend_xmin,
    wait_event_type,
    wait_event,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Focus on transactions with very old `xact_start`, `idle in transaction` state, and backends with an old `backend_xmin`. `xact_start` shows only transaction age; it does not by itself prove the transaction holds a vacuum-blocking snapshot. Cross-reference `backend_xmin`, state, query text, and slots.

An `idle in transaction` session deserves special scrutiny: the application may have read a snapshot and then paused for external work while leaving the transaction open.

### Monitoring Dead Tuples and Vacuum History

```sql
SELECT
    schemaname,
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    vacuum_count,
    autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 20;
```

`n_dead_tup` is a statistical estimate, not an exact instantaneous count at query time. Watch trends across multiple samples and compare against table/index sizes. A heavily updated table can briefly accumulate dead tuples while still being cleaned normally by autovacuum.

Monitor live vacuum progress:

```sql
SELECT
    pid,
    relid::regclass AS table_name,
    phase,
    heap_blks_total,
    heap_blks_scanned,
    heap_blks_vacuumed,
    index_vacuum_count
FROM pg_stat_progress_vacuum;
```

If vacuum runs slowly, check its phase, table size, indexes, I/O, and transactions/slots pinning the horizon. A vacuum cannot collect tuples still visible to an older snapshot.

### Checking Replication Slots

```sql
SELECT
    slot_name,
    slot_type,
    active,
    xmin,
    catalog_xmin,
    restart_lsn,
    confirmed_flush_lsn
FROM pg_replication_slots;
```

An inactive slot that still holds `xmin` or `catalog_xmin` can prevent vacuum from reclaiming certain tuples. An old `restart_lsn` retains WAL and causes WAL directories to grow. These are two related yet distinct forms of retention: tuple retention and WAL retention.

Never drop a replication slot merely because it is old. First confirm the consumer has been decommissioned, can be recreated or resynced, and no longer needs the retained data. Dropping the wrong slot can prevent a subscriber or replica from resuming from its last position.

### Monitoring Transaction ID Wraparound Risk

```sql
SELECT
    datname,
    age(datfrozenxid) AS xid_age,
    datfrozenxid
FROM pg_database
ORDER BY age(datfrozenxid) DESC;
```

`VACUUM` is also responsible for freezing sufficiently old tuples to prevent transaction ID wraparound. This is a critical operational requirement, not merely space optimization. When `age(datfrozenxid)` approaches version/configuration warning thresholds, address vacuum/freeze urgently per PostgreSQL guidance; never defer it solely to save I/O.

### Does VACUUM Return Space to the Filesystem?

Normal `VACUUM` makes space inside the relation reusable by future `INSERT`/`UPDATE` operations. It does not necessarily shrink table files or return space to the filesystem. `VACUUM FULL` rewrites the relation to shrink the file, but requires strong locks and substantial temporary space; do not run it routinely for ordinary dead tuples.

## 6. MySQL/InnoDB: Undo Log and Purge Threads

InnoDB uses undo logs to retain data needed for rollbacks and consistent reads. When a row is updated, undo records allow readers to reconstruct the version matching their read view. Once no transaction needs those undo records, purge threads process old history and remove obsolete records and delete-marked index entries.

### History List Length

A standard metric for observing purge pressure is **History list length** in `SHOW ENGINE INNODB STATUS`:

```sql
SHOW ENGINE INNODB STATUS\G
```

In the `TRANSACTIONS` section, locate the `History list length` line. This value reflects pending undo history awaiting purge in internal units—not bytes—and has no single absolute threshold valid for every system.

You can query the corresponding metric in `INNODB_METRICS` if enabled and supported by your version:

```sql
SELECT NAME, COUNT
FROM information_schema.innodb_metrics
WHERE NAME = 'trx_rseg_history_len';
```

More important than a single reading is the trend. If history list length rises steadily while write traffic is flat, purge cannot keep up or an old read view is pinning undo.

### Finding Long-Lived Read-View Transactions

```sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS age_seconds,
    trx_mysql_thread_id,
    trx_isolation_level,
    trx_rows_locked,
    trx_rows_modified,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

Look for old transactions, whether `RUNNING` or `LOCK WAIT`. A read-only transaction may hold zero row locks yet still pin a consistent read view and stall purge. `trx_query` can be `NULL` when idle; link the thread ID to the process list or Performance Schema to trace the owning connection and application.

### Why Does History List Length Grow?

- Long-running `REPEATABLE READ` transactions holding old read views.
- Applications reading data and then leaving the transaction idle.
- Large batch updates/deletes generating undo faster than purge can clean it.
- Insufficient purge thread throughput due to I/O, CPU, or competing workloads.
- Transactions forgotten without rollback/commit pinning an old read view.

When purge cannot clear history, undo tablespaces can grow. InnoDB cannot collect records still needed by an old snapshot to reconstruct row versions.

### Handling and Tuning Purge

Variables such as `innodb_purge_threads`, `innodb_max_purge_lag`, and `innodb_max_purge_lag_delay` govern how InnoDB drains backlog or throttles writes when purge lag grows. Do not blindly increase purge threads: if the bottleneck is I/O, an old transaction pinning a read view, or saturated storage, adding threads can worsen resource contention.

Resolve transactions holding old read views first, then measure purge throughput and tune according to MySQL version, CPU cores, workload, and storage. Undo tablespace truncation also depends on configuration and engine conditions; never delete undo files via the filesystem.

## 7. Oracle: Undo Retention and Consistent Read

Oracle uses undo segments to store before-images of changes. When a query needs a point-in-time consistent read, Oracle applies undo to reconstruct the required block version. Undo also serves rollback and recovery.

If a long-running query needs undo that has already been overwritten or is no longer available, the query can receive:

```text
ORA-01555: snapshot too old
```

If the undo tablespace lacks free space to allocate a required extent, errors like the following can occur:

```text
ORA-30036: unable to extend segment in undo tablespace
```

Both errors relate to undo pressure, yet they mean different things. `ORA-01555` means a query can no longer reconstruct its required snapshot; `ORA-30036` means a segment cannot be extended in the undo tablespace.

### Monitoring V$UNDOSTAT

```sql
SELECT
    begin_time,
    end_time,
    undoblks,
    txncount,
    maxquerylen,
    tuned_undoretention,
    ssolderrcnt,
    nospaceerrcnt,
    unxpstealcnt
FROM v$undostat
ORDER BY begin_time DESC;
```

Useful columns:

- `UNDOBLKS`: number of undo blocks generated during the interval.
- `TXNCOUNT`: number of transactions during that interval.
- `MAXQUERYLEN`: longest query duration recorded.
- `TUNED_UNDORETENTION`: retention dynamically tuned by Oracle based on workload and settings.
- `SSOLDERRCNT`: count of snapshot too old errors in the interval.
- `NOSPACEERRCNT`: count of undo space exhaustion errors.
- `UNXPSTEALCNT`: number of times unexpired undo extents had to be stolen under relevant conditions.

Compare intervals where `SSOLDERRCNT` rises against `MAXQUERYLEN`, undo generation rate, and `TUNED_UNDORETENTION`. A query may run longer than actual undo retention allows, especially when DML workloads churn through undo rapidly.

### Checking Undo Extents

```sql
SELECT
    tablespace_name,
    status,
    COUNT(*) AS extent_count,
    SUM(bytes) AS bytes_total
FROM dba_undo_extents
GROUP BY tablespace_name, status
ORDER BY tablespace_name, status;
```

Statuses such as `ACTIVE`, `UNEXPIRED`, and `EXPIRED` indicate how much undo is currently held by active transactions, within retention, or reusable. Access to this view depends on DBA/catalog privileges.

### UNDO_RETENTION and RETENTION GUARANTEE

`UNDO_RETENTION` is a retention target, while actual undo retention depends on tablespace size, undo generation rate, autoextend settings, and active features/version. Do not treat the configured parameter as a guarantee that every query will have sufficient undo.

`RETENTION GUARANTEE` instructs Oracle to preserve unexpired undo, meaning writers may fail if the tablespace fills up rather than overwriting unexpired undo. This is a trade-off between protecting consistent reads and maintaining write availability. Enable it only after sizing storage and evaluating impact on write workloads.

## 8. SQL Server: Row Version Store in tempdb and PVS

SQL Server uses row versioning to implement Read Committed Snapshot Isolation (RCSI) and Snapshot Isolation. Row versions are retained so readers see snapshot-consistent data without blocking writers via traditional shared read locks.

Without Accelerated Database Recovery (ADR), the version store typically resides in `tempdb`. When ADR is enabled, the Persistent Version Store (PVS) inside the user database is used instead of the traditional `tempdb` version store for ADR-backed versioning. Confirm exact SQL Server version and database configuration before diagnosing space consumption.

### RCSI vs. Snapshot Isolation

- **RCSI:** each statement reads a snapshot as of the start of that statement. Multiple statements inside one transaction can see different snapshots.
- **Snapshot Isolation:** the transaction reads a snapshot established at transaction start; that snapshot may have to be retained until the transaction finishes.

Consequently, a long Snapshot Isolation transaction can pin old row versions far longer than a short RCSI statement. Although RCSI reduces lock blocking, it does not eliminate version store overhead.

### Monitoring Version Store in tempdb

```sql
SELECT
    DB_NAME(database_id) AS database_name,
    reserved_page_count,
    reserved_space_kb
FROM sys.dm_tran_version_store_space_usage
ORDER BY reserved_space_kb DESC;
```

This view shows `tempdb` version store usage per database. You can also check overall `tempdb` file space allocation:

```sql
SELECT
    SUM(version_store_reserved_page_count) * 8 AS version_store_kb,
    SUM(unallocated_extent_page_count) * 8 AS unallocated_kb,
    SUM(user_object_reserved_page_count) * 8 AS user_object_kb,
    SUM(internal_object_reserved_page_count) * 8 AS internal_object_kb
FROM sys.dm_db_file_space_usage;
```

Output from `sys.dm_db_file_space_usage` reflects allocations in `tempdb`; run it in the `tempdb` database context to read `tempdb` file metrics.

### Finding Long-Running Snapshot Transactions

```sql
SELECT
    transaction_id,
    session_id,
    elapsed_time_seconds,
    is_snapshot,
    first_snapshot_sequence_num,
    max_version_chain_traversed,
    average_version_chain_traversed
FROM sys.dm_tran_active_snapshot_database_transactions
ORDER BY elapsed_time_seconds DESC;
```

Join with session and transaction DMVs to identify the application, query, and start time. An old snapshot transaction can pin the version store long after its query went idle if the transaction remains open.

### When ADR Uses Persistent Version Store

When ADR is enabled, monitor PVS inside the database rather than checking only `tempdb`. PVS-related DMVs vary by SQL Server version; for example, `sys.dm_tran_persistent_version_store_stats` reports PVS statistics on supported versions. Check documentation for your version and monitor data file size, version generation rate, and cleanup status.

Never assume PVS is healthy simply because the `tempdb` version store is small. With ADR enabled, version storage shifts into the database files.

## 9. Comparing Storage and Cleanup Mechanisms Across Engines

| DBMS | Where Old Versions Are Stored | Primary Cleanup Mechanism | Key Metrics / Diagnostics |
|---|---|---|---|
| PostgreSQL | Old tuple versions in heap; WAL may be retained separately by slots | `VACUUM`/autovacuum, freeze; separate WAL recycling/checkpoint | `n_dead_tup`, `backend_xmin`, transaction age, slot `xmin`/`restart_lsn`, vacuum progress, `age(datfrozenxid)` |
| MySQL/InnoDB | Undo records in undo tablespaces | Purge threads discard unneeded history | History list length, `information_schema.innodb_trx`, undo tablespace, purge lag |
| Oracle | Undo segments in undo tablespace | Extent reuse by active transactions and retention | `V$UNDOSTAT`, `TUNED_UNDORETENTION`, `SSOLDERRCNT`, `DBA_UNDO_EXTENTS` |
| SQL Server | Row version store in `tempdb`; PVS when ADR is enabled | Version store cleanup / ADR cleanup | Version store reserved space, active snapshot transactions, `tempdb`/PVS growth |

Do not directly compare InnoDB's History list length with PostgreSQL's `n_dead_tup` or SQL Server page counts. They measure different units and architectures. Evaluate trends within the same engine, version, and configuration.

## 10. Step-by-Step Diagnosis

When storage or backlog grows, trace from symptoms to the version retention source instead of immediately cranking up cleanup settings.

### Step 1: Identify What Kind of Space Is Growing

- PostgreSQL: heap/index bloat, WAL, replication slot retention, or transaction ID age?
- InnoDB: History list length, undo tablespace, or table/index files?
- Oracle: undo tablespace, active/unexpired extents, or snapshot too old errors?
- SQL Server: `tempdb` version store, PVS, user/internal objects, or database data files?

### Step 2: Find the Oldest Transaction or Snapshot

List open transactions, start times, states, session IDs, queries, and applications. Cross-reference with engine-specific horizon metrics. Do not inspect only actively running queries; an idle connection inside a transaction can also pin a snapshot.

### Step 3: Identify the Version Generation Source

Look for tables or workloads with heavy `UPDATE`/`DELETE` rates, large batches, cascades, cleanup jobs, or continuous writes. A growing backlog may stem from a sudden spike in generation rate rather than broken cleanup.

### Step 4: Measure Cleanup Throughput

Check `VACUUM` progress, InnoDB purge history, Oracle undo reuse/retention, and SQL Server version store cleanup. Determine whether cleanup is running, blocked by a horizon, or starved for I/O or CPU.

### Step 5: Locate Retention Blockers

Inspect long transactions, replication slots, backup snapshots, long-open cursors, and lagging subscribers. A single old reader can pin huge amounts of old data generated by thousands of subsequent transactions.

### Step 6: Estimate Growth Rate and Time Remaining

Sample space usage at fixed intervals. Compute average growth rate and cleanup rate over a meaningful window. If space usage climbs steadily, forecast when the filesystem or tablespace will fill up so you can intervene before running out of space.

### Step 7: Address the Root Cause and Verify

Release or finish the old transaction if safe, fix lagging subscribers, adjust batch/transaction durations, or scale cleanup capacity once the bottleneck is confirmed. Afterward, verify that the backlog shrinks across samples rather than relying on a single low reading.

## 11. Long Transactions in Java and ORM Applications

A frequent culprit is application-level transaction boundaries rather than any individual SQL statement.

Bad example:

```java
@Transactional(readOnly = true)
public void exportOrders(OutputStream output) {
    List<Order> orders = repository.streamAllOrders();

    for (Order order : orders) {
        writeToSlowClient(output, order);
    }
}
```

If a stream or cursor holds a transaction open while writing to a slow client, the snapshot can stay open for a very long time. Meanwhile, the database keeps modifying rows and generating old versions that cleanup cannot reclaim.

Key principles:

- Never keep a transaction open while waiting on user input, calling HTTP services, or writing to slow output streams.
- Close `ResultSet`, `Statement`, cursors, and streams promptly.
- For large exports, consider stable keyset pagination or short batch transactions. Explicitly define what cross-page consistency semantics are required.
- `@Transactional(readOnly = true)` does not mean zero snapshots or zero held resources. It is largely a framework/driver optimization hint.
- Audit transaction propagation so a method does not inadvertently join an outer transaction with an unexpectedly long lifetime.
- Monitor connection pools: `active`, `idle`, or long-held connections help identify the transaction owner.
- Avoid Open Session in View or long-lived streaming patterns that pin persistence contexts/transactions during slow I/O.

One export strategy is reading page-by-page, closing the transaction after each batch, and writing output outside the transaction. If a single consistent snapshot across the entire export is genuinely required, account for the cost of pinning a long snapshot or use an engine-appropriate snapshot/export mechanism; you cannot demand a single long-lived snapshot while expecting all old versions to be collected immediately.

## 12. Engine-Specific Remediation

### PostgreSQL

1. Identify backends with old `backend_xmin` and `idle in transaction` sessions.
2. Check replication slots with old `xmin`/`catalog_xmin` or `restart_lsn`.
3. Inspect dead tuples and autovacuum history on rapidly growing tables.
4. Resolve horizon-pinning sessions/slots following safe operational procedures.
5. Ensure autovacuum has enough workers/resources; consider per-table thresholds/scale factors for high-churn tables.
6. Monitor freeze age and never ignore wraparound warnings.

Do not run `VACUUM FULL` as a knee-jerk reaction. It requires heavy locks and substantial temporary I/O and disk space. Normally, clear retention blockers first and let regular `VACUUM` reclaim reusable space.

### MySQL/InnoDB

1. Track History list length over time.
2. Check `information_schema.innodb_trx` for old transactions, including read-only or idle ones.
3. Identify which transaction holds an old read view and terminate or fix the application safely.
4. Confirm purge threads are advancing and storage is not saturated.
5. Tune purge threads/lag settings only after measuring the bottleneck and testing on realistic workloads.
6. Monitor undo tablespaces and truncation configuration for your version.

Do not kill a transaction solely because it is old without knowing its business purpose and side effects. Rolling back a massive transaction can also generate heavy load during undo replay.

### Oracle

1. Correlate `V$UNDOSTAT` with timestamps of `ORA-01555`/`ORA-30036`.
2. Locate long-running queries and high-undo-generating transactions.
3. Check undo tablespace sizing, autoextend, and `ACTIVE`/`UNEXPIRED`/`EXPIRED` extent ratios.
4. Evaluate `UNDO_RETENTION` relative to query durations and undo generation rate.
5. Consider `RETENTION GUARANTEE` only if writers failing on space exhaustion is acceptable.
6. Monitor snapshot too old errors after changes rather than merely expanding tablespaces while ignoring long queries.

### SQL Server

1. Verify whether the database uses RCSI, Snapshot Isolation, or ADR.
2. Without ADR, monitor the `tempdb` version store and `tempdb` capacity.
3. With ADR, monitor PVS inside the database.
4. Locate long-running active snapshot transactions and correlate with sessions/queries.
5. End old transactions or fix applications holding snapshots open too long.
6. Ensure `tempdb`/PVS has sufficient capacity and I/O; confirm version cleanup advances after blockers finish.

## 13. Actions That Can Make Things Worse

- **Adding disk without finding the blocker:** delays the outage while the backlog continues growing without bound.
- **Adding cleanup threads without measuring the bottleneck:** increases CPU/I/O contention while an old snapshot still pins versions.
- **Mass-killing transactions:** can trigger massive rollbacks, user errors, or external side effects.
- **Manually deleting replication slots, undo files, or WAL files:** can destroy recovery or replication integrity.
- **Running `VACUUM FULL` or shrinking files indiscriminately:** introduces heavy locking, I/O spikes, and downtime.
- **Setting retention arbitrarily high:** retains old data longer and increases storage demand.
- **Disabling MVCC/isolation to shrink the version store:** can break business correctness and introduce concurrency anomalies.
- **Alerting only on a single fixed threshold:** a value normal for a large database may be dangerous for a small one; include growth rate and time-to-exhaustion.

## 14. What Dashboards and Alerts Should Include

A useful dashboard tracks metrics over time across these categories:

| Category | Suggested Metrics | Alert Condition |
|---|---|---|
| Transaction age | Oldest transaction/snapshot age, count of `idle in transaction` | Exceeds SLA or grows abnormally |
| Retention horizon | PostgreSQL `backend_xmin`/slot `xmin`; InnoDB read view; SQL Server active snapshot | Horizon stalls despite normal workload |
| Backlog | Dead tuples, History list length, undo usage, version store/PVS pages | Rises continuously across multiple intervals |
| Cleanup | Vacuum/purge/checkpoint/version cleanup progress | Cleanup stalls or throughput lags generation rate |
| Storage | WAL, undo tablespace, `tempdb`, PVS, and filesystem free space | Forecasted exhaustion sooner than incident response window |
| Errors | `ORA-01555`, `ORA-30036`, serialization/lock errors, wraparound warnings | New errors or rising error rate |
| Replication | Slot lag, retained WAL, replica apply lag | Consumer/replica falls behind and retention climbs |

Combine absolute thresholds with trend-based thresholds. For example, alert when backlog grows over consecutive intervals, the oldest transaction exceeds expected runtime, and remaining storage falls below a safe hours/days runway at the current growth rate.

## 15. End-to-End Incident Investigation Workflow

Suppose filesystem usage is climbing rapidly and queries start slowing down. Investigate in this order:

1. Identify which files/tablespaces are growing: heap, WAL, undo, `tempdb`, or PVS.
2. Record the baseline and growth rate per minute/hour.
3. Find the oldest transaction/snapshot and the owning connection.
4. Check connection state in the application: which thread holds it, which query/cursor is open, and whether it is waiting on HTTP.
5. Check for replication slots, backups, or subscribers pinning the retention horizon.
6. Compare `UPDATE`/`DELETE` generation rate against cleanup throughput.
7. Determine whether cleanup is blocked by an old horizon or starved for resources.
8. Take the smallest safe action: close abandoned transactions, fix lagging consumers, split batches, or tune cleanup.
9. Watch the horizon advance and backlog shrink.
10. Verify space is becoming reusable; if physical file shrinking is needed, schedule a separate maintenance plan for rewrite/shrink.

During an incident, prioritize keeping the database available and avoid destructive commands. An old transaction may be the culprit, yet terminating it can cause a long rollback or fail live user requests. Verify ownership, blast radius, and retryability before intervening.

## 16. Testing Garbage Collection Pressure

You can build integration or workload tests to observe retention and cleanup behavior:

### Snapshot-Pinning Transaction Test

1. Connection R starts a read transaction and holds its snapshot.
2. Connection W executes many `UPDATE`/`DELETE` statements and commits.
3. Observe backlog/version store/undo growing while R remains open.
4. Finish R.
5. Observe vacuum/purge/version cleanup resume and backlog drop.

### Write Rate Exceeding Cleanup Test

1. Generate a steady update/delete workload.
2. Increase write throughput in controlled steps.
3. Monitor generation rate and cleanup throughput.
4. Identify the point where backlog begins climbing steadily.
5. Reduce workload or release retention blockers.
6. Confirm cleanup catches up and storage stabilizes.

### Application Long-Transaction Test

1. Open a transaction in the service.
2. Read data and pause the thread before ending the transaction.
3. Continuously update rows from another connection.
4. Observe engine transaction/version metrics.
5. Resume the thread, finish the transaction, and confirm cleanup advances.

### Replica/Slot Retention Test

In PostgreSQL, create a test slot or consumer that pins an old position, generate updates, and observe tuple/WAL retention. Once the consumer advances or the test slot is cleaned up properly, verify the horizon and WAL retention drop. Never use production slots for experiments.

Run tests on an engine version close to production. Metrics and cleanup behavior depend on configuration, so interpret results in the context of the exact engine.

## 17. Key Takeaways

- MVCC retains old versions for active snapshots; versions can only be reclaimed when no transaction or mechanism still needs them.
- Long read transactions, idle transactions, long-open cursors/streams, backups, and replication can all pin old retention horizons.
- Monitor retention horizon, version generation rate, and cleanup throughput together; a single backlog number is not enough to identify the cause.
- PostgreSQL stores old tuple versions in the heap and uses `VACUUM`/autovacuum; replication slots can retain tuples or WAL at distinct positions.
- InnoDB stores undo records for consistent reads and uses purge threads; track `History list length` by trend.
- Oracle uses undo segments; `V$UNDOSTAT`, `TUNED_UNDORETENTION`, `SSOLDERRCNT`, and extent statuses help diagnose `ORA-01555` and `ORA-30036`.
- SQL Server stores row versions in `tempdb` or PVS when ADR is enabled; RCSI and Snapshot Isolation have different snapshot lifetimes.
- Garbage collection does not necessarily return file space to the filesystem; many engines simply mark internal space as reusable.
- Never blindly kill transactions, drop slots/files, crank up cleanup threads, or shrink databases.
- In Java/ORM code, avoid keeping transactions open while waiting on user input, network I/O, or slow data streams.
- Base alerts on snapshot age, backlog velocity, cleanup progress, and remaining storage runway—not just one static threshold.
- After clearing a blocker, confirm across multiple sampling intervals that the retention horizon advances and the backlog declines.

# Long-Running Read Transactions and Their Impact on Old Data Cleanup

In databases supporting Multi-Version Concurrency Control (MVCC), a read transaction typically observes a point-in-time consistent snapshot of data. When a write transaction modifies a row, the DBMS may retain the older version so active read transactions continue seeing data consistent with their snapshot. Those old versions can only be reclaimed once the DBMS determines no remaining transaction needs them.

A long-running read transaction can hold onto a snapshot for too long and delay cleanup of unneeded versions. The consequences go beyond slow read queries: stale versions accumulate, undo or version stores grow, storage bloats, maintenance I/O and CPU climb, and system-wide pressure increases. Understanding this mechanism helps distinguish lock contention from version retention, pinpoint the exact obstructing transaction, and select the right remediation.

This lesson belongs to the **Transactions and Contention** chapter of the DATABASE_PERFORMANCE module. The DATABASE_PERFORMANCE module trains a methodology for database performance optimization grounded in workload measurement, execution plans, statistics, and data access mechanisms; topics include index design, SQL tuning, identifying transaction contention, I/O bottlenecks, memory, and verifying post-tuning outcomes. Accordingly, investigating long-running read transactions requires combining transaction age, snapshots, version/undo metrics, vacuum or purge activity, system resources, and before/after measurements.

## 1. MVCC and Why the DBMS Must Retain Old Versions

MVCC allows multiple concurrent transactions to read and write data without forcing every read to wait on every write. Instead of overwriting a value in place and immediately exposing the new value to all readers, the DBMS maintains version information and visibility rules determining which version each snapshot sees.

For example, account A has a balance of 100. A read transaction T1 starts and takes a snapshot. Then transaction T2 updates the balance to 150 and commits. T1 may still need to see balance 100 so its results remain consistent with its initial snapshot. Thus, the DBMS must retain enough information about the old version until T1 no longer needs it.

General workflow:

1. A read transaction begins and obtains a snapshot or read view per its isolation level.
2. A write transaction updates a row and commits a new version.
3. The DBMS retains the old version in the heap, undo log, or version store depending on architecture.
4. A cleanup process identifies versions no longer visible to any active snapshot.
5. Safe versions are reclaimed or marked reusable.

A long-running read transaction can stall step 4. The DBMS cannot delete an old version solely because the new version committed; it must ensure no active transaction still needs that version.

### Snapshots Differ Across Isolation Levels

When a snapshot is established depends on the DBMS and isolation level:

- **Read Committed:** commonly creates a snapshot per statement in many MVCC systems. A long-running transaction whose statements each take a fresh snapshot may pin old versions less severely than a transaction-wide snapshot; however, a single very slow SELECT statement can still hold a snapshot for its entire execution duration.
- **Repeatable Read or Snapshot Isolation:** commonly holds a stable snapshot for the entire transaction scope or equivalent rules. An open transaction left running can pin an old version boundary much longer.
- **Serializable:** may use snapshots, locks, or conflict-detection mechanisms depending on the product. Impact cannot be inferred solely from the isolation level name; examine the specific implementation.
- **Lock-based isolation:** some read operations may hold shared locks for a long time and directly block writes. That is lock contention, distinct from MVCC version retention.

Not every long-running read transaction blocks writes or retains versions the same way. Identify the engine, isolation level, snapshot lifetime, and running query type.

## 2. Why Do Long Read Transactions Delay Cleanup?

The cleanup process must know the oldest version that could still be referenced. A long-lived snapshot might need to read a version already superseded by many subsequent updates. Deleting that version prematurely would cause the read transaction to observe wrong data or fail to reconstruct a consistent view.

Consider a frequently updated row:

~~~text
Time ---------------------------------------------------->

T1:  BEGIN, takes snapshot S0 ------------------------------- COMMIT
T2:       UPDATE v1 -> v2, COMMIT
T3:             UPDATE v2 -> v3, COMMIT
T4:                   UPDATE v3 -> v4, COMMIT

Versions:
        v1       v2       v3       v4
        |--------|--------|--------|
T1 may still need v1 under snapshot S0.
Cleanup must retain enough history for T1 to read accurately.
~~~

While T1 still holds its snapshot, the associated old versions may remain ineligible for reclamation. When many rows are updated or deleted, backlogged versions can accumulate rapidly. The longer the transaction lasts, the larger the history the system may have to maintain.

### Read-Only Transactions Without Writes Can Still Be the Culprit

A transaction executing only SELECT statements can still hold a snapshot without modifying any data. If a query generates a huge report, exports data, keeps a cursor open long, or the application opens a transaction and waits on user input, the snapshot can persist for minutes or hours.

Common scenarios:

- Reports scanning large tables and keeping the transaction open until all results are streamed.
- Cursor-based data exports where the application consumes chunks slowly.
- A transaction started before calling an external service, then resuming reads afterward.
- Applications opening a transaction at request start and forgetting to commit/rollback on error paths.
- Connection pools returning connections to the pool with an open transaction.
- ETL or sync jobs reading a consistent snapshot over an extended duration.
- SELECT statements waiting on locks, waiting on I/O, or stalled because the client stops consuming results.

The **idle in transaction** state (or equivalent) deserves special attention: the statement may have finished while the transaction remains open, keeping the snapshot or locks held.

## 3. Performance and Operational Consequences

When old version cleanup is delayed, several costs can surface simultaneously.

### Accumulation of Dead Versions or Undo History

Old row versions that are no longer current but cannot yet be reclaimed continue occupying space. Under heavy update/delete workloads, backlogged versions can grow steadily.

### Table and Index Bloat

Old versions or associated index entries can increase the number of pages stored and scanned. Useful data density per page drops, caches hold less useful data, and queries may need to read more pages.

### Higher Cleanup CPU and I/O

Once an old snapshot finally finishes, vacuum or purge processes may have to process a huge backlog of history. Maintenance competes with application queries for CPU, I/O, and memory. Cleanup following a long delay can create sharp resource spikes.

### Growing Version Stores or Undo Tablespaces

Some engines store versions in a dedicated area. When versions cannot be reclaimed, that area expands and creates space pressure. In SQL Server, the version store may reside in `tempdb` or the Persistent Version Store depending on configuration and architecture. In Oracle and InnoDB, undo supporting consistent reads and other needs must be retained longer.

### Higher Latency and Lower Throughput

Read queries may traverse more versions; writes generate additional history; maintenance consumes resources; buffer caches suffer. Together these can raise p95/p99 latency, reduce throughput, and introduce latency jitter.

### Platform-Specific Operational Risks

Some DBMSs face transaction ID wraparound risk if vacuum cannot advance far enough; others may fail with snapshot too old errors when needed undo is overwritten or unavailable. Exact mechanisms and thresholds depend on the platform, yet all highlight that history retention and cleanup are critical operational concerns.

## 4. Distinguishing Version Retention from Lock Contention

Both phenomena can occur together, yet they are not identical:

| Phenomenon | Mechanism | Common symptoms |
| --- | --- | --- |
| Lock contention | A transaction holds a lock forcing other transactions to wait | Blocking chains, lock waits, deadlocks |
| Long snapshot retention | A transaction still needs old versions so cleanup cannot reclaim them | High oldest transaction/snapshot age, growing dead tuples or undo/version store |
| Long read query due to I/O/CPU | Query has not completed so its snapshot may stay active | High query duration, CPU, I/O, temp spills |
| Idle open transaction | Application leaves transaction open after statement finishes | Idle-in-transaction, high open transaction age |

Under MVCC, a read query normally does not block updates merely by reading. However, it can indirectly inflate write costs and delay version reclamation. At isolation levels or operations requiring locks, a read query can also hold locks and block writers. Check both lock waits and version retention rather than assuming only one cause.

## 5. PostgreSQL: Old Snapshots and VACUUM

PostgreSQL implements MVCC using transaction ID metadata on tuples. An UPDATE generally creates a new tuple version; the old version becomes a dead tuple once no snapshot needs it anymore. VACUUM identifies and reclaims reusable space while maintaining visibility maps and operational metadata.

A transaction with an old snapshot can pin the `xmin` horizon in the past. VACUUM cannot remove tuples still potentially visible to that snapshot. Consequently, dead tuples can accumulate even while autovacuum keeps running.

### Observing Open Transactions

The following query helps inspect backends with long transactions:

~~~sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    now() - xact_start AS xact_age,
    query_start,
    wait_event_type,
    wait_event,
    left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
~~~

Watch `idle in transaction` sessions, `xact_age`, current or last statement, and wait states. `query_start` and `xact_start` have different meanings: the current statement may have just started while the transaction has been open for a long time.

### Checking Tables with Dead Tuples

~~~sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_vacuum,
    last_autovacuum,
    vacuum_count,
    autovacuum_count
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC;
~~~

Statistics counters are estimates and may lag; do not rely on a single `n_dead_tup` value to declare a table bloated. Examine trends, relation sizes, write rates, and vacuum history.

### Checking Running Vacuums

~~~sql
SELECT
    pid,
    relid::regclass AS table_name,
    phase,
    heap_blks_scanned,
    heap_blks_total,
    heap_blks_vacuumed,
    index_vacuum_count
FROM pg_stat_progress_vacuum;
~~~

If a vacuum session runs long, inspect its phase, scanned blocks, and progress. Do not conclude vacuum is hung from a single unchanged reading; observe over time alongside wait events, I/O, locks, and active snapshots.

### Checking Other Horizon Holders

Long transactions are not the only source pinning `xmin`. Replication slots, prepared transactions, or other snapshot/replication mechanisms can also prevent vacuum from advancing past a safe horizon. Therefore, if dead tuples still fail to clear after resolving long transactions, investigate other horizon holders using views appropriate to your PostgreSQL version.

### Remediation Measures

- Close read transactions immediately upon finishing work.
- Avoid keeping transactions open while waiting on users or external services.
- Split exports/batches into chunks with well-defined consistency boundaries.
- Optimize queries and indexes to shorten snapshot hold times.
- Monitor autovacuum, trigger thresholds, and dead tuple generation rates.
- Identify replication slots or prepared transactions pinning `xmin` if vacuum remains blocked.

Raising autovacuum frequency or workers cannot reclaim tuples still needed by an old snapshot. First resolve whatever is pinning the horizon.

## 6. MySQL InnoDB: Read Views, Undo Logs, and Purge

InnoDB uses MVCC and undo logs to reconstruct old versions for consistent reads. As long as a transaction holding a read view remains active, purge threads must retain the undo records that read view might require. A long-running read transaction can inflate History List Length and stall purge.

### Observing Open Transactions

Inspect InnoDB transactions via `INFORMATION_SCHEMA.INNODB_TRX`:

~~~sql
SELECT
    trx_id,
    trx_state,
    trx_started,
    TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS trx_age_seconds,
    trx_mysql_thread_id,
    trx_isolation_level,
    trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
~~~

Not every transaction has a non-NULL `trx_query`; a transaction may sit idle after its last statement completed. Combine transaction age, connection state, and process list information to identify the owning application.

### Observing Purge History

`SHOW ENGINE INNODB STATUS` provides InnoDB telemetry, where the TRANSACTIONS section shows History list length and purge state. Read trends across multiple points in time:

- Continuously rising History list length: purge may be falling behind or pinned by an old read view.
- Falling History list length after a long transaction finishes: purge is clearing the backlog.
- High but stable History list length: evaluate undo generation rate, storage, latency, and purge activity before declaring an incident.

Exact metric names and detailed interpretations may vary by version.

### Remediation Measures

- Commit or roll back read transactions upon completion.
- Avoid opening transactions before the application starts processing results or waits on external I/O.
- Use keyset pagination or short-snapshot batches if business rules allow.
- Monitor History List Length, undo tablespace size, and purge rate.
- Investigate long transactions, idle connections, and application flows holding connections.

Adjusting purge rate or lag limits can affect writers and system load. Do not tune parameters just to force faster purge while an old read view still needs those undo records.

## 7. SQL Server: Row Versioning and the Version Store

SQL Server can use row versioning for `READ COMMITTED SNAPSHOT` (RCSI) or `SNAPSHOT` isolation. Row versions are stored in the version store so read queries see versions matching their snapshot point in time.

With RCSI, snapshots are typically statement-scoped; with `SNAPSHOT` isolation, a transaction can hold a consistent view across the entire transaction. A long snapshot transaction can delay cleanup of versions it still needs.

Version store location depends on configuration and architecture. In traditional setups, the version store uses `tempdb`; with Accelerated Database Recovery (ADR), the Persistent Version Store (PVS) is used inside the user database. During investigation, verify the exact version storage location.

### Observing Active Snapshot Transactions

Example DMV query:

~~~sql
SELECT
    transaction_id,
    transaction_sequence_num,
    first_snapshot_sequence_num,
    elapsed_time_seconds,
    max_version_chain_traversed,
    average_version_chain_traversed
FROM sys.dm_tran_active_snapshot_database_transactions
ORDER BY elapsed_time_seconds DESC;
~~~

This DMV focuses on active snapshot transactions. DMV permissions depend on version and server privileges. Join with session, request, and transaction DMVs to identify the owning application.

### Checking Version Store Space Usage

For the version store in `tempdb`, inspect per-database usage:

~~~sql
SELECT
    database_id,
    reserved_page_count,
    reserved_space_kb
FROM sys.dm_tran_version_store_space_usage
ORDER BY reserved_space_kb DESC;
~~~

With ADR/PVS, use DMVs and space reports appropriate to your deployed SQL Server version. Do not assume `tempdb` alone holds the version store in every configuration.

### Remediation Measures

- Identify the oldest snapshot transaction and its corresponding session/application.
- Shorten transaction duration and avoid holding snapshots across external processing steps.
- Monitor the version store in its actual location, `tempdb`/PVS usage, and growth rate.
- Inspect long read queries, cursors, and slow-consuming clients.
- Evaluate isolation level against consistency requirements; never lower isolation solely to shrink the version store.

If the version store has grown large, ending the pinning transaction allows cleanup to advance, though physical file size may not shrink automatically right away. Distinguish allocated space, used space, and reusable space.

## 8. Oracle: Consistent Reads and Undo Retention

Oracle uses undo to reconstruct consistent versions when a query needs to read data prior to a committed change. A long-running read query or transaction can require old undo records for a prolonged duration.

If needed undo is no longer available due to overwrite or insufficient retention, the query can raise `ORA-01555: snapshot too old`. This error does not simply mean the undo tablespace is full; examine query duration, write rate, undo capacity, retention, and undo reuse behavior.

### Observing Undo Activity

`V$UNDOSTAT` provides interval metrics on undo generation, out-of-space occurrences, tuned undo retention, and snapshot too old errors. Example:

~~~sql
SELECT
    begin_time,
    end_time,
    undoblks,
    txncount,
    maxquerylen,
    tuned_undoretention,
    ssolderrcnt,
    nospaceerrcnt
FROM v$undostat
ORDER BY begin_time DESC;
~~~

Columns may vary by version or privileges. `MAXQUERYLEN`, `TUNED_UNDORETENTION`, and `SSOLDERRCNT` help correlate query durations with undo retention capacity. Inspect multiple consecutive intervals to spot trends.

### Remediation Measures

- Shorten read queries and read transactions where possible.
- Ensure undo tablespace sizing and retention match actual workloads.
- Monitor undo generation rate, longest query duration, and snapshot too old errors.
- Consider batching or report redesign to shorten consistent-read hold times.

Do not raise retention blindly. Settings must align with storage capacity, undo generation rates, and consistency needs; insufficient space can still cause pressure or operational failures.

## 9. Signals to Monitor

No single metric proves that long read transactions are blocking cleanup. Combine multiple signals and watch trends.

| Signal group | Metrics or signs | Question to answer |
| --- | --- | --- |
| Transaction | Transaction age, snapshot age, idle-in-transaction | Which transaction has been open longest? |
| MVCC cleanup | Oldest xmin, dead tuples, History List Length, version store | Is old history growing and pinned? |
| Maintenance | Vacuum/purge progress, last vacuum timestamp | Is cleanup running and making progress? |
| Storage | Table/index bloat, undo tablespace, tempdb/PVS usage | Where is space growing and how fast? |
| Query | Duration, rows read, cursor fetch, wait events | Which statement is holding the snapshot long? |
| Resources | CPU, IOPS, read/write latency, memory, temp I/O | Which resources are cleanup and workload competing for? |
| Service quality | p95/p99, throughput, timeouts, application errors | How are users affected? |

Set alert thresholds based on baselines and system characteristics. A given History List Length or dead tuple count may be normal on a write-heavy system; sustained upward trends, rapid space growth, and latency degradation are stronger signals.

## 10. Investigation Workflow for Long-Running Read Transactions

When tables or version stores grow unexpectedly, investigate in order:

1. **Identify the symptom:** table bloat, growing undo/version store, stalled vacuum/purge, rising I/O, or slow reads?
2. **Locate the oldest transaction:** check transaction age, start time, isolation level, session state, and last statement.
3. **Distinguish active from idle:** is the query executing, waiting, or did the application stop work without committing/rolling back?
4. **Determine snapshot lifetime:** is the transaction or statement holding the snapshot? What do the isolation level and engine imply?
5. **Check the cleanup process:** what state is vacuum, purge, or version cleanup in, and is it advancing?
6. **Check other history-pinning sources:** replication slots, prepared transactions, other snapshots, or retention settings.
7. **Measure history generation rate:** update/delete counts, undo generation, version store growth, and dead tuple creation.
8. **Identify ownership:** map the session back to a service, request, job, batch, or operator.
9. **Pick low-risk remediation:** close the transaction properly, fix transaction lifecycle, batch work, or optimize the query.
10. **Monitor post-remediation:** confirm the transaction ended, cleanup advances, backlog shrinks or stabilizes, and resources recover.

Do not look solely at SQL statement age. A statement may have finished while the transaction remains open; conversely, a long-running SELECT may be pinning the snapshot even while the session state is active.

## 11. Application Design Practices to Avoid Long-Lived Snapshots

### Keep Transactions Wrapped Strictly Around Work Needing Consistency

Open transactions immediately before required reads/writes and commit or roll back right after completion. Avoid placing unrelated operations inside a transaction:

~~~text
Avoid:
BEGIN
  Read data
  Call external API
  Wait for user confirmation
  Generate file or upload
  Write results
COMMIT

Consider instead:
  Read needed snapshot/data
  Close transaction
  Process or transfer data outside transaction
  Open short transaction to write results if needed
~~~

Splitting transactions must preserve business consistency requirements. If data must reflect the same point in time across steps, explicitly design snapshots, watermarks, or data versioning rather than accidentally holding an unbounded transaction.

### Use Batches with Clear Boundaries

For exports or processing millions of rows, split work into small batches. Each batch reads and processes a bounded range, then closes its transaction before continuing. This shortens snapshot hold times and limits temporary data.

However, batches using separate snapshots may see data changed between runs. If a single consistent result across the entire export is required, define a strategy:

- Use a managed-lifecycle snapshot/backup/reporting copy.
- Record a watermark or data cutoff and filter every batch by the same business boundary.
- Stage a stable intermediate dataset in a controlled workflow.
- Accept eventual consistency if business rules permit.

You cannot both close every transaction immediately and assume independent batches will automatically observe the exact same snapshot.

### Use Keyset Pagination Where Appropriate

Deep `OFFSET` pagination reads and discards many rows. Keyset pagination uses the last key of the previous page to resume from that position:

~~~sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE created_at < ?
   OR (created_at = ? AND order_id < ?)
ORDER BY created_at DESC, order_id DESC
LIMIT 500;
~~~

The predicate above assumes descending order with `order_id` as a unique tie-breaker. An index matching this sort order is needed. Keyset pagination can reduce read volume and per-batch duration, though if each page opens a new transaction/snapshot, newly inserted or updated rows can affect results across pages. Choose watermarks or consistency rules matching business requirements.

### Never Let Connection Pools Retain Open Transactions

Applications should:

- Commit/rollback inside blocks guaranteed to execute even on exceptions.
- Never return a connection to the pool with an unfinished transaction.
- Close cursors/result sets promptly.
- Never hold transactions while waiting on network calls or asynchronous tasks.
- Log transaction start/end alongside request/job IDs for traceability.
- Enforce transaction duration checks in middleware or the data access layer.

Timeouts such as idle-in-transaction timeout or transaction timeout help protect the system, but must be tuned to SLAs and application error handling. Too short a timeout aborts valid reports; too long fails to curb abandoned transactions.

## 12. Handling Existing Long Transactions

When finding a transaction holding a snapshot long, do not immediately kill every high-age session. First determine:

- Which application, job, or administrative task owns the session?
- Is it executing valid work or generating a critical report?
- Does it hold locks in addition to the snapshot?
- If terminated, will the application retry and create extra load?
- How long might rollback take, or what resources must be released?
- Is there an operational coordination process with the service owner?

If a transaction is abandoned or no longer needed, have the application commit/roll back properly or terminate the session per operational runbooks. Aborting a write transaction may require rollback; aborting a read transaction may release the snapshot sooner, though session teardown and cleanup advancement can still take time.

After the transaction finishes, do not assume physical file sizes shrink immediately. Vacuum/purge/version cleanup needs time to process backlogs; space may be reclaimed internally for reuse while physical files keep their allocated size.

## 13. Measures That Do Not Fix the Root Cause

- **Merely increasing autovacuum or purge workers:** cannot delete versions still needed by an old snapshot.
- **Merely expanding undo/version store capacity:** may delay an outage without fixing transactions held too long.
- **Merely adding indexes:** may speed up queries, yet fails to release snapshots left open by uncommitted application code.
- **Killing only the current statement:** the transaction may persist if the connection or transaction scope is not properly closed.
- **Running manual VACUUM alone:** vacuum must still respect the visibility horizon and cannot reclaim tuples still needed.
- **Lowering isolation level without evaluation:** can alter consistency guarantees relied upon by the business without guaranteeing all version retention vanishes.
- **Watching only file size:** unchanged file size does not mean cleanup failed; check whether internal space is being reused.

Tuning maintenance workers, storage capacity, or isolation levels can be part of a solution, but must follow identifying the snapshot-holding transaction and consistency requirements.

## 14. Example Investigation: Long Read Report Driving Version History Growth

A sales system runs a job exporting all orders. The job opens a transaction, runs a large SELECT, and streams result batches to a storage service. While the job runs, the application continues updating order statuses and customer records.

Symptoms:

- Write query latency gradually increases.
- PostgreSQL accumulates dead tuples and autovacuum cannot reclaim as expected; or MySQL History List Length climbs; or SQL Server version store expands.
- One read transaction has an age far exceeding normal query durations.
- After the job completes, cleanup processes begin draining the backlog.

Verification workflow:

1. Record when the job and transaction began.
2. Locate the long-running read session, inspect active/idle state, and check transaction age.
3. Correlate that timeframe against trends in dead tuples, History List Length, or version store usage.
4. Verify whether cleanup was blocked at the same horizon.
5. Determine whether the job keeps a cursor/transaction open while uploading data.
6. Test a version of the job that reads in batches and closes the transaction before uploading each batch.
7. Compare report consistency, snapshot hold duration, backlog volume, and system resources.

An alternative design can read data up to a fixed watermark in batches by ascending key, persisting the watermark for resume capability. If the report requires an exact point-in-time snapshot, use a dedicated snapshot/reporting mechanism rather than silently switching to multiple independent snapshots.

Results must be proved with data: lower transaction age, advancing cleanup, slower version store or undo growth, recovered write latency, and preserved business correctness in the report. Simply seeing the job finish or file size stop growing is not enough proof that the issue is resolved.

## 15. Monitoring and Prevention Checklist

### Before Application Release

- Define transaction boundaries for reports, exports, cursors, and background jobs.
- Ensure every success, error, and timeout path commits or rolls back.
- Close result sets/cursors when no longer needed.
- Verify required isolation levels and snapshot lifetimes.
- Evaluate batch sizes, watermarks, and pagination methods.
- Test concurrent workloads that update data while reads run.

### During Operations

- Monitor transaction age and oldest active snapshot.
- Alert on `idle-in-transaction` sessions.
- Track dead tuples, vacuum progress, History List Length, version store, or undo retention depending on engine.
- Track table, index, `tempdb`, PVS, or undo tablespace sizes.
- Tag sessions with service, request ID, job ID, and owner.
- Monitor p95/p99, I/O, CPU, memory, temp I/O, and lock waits.
- Maintain baselines to distinguish normal fluctuations from accumulation trends.

### Post-Remediation

- Confirm the transaction has ended.
- Confirm vacuum/purge/version cleanup is advancing.
- Confirm old history decreases or stabilizes at a healthy level.
- Check reused internal space and physical file allocation separately.
- Re-measure read, write, and overall workloads.
- Verify no consistency breakage or missing data in batches/reports.

## 16. Principles to Remember

- MVCC retains old versions so active snapshots can read consistent data.
- Long-running read transactions, including SELECT-only or idle-in-transaction sessions, can delay version reclamation.
- Consequences can include dead tuples, growing undo/history, version store bloat, poorer cache efficiency, higher I/O, and higher latency.
- Lock contention and snapshot retention are distinct mechanisms; inspect lock waits alongside version retention.
- PostgreSQL requires watching `xmin` horizon and VACUUM; InnoDB requires watching read views, undo, and purge; SQL Server requires watching row versioning and the exact version store location; Oracle requires watching consistent reads and undo retention.
- Transaction age, snapshot age, dead tuples, History List Length, version store, undo stats, and cleanup progress must be evaluated as trends.
- Shortening transactions, closing cursors, avoiding non-DB waits inside transactions, and watermarked batching are widely effective application fixes.
- Splitting batches can produce different snapshots across chunks; design consistency to fit business needs.
- Adding cleanup workers or storage cannot resolve an old snapshot that is still active.
- After remediation, verify cleanup, resources, latency, and data correctness together.

Long-running read transactions can cause major impact even without writing data or directly blocking writers. By understanding which versions a snapshot pins, monitoring the DBMS's specific cleanup process, and tightening transaction lifecycles in application code, operations teams can prevent history accumulation and maintain stable performance. Every adjustment should be verified using transaction age, version/undo metrics, cleanup progress, and before/after business correctness checks.

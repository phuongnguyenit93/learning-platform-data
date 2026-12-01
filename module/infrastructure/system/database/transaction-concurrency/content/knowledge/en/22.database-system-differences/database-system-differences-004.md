# PostgreSQL: Long-Running Transactions, VACUUM, and Old Data Versions

PostgreSQL uses MVCC (Multi-Version Concurrency Control) to allow transactions to read a data version matching their snapshot while other transactions update the same table. When a row is `UPDATE`d or `DELETE`d, PostgreSQL generally does not overwrite the old row contents immediately. It creates a new version or marks the existing version as no longer current. Old versions are reclaimed only when it is certain no transaction still needs to see them.

**VACUUM** is the mechanism that cleans up versions that are no longer visible, frees space for PostgreSQL to reuse, and maintains metadata used for query optimization. A transaction or snapshot that persists for too long can retain old versions that VACUUM is not yet allowed to remove. Consequences can include table and index bloat, higher I/O, higher scan costs, slower autovacuum, and in severe cases transaction ID wraparound risk.

To operate PostgreSQL effectively, you must understand the relationship between snapshot lifetime, old tuples, visibility horizon, VACUUM/autovacuum, freezing, and retention sources such as replication slots.

## 1. How Does PostgreSQL Store Row Versions?

Under MVCC, a single logical row can correspond to multiple physical tuples in the heap. Upon updating, PostgreSQL typically creates a new tuple and keeps the old tuple until no snapshot needs it.

For example, an `account` table with one row:

```sql
CREATE TABLE account (
    account_id BIGINT PRIMARY KEY,
    balance NUMERIC(14, 2) NOT NULL
);

INSERT INTO account VALUES (7, 1000.00);
```

Suppose T1 updates the balance to 900:

```sql
UPDATE account
SET balance = 900.00
WHERE account_id = 7;
```

Conceptually, PostgreSQL can hold two tuples:

| Version | balance | xmin | xmax | Meaning |
|---|---:|---|---|---|
| V1 | 1000.00 | XID creating V1 | XID of T1 | Old version, superseded by T1 |
| V2 | 900.00 | XID of T1 | 0/not yet terminated | New version |

`xmin` is the transaction ID that created the tuple. `xmax` generally records the transaction ID that deleted or superseded the tuple; the exact value and interpretation also depend on tuple state, locks, and related metadata. Do not treat `xmin`/`xmax` as wall-clock timestamps.

When T1 commits, read transactions with a new snapshot can see V2. Another transaction that took its snapshot before T1 committed may still need V1. PostgreSQL cannot delete V1 simply because V2 committed; it must wait until every snapshot capable of seeing V1 has finished.

### 1.1. UPDATE Creates a New Version

PostgreSQL typically executes an `UPDATE` by marking the old tuple as superseded and creating a new tuple. Other transactions select the appropriate version based on their snapshot, commit status, and tuple metadata.

If an update modifies only columns not belonging to any index and sufficient space remains on the same heap page, PostgreSQL can use a **HOT update (Heap-Only Tuple)**. HOT avoids creating new index entries, yet still creates a new tuple version in the heap. The old version still needs to be reclaimed by VACUUM once it is no longer visible.

### 1.2. DELETE Does Not Immediately Physically Erase Data

The statement:

```sql
DELETE FROM account WHERE account_id = 7;
```

marks the tuple as deleted by the executing transaction. If an older snapshot still needs to see the tuple prior to deletion, PostgreSQL must keep it. Once no snapshot needs that tuple, VACUUM can reclaim the space.

Therefore, a successful `DELETE` does not mean the table file size shrinks immediately or that the data vanishes from the heap right away.

## 2. Snapshots and the Visibility Horizon

A snapshot identifies which transactions have committed, are currently active, or started after the observation boundary. PostgreSQL uses snapshots to determine which tuple versions are visible.

A transaction running at `REPEATABLE READ` or `SERIALIZABLE` normally holds a stable snapshot for the duration of the transaction. If the transaction drags on, that old snapshot may continue requiring tuples that were subsequently updated or deleted by other transactions.

Under `READ COMMITTED`, each statement generally acquires a new snapshot. Therefore, a long-open transaction that does not retain a snapshot between statements may impede cleanup less than one holding a fixed snapshot. However, transactions that have performed writes, open cursors, exported snapshots, or other mechanisms can still hold back `xmin` and affect VACUUM. Do not draw conclusions solely from the `idle in transaction` state; inspect `backend_xmin` and the actual transaction type.

The **visibility horizon** is the oldest transaction boundary PostgreSQL must respect when deciding which tuples may be reclaimed or frozen. An old snapshot pulls the horizon back into the past: superseded tuples may still be needed by the transaction holding that snapshot.

### 2.1. Example of an Old Snapshot Retaining Old Versions

```text
Time -------------------------------------------------------->

T1: BEGIN; SELECT ...       holds snapshot S1 -------------- COMMIT
                            |
T2:                         UPDATE row V1 -> V2; COMMIT
                            |
T3:                         UPDATE row V2 -> V3; COMMIT
                            |
VACUUM:                     sees V1/V2 are old, but S1 is still alive
                            so versions needed by S1 cannot be reclaimed yet
```

T1 can still see V1 even though T2 and T3 have committed. VACUUM must preserve tuples visible to S1. Once T1 ends and no snapshot/consumer still needs V1, the next VACUUM can clean up that tuple.

### 2.2. A Long-Open Transaction Does Not Always Hold the Same Snapshot

Distinguish between:

- A long-running `SELECT` statement currently executing: the statement's snapshot must remain valid until reading completes.
- A `REPEATABLE READ`/`SERIALIZABLE` transaction that has read data and then sits idle: the stable snapshot may still be held until the transaction ends.
- A `READ COMMITTED` transaction sitting idle after a statement: the next statement will take a new snapshot, so the transaction does not carry the same fixed-snapshot semantics as `REPEATABLE READ`. Still, do not assume an open transaction never holds back the horizon; transactions with writes, cursors, exported snapshots, and specific backend states can still hold `xmin`.
- An open transaction with uncommitted changes: tuples created or terminated by that transaction cannot yet be treated as finished for reclamation like a committed transaction.

What matters is the snapshot/XID horizon the backend actually holds, not merely connection age.

## 3. Dead Tuples and Table Bloat

A tuple that has been superseded or deleted and cannot yet be reclaimed is called a **dead tuple** once it is no longer useful to new snapshots, even though it may not yet be eligible for VACUUM reuse because the horizon or cleanup has not advanced.

If a table experiences continuous updates/deletes, the count of dead tuples rises. When VACUUM cannot keep up or is held back by an old snapshot, pages containing many dead tuples continue occupying space and must be read during scans. This is one cause of **table bloat**.

Example of a job status table updated repeatedly:

```text
UPDATE job SET status = 'RUNNING'  WHERE job_id = 1;
UPDATE job SET status = 'DONE'     WHERE job_id = 1;
UPDATE job SET status = 'ARCHIVED' WHERE job_id = 1;
```

One logical row can produce multiple tuple versions. If an old snapshot retains earlier versions, heap pages accumulate tuples that new queries no longer use.

### 3.1. Consequences of Bloat

- **Larger heap size:** many pages contain dead tuples or unreclaimed space.
- **Higher I/O:** sequential scans and certain index/heap accesses must traverse more pages to find live data.
- **Lower cache efficiency:** the same amount of RAM holds less useful data.
- **Higher VACUUM cost:** more pages, index entries, and metadata must be scanned and processed.
- **Longer backup/restore times:** larger physical data size slows storage and recovery operations.
- **Increased WAL and replica pressure:** heavy write workloads combined with slow cleanup add load to storage and replication; distinguish causes of tuple retention from causes of WAL retention.

### 3.2. Dead Tuples Do Not Mean Files Shrink Automatically

Regular VACUUM makes dead tuple space reusable inside the relation. It does not routinely shrink relation files on the filesystem immediately. If free pages sit in the middle of the table, PostgreSQL can reuse those pages for future inserts/updates.

Empty pages at the end of a relation can be truncated under certain conditions, though that requires appropriate locking. To rewrite a relation and return substantial space to the operating system, you may need `VACUUM FULL` or a specialized rewrite tool, at the cost of significant I/O and locks.

## 4. What Does VACUUM Do?

`VACUUM` scans a relation to identify dead tuples, reclaims them when safe, cleans up associated index entries, and updates metadata such as the visibility map. This is routine PostgreSQL maintenance, not an emergency action run only after a table bloats.

Example:

```sql
VACUUM account;
```

To print additional statistics and also update planner statistics:

```sql
VACUUM (VERBOSE, ANALYZE) account;
```

`VACUUM` can normally run concurrently with ordinary read/write operations on a table. It still acquires internal locks and consumes resources, so it can conflict with certain DDL or maintenance operations. `VACUUM FULL` has much stronger locking behavior.

### 4.1. Reclaiming Dead Tuples

VACUUM can remove tuples only when the transaction horizon confirms no snapshot still needs them. If an old snapshot exists, VACUUM can run but must retain tuples not yet safe to reclaim.

This explains why running `VACUUM` repeatedly does not necessarily cure bloat when the root cause is a transaction, replication slot, or standby holding back an old horizon. Locate and clear the source holding the horizon first.

### 4.2. Cleaning Up Index Entries

Indexes may contain references to dead tuples. Once heap tuples are no longer needed, VACUUM coordinates index cleanup to remove dead entries according to the index type's mechanism. If index bloat has already accumulated, VACUUM usually does not rewrite the entire index to shrink it; `REINDEX` or an appropriate tool during a maintenance window may be required.

### 4.3. Visibility Map

The visibility map tracks whether every tuple on a page is visible to all transactions and whether the page has been sufficiently frozen. This information lets PostgreSQL optimize certain operations:

- **All-visible:** every tuple on the page is visible to all current snapshots under visibility-map rules. Index-only scans can skip heap fetches for that page.
- **All-frozen:** tuples on the page have been frozen and no longer need conventional old-XID visibility checks.

When a modification invalidates the all-visible condition, the corresponding bit is cleared and VACUUM must set it again after inspecting the page. Consequently, continuous update workloads can reduce opportunities for index-only scans to leverage the visibility map.

### 4.4. VACUUM vs. ANALYZE

The two operations serve different purposes:

| Operation | Purpose |
|---|---|
| `VACUUM` | Reclaims dead tuples when safe, performs index cleanup, updates visibility/freeze metadata |
| `ANALYZE` | Collects data statistics so the planner can estimate row counts and choose execution plans |
| `VACUUM ANALYZE` | Performs both cleanup and statistics collection |

A table may need ANALYZE after its data distribution shifts sharply even when dead tuples are low. Conversely, a table with many dead tuples needs VACUUM even if planner statistics are still relatively fresh.

## 5. Regular VACUUM vs. VACUUM FULL

The two commands differ greatly in operational impact:

| Criterion | Regular `VACUUM` | `VACUUM FULL` |
|---|---|---|
| Approach | Reclaims dead tuples and marks space reusable | Rewrites the relation into a new compact copy |
| Locking | Allows most ordinary reads/writes to proceed | Requires `ACCESS EXCLUSIVE` on the table |
| Filesystem space | Generally keeps file size; may truncate trailing empty pages when eligible | Can return substantial space to the operating system |
| Resources | Scans heap/indexes and runs cleanup | Requires extra temporary disk space and I/O to rewrite |
| Purpose | Routine maintenance | Shrinking a relation when necessary and downtime/locking is acceptable |

Do not schedule `VACUUM FULL` as routine cleanup simply because `n_dead_tup` is high. First clear transactions holding back the horizon so regular VACUUM can reclaim tuples and reuse space. Consider a rewrite only when physical space must be reclaimed or accumulated bloat must be fixed with an explicit lock/capacity plan.

The command:

```sql
VACUUM FULL account;
```

blocks table access during the rewrite. Check available disk space, runtime, lock impact, and rollback/maintenance plans before running it on a large table.

## 6. How Does Autovacuum Work?

PostgreSQL runs autovacuum launcher and worker processes to maintain tables automatically. Autovacuum inspects relation activity statistics and triggers VACUUM or ANALYZE when configured thresholds are exceeded.

Common parameters include:

- `autovacuum`: enables/disables autovacuum at the system configuration level.
- `autovacuum_vacuum_threshold`: base dead-tuple count threshold to trigger vacuum.
- `autovacuum_vacuum_scale_factor`: fraction of estimated table tuples added to the threshold.
- `autovacuum_analyze_threshold` and `autovacuum_analyze_scale_factor`: thresholds for updating statistics.
- `autovacuum_vacuum_insert_threshold` and `autovacuum_vacuum_insert_scale_factor`: thresholds related to inserts and page/visibility-map maintenance on supported versions.
- `autovacuum_max_workers`: maximum number of concurrent autovacuum workers.
- `autovacuum_work_mem`: memory allocated per worker when configured.
- `autovacuum_vacuum_cost_limit` and `autovacuum_vacuum_cost_delay`: throttle VACUUM I/O rate.

With the standard threshold + scale factor formula, the vacuum threshold can be viewed as:

```text
vacuum threshold
  = autovacuum_vacuum_threshold
  + autovacuum_vacuum_scale_factor * estimated_table_rows
```

Illustrative example: if a table has 10 million rows and the scale factor is 0.2, the proportional part alone is roughly 2 million tuples before adding the base threshold. For large tables, this threshold can be too high relative to dead-tuple generation rates and storage requirements.

### 6.1. Tuning per Table

You do not need to change the global scale factor for the entire system. You can set storage parameters on a write-heavy table:

```sql
ALTER TABLE event_log SET (
    autovacuum_vacuum_scale_factor = 0.02,
    autovacuum_vacuum_threshold = 5000,
    autovacuum_analyze_scale_factor = 0.01
);
```

These values are examples only, not universal recommendations. Measure update/delete rates, table size, dead tuple counts, VACUUM throughput, and I/O budget before selecting thresholds.

### 6.2. Autovacuum Cannot Clean Tuples Held by an Old Snapshot

Autovacuum can run on schedule yet fail to reclaim tuples if the horizon has not advanced. In that situation, adding workers or lowering scale factors does not address the root cause. Find the transaction, prepared transaction, replication slot, or standby holding the old xmin.

### 6.3. Never Disable Autovacuum Arbitrarily

Disabling autovacuum allows dead tuples to pile up, leaves the visibility map stale, and prevents timely XID freezing. PostgreSQL still runs emergency anti-wraparound vacuuming even if regular autovacuum is disabled in configuration; relying on emergency vacuuming is not a safe operational strategy.

## 7. How Do Long Transactions Retain Old Versions?

A transaction holding an old snapshot can prevent VACUUM from removing tuples that snapshot might still see. While that transaction waits, other transactions can update or delete thousands or millions of rows. New versions are created continuously, yet old versions needed by the long-lived snapshot must remain.

A common pattern is an application opening a transaction, reading a dataset, and then calling an external service or waiting for user input before committing:

```text
BEGIN;
SELECT ...;                 -- snapshot is taken
                              |
                              | application makes HTTP call / waits for user
                              | transaction stays open
                              |
COMMIT;
```

During the wait, other transactions can update the same table. If the first transaction's snapshot remains held, VACUUM cannot reclaim certain old versions even though they were superseded long ago.

Common sources:

- Long-open `REPEATABLE READ` or `SERIALIZABLE` transactions.
- Long-running queries or cursors reading large datasets.
- `idle in transaction` sessions still holding a snapshot.
- Sessions using `pg_export_snapshot()` while the exporting transaction remains open.
- Prepared transactions not yet resolved with `COMMIT PREPARED` or `ROLLBACK PREPARED`.
- Replication slots holding `xmin` or `catalog_xmin`.
- Standbys sending old xmin feedback via `hot_standby_feedback`.

Not all of these sources are regular client backends. Inspecting only the list of application sessions may miss the true cause holding back the horizon.

## 8. Idle in Transaction Sessions

`idle in transaction` means the backend is inside a transaction block but not currently executing a statement. This state deserves attention because the application may have opened a transaction and then waited on external work.

Example:

```sql
BEGIN ISOLATION LEVEL REPEATABLE READ;
SELECT * FROM account WHERE account_id = 7;
-- Application waits several minutes for user confirmation.
-- Transaction still holds the old snapshot.
```

Meanwhile, other transactions update or delete rows. The old snapshot can prevent VACUUM from reclaiming obsolete versions.

Under `READ COMMITTED`, each regular statement takes its own snapshot; the next statement can see newer committed data. This differs from the stable snapshot of `REPEATABLE READ`/`SERIALIZABLE`, yet it is no excuse to ignore open transactions. Transactions with writes, cursors, exported snapshots, or specific backend states can still hold the horizon. Inspect `backend_xmin`, `backend_xid`, `xact_start`, and the isolation level rather than relying solely on the state label.

You can use `idle_in_transaction_session_timeout` to automatically terminate sessions idle inside a transaction for too long:

```sql
ALTER ROLE app_user
SET idle_in_transaction_session_timeout = '2min';
```

The timeout must fit the application. When the timeout fires, PostgreSQL terminates the associated session/transaction; the application must handle the error and never assume the transaction remains valid. Timeouts do not substitute for keeping transactions short.

## 9. Replication Slots and Standbys Can Also Retain Old Versions

A frequently overlooked cause is replication. The primary may have to retain tuple versions so a standby or logical decoding consumer can still read data at the required position/snapshot.

### 9.1. `xmin` and `catalog_xmin` of Replication Slots

`pg_replication_slots` exposes key columns:

- `xmin`: vacuum horizon limit on user table data; tuples that may still be needed by the slot must be retained.
- `catalog_xmin`: vacuum horizon limit on system catalog tuples needed for logical decoding/consumers.
- `restart_lsn`: WAL position still required by the slot; this can prevent old WAL files from being removed.
- `confirmed_flush_lsn`: position confirmed as processed by a logical consumer, reflecting logical replication progress.

`xmin`/`catalog_xmin` and `restart_lsn` protect different resources. A slot can retain old tuples via xmin while also retaining WAL via restart LSN. Checking WAL size alone does not directly indicate table bloat; inspect the slot columns specifically.

### 9.2. Hot Standby Feedback

When `hot_standby_feedback` is enabled on a standby, the standby sends xmin information back to the primary so the primary avoids cleaning up tuples still needed by standby queries. This reduces certain query conflicts on the standby, but a long-running query on the standby can force the primary to hold dead tuples longer and increase bloat.

This is a trade-off:

- Disabling feedback can cause standby queries to be canceled when WAL replay needs to clean up tuples.
- Enabling feedback can retain tuples longer on the primary, increasing heap/index size and vacuum cost.

Do not toggle it based on a single metric. Weigh standby query durations, reporting requirements, primary disk capacity, and query-cancellation tolerance.

### 9.3. Logical Replication and Abandoned Slots

A logical replication slot with no active consumer can still retain `xmin`, `catalog_xmin`, or WAL if left unhandled. Monitor long-inactive slots, consumer lag, and slot drop/recreate policies. Dropping a slot can break the ability to resume replication from the previous position; do so only after verifying the consumer and recovery plan.

## 10. Transaction ID Wraparound and Freezing

PostgreSQL uses a 32-bit transaction ID (XID) for many MVCC metadata fields. Because the XID space is finite, values wrap around. PostgreSQL uses modular arithmetic to compare XIDs and must **freeze** sufficiently old tuples to prevent very old transactions from being mistaken for future transactions after wraparound.

VACUUM does not only reclaim dead tuples; it also freezes old tuples. Once a tuple is frozen, PostgreSQL no longer relies on the creating XID in the normal way to determine visibility.

### 10.1. Why Do Long Transactions Increase Wraparound Risk?

Old transactions or snapshots can stop vacuum from advancing past the horizon. If VACUUM cannot freeze sufficiently old tuples, the database/table XID age keeps climbing. PostgreSQL must run anti-wraparound vacuuming to protect data integrity.

If XID age approaches the danger threshold without safe vacuum progress, PostgreSQL emits severe warnings and eventually refuses certain write operations to prevent wraparound from corrupting data visibility. This is a severe operational incident; never wait until the system enters protective shutdown.

### 10.2. Freezing and Related Parameters

Common parameters include:

- `vacuum_freeze_min_age`: minimum XID age before VACUUM considers freezing a tuple.
- `vacuum_freeze_table_age`: relation age at which VACUUM performs a more aggressive full-table freeze scan.
- `autovacuum_freeze_max_age`: XID age threshold that triggers anti-wraparound autovacuum.
- `vacuum_failsafe_age`: failsafe threshold where VACUUM prioritizes completing wraparound protection in emergencies.

Default values and behavioral details depend on the PostgreSQL version. Do not tweak these parameters to mask a transaction holding back the horizon; remove the blocker preventing VACUUM from advancing first.

### 10.3. Monitoring XID Age

```sql
SELECT datname,
       age(datfrozenxid) AS xid_age
FROM pg_database
ORDER BY xid_age DESC;
```

To inspect relations with old `relfrozenxid`:

```sql
SELECT n.nspname,
       c.relname,
       age(c.relfrozenxid) AS xid_age,
       pg_size_pretty(pg_total_relation_size(c.oid)) AS total_size
FROM pg_class AS c
JOIN pg_namespace AS n ON n.oid = c.relnamespace
WHERE c.relkind IN ('r', 'm', 't')
ORDER BY xid_age DESC
LIMIT 30;
```

These queries identify databases/relations with high XID age. They do not pinpoint the root cause on their own; correlate them with active sessions, prepared transactions, replication slots, and VACUUM progress.

## 11. Monitoring Transactions and Snapshots Holding the Horizon

`pg_stat_activity` is an essential starting point for locating long transactions and backends holding xmin:

```sql
SELECT pid,
       usename,
       application_name,
       state,
       xact_start,
       query_start,
       backend_xid,
       backend_xmin,
       age(backend_xmin) AS xmin_age,
       wait_event_type,
       wait_event,
       left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
ORDER BY xact_start NULLS LAST;
```

`backend_xmin` shows the xmin currently held by the backend, if any; `backend_xid` is the backend's transaction XID if assigned. `age(backend_xmin)` provides relative ordering by age. A `NULL` value does not guarantee a backend has no horizon impact of any kind; also check other sources such as replication slots or prepared transactions.

To filter sessions idle inside a transaction:

```sql
SELECT pid,
       usename,
       application_name,
       xact_start,
       now() - xact_start AS transaction_age,
       backend_xmin,
       left(query, 200) AS last_query
FROM pg_stat_activity
WHERE state = 'idle in transaction'
ORDER BY xact_start;
```

To inspect prepared transactions:

```sql
SELECT gid, prepared, owner, database
FROM pg_prepared_xacts
ORDER BY prepared;
```

Prepared transactions persist after `PREPARE TRANSACTION` and hold resources until completed with `COMMIT PREPARED` or `ROLLBACK PREPARED`. An abandoned prepared transaction can hold locks and the horizon indefinitely.

### 11.1. Monitoring Dead Tuples and VACUUM History

```sql
SELECT schemaname,
       relname,
       n_live_tup,
       n_dead_tup,
       last_vacuum,
       last_autovacuum,
       vacuum_count,
       autovacuum_count,
       last_analyze,
       last_autoanalyze
FROM pg_stat_user_tables
ORDER BY n_dead_tup DESC
LIMIT 30;
```

`n_dead_tup` is a statistical estimate, not an exact count at query time. Evaluate trends over time, relation sizes, and autovacuum logs. A table showing high `n_dead_tup` briefly is not necessarily severely bloated if VACUUM is about to process it.

### 11.2. Monitoring Replication Slots

```sql
SELECT slot_name,
       slot_type,
       active,
       xmin,
       catalog_xmin,
       restart_lsn,
       confirmed_flush_lsn
FROM pg_replication_slots
ORDER BY slot_name;
```

A long-inactive slot with an old `xmin` or `catalog_xmin` warrants investigation. A slot with an old `restart_lsn` can retain WAL even if its cause differs from dead-tuple retention. Never drop slots arbitrarily, as consumers may lose their resume point.

### 11.3. Monitoring Running VACUUM Progress

```sql
SELECT pid,
       relid::regclass AS relation,
       phase,
       heap_blks_total,
       heap_blks_scanned,
       heap_blks_vacuumed,
       index_vacuum_count
FROM pg_stat_progress_vacuum;
```

The `pg_stat_progress_vacuum` view shows which phase VACUUM is in and its heap scan progress. It helps distinguish whether VACUUM has not run, is running slowly, or is running but unable to reclaim tuples due to the horizon.

## 12. Pinpointing Why VACUUM Cannot Clean Up

When dead tuples rise steadily, investigate in order:

1. Identify tables with high update/delete rates and check the latest `last_autovacuum` timestamp.
2. Check `n_dead_tup`, heap/index sizes, and growth trends over time.
3. Locate backends holding an old `backend_xmin`, long-running `REPEATABLE READ`/`SERIALIZABLE` transactions, or long-running queries/cursors.
4. Check `idle in transaction` sessions and transactions with very old `xact_start`.
5. Check `pg_prepared_xacts` for abandoned prepared transactions.
6. Check `pg_replication_slots.xmin` and `catalog_xmin` on inactive or lagging slots.
7. Check standbys and `hot_standby_feedback` if a replication read workload exists.
8. Check `datfrozenxid` and `relfrozenxid` ages to assess freeze/wraparound pressure.
9. Inspect autovacuum logs and `pg_stat_progress_vacuum` to see if workers ran, were canceled, or were resource-throttled.
10. Only after releasing the horizon should you re-evaluate whether VACUUM reclaims tuples and bloat stops growing.

Do not run `VACUUM FULL` immediately upon seeing a large table. If an old snapshot still holds tuples back, a rewrite may fail to resolve the root cause while imposing heavy locks and downtime.

## 13. Handling Long-Running Transactions

### 13.1. Keep Transactions Short

Open a transaction right before the SQL work requiring atomicity and commit immediately upon completion. Avoid placing the following inside a transaction unless strictly required:

- HTTP or RPC calls.
- Waiting for user confirmation.
- Reading large files or long CPU-bound processing.
- Waiting for a message or queue task.
- Streaming results to a client over a long period when a snapshot does not need to be held.

If long-running work is unavoidable, split it into batches with clear checkpoints. Each batch commits separately and can resume safely after errors. Design idempotency or keyset pagination so data is neither reprocessed nor skipped.

### 13.2. Use the Appropriate Isolation Level

Do not use `REPEATABLE READ` or `SERIALIZABLE` for an entire workflow if only a few operations require a fixed snapshot. `READ COMMITTED` takes a new snapshot per statement for most ordinary queries, which can shorten snapshot retention. Still, the isolation level must satisfy business invariants; never lower isolation merely to reduce bloat if doing so introduces anomalies.

### 13.3. Close Cursors and End Transactions Promptly

Server-side cursors or transactions streaming millions of rows can hold a snapshot for the entire read duration. For long data exports, consider controlled snapshot/export protocols, stable-key pagination, or a dedicated reporting replica. Each option carries specific trade-offs in consistency and resource usage.

### 13.4. Configure Sensible Timeouts

`idle_in_transaction_session_timeout` helps terminate sessions that leave transactions open while idle. `statement_timeout` bounds overly long statements. Set timeouts per role/database and workload; never set them so low that valid queries are continually aborted.

Timeouts are operational guardrails. Applications must still roll back/close transactions on errors, return connections cleanly to the pool, and avoid holding snapshots across unnecessary steps.

### 13.5. Manage Replication Slots Intentionally

Monitor consumer lag and slot age. If a consumer is no longer used, verify its status and drop the slot following operational procedures. If the consumer should continue, recover the consumer or drain its backlog. Never drop a slot solely to advance `xmin` without assessing replication and WAL consequences.

## 14. Operational Notes on VACUUM

**Do not run VACUUM inside a transaction block.** Regular VACUUM must run as a standalone maintenance command, outside application `BEGIN ... COMMIT` blocks.

**VACUUM is not a full-table compaction command.** It primarily makes space reusable. Returning file space to the operating system usually requires a rewrite such as `VACUUM FULL` or an equivalent tool, planned around locks and disk capacity.

**Autovacuum may need more workers and I/O budget.** When multiple large tables generate dead tuples simultaneously, a low worker count or overly conservative cost delay can cause a vacuum backlog. However, raising worker counts too high increases I/O, CPU, and memory contention.

**Partitioned tables require per-partition monitoring.** Large or write-heavy partitions may need per-partition storage parameters. Running VACUUM on a parent should not be assumed to replace inspecting active partitions.

**Temporary tables are not processed by autovacuum workers like regular tables.** Sessions creating temporary tables must manage ANALYZE/VACUUM themselves when workloads warrant it; details depend on usage and version.

**Autovacuum logs are highly informative.** Configure `log_autovacuum_min_duration` appropriately to log duration, tuple counts, and worker trigger reasons. Logs reveal which tables take long to vacuum, get skipped, or repeatedly fall behind.

## 15. A Real-World Scenario: Table Bloat Caused by an Old Snapshot

Suppose an `orders` table has 50 million rows and receives continuous status updates. A report runs inside a `REPEATABLE READ` transaction kept open for 45 minutes. Meanwhile, the application processes orders and updates millions of tuples.

Sequence of events:

1. The report acquires snapshot S1 and keeps the transaction open.
2. Workers update `orders`, creating new tuple versions.
3. Old tuples are no longer visible to new snapshots, but S1 may still need them.
4. Autovacuum runs and scans the table, yet must retain tuples not yet safe to reclaim.
5. `n_dead_tup` and relation size grow.
6. Once the report finishes, the horizon can advance.
7. The next VACUUM can reclaim the dead tuples; space becomes reusable for subsequent writes.

Diagnostic steps:

```sql
-- Locate old transactions/snapshots.
SELECT pid, state, xact_start, backend_xmin,
       age(backend_xmin) AS xmin_age,
       left(query, 200) AS query_sample
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY age(backend_xmin) DESC;

-- Inspect the table with high dead tuples.
SELECT relname, n_live_tup, n_dead_tup,
       last_autovacuum, autovacuum_count
FROM pg_stat_user_tables
WHERE relname = 'orders';

-- Check running vacuum progress.
SELECT * FROM pg_stat_progress_vacuum;
```

Long-term remedies include splitting the report into short batches, offloading reports to a dedicated replica, shortening snapshot hold times, tuning autovacuum thresholds on write-heavy partitions, and alerting on transactions holding `backend_xmin` too long. Simply increasing VACUUM frequency without resolving snapshot S1 will not reclaim the retained tuples.

## 16. Common Misconceptions

**VACUUM immediately deletes all DELETEd rows.** Incorrect. Tuples are reclaimed only when no snapshot can still need them.

**A long-open transaction always holds an old snapshot at every isolation level.** Incorrect. `READ COMMITTED` snapshots are generally per statement; `REPEATABLE READ`/`SERIALIZABLE` hold a stable snapshot. Inspect `backend_xmin`, transaction type, and other horizon-holding sources.

**Running VACUUM repeatedly always shrinks the table file.** Incorrect. VACUUM generally makes space reusable inside the relation; returning physical space to the OS typically requires a rewrite.

**VACUUM and ANALYZE are the same thing.** Incorrect. VACUUM cleans tuples and updates metadata; ANALYZE gathers statistics for the planner.

**Autovacuum running means dead tuples are definitely cleaned up.** Incorrect. An old horizon can block tuple reclamation; workers may also not finish the relation or may be resource-throttled.

**Replication slots only retain WAL.** Incorrect. `restart_lsn` retains WAL; `xmin` and `catalog_xmin` can retain tuples in user tables and system catalogs.

**Enabling `hot_standby_feedback` has only upsides.** Incorrect. It reduces certain standby query conflicts but can cause the primary to retain dead tuples longer.

**`VACUUM FULL` is a better routine cleanup method.** Incorrect. It rewrites the table under `ACCESS EXCLUSIVE`, risking downtime and requiring temporary disk space.

**Disabling autovacuum solves contention.** Incorrect. Disabling it lets bloat and XID age grow, leading to far worse problems.

## 17. Quick Investigation Checklist When a Table Bloats

When a PostgreSQL table grows abnormally, follow this sequence:

1. Check `n_dead_tup`, `last_autovacuum`, `autovacuum_count`, and update/delete rates.
2. Find backends holding an old `backend_xmin`, long-running transactions/cursors, and idle-in-transaction sessions.
3. Check `pg_prepared_xacts`.
4. Check `pg_replication_slots.xmin`, `catalog_xmin`, `restart_lsn`, and consumer lag.
5. Check standby feedback if a hot standby exists.
6. Check `age(datfrozenxid)` and `age(relfrozenxid)` to evaluate wraparound risk.
7. Review autovacuum logs and `pg_stat_progress_vacuum`.
8. Clear the source holding back the horizon safely.
9. Let regular VACUUM reclaim tuples and monitor space reuse.
10. Plan `VACUUM FULL`/rewrites only when physical shrinkage is needed and an appropriate maintenance window is available.

## 18. Conclusion

PostgreSQL retains multiple tuple versions to implement MVCC. VACUUM can reclaim old versions only when no snapshot or mechanism still needs them. Long transactions, overly long-held stable snapshots, prepared transactions, replication slots, and standby feedback can all pull back the visibility horizon, causing dead tuples to accumulate and tables to bloat.

Regular VACUUM reclaims space for reuse and updates metadata; autovacuum automates this work based on thresholds; freezing protects the database against XID wraparound. `VACUUM FULL` rewrites relations to return physical disk space, but demands strong locks and maintenance planning. When addressing bloat, locate the horizon blocker first, inspect `pg_stat_activity`, `pg_stat_user_tables`, `pg_replication_slots`, and XID age, and only then tune autovacuum or schedule a rewrite.

Application design matters just as much as database tuning: keep transactions short, avoid waiting on external services while holding snapshots or locks, close cursors promptly, configure sensible timeouts, and break long jobs into checkpointed batches. Doing so enables PostgreSQL to clean up old versions on time, reuse space effectively, and sustain stable performance.

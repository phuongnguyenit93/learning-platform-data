# Isolation Levels, MVCC, and the Cost of Maintaining Data Versions

In the **Transactions and Contention** chapter of the **DATABASE_PERFORMANCE** module, transaction isolation levels and the MVCC mechanism govern how transactions observe concurrently modified data. They affect result correctness, parallel read/write capability, lock wait times, and storage overhead. Too weak an isolation configuration can allow applications to read or write based on inconsistent state; too strict a configuration can increase locks, conflicts, and retries. MVCC enables many read queries to keep seeing a consistent version while other transactions write data, but in return the database must create, retain, and clean up old versions.

Database performance tuning therefore requires looking simultaneously at read/write load, execution plans, wait times, transaction statistics, and data version lifecycles. You cannot assume MVCC is always faster than locking, or that `REPEATABLE READ` has the same semantics across every DBMS. You need to understand when snapshots are created, which reads use snapshots, how write conflicts are detected, and how cleanup processes are affected by long transactions.

## 1. What Problem Do Transaction Isolation Levels Solve?

A transaction groups a set of operations into a single unit of work. When multiple transactions run concurrently, the database must determine which changes each transaction is allowed to see and how conflicts are resolved. An *isolation level* sets bounds on how transactions observe one another.

Classic phenomena commonly used to describe isolation levels:

| Phenomenon | Description |
|---|---|
| Dirty read | A transaction reads data written by another uncommitted transaction; that data may later be rolled back |
| Non-repeatable read | The same row is read twice within a transaction, yet its value changes because another transaction committed in between |
| Phantom read | The same query predicate is re-executed and the matching row set changes because another transaction inserted/deleted rows |
| Lost update | Two transactions read the same value and write back based on the stale value, causing one update to be overwritten |
| Read skew | A transaction reads different parts of data at different times and observes an inconsistent combination of states |
| Write skew | Two transactions read the same valid state and update different rows; when both commit, an overall business constraint is violated |

The phenomenon names describe observable behavior, not a specific implementation mechanism. Isolation levels bearing the same name can differ among PostgreSQL, MySQL/InnoDB, SQL Server, and Oracle. Verify the semantics of your actual product and version.

### 1.1. Lost Update Example

Suppose an account has a balance of 100. Two transactions both want to subtract 10:

1. A reads balance 100.
2. B reads balance 100.
3. A computes 90 and writes 90.
4. B also computes 90 and writes 90.

The final result is 90, whereas it should be 80. If updated using an atomic expression:

```sql
UPDATE accounts
SET balance = balance - 10
WHERE account_id = 42;
```

the database applies the update against the current value using the engine's locking/concurrency mechanism, avoiding the split read-modify-write pattern above. However, if business logic must check limits, non-negative balances, or multiple related rows, appropriate transactions and constraints are still required.

### 1.2. Write Skew Example

Suppose a rule requires at least one doctor on call for a shift. Both doctors A and B are currently on call. Two concurrent transactions both check and see two doctors on call, then each transaction clears the on-call flag for a different doctor. If both commit without appropriate locking or serializable checks, the result can leave zero doctors on call.

Each transaction updates only its own separate row, so there is not necessarily a direct write-write conflict. The issue lies in the aggregate constraint derived from multiple rows read. This is why pure snapshot isolation does not guarantee every business invariant.

## 2. Common Isolation Levels

Standard SQL defines four well-known levels: `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`. In real implementations, the isolation level name alone is not enough to infer all details about snapshots, range locking, or write conflicts.

| Level | General goal | Common trade-offs |
|---|---|---|
| READ UNCOMMITTED | Allows reading uncommitted data on engines that support it | Can expose dirty reads; rarely suitable for business data requiring reliability |
| READ COMMITTED | Reads only committed data at read time per engine semantics | Two reads can observe different states |
| REPEATABLE READ | Preserves more stable read results within a transaction | Can retain snapshots longer, increase conflicts or version overhead; phantom handling varies by engine |
| SERIALIZABLE | Guarantees results equivalent to a valid serial order | May use range locks or conflict detection; transactions may need to retry |

### 2.1. READ UNCOMMITTED

This level allows a transaction to read uncommitted changes in DBMSs that genuinely support dirty reads. If the writing transaction later rolls back, the data that was read never became committed state.

Some engines do not actually provide dirty reads even though the syntax is accepted. PostgreSQL treats `READ UNCOMMITTED` as `READ COMMITTED`; Oracle does not offer dirty reads via this isolation level; SQL Server can allow dirty reads via `READ UNCOMMITTED` or `NOLOCK`; MySQL/InnoDB supports `READ UNCOMMITTED` with its own semantics. Do not use this level solely to reduce blocking without evaluating correctness.

### 2.2. READ COMMITTED

Broadly, a transaction reads only committed data. However, snapshots may be created per statement or according to engine-specific rules. If a transaction runs two `SELECT` statements separated in time, another transaction can commit changes in between and the second read can differ from the first.

For example, A reads the count of completed orders as 20. B completes another order and commits. A reads again and sees 21. This can be valid behavior under `READ COMMITTED`.

### 2.3. REPEATABLE READ

The goal is to maintain a more stable view within a transaction. However, how new rows matching a predicate (*phantoms*) are handled varies. Some engines use transaction snapshots; some combine snapshots with next-key/gap locks; locking read operations may follow different semantics than regular consistent reads.

Therefore, do not rely on the name `REPEATABLE READ` to conclude that an ordinary `SELECT` and `SELECT ... FOR UPDATE` see the exact same dataset. Check engine documentation and test with concurrent transactions.

### 2.4. SERIALIZABLE

`SERIALIZABLE` requires results equivalent to a valid serial execution order. The engine may lock data ranges, use predicate locks, or detect conflicting dependencies and abort a transaction. Stronger correctness can bring wait times, deadlocks, or serialization errors requiring retries.

Applications must implement a retry strategy for retryable errors while ensuring operations are idempotent or re-executed inside a new transaction. Do not retry infinitely and do not retry only part of an already-committed transaction.

## 3. How Does MVCC Work?

MVCC (*Multi-Version Concurrency Control*) is a mechanism that manages multiple versions of the same data row. Instead of immediately overwriting the version every reader is looking at, the database stores the new version and the metadata needed for each transaction to read the version matching its snapshot.

A high-level model:

1. Transaction A starts and establishes a snapshot according to engine rules.
2. Transaction B updates a row and commits a new version.
3. A continues reading under its snapshot, so it can still see the old version.
4. A new transaction starting after B commits can see the new version.
5. When no active snapshot needs the old version anymore, the engine can reclaim or reuse the storage space via its own cleanup mechanism.

MVCC prevents ordinary readers from having to wait on writers just because writers are creating new versions. However, writers still must coordinate with other writers on the same data; locks, conflict detection, and constraints still exist. Operations such as `SELECT FOR UPDATE`, DDL, or queries with locking hints may participate in locking mechanisms distinct from regular consistent reads.

### 3.1. Snapshots and Visibility

A snapshot determines which versions are visible to a transaction. It can be based on transaction IDs, commit sequences, SCN, LSN, or other internal metadata. A row can have multiple versions; the database selects the appropriate version based on read timing and the commit status of the transaction that created each version.

Having MVCC does not mean every transaction holds a single snapshot from `BEGIN`. For instance, PostgreSQL `READ COMMITTED` creates a snapshot per statement; PostgreSQL `REPEATABLE READ` holds a transaction-level snapshot. SQL Server RCSI uses statement-level row versioning, whereas `SNAPSHOT` uses a transaction-level snapshot. Oracle `READ COMMITTED` uses statement-level read consistency; `SERIALIZABLE` transactions use a transaction-level consistent view.

### 3.2. Version Chains and Read Overhead

When a row is updated repeatedly, the engine may have to traverse version information or undo records to locate the version required by a snapshot. If many old versions remain uncleaned, reads can incur extra work and storage overhead.

Specific storage models vary:

- Some engines store old versions directly in the heap or data pages.
- Some engines retain separate undo records to reconstruct prior versions.
- Some engines store row versions in a dedicated version store or space tied to recovery mechanisms.

Thus, MVCC can reduce reader-writer blocking, but it is not free. Under high update rates or long-lived snapshots, the cost of creating, retaining, reading, and cleaning versions can become a bottleneck.

## 4. MVCC and Locking Are Not Mutually Exclusive

A common misconception is that an MVCC database needs no locks. In reality:

- Two transactions updating the same row must still be serialized or have conflicts detected.
- Unique constraints and foreign keys must protect integrity under concurrent writes.
- `SELECT ... FOR UPDATE` or locking reads explicitly request locks to coordinate with other writers.
- DDL and certain maintenance operations may require metadata locks or table locks.
- Serializable isolation may use predicate/key-range locks or dependency tracking to prevent anomalies.

MVCC primarily lets readers read an appropriate version without waiting for every writer to finish. It does not let concurrent transactions modifying the same data commit independently if doing so violates serializability or constraints.

### 4.1. Consistent Reads vs. Locking Reads

Consistent reads inspect data according to a snapshot. Locking reads request locks on rows or ranges to ensure subsequent operations are not unexpectedly invalidated. For example, in MySQL/InnoDB, `SELECT ... FOR UPDATE` is a locking read; it does not behave like an ordinary non-locking consistent `SELECT`.

Before adding `FOR UPDATE`, determine which invariant the transaction must protect and how many rows it locks. Overly broad locking or holding locks too long can increase lock waits, deadlocks, and reduce throughput. If you only need to update a value relative to its current value, an atomic `UPDATE` can be simpler with a smaller race window.

### 4.2. Deadlocks and Retries

Deadlocks occur when transactions hold resources needed by each other, forming a wait cycle. MVCC does not eliminate deadlocks among writers or locking readers. Best practices:

- Update multiple rows in a deterministic lock order.
- Keep transactions short and lock only necessary rows.
- Index predicates to avoid broad scans during locking operations.
- Do not make network calls or wait for user input while holding locks.
- Handle deadlock/serialization errors with bounded retries and backoff.
- Record the offending transactions/queries to fix the root cause rather than merely increasing retry counts.

## 5. MVCC Differences Across DBMSs

Major DBMSs all provide read consistency or row versioning, yet where versions are stored and how they are cleaned up differ significantly. This section helps identify the right operational metrics and avoid applying one engine's rule of thumb blindly to another.

### 5.1. PostgreSQL

PostgreSQL stores row versions in the heap. On `UPDATE` or `DELETE`, the old version can remain so transactions with matching snapshots can read it; the new version is written via heap tuple mechanics. Transaction IDs and visibility metadata determine which rows are visible.

`VACUUM` reclaims unneeded versions so space can be reused. Regular `VACUUM` does not necessarily return file space to the operating system immediately; `VACUUM FULL` can compact the relation, but requires strong locking and rewrites the data. Autovacuum maintains tables automatically based on thresholds and configuration.

Long transactions, `idle in transaction` sessions, replication slots holding back `xmin`, or long snapshots can prevent VACUUM from removing old versions. Consequences can include:

- Dead tuple accumulation and table/index bloat.
- More pages read and reduced cache efficiency.
- Autovacuum doing more work or falling behind update rates.
- Increased risk of transaction ID wraparound if vacuum freeze cannot keep up.

Inspect open transactions:

```sql
SELECT pid,
       usename,
       state,
       xact_start,
       now() - xact_start AS transaction_age,
       wait_event_type,
       wait_event,
       query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Observe dead tuples and vacuum activity:

```sql
SELECT relname,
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

Row counters in statistics views are estimates. Read them alongside transaction age, update/delete rate, autovacuum logs, and relation size. Do not run `VACUUM FULL` as a knee-jerk reaction to dead tuples; first find why versions are not being cleaned up and evaluate lock and storage impact.

PostgreSQL provides `READ UNCOMMITTED`, `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE`. `READ UNCOMMITTED` behaves like `READ COMMITTED`. `REPEATABLE READ` uses transaction snapshots and prevents phantoms per PostgreSQL's implementation, but serialization anomalies such as write skew can still occur. `SERIALIZABLE` uses Serializable Snapshot Isolation (SSI) to detect dangerous dependency structures; transactions can be aborted with a serialization failure and the application must retry the entire transaction.

### 5.2. MySQL/InnoDB

InnoDB uses undo logs to retain data needed for consistent reads. When a row is updated, undo records allow older transactions to reconstruct versions matching their read view. Obsolete versions are purged once no read view needs them anymore.

Long transactions can pin an old read view, preventing purge from reclaiming undo records. Growing history list length is a signal to investigate, especially alongside long transactions, growing undo tablespaces, or slower queries.

Check InnoDB transactions:

```sql
SELECT trx_id,
       trx_state,
       trx_started,
       TIMESTAMPDIFF(SECOND, trx_started, NOW()) AS trx_age_seconds,
       trx_rows_locked,
       trx_rows_modified,
       trx_query
FROM information_schema.innodb_trx
ORDER BY trx_started;
```

You can inspect InnoDB status via `SHOW ENGINE INNODB STATUS` and version-appropriate statistics tables. Watch history list length, purge state, lock waits, and long transactions. Do not rely on a single history list number; observe trends and purge catch-up over time.

InnoDB defaults to `REPEATABLE READ`. Regular consistent reads in a transaction use a read view established at the first consistent read; locking reads and write operations follow different semantics, typically evaluating current state and taking locks. Under `REPEATABLE READ`, InnoDB may use next-key/gap locks for locking reads and certain searches to prevent phantom inserts within the locked range. `READ COMMITTED` generally reduces gap locking for ordinary searches while keeping locks needed for constraints and foreign keys.

### 5.3. SQL Server

SQL Server supports row versioning in two key modes:

- **READ_COMMITTED_SNAPSHOT (RCSI):** when enabled at the database level, `READ COMMITTED` uses row versioning so each statement reads a consistent snapshot as of statement start, rather than taking traditional shared locks for ordinary data reads.
- **SNAPSHOT isolation:** transactions read from a transaction-level snapshot; requires enabling `ALLOW_SNAPSHOT_ISOLATION` at the database level and selecting `SNAPSHOT` in the application.

Row versions are typically stored in the `tempdb` version store; with Accelerated Database Recovery (ADR), the persistent version store (PVS) inside the database can participate in version retention depending on configuration and version. Verify which mechanism is actually in use before diagnosing space pressure.

Check configuration:

```sql
SELECT name,
       is_read_committed_snapshot_on,
       snapshot_isolation_state_desc,
       is_accelerated_database_recovery_on
FROM sys.databases
WHERE database_id = DB_ID();
```

Enabling RCSI or snapshot isolation must follow a change plan because certain operations may require no other active connections or transactions:

```sql
ALTER DATABASE YourDatabase
SET READ_COMMITTED_SNAPSHOT ON;

ALTER DATABASE YourDatabase
SET ALLOW_SNAPSHOT_ISOLATION ON;
```

Monitor the `tempdb` version store and transactions holding versions:

```sql
SELECT *
FROM sys.dm_tran_version_store_space_usage
WHERE database_id = DB_ID();

SELECT *
FROM sys.dm_tran_active_snapshot_database_transactions;
```

DMV access depends on version and server permissions. RCSI is not synonymous with snapshot transactions: each statement gets its own snapshot, so two statements in the same transaction can see different committed states. `SNAPSHOT` preserves a transaction-level view and can raise update conflicts when a transaction attempts to modify a row updated by another transaction since its snapshot.

### 5.4. Oracle Database

Oracle uses undo data to provide read consistency. A query observes data as of an SCN corresponding to statement start; current blocks can be reconstructed to their earlier state via undo when needed. Under `READ COMMITTED`, each statement has its own read consistency. `SERIALIZABLE` or `READ ONLY` transactions use a transaction-level consistent view per Oracle semantics.

If a query needs an older version whose undo has already been overwritten before the query finishes, it can fail with `ORA-01555: snapshot too old`. This signals that query/snapshot duration exceeded the undo retention capacity under current workload and configuration; it is not simply a parameter to fix by increasing a timeout.

Monitor transactions and undo:

```sql
SELECT s.sid,
       s.serial#,
       s.username,
       t.start_time,
       t.used_ublk,
       t.used_urec,
       s.status,
       s.sql_id
FROM v$transaction t
JOIN v$session s
  ON s.taddr = t.addr
ORDER BY t.start_time;
```

Check undo configuration:

```sql
SELECT tablespace_name,
       retention,
       status
FROM dba_tablespaces
WHERE contents = 'UNDO';

SELECT begin_time,
       end_time,
       undoblks,
       txncount,
       maxquerylen,
       ssolderrcnt
FROM v$undostat
ORDER BY begin_time DESC;
```

View names, columns, and privileges depend on version/edition. Track undo size, retention, undo generation rate, longest query duration, and snapshot too old errors. Increasing undo tablespace or retention can help, but you must evaluate storage capacity, workload, and undo overwrite behavior rather than tweaking one parameter while ignoring why queries run long.

## 6. Comparing Snapshot Creation and Version Storage

| DBMS | Mechanism/observation points | Impact of long transactions |
|---|---|---|
| PostgreSQL | Heap tuple versions, xmin/xmax, VACUUM/autovacuum | Pins needed dead tuples, causes bloat, and impedes vacuum cleanup/freeze |
| MySQL/InnoDB | Undo log, read view, purge, history list length | Pins undo history, blocks purge, and grows undo |
| SQL Server | Row versioning, tempdb version store or PVS with ADR | Retains row versions longer, increases version store size and cleanup pressure |
| Oracle | Undo segments, SCN-based read consistency | Requires retaining undo longer; insufficient undo can trigger snapshot too old |

These mechanisms are not one-to-one equivalents. For instance, PostgreSQL keeps old versions in the heap; InnoDB uses undo to reconstruct versions; SQL Server stores row versions in a dedicated store; Oracle uses undo to reconstruct consistent blocks. Monitored metrics and cleanup procedures therefore differ.

## 7. How Do Long Transactions Increase MVCC Overhead?

A long transaction can pin an old snapshot or read view even if it executes very little SQL. The database must retain any versions that snapshot might still need. Meanwhile, other transactions continue updating data and producing newer versions.

Typical impact chain:

1. A transaction opens a snapshot and stays open for a long time.
2. Other workloads update/delete many rows, generating new versions and undo/version metadata.
3. Cleanup processes cannot remove versions still needed by the old snapshot.
4. Version storage grows, increasing page counts and management overhead.
5. Read queries may have to traverse extra versions/undo; cache fills with pages no longer useful to active workloads.
6. Cleanup faces a large backlog once the snapshot is finally released.

Long transactions are not only transactions with many statements. An `idle in transaction` session waiting on an application or user can still hold a snapshot or lock. Common causes include applications opening transactions before external API calls, forgetting commit/rollback, leaving streaming results open, overly long batch jobs, or reporting transactions holding snapshots for minutes.

### 7.1. Distinguishing Long Transactions from Long Queries

A long query may be actively consuming CPU/I/O while holding a snapshot as it runs. A long transaction may consist of many short queries while holding a snapshot between calls. Monitor both:

- `query_start` or statement start time.
- `xact_start`/transaction start time.
- Session state, especially `idle in transaction`.
- Lock wait duration and wait events.
- Oldest snapshot/read view and its effect on cleanup.

Do not terminate a transaction based solely on age without identifying its owner and business impact. First identify why the transaction is kept open, then handle the session or fix the application following operational procedures.

### 7.2. Storage and Cache Impact

Old versions can occupy heap pages, undo tablespaces, the tempdb version store, or undo segments. Storage growth can drive extra I/O, larger backups/logs, cache pollution, and longer maintenance windows. On disk-constrained systems, runaway version store growth can even cause write failures or database outages.

Track growth trends, not just current numbers. If version storage keeps growing while cleanup lags behind, locate the snapshot-holding transaction, DML rate, cleanup settings, and storage capacity.

## 8. Version Creation and Transaction Log Overhead

MVCC requires the database to persist enough information for rollback, recovery, and snapshots. A single `UPDATE` can generate far more work than the number of bytes changed by the application:

- Writing a new version or undo information for the old version.
- Writing transaction logs/WAL/redo for durability and recovery.
- Updating indexes if indexed columns change or storage layout requires it.
- Updating visibility metadata, version chains, or delete markers.
- Cleaning up obsolete versions once no longer needed.
- Generating extra I/O, CPU, and cache pressure.

If an application updates the same row repeatedly inside a transaction or issues many small updates, version/log overhead escalates. You can reduce this by combining changes into one statement, updating only when values actually change, and avoiding redundant writes.

For example, instead of sending multiple statements:

```sql
UPDATE customer_profile SET city = :city WHERE customer_id = :id;
UPDATE customer_profile SET phone = :phone WHERE customer_id = :id;
UPDATE customer_profile SET note = :note WHERE customer_id = :id;
```

you can combine them into one statement if all values are ready:

```sql
UPDATE customer_profile
SET city = :city,
    phone = :phone,
    note = :note
WHERE customer_id = :id;
```

Combining updates reduces version/log creation and row lookups, though it is not always appropriate if each update has distinct audit rules or commit timing. Preserve business semantics.

### 8.1. Update Only When Values Change

Some applications send an `UPDATE` even when the new value matches the existing value. Depending on the engine and expression, the operation may still trigger write/version/index work. Add a predicate to skip unnecessary updates:

```sql
UPDATE customer_profile
SET phone = :phone
WHERE customer_id = :id
  AND phone IS DISTINCT FROM :phone;
```

`IS DISTINCT FROM` is supported by PostgreSQL and some other DBMSs; null-safe comparison syntax varies by product. Be mindful of triggers, auditing, `updated_at`, and event emission that may still need to fire even when business fields appear unchanged.

### 8.2. Indexes Increase Write Overhead

Every index may need updating when key columns or included columns change. For write-heavy workloads, excessive indexes increase log volume, page splits, I/O, and lock hold time. When analyzing MVCC overhead, inspect both tables and indexes; table bloat or version cleanup is not the sole factor.

## 9. Choosing Isolation Levels by Business Invariants

Do not choose an isolation level merely out of a desire to "avoid locks." List the invariants that must be protected and choose an appropriate mechanism.

| Requirement | Potentially suitable mechanism | What to verify |
|---|---|---|
| Read a list where changes between statements are acceptable | READ COMMITTED or statement-level snapshot | Results may differ across reads |
| Generate a consistent report inside one transaction | Transaction snapshot/REPEATABLE READ or SERIALIZABLE per engine | Snapshot hold time and cleanup cost |
| Deduct inventory if sufficient stock exists | Atomic conditional update or row locking | Prevent two orders from overselling stock |
| Ensure at least one staff member remains on duty | SERIALIZABLE, group/invariant lock, or redesigned data model | Snapshot isolation can allow write skew |
| Transfer funds between two accounts | Atomic transaction, deterministic lock order, and constraints | Prevent one-sided updates or lost updates |
| Scan stable data in a long batch | Appropriate snapshot/consistent read or key-based batching | Version storage size, undo retention, and restartability |

### 9.1. Use Atomic Updates Whenever Possible

Example of deducting inventory only when sufficient quantity remains:

```sql
UPDATE inventory
SET available_quantity = available_quantity - :requested
WHERE product_id = :product_id
  AND available_quantity >= :requested;
```

The application checks affected row count. If 1, the update succeeded; if 0, stock was insufficient or the product does not exist. The check and update occur in the same statement, avoiding the read-then-write pattern. If multiple products must be updated, manage lock ordering, roll back everything if one item is short, and retry appropriately on deadlocks.

### 9.2. Use Optimistic Concurrency When Appropriate

A table with a `version` column can detect whether data changed since it was read:

```sql
UPDATE documents
SET body = :new_body,
    version = version + 1,
    updated_at = CURRENT_TIMESTAMP
WHERE document_id = :id
  AND version = :expected_version;
```

If affected rows equal 0, the version changed or the row no longer exists. The application can reload, merge changes, or report a conflict. This is useful when conflicts are infrequent and you do not want to hold locks while users edit over long periods.

### 9.3. Use SERIALIZABLE or Range Locks for Multi-Row Invariants

If an invariant spans multiple rows, you may need serializable transactions, locking a representative parent/group row, appropriate constraints, or redesigning so the invariant maps to an atomic update on a single record. Under serializable isolation, be prepared to retry the entire transaction when the engine detects a conflict.

Locking a representative row simplifies coordination but creates a hot row. Measure contention levels and enforce lock ordering. Do not use `SELECT ... FOR UPDATE` on a wide dataset if only a narrow invariant needs protection.

## 10. Reducing Snapshot and Transaction Hold Times

High-impact operational practices usually start with lowering transaction age:

- Open a transaction right before the operations needing atomicity and commit immediately afterward.
- Do not wait on users, external APIs, message brokers, or slow tasks inside a transaction.
- Close cursors/streams and connections properly; roll back on error paths.
- Split large batches into restartable units with checkpoints and clear consistency semantics.
- For very long reports, consider read replicas, snapshot exports, or analytical stores rather than holding long snapshots on the primary.
- Monitor and remediate `idle in transaction` sessions per policy.
- Avoid unnecessarily long read transactions just to paginate UI results; materialize results or use keyset pagination.

Batch splitting shortens snapshot and lock durations, though each batch may observe a different snapshot. If the entire report must reflect one exact point in time, independent batches can cause cross-section inconsistencies. Choose among unified snapshots, exported snapshots, staging tables, or accepting per-batch data drift.

## 11. Measuring and Diagnosing MVCC Overhead

When seeing storage growth, slower queries, or lagging cleanup, collect data across four layers:

1. **Transactions:** transaction age, session state, isolation level, oldest snapshot, idle transactions.
2. **DML:** rows inserted/updated/deleted, version generation rate, heavily updated tables/indexes.
3. **Cleanup:** whether vacuum/purge/version cleanup/undo retention keeps up or is blocked by old snapshots.
4. **Resources:** version/undo/tempdb size, WAL/redo volume, I/O latency, CPU, cache hit rate, and wait events.

### 11.1. PostgreSQL

Key observation points:

- `pg_stat_activity.xact_start`, `state`, and `wait_event` to locate long transactions or idle in transaction sessions.
- `pg_stat_user_tables.n_dead_tup`, `last_autovacuum`, and vacuum counters to track dead tuples and cleanup activity.
- `pg_stat_database` and `pg_stat_wal` (depending on version) to track read/write and WAL activity.
- `pg_stat_progress_vacuum` to inspect active vacuum progress.
- Replication slots and `xmin`/`catalog_xmin` if a slot pins old versions.

Do not mechanically lower `autovacuum_vacuum_scale_factor` or thresholds everywhere. For high-churn tables, per-table tuning may be needed. First measure dead tuple generation rate, oldest snapshot duration, I/O capacity, and vacuum schedules.

### 11.2. MySQL/InnoDB

Monitor:

- Long transactions in `information_schema.innodb_trx`.
- `SHOW ENGINE INNODB STATUS` for transactions, lock waits, deadlocks, and history list length.
- InnoDB undo/purge metrics, undo tablespace size, and transaction history by version.
- Performance Schema to identify statements and wait events with high wait times.

If history list length keeps rising, inspect transactions holding old read views, DML rate, and purge throughput. Do not merely expand undo tablespaces when the cause is an unclosed transaction; extra space only delays the incident without fixing the root cause.

### 11.3. SQL Server

Monitor:

- `sys.dm_tran_active_snapshot_database_transactions` to inspect transactions holding snapshots.
- `sys.dm_db_version_store_space_usage` for version store usage per database.
- `tempdb` file usage and tempdb-related waits.
- ADR/PVS metrics when Accelerated Database Recovery is enabled on the database.
- Query Store, wait statistics, and transaction log usage to correlate versioning costs with workloads.

If `tempdb` grows rapidly, identify which database and transaction are pinning versions, and inspect RCSI/SNAPSHOT usage, long transactions, and ADR. Adding `tempdb` files may be needed for capacity, but does not replace releasing long-lived version-pinning transactions.

### 11.4. Oracle Database

Monitor:

- `v$transaction` and `v$session` to find long transactions and used undo blocks/records.
- `v$undostat` to view undo generation, query lengths, and snapshot too old counts.
- Undo tablespace usage, retention settings, and space alerts.
- SQL Monitor/AWR/ASH if licensed and configured to pinpoint queries holding old snapshots.

When encountering `ORA-01555`, examine query duration, undo generation, retention, and undo overwrite rate. Raising undo retention or space can help, provided you assess available disk and concurrent transactions.

## 12. Benchmarking Isolation Levels and MVCC

A meaningful benchmark must simulate both reads and writes. Running a standalone read query on static data cannot reveal versioning overhead under continuous update load.

### 12.1. Building a Test Workload

Include representative activity groups:

- Readers executing snapshot queries, including single-row lookups and long scans/reports.
- Writers updating overlapping row sets and disjoint row sets.
- Transactions performing locking reads or multi-row updates.
- Short transactions alongside long transactions to observe snapshot pinning effects.
- Batch inserts/updates/deletes at near-production rates.

Run across multiple concurrency levels (e.g., low, medium, and high) while keeping data volume and distribution comparable. Never rely on a single concurrency level to finalize production configuration.

### 12.2. Metrics to Record

| Category | Metrics |
|---|---|
| Transaction performance | Throughput, p50/p95/p99 latency, commit latency, timeouts |
| Contention | Lock waits, deadlocks, serialization/update conflicts, retry rate |
| MVCC | Transaction/snapshot age, version count or undo history, cleanup lag |
| Storage | Table/index bloat, version store, undo tablespace, tempdb usage |
| Logging | WAL/redo/transaction log bytes, log flush latency |
| Resources | CPU, memory, IOPS, read/write latency, cache hit rate |
| Correctness | Lost updates, write skew, inconsistent reads, invariant violations |

### 12.3. Comparing Configurations

Test isolation levels and row versioning in an isolated environment. Compare not just latency, but also errors, retries, and correctness. A configuration with lower p95 that allows invariant violations is not an improvement.

Keep dataset, query mix, worker count, warm/cold cache state, and test duration consistent. Run long enough to observe cleanup behavior; a benchmark lasting only a few seconds can end before version store bloat or purge backlogs surface.

## 13. Example Investigation: Long Transaction Increasing Version Overhead

A reporting service opens a `REPEATABLE READ` transaction, reads a large dataset, then calls an external service for metadata and waits several minutes before committing. Meanwhile, transactional workloads continue updating many rows.

Possible symptoms:

- PostgreSQL shows rising dead tuples and autovacuum struggling to reclaim versions.
- MySQL/InnoDB shows climbing history list length with purge falling behind.
- SQL Server shows growing version store/`tempdb` usage due to active snapshot transactions.
- Oracle shows higher undo demand and long queries risking `ORA-01555` if undo is reused.

Investigation and remediation steps:

1. Identify when the transaction started, which session holds the snapshot, and what work is waiting.
2. Verify whether it genuinely needs a single snapshot spanning the external service call.
3. Move the network call outside the transaction if atomicity with database data is unnecessary.
4. If the report needs a consistent snapshot, read and materialize the required data in a short transaction or use an appropriate snapshot/export mechanism.
5. If batching is viable, define cross-batch consistency semantics and restart checkpoints.
6. Re-measure transaction age, cleanup lag, version/undo/`tempdb` size, I/O, and write workload latency.

The expected outcome is shorter transactions, unblocked cleanup, and stable version storage usage. Do not verify only that the reporting query runs faster; observe over a sufficiently long window while write workloads continue.

## 14. Common Mistakes

- **Assuming MVCC eliminates all locks:** writers, locking reads, constraints, and DDL can still wait on locks.
- **Assuming identical isolation names have identical semantics:** snapshot and phantom handling vary across engines.
- **Using READ UNCOMMITTED to cure blocking:** can expose uncommitted data or make no difference on engines that do not support dirty reads.
- **Assuming REPEATABLE READ prevents all write skew:** snapshot isolation alone does not protect every multi-row invariant.
- **Keeping transactions open during API calls:** prolongs snapshots, locks, and version lifecycles.
- **Monitoring only query duration:** idle transactions can still pin snapshots for a long time.
- **Only expanding undo/tempdb capacity:** fails to resolve pinned transactions or blocked cleanup.
- **Running VACUUM FULL/rebuild as a first step:** can lock heavily or generate massive load without fixing why versions were retained.
- **Unbounded retries on every error:** can amplify load and duplicate side effects.
- **Read-only benchmarks:** miss version generation, purge, log volume, and write conflicts.
- **Batch splitting without defining snapshot behavior:** batches may read inconsistent points in time.
- **Ignoring version store/undo in capacity planning:** update-heavy workloads can cause storage spikes.

## 15. Isolation Selection and MVCC Operations Checklist

- [ ] Documented business invariants and anomalies that must be prevented.
- [ ] Verified actual isolation level semantics on the exact target engine/version.
- [ ] Distinguished consistent reads from locking reads.
- [ ] Applied atomic updates or optimistic concurrency where appropriate.
- [ ] Identified cases requiring row/range locks or SERIALIZABLE isolation.
- [ ] Implemented bounded retries for deadlocks, serialization failures, and update conflicts.
- [ ] Kept transactions short and avoided network/user waits inside open transactions.
- [ ] Monitored transaction age, idle-in-transaction sessions, and oldest snapshots.
- [ ] Monitored vacuum/purge/version store/undo and log volume appropriate to the engine.
- [ ] Measured DML rate, version generation, cleanup lag, and I/O.
- [ ] Benchmarked concurrent read/write workloads on representative data.
- [ ] Tested for lost updates, phantoms, write skew, and critical invariants.
- [ ] Defined batch-splitting rules that preserve required data semantics.
- [ ] Established dashboards/alerts for lock waits, deadlocks, version growth, and long transactions.

Isolation levels define which concurrent states a transaction is permitted to observe; MVCC provides appropriate versions for reads without forcing every reader to wait on writers. That mechanism still carries version storage, log, undo, and cleanup costs, especially when transactions hold snapshots long. By choosing isolation based on invariants, keeping transactions short, monitoring version lifecycles, and benchmarking mixed read/write loads together, a system can maintain correctness while keeping contention and operational overhead under control.

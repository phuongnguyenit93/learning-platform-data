# Old Version Reclamation and the Impact of Long-Running Transactions

MVCC (Multi-Version Concurrency Control) allows multiple transactions to operate on the same data by retaining multiple versions of a row. When a transaction updates or deletes a row, the database management system (DBMS) can create a new version and retain the old version so transactions reading against an appropriate snapshot still see consistent data.

Old versions cannot be kept forever. The DBMS needs a mechanism to determine when they are no longer needed and reclaim them to reuse memory or storage space. In PostgreSQL, this work is primarily performed by `VACUUM` and autovacuum; MySQL's InnoDB uses purge to clean up undo history; SQL Server and Oracle have their own row version or undo management mechanisms.

A long-running transaction can hold onto an old snapshot for an extended period. When that happens, versions replaced or deleted by other transactions may still be needed by the reading transaction. The garbage collector must retain those versions, causing cleanup queues to accumulate. Consequences can include bloated tables and indexes, growing undo or version stores, slower queries, I/O pressure, and in some systems, the risk of running out of space.

## 1. Why Must MVCC Retain Multiple Versions?

With traditional read locks, a read operation may have to wait for a write operation holding a conflicting lock. MVCC resolves many concurrent read cases by letting a query read a version matching its snapshot.

Suppose the `Product(7)` row has `price = 100`:

1. T1 starts reading and gets a snapshot seeing the value 100.
2. T2 updates the price to 120 and commits.
3. T3 starts after T2 commits and therefore sees the value 120.
4. T1 still needs to read against its older snapshot, so it must see the version with value 100.

If the DBMS immediately deleted version 100 after T2 committed, T1 could not return a consistent result matching its initial snapshot. Thus, the DBMS retains versions needed by active snapshots.

```text
Time ----------------------------------------------------------------->

T1:  begins snapshot S1 ----------------------------- reads old version
T2:                updates 100 -> 120 -- COMMIT
T3:                                      snapshot S2 -- reads new version

Data versions:
  V1: price=100  [needed for snapshot S1]
  V2: price=120  [created by T2, visible in snapshot S2]
```

This is the general idea of MVCC. How versions are stored and how visible versions are determined depend on the DBMS and isolation level. Not every system stores versions in the same structure or uses the same terminology.

## 2. Snapshots and Version Visibility Rules

A snapshot describes the transaction state that a query is permitted to observe. When the DBMS evaluates a version, it checks the creation time, deletion or replacement time, and commit status of the involved transactions.

An old snapshot may see a version that a newer snapshot no longer sees. Conversely, a newer snapshot normally sees newly committed versions and skips superseded versions.

General example:

| Version | Creation Time | Replacement Time | Old Snapshot S1 | New Snapshot S2 |
|---|---|---|---|---|
| V1: `price=100` | Before S1 | T2 updates | Visible | No longer visible |
| V2: `price=120` | T2 updates | Not yet replaced | Not visible if T2 occurred after S1 | Visible after T2 commits |

In practice, the DBMS does not rely solely on a simple timestamp. It needs to know which transactions have committed, which snapshots can still be used, and which isolation rules apply. A transaction at Repeatable Read or Snapshot Isolation typically keeps the same snapshot across multiple statements; at Read Committed, many systems create a new snapshot for each statement.

This explains why a statement's execution time and a snapshot's lifetime can differ. A very fast query inside a long-open transaction at a snapshot-retaining isolation level can continue blocking old version reclamation after the statement finishes.

## 3. When Are Old Versions Reclaimed?

A version can only be reclaimed when no snapshot or mechanism needs it anymore for consistent reads or recovery. The DBMS must determine a **horizon** (safe boundary) for cleanup: versions older than this boundary may no longer be needed, while newer versions may still have to be retained.

The general process includes:

1. A write transaction creates a new version or marks an old version as deleted/replaced.
2. The DBMS retains old versions while snapshots might still need them.
3. As relevant snapshots end or advance, the reclamation horizon can move forward.
4. The collector inspects versions that are no longer visible.
5. Unneeded versions are removed, marked reusable, or freed from storage per the DBMS mechanism.

A superseded version cannot automatically be deleted immediately after commit. Committing confirms the write transaction's changes; it does not mean all older read transactions have finished.

### 3.1. Pinned Horizon

If a transaction holds an old snapshot, the cleanup horizon can be pinned. Versions created or replaced after that snapshot milestone may not be reclaimable yet, even though many newer transactions have completed.

```text
Time ----------------------------------------------------------------->

T1: BEGIN / takes old snapshot ---------------------------- COMMIT
T2:      UPDATE R1 -> R2 -- COMMIT
T3:                   UPDATE R2 -> R3 -- COMMIT
T4:                                UPDATE R3 -> R4 -- COMMIT

T1's snapshot may still need version R1.
Intermediate versions R2, R3 may also have to be kept
for other active snapshots.
```

Once T1 ends, the horizon can advance and allow the collector to process more dead versions. If another transaction or mechanism holds an even older snapshot, reclamation can still be delayed.

## 4. Old Version Reclamation in PostgreSQL

PostgreSQL implements MVCC using tuples in the heap. A tuple normally carries transaction metadata such as `xmin` (the transaction ID that created the tuple) and `xmax` (the transaction ID that deleted or replaced the tuple, if any). When a row is updated, PostgreSQL typically creates a new tuple and marks the old tuple as superseded; multiple versions can coexist in the heap until it is safe to clean them up.

`VACUUM` scans a table to identify tuples no longer needed according to the visibility horizon. Dead tuples can be removed from visible structures and their space marked for reuse within the relation itself. Autovacuum automatically schedules vacuum and analyze based on thresholds, statistics, and operational conditions.

Example:

```sql
UPDATE Product
SET price = 120
WHERE product_id = 7;
```

At a high level, PostgreSQL creates a tuple holding the new value, and the old tuple becomes a cleanup candidate when no snapshot needs it anymore. If an older transaction still holds a matching snapshot, `VACUUM` cannot safely remove that tuple.

### 4.1. VACUUM and Returning Space to the Operating System

Standard `VACUUM` primarily makes dead tuple space reusable by write operations within the same table or relation. It does not necessarily shrink the file size on disk immediately.

Distinguish three concepts:

- **Tuple cleaned up:** the dead version is removed from the maintained dataset.
- **Space reused:** free space inside the relation can hold new tuples.
- **Space returned to the OS:** the physical file shrinks in size. This has its own conditions; standard `VACUUM` typically does not shrink the whole file.

`VACUUM FULL` can rewrite the table to shrink files and return disk space, but it requires strong locks during execution and generates additional I/O and temporary space usage. It is not a routine fix for a transaction pinning the horizon. If a version is still needed, rewriting the table cannot simply delete it without breaking consistency.

### 4.2. Autovacuum Cannot Bypass an Old Snapshot

Autovacuum can run repeatedly and still be unable to clean tuples retained by a transaction or other mechanism holding the horizon. Only when the pinning cause is released can subsequent vacuum runs reclaim that backlog of dead tuples.

Therefore, merely increasing autovacuum frequency does not solve a transaction holding a snapshot too long. You must locate and resolve the source pinning the horizon, while ensuring vacuum has enough resources to keep up with updates and deletes.

## 5. How Do Long-Running Transactions Retain Versions?

A long-running transaction can slow down reclamation if it holds an old snapshot. Common scenarios include:

- An application opens a transaction, runs a read statement, and waits for user input before committing.
- A transaction performs extensive work outside the database between statements.
- A reporting query runs for a very long time and holds a snapshot throughout its read phase.
- A transaction at Repeatable Read or Serializable keeps a snapshot across multiple statements without ending.
- A session is left forgotten in the `idle in transaction` state after executing a statement that acquired a snapshot.

Example of a transaction left open too long:

```sql
BEGIN;

SELECT *
FROM Product
WHERE category_id = 12;

-- Application keeps the transaction open while processing results,
-- calling other services, or waiting for the user.

-- COMMIT is delayed for a very long time.
```

During that time, updates in other sessions can still commit. However, if the first transaction's snapshot still needs the old tuples, PostgreSQL must retain them. Many other transactions can generate additional dead tuples while autovacuum cannot advance past the pinned horizon.

### 5.1. Transaction Age and Snapshot Age Are Not Completely Identical

A long-open transaction is a signal worth investigating, but the time from `BEGIN` to now is not always identical to how long a snapshot has been held. How snapshots are taken depends on the isolation level, statements executed, and DBMS. For example, in PostgreSQL under Read Committed, each statement normally gets its own snapshot; an `idle in transaction` session does not necessarily pin the same type of snapshot as a Repeatable Read transaction that has already executed a query.

Therefore, when diagnosing PostgreSQL, inspect `backend_xmin`, `xact_start`, session state, and isolation level rather than sorting solely by `BEGIN` time. Other mechanisms like replication slots can also hold back the horizon even when no user session has an active read transaction.

## 6. Impacts of Long-Running Transactions

### 6.1. Table Bloat and Index Bloat

When dead tuples cannot be cleaned up, the table keeps holding many versions no longer visible to new snapshots. Data pages may contain fewer useful tuples, forcing the DBMS to read more pages to find needed data. Indexes may also retain entries pointing to uncollected tuples, depending on index type and vacuum mechanics.

Common consequences:

- Relations and indexes grow in size.
- Caches hold less useful data because more pages must be kept in memory.
- Sequential scans or index scans may have to process more pages and dead entries.
- Backups, restores, replication, and maintenance operations can take more space or time.
- Write operations need extra I/O to allocate tuples and manage pages.

This phenomenon is commonly called **bloat**. Not all large table sizes are bloat: a table can grow legitimately because live data genuinely increases. Compare live tuple counts, dead tuple counts, growth history, and relation sizes before drawing conclusions.

### 6.2. Autovacuum Works Hard Without Making Progress

Autovacuum may repeatedly scan tables with many dead tuples, yet an old horizon prevents it from removing those tuples. Repeated scans consume CPU and I/O and increase resource contention. Only after the horizon-holding transaction ends can vacuum collect the backlog.

A long-running transaction does not necessarily halt autovacuum completely. Vacuum can still process safe data ranges and other tasks. The problem is that tuples behind the safe boundary cannot be removed.

### 6.3. Storage Pressure and Transaction ID Wraparound Risk

PostgreSQL uses transaction IDs from a finite space and must freeze sufficiently old tuples to prevent misinterpreting visibility when transaction IDs wrap around. An overly old horizon can prevent vacuum freeze from advancing.

If the situation persists, the database's transaction ID age can approach protective thresholds. PostgreSQL has high-priority anti-wraparound autovacuum and can refuse certain write operations when risk becomes too great. This is an operational risk far more severe than simple table growth.

Do not wait for wraparound warnings before handling long-lived transactions. Monitor `datfrozenxid` age, transactions holding `xmin`, and vacuum activity regularly.

### 6.4. Impact on WAL and Replication

In PostgreSQL, a snapshot-holding transaction can delay vacuum via `xmin`. A replication slot can hold `xmin` or `catalog_xmin` to protect data needed for replicas or logical decoding; a slot can also retain WAL via its restart LSN position. These are related but distinct mechanisms.

A long-running read transaction does not automatically mean WAL will be retained indefinitely. WAL retention is normally tied to replication slots, archiving, lagging replicas, or checkpoint configuration. When investigating disk space growth, determine whether it is heap/index bloat, retained WAL, or both.

### 6.5. Increased Blocking and Reduced Maintainability

MVCC usually lets readers and writers block each other less, yet long-running transactions can still hold standard locks. For example, a transaction can hold a table lock or row lock after a write statement; certain DDL operations require stronger locks and must wait for old transactions to finish.

Thus, a long-lived session can simultaneously cause two issues: holding a snapshot that slows version reclamation, and holding locks that block other operations. These are two separate impact paths; check both the snapshot horizon and the lock graph.

## 7. Mechanisms Holding Old Versions Beyond Application Transactions

When investigating why old versions are not being reclaimed, do not look only for user transactions. Several internal mechanisms also require historical versions.

### 7.1. Replication Slots and Logical Decoding in PostgreSQL

A replication slot retains state needed so a replica or logical decoding consumer does not miss data. A slot can hold `xmin` or `catalog_xmin`, preventing vacuum from reclaiming certain old tuples. If a consumer stops for a long time, the slot does not advance and WAL can accumulate.

Inspecting a slot requires checking `active`, `restart_lsn`, `xmin`, `catalog_xmin`, and the amount of WAL retained. Do not drop a slot just to free disk space without verifying whether a replica or consumer still depends on it; dropping a slot can break the ability to resume synchronization from the old position.

### 7.2. Prepared Transactions

A prepared transaction in a two-phase commit workflow can hold locks and transaction state until `COMMIT PREPARED` or `ROLLBACK PREPARED` is issued. A forgotten prepared transaction can continue causing blocking and affect the horizon depending on state, DBMS, and associated snapshots.

### 7.3. Replicas and Synchronized Snapshots

Certain replication or standby feedback mechanisms can require the primary to retain old tuples so replicas running snapshot queries do not hit conflicts with vacuum. Check hot standby feedback settings, replication lag, and slot info when the primary cannot advance its horizon.

## 8. How PostgreSQL Surfaces the Issue in Practice

The following queries are examples for observing PostgreSQL. Column names and query availability can vary by version; consult documentation for your running version and account monitoring privileges.

### 8.1. Finding Long Transactions and Sessions Idle in Transaction

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    query_start,
    backend_xmin,
    wait_event_type,
    wait_event,
    query
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Fields to watch:

- `xact_start`: when the current transaction started.
- `state`: for example, `active` or `idle in transaction`.
- `backend_xmin`: the xmin held by the backend, if any; this is a key clue about the horizon.
- `wait_event_type` and `wait_event`: indicate which event the session is waiting on.
- `query`: the most recent or currently running statement, depending on state.

Do not draw conclusions from a single row with an old `xact_start`. Determine whether that transaction holds an old snapshot or critical locks, which application owns the session, and whether it can be safely terminated.

### 8.2. Checking Dead Tuple Counts and Vacuum History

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
ORDER BY n_dead_tup DESC;
```

`n_dead_tup` is an estimated statistic, not an exact live count at all times. Use it to identify tables worth investigating, then cross-reference relation size, update/delete rate, vacuum progress, and horizon.

### 8.3. Checking Replication Slots

```sql
SELECT
    slot_name,
    slot_type,
    active,
    restart_lsn,
    xmin,
    catalog_xmin
FROM pg_replication_slots;
```

An inactive slot over a long period or one whose WAL position is not advancing should be investigated alongside its corresponding consumer. `xmin` and `catalog_xmin` can explain why vacuum must keep old tuples or catalog rows.

### 8.4. Monitoring Transaction ID Age

```sql
SELECT
    datname,
    age(datfrozenxid) AS xid_age
FROM pg_database
ORDER BY xid_age DESC;
```

Higher age values warrant closer attention to freezing progress and wraparound risk. Alert or action thresholds must be based on PostgreSQL version limits, configuration, and actual operational conditions.

## 9. How to Investigate Bloat Caused by Long-Running Transactions

When table size grows or autovacuum cannot clean dead tuples, you can follow this sequence:

1. **Identify abnormally growing relations.** Compare heap and index sizes, live/dead tuple counts, and update/delete rates.
2. **Check vacuum.** Inspect `last_autovacuum`, vacuum statistics, autovacuum logs, and any canceled or incomplete vacuums.
3. **Locate old snapshot horizons.** Inspect `pg_stat_activity`, especially long transactions, `idle in transaction`, and `backend_xmin`.
4. **Check other horizon-holding sources.** Check replication slots, standby feedback, prepared transactions, and active synchronization mechanisms.
5. **Identify the application root cause.** Look for transactions open too long, prolonged reporting queries, flows waiting on network I/O, or connection pools failing to return sessions cleanly.
6. **Safely release the snapshot-holding source.** Let the application commit/roll back the transaction properly or handle slots/replicas per operational procedures.
7. **Monitor vacuum catching up.** Verify whether the horizon advances, dead tuple counts drop, and autovacuum has enough resources.
8. **Consider rewrite/reindex only with evidence.** Ensure the cause retaining versions was resolved first, and estimate temporary space, locks, and maintenance window.

Killing a running transaction can lose application work or fail user requests. Before terminating a session, identify its owner, impact, and retryability. In particular, never drop a replication slot or resolve a prepared transaction without understanding what systems depend on it.

## 10. Application Design Practices to Avoid Long-Running Transactions

Effective practices generally start with the transaction lifecycle:

- Open a transaction right before the work that requires transactional consistency.
- Commit or roll back immediately once the data operations complete.
- Do not wait for users, make HTTP calls, send emails, or perform slow tasks while a transaction is open.
- For large reports, consider breaking up work, using read replicas, or choosing snapshot/reporting mechanisms suited to consistency needs.
- Set sensible transaction and statement timeouts; timeouts bound lifetime, though errors and rollbacks must still be handled properly.
- Monitor `idle in transaction` sessions, transaction age, and snapshot retention duration in production.
- Check connection pool behavior to ensure connections are returned cleanly after transactions end and do not carry unintended open transaction state.

It is not always possible to shorten a large transaction. A business process may require atomicity across many steps. In such cases, consider redesigning into smaller steps with durable state, business-level locks, or the saga pattern when appropriate. Split transactions only when business invariants can still be preserved and mid-process interruptions can be handled.

## 11. Reclamation Mechanisms in Other DBMSs

The general MVCC principle is that versions or undo information must persist long enough to serve active snapshots. However, not every DBMS has a `VACUUM` command.

| DBMS | Where Version Info Is Stored | Reclamation Mechanism and Impact of Old Snapshots |
|---|---|---|
| PostgreSQL | Version tuples in the heap; transaction metadata determines visibility. | `VACUUM`/autovacuum removes dead tuples past the visibility horizon. Old snapshots or slots can pin the horizon, causing bloat. |
| MySQL InnoDB | Old versions are reconstructed from the undo log and read views. | Purge cleans undo history once no read view needs it. Long-lived read views raise history list length and cause purge to fall behind. |
| SQL Server | Row version store, usually in `tempdb`; with Accelerated Database Recovery, a persistent version store in the user database. | Cleanup depends on versions still needed by transactions or features. Long snapshot transactions can cause the version store to grow. |
| Oracle | Undo segments store information needed for consistent reads and rollbacks. | Undo is reused according to undo management and retention rules. Queries needing overwritten undo can hit snapshot-too-old errors like `ORA-01555`. |

Operational details differ by product. For instance, PostgreSQL keeps dead tuples in the heap until vacuum processes them; InnoDB purges undo history; Oracle manages undo retention; SQL Server manages the row version store. Do not apply one DBMS's command names, thresholds, or metric interpretations directly to another.

### 11.1. MySQL InnoDB: Purge and History List

InnoDB stores undo information to reconstruct versions matching a read view. When an old transaction holds a read view, the purge thread cannot remove undo records that snapshot still needs. A growing `History list length` can signal that purge is falling behind or an old read view exists.

Long transactions under Repeatable Read deserve attention because a read view can persist across many statements. Monitor open transactions, history list length, and purge status; do not look for a `VACUUM` command in InnoDB because its reclamation mechanism differs from PostgreSQL.

### 11.2. SQL Server: Row Version Store

When row-versioning features like Read Committed Snapshot Isolation (RCSI) or Snapshot Isolation are enabled, SQL Server stores row versions in the version store. Long snapshot transactions can force cleanup to retain old versions longer. Depending on configuration, the version store may live in `tempdb` or the Persistent Version Store when using Accelerated Database Recovery.

When the version store grows, inspect long snapshot transactions, SQL Server version, ADR, `tempdb` space, and version store statistics. This is a version store management issue, not PostgreSQL-style heap bloat from dead tuples.

### 11.3. Oracle: Undo Retention and Consistent Reads

Oracle uses undo to reconstruct a consistent data image as of the query's point in time. If a long-running query needs an undo record whose undo space has already been reused, the query can encounter `ORA-01555: snapshot too old`. `UNDO_RETENTION`, undo tablespace size, and write workload all affect how long undo can be retained.

This error reflects insufficient undo information to satisfy a consistent read, unlike PostgreSQL accumulating dead tuples awaiting vacuum. Investigation must use Oracle's undo diagnostic tools.

## 12. Distinguishing Commonly Confused Symptoms

| Symptom | Possible Cause | What to Check |
|---|---|---|
| PostgreSQL table grows while live row count stays stable | Dead tuples accumulating; vacuum cannot pass horizon or cannot keep up | `n_dead_tup`, vacuum, `backend_xmin`, slots, and heap/index sizes |
| PostgreSQL WAL grows rapidly | Replication slot retaining WAL, slow replica/archive, or checkpoint/WAL workload | `restart_lsn`, WAL lag, archiving, and retention settings |
| InnoDB history list length increases | Purge falling behind, old read view, or heavy update workload | Open transactions, read views, purge state, and write rate |
| SQL Server version store grows | Long snapshot transactions or cleanup falling behind | Snapshot transactions, version store, `tempdb`, or PVS |
| Oracle reports snapshot too old | Undo needed for consistent read is no longer available | Undo retention, undo tablespace, query duration, and write load |
| DDL or write operations are blocked | Transaction holding locks or waiting on conflicting locks | Lock/wait graph, transaction age, and lock-holding statements |

A system can experience multiple symptoms at once, yet they do not necessarily share the same cause. For example, PostgreSQL heap bloat and WAL retention both increase disk usage, yet require two different remediation approaches.

## 13. Progression Example: How an Old Snapshot Delays Vacuum

Suppose the `orders` table has one million rows. T1 opens a transaction at Repeatable Read and reads data. The application then leaves the transaction open to process a report. While T1 stays alive, transactions T2, T3, and T4 update or delete many rows in the table and commit.

```text
T1: BEGIN; SELECT ...; ------------------------------ COMMIT
             snapshot S1 held open for a long time

T2:          UPDATE many rows; COMMIT
T3:                 UPDATE/DELETE; COMMIT
T4:                          UPDATE/DELETE; COMMIT

VACUUM:     scans table --- hits tuples still needed for S1 --- cannot remove
```

The write transactions have committed, yet T1's snapshot S1 might still need pre-update versions. Vacuum must keep those tuples. If autovacuum continues running while T1 never finishes, dead tuples can accumulate and the relation grows in size.

When the application finishes and T1 commits, snapshot S1 is released. The horizon can advance; subsequent vacuum runs can clean the now-safe tuples. Space can then be reused within the table. Physical files do not necessarily shrink immediately, so relation size may remain large even after dead tuple counts drop.

If during the same period a replication slot also holds an old `xmin`, ending T1 alone is not enough for the horizon to advance past the slot's boundary. Therefore, investigations must find all horizon-holding sources.

## 14. Key Takeaways

- MVCC retains multiple versions so different snapshots can read the appropriate data state.
- Old versions are only reclaimed when no snapshot or mechanism needs them anymore.
- Long-running transactions can hold old snapshots, pin the visibility horizon, and prevent vacuum or purge from cleaning history.
- In PostgreSQL, `VACUUM`/autovacuum cleans dead tuples when safe; standard vacuum mainly makes space reusable inside the relation, without necessarily returning file space to the OS.
- Accumulating dead tuples can cause table/index bloat, increased I/O, cache pressure, and transaction ID wraparound risk if the horizon is held too long.
- Replication slots, standby feedback, and prepared transactions can also affect reclamation; application transactions are not the only thing retaining old versions.
- DBMSs use different mechanisms: PostgreSQL vacuums tuples, InnoDB purges undo, SQL Server cleans up the version store, and Oracle manages undo retention.
- When investigating, distinguish snapshot age, transaction age, lock duration, heap bloat, and WAL/version-store retention.
- Designing short transactions, avoiding external waits inside transactions, and monitoring long-lived sessions help reduce the risk of old version buildup.

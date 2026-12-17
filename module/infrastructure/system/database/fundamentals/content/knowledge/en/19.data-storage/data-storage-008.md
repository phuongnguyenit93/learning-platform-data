# Logical Deletion Inside the DBMS, Old Versions, and Space Reclamation

When an application deletes a course enrollment, users often assume the row vanishes immediately from disk. Inside a database management system, however, **removing a row from query results**, **cleaning up old row versions**, and **returning disk space to the operating system** are three separate actions that can occur at different times.

This distinction is especially clear in DBMSs using **MVCC (Multi-Version Concurrency Control)**. When a transaction updates or deletes a row, the DBMS may retain the old version so other transactions reading from earlier snapshots still see consistent data. Only after no transaction needs that version can cleanup reclaim it. Reclaimed space is typically reused internally inside the table or data file before any space can be returned to the operating system.

This lesson belongs to the **Data Storage** chapter of the `DATABASE_FUNDAMENTALS` module. It uses PostgreSQL as the primary example while comparing implementations in InnoDB, SQL Server, Oracle, and LSM-based storage engines. The goal is to understand data lifecycles after deletion and select appropriate maintenance operations.

After this lesson, you will be able to:

- Distinguish application-level logical deletion from deleting a row inside DBMS storage.
- Explain why `DELETE` or `UPDATE` can create old versions that are not reclaimed immediately.
- Describe the roles of MVCC, snapshots, `VACUUM`, and autovacuum in PostgreSQL.
- Distinguish space marked reusable internally from space returned to the operating system.
- Choose among `DELETE`, `TRUNCATE`, `DROP`, soft deletes, and maintenance operations.
- Identify long-running transactions, replication slots, and other factors that delay cleanup of old versions.
- Monitor dead tuples, table/index sizes, and vacuum progress.
- Understand at a high level how InnoDB, SQL Server, Oracle, and LSM systems clean up deleted data.

## 1. Three Different Meanings of “Deleting Data”

Saying “data was deleted” can refer to three distinct states:

1. **No longer visible in business semantics:** the application marks the record as deleted, e.g., setting a `deleted_at` column.
2. **No longer visible to new queries:** the DBMS has committed a `DELETE` or a newer version making the old row invalid for new snapshots.
3. **No longer occupying physical disk space:** the storage engine has cleaned up old versions, reused pages, or rewritten files to return space to the operating system.

These three states do not necessarily happen simultaneously.

| Concept | What Changes? | Definitely Returns Space to OS? |
| --- | --- | --- |
| Soft delete | Business status of the row changes; row still exists. | No. |
| `DELETE` in DBMS | Row becomes invisible to eligible snapshots once committed. | Not immediately. |
| Cleaning old versions | Versions no longer needed for reads are removed or marked reusable. | Usually not yet. |
| Reusing free pages | DBMS uses free space for new rows or index entries. | Does not return space to OS. |
| Rewriting/compacting files | Data is reorganized to reduce file size. | Possibly, depending on DBMS and operation. |

**Core takeaway:** data disappearing from `SELECT` query results does not mean its corresponding bytes have been erased from the data file.

## 2. Running Example: Course Enrollments Table

Suppose a system has the table:

```sql
CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    student_id BIGINT NOT NULL,
    course_code VARCHAR(20) NOT NULL,
    status VARCHAR(12) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

An enrollment can be inserted, have its status changed, or be deleted. In this example, `enrollment_id` is the unique identifier and `status` represents business status.

Insert data:

```sql
INSERT INTO enrollments (student_id, course_code, status)
VALUES
    (101, 'SQL101', 'active'),
    (102, 'SQL101', 'active'),
    (103, 'DB201', 'cancelled');
```

Query:

```sql
SELECT enrollment_id, student_id, course_code, status
FROM enrollments
ORDER BY enrollment_id;
```

Currently there are three rows. When deleting enrollment 2 (student 102):

```sql
DELETE FROM enrollments
WHERE enrollment_id = 2;
```

A new query after the delete commits will no longer see that enrollment. However, the storage engine may retain the old version in the file to serve active snapshots or await cleanup.

## 3. Application-Level Logical Deletion (Soft Delete)

Some applications avoid immediate row deletion by adding a marker column:

```sql
ALTER TABLE enrollments
ADD COLUMN deleted_at TIMESTAMPTZ;
```

When “deleting” an enrollment:

```sql
UPDATE enrollments
SET deleted_at = CURRENT_TIMESTAMP
WHERE enrollment_id = 2;
```

Application convention:

- `deleted_at IS NULL`: active record.
- `deleted_at IS NOT NULL`: logically deleted record.

Regular queries must filter:

```sql
SELECT enrollment_id, student_id, course_code, status
FROM enrollments
WHERE deleted_at IS NULL;
```

This is a **soft delete**. The row remains a completely valid row in the table. It still consumes disk space, can still be read by queries omitting the `deleted_at` filter, and standard indexes still store keys for it.

### Benefits and Trade-offs

Common benefits:

- Enables restoring records deleted by mistake.
- Preserves business audit trails or history.
- Can support retention requirements.
- Reduces immediate risk of losing referenced data needed for investigations.

Trade-offs:

- Every business query must account for deleted state.
- Unique constraints can block creating a new record with the same values if the soft-deleted row still satisfies the constraint.
- Reports, APIs, and background jobs may accidentally include deleted rows.
- Marked rows continue consuming storage and require a separate archival/purge policy.

Soft delete is a **business convention**, not an MVCC version-cleanup mechanism. Updating `deleted_at` in PostgreSQL still creates a new row version, leaving the old version to be vacuumed later.

## 4. Unique Constraints with Soft Deletes

Suppose each student may hold only one active enrollment for a given course. If you place a standard unique constraint on `(student_id, course_code)`, a soft-deleted row would block inserting a new enrollment for that pair.

In PostgreSQL, you can use a **partial unique index** targeting only rows not logically deleted:

```sql
CREATE UNIQUE INDEX uq_active_enrollment
ON enrollments (student_id, course_code)
WHERE deleted_at IS NULL;
```

Then rows with `deleted_at IS NOT NULL` do not participate in this index's uniqueness check.

Design should follow business requirements:

- If history must be kept while allowing only one active enrollment, a partial unique index can fit well.
- If every enrollment, including deleted ones, must have a globally unique code forever, use another key or a separate history table.
- If deleted records might be restored, restoring one could conflict with a newer active enrollment; the application must define conflict resolution.

**Soft deletes do not automatically solve data integrity.** Keys, indexes, foreign keys, and restoration policies still require explicit design.

## 5. `DELETE` in an MVCC DBMS Does Not Erase Bytes Immediately

In PostgreSQL, table data is stored as row versions. MVCC allows transactions to read a consistent snapshot without blocking all concurrent writes.

When running:

```sql
DELETE FROM enrollments
WHERE enrollment_id = 2;
```

PostgreSQL marks the old row version as no longer valid for snapshots starting after the delete commits. The old version may still be required by transactions that started earlier.

In other words:

- The row disappears from the view of new transactions after commit.
- The old version can remain in the heap (the row storage file).
- Only once no snapshot needs that version can `VACUUM` reclaim it.
- Reclaimed space is typically reused internally by the DBMS.

This is part of how PostgreSQL provides **consistent reads** and concurrent transaction support.

## 6. MVCC and Old Row Versions

In PostgreSQL, a physical row carries version-management fields such as the transaction ID that created the row and the transaction ID that ended its validity. Internal field names commonly discussed are `xmin` and `xmax`.

Conceptually:

```text
Before UPDATE:
  Version V1: status = 'active'

After UPDATE:
  Version V1: no longer valid for new snapshots
  Version V2: status = 'completed'

After old snapshots finish and VACUUM cleans up:
  V1 can be removed / space reused
  V2 remains the current version
```

`xmin`/`xmax` are PostgreSQL implementation details; never treat them as business columns or assume raw values are timestamps.

### Why Keep Old Versions?

Suppose:

1. Transaction A starts and reads a row under an older snapshot.
2. Transaction B updates the row and commits.
3. Transaction A continues reading using its original snapshot.

A must see the version matching its snapshot, even though B already wrote a newer version. Therefore, the DBMS cannot arbitrarily overwrite the old version in place when B updates.

For `DELETE`, the same rule applies: a deleted version may still need to be read by an older transaction.

## 7. `UPDATE` Also Creates Old Versions

A common misconception is that only `DELETE` leaves stale data. In PostgreSQL's MVCC, `UPDATE` typically creates a new row version and marks the previous version obsolete.

Example:

```sql
UPDATE enrollments
SET status = 'completed',
    updated_at = CURRENT_TIMESTAMP
WHERE enrollment_id = 1;
```

Logically, the application sees one modified row. At the storage layer, the DBMS may hold:

- The old version with `status = 'active'`.
- The new version with `status = 'completed'`.

The old version is only cleaned up once no snapshot needs it. Consequently, tables with heavy update traffic can accumulate substantial **dead tuples** even without a single `DELETE`.

Some updates in PostgreSQL can use **HOT (Heap-Only Tuple) updates** when conditions permit—such as when no indexed column is modified in a way that prevents HOT. HOT reduces creating new index entries, yet still does not make the old row version vanish immediately.

## 8. Old Snapshots and Conditions Permitting Version Cleanup

An old version is safe to reclaim only when no transaction or reader needs it.

Factors that can pin old versions:

- Long-running open transactions.
- `REPEATABLE READ` or `SERIALIZABLE` transactions holding old snapshots.
- Prepared transactions not yet committed or rolled back.
- Replication slots holding `xmin` or `catalog_xmin`.
- `hot_standby_feedback` in certain replication setups.
- Logical decoding mechanisms requiring old data to read changes.

A forgotten session stuck in `idle in transaction` can hold a snapshot far longer than intended, preventing `VACUUM` from reclaiming many stale versions.

**This is why deleting lots of data does not guarantee space is reclaimed immediately.** Before trying to run more aggressive vacuums, check whether a lingering snapshot or replication consumer is blocking cleanup.

## 9. What Is a Dead Tuple?

In PostgreSQL, a **dead tuple** is a row version no longer needed by any valid snapshot, or an obsolete version from a completed update/delete eligible for reclamation.

Not every old tuple is immediately a reclaimable dead tuple. A version may be obsolete to new transactions yet still required by an older active snapshot.

Distinguish:

| State | Meaning |
| --- | --- |
| Live version | Visible to eligible snapshots. |
| Old version still needed | Obsolete to new snapshots, yet older snapshots can still read it. |
| Reclaimable dead tuple | No valid snapshot still needs the version. |
| Reusable free space | DBMS has reclaimed/marked storage space to write new data. |

A table with high dead tuple counts may need vacuuming. However, statistics are estimates, and a heavy maintenance operation should not be triggered off one metric alone.

## 10. `VACUUM`: Cleaning Old Versions and Enabling Space Reuse

In PostgreSQL, `VACUUM` is an essential maintenance operation for reclaiming space occupied by dead row versions.

Basic command:

```sql
VACUUM enrollments;
```

Or vacuum and update planner statistics:

```sql
VACUUM (ANALYZE) enrollments;
```

At a high level, `VACUUM`:

- Identifies row versions no longer needed.
- Removes dead tuples or marks storage space as reusable.
- Cleans up corresponding index entries when needed.
- Updates visibility map and page free-space metadata.
- Helps prevent transaction IDs from approaching wraparound limits.

Regular `VACUUM` does not rewrite the entire table. It primarily lets the DBMS **reuse free space internally inside the relation** for new data.

### `VACUUM ANALYZE`

`ANALYZE` collects data statistics so the query optimizer can estimate row counts and choose plans. Thus:

- `VACUUM`: cleans old versions and manages space.
- `ANALYZE`: updates data distribution statistics.
- `VACUUM (ANALYZE)`: performs both.

After a large batch of deletes or updates, updating statistics helps the optimizer reflect the new distribution. However, `ANALYZE` does not compact data files.

## 11. Internal Reusable Space vs. Space Returned to the OS

This is the single most important operational distinction in PostgreSQL storage management.

Suppose a table occupies 10 GB. After deleting many rows and running `VACUUM`, you might see:

- Live rows drop sharply.
- Dead tuples drop.
- Many pages inside the table now contain free space.
- The table file on the filesystem still measures roughly 10 GB.

This does not mean `VACUUM` failed. The DBMS retains freed pages to **reuse for future `INSERT`/`UPDATE` operations**, avoiding repeated space requests to the OS.

### Three Levels of Reclamation

| Level | What Happens? | Example |
| --- | --- | --- |
| Version cleanup | Old versions are no longer retained. | `VACUUM` removes dead tuples. |
| Internal reuse | Free space holds new rows. | New `INSERT` fills reclaimed space. |
| Returning space to OS | Relation file physically shrinks. | Rewrite/compaction or truncating trailing empty pages. |

Regular `VACUUM` primarily handles the first two levels. Under specific conditions, PostgreSQL can truncate empty pages at the very end of a file back to the OS, requiring favorable layout and a brief lock. Empty gaps scattered in the middle of the file generally stay allocated for internal reuse.

**Never judge vacuum success purely by comparing file size before and after.** Check dead tuples, space reuse, and subsequent growth rates.

## 12. `VACUUM FULL`: Rewriting a Table to Compact Files

When physical file size must be reduced significantly, PostgreSQL provides:

```sql
VACUUM FULL enrollments;
```

`VACUUM FULL` rewrites the table into a compact copy, eliminating most scattered free space, and rebuilds associated indexes.

Trade-offs:

- Acquires an `ACCESS EXCLUSIVE` lock on the table while running, blocking both normal reads and writes.
- Requires extra temporary disk space to write the compacted copy.
- Can take a long time on large tables.
- Can severely impact application availability.
- Upon completion, file size shrinks and freed space returns to the filesystem.

Therefore, `VACUUM FULL` is **not** a “better vacuum” to run routinely. It is an intrusive rewrite operation needing a maintenance window and capacity planning.

### When to Consider It

- A massive amount of data was deleted and the space is not expected to be reused.
- The physical file is vastly oversized relative to live data.
- A sufficient maintenance window is available.
- Adequate temporary disk space and monitoring/recovery plans are in place.

If the table keeps growing and freed space will soon be reused, rewriting creates unnecessary locks, I/O, and downtime.

## 13. Autovacuum: Automatic Cleanup

PostgreSQL runs **autovacuum** to execute `VACUUM` and `ANALYZE` automatically once thresholds are reached.

Autovacuum typically involves:

- A launcher process identifying tables needing maintenance.
- Worker processes executing vacuum/analyze.
- Tracking modified row counts and dead tuples to trigger work.
- Cluster-wide settings that can be overridden per table.

The conceptual basic vacuum threshold formula is:

```text
threshold = vacuum_threshold
          + vacuum_scale_factor × estimated_live_rows
```

When updated/deleted rows exceed the threshold, autovacuum schedules vacuuming. Modern PostgreSQL versions also include insert thresholds and additional triggers; consult docs for your exact version.

### Why Autovacuum Matters

- Clears dead tuples before excessive bloat accumulates.
- Limits unnecessary growth in tables and indexes.
- Keeps optimizer statistics fresh.
- Prevents transaction ID wraparound failures.
- Reduces the need for disruptive rewrites during peak traffic.

Never disable autovacuum just to avoid a brief load spike without an alternative maintenance plan. On high-churn tables, **tune** parameters and monitor rather than turning cleanup off.

## 14. Why Might Autovacuum Fall Behind?

Common causes:

- Update/delete rates exceed worker throughput.
- Many large tables require vacuuming concurrently.
- Long-running transactions pin old snapshots.
- Replication slots retain `xmin` or WAL too long.
- Workers are throttled by cost delays or I/O limits.
- Default scale factors are poorly suited for very large tables.
- High-churn tables have many indexes needing cleanup.
- Autovacuum is disabled globally or per table.

On tables with millions or billions of rows, default scale factors can allow huge dead-tuple backlogs before triggering. Per-table storage parameters can be tuned based on measurement.

Illustrative configuration example:

```sql
ALTER TABLE enrollments
SET (
    autovacuum_vacuum_scale_factor = 0.02,
    autovacuum_vacuum_threshold = 1000,
    autovacuum_analyze_scale_factor = 0.02
);
```

These values are **not universal recommendations**. Tune based on write rate, table size, I/O headroom, storage capacity, maintenance windows, and PostgreSQL version.

## 15. Long Transactions and Replication Slots Can Pin Old Versions

Before forcing aggressive vacuums, find whatever is pinning old snapshots.

### Inspecting Open Transactions and Snapshots

```sql
SELECT
    pid,
    usename,
    state,
    xact_start,
    backend_xmin,
    age(backend_xmin) AS xmin_age,
    query
FROM pg_stat_activity
WHERE backend_xmin IS NOT NULL
ORDER BY xact_start NULLS LAST;
```

Watch for `idle in transaction` sessions, slow queries, or sessions holding an old `backend_xmin`. `age(backend_xmin)` highlights snapshot age relative to transaction IDs.

### Inspecting Replication Slots

```sql
SELECT
    slot_name,
    slot_type,
    active,
    xmin,
    catalog_xmin,
    restart_lsn
FROM pg_replication_slots;
```

An inactive or lagging replication slot can hold WAL; depending on slot type and settings, `xmin`/`catalog_xmin` can also block cleanup of old row versions.

### Remediation Steps

- Identify which application opens overly long transactions.
- Fix connection pooling or application logic to close transactions promptly.
- Monitor logical replication consumers and inactive slots.
- Never drop replication slots recklessly: doing so can break replication continuity or force re-seeding replicas.
- Check `hot_standby_feedback` if standby queries pin primary snapshots and delay vacuuming.
- Resolve orphaned prepared transactions.

**Never run `VACUUM FULL` to cure snapshot retention.** If older transactions still require those versions, eliminate the snapshot blocker first.

## 16. Both Tables and Indexes Can Accumulate Bloat

Deleting rows affects more than the heap (row storage). Indexes also contain entries pointing to older row versions.

In PostgreSQL, `VACUUM` removes dead index entries when safe. However, clearing entries does not always shrink index files significantly; B-tree structures can keep pages allocated for future inserts.

Monitoring sizes:

```sql
SELECT
    pg_size_pretty(pg_relation_size('enrollments')) AS table_size,
    pg_size_pretty(pg_indexes_size('enrollments')) AS indexes_size,
    pg_size_pretty(pg_total_relation_size('enrollments')) AS total_size;
```

Functions:

- `pg_relation_size`: size of the main relation fork, typically the table heap.
- `pg_indexes_size`: total size of indexes attached to the table.
- `pg_total_relation_size`: total size of the table and associated objects per function definition.

Looking solely at heap size while ignoring indexes can severely underestimate actual footprint.

### When Should Indexes Be Rebuilt?

If evidence shows an index is heavily bloated and failing to reuse space efficiently, consider `REINDEX` or `REINDEX CONCURRENTLY` depending on DBMS/version and availability requirements. Rebuilding indexes consumes I/O, CPU, and temporary disk; never run it blindly on a schedule without supporting metrics.

## 17. Monitoring Dead Tuples and Vacuum Progress in PostgreSQL

Statistics views help track table health:

```sql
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
```

`n_live_tup` and `n_dead_tup` are **statistical estimates**, not exact live counters at every instant. Evaluate alongside churn rate, table size, and autovacuum history.

Monitoring an active vacuum:

```sql
SELECT
    pid,
    relid::regclass AS relation,
    phase,
    heap_blks_total,
    heap_blks_scanned,
    heap_blks_vacuumed,
    index_vacuum_count
FROM pg_stat_progress_vacuum;
```

When investigating, ask:

- Are dead tuples rising steadily or just spiking briefly?
- Has autovacuum run recently?
- Is vacuuming blocked by an old snapshot?
- Are table and index sizes growing?
- Are new `INSERT`s reusing freed space?
- Does the table need workload-specific autovacuum tuning?

## 18. How Do `DELETE`, `TRUNCATE`, and `DROP` Differ?

All three remove data from query visibility, yet their scopes and impacts differ sharply.

| Command | Effect | Can Filter Rows? | Object Remains? |
| --- | --- | --- | --- |
| `DELETE` | Deletes rows matching conditions. | Yes, with `WHERE`. | Table remains. |
| `TRUNCATE` | Empties the entire table via a mechanism faster than row-by-row deletion. | No `WHERE` clause. | Table remains. |
| `DROP TABLE` | Removes the table definition from the schema. | No. | Table is gone. |

### 18.1. `DELETE`

```sql
DELETE FROM enrollments
WHERE status = 'cancelled';
```

Deletes a subset of rows. Row/statement `ON DELETE` triggers can fire; foreign keys and referential actions (`CASCADE`, `RESTRICT`, etc.) are enforced.

In PostgreSQL, old row versions still require `VACUUM` cleanup once safe.

### 18.2. `TRUNCATE`

```sql
TRUNCATE TABLE enrollments;
```

`TRUNCATE` empties all rows faster than row-by-row `DELETE` in many cases, yet:

- Accepts no `WHERE` clause.
- Acquires an `ACCESS EXCLUSIVE` table lock in PostgreSQL.
- Does not fire `ON DELETE` triggers; can fire `ON TRUNCATE` triggers.
- Can be blocked by incoming foreign key references unless truncated together or using `CASCADE`.
- Offers options to reset identity/sequences in PostgreSQL.
- Can be rolled back inside a PostgreSQL transaction, though it has special MVCC semantics: `TRUNCATE` is not MVCC-safe for older snapshots that had not accessed the table prior to truncation.

Do not use `TRUNCATE` in place of `DELETE` when row triggers, partial filtering, or row-level referential behavior are required.

### 18.3. `DROP TABLE`

```sql
DROP TABLE enrollments;
```

Removes both the table definition and its data. It is a schema change, not a way to “prune old rows” from an active table.

Use `DROP` only when retiring an object from the data model after checking dependencies, permissions, views, triggers, foreign keys, and applications.

## 19. Why Can Bulk `DELETE` Create Heavy Operational Load?

A single `DELETE` affecting millions of rows can:

- Generate massive WAL (Write-Ahead Log) volume in PostgreSQL.
- Mark millions of row versions as deleted.
- Require updating/cleaning indexes.
- Spike I/O load and replication lag.
- Leave autovacuum facing a huge dead-tuple backlog.
- Hold locks or cause conflicts with concurrent transactions.
- Run as a long transaction that blocks old-version cleanup elsewhere.

When deleting large datasets, consider breaking work into small batches by key or timestamp:

```sql
DELETE FROM event_logs
WHERE created_at < TIMESTAMPTZ '2025-01-01 00:00:00+07:00'
  AND event_id IN (
      SELECT event_id
      FROM event_logs
      WHERE created_at < TIMESTAMPTZ '2025-01-01 00:00:00+07:00'
      ORDER BY event_id
      LIMIT 5000
  );
```

This illustrates a single batch; an application or operational job loops carefully until no matching rows remain. Ensure suitable indexes, deterministic ordering, and progress logging.

Small batches reduce lock duration and transaction size, though loop overhead exists and total work is not always lower in every scenario. Measure against your workload.

## 20. Post-Delete Maintenance: Rewrites Are Not Always Necessary

A sound workflow typically follows:

1. Confirm retention policy and target row set.
2. Execute `DELETE` with verified conditions and appropriate batching.
3. Commit/end transactions so new snapshots cease seeing old rows.
4. Monitor autovacuum and dead tuples.
5. Run `VACUUM (ANALYZE)` when needed during an appropriate window.
6. Monitor heap/index sizes and space reuse.
7. Consider `VACUUM FULL`/rewrites/reindexing only when metrics prove physical space return or severe bloat remediation is needed.

**Never run `VACUUM FULL` routinely after every delete.** For workloads that keep inserting data, the internal free space retained by `VACUUM` is reused efficiently.

## 21. Freezing and Transaction ID Wraparound in PostgreSQL

PostgreSQL uses transaction IDs to determine version visibility. Transaction IDs occupy a finite number space; without managing transaction ID age, **wraparound** risks causing old transactions to be misinterpreted during visibility checks.

`VACUUM` plays a crucial role by **freezing** sufficiently old tuples, letting PostgreSQL safely manage the transaction ID lifecycle.

This means vacuuming is not merely “garbage collection to save disk.” It is essential to long-term system correctness.

PostgreSQL runs anti-wraparound autovacuum and logs warnings as transaction IDs approach dangerous limits. Never turn off autovacuum or ignore wraparound warnings. When warned, act promptly per operational runbooks and official docs for your version.

## 22. How Other DBMSs Clean Up Deleted Data

Version retention and cleanup exist across many engines, though internal mechanics differ.

### 22.1. MySQL InnoDB: Undo Logs and Purge

InnoDB uses MVCC and undo logs to support consistent reads. When a row is updated or deleted:

- Prior state is stored in undo logs so older read views see consistent versions.
- Deleted rows can be flagged delete-marked.
- Purge threads clean up obsolete records once no read view requires them.
- Freed pages can be reused inside the tablespace.

`DELETE` does not immediately shrink `.ibd` files. `OPTIMIZE TABLE` or rebuild operations may be needed to compact tablespaces depending on `innodb_file_per_table`, version, and tablespace type. Shared system tablespaces have distinct limits on returning space to the filesystem.

### 22.2. SQL Server: Ghost Records and Row Versioning

SQL Server can mark deleted records as **ghost records** before background ghost cleanup removes them. When row versioning is enabled (such as Read Committed Snapshot or Snapshot Isolation), old versions reside in the version store; with Accelerated Database Recovery, version storage has distinct behavior.

After cleanup, freed pages do not automatically shrink database files. Free pages are reused internally; shrinking files is a separate operation with fragmentation/performance trade-offs.

### 22.3. Oracle Database: Undo and Segment Space

Oracle uses undo data for read consistency and rollbacks. On deletes or updates, undo preserves prior info as needed. Space within blocks/segments becomes reusable for new data; reducing segment or datafile size is a separate administrative operation depending on tablespace config and the High Water Mark.

### 22.4. LSM Storage Systems and Tombstones

Some NoSQL/LSM-based stores write sequentially in log-structured trees. Deletes typically write a **tombstone** rather than immediately rewriting or erasing copies across all SSTables.

Tombstones must persist long enough to prevent old data from resurfacing during merges. Later compaction removes tombstones and stale versions once safety conditions are met. Exact behavior and tombstone retention depend on the product, replication, and repair policies.

**There is no universal vacuum command across all DBMSs.** Use the proper purge, vacuum, ghost cleanup, compaction, or segment maintenance mechanism of your specific system.

## 23. Backups, WAL, and Replicas

Deleting data in a database does not erase it everywhere immediately:

- Older backups can retain deleted rows until retention expires.
- WAL or transaction logs still record history needed for recovery/replication.
- Read replicas may apply deletions slightly behind the primary.
- Logical replication or CDC consumers may receive delete events asynchronously.
- Storage snapshots or infrastructure copies may retain older blocks.

This matters for data protection policies and regulatory deletion requests. Define the exact **deletion scope**: primary, replicas, backups, data lakes, caches, search indexes, logs, and exports.

`VACUUM` only cleans DBMS storage locally where it runs; it never erases records from backups, analytical warehouses, or external services.

## 24. Hands-On Lab: Deleting, Observing Dead Tuples, and Vacuuming

This section uses PostgreSQL on an isolated test table. Never run on production tables without evaluating impact.

Create a larger table to observe behavior:

```sql
CREATE TABLE storage_lab (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO storage_lab (payload)
SELECT repeat('x', 500)
FROM generate_series(1, 100000);
```

Check sizes:

```sql
SELECT
    pg_size_pretty(pg_relation_size('storage_lab')) AS heap_size,
    pg_size_pretty(pg_indexes_size('storage_lab')) AS index_size,
    pg_size_pretty(pg_total_relation_size('storage_lab')) AS total_size;
```

Delete a portion:

```sql
DELETE FROM storage_lab
WHERE id <= 60000;
```

Inspect table statistics:

```sql
SELECT
    relname,
    n_live_tup,
    n_dead_tup,
    last_autovacuum
FROM pg_stat_user_tables
WHERE relname = 'storage_lab';
```

Statistics may lag slightly and are estimates. Once eligible, run:

```sql
VACUUM (ANALYZE) storage_lab;
```

Re-check statistics and sizes. Dead tuples should drop while heap size may not shrink proportionally; freed space is retained for reuse.

### Testing Space Reuse via Re-insertion

```sql
INSERT INTO storage_lab (payload)
SELECT repeat('y', 500)
FROM generate_series(1, 50000);
```

The DBMS can reuse free space left by `VACUUM`. Exact growth depends on page layout, row size, indexes, and concurrent activity.

### Cleaning Up the Test Environment

```sql
DROP TABLE storage_lab;
```

Run this only on the lab table just created—never on a table holding real data.

## 25. Common Operational Pitfalls

| Misconception | Reality | Proper Action |
| --- | --- | --- |
| Deleting a row erases bytes immediately. | MVCC can retain old versions for snapshots. | Monitor vacuum/purge and snapshot lifecycles. |
| `VACUUM` always shrinks files. | Regular `VACUUM` enables internal space reuse. | Distinguish internal reuse from returning space to the OS. |
| Soft deletes reclaim disk space. | Rows remain in place with altered business state. | Build separate retention and purge policies. |
| Running `VACUUM FULL` routinely is good practice. | Rewrites take heavy locks, extra disk, and time. | Use only when justified by metrics and a maintenance window. |
| Dead tuples only come from `DELETE`. | `UPDATE`, rollbacks, and stale versions also contribute. | Inspect overall write workloads. |
| Long transactions do not affect `VACUUM`. | Old snapshots block version reclamation. | Monitor `pg_stat_activity` and prepared transactions. |
| Inactive replication slots are harmless. | Slots can pin WAL and `xmin`. | Monitor slots and consumers; never drop slots carelessly. |
| `TRUNCATE` equals `DELETE` without `WHERE`. | Locking, triggers, FKs, and MVCC behavior differ. | Choose based on business and operational needs. |
| Small tables cannot have huge indexes. | Indexes can bloat independently and need maintenance. | Track heap and index sizes separately. |
| `VACUUM` cleans backups and replicas too. | `VACUUM` acts only on local DBMS storage. | Maintain retention policies for backups/replication/CDC. |
| Every DBMS uses `VACUUM`. | Each storage engine has its own cleanup mechanism. | Use engine-appropriate purge, ghost cleanup, compaction, or shrink tools. |

## 26. Process for Designing Deletion and Space Reclamation Policies

When designing data lifecycles, answer in order:

1. **What does deletion mean to the business?** Temporary hiding, cancellation, permanent deletion, or retention expiration?
2. **Is recovery/undelete needed?** If so, soft deletes or event history may fit.
3. **What depends on this data?** Are foreign keys, audits, invoices, reports, or downstream replicas affected?
4. **Must snapshots/history be preserved?** Define retention periods and access controls.
5. **How does the DBMS clean versions?** PostgreSQL vacuum, InnoDB purge, SQL Server ghost cleanup, Oracle undo, or LSM compaction.
6. **What pins stale data?** Long transactions, replication slots, snapshots, backups, or CDC consumers.
7. **What is the reclamation goal?** Cleaning dead tuples, internal space reuse, or shrinking filesystem files?
8. **What is the operational impact?** Locks, I/O, WAL, replication lag, temp space, and duration.
9. **How is it verified?** Monitor dead tuples, heap/index sizes, vacuum progress, and growth rates.
10. **Is there a rollback/recovery plan?** Verify backups, retention, and migrations before rewrites or truncates.

### Pre-Bulk-Delete Checklist

- [ ] Verified the `WHERE` condition with an equivalent `SELECT` query.
- [ ] Checked affected row counts and foreign key relationships.
- [ ] Confirmed whether soft delete or physical delete is required.
- [ ] Checked triggers, cascades, and CDC/replication impacts.
- [ ] Planned batching if deletion volume is large and appropriate.
- [ ] Checked for long-running transactions and replication slots.
- [ ] Ensured sufficient WAL and backup storage capacity.
- [ ] Confirmed vacuum/autovacuum can handle the churn volume.
- [ ] Avoided `VACUUM FULL` or shrinking without a maintenance window.
- [ ] Measured heap, index, and total sizes before and after.
- [ ] Verified backup policies and deletion requirements across connected systems.

## 27. Self-Check Exercises

### Exercise 1 — Distinguishing Three Deletion States

An application sets `deleted_at` without running `DELETE`. Does the record vanish from the data file?

**Hint:** No. That is a soft delete; the row remains intact. Queries must filter `deleted_at IS NULL` to fetch only active records.

### Exercise 2 — Why Didn't `DELETE` Shrink the File?

PostgreSQL executes `DELETE` and commits, yet the table file size stays unchanged. Did the delete fail?

**Hint:** Not necessarily. Old versions may still be held for snapshots or await vacuum; after vacuum, freed space is usually reused internally rather than immediately returned to the filesystem.

### Exercise 3 — Does `UPDATE` Create Old Versions?

An `UPDATE` changes `status` on 100,000 rows. Do we need to care about `VACUUM`?

**Hint:** Yes. Under MVCC, updates typically create new versions and obsolete old ones; `VACUUM` must reclaim versions no longer needed by snapshots.

### Exercise 4 — Long Transactions

A `REPEATABLE READ` transaction has been open for hours. Why might autovacuum fail to clean up many old versions?

**Hint:** The open snapshot may still need those versions for consistent reads; `VACUUM` cannot reclaim versions still visible to active snapshots.

### Exercise 5 — `VACUUM` vs. `VACUUM FULL`

What is the primary difference between `VACUUM` and `VACUUM FULL` in PostgreSQL?

**Hint:** `VACUUM` cleans dead tuples and allows internal space reuse; `VACUUM FULL` rewrites the table to compact files, taking an `ACCESS EXCLUSIVE` lock and temporary disk space.

### Exercise 6 — Soft Delete and Uniqueness

A student soft-deletes an enrollment for `SQL101`. A unique constraint on `(student_id, course_code)` still blocks creating a new enrollment. Why?

**Hint:** The old row still exists and participates in the unique constraint. A partial unique index filtered by `WHERE deleted_at IS NULL` can be used if business rules allow.

### Exercise 7 — `TRUNCATE` or `DELETE`?

You need to delete `cancelled` enrollments while keeping `active` enrollments. Which command should you use?

**Hint:** `DELETE ... WHERE status = 'cancelled'`. `TRUNCATE` does not filter rows and empties the entire table.

### Exercise 8 — Replication Slots

A logical replication slot has no active consumer reading it for an extended period. What impact can this have?

**Hint:** The slot can retain WAL and `xmin`/`catalog_xmin`, growing WAL storage and delaying cleanup of old versions. Resolve the consumer or slot cleanly per runbooks rather than dropping slots blindly.

### Exercise 9 — Index Bloat

After deleting many rows, heap dead tuples drop, yet index size remains large. Does that mean `VACUUM` isn't working?

**Hint:** Not necessarily. `VACUUM` cleans dead entries and marks space reusable, without always shrinking index files. Measure and rebuild only with supporting evidence.

### Exercise 10 — Comparing InnoDB and PostgreSQL

Which mechanism in InnoDB cleans up old versions once no read view requires them?

**Hint:** The purge thread cleans up obsolete undo/delete-marked records. Do not look for PostgreSQL's `VACUUM` command in InnoDB.

### Exercise 11 — Tombstones in LSM

Why doesn't an LSM storage engine immediately erase every copy of data on receiving a delete?

**Hint:** Tombstones are needed to prevent stale versions from reappearing when SSTables merge or replicate. Compaction removes tombstones and stale data only once safety conditions hold.

### Exercise 12 — Reclamation Goals

A 20 GB table has been vacuumed; only 4 GB is live data and 16 GB is internal free space. The application inserts new rows daily. Should you immediately run `VACUUM FULL`?

**Hint:** Not necessarily. If freed space will be reused by daily inserts, rewriting causes unnecessary locking and I/O. Evaluate growth, bloat, filesystem targets, and maintenance windows.

---

**Key Takeaway:** **Removing a row from query visibility, cleaning up old versions, and returning disk space to the operating system are three separate stages.** Soft deletes retain rows as a business convention; `DELETE` in an MVCC DBMS leaves old versions for active snapshots; `VACUUM` reclaims unneeded versions and typically enables internal space reuse. Shrinking files requires rewrite operations or engine-specific mechanisms carrying lock, I/O, and temporary-space costs. Always check for long transactions, replication slots, and snapshot blockers before forcing aggressive cleanups, and align retention policies across tables, indexes, backups, and replicas.

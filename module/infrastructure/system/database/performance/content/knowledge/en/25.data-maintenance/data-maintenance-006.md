# Archiving Old Data, Retention Policies, and Batch Deletion

Data in a database often lives longer than the period during which it is actively accessed. Completed orders, application events, business logs, device history, and telemetry data can accumulate for years. Keeping all historical data in tables serving online queries enlarges tables and indexes, dilutes caches, forces queries to read more pages, slows backups, and makes maintenance operations resource-intensive.

Archiving old data, retention policies, and batch deletion (purging) help control the data lifecycle. A sound workflow defines what data must be kept, for how long, when to move it to another storage tier, when to delete it, and how to execute without disrupting online workloads. The process must also be resumable after failures, avoid accidentally deleting fresh data, and prove the exact record counts archived or deleted.

Within the scope of `DATABASE_PERFORMANCE`, this lesson focuses on designing data lifecycles, choosing between archiving and deletion, splitting work into bounded batches, leveraging partitions to drop expired data, handling foreign keys and transaction logs, and measuring impacts on I/O, replication, and online queries.

## 1. Why Do You Need a Retention Policy?

As data grows continuously, costs extend beyond table disk usage. Auxiliary structures grow alongside it:

- Larger indexes consume more buffer cache and I/O during lookups or updates.
- Statistics must represent massive datasets and may fail to capture time-varying distributions accurately.
- Backups, restores, replication, and integrity checks must process more data.
- `VACUUM`, purging, checkpoints, log backups, or maintenance jobs must handle heavier churn.
- Historical queries can compete for I/O and CPU against online transactions.
- Mass deletions can generate large amounts of WAL/redo/undo/transaction logs, locks, and replication lag.

A retention policy bounds the volume of data retained in each storage tier and governs when data is moved or deleted. If old data is still needed for lookups, reporting, or auditing, move it to an archive or cheaper storage tier. Once no valid purpose remains for retaining it, purge it via an approved workflow.

### Old Data Does Not Mean Worthless Data

A record may be old for online transactions yet still required for:

- Auditing and reconciliation.
- Disputes, warranties, or customer support.
- Periodic reporting.
- Legal or contractual obligations.
- Long-term trend analysis.
- Incident recovery or investigation.

Therefore, archive/deletion decisions must rest on usage purpose, mandatory retention periods, access permissions, and recovery requirements. Never pick a cutoff solely because a table grew large.

## 2. Designing a Retention Policy

A retention policy should define at least:

| Component | Question to Answer |
|---|---|
| Data scope | Which tables, tenants, event types, or statuses fall under the policy? |
| Timestamp anchor | Is age calculated from `created_at`, `occurred_at`, `closed_at`, or another timestamp? |
| Retention duration | How long is data kept in the online DB, archive, and backups? |
| Exceptions | Are there legal holds, disputes, investigations, or special customers? |
| Archive destination | Archive table, separate database, object storage, or data lake? |
| Access control | Who may read, export, or delete archived data? |
| Purge process | Which job runs it, on what schedule, and with what load limits? |
| Evidence | How are manifests, row counts, checksums, timestamps, and verification results stored? |
| Recovery | Must we restore a single record, a time range, or an entire archive? |

### Choosing the Right Timestamp Column

Not every timestamp column represents the same milestone:

- `created_at`: when the record was created in the system.
- `occurred_at`: when the event actually happened.
- `updated_at`: most recent modification.
- `closed_at`: when the business workflow completed.
- `ingested_at`: when data entered the pipeline.

For example, delayed logs might carry an `occurred_at` 90 days in the past while `ingested_at` is only minutes old. Basing retention on `ingested_at` may retain old logs longer than intended; basing it on `occurred_at` could purge late-arriving data immediately upon ingestion. Choose the column matching business semantics.

### Timezones and Cutoff Boundaries

Store timestamps using a consistent convention, typically UTC or data types with explicit timezone semantics. Calculate the cutoff as an absolute point in time rather than relying on each worker's local clock.

For instance, when retaining 365 days of data:

```sql
-- :cutoff_utc is computed once by the application/job for the entire run
SELECT COUNT(*)
FROM events
WHERE occurred_at < :cutoff_utc;
```

Computing the cutoff once and passing it into every batch keeps boundaries from drifting while the job runs. If each batch independently evaluates `CURRENT_TIMESTAMP` minus 365 days, batches spanning midnight may apply different cutoffs.

### Legal Holds and Exceptions

A record retained for investigation or legal compliance must never be purged merely for exceeding the normal retention period. Hold status can be modeled via a separate association table or `hold_until`/`hold_reason` columns depending on design. Purge predicates must exclude records under hold and re-verify hold state right before deletion.

Do not rely solely on an application-layer flag if multiple write paths exist. Protection rules must be enforced consistently across jobs, stored procedures, and permissions. Releasing a legal hold requires authorized personnel, an audit trail, and documented justification.

## 3. Distinguishing Archive, Soft Delete, and Hard Delete

These three operations serve different purposes:

| Approach | Behavior | Best Suited When |
|---|---|---|
| Archive | Moves records to another storage tier/table | Data is still needed for lookup but rarely accessed |
| Soft delete | Marks records as inactive | Recovery or application-level references are required |
| Hard delete/purge | Removes records from online data structures | Retention purpose ended or a valid archive copy exists |

Soft deletes usually do not shrink a table. Records continue occupying space and often remain in indexes. If every query must filter `deleted_at IS NULL`, indexes and statistics must be designed for that workload. Soft delete is a business state, not a storage-reclamation measure.

Archiving also does not automatically remove source data. Copying to an archive table without purging the source actually increases total storage. Workflows must clearly define when archive verification completes and when source deletion is permitted.

### Archive First or Delete First?

If data must be preserved, the safe sequence is generally:

1. Select eligible records.
2. Write durable archive copies.
3. Verify record counts and contents.
4. Record the manifest/checkpoint.
5. Only after verification succeeds, batch-delete the source.
6. Reconcile results and retain evidence.

Deleting the source before the archive is durable risks losing data if a failure strikes between steps. When archive and source live in separate systems, no atomic distributed transaction exists by default; design for idempotency and recovery.

## 4. Choosing Data Lifecycle Storage Organization

Options for storing old data include:

- Same table as hot data, partitioned by time.
- Archive table within the same database.
- Separate archive database or cluster.
- Object storage holding files/columnar formats with metadata and manifests.
- Data warehouse/lake for analytics.
- Long-term backups or snapshots when only full-system recovery is required.

The choice depends on access frequency, acceptable latency, cost, searchability, deletion requirements, and recovery capabilities.

### Archive Table in the Same Database

Pros: easy joins, unified access controls, and copy/delete transactions can reside inside the same database. Cons: the archive still consumes storage, catalog entries, and backup volume, and can affect caches or maintenance on the same cluster.

### Separate Archive Database

Isolates historical workloads from the primary OLTP database, allowing independent backups, retention, and resource sizing. Trade-off: requires managing schema synchronization, permissions, connectivity, cross-database lookups, and recovery if one side fails.

### Object Storage or Data Lake

Suited for append-only or rarely updated, batch-accessed, high-volume data. Compressed Parquet/CSV/JSON works well, provided schema versioning, partition paths, encryption, checksums, manifests, and access policies are enforced. Point lookups are slower than a DB; data may need loading or indexing if interactive queries are required.

### Backups Do Not Replace Archives

Backups exist to restore system state after an incident. Archives exist to retain and access datasets past their online lifecycle. A backup may contain deleted data until backup retention expires, which does not mean data is archived in a cleanly queryable per-record form.

For privacy-driven deletion requests, account for backups, copies, replicas, exports, caches, and archives. Deleting a row in the primary table does not mean every copy vanishes instantly.

## 5. Why Delete in Batches?

One massive `DELETE` statement can disrupt the entire system:

```sql
DELETE FROM events
WHERE occurred_at < :cutoff_utc;
```

If the predicate matches millions of rows, the DB must locate rows, check constraints, delete index entries, write logs, and fire triggers/cascades. A huge transaction can:

- Hold locks for a long time and block online transactions.
- Generate massive transaction logs/WAL/redo.
- Inflate undo or version cleanup work.
- Cause replicas to lag when applying logs.
- Trigger I/O bursts and latency spikes.
- Make rollbacks painfully slow on failure.
- Trigger heavy downstream autovacuum/purge or checkpoint workloads.

Batch deletion splits the dataset into small transactions. Each batch selects a subset of rows, deletes them, commits, and proceeds. This bounds locks and log volume per transaction, provides natural checkpoints, and enables throttling.

Batching does not eliminate total work. It spreads work over time to limit peak impact on concurrent workloads.

## 6. Selecting a Stable Dataset for Each Batch

A batch needs stable selection criteria and resumability after errors. Avoid large `OFFSET` values:

```sql
-- Unsuitable for large purges
SELECT event_id
FROM events
WHERE occurred_at < :cutoff_utc
ORDER BY event_id
OFFSET 500000
LIMIT 1000;
```

Large `OFFSET` values read and discard many rows before returning a batch, making subsequent batches progressively slower. When rows are deleted mid-pagination, offset positions shift, causing skipped or duplicated rows.

### Keyset Batching

Keyset pagination resumes from the last processed key:

```sql
SELECT event_id
FROM events
WHERE occurred_at < :cutoff_utc
  AND event_id > :last_event_id
ORDER BY event_id
LIMIT 1000;
```

This example assumes `event_id` increases monotonically and matches dataset ordering. If keys do not reflect time or lack uniqueness, use a stable composite key such as `(occurred_at, event_id)`:

```sql
SELECT event_id, occurred_at
FROM events
WHERE occurred_at < :cutoff_utc
  AND (
      occurred_at > :last_time
      OR (occurred_at = :last_time AND event_id > :last_id)
  )
ORDER BY occurred_at, event_id
LIMIT 1000;
```

An index should support this predicate and ordering, such as `(occurred_at, event_id)`. Keysets eliminate row-skipping overhead and give jobs a clear checkpoint to resume from.

### High-Water Mark

At the start of a purge run, you can record an upper bound (high-water mark) to cap that run's scope—for instance, capturing `max(event_id)` at start time and processing keys only up to that value. This prevents newly inserted rows during execution from continually expanding the range.

A high-water mark works only when keys are ordered and late-arriving old data cannot appear with a key beyond the cutoff yet an old timestamp. If late data arrives, add a trailing sweep pass or watermark by event time/ingestion time. Never assume ascending keys always match chronological order.

## 7. Indexes Supporting Retention and Purging

Retention predicates typically filter on time:

```sql
DELETE FROM events
WHERE occurred_at < :cutoff_utc;
```

With an appropriate index, the DB locates old rows without scanning the entire table. A common index:

```sql
CREATE INDEX ix_events_occurred_event
ON events (occurred_at, event_id);
```

This supports filtering on `occurred_at` and stable ordering by `event_id`. However, indexes add insert/update cost and consume storage. Validate via execution plans and actual row counts.

### Indexes Do Not Always Help

If most of the table has expired, the planner may choose a sequential scan because sequential reads beat excessive random access. If only a small fraction of old rows needs deletion, an index helps. Measure:

- Fraction of eligible rows relative to table size.
- Pages read and buffer hit ratios.
- Estimated rows versus actual rows.
- Time spent finding keys vs. deleting/maintaining indexes.
- I/O and log volume generated.

### Indexes on Foreign Keys

When deleting parent rows, the DB must verify whether child rows reference them. Some DBMSs do not automatically index foreign-key columns. Without an index, every parent deletion batch may scan a massive child table, causing heavy I/O and prolonged locks.

Example:

```sql
CREATE INDEX ix_order_items_order_id
ON order_items (order_id);
```

Before purging a parent table, audit all foreign keys referencing it and verify indexes on child tables. Proper indexes speed up child checks, though cascades can still delete huge numbers of rows and generate heavy logs.

## 8. Batch DELETE in PostgreSQL

PostgreSQL lacks a direct `DELETE ... LIMIT` syntax. You can select keys in a CTE and delete via a join. Example:

```sql
WITH batch AS (
    SELECT event_id
    FROM events
    WHERE occurred_at < :cutoff_utc
    ORDER BY occurred_at, event_id
    LIMIT 1000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM events AS e
USING batch AS b
WHERE e.event_id = b.event_id
RETURNING e.event_id;
```

The CTE selects up to 1,000 old rows and locks them. `DELETE` removes that exact selected key set. `SKIP LOCKED` lets multiple workers grab distinct rows without waiting on rows locked by other workers. `RETURNING` returns the deleted keys for progress tracking.

Notes:

- This is a PostgreSQL pattern; syntax and `SKIP LOCKED` support depend on version.
- `ORDER BY` orders batch selection, not a physical guarantee of `DELETE` execution order.
- An index supporting `(occurred_at, event_id)` is needed.
- Triggers or cascading foreign keys can make actual work far exceed the returned parent row count.
- If another worker locks old rows, `SKIP LOCKED` skips them. The job must perform another pass to process remaining rows once locks release.
- Under contention, distinguish "no eligible rows remain" from "all remaining rows are currently locked" when a batch returns zero rows.

Running each statement in autocommit creates one transaction per batch. If checkpoints must commit atomically with deletions, wrap both `DELETE` and the checkpoint update in the same transaction.

## 9. Batch DELETE in MySQL InnoDB

MySQL supports `ORDER BY` and `LIMIT` directly in single-table `DELETE`:

```sql
DELETE FROM events
WHERE occurred_at < ?
ORDER BY occurred_at, event_id
LIMIT 1000;
```

This deletes up to 1,000 eligible rows in the specified order. Applications can commit each command via autocommit or explicit per-batch transactions.

If multiple workers divide work, use a transaction to `SELECT` primary keys with `FOR UPDATE SKIP LOCKED` (where supported by version/engine), then `DELETE` the fetched IDs:

```sql
START TRANSACTION;

SELECT event_id
FROM events
WHERE occurred_at < ?
ORDER BY occurred_at, event_id
LIMIT 1000
FOR UPDATE SKIP LOCKED;

-- Application passes the selected ID set into DELETE within the same transaction.
DELETE FROM events
WHERE event_id IN (...);

COMMIT;
```

`IN (...)` is an illustrative placeholder; applications must bind parameters or use an appropriate temporary/staging table rather than concatenating raw strings. `SELECT` and `DELETE` must execute within the same transaction/connection to retain acquired locks.

InnoDB can acquire record locks and gap/next-key locks depending on isolation level, indexes, and predicates. Inspect `EXPLAIN`, lock waits, and deadlocks. Because `SKIP LOCKED` skips locked rows, jobs need a sweep pass for skipped rows.

## 10. Batch DELETE in SQL Server

SQL Server can select a batch in a CTE and delete through the CTE:

```sql
;WITH batch AS (
    SELECT TOP (@batch_size) *
    FROM dbo.Events WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE OccurredAt < @cutoff_utc
    ORDER BY OccurredAt, EventId
)
DELETE FROM batch;
```

`UPDLOCK` requests update locks while selecting rows, `READPAST` skips rows locked by other transactions, and `ROWLOCK` hints at row-level locking. `ROWLOCK` is a hint rather than an absolute guarantee; `READPAST` has restrictions under row-versioning isolation and may require `READCOMMITTEDLOCK` depending on configuration. Verify isolation levels and SQL Server version behavior.

Each batch should execute in a short transaction. Loop until no rows remain, capturing `@@ROWCOUNT` immediately after `DELETE`:

```sql
DECLARE @deleted int = 1;

WHILE @deleted > 0
BEGIN
    ;WITH batch AS (
        SELECT TOP (1000) *
        FROM dbo.Events WITH (UPDLOCK, READPAST, ROWLOCK)
        WHERE OccurredAt < @cutoff_utc
        ORDER BY OccurredAt, EventId
    )
    DELETE FROM batch;

    SET @deleted = @@ROWCOUNT;
    -- Optional WAITFOR DELAY between batches per throttling policy.
END;
```

Adjust this pattern to commit each batch separately if the goal is capping transaction log growth and lock duration. If the entire `WHILE` loop runs inside one outer transaction, looping neither releases locks nor frees log space until the outer transaction commits.

## 11. Batch DELETE in Oracle

Oracle can use a cursor with `FOR UPDATE SKIP LOCKED` and PL/SQL bulk processing so multiple workers claim unlocked rows. The approach opens a cursor selecting `ROWID` by cutoff, fetches in batches, deletes fetched `ROWID`s via `FORALL`, and commits after each batch.

Illustrative PL/SQL pattern:

```sql
DECLARE
    CURSOR c_old IS
        SELECT ROWID
        FROM events
        WHERE occurred_at < :cutoff_utc
        ORDER BY occurred_at, event_id
        FOR UPDATE SKIP LOCKED;

    TYPE rowid_tab IS TABLE OF ROWID;
    l_rowids rowid_tab;
BEGIN
    LOOP
        OPEN c_old;
        FETCH c_old BULK COLLECT INTO l_rowids LIMIT 1000;
        CLOSE c_old;
        EXIT WHEN l_rowids.COUNT = 0;

        FORALL i IN 1 .. l_rowids.COUNT
            DELETE FROM events
            WHERE ROWID = l_rowids(i);

        COMMIT;
    END LOOP;
END;
/
```

The cursor is reopened per batch to avoid fetching across commits from a `FOR UPDATE` cursor. Fetched rows stay locked in the current transaction; closing the cursor does not replace `COMMIT`. This is an illustrative pattern—verify syntax, bind variables, and cursor/lock semantics for your Oracle version. Never persist `ROWID` as a durable checkpoint across row movement or table reorganization; store business/primary keys for progress tracking.

Alternatively, select keys in batches inside a transaction, delete the exact fetched set, and commit. Verify `SKIP LOCKED`, `BULK COLLECT`, and `FORALL` against version, privileges, and query shape.

## 12. Choosing Batch Size and Throttling

Batch size determines how many rows are deleted per transaction. Overly large batches create lock/log bursts; overly small batches increase commit frequency, round trips, and orchestration overhead.

There is no universally optimal batch size. Start small, measure impact, and adjust based on workload.

Influencing factors:

- Row width and number of indexes to update.
- Foreign keys, triggers, and cascades.
- Log write speed and checkpoints.
- Replication throughput and lag.
- I/O latency and buffer cache.
- Number of concurrent workers.
- Contention with online queries.
- Required purge completion deadline.

### Adapting to System Signals

A job may increase batch size when:

- Lock waits are low.
- Transaction log headroom is ample.
- Replicas are caught up.
- Online workload p95/p99 is stable.
- I/O queues and CPU have spare capacity.

Reduce batch size or pause when:

- Replication lag breaches thresholds.
- Transaction logs near capacity or log backups fall behind.
- Lock timeouts/deadlocks increase.
- API p95/p99 climbs.
- I/O latency or queue depth spikes.
- Backups, checkpoints, or other maintenance tasks are active.

### Throttling and Pauses

A job can sleep briefly between batches to yield resources. Fixed delays are simple but unresponsive to changing load. Adaptive throttling can react to replica lag, log utilization, I/O latency, or API p95.

Rate limiters need min/max bounds and hysteresis to avoid oscillation. Never let a single metric govern throttling if it fails to reflect the real bottleneck.

## 13. Transaction Boundaries and Checkpoints

Each batch should form an independent commit unit where business rules allow. After committing, the job writes a checkpoint to record progress.

A checkpoint might contain:

- `job_id` and `policy_version`.
- Fixed `cutoff_utc`.
- `high_water_mark`, if used.
- `last_processed_key` or batch sequence.
- Count of archived/deleted rows.
- Batch start/end timestamps.
- Status: `RUNNING`, `PAUSED`, `COMPLETED`, or `FAILED`.
- Error details and retry count.

### Recording Checkpoints in the Same Transaction

If checkpoints live in the same database, commit data changes and the checkpoint update in one transaction:

```sql
BEGIN;

-- Select and delete an eligible batch.
-- Record corresponding progress/checkpoint.

UPDATE maintenance_jobs
SET last_key = :last_key,
    deleted_rows = deleted_rows + :batch_count,
    updated_at = CURRENT_TIMESTAMP
WHERE job_id = :job_id;

COMMIT;
```

If the transaction rolls back, both deletion and checkpoint roll back together. Recording a checkpoint before deletion commits risks marking work done while data remains. Recording in a separate post-commit transaction risks re-running a batch if a crash occurs between steps; hence operations must be idempotent and checkpoints must accurately reveal real state.

### Progress Does Not Always Follow a Single Key

With late-arriving data or parallel workers, one global `last_key` can be insufficient. Use a batch manifest table tracking key ranges or partitions, claim/lease status, and lease expiration. Workers claim a range, process it, and mark it complete. Leases let another worker take over if a worker crashes.

Never mark a range complete while `SKIP LOCKED` skipped rows or unresolved errors remain. A `PENDING_RECHECK` state may be needed for a final sweep.

## 14. Archiving Safely Before Purging the Source

Archiving must ensure a complete, recoverable copy. Minimum workflow:

1. Select a batch by cutoff and stable keys.
2. Copy required columns to the archive along with source keys and metadata.
3. Handle conflicts using idempotency keys or unique constraints.
4. Verify row counts and critical fields.
5. Write the manifest/checkpoint.
6. Delete from source using the exact archived key set.
7. Reconcile source and archive post-batch.

### Archiving Within the Same Database

If archive and source tables reside in the same DB, you can `INSERT ... SELECT` and then `DELETE` within one transaction:

```sql
BEGIN;

INSERT INTO events_archive (
    event_id, tenant_id, occurred_at, payload, archived_at
)
SELECT
    event_id, tenant_id, occurred_at, payload, CURRENT_TIMESTAMP
FROM events
WHERE occurred_at < :cutoff_utc
  AND event_id > :last_event_id
ORDER BY event_id
LIMIT 1000;

-- After capturing the exact copied ID set,
-- delete from source within the same transaction.

COMMIT;
```

The snippet above is conceptual; `LIMIT` support inside `INSERT ... SELECT` and capturing copied keys differ across DBMSs. In production code, select batch IDs first into a CTE or temporary table, `INSERT` from that exact ID set, and `DELETE` that same set within one transaction. Never run two independent predicates that could match different rows.

### Archiving to Object Storage or Another Database

You cannot rely on a local DB transaction to atomically commit both object storage and a database. A resilient workflow:

1. Claim a batch and record manifest status `EXPORTING`.
2. Read data using a consistent snapshot/stable keys.
3. Write the file/object using a unique name scoped to job and batch.
4. Compute checksums and row counts, and verify the object is readable.
5. Mark the manifest `ARCHIVED`.
6. Only then purge the source.

If a worker crashes after uploading the object but before updating the manifest, retries should recognize and verify the existing object instead of creating uncontrolled duplicates. If the manifest already reads `ARCHIVED` while the source remains unpurged, purging can resume safely.

### Archive Manifests

Manifests should record:

- `archive_id`, `job_id`, and policy version.
- Source database/table/partition.
- Key range or cutoff.
- Row count and byte size.
- Schema version / format version.
- Object URI or archive location.
- Checksum/hash and algorithm.
- Encryption/key reference.
- Creation time, verification time, and executing actor/process.
- Status: exported, verified, purged, or failed.

Avoid logging sensitive payloads in manifests unnecessarily. Manifests should contain enough detail for auditing and recovery while honoring access-control policies.

## 15. Verifying Archive Integrity

Counting rows is an initial step, not complete proof that contents match.

Verification checks:

- Compare counts per batch and per partition.
- Compare min/max keys and time boundaries.
- Compare checksums per key group.
- Validate required columns, NULL handling, and encoding.
- Sample-read records back from the archive.
- Test-restore into a staging environment and run verification queries.
- Reconcile financial totals, quantities, or business invariants.

For massive datasets, full-table checksums generate heavy I/O. Compute checksums per partition or key range to isolate discrepancies and rerun selectively. Canonicalize data before hashing: consistent column order, encoding, timestamp formatting, NULL representation, and row sorting.

### Never Purge When Verification Fails

If counts or checksums mismatch, halt purging for the affected batch. Log the error, keep source data intact, and allow re-exporting. Never mark `ARCHIVED` merely because a file upload succeeded; confirm the file is complete, readable, and matches the manifest.

### Restores Must Be Tested

An archive is useless if it cannot be restored. Periodically test:

- Decrypting using active keys.
- Reading schema versions.
- Loading a batch into a test environment.
- Validating counts/checksums and business queries.
- Measuring restore duration.

Archive RTO/RPO may differ from the online database; align expectations upfront with data consumers.

## 16. Partitioning to Drop Expired Data

For very large tables with time-based lifecycles, partitioning drastically reduces purge cost. For instance, partition `events` by month or day:

```text
events
  ├── events_2026_01
  ├── events_2026_02
  ├── events_2026_03
  └── events_2026_04
```

Once an entire partition passes retention, detach/drop the partition instead of deleting rows one by one. Metadata operations are vastly faster than deleting rows and updating individual index entries.

### Designing the Partition Key

The partition key should reflect:

- The timestamp column used in retention predicates.
- Query patterns and partition pruning.
- Data volume per partition.
- Index and constraint management.
- Frequency of creating new partitions.
- Uniqueness and foreign-key constraints.

Overly small partitions proliferate objects and inflate catalog/planning overhead; overly large partitions slow archiving/purging and reduce pruning granularity. Interval length (day, week, month) should match data growth rates and operational needs.

### PostgreSQL

PostgreSQL supports `RANGE`/`LIST`/`HASH` partitioned tables. You can `DETACH PARTITION`, then archive or `DROP` expired partitions:

```sql
ALTER TABLE events
DETACH PARTITION events_2025_01;

-- After archiving and verification, you can:
DROP TABLE events_2025_01;
```

`DETACH PARTITION` variants differ in locking and concurrency across PostgreSQL versions. Partitioned tables impose partition-key constraints on primary/unique keys. Inspect foreign keys, indexes, and detach behavior for your version.

If archiving before dropping, detach the partition so it leaves the active parent table, copy/back up/verify from the detached table, and only then drop it. While detached, applications no longer see those rows through the parent table.

### MySQL

MySQL supports partitioning and allows `ALTER TABLE ... DROP PARTITION` to remove expired partitions:

```sql
ALTER TABLE events
DROP PARTITION p2025_01;
```

`DROP PARTITION` permanently destroys partition data. Verify exact partition names and boundaries before running, and check partitioning limits, unique keys, foreign keys, and engine support in your MySQL version. Never treat `DROP PARTITION` as archiving; export and verify data beforehand if retention requires keeping it.

### SQL Server

SQL Server uses partition switching to move a partition into a structurally compatible staging table, then archives or truncates staging. Partition switching is a metadata operation under proper conditions, requiring matching schemas, indexes, constraints, and filegroups. `CHECK` constraints proving exact range boundaries are often required.

Never switch partitions with incompatible references or indexes. Test in a production-like environment and verify locks, schemas, filegroups, and permissions.

### Oracle

Oracle supports partition maintenance operations such as `EXCHANGE PARTITION`, `TRUNCATE PARTITION`, and `DROP PARTITION`. You can exchange a partition with a staging table to export or process independently, then truncate/drop per policy. Global indexes may require maintenance or `UPDATE GLOBAL INDEXES` depending on operation.

Before executing, verify local/global indexes, constraints, foreign keys, interval partitions, and `UPDATE GLOBAL INDEXES` behavior for your version. Partition operations are fast yet still require managing metadata, indexes, and archives.

## 17. Partitioning Does Not Replace a Retention Policy

Partitioning is a physical storage layout, not a policy deciding what data stays. A January partition may only be dropped when:

- All data in the partition has expired.
- No legal holds or exceptions apply.
- Archives are verified if retention requires saving copies.
- All references and constraints are handled.
- Backups/replicas and recovery procedures are accounted for.
- Policy approval and permissions are in place.

If the retention cutoff falls inside a partition, you cannot drop the whole partition without deleting unexpired data. Purge the older portion in batches, or adopt finer partition intervals in future design.

Partition pruning ensures read queries touch only relevant partitions when predicates align. However, queries missing the partition key or wrapping it in expressions that defeat pruning can still scan many partitions.

## 18. Foreign Keys, Cascades, and Purge Ordering

Deleting parent rows can be blocked by foreign keys or trigger `ON DELETE CASCADE`. Example:

```sql
orders
  └── order_items
        └── item_adjustments
```

Deleting one `orders` row may cascade to many `order_items` and `item_adjustments` rows. A batch of 1,000 orders could delete hundreds of thousands of child rows, inflating transaction logs and duration far beyond expectations.

### Determining Deletion Order

Without cascades, child tables generally must be deleted before parent tables:

1. Delete or archive the deepest child tables.
2. Delete intermediate child tables.
3. Delete the parent table.

Exact order follows the foreign-key graph and business rules. Use a staging key list to lock in the parent set and process each child layer within the same batch.

### Foreign-Key Indexes

Indexes on referencing columns let the DB find child rows quickly when checking or deleting parents. Missing indexes turn tiny parent batches into repeated large child scans. Check composite indexes and column ordering as well.

### Cascades Can Create Oversized Transactions

`ON DELETE CASCADE` is convenient, yet can trigger huge deletions in a single statement. To control batching, purge children in batches first, then delete unreferenced parents. Never remove cascades purely for performance if doing so breaks integrity rules; evaluate all write paths.

## 19. Triggers, Audits, and CDC

`DELETE` can fire triggers, audit logs, change data capture, or streaming replication, generating extra writes and I/O.

Before purging, check:

- Which row-level or statement-level triggers fire.
- Whether audits require logging actor, timestamp, and reason.
- Whether CDC or logical replication emits every individual delete.
- Whether downstream consumers can absorb large delete bursts.
- Whether audit logs and CDC slots/queues have separate retention rules.

Do not disable triggers or auditing to speed up purges without evaluating integrity and compliance requirements. To optimize safely, use approved maintenance paths, record equivalent manifests/audits, and verify downstream consumers.

## 20. Impact on Transaction Logs, WAL, Undo, and Storage

Deleting rows is a write operation. The database must record sufficient state for crash recovery, rollbacks, and replica synchronization.

### PostgreSQL

`DELETE` writes MVCC row-deletion state and WAL. Deleted tuple space is not returned to the OS right away; `VACUUM` marks space reusable once no snapshot needs old versions. Autovacuum may face heavy dead-tuple cleanup after large purges. Transactions or replication slots holding old `xmin` delay cleanup.

After purging, table files may not shrink on disk. Regular `VACUUM` enables internal reuse; `VACUUM FULL` or rewrites return OS space at the cost of strong locks and heavy I/O. Do not run `VACUUM FULL` automatically after every purge without a maintenance plan.

Monitor dead tuples, autovacuum, table/index bloat, WAL generation, replication slot retention, and replica lag.

### MySQL InnoDB

InnoDB writes undo/redo and preserves old versions needed for consistent reads. Purge threads clean undo history once no transaction needs old versions. Long transactions inflate history list length and stall purging.

Large `DELETE`s spike redo, undo, binlog, and replica apply work. Tablespace files do not necessarily shrink immediately after deletion; freed space stays internally reusable. `OPTIMIZE TABLE` or rebuilds require extra disk space and locking depending on configuration/version.

Monitor history list length, undo tablespaces, redo/binlog throughput, replica lag, and transaction durations.

### SQL Server

`DELETE` logs operations in the transaction log, generating records for both rows and indexes. Large transactions pin log space until truncation conditions are met; under the `FULL` recovery model, log backups must keep pace. One oversized transaction can grow or fill the log file.

Monitor log used percent, log reuse waits, log backups, VLFs, lock escalation, version store (under row versioning), and Availability Group/replica send/redo queues.

### Oracle

`DELETE` generates undo and redo. Undo supports rollbacks and consistent reads; massive transactions strain undo tablespaces and risk `ORA-01555` snapshot too old errors on long queries if required undo ages out. Redo flows into archive logs and Data Guard/replication per configuration.

Monitor undo usage, redo generation, archive destinations, log switches, apply lag, and transaction durations.

### Deleting Does Not Immediately Shrink Files

Most DBMSs retain freed space inside datafiles for reuse. This is usually preferable to constant shrinking/rebuilding, which causes extra I/O and fresh fragmentation. If space must be returned to the OS, plan it separately, accounting for locking windows, temporary space, and workload impact.

## 21. Replication and Downstream Systems

Batch purges produce logs or delete events that replicas and consumers must apply. If deletion outpaces apply speed, replication lag grows:

- Read replicas return stale data longer.
- Failovers may be delayed or miss RPO targets if lagging behind.
- CDC consumers or data warehouses build backlogs.
- Logs/WAL/archives must be retained longer, consuming storage.

Measure lag before, during, and after each batch. If lag crosses thresholds, throttle down or pause purging. With multiple replicas, watch the slowest replica or those serving critical workloads.

In archive pipelines, ensure consumers receive deletes or tombstones so expired copies are not kept in violation of policy. Retention must propagate through every storage tier, not just the source database.

## 22. Safe Job Operation and Resumability

Retention jobs typically run on schedules and may restart, overlap, or stop mid-run. Designs must tolerate these conditions.

### Idempotency

Re-running a batch must never produce duplicate archives or delete out-of-scope data. Techniques include:

- Unique archive keys combining source key and policy version.
- Manifests keyed by unique `batch_id`.
- `INSERT ... ON CONFLICT`/ignore or `MERGE` per DBMS semantics.
- Explicit batch states and leases.
- Durable checkpoints.
- Source deletion only after archive verification.

### Preventing Overlapping Job Runs

Use scheduler leases, advisory locks, job control tables, or distributed locks. Leases should include expirations and heartbeats so another worker can recover if one dies. When using session advisory locks, watch out for connection poolers/proxies and bind locks to dedicated connections properly.

### Graceful Shutdown

When stopping a job:

- Stop claiming new batches.
- Let the active batch commit or roll back cleanly.
- Write the final checkpoint.
- Release leases/locks.
- Allow the next run to resume from the checkpoint.

Never abort mid-upload of an incomplete archive object and mark the batch done. Use intermediate states and verify objects before advancing.

### Bounded Execution Windows

Jobs should enforce a maximum runtime or maintenance window. Unfinished work resumes on the next scheduled run. Avoid overlapping with itself or with backups, index rebuilds, partition maintenance, and other heavy jobs.

## 23. Investigation Workflow When Purging Slows the Database

1. **Confirm scope.** Which table/partition is being purged, with what cutoff, batch size, and worker count?
2. **Measure impact.** Purge throughput, API p95/p99, CPU, I/O, log generation, and replication lag.
3. **Inspect execution plans.** Do predicates use indexes or partition pruning? How do estimated vs. actual rows compare?
4. **Check locks.** Waiters, blockers, lock escalations, deadlocks, and transaction ages.
5. **Check constraints.** Foreign keys, child indexes, cascades, and triggers.
6. **Check logs/undo.** Log utilization, WAL/redo, undo history, and backup/apply speeds.
7. **Check storage.** IOPS, throughput, latency, queue depth, and free space.
8. **Adjust batching.** Shrink batch sizes or worker counts, add pauses, and apply rate limits.
9. **Pick the right strategy.** Use partition drop/switch when entire partitions expire; use batch `DELETE` when cutoffs fall mid-partition.
10. **Remeasure.** Compare equivalent workloads and verify unexpired data remains untouched.

Never increase batch size merely to finish faster. When the DB is bottlenecked on logs, I/O, or replica apply, larger batches can extend total runtime via blocking and retries.

## 24. Retention Design Example for an Events Table

Suppose `events` receives 20 million events per month. Requirements:

- Retain 90 days in the OLTP database.
- Retain 2 years in a queryable archive.
- Never purge events under legal hold.
- Delete from source only after archive verification.

A viable workflow:

1. Compute a fixed UTC cutoff for the run.
2. Select events prior to cutoff, excluding active legal holds.
3. Process by month/partition if the table is partitioned on `occurred_at`.
4. For fully expired partitions, export/verify and then detach/drop.
5. For expired rows inside a partially active partition, use keyset batching.
6. Record archive manifests and checksums per batch.
7. Once verified, delete the exact archived `event_id`s.
8. Commit the checkpoint and record row counts.
9. Monitor WAL/logs, replica lag, and API p95.
10. Run a final sweep for rows skipped by `SKIP LOCKED` or late arrivals.

### Sample Deletion Condition

```sql
DELETE FROM events
WHERE occurred_at < :cutoff_utc
  AND NOT EXISTS (
      SELECT 1
      FROM event_legal_holds AS h
      WHERE h.event_id = events.event_id
        AND h.released_at IS NULL
  );
```

This predicate expresses the legal-hold exclusion rule, though in batch deletion you should select IDs first, archive/verify them, and delete that exact ID set. Index `event_legal_holds(event_id)` and `events(occurred_at, event_id)`. If holds can be placed concurrently with purging, re-check hold state inside the deletion transaction to prevent race conditions.

### Post-Batch Verification

- Archived row count equals selected key count.
- Payload checksums match.
- Every deleted `event_id` has a verified archive record.
- Zero held events were deleted.
- Checkpoints accurately reflect committed batches.
- Replication lag and API p95 stay within thresholds.

## 25. Testing Before Deploying Retention Jobs to Production

Testing must cover large data volumes and failure modes:

- Tables with production-like size, indexes, and distributions.
- Eligible rows, unexpired rows, late-arriving rows, and rows under legal hold.
- Multi-level foreign keys and cascades.
- Triggers, audits, CDC, and replicas.
- Parallel workers, worker crashes mid-batch, and job restarts.
- Successful archive upload with uncommitted manifest.
- Committed manifest with unpurged source.
- Connection drops during commit.
- High replication lag or nearly full transaction logs.
- Concurrent online queries against the same table.

Measure time per batch, rows/sec, log bytes, lock waits, deadlocks, replica lag, storage latency, and API p95/p99. Verify both remaining source data and archives—not merely job exit codes.

## 26. Common Mistakes

- **Deleting everything in one huge DELETE:** causes transaction log, lock, and replication bursts.
- **Using large OFFSET:** later batches waste effort skipping rows and drift as rows vanish.
- **Failing to fix the cutoff:** retention boundaries drift during execution.
- **Relying solely on ascending IDs:** late-arriving historical data can bypass high-water marks.
- **Archiving and deleting without verification:** risks deleting source rows when archive objects are missing or corrupt.
- **Comparing only row counts:** misses content corruption, NULL mismatches, encoding issues, or schema drift.
- **Forgetting legal holds:** deletes data under mandatory retention.
- **Ignoring foreign keys and triggers:** a small parent batch can trigger massive child deletions.
- **Missing foreign-key indexes:** every batch scans child tables.
- **Assuming DELETE returns space to the OS:** freed space usually remains reusable only inside the DB.
- **Adding workers when logs/replicas are already choked:** worsens backlogs and contention.
- **Committing checkpoints before deleting:** jobs may skip unprocessed data.
- **Non-idempotent post-delete checkpoints:** retries create duplicate archives or skewed counts.
- **Dropping partitions when the cutoff sits mid-partition:** destroys unexpired data.
- **Treating backups as archives:** backups rarely support convenient per-record querying or restoration.
- **Never testing archive restores:** discovers format or encryption key issues only during an urgent data need.

## 27. Design and Operations Checklist

| Question | What to Confirm |
|---|---|
| What is the purpose of keeping the data? | Business, legal, and audit requirements documented |
| Which timestamp determines data age? | Timestamp semantics, timezone, and cutoff defined |
| Are there legal holds or exceptions? | Purge verifies hold status right before deletion |
| Does data require archiving or direct purging? | Archive destination and per-tier durations defined |
| Is the archive recoverable? | Manifests, checksums, encryption, and restore tests |
| Which stable keys do batches use? | Keyset/high-water mark handles late arrivals |
| Do indexes support predicates? | Execution plans and row estimates inspected |
| How do foreign keys/triggers/cascades behave? | Child indexes, deletion order, and child row volume known |
| Do batch sizes bound impact? | Logs, locks, I/O, and p95/p99 measured |
| Are checkpoints and idempotency implemented? | Job resumes cleanly after crashes |
| Could multiple workers or jobs overlap? | Clear leases/locks and claiming mechanism |
| Can partitioning drop metadata cleanly? | Entire partition expired and archive verified |
| Can replicas and CDC keep up? | Lag thresholds and throttling active |
| How is storage space reclaimed? | Internal DB reuse vs. shrink/rebuild distinguished |
| How are results reconciled? | Counts, checksums, and business invariants verified |

## 28. Decision Principles

Retention policies specify which data remains necessary and for how long; archiving preserves rarely accessed data needed for lookup; purging removes data whose retention purpose has ended. These three stages must connect through a fixed cutoff, legal-hold exclusions, manifests, and verification evidence.

For data residing within part of a table, use batches with stable keys, short transactions, proper indexes, and resumable checkpoints. For data residing completely within expired partitions, detaching/dropping or switching partitions drastically reduces work compared to row-by-row deletion. Either way, account for foreign keys, triggers, transaction logs, undo, vacuum, replication, and backups.

A sound maintenance workflow completes within defined resource budgets, never pushes online transactions past SLOs, protects unexpired data, and resumes or recovers cleanly from failures. Measuring purge throughput alongside lock waits, log generation, replica lag, I/O, and p95/p99 reveals whether the retention policy remains sustainable as data grows.

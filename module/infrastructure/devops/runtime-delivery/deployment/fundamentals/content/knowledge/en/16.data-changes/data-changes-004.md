# Migrating Historical Data in Observable Batches

When an application changes its schema or storage layout, existing data often needs to be moved to the new structure. On tables with millions of records, updating everything in a single large transaction can hold locks for too long, cause load spikes, fill up transaction logs, or leave the process unable to resume if an error occurs partway through. A safer approach is to split historical data into small batches, process each batch, persist progress, and verify results after each step.

This process is commonly called **backfill** or **batch migration**. Each batch has a defined scope, a limit on record count or processing time, and can be re-run safely. In **DEVOPS_DEPLOYMENT_FUNDAMENTALS**, migrating data in chunks helps coordinate data changes with application rollouts, keeps the system serving traffic during the migration, and provides evidence to decide whether to continue, pause, or recover.

## 1. Why Migrate Data in Chunks?

A migration that processes all data in one shot can encounter several problems:

- **Oversized transactions:** long-running transactions hold locks, grow transaction logs or undo data, and degrade application queries.
- **Sudden load spikes:** CPU, I/O, buffer pools, and replication lag can surge, slowing down user-facing workloads.
- **Hard recovery:** if the process fails near the end, you must figure out what committed and what needs to re-run.
- **Unpredictable execution time:** data volume and throughput can differ sharply between test environments and production.
- **Poor observability:** a single long-running statement fails to clearly indicate progress, processing rate, or which record caused an error.

Batch migrations break work into smaller units. Each batch can commit independently, record a checkpoint, and be retried without duplicating side effects. Teams can tune batch size, throughput, and pauses to balance completion time against system load.

Processing in chunks does not automatically guarantee correctness. You must define the source dataset, how records changing during backfill are handled, idempotency, verification methods, and completion criteria before running in production.

## 2. Defining Migration Scope and Target

Before running, describe precisely which data must be converted and what the expected outcome is.

**Data source:** the table, collection, partition, object store, or set of historical records to process. Define record selection criteria, such as records prior to a timestamp, missing a value in the new field, or belonging to specific statuses.

**Data target:** the new column, new table, new format, new storage system, or normalized structure. Every source record needs clear mapping rules to the target.

**Transformation rules:** define how to handle nulls, invalid data, measurement units, timezones, encodings, legacy enums, and exception cases. Rules must be deterministic so the same input produces the same expected output.

**Time boundary:** identify which records belong to historical data at start time and how records created or updated after that point are handled.

**Completion criteria:** not merely that the worker scanned to the end of the ID list. Verify converted record counts, records skipped with justification, remaining errors, and post-conversion data invariants.

Persist the migration logic version and run parameters such as source revision, target schema version, start time, watermark, and batch size. This makes it possible to reconstruct exactly how data was transformed if investigation is needed.

## 3. Splitting the Dataset into Batches

A batch is a subset of data processed and confirmed independently. Splitting can be done by primary key, time range, partition, tenant, or an indexed attribute.

### Key-Range Splitting

If a table has an incrementing key with a suitable distribution, ID ranges can be processed sequentially from `last_id + 1` to the next upper bound. This makes checkpointing easy and avoids re-scanning completed sections.

```text
Batch 1: id 1       to 10,000
Batch 2: id 10,001  to 20,000
Batch 3: id 20,001  to 30,000
...
```

These ranges are illustrative only. Appropriate batch sizes depend on row count, record size, indexes, transformation complexity, and database capacity. If IDs have gaps, batches can still advance by querying actual IDs within the range.

### Keyset Pagination

For large tables, keyset pagination is usually more stable than large `OFFSET` queries. Rather than skipping an ever-growing number of rows, the query fetches records with keys greater than the last checkpoint:

```sql
SELECT id, legacy_value
FROM source_records
WHERE id > :last_id
  AND id <= :high_watermark
ORDER BY id
LIMIT :batch_size;
```

Once the batch is processed and committed successfully, the checkpoint updates to the last completed ID. This works efficiently when keys are ordered and properly indexed. When using composite keys such as `(created_at, id)`, ordering and continuation predicates must include the full key to avoid skipping records sharing the same timestamp.

### Time-Based or Partition Splitting

For data partitioned by day/month or having an indexed timestamp field, migration can proceed partition by partition or by time windows. This is useful for logs, events, and historical records. Watch out for timezones, boundary conditions, and late-arriving records.

### Tenant or Business-Group Splitting

In multi-tenant systems, data can be migrated tenant by tenant or in tenant groups. This limits blast radius and eases per-customer reconciliation. However, tenant sizes vary greatly; do not assume every tenant represents equal work.

Do not choose a splitting strategy just because the query is easy to write. Batch partitioning must support reliable checkpointing, efficient querying, and load isolation.

## 4. Checkpointing to Resume After Interruption

Checkpoints record completed progress so execution can resume after worker restarts, node disconnects, or migration pauses.

A minimal checkpoint may contain:

- Migration ID and transformation logic version.
- Source range or partition being processed.
- Last completed key or next cursor.
- Watermark bounding the dataset of this run.
- Committed batch count, processed record count, and error count.
- Migration state: `pending`, `running`, `paused`, `completed`, or `failed`.
- Update timestamp and lease owner information if running in parallel.

The checkpoint must only advance after the batch's data changes have committed successfully. If the checkpoint is saved first and the data transaction fails, the next run may skip unconverted records. If data commits but the checkpoint fails to save, the batch may re-run; hence, the transformation must be idempotent.

When the database supports suitable transactions, batch data and the checkpoint can be updated in the same transaction if they share the same transaction boundary. If the checkpoint lives in another system, design so that if one side succeeds and the other fails, re-running remains safe.

With multiple workers, use leases, locks, or work partitioning to prevent two workers from unintentionally processing the same batch. Leases must have an expiration and renewal capability; if a worker dies, another worker can take over after verifying commit status.

## 5. Designing Idempotent Transformations

An idempotent operation can be executed multiple times while yielding the same final state as executing it once. This is critical because batches may be retried after timeouts or connection drops even when the database already committed.

Ways to improve idempotency:

- Update the target only when the value has not yet been converted or when the source version is newer than the processed version.
- Use stable unique keys to upsert rather than performing unguarded inserts.
- Record the migration version or processed state alongside the target record.
- Avoid incrementing counters or accumulating values without deduplication keys.
- Use transactions to update related data within the same batch.
- For operations calling external systems, use idempotency keys or appropriate outbox/inbox patterns.

For example, if `legacy_status` is mapped to `normalized_status`, the update statement can write only when the target field is still null or does not yet carry the current conversion version. When a batch re-runs, already-processed records are not altered again.

Idempotency must also account for changing source data. If a record receives a business update after being backfilled, re-running an old batch must not overwrite the newer value with results computed from a stale snapshot. Use versions, `updated_at`, row versions, or compare-and-set conditions to prevent overwriting newer changes.

## 6. Handling New Data Arriving During Backfill

In production, the application can continue creating and updating data while the historical migration runs. Scanning only once risks missing new records or state changes occurring after a batch read the source.

Common strategies:

**Bounding with a high watermark:** capture an initial data boundary, such as the maximum ID or start timestamp. Backfill processes up to that boundary; newer data is handled by a separate stream or a subsequent catch-up pass.

**Controlled dual-write:** during the transition phase, the application writes both old and new structures. Ensure both writes stay consistent, handle single-side failures, and observe discrepancies. Naive dual-writes using two non-transactional statements can cause data divergence.

**Change Data Capture (CDC):** capture changes occurring after the watermark from transaction logs or change streams and apply them to the target. Manage ordering, offsets, duplicate events, and replay capability.

**Catch-up pass:** after historical backfill completes, run one or more reconciliation passes to process new or modified records from the transition period.

**Write pause during a maintenance window:** suitable when downtime is acceptable and data needs a simple consistency point. Account for draining writers, migrating data, and verifying results.

The chosen strategy must define which source is authoritative in each phase. If both old and new structures can be updated independently without arbitration rules, the system may not know which value is correct.

## 7. Tuning Batch Size and Processing Rate

Large batches reduce coordination overhead and commit frequency, but increase transaction duration, lock scope, memory usage, and retry impact. Small batches shrink each transaction and are easier to throttle, but can raise overhead and prolong total migration duration.

Start with a conservative batch size on production-like data, measure execution time and load, and then tune. Configurable limits include:

- Maximum records per batch.
- Maximum duration per transaction.
- Number of concurrent batches.
- Caps on CPU, I/O, or connections the migration may consume.
- Sleep intervals between batches.
- Maximum rate in records or bytes per second.

If database latency rises, replication lag climbs, or lock waits exceed thresholds, the worker should throttle down or pause. Never chase high backfill speeds at the expense of degrading user-serving services.

An adaptive throttling mechanism can speed up when headroom exists and slow down when metrics cross thresholds. Whether automated or manual, throttling rules need hard bounds and safe fallback behavior if metrics go missing.

## 8. Retries, Record Errors, and Exception Handling

Not all errors should be retried identically.

**Transient errors:** timeouts, deadlocks, connection errors, or throttling can be retried with exponential backoff and jitter. Cap retry attempts and total elapsed time.

**Data errors:** invalid values, malformed encodings, or missing required information usually do not resolve on retry. Record them in an error list or dead-letter store with the reason and identifier for separate handling.

**Transformation logic errors:** wrong mappings or migration bugs require stopping the batch or the entire migration depending on scope. Do not keep processing at scale when outputs are wrong.

**Permission or configuration errors:** expired credentials, missing privileges, or misconfigured targets require halting and fixing the root cause; repeated retries will not resolve them.

If skipping failing records is permitted, track the count, IDs, error types, and resolution rules. Never skip silently, as doing so can mark a migration complete despite missing data. Quarantined records must be reconciled and resolved before final completion.

## 9. Tracking Progress and Data Quality

A migration can run for hours or days, requiring observability into both progress and system impact.

Useful progress metrics:

- Estimated total records in scope and count of processed records.
- Completed, active, and pending batch counts.
- Last completed key or watermark.
- Processing rate over time and estimated time remaining.
- Count of errored, justified-skipped, or quarantined records.
- Retry counts, failed batches, and per-batch duration.

Useful system impact metrics:

- Database CPU, memory, I/O, query latency, and lock wait time.
- Transaction log/undo growth, replication lag, and connection count.
- Serving application request latency, error rate, and saturation.
- Queue backlog, consumer lag, and rate of newly arriving data.

Do not rely solely on percentage complete as proof of correctness. A migration reporting 100% can still convert values incorrectly or miss records. Reconcile counts, grouped aggregates, and business invariants.

## 10. Post-Phase Data Reconciliation

Reconciliation verifies that target data accurately reflects source data under the transformation rules. It can be performed at multiple levels:

**Record counts:** compare source record counts in scope against corresponding target counts. Account for records validly excluded by rules and pre-existing target records.

**Per-partition or per-batch comparison:** compare counts and statuses by ID range, tenant, or time window to isolate discrepancies.

**Business aggregates:** compare monetary totals, order counts by status, event counts, or meaningful totals. Equal row counts do not prove individual row contents are accurate.

**Sampling and invariants:** sample records for field-by-field comparison; verify unique keys, referential relationships, constraints, and business rules.

**Checksums or hashes:** partition-level checksums can detect differences, provided ordering, encoding, nulls, and representations are canonicalized. Global hashes do not reveal where discrepancies lie; compute them per group to ease investigation.

Reconciliation must account for concurrent updates. If the source keeps changing, the two sides can differ at query time even when the migration is correct. Use snapshots, watermarks, or a catch-up process to compare over the same scope and logical point in time.

## 11. Example: Backfilling Order Statuses

Suppose `orders-api` has an `orders` table with a `legacy_status` field. The new version needs `normalized_status` to standardize statuses against a new set of values. The table holds tens of millions of orders while the application continues accepting orders.

The team can proceed in sequence:

1. Add `normalized_status` compatibly without dropping `legacy_status`.
2. Release an application that can read both fields and write according to defined transition rules. Clarify which field is authoritative during this phase.
3. Record the high watermark as the maximum ID when backfill begins.
4. Run a worker using keyset pagination; each batch reads an ID range up to the watermark, maps statuses, and updates the target idempotently.
5. After each batch's data commits, update the checkpoint to the last processed ID.
6. Tune speed based on database latency, lock waits, and replication lag. Reduce batch size or pause if thresholds are exceeded.
7. Track new and modified records past the watermark using dual-write or CDC; after historical backfill finishes, run a catch-up pass.
8. Reconcile counts by status, inspect samples, and verify invariants such as canceled orders not becoming "shipping".
9. Switch the application to read the new field as primary only after discrepancies fall within acceptable thresholds and consumers are compatible.
10. Retain the old field during the rollback window; remove it only in a later release once confirming no dependencies remain.

If the worker stops after updating a batch but before writing the checkpoint, the batch can re-run. Update conditions and migration versioning prevent the re-run from producing invalid state. If a record was modified by business traffic after the worker read it, version or `updated_at` checks prevent overwriting newer changes with values derived from stale data.

## 12. Pausing, Resuming, and Completing Migrations

A well-operated migration must support controlled pause/resume. When pausing, the worker should complete or roll back the current batch, persist the committed checkpoint, and release its lease. When resuming, the worker reads the checkpoint, verifies the migration version and source/target preconditions, and proceeds to the next batch.

Do not manually edit checkpoints to skip a data range without verifying the records in that range. If a partition needs re-running, ensure range identification and idempotency.

Completion criteria should include:

- All batches within the watermark scope are finished.
- Changes arising after the watermark are caught up or handled by the sync stream.
- No unclassified or unresolved data errors remain.
- Count, checksum, or invariant reconciliations meet acceptance criteria.
- Applications and consumers have switched to reading/writing the target structure as planned.
- A completion record captures results, migration version, completion time, and confirming owner or pipeline.

Mark a migration `completed` only when all criteria pass. If quarantined records remain, the status should explicitly reflect partial completion or pending resolution rather than hiding gaps.

## 13. Rollback and Recovery When Backfill Encounters Issues

Not every batch migration can be rolled back by running a reverse statement. Some transformations lose information or merge multiple source values into one target value. Before running, classify reversibility:

- **Reversible:** source values are preserved and reverse mapping loses no information.
- **Reconstructible from source:** target data can be regenerated from intact source data.
- **Not directly reversible:** transformation loses precision, deletes information, or calls external systems.

Risk mitigation measures:

- Keep source fields or tables intact throughout the rollback window.
- Take policy-compliant backups/snapshots and verify restore capability.
- Log migration version and batch ID to track which data was processed.
- Provide dry-run mode or test on a representative data copy.
- Auto-halt when error rates or discrepancy levels exceed thresholds.
- Prepare a roll-forward process if migrated data cannot be reversed.

If a mapping bug is discovered, stop the worker, identify affected batches and records, and then recover from source, run a correction migration, or restore per plan. Never keep running subsequent batches with broken logic just to reach 100% progress.

## 14. Common Mistakes When Backfilling Historical Data

**Using large OFFSET on big tables:** queries must skip increasingly more rows and progressively slow down. Prefer keyset pagination or appropriate partitioning.

**Writing checkpoints before data:** progress advances ahead of committed state, causing records to be skipped on re-runs. Update checkpoints only after batch confirmation.

**Non-idempotent transformations:** retries double values, create duplicates, or overwrite newer states. Design unique keys, versioning, and update guards.

**Ignoring concurrently arriving data:** backfill finishes while new or recently updated records remain unmigrated. Use watermarks, CDC, dual-write, or catch-up passes.

**Oversized batches or too many workers:** database locks up, I/O spikes, and user-facing traffic degrades. Tune batch size, concurrency, and throttling.

**Ignoring failed records:** migration reports complete while data is missing. Quarantine, classify, and reconcile errored records.

**Counting rows only:** counts match while values or business relationships are wrong. Add invariant checks, aggregates, and sampling.

**Dropping old structures too early:** old versions cannot roll back or consumers haven't switched. Separate contract from initial backfill.

## 15. Pre-Batch-Migration Checklist

Before running against live data, confirm:

- Source scope, target, and mapping rules are clearly documented.
- High watermark or coverage for concurrent data changes is defined.
- Batch key has a stable order and queries are properly indexed.
- Batch size, concurrency, timeouts, and throttling have been tested.
- Checkpoints advance only after batch data commits.
- Transformations are idempotent and do not overwrite newer business updates.
- Pause/resume mechanisms and proper worker privileges are in place.
- Retries distinguish transient errors from data or logic errors.
- Failed records are logged, quarantined, and have a resolution workflow.
- Metrics track progress, database impact, and application impact.
- Reconciliation covers batches/partitions and business invariants.
- Backups, recoverability, or roll-forward plans are defined.
- Source structures are retained until dependencies and the rollback window end.
- Completion criteria and confirming owner are explicitly recorded.

Migrating historical data in chunks turns a massive migration into a series of small, checkpointed, throttled, and verifiable tasks. When data scope, watermarks, idempotency, concurrent updates, and reconciliation criteria are designed upfront, teams can transform data while services keep operating, maintaining control over load and recoverability.

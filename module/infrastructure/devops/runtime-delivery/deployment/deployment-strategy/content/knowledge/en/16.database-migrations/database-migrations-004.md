# Organizing Backfills with Load Limiting, Checkpoints, and Resumability

> **Chapter:** Database Migrations  
> **Module:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY  
> **Scope:** planning batched data backfills with load limiting; choosing safe cursors and checkpoints; handling retries, per-record errors, and resume; maintaining consistency while production data continues changing; observing progress, reconciling, and completing migrations on Kubernetes or cloud systems.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain why backfills need batching and load limiting instead of running one giant update query.
2. Choose keyset/range data scanning appropriate for the primary key and table size.
3. Design checkpoints that advance only after a batch's data has committed.
4. Make backfill operations idempotent so they can rerun safely after timeouts or crashes.
5. Throttle batch size, concurrency, and rate based on database headroom.
6. Handle concurrently changing data using snapshots, watermarks, and change capture.
7. Classify errors, apply bounded retries, quarantine failing records, and resume from checkpoints.
8. Reconcile results, cut over, and clean up migrations following an auditable process.

## 2. What Is a Backfill and Why Does It Need Control?

**Backfill** is the process of reading existing data and populating, transforming, or recomputing values according to a new schema/logic. For example:

- Populating `normalized_email` for existing users.
- Generating standardized `customer_id` values from legacy data.
- Converting monetary amounts from an old unit to a new structure.
- Creating projection/read-model records for a new system.
- Adding a version or status field required by a new release.

Backfills typically run on production data while the application continues serving requests. Scanning and updating millions of rows in a single long transaction can cause locks, inflate WAL/redo logs, induce replication lag, spike I/O, exhaust connection pools, and directly impact user requests.

A controlled backfill process must balance three goals:

- **Correctness:** target data is produced accurately, without missing records or overwriting newer data.
- **Resilience:** ability to pause, restart, and resume without redoing all work.
- **Operational impact:** read/write load stays within limits without violating application SLOs.

```text
Prepare schema and data plan
              |
              v
Establish snapshot/watermark
              |
              v
Split data into partitions/chunks
              |
              v
Read a bounded batch
              |
              v
Transform + idempotent write
              |
              v
Commit data + checkpoint
              |
              v
Measure load and check results
          /             \
       Pass          Overload/error
        |                    |
        v                    v
   Next batch         Pause / throttle down
        |                    |
        +------ Resume ------+
              |
              v
Full reconciliation
              |
              v
Cutover / close migration
```

Backfill is not synonymous with schema migration. Schema migration creates or modifies structures; backfill moves existing data into those structures. The two are related, but should be executed as independently controllable stages.

## 3. Designing Before Execution

### 3.1. Define Target and Data Scope

First, specify clearly:

- Which tables, partitions, tenants, or record types are backfilled.
- Selection criteria for records to process.
- Source values and transformation rules.
- Target tables/columns and related constraints.
- How to handle NULLs, malformed data, deleted records, or invalid records.
- Whether rerunning is required if transformation logic changes.
- Completion verification criteria.

For example, if the goal is populating `normalized_email` for existing users, you must decide which emails are valid, how whitespace and casing are handled, whether the original email is preserved, and what happens if a user changes their email during backfill.

### 3.2. Estimate Scale and Duration

Gather metrics before running:

- Total number of eligible rows.
- Average row and index size.
- Fraction of rows actually requiring writes.
- Safe read/write throughput during execution hours.
- Transformation time per row.
- Expected replication lag and log volume.
- Creation rate of new records.
- Maintenance windows or off-peak hours, if any.

Rough estimate:

```text
T_backfill ≈ N_rows / effective_rows_per_second

effective_rows_per_second =
  min(read_capacity, transform_capacity, write_capacity)
```

For example, with 12 million rows to process and a safely measured throughput of 4,000 rows/second:

```text
T ≈ 12,000,000 / 4,000
  = 3,000 seconds
  ≈ 50 minutes
```

This is only an ideal estimate. Add time for pauses, retries, throttling, checkpoints, reconciliation, and periods of elevated production workload. Never take maximum staging speed as safe production throughput.

### 3.3. Define Stop Conditions Before Starting

Document thresholds in advance:

- DB CPU or I/O exceeds threshold for a sustained period.
- Application query latency/p95/p99 rises past SLO.
- Connection pool or lock wait increases abnormally.
- Replica lag exceeds the allowed limit.
- WAL/binlog/transaction logs grow rapidly or storage runs low.
- Application error rate increases.
- Backfill encounters a data error rate exceeding threshold.

Each threshold must map to an action: reduce batch size, reduce concurrency, pause, or abort. Having dashboards without an on-call responder and action rules does not constitute real load limiting.

## 4. Splitting Data into Safe Chunks

Do not process an entire table in a single transaction. Split into small chunks so each batch has bounded execution time, lock scope, and log volume.

### 4.1. Keyset Pagination Instead of OFFSET

For tables with an ascending primary key, a simple approach reads rows with IDs greater than the last cursor:

```sql
SELECT id, legacy_value
FROM source_table
WHERE id > :last_committed_id
  AND id <= :high_watermark
ORDER BY id
LIMIT :batch_size;
```

After each successful chunk, the cursor advances to the last committed ID. This avoids the growing cost of `OFFSET` on large tables and suffers less positional drift when new rows are inserted.

Do not use `OFFSET 5000000 LIMIT 1000` in a long loop when keyset pagination is possible. The database may have to read and discard millions of rows before reaching large offsets.

### 4.2. Cursors Must Have a Stable, Unique Order

If the table lacks an ascending key, use a composite key such as `(created_at, id)`:

```sql
SELECT id, created_at, legacy_value
FROM source_table
WHERE (created_at, id) > (:last_created_at, :last_id)
  AND (created_at, id) <= (:high_created_at, :high_id)
ORDER BY created_at, id
LIMIT :batch_size;
```

The trailing key must make the ordering unique. Using `created_at` alone can skip or duplicate rows when multiple records share a timestamp. The cursor requires an appropriate index so queries do not degrade into full scans.

With random UUIDs, do not assume UUIDs reflect creation order. You can use a stable composite key, range/hash partitioning, or a pre-built partition list. Define how to detect records inserted after the cursor has passed their position.

### 4.3. Choosing a High-Watermark

At the start, record the scan boundary, called the high-watermark. For example, with an ascending ID, capture the maximum ID at start time:

```sql
SELECT MAX(id) AS high_watermark
FROM source_table;
```

Workers only scan up to that watermark during the historical backfill pass. This keeps the scope from expanding indefinitely while the application continuously creates new records.

However, a simple high-watermark is only safe when keys and insertion rules align. With pre-allocated IDs committed late, a row with an ID below the watermark may appear after the cursor has already passed. For data modified or deleted concurrently, use a consistent snapshot or change data capture (CDC) to capture changes occurring during the scan.

### 4.4. Partitioning Work

For very large tables, split into partitions/ranges so multiple workers can run in a controlled manner:

- By ID range: 1–1 million, 1–2 million, etc.
- By tenant/account if data is naturally partitioned.
- By physical partition or shard.
- By hash bucket if keys lack a suitable order.

Each partition needs its own checkpoint. Never let two workers own the same partition simultaneously unless a subrange splitting mechanism is explicitly defined. Avoid spawning too many workers that overwhelm the database, as total concurrency is the true load.

### 4.5. Chunk Size Should Not Be Chosen by Row Count Alone

A 1,000-row batch may be light on a narrow table, yet heavy on rows containing large JSON or CPU-intensive transforms. Monitor:

- Rows per batch.
- Estimated bytes read/written.
- Query and transaction duration.
- Number of updated indexes.
- Row locks and lock duration.
- Generated log/WAL volume.

You can start with 100–500 rows, measure duration and load, then scale up gradually. This is an illustrative starting point; production batch sizes must rely on testing and actual headroom.

## 5. Checkpoints: Remembering Exactly Where to Resume

Checkpoints save completed progress so workers can resume after crashes, deployments, timeouts, or pauses.

### 5.1. Fields to Include in a Checkpoint

A checkpoint record can contain:

| Field | Meaning |
|---|---|
| job_id | Unique identifier of the backfill run |
| partition_id | Partition/range the worker is processing |
| cursor_value | Last successfully committed cursor |
| high_watermark | Historical data boundary for the run |
| snapshot/CDC position | Snapshot mark or offset/LSN for reconciliation |
| transform_version | Transformation logic version |
| schema_version | Target schema version |
| status | pending, running, paused, completed, failed |
| rows_scanned | Total rows read |
| rows_written | Total rows written |
| rows_skipped | Rows skipped for a reason |
| rows_failed | Failed rows |
| updated_at | Timestamp when checkpoint was updated |
| lease_owner/epoch | Worker owning the partition and fencing token |

Do not store just a `last_id` variable in process memory. When the process dies, that variable disappears; upon restart, the worker will not know where to resume.

### 5.2. Critical Rule: Checkpoints Must Not Get Ahead of Data

Checkpoints must only advance after all data changes for the batch have committed successfully.

If data and checkpoints reside in the same database, update both in the same transaction:

```text
BEGIN

  read batch after cursor
  transform batch
  idempotently write target data
  update checkpoint to batch end cursor

COMMIT
```

If checkpoints live in a different store, an atomic transaction spanning both cannot be assumed. Then a safe ordering is required:

1. Write target data idempotently.
2. Confirm data commit.
3. Save checkpoint.
4. If a crash occurs between steps 2 and 3, the batch will rerun; idempotency must prevent duplicate side effects.

Never write the checkpoint before writing data. If a crash occurs in between, the worker will skip unprocessed data.

### 5.3. Checkpoint per Batch, Not per Row Unless Needed

Per-row checkpointing creates heavy write overhead and slows the job down. Checkpointing at the end of each batch is usually a sensible balance. If batches are too large, a crash forces replaying lots of work; reduce batch size to bound replay work.

A checkpoint should only reflect the final cursor of a fully committed batch. If a failing row is quarantined, record the error state and handling rule before advancing the cursor past that row.

### 5.4. Checkpoints Must Be Tied to Transform Version

If transformation logic changes midway, do not resume the same checkpoint as if data were processed with the same rules. Record `transform_version` and `schema_version` to:

- Reject resume if versions are incompatible.
- Start a new job with a new ID/version if recomputation is needed.
- Identify which rows were processed by old logic.
- Plan controlled reprocessing.

If rerunning the entire dataset with new logic is needed, create a new job/version or mark versions on each target row. Never delete old checkpoints before archiving audit records.

## 6. Idempotency: Rerunning Without Duplicate Results

A good backfill must tolerate a batch executing multiple times. This is **idempotency**: rerunning the same input causes no unintended extra effects.

### 6.1. Using Upserts on Natural/Unique Keys

Example creating a projection by `source_id`:

```sql
INSERT INTO target_table (source_id, normalized_value, transform_version)
VALUES (:source_id, :normalized_value, :transform_version)
ON CONFLICT (source_id)
DO UPDATE SET
  normalized_value = EXCLUDED.normalized_value,
  transform_version = EXCLUDED.transform_version;
```

This is illustrative PostgreSQL syntax. On other DBMSs, use `MERGE` or the equivalent upsert mechanism. The unique key must accurately reflect a one-source-to-one-target relationship.

### 6.2. Avoiding Overwriting Newer Data

A simple upsert can lose data if the application writes newer values into the target table during backfill. Use versions, source timestamps, or conditional updates:

```sql
-- Pseudocode: update only if source version is newer than target version
UPDATE target_table
SET normalized_value = :value,
    source_version = :source_version
WHERE source_id = :source_id
  AND source_version <= :source_version;
```

Define version/timestamp comparison rules and how concurrent updates are handled. Timestamps generated by multiple services can suffer clock skew; sequences/versions managed by the data source are usually more reliable. Without versions, row locking or compare-and-set mechanisms may be required.

### 6.3. Do Not Emit Non-Idempotent Side Effects from Backfill

Backfills generally should not send emails, charge payments, trigger webhooks, or emit business events as if a user just acted. If projections must be updated or events published downstream, use dedicated events with stable IDs, outbox/idempotency keys, and consumer deduplication.

Do not call production endpoints just to replay an effect that already occurred. Separate data transformation from business side effects.

### 6.4. Per-Record Idempotency Keys

A key can be built from job, transform version, and source ID:

```text
idempotency_key =
  job_id + ":" + transform_version + ":" + source_id
```

This key identifies a logical processing unit. If `transform_version` changes, decide whether it represents a fresh recomputation or a completed record needing no update.

## 7. Maintaining Consistency While Production Data Keeps Changing

This is the hardest part of online backfills. While workers scan history, the application continues inserting, updating, or deleting data. Without a synchronization strategy, target data can become both incomplete and stale.

### 7.1. Snapshot + CDC Strategy

A common pattern:

1. Take a consistent snapshot/watermark at time T0.
2. Begin capturing the change log/CDC from the corresponding position.
3. Backfill data present in the snapshot.
4. Apply changes occurring after T0 in order/by version.
5. Reconcile and confirm CDC has caught up.
6. Switch application reads/writes to the new structure once criteria are met.

```text
T0: Snapshot + CDC position
 |
 +--> Backfill history in chunks -------------------+
 |                                                  |
 +--> Capture inserts/updates/deletes after T0      |
                 |                                  |
                 +--> CDC buffer/apply -------------+
                                                    |
                                                    v
                                         Reconcile / catch up
                                                    |
                                                    v
                                            Cutover read path
```

The snapshot must align cleanly with the CDC position. Taking the snapshot first and starting CDC afterward can miss changes occurring between the two steps. Use database-supported snapshot/CDC mechanisms or a proven process to establish a consistent boundary.

### 7.2. Dual-Write During Transition

Another option is having the application write both old and new schemas temporarily. This requires care:

- Both writes need a transaction boundary or reliable outbox.
- Retries must not create duplicates.
- When one write succeeds and the other fails, a repair mechanism is needed.
- Reading services must know which source is authoritative.
- Do not maintain dual-writes longer than necessary.

Direct dual-writes from the application can leave one side updated and the other not. If chosen, include reconciliation and drift detection metrics. For complex systems, CDC or an outbox is often easier to keep ordered.

### 7.3. Handling Updates and Deletes During Backfill

For example, a worker reads a user row with an old email while the user changes their email. If the backfill writes the value computed from the old snapshot after the application writes the new value, the result can regress.

Solutions:

- Use source versions or `updated_at`/sequences to apply only newer data.
- Apply CDC after the snapshot to overwrite in order.
- Use compare-and-set conditions.
- Handle tombstones for deleted rows so stale CDC/backfill does not resurrect rows.
- Do not assume a single ID scan covers all mutation types.

### 7.4. Do Not Use `updated_at` as the Sole Cursor If It Can Change

If the cursor is `updated_at`, an already-processed row can be updated and shift past the cursor; other rows sharing a timestamp can also be missed without a tie-breaker. For historical backfills, pick an immutable key to scan and use CDC/versions for changes. If timestamps are unavoidable, use a unique composite cursor and a clear snapshot boundary.

## 8. Load Limiting: Batch Size, Concurrency, and Throttling

The goal is for backfill to consume only remaining headroom without starving online workloads.

### 8.1. Three Main Control Knobs

- **Batch size:** rows/bytes processed per batch.
- **Concurrency:** number of concurrent batches/workers.
- **Rate limit:** batch launch rate or rows written per second.

Total load is not just worker count. For example, 8 workers at 500 rows/batch can touch 4,000 rows simultaneously plus numerous queries/connections. Limit aggregate load at the job or database level, not solely per Pod.

### 8.2. Throttling by Database Signals

| Signal | Meaning | Action on abnormal spike |
|---|---|---|
| DB CPU | Database CPU utilization | Reduce concurrency or batch size |
| Read/write IOPS | Storage load | Slow down, shift execution window |
| Query p95/p99 | Impact on app queries | Pause or throttle |
| Lock wait/deadlock | Lock contention | Reduce batch size, shorten transactions |
| Connection pool | Remaining connection capacity | Reduce workers/concurrency |
| WAL/binlog/redo | Generated log volume | Cap write rate |
| Replica lag | Replication delay | Reduce writes or pause |
| App error rate | User-facing impact | Halt backfill and investigate |

Set thresholds against production baselines. For instance, if app p95 is already near SLO or replica lag is climbing, do not speed up backfill just because the job seems slow.

### 8.3. Adaptive Throttling

Speed can adjust via a feedback loop:

```text
If DB CPU, app latency, lock wait, or replica lag exceeds threshold:
    reduce concurrency / reduce batch rate
    if hard limit exceeded:
        pause job

If metrics stay stable below lower threshold for an interval:
    gradually step up rate

Always enforce max_batch_size, max_workers, and max_rows_per_second.
```

Use hysteresis: scale-down and scale-up thresholds should not be identical, preventing rapid toggling as metrics oscillate around a point. Scale up slowly, throttle down quickly on signs of overload.

### 8.4. Time-Based and Load-Based Throttling

Combine:

- Schedules favoring off-peak hours.
- Hard rate limits to never exceed maximum QPS.
- Adaptive throttling based on DB health.
- Automatic pauses during peak windows.
- Per-partition/shard concurrency limits.

Off-peak schedules are only an auxiliary layer. If unexpected traffic spikes occur, adaptive throttling must still slow down.

### 8.5. Avoiding Long Transactions and Broad Locks

- Keep each batch in a short transaction.
- Do not hold transactions open during API calls or slow transforms.
- Do not lock the whole table when only batch rows need locking.
- Create indexes using DB-appropriate methods, avoiding concurrent builds under heavy load if unsupported.
- Inspect execution plans before running on large tables.
- Consider `SKIP LOCKED` or row claiming only when semantics and DB support it, ensuring no permanent skips.

Never sleep while holding a transaction or row lock. Commit first, then sleep between batches.

## 9. Retries, Per-Record Errors, and Resumability

A long backfill will inevitably encounter timeouts, deadlocks, network glitches, constraint errors, or malformed data. Distinguish transient errors from permanent errors.

### 9.1. Error Classification

| Error category | Examples | Handling |
|---|---|---|
| Transient | Timeout, connection reset, deadlock | Retry with exponential backoff and jitter |
| Throttling | DB busy, rate limit | Slow down, retry after waiting |
| Data validation | Invalid value, missing required field | Quarantine record and log reason |
| Constraint/business | Unique or invariant violation | Investigate, do not retry infinitely |
| Schema/config | Missing column, wrong permissions | Pause job, fix config, then resume |
| Programming | Recurring transform bug | Halt or quarantine, fix code/version |
| Resource exhaustion | OOM, disk full, exhausted connection pool | Pause, scale down resources, address root cause |

### 9.2. Bounded Exponential Backoff

Illustrative strategy:

```text
delay = min(base_delay × 2^attempt, max_delay)
actual_delay = random(delay × 0.5, delay × 1.5)
retry only while attempt < max_attempts
```

Jitter prevents multiple workers from retrying in lockstep after an outage. Set both maximum retry duration and max attempt counts; never infinitely retry a permanent data error.

### 9.3. Dead-Letter/Quarantine for Failing Records

If some rows fail while the rest of the batch is valid, write failures to a quarantine table:

- `job_id` and `partition_id`.
- Source primary key.
- `transform_version`.
- Sanitized `error_code` and `error_message`.
- Retry count.
- Detection timestamp.
- Manual remediation status.

Do not dump full sensitive payloads into error logs. Policy must specify whether the batch advances the cursor past a failing row once quarantined or halts. If advancing past it, the failed row must be tracked as an incomplete migration item with a reprocessing workflow.

### 9.4. Resuming After Crash

When a worker restarts:

1. Read job metadata and checkpoint.
2. Verify transform/schema version compatibility.
3. Confirm the partition lease does not belong to another worker.
4. Read the batch following the committed cursor.
5. Rerun the batch if the prior commit/checkpoint did not complete.
6. Emit resume and replayed-row metrics.
7. Continue until the high-watermark or completion state.

Do not pull cursors from console logs or manually updated environment variables. The checkpoint in authoritative storage is the source of progress truth.

### 9.5. Leases and Fencing with Multiple Workers

A worker may hang without dying; the orchestrator might reassign its partition to a new worker. If the stale worker wakes up, two workers could write concurrently.

Use time-bounded leases and epochs/fencing tokens:

- Worker claims a partition and receives an epoch.
- Every write/checkpoint verifies the epoch is still valid.
- An expired-lease worker is blocked from committing.
- A new worker acquires a lease with a higher epoch.
- Unique constraints/idempotency remain the final safety net.

In-process memory locks alone do not protect across multiple Pods or regions.

## 10. Job State Model and Control

A backfill job should have explicit states:

| State | Meaning | Common transitions |
|---|---|---|
| CREATED | Job declared | VALIDATING |
| VALIDATING | Checking schema, permissions, and scope | READY or FAILED |
| READY | Ready to start | RUNNING |
| RUNNING | Processing batches | PAUSED, COMPLETED, or FAILED |
| PAUSED | Intentionally paused/throttled | RUNNING |
| COMPLETED | Scanned and reconciled cleanly | CLOSED |
| FAILED | Unrecoverable error | May resume after fix per policy |
| CANCELLED | Cancelled by decision | Requires resume procedure or new job |

Pause differs from cancel. Pause retains checkpoints and allows resuming. Cancel stops the job; committed data remains and requires evaluation before rerunning.

Pause/resume/cancel actions must be audited: who acted, timestamp, reason, job version, and checkpoint at action time.

## 11. Example Pseudocode for a Backfill Worker

The example below illustrates keyset pagination, batch transactions, idempotent upserts, and checkpoints. Replace DB functions with your actual DBMS APIs.

```javascript
async function runBackfill(jobId, partitionId) {
  const job = await loadJob(jobId);
  assertCompatibleTransform(job.transformVersion);
  const lease = await acquirePartitionLease(partitionId);

  try {
    let checkpoint = await loadCheckpoint(jobId, partitionId);

    while (checkpoint.cursor < checkpoint.highWatermark) {
      await assertLeaseValid(lease);

      const batch = await readNextBatch({
        partitionId,
        after: checkpoint.cursor,
        through: checkpoint.highWatermark,
        limit: job.batchSize
      });

      if (batch.length === 0) {
        break;
      }

      const transformed = batch.map(transformRecord);
      const nextCursor = batch[batch.length - 1].id;

      await db.transaction(async (tx) => {
        await upsertIdempotently(tx, transformed);
        await saveCheckpoint(tx, {
          jobId,
          partitionId,
          cursor: nextCursor,
          transformVersion: job.transformVersion,
          leaseEpoch: lease.epoch
        });
      });

      checkpoint.cursor = nextCursor;
      await publishProgressMetrics(jobId, batch.length);
      await throttleAccordingToDatabaseHealth();
    }

    await markPartitionScanned(jobId, partitionId);
  } finally {
    await releaseLease(lease);
  }
}
```

This is pseudocode and does not handle every error or concurrency case. In real implementations:

- `readNextBatch` requires an indexed query and unique cursor.
- `transformRecord` must clearly validate input versions and handle bad data.
- `upsertIdempotently` must avoid overwriting newer data.
- `saveCheckpoint` must share the write transaction if in the same DB.
- If checkpoint storage is external to the DB, design safe replay ordering (commit data before checkpoint).
- `assertLeaseValid` must be enforced at commit/checkpoint time, not just checked once at loop start.
- `throttleAccordingToDatabaseHealth` needs hard limits and pause capability.
- The job must have an explicit high-watermark or snapshot/CDC boundary.

### 11.1. Example Load-Limiting Configuration

```yaml
backfill:
  jobId: normalize-customer-v3
  batchSize: 300
  maxWorkers: 2
  maxRowsPerSecond: 600
  maxBatchDurationSeconds: 5
  retry:
    maxAttempts: 5
    baseDelayMilliseconds: 250
    maxDelaySeconds: 30
  throttle:
    maxDatabaseCpuPercent: 65
    maxReplicaLagSeconds: 20
    maxApplicationP95Milliseconds: 250
  checkpoint:
    everyBatch: true
    store: database
```

Numbers are illustrative only. Choose based on baselines, SLOs, replication topology, and actual load. Never copy config straight to production without measuring headroom. Replica lag thresholds must match RPO and downstream systems; CPU thresholds do not replace monitoring locks, I/O, and latency.

## 12. Running Backfills on Kubernetes or Cloud

Backfills can run as Jobs, CronJobs, worker Deployments, or orchestrated workflows. Choose based on runtime, resumability, and coordination needs.

### 12.1. Kubernetes Job

A Job can run a worker to completion:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: normalize-customer-backfill
  namespace: data-migrations
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 14400
  template:
    spec:
      restartPolicy: Never
      serviceAccountName: backfill-worker
      containers:
        - name: worker
          image: registry.example.com/data-backfill@sha256:REPLACE_WITH_DIGEST
          args:
            - run
            - --job-id=normalize-customer-v3
            - --partition=0
          env:
            - name: BACKFILL_CONFIG
              value: /etc/backfill/config.yaml
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

This manifest only illustrates packaging the worker. Add volumes/configs, secrets via a secret manager, network policies, security contexts, observability, and partition creation. Setting `backoffLimit: 0` avoids Kubernetes blindly restarting tasks; the application can still resume from checkpoints when a new Job is created. Other policies can be used if the worker handles SIGTERM, checkpoints, and retries properly.

### 12.2. Do Not Substitute Restart Policy for Checkpointing

Kubernetes can restart a Pod, yet has no knowledge of which batches committed. Workers must store checkpoints independently of container filesystems. Never write the sole cursor to a file inside an ephemeral container and expect it to survive Pod replacement.

Upon receiving SIGTERM or preemption:

1. Stop fetching new batches.
2. Complete or roll back the current transaction within the grace period.
3. Commit the checkpoint if the batch succeeded.
4. Release the lease if possible.
5. Exit before the Pod is killed.

If a Pod is killed abruptly, the subsequent run must still replay safely.

### 12.3. Cloud Batch/Orchestration

In the cloud, container jobs, workflow engines, or batch services can be used. Regardless of tooling, core principles remain unchanged:

- Stable Job IDs and partition IDs.
- Checkpoints stored in durable databases/storage.
- Secrets pulled from secret managers/workload identity.
- Throttling by DB health.
- Bounded retries and quarantine.
- Per-job metrics, logs, and auditing.
- Pause/resume/cancel controls and accountable owners.

If orchestration retries an entire task, the worker must be idempotent. Never rely on the platform guaranteeing exactly-once execution.

## 13. Reconciliation and Completion Verification

A backfill is not finished simply because the cursor reached the high-watermark. Prove that target data is accurate and concurrent changes were applied.

### 13.1. Count Checks

Compare:

- Eligible rows in the snapshot.
- Scanned rows.
- Successfully written rows.
- Intentionally skipped rows.
- Errored/quarantined rows.
- Missing or duplicated rows in the target table.

Equal counts do not prove content accuracy, yet discrepancies must be explained.

### 13.2. Content and Invariant Checks

Use:

- Counts per partition/tenant.
- Checksums/hashes by range or data group.
- Comparing transformed values between source and target on a representative sample.
- Checking unique constraints and foreign keys.
- Validating NULLs, formats, enums, and business invariants.
- Reconciliation by CDC offset/watermark.
- Confirming no pending/quarantined rows remain outside policy.

Checksums must standardize ordering, encoding, and NULL handling. Avoid hashing an entire table in one heavy query during peak hours when range-splitting and load limiting are possible.

### 13.3. Post-CDC Reconciliation

If using CDC, verify:

- Consumers have applied through the target offset/LSN.
- No backlog exceeds threshold.
- Events were neither dropped nor processed out of order.
- Deletes/tombstones are reflected.
- No stale updates overwrote newer updates.
- Source and target numbers match at the defined watermark.

### 13.4. Cut Over Only with Evidence

Before switching the read path or stopping writes to the old schema:

1. Historical backfill is complete.
2. CDC/dual-write has caught up.
3. Count and content reconciliation pass.
4. New application reads target data accurately.
5. Old and new versions remain compatible during mixed-version execution.
6. A rollback/forward-fix plan exists if cutover fails.
7. Data owner and service owner approve.

Do not drop old columns/tables immediately once backfill finishes. Use Expand–Migrate–Contract: add new structures, backfill, switch reads, stop writing old structures after verification, and only then contract/drop in a separate release.

## 14. Backfill Incident Runbook

### Scenario A — Database Overloaded

Symptoms: DB CPU/IOPS spike, query latency and app p95 rise, high lock waits.

1. Pause workers or reduce rate/concurrency.
2. Identify queries/partitions generating heavy load.
3. Inspect open transactions and locks.
4. Wait for metrics to return to safe zones.
5. Resume from committed checkpoints.
6. Lower batch size or shift schedule.
7. Monitor application SLOs after resuming.

Do not increase batch size to "get it over with" when the DB is overloaded.

### Scenario B — Worker Crashes After Writing Data but Before Checkpointing

1. Identify the last committed batch.
2. Resume from the old checkpoint.
3. The batch may rerun.
4. Upsert/idempotency prevents duplicate data.
5. Check row counts and transform versions after replay.

This is why data must be written before checkpoints when two stores lack a shared transaction.

### Scenario C — A Row Violates Constraints

1. Identify the source key and error code.
2. Determine if the error is retryable or invalid data.
3. If permanent, write to quarantine with the reason.
4. Advance cursor only if policy allows and the error is tracked.
5. Establish a remediation/reprocessing workflow.
6. Do not mark the job complete if unresolved quarantined items exceed acceptance criteria.

### Scenario D — Transform Logic Changes Mid-Job

1. Pause the job.
2. Compare `transform_version` in code and checkpoints.
3. Do not continue with the new version if semantics are incompatible.
4. Identify data already written under the old version.
5. Create a new reprocess/versioned job or compensating migration.
6. Reconcile and record the relationship between both runs.

### Scenario E — Replication Lag Exceeds Threshold

1. Reduce write rate or pause backfill.
2. Check WAL/binlog throughput and replica health.
3. Do not promote/fail over to a replica failing RPO.
4. Resume when lag drops and sufficient headroom returns.
5. Reconcile CDC position so no changes are missed.

## 15. Lab: Backfilling a Normalized Column on the `customer` Table

**Context:** Table `customer` has 20 million rows. The new release needs column `normalized_email` for search. The application continues allowing users to change emails during backfill. The database has one primary and two read replicas; target replication lag is under 15 seconds. Operations wants to run workers on Kubernetes during off-peak hours.

### Tasks

1. Design an Expand migration adding the column and index without breaking the old app.
2. Select a stable cursor, high-watermark, and method to handle pre-allocated IDs committed late.
3. Decide between snapshot + CDC, dual-write, or version guards to capture concurrent email changes.
4. Define per-partition checkpoints: job ID, cursor, watermark, transform version, schema version, and lease epoch.
5. Pick initial batch size, max workers, and max rows/second based on headroom.
6. Set pause thresholds when DB CPU, app p95, lock waits, or replica lag exceed limits.
7. Write an idempotent upsert that never overwrites newer emails.
8. Simulate a crash after committing data but before saving the checkpoint.
9. Simulate deadlocks, timeouts, and an invalid email row; define retry/quarantine handling.
10. Reconcile counts, NULLs, per-partition checksums, and CDC watermark.
11. Confirm the new application reads target data accurately before cutover.
12. Write a rollback/forward-fix plan and contract/drop conditions for the old column.

### Test Configuration Table

| Parameter | Test value | Verification method |
|---|---|---|
| Total eligible rows | 20,000,000 | Snapshot count |
| Initial batch size | 300 | Measure time/locks per batch |
| Max workers | 2 | Based on DB headroom |
| Max rows/second | 600 | Monitor DB and app SLOs |
| Replica lag pause | 15 seconds | Replication metrics |
| Transform version | v1 | Stored in job/checkpoint |
| Checkpoint | Every batch | Verify transaction |
| Retry | 5 attempts with backoff | Error classification |
| Quarantine | Yes | Track and reprocess |
| Cutover | Post-reconciliation | Data owner approval |

Numbers are starting points for the lab, not universal production recommendations. Tune using measurements from a similar environment and actual headroom.

### Resume Test Matrix

| Stopping point | Data committed? | Checkpoint advanced? | Outcome on resume |
|---|---|---|---|
| Before reading batch | No | No | Reads batch normally |
| During transform | No | No | Reruns batch |
| Inside transaction before commit | No | No | Transaction rolled back, reruns |
| After joint commit with checkpoint | Yes | Yes | Starts next batch |
| Data committed, external checkpoint not saved | Yes | No | Replays batch, upsert is idempotent |
| After checkpoint saved | Yes | Yes | Starts from new cursor |

### Self-Check Questions

1. **Why is keyset pagination better than OFFSET for large tables?**  
   *Keyset uses a cursor/index to continue after processed keys, avoiding skipping an ever-growing number of rows.*

2. **Should checkpoints be saved before or after data?**  
   *Advance checkpoints only after batch data commits; if in the same database, update within the same transaction.*

3. **Why must backfills be idempotent?**  
   *Workers may replay batches after crashes or timeouts; idempotency prevents duplicates and enables safe resume.*

4. **Does a high-watermark automatically capture all inserts/updates occurring during execution?**  
   *No. Snapshots/CDC, version guards, or other mechanisms are needed to catch concurrent changes and late-committed inserts.*

5. **When replica lag exceeds threshold, should you increase or decrease speed?**  
   *Slow down or pause to protect replication and RPO.*

6. **Does the cursor reaching the high-watermark mean the migration is complete?**  
   *No. You still must process CDC, quarantine items, and reconcile counts, content, and invariants before cutover.*

## 16. Backfill Operations Checklist

**Before running**

- [ ] Scope, transform rules, schema version, and high-watermark defined.
- [ ] Snapshot/CDC or mechanism to capture concurrent changes in place.
- [ ] Cursor has unique ordering and an appropriate index.
- [ ] Batch size, concurrency, rate limit, and pause thresholds configured.
- [ ] Transform is idempotent and produces no unintended business side effects.
- [ ] Checkpoints, partition leases, and fencing designed.
- [ ] Backups/restores or data recovery plan ready.
- [ ] Dry-run tested on representative data.

**During execution**

- [ ] Monitor rows scanned/written/skipped/failed.
- [ ] Monitor DB CPU, IOPS, query latency, lock waits, and connection pools.
- [ ] Monitor WAL/binlog, replication lag, and storage.
- [ ] Adaptive throttling reduces load when thresholds are exceeded.
- [ ] Checkpoints advance only after commit.
- [ ] Retries are bounded; permanent errors are quarantined.
- [ ] Leases prevent two workers from owning the same partition.
- [ ] Pause/resume/cancel actions are audited.

**Before cutover**

- [ ] High-watermark reached and CDC caught up.
- [ ] No unresolved or unaccepted errors/quarantined rows remain.
- [ ] Counts, checksums, and business invariants pass.
- [ ] New application reads target data accurately.
- [ ] Old and new versions remain compatible during the transition.
- [ ] Rollback/forward-fix plan and data owner approval ready.

**After cutover**

- [ ] Monitor read/write errors and business metrics.
- [ ] Retain old structures during the verification period.
- [ ] Do not drop old columns/tables in the same backfill step.
- [ ] Archive checkpoints, audit logs, transform versions, and reconciliation results.
- [ ] Clean up worker resources and temporary secrets per policy.

**Conclusion:** production backfills must be organized as load-limited, resumable jobs. Partition data with stable cursors/partitions, advance checkpoints only after commits, make every batch idempotent, and throttle according to database headroom. When data continues changing, combine snapshots with CDC or verified version/dual-write mechanisms. Cut over only after catching up on changes, resolving errors, and reconciling data; the cursor reaching the high-watermark alone does not prove a migration is complete.

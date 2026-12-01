# Batch Bulk Update and Delete Queries

Long-running systems regularly need to update or delete large volumes of data: marking expired records, normalizing statuses, archiving historical data, purging processed queues, or deleting data under retention policies. A single UPDATE or DELETE statement expresses the task concisely, yet when scope reaches millions of rows, a long-running transaction can hold locks for extended periods, generate massive log volume, spike I/O, pressure memory, slow down replicas, and degrade online transactions.

Breaking work into small batches (batching) limits how much data is processed per transaction, creates frequent commit points, and enables rate throttling based on system health. However, batching must be designed carefully. If each batch re-scans the entire table, picks rows without deterministic order, repeatedly updates the same records, or writes checkpoints at the wrong moment, total cost can be even higher than a single large operation.

Within DATABASE_PERFORMANCE, this lesson covers designing batched UPDATE/DELETE operations based on load measurements, execution plans, indexes, and transaction mechanisms. The focus is on bounding each batch's scope, preserving crash-resumability, coexisting with online workloads, and verifying correctness after completion.

## 1. Why Split Large UPDATEs and DELETEs into Batches?

A single large transaction can create multiple pressures simultaneously:

- **Locks and contention:** the transaction holds locks on many rows or pages for a long time; other transactions wait or hit deadlocks.
- **Transaction log, WAL, or undo:** every change must be logged for recovery, rollback, replication, or MVCC. An oversized batch can cause sudden log spikes.
- **I/O and checkpoints:** modifying or deleting many data pages increases data writes, log flushes, and checkpoint work.
- **MVCC and old-version cleanup:** in engines using row versioning, long transactions or old snapshots can prevent reclaiming obsolete versions.
- **Replication lag:** log generation rate exceeding replica apply rate drives up replication delay.
- **Memory and temporary resources:** update plans involving joins, sorts, or large key sets may require large memory grants or spill.
- **Rollback and recovery:** if an error occurs near the end of the transaction, the DB may have to roll back a huge volume of changes, extending recovery time.
- **User impact:** consumed CPU, I/O, and log bandwidth can push online query p95/p99 upward.

Batching breaks a large job into smaller transactions. After each batch, the system can commit, release most transaction locks, record progress, and pause so other workloads can use resources.

For example, instead of deleting 5 million historical records in one transaction, you can delete groups of 2,000 rows, commit, check system health, and continue. The number 2,000 is only an illustrative starting point; actual size must be measured against your data, indexes, hardware, and system load.

### Batching Does Not Automatically Reduce Total Work

Batching primarily controls transaction size and load pacing. The total number of rows modified, index entries updated, and log volume written fundamentally remain. Each batch also adds its own overhead such as parse/execute, commit, checkpoint updates, and orchestration.

If batches are too small, commit and orchestration overhead can dominate. If batches are too large, transactions still hold locks too long, generate large logs, and cause load spikes. The goal is picking a size large enough for good throughput yet small enough to keep latency, logs, lock waits, and replication lag within limits.

## 2. Defining the Target Dataset Precisely

Before designing a batch loop, define the business predicate and data scope. A safe statement must specify which rows are allowed to be updated or deleted, which conditions exclude still-active data, and how new records arriving while the job runs are handled.

For example, deleting events past retention:

```sql
DELETE FROM events
WHERE occurred_at < :retention_cutoff;
```

The predicate above scopes the dataset by time, yet does not define how to split batches. A stable key is needed to chunk and resume the work.

### Counting and Estimating Before Running

Before modifying data, estimate scale and inspect distribution:

```sql
SELECT COUNT(*)
FROM events
WHERE occurred_at < :retention_cutoff;

SELECT
    MIN(event_id) AS min_id,
    MAX(event_id) AS max_id
FROM events
WHERE occurred_at < :retention_cutoff;
```

COUNT on a large table also has a cost; consider run timing, existing statistics, or DBMS-supported estimation methods. A count taken at one point does not guarantee the row set stays constant once the job starts if the application is still writing data.

Define:

- Exact predicate and cutoff parameters.
- Expected row count, data size, and key distribution.
- Primary key or unique key used to select each batch.
- Relevant indexes, foreign keys, triggers, and cascades.
- Required processing order, such as child tables before parent tables.
- Whether new data can appear during execution.
- Stopping conditions, completion deadline, and resource limits.

### Predicates Must Preserve Business Meaning

Never drop an important predicate just to make batching easier. For example, a job permitted to delete only cancelled orders past retention must retain both predicates:

```sql
DELETE FROM orders
WHERE status = 'CANCELLED'
  AND cancelled_at < :retention_cutoff;
```

When converting to batches, every batch must apply the same predicate or a subset predicate proven to lie within the target set. If conditions drift between batches, data may be deleted erroneously or rows may be missed.

## 3. Choosing a Stable Batching Key

A batch typically selects a set of keys first, then UPDATEs or DELETEs strictly those rows. A batching key should be:

- Unique or combined into a unique key.
- Deterministically ordered so progress can resume.
- Supported by an index for finding batches.
- Rarely modified during processing.
- Independent of values being modified by the UPDATE itself.

An incrementing key like ID is often convenient, though not always suitable. If data is distributed by tenant or time, you can split by a composite key such as (tenant_id, event_id) or by partition.

### Keyset Batching by Incrementing Key

A common approach stores the last processed key, then fetches the next batch with keys greater than it:

```sql
SELECT event_id
FROM events
WHERE event_id > :last_event_id
  AND event_id <= :high_water_mark
  AND occurred_at < :retention_cutoff
ORDER BY event_id
LIMIT 2000;
```

After processing and committing the batch, update last_event_id to the highest processed key. The next iteration starts from that key.

Keyset batching avoids skipping an ever-growing number of rows like OFFSET. With an appropriate index, the DB can seek from the next key position instead of scanning and discarding all preceding rows.

### High-Water Mark

When starting the job, you can record a high-water mark, such as MAX(event_id) of the target set. Batches only process keys up to this bound:

```sql
SELECT MAX(event_id)
FROM events
WHERE occurred_at < :retention_cutoff;
```

A high-water mark establishes a finite scope. New rows with keys beyond the mark are not pulled into an indefinitely running job. However, it does not automatically solve all concurrent mutations: a row with a key below the mark might be updated to become eligible after the cursor has already passed it. If that can happen, choose a snapshot, a rescan pass, job state tracking, or business rules so nothing is missed.

### Why Is OFFSET Usually Unsuitable for Large Batches?

The following pattern looks simple yet grows progressively more expensive:

```sql
SELECT event_id
FROM events
WHERE occurred_at < :retention_cutoff
ORDER BY event_id
LIMIT 2000 OFFSET 1000000;
```

The DB typically must walk through or discard roughly one million rows before returning the next batch. Later batches degrade progressively. Keyset pagination by the last key is usually much better suited for long runs.

### Do Not Use a Non-Unique Order as a Checkpoint

If chunking by created_at when multiple rows share the same timestamp, a checkpoint storing only timestamp can skip or repeat rows at batch boundaries. Use a composite key with total ordering:

```sql
WHERE
    created_at > :last_created_at
    OR (
        created_at = :last_created_at
        AND event_id > :last_event_id
    )
ORDER BY created_at, event_id
LIMIT 2000;
```

The event_id key distinguishes rows sharing the same created_at. Handle NULLs per explicit rules or exclude NULLs from scope with an appropriate predicate.

## 4. Selecting Batches and Executing UPDATE

Batched UPDATE should select a bounded target set of rows and modify strictly that set inside one transaction. Selection can use the primary key or a unique key and should not rely on physical table order.

### General Logical Pattern

1. Find up to N keys meeting conditions after the checkpoint.
2. Update rows whose keys belong to the selected set.
3. Record actual rows affected and the last processed key.
4. Commit both data and progress under a consistent boundary.
5. Measure resources, throttle if needed, and fetch the next batch.

Illustrative example:

```sql
UPDATE customer_events
SET normalized_status = 'ARCHIVED'
WHERE event_id IN (
    SELECT event_id
    FROM customer_events
    WHERE event_id > :last_event_id
      AND event_id <= :high_water_mark
      AND status = 'CLOSED'
      AND normalized_status IS DISTINCT FROM 'ARCHIVED'
    ORDER BY event_id
    LIMIT 1000
);
```

This illustrates PostgreSQL syntax; it is not portable syntax across all DBMSs. The predicate excluding rows that already hold the target value avoids unnecessary writes. For DBMSs that do not support IS DISTINCT FROM, write the equivalent NULL-safe condition in that dialect.

### Avoiding Updating Unchanged Rows

An UPDATE setting the same current value can still generate work: writing logs, updating indexes, firing triggers, or creating row versions depending on the DBMS. If the goal is changing status, filter to update only rows that actually differ:

```sql
UPDATE accounts
SET status = 'INACTIVE'
WHERE status <> 'INACTIVE'
  AND last_activity_at < :inactive_cutoff;
```

If status can be NULL, the condition above does not select NULL rows. Decide whether NULL belongs to the target set and write an explicit predicate. Never alter semantics merely to reduce updated row counts.

### Updating with Deterministic Transformations

Batches recover more easily when transformations are deterministic and safe to re-run. Example:

```sql
WITH batch AS (
    SELECT invoice_id
    FROM invoices
    WHERE invoice_id > :last_invoice_id
      AND invoice_id <= :high_water_mark
      AND normalized_code IS DISTINCT FROM UPPER(TRIM(invoice_code))
    ORDER BY invoice_id
    LIMIT 1000
    FOR UPDATE
)
UPDATE invoices AS i
SET normalized_code = UPPER(TRIM(i.invoice_code))
FROM batch AS b
WHERE i.invoice_id = b.invoice_id
RETURNING i.invoice_id;
```

This example uses PostgreSQL syntax: a CTE selects and locks a batch by primary key, then UPDATEs via JOIN and returns modified keys. Other DBMSs may use UPDATE ... ORDER BY ... LIMIT or CTE/TOP with their own syntax; IS DISTINCT FROM is also non-portable. Use syntax appropriate for your DBMS.

Avoid transformations depending on current wall-clock time or external state if retries are needed. If the target value changes on every run, retries can produce different results or repeatedly update the same rows.

## 5. Selecting Batches and Executing DELETE

Batched DELETE also needs to select keys first, then delete strictly that row set. PostgreSQL example:

```sql
WITH batch AS (
    SELECT event_id
    FROM events
    WHERE event_id > :last_event_id
      AND event_id <= :high_water_mark
      AND occurred_at < :retention_cutoff
    ORDER BY event_id
    LIMIT 2000
    FOR UPDATE SKIP LOCKED
)
DELETE FROM events AS e
USING batch AS b
WHERE e.event_id = b.event_id
RETURNING e.event_id;
```

The CTE selects a bounded group of keys, locks the selected rows, and skips rows currently locked by other transactions. DELETE deletes only the selected keys. RETURNING returns the actual deleted keys so the application can record progress or metrics.

In this SKIP LOCKED example, never advance the checkpoint strictly to the maximum key if locked rows were skipped. A forward-moving cursor would pass right over them and never come back. Either store the skipped row list, run a rescan pass, or use a state/queue mechanism guaranteeing unprocessed rows are retried.

### MySQL: DELETE with LIMIT

MySQL supports LIMIT in some single-table DELETE forms:

```sql
DELETE FROM events
WHERE occurred_at < ?
ORDER BY event_id
LIMIT 2000;
```

The application can repeat the statement until affected rows equal 0 or a stopping condition is reached. To resume more efficiently on large tables, combine with keyset bounds:

```sql
DELETE FROM events
WHERE event_id > ?
  AND event_id <= ?
  AND occurred_at < ?
ORDER BY event_id
LIMIT 2000;
```

After each batch, determine the last processed key in a way that does not skip eligible yet undeleted rows. Using only LIMIT and the predicate allows the DB to repeatedly take the first remaining matching rows; this is simple yet needs an index to avoid excessive repeated scanning.

### SQL Server: Selecting TOP in a CTE

SQL Server commonly uses TOP with a CTE or temporary table to select batches:

```sql
;WITH batch AS (
    SELECT TOP (2000) event_id
    FROM dbo.Events WITH (UPDLOCK, READPAST, ROWLOCK)
    WHERE event_id > @last_event_id
      AND event_id <= @high_water_mark
      AND occurred_at < @retention_cutoff
    ORDER BY event_id
)
DELETE e
OUTPUT deleted.event_id
FROM dbo.Events AS e
JOIN batch AS b
  ON b.event_id = e.event_id;
```

UPDLOCK requests update locks while selecting rows; READPAST skips certain locked rows; ROWLOCK is a row-locking hint and not an absolute guarantee. Hints have limits depending on isolation level and configuration. READPAST can leave skipped rows needing a later pass; do not advance the checkpoint past skipped keys without a way to track them.

OUTPUT deleted.event_id retrieves the deleted row keys. You can write the output to a progress table or return it to the application, while keeping deletion and checkpoint updates consistent.

### Oracle: Row Limiting and SKIP LOCKED

Oracle can use a cursor with FOR UPDATE SKIP LOCKED and PL/SQL bulk processing so multiple workers claim rows not locked by others. A cursor can be fetched in chunks using FETCH BULK COLLECT ... LIMIT, then primary keys of the fetched rows are used to update or delete within the same transaction. Keep the transaction open while selected rows are processed, then commit per batch. Exact syntax depends on version and PL/SQL structure; check documentation for your Oracle release, especially restrictions when combining row limiting clauses with FOR UPDATE.

## 6. Transaction Boundaries and Per-Batch Commits

Each batch should have a clear transaction boundary. Typically a batch consists of selecting rows, modifying rows, writing the checkpoint, and committing. The next batch starts only after the previous transaction completes or after the coordinator confirms continuation.

### Why Not Wrap the Entire Loop in One Transaction?

If a loop processes 5 million rows and commits only once at the end:

- Locks may be held until the very end of the job.
- Logs or WAL must be retained sufficiently to recover the transaction.
- Rollback on error can take a very long time.
- A long snapshot can block old-version cleanup.
- Replicas and backups may suffer from massive log volume.
- The job has no durable intermediate progress point.

Committing after each batch creates clear recovery boundaries. However, if the business requires the entire change to be atomic as a single transaction, you cannot arbitrarily split commits without changing semantics. In that case, design staging workflows, transitional states, versioning, or an appropriate publish/activate mechanism.

### Writing Checkpoints in the Same Transaction

Suppose a job_progress table stores last_key. A transaction needs to:

1. Select and modify the batch.
2. Identify keys actually modified.
3. Update the corresponding checkpoint.
4. Commit both data and checkpoint together.

If data deletion commits successfully yet the checkpoint is not written, a retry may reprocess the already-deleted range. This can be safe if operations are idempotent, though it causes extra scanning. Conversely, if the checkpoint commits before data deletion, a failure can leave unprocessed rows skipped.

When writing both modifications and the checkpoint inside the same transaction, both commit or both roll back together. With multiple workers processing disjoint key sets, checkpoints must model per-batch or per-row state rather than always using a single global maximum key.

### Small Transactions Do Not Mean Every Operation Is Independent

If a batch update must stay synchronized with changes in another table, related operations must sit inside the same batch transaction. For instance, archiving orders may require inserting archive records and marking originals as moved. If the two changes commit separately, a mid-flight failure can produce duplicate or missing data.

The design must specify which business invariants must hold within every batch and which invariants only need to hold once the entire job finishes.

## 7. Batch Size and Throttling Cadence

No single batch size fits every table. Size should be determined by incremental testing and observing metrics under near-realistic load.

### Determining Factors

- Rows per batch.
- Row width and number of modified columns.
- Number of indexes requiring updates.
- Triggers, foreign keys, and cascades.
- Density of qualifying rows in the scanned range.
- Log/WAL write capacity and flush speed.
- Lock hold duration and contention level.
- Commit latency and replica lag.
- Concurrent online workload level.

A batch of 5,000 rows on a narrow table with one index can be lighter than a batch of 500 rows on a table with many indexes, triggers, and cascading relations. Thus, never rely on row count alone; monitor transaction duration, log bytes, and resource usage.

### Starting Small and Scaling Up

A practical approach:

1. Pick a small batch to verify logic and measure overhead.
2. Increase batch size in steps, such as 500, 1,000, 2,000, 5,000 rows, depending on scale.
3. At each step, record batch duration, rows affected, log bytes, lock waits, CPU, I/O, and replica lag.
4. Stop increasing when throughput no longer improves meaningfully or impact metrics begin exceeding thresholds.
5. Choose a level below the saturation point to retain a safety margin.

Numbers in this example are simply a test progression, not default settings.

### Throttling Between Batches

You can pause briefly after each batch, cap concurrent batches, or use a metric-driven controller:

- If online transaction p95 exceeds thresholds, shrink batch size or increase sleep delay.
- If replication lag climbs steadily, slow write rate or pause the job.
- If lock waits/deadlocks rise, reduce concurrency and check lock ordering.
- If I/O latency spikes, limit worker count or shift the job to an appropriate window.
- If batches are very short and commit overhead dominates, modestly increase size.

Throttling should include bounds and hysteresis to avoid constant oscillation. For example, increase batch size only after several stable cycles, and throttle down immediately upon crossing clear thresholds.

## 8. Indexes Supporting Batch Selection

An efficient batch needs to locate eligible rows quickly and in checkpoint order. If the predicate is:

```sql
WHERE status = 'EXPIRED'
  AND event_id > :last_event_id
ORDER BY event_id
LIMIT 2000
```

a composite index of the form (status, event_id) can be considered, depending on selectivity and how other workloads use the table.

If the primary predicate is time-based:

```sql
WHERE occurred_at < :cutoff
ORDER BY event_id
LIMIT 2000
```

index column order should be chosen based on how the DB accesses data. An (occurred_at, event_id) index can filter by time yet does not necessarily provide global ordering by event_id across many occurred_at values. An (event_id) index provides checkpoint order yet may have to inspect many rows before finding enough rows matching the cutoff. Compare both plans and data distributions.

### Avoiding Re-Scanning Already Processed Ranges

If every batch uses a time predicate and ORDER BY without a checkpoint, the DB may repeatedly start from the earliest remaining rows matching the condition. When leading rows are deleted, progress may still look fine; however, with an UPDATE that leaves conditions unchanged, the same rows can be re-selected if the predicate does not exclude them.

For UPDATE, ensure processed rows either leave the predicate or the checkpoint advances past a stable key. Example:

```sql
UPDATE tasks
SET cleanup_state = 'DONE'
WHERE task_id > :last_task_id
  AND task_id <= :high_water_mark
  AND cleanup_state = 'PENDING'
ORDER BY task_id
LIMIT 1000;
```

After commit, updated rows no longer satisfy cleanup_state = 'PENDING'. However, if locked rows were skipped or another worker altered status, the job needs a way to handle remaining rows rather than blindly advancing the checkpoint to the highest seen key.

### Inspecting Execution Plans

For the batch selection query, check:

- Is it an index seek/range scan or a full table scan?
- Are estimated rows close to actual rows?
- Is there a Sort before LIMIT?
- Are there excessive lookups?
- Are predicates pushed down into the index scan?
- How many rows are read to gather one batch?

For UPDATE/DELETE, also inspect the DML plan, number of updated indexes, triggers, and cascades. A fast ID-selection query does not guarantee fast deletion overall if every row must update many indexes or check multiple foreign keys.

## 9. Locks, Deadlocks, and Multiple Workers

Multiple workers can raise throughput by processing independent batches, yet they also increase contention. If workers pick the same rows, locks can cause waits or deadlocks. Work must be partitioned cleanly.

### Static Range Partitioning

You can split by key ranges:

- Worker A processes event_id from 1 to 10 million.
- Worker B processes event_id from 10 million to 20 million.
- Worker C processes event_id from 20 million to 30 million.

Static partitioning reduces overlap risk yet can suffer imbalance if data distribution is skewed. Measure eligible row counts in each range.

### Dynamic Work Sharing with SKIP LOCKED

Some DBMSs support skipping currently locked rows so another worker can grab the next available rows. This is useful for queue workers or parallel cleanup jobs:

- Each worker selects a batch and locks rows.
- Other workers skip locked rows.
- Each worker processes and commits its own batch.

SKIP LOCKED does not guarantee fairness. Frequently locked rows can be delayed for long periods; monitor age of unprocessed rows and run rescan passes. Do not use a single high-water mark cursor if workers process non-contiguous key ranges.

### Deadlocks and Lock Ordering

If workers update multiple tables or multiple rows in different orders, wait cycles can form. Reduce risk by:

- Processing rows in a consistent key order, typically by primary key.
- Keeping transactions short.
- Avoiding external service calls while holding a DB transaction when unnecessary.
- Shrinking batch size under contention.
- Handling deadlocks with bounded retries and backoff.
- Ensuring operations can be safely re-run.

Never simply increase retry counts without investigating deadlock root causes. Excessive retries add load and cause system oscillation.

### Lock Escalation

Some DBMSs escalate many row/page locks to a coarser range or table lock when lock count or memory pressure crosses thresholds. This can block other transactions far more broadly than expected. Row-lock hints do not always guarantee prevention of escalation. Monitor lock escalation events and DBMS settings.

## 10. DELETE, Foreign Keys, and Cascades

Deleting a parent row can trigger foreign key checks or child row deletions. If cascades delete many child rows, a batch of 1,000 parent rows can cause hundreds of thousands of actual modifications.

Before a large delete, check:

- Are there foreign keys referencing the target table?
- Are there ON DELETE CASCADE, SET NULL, or triggers?
- Are child foreign key columns indexed?
- Does deletion order between child and parent tables need explicit control?
- Do triggers emit messages, write audit logs, or invoke side-effect logic?

If deleting child tables manually before parent tables, ensure scope and transactions preserve integrity. Never disable constraints or triggers solely for speed without a validated data integrity procedure and post-run verification.

### Time-Based Deletion and Partitions

If data is partitioned by time and an entire old partition has expired, detaching/dropping the partition can be faster than deleting row by row. This metadata operation can reduce log volume and row-by-row work, though semantics differ from DELETE:

- The entire partition must fall within the allowed deletion scope.
- Foreign keys, indexes, and constraints may restrict detach/drop capability.
- All data in the partition is removed; unusable if only some rows expired.
- Metadata locks and detach/drop duration still require evaluation.
- Backups, replication, and retention policies must align accordingly.

If partition maintenance cannot be used, batched DELETE remains the common option. After deleting many rows, some DBMSs require vacuum, purge, or maintenance to reclaim space; never assume data files on disk shrink immediately.

## 11. Large UPDATEs and Index Impact

Updating non-indexed columns can cost differently from updating index key columns. When updating a column present in an index, the DB may need to update the corresponding index entries. On a table with many indexes, changing one row can trigger many writes.

Questions to check:

- Which columns actually change?
- Do those columns appear in index keys or INCLUDE lists?
- Are there generated/computed columns or expression indexes depending on them?
- Are there triggers or CDC/audit capture?
- Can updates skip rows whose values already match?
- Can infrequent column updates be separated from frequent column updates?

If updating a column used in an index predicate, rows may leave or enter another index range. This can prevent the next batch from re-selecting processed rows, yet incurs index maintenance cost.

### Avoiding Redundant Multi-Pass Table Reads and Writes

Some update workflows split into two steps: building a target key list and then updating. This helps control scope yet adds temporary tables, I/O, and storage cost for the list. If the list is huge, staging tables need indexes and post-job cleanup.

If target conditions are stable, you can select and update directly per batch in one statement or transaction. Measure both direct and staging approaches; never assume one is always faster.

## 12. Logs, WAL, Undo, and Replication

Every batch generates logs or recovery metadata for changes. For DELETE, the DB records deleted rows and affected index entries. For UPDATE, the DB records information needed for recovery or row-version maintenance per engine rules.

A large batch can:

- Grow transaction logs rapidly and pressure storage capacity.
- Produce many WAL segments or log records in a short burst.
- Increase log flush latency at commit.
- Force replicas to take longer applying changes.
- Trigger extra checkpoint, vacuum, or purge work.

Monitor:

- Log bytes or WAL generated per batch.
- Commit latency and commit frequency.
- Free log volume space and growth rate.
- Replica lag over time and catch-up behavior after batches.
- Checkpoint duration, dirty pages, and background writes.
- Vacuum/purge or old-version cleanup duration.

If replica lag exceeds thresholds, pause between batches to let replicas catch up. For systems requiring consistent reads from replicas, evaluate user impact during lag periods.

A large DELETE does not mean data disappears immediately from all replicas, backups, or log archives. Retention policies must account for replicas, backups, and system recovery mechanisms.

## 13. Crash Resumability: Checkpoints and Idempotency

Long-running jobs must survive timeouts, restarts, dropped connections, or deadlock errors. Never rely solely on application process memory to remember the last batch if a job can terminate unexpectedly.

### Job Progress Table

A job_progress table can store:

| Field | Meaning |
|---|---|
| job_id | Identifier for a run or job type |
| status | PENDING, RUNNING, PAUSED, COMPLETED, or FAILED |
| high_water_mark | Fixed upper bound for the run |
| last_key | Last successfully processed key if using keyset |
| rows_affected | Cumulative count of modified rows |
| batch_count | Number of committed batches |
| started_at / updated_at | Start time and progress update timestamp |
| last_error | Most recent error for investigation |

Not every job needs every field. Tailor the schema to your chunking strategy and worker count.

### Idempotency

An idempotent operation can be re-executed without altering the final outcome unexpectedly. For example, setting status to ARCHIVED when not already ARCHIVED is usually safe to re-run:

```sql
UPDATE orders
SET status = 'ARCHIVED'
WHERE order_id > :last_order_id
  AND status = 'CLOSED';
```

Conversely, incrementing a counter:

```sql
UPDATE accounts
SET retry_count = retry_count + 1
WHERE account_id = :account_id;
```

is not idempotent if the same batch is re-executed. You need a unique event key, ledger table, or version check to avoid applying the same action twice.

DELETE is generally idempotent at the data-state level: deleting an already-deleted row has no further effect on that row. Yet triggers, audits, cascades, and side effects can still cause re-runs to make additional changes. Inspect full transaction behavior, not just the DELETE statement.

### Checkpoints and Retries

Checkpoints must advance only after a batch truly finishes. If a batch rolls back, the corresponding checkpoint must also roll back or never be recorded as complete.

With multiple workers or SKIP LOCKED, a single cursor is often insufficient. Use per-batch/partition state, a work-claim table, or a list of completed keys to track non-contiguous progress.

Retries should:

- Apply only to transient errors like deadlocks or serialization failures per DBMS policy.
- Enforce maximum attempts and exponential backoff with jitter.
- Preserve job identifiers and idempotency keys.
- Never infinitely retry data, constraint, or configuration errors.
- Log the batch, keys, and failure cause for investigation.

## 14. Scheduling and Coexisting with Online Workloads

Bulk updates/deletes are usually background jobs. Avoid letting them compete excessively with user queries.

Mitigations:

- Run during off-peak hours if deadlines allow.
- Limit worker count and concurrent transactions.
- Use a dedicated connection pool or resource quota for background jobs.
- Tune batch size and inter-batch delay based on online workload p95/p99.
- Pause when CPU, I/O, lock waits, or replica lag exceed thresholds.
- Never run multiple concurrent jobs modifying the same table or data region.
- Reserve headroom for backups, replication, and essential maintenance tasks.

A job may be allowed to run slowly, yet must never push interactive requests beyond SLO. Define business priorities: job completion deadline, acceptable impact budget, and automatic pause/resume conditions.

## 15. Measuring Each Batch's Effectiveness

Do not log only the total rows processed. Each batch should emit an observability record detailing speed and impact:

| Metric | Purpose |
|---|---|
| Batch ID and key range | Know the exact range processed |
| Rows selected / affected | Distinguish selected rows from actually modified rows |
| Batch elapsed time | Measure time from start to commit |
| Rows per second | Measure actual throughput |
| Commit latency | Detect slow log flushes or commits |
| Lock wait/deadlock | Measure contention |
| CPU and I/O | Identify resource bottlenecks |
| Log/WAL bytes | Track recovery and replication pressure |
| Replica lag | Know impact on replicas |
| Online request p95/p99 | Measure user-facing impact |
| Error/retry count | Detect unstable batches |

Store p50/p95/p99 over time windows for online workloads. A fast average batch does not guarantee there are no slow batches caused by hot keys or skewed data.

### Throughput and Estimated Time Remaining

If a job has 4 million rows left and steady throughput is 20,000 rows/second, a rough estimate is 200 seconds. However, speed can change due to row width, index maintenance, triggers, cache state, and replica lag. Update forecasts using recent batch throughput rather than projecting from an initial measurement across the whole job.

If eligible rows thin out or rows are skipped due to locks, rows affected can fall below batch size. Distinguish job completion from the current batch simply finding few rows in the scanned range.

## 16. End-to-End Example: Cleaning Up Expired Events

A system writes 50 million events to an events table. Policy requires deleting events older than 180 days. The table continuously receives new writes; APIs read recent events.

### Step 1: Define Scope

Pick a fixed cutoff for the run and record the high-water mark:

```sql
SELECT MAX(event_id)
FROM events;
```

Store the cutoff and high-water mark in job_progress. If an event with event_id below the high-water mark has occurred_at updated to become old after the cursor passes it, either schedule a rescan pass or ensure qualifying data is immutable before the job starts.

### Step 2: Check Access Paths

Evaluate existing indexes. An index on occurred_at aids time filtering; an index on event_id aids checkpointing and ordering. A composite index may be needed depending on distribution. Compare plans to see how many rows must be read to collect 2,000 qualifying rows.

### Step 3: Run Batches

In each transaction:

1. Select up to 2,000 event_ids in deterministic order.
2. Delete the selected rows.
3. Obtain the actual count of deleted rows.
4. Update progress inside the same transaction per the chosen checkpoint model.
5. Commit.

If parallel workers are used, claim or lock rows to avoid duplicate deletions. If using SKIP LOCKED, skipped rows must be retried in a subsequent pass.

### Step 4: Throttle

After each batch, check commit latency, WAL bytes, I/O latency, lock waits, replica lag, and API p95. If the API slows down or replica lag climbs, reduce batch size, reduce worker count, or pause briefly.

### Step 5: Verify

Once the job reports completion, re-check remaining rows matching the predicate:

```sql
SELECT COUNT(*)
FROM events
WHERE occurred_at < :retention_cutoff
  AND event_id <= :high_water_mark;
```

If rows remain, determine whether they were skipped due to locks, fell outside scanned ranges, or resulted from a predicate bug. Mark COMPLETED only once the target scope has been processed per business rules.

Figures and batch sizes in this example are illustrative. Measure on your real system and verify retention policies, foreign keys, backups, and replication before running.

## 17. Differences Across DBMSs

| DBMS | Common approach | Points to check |
|---|---|---|
| PostgreSQL | CTE selecting keys with ORDER BY/LIMIT, UPDATE/DELETE USING, RETURNING, FOR UPDATE SKIP LOCKED | MVCC, WAL, vacuum, row locks, SKIP LOCKED limits |
| MySQL/InnoDB | UPDATE/DELETE with LIMIT in supported forms, keyset by key, per-batch transaction commits | Undo/redo, purge, gap/next-key locks, replication, and LIMIT syntax |
| SQL Server | CTE with TOP, UPDATE/DELETE JOIN, OUTPUT, targeted lock hints | Lock escalation, transaction log, isolation level, READPAST, and row versioning |
| Oracle | Row limiting, FOR UPDATE SKIP LOCKED, PL/SQL loops, bulk processing | Undo, redo, row locks, consistent read, and commit mechanics |

Never copy syntax verbatim across DBMSs. Systems differ in row selection, locking, batch limiting, returning modified keys, log updates, and version management. Check documentation for your exact release and test on representative data.

## 18. Testing Before Running in Production

A bulk operation workflow should be tested as a full workload, not merely checked for SQL syntax validity:

1. Use a dataset copy close to production scale and distribution.
2. Verify the predicate selects the exact target rows; cross-check sample keys against business rules.
3. Run a small batch and inspect row counts, before/after values, triggers, and cascades.
4. Simulate failures mid-batch, before commit, and after commit to confirm rollback/checkpoint behavior.
5. Test retrying the same batch to verify idempotency.
6. Run concurrent online workloads and observe lock waits, p95/p99, CPU, and I/O.
7. Test slow or temporarily lagging replicas if the environment permits; confirm the job pauses/resumes properly.
8. Benchmark multiple batch sizes and choose one satisfying limits.
9. Test manual stopping and resuming from the checkpoint.
10. Verify final row counts, constraints, and related data after completion.

For high-impact DML, know exactly how the test environment handles triggers, message emission, or external side effects. Transaction rollback does not necessarily undo side effects outside the DB.

## 19. Common Mistakes

- **One transaction for millions of records:** holds locks and logs too long, makes rollback painful, and lacks resume points.
- **Batches too small:** commit and orchestration overhead can dominate execution time.
- **Batches too large:** still causes lock waits, log spikes, spills, and replication lag.
- **Using increasing OFFSET:** later batches must skip ever-larger numbers of rows.
- **Checkpointing only by non-unique timestamp:** can miss rows sharing timestamps at boundaries.
- **Advancing checkpoints past SKIP LOCKED rows:** skipped rows may never get processed.
- **No high-water mark or stopping condition:** jobs can run indefinitely as new data arrives.
- **Re-updating unchanged values:** creates needless logs and index maintenance.
- **No index supporting predicates and batch order:** every batch may rescan a large range.
- **Ignoring foreign keys, triggers, and cascades:** actual modified row counts far exceed expectations.
- **Non-idempotent retries:** repeated updates can inflate counters or trigger duplicate side effects.
- **Committing checkpoints in a separate transaction:** crashes between commits can duplicate or skip data.
- **Running too many workers:** throughput can drop due to lock, CPU, I/O, and log contention.
- **Measuring only job duration:** ignoring API p95/p99 and replica lag.
- **Assuming loop end means complete:** eligible rows may have been skipped or created mid-run.

## 20. Operational Checklist for Batched UPDATE/DELETE

| Question | What to verify |
|---|---|
| Does the predicate accurately describe the business dataset? | Clear conditions, cutoff, and scope |
| Is there a unique key and stable ordering? | Checkpoints never miss rows with duplicate sort keys |
| Is there a high-water mark or stopping condition? | Job has a finite scope |
| Does the batch query have a suitable index? | Execution plan avoids excessive re-scanning |
| Is batch size backed by measurements? | Duration, logs, locks, and throughput recorded |
| Does each batch have a clear transaction boundary? | Commit and rollback are predictable |
| Does the checkpoint commit alongside changes? | Progress never advances ahead of data |
| Are retries safe and bounded? | Idempotency and backoff are defined |
| Are there foreign keys, triggers, or cascades? | Actual impact scope has been accounted for |
| Are multiple workers or SKIP LOCKED used? | Skipped rows are retried |
| Are replicas and online workloads monitored? | Pause/throttle thresholds exist |
| Has the final result been reconciled? | No unprocessed target rows remain |

## 21. Decision Principles

Bulk UPDATE/DELETE should be treated as a workload with a lifecycle, progress tracking, and resource bounds. Batching helps control transactions, locks, logs, and system impact, yet is only effective when each batch deterministically selects rows using a stable key, uses an appropriate access path, and maintains consistent checkpoints.

Start from the business predicate, pick a batching key and high-water mark, then benchmark batch sizes under representative load. Commit per batch, update progress within the same transaction, design idempotent retries, and monitor lock waits, log/WAL, I/O, replica lag, and online workload p95/p99. After the job finishes, re-verify the entire target scope and related constraints.

A well-engineered bulk operation does not merely finish quickly. It must pause, resume, and re-run safely, never drop data, and keep the performance of concurrent transactions within agreed limits.

# Checkpoints, Restarts, and Resuming After a Job Is Interrupted

A batch job reads 500,000 transactions from PostgreSQL, builds a report, and sends the results to another system. After processing 320,000 records, the pod is killed during a new deployment. Once rescheduled, should the job read from the beginning, from record 320,001, or from an earlier checkpoint? What happens if **business effects committed yet progress was not saved**, or **the checkpoint was saved yet business effects rolled back**? If jobs are tested only on tiny datasets and happy paths, these bugs easily slip past CI.

**Checkpoints, restarts, and resuming after interruption** are about designing background tasks to persist progress **durably**, restore the exact state after crashes/redeploys/timeouts, and avoid losing or duplicating side effects. This is more than storing a counter of "how many processed". A useful checkpoint must answer: which job execution it belongs to, which committed boundary it represents, whether uncertain-outcome work can safely be retried, how the source data may have changed, and whether multiple workers are allowed to continue the same job together.

This lesson belongs to the **Background and Scheduled Tasks** chapter of the `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST` module. The module scope is integration testing of real interactions across API, service, database, messaging, and external dependencies using JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to create stable CI suites. Examples use Java, Spring Boot, PostgreSQL, Spring Batch, and HTTP/messaging adapters; code samples demonstrate **boundaries** to verify and must be adapted to specific library versions and business rules.

**After this lesson, learners will be able to:**

- Distinguish **checkpoint**, **retry**, **restart**, **resume**, **replay**, **rerun**, and **recovery/reconciliation**.
- Explain why `lastProcessedId` is trustworthy only when tied to committed side effects.
- Design checkpoints for keyset readers, chunk processing, file imports, API pagination, and repository-backed jobs.
- Use Spring Batch `JobRepository`, `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` within their proper scope.
- Identify failure windows before/after commit, before/after checkpoint, and before/after external acknowledgments.
- Apply transactions, idempotency keys, inbox/outbox, leases/fencing tokens, optimistic locking, and heartbeats when multiple workers can contend for the same job.
- Write integration tests that interrupt a job, relaunch it, assert committed results, and verify the exact dataset without omissions or duplicates.
- Organize JUnit, Spring TestContext, and PostgreSQL Testcontainers to test restarts **using truly durable state**, independent of JVM memory or test execution order.

## 1. Baseline Scenario: Process Dies Halfway Through a Job

Suppose the `billing-export` service sends one million ledger entries to a reporting system every night:

```text
00:00 Scheduler triggers export for 2026-12-11.
00:01 Worker claims logical job R-17.
00:06 Successfully processes records id <= 40_000.
00:07 Checkpoint = 40_000 committed.
00:09 Process writes records 40_001..47_000.
00:09 Pod is killed mid-flight.
00:10 Another worker resumes job R-17.
```

Several states can exist at crash time:

1. Records 40,001–47,000 had no business effects: safe to redo.
2. Some wrote to PostgreSQL while others did not: requires knowing atomicity/chunk boundaries.
3. HTTP calls to reporting succeeded before saving the checkpoint: retry may double-send.
4. Checkpoint advanced before HTTP calls succeeded: resuming past the checkpoint can **lose** records.
5. The old worker did not actually die and keeps running when the new worker starts: creating **concurrent writers**.

The goal is not merely "relaunch without throwing exceptions", but **no lost records, no contract-violating duplicate effects, and eventual convergence to the right terminal state**.

### 1.1. Processing Timeline

```mermaid
sequenceDiagram
    participant S as Scheduler
    participant W as Worker
    participant DB as PostgreSQL
    participant EXT as External system
    S->>W: Run job R
    W->>DB: Read next chunk
    DB-->>W: Items 101..200
    W->>EXT: Send results
    EXT-->>W: Success or timeout
    W->>DB: Store progress/checkpoint
    Note over W,DB: Crash can happen at any boundary
    S->>W: Restart/resume job R
    W->>DB: Reload durable state
    DB-->>W: Last committed checkpoint
    W->>W: Reconcile unknown outcomes
    W->>DB: Continue remaining work
```

## 2. Distinguishing Commonly Confused Terms

| Term | Meaning | Example |
|---|---|---|
| **Checkpoint** | Persisted progress snapshot used for recovery | Cursor committed up to record 200 |
| **Retry** | Re-attempting an operation due to a recoverable error | Retry HTTP 503 for item 201 |
| **Restart** | A new execution for the **same logical job instance** after failure | Spring Batch restart using `JobRepository` |
| **Resume** | Continuing from persisted progress state | Reader starts after last committed key |
| **Replay** | Intentionally re-reading a range/history | Reprocess 101–200 to rebuild a projection |
| **Rerun** | A new logical job or new revision per policy | Re-export an old day's report as revision 2 |
| **Recovery** | Restoring after crash/lease expiry/partial failure | Reclaim stale job and reconcile orphans |
| **Reconciliation** | Comparing real side effects with intent/checkpoints | Did the provider already receive the chunk? |
| **Idempotency** | Repeating an operation produces no extra effect outside contract | Unique `(reportId, entryId)` |
| **Compensation** | Business action undoing an effect that already happened elsewhere | Cancel an unrollbackable reservation |

**Restart does not always mean retrying from scratch**; **resuming from a cursor does not automatically prove zero data loss**. Calling `restart()`, seeing status `FAILED`, or checking exit codes only means something when reconciled against persisted state.

### 2.1. Choosing Tests by Semantics

- Retry unit test: one call fails then succeeds; no process restart needed.
- Checkpoint repository integration: persist/read cursor and version against real PostgreSQL.
- Restart integration: create a new execution/context, load persisted state, and continue.
- Process crash test: stop a real worker process or place fault hooks at exact boundaries; a new worker reads the old DB.
- External recovery test: HTTP stub/outbox/provider sandbox verifies unknown outcomes and idempotency.
- Scheduler concurrency test: two triggers/workers contend for the same logical run; verifies leases/locking.

## 3. What Must a Checkpoint Store?

A checkpoint is **state sufficient to resume accurately**, not merely a progress counter.

| Job Type | Checkpoint | Correctness Conditions |
|---|---|---|
| SQL keyset reader | Last committed ID or composite cursor | Stable ordering, deterministic input scope |
| CSV import | Row ordinal/byte offset + file digest/version | Encoding, quoted multiline CSV, unchanged file |
| Paginated REST API | Continuation token + query/snapshot ID | Token expiry, data mutations |
| Kafka consumer | Offset per partition/group + business ledger | Offsets do not auto-bundle with DB commits |
| Spring Batch chunk | `StepExecution`/`ExecutionContext` | Commit/chunk/item reader restartability |
| Report generation | Set of completed partition/shard IDs | Deterministic per-shard outputs |
| Bulk HTTP export | Last acknowledged range + operation keys | Durable ACK, unknown-outcome handling |
| S3 multipart upload | `UploadId` + completed parts/checksums | Complete/abort per provider |
| Distributed fan-out | Task/shard states + lease epochs | Prevents competing workers from committing |
| Long-running workflow | Business step + next action | Compensation, deadlines, versioning |

### 3.1. Read Does Not Mean Processed Successfully

`rowsRead=10_000` can include skipped invalid rows, retrying records, and uncommitted records. Resuming by `rowsRead` can lose data. Checkpoints must reflect **work segments that reached a durable outcome per contract**.

### 3.2. Stable Identity for a Logical Run

```text
jobName           = billing-export
businessDate      = 2026-12-11
tenantId          = tenant-42
exportRevision    = 1
logicalJobKey     = (jobName, tenantId, businessDate, exportRevision)
runId             = UUID persisted for this logical run
executionAttempt  = 1, 2, 3...
```

`runId` stays constant when workers restart the same logical run; `executionAttempt` increments on retry attempts. Reruns need a new revision/snapshot if allowed by business rules. Never assume the scheduler's current timestamp always denotes the same business date—a retry at 00:10 may belong to the previous day's export.

## 4. Why In-RAM Checkpoints Are Insufficient?

```java
private long lastProcessedId = 0L;

void run() {
    for (Item item : repository.findAfter(lastProcessedId)) {
        process(item);
        lastProcessedId = item.id();
    }
}
```

This code can work while the JVM stays alive continuously, yet:

- Process crashes/redeploys wipe the variable.
- Two pods hold separate variables and process the same item.
- The cursor advances even if effects have not committed.
- Nothing distinguishes one run from another.
- With sparse/deleted IDs, record count differs from cursor value.
- Input mutations mid-run can cause skips/repeats.

Checkpoints must be persisted in a durable store with clear semantics: PostgreSQL `JobRepository` or a job state table; local files suit only when durable and properly shared. Redis can hold leases/caches, yet eviction, persistence, and failover must be evaluated before relying on it as the sole checkpoint for critical jobs.

## 5. Checkpoint Boundaries Must Match Side Effects

Rule: **never mark a work item complete unless the effect represented by the checkpoint is durable.**

If output and checkpoint reside in the same PostgreSQL instance, commit both in **one** transaction:

```mermaid
flowchart TD
    R["Read next chunk"] --> T["BEGIN PostgreSQL transaction"]
    T --> E["Apply business effect idempotently"]
    E --> C["Update checkpoint to committed cursor"]
    C --> COMMIT{"COMMIT succeeds?"}
    COMMIT -- Yes --> N["Continue next chunk"]
    COMMIT -- No --> RETRY["Rollback both; retry same chunk"]
```

If output goes to HTTP/payment/Kafka/object storage in another system, a Spring DB transaction does not cover the external effect. You need:

- **Outbox** recording intent alongside local DB effects/checkpoints, relayed post-commit with idempotency.
- External provider idempotency keys and reconciliation on response timeouts.
- A saga/operation ledger recording terminal outcomes per business step.
- Conservative checkpoints allowing at-least-once reprocessing while downstream deduplicates.

### 5.1. Two Faulty Orderings

```text
WRONG A:
  persist checkpoint(id=200)
  -> output(id=200) fails
  -> restart from 201: item 200 is lost.

WRONG B:
  send payment/email(id=200) succeeds
  -> checkpoint not persisted yet
  -> crash
  -> restart resends id=200: duplicate external effect.
```

No ordering of SQL statements makes two independent resource managers atomic. Job state, idempotency, and reconciliation are mandatory whenever downstream side effects sit outside the database transaction.

## 6. When Is a Checkpoint Considered Committed?

| Processing Point | Update Progress? | Notes |
|---|---|---|
| Item just fetched | Usually no | No effect yet |
| Item validated | May record separate scanned cursor | Never conflate with processed cursor |
| Output inserted in same DB TX | Yes, if checkpoint updates in same TX | Both roll back together |
| HTTP provider returns 200 | Per contract | Uncertain on timeout |
| Kafka producer `send()` invoked | No | Async send not yet confirmed |
| Kafka send completed | Insufficient for many businesses | Downstream still needs to consume |
| Outbox intent committed | Can record queued state | Do not call external completed |
| Async worker ack | Only if ack carries true durability semantics | ACK does not replace business effect |
| Local temp file written | Usually no | Not yet fsynced/finalized/persisted remotely |
| `JobRepository` checkpoint persisted | Per transaction model | Must align with business effect |

Separate `itemsRead`, `itemsWritten`, `itemsAcknowledged`, `itemsFinalized`, and `lastCommittedCursor`. A vague `progress` column hides what tests actually verified.

## 7. A Job Checkpoint Table in PostgreSQL

```sql
CREATE TABLE job_runs (
    run_id UUID PRIMARY KEY,
    job_name TEXT NOT NULL,
    tenant_id UUID NOT NULL,
    business_date DATE NOT NULL,
    revision INTEGER NOT NULL,
    status VARCHAR(24) NOT NULL,
    last_committed_id BIGINT NOT NULL DEFAULT 0,
    target_high_watermark BIGINT,
    completed_items BIGINT NOT NULL DEFAULT 0,
    attempt INTEGER NOT NULL DEFAULT 0,
    lease_owner TEXT,
    lease_until TIMESTAMPTZ,
    lease_epoch BIGINT NOT NULL DEFAULT 0,
    version BIGINT NOT NULL DEFAULT 0,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at TIMESTAMPTZ,
    UNIQUE (
        job_name, tenant_id, business_date, revision
    ),
    CONSTRAINT ck_job_run_progress
        CHECK (last_committed_id >= 0),
    CONSTRAINT ck_job_run_count
        CHECK (completed_items >= 0),
    CONSTRAINT ck_job_run_status CHECK (
        status IN (
            'PENDING','RUNNING','STOPPING',
            'FAILED','COMPLETED','CANCELLED'
        )
    )
);
```

This schema is a learning model; it omits full claim APIs, failure reasons, lease fencing enforcement, retry backoff, audit, snapshot IDs, argument fingerprints, and many production policies. It is not a drop-in equivalent for `JobRepository`.

### 7.1. Unique Logical Job Key Prevents Duplicate Schedules

Code like `if (!exists(...)) create(...)` is a check-then-act race: two scheduler transactions can both see no run. A unique constraint on `(jobName, tenantId, businessDate, revision)` is the final barrier; the application handles conflicts by joining the existing run, rejecting duplicate triggers, or creating a new revision **only when intentionally required by business rules**.

### 7.2. Risk of Treating IDs as Commit Order

Suppose a sequence issues ID 101 to transaction T1, which has not committed yet. T2 gets ID 102 and commits first. The job scan sees 102 and checkpoints 102. Later T1 commits 101: record 101 can be **missed**. Simply saving `MAX(id)` at the start does not fix this bug. You need an input contract with stable snapshots/commit sequences, materialized work sets, CDC logs, or reconciliation/rescans.

## 8. Keyset Pagination for Resuming

Do not use offset pagination on mutable tables when high reliability is required:

```sql
-- Can drift when rows are inserted/deleted:
SELECT id, amount_minor
FROM ledger_entries
WHERE tenant_id = :tenant
ORDER BY id
LIMIT 100 OFFSET :rows_already_read;
```

A keyset cursor is safer on sources with stable ordering:

```sql
SELECT id, amount_minor, currency
FROM ledger_entries
WHERE tenant_id = :tenant
  AND id > :last_committed_id
  AND id <= :target_high_watermark
ORDER BY id
LIMIT :chunk_size;
```

`target_high_watermark` bounds the scope when the source contract permits; yet `MAX(id)` alone does not build a true snapshot (see Section 7.2). On mutable sources, use snapshot tokens, commit-ordered cursors, work-set materialization, or mechanisms detecting skipped items.

### 8.1. Composite Cursors When Timestamps Collide

```sql
SELECT created_at, id, payload
FROM source_events
WHERE tenant_id = :tenant
  AND (
        created_at > :last_created_at
        OR (
            created_at = :last_created_at
            AND id > :last_id
        )
      )
ORDER BY created_at, id
LIMIT :chunk_size;
```

Index on `(tenant_id, created_at, id)`; store **both** values in the checkpoint. `created_at` must be immutable or the cursor can skip/repeat if a row is updated. Test cases with multiple rows sharing identical timestamps.

### 8.2. Page Numbers Are Not Durable Cursors If APIs Mutate

Remote REST API `page=500` does not guarantee the same records across inserts/deletes. Continuation tokens can also expire. Checkpoints need query fingerprints, snapshot identities, expiration/recovery policies, and idempotent processing. Avoid assuming any pagination API gives repeatable snapshots.

## 9. Chunk Processing: The Unit of Commit

```text
Chunk 1: ids 1..500 → commit effect + checkpoint 500
Chunk 2: ids 501..1000 → commit effect + checkpoint 1000
Chunk 3: ids 1001..1500 → crash mid-transaction
Restart: re-read starting after checkpoint 1000
```

If all of chunk 3 shares a PostgreSQL TX, it rolls back and re-reads safely. If 200 HTTP calls fired during chunk 3 before the DB rolled back, idempotency/reconciliation is required for those 200 calls.

### 9.1. Choosing Chunk Size

| Small Chunks | Large Chunks |
|---|---|
| Frequent checkpoints | Fewer commits, potentially higher throughput |
| Restarts redo fewer records | May redo many records |
| Short locks/transactions | Long resource/lock durations |
| Higher commit overhead | Higher memory/rollback cost |
| Fine-grained metrics | Coarse progress updates |

No single chunk size fits all jobs. Choose based on locks, throughput, downstream quotas, checkpoint cost, restart waste budget, and CI load.

### 9.2. Skip and Retry Policies Affect Checkpoints

A framework may skip invalid records per policy, retry an item, or roll back the chunk. A checkpoint may advance **past** a skipped item only if the contract allows it with auditing/quarantine. Tests should verify `readCount`, `writeCount`, `skipCount`, and error records—not just job status `COMPLETED`.

## 10. Spring Batch: JobInstance, JobExecution, and StepExecution

Spring Batch provides a metadata/job repository model instead of forcing every app to build checkpoints from scratch:

```mermaid
flowchart TB
    J["Job definition: billingExportJob"] --> I["JobInstance: identifying JobParameters"]
    I --> E1["JobExecution attempt 1: FAILED"]
    I --> E2["JobExecution attempt 2: COMPLETED"]
    E1 --> S1["StepExecution: exportStep"]
    E2 --> S2["StepExecution: exportStep"]
    S1 --> C1["ExecutionContext at committed chunks"]
    S2 --> C2["Resumed reader/writer state"]
    I --> I2["New instance if identifying params change"]
```

**Concepts to keep distinct:**

- **Job**: pipeline configuration of steps, not an individual run.
- **JobParameters**: arguments defining job instance and behavior; **identifying parameters** determine `JobInstance` identity.
- **JobInstance**: one logical run of a job with a given set of identifying parameters.
- **JobExecution**: each execution attempt of a job instance; one instance can have multiple executions when restarted after `FAILED`/`STOPPED`.
- **StepExecution**: step attempt within a `JobExecution`, holding status and counters.
- **ExecutionContext**: key-value state persisted per job/step to restore restart-aware components.
- **JobRepository**: persists execution metadata, state, and transitions; usually a relational database.
- **JobExplorer/JobOperator**: interfaces to observe/operate job executions depending on Spring Batch version.
- **ItemStream**: interface (`open`, `update`, `close`) enabling readers/writers to save and reload state.
- **JobLauncher**: starts job executions; sync/async depending on executor configuration.

### 10.1. Restarts Need the Same Identifying Parameters

Example logical export run for tenant T on date D:

```java
JobParameters params = new JobParametersBuilder()
    .addString("tenantId", tenantId, true)
    .addString("businessDate", "2026-12-11", true)
    .addLong("revision", 1L, true)
    .toJobParameters();
```

`addString(..., true)` denotes `identifying=true` in Spring Batch versions supporting that overload. Intentionally changing `revision` usually creates a **different `JobInstance`**, not a restart of the old one. Once a job instance is **`COMPLETED`**, launching again with the same identifying parameters normally throws `JobInstanceAlreadyCompleteException` per Spring Batch semantics rather than re-running to create duplicate output.

### 10.2. Avoid Adding Timestamps on Every Launch When Restarting

```java
// Anti-pattern when intending to resume an old logical run:
new JobParametersBuilder()
    .addLong("runAt", System.currentTimeMillis())
    .toJobParameters();
```

Each launch with a new identifying timestamp creates a fresh instance, so the reader restarts from the beginning and duplicates output if business deduplication is absent. For execution diagnostics, store attempt metadata or non-identifying parameters per policy rather than altering logical identity.

### 10.3. ExecutionContext Has Two Scopes

`JobExecution.getExecutionContext()` and `StepExecution.getExecutionContext()` are separate state scopes. Readers normally write state into the **step `ExecutionContext`**. Do not assume identically named keys in job scope and step scope sync automatically. Namespace keys or give readers unique names when a step has multiple streams. Context entries must be serializable under the configured serializer/version and must not hold live connections or `InputStream`s that cannot be restored.

## 11. Chunk-Oriented Steps and ItemStream Checkpointing

Following Spring Batch 5.x conventions, a job can use a chunk step:

```java
@Configuration
class ExportBatchConfiguration {

    @Bean
    Job billingExportJob(
            JobRepository jobRepository,
            Step exportStep) {

        return new JobBuilder(
            "billingExportJob",
            jobRepository
        )
            .start(exportStep)
            .build();
    }

    @Bean
    Step exportStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<LedgerEntry> reader,
            ItemProcessor<LedgerEntry, ExportRow> processor,
            ItemWriter<ExportRow> writer) {

        return new StepBuilder(
            "exportStep",
            jobRepository
        )
            .<LedgerEntry, ExportRow>chunk(
                100, transactionManager
            )
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
    }
}
```

This is a skeleton: `LedgerEntry`, `ExportRow`, reader/processor/writer beans, transaction manager, and Spring Batch configuration must exist. Whenever readers/writers need durable state, they must implement `ItemStream` (or be registered as streams properly); a plain `ItemReader` interface does not save positions automatically.

### 11.1. ItemStream Checkpoint Workflow

```mermaid
sequenceDiagram
    participant B as Spring Batch Step
    participant R as ItemStream Reader
    participant W as ItemWriter
    participant DB as JobRepository + Business DB
    B->>R: open(ExecutionContext)
    Note over R: Load last committed cursor
    B->>R: read items for next chunk
    B->>W: write chunk
    W->>DB: Persist business rows
    B->>R: update(ExecutionContext)
    B->>DB: Persist step state + COMMIT
    Note over DB: Atomicity depends on transaction/data source configuration
    B->>R: close()
```

In chunk-oriented processing, Spring Batch coordinates commit/restart metadata per implementation. **Never infer that custom writers sending effects to remote HTTP or another datasource are atomic with `JobRepository`.** When metadata and business writes span separate databases/transaction managers, they do not commit atomically together.

### 11.2. Stateful Readers Can Still Restart Wrong

A JDBC paging reader might store item/page counts, yet a non-unique sort key or mutating input means the same offset no longer points to the same row. With `JdbcPagingItemReader` or `JdbcCursorItemReader`, ensure:

- Queries have deterministic ordering and stable input sets.
- Unique sort keys for paging readers.
- Unique reader names within a step so `ExecutionContext` keys do not collide.
- `saveState=true` when restart is desired and configured compatibly with concurrency.
- Reader metadata restored from checkpoint in `open`.
- Tests covering inserts/deletes/updates between attempts.
- Procedures for when schemas and serialized contexts change across deployments.

### 11.3. Partitioned Steps Have Multiple Checkpoints

With Spring Batch partitioning, each partition can have its own `StepExecution` and `ExecutionContext`. Restarts must know which partitions finished and which need re-running; do not share one global `lastId` if partitions cover independent ranges.

If partition boundaries are recomputed from total row counts on restart, work assignments can shift and cause skips/duplicates. Store stable partition identities, input scopes, and per-partition progress; test real worker restarts/partition handoffs.

## 12. Spring Batch Restart: Mistakes from Misreading Status

Typical statuses:

| Status | Usual Action | What Tests Should Check |
|---|---|---|
| `STARTING`/`STARTED` | Running or orphaned if process died | Never blindly launch duplicates |
| `STOPPING` | Stop request issued | Wait for current step to finish/time out |
| `STOPPED` | Restartable if job supports restart | Resumes from valid checkpoint |
| `FAILED` | Restartable after fixing failure | Committed effects are not re-emitted |
| `COMPLETED` | Logical run finished | Do not restart same `JobInstance` per semantics |
| `ABANDONED` | Marked un-restartable per policy | Does not auto-resume |
| `UNKNOWN` | Metadata status uncertain | Operator intervention/reconciliation |

Exact enums/statuses vary across Job/Step/`ExitStatus` and Spring Batch versions. `BatchStatus` reflects framework progress while `ExitStatus` describes business exit codes; they are not the same field. A step may commit several chunks before becoming `FAILED`. Tests must inspect **`StepExecution` read/write/commit counters**, **`ExecutionContext`**, database outputs, and failure reasons—not just job status.

### 12.1. Do Not Manually Edit Metadata to Force Restarts

If a process is killed and `JobRepository` still shows `STARTED`, a new launch can be rejected because the framework thinks the instance is running. Do not run:

```sql
-- Anti-pattern; DO NOT blindly execute in production:
UPDATE BATCH_JOB_EXECUTION
SET STATUS = 'FAILED'
WHERE STATUS = 'STARTED';
```

Verify the old process is dead, no step is active, and locks/leases are released, then use the recovery/operator tools of your Spring Batch version. If the framework does not handle crash-stale statuses automatically, build fenced, audited operational recovery instead of blanket SQL updates.

### 12.2. Stop Differs from Process Kill

A stop request (via `JobOperator`/management API depending on version) is checked at safe points inside steps; it does not guarantee an immediate halt at any instruction. `SIGKILL`/pod OOM executes neither `finally` blocks nor Spring shutdown hooks. Graceful stop tests and hard crash tests must stay separate; a test merely throwing an exception from a writer does not prove JVM kill/rebalance behavior.

## 13. Self-Managed Checkpoint Pattern: Effect + Progress in One Transaction

When job logic is straightforward, a custom repository can use `JdbcTemplate`/`TransactionTemplate` to control chunks. For instance, with input ledger, output report, and `job_runs` in the same PostgreSQL instance:

```sql
CREATE TABLE report_entries (
    run_id UUID NOT NULL,
    source_entry_id BIGINT NOT NULL,
    amount_minor BIGINT NOT NULL,
    currency CHAR(3) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, source_entry_id)
);

CREATE INDEX idx_source_ledger_export
    ON ledger_entries (tenant_id, id);
```

`PRIMARY KEY (run_id, source_entry_id)` protects output idempotency on retry, yet **does not replace checkpoint atomicity**. If inputs are skipped due to a buggy cursor, uniqueness cannot locate missing items.

### 13.1. Processing One Chunk Across a Clear Commit Boundary

```java
@Service
public class ReportChunkProcessor {

    private final JdbcTemplate jdbc;

    public ReportChunkProcessor(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public int processNext(UUID runId, int chunkSize) {

        Long cursor = jdbc.queryForObject(
            """
            SELECT last_committed_id
            FROM job_runs
            WHERE run_id = ?
              AND status = 'RUNNING'
            FOR UPDATE
            """,
            Long.class,
            runId
        );

        if (cursor == null) {
            throw new IllegalStateException("Missing run");
        }

        Long high = jdbc.queryForObject(
            """
            SELECT target_high_watermark
            FROM job_runs
            WHERE run_id = ?
            """,
            Long.class,
            runId
        );

        if (high == null) {
            throw new IllegalStateException(
                "Input snapshot not assigned"
            );
        }

        UUID tenantId = jdbc.queryForObject(
            "SELECT tenant_id FROM job_runs WHERE run_id = ?",
            UUID.class,
            runId
        );

        List<LedgerRow> rows = jdbc.query(
            """
            SELECT id, amount_minor, currency
            FROM ledger_entries
            WHERE tenant_id = ?
              AND id > ?
              AND id <= ?
            ORDER BY id
            LIMIT ?
            """,
            (rs, index) -> new LedgerRow(
                rs.getLong("id"),
                rs.getLong("amount_minor"),
                rs.getString("currency")
            ),
            tenantId, cursor, high, chunkSize
        );

        for (LedgerRow row : rows) {
            jdbc.update(
                """
                INSERT INTO report_entries
                    (run_id, source_entry_id,
                     amount_minor, currency)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (run_id, source_entry_id)
                DO NOTHING
                """,
                runId, row.id(),
                row.amountMinor(), row.currency()
            );
        }

        if (!rows.isEmpty()) {
            long newCursor =
                rows.get(rows.size() - 1).id();

            jdbc.update(
                """
                UPDATE job_runs
                SET last_committed_id = ?,
                    completed_items = completed_items + ?,
                    version = version + 1,
                    updated_at = now()
                WHERE run_id = ?
                """,
                newCursor, rows.size(), runId
            );
        }

        return rows.size();
    }
}
```

**This example focuses on checkpointing**, not full scheduler/multi-worker-ready code. `LedgerRow` is an assumed record/domain class; `ledger_entries` and `report_entries` require migrations; `chunkSize` needs positive validation; source input needs a stable snapshot/visibility contract. `processNext` must be called through the Spring proxy so `@Transactional` takes effect.

### 13.2. Why Row Locking Helps

`SELECT ... FOR UPDATE` locks the job-run row inside the PostgreSQL transaction. Two concurrent `processNext(runId)` calls serialize, preventing them from reading the same cursor in one database. However:

- DB locks hold only **for the transaction**; they do not protect external HTTP calls after commit.
- Job execution ownership and stale workers still need **leases/fencing** across processes.
- `completed_items + rows.size()` assumes each input row passes once and all outputs count as processed; if `ON CONFLICT DO NOTHING` skips prior outputs, metrics must clearly distinguish `processed` vs `inserted`.
- When empty rows return, confirm whether **a durable snapshot ended** or concurrently committing rows were simply invisible yet.
- Source schema/filter changes across restarts must be validated via query fingerprints/snapshot keys.

### 13.3. Crash After Commit Before Return

Suppose `processNext` commits report entries and checkpoint 200, and the process dies right before returning to the caller. A new worker reads checkpoint 200 and continues after 200 without duplicating output. That is the strength of **atomic DB effect + cursor**.

If the transaction rolls back right after inserting report rows yet before committing the cursor, both roll back and restart reprocesses the chunk. Both scenarios can be tested explicitly via a failpoint **inside the transaction** and a failpoint **after method commit**.

## 14. COMPLETED Status Also Needs Exact Conditions

You cannot treat `rows.isEmpty()` alone as "job done" on sources with late-arriving data or in-flight transactions. With a stable snapshot:

```text
snapshotId = S-001
inputSet   = materialized IDs or commit-ordered watermark
cursor     = last committed item in S-001

If no items remain in snapshot S-001 after cursor
and all effects / outbox intents committed:
    mark COMPLETED.
```

For mutable or streaming sources, a job can be **continuous** and never enter `COMPLETED`. There, the checkpoint is simply a resume position; detecting end-of-batch is a business decision.

### 14.1. COMPLETED Must Persist Atomically with the Final Effect

Within the same DB, `status='COMPLETED'`, final summary, and outbox `ReportReady` can update inside the final transaction; if the job crashes before commit, restart idempotently repeats the transition. If uploading the report file to S3 is still underway, do not declare `COMPLETED` just because DB rows exist; use states like `GENERATING`, `UPLOADING`, `PUBLISHED` and reconcile when the object uploaded yet the DB mark did not commit.

## 15. Fault Injection Map: Crash Location Determines What Can Repeat

| Interruption Point | Durable State | Expected Restart Behavior |
|---|---|---|
| Before fetching input | No new effect/cursor | Re-fetch first unprocessed chunk |
| After fetch, before process | Unchanged | Re-read without skipping |
| After some item writes, before DB commit | Same DB TX rolls back | Re-read entire chunk |
| After DB checkpoint UPDATE, before commit | Same DB TX rolls back | Cursor does not falsely advance |
| After DB commit, before returning control | Cursor and effects committed | Continue after cursor |
| After external HTTP success, before local checkpoint | External effect may exist | Dedupe/reconcile, do not double-send |
| After outbox INSERT + commit, before publish | Intent durable | Relay sends on restart |
| After Kafka publish success, before mark sent | Broker may have event | Republish stable event ID, consumer idempotent |
| After multipart object PUT, before DB finalize | Object may exist | HEAD/GET reconcile |
| After claiming lease, before processing | Owner shifts/expires | Reclaim with fencing |
| Graceful stop between chunks | Committed progress preserved | Restart from committed boundary |
| Hard `SIGKILL` mid-chunk | No shutdown hooks | DB rollback + stale lease/recovery |
| Process alive yet heartbeat lost | Stale owner may still write | Epoch/fencing blocks late commit |

When a test claims "crash after checkpoint", clarify whether the checkpoint **actually committed**. Running `JdbcTemplate.update()` inside an uncommitted transaction does not mean the checkpoint is durable.

## 16. Off-PostgreSQL Side Effects: Checkpoints Need an Operation Ledger

A job sends each ledger row to an HTTP reporting service:

```text
POST /reports/{runId}/items/{sourceEntryId}
Idempotency-Key: report:{runId}:{sourceEntryId}
```

If the provider supports idempotency keys, reuse the stable key across **every retry of the same logical item** rather than generating new random keys. Store operation IDs/outcomes to reconcile HTTP timeouts:

```sql
CREATE TABLE export_operations (
    run_id UUID NOT NULL,
    source_entry_id BIGINT NOT NULL,
    operation_key TEXT NOT NULL UNIQUE,
    state VARCHAR(20) NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (run_id, source_entry_id)
);
```

A state machine like `PENDING → SENT → CONFIRMED` or `UNKNOWN_OUTCOME → RECONCILED` can be used. Never mark `SENT` or `COMPLETED` after merely queueing an HTTP request without durable confirmation. If the provider lacks idempotency/reconciliation, you cannot promise end-to-end **exactly once**; you need business compensation or an accepted duplicate/loss trade-off.

### 16.1. Outbox Decouples Checkpoints from External Delivery

In one DB TX, the job can insert report results, insert `export_outbox` with a stable operation ID, and advance the checkpoint. A relay delivers outbox items downstream; if the relay crashes after sending yet before marking sent, messages may resend. Receivers/providers need idempotency or outcome lookup. Here the checkpoint means **"durable delivery intent created"**, not "downstream received and processed".

### 16.2. Do Not Hold DB Transactions Open Across Long Network Calls

Calling HTTP while holding PostgreSQL row locks drives lock contention, pool exhaustion, and deadlocks when providers slow down. Usually commit short intents, perform external calls outside DB TX, and update terminal operation outcomes with versioning/CAS. Tests must cover stale responses/callbacks arriving after retries and worker turnover.

## 17. File Import Checkpoints: Byte Offsets Can Mislead

Suppose a multi-line CSV import stores `byteOffset=1_048_576`. Accurate resuming requires:

- Immutable file identified by `fileId`/size/digest/version.
- Known character encoding, BOM, line endings.
- Never seeking into the **middle** of a multi-byte Unicode code point.
- Handling CSV quoted fields spanning multiple physical lines.
- Restoring parser state such as multiline quotes, escapes, and header mappings.
- Never relying on byte offsets misaligned with logical record boundaries.
- For files on remote object stores, verifying Range GET/ETag/version semantics.
- Idempotent import output/processed-row IDs and durable checkpoints.

### 17.1. Use Logical Record Ordinals When Appropriate

A simple pattern for immutable files is persisting `lastCommittedRowNumber`, then restarting the reader and skipping N logical records with the exact same parser. This can be slower for huge files yet safer than seeking to raw bytes. Some parsers maintain stateful record-boundary checkpoints (offset + parser state); test files containing multiline quoted fields and UTF-8 characters.

### 17.2. Source File Replaced Mid-Job

If the source file is overwritten under the same `fileId`, row 10,000 from V1 can point to completely different data in V2. Before resuming, compare immutable object version/size/strong digest or snapshot identity; on mismatch, fail/quarantine or start a new logical import run instead of silently continuing.

## 18. Scheduler Triggers Are Not Job Checkpoints

Spring `@Scheduled` invokes a method by cron/fixed delay/fixed rate, without providing **durable checkpoints**, **persistent `JobInstance`s**, or **distributed single-owner guarantees**:

```java
@Component
class ExportScheduler {

    private final ExportCoordinator coordinator;

    ExportScheduler(ExportCoordinator coordinator) {
        this.coordinator = coordinator;
    }

    @Scheduled(cron = "0 0 1 * * *", zone = "UTC")
    void enqueueDailyExport() {
        coordinator.createOrResume(
            LocalDate.now(ZoneOffset.UTC).minusDays(1)
        );
    }
}
```

`ExportCoordinator` must resolve business date, unique logical run key, ownership, restart policy, and durable checkpoints. When multiple pods run the same cron, unique run keys and lease/scheduler coordination prevent duplicates. Computing business date in UTC is valid only if the contract specifies UTC; tenant time zones and DST need dedicated tests.

### 18.1. Different Technologies Solve Different Layers

| Mechanism | Responsibility | Does Not Guarantee By Itself |
|---|---|---|
| `@Scheduled` | In-JVM trigger | Persistent job state, distributed locks |
| Quartz JDBC `JobStore` | Persistent triggers, misfire/clustering | Business checkpoints, external idempotency |
| ShedLock/distributed scheduler lock | Reduces duplicate scheduled invocations | Item-by-item resume |
| Spring Batch `JobRepository` | Job/step execution metadata | Atomicity with remote HTTP |
| Custom PostgreSQL `job_runs` | Cursor, lease, status per design | Retry/recovery unless implemented |
| Kubernetes CronJob | Spawns Jobs by schedule/policy | Business checkpoints after pod kill |
| Kafka consumer offsets | Read position in topic partition | Output DB transaction by default |

The scheduler can fire repeatedly if **creating/claiming the logical run key is idempotent**. Never rely solely on `concurrencyPolicy=Forbid` or cron locks to guard manual launches, stale workers, and process restarts.

### 18.2. Misfire/Downtime Is a Separate Concern

If the service is down from 00:00 to 04:00, should missed runs be created? Should backlogs be capped, stale runs skipped, or day D-2 finish before D-1 starts? Scheduler tests must follow the **business date and misfire contract**, not merely check that a cron expression fires "on schedule".

## 19. Leases, Heartbeats, and Fencing for Multiple Workers

Worker A claims job R and loses connectivity without heartbeating. After lease expiry, worker B claims R. Yet A may still be running and attempt to write results when the network returns. **Lease expiry does not automatically stop stale owners**; fencing tokens/epochs are needed at business commits.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant DB as Job state PostgreSQL
    participant B as Worker B
    A->>DB: Claim R epoch=7
    Note over A: Pause, missed heartbeat
    B->>DB: Claim expired R epoch=8
    DB-->>B: Owner epoch=8
    A->>DB: Commit using epoch=7
    DB-->>A: Rejected by fencing condition
    B->>DB: Commit chunk with epoch=8
    DB-->>B: Success
```

### 19.1. Atomic Claim in PostgreSQL

```sql
UPDATE job_runs
SET lease_owner = :worker_id,
    lease_epoch = lease_epoch + 1,
    lease_until = now() + INTERVAL '30 seconds',
    attempt = attempt + 1,
    status = 'RUNNING',
    version = version + 1,
    updated_at = now()
WHERE run_id = :run_id
  AND status IN ('PENDING','RUNNING','FAILED')
  AND (
      lease_until IS NULL
      OR lease_until < now()
  )
RETURNING lease_epoch;
```

This is **illustrative**: reclaiming `FAILED` or expired `RUNNING` runs must follow retry/backoff/stop/cancel/recovery policies rather than mutating production states blindly. A 30-second lease is just an example; size it to processing duration, heartbeat frequency, and network failure budgets. PostgreSQL row updates/locking serialize competing claimers.

### 19.2. Fencing at Commit Time

```sql
UPDATE job_runs
SET last_committed_id = :new_cursor,
    completed_items = completed_items + :chunk_count,
    version = version + 1,
    updated_at = now()
WHERE run_id = :run_id
  AND lease_owner = :worker_id
  AND lease_epoch = :epoch
  AND status = 'RUNNING'
  AND lease_until > now()
  AND last_committed_id = :expected_cursor;
```

Affected rows must equal 1; otherwise roll back **all chunk business writes in the same transaction**. For external outputs, PostgreSQL fencing does not block stale HTTP/payment calls already sent—external idempotency keys, provider preconditions, or outbox are required.

### 19.3. Heartbeats Do Not Replace Fencing

```sql
UPDATE job_runs
SET lease_until = now() + INTERVAL '30 seconds',
    updated_at = now()
WHERE run_id = :run_id
  AND lease_owner = :worker_id
  AND lease_epoch = :epoch
  AND status = 'RUNNING';
```

When 0 rows update, the worker must recognize lost ownership. Use DB time to minimize clock skew instead of relying solely on pod machine clocks. If chunks hold row locks too long, heartbeats on separate transactions may also block; keep chunks short, set sensible deadlines, or decouple fenced lease architectures.

## 20. Resuming After Hard Crash Differs from Graceful Stop

**Graceful stop:** worker receives `STOPPING`, completes or rolls back the active chunk, checkpoints at a committed boundary, and transitions to `STOPPED`.

**Hard crash:** `SIGKILL`/OOM/node loss gives no guarantee of running `finally`/shutdown hooks. Open transactions usually roll back when connections close; run status/lease may remain `RUNNING` and need recovery. Never treat `RUNNING` as proof a process is alive.

### 20.1. Stopping Mid-Chunk

```text
Chunk 1 (1..100) COMMIT.
Stop request arrives while chunk 2 is running.
Option A: finish chunk 2, COMMIT, then STOPPED.
Option B: roll back chunk 2 and STOPPED at cursor=100.

Never set cursor=150 unless corresponding business effects committed.
```

Tests use latches/probes at chunk boundaries instead of `Thread.sleep(1000)`, then assert state/DB after stop and restart.

### 20.2. True Hard-Crash Tests Need a Separate Process

1. Initialize a PostgreSQL Testcontainer and durable input/`JobRepository`.
2. Launch a separate worker subprocess/container connected to the same DB.
3. Wait for a checkpoint to commit via DB query/probe.
4. Kill the worker at the coordinated point.
5. Wait for old connections to close and assert DB state after rollback/commit.
6. Launch a new worker process with the same identifying run key.
7. Await terminal status; verify zero missing/duplicate outputs.
8. Shut down processes and clean up by ownership.

This test is heavier than in-JVM exception tests, yet is what proves **in-memory state genuinely vanishes**. Pick high-value crash scenarios rather than spawning subprocesses for every unit test.

### 20.3. Post-Commit Fault Hooks Still Add Value

```java
int processed = chunkService.processNext(runId, 100);
// Transactional method via Spring proxy already completed.
faultHook.failOnceAfterCommit(runId);
// Launcher sees failure; DB checkpoint already committed.
```

A subsequent execution can resume after the committed cursor. This simulates the **post-commit window**, though it does not fully replace pod-kill/connection teardown tests.

## 21. Job Progress Differs from Kafka Offsets and ACKs

A pipeline `Kafka → PostgreSQL job → HTTP service` has at least three states:

1. Kafka offset per consumer group/topic-partition.
2. PostgreSQL job cursor/`ExecutionContext` and item business effects.
3. External operation terminal outcome/acknowledgment.

Committing Kafka offsets before DB effects risks losing work on crash. Committing DB before offsets requires idempotent redelivery. If output is a Kafka publish, producer ack only proves the broker step per semantics—target consumers have not necessarily applied it.

### 21.1. Job Events Inbox

```sql
CREATE TABLE processed_job_events (
    consumer_name TEXT NOT NULL,
    event_id UUID NOT NULL,
    run_id UUID NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
```

Inbox marker + job state transition should commit in the same PostgreSQL transaction. If Kafka redelivers because offsets did not commit, the same `eventId` does not spawn a second run. Same ID with conflicting payload warrants an integrity diagnostic rather than blindly ignoring via `ON CONFLICT DO NOTHING`.

### 21.2. Job Completed Outbox Event

Write outbox `ReportGenerated(eventId=E, runId=R)` **in the same transaction** as terminal state and final output pointer if on the same DB. The relay publishes after commit. If the relay crashes after publish before marking sent, receivers dedupe by stable `eventId`; never emit `ReportGenerated` before the report file actually exists in the right object version.

## 22. Checkpoint Format Across New Deployments

A job paused mid-run under app V1 may encounter issues after deploying V2: old serialized `ExecutionContext` fails deserialization; reader query/filter/ordering changed; step/`ItemStream` names changed; CSV parser counts records differently; old API pagination tokens expired; or migrations altered input schemas.

### 22.1. Migration Policy Must Be Deliberate

- Keep V1 workers draining old jobs while V2 runs only new runs.
- Write converters/upcasters for checkpoints and input schemas.
- Fail restarts clearly so operators choose an audited replay from snapshot.
- Record job-definition version, checkpoint-schema version, and source query fingerprint at run creation.
- Preserve stable operation/idempotency keys across versions for the same logical run.

**Never silently reset the cursor to 0 on deserialization failure.** That can re-issue payments/emails or create duplicates. If V2 promises to resume V1 runs, regression tests must load persisted V1 checkpoint fixtures into V2.

### 22.2. Source Schema/Version Matters Too

If a source table just migrated, the same cursor may mean something else because joins/filters changed. Metadata should store `inputSchemaVersion`, `queryFingerprint`, and `snapshotId`; test restarts against migrated data per policy.

## 23. Retention, Auditing, and Operating JobRepository

`JobRepository`/job state accumulates many executions; cleanup must preserve recovery capability:

- Never delete checkpoints of non-terminal runs or runs with unknown external effects.
- Completed jobs and error/skip audits follow business/legal retention policies.
- Clean up by run owner/tenant/status; never `TRUNCATE JobRepository` on a shared DB.
- Serialized checkpoints need migration/versioning if retained long-term.
- Lease claims, stops, manual reruns, and recovery decisions should be audited.
- Historical reruns do not require keeping raw transient checkpoints forever, yet source/history must remain sufficient.

### 23.1. Dashboards Should Surface

| Field | Question Answered |
|---|---|
| Job name, tenant, business date, revision | Which logical run? |
| `JobInstance`/`JobExecution` IDs | Which attempt? |
| Status and `ExitStatus` | `FAILED`, `STOPPED`, `RUNNING`, or `COMPLETED`? |
| Last committed cursor | Where to resume from? |
| Source snapshot/high-water mark | What input scope? |
| Read/write/skip counts | True progress? |
| Lease owner/epoch/heartbeat | Which worker holds ownership? |
| Last error/retry budget | Can it self-recover? |
| Outbox/unknown outcomes | Are external effects terminal? |
| Start/update/complete timestamps | Is it stuck? |
| Checkpoint schema version | Can new code restore it? |
| Reconciliation state | Any orphaned/missing effects? |

Never store credentials, raw tokens, PII, or payment payloads in `ExecutionContext`/logs; store only minimal identifiers/state.

## 24. Side Effects Must Be Idempotent per Business Operation

| Effect | Stable Key | What to Avoid |
|---|---|---|
| Report line | `(runId, sourceEntryId)` | Duplicate rows on restart |
| Charge payment | `paymentOperationId` | New key on each timeout retry |
| Notification | `(notificationType, recipientId, eventId)` | Duplicate emails |
| Document generation | `(documentId, version)` | Object bytes disagreeing with metadata |
| Kafka publish | `eventId` | New event ID on relay retry |
| Read model | `(projectionName, sourceEventId)` | Replays regressing state |
| CSV import record | `(fileDigest, logicalRowKey)` | Changed file reusing old cursor |
| Scheduled run | `(jobName, tenant, businessDate, revision)` | Cron spawning duplicate logical runs |
| Webhook | `(subscriptionId, eventId)` | Non-idempotent receiver |

Deduplicating solely by `runId` fails if business rules allow exporting a new revision of the same report. Deduplicating `sourceEntryId` system-wide can prevent two valid reports from sharing a record. Pick the **right scope** and test same-key/different-payload per policy.

## 25. Timeouts, Retry/Backoff, and Failure Classification

During dependency outages or DB deadlocks, retrying too fast stalls progress, expires leases, and causes other workers to reclaim the run. Infinite retries mask business failures.

```text
Transient database error
  -> retry entire transaction with bounded backoff
  -> if recovered: commit same chunk
  -> if budget exhausted: FAILED/PENDING_RETRY
  -> preserve last committed cursor
  -> alert with runId + error category
```

| Error | Handling | Conditions |
|---|---|---|
| SQL deadlock/serialization conflict | Bounded transaction retry | No duplicate output |
| DB unavailable | Backoff/failure state | Cursor does not advance |
| Invalid input schema | Quarantine/skip per contract | No infinite retry |
| HTTP timeout after send | Unknown outcome | Provider key + reconcile |
| HTTP 429 | Backoff/`Retry-After` | Honor rate limits |
| Unique conflict from same operation commit | Idempotent success after verification | Compare payload/owner |
| Constraint conflict from differing data | Integrity incident | Never treat as silent success |
| Disk full/temp file failure | Cleanup/retry after remediation | Remove partial data |
| Incompatible checkpoint format | Fail fast/manual recovery | Never blindly reset cursor |
| Lease epoch lost | Stop worker | Fencing |
| Duplicate scheduler trigger | Join/reject existing run | Unique logical key |
| Job timeout yet DB call still running | Fenced cancel/recovery | Never assume instant abort |

### 25.1. Stacked Multi-Layer Retries

Schedulers, Spring Batch retry/skip, service-level `@Retryable`, HTTP clients, and outbox relays can multiply attempts. Assign retry ownership clearly by layer. For non-atomic effects, preserve the same operation key across all layers and reconcile unknown outcomes.

### 25.2. FAILED Does Not Mean All Effects Rolled Back

A job `FAILED` at chunk 70 may already have committed chunks 1–69. Failure in chunk 70 does not roll back 69 commits. Tests must verify **committed state chunk by chunk**, never assuming `JobExecution` `FAILED` equals empty output.

## 26. Choosing Test Layers for Checkpoints and Restarts

A test suite can split along **trust boundaries**:

| Layer | Infrastructure | Proven | Not Yet Proven |
|---|---|---|---|
| Unit reader/cursor | JUnit + fixed data | Cursor math, boundary logic | DB transactions/locking |
| Repository integration | PostgreSQL Testcontainers | Durable checkpoints, uniqueness, CAS, rollback | Process restarts/external effects |
| Custom worker integration | Spring TestContext + PostgreSQL | Chunk commits, resume, output uniqueness | Kafka if unused |
| Spring Batch integration | `@SpringBatchTest` + SQL `JobRepository` | `FAILED` → new execution, `ExecutionContext` restore | JVM hard crash |
| Worker-process test | Two processes + PostgreSQL | Progress survives process kill | Provider idempotency if untested |
| HTTP contract test | Stub provider | Timeouts/retry keys/unknown outcomes | Live provider behavior |
| Broker/outbox test | Kafka/RabbitMQ Testcontainers | Redelivery/retry creates no duplicate effects | Input snapshots if unchecked |
| Scheduler multi-worker test | DB + concurrent workers | Logical run uniqueness, leases/fencing | K8s CronJob deployment |
| Deployment smoke | Real scheduler/network/config | DNS/TLS/operability | Destructive fault injection |

**Never call a test that merely throws an exception a hard-kill test.** In-JVM fault injection is valuable when anchored to exact commit boundaries.

### 26.1. Minimum Scenarios

1. Run from start → accurate output and terminal status.
2. Fail before chunk commit → output and cursor roll back.
3. Fail after chunk commit → restart from new cursor without duplicates.
4. Same identifying `JobParameters` → restarts `FAILED` execution inside same `JobInstance`.
5. Completed instance is not blindly relaunched.
6. Duplicate scheduler trigger → single logical run.
7. Two workers claim lease → one owner, stale epoch cannot commit.
8. HTTP succeeds yet local timeout → same key/reconciliation.
9. Input changes while paused → snapshot/cursor policy prevents misses.
10. Incompatible checkpoint version → cleanly migrated/rejected, never reset.

## 27. JUnit, Spring TestContext, and PostgreSQL Testcontainers

Example Gradle Kotlin DSL for compatible Spring Boot 3.x / Spring Batch 5.x / Testcontainers Java 1.x:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-batch")
    implementation("org.springframework.boot:spring-boot-starter-jdbc")
    runtimeOnly("org.postgresql:postgresql")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.springframework.batch:spring-batch-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:postgresql")
    testImplementation("org.awaitility:awaitility")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Dependencies/Java/Testcontainers APIs can shift across major versions. Use real PostgreSQL to test row locks, unique constraints, and rollbacks; H2 cannot substitute when verifying production SQL semantics.

### 27.1. Spring Boot Test Context

```java
@Testcontainers
@SpringBootTest(
    classes = BillingExportApplication.class,
    properties = {
        "spring.batch.job.enabled=false"
    }
)
class ExportCheckpointIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine")
            .withDatabaseName("checkpoint_it");

    @DynamicPropertySource
    static void dbProperties(
            DynamicPropertyRegistry registry) {

        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired JdbcTemplate jdbc;
    @Autowired ReportChunkProcessor processor;

    // Migrations create ledger_entries/report_entries/job_runs.
}
```

`BillingExportApplication` and schemas are prerequisites not included in the snippet. When using `JobRepository`, create `BATCH_*` tables via migrations **or** compatible test-only initialization, never running both simultaneously on the same tables. `spring.batch.job.enabled=false` prevents auto-runs before fixtures are seeded.

### 27.2. Fixtures Must Commit Before Workers Read

```text
tenantId  = test-owned UUID
runId     = test-owned UUID for logical run
sourceIds = 8 DB-assigned IDs, ORDER BY id
status    = RUNNING
cursor    = 0
snapshot  = 8 rows committed before job runs
```

Avoid `@Transactional` spanning the whole JUnit method when proving a worker committed; fixture rows seeded inside an uncommitted test transaction may be invisible to worker threads. Query committed rows after the handler completes.

### 27.3. Assert Exact Set, Not Just COUNT

If expected IDs are `{A, B, C, D, E, F, G, H}`, a count of 8 can mask a duplicate A and missing H when unique constraints are absent. Assert:

- Output source ID set equals expected set.
- Count per `(runId, sourceEntryId)` = 1.
- Amounts/currencies or checksums match source.
- Cursor equals the snapshot's final key.
- Terminal status is accurate with zero pending operations.
- No output leaked to other tenants/runs.

### 27.4. Spring Context Cache and Container Lifetime

JUnit `@Container static` fields typically follow the test class lifecycle, while Spring TestContext may reuse a cached `ApplicationContext` across classes. A cached datasource pointing to a stopped container's mapped port breaks the whole suite. Align container/context lifecycles; `@DirtiesContext` does not delete committed rows in a shared DB.

## 28. Testing Chunk Rollback and Restart in a Custom Worker

Suppose `ReportChunkProcessor.processNext(runId, chunkSize)` from Section 13 commits report writes and checkpoints in a shared PostgreSQL transaction.

### 28.1. Multi-Chunk Happy Path

```java
@Test
void processesEightRowsInThreeChunks() {
    UUID runId = UUID.randomUUID();
    UUID tenantId = UUID.randomUUID();

    List<Long> ids = seedEightCommittedLedgerRows(
        tenantId
    );

    createRunningJob(
        runId, tenantId, ids.get(ids.size() - 1)
    );

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);
    assertThat(readCursor(runId)).isEqualTo(ids.get(2));

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);
    assertThat(readCursor(runId)).isEqualTo(ids.get(5));

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(2);
    assertThat(readCursor(runId)).isEqualTo(ids.get(7));

    assertThat(processor.processNext(runId, 3))
        .isZero();

    assertReportContainsExactly(runId, ids);
}
```

Helpers `seedEightCommittedLedgerRows`, `createRunningJob`, `readCursor`, and `assertReportContainsExactly` must be implemented against real DB fixtures. `processNext` does not automatically mark `COMPLETED` on empty results, so this does not test terminal-state transitions.

### 28.2. Failure Before Checkpoint: Rolls Back Outputs Too

Add a test hook interface with a no-op production implementation:

```java
interface ChunkFaultHook {
    void beforeCheckpoint(UUID runId);
    void afterCommittedChunk(UUID runId);
}
```

`beforeCheckpoint` runs inside `ReportChunkProcessor` **after inserting output, before the checkpoint UPDATE, still inside the transaction**. It throws an unchecked exception exactly once.

```java
@Test
void failureBeforeCheckpointRollsBackOutputs() {
    UUID runId = seedRunWithThreeRows();

    faultHook.failOnceBeforeCheckpoint(runId);

    assertThrows(
        SimulatedCrashException.class,
        () -> processor.processNext(runId, 3)
    );

    assertThat(readCursor(runId)).isZero();
    assertThat(readReportCount(runId)).isZero();

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);
    assertThat(readReportCount(runId)).isEqualTo(3);
}
```

`processor` must be a Spring-managed bean invoked via its transactional proxy; if self-invocation bypasses the proxy, the test no longer verifies the intended transaction. The hook must be wired into the real production code path, not merely thrown from the test method.

### 28.3. Crash After Commit: Resumes from New Cursor

`afterCommittedChunk` sits in the coordinator **outside** the transactional method and runs only after `processNext` returns:

```java
@Test
void failureAfterCommitResumesFromDurableCursor() {
    UUID runId = UUID.randomUUID();
    List<Long> ids = seedEightRowsAndRun(runId);

    assertThat(processor.processNext(runId, 3))
        .isEqualTo(3);

    faultHook.failOnceAfterCommittedChunk(runId);

    assertThrows(
        SimulatedCrashException.class,
        () -> coordinator.processOneChunk(runId, 3)
    );

    // Coordinator committed the second chunk before throwing.
    assertThat(readCursor(runId)).isEqualTo(ids.get(5));

    // New call reads progress from PostgreSQL.
    assertThat(processor.processNext(runId, 3))
        .isEqualTo(2);

    assertReportContainsExactly(runId, ids);
}
```

`coordinator.processOneChunk` assumes calling the processor for IDs 4–6 and then invoking the post-commit hook without opening an outer transaction. This test reproduces the logical crash window rather than a hard OS kill. Scope fault hooks by `runId` to prevent interference across parallel tests.

## 29. Spring Batch Restart: Two JobExecutions, One JobInstance

Spring Batch test example: source has 8 rows, chunk size 3, `ItemStream` reader stores state in `ExecutionContext`. A test-only writer throws **the first time a chunk contains the 4th row**, before writing that chunk's outputs. The first execution becomes `FAILED` after chunk 1 committed; the second execution uses the old identifying parameters and continues.

### 29.1. Fail-Once Writer

```java
final class FailOnceOnFourthRow
        implements ItemWriter<ExportRow> {

    private final AtomicBoolean firstFailure =
        new AtomicBoolean(true);

    private final JdbcTemplate jdbc;

    FailOnceOnFourthRow(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends ExportRow> chunk) {
        boolean hasFourth = chunk.getItems()
            .stream()
            .anyMatch(item -> item.ordinal() == 4);

        if (hasFourth
                && firstFailure.compareAndSet(true, false)) {
            throw new SimulatedCrashException(
                "Fail second chunk once"
            );
        }

        for (ExportRow row : chunk) {
            jdbc.update(
                """
                INSERT INTO report_entries
                    (run_id, source_entry_id,
                     amount_minor, currency)
                VALUES (?, ?, ?, ?)
                ON CONFLICT (run_id,source_entry_id)
                DO NOTHING
                """,
                row.runId(),
                row.sourceEntryId(),
                row.amountMinor(),
                row.currency()
            );
        }
    }
}
```

`ExportRow.ordinal()` is a test fixture row ordinal; the writer must be a step bean sharing the right transaction manager/datasource. `AtomicBoolean` serves **same-JVM** tests only; hard process restarts require failpoints coordinated per attempt outside memory.

### 29.2. Two Launches with Identical Identifying Parameters

```java
@Test
void failedExecutionRestartsSameJobInstance()
        throws Exception {

    UUID tenant = UUID.randomUUID();
    UUID runId = UUID.randomUUID();

    seedEightCommittedRows(tenant, runId);

    JobParameters params = new JobParametersBuilder()
        .addString("tenantId", tenant.toString(), true)
        .addString("runId", runId.toString(), true)
        .toJobParameters();

    JobExecution first = jobLauncher.run(
        billingExportJob, params
    );

    assertThat(first.getStatus())
        .isEqualTo(BatchStatus.FAILED);
    assertThat(readReportCount(runId))
        .isEqualTo(3L);

    JobExecution second = jobLauncher.run(
        billingExportJob, params
    );

    assertThat(second.getStatus())
        .isEqualTo(BatchStatus.COMPLETED);

    assertThat(second.getJobInstance().getInstanceId())
        .isEqualTo(
            first.getJobInstance().getInstanceId()
        );

    assertThat(second.getId())
        .isNotEqualTo(first.getId());

    assertReportContainsExactlyEightEntries(runId);
}
```

**Test skeleton:** requires `@SpringBatchTest`/`@SpringBootTest`, `JobLauncher`, `billingExportJob`, step-scoped restartable reader, PostgreSQL `JobRepository`/schema, source fixtures, and the writer. `JobLauncher.run` can return before termination if configured with an async executor; in that case use `JobExplorer` and Awaitility to await `FAILED`/`COMPLETED` before asserting. With a synchronous launcher, direct assertions apply.

### 29.3. Checking Metadata and Output Beyond JobExecution Status

- First execution `FAILED`, first chunk of 3 output rows committed.
- Step `ExecutionContext` persisted reader progress after chunk 1.
- Second execution belongs to the **same `JobInstance`** with a new execution ID.
- Reader resumes after the committed chunk without skipping rows 4–8.
- Output contains the **exact set** of eight source IDs, each once.
- Read/write/commit/rollback counters reflect behavior (retry/skip counts differ per policy).
- Relaunching the same completed identifying parameters is rejected or produces no extra output per contract.
- Rerunning with a new revision produces a separate `JobInstance`, tested independently.

**Two `jobLauncher.run` calls in the same context are not a JVM crash.** Hard-crash tests must split attempts across two worker processes sharing **the same persisted PostgreSQL**, without relying on static/test bean flags.

## 30. Testing Races: Duplicate Launch, Lease Expiry, and Stale Workers

### 30.1. Two Schedulers Creating the Same Logical Run

Have two threads/transactions concurrently invoke `createOrResume(jobName, tenant, date, revision)`:

```java
@Test
void duplicateTriggerCreatesOneLogicalRun()
        throws Exception {

    UUID tenantId = UUID.randomUUID();
    LocalDate day = LocalDate.of(2026, 12, 11);

    List<UUID> runIds = raceTwoCalls(() ->
        coordinator.createOrResume(
            "billing-export", tenantId, day, 1
        )
    );

    assertThat(runIds).hasSize(2);
    assertThat(runIds.get(0))
        .isEqualTo(runIds.get(1));

    assertThat(countRuns(
        "billing-export", tenantId, day, 1
    )).isEqualTo(1L);
}
```

`raceTwoCalls` is a helper using `ExecutorService`/`CountDownLatch`, not built into JUnit. Expecting both callers to receive the same `runId` holds only if the coordinator contract chooses **join existing**; another design may return a conflict to the losing caller. The key invariant is **one** logical run record, rather than forcing one API behavior everywhere.

### 30.2. Lease Takeover and Fencing Test

```text
Given:
  Worker A claims R -> epoch 7.
  A pauses before business commit.
  Lease A expires by DB clock in test-owned database.
  Worker B claims R -> epoch 8.

When:
  A attempts to commit chunk with epoch 7.
  B commits chunk with epoch 8.

Then:
  A's transaction rolls back, saving no business effect.
  B's output and checkpoint commit exactly once.
  Cursor advances under B, owner=B, epoch=8.
```

Use barriers/row locks/fault hooks to force interleavings instead of `Thread.sleep(15)`. Never alter system clocks or expire leases belonging to other workers in a shared database.

### 30.3. Heartbeat Test

- Owner epoch 8 heartbeat succeeds → `lease_until` extends by DB clock.
- Old owner epoch 7 heartbeat → 0 rows updated.
- Worker A detects lost ownership → stops starting new work.
- Worker B proceeds without duplicate effects/cursors.
- If long-held chunk row locks stall heartbeats, tests/metrics expose it rather than just increasing leases indefinitely.

### 30.4. DB Fencing Does Not Block Stale HTTP Requests

An important scenario:

1. A calls an external provider with stable key K; provider succeeds yet A times out.
2. B takes over the job and retries the same item using **K**.
3. Provider stub/API returns the same logical result without creating a second effect.
4. B records/reconciles the outcome and commits the cursor.
5. If the provider lacks idempotency/reconciliation, never claim exactly-once.

## 31. Observing Checkpoints and Stuck States

A `RUNNING` job whose checkpoint does not advance for hours may be stuck in infinite retries, deadlocked, blocked on downstream, missing heartbeats, or running as a zombie worker. Monitor business progress:

| Metric | Meaning |
|---|---|
| `jobs_started_total` | Logical runs/executions started |
| `jobs_restarted_total` | Restart count |
| `jobs_completed_total` | Terminal successes |
| `jobs_failed_total` | Terminal failures |
| `checkpoint_commits_total` | Committed progress chunks |
| `last_checkpoint_age_seconds` | Time without forward progress |
| `checkpoint_cursor_lag` | Remaining work in snapshot |
| `chunk_commit_duration_seconds` | Transaction/chunk latency |
| `items_read_total` | Records read |
| `items_written_total` | Actual committed outputs |
| `items_skipped_total` | Items skipped per policy |
| `replayed_items_total` | Items reprocessed after restart |
| `duplicate_effect_prevented_total` | Idempotency hits |
| `lease_takeovers_total` | Worker owner transitions |
| `stale_fence_rejections_total` | Rejected stale workers |
| `outbox_oldest_pending_age` | External delivery backlog |
| `unknown_outcome_operations_total` | Effects needing reconciliation |
| `job_recovery_duration_seconds` | Time from failure to convergence |
| `orphan_jobs_total` | `RUNNING` metadata without live owner |

Do not use raw `runId`/user ID as metric labels across tasks when cardinality is high. Put correlation/run IDs into structured logs/traces with proper retention and redaction, without logging secrets/financial payloads.

### 31.1. Information-Controlled Log Entry

```json
{
  "jobName": "billing-export",
  "runId": "4f6af250-d9f8-4c51-97e7-98d713b89c9d",
  "executionAttempt": 2,
  "workerId": "worker-B",
  "leaseEpoch": 8,
  "chunkFromExclusive": 1000,
  "chunkToInclusive": 1100,
  "commitOutcome": "COMMITTED",
  "checkpointVersion": 23,
  "rowsWritten": 100,
  "restartedFromCheckpoint": true
}
```

Values are illustrative. Logs must distinguish `WRITING` from `COMMITTED`; a checkpoint UPDATE inside an uncommitted transaction is not durable state. On error, record error category, expected/current cursor, lease epoch, and redacted operation keys.

## 32. Isolating Fixtures, State, and Lifecycle in Parallel CI

Checkpoint tests have state outliving a single test method: `job_runs`, Spring Batch `BATCH_*`, input/output/outbox rows, leases/epochs, Kafka offsets, HTTP stub requests, report objects, scheduler triggers, executor threads, cached Spring contexts, and fault hooks.

| Resource | Ownership | Cleanup |
|---|---|---|
| Logical job key | `jobName+tenant+date+revision` per scenario | Only test-owned runs |
| `runId` | Fresh UUID per logical run | Checkpoints/outputs by run |
| `JobParameters` | Same identifying values on restart | Metadata matches `JobInstance` |
| Source rows | Test-owned tenant/snapshot | Delete by owner |
| Operation keys | Stable across retries of same run, distinct across runs | Outbox/provider requests |
| Lease owner/epoch | Belongs solely to test run | Release/stop proper worker |
| PostgreSQL DB | Dedicated container or schema/tenant | Container teardown/owner delete |
| Scheduler trigger | Test-owned ID | Delete exact trigger |
| Kafka topic/group | Test-owned if broker shared | Never reset another worker's offsets |
| HTTP stub | Test-owned port/session | Reset calls per scenario |
| Report object | Dedicated run/UUID/version key | Delete exact object/version |
| Test fault hook | Keyed map by `runId` | Clear after test |
| Executor/process | Dedicated test worker | Stop/join before teardown |
| Spring context | Bound to live containers | Never reuse stopped ports |

### 32.1. Stop Writers Before Cleaning Up

A test deleting `report_entries` while a worker still runs can see the worker re-insert rows after cleanup and break the next test. Order:

1. Await terminal condition or record failure with a bounded deadline.
2. Stop test-owned workers/relays/retry schedulers and await quiescence.
3. Clean up DB rows by `runId`/tenant, respecting FKs.
4. Clean up objects, topics, queues, and temp files by owner.
5. Reset fault hooks/probes/leases and close connections.
6. Close containers per lifecycle; never leave cached Spring contexts pointing at stopped endpoints.

Never `TRUNCATE BATCH_JOB_EXECUTION` or `DELETE FROM job_runs` table-wide in a shared DB. Never kill a global scheduler/production worker for testing.

### 32.2. A Restart Test Must Contain Both Attempts

Do not depend on test A creating data for test B via `@TestMethodOrder`, unless intentionally orchestrating a managed stateful workflow within one scenario. Each restart integration test should seed inputs, run the first attempt, inject the fault, run the second attempt, assert state, and clean up.

### 32.3. Bounded Async Wait Instead of Sleep

```java
await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() -> {
        assertThat(readJobStatus(runId))
            .isEqualTo("COMPLETED");
        assertThat(readReportCount(runId))
            .isEqualTo(8L);
    });
```

`20 seconds` is an example timeout, not a production SLA. On timeout, log committed cursor, error category, lease epoch, `JobExecution` ID, pending outbox, and worker status. Never raise `Thread.sleep` to paper over concurrency bugs.

## 33. Checkpoint/Restart/Recovery Test Matrix

| ID | Scenario | Assertion |
|---|---|---|
| B01 | Run full input | `COMPLETED`, exact output set |
| B02 | Chunk commit succeeds | Cursor equals last committed key |
| B03 | Throw after fetch before write | Cursor unchanged |
| B04 | Throw after some writes before commit | Output/cursor roll back |
| B05 | Throw after checkpoint update before commit | No false progress |
| B06 | Throw after commit before response | Resumes past committed cursor |
| B07 | `FAILED` execution, same identifying params | Same `JobInstance`, new `JobExecution` |
| B08 | Relaunch `COMPLETED` instance | Does not blindly rerun |
| B09 | Increment identifying revision | New instance per contract |
| B10 | Add identifying timestamp per launch | Test catches lack of real restart |
| B11 | Non-unique sort key | Test catches skipped/duplicate rows |
| B12 | Sparse source IDs | Keyset does not drift |
| B13 | Smaller ID commits after larger ID | Snapshot/CDC policy protects |
| B14 | Insert/delete during offset paging | Detects page-shift risk |
| B15 | Composite timestamp + ID | Does not miss rows sharing timestamp |
| B16 | Remote cursor token expired | Fails/reconciles cleanly, no blind reset |
| B17 | UTF-8 multiline CSV | Resumes on exact logical row |
| B18 | CSV source version altered | Checkpoint mismatch blocked |
| B19 | Duplicate cron triggers | Single logical run |
| B20 | Scheduler downtime | Misfire/business-date policy applied |
| B21 | Graceful stop mid-chunk | `STOPPED` at committed boundary |
| B22 | `SIGKILL` worker mid-transaction | Rolls back and restarts |
| B23 | Stale `STARTED` execution metadata | Controlled recovery |
| B24 | Lease takeover | Accurate new epoch |
| B25 | Old epoch commits | Fencing rolls back output too |
| B26 | Old epoch heartbeat | Does not extend lease |
| B27 | Long chunk lock | Heartbeat starvation detected |
| B28 | HTTP success then local crash | Single downstream effect via stable key |
| B29 | HTTP timeout unknown outcome | Query/reconcile |
| B30 | Outbox publish then crash | Stable event ID, consumer dedupes |
| B31 | Kafka offset fails after DB commit | Safe redelivery |
| B32 | Kafka offset commits before DB | Test detects loss risk |
| B33 | `ExecutionContext` V1→V2 | Migrates or fails explicitly |
| B34 | Query/filter changes post-deploy | Snapshot fingerprint guard |
| B35 | Skip invalid record | Audited + accurate checkpoint |
| B36 | Deadlock retry | No duplicate output |
| B37 | Partitioned step worker fails | Retries incomplete partitions |
| B38 | Object PUT finishes, DB fails | Orphan/reconcile |
| B39 | `ReportReady` while object not ready | Terminal ordering enforced |
| B40 | Rerun same day new revision | Versioned result leaves old run intact |
| B41 | Four parallel CI workers | No unintended job/key sharing |
| B42 | Spring cached context hits stopped container | No dead endpoints |
| B43 | Assert count only | Strengthened with exact set/invariants |
| B44 | Provider lacks idempotency | Scope limits/compensation documented |
| B45 | `RUNNING` yet cursor stagnant | Alerts on checkpoint age |
| B46 | Cleanup before worker shutdown | Writers never recreate rows |
| B47 | `JobRepository`/output on separate datasources | No false atomic transaction assumption |
| B48 | Shared test fault flag | Scoped by `runId` |
| B49 | Same idempotency key, differing payload | Integrity conflict |
| B50 | Cursor completed, outbox still pending | Distinguishes queued vs delivered |

Not all 50 cases need full E2E runs. B01–B16 cover core checkpoints, B17–B23 recovery workflows, B24–B31 concurrency/external calls, B32–B40 schema/partitions, and B41–B50 CI/operability.

## 34. Diagnosing Incorrect Job Restarts

| Symptom | Suspect | How to Verify |
|---|---|---|
| Restarts from scratch despite checkpoint | Fresh identifying params each launch | `JobInstance`/`JobParameters` |
| Job reports already complete | Same completed `JobInstance` | Rerun vs restart |
| Job reports already running | Stale `STARTED` or live process | `JobRepository`/lease/process |
| Duplicate output rows | Side effect and checkpoint not atomic | DB TX/idempotency |
| Missing rows | Cursor advanced before commit | Transaction boundaries |
| Smaller source ID missed | Sequence ID out of commit order | Snapshot/CDC |
| Stale cursor, external already received | HTTP succeeded before local crash | Provider ledger |
| `FAILED` yet non-empty output | Earlier chunks committed | `StepExecution` metadata |
| Right count yet wrong data | Missing rows + duplicate rows | Exact set/hash |
| Graceful stop has no effect | Long chunk/blocked I/O | Worker/stop handling |
| Old worker writes post-takeover | Missing fencing | Epoch conditional SQL |
| Heartbeat times out under DB load | Long row locks | Lease design |
| Report object exists, event unsent | Outbox relay backlog | Outbox pending age |
| `FileReady` event exists yet 404 file | Terminal state set too early | Storage finalization |
| V2 restart fails context deserialization | Schema/serializer/step name changed | Migration test |
| File resumes inside CSV quote | Offset misaligned with boundary | Parser state |
| Cron creates two jobs for same business date | Missing unique logical key/claim | DB unique constraint |
| Suite fails, single class passes | Shared fixtures/context cache | Resource ownership |
| Job stuck `RUNNING` after process kill | Missing recovery/lease | Heartbeat/orphan monitor |
| Duplicate emails | Missing provider idempotency | Operation key |
| Using two datasources | Checkpoint/effect on different TXs | Transaction manager config |

### 34.1. Investigation Order

1. Identify job name, logical run key, `JobInstance`/`JobExecution` or custom `runId`.
2. Read **committed** checkpoint and status, timestamps/attempts, and errors.
3. Compare input snapshot/query fingerprint and remaining source IDs.
4. Query exact output ID set, business idempotency keys, outbox/operation tables.
5. Pinpoint failpoint before/during/after DB commit or external timeout.
6. Check lease owner, epoch, heartbeat, and process state.
7. With Spring Batch, read `StepExecution`/`ExecutionContext`/identifying parameters.
8. For external effects, inspect provider outcome via stable key.
9. In CI, check container lifetimes, shared DB/fixtures, and background writers.
10. Add a regression test at the exact boundary instead of just extending timeouts.

## 35. Capstone Practice Exercise: Safe Restartable Report Export

**Context:** A Billing app has a scheduled `billing-export` job. Each tenant gets one report per business date D. Workers read `ledger_entries` from PostgreSQL under a fixed input snapshot, write `report_entries` and `report_outbox`, and a relay sends `ReportGenerated` to Kafka. Another consumer fetches the message to download the report from object storage. CI runs three or four job tests in parallel.

### 35.1. Input Data Design

```text
tenantId      = T (test-owned UUID)
runId         = R (test-owned UUID)
jobName       = billing-export
businessDate  = 2026-12-11
revision      = 1
snapshotId    = S
source items  = L1..L8 (IDs committed before running)
chunkSize     = 3

Expected chunks:
  Chunk A = L1,L2,L3
  Chunk B = L4,L5,L6
  Chunk C = L7,L8
```

`snapshotId`/horizon must be established per a tested source contract; in simple tests, seed all source rows before launching and keep them immutable. In production, handle late-committing transactions/immutable work sets as discussed earlier.

### 35.2. Scenario A — Failure Mid-Chunk B, Before Commit

**Given:** Chunk A committed, cursor = L3, output contains L1–L3.

**When:** Worker processes chunk B, inserts L4–L5 inside the transaction, and a fault hook throws an unchecked exception before commit/checkpoint.

**Then:** Chunk B rolls back completely, cursor stays L3, output remains L1–L3 only. Restarting with the same run key processes L4–L8, and final output holds exactly L1–L8 with no duplicates.

```text
Before failure:
  run R: lastCommitted=L3
  report rows = {L1,L2,L3}

During transaction:
  insert L4, insert L5
  fault before checkpoint -> rollback

After failure:
  run R: lastCommitted=L3
  report rows = {L1,L2,L3}

After restart:
  run R: COMPLETED
  report rows = {L1,L2,L3,L4,L5,L6,L7,L8}
```

### 35.3. Scenario B — Chunk B Commits Yet Process Dies

**Given:** Chunks A and B committed, cursor L6.

**When:** Process hits a fault right **after B's DB transaction commits** yet before the caller records success; a new worker restarts.

**Then:** The new worker reads cursor L6 and processes only L7–L8. Even if a framework re-reads B in another failure window, unique report keys still prevent double effects. Assert exact ID set, unique constraints, versions, and terminal status; never assert `count = 8` alone.

### 35.4. Scenario C — Kafka Publish Followed by Relay Crash

**Given:** Final job transaction marks `COMPLETED` and inserts outbox event `ReportGenerated(eventId=E, runId=R)`.

**When:** Relay successfully publishes E to Kafka and crashes before marking the outbox sent; another relay republishes the **same** E.

**Then:** Kafka may hold two records, yet the `ReportGenerated` consumer applies the business effect once per event ID. The report file already exists with the proper version/digest before the consumer is allowed to announce it. If the object is not ready, job status reflects `PUBLISHING`/`PENDING` per contract rather than reporting business completion early.

### 35.5. Scenario D — Two Schedulers and Lease Takeover

**Given:** Two scheduler triggers hit the same logical job key; unique constraint produces a single run R. Worker A claims epoch 7.

**When:** A misses heartbeats; B claims epoch 8 and proceeds. A reconnects and tries updating the checkpoint with epoch 7.

**Then:** Conditional SQL rejects A, rolling back A's business effects in the DB transaction. B commits exactly one output/chunk; no two owners hold authority in the same epoch. If A called an external provider before takeover, provider idempotency/reconciliation handles the stale request.

### 35.6. Scenario E — Source File Modified While Paused

**Given:** CSV import job from object version V1, checkpoint at row 10,000, digest H1.

**When:** The file of the same name is overwritten with V2/digest H2; the job restarts.

**Then:** The job **must not** resume a V1 checkpoint on V2 without verification. It fails with checkpoint/source-version mismatch or starts a new run/reprocess per policy. Never mark `COMPLETED` even if the byte offset happens to remain technically valid.

### 35.7. Acceptance Criteria

- Source snapshot/job identity is fixed and traceable.
- Checkpoints represent committed effects only.
- `JobRepository` and business datasource transaction setup is verified.
- No lost/duplicate output records; exact sets and row values verified.
- External operations carry stable keys and timeout reconciliation paths.
- Replays, failed attempts, and restarts generate no semantically duplicate outbox events.
- Lease epochs block stale owners in DB; external side effects have their own protections.
- Tests use real PostgreSQL, JUnit/Spring TestContext, and aligned container lifecycles.
- Async tests use bounded waits, diagnostic fields, and ownership-based cleanup.
- No test relies on an earlier test running first to leave behind a checkpoint.

## 36. Self-Assessment Questions

1. How does checkpointing differ from retry and restart?
2. Why is `lastReadId` different from `lastCommittedId`?
3. If a checkpoint commits before DB output, what harm does a crash cause?
4. If an HTTP charge succeeds yet the DB checkpoint was not saved, what can a restart do wrong?
5. How does `JobInstance` differ from `JobExecution` and `StepExecution`?
6. How do identifying `JobParameters` determine a logical run?
7. Why can adding an identifying timestamp on every launch break restartability?
8. What role does `ExecutionContext` play in `ItemStream.open`/`update`/`close`?
9. Is `JobRepository` metadata atomic with HTTP providers?
10. Why does `BatchStatus.FAILED` not mean all DB writes rolled back?
11. How does chunk size affect restart waste and lock contention?
12. When is `rows.isEmpty()` sufficient to consider a batch `COMPLETED`?
13. Why is offset-based pagination risky on mutable sources?
14. Does a `created_at` cursor need an `id` tie-breaker when timestamps collide?
15. Why is a larger sequence ID not guaranteed to commit after a smaller ID?
16. In CSV files with quoted multiline fields, is seeking by byte offset safe?
17. If a source file is overwritten with V2, can a V1 checkpoint be used?
18. When two schedulers fire cron together, what prevents two logical job rows?
19. Does `@Scheduled` automatically persist durable checkpoints?
20. How do Quartz `JobStore` and Spring Batch `JobRepository` address different needs?
21. Does lease expiry automatically stop an old worker from writing?
22. Where in the DB transaction must the fencing epoch be checked?
23. Does PostgreSQL fencing stop an HTTP call already sent earlier?
24. What problem does using the DB clock for heartbeats solve?
25. Why do graceful stop and `SIGKILL` require different tests?
26. Does throwing an exception after commit prove JVM process kill safety?
27. To test restarts in another process, which resources must remain alive?
28. Why must tests query the exact output ID set rather than only `COUNT(*)`?
29. When Kafka offsets commit before DB effects commit, what error can occur?
30. Why does the outbox republish the same `eventId` after a relay crash?
31. How can Spring context caching connect tests to a stopped container?
32. How should four parallel CI workers isolate job parameters and fault hooks?
33. If a V1 `ExecutionContext` fails to parse in V2 code, is resetting the cursor safe?
34. If a job is `COMPLETED` while outbox rows remain pending, what does that status mean?
35. When should you use provider reconciliation instead of blind retries?
36. When an invalid source item is skipped, may the checkpoint advance?
37. When should a report read model be verified via eventual-consistency polling?
38. In a partitioned job, why is storing one global `lastId` insufficient?
39. If Redis holds checkpoints and experiences eviction, how must it be handled?
40. How do you prove a failed job did not alter another tenant's data?

## 37. Pre-CI Checklist for Job Restart Integration Tests

- [ ] Logical job runs are identified by job name, tenant, business date, and domain revision.
- [ ] Restarts on the same `JobInstance` are distinguished from reruns creating a new logical instance.
- [ ] Identifying `JobParameters` are never changed arbitrarily across attempts.
- [ ] Checkpoints are persisted durably, not kept solely in JVM memory.
- [ ] Checkpoint field names accurately reflect committed state.
- [ ] Source inputs have a snapshot/commit-order policy; never blindly trust max sequence IDs.
- [ ] SQL readers use unique stable ordering, keyset/composite cursors, and appropriate indexes.
- [ ] Remote API cursors/query fingerprints/expiry are verified per contract.
- [ ] File imports store source digests/versions and preserve parser-state/record boundaries.
- [ ] Output and checkpoints share the same DB transaction where possible.
- [ ] When a chunk rolls back, both business effects and cursor roll back.
- [ ] When a chunk commits and the caller crashes, restarts neither lose nor duplicate data.
- [ ] External effects have idempotency keys, outbox, or reconciliation.
- [ ] Never equate broker ACK/send success with completed business effects.
- [ ] Terminal job state is published only after outputs cross the required business boundary.
- [ ] `JobRepository` metadata and `ExecutionContext` are tested on real PostgreSQL.
- [ ] Spring Batch readers/writers have proper restartability and stream names when needed.
- [ ] `FAILED`/`STOPPED`/`COMPLETED`/`ABANDONED` recovery policies are defined.
- [ ] Never run blanket SQL updates turning all `RUNNING` `JobExecution`s to `FAILED` on shared DBs.
- [ ] Graceful stop and hard crashes are tested at their respective layers.
- [ ] At least one pre-commit fault test and one post-commit fault test exist.
- [ ] Concurrent duplicate launch/unique run key tests exist.
- [ ] Multi-worker jobs use lease ownership/heartbeats and fencing epochs.
- [ ] Stale epochs cannot commit business outputs + checkpoints in the DB.
- [ ] External calls from stale workers have separate idempotency/reconciliation.
- [ ] Retry/backoff/skip policies have budgets, timeouts, and audits.
- [ ] `FAILED` jobs still inspect previously committed chunks.
- [ ] Never reset cursors on incompatible serialized contexts/schemas.
- [ ] Query filter/source schema changes have migration/restart tests.
- [ ] Completed runs have retention/cleanup policies preserving audits.
- [ ] Bounded polling replaces `Thread.sleep` for async statuses/outputs.
- [ ] Assertions verify exact output ID sets, values, uniqueness, and tenant ownership.
- [ ] Report objects/storage/output versions are verified if files are produced.
- [ ] Outbox event IDs stay stable across relay retries; consumers dedupe.
- [ ] All fixture `runId`/tenant/input IDs/operation keys are test-owned.
- [ ] `JobParameters` stay identical on restarts and differ on fresh logical runs.
- [ ] Fault hooks/test-only probes are scoped by `runId`, avoiding global shared flags.
- [ ] Schedulers/worker processes stop before cleaning DB/objects/queues.
- [ ] Spring context cache and Testcontainers lifetimes align.
- [ ] Never delete shared job metadata, reset Kafka offsets, or truncate others' DBs.
- [ ] Never use real credentials/PII/live payment providers in fixtures.
- [ ] Metrics track `last_checkpoint_age`, retries, lease takeovers, and unknown outcomes.
- [ ] At least one full-process restart scenario exists if hard-crash safety is critical.
- [ ] Suite passes standalone, full-suite, and in parallel without order dependencies.
- [ ] Reports clearly scope what was tested: retries, SQL transactions, Spring Batch restarts, OS kills, or external recovery.

## Conclusion

**A trustworthy checkpoint is not "the last read position", but recoverable proof of the work processed across exact commit boundaries.** When interrupted, progress must survive outside the JVM, tied to the right logical run and data snapshot. Restarts must resume from committed checkpoints or **idempotently** replay uncertain segments, instead of guessing from in-RAM counters or creating a new `JobInstance` on every run.

Spring Batch `JobRepository` and `ExecutionContext` provide a solid foundation for chunk processing, yet do not automatically wrap HTTP calls, Kafka publishes, object storage, or multiple independent databases into one transaction. Those boundaries demand proper transactions, outbox/operation ledgers, provider idempotency, reconciliation, and leases with fencing whenever multiple workers can run the same job.

In **integration testing**, use **JUnit, Spring TestContext, and PostgreSQL Testcontainers** to interrupt executions before and after chunk commits, restart with identical identifying parameters, verify committed cursors and **exact output sets**, and supplement with process-kill, broker, and external-provider tests for critical risks. When fixtures, job keys, leases, and containers have clear CI ownership, your suite ensures an interrupted job resumes cleanly from the exact point without losing data or creating contract-violating side effects.

# Metadata Optimistic Locking in Spring Batch JobRepository

> **Chapter:** JobRepository  
> **Objective:** Understand how Spring Batch uses the `VERSION` column to protect metadata against concurrent updates; analyze `OptimisticLockingFailureException`, identify root causes when running multi-threaded steps, parallel steps, partitioning, or multiple JVMs, and handle it safely without corrupting retry/restart state. Examples target **Spring Batch 5.2.x** and Java 17.

## 1. The problem: Two workers want to update the same execution simultaneously

A batch job processes millions of records across many chunks. `JobRepository` stores execution state so the system knows which step started, how many records were read/written, how many chunks committed, what the final status is, and where it can restart from.

As the system scales, concurrent situations arise:

- Multiple threads process chunks within **a single multi-threaded step**.
- Multiple flows or partitions run in parallel.
- The manager and remote workers connect concurrently to the metadata database.
- A monitoring tool reads status while the job is still running.
- Custom code holds a copy of `StepExecution` and calls `JobRepository.update(...)` after the framework has already updated that record.

The clearest risk appears in the last scenario: if two parties hold **stale** metadata versions, the later updater can overwrite the newer results of the earlier updater — a classic *lost update*.

Spring Batch uses **optimistic locking** at the metadata layer to detect this situation. Instead of holding long database locks from read to write, the repository checks the object's **version** before accepting an update.

**Key point:** This mechanism protects **batch execution metadata**, not business data against duplicates or loss in the tables written by `ItemWriter`.

## 2. Which metadata tables have VERSION?

Spring Batch stores metadata hierarchically:

```mermaid
flowchart TD
    JI["JobInstance<br/>BATCH_JOB_INSTANCE"]
    JE["JobExecution<br/>BATCH_JOB_EXECUTION"]
    SE1["StepExecution A<br/>BATCH_STEP_EXECUTION"]
    SE2["StepExecution B<br/>BATCH_STEP_EXECUTION"]
    JC["BATCH_JOB_EXECUTION_CONTEXT"]
    SC1["BATCH_STEP_EXECUTION_CONTEXT A"]
    SC2["BATCH_STEP_EXECUTION_CONTEXT B"]
    JI --> JE
    JE --> SE1
    JE --> SE2
    JE --> JC
    SE1 --> SC1
    SE2 --> SC2
```

In the standard JDBC schema of **Spring Batch 5.2**:

| Table | Primary metadata | `VERSION` column in standard schema? |
| --- | --- | --- |
| `BATCH_JOB_INSTANCE` | Logical job identity, job name, and job key | Yes |
| `BATCH_JOB_EXECUTION` | One job run attempt: status, start/end, exit code | Yes |
| `BATCH_STEP_EXECUTION` | One step execution: status, read/write/skip/rollback counts | Yes |
| `BATCH_JOB_EXECUTION_PARAMS` | Job run parameters and identifying flag | No |
| `BATCH_JOB_EXECUTION_CONTEXT` | Recoverable job context | No separate VERSION column in standard schema |
| `BATCH_STEP_EXECUTION_CONTEXT` | Step checkpoint/context | No separate VERSION column in standard schema |

Common points of confusion:

- `JOB_EXECUTION_ID` or `STEP_EXECUTION_ID` is the **record identifier**, whereas `VERSION` is the **update generation counter** of that specific record.
- Each row has its own version; there is no global version counter across the entire database.
- `BATCH_JOB_INSTANCE` includes `VERSION` in the schema, though update investigations usually center on `JobExecution` and `StepExecution`.
- Context tables lacking a separate `VERSION` column **does not mean** the application is free to mutate `ExecutionContext` from multiple workers. The framework coordinates checkpoints and transactions; writing shared state out of scope can still break restarts.
- Not every metadata change is a single update. Do not assume `VERSION` increments by exactly one per **item** or per **chunk** in all scenarios.

### Connection to domain objects

`JobExecution` and `StepExecution` extend `org.springframework.batch.core.Entity`, which provides methods such as:

```java
Long id = stepExecution.getId();
Integer version = stepExecution.getVersion();

Long jobExecutionId = stepExecution.getJobExecutionId();
String stepName = stepExecution.getStepName();
```

The `version` value may be unset on an unsaved object. Methods like `setVersion(...)` and `incrementVersion()` belong to the repository's entity management mechanism; **never call them manually to bypass optimistic locking errors**.

## 3. How does optimistic locking work?

Suppose a `BATCH_STEP_EXECUTION` row contains:

```text
STEP_EXECUTION_ID = 917
STEP_NAME         = importInvoicesStep
STATUS            = STARTED
VERSION           = 6
READ_COUNT        = 20000
WRITE_COUNT       = 19990
```

A Java instance of `StepExecution` with `version=6` wants to update its metrics. Conceptually, the repository executes an operation like:

```sql
-- Conceptual SQL illustrating the principle; NOT the exact SQL
-- of every JdbcStepExecutionDao / every database vendor.
UPDATE BATCH_STEP_EXECUTION
SET VERSION = 7,
    READ_COUNT = 20100,
    WRITE_COUNT = 20090,
    LAST_UPDATED = CURRENT_TIMESTAMP
WHERE STEP_EXECUTION_ID = 917
  AND VERSION = 6;
```

If the statement updates exactly **1 row**, the repository knows that at update time the row was still at the expected version. If no row matches `ID + VERSION`, the version was likely changed by another writer; Spring Batch throws an optimistic locking exception (after appropriate DAO checks).

**The atomicity** of the `WHERE VERSION = ?` predicate is the key factor: two competing transactions on the same row cannot both succeed when updating from the same old version.

```mermaid
sequenceDiagram
    participant A as Worker / updater A
    participant B as Updater B
    participant DB as JobRepository DB
    A->>DB: Read StepExecution 917, version=6
    B->>DB: Read StepExecution 917, version=6
    A->>DB: UPDATE WHERE id=917 AND version=6
    DB-->>A: 1 row; version becomes 7
    B->>DB: UPDATE WHERE id=917 AND version=6
    DB-->>B: 0 rows; version is no longer 6
    Note over B: OptimisticLockingFailureException
```

This **does not mean worker B is always wrong in business logic**. It simply means the metadata copy B is trying to write is *stale* and cannot safely overwrite the newer state.

### Why not use pessimistic locking for every operation?

Holding database locks for extended periods while processing millions of records increases lock contention and degrades throughput. Optimistic locking fits relatively short metadata updates, allowing concurrent reads and rejecting stale writes.

However, optimistic locking is **not free**. When multiple pieces of code fight to update the same row, repeated conflicts indicate you need to change **state ownership or architecture**, not merely add retries.

## 4. Distinguishing metadata optimistic locking from transactions and business data

Three mechanisms protect different concerns:

| Mechanism | Protected target | What it does not guarantee on its own |
| --- | --- | --- |
| **Metadata optimistic locking** | Versioned JobRepository rows, e.g., `BATCH_STEP_EXECUTION` | Does not prevent duplicate writes to `invoice` or lost messages |
| **Chunk transaction** | Operations participating in the chunk transaction | Does not roll back side effects outside the transaction |
| **Business idempotency/unique constraints** | Writes keyed by business key, event ID, business version | Does not keep `JobExecution`/`StepExecution` updated in the repository |

For example, worker A commits SQL to the `invoice_import` table, but updating the checkpoint in JobRepository fails due to a stale version. If metadata and the business DB use **different transaction managers/resources**, a "data written, metadata not updated" state can occur. Restart handling must account for replayed data.

If both share the same datasource/transaction manager and the metadata update actually participates in **the same chunk transaction**, a rollback can revert both the business write and the metadata write. **Do not assume the two cases behave identically**; system transaction boundaries must be verified through configuration and integration tests.

An `OptimisticLockingFailureException` **does not prove** business data was duplicated or left uncommitted. Transactions, DB rows, checkpoints, and StepExecution status must be investigated separately.

## 5. JobRepository and proper update APIs

`JobRepository` handles metadata CRUD; `JobExplorer` serves read queries against the repository.

Common APIs in Spring Batch 5.2:

```java
// Spring Batch infrastructure calls these methods during the lifecycle.
// Do not call them manually just to "sync" metrics while a job is running.
jobRepository.update(jobExecution);
jobRepository.update(stepExecution);

// ExecutionContext is persisted via separate APIs, not automatically
// written alongside every update(JobExecution/StepExecution).
jobRepository.updateExecutionContext(jobExecution);
jobRepository.updateExecutionContext(stepExecution);
```

From the API contract:

- `update(JobExecution)` updates the execution record, **not automatically** its `ExecutionContext`.
- `update(StepExecution)` updates the step record, **not automatically** its `ExecutionContext`.
- `updateExecutionContext(...)` is a dedicated call for the corresponding context.
- Spring Batch already coordinates appropriate calls during the step/job lifecycle. Business code should **let the framework manage them** rather than calling `update(...)` from readers, processors, writers, or async callbacks.

### Why is JobExplorer usually safer for dashboards?

When displaying progress, reading via `JobExplorer` is the least intrusive approach:

```java
package com.example.batch.monitoring;

import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;

public final class BatchMetadataInspector {
    private final JobExplorer jobExplorer;

    public BatchMetadataInspector(JobExplorer jobExplorer) {
        this.jobExplorer = jobExplorer;
    }

    public StepExecution getStep(long jobExecutionId, long stepExecutionId) {
        StepExecution result =
                jobExplorer.getStepExecution(jobExecutionId, stepExecutionId);

        if (result == null) {
            throw new IllegalArgumentException(
                    "Step execution not found: " + stepExecutionId);
        }
        return result;
    }

    public JobExecution getJob(long jobExecutionId) {
        JobExecution result = jobExplorer.getJobExecution(jobExecutionId);
        if (result == null) {
            throw new IllegalArgumentException(
                    "Job execution not found: " + jobExecutionId);
        }
        return result;
    }
}
```

Usage pattern:

```java
StepExecution snapshot = inspector.getStep(412L, 917L);

log.info("stepExecutionId={} version={} status={} " +
                "read={} written={} rollbacks={}",
        snapshot.getId(), snapshot.getVersion(), snapshot.getStatus(),
        snapshot.getReadCount(), snapshot.getWriteCount(),
        snapshot.getRollbackCount());
```

`snapshot` is a metadata copy **at query time** and can quickly become stale while the step is running. Therefore:

1. Use it for reading, displaying, and reconciling.
2. **Do not** modify the snapshot and call `JobRepository.update(snapshot)` while the framework still owns the execution.
3. If you need fresher state, re-read via `JobExplorer` using the appropriate IDs.
4. Do not use a snapshot's version as a "lock" for users to update statuses manually via SQL.

## 6. An anti-pattern: Updating StepExecution from an async listener

Suppose a step is running and a monitoring service wants to attach a business status to metadata. A developer writes:

```java
// ANTI-PATTERN — DO NOT use in production.
StepExecution snapshot =
        jobExplorer.getStepExecution(jobExecutionId, stepExecutionId);

executor.execute(() -> {
    // Meanwhile, Spring Batch may have updated readCount,
    // commitCount, STATUS, and VERSION.
    snapshot.setExitStatus(ExitStatus.COMPLETED);
    jobRepository.update(snapshot);
});
```

Problems:

- `snapshot` may carry an old `VERSION`, causing `OptimisticLockingFailureException`.
- Even if an update happens to succeed, the code can **overwrite framework-determined status**, creating a mismatch between reality and metadata.
- Marking `COMPLETED` before chunks actually finish can cause restarts to skip data.
- Spawning an async task on another thread does not carry the transaction/step context; `@StepScope` will not fix that either.
- Modifying `ExitStatus` to reflect business outcomes must go through proper lifecycle/extension contracts, not by mutating an arbitrary snapshot.

### Better design options

If you want to track extra status such as "loaded 5/10 files", use one of these approaches:

- **Logs/metrics:** Emit metrics from `StepExecutionListener`, `ChunkListener`, or dedicated meters; read aggregates from metadata when needed.
- **Dedicated business progress table:** Use business keys/jobExecutionId to record status independently with proper idempotency rules and transactions.
- **ExecutionContext:** Store only small checkpoint/recovery state within the proper step/job scope and let the framework manage persistence timing; do not write to the same context from arbitrary threads.
- **Aggregation step:** Evaluate quality gates after partitions finish instead of having each worker concurrently update the parent `JobExecution`.

**Ownership principle:** Every piece of code must know who owns updates to `StepExecution`/`JobExecution` at any given time. Never create a "second metadata writer" just to attach monitoring details.

## 7. Using listeners to observe version without modifying the repository

Spring Batch provides `StepExecutionListener` to inspect info at step start/end boundaries:

```java
package com.example.batch.monitoring;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.stereotype.Component;

@Component
public class MetadataVersionLogListener implements StepExecutionListener {

    private static final Logger log =
            LoggerFactory.getLogger(MetadataVersionLogListener.class);

    @Override
    public void beforeStep(StepExecution stepExecution) {
        log.info("step_started jobExecutionId={} stepExecutionId={} " +
                        "name={} version={}",
                stepExecution.getJobExecutionId(),
                stepExecution.getId(),
                stepExecution.getStepName(),
                stepExecution.getVersion());
    }

    @Override
    public ExitStatus afterStep(StepExecution stepExecution) {
        log.info("step_finished stepExecutionId={} version={} status={} " +
                        "readCount={} writeCount={} commitCount={} " +
                        "rollbackCount={} skipCount={}",
                stepExecution.getId(), stepExecution.getVersion(),
                stepExecution.getStatus(),
                stepExecution.getReadCount(),
                stepExecution.getWriteCount(),
                stepExecution.getCommitCount(),
                stepExecution.getRollbackCount(),
                stepExecution.getSkipCount());

        return null; // Do not alter the ExitStatus computed by the framework.
    }
}
```

How to register it in Spring Batch 5.2 (step configuration snippet):

```java
@Bean
Step importInvoicesStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> reader,
        ItemWriter<Invoice> writer,
        MetadataVersionLogListener versionListener) {

    return new StepBuilder("importInvoicesStep", repository)
            .<Invoice, Invoice>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .listener(versionListener)
            .build();
}
```

Here `Invoice`, `reader`, and `writer` are provided by the application. This example only illustrates an **observation** hook, not a standalone runnable application without a Job, DB, or reader/writer beans.

Note: `version` inside the `afterStep` callback may not yet reflect **the final metadata update** that happens after the callback. If you need to verify the persisted record after job completion, query the repository with `JobExplorer`/read-only SQL instead of assuming the callback is the final write.

## 8. Reading metadata tables with SQL without modifying VERSION

In systems using a JDBC JobRepository, these two queries inspect current versions:

```sql
-- Read-only example using a prepared-statement parameter.
SELECT
    JOB_EXECUTION_ID,
    JOB_INSTANCE_ID,
    VERSION,
    STATUS,
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = ?;
```

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    VERSION,
    STATUS,
    READ_COUNT,
    WRITE_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE STEP_EXECUTION_ID = ?;
```

Do not run `SELECT ... FOR UPDATE` just to display a dashboard. Doing so can inadvertently create lock contention with the batch job itself.

**Do not write direct SQL like:**

```sql
-- ANTI-PATTERN — never run:
UPDATE BATCH_STEP_EXECUTION
SET VERSION = 999, STATUS = 'COMPLETED'
WHERE STEP_EXECUTION_ID = 917;
```

"Fixing version to match" breaks the optimistic locking contract, can mask errors, causes JobRepository to read inconsistent counters/contexts, and corrupts restarts. Metadata rescue operations should only follow a tested runbook with backups and a full understanding of DB state and business side effects.

If the application uses `@EnableBatchProcessing(tablePrefix=...)` or a different schema, table names may carry a prefix other than `BATCH_`. Always query **the exact database, schema, and environment**. Two independent repositories can have overlapping numeric execution IDs representing completely different jobs.

## 9. What happens when running a multi-threaded step?

In a **multi-threaded step**, multiple chunks can run concurrently while belonging to **a single `StepExecution`**. Worker threads share the step identity, and Spring Batch must manage metadata/counter updates at commit or lifecycle boundaries.

```mermaid
flowchart TD
    S["StepExecution ID 917<br/>VERSION changes across lifecycle"]
    T1["worker-1: chunk A"]
    T2["worker-2: chunk B"]
    T3["worker-3: chunk C"]
    T1 --> S
    T2 --> S
    T3 --> S
    S --> R[("BATCH_STEP_EXECUTION<br/>one versioned row")]
```

There are two independent classes of issues here:

1. **Framework coordination:** Spring Batch manages step state/counters and persistence. Do not introduce another updater using stale copies.
2. **User component thread safety:** Shared readers/processors/writers can race even when the metadata repository never throws an optimistic locking exception.

Guidelines:

- Do not fetch multiple `StepExecution` instances from `JobExplorer` and have each worker call `JobRepository.update(...)`.
- Do not let a writer store a `StepExecution` in a singleton field to manually update counters/status.
- Increasing thread count does not give database metadata **one StepExecution per thread**. To split metadata by work unit, consider **partitioning**.
- If a single step's shared `ExecutionContext` is used to save checkpoints from concurrent chunks, understand safety/restart implications; optimistic locking on the execution row **does not automatically create per-chunk checkpoints**.
- You may observe `VERSION` increasing with step updates as the job progresses; the increment depends on callbacks/commits and implementation, so do not use it instead of `readCount/writeCount` to measure progress.

### Why should you not "retry metadata updates" in a loop?

If two copies hold `VERSION=6`, A updates to 7, and B retries **the same copy at version 6**, it will keep failing. If B forces version to 7 and writes, it can overwrite A's counters/status.

When this error occurs, you must **identify the rogue writer or competing path**, rather than slapping `@Retryable` around the entire chunk or `JobRepository.update(...)` hoping the error disappears.

## 10. Parallel steps and partitioning: Which locks actually contend?

| Model | Primary metadata | What to control |
| --- | --- | --- |
| Sequential step | One `StepExecution` per step execution | No second updater using stale snapshots |
| Multi-threaded step | Multiple chunks share one `StepExecution` | Shared state, reader/writer thread safety, no manual metadata updates |
| Parallel steps (split flow) | Distinct steps have distinct `StepExecution` IDs | Each step has its own row; avoid manually updating parent `JobExecution` from each flow |
| Local partitioning | Each partition has its own `StepExecution` | Stable partition names, separate readers, proper handler aggregation |
| Remote partitioning | Workers use partition StepExecutions on a shared repository | Prevent two remote workers from running **the same execution** concurrently |
| Remote chunking | Manager holds coordinating `StepExecution`; workers receive chunk messages | Prevent workers from manually updating the manager's metadata row with their own snapshots |
| Two independent JVM jobs | May share database repository but have separate JobExecutions | Isolation on duplicate JobInstance launch; resource contention |

Partitioning generally reduces contention **on the same StepExecution row** because each partition has its own execution. However, it does not eliminate all contention: multiple partitions writing to the business database, improperly updating parent job status, or overlapping manager/worker ownership can still fail.

### Remote partitioning and late results

A partition may be re-dispatched after a timeout while the old worker is still running. Two processes sharing `StepExecution ID 917` can collide:

```text
worker-A reads StepExecution(917), version=8
worker-B reads StepExecution(917), version=8
worker-A saves new state -> version=9
worker-B saves stale snapshot -> OptimisticLockingFailureException
```

Here an optimistic locking error is a **signal of duplicate-execution orchestration risk**, not merely a reason to increase retries. Check request IDs, leases/claims/fencing, and committed data before deciding to rerun the partition.

Do not assume every middleware provides fencing by default. A worker can still cause business side effects before a metadata conflict is detected.

## 11. JobInstance launch contention is not the same as metadata update contention

Spring Batch must also guard against **two processes launching the same job with the same identifying JobParameters concurrently**. This is a concurrent `JobInstance`/`JobExecution` creation problem, not simply a CAS `VERSION` update on an existing `StepExecution`.

`JobRepository.createJobExecution(...)` configures transactions and isolation for `create*` operations. In Spring Batch 5.2, a typical configuration is:

```java
@Configuration
@EnableBatchProcessing(
        isolationLevelForCreate = "ISOLATION_SERIALIZABLE")
public class BatchInfrastructureConfig {
    // Batch/Job beans in other configurations.
}
```

This example shows **one isolation setting** (the common repository default is `SERIALIZABLE` for create). In Spring Boot, do not add `@EnableBatchProcessing` to an application relying on auto-configuration without understanding how it changes wiring.

If two launchers request the same JobInstance concurrently:

- One may succeed in creating the execution.
- The other may receive an error related to a running JobExecution, an already completed JobInstance, transaction isolation/constraints, or equivalent timing-dependent states.
- Handle this according to **business identity and JobRepository**, rather than generating random timestamps to "get past the error" and reprocess input.

**Distinction:** `isolationLevelForCreate` is not a toggle for optimistic locking and does not solve two updaters writing to the same stale `StepExecution`.

## 12. Are ExecutionContext and checkpoints protected by the same version?

`ExecutionContext` stores state for restarts (e.g., file read position, cursor/page state, partition parameters). In the standard JDBC schema, contexts reside in separate tables:

```text
BATCH_JOB_EXECUTION_CONTEXT
BATCH_STEP_EXECUTION_CONTEXT
```

There is no separate `VERSION` column on these two tables. That leads to an important rule:

**Do not treat `BATCH_STEP_EXECUTION` optimistic locking as an automatic guarantee that every `ExecutionContext` overwrite is detected.**

In a standard chunk step, Spring Batch coordinates persisting checkpoints with metadata and transactions. However, custom code calling `updateExecutionContext(...)` from multiple threads can still cause:

- *Lost updates* of a context key.
- Checkpoints advancing past actually committed chunks.
- Corrupted state if restarted while part of the work is still in flight.
- Serialization errors or missed dirty tracking on unrecorded mutable objects.

### Unsafe example

```java
// ANTI-PATTERN: Two independent workers mutate the same context.
stepExecution.getExecutionContext().putLong("lastProcessedId", id);
jobRepository.updateExecutionContext(stepExecution);
```

In a multi-threaded step, worker B's "lastProcessedId" is not necessarily **the last committed ID**. Even without an optimistic locking exception, the checkpoint can still be wrong.

**A better approach** is splitting data into partitions with separate `ExecutionContext` instances, using restart-safe checkpointed readers/writers, avoiding context edits outside proper lifecycle hooks, and testing crash/restart recovery by reconciling business keys.

## 13. Handling OptimisticLockingFailureException in operations

When an optimistic locking error appears, do not immediately delete metadata or crank up infinite retries. Classify it first:

```mermaid
flowchart TD
    E["OptimisticLockingFailureException"] --> I["Capture execution ID, expected version,<br/>thread, process, stack trace"]
    I --> DB["Read latest state from JobRepository"]
    DB --> Q{"Multiple updaters<br/>on the same row?"}
    Q -->|Yes| OWN["Establish ownership, remove extra updater<br/>or fix duplicate dispatch"]
    Q -->|Unclear| TX["Check transaction boundaries,<br/>DB/DAO config, and log history"]
    OWN --> A["Inspect business side effects<br/>and checkpoints"]
    TX --> A
    A --> R{"Safe to restart?"}
    R -->|Yes| REST["Restart via JobLauncher/JobOperator<br/>per policy"]
    R -->|No| FIX["Reconcile and fix infra/data first"]
```

### Six-step procedure

1. **Locate:** Gather `jobExecutionId`, `stepExecutionId`, version from the exception/logs, job/step name, environment, and time window.
2. **Read current metadata:** Use `JobExplorer` or read-only SQL; inspect `VERSION`, `STATUS`, `LAST_UPDATED`, `COMMIT_COUNT`, and `ROLLBACK_COUNT`.
3. **Find updaters:** Is there a custom listener, admin endpoint, monitoring code, duplicate remote worker, overlapping scheduler, or lingering old process?
4. **Assess side effects:** Did any chunk business writes commit? Are target DB rows duplicated/missing keys, or did external side effects repeat?
5. **Fix ownership/correlation:** Ensure only one process owns execution state; remove custom metadata updaters and control duplicate deliveries.
6. **Recover via valid API/lifecycle:** Restart the proper JobInstance once data and checkpoints are verified consistent. Never manipulate `VERSION` directly with SQL to force a job to run.

### When is retry appropriate?

- Retrying **an idempotent business operation** after a transient DB error is a separate mechanism.
- For **metadata** optimistic locking errors, retrying should not be a knee-jerk reflex. If a well-defined administrative workflow merges state, it may **re-read the current snapshot, recompute the action from the latest state, and write via proper APIs** after locking business ownership. That is a reconciliation workflow, not a blind retry loop holding a stale object.
- If the framework itself throws the error during chunk processing, preserve the exception and stack trace to find the root contention cause before tweaking fault-tolerance policies.

**Do not add** `.skip(OptimisticLockingFailureException.class)` or `.retry(Exception.class)` to a step just to "keep the batch running." Ignoring metadata errors can cause JobRepository to record false statuses and break restarts.

## 14. Observability and warning signs

Do not wait until millions of records fail before investigating. In a system running multiple jobs and workers, monitor:

| Signal | Interpretation |
| --- | --- |
| Optimistic lock failure count per job/step | Suggests competing updaters on metadata |
| `VERSION`, `LAST_UPDATED`, `STATUS` | Used to investigate **a specific execution** |
| `COMMIT_COUNT`, `ROLLBACK_COUNT`, read/write/skip counts | Verify progress and transactional anomalies |
| Same `stepExecutionId` appearing in unexpected multiple worker processes | Possible duplicate remote execution or faulty dispatch retry |
| Job `STARTED` too long with unchanged `LAST_UPDATED` | Possible hung worker, lost connection, or stalled metadata updates |
| DB connection pool pending/lock waits | Resource contention on metadata DB or business DB |
| Failed restarts / mismatched checkpoints | Possible stale metadata or mutated source data |
| Error bursts after scaling up | Incompatible concurrency/ownership/configuration |

Structured logs should include:

```text
service=spring-batch-scaling-operations
jobExecutionId=412
stepExecutionId=917
stepName=importInvoicesStep
metadataVersion=6
workerId=worker-A
thread=batch-partition-2
event=metadata_update_conflict
exception=OptimisticLockingFailureException
```

These values are illustrative. Do not put `stepExecutionId` or `jobExecutionId` into **Prometheus metric labels** because of extreme cardinality; they belong in **logs/traces**. Metrics should use low-cardinality labels like job name, step name, error family, and environment.

Query frequency against `JobExplorer` should also be bounded. Over-polling metadata from many dashboards can impose significant DB load even when read-only and lock-free.

## 15. Common incidents and troubleshooting

| Symptom | Possible cause | Remediation |
| --- | --- | --- |
| Optimistic lock error during normal job run | Custom updater writing a stale `StepExecution` | Remove `JobRepository.update(snapshot)` calls; switch to read-only monitoring |
| Two remote workers running the same partition | Redelivery/timeout while old worker is still active | Dedupe/claim/fencing, identify worker owner, idempotent writer |
| Exception appears after scaling workers | Two code paths updating the same metadata row | Trace by stepExecutionId, separate executions via partitioning |
| `VERSION` in Java is lower than in DB | Snapshot is stale | Do not force setVersion; re-read and find why a second updater exists |
| Non-`OptimisticLockingFailureException` error on concurrent launch | JobInstance creation contention, isolation/constraints, or already completed JobInstance | Check create transaction + identifying parameters; do not manually alter version |
| No optimistic exception, yet restart misses data | Wrong ExecutionContext or business write checkpoint | Test crash/restart, reconcile source/target, do not look only at VERSION |
| `STATUS=COMPLETED` yet output is incomplete | Metadata edited manually or out-of-transaction side effect unfinished | Forbid direct admin updates, verify quality gates |
| Worker DB committed, but metadata does not reflect it | Metadata and business DB use different transactions or crash window | Idempotency/outbox/reconciliation, inspect transaction boundaries |
| Metadata DB bottlenecks when adding workers | Small connection pool, frequent updates, lock contention | Measure waits/throughput, reduce concurrency or tune DB |
| Wrapping the entire repository with `synchronized` | Java locks only work inside one JVM, not across processes | Use JDBC JobRepository, proper transaction/isolation, and ownership |
| Execution ID not found in DB | Wrong repository/schema/environment or data purged by retention cleanup | Verify the right metadata store before taking action |
| Disabling optimistic locking with manual SQL | Risk of lost updates, corruption, and broken restarts | Restore standard schema/API; investigate root cause |

## 16. Hands-on exercises

**Exercise A — Observing version progression.** Run a small two-step job; query `BATCH_JOB_EXECUTION` and `BATCH_STEP_EXECUTION` at start, during chunk commits, and after completion. Record `VERSION` and counters; do not infer processed item count from version.

**Exercise B — Two stale copies in a test environment.** Use a **synthetic** JobExecution/StepExecution in an isolated test database. Create two snapshots with the same version, apply the `UPDATE ... WHERE ID AND VERSION` pattern, and verify one update succeeds while the other returns 0 affected rows. **Never experiment by editing metadata directly in production** or on an active job.

**Exercise C — Read-only monitoring.** Build a service that reads `JobExplorer.getStepExecution(...)` by ID and displays status/counters. Confirm the service never calls `JobRepository.update(...)` and never increments `VERSION` while polling.

**Exercise D — Stale updater anti-pattern.** In a resettable test environment, add a custom listener that holds a snapshot and attempts to save it after the framework updates the row. Observe the optimistic locking exception and demonstrate how forcing the version back would overwrite newer counters. Then remove the updater and move auditing to a separate table.

**Exercise E — Multi-threaded step.** Use a step with a `TaskExecutor` and a stateless processor; log `stepExecutionId` across workers. Confirm threads share the same StepExecution ID without manually calling metadata updates; measure throughput and restart behavior with an appropriate reader.

**Exercise F — Partitioning.** Split input into four partitions, each with a step-scoped reader and its own StepExecution. Inject an error in one partition, inspect the distinct execution IDs, independent metadata/rollbacks, and aggregation after restart.

**Exercise G — Remote duplicate.** Simulate re-dispatching the same partition while the old worker is still running. Log process/StepExecution IDs; observe that state races and DB side effects can occur before the optimistic lock triggers. Design an appropriate ownership/deduplication mechanism.

**Exercise H — Transaction mismatch.** Configure the business DB and JobRepository to use separate transaction resources in a test environment; simulate a crash between data commit and metadata update. Verify replayability and writer idempotency.

### Pre-production checklist

- [ ] Understand that `ID` and `VERSION` on JobExecution/StepExecution serve different purposes.
- [ ] Business code never manually writes metadata managed by the framework.
- [ ] Monitoring uses JobExplorer/read-only SQL instead of updating snapshots.
- [ ] Never manually call `setVersion`, `incrementVersion`, or alter the `VERSION` column in the DB.
- [ ] Partitions/workers have clear ownership and correlation IDs; duplicate execution is prevented.
- [ ] ExecutionContext and reader checkpoints are designed safely for restarts.
- [ ] Business writes are idempotent; metadata protection is not confused with exactly-once delivery.
- [ ] Contention, worker crashes, retry/restart, and transaction boundaries have been tested.
- [ ] Logs/metrics detect optimistic failures without high-cardinality labels.

## 17. Official references

- [Spring Batch 5.2 — Meta-Data Schema and Version](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html)
- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html)
- [Spring Batch 5.2 — Configuring a Step, transactions, and JobRepository](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/configuring.html)
- [Spring Batch 5.2 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html)
- [Spring Batch 5.2 — JobRepository API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/repository/JobRepository.html)
- [Spring Batch 5.2 — JobExplorer API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/explore/JobExplorer.html)
- [Spring Batch 5.2 — Entity.getVersion() API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/Entity.html)
- [Spring Batch 5.2 — JdbcStepExecutionDao API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/repository/dao/JdbcStepExecutionDao.html)
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Framework — OptimisticLockingFailureException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/OptimisticLockingFailureException.html)

> **Version scope:** Imports, `JobRepository`/`JobExplorer` APIs, and configurations in this lesson target **Spring Batch 5.2.x**. Spring Batch 6 may change packages, factories, and some infrastructure components; verify version-specific Javadoc and schemas for your database. The SQL UPDATE used to explain CAS in section 3 is **a conceptual illustration**, not a recommendation to run directly or a claim about the exact internal SQL of every DAO.

**Remember:** `JobRepository` optimistic locking protects metadata with **ID + VERSION** and rejects writes from stale snapshots. When conflicts occur, the problem to solve is **update ownership**, transactions, and execution coordination—not forcing version increments or skipping errors. Correctness at scale also requires reliable checkpoints, idempotent writers, and retry/restart testing on realistic data.

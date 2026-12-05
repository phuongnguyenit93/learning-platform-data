# Start, Stop, Pause, and Resume Jobs in Spring Batch

## 1. Operational Context

In the **SPRING_BATCH_SCALING_OPERATIONS** module, we learn how to scale Spring Batch to process large data workloads using **multi-threaded steps, parallel steps, partitioning**, and distributed models. A job that runs for hours cannot be judged solely by speed: operators must also know how to **launch with the right inputs, stop cleanly, handle pause requests, resume after failures, and verify committed data**.

For example, an import job for 20 million transactions runs with 8 partitions. After 40 minutes, the source database begins to overload. Operators need to relieve pressure, preserve the processed data, and later complete the remainder once the system stabilizes. Arbitrarily killing the process, re-running with different parameters, or deleting metadata to "run from scratch" can create duplicate transactions or miss records.

Spring Batch provides the following components:

- `JobLauncher`: requests the launch of a `Job` with `JobParameters`.
- `JobRepository`: stores job, step, execution context, and checkpoint state.
- `JobExplorer`: queries execution metadata for monitoring and investigation.
- `JobOperator`: operational controls such as start, stop, restart, and execution queries.
- `JobExecution` and `StepExecution`: represent **a single execution attempt** of a job/step.
- `TaskExecutor`: can make the job launcher asynchronous or run workers concurrently, depending on where it is configured.

**Key takeaway first:** Spring Batch supports **start**, requesting **stop**, and **restart**; **there is no universal instant pause/resume API or `BatchStatus.PAUSED` for all jobs**. In many cases, a "pause" request is implemented as **a controlled stop, waiting until `STOPPED` is reached, and then restarting the same `JobInstance`**. This is checkpoint-based recovery, not freezing and resuming the exact same thread/transaction.

## 2. The JobInstance, JobExecution, and StepExecution Model

To operate jobs properly, you must distinguish these three entities:

| Entity | Identity and role | On restart |
| --- | --- | --- |
| `JobInstance` | Combines the job name with **identifying JobParameters**, representing a logical run. | Remains unchanged when restarting a stopped/failed instance. |
| `JobExecution` | A **single execution attempt** of a JobInstance, with an execution ID, start/end time, and status. | Creates a **new JobExecution**; does not reuse the old execution ID. |
| `StepExecution` | Execution of a step within a JobExecution; holds read/write/skip counts and `ExecutionContext`. | Spring Batch decides whether a step should rerun, resume, or be skipped based on metadata and configuration. |

Example:

```text
Job name: importOrders
Identifying parameter: batchId=2026-11-26

JobInstance #57
  ├─ JobExecution #801  -> STOPPED
  │    ├─ StepExecution readOrders -> COMPLETED
  │    └─ StepExecution writeOrders -> STOPPED
  └─ JobExecution #804  -> COMPLETED (restart)
       ├─ readOrders is skipped if eligible
       └─ writeOrders resumes from checkpoint

JobInstance #58
  └─ batchId=2026-11-27 -> another logical processing run
```

In chunk-oriented processing, `ExecutionContext` typically saves reader/writer state at commit boundaries to support restart. Saving state **does not guarantee exactly-once semantics for every side effect**: an HTTP request or message sent outside the transaction may be repeated on retry/restart.

### Identifying and non-identifying parameters

`JobParameters` are used to distinguish JobInstances. For example, `batchId` is usually identifying because it represents a fixed input dataset. An attribute like `requestedBy` or a correlation ID can be non-identifying if business requirements and traceability rules allow it.

**Do not add a timestamp or random run ID just to bypass the "job instance already complete" error when you actually want to resume.** Doing so creates a new JobInstance, which may re-read all data instead of continuing the previous work. If you intentionally want to run a new business batch, supply new identifying parameters explicitly.

## 3. Understand BatchStatus Before Invoking Operations

Important `BatchStatus` states:

| Status | Operational meaning | Common action |
| --- | --- | --- |
| `STARTING` | Execution is initializing and has not finished the startup phase yet. | Monitor transition to STARTED or startup failure. |
| `STARTED` | Job is currently running. | Observe progress; stop can be requested if needed. |
| `STOPPING` | Stop request recorded; job has not fully terminated yet. | Wait for transition to STOPPED or investigate issues. |
| `STOPPED` | Job stopped in a controlled manner. | Can be restarted if the job allows it and metadata is valid. |
| `FAILED` | Job execution failed. | Investigate root cause, fix the issue, then restart if permitted. |
| `COMPLETED` | Job instance finished successfully. | Do not restart the same instance; process another batch with a different instance. |
| `ABANDONED` | Execution marked as abandoned and cannot continue via normal restart flow. | Investigate and apply operational recovery runbook. |
| `UNKNOWN` | Unable to safely determine state. | Investigate before acting; avoid blind automatic restarts. |

A possible lifecycle path:

```text
STARTING -> STARTED -> COMPLETED

STARTING -> STARTED -> STOPPING -> STOPPED
                                    |
                            restart same JobInstance
                                    |
                         STARTING -> STARTED -> COMPLETED

STARTED -> FAILED
             |
       valid restart
             |
         STARTING -> STARTED -> COMPLETED
```

Each **restart** branch in the diagram creates a **new JobExecution** for the same JobInstance. The old execution still retains status `STOPPED` or `FAILED` in the JobRepository.

`BatchStatus` describes the technical execution state; `ExitStatus` and exit codes describe the outcome or flow decision. The two concepts are related, but **must not be assumed to be identical values**. When investigating, inspect `BatchStatus`, `ExitStatus`, exceptions, step counts, and logs by execution ID.

## 4. START: How to Start a Job

Common API used to launch a job:

```java
JobExecution execution = jobLauncher.run(job, jobParameters);
Long executionId = execution.getId();
```

Before starting, the system must determine:

1. **Which job** is being run, ensuring a `Job` bean and appropriate repository/transaction configuration exist.
2. **Which dataset** is being processed, identified by stable identifying parameters.
3. **Whether a duplicate instance is already running or completed**; JobRepository enforces these constraints, though the application still needs exception handling and idempotency at the API layer.
4. **Whether the data source is ready**: file upload completed, staging batch finalized, upstream handoff completed.
5. **Resources**: DB connections, CPU, heap, worker count, downstream rate limits, and other concurrent jobs.

Example creating strongly typed parameters with `JobParametersBuilder` (Spring Batch 5.x):

```java
JobParameters parameters = new JobParametersBuilder()
    .addString("batchId", "2026-11-26", true)     // identifying
    .addString("requestedBy", "scheduler", false) // non-identifying
    .toJobParameters();

JobExecution execution = jobLauncher.run(importOrdersJob, parameters);
System.out.println(execution.getId());
```

When starting an instance that is already `COMPLETED` with the same identifying parameters, Spring Batch does not treat this as a valid new run. If the instance is currently running, a duplicate launch request is also rejected by the repository mechanism. The orchestration layer should translate these exceptions into clear operational messages, such as "this batch has already completed" or "an execution is already running."

### Starting with JobOperator

`JobOperator` also provides `start(jobName, parameters)` and `startNextInstance(jobName)`. These APIs require looking up a job by name via the corresponding configuration/registry; how `Properties` are passed and parameter conversion rules may vary across versions. For user-supplied job names, restrict them to an allowlist of permitted jobs and validate parameters before invoking.

**`startNextInstance` differs from `restart`.** `startNextInstance` relies on a parameter-incrementing mechanism, such as `JobParametersIncrementer`, to create a new logical processing run. It is not a "resume" button for a stopped execution.

## 5. Synchronous and Asynchronous JobLauncher

A common operational challenge: if `JobLauncher.run` is called synchronously inside an HTTP request, the request may have to wait until the job finishes before returning a response. Exposing another stop endpoint can still work, but the start thread remains occupied for a long time and it is hard to return the execution ID early to the client.

Spring Batch 5.x provides `TaskExecutorJobLauncher`. This launcher executes the job run through the assigned `TaskExecutor`. When the executor runs asynchronously, the start call can return before the job finishes.

Configuration example:

```java
@Configuration
public class JobLaunchConfig {

    @Bean
    public ThreadPoolTaskExecutor jobLaunchExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(2);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("batch-launch-");
        executor.initialize();
        return executor;
    }

    @Bean
    public TaskExecutorJobLauncher asyncJobLauncher(
            JobRepository jobRepository,
            @Qualifier("jobLaunchExecutor") TaskExecutor executor)
            throws Exception {

        TaskExecutorJobLauncher launcher = new TaskExecutorJobLauncher();
        launcher.setJobRepository(jobRepository);
        launcher.setTaskExecutor(executor);
        launcher.afterPropertiesSet();
        return launcher;
    }
}
```

Notes:

- `TaskExecutorJobLauncher` **does not automatically make chunks or partitions run in parallel**. It only controls the thread that invokes the job. Step concurrency must be configured separately.
- If the executor is `SyncTaskExecutor`, `run` still executes on the calling thread. For an early-returning start API, you must use a genuinely asynchronous executor.
- The execution ID may be returned while status is still `STARTING`/`STARTED`; clients must poll a status endpoint rather than treating HTTP 202 as job success.
- Launcher pools and worker pools should be sized according to the **total resource budget**, because multiple concurrent jobs can multiply the number of partitions/workers.
- When using Spring Boot and wanting to launch only via API or a custom scheduler, verify auto-run settings—commonly `spring.batch.job.enabled=false`.

An operational API typically returns `202 Accepted` with the execution ID for an accepted start request, and exposes a status endpoint. This is an **application API contract**, not a guarantee from Spring Batch of a `COMPLETED` outcome.

## 6. Operational Service Example with JobLauncher, JobOperator, and JobExplorer

The example below illustrates the separation between **control requests** and **reading actual state**. The `JobOperator` and `JobExplorer` beans must already be configured in the Spring Batch context. The sample uses common Spring Batch 5.x APIs and omits imports for readability.

```java
@Service
public class BatchJobControlService {

    private final JobLauncher launcher;
    private final Job importOrdersJob;
    private final JobOperator operator;
    private final JobExplorer explorer;

    public BatchJobControlService(
            @Qualifier("asyncJobLauncher") JobLauncher launcher,
            @Qualifier("importOrdersJob") Job importOrdersJob,
            JobOperator operator,
            JobExplorer explorer) {
        this.launcher = launcher;
        this.importOrdersJob = importOrdersJob;
        this.operator = operator;
        this.explorer = explorer;
    }

    public long start(String batchId) throws Exception {
        if (batchId == null || batchId.isBlank()) {
            throw new IllegalArgumentException("batchId is required");
        }

        JobParameters params = new JobParametersBuilder()
            .addString("batchId", batchId, true)
            .toJobParameters();

        JobExecution execution = launcher.run(importOrdersJob, params);
        return execution.getId();
    }

    public boolean requestStop(long executionId) throws Exception {
        return operator.stop(executionId);
    }

    public long restart(long previousExecutionId) throws Exception {
        return operator.restart(previousExecutionId);
    }

    public BatchStatus getStatus(long executionId) {
        JobExecution execution = explorer.getJobExecution(executionId);
        if (execution == null) {
            throw new IllegalArgumentException(
                "Unknown job execution: " + executionId
            );
        }
        return execution.getStatus();
    }
}
```

Read this example within its intended scope:

- `start(batchId)` creates/requests a logical JobInstance run based on `batchId`.
- `requestStop(executionId)` **sends a stop request** to the active execution. The returned boolean **does not mean** `STOPPED` has been reached; you must re-read the status.
- `restart(previousExecutionId)` launches a new `JobExecution` for the old instance if restart conditions are met; it **returns a new ID** and does not reuse the old one.
- `getStatus(executionId)` reads metadata; in distributed systems, account for observation lag and asynchronous update propagation.
- Exceptions from the repository/operator should be mapped to appropriate error codes and logs; stack traces or DB connection details should not be exposed to callers.

For a production endpoint, add role-based authorization, job allowlisting for start, `batchId` validation, audit logging (who, when, which execution ID, why), and handling of duplicate requests caused by client retries. Not everyone should be permitted to call stop/restart on arbitrary executions.

## 7. STOP: Controlled Stopping

Spring Batch provides:

```java
boolean requested = jobOperator.stop(executionId);
```

In principle, this operation **requests** that a running job stop. The JobExecution may transition through `STOPPING` and finish at `STOPPED` once the running work detects the stop request and exits cleanly.

```text
Operator sends STOP for execution #801
             |
      repository marks STOPPING
             |
      worker detects stop signal
             |
     complete/rollback as needed
             |
        release resources
             |
          STOPPED
```

Do not treat `stop()` like `Thread.stop()`, `SIGKILL`, or an automatic rollback of the entire job. Spring Batch primarily relies on **cooperative stop**:

- In a chunk-oriented step, the stop signal is typically checked at checkpoints between processing cycles. The currently executing chunk/transaction may need to complete or error out before stopping.
- If `ItemReader.read()`, `ItemWriter.write()`, or an external API call blocks without a timeout, the job can remain in `STOPPING` for a long time.
- A custom `Tasklet` with a long loop must be designed to check for termination requests or split work into controllable units; do not assume the framework can interrupt arbitrary loops.
- Each step/partition has its own transaction. Previously committed chunks are **not globally rolled back** when stopping.
- With remote partitioning, verify how the manager and workers propagate and receive stop signals; signaling the manager does not guarantee all out-of-process workers stop immediately.

**Avoid killing processes forcefully for routine stops.** `SIGKILL`, power loss, or abrupt container termination without cleanup time can leave metadata in `STARTED`/`UNKNOWN` and unrecorded side effects. Use graceful shutdown mechanisms, reasonable timeouts, and observe the final status.

### Operational guidance when stop is slow

1. Check whether `JobExecution` is in `STARTED`, `STOPPING`, or already finished.
2. Identify still-running steps/partitions from the repository, logs by execution ID, and thread dumps/traces if needed.
3. Inspect DB lock waits, connection waits, external HTTP timeouts, and worker heartbeats to locate blocked tasks.
4. Wait within the configured operational time limit and follow the escalation runbook if exceeded; record already-committed data before intervening.
5. Restart only after verifying the old execution and all associated workers have genuinely stopped, avoiding two concurrent runs processing the same dataset.

Do not manually alter status via SQL as a routine step. Modifying metadata improperly can mislead the restart mechanism and cause data loss or duplication.

## 8. PAUSE: Spring Batch Has No Universal Pause Button

The word "pause" can carry three different operational meanings:

| Intent | Approach | Notes |
| --- | --- | --- |
| Stop accepting **new jobs** during peak hours | Temporarily disable scheduler triggers or set an admission control flag. | Running jobs continue unless stopped separately. |
| Pause a running job and continue later | Call stop, wait for `STOPPED`; then `restart` the same instance. | Resumes from checkpoint; uncommitted work may be re-executed. |
| Stop logically at a **pre-designed step boundary** | Design job flow with stop conditions and planned restart points. | Stops at step boundaries, not mid-statement instant pause. |

Spring Batch does not have a `PAUSED` value in the `BatchStatus` enum and has no portable, transaction-safe "freeze all workers" command across all step types. If a UI displays "Paused", that must be an **application/orchestration-defined business state** and must map clearly to the real execution state (such as `STOPPING` or `STOPPED`).

### Do not use Thread.sleep to "pause" a chunk

Sleeping threads for long periods mid-chunk keeps transactions open, holds DB locks and connections, causes timeouts, prevents new checkpoints in the job repository, and destroys scalability. A flag-polling loop inside a processor also makes restart behavior hard to verify.

If you need a **true checkpointed pause**, the reliable option is usually stop + restart. If the business requirement is to defer processing, place gating logic **before launch** or at a safe point between steps/chunks and document the semantics clearly. Do not invent a "resume" by expecting to continue an old thread once a process is gone.

### Orchestrated Pause

A workflow can define an `operatorHold` flag keyed by `batchId`:

1. When the operator selects Pause, the API records an audit entry / "pause requested" flag, then calls `JobOperator.stop(executionId)`.
2. The UI state transitions to `PAUSE_REQUESTED` (an application-defined state) until the repository reports `STOPPED`.
3. Once `STOPPED`, the UI shows `PAUSED` meaning **stopped and restartable**, provided no out-of-process workers remain running.
4. When the operator selects Resume, the application checks the hold flag, verifies the input is still valid, and calls `restart(previousExecutionId)`.
5. The API persists and returns the **new execution ID**, continuing to monitor until `COMPLETED` or `FAILED`.

This is an **orchestration and UI design**, not a built-in Spring Batch pause/resume status or API. You must define rules for when stop has not finished yet, when the job completed before pause took effect, or when another resume request is already running.

## 9. RESUME Is Actually RESTART: Prerequisites

For jobs that ended as `FAILED` or `STOPPED`, Spring Batch can launch another `JobExecution` for the same `JobInstance`:

```java
long newExecutionId = jobOperator.restart(previousExecutionId);
```

Prerequisites to check:

- The previous execution has reached an eligible terminal state, with no old workers still active.
- The job allows restart; for instance, a job may be configured as non-restartable via `preventRestart()`.
- Metadata exists in `JobRepository` for the instance and steps; do not arbitrarily delete or overwrite `BATCH_*` tables.
- The reader/writer `ExecutionContext` and checkpoints are still valid.
- The source dataset remains stable; identifying parameters still represent the exact same dataset.
- External side effects outside the database have idempotency keys or dedup/outbox mechanisms.

For a step that is already `COMPLETED`, Spring Batch normally skips re-running it on restart unless explicitly configured otherwise, such as with `allowStartIfComplete(true)`. A completed partition worker can be skipped during restart, while a failed partition resumes from its metadata. Do not assume the whole job always reruns from the beginning, nor **assume it always resumes at the exact next item** if a component fails to persist checkpoints properly.

### Restart can reprocess some items

Suppose a chunk reads 100 items. After processing 60 items, the process dies before the transaction commits. When restarting from the checkpoint of the previously committed chunk, those 60 items may be processed again. This is expected retry/restart behavior at transaction boundaries.

Therefore, writers and side effects must ensure safe re-execution:

- Write to the DB using unique keys/upserts by `businessId` where appropriate.
- Emit events with idempotency keys; prefer transactional outbox when DB-message consistency is required.
- Avoid calling payment/shipping APIs multiple times without deduplication.
- Reconcile **input key sets against output key sets** after restart, not just row counts.

### Restart vs. starting a new instance

| Scenario | Semantically correct operation |
| --- | --- |
| Job has never run for `batchId=2026-11-26` | `start` with those identifying parameters. |
| Job is `STARTED` and needs to pause temporarily | `stop(executionId)`, then wait for `STOPPED`. |
| Job is `STOPPED` and should continue | `restart(previousExecutionId)` on the same JobInstance. |
| Job `FAILED` due to an API timeout that is now resolved | `restart(previousExecutionId)` if prerequisites are met. |
| Job is `COMPLETED` and you want to process `batchId=2026-11-27` | `start` a new instance with the new batch ID. |
| Job is `COMPLETED` and a user clicks "Resume" | Return a message that it is already complete; do not append a random timestamp to force a re-run. |

If you intentionally want to **reprocess** an already-completed dataset, design a dedicated business rerun workflow (versioned run ID, cleanup/replace, or idempotent reconciliation). That is not resuming the old execution.

## 10. Stop/Restart in Multi-Threaded Steps and Parallel Steps

This module covers scaling across multiple threads, which makes stopping more complex than in sequential steps.

### Multi-threaded step

With `StepBuilder.taskExecutor(...)`, multiple chunks of the **same step** can run concurrently:

```text
Step import
   |
   +-- worker-1: chunk A -> COMMIT
   +-- worker-2: chunk B -> writing
   +-- worker-3: chunk C -> calling API
   +-- worker-4: chunk D -> COMMIT

Operator: STOP request
   |
   +-- some chunks already committed
   +-- in-flight chunks must react/complete/rollback
   +-- stop is confirmed only when the step ends cleanly
```

**Commit order is not guaranteed** across chunks. Readers, processors, writers, and checkpoints must be thread-safe even before considering restarts. If a reader uses an unsynchronized shared mutable cursor, stop/restart can expose lost or duplicate items.

### Parallel steps

Two independent flows can run in parallel via `split(taskExecutor)`. A stop request on the job must wait for all involved flows/steps to reach an appropriate end state. Do not immediately start another job writing to the same dataset just because **one** flow has stopped while the other flow is still running.

If two flows have data dependencies, do not use parallel steps to bypass ordering; stop/restart boundaries must also respect those dependencies.

## 11. Stop/Restart in Local and Remote Partitioning

In partitioning, each partition has its own `StepExecution` and `ExecutionContext`; this is a major advantage when restarting large workloads.

```text
Manager step: processInvoices
        |
    partition0 -> COMPLETED
    partition1 -> COMPLETED
    partition2 -> FAILED
    partition3 -> COMPLETED

Restart:
    partition0/1/3: skipped if restart rules are satisfied
    partition2: continues based on checkpoint/ExecutionContext
```

Important conditions:

1. **Stable partition names:** the same name must represent the same data range across restarts; do not generate random names.
2. **Unchanged dataset:** ranges by primary key, tenant, date, or shard must not be arbitrarily altered between runs of the same instance.
3. **Properly scoped reader:** `@StepScope` so each partition has its own reader and checkpoint; do not share mutable readers across partitions.
4. **Idempotent writer:** a partition that committed several chunks before failing must not duplicate side effects when resuming.
5. **Both manager and workers truly stopped:** `STOPPING` on the manager does not prove remote workers have stopped reading/writing.

With **remote partitioning** or **remote chunking**, add checks for the message broker, live workers, in-flight messages, deduplication, and cross-process stop coordination. Restarting while an old worker is still processing the same partition can cause duplicate writes or hard-to-reproduce conflicts.

Maintain per-partition/worker metrics, correlation IDs, last chunk commit timestamps, and heartbeat timestamps. Timely stopping depends on the messaging and worker contract, not just `JobOperator` configuration.

## 12. Distinguishing Graceful Stop from Crashes and Forced Termination

Here are three distinct scenarios:

| Scenario | What typically happens | Response |
| --- | --- | --- |
| `JobOperator.stop` | Controlled stop request, potentially transitioning through `STOPPING` to `STOPPED`. | Monitor status; wait for checkpoints and resource release. |
| JVM/container receives shutdown signal | May allow time to close resources; job is not guaranteed to automatically become `STOPPED`. | Use preStop/grace period workflow, requesting stop before shutdown when possible. |
| `SIGKILL`, power loss, process crash | No guarantee callbacks/checkpoints run; metadata may remain `STARTED`. | Verify worker is dead, reconcile DB and metadata, apply recovery runbook. |

A `JobExecution` stuck in `STARTED` after a crash can cause the repository to reject restarting the same JobInstance because the system believes the execution is still running. **Do not automatically update `BATCH_JOB_EXECUTION.STATUS` to `FAILED` via SQL and hit restart**, unless a controlled verification procedure has been completed. Investigate active tasks, dangling transactions, heartbeats, the JobRepository, and actual data; apply a recovery mechanism appropriate for your version and architecture.

In Kubernetes, `terminationGracePeriodSeconds` must be aligned with chunk completion time, network timeouts, and cleanup. Overly large chunks or unbounded service timeouts can exceed the grace period. Design reasonably sized chunks, explicit timeouts, and shutdown hooks aligned with your SLA.

## 13. Sample Operational Procedure: Safe Pause and Resume

Scenario: a job syncing 5 million transactions across 6 partitions; the DB is overloading. Goal: relieve load, then resume from what has already been committed.

### Phase A: Confirm the running job

Record the current `jobName`, `JobInstanceId`, `JobExecutionId`, identifying `JobParameters`, `BatchStatus`, and per-partition progress. Verify the input batch is finalized and no abnormal workers exist.

```text
jobName: importTransactions
batchId: nightly-2026-11-26
jobInstanceId: 57
jobExecutionId: 801
status: STARTED
completedPartitions: 2/6
```

### Phase B: Issue pause request

The application layer persists the operator request and calls `JobOperator.stop(801)`. The API may return "request submitted" while the job is still `STOPPING`. Do not display "Paused" as a confirmed state until `JobExplorer` confirms `STOPPED` and related workers have stopped.

Monitor connections, transactions, and worker heartbeats. If a timeout is exceeded, investigate the cause; do not launch a continuation while workers are still writing to the DB.

### Phase C: Verify state and data source

Once status is `STOPPED`, record committed counts, incomplete steps/partitions, exceptions, and stop time. Confirm the staging table/`batchId` still holds the same dataset; verify no partial writes remain in flight outside transactions.

### Phase D: Resume via restart

Once the DB stabilizes, orchestration calls:

```java
long resumedExecutionId = jobOperator.restart(801L);
```

For example, the repository creates `JobExecutionId=809` under the **same JobInstance 57**. Monitor execution 809 through its final state; do not keep polling execution 801 waiting for it to become `COMPLETED`, as execution 801 remains `STOPPED`.

### Phase E: Reconcile after completion

Reconcile input and output totals **by business key set**, appropriate monetary totals/checksums, skip/retry errors, and per-partition outcomes. Verify no records were processed twice outside policy. Mark the business run `COMPLETED` only after both Spring Batch status and data reconciliation pass.

## 14. Monitoring, Alerting, and Auditing for Controllable Jobs

At minimum, dashboards should display:

| Category | Recommended metrics/fields | Why it is needed |
| --- | --- | --- |
| Identity | Job name, instance ID, execution ID, batch ID, start/end time | Distinguish new runs, reruns, and restarts. |
| Status | `BatchStatus`, `ExitStatus`, status transition timestamps | Know which stage start/stop/restart is currently in. |
| Progress | `readCount`, `writeCount`, `skipCount`, `commitCount` per step/partition | Assess how much work is done and whether progress is occurring. |
| Errors | Exceptions, retries, timeouts, deadlocks, rejected tasks | Separate retryable errors from business errors. |
| Executor | Active threads, queue depth, task rejections | Detect overload when running multiple jobs/partitions. |
| Database/API | Connection wait, lock wait, latency, 429/503, pool utilization | Understand worker impact on downstream systems. |
| Recovery | Restart count, last checkpoint, STOPPING duration, stuck executions | Spot jobs failing to stop or resume. |
| Correctness | Duplicate/missing business keys, reconciliation totals | Prevent "green" jobs with corrupted or incomplete data. |

Auditing for each action should include: **who**, **when**, **why**, **which job/execution**, **request ID**, **before/after status**, and **new execution ID on restart**. When controls are exposed via API, authentication and authorization must be explicit: read-status permissions differ from start, stop, or restart permissions.

Useful alerts go beyond `FAILED`: include `STOPPING` for too long, `STARTED` making no progress for an unusual duration, connection pool exhaustion, lost worker heartbeats, or job completion with failed data reconciliation.

## 15. Common Operational Mistakes and How to Handle Them

### Mistake 1: Calling stop and immediately calling restart

`stop()` may only have transitioned the execution to `STOPPING`. Steps/partitions are still processing; restarting the same instance may be rejected or cause contention if orchestration misbehaves.

**How to handle:** wait for `STOPPED` and verify workers have genuinely terminated before restarting.

### Mistake 2: Using a new timestamp to "resume"

Adding an identifying `run.id` or timestamp on start creates a **new JobInstance**, bypassing the old checkpoint.

**How to handle:** use `JobOperator.restart(previousExecutionId)` on a valid failed/stopped execution; do not change the instance's identifying parameters.

### Mistake 3: Assuming stop rolls back all records

Some chunks/partitions may already be committed while others are still running. `STOPPED` only describes the job state; it does not erase committed results.

**How to handle:** design idempotent writers and reconcile by business key upon resumption.

### Mistake 4: Custom Tasklet running an infinite loop without stop checks

`STOPPING` can drag on because code never reaches a framework termination point, or blocks on I/O without timeouts.

**How to handle:** break work into small units, set explicit timeouts, check termination signals at safe points, and avoid long-lived transactions.

### Mistake 5: Pausing by sleeping a thread inside a transaction

Transactions and DB locks stay held, checkpoints are not updated, and timeouts or deadlocks easily occur.

**How to handle:** use stop/restart, or gate before starting a new transaction.

### Mistake 6: Failing to save the new execution ID after restart

Monitoring continues tracking the old `STOPPED` execution and assumes resume failed, while the new execution is actually running.

**How to handle:** have the restart API return and persist the new ID; correlate via the shared JobInstance ID.

### Mistake 7: Killing a container and immediately editing DB status

After a crash, the execution may still show `STARTED`, while out-of-process workers or transactions may not have finished yet.

**How to handle:** inspect active resources, verify data, and follow a safe recovery runbook; avoid arbitrary metadata updates.

### Mistake 8: Retry/Restart sends side effects twice

A chunk calls an API successfully and then the DB transaction rolls back; on restart, the API is called again.

**How to handle:** use idempotency keys, unique constraints, outbox/dedup, decoupled side effects, and reconciliation.

## 16. Hands-on Exercise: Designing a Job Control API

Assume you have an `importPayments` job running with local partitioning against an immutable staging dataset keyed by `batchId`.

**Exercise 1 — Start:** create `JobParameters` with `batchId` as identifying, launch the job asynchronously, and return the execution ID. Try sending two start requests with the same `batchId` while the first job is still running; explain how the repository and API layer handle duplicates.

**Exercise 2 — Stop:** while in `STARTED`, call `JobOperator.stop(executionId)`. Observe the transition through `STOPPING` to `STOPPED`; measure stop time with chunk sizes of 100 and 5,000. Inspect committed items, DB connections, and worker logs.

**Exercise 3 — "Pause":** design a `POST /jobs/{executionId}/pause` endpoint. The endpoint writes an audit record and triggers stop; the displayed status is `PAUSE_REQUESTED` until the execution stops. Explain why it must not immediately show "PAUSED" while the repository is still `STOPPING`.

**Exercise 4 — Resume:** once `STOPPED`, call restart, store the new execution ID, and reconcile committed partitions. Run another test with an injected mid-chunk failure and verify the writer does not create duplicates.

**Exercise 5 — Crash:** kill the process before a chunk commits. Inspect metadata, DB state, and any side effects that occurred; propose a recovery procedure without arbitrary SQL edits.

**Exercise 6 — Distributed Architecture:** assume a remote worker loses connectivity when the manager receives stop. List the signals to verify (worker heartbeat, in-flight messages, transactions, last checkpoint, idempotency) before restarting.

Acceptance criteria: each operation has clear semantics, operates properly on JobInstance/JobExecution, includes logging/auditing/timeouts, and proves data correctness after restart.

## 17. Checklist Before Exposing Start/Stop/Pause/Resume Controls to Operators

- [ ] Clearly distinguish JobInstance, JobExecution, StepExecution, and identifying parameters.
- [ ] Start uses a finalized dataset and rejects/explains valid duplicate execution conflicts.
- [ ] Async launcher is explicitly configured if the API must return early.
- [ ] Stop is a cooperative request; `STOPPING` status is monitored until completion.
- [ ] Pause is clearly defined via application state; do not assume `BatchStatus.PAUSED` exists.
- [ ] Resume uses `restart` of the previous execution and saves the new execution ID.
- [ ] Chunks/tasklets have timeouts, stop checkpoints, and appropriate transaction boundaries.
- [ ] Readers/writers, partitions, checkpoints, JobRepository, and source data support restart.
- [ ] Writers and external side effects have idempotency/dedup; crash/retry/restart have been tested.
- [ ] Business key reconciliation exists, rather than checking only `BatchStatus.COMPLETED`.
- [ ] Parallelism across job launcher, multi-threaded steps, parallel flows, partitions, and workers is sized within shared resource budgets.
- [ ] Dashboards, logs, auditing, authorization, and a runbook exist for executions stuck in `STARTED`/`STOPPING`.
- [ ] No manual `BATCH_*` metadata edits in standard operational workflows.

## 18. Key Takeaways

Operating Spring Batch means orchestrating **execution lifecycles and committed data**, not merely toggling threads on and off. `JobLauncher` and `JobOperator` launch, request stops, and restart; `JobExplorer`/`JobRepository` provide the source of truth for state and checkpoints. `Stop` takes time to reach `STOPPED`, while `Pause/Resume` is typically an operational convention of **stop then restart on the same JobInstance**, producing a new JobExecution.

When jobs are scaled with multiple threads, parallel steps, or partitioning, decisions to stop and resume must account for **all workers**, transactions, source data, and idempotency mechanisms. A solid runbook always verifies two things at the end: **the job reached the expected state** and **the data after restart is accurate**.

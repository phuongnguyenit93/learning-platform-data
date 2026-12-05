# Handling Stuck Executions in Spring Batch

One night during a reconciliation run of 20 million transactions, the dashboard reports that a Spring Batch Job has been in `STARTED` state for over two hours while the output record count has stopped rising. An operator wants to rerun the Job immediately to meet the SLA. If the old execution is still writing data, that action can cause duplicate processing, lock contention, and corrupted reconciliation totals; if the process actually died long ago, the `STARTED` metadata can block restarts and stall the system. Both situations are called a **stuck execution**, yet they require different remedies.

This lesson belongs to the **Operations** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The focus is on identifying genuinely stuck `JobExecution`/`StepExecution` instances, distinguishing **stalled progress** from **stale running metadata after a crash**, isolating bottlenecks when using multi-threaded steps, parallel steps, partitioning, or distributed workers, and then stopping and recovering the Job while preserving thread safety, checkpoints, retry/restartability, and data correctness.

> **Operational Principle:** Before launching or altering the state of a JobInstance, you must know whether any process/worker is still executing work for that instance, what has already committed, and whether re-execution is safe. A `STATUS='STARTED'` row in the database is never enough to conclude a process is alive.

## 1. What Is a Stuck Execution?

A **JobExecution** is one execution attempt of a **JobInstance**. A **StepExecution** records one Step execution along with read/write/commit counts, timestamps, and status. A JobInstance is identified by **Job name + identifying JobParameters**; one instance can have multiple executions across valid restarts.

An execution is suspected of being stuck when its runtime exceeds a justified threshold or when expected progress signals stop advancing. Three distinct forms must be separated:

| Form | Symptoms | Root nature | First action |
|---|---|---|---|
| **Truly stuck, live process** | Pod/JVM is still running, but throughput or commits are flat; threads wait on locks/I/O/queues | Work still holds resources or is blocked | Investigate locks, threads, CPU/GC, downstream; consider controlled stop |
| **Stale execution after crash** | `JobRepository` reports `STARTED`/`STOPPING`, but no matching executor or worker exists | Metadata could not be updated when the JVM/Pod died | Prove no active owner remains, reconcile data, then perform controlled metadata recovery |
| **Slow but still progressing** | Low throughput, commits still advancing; tail partition processing skewed data | Often caused by data skew, DB limits, or resource constraints | Measure bottleneck and SLA; do not force restart based on runtime alone |

Commonly misinterpreted symptoms:

- Prolonged `STARTED` **does not automatically mean deadlock**. A large chunk or long SQL query may simply not have flushed metadata yet.
- Unchanged `LAST_UPDATED` for several minutes **does not automatically prove a hung thread**: update frequency depends on Step design, checkpoints, and Spring Batch version.
- `STOPPING` means a stop request has been recorded, **not that it is `STOPPED`**; the Step must reach an eligible stopping boundary.
- A `Running` Pod does not guarantee the Job is still processing: the JVM may be waiting on connections, deadlocked, or holding threads with zero progress.
- A `Succeeded` Pod or container exit code 0 also does not prove data completed if the application maps Batch status to exit codes improperly.

## 2. Understand Spring Batch Statuses Before Intervening

Spring Batch maintains Job/Step lifecycles in `JobRepository`; status values directly govern stop and restart decisions:

| `BatchStatus` | Operational meaning | Handling direction |
|---|---|---|
| `STARTING` | Execution created and in startup phase | Check startup, scheduler, repository connectivity, bean initialization |
| `STARTED` | Execution began; metadata may retain this state after a crash | Verify live process and progress signals |
| `STOPPING` | Stop requested; framework/Step is cooperating to halt | Monitor chunks/Tasklet and drain time; do not spam stop calls |
| `STOPPED` | Validly stopped; can serve as a restart point if Job supports it | Verify data state, then restart the same JobInstance |
| `FAILED` | Execution terminated with an error | Read cause, verify idempotency and restart preconditions |
| `COMPLETED` | Completed per Job logic | Do not automatically restart a completed JobInstance; reconcile business results |
| `ABANDONED` | Execution marked abandoned per administrative procedure | Do not treat this as a default stuck fix; assess restart implications |
| `UNKNOWN` | Framework cannot safely determine status | Halt automation; investigate repository and external side effects |

Never infer solely from `BatchStatus`: `ExitStatus` reflects Job outcome/flow branching; Step metadata, transactions, message brokers, and target data can tell a fuller story. A `STARTED` Job can have multiple `COMPLETED` Steps alongside one waiting Step.

```mermaid
flowchart TD
    A[JobExecution suspected stuck] --> B{Process/worker genuinely alive?}
    B -->|Yes| C{Throughput or checkpoints advancing?}
    C -->|Yes| D[Measure bottleneck, evaluate SLA, monitor safely]
    C -->|No| E[Inspect threads, DB locks, broker, resources]
    E --> F{Can cooperative stop succeed?}
    F -->|Yes| G[Request stop, wait for STOPPED]
    F -->|No or timeout exceeded| H[Controlled kill workflow and verify process terminated]
    B -->|No| I[Verify owner, metadata, transactions, and side effects]
    G --> J[Decide restart by JobInstance]
    H --> I
    I --> K[Recover metadata via approved runbook if needed]
    K --> J
    J --> L[Restart, reconcile data, and monitor]
    D --> M[Keep monitoring until configured threshold]
```

## 3. Safety Rules for the First 5–15 Minutes

When an alert fires, act in order to preserve evidence and avoid creating duplicate executions:

1. **Confirm exact identity**: job name, JobInstance ID, JobExecution ID, identifying JobParameters, start time, owning pod/host/worker, and running build version.
2. **Prevent duplicate launches**: pause new scheduler/triggers for the *same data scope* or use existing launch locks. Do not spin up a new JobInstance just to bypass `JobExecutionAlreadyRunningException`.
3. **Capture pre-change state**: snapshot Job/Step metadata, pod events, recent logs, progress metrics, transaction/lock state, and queue depth.
4. **Verify true ownership**: is any JVM/Pod, worker, consumer, or transaction still mutating the same data? With remote partitioning, inspect both the manager and every worker.
5. **Classify**: slow progress, blocked on resources/locks, or stale metadata post-crash; only then choose wait, stop, kill, or recovery.

Whenever there is risk of corrupted or duplicate data, pausing new triggers within the affected scope is usually safer than adding workers before knowing the root cause.

### Progress signals to observe together

| Signal | Useful evidence | How to interpret |
|---|---|---|
| `readCount/writeCount/commitCount` | Compare two timestamps for the same StepExecution | Rising means progress; flat for long requires checking chunk size |
| Business input/output | Records by key, partition, last checkpoint | Reflects real progress and exposes duplicate writes |
| Threads/JVM | Thread dumps, blocked/waiting/runnable, GC pauses | Detects deadlocks, thread starvation, locks, or busy loops |
| Database | Active queries, lock waits, connection-pool saturation | Locates limits outside the executor |
| Broker/queue | Lag, unacked messages, retries, redeliveries | Distinguishes stalled consumers from pending acks |
| Container | CPU usage/throttling, memory, OOM, restarts, pod events | Separates resource starvation from hung logic |
| JobRepository | `START_TIME`, `END_TIME`, `LAST_UPDATED`, status | Shows what the framework recorded; insufficient alone to prove liveness |

Stuck thresholds should match actual chunk/partition distributions. For example, a system with a p99 chunk duration of 45 seconds and a typical 20-minute job might alert after **5 minutes with zero commits/progress**, escalating severity if the overall Job breaches SLA. These are **illustrative values**, not universal thresholds.

## 4. Querying JobRepository for Diagnostics (Read-Only)

The SQL examples below illustrate common Spring Batch metadata tables on **PostgreSQL**. Column names and structures vary across versions, and tables may use custom prefixes; adapt to your deployed schema. Run with **SELECT** privileges only, and avoid mutating status before proving the root cause.

### Find executions still in running states

```sql
SELECT
    ji.JOB_NAME,
    ji.JOB_INSTANCE_ID,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.EXIT_CODE,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_EXECUTION AS je
JOIN BATCH_JOB_INSTANCE AS ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.STATUS IN ('STARTING', 'STARTED', 'STOPPING')
ORDER BY je.START_TIME NULLS FIRST, je.JOB_EXECUTION_ID;
```

The output is a **list of candidates to investigate**. A `STARTED` status does not prove the worker is alive. Cross-check the JobExecution ID with application logs and deployment state before touching metadata.

### Inspect where StepExecutions/partitions stand

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    START_TIME,
    END_TIME,
    LAST_UPDATED,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :job_execution_id
ORDER BY STEP_EXECUTION_ID;
```

`:job_execution_id` is a SQL client placeholder; pass it via parameter binding. Capture two snapshots spaced further apart than p99 chunk duration. If one partition's `COMMIT_COUNT` and `WRITE_COUNT` stay flat while 15 sibling partitions finish, investigate the stuck partition before concluding the whole system needs a restart.

### Find locked or waiting PostgreSQL queries

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    now() - query_start AS query_duration,
    pg_blocking_pids(pid) AS blocking_pids,
    left(query, 300) AS query_sample
FROM pg_stat_activity
WHERE datname = current_database()
  AND state <> 'idle'
ORDER BY query_start NULLS LAST;
```

This query spots backends blocked on locks or waiting for resources. Non-empty `blocking_pids` points to lock contention; do not blindly assume every blocker should be killed. Inspect the lock-holding transaction, business impact, and affected operations before intervening; terminating a DB backend rolls back its active transaction.

For Oracle, MySQL, or SQL Server, use the corresponding RDBMS monitoring views rather than copying PostgreSQL SQL across engines.

### When is LAST_UPDATED insufficient?

Metadata is persisted when Spring Batch manages execution/Step lifecycle and checkpoints; a processor making a slow API call or a huge chunk can make metadata timestamps lag behind in-memory progress. Conversely, metadata may update while an external writer fails to produce expected side effects. Therefore, always combine **transactions, checkpoints, logs, and business outcomes**.

## 5. Analyzing Bottlenecks When the JVM or Pod Is Alive

### 5.1. Inspect thread dumps and the Java process

Collect at least two thread dumps spaced apart during the incident, comparing Step worker threads and executor names:

```bash
# Run in an environment with appropriate JDK tools and permissions.
jcmd <java-pid> Thread.print -l
jcmd <java-pid> GC.heap_info
```

In JRE-only containers, `jcmd` may not be installed; use pre-configured thread-dump/JFR hooks or observability agents in the runtime. Never swap production container images mid-incident if doing so destroys diagnostic evidence.

| Thread dump pattern | Likely issue | Follow-up check |
|---|---|---|
| Multiple threads `BLOCKED` on the same monitor | Lock contention or Java deadlock | Monitor-owning thread, shared state, reader/writer thread safety |
| Multiple threads `WAITING` at connection pool | Exhausted DB connections, undersized pool, or long-held transactions | HikariCP active/idle/pending counts, DB max connections, query duration |
| Threads waiting on socket read | Slow API/DB/broker or missing read timeout | Timeouts, latency, and endpoint health |
| Threads continuously `RUNNABLE`, high CPU | Busy loop, CPU-bound work, or GC thrashing | CPU throttling, profiler/JFR, heap/GC |
| Zero active worker threads while Job is `STARTED` | Executor/scheduler not dispatching, full queue, or abnormal Step exit | Executor queue, rejected tasks, Step state and logs |

Do not interpret `WAITING` as an error by default: idle pool threads legitimately wait. What matters is **threads holding active work while waiting indefinitely** with zero throughput growth.

### 5.2. Inspect Kubernetes/containers

```bash
kubectl get pods -n batch -o wide
kubectl describe pod -n batch <pod-name>
kubectl logs -n batch <pod-name> -c batch --timestamps
kubectl get job -n batch <kubernetes-job-name> -o yaml
kubectl top pod -n batch --containers
```

If the Pod has already been replaced, check centralized logging or `--previous` container logs if still retained. `kubectl top` requires metrics API/Metrics Server and shows only recent snapshots; analyzing CPU throttling, memory peaks, GC pauses, or past restarts requires historical metrics.

Common causes:

- **CPU throttling**: container `limits.cpu` is too low for total concurrency, slowing worker threads without deadlocking.
- **Memory pressure / GC**: heap near limit, long GC pauses, rising native memory; `OOMKilled` can leave unfinished metadata.
- **Connection pool exhaustion**: concurrent chunks/partitions exceed pool or DB capacity, leaving all threads waiting on connections.
- **Storage/volume**: stalled temp-file I/O, full disk, high write latency, or unresponsive filesystem.
- **Network/downstream**: API missing timeouts, broker disconnects, or growing queue lag.

Never raise thread counts, chunk sizes, or partitions before identifying the bottleneck. Under scaling architectures, adding concurrency usually worsens locks, DB contention, and CPU throttling.

### 5.3. Analyzing parallel steps and partitions

**Multi-threaded step:** inspect `TaskExecutor`, queue capacity, active threads, reader/writer thread safety, and transaction duration. A stateful reader accessed concurrently can cause both hangs and corrupted checkpoints.

**Parallel steps:** check which Step has not finished. One Step waiting on a resource held by another Step can form a blocking chain; do not lump every `StepExecution` into one generic alert.

**Local partitioning:** inspect individual worker `StepExecution`s inside the same JVM; a skewed partition can outlast all others. Evaluate slice sizes, partition keys, and individual commit timestamps.

**Remote partitioning:** separate manager, workers, and broker. The manager may report incomplete because replies were lost even though workers already committed data. Check partition identity, reply routing, consumer acks, and worker handoff behavior.

**Remote chunking:** inspect in-flight messages, ack/retry settings, connectivity, and deduplication. If a consumer processed a chunk but failed to ack, the broker may redeliver and cause duplicate writes during recovery.

## 6. Decision Workflow: Wait, Stop, Terminate, or Recover?

### Case A: Execution is alive and still making progress

If the Step continues committing or emits active task heartbeats, do not treat long duration alone as a reason to kill. Compare current throughput against SLA, inspect anomalous inputs, and estimate completion. If you must stop to protect shared resources, choose a controlled stop.

### Case B: Execution is alive but making zero progress

Investigate locks and connectivity first. If a downstream bottleneck can be cleared quickly and safely, continue observing. If stopping is required, use Spring Batch mechanisms like `JobOperator.stop(executionId)` for an execution **currently running and owned by this orchestration scope**.

```java
// Illustrative snippet inside an admin service with JobOperator and JobExplorer.
long executionId = 4281L; // Verified ID matched against Pod and JobInstance
JobExecution execution = jobExplorer.getJobExecution(executionId);
if (execution == null) {
    throw new IllegalArgumentException("Unknown execution: " + executionId);
}
if (execution.isRunning()) {
    boolean accepted = jobOperator.stop(executionId);
    log.info("Stop requested={}, executionId={}", accepted, executionId);
}
// Keep polling JobRepository until STOPPED or timeout expires.
```

The example above assumes `jobOperator`, `jobExplorer`, and `log` beans are wired in the application. `stop` sends a request; **it does not prove the Job stopped when the call returns**. A Step running a massive chunk or an uncooperative Tasklet may linger in `STOPPING`. Set an observation deadline rather than calling stop endlessly.

After requesting stop:

1. Halt dispatching new inputs/partitions at the orchestration layer.
2. Wait for workers to finish or roll back open transactions within a timeout.
3. Confirm Step and Job statuses reached an eligible terminal state (typically `STOPPED`).
4. Record checkpoints, target data state, and pending messages; restart only when no owner remains active on the same data slice.

### Case C: Execution is alive but cannot stop within the deadline

If I/O or threads are wedged and cooperative stop fails, consider process termination **per incident runbook**. Before terminating:

- Block new work dispatch and identify the exact Pod/worker to target.
- Collect thread dumps, logs, metrics, and DB/broker state.
- Understand transaction rollback/timeout impacts of SIGTERM followed by SIGKILL.
- Confirm post-termination that **no old consumer, Pod, or DB backend** is still writing to the same data range.
- Reconcile data before launching a replacement execution.

Killing a Pod does not automatically transition a Spring Batch execution to `FAILED`; the container can die before updating metadata.

### Case D: Pod is dead, JobRepository still reads STARTED/STOPPING

This is a **stale execution**. `JobOperator.restart` may refuse to restart because metadata still considers the execution running. Only after proving all associated workers are dead, abandoned transactions are gone, and external side effects have been reconciled should you transition the instance to a recoverable state via a **governed administrative procedure**.

There is no single safe SQL command for every situation. Blindly setting `BATCH_JOB_EXECUTION.STATUS='FAILED'` can leave `StepExecution` rows in `STARTED`, corrupt `ExecutionContext` consistency, or cause Spring Batch to skip or replay the wrong work. When repairing crash-orphaned metadata, the procedure must pinpoint the exact **JobExecution and associated StepExecutions**, back up prior state, log incident justification, validate consistency, and execute tooling/logic tested for your exact Spring Batch version.

Never edit metadata while an old execution is still running, never mutate identifying `JobParameters` to bypass `JobRepository` guards, and never mark a run `COMPLETED` merely to silence dashboard alerts.

## 7. Restarting and Preserving Data Correctness

Once the Job has genuinely stopped in a restartable state, you can invoke `JobOperator.restart(executionId)` or your application's restart workflow. Prerequisites are that the Job is restartable, no duplicate execution is running, and data has been reconciled appropriately. Spring Batch typically creates a **new JobExecution for the same JobInstance** on a valid restart.

### What must remain consistent

| Component | Pre-restart check |
|---|---|
| `JobInstance` | Job name and identifying JobParameters must target the exact dataset to recover |
| `JobRepository` | Durable storage; metadata must not be lost when Pods recycle |
| `ExecutionContext` | Reader/writer/Step persist positions and state in the right place at the right time |
| Transactions | Committed vs. uncommitted data clearly distinguished |
| Writer | Idempotent or backed by unique keys/upserts to prevent duplicate side effects |
| Partitions | Stable partition keys/ranges; do not accidentally repartition into overlapping slices on restart |
| Broker | Ack/redelivery semantics aligned with commits and deduplication |
| Resources | Sufficient DB/CPU/memory for the restarted concurrency level |

**Example:** A chunk processing order IDs 1–500 wrote to an external API, but the Pod died before the checkpoint committed reliably. Upon restart, the reader may re-read 1–500. If the API supports an idempotency key of `orderId + operationType`, replayed requests will not create duplicate transactions; without deduplication, Spring Batch state alone cannot guarantee correctness.

In local/remote partitioning, preserve **partition identity and work ranges**. If the manager restarts with 8 partitions changed to 12 while reusing old metadata without compatible design, data slices may be skipped or overlap. Scaling worker counts should wait until partitioning and checkpoints are verified.

### When NOT to auto-restart

- Unable to verify whether the old process is still alive.
- `ExecutionContext` or target data is out of sync, with unknown last commit boundary.
- Non-idempotent external side effects exist and have not been reconciled.
- Metadata is `UNKNOWN` or manually edited with unclear history.
- The root bottleneck causing the hang (such as lingering DB locks, missing API timeouts, or OOM) remains unresolved.

In these scenarios, prioritize pausing the pipeline and running supervised recovery per runbook before enabling retries.

## 8. Incident Runbook from Alert to Closure

| Phase | Actions | Exit criteria to advance |
|---|---|---|
| **Detect** | Alert on zero progress, SLA breach, or abnormally long `STARTED` | Exact JobInstance/Execution identified |
| **Contain** | Pause triggers for the same data scope; preserve logs, metadata, thread/DB metrics | No accidental duplicate executions spawned |
| **Diagnose** | Check owner, Step/partition progress, threads, DB/broker, CPU/GC | Classified as slow, truly stuck, or stale metadata |
| **Stop** | If needed, request stop and wait within deadline | Confirmed old execution stopped or termination required |
| **Recover** | Prove zero active owners; handle transactions/metadata per procedure, restart same JobInstance if valid | New run cannot collide with partially/incorrectly processed data |
| **Validate** | Reconcile record counts, business checksums/keys, duplicates, retries, partition totals | Output complete and consistent |
| **Close** | Re-enable scheduler, record timeline/root cause, tune alerts or timeouts | Prevent recurrence from same root cause |

An incident log should state **who/what executed each action**, **JobExecution ID**, **timestamps**, and **before/after evidence**. Never label an incident "restarted successfully" just because a new Pod is `Running`; prove progress resumed and output data is accurate.

## 9. Designing to Minimize Stuck Executions

### 9.1. Bound I/O and chunk durations

Configure timeouts for connections, socket read/write, statements/queries, and transactions as needed; one timeout does not automatically cover lower layers.

For instance, `spring.datasource.hikari.connection-timeout` controls how long a thread **waits to borrow a connection from the pool**, not how long a SQL query may run:

```yaml
spring:
  datasource:
    hikari:
      maximum-pool-size: 12
      connection-timeout: 30000
```

If DB queries hang, configure timeouts at the JDBC driver, query/statement, or transaction level according to how your app uses them. If HTTP APIs hang, set connect/read/overall timeouts on the HTTP client. Timeouts must fit inside the budget of a single chunk/partition, accounting for retries/backoff and graceful shutdown time.

### 9.2. Cap concurrency to real resources

For multi-threaded steps, size thread/queue limits and connection pools to serve concurrent work without overloading the DB. For remote partitioning, calculate **worker Pods × DB connections per worker** before raising parallelism. Watch active, pending, and timed-out pool connections; if every thread is waiting for the pool, adding threads only lengthens the queue.

For CPU-bound processors, monitor CPU throttling and GC. For I/O-bound readers/writers, monitor wait times, locks, and broker lag. Oversized chunks stretch transactions, space out checkpoints, and slow down stop responsiveness; tiny chunks inflate overhead. Tune via experiments on representative datasets.

### 9.3. Make Tasklets stoppable

A Tasklet with a large loop should yield control back to Spring Batch or actively check stop signals instead of holding an unbounded call:

```java
@Override
public RepeatStatus execute(
        StepContribution contribution, ChunkContext chunkContext) {
    // Each processing unit must have a bounded execution time.
    processOneBoundedUnit();
    // Yield back so the framework can check stop signals before continuing.
    return RepeatStatus.CONTINUABLE;
}
```

This is an illustrative `Tasklet` body; bean wiring, imports, transactions, and state persistence are omitted. Production implementations must persist checkpoints at proper boundaries and return `FINISHED` upon normal business completion. Never return `FINISHED` as a shortcut to mask a stop state.

### 9.4. Monitor data-driven progress, not just "process alive"

Combine at minimum:

- Job duration by job name, version, input size, and partition count.
- `readCount/writeCount/commitCount` per StepExecution or processed business keys.
- Time without progress, per-chunk duration, and p95/p99 percentiles.
- Active/completed/failed/stale partition counts, queue lag, and unacked counts.
- CPU usage/throttling, heap/GC, pending pool connections, DB lock waits, errors/retries.
- Executions stuck abnormally long in `STARTING`/`STARTED`/`STOPPING` compared to baseline runs.

"No progress" metrics must allow thresholds generous enough for large chunks and distinguish scheduled waits, exhausted readers, and finished runs. A solid rule often requires **simultaneously** `running status + zero progress growth + exceeded expected duration`.

Do not configure Kubernetes liveness probes on overly tight batch-progress thresholds: Kubernetes may repeatedly kill Pods processing valid long chunks, causing stale metadata and retry storms. Health probes should reflect whether the process can serve its runtime role; business progress belongs in dedicated alerts and runbooks.

## 10. Real-World Operational Scenarios

### Scenario A: Job STARTED but Pod was OOMKilled

A worker has `JobExecution ID=4281` with metadata reading `STARTED`; the old Pod reported `OOMKilled` and no container remains. The scheduler keeps trying to launch the Job with the same JobParameters and hits an already-running execution error.

**Analysis:** This is likely stale metadata after a kill. Before recovery, confirm no other Pod/worker is processing the same instance, inspect transactions and committed data, cross-check StepExecution/ExecutionContext, and recover state using a tested procedure. Only then perform a valid restart, verify idempotency, and fix the memory spike/chunk size causing OOM.

**Mistake to avoid:** Generating a new `run.id` to run the Job from scratch immediately. That creates a separate JobInstance and can reprocess all data.

### Scenario B: 12 partitions, 11 completed

The manager remains `STARTED` after 40 minutes while 11 worker partitions report `COMPLETED` and one worker remains `STARTED`; aggregate throughput is near 0. Thread dumps show the remaining worker waiting on a database lock held by another transaction.

**Analysis:** This is a localized bottleneck, not necessarily needing a full Job restart. Identify the blocking transaction, assess business impact of waiting vs. clearing the lock, and perform a controlled stop/rollback if it cannot meet SLA. Preserve partition identities and checkpoints before reassigning work.

**Mistake to avoid:** Scaling workers from 12 to 24 while the lock remains unresolved; more workers can worsen contention.

### Scenario C: STOPPING never reaches STOPPED

An operator called `JobOperator.stop(executionId)`, metadata changed to `STOPPING`, but a Tasklet is stuck waiting on an API call with no read timeout. The Pod has `terminationGracePeriodSeconds=90` and receives SIGKILL after 90 seconds.

**Analysis:** A stop request cannot interrupt arbitrary blocking I/O. Set timeouts on the HTTP client, break Tasklets into small units so the framework can observe stop requests, and make side effects idempotent. After a kill, run the process-termination verification, state reconciliation, and recovery procedure instead of assuming the execution reached `STOPPED`.

### Scenario D: Remote chunking redelivery

A consumer called a payment API and wrote to the DB, then lost broker connectivity before acking the message. The manager is still waiting for completion; after the Pod restarts, the broker redelivers the chunk.

**Analysis:** A stall in transport/acks can mask the fact that data was already written. Reconcile state in target systems, rely on idempotency keys/unique constraints or an outbox pattern, and only then decide on ack/retry. Blind restarting can create duplicate payments.

## 11. Practice Exercise and Acceptance Criteria

**Exercise:** Build a Job importing 1 million records across 8 partitions. Each partition has checkpoints and an idempotent writer; run it in containers with structured logging and a durable `JobRepository`. Simulate 4 failures: a SQL lock, an HTTP timeout, a Pod `OOMKilled`, and a worker receiving a redelivered message after a dropped ack.

Requirements for the practitioner:

1. Record job name, JobInstance/JobExecution IDs, each StepExecution ID, and partition identity before intervening.
2. Capture two metadata snapshots alongside metrics and distinguish slow partitions from zero progress.
3. Prove whether the old worker is alive or terminated; use controlled stop whenever possible.
4. Restart only after JobInstance/metadata and data have been safely reconciled.
5. Verify total business keys, duplicates, and skips after Job completion.
6. Write an incident timeline, root cause, timeout/concurrency adjustments, and recommended alerts.

| Acceptance criterion | PASS indicator |
|---|---|
| Accurate diagnosis | Distinguishes live stuck, slow execution, and stale metadata |
| Zero duplicate processing | No two owners execute the same dataset concurrently |
| Proper stop | Stop calls are tracked to terminal state or a controlled deadline |
| Safe recovery | Post-restart data is complete, duplicate-free, with consistent metadata |
| Performance tuning | Timeout/pool/thread/partition changes backed by metrics |
| Traceability | Logs, execution IDs, timestamps, and incident actions are auditable |

## 12. Production Checklist for Handling Stuck Executions

1. Confirm the exact JobInstance, JobExecution, identifying JobParameters, and active data scope.
2. Preserve evidence; pause duplicate triggers within the protected scope.
3. Compare Job/Step/partition progress against chunk durations and SLA.
4. Cross-check live Pods/JVMs/workers, thread dumps, DB transactions, broker state, and cluster resources.
5. Classify as slow progress, genuinely stuck, prolonged `STOPPING`, or post-crash stale metadata.
6. Prioritize clearing the bottleneck or cooperative stop with a deadline and terminal-state verification.
7. If termination is unavoidable, confirm zero old processes/workers remain writing data.
8. Reconcile committed data, acked messages, and external side effects before any restart.
9. Repair stale metadata via tested runbooks/tooling; never alter `STATUS` on impulse.
10. Restart the right JobInstance, verifying idempotency, checkpoints, and partition identity.
11. Monitor resumed progress until completion, document the timeline, and improve alerting.

An execution is only truly **resolved** once the team understands why progress stopped, eliminates duplicate-execution risk, and proves data accuracy after recovery. That is the single most important standard when operating Spring Batch at scale.

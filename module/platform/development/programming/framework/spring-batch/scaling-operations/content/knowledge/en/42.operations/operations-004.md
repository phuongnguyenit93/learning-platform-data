# Inspecting Failing Workers When Operating Scaled Spring Batch

When a Spring Batch job scales across multiple threads, multiple steps, partitions, or workers running in separate processes, alerts saying "job is slow" or "a worker failed" are not enough to pinpoint the cause. Operators need to know **which job execution is affected, which step/partition is failing to progress, where the worker is running, and at which layer the error evidence appears**.

This lesson focuses on identifying failing workers in high-volume Spring Batch systems: reading state from `JobRepository`, correlating logs and metrics, inspecting processes/containers and queues, and deciding whether to retry/restart or isolate the failure. The goal is to **pinpoint the exact failure point, prevent duplicate data processing, and preserve recoverability**.

## 1. First, Define "Worker" in Your Current Architecture

The term "worker" can refer to a thread, a step, a partition, or an independent process. How you inspect failures depends on the scaling model:

| Scaling model | Execution unit to monitor | Error traces to look for |
| --- | --- | --- |
| **Multi-threaded step** | Threads concurrently processing a step/chunk inside one JVM | Logs with thread names, reader/processor/writer exceptions, shared `StepExecution` status, `TaskExecutor` health |
| **Parallel steps** | Multiple `StepExecution` instances running concurrently, typically in one JVM | Per-step statuses, failing step's exception, thread pool state, job flow relationships |
| **Local partitioning** | Each partition has its own `StepExecution`, usually executed by a thread pool | Step names with partition suffixes, `StepExecutionId`, data ranges, thread logs |
| **Remote partitioning** | Manager splits partitions; worker JVMs/containers run the worker step | Per-partition status in `JobRepository`, worker logs, pod/process state, middleware connectivity |
| **Remote chunking** | Manager reads and dispatches chunks; workers receive, process, and return results | Consumer logs, broker request/reply flow, queue lag, retries/DLQ, manager chunk step status |

**Critical observability limitation:** `JobRepository` reflects batch state recorded by the framework; it is **not a live process/thread registry**. A worker killed abruptly by the OS may not have time to record `FAILED`. Conversely, a `Running` pod might still be processing zero data.

## 2. Signs That a Worker Is Failing

Never conclude from a single signal alone. Correlate the following sources across the same time window:

| Source | Signals to inspect | How to interpret |
| --- | --- | --- |
| `JobRepository` | `JobExecution`/`StepExecution` in `FAILED`, `UNKNOWN`, `STOPPED`, or `STARTED` for too long | Identifies incomplete work; prolonged `STARTED` is **only a suspect indicator**, not proof the worker is dead |
| Application logs | Stack traces, I/O, DB, or broker errors, `OutOfMemoryError`, step/partition names, execution IDs | Helps locate direct root cause and offending data |
| Runtime/container | Increasing restart count, `OOMKilled`, `CrashLoopBackOff`, terminated container, disconnected node | Proves the worker process crashed; correlate timestamps with the batch run |
| Processing metrics | `readCount`, `writeCount`, commits/rollbacks, throughput, processing latency, pool utilization | Distinguishes slow processing, blocking, continuous retries, and stalled progress |
| Broker (remote) | Rising queue depth/lag, message redeliveries, DLQ, consumer count at 0, timeouts | Spots disconnected workers, overload, or poison-pill messages |
| Dependent infrastructure | Exhausted DB connection pool, long locks, CPU/memory pressure, network errors, resource limits | Identifies root causes outside application logic |

Key statuses to understand:

- `FAILED`: the framework marked the step/job as failed. Read `EXIT_MESSAGE` and logs for the cause.
- `STARTING`/`STARTED`: starting/running according to metadata; if a process dies abruptly, this status may linger. Must be confirmed via runtime and logs.
- `STOPPING`/`STOPPED`: a stop was requested or completed; do not assume it is an error by default.
- `UNKNOWN`: indeterminate status; investigate before taking action.
- `COMPLETED`: the batch portion finished according to the framework, though output correctness should still be verified if anomalies were observed.

`BatchStatus` and `ExitStatus` differ: `BatchStatus` represents the execution lifecycle, while `ExitStatus` can carry custom business exit codes. When evaluating outcomes, inspect `STATUS`, `EXIT_CODE`, and `EXIT_MESSAGE`.

## 3. Workflow to Identify a Failing Worker

Work systematically from broad scope down to the exact fault, preserving evidence before restarting.

1. **Isolate a single run:** capture `jobName`, `jobExecutionId`, start time, environment, relevant job parameters, and the triggering alert symptom. Do not mix data across two runs with the same `jobName`.
2. **Locate abnormal steps/partitions:** query `JobRepository`; compare `STATUS`, commit/rollback counts, read/write counts, and last update timestamps. With partitioning, spot partitions behaving drastically differently from siblings in the same job.
3. **Trace to the execution unit:** using `stepExecutionId`, partition name, request/message IDs, or correlation keys in logs, trace to the specific thread, worker process, or pod/container. If correlation fields are absent, use timestamps and data ranges, noting confidence level.
4. **Cross-check runtime:** check whether the pod/process restarted, was killed, lost networking, or is alive but blocked waiting on DB/broker. For remote chunking, inspect consumers and queues; for local multi-threaded steps, inspect thread pools and stack traces.
5. **Determine root cause and blast radius:** bad input data, processing bug, contention, connection starvation, memory exhaustion, broker timeout, or deployment issue? Determine which chunks committed, which are in flight, and any risk of duplicate side effects.
6. **Choose controlled remediation:** fix the root cause, verify no old worker is still writing data, and only then retry/restart per job policy. Monitor progress metrics after recovery.

A useful incident note typically captures: `jobExecutionId`, `stepExecutionId`, partition name, corresponding pod/thread, timestamp of last progress, root exception, affected record/chunk counts, and current remediation action.

## 4. Inspecting State from JobRepository

Spring Batch uses metadata tables such as `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, and `BATCH_STEP_EXECUTION`. When applications use a standard relational `JobRepository`, you can run the following read-only queries.

### 4.1. Identify the specific run

```sql
SELECT
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS,
    je.EXIT_CODE,
    je.START_TIME,
    je.END_TIME,
    je.LAST_UPDATED
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
    ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = ?
ORDER BY je.JOB_EXECUTION_ID DESC;
```

The `?` is a prepared-statement parameter; use your environment's actual table names, schema, and prefix. Pick the exact `JOB_EXECUTION_ID` before drilling deeper.

### 4.2. Find problematic steps or partitions

```sql
SELECT
    STEP_EXECUTION_ID,
    JOB_EXECUTION_ID,
    STEP_NAME,
    STATUS,
    EXIT_CODE,
    READ_COUNT,
    WRITE_COUNT,
    COMMIT_COUNT,
    ROLLBACK_COUNT,
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT,
    START_TIME,
    END_TIME,
    LAST_UPDATED,
    EXIT_MESSAGE
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

For example, the table below shows **illustrative data** for a remote partitioning job:

| `STEP_NAME` | `STATUS` | `READ_COUNT` | `WRITE_COUNT` | `ROLLBACK_COUNT` | Notes |
| --- | --- | ---: | ---: | ---: | --- |
| `workerStep:partition0` | `COMPLETED` | 10,000 | 10,000 | 0 | Completed |
| `workerStep:partition1` | `COMPLETED` | 10,000 | 10,000 | 0 | Completed |
| `workerStep:partition2` | `FAILED` | 4,200 | 4,000 | 6 | Prioritize error inspection |
| `workerStep:partition3` | `STARTED` | 3,000 | 3,000 | 0 | Verify whether active or stuck |

Partition suffix names depend on `Partitioner`/`PartitionHandler` naming; do not hardcode monitoring tools to expect `partition0`. Counters represent framework-recorded progress and **do not replace** verifying target data or external transactions.

**Note on timestamps:** `LAST_UPDATED` is when metadata was persisted, not a continuous worker heartbeat. Do not label a worker "dead" solely because this field has not changed. Cross-check logs, throughput, thread/process state, and a dedicated heartbeat if implemented.

**Distinguish by model:**

- **Local/remote partitioning:** partitions usually have separate `StepExecution` records, so the step table points directly to the failing partition.
- **Multi-threaded step:** multiple threads share a single `StepExecution`; a `FAILED` record alone does not tell you which thread threw the error. Inspect logs and thread dumps.
- **Remote chunking:** do not assume every consumer or message gets its own `StepExecution`. Manager step status must be correlated with broker state and worker logs.

You can use `JobExplorer`/`JobOperator` from the application to inspect metadata instead of direct SQL. Use read-only access when diagnosing; **never manually edit status with an `UPDATE` statement** to "unlock" a job.

## 5. Inspecting Workers Running on Kubernetes

For containerized remote partitioning/remote chunking deployments, a common workflow is:

```bash
# Find worker pods using configured labels.
kubectl get pods -n data-jobs -l app=batch-worker -o wide

# Inspect container conditions, restart count, termination reason, and events.
kubectl describe pod -n data-jobs <worker-pod>

# Search recent errors using timestamps to correlate with JobRepository.
kubectl logs -n data-jobs <worker-pod> --since=30m --timestamps

# If the container recently restarted, inspect the previous instance logs (if available).
kubectl logs -n data-jobs <worker-pod> --previous --timestamps

# Check events and current resource usage if the cluster runs metrics-server.
kubectl get events -n data-jobs --sort-by=.lastTimestamp
kubectl top pod -n data-jobs <worker-pod>
```

`data-jobs`, `app=batch-worker`, and `<worker-pod>` are examples; replace them with your actual namespace, label, and pod name. If a pod has multiple containers, pass `-c <container-name>` to `kubectl logs`.

How to interpret common signals:

- `OOMKilled`: the process exceeded its memory limit. Check memory graphs, chunk size, concurrent partition count, objects retained in RAM, GC, and pod limits.
- `CrashLoopBackOff`: the container repeatedly starts and exits. Check `--previous`, entrypoint, configuration, dependencies, and startup errors; the status name itself does not explain the cause.
- `Running` with zero data progress: inspect CPU, connection pools, locks, thread dumps, queue consumption, blocked network calls, and retry logic.
- Pod vanished or node disconnected: correlate cluster events, scheduler logs, and the timestamp when broker redeliveries or metadata updates stopped.

If workers run on VMs, bare processes, or application servers instead of Kubernetes, apply the same principle: locate the corresponding instance, process, exit code, logs, and resource metrics.

## 6. Correlating Logs and Metrics to Find the Root Cause

### 6.1. Structuring logs to trace workers

A helpful log entry should contain at minimum:

```text
timestamp=2026-11-26T03:40:12Z
level=ERROR
jobName=importOrders
jobExecutionId=421
stepName=workerStep:partition2
stepExecutionId=890
workerId=batch-worker-7
chunkId=partition2-18
errorType=SQLTransientConnectionException
message="Timeout acquiring database connection"
```

This is an illustrative log sample, not a built-in Spring Batch log format. `workerId` can be a pod name/instance ID, while `chunkId` must be attached by the application if needed. For remote messaging, include request ID, message ID, delivery attempt, and partition key. Never log credentials, sensitive record payloads, or full job parameters if they may contain secrets.

In multi-threaded steps, include the thread name and ensure context propagates properly across the thread pool; `MDC` set on the launching thread **does not automatically propagate** to worker threads. For remote workers, context must also travel via message headers/payloads and be reconstructed at the consumer.

### 6.2. Reading metrics alongside actual progress

Track these metric groups (exact names depend on Micrometer, Spring Boot Actuator, Spring Batch, and your monitoring stack):

- Job/step success and failure rates, durations, and retry/rollback counts.
- Read/write throughput by job/step/partition; chunk commits over time, not just cumulative totals at a single instant.
- Live workers and active workers, thread pool active/queue/rejected tasks.
- CPU, heap, GC pauses, memory limits, DB pool active/pending connections, query latency.
- For brokers: consumer count, backlog depth, oldest message age, redelivery/DLQ rates, and reply latency.

For example: if backlog grows while consumer count is 0 and worker logs show no incoming messages, investigate worker deployment, connectivity, or subscriptions first. If consumers are receiving messages yet `ROLLBACK_COUNT` keeps climbing on the same business key, inspect bad data and retry policies.

Avoid rigid alerts like "5 minutes without a commit = dead worker" across all jobs: large partitions, long transactions, or slow API calls can naturally space commits apart. Thresholds should reflect normal processing times, SLAs, chunk sizes, and step types. If you need liveness checks independent of commits, emit dedicated heartbeats or progress metrics.

## 7. Illustrative Scenario: A Partition Fails Mid-Run

Suppose an order-import job splits into 16 partitions; the manager reports 14 partitions `COMPLETED`, one `FAILED`, and one still `STARTED`. The operations team sees the job has not finished.

**Step 1 — Verify metadata:** query by `JOB_EXECUTION_ID`; `workerStep:partition2` shows `STEP_EXECUTION_ID=890`, `EXIT_CODE=FAILED`, and elevated `ROLLBACK_COUNT`. Do not assume the remaining `STARTED` partition is dead.

**Step 2 — Locate correlated logs:** logs from `batch-worker-7` show `stepExecutionId=890` with a DB connection acquisition timeout exception. Simultaneously inspect active connections hitting the pool ceiling, concurrent partitions, and slow queries.

**Step 3 — Assess impact:** reconcile committed records against outputs; determine whether the last chunk may be re-executed. If the writer calls external systems outside the transaction, verify idempotency by business key.

**Step 4 — Remediate:** reduce concurrency or tune pool sizes and timeouts within DB capacity; monitor running workers/partitions to prevent concurrent processing of the same slice. Once the root cause is resolved, execute a restart following the job's configuration and runbook, then confirm rollbacks do not recur.

If logs instead show a `NullPointerException` consistently occurring on the same record, adding workers or increasing pool size will not fix it. Fix the logic or bad input data, then evaluate retry/skip policies against business rules.

## 8. Common Traps When Concluding a Worker Failed

| Observation | Hasty conclusion to avoid | Follow-up check |
| --- | --- | --- |
| `StepExecution` stays `STARTED` for a long time | "The worker is definitely dead" | Is the process/thread alive? Long chunk, DB lock, network wait, or retries? |
| Pod reports `Running` | "The worker is processing fine" | Work intake logs, throughput metrics, pools, thread dumps, broker state |
| `FAILED` on manager | "The manager itself has a bug" | Worker partition failure, communication timeout, missing consumer, source exception |
| `readCount` increases, `writeCount` is low | "The writer is broken" | Valid filtering, processor returns null, skips, or uncommitted chunk? |
| Same message processed multiple times | "Two workers intentionally duplicated work" | Broker redelivery after timeout/crash, ack handling, retries, idempotency |
| Adding workers lowers throughput | "We need to scale out even more" | DB pool, locks, partition skew, I/O, CPU/GC, retry storms |

**A worker error does not always mean immediate final job failure.** Depending on retry settings, timeouts, `PartitionHandler`, the broker, and stop policies, the manager may still wait or receive delayed replies. Capture the exact execution ID and true state before acting.

## 9. Safe Recovery After Identifying the Failure

A prerequisite before any restart is knowing what the job has already committed and whether any old worker is still executing.

1. **Preserve evidence:** execution IDs, the initial exception, container logs prior to restart, start/stall timestamps, commit and rollback counts.
2. **Prevent unintended concurrent execution:** confirm the failed worker has stopped or been isolated; especially critical for remote partitioning where messages may be redelivered.
3. **Fix the root cause:** bad data, application bug, timeout/pool configuration, memory limits, broker connectivity, or downstream service issues.
4. **Evaluate replayability:** committed chunks are handled by restart semantics/checkpoints; actions like sending emails, calling APIs, or writing to non-transactional systems might not roll back with the DB transaction. Use unique constraints, upserts/idempotency keys, or proper deduplication.
5. **Restart via Spring Batch APIs/operations:** Spring Batch typically creates a new `JobExecution` under the same `JobInstance` when restarting a failed, restartable job. Avoid accidentally starting a new job instance by changing identifying parameters when the goal is simply resuming previous work.
6. **Verify outcomes:** failed steps/partitions make progress on rerun, the job reaches the expected terminal status, output counts and consistency match criteria, and retry/rollback loops or DLQ counts do not spike.

For a `STARTED` status left behind after a crash, Spring Batch may reject a restart because it still treats that execution as running. Verify all related workers have stopped and follow a system-supported recovery procedure; **do not manually update `BATCH_*_EXECUTION.STATUS`** without a governed metadata recovery process.

When failures come from skippable data records, apply skip/retry only if business rules allow it and within explicit limits. When financial, order, or reconciliation data is affected, prioritize correctness and auditability over forcing the job to `COMPLETED` at all costs.

## 10. On-Call Operations Checklist

Before closing or handing off an incident, on-call operators can fill out this short table:

| Question | Required evidence |
| --- | --- |
| Which run is affected? | `jobName`, `jobExecutionId`, timestamp, environment |
| Where is the failure? | `stepExecutionId`, `stepName`, partition/worker ID; scaling model |
| What is the batch status? | `STATUS`, `EXIT_CODE`, `EXIT_MESSAGE`, counts, and timestamps |
| What happened in worker runtime? | Pod/process state, restart/exit reason, correlated logs |
| Is work still progressing? | Throughput, commits, queue age/lag, heartbeat metric (if available) |
| Is the root cause proven? | Root exception plus supporting metrics/events; avoid guessing |
| Is there risk of duplicate or lost data? | Committed chunks, non-transactional side effects, deduplication keys |
| Has recovery succeeded? | New job/step finishes cleanly, output numbers reconcile, alerts clear |

**Self-check exercise:** if `workerStep:partition8` remains `STARTED` with `LAST_UPDATED` unchanged for 20 minutes while the pod is `Running`, what additional evidence do you need? At minimum: recent logs for that partition, thread state or consumer status, typical chunk duration, actual throughput, DB/broker latency, and whether the worker is retrying. Only by combining this evidence can you tell whether the worker is dead, deadlocked, throttled, or executing a valid long chunk.

The core skill of **inspecting failing workers** is linking `JobRepository → step/partition → worker runtime → logs/metrics → committed data`. That chain of evidence lets you resolve bottlenecks in scaled Spring Batch systems while preserving restartability and data consistency.

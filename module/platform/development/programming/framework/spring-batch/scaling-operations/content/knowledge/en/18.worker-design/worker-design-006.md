# Worker Timeouts and Heartbeats

## 1. Context: A Worker May Be Alive While Work Has Stalled

In the **Worker Design** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we build workers capable of handling large data workloads through partitioning, remote chunking, and suitable distributed models. When a manager dispatches work to multiple workers, a critical operational question arises: **when can you safely conclude that a worker is dead, stuck, or no longer authorized to process a work unit?**

Imagine a job processing 16 partitions. Fifteen partitions finish, yet the worker handling the last partition sends no result for ten minutes. There are at least four possibilities:

1. The worker died from a JVM crash or container termination.
2. The worker is still alive, waiting indefinitely on HTTP/JDBC or stuck in a deadlock.
3. The worker committed its data and finished the step, but the reply to the manager was lost.
4. The worker has not even started because the request is still sitting in a broker queue or waiting in an executor queue.

If you rely solely on a timer to mark the step `FAILED` and re-dispatch the work, the system can **let two workers write to the same partition concurrently**, causing duplicates or corrupting checkpoints. Therefore, worker design must distinguish **timeouts**, **heartbeats**, **business progress**, and **`StepExecution` status**.

Lesson objectives:

- Distinguish **liveness** heartbeats, **progress** signals, completion, and ownership/leases.
- Design layered timeouts covering I/O, transactions, step processing, request/reply, and SLA monitoring.
- Understand why `JobRepository.LAST_UPDATED` is not a reliable heartbeat for every worker.
- Place heartbeat stores/channels separately, protecting Spring Batch metadata from arbitrary concurrent updates.
- Design safe replay conditions that avoid *zombie workers* and *split-brain* problems.
- Implement a Spring Batch 5.x example using `StepExecutionListener` and a scheduler for heartbeats.
- Compare local partitioning, remote partitioning, remote chunking, and remote steps.
- Measure bottlenecks and test disconnects, crashes, replays, and restarts in multi-worker environments.

> **Key principle:** **A heartbeat is only an observable signal, never absolute proof that a worker still holds write authority or has completed work.** Missing heartbeats can stem from network glitches or GC pauses; receiving heartbeats still does not prove the worker is making progress or committing data.

## 2. Four Concepts That Must Be Separated

| Concept | Question Answered | Typical Observable Data | What Cannot Be Inferred |
| --- | --- | --- | --- |
| **Liveness / heartbeat** | Did the process or worker send a recent signal? | `lastSeenAt`, `workerId`, ping timestamp | That the running job is making forward progress |
| **Progress** | Is the work advancing toward completion? | `readCount`, `writeCount`, `commitCount`, processed business key count | That the worker can finish all side effects |
| **Completion** | Has `StepExecution` reached a terminal state? | `BatchStatus`, `ExitStatus`, `END_TIME` | That target data has zero gaps or duplicates |
| **Ownership / lease** | Which worker is currently **permitted** to execute the slice? | `ownerId`, lease expiry, generation/fencing token | That holding a lease automatically blocks a writer that doesn't check the token |

For example, a worker might keep sending pings every 5 seconds while blocked on an HTTP API call for 10 minutes. It **has liveness**, yet **has zero progress**. Conversely, a worker may finish writing and crash right before sending its reply: liveness vanishes, yet **completion and committed data may already exist**.

### 2.1. Observational State Table

| Heartbeat | Progress | Step Metadata | Initial Interpretation | Initial Action |
| --- | --- | --- | --- | --- |
| Fresh | Rising steadily | `STARTED` | Appears healthy | Monitor normally |
| Fresh | Stalled for long | `STARTED` | Likely stuck on I/O, lock, or huge chunk | Inspect latencies, thread dumps, DB locks |
| Stale | Recently increased | `STARTED` | Heartbeat pipeline may be failing or delayed | Cross-check worker/monitor; do not replay immediately |
| Stale | Stalled | `STARTED` | Suspected crash or lost contact | Inspect process, broker, repository, and lease |
| Stale | No longer rising | `COMPLETED` | Worker finished; no longer pinging | Verify outputs/replies; do not blindly replay |
| Fresh | Stalled | `FAILED` | Monitor and Batch state out of sync, or worker runs another attempt | Inspect attempt/owner tokens and timestamp sources |
| No heartbeat | No progress | No running `StepExecution` yet | Request may still be queued | Inspect queue depth, worker availability, and dispatch |

**This is a diagnostic table, not an automatic restart decision table.** Final actions must combine multiple signals and follow system concurrency policies.

## 3. Do Not Equate Heartbeats with JobRepository.LAST_UPDATED

Spring Batch persists metadata in `JobRepository`. A `StepExecution` tracks `START_TIME`, `END_TIME`, `LAST_UPDATED`, `STATUS`, and counters. These fields help monitor progress, yet **`LAST_UPDATED` is not a fixed-interval heartbeat**.

In a chunk-oriented step, state updates occur at framework-managed boundaries, typically tied to chunk checkpoints/commits and step lifecycle transitions. If a chunk calls an API for 90 seconds, unchanged metadata for 90 seconds **does not automatically mean the JVM died**. When a worker blocks before finishing a chunk, the repository may still report `STARTED`.

Risks of turning metadata into a heartbeat:

- A background thread calling `JobRepository.update(stepExecution)` while the chunk thread updates **the same `StepExecution`** can trigger `VERSION` contention or inconsistent state.
- Repeatedly updating `ExecutionContext` just to write timestamps inflates metadata DB load and complicates checkpoints.
- If heartbeats share a transaction with a long-running chunk, updates may be delayed or rolled back.
- If operators overwrite `BATCH_STEP_EXECUTION.STATUS` via SQL on timeout while the worker is alive, the worker may keep writing business data and updating the repository afterward.

**Recommendation:** Use `JobRepository` as the source of truth for **Batch lifecycle and checkpoints**, and place periodic liveness heartbeats in a **separate channel or table** whenever the system genuinely needs them. Heartbeat data serves monitoring/leasing only—never as a replacement for `StepExecution`.

```mermaid
flowchart TD
    W["Worker processing partition"] -->|"chunk/commit/lifecycle"| JR[("JobRepository<br/>StepExecution + ExecutionContext")]
    W -->|"heartbeat every H seconds"| HB[("Dedicated heartbeat store")]
    W -->|"business write"| DB[("Business DB / file / API")]
    JR --> MON["Supervisor / monitor"]
    HB --> MON
    DB --> MON
    MON --> A{"Which signals are trustworthy?"}
    A -->|"Health, progress, and completion clear"| OK["Continue / complete"]
    A -->|"Missing a signal"| INVEST["Investigate / controlled stop"]
```

## 4. Timeout Types Must Be Explicitly Defined

The single word “timeout” can carry very different meanings:

| Timeout | Applies To | On Expiration | Stops Worker Immediately? |
| --- | --- | --- | --- |
| Connect timeout | Establishing HTTP/TCP connection | Client may throw connection error | No |
| Read/response timeout | Single wait for response data | Client may throw I/O error | Not guaranteed to end the step |
| Connection pool acquisition timeout | Borrowing from JDBC/HTTP pool | Throws pool timeout error | No |
| Query/statement timeout | Single JDBC query | Driver/DB may cancel SQL statement | Depends on driver and DB |
| Transaction timeout | Chunk transaction | Manager/resource may mark rollback-only | Does not auto-undo HTTP side effects |
| Heartbeat freshness timeout | Window without received pings | Supervisor marks **suspect** | **No** |
| Lease expiration | Work unit ownership | Old owner is expired under lease protocol | **Cannot kill old worker** |
| Request/reply timeout | Waiting on messaging reply | Caller/manager stops waiting | **No** |
| Worker SLA deadline | Total duration for one partition | Alerts / recommends stop / escalates | **Not by default** |
| Executor shutdown timeout | Waiting for tasks on JVM shutdown | Shutdown wait expires | Not a per-partition timeout |

In local `TaskExecutorPartitionHandler`, there is no universal deadline where `gridSize(8)` stops workers after eight seconds. `ThreadPoolTaskExecutor.setAwaitTerminationSeconds` governs **shutdown**, not per-partition execution deadlines.

In remote partitioning or remote chunking, a manager/broker timeout **also does not prove the remote worker stopped**. The manager must reconcile execution state and target-side effects.

### 4.1. Illustrative Scenario

A job uses chunk size 100; each item makes an HTTP call with a 4-second read timeout. If all 100 items wait nearly 4 seconds, **a single chunk can run very long**, even before retries, DB commits, and queueing. Thus you cannot extrapolate “4-second HTTP timeout” into “a partition always finishes in 4 seconds.”

If a partition holds 50,000 items, the worker SLA must reflect data volume, baseline throughput, P95/P99 latency, retry budget, and business needs. Never assign a flat timeout across all partitions without accounting for partition size and skew.

## 5. Recommended Heartbeat Architecture

A simple yet operable design includes:

1. **Heartbeat sender** running in the worker JVM, decoupled from read/process/write blocking when appropriate.
2. **Heartbeat transport/store** with bounded timeouts, recording timestamps **at the receiver** (e.g., a dedicated table or telemetry backend).
3. **Supervisor** evaluating freshness, progress, `StepExecution` status, and broker/worker metrics.
4. **Ownership coordination** if partitions can be reassigned automatically: requires leases/claims and a mechanism to block old workers from writing—not heartbeats alone.
5. **JobRepository** continuing to manage Batch state/checkpoints via framework APIs.

```mermaid
sequenceDiagram
    participant M as Manager / supervisor
    participant B as Broker
    participant W as Worker
    participant H as Heartbeat store
    participant JR as JobRepository
    M->>B: Dispatch partition P
    B->>W: Worker receives request
    W->>H: Register(stepExecutionId, ownerToken)
    W->>JR: Worker step STARTED
    loop Every H seconds while processing
        W->>H: Heartbeat with token
        H-->>W: ACK / status
        W->>JR: Checkpoint on chunk commit
    end
    W->>JR: COMPLETED or FAILED
    W->>H: Mark finished with token
    W-->>M: Result per Batch protocol
    M->>H: Reconcile latest heartbeat
    M->>JR: Reconcile StepExecution
```

This diagram shows **logical responsibilities**. Exact ordering between heartbeat registration and `StepExecution.STARTED` depends on listeners, brokers, and handlers. In production, operations must sit inside an explicit ownership protocol whenever duplicate requests can occur.

### 5.1. Fields to Include in a Heartbeat

| Field | Meaning | Usage |
| --- | --- | --- |
| `jobExecutionId` | Identifies job execution | Join with Batch metadata |
| `stepExecutionId` | Identifies step/partition execution | Keyed per execution attempt |
| `partitionKey` | Logical data scope | Reconcile across restarts |
| `workerId` | Executing process/container | Track node and local failures |
| `attemptToken` | Identifies one ownership/attempt | Prevent stale messages from overwriting newer state |
| `receivedAt` | Timestamp recorded by heartbeat store | Measure freshness while avoiding clock-skew issues |
| `state` | Monitor state (`RUNNING` / `FINISHED` / `SUSPECT`...) | Never replaces `BatchStatus` |
| `lastProgress` (optional) | Commit count, item count, or business key | Detect live but stalled workers |

Never send the full `ExecutionContext` on every heartbeat: it may hold sensitive data, be large, serialize poorly, and inflate network/DB load. **Never put credentials, access tokens, or PII** into heartbeats or logs.

### 5.2. Choosing Interval and Timeout

Let:

- `H` = target interval between heartbeats, e.g. 5 seconds.
- `D` = staleness threshold after which the monitor flags suspect, e.g. 30 seconds.
- `L_p` = P99 latency of the heartbeat path (send, queue, store).
- `G` = tolerance margin for GC pauses, scheduling jitter, and network blips.

A design rule of thumb is picking `D` large enough to span multiple missed intervals and brief disruptions rather than setting `D = H`. For instance, `H=5s` and `D=30s` are **benchmark starting values**, not mandatory standards. If the JVM routinely suffers 40-second GC pauses, that setting will trigger false positives.

\[
\text{suspect if } t_{\text{now,store}}-t_{\text{lastSeen,store}} > D
\]

Both timestamps should be computed on the same receiver clock (e.g., DB `CURRENT_TIMESTAMP`) or monitoring system; avoid subtracting wall-clock timestamps across two hosts with uncontrolled clock skew. For durations measured inside one process, a monotonic clock is more suitable than wall-clock time.

**Suspect is an alert, not a replay command.** Reassigning ownership requires a separate protocol that accounts for a worker that has not truly stopped.

## 6. Example Dedicated Heartbeat Table Avoiding Background StepExecution Updates

An illustrative PostgreSQL design:

```sql
CREATE TABLE batch_worker_heartbeat (
    step_execution_id BIGINT PRIMARY KEY,
    job_execution_id  BIGINT NOT NULL,
    partition_key     VARCHAR(128) NOT NULL,
    worker_id         VARCHAR(128) NOT NULL,
    attempt_token     VARCHAR(64) NOT NULL,
    state             VARCHAR(24) NOT NULL,
    received_at       TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_worker_heartbeat_received
    ON batch_worker_heartbeat(state, received_at);
```

This is a **recommended application table**, not a standard Spring Batch schema table. Never alter `BATCH_STEP_EXECUTION` to tack on arbitrary heartbeat columns.

### 6.1. Registering Ownership for a StepExecution

```sql
INSERT INTO batch_worker_heartbeat (
    step_execution_id,
    job_execution_id,
    partition_key,
    worker_id,
    attempt_token,
    state,
    received_at
)
VALUES (
    :stepId, :jobId, :partitionKey, :workerId,
    :attemptToken, 'RUNNING', CURRENT_TIMESTAMP
)
ON CONFLICT (step_execution_id) DO NOTHING;
```

The application **must check the inserted row count**. If 0, a record already exists for that `stepExecutionId`: do not claim ownership and proceed blindly. You need an explicit reclaim/recovery protocol, especially when messages redeliver.

### 6.2. Renewing Heartbeat with Owner Validation

```sql
UPDATE batch_worker_heartbeat
SET received_at = CURRENT_TIMESTAMP
WHERE step_execution_id = :stepId
  AND attempt_token = :attemptToken
  AND worker_id = :workerId
  AND state = 'RUNNING';
```

If the updated row count is 0, the caller no longer matches the owner/state or the row is missing. **Never ignore this silently**: the worker must observe the loss and transition cleanly to cooperative ownership-loss handling rather than continuing to write after revocation.

### 6.3. Marking Finished and Querying Suspect Workers

```sql
UPDATE batch_worker_heartbeat
SET state = 'FINISHED',
    received_at = CURRENT_TIMESTAMP
WHERE step_execution_id = :stepId
  AND attempt_token = :attemptToken
  AND state = 'RUNNING';
```

```sql
-- PostgreSQL: for observation/alerting only.
SELECT
    step_execution_id, job_execution_id, partition_key,
    worker_id, state, received_at
FROM batch_worker_heartbeat
WHERE state = 'RUNNING'
  AND received_at < CURRENT_TIMESTAMP - INTERVAL '30 seconds';
```

This query returns workers **lacking a fresh heartbeat**—it does not prove they are dead. Cross-check `JobRepository`, process status, broker deliveries, and the business DB.

### 6.4. A Heartbeat Table Alone Does Not Create a Safe Distributed Lock

A random `attemptToken` differentiates owners and blocks certain stale heartbeats. However, an old worker can **still write to the business DB** after losing ownership, even if its heartbeat row can no longer be updated.

For true **fencing** during automatic reassignment:

1. The coordinator issues a **monotonically increasing generation/fencing token** on each ownership grant.
2. A new worker is admitted only after acquiring ownership via an atomic protocol.
3. Every conflicting write path to critical resources must **verify the latest generation** or enforce an equivalent old-owner block.
4. An old writer carrying a smaller generation must be rejected at the **write target**, even if its thread hasn't stopped.
5. Whenever external side effects cannot be fenced, never rely on automatic failover being safe: use idempotency/compensation and operational runbooks.

**A UUID token is not a monotonically increasing fencing generation.** The SQL above supports liveness monitoring and execution ownership tracking; by itself it is not a complete production lease/fencing protocol.

## 7. Spring Batch 5.x: Emitting Heartbeats via StepExecutionListener

One way to attach heartbeats to a worker chunk step is using a `StepExecutionListener` to start and cancel a scheduled task. Use a **shared** `ThreadPoolTaskScheduler` rather than spawning a new thread per partition. Abstract ping delivery behind an interface for easier testing and transport swapping.

### 7.1. Heartbeat Sink Contract

```java
public interface WorkerHeartbeatSink {
    // Claim/register must reject when stepExecutionId
    // already has another owner, never "overwrite" by default.
    void register(long jobExecutionId, long stepExecutionId,
                  String workerId, String attemptToken);

    // Touch heartbeat with owner token.
    // May throw on disconnect or lost ownership.
    void heartbeat(long stepExecutionId, String workerId,
                   String attemptToken);

    void finished(long stepExecutionId, String workerId,
                  String attemptToken);
}
```

In practice, implement `WorkerHeartbeatSink` in a separate service using short transactions independent of the business transaction. `register/heartbeat/finished` can execute SQL like Section 6, checking **rows affected**. If using `@Transactional(REQUIRES_NEW)`, invoke across a Spring proxy/separate service so propagation actually takes effect.

### 7.2. Shared Scheduler and StepExecution-Keyed Listener State

```java
import java.time.Duration;
import java.util.Map;
import java.util.UUID;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ScheduledFuture;

import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.context.annotation.Bean;
import org.springframework.scheduling.concurrent.ThreadPoolTaskScheduler;

@Bean
ThreadPoolTaskScheduler workerHeartbeatScheduler() {
    ThreadPoolTaskScheduler scheduler = new ThreadPoolTaskScheduler();
    scheduler.setPoolSize(2);
    scheduler.setThreadNamePrefix("batch-heartbeat-");
    scheduler.setRemoveOnCancelPolicy(true);
    scheduler.initialize();
    return scheduler;
}

@Bean
StepExecutionListener workerHeartbeatListener(
        ThreadPoolTaskScheduler scheduler,
        WorkerHeartbeatSink sink) {

    // Listener bean may be shared across multiple worker StepExecutions.
    Map<Long, ScheduledFuture<?>> scheduled =
        new ConcurrentHashMap<>();
    Map<Long, String> ownerTokens = new ConcurrentHashMap<>();
    String workerId = UUID.randomUUID().toString(); // one JVM instance

    return new StepExecutionListener() {
        @Override
        public void beforeStep(StepExecution stepExecution) {
            long jobId = stepExecution.getJobExecution().getId();
            long stepId = stepExecution.getId();
            String token = UUID.randomUUID().toString();

            // This is liveness registration and must execute atomically inside sink.
            sink.register(jobId, stepId, workerId, token);
            ownerTokens.put(stepId, token);

            ScheduledFuture<?> task = scheduler.scheduleAtFixedRate(
                () -> {
                    try {
                        sink.heartbeat(stepId, workerId, token);
                    } catch (RuntimeException ex) {
                        // Production: log/emit metrics, classify transient
                        // vs lost ownership; do not mutate StepExecution
                        // directly from the scheduler thread.
                    }
                },
                Duration.ofSeconds(5)
            );
            scheduled.put(stepId, task);
        }

        @Override
        public ExitStatus afterStep(StepExecution stepExecution) {
            long stepId = stepExecution.getId();
            ScheduledFuture<?> task = scheduled.remove(stepId);
            if (task != null) {
                task.cancel(false);
            }
            String token = ownerTokens.remove(stepId);
            if (token != null) {
                sink.finished(stepId, workerId, token);
            }
            return null; // preserve the worker step's ExitStatus
        }
    };
}
```

### 7.3. Attaching the Listener to the Worker Step

```java
@Bean
Step invoiceWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> reader,
        ItemProcessor<Invoice, ProcessedInvoice> processor,
        ItemWriter<ProcessedInvoice> writer,
        StepExecutionListener workerHeartbeatListener) {

    return new StepBuilder("invoiceWorker", jobRepository)
        .<Invoice, ProcessedInvoice>chunk(100, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .listener(workerHeartbeatListener)
        .build();
}
```

`Invoice`, `ProcessedInvoice`, and the reader/processor/writer beans are **illustrative domain types**; your project must define and configure its own. Under partitioning, each worker `StepExecution` runs the listener, while concurrent maps isolate scheduled tasks by `stepExecutionId`.

### 7.4. Important Limitations of This Example

This code **illustrates liveness monitoring**, not a complete automatic failover solution:

- If the JVM is killed via `SIGKILL`, `afterStep()` never runs. Supervisors must detect stale heartbeats rather than assuming `FINISHED` is always sent.
- If scheduler threads block or the heartbeat store loses connectivity, heartbeats lag even while the worker is healthy.
- If a heartbeat fails because **ownership was lost**, merely logging is **unsafe**. Production code must signal lease loss to the worker so it stops writing at controlled boundaries, backed by target-side fencing where needed.
- `task.cancel(false)` cancels future scheduled executions as the scheduler permits; it does not abort an in-flight heartbeat or business transaction.
- A listener shared across multiple workers requires thread-safe state like the maps above. Never store `currentStepExecution` in a singleton instance field across partitions.
- Registration and scheduling must handle partial failure: if `scheduleAtFixedRate` throws after `register`, clean up/reconcile the registered row and fail the worker cleanly.
- `sink.finished` can fail due to DB/network issues; define clear exception and cleanup policies so it does not mask the business `ExitStatus`.

To guard against duplicate processing, add ownership checks **before chunks** or **before external writes**, paired with target fencing. A background heartbeat listener alone **does not** create a data safety barrier.

## 8. Combining Heartbeats and Progress to Detect Hung Workers

A worker running a chunk-oriented step can keep pinging while its `ItemProcessor` hangs on an HTTP call. If monitors check only `receivedAt`, the job can stall indefinitely without alerting.

Design a two-layer check:

1. **Liveness deadline:** no heartbeat received from the expected `workerId`/`attemptToken` within the freshness window.
2. **Progress deadline:** no chunk commit, business count growth, or valid forward progress within the partition's SLA.

```mermaid
flowchart TD
    MON["Supervisor check"] --> A{"Heartbeat still fresh?"}
    A -->|"Yes"| P{"Progress advancing per SLA?"}
    P -->|"Yes"| GOOD["HEALTHY"]
    P -->|"No"| STUCK["STALLED: check HTTP/DB/locks"]
    A -->|"No"| S{"StepExecution finished?"}
    S -->|"COMPLETED/FAILED"| DONE["Stop liveness tracking<br/>handle business outcome"]
    S -->|"STARTED/UNKNOWN"| SUS["SUSPECT: verify process,<br/>network, GC, broker, and ownership"]
    STUCK --> INVEST["Observe / controlled stop"]
    SUS --> INVEST
```

### 8.1. Progress Signals

- `BATCH_STEP_EXECUTION.READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, and `LAST_UPDATED`.
- Custom application metrics emitted in `ChunkListener`/`StepExecutionListener`.
- Durable business keys persisted to the target table, watermarks, or verified checkpoints.
- Per-chunk durations, HTTP wait times, pending connection-pool requests, and DB lock waits.

**Progress counts are not heartbeats.** A valid chunk can take 1–2 minutes; `COMMIT_COUNT` does not increment until the commit boundary. Conversely, rising `READ_COUNT` does not guarantee the writer committed all items.

### 8.2. Distinguishing a Stuck Worker from a Queued Partition

In local partitioning, `gridSize=16` with a 4-thread pool leaves 12 partitions queued on the executor. In remote partitioning, requests may still sit in the broker. Never start a liveness timer for a partition **before a worker actually claims/starts it**.

Suggested monitor state machine:

```text
CREATED / QUEUED
    -> DISPATCHED
    -> CLAIMED (start heartbeat tracking)
    -> RUNNING
    -> COMPLETED / FAILED / STOPPED
    or SUSPECT -> INVESTIGATING
```

This is an **application-defined monitoring state machine**, not the standard Spring Batch `BatchStatus` enum. Record dispatch, claim/start, and last-heartbeat timestamps separately so queue delay is never mistaken for a worker timeout.

## 9. When Heartbeats Stop: Resolve Zombie Workers Before Replaying

A *zombie worker* is a worker that **is still running or able to write** after the manager/coordinator concluded it lost ownership.

### 9.1. Split-Brain Scenario

```mermaid
sequenceDiagram
    participant M as Manager / coordinator
    participant A as Worker A
    participant S as Heartbeat / lease store
    participant B as Worker B
    participant DB as Target database
    M->>A: Assign partition P
    A->>S: Heartbeat P
    Note over A,S: Network between A and store partitions
    A-xS: Heartbeat fails to send
    M->>S: Reads stale lastSeen
    M->>B: Reassign partition P
    A->>DB: Writes P (old worker still alive)
    B->>DB: Writes P (new worker)
    Note over DB: Risk of duplicates / conflicts
```

Checking `lastSeen` alone and re-dispatching the request can put two writers on the same slice. This can happen even when both JVMs have plenty of CPU and healthy DB connections, simply because the network path to the heartbeat store failed.

### 9.2. Safer Ownership Design

A safer approach:

1. Worker receives a request carrying `partitionKey`, `jobExecutionId`, and `stepExecutionId`.
2. Worker acquires an **atomic claim/lease** from a reliable coordinator/store, returning an owner and generation.
3. Worker periodically renews the lease and checks the renewal result.
4. Upon losing the lease, the worker **stops initiating new side effects**. If already blocked in I/O, account for the possibility that it may still complete late.
5. Coordinator reassigns work only under protocol rules that advance the fencing generation.
6. Target resources or write layers validate the generation to reject stale owners, or enforce equivalent guards.
7. Late arriving outcomes are checked against attempt/owner before publishing completion.

**If external systems cannot enforce fencing**, rely on idempotency keys, unique business constraints, outboxes, reconciliation, or manual handoff after confirming the old owner stopped. Never advertise “automatic exactly-once failover” purely because heartbeats exist.

### 9.3. Never Manually Force FAILED in JobRepository

`JobRepository` may still show `STARTED` if a worker hung or died before updating. Never arbitrarily run:

```sql
-- ANTI-PATTERN: DO NOT DO THIS while the worker might still be running.
UPDATE BATCH_STEP_EXECUTION
SET STATUS = 'FAILED'
WHERE STEP_EXECUTION_ID = :stepId;
```

Direct metadata edits break `VERSION` consistency, checkpoints, and framework lifecycle invariants. Use supported recovery APIs/procedures and verify both the old worker and target business data before restarting.

## 10. JobOperator.stop() Is a Request, Not a Thread-Kill Command

When stopping a job:

```java
import org.springframework.batch.core.launch.JobOperator;

// jobExecutionId is the ID of the running JobExecution.
// This is a stop request, not an ACK that workers have stopped.
jobOperator.stop(jobExecutionId);
```

`JobOperator.stop(...)` requests a cooperative stop via Spring Batch mechanics. Workers check stop flags at framework boundaries; a blocking HTTP/JDBC call may not return immediately. `Thread.interrupt()` and `Future.cancel(true)` are also cooperative: drivers and HTTP clients do not always abort in-flight operations.

After issuing a stop request:

- Monitor the actual status of `JobExecution` and every worker `StepExecution`.
- Verify whether worker threads, processes, or containers are still running.
- Reconcile committed transactions and business keys at the target.
- Confirm no old worker is still performing conflicting writes before transferring ownership.
- Preserve resumability/checkpoints and duplicate-request protection.

If you only need an alert when an SLA is exceeded, **you do not always need automatic stop or replay**. Automating recovery actions requires technical guarantees proven under real failure testing.

## 11. Heartbeats Across Spring Batch Scaling Models

| Model | Unit of Execution | Useful Heartbeat Placement | Timeout Caveats |
| --- | --- | --- | --- |
| Local partitioning (`TaskExecutorPartitionHandler`) | Worker `StepExecution` in same JVM | Thread/executor metrics; per-partition heartbeat if needed | Shared JVM; I/O-blocked workers may ignore interrupts |
| Remote partitioning | Worker `StepExecution` across JVMs | Per-worker/step-attempt heartbeat + broker & repository | Lost reply/worker crash/lease expiry does not imply TX rollback |
| Remote chunking | Manager reads & sends **ChunkRequest**; workers consume chunks | Worker consumer/JVM heartbeat + request progress/in-flight counts | No per-chunk `StepExecution` by default; needs correlation & idempotency |
| Remote step (Spring Batch 6.x) | Whole-step execution delegated to a worker | Worker step-attempt heartbeat + shared repository | One remote step doesn't auto-split into N partitions; monitors step, not chunks |
| Multi-threaded chunk step | Multiple chunk threads in one `StepExecution` | Thread/queue metrics, step-level progress | `@StepScope` does not give each chunk thread an independent heartbeat target |

### 11.1. Local Partitioning: Leverage Built-In Signals

For in-JVM workers, start by observing `ThreadPoolTaskExecutor`: active threads, queue depth, thread dumps, and `StepExecution` durations. Dedicated heartbeats help enforce per-partition SLAs, yet **do not replace JDBC/HTTP timeouts** and cannot kill a thread holding a lock.

With just four workers, writing a heartbeat row every 5 seconds per partition may be unnecessary overhead; depending on risk tolerance, JVM and `JobRepository` metrics often suffice for manual monitoring.

### 11.2. Remote Partitioning: Heartbeat per Execution/Attempt

Workers receive requests carrying execution/partition IDs, run the step, update the repository, and return results via `PartitionHandler`. A queue ACK **does not prove** the worker finished the step.

Heartbeats should carry `stepExecutionId` plus `attemptToken` to filter out delayed signals from old owners. The manager must verify `StepExecution`, reply latency, broker redelivery, and target state before replaying.

### 11.3. Remote Chunking: No StepExecution per Chunk

The manager holds the reader and dispatches `ChunkRequest`s via a message writer. Multiple workers process chunks concurrently for the same manager step. A worker consumer heartbeat shows the node is healthy enough to receive messages; **it does not tell you whether chunk 42 committed**.

Track:

- Chunks sent, currently in flight, and acknowledged via `ChunkResponse`.
- Correlation IDs/chunk IDs, delayed replies, and duplicate replies.
- Broker redeliveries, DLQs, and queue message age.
- Worker liveness and worker handler durations.
- Idempotent business writers for chunks that committed yet lost their reply.

### 11.4. RemoteStep and Version Compatibility

`RemoteStep` is an API introduced in **Spring Batch 6.0** to delegate an entire step execution; it does not exist in 5.x releases. On Spring Batch 5.2, distinguish **remote partitioning/remote chunking** from the 6.x `RemoteStep` class. Heartbeats fit any general worker architecture, provided you verify the exact APIs of your target version.

## 12. I/O-Layer Timeouts Remain Mandatory Even with Heartbeats

A worker can ping steadily while wedged on an HTTP request lacking a timeout. Heartbeat monitoring alone misses this completely.

### 12.1. Configuring HTTP Timeouts in Spring Framework 6.1+

```java
import org.springframework.context.annotation.Bean;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

@Bean
RestClient riskClient() {
    SimpleClientHttpRequestFactory requestFactory =
        new SimpleClientHttpRequestFactory();
    requestFactory.setConnectTimeout(2_000); // 2 seconds
    requestFactory.setReadTimeout(5_000);    // 5 seconds

    return RestClient.builder()
        .baseUrl("https://risk.example.internal")
        .requestFactory(requestFactory)
        .build();
}
```

The endpoint above is illustrative. Production clients also need authentication, connection pooling, quotas/rate limits, tracing, and overall request deadlines where supported. Read timeout does not equal a deadline for **an entire retry chain or chunk**.

### 12.2. JDBC and Transactions

For databases, distinguish:

- **Pool acquisition timeout:** waiting to borrow a connection.
- **Connect/socket timeout:** network/driver stall.
- **Statement/query timeout:** single SQL execution time.
- **Lock timeout:** waiting on row/table locks.
- **Transaction timeout:** total transaction time budget.

A worker blocked on a DB lock while still sending heartbeats is not making progress. Measure pending connections, lock waits, transaction durations, statement timeouts, and rollbacks before increasing concurrency.

### 12.3. Bounded Retries

Spring Batch 5.x chunk step example:

```java
new StepBuilder("scoreWorker", jobRepository)
    .<Invoice, ScoredInvoice>chunk(100, transactionManager)
    .reader(reader)
    .processor(processor)
    .writer(writer)
    .faultTolerant()
    .retry(org.springframework.web.client.ResourceAccessException.class)
    .retryLimit(3)
    .build();
```

This is a configuration snippet omitting reader/processor/writer beans. Never retry all exceptions endlessly; separate transient failures from validation, authorization, and already-applied side effects. If each retry fires another non-idempotent HTTP `POST`, heartbeats will do nothing to prevent duplicate mutations.

## 13. JobRepository, Heartbeat Store, and Target DB Have Separate Transaction Boundaries

Suppose a worker executes:

1. Write target data.
2. Commit transaction.
3. Send heartbeat.
4. Reply to manager.

If the worker dies after step 2 and before step 3, **the data already exists yet the monitor misses the final ping**. If the coordinator immediately re-dispatches the work, data may be written a second time.

Conversely, a heartbeat can succeed right before the writer throws. The monitor sees a fresh ping while the step is actually `FAILED`.

**Never build a naive rule like “heartbeat timestamp newer than commit timestamp means success.”** `JobRepository`, the heartbeat store, the broker, and the business DB rarely share a single ACID transaction.

| Scenario | Metadata | Heartbeat | Business Data | Consequence |
| --- | --- | --- | --- | --- |
| Worker processing chunk | `STARTED`, checkpoint not yet updated | Fresh | Chunk not yet committed | Normal |
| Worker stuck on HTTP | `STARTED`, commits stalled | Fresh if scheduler runs | No progress | Alert: progress stalled |
| Worker dies right after commit | Checkpoint may or may not have updated, depending on TX | Becomes stale | Data may be committed | Reconcile before replay |
| Network to heartbeat store fails | Worker may still update `JobRepository` | Stale | Worker still writing | Do not assume worker died |
| Worker loses lease yet keeps running | May still show `STARTED` | Stale/rejected | May keep writing without fencing | Zombie writer risk |
| Job is `COMPLETED` | Terminal outcome recorded | Stops pinging | Verify business outcome | Not a liveness failure |

### 13.1. Accurate Checkpoints Do Not Prevent Out-of-Transaction Side-Effect Duplicates

`ItemStream.update(ExecutionContext)` and `JobRepository` track reader/writer progress. Metadata updates usually align with chunk commits under the configured transaction setup. However, HTTP `POST`s, message publishes, and file writes do not necessarily join the JDBC transaction. A retry or restart can re-invoke external calls.

Solutions:

- Use stable unique business keys or idempotency keys.
- Use a transactional outbox when publishing events alongside DB writes.
- Keep partition keys and boundaries stable for the same `JobInstance`.
- Reconcile business keys and source watermarks after restarts.
- Never treat heartbeats as a checkpoint substitute for `ItemStream`.

## 14. Queries and Dashboards for Diagnostics

### 14.1. Inspecting StepExecution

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
    START_TIME,
    END_TIME,
    LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY START_TIME, STEP_EXECUTION_ID;
```

Under partitioning, worker steps typically appear as `invoiceWorker:partition0`. The manager has its own `StepExecution` and may aggregate worker counters. **Never sum the manager's counts with all workers' counts** to compute unique business items.

### 14.2. Joining Metadata and Heartbeats

Illustrative PostgreSQL operational query:

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS AS batch_status,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    hb.worker_id,
    hb.state AS heartbeat_state,
    hb.received_at,
    CURRENT_TIMESTAMP - hb.received_at AS heartbeat_age
FROM BATCH_STEP_EXECUTION se
LEFT JOIN batch_worker_heartbeat hb
    ON hb.step_execution_id = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = ?
ORDER BY se.STEP_EXECUTION_ID;
```

This query is for observation; never rely on a single `READ COMMITTED` read to make competing failover decisions. If multiple coordinators can reassign work, use an atomic claim/fencing mechanism.

### 14.3. Metrics to Monitor

| Group | Metric | Purpose |
| --- | --- | --- |
| Heartbeat | Age p50/p95/p99, missed beats, sink errors | Detect monitor/network disruptions |
| Worker health | CPU, heap, GC pauses, thread counts, container restarts | Separate failing JVMs from slow requests |
| Step progress | Commit/read/write counts, chunk duration, step age | Detect stalled steps |
| Broker | Request backlog, oldest message age, DLQ, redeliveries | Separate queued work from dead workers |
| DB pool | Active/pending connections, timeouts | Detect workers starved for connections |
| Database | Lock waits, slow queries, transaction commit times | Pinpoint real processing bottlenecks |
| Ownership | Failed renewals, duplicate claims, stale-token write rejections | Detect split-brain/fencing triggers |
| Data integrity | Missing/duplicate business keys, checksums | Verify retry/restart correctness |

When the heartbeat store is a shared component, it can itself become a bottleneck. For instance, 10,000 workers pinging every 5 seconds generate **2,000 heartbeats/sec** on average before retries. Size batch/partition-level monitoring, telemetry budgets, and store capacity accordingly.

## 15. Choosing a Heartbeat Interval at Realistic Scale

Suppose `N` active workers each emit a heartbeat every `H` seconds. Average write rate is approximately:

\[
R_{\text{heartbeat}} \approx \frac{N}{H}.
\]

For 1,200 workers with `H=10s`, the heartbeat store handles around **120 writes per second** (excluding bursts, retries, and cleanup). If all workers ping in lockstep on the exact same second, the store can experience **bursts** far above the mean. Adding slight jitter spreads write load without hurting detection deadlines.

| Active Workers | Heartbeat Interval | Illustrative Average Load | Tradeoff |
| ---: | ---: | ---: | --- |
| 50 | 5 sec | 10 pings/s | Fast detection, low load |
| 500 | 5 sec | 100 pings/s | Monitor sink latency |
| 2,000 | 10 sec | 200 pings/s | Fewer writes, slower detection |
| 10,000 | 5 sec | 2,000 pings/s | Requires scalable monitor/store design |

This is a rough estimate excluding retries, batched writes, replication, or unclaimed workers. Choose intervals based on detection needs and infrastructure cost—not a “one-size-fits-all” constant.

### 15.1. SLAs for Varying Partition Sizes

A 10,000-item partition legitimately runs longer than a 100-item partition. Instead of a single `maxStepDuration=60s`, consider:

- `maxQueueAge`: from dispatch time to claim time.
- `maxNoProgressDuration`: since the last commit/progress event (tolerating long chunks).
- `maxTotalDuration`: scaled by data volume and workload class.
- `heartbeatStaleAfter`: tied to dedicated liveness infrastructure.
- `maxReplyWait`: when using request/reply protocols.

Each deadline serves a **different diagnostic role**. If all of them fire a generic “worker timeout” without capturing cause, operators cannot tell whether to scale consumers, fix HTTP clients, or inspect the database.

## 16. Runbook When a Worker Is Suspected of Timing Out

1. **Identify the work unit:** `JobInstance`, `JobExecutionId`, `StepExecutionId`, partition name, attempt/owner token, and executing node.
2. **Distinguish queued vs. started:** inspect dispatch/claim timestamps, executor queues, or broker queues.
3. **Check liveness:** heartbeat age, sink errors, network health, JVM/container status, and GC pauses.
4. **Check progress:** `READ_COUNT`/`WRITE_COUNT`/`COMMIT_COUNT`, chunk durations, HTTP/JDBC metrics, and business outputs.
5. **Determine current transaction state:** is the worker reading, processing, writing, committing, or deadlocked? Use thread dumps, DB lock waits, traces, and logs.
6. **Minimize duplicate risk:** never re-dispatch the partition immediately on stale heartbeat alone; check in-flight requests and old owners.
7. **Controlled stop if needed:** use supported stop mechanisms and monitor until the step/process truly halts; remember interrupts do not guarantee aborting blocking I/O.
8. **Transfer ownership carefully:** only after claim/lease/fencing protocols or verification confirms the old worker can no longer cause side effects.
9. **Recover via Spring Batch:** use stable metadata/checkpoints and identifying job parameters; never manually edit `VERSION`/`STATUS`.
10. **Reconcile data:** ensure zero missing or duplicate business keys and publish only after all partitions validate.
11. **Post-incident review:** tune I/O timeouts, pools, retries, heartbeat deadlines, queue-age limits, and alerts using observed telemetry.

A solid runbook defines who is authorized to stop/restart jobs, when auto-retry is permitted, when to halt for investigation, and how to prove *business-level exactly-once* against target data.

## 17. Common Design Mistakes

| Misconception | Risk | Correct Approach |
| --- | --- | --- |
| “`LAST_UPDATED` is Spring Batch's 5-second heartbeat.” | Declares worker dead while a chunk is still running | Use a dedicated heartbeat if periodic liveness is needed |
| “Receiving heartbeats means data is progressing.” | Worker stuck on HTTP still pings | Pair liveness with progress/commit metrics |
| “No ping for 30 seconds proves the worker is dead.” | False positives from GC/network/slow store | Mark suspect and verify before acting |
| “Manager timeout cancels the remote worker.” | Worker may keep writing to the DB | Cooperative cancellation and target fencing |
| “A UUID owner token alone stops zombie writers.” | Old writer isn't blocked at the target | Enforce monotonic generation/fencing at the target resource |
| “Updating `StepExecution` every 5 seconds is simplest.” | `VERSION` contention with chunk thread, corrupted checkpoints | Use a separate heartbeat store |
| “`@StepScope` gives every thread its own writer.” | Multiple chunk threads in one `StepExecution` still share beans | Design for thread safety or partition cleanly |
| “Having `JobRepository` removes the need for idempotency.” | Out-of-transaction side effects can repeat | Unique keys, outbox, and reconciliation |
| “Broker ACK means the worker committed.” | Transport ACK differs from business commit | Verify via `StepExecution`/replies and actual target data |
| “Just add more workers to stop timeouts.” | Overwhelms DB/APIs even further | Profile bottlenecks and bound concurrency |
| “`afterStep()` always runs, even on `kill -9`.” | No cleanup on sudden process termination | Use lease expiry and supervisor monitoring |
| “The heartbeat store never fails.” | Monitor raises false alarms or goes blind | Monitor store health and define fail-safe policies |
| “A `COMPLETED` worker stopping pings is a failure.” | Workers stop pinging when finished | Read Batch status alongside lifecycle |

## 18. Practice Lab: Detecting a Live Yet Stalled Worker

**Problem statement:** A job processes 1.6 million transactions across eight remote partitions. Four workers run across two JVMs, reading a database and calling an HTTP API. The broker can redeliver requests, and occasional API calls take 90 seconds. The system must alert on dead workers, detect stalled progress, restart without duplicate writes, and prevent concurrent execution of the same partition.

Steps:

1. **Split data:** build a `Partitioner` creating eight non-overlapping ID ranges with stable names and consistent identifying job parameters on restart.
2. **Isolate health:** create the `batch_worker_heartbeat` table as in Section 6 without modifying `BATCH_STEP_EXECUTION`.
3. **Attach listener:** use `StepExecutionListener` + `ThreadPoolTaskScheduler`. Configure a 5-second heartbeat interval and 30-second stale warning, tuning to real latencies.
4. **Monitor progress:** emit per-partition commit count and chunk duration metrics. Distinguish a worker pinging steadily without commits from one losing both pings and progress.
5. **Simulate slow HTTP:** delay one item's API call to 90 seconds. Verify the monitor **does not declare death** simply because `LAST_UPDATED` stayed unchanged.
6. **Simulate heartbeat store outage:** block worker connectivity to the heartbeat table for 40 seconds while keeping the business JDBC path open. Observe false positives and how the app distinguishes store outage from worker crash.
7. **Simulate process crash:** kill one worker JVM after a chunk commits. Verify `afterStep()` is not relied upon as the sole cleanup path; the supervisor spots the stale ping and reconciles metadata.
8. **Test redelivery:** intentionally redeliver the same `StepExecutionRequest` to another worker. Enforce atomic claims so two owners cannot accept the same attempt, and verify fencing requirements when the old owner is still alive.
9. **Test lost reply:** let the worker commit yet drop its response to the manager. Reconcile `JobRepository` and business keys before deciding to replay.
10. **Restart:** only after confirming the old worker stopped or is fenced, restart the same `JobInstance`; completed partitions follow restart policy without producing duplicates.
11. **Tune:** test worker concurrency at 2, 4, and 8; measure throughput, HTTP P99, pending DB connections, queue age, missed heartbeats, and duplicate write errors.
12. **Write runbook:** differentiate `QUEUED`, `HEALTHY`, `STALLED`, `SUSPECT`, and `COMPLETED`, along with safe actions for each state.

### Self-Check Questions

1. How do heartbeats, progress, and `BatchStatus` differ?
2. Why is `BATCH_STEP_EXECUTION.LAST_UPDATED` not a fixed-interval heartbeat?
3. Why must a `StepExecutionListener` shared across partitions manage state in a thread-safe manner?
4. If a worker keeps pinging steadily yet commits zero chunks for ten minutes, what should you inspect?
5. When heartbeats go stale, why shouldn't you immediately declare the worker dead and reassign the partition?
6. How does a random `attemptToken` differ from a monotonically increasing fencing generation?
7. Why shouldn't a background thread update the same `StepExecution` concurrently with the chunk thread?
8. In remote chunking, does a consumer heartbeat prove `ChunkRequest #42` committed?
9. If the heartbeat store and business DB use independent transactions, what risk remains after a crash?
10. When should you use `JobOperator.stop`, and why must you wait to verify the worker actually terminated?
11. Why must heartbeat thresholds account for P99 network/GC delays instead of equaling the send interval?
12. What tests are mandatory before enabling automatic failover in production?

## 19. Official References

- [Spring Batch Reference — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch Reference — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch Reference — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch Reference — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Framework Reference — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html).
- [Spring Integration Reference — Messaging Endpoints](https://docs.spring.io/spring-integration/reference/endpoint.html).

**Remember:** Worker timeouts and heartbeats are a problem of **observability, coordination, and data safety**, not merely counting seconds. Heartbeats signal liveness, progress shows work advancing, and `JobRepository` manages Spring Batch lifecycles and checkpoints. Missing heartbeats do not prove a worker stopped; active heartbeats do not prove data committed. When scaling from local to remote workers, combine I/O timeouts, leases/fencing or verified stop procedures, checkpointed retry/restart, and idempotency to keep *zombie workers* from double-processing partitions.

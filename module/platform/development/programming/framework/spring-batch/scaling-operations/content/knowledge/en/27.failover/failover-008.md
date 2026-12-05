# Reassigning Unfinished Work in Distributed Spring Batch

A batch job processing 24 million records across 12 workers may be running smoothly when two workers hit `OOMKilled` or lose broker connectivity. The question is not only **"who takes over the dead worker's tasks?"**, but also: which data already committed, which hasn't run, is the old worker guaranteed to have stopped writing, and on reassignment could an invoice be credited twice? If the manager re-dispatches all 12 partitions, data risks duplicate processing. If it relies solely on messages currently sitting in the queue, partitions that were never sent risk being forgotten.

The lesson **"Reassigning Unfinished Work"** belongs to the **Failover** chapter of module `SPRING_BATCH_SCALING_OPERATIONS`. It focuses on **transferring processing ownership of missing work units** when scaling Spring Batch via multi-threaded steps, parallel steps, local/remote partitioning, and remote chunking. The goal is understanding `JobRepository` metadata, distinguishing retry from restart and redelivery, preserving thread safety/idempotency, sizing worker capacity before re-dispatching work, and running a verification runbook.

Examples use **Spring Batch 5.2.x**, Java 17+, PostgreSQL, and RabbitMQ/JMS-style brokers. Outbox tables, leases, fencing, and orchestration algorithms here are **custom application designs**, not default Spring Batch features activated simply by adding the Integration dependency. Numbers, schemas, and illustrative pseudocode must be verified in a real environment.

## 1. What Does "Reassign" Mean, and How Does It Differ from Restart?

**Reassigning** transfers **processing ownership of a work unit lacking a valid terminal outcome** from an old worker/attempt to another worker/attempt. Implementation depends on architecture:

- In **remote partitioning**, the unit is a partition `StepExecution`, with a partition name, data bounds, `ExecutionContext` checkpoint, and status in `JobRepository`. A Spring Batch job restart creates **appropriate executions for partitions needing rerun**, rather than arbitrarily "borrowing" a still-running `StepExecutionId`.
- In **remote chunking**, the transport unit is a `ChunkRequest`; the manager reads and packs chunks, while workers process and return `ChunkResponse`s. Redelivery can route **the same chunk** to another consumer, without creating a corresponding child partition `StepExecution`.
- In **local partitioning**, a scheduler/`TaskExecutor` schedules partitions onto other threads; if the whole JVM dies, recovery relies on restart metadata rather than "moving" a live thread object to a new JVM.

Frequently conflated concepts:

| Concept | Effect | What Must Be Preserved |
| --- | --- | --- |
| **Retry item/chunk** | Retries failures inside the same step context per policy | Do not multiply side effects |
| **Broker redelivery** | Re-delivers an unACKed or NACKed message | Message may already have caused a business commit |
| **Restart `JobInstance`** | Creates a new `JobExecution` for a logical job when state permits | Identifying parameters, context/checkpoint |
| **Reassign partition** | Another worker takes over the partition needing continuation | Stable partition identity, ownership/fencing |
| **Rebalance throughput** | Adjusts distribution when workers have uneven load | Never alter partition bounds arbitrarily mid-restart |
| **Start a new job** | Different `JobInstance`, usually different input/run | Never treat as a resume unless business reconciles it |

**The ultimate goal** is not exactly-once message delivery; most transports follow at-least-once delivery. The goal is **every valid record reaches a final outcome, zero work is lost, and zero business side effects are applied twice**.

## 2. What State Is the Work Unit Currently In?

Before handing work to a new worker, classify it using **multiple sources of evidence**:

| Logical State | Example Evidence | Safe to Reassign Immediately? |
| --- | --- | --- |
| `NOT_CREATED` | No partition metadata exists | Do not fabricate without snapshot/partition plan |
| `PREPARED_NOT_SENT` | `StepExecution`/outbox exists, no publish confirm | Requires manager dispatch/recovery; don't assume broker received it |
| `QUEUED` | Ready message sits in broker | Let eligible consumer pick up; avoid needless duplicate publishes |
| `IN_FLIGHT` | Unacked delivery, worker holds valid heartbeat/lease | **No** concurrent worker run while current owner stays valid |
| `UNKNOWN` | Lost heartbeat/reply, ambiguous broker confirm | Reconcile and fence before deciding |
| `COMMITTED_NO_ACK` | Business output committed, reply/ACK never arrived | May redeliver, so worker must be idempotent |
| `FAILED_RESTARTABLE` | Step/job failed validly, checkpoint intact | Restart through framework after resolving ownership |
| `COMPLETED` | Metadata validly finished and business output matches | **Do not** rerun by default |
| `QUARANTINED` | Poison payload / broken checkpoint / unreconciled | Hold for manual remediation; no infinite retries |

These labels are **conceptual coordination states**, not built-in `BatchStatus` values. Never insert `UNKNOWN` or `QUEUED` into `BATCH_STEP_EXECUTION.STATUS`; if persistence is needed, use a dedicated application dispatch/incident store.

## 3. Four Invariants Required Before Any Reassignment

1. **Invariant identity:** exact `JobInstance`, snapshot, and partition/chunk business operations are known.
2. **Resolved ownership:** the old worker stopped, or the write layer enforces **fencing** so the old worker can no longer cause side effects.
3. **Valid checkpoints:** already-committed work is identified, and reader/writer restart cleanly without overlapping or skipping data.
4. **Safe replay:** duplicate messages/attempts cannot double business outcomes; if the target lacks idempotency, use reconciliation/compensation.

If any invariant is missing, the state should be **SUSPECT/INVESTIGATING**, not "immediately run it on another worker." Safe reassignment combines **metadata accuracy, transport state, and business outcomes**—never a single health-check flag.

## 4. Diagram of Coordinating Layers

```mermaid
flowchart LR
    subgraph M["Manager / failover coordinator"]
        P["Partition plan + restart decision"] --> H["Partition handler / dispatcher"]
        R["Reconciler + owner detector"] --> P
    end
    H --> Q[("Request broker queue")]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    W1 --> DB[("Business DB / external effect")]
    W2 --> DB
    W1 --> JR[("Shared JobRepository")]
    W2 --> JR
    JR --> R
    DB --> R
    Q --> R
    R --> L[("Optional lease / outbox")]
```

**Three separate truths**:

- `JobRepository` tracks batch state (`JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`), yet isn't sure requests entered the broker.
- The broker tracks deliveries, ACKs, redeliveries, and queue depth, yet isn't sure business transactions committed.
- The business store or external API tracks final effects, yet may not record ACKs/replies to the manager.

No automatic distributed transaction spans all three. **A reconciler** cross-checks all three rather than trusting just one source.

## 5. Sample Scenario: 12 Partitions, One Worker Lost

Suppose an invoice load job for snapshot `S2026-11-26` has 12 non-overlapping partitions with max worker concurrency of 4:

```text
JobInstance:      invoiceImport(batchDate=2026-11-26, snapshot=S2026-11-26)
JobExecution:     2401
Manager step:     invoiceImport.manager
Worker step:      invoiceImport.worker
Partition names:  partition00..partition11

partition00  COMPLETED  (worker-A)
partition01  COMPLETED  (worker-B)
partition02  COMPLETED  (worker-C)
partition03  STARTED    (worker-D just vanished)
partition04  STARTED    (worker-E still running)
partition05  STARTED    (worker-D just vanished)
partition06  FAILED     (worker-B logged valid exception)
partition07  QUEUED     (app dispatch state; not a BatchStatus)
partition08..11 no worker has executed yet
```

**Never reassign with a rule like "partition03 and 05 are `STARTED`, immediately hand them to worker-C."** `STARTED` can linger after an ungraceful worker death, or `worker-D` might still be alive while the manager lost connectivity. Verify processes/leases, committed chunks, `JobRepository` state, and restartability first.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker D
    participant B as Standby worker
    participant JR as JobRepository
    participant DB as Business DB
    M->>JR: Create 12 partition executions
    M->>Q: Dispatch partition03,05...
    Q->>A: Deliver 03,05 per concurrency
    A->>DB: Commit several chunks
    Note over A: JVM crash or disconnect
    M->>JR: Sees unfinished statuses
    M->>M: Verify ownership + checkpoints
    Note over B: Held back while old owner unclear
    M->>Q: Valid re-dispatch / restart
    Q->>B: New worker receives missing work
    B->>DB: Commit remaining work / idempotent replay
```

This is a logical timeline; it does not claim Spring Batch performs all "verify ownership" steps automatically with only `@EnableBatchProcessing`.

## 6. Why "Queue Depth" Cannot Serve as the Remaining Work List

A request missing from a broker queue may have:

1. Been received by a worker and sit `unacked`.
2. Been ACKed while side effects or replies sit in another layer.
3. Been finished by a worker whose reply got lost.
4. Never entered the broker despite `StepExecution` existing.
5. Landed in a DLQ or retry queue.
6. Been misconsumed by another manager's reply/correlation listener.

Conversely, a message sitting in the queue might belong to an **older** `JobExecution` already stopped or superseded. Thus reassignment needs **stable IDs and reconciliation**, not just ready-message counts.

## 7. `JobInstance`, `JobExecution`, and `StepExecution`: Identity Must Stay Accurate

In Spring Batch:

- **`JobInstance`** is identified by job name and **identifying `JobParameters`**.
- **`JobExecution`** is an attempt of an instance; restarting the right instance creates a new job execution.
- **`StepExecution`** is a step attempt inside a job execution, carrying its execution context/checkpoint and `BatchStatus`.

```text
invoiceImport(batchDate=2026-11-26, snapshot=S42) = JobInstance X
  JobExecution 2401 = FAILED or STOPPED after valid recovery
    invoiceImport.worker:partition00 = COMPLETED
    invoiceImport.worker:partition03 = FAILED / incomplete

  JobExecution 2402 = restart attempt of JobInstance X
    partition00 does not rerun by default
    partition03 recovers from metadata / restart state
```

Never add `run.id=System.currentTimeMillis()` as a new identifying parameter merely to "continue" an old job: that creates a **brand-new `JobInstance`**, potentially restarting the entire input from scratch. If you genuinely want a fresh run or full repartition, that is a **separate business decision** requiring deduplication and audit.

## 8. How Does Spring Batch 5.2 Support Restarting Failed Partitions?

Spring Batch partitioning uses:

- `PartitionStep`: coordinating manager step.
- `Partitioner`: produces `partitionName -> ExecutionContext` map when splitting work.
- `StepExecutionSplitter`: rebuilds `StepExecution`s for partitions that need to run.
- `PartitionHandler`: executes/dispatches step executions to workers.
- `StepExecutionAggregator`: aggregates statuses and results.

Per the `StepExecutionSplitter.split(...)` contract, on **restart** it reconstructs state from the failed execution and **returns only executions requiring restart**; `gridSize` on restart is a hint that may be ignored. Already `COMPLETED` partitions normally **do not rerun**. However, `allowStartIfComplete(true)`, custom splitter/partitioner logic, or changing `JobInstance` can alter behavior, so know your exact contract.

### 8.1. Local Partitioning Configuration to Understand the SPI

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;

@Bean
Step managerStep(
        JobRepository repository,
        @Qualifier("invoicePartitioner") Partitioner partitioner,
        @Qualifier("invoiceWorkerStep") Step workerStep,
        @Qualifier("partitionExecutor") TaskExecutor executor) {
    return new StepBuilder("invoice.manager", repository)
            .partitioner("invoice.worker", partitioner)
            .step(workerStep)
            .gridSize(12)
            .taskExecutor(executor)
            .build();
}
```

This is **local partitioning illustrating the Spring Batch 5.x API**, not a remote setup. For remote partitioning, use `RemotePartitioningManagerStepBuilder`, request/reply channels, broker adapters, and a separate worker step. The code assumes the referenced beans exist and the worker step name matches runtime configuration.

### 8.2. On Restart, Never Change Partition Count or Ranges

Suppose a job initially splits into 12 PK-range partitions. If restarting the same `JobInstance` causes the partitioner to generate 24 different ranges, partition names and `ExecutionContext`s no longer align with prior checkpoints. **Keep partition names, bounds, and snapshots stable** across the logical lifecycle; to reshard or reprocess, build a separate reconciled workflow.

## 9. Remote Partitioning: What Does `StepExecutionRequest` Contain?

In Spring Batch Integration 5.2, the manager can send:

```java
import org.springframework.batch.integration.partition.StepExecutionRequest;

StepExecutionRequest request =
        new StepExecutionRequest(
                "invoice.worker",   // worker Step bean name
                2401L,              // jobExecutionId for this request
                2418L               // stepExecutionId for one partition
        );
```

`StepExecutionRequest` does not carry all partition records; the worker's `StepExecutionRequestHandler` uses `JobExplorer`/`StepLocator` to look up the `StepExecution` and `ExecutionContext` prepared by the manager. The manager must never fabricate a `stepExecutionId` on broker timeout, because those IDs belong to `JobRepository`.

**An old request and a restart attempt differ:** once the manager restarts the `JobInstance`, valid `JobExecutionId` and `StepExecutionId` values may differ from the old attempt. An old message redelivered after the new attempt begins **must never** write the same business key twice. Filter messages by execution IDs, owner epoch, and business operation key.

### 9.1. Workers Do Not "Self-Claim" a New `JobExecution` from an Old Request

`StepExecutionRequestHandler.handle(...)` executes a request for an existing identity. It is not an API meaning "create a restart `JobExecution` with new partitions." Restarts belong to the manager/job orchestration and `JobRepository`, which must verify execution validity before dispatching.

Having **competing consumers** on the request queue means Worker A dying lets the broker redeliver an unacked message to Worker B. Yet that is **transport redelivery**—it proves neither that execution metadata is valid to rerun nor that side effects are safe.

## 10. Configuring the Remote Partition Manager and the Role of Polling

Spring Batch 5.2.x example choosing **repository polling** instead of reply aggregation:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;

@Bean
Step invoiceRemoteManager(
        JobRepository repository,
        JobExplorer explorer,
        @Qualifier("invoicePartitioner") Partitioner partitioner,
        @Qualifier("partitionRequests") MessageChannel requests) {

    return new RemotePartitioningManagerStepBuilder(
            "invoice.manager", repository)
            .partitioner("invoice.worker", partitioner)
            .gridSize(12)
            .outputChannel(requests)
            .jobExplorer(explorer)
            .pollInterval(5_000L)
            .timeout(1_800_000L)
            .build();
}
```

This is a **method inside a `@Configuration` class**, omitting broker adapters, worker step, transaction/data source beans, and job wiring, so it is **not a standalone program**. `gridSize(12)` hints partition count and does **not** imply 12 worker instances. `pollInterval` and `timeout` are in milliseconds; `timeout` here bounds `JobRepository` polling while awaiting worker completion—it **does not confirm requests were sent or directly orchestrate reassignment**.

If choosing **reply aggregation** via `inputChannel` instead of polling, handle routing/correlation and pending aggregator state carefully. Missing a timely reply **does not mean** the worker didn't commit.

### 10.1. What Does Repository Polling Solve?

- Observes child `StepExecution` outcomes persisted in `JobRepository` even if replies get lost.
- Aggregates results from true partition states while the manager lives, provided workers update metadata properly.
- Supports metadata-based restarts via the framework splitter.

Yet polling **does not automatically resend missing requests after a mid-dispatch crash**. If the manager saves metadata and dies before publishing, the repository holds partitions while the broker lacks requests. You need `JobInstance`/manager-step recovery or supplemental dispatch audit/outbox/reconciliation.

## 11. Restarting a `JobInstance` When a Worker Dies

The right procedure **does not** begin by editing `BATCH_STEP_EXECUTION`. It begins by verifying:

1. Old manager and old workers can no longer run/write the same partition (fencing or confirmed stop).
2. `JobExecution` sits in a **restartable** framework state (`FAILED`/`STOPPED`), not an unhandled orphan `STARTED`.
3. `JobInstance` remains restartable; step start-limits and `allowStartIfComplete` are understood.
4. `ExecutionContext`/checkpoints remain valid; dataset snapshots and partition names haven't changed.
5. Writers, outboxes, and APIs have idempotency to survive post-commit/pre-ACK replays.

Once verified:

```java
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.launch.JobOperator;

public final class ControlledBatchRestart {

    private final JobExplorer explorer;
    private final JobOperator operator;

    public ControlledBatchRestart(
            JobExplorer explorer, JobOperator operator) {
        this.explorer = explorer;
        this.operator = operator;
    }

    public long restartAfterFencingAndReconciliation(
            long previousExecutionId) throws Exception {

        // Supplemental guard only; does not replace orchestrator-level
        // process/owner and side-effect preconditions.
        JobExecution previous =
                explorer.getJobExecution(previousExecutionId);
        if (previous == null) {
            throw new IllegalArgumentException("Unknown execution");
        }
        BatchStatus status = previous.getStatus();
        if (status != BatchStatus.FAILED
                && status != BatchStatus.STOPPED) {
            throw new IllegalStateException(
                    "Not restartable from status: " + status);
        }

        return operator.restart(previousExecutionId);
    }
}
```

This method only illustrates **a read-only guard + API restart**; it performs neither fencing nor business-state verification. The framework may still reject restarts if the job is non-restartable, metadata is inconsistent, or the `JobInstance` already completed.

### 11.1. Orphan `STARTED` `JobExecution` After `kill -9`

Spring Batch 5.2 documents cases where an abrupt process death leaves the repository unnotified, keeping the execution `STARTED`. Deciding between `FAILED` (to restart) or `ABANDONED` (to stop permanently) is an **operational/business decision** requiring proof that no active process remains and restart data is valid. Never run `UPDATE BATCH_JOB_EXECUTION SET STATUS='FAILED'` inside application code as a default recovery mechanism.

If your organization maintains a post-crash metadata runbook, require authorization checks, backups/audits, coordinated job/step/context validation, and concurrency locks; this is **controlled exceptional intervention**, not something to automate off a single heartbeat timeout.

## 12. Reassigning via Broker: ACK and Redelivery Do Not Equal Safe Rerun

Suppose the broker delivers a request to Worker A with manual ACK post-completion:

```mermaid
sequenceDiagram
    participant Q as Broker
    participant A as Worker A
    participant DB as Business DB
    participant B as Worker B
    Q->>A: Deliver request R (unacked)
    A->>DB: Commit output R
    Note over A: JVM dies before ACK
    Q-->>Q: Detects closed channel/connection
    Q->>B: Redeliver request R
    B->>DB: Replay with idempotency key
    DB-->>B: No duplicate business outcome
    B->>Q: ACK post-processing per contract
```

In RabbitMQ, when a consumer/channel closes while a message is unACKed, the broker can requeue for redelivery. **Ordering** of DB commit, reply publish, and ACK depends on adapters and transaction policies—never assume every Spring Integration listener follows the exact sequence in the diagram without verifying configuration.

| Ack Strategy | Consequence on Worker Death | Trade-Off |
| --- | --- | --- |
| ACK **before** business commit | Can lose work if crash occurs post-ACK | Low latency, high work-loss risk without another store |
| ACK **after** commit | Can redeliver already-committed requests | At-least-once; requires idempotency |
| NACK/requeue every exception | Work gets reassigned | Risks poison-message loops |
| Reject + DLQ after retry budget | Prevents permanently blocking main queue | Requires quarantine/repair/replay workflow |

**Publisher confirms** only notify the producer that the broker accepted the publish per config; they never prove consumers processed it or the business DB committed. **Consumer ACKs** confirm delivery only—they do not replace `JobRepository` checkpoints or idempotency.

### 12.1. Reassignment Without Manager "Picking a Worker Name" Using a Work Queue

Under competing consumers, idle workers pull the next request from the queue. The broker can automatically redeliver unacked requests upon connection loss. Still, the manager must **avoid launching overlapping `JobExecution`s**, and workers must guard against duplicate/stale requests.

If a topology uses worker-specific queues or instance-bound RPC reply-to channels, moving work to Worker B may require **application-driven rerouting/re-dispatch**. Never assume shared work-queue semantics apply to every messaging topology.

## 13. Crash Between Saving Metadata and Publishing Requests

Common sequence:

```text
T0: manager creates StepExecution + ExecutionContext for partition07
T1: JobRepository commits metadata for partition07
T2: manager calls publish for partition07 request
T3: manager crashes or network times out before receiving broker confirm
```

At T3, two possibilities exist:

- **Request never entered broker:** work is lost without restart/re-dispatch.
- **Request entered broker:** republishing creates **duplicate deliveries**.

No default shared transaction spans `JobRepository` and the broker, so **`STARTED`/`UNKNOWN` alone cannot tell** whether the request published. One solution relies on **restarting the `JobInstance`** when preconditions hold alongside business idempotency; when tighter dispatch recovery is required, add an **outbox + reconciliation**.

### 13.1. Outbox Is a Custom Extension, Not Built Into Spring Batch

```mermaid
flowchart LR
    A["Valid partition metadata"] --> O[("Dispatch outbox")]
    O --> P["Publisher / claim lease"]
    P --> Q[("Broker requests")]
    Q --> W["Worker"]
    W --> JR[("JobRepository")]
    W --> DB[("Business output")]
    P -. "Confirmed publish" .-> O
    JR --> C["Reconciler"]
    DB --> C
    O --> C
```

**Transaction boundaries matter:** Spring Batch does not write an outbox row in the same transaction when `Partitioner` creates `StepExecution`s. To make metadata + outbox atomic, build a custom transactional mechanism or reconcile gaps explicitly. Never create an outbox table and merely claim requests can never be lost.

PostgreSQL example:

```sql
CREATE TABLE partition_dispatch_outbox (
    dispatch_id         UUID PRIMARY KEY,
    job_execution_id    BIGINT NOT NULL,
    step_execution_id   BIGINT NOT NULL,
    worker_step_name    VARCHAR(150) NOT NULL,
    dispatch_state      VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    publisher_generation BIGINT NOT NULL DEFAULT 0,
    next_attempt_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    publish_attempts    INTEGER NOT NULL DEFAULT 0,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at             TIMESTAMPTZ,
    UNIQUE (job_execution_id, step_execution_id)
);
```

Under contract, `dispatch_state='SENT'` means only that the broker confirmed the publish—**not** that the worker completed. If a crash happens after broker confirm and before updating `SENT`, the publisher may republish the same logical dispatch key. Workers must handle duplicates safely.

### 13.2. Outbox Lifecycle

```text
PENDING
  -> CLAIMED(ownerId, generation, leaseUntil)
  -> SENT (broker confirm, valid route)
  -> OBSERVED_COMPLETED (only if supplemented by reconciliation)

CLAIMED -> PENDING on backoff retry / expired lease
CLAIMED -> QUARANTINED when payload/schema cannot auto-recover
```

This is an **application lifecycle**, not Spring Batch `BatchStatus` values. If a publisher lease expires, another publisher can retry; fencing stops the old publisher from updating outbox status, yet cannot recall messages already sent onto the wire. Brokers can deliver duplicates, so workers must stay idempotent.

## 14. Worker Timeout Does Not Mean Worker Death

A worker failing to reply may be experiencing:

1. Genuine JVM death (`OOMKilled`, `SIGKILL`).
2. Live worker paused by GC or CPU throttling.
3. Threads waiting on locks, DB connections, or HTTP responses.
4. Broker/reply network outage while DB transactions keep committing.
5. Manager missing replies due to routing/correlation bugs.
6. Live worker whose process/health endpoint fails to answer due to thread starvation.

If the manager reruns the partition after a 60-second timeout while the old worker sits inside a 90-second transaction, **two workers can mutate the same data concurrently**. A failover detector should emit `SUSPECT` first, issuing reassignment only once ownership is resolved.

| Signal | What It Shows | What It Cannot Prove |
| --- | --- | --- |
| Pod/JVM `Running` | OS hasn't recorded process death | That business threads make progress |
| Broker heartbeat alive | Socket still exchanges frames | That worker commits validly |
| `StepExecution.STARTED` | Metadata hasn't reached terminal state | That process still runs |
| `lastProgressAt` unchanged | No new checkpoint/progress | That worker is dead |
| Lease expired | Old worker lost **app-level** authority if fenced | That old worker stopped sending side effects |
| `ChunkResponse` missing | Manager hasn't logged reply | That writer didn't commit |

**Separate liveness from progress.** A worker can still emit heartbeats while blocked on a DB lock. Conversely, a legitimate long-running chunk may commit nothing for minutes. Use workload-tail p99/p99.9 thresholds rather than one static constant for every partition.

## 15. Leases and Fencing to Transfer Authority Without Overlapping Writes

A **lease** is a durably persisted time-bounded processing right. A **fencing token** is a monotonically increasing version issued upon each ownership change; the business write layer checks the token to reject stale owners. Adding `leaseUntil` to a table without enforcing it at write time **is insufficient**.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lease database
    participant B as Worker B
    participant DB as Business database
    A->>L: Claim P07, generation=4
    L-->>A: Owner A, lease valid
    Note over A: Network loss or pause
    B->>L: Post-lease expiry, claim generation=5
    L-->>B: Owner B
    A->>DB: Write with token 4
    DB-->>A: Fencing rejects stale token
    B->>DB: Write with token 5
    DB-->>B: Valid commit
```

Lease tables are **custom extensions**. Spring Batch does not automatically consult an application-defined `fencing_generation` when running `StepExecutionRequestHandler`.

### 15.1. Schema for Single Logical Partition Ownership

```sql
CREATE TABLE partition_ownership (
    job_instance_key VARCHAR(180) NOT NULL,
    partition_key    VARCHAR(100) NOT NULL,
    owner_id         VARCHAR(150),
    generation       BIGINT NOT NULL DEFAULT 0,
    lease_until      TIMESTAMPTZ,
    last_seen_at     TIMESTAMPTZ,
    last_progress_at TIMESTAMPTZ,
    PRIMARY KEY (job_instance_key, partition_key)
);
```

`job_instance_key` is a stable identity bound to the business snapshot/`JobInstance`; never use `partition00` alone since it recurs across dates and jobs. This key must match the scope across which the application prevents concurrent writes, even when `JobExecutionId` changes across restarts.

### 15.2. Claiming/Reassigning When a Lease Expires

Assuming the row was initialized:

```sql
UPDATE partition_ownership
   SET owner_id = :newOwnerId,
       generation = generation + 1,
       lease_until = clock_timestamp() + INTERVAL '120 seconds',
       last_seen_at = clock_timestamp()
 WHERE job_instance_key = :jobInstanceKey
   AND partition_key = :partitionKey
   AND (owner_id IS NULL OR lease_until < clock_timestamp())
RETURNING generation, lease_until;
```

Returning **one row** means claim succeeded; **zero rows** means either another owner holds a valid lease or the key doesn't exist. Never dispatch work without winning the claim. When multiple coordinators race, conditional updates/transactions + unique keys curb races; still handle uninitialized rows and in-flight old owners.

Using DB `clock_timestamp()` reduces pod-to-pod clock skew dependence. You still need proper lease renewal, backoff, network-partition handling, and deadlines; wall-clock timeouts remain subject to OS clock adjustments.

### 15.3. Renewing Only for Matching Owner and Generation

```sql
UPDATE partition_ownership
   SET lease_until = clock_timestamp() + INTERVAL '120 seconds',
       last_seen_at = clock_timestamp()
 WHERE job_instance_key = :jobInstanceKey
   AND partition_key = :partitionKey
   AND owner_id = :ownerId
   AND generation = :generation
   AND lease_until > clock_timestamp()
RETURNING generation;
```

If **0 rows updated**, the worker must consider ownership lost, stop accepting new work, and halt before the next side effect. Yet if the worker already sent an HTTP POST before learning the lease lapsed, checking the lease DB cannot undo that POST; **external idempotency contracts** remain essential.

### 15.4. Fencing Must Sit on the Commit Path

When **the lease table and business table live in the same PostgreSQL database**, you can design a short per-chunk/per-operation transaction:

```sql
BEGIN;

-- Hold lock on owner row until transaction commits or rolls back.
SELECT generation, owner_id, lease_until
  FROM partition_ownership
 WHERE job_instance_key = :jobInstanceKey
   AND partition_key = :partitionKey
 FOR UPDATE;

-- Application logic checks:
--  generation = :generation
--  owner_id = :ownerId
--  lease_until > clock_timestamp()
-- If check fails, ROLLBACK and DO NOT write.

INSERT INTO normalized_invoice(snapshot_id, invoice_id, normalized_amount)
VALUES (:snapshotId, :invoiceId, :normalizedAmount)
ON CONFLICT (snapshot_id, invoice_id)
DO UPDATE SET normalized_amount = EXCLUDED.normalized_amount;

COMMIT;
```

**Owner checks between `SELECT` and `INSERT` are mandatory application logic**, not automatic SQL protection from `SELECT FOR UPDATE` alone. Locking the owner row inside the same transaction forces any competing claim `UPDATE` to wait for the current commit, serializing ownership transitions and data writes when both share **the same DB**. Never hold DB locks across long remote steps or HTTP calls: doing so stalls lease claims, triggers lock contention, and bottlenecks the cluster.

**Crucial note:** in real chunk-oriented Spring Batch, `StepBuilder.chunk(..., transactionManager)` already manages transactions; the SQL above illustrates transaction boundaries only. Never issue manual `BEGIN/COMMIT` inside an `ItemWriter` sharing that transaction manager. Implement the guard and write inside **the same chunk transaction** via Spring's transaction APIs.

If the lease store and business DB are separate, no shared lock exists by default. Rely on idempotency keys, downstream fencing/conditional writes, or reconciliation—never claim exactly-once merely from holding a lease row.

## 16. Reassignment Must Preserve Partition Bounds and Snapshots

Suppose 1.2 million invoices split into 12 ranges:

```text
partition00: [0,       100000)
partition01: [100000,  200000)
...
partition11: [1100000, 1200000)
```

Each partition context must bind to a fixed **snapshot or data cutoff**. If new rows enter the DB while a worker is down, scanning `WHERE status='NEW'` without locking a snapshot or process-indicator boundary can include or drop different items on rerun. Reassignment must resume the exact **logical dataset**, never silently shifting partition meaning.

### 16.1. Deterministic Identifying Partitioner

Java `Partitioner` example taking an input snapshot ID and fixed integer bounds:

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class FixedRangePartitioner implements Partitioner {
    private final long minInclusive;
    private final long maxExclusive;
    private final String snapshotId;
    private final int partitionCount;

    public FixedRangePartitioner(long minInclusive,
                                 long maxExclusive,
                                 String snapshotId,
                                 int partitionCount) {
        if (maxExclusive <= minInclusive || partitionCount <= 0) {
            throw new IllegalArgumentException("Invalid partition plan");
        }
        this.minInclusive = minInclusive;
        this.maxExclusive = maxExclusive;
        this.snapshotId = snapshotId;
        this.partitionCount = partitionCount;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        // gridSize acts as a hint; restarts must keep the fixed plan.
        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long total = maxExclusive - minInclusive;
        for (int i = 0; i < partitionCount; i++) {
            long from = minInclusive + total * i / partitionCount;
            long to = minInclusive + total * (i + 1) / partitionCount;
            ExecutionContext context = new ExecutionContext();
            context.putLong("minIdInclusive", from);
            context.putLong("maxIdExclusive", to);
            context.putString("snapshotId", snapshotId);
            result.put(String.format("partition%02d", i), context);
        }
        return result;
    }
}
```

This snippet **assumes `total × partitionCount` does not overflow**; for huge ID spans, use overflow-safe math, empty-range guards, or another range strategy. Construct `FixedRangePartitioner` from a **persisted plan and stable snapshot**; changing constructor arguments across deployments breaks restart metadata alignment. Using half-open intervals `[from, to)` prevents overlap.

During Spring Batch restarts, `StepExecutionSplitter` can reconstruct partitions from metadata rather than invoking the partitioner as in the initial run; still, never let new code alter partition key meanings while a `JobInstance` remains unfinished.

### 16.2. Scope-Accurate Reader Checkpoints

A per-partition reader needs `@StepScope` to inject `minIdInclusive`, `maxIdExclusive`, and `snapshotId` from `stepExecutionContext`. Readers hold per-`StepExecution` state, with `ItemStream.open/update/close` managed by the framework.

For JDBC paging, sort keys must be **unique and deterministic**; for cursors, test transaction isolation, fetch sizes, and restart behavior. If queries filter `WHERE processed=false` while writers flip that same flag, offset paging can **skip rows**; use keyset/paging strategies or a carefully designed process-indicator claim protocol. Reassignment cannot repair a reader whose checkpoints are already broken.

## 17. Key Idempotency by **Business Operation**, Not Message ID

When requests redeliver or `JobExecution` restarts, transport message IDs and `StepExecutionId`s can change. Deduplication keys must bind to **business operations and snapshots**.

PostgreSQL example assuming deterministic outcomes per invoice snapshot:

```sql
CREATE TABLE normalized_invoice (
    snapshot_id       VARCHAR(100) NOT NULL,
    invoice_id        BIGINT NOT NULL,
    normalized_amount NUMERIC(18,2) NOT NULL,
    written_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_id, invoice_id)
);

INSERT INTO normalized_invoice(snapshot_id, invoice_id, normalized_amount)
VALUES (:snapshotId, :invoiceId, :normalizedAmount)
ON CONFLICT (snapshot_id, invoice_id)
DO UPDATE
  SET normalized_amount = EXCLUDED.normalized_amount;
```

This is an **idempotent upsert** only when identical snapshots always produce identical values and updates trigger no non-idempotent side effects. If code executes `balance = balance + amount`, you need an **operation log / unique key** to block double-crediting.

### 17.1. Deduplication Keys for External Non-DB Writes

```text
operationKey = invoiceId + ":" + operationType + ":" + businessVersion
Example: "invoice-9107:charge:v1"
```

Preserve **the exact same key across all retries, redeliveries, and restarts**, even when `JobExecution` changes. The target system must honor the contract: persist outcomes by key, retain them long enough, and return consistent responses on duplicates. Generating `UUID.randomUUID()` per attempt **is not** a useful idempotency key for the same logical operation.

If an API lacks idempotency, use outboxes/reconciliation, query applied outcomes before resending, or apply business-approved compensation. Never claim "exactly once" solely from durable brokers + `StepExecution` statuses.

## 18. Remote Chunking: Message-Based Reassignment Differs from Partition Restarts

In remote chunking:

1. Manager's `ItemReader` reads items and groups chunks.
2. `ChunkMessageChannelItemWriter` packs items into `ChunkRequest`s and sends to the broker.
3. Worker's `ChunkProcessor` processes and writes outputs.
4. Worker returns `ChunkResponse` so the manager aggregates contributions and advances.

```mermaid
sequenceDiagram
    participant M as Manager reader
    participant Q as Broker
    participant A as Worker A
    participant B as Worker B
    participant DB as Business DB
    M->>Q: ChunkRequest seq=71
    Q->>A: Deliver seq=71
    A->>DB: Commit output for seq=71
    Note over A: Crash before response/ACK
    Q->>B: Redeliver seq=71
    B->>DB: Idempotent replay
    DB-->>B: Zero duplicate writes
    B->>Q: ChunkResponse/ACK per topology
    Q->>M: Response properly correlated
```

In this model, **there is no separate child partition `StepExecution` per chunk** for the manager to restart like remote partitioning. Reader/checkpoint and pending reply state live in the **manager step**, while the broker decides which worker receives deliveries. If the manager crashes with in-flight chunks, its reader may re-emit items/chunks on restart. **Durable queues alone do not restore** in-RAM manager correlation/state; test protocol semantics, ACK boundaries, worker idempotency, and restart behavior.

### 18.1. Types of "Duplicates" in Remote Chunking

| Scenario | What Can Happen | What Is Needed |
| --- | --- | --- |
| Broker redelivers exact message ID | Old worker committed pre-ACK | Business idempotency |
| Manager restart creates new request for same items | Reader/checkpoint rewinds past unconfirmed chunks | Dedup by business key, not message ID |
| Worker replies twice | Broker redelivers or resends reply | Correlation + contribution deduplication |
| Late reply from prior attempt | New manager runs a fresh `JobExecution` | Validate execution/sequence; quarantine stale |
| Payload schema changes across deploy | New worker fails to deserialize | Versioning, DLQ, and replay procedure |

`ChunkResponse` correlation/sequence fields aid reply matching, yet do not prove exactly-once external side effects. Never use `sequence` alone as a business deduplication key across distinct `JobInstance`s.

### 18.2. `maxWaitTimeouts` and Reassignment

In Spring Batch Integration 5.2, `RemoteChunkingManagerStepBuilder.maxWaitTimeouts(int)` caps non-null result wait cycles at step completion when requests remain pending, paired with a separately configured receive timeout. It **is not a worker kill switch**, **does not perform fencing**, and **does not guarantee resending missing chunks**. On wait timeout, begin reconciliation rather than assuming the business DB never committed.

## 19. Late Replies, Duplicate Replies, and Aggregator State

During reassignment, an old worker's reply may arrive **after** the new worker's reply, or after the manager process restarted:

```text
T0 Request R sent to Worker A
T1 A executes and commits
T2 Manager times out, unaware A committed
T3 Coordinator reassigns after fencing/reconciliation
T4 Worker B reprocesses (idempotent)
T5 Reply B arrives first
T6 Reply A arrives late
```

Coordination must key off **logical request identity + execution attempt + owner generation**:

- Never count duplicate replies as two completions.
- Never merge replies from an old `JobExecution` into a new attempt's metadata.
- Never ACK/discard unidentified replies without a quarantine policy.
- If a `StepExecution` already reached `COMPLETED`, trust durable/reconciled data rather than "whichever reply arrived first wins" when anomalies arise.
- If the manager uses an in-memory `QueueChannel`/aggregator, pending replies vanish on process crash; durable broker queues do not make state already ACKed into RAM durable.

**Caution:** routing replies by static hostname/pod ID prevents a replacement manager from reading prior replies when a Pod restarts. Tie correlation and durable reply transport to **job/execution identity** or an explicitly owned router, not ephemeral worker names.

## 20. Item-Level vs. Partition-Level Reassignment Are Different Strategies

If a partition crashed 75% through its rows, two choices exist:

1. **Restart the same logical partition** from its `ItemStream`/`ExecutionContext` checkpoint. Prefer this default when framework-restartable and execution state is valid.
2. **Subdivide remaining unprocessed items into smaller tasks** ("work stealing" / dynamic task queue). This is a **custom distribution algorithm** requiring independent tracking of unprocessed subsets, overlap guards, and business idempotency.

Never disguise option 2 as a `gridSize` tweak on restart. `StepExecutionSplitter` follows the contract of reconstructing partitions from prior state; inventing new names and bounds inside the same unfinished instance risks skipping or duplicating rows.

### 20.1. If You Must "Re-Slice Missing Work," Use a Work-Unit Ledger

A custom application table for business work units:

```sql
CREATE TABLE work_unit (
    work_unit_id      UUID PRIMARY KEY,
    snapshot_id       VARCHAR(100) NOT NULL,
    range_start       BIGINT NOT NULL,
    range_end_excl    BIGINT NOT NULL,
    status            VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    owner_id          VARCHAR(150),
    generation        BIGINT NOT NULL DEFAULT 0,
    lease_until       TIMESTAMPTZ,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (range_end_excl > range_start)
);
```

This **is not `JobRepository` and Spring Batch does not update it automatically**. You must engineer transactions, split/merge/overlap constraints, lineage, and reconciliation against actual outputs. Overlapping row ranges are separate from `work_unit_id` uniqueness; a primary key alone **does not block overlapping ranges**. PostgreSQL exclusion constraints or transactionally locked non-overlapping manifests are design choices depending on the use case.

For jobs with stable checkpoints, **keeping the original partition plan is usually far safer** than building a complex dynamic scheduler just to shave a few minutes.

## 21. Work Stealing and Fairness Across Uneven Worker Speeds

When one worker runs slower, you don't always need to **revoke in-flight work**. Alternatives:

- Split initial partitions finely enough that fast workers pull **new partitions** from the queue.
- Use competing consumers so the broker dispatches unclaimed requests dynamically.
- For local partitioning, use a bounded `TaskExecutor` over submitted step executions to avoid unbounded queues.
- Separate CPU-heavy, I/O-heavy, or quota-isolated tenant worker pools so heavy work doesn't starve everything else.
- Apply SLA priority/fairness without breaking business ordering where strict order is mandatory.

**Never take an `IN_FLIGHT` partition from a slow worker and run it concurrently on a fast worker**, unless the domain explicitly permits speculative execution backed by proven fencing and idempotent writes. For most workloads, load-balancing via **future tasks** is safer than reassigning active executions.

## 22. Resource Sizing During Mass Reassignment

If 4 workers get killed in a 12-worker cluster, the 8 survivors absorb the remaining backlog. If each survivor is already near CPU or DB-connection saturation, immediately redelivering all requests triggers a **recovery storm**:

```text
Initial worker count       = 12
Active tasks per worker    = 2
Initial concurrent tasks   = 24
After losing 4 workers     = 8 workers
Available capacity         <= 16 tasks (at 2 tasks/worker)
Tasks needing recovery     = potentially over 8
```

Never crank up `consumer concurrency`, `JDBC maxPoolSize`, `HTTP maxConnTotal`, and `prefetch` all at once just to drain backlogs fast. That shifts load straight onto the database, APIs, or broker and triggers cascading failures.

### 22.1. Bound Reassignment by Real Capacity

| Dimension | Limit to Check |
| --- | --- |
| Active `StepExecution`/worker | Executor threads, CPU quota, memory/chunk buffers |
| HTTP in-flight | Per-route/total pools and upstream rate limits |
| JDBC connections | Hikari pool per worker × workers vs. DB server max |
| Broker unacked/prefetch | Consumer capacity, memory, ACK deadline |
| File handles | OS FD limits per JVM and node |
| Metadata polling | `JobRepository` DB queries, connection pool |
| Business idempotency table | Unique index contention and transaction latency |

**Prioritize measured committed throughput, not requests/sec.** If adding workers spikes `lock_wait` or 429/503 errors, total completion time for remaining work can **increase** even with more consumers.

### 22.2. Backpressure for the Dispatcher

A sound design bounds `maxInFlight` per worker, caps queue depths, adds jittered backoff on retries, and claims more work only when capacity exists. After a broker outage ends, never burst-replay the entire backlog at once. In remote chunking, the manager is also bounded by pending `ChunkRequest`s and `throttleLimit`/receive timeouts depending on version.

**Never treat `Ready` pod count as absolute capacity:** a pod may already hold queued chunks, wait on DB locks, hit long GCs, or suffer CPU throttling. Track heartbeats **plus** active tasks, lag, and pool utilization.

## 23. Errors That Should vs. Should Not Auto-Reassign

| Failure Type | Auto-Reassign? | Condition |
| --- | --- | --- |
| Worker process clearly died pre-commit | Usually yes, **after** metadata/owner check | Checkpoints and broker state valid |
| Worker died post-commit, pre-reply | Replayable **only if idempotent** | Business outcomes protected and correlation sound |
| Message never published | Re-dispatchable via restart/outbox | Identifying keys and request IDs accurate |
| Timeout while worker still running | **Not immediately** | Drain/fence before handing off |
| Poison message with bad schema | **Never loop indefinitely** | Quarantine, fix payload/version |
| Business DB constraint violation | Do not throw another worker at it | Fix data or apply explicit skip policy |
| External API lacks idempotency | Requires manual reconciliation | Never blind-retry |
| Corrupted checkpoint/`ExecutionContext` | No | Investigate metadata first |
| Source file / snapshot disappeared | No | Restore matching input version or decide reprocess |
| Worker pool CPU/DB saturated | Shift to idle workers only if capacity exists | Never pile tasks onto saturated downstreams |

**Error classification** keeps business bugs from being mislabeled "unhealthy worker" and sprayed across every worker in a retry storm that hides the root cause.

## 24. Deadlines, Leases, and Retry-After Are Distinct Numbers

Configure separately:

```text
Transport receive timeout       = single reply/network wait
Consumer ACK deadline           = broker wait for delivery ACK
Heartbeat suspicion threshold   = suspect lost process signal
Lease expiry                    = ownership revocation trigger
Chunk/partition duration budget = expected business progress pace
Job SLA                         = end-to-end workflow deadline
Retry backoff                   = delay before transient error retry
```

For example, a 40-minute partition cannot treat a 30-second receive timeout as proof of death. A 15-second heartbeat still works fine for long chunks; a 120-second lease TTL must accommodate GC/DB jitter and real renewal timing.

**Timeouts only raise suspicion; reassignment requires fencing and verified restartability.** Across pods, eliminate clock skew by using one shared clock source (such as the DB) for lease stores and never mix wall-clock timestamps with monotonic elapsed durations.

## 25. End-to-End Reassignment Workflow from Alarm to Completion

A **custom orchestration state machine**:

```mermaid
flowchart TD
    A["Timeout / lost worker signal"] --> B["SUSPECT: gather evidence"]
    B --> C{"Confirmed old process/owner stopped?"}
    C -- "No / unclear" --> F["DRAIN / FENCE / investigate further"]
    C -- "Yes" --> D["Reconcile JobRepository, broker, business"]
    F --> D
    D --> E{"Snapshot / checkpoint / idempotency valid?"}
    E -- "No" --> Q["QUARANTINE + manual recovery"]
    E -- "Yes" --> G{"Execution restartable?"}
    G -- "No" --> Q
    G -- "Yes" --> H["Restart / re-dispatch per exact protocol"]
    H --> I["New worker runs + duplicate suppression"]
    I --> J["Verify outcomes + aggregate JobExecution"]
    J --> K["RECONCILED"]
```

Never store `SUSPECT`, `FENCE`, or `QUARANTINE` directly in `BatchStatus`. They belong in an **orchestrator/incident store**. `JobRepository` holds framework batch execution status; the application state machine governs external preconditions.

### 25.1. Gathering Evidence from Four Sources

**Source 1 — Runtime:** Pod/process health, termination reasons (`OOMKilled`/`Evicted`), worker heartbeats and progress, JVM GC/throttling/DB locks.

**Source 2 — Broker:** ready/unacked requests, retries, DLQs, consumer bindings, publisher confirms, reply queues, and correlations.

**Source 3 — `JobRepository`:** `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, commit/read/write/rollback counts.

**Source 4 — Business store:** committed business IDs, operation idempotency keys, external API responses/events, checksums/totals.

Only after cross-checking all four should you choose **wait**, **broker reassign**, **`JobInstance` restart**, **quarantine**, or **manual compensation**.

### 25.2. Practical Decision Table

| Process | Step Metadata | Broker | Business | Action |
| --- | --- | --- | --- | --- |
| Alive and progressing | `STARTED` | Valid unacked | Commits increasing | **Keep owner**, do not reassign |
| Confirmed dead | Orphan `STARTED` | Unacked/redelivery | Partial commits | Valid manual metadata recovery, checkpoint/idempotent rerun |
| Confirmed dead | `FAILED` | Request ACKed | Partial commits | `JobOperator.restart` if preconditions valid |
| Alive, reply lost | `COMPLETED` | Reply missing | Outputs match | Reconcile response; **do not** rerun side effects |
| No request sent | Unfinished execution exists | Empty queue | Nothing committed | Check dispatch outbox/manager crash; restart/re-dispatch with exact identity |
| Liveness unclear | `STARTED` | Network partition | Unknown | **FENCE/INVESTIGATE**, do not reassign |
| Confirmed dead | `FAILED` | Poison in DLQ | Incomplete | Quarantine, fix schema/data before retry |

Applications without lease/fencing tables can still fail over cleanly via framework restarts once old workers are confirmed stopped and side effects are idempotent. **Not every batch job needs a complex dynamic coordinator.**

## 26. Read-Only SQL to List Partitions Requiring Review

Inspect job:

```sql
SELECT JOB_EXECUTION_ID,
       JOB_INSTANCE_ID,
       STATUS,
       EXIT_CODE,
       START_TIME,
       END_TIME
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;
```

Inspect child `StepExecution`s:

```sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

With step names like `invoice.worker:partition03`, these queries **flag partitions needing investigation**, yet **never treat `WHERE STATUS <> 'COMPLETED'` alone as an immediate resend list**. `STARTED` may be live or orphaned; `UNKNOWN` requires diagnosis; the manager's own execution also appears in the table.

Using `JobExplorer` instead of SQL:

```java
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;

public final class PartitionStatusReporter {
    private final JobExplorer explorer;

    public PartitionStatusReporter(JobExplorer explorer) {
        this.explorer = explorer;
    }

    public void report(long jobExecutionId) {
        JobExecution job = explorer.getJobExecution(jobExecutionId);
        if (job == null) {
            throw new IllegalArgumentException("Unknown JobExecution");
        }

        for (StepExecution execution : job.getStepExecutions()) {
            System.out.printf(
                    "step=%s id=%d status=%s reads=%d writes=%d commits=%d%n",
                    execution.getStepName(),
                    execution.getId(),
                    execution.getStatus(),
                    execution.getReadCount(),
                    execution.getWriteCount(),
                    execution.getCommitCount());
        }
    }
}
```

`JobExplorer` reads metadata; it does not ping workers or make reassignment decisions. Note: `StepExecution` may report lower `WRITE_COUNT` than business outputs if external non-transactional side effects happened before a crash—always reconcile the business store.

### 26.1. Querying Business Outcomes by Snapshot

```sql
SELECT snapshot_id,
       COUNT(*) AS committed_rows,
       SUM(normalized_amount) AS amount_checksum_candidate
FROM normalized_invoice
WHERE snapshot_id = :snapshotId
GROUP BY snapshot_id;
```

`SUM` is only a secondary sanity check—**never a substitute** for verifying business key sets, duplicate side effects, input counts, or operation logs. Missing and extra errors can cancel out in a sum. For decimals and FX, verify rounding and snapshot logic too.

## 27. Coordinator Pseudocode: Explicit Human-Approval Gates

An automated detector should only nominate **reassignment candidates**. Pattern:

```text
for candidate in partitions_without_verified_completion:
    identity = load_job_instance_snapshot_partition_identity(candidate)
    evidence = collect(
        runtime_liveness,
        job_repository,
        broker_delivery_state,
        business_outcome,
        optional_lease_state
    )

    if evidence.worker_is_alive_and_making_progress:
        mark_slow_or_healthy(candidate)
        continue

    if evidence.old_owner_can_still_write:
        request_drain_or_fence(candidate)
        do_not_dispatch_yet()
        continue

    if evidence.checkpoint_invalid or not evidence.side_effect_replay_safe:
        quarantine_for_manual_reconciliation(candidate)
        continue

    if evidence.job_execution_not_restartable:
        run_approved_orphan_execution_recovery_procedure()
        continue

    restart_job_instance_or_dispatch_via_supported_protocol()
    verify_no_missing_or_duplicate_business_outcome()
```

This is **algorithmic pseudocode**, not a built-in API. Conditions like `old_owner_can_still_write` and `side_effect_replay_safe` require real fencing/evidence—never guess them from `pod.status`. In most apps, letting Spring Batch `StepExecutionSplitter` select restartable partitions is safer than manually looping and building `StepExecutionRequest`s by hand.

### 27.1. Why Never Manually `INSERT` into `BATCH_STEP_EXECUTION`?

Batch metadata includes `VERSION`, start/end timestamps, serialized execution contexts, and job/step links. Hand-inserting a `StepExecution` in SQL to "queue it for B" breaks optimistic locking, checkpoints, and aggregation. Stick to framework APIs and lifecycles unless executing a carefully designed migration/recovery procedure owned by the repository maintainers.

## 28. Special Case: Manager Crashes While Dispatching Remaining Work

If the manager persists metadata for 12 partitions, publishes only 5 requests, and crashes, 7 requests **never reached broker acceptance** or lack confirm evidence. Workers handling the first 5 can keep running, so:

```text
1. Fence old manager process; confirm no concurrent launcher runs.
2. Classify every partition via JobRepository, broker, dispatch audit, and business store.
3. Do not reassign partitions with live valid workers, even if replies haven't arrived.
4. For unpublished requests, recover dispatch via protocol-compliant restart/recovery.
5. For unknown publish outcomes, use controlled retry + idempotent workers.
6. Finally reconcile outputs against the snapshot and final job status.
```

**Never rely on broker `ready=0` alone** to claim everything dispatched, nor rely on `StepExecution=STARTED` alone to assume workers are running. If strict dispatch-intent durability is needed, add an outbox per Section 13 with proper transaction/reconciliation between metadata and outbox.

## 29. Dashboards and Alerts for Reassignment

| Metric / Signal | Question Answered |
| --- | --- |
| Partitions prepared vs. dispatch confirmed | Is prepared work still unpublished? |
| Partitions `COMPLETED`/`FAILED`/`STARTED` and age | How much work is active or stuck? |
| Worker heartbeat age vs. progress age | Is the worker dead, slow, or blocked? |
| Broker ready/unacked/redelivered, DLQ, oldest reply age | Where is work sitting in transport? |
| Active owner leases and generation changes | Are multiple owners fighting over one partition? |
| Reassignment attempts and success/failure | Is failover causing a loop? |
| Suppressed duplicate business operations | Are retries triggering blocked duplicates? |
| Reconciliation drift / unknown outcomes | Are outputs missing or uncertain? |
| CPU quota throttling, heap/GC, JDBC/HTTP pending | Do workers actually have capacity for more load? |
| p95/p99 partition/chunk duration, MTTD/MTTR | Are timeouts and recovery SLAs realistic? |

Example correlated event logs:

```text
event=reassign_candidate
jobInstanceKey=invoiceImport:S42
oldJobExecutionId=2401
partitionKey=partition03
oldWorkerId=worker-D
reason=heartbeat_expired

event=owner_fenced
jobInstanceKey=invoiceImport:S42
partitionKey=partition03
oldGeneration=7
newGeneration=8

event=recovery_dispatched
jobExecutionId=2402
partitionKey=partition03
dispatchId=8c4b...    # illustrative
```

These events/fields are **application logging conventions**, not Spring Batch defaults. Keep fine-grained execution IDs in **logs/traces** and avoid high-cardinality per-item/per-partition metric tags.

### 29.1. Avoid Alerting "Work Reassigned" While Ignoring Outcomes

A reassignment event does not prove failover succeeded. Also track:

- **RTO:** elapsed time from fault detection until work resumes progressing cleanly.
- **Recovery completion:** all partitions reach terminal outcomes.
- **Actual effectively-once business effect:** zero missing or duplicate records per business keys/operation logs.
- **False-positive rate:** how often work was yanked from a still-running worker.
- **Stale response rate:** whether late/wrong-attempt replies caused misaccounting.

Never close an incident simply because the request queue depth hit 0.

## 30. Runbook: Worker Dies Mid-Partition

**Scenario:** job `invoiceImport` has 12 partitions; `worker-D` was killed, leaving `partition03` and `partition05` `STARTED` in the repository. The operator must transfer remaining work to another worker without duplicating outputs.

### Step 1 — Freeze Additional Dispatch Decisions

Pause **custom dispatch/reassignment** for that `JobInstance` while investigating. Do not needlessly halt healthy workers still processing valid work. Record:

- Identifying `JobParameters` and `JobInstanceId`.
- Current `JobExecutionId` and manager step name.
- `StepExecutionId`, partition name, bounds, and snapshot ID.
- Worker/pod instance, lease generation, and request/reply correlations.
- Failure timestamp, broker redeliveries, and observed commits.

### Step 2 — Determine Whether the Old Worker Retains Write Authority

Inspect Pod/JVM termination status, broker connections, worker heartbeats, and DB sessions. If the worker stays alive or network-partitioned, execute **valid drain/cancel** and/or side-effect fencing before handing off to B.

**Never rely on timeouts alone** to prove a worker stopped. If external APIs cannot be fenced and operation outcomes remain unknown, stop at manual reconciliation rather than risking duplicate charges, emails, or payments.

### Step 3 — Inspect Metadata and Checkpoints

Use `JobExplorer` or **read-only** SQL from Section 26. Build a table:

| Partition | Batch Status | Last Commit / Checkpoint | Business Result | Current Owner |
| --- | --- | --- | --- | --- |
| 00 | `COMPLETED` | Valid | Matches | No reassign needed |
| 03 | Orphan `STARTED` | Partial | Needs reconciliation | Is `Worker-D` dead? |
| 05 | Orphan `STARTED` | Partial | Needs reconciliation | Is `Worker-D` dead? |
| 06 | `FAILED` | Has checkpoint | Matches committed portion | Restartable |
| 07 | No outcome | Dispatch unconfirmed | Unwritten | Needs dispatch repair |

This is an **illustrative table**—fill it with real verified states and evidence. Never assume every `STARTED` is failed.

### Step 4 — Reconcile Broker and Business Data

Inspect ready/unacked requests, DLQs, and pending/stale replies. Verify outputs by `snapshotId + businessId`, not `WRITE_COUNT` alone. For external POST calls, inspect operation logs on the target system.

### Step 5 — Select a Valid Recovery Mechanism

If the manager `JobExecution` is `FAILED`/`STOPPED` and the old worker is isolated, run a Spring Batch restart so the splitter selects partitions needing rerun. If the execution sits abandoned in `STARTED` after a kill, execute your **approved orphan-metadata recovery runbook** before restarting. If deliveries are simply unacked while the manager runs validly, let the broker redeliver per topology while workers still verify execution/ownership and idempotency.

**Never combine** "`JobOperator.restart`" **and** "republish all old `StepExecutionRequest`s" at once without an explicit coordination contract; mixing them causes old and new executions to collide.

### Step 6 — Reassign Within Capacity

Let new workers pull from a **bounded queue** or claim-based dispatcher rather than dumping everything onto one saturated pod. Monitor active partitions, JDBC/HTTP pools, and DB locks throughout recovery.

### Step 7 — Reconcile Final Results

Verify business key sets, sums/checksums, explained skip/rollback counts, terminal `StepExecution` statuses, stale requests/replies, DLQs, and reassignment audits. Close the incident only when **`JobExecution` reaches a valid terminal state and final data is accurate**.

## 31. Failure Injection: Test Slowness, Real Crashes, and "Committed Yet Reply Lost"

Set up an isolated test environment with:

- PostgreSQL for `JobRepository` and business outputs, using a fixed input snapshot.
- Real broker (RabbitMQ/JMS) with production-like queues, replies, DLQs, and ACK policies.
- At least 3 worker processes that can be killed, paused, or network-isolated independently.
- Bounded concurrency and pool sizes for reproducible benchmarks.
- Correlation IDs spanning broker, Spring Batch metadata, and business DB.

### List of 18 Tests

1. **Worker dies before receiving request:** message stays in broker and another worker receives when ready; zero lost partitions.
2. **Worker dies before first commit:** transaction rolls back, checkpoint unchanged; restart processes full input.
3. **Worker dies after committing several chunks:** restart resumes from proper checkpoint with zero missing records.
4. **Commit succeeds, ACK/reply lost:** redelivery occurs; idempotent writer prevents duplicate side effects.
5. **Manager dies after saving metadata, before publish:** dispatch recovery sends all required partitions.
6. **Manager publishes 5/12 requests and dies:** remaining 7 partitions are not forgotten; first 5 do not duplicate business effects.
7. **Publish timeout with unknown broker confirm:** controlled retry with stable operation IDs and business dedup.
8. **Long worker stop-the-world GC pause:** detector flags `SUSPECT` without reassigning while owner lives.
9. **CPU throttling or DB lock:** distinguish slow/stuck from dead worker using progress and health signals.
10. **Broker connection lost alone:** old worker may keep committing; fencing blocks new owner from overlapping writes.
11. **Lease expires while old worker lives:** new owner gets higher generation; business store rejects stale writes.
12. **Two managers launch during network split:** no two `JobExecution`s write the same input improperly.
13. **Late reply from old attempt:** reply never merges into the new `JobExecution`.
14. **Two replies for the same chunk:** contributions/commit counts never double-count duplicate messages.
15. **Poison message hits DLQ:** schema error never loops infinitely on requeue.
16. **Broker/DB outage mid-reassign:** dispatcher backs off without retry storms or lost outbox intents.
17. **Scale workers 2→4→8 on fixed workload:** throughput improves without saturating DB/APIs past SLA.
18. **Job restart after worker crash:** completed partitions skip per config; failed/incomplete partitions recover cleanly.

### Experiment Log Table

| Test Case | Before Status | Broker Outcome | Reassign Action | Business Duplicates | Final Status |
| --- | --- | --- | --- | --- | --- |
| A: worker kill pre-commit | Measure | Measure | Measure | Measure | Measure |
| B: commit-before-ACK | Measure | Measure | Measure | Measure | Measure |
| C: manager crash mid-dispatch | Measure | Measure | Measure | Measure | Measure |
| D: stale owner post-lease expiry | Measure | Measure | Measure | Measure | Measure |
| E: remote chunk reply lost | Measure | Measure | Measure | Measure | Measure |

This is only a **test plan**, not executed metrics. Always reset to the identical input snapshot during fault injection and test idempotency across multiple restarts—not just one lucky run.

## 32. Invariants to Verify Before Declaring Success

Assume an input snapshot of **120,000 unique invoice IDs**:

```text
Valid input IDs                        = 120000
Distinct output business IDs           = 120000
Missing IDs                            = 0
Duplicate committed business effects   = 0
Unexpected partition range overlap     = 0
Unresolved stale requests/replies      = 0 per reconciliation policy
Final JobExecution                     = COMPLETED after valid recovery
Unexpected concurrent owners           = 0
```

These values are **acceptance criteria**, not observed test results. For monetary or aggregate workloads, verify snapshot-scoped totals/hashes too, since identical row counts can still hide wrong amounts.

### 32.1. Correct Outcomes Do Not Require Single-Attempt Message Delivery

```text
One business operation
  -> multiple transport attempts (possible)
  -> one verified business outcome (target)
```

This is *effectively-once outcome* under at-least-once delivery when deduplication and business contracts align. Never promise "end-to-end exactly-once" merely from combining Spring Batch + RabbitMQ + a separate database.

## 33. Common Reassignment Design Mistakes

| Mistake | Problem | Replace With |
| --- | --- | --- |
| "Timeout = worker dead" | Old worker may still commit | Multiple signals + fencing before reassigning |
| "`STARTED` means process is running" | Metadata is not a heartbeat | Process/lease/DB evidence |
| "Queue ready=0 means no work left" | May be unacked, unpublished, or ACKed early | `JobRepository` + broker + business reconciliation |
| "Republish every non-`COMPLETED` partition now" | Workers may still be running | Classify `IN_FLIGHT/UNKNOWN/FAILED` first |
| "Resend old `StepExecutionRequest` on every restart" | Identity may belong to an obsolete `JobExecution` | Framework restart & valid execution IDs |
| "Create new timestamped `JobInstance` to resume" | Starts a fresh run, reprocessing inputs | Restart with exact identifying params |
| "Change `gridSize` to re-slice missing work" | Checkpoints and ranges break alignment | Keep partition identity or build separate repartition |
| "Broker ACK proves DB committed" | Two separate transactions | Deduplication + reconciliation |
| "Outbox `SENT` means `StepExecution` `COMPLETED`" | Publish confirm differs from business completion | Read repository and business outputs |
| "Expired lease stops old worker" | Network/GC pauses leave stale worker running | Fencing on data write path |
| "Quickly SQL-update `STATUS` directly" | Corrupts metadata versions and checkpoints | Controlled orphan-execution runbook |
| "Unique message IDs are enough" | Restarts mint new message IDs | Stable business operation keys |
| "In-memory `ConcurrentHashMap` of in-flight work is durable" | Lost when manager JVM crashes | Broker/outbox + persistent reconciliation |
| "More workers is always faster" | DB/API/CPU/FD pools have hard limits | Benchmark committed throughput |
| "NACK/requeue every error" | Poison messages and retry storms | Retry budgets, backoff, DLQ/quarantine |
| "`COMPLETED` `StepExecution` proves single payment" | Non-transactional external side effects can diverge | Check target system / idempotency logs |

## 34. Self-Check Questions

**Q1.** A partition is `STARTED` in `JobRepository`, yet the manager received no reply for 20 minutes. Can we reassign immediately?

**Answer:** No. Verify whether the old worker is alive/progressing/owning the work, plus broker/reply state and business outputs. Timeout alone does not prove it stopped.

**Q2.** When restarting a partitioned `JobInstance`, which partitions does `StepExecutionSplitter` normally select?

**Answer:** Partitions requiring restart per metadata—not `COMPLETED` partitions. `gridSize` is a hint often ignored on restart; `allowStartIfComplete` or custom splitters can change this behavior.

**Q3.** Why shouldn't you arbitrarily reuse an old request's `StepExecutionId` after `JobOperator.restart`?

**Answer:** That request may belong to the prior `JobExecution`; the framework creates/rebuilds execution IDs for the new attempt. Follow the official protocol and match current identities.

**Q4.** Worker A committed and died before consumer ACK. The broker redelivers to B. Is the broker malfunctioning?

**Answer:** No. That is the standard failure window of at-least-once delivery; B must use idempotent business keys.

**Q5.** The request queue is empty, yet partition metadata shows unfinished work. Can we assert all partitions were sent?

**Answer:** No. Requests may never have published due to a manager crash, may sit unacked, landed in DLQ, or were ACKed early; check dispatch audit/outbox and repository.

**Q6.** In remote chunking, does each chunk get its own child `StepExecution` like remote partitioning?

**Answer:** Not in the standard model. The manager maintains step/reader checkpoints while workers receive `ChunkRequest`s and return `ChunkResponse`s.

**Q7.** A's lease expires and B wins a new lease, yet A still calls an HTTP payment API. Does the lease stop double-charging?

**Answer:** No. Fencing must be enforced at the side-effect target, or the target API must enforce a stable idempotency key.

**Q8.** Does `outbox.dispatch_state='SENT'` prove the worker finished processing?

**Answer:** No. It reflects only publish confirmation under the outbox contract—not `COMPLETED` or business commit.

**Q9.** Why shouldn't `BATCH_JOB_EXECUTION.STATUS` be flipped automatically from `STARTED` to `FAILED` after a heartbeat timeout?

**Answer:** Workers or managers might still be running, and metadata/checkpoints may be inconsistent; this is a recovery exception requiring a controlled decision.

**Q10.** New workers pick up many partitions, yet the DB pool and upstream API are already saturated. How do you fix it?

**Answer:** Apply bounded concurrency, backpressure, skew mitigation, balanced resource pools, and retry-storm suppression. Optimize validly committed throughput rather than dispatched task counts.

**Q11.** When is re-slicing remaining partitions into smaller pieces post-failure appropriate?

**Answer:** When the application uses a **work-unit ledger, overlap guards, lineage, and idempotency** proving what remains, or when launching a controlled new `JobInstance`. Never alter bounds inside an existing restart.

**Q12.** What evidence proves a reassignment succeeded?

**Answer:** `JobExecution` reaches a valid terminal status, all business keys/snapshots are accurately processed, zero missing or duplicated side effects exist, and owner conflicts/stale messages are reconciled.

## 35. References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioning, SPI, restarting only needed partitions, remote chunking.
- [Spring Batch 5.2 — StepExecutionSplitter API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/partition/StepExecutionSplitter.html): `split` on restart and `gridSize` semantics.
- [Spring Batch 5.2 — SimpleStepExecutionSplitter API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): `Partitioner`-based splitter and restart metadata.
- [Spring Batch 5.2 — Step Restart Configuration](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html): completed steps, `allowStartIfComplete`, start limits.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`/`JobOperator` and post-crash orphan executions.
- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): remote partitioning, reply aggregation, and repository polling.
- [Spring Batch 5.2 — StepExecutionRequest](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): the three identity fields of a partition request.
- [Spring Batch 5.2 — StepExecutionRequestHandler](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequestHandler.html): worker step lookup and metadata-driven execution.
- [Spring Batch 5.2 — RemotePartitioningManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html): manager handler and repository polling setup.
- [Spring Batch 5.2 — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): `maxWaitTimeouts` and pending chunks.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ACKs, redeliveries, publisher confirms, and failure windows.
- [RabbitMQ — Consumer Prefetch](https://www.rabbitmq.com/docs/consumer-prefetch): bounding unacknowledged deliveries per consumer.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): health signals, distinct from batch progress.

**Key takeaway:** **Reassigning unfinished work** does not mean "resend every request missing a reply." For remote partitioning, let **`JobRepository` + `StepExecutionSplitter` + `JobOperator`** restart the right `JobInstance` and remaining partitions; for remote chunking, rely on **broker redelivery + manager checkpoints + chunk reply correlation**. Before transferring authority, **verify the old worker stopped, fence against split-brain, preserve snapshots/partition identities, enforce idempotency, and throttle recovery load**. Failover finishes only when **zero business work is lost, zero side effects are duplicated, and job state is fully reconciled**.

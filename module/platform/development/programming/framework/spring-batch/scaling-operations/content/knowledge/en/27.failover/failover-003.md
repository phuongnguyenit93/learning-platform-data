# Manager Crash Mid-Dispatch: Safe Failover in Spring Batch

In distributed batch processing, **the manager decides work distribution**, yet dispatching is not a single atomic operation. The manager might create 32 partitions, save a `StepExecution` for each partition into `JobRepository`, publish 17 requests to the broker, and suddenly lose power. The remaining 15 requests may **never have reached a worker**, while some of the dispatched requests have already been committed by workers. Simply restarting the manager and re-sending all 32 requests can cause duplicate processing; assuming every partition was delivered can drop data.

This lesson belongs to the **Failover** chapter of module `SPRING_BATCH_SCALING_OPERATIONS`. The specific topic is **"Manager Crash Mid-Dispatch"** in remote partitioning, while also comparing against remote chunking. Learners need to understand the boundaries between `JobRepository`, message brokers, and business transactions; analyze each failure window; design recovery that neither loses nor duplicates effects; preserve thread safety and restartability; and measure failover efficiency against real resources. The content uses terminology and APIs from **Spring Batch Integration 5.2.x**; mechanisms such as outbox, leases, and leader election shown here are **application-level designs**, not built-in features automatically enabled by Spring Batch.

## 1. What Is a "Manager Crash Mid-Dispatch" Scenario?

**The manager** can die at any point between creating units of work and receiving outcomes:

1. Partition/chunk list determined, **metadata not yet persisted**.
2. Metadata persisted, first request **not yet published**.
3. **Partial** requests published.
4. All requests sent, **publisher confirms not yet received**.
5. All requests sent, some workers are running or have already committed.
6. Workers sent replies, but manager **has not received or aggregated them**.
7. Manager updated state, but **has not returned the outcome to the scheduler/API**.

A "crash" can mean the JVM is killed, a pod hits OOM, a host loses power, broker connectivity drops, or the database becomes unavailable. In particular, network errors create **uncertainty**: when `send()` times out, the request may or may not have reached the broker. You cannot rely solely on a manager-side exception to conclude that work was definitely not delivered.

**The right failover objective** is not "bring the manager back up as fast as possible," but:

> After recovery, every valid unit of work is processed to a verified final outcome, and no business side effect is lost or applied multiple times unintentionally.

This is an *effectively-once* business-layer objective over transport that may follow **at-least-once** delivery—not a claim that the broker + Spring Batch automatically provide end-to-end exactly-once semantics.

## 2. Two Different Distribution Models

| Property | Remote Partitioning | Remote Chunking |
| --- | --- | --- |
| Manager sends | `StepExecutionRequest` per partition | `ChunkRequest<T>` per chunk |
| Each request represents | One worker `StepExecution` | One chunk read and grouped by manager |
| Worker reads source data? | Yes, according to the partition's `ExecutionContext` | Usually no; items are sent by manager |
| Recovery metadata | `JobRepository` holds `StepExecution` and context for **each partition** | Manager step and reader checkpoint; chunk request/reply protocol |
| Worker returns | `StepExecution` via reply channel or manager polls repository | `ChunkResponse` for manager to aggregate contributions |
| Crash mid-dispatch | Some partitions have metadata but never received a run command | Some chunks unsent, sent, or committed without manager recording them |
| Characteristic risks | Duplicate `StepExecutionRequest`, orphan partitions, split-brain | Lost replies, duplicate chunks, reader checkpoint out of sync with remote writes |

In **remote partitioning**, `MessageChannelPartitionHandler` dispatches `StepExecutionRequest` messages and supports collecting results via **reply aggregation** or **`JobRepository` polling**. In **remote chunking**, `ChunkMessageChannelItemWriter` serves as the manager-side writer sending chunked items and awaiting worker contributions. The two protocols cannot be swapped merely by changing queue names.

## 3. Overall Diagram: Three Places Storing "Truth"

```mermaid
flowchart LR
    subgraph M["Manager process"]
        P["PartitionStep / Partitioner"] --> S["Create StepExecution"]
        S --> O["Publish request"]
        A["Receive reply or poll status"]
    end
    S --> JR[("JobRepository: batch state")]
    O --> RQ[("Broker request queue")]
    RQ --> W["Worker processes"]
    W --> DB[("Business DB / side effects")]
    W --> JR
    W --> PQ[("Broker reply queue")]
    PQ --> A
    JR --> A
```

These three places hold **three separate truths**, not a single default distributed transaction:

- **`JobRepository`:** `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`, statuses, and checkpoints. The existence of a `StepExecution` **does not prove** the request entered the broker.
- **Broker:** queued messages, in-delivery messages, ACKs, redeliveries, pending replies, or DLQs. A publisher confirm **does not prove** the worker committed business writes.
- **Business store / external systems:** committed rows, dispatched payments/emails/events. `StepExecution=COMPLETED` does not inherently prove external side effects applied strictly once.

**Blind spot to address:** there is no automatic shared transaction spanning `JobRepository` and RabbitMQ/JMS; nor is there a default shared transaction bridging broker ACKs, worker DB transactions, and external APIs. Recovery must handle every case where only **a subset of these stores knows the outcome**.

## 4. Timeline: 12 Partitions, Manager Sends Only 5

Suppose the manager processes 1.2 million invoices, split into 12 fixed ID-range partitions:

```text
JobExecution ID: 4200
Worker step:     invoiceWorker
Partition keys:  partition00..partition11
Grid size:       12

T0 - JobRepository holds 12 StepExecution records + contexts
T1 - Publish requests for partition00..partition04
T2 - Workers process partition00 and partition01
T3 - Manager crashes before publishing partition05..partition11
T4 - Workers finish partition02..partition04
T5 - Operator detects job/manager is no longer alive
```

```mermaid
sequenceDiagram
    participant M as Manager
    participant JR as JobRepository
    participant B as Broker
    participant W as Workers
    M->>JR: Save 12 partition StepExecutions
    loop Partition 00..04
        M->>B: StepExecutionRequest
    end
    B->>W: Deliver requests 00..04
    W->>JR: Update results for some partitions
    Note over M: Crash before sending 05..11
    Note over B: No requests 05..11
    Note over JR: Contains metadata for all 12 partitions
    W->>JR: Surviving workers continue committing
```

**You cannot look only at `BATCH_STEP_EXECUTION` to determine whether requests 05..11 reached the broker.** Likewise, an empty request queue does not mean all partitions finished: messages may already have been consumed/ACKed by workers or may never have been published.

When the manager dies, active workers **can keep running** as long as their processes, the broker, DB, and infrastructure stay up. Therefore, "manager down" and "all workers stopped" are two separate events.

## 5. Failure Window and Recovery Decision Matrix

| Where Manager Dies | What Could Be True | What Must Not Be Assumed | Investigation Direction |
| --- | --- | --- | --- |
| Before creating `JobExecution` | No metadata exists yet | No side effects from another launch attempt | Search by identifying job parameters |
| After creating execution, before partitioning | Job may be `STARTED` with no child executions | It is safe to auto-relaunch immediately | Check status, live workers, restart eligibility |
| After saving all partitions, before publish | `StepExecution`s exist but queue has no requests | `STARTED` means workers are executing | Dispatch audit / broker / logs |
| Partial publish | Some workers committed; others never received work | Re-sending *everything* will not duplicate | Reconcile per partition, idempotent writer |
| Send timeout with unknown confirm | Broker **may have received** | "Send failed" = definitely unpublished | Publisher confirms/returns, outbox, consumer evidence |
| Fully published, no replies received | Workers may be running or finished | No reply = no commit | Repository, reply queue, business reconciliation |
| Replies arrived, before manager aggregated | Workers produced results, manager `FAILED/STARTED` | Counting replies alone suffices | Correlation, duplicates, stale replies, polling |
| After manager committed state, before scheduler ACK | Batch may already be `COMPLETED` | Scheduler timeout = need fresh job run | Query `JobExecution` before relaunching |

A recovery strategy should **never** be a blind loop saying "on timeout, resend all requests." Combine accurate batch state checks with business idempotency whenever messages may be redelivered.

## 6. Three Levels of Identity on Restart

Spring Batch uses these concepts:

- **`JobInstance`:** job name + *identifying* `JobParameters`; one logical processing run.
- **`JobExecution`:** a single attempt to execute the job. Restarting the right `JobInstance` can create a new `JobExecution`.
- **`StepExecution`:** an execution of a step; in remote partitioning, this includes child step executions per partition.

```text
JobInstance: invoiceJob(batchDate=2026-11-26, sourceSnapshot=S42)
  JobExecution #4200: STARTED/FAILED when manager crashed
    invoiceWorker:partition00   COMPLETED
    invoiceWorker:partition01   COMPLETED
    invoiceWorker:partition02   STARTED
    invoiceWorker:partition03   STARTED
    invoiceWorker:partition04   STARTED
    invoiceWorker:partition05..11  never executed

  JobExecution #4201: a valid subsequent restart
    Must reconcile completed partitions against remaining work
```

**Note:** this table illustrates plausible states, not an actual dump or a claim that Spring Batch creates a new execution automatically upon container restart. Some `STARTED` records may be orphaned by a crash; `JobOperator.restart(...)` may reject an execution still marked as running. You must have a procedure to **verify old workers stopped, reconcile state, and restart validly**.

If an operator alters an identifying parameter with a new timestamp, the next run becomes a **different `JobInstance`**, reprocessing the entire snapshot as a brand-new job. When intending to *resume*, keep the exact identifying parameters of the old instance.

## 7. Remote Partitioning: Nature of Distributing StepExecutionRequest

In Spring Batch Integration 5.2.x, a request carries these core fields:

```java
import org.springframework.batch.integration.partition.StepExecutionRequest;

StepExecutionRequest request = new StepExecutionRequest(
        "invoiceWorker", // Step bean located by the worker
        4200L,           // jobExecutionId
        4305L            // stepExecutionId for one partition
);
```

`StepExecutionRequest` **does not contain the full list of items**. The worker uses `StepExecutionRequestHandler`, `JobExplorer`, and `StepLocator` to look up the `StepExecution` already created by the manager, including its `ExecutionContext` with the partition's primary-key range, file, or tenant bounds.

Example:

```text
StepExecution ID:   4305
StepExecution name: invoiceWorker:partition05
ExecutionContext:
  minId:            500000
  maxIdExclusive:   600000
  snapshotId:       S42
```

This explains why **manager recovery relies on metadata**, yet metadata alone does not tell whether the transport request was published. To track dispatch status such as **"intended to send," "broker confirmed," "worker received,"** you need **additional** logging, audit trails, or an outbox plus reliable events across layers.

### 7.1. What the Worker Must Guarantee

1. Locate the exact `StepExecution` by `jobExecutionId` and `stepExecutionId`.
2. Locate the exact `Step` bean by `stepName`; the worker needs access to the shared `JobRepository`.
3. Read only the `ExecutionContext` range assigned to its partition.
4. Never apply side effects twice if a request is redelivered.
5. If a request is already complete, handle duplicates according to true state and the application's reply/ack protocol.
6. Never manually insert or edit `BATCH_STEP_EXECUTION` to "resolve" a missing request ID.

If workers are still running when the manager crashes, **do not let a standby manager immediately run the same partition in a new execution** before resolving old ownership/workers and already-committed data.

## 8. Manager Configuration: Favoring Repository-Observable State

For remote partitioning, Spring Batch Integration supports:

1. **Reply aggregation:** workers send `StepExecution` over a reply channel; the manager aggregates responses.
2. **Repository polling:** the manager periodically polls `StepExecution` statuses in `JobRepository`; workers do not strictly need to publish separate replies.

Repository polling helps when replies get lost, but **does not automatically ensure never-published requests get re-sent**. The manager still needs to dispatch requests for partitions that must run and have a recovery strategy for mid-dispatch crashes.

Example manager configuration for **Spring Batch 5.2.x**, illustrating the repository polling branch:

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.MessageChannel;

@Configuration
class PartitionManagerConfiguration {

    @Bean
    Step invoicePartitionManager(
            JobRepository jobRepository,
            JobExplorer jobExplorer,
            @Qualifier("invoicePartitioner") Partitioner partitioner,
            @Qualifier("partitionRequests") MessageChannel requests) {
        return new RemotePartitioningManagerStepBuilder(
                    "invoicePartitionManager", jobRepository)
                .partitioner("invoiceWorker", partitioner)
                .gridSize(12)
                .outputChannel(requests)
                .jobExplorer(jobExplorer)
                .pollInterval(5_000)
                .timeout(900_000)
                .build();
    }
}
```

This snippet assumes `JobRepository`, `JobExplorer`, `Partitioner`, and broker-wired `MessageChannel` beans already exist. It **omits** broker/queue setup, serializers, retries, outbox, and worker code; it is not a standalone runnable application. `gridSize(12)` is a **partition count hint** passed to `Partitioner`, not the number of worker processes.

`pollInterval(5_000)` and `timeout(900_000)` are illustrative parameters (in milliseconds). Per the 5.2 Javadoc, `timeout` here applies to **repository polling**; do not confuse it with broker publish timeouts or worker transaction timeouts. A repository timeout does not automatically dispatch missing requests.

**Do not unintentionally mix the two strategies:** if choosing reply aggregation, configure a compatible `inputChannel` and reply routing. If choosing polling, use a shared repository and ensure worker status updates properly; avoid architectures relying on reply queues that risk loss or misrouting after a manager restart.

## 9. Reply Aggregation: If the Manager Dies, Who Holds Pending Replies?

`MessageChannelPartitionHandler` in Spring Batch 5.2 supports receiving replies over a channel and aggregating `StepExecution` outcomes. Some reply-collection state is tied to the **handler/process instance** and does not automatically survive a JVM crash.

```mermaid
sequenceDiagram
    participant M as Manager A
    participant Q as Request queue
    participant W as Worker
    participant R as Reply queue
    participant N as Manager B (post-failover)
    M->>Q: StepExecutionRequest(4305)
    Q->>W: Request 4305
    Note over M: Crash; in-RAM state lost
    W->>R: StepExecution reply 4305
    N->>R: Starts consuming after recovery
    R-->>N: Stale reply (if still durable)
    Note over N: Must filter by execution/owner, never blind-aggregate
```

**Two separate issues**:

- **Reply routing:** replies must reach the manager authorized to aggregate them, especially when multiple `JobExecution`s run concurrently. Do not let two independent managers compete on a single reply queue and ACK each other's messages.
- **Reply state:** pending correlations or in-RAM aggregators **do not migrate automatically** to a new process. Durable broker replies keep messages around, but the new manager needs proper logic to accept or reject them based on state.

In this setup, if the manager died and workers already reached `COMPLETED`, **repository polling** can help observe committed results after recovery. Switching modes across runs must be intentionally designed and verified against your topology and version—never toggle configs ad-hoc mid-`JobExecution`.

## 10. Remote Chunking: Manager Crash Carries Different Risks

Remote chunking uses `RemoteChunkingManagerStepBuilder` and `ChunkMessageChannelItemWriter` to send `ChunkRequest` messages to workers. Unlike remote partitioning, **the reader/checkpoint lives on the manager**, and workers do not necessarily have their own child `StepExecution`.

```mermaid
sequenceDiagram
    participant M as Manager
    participant JR as JobRepository
    participant Q as Broker
    participant W as Worker
    participant DB as Business DB
    M->>Q: ChunkRequest(jobId, seq=71)
    Q->>W: Deliver #71
    W->>DB: Commit output #71
    Note over M: Crash before receiving ChunkResponse
    W->>Q: Publish ChunkResponse #71
    Note over JR: Manager checkpoint may not have recorded outcome
    Note over M: After restart: may re-read/resend #71
```

A `ChunkResponse` carrying `jobId/sequence` aids correlation, yet **does not guarantee exactly-once**. If output #71 already committed and the restarted manager sends the same items in a new request, the worker needs a stable business idempotency key.

Check the following:

- `ChunkMessageChannelItemWriter` maintains state and reply-wait mechanics; when the manager JVM crashes, **do not treat pending in-RAM requests as durable**.
- Where the manager's reader last checkpointed; in-flight chunks may sit in a "sent but unconfirmed" state.
- Broker request/reply queues, ACK boundaries, and redelivery settings; publisher confirms are not business commits.
- Schema/versioning of `ChunkRequest`, `ChunkResponse`, and `StepContribution`; replies from an old attempt may be incompatible with a new execution.
- Worker-side idempotent writers or operation-ID deduplication; never use broker message IDs in place of business keys.

**Do not feed remote partitioning `StepExecutionRequest` messages into a remote chunking worker**, and do not apply a "resend every missing-status `StepExecution`" procedure to chunks, because individual chunks are not child partition `StepExecution`s.

## 11. Why Broker and JobRepository Alone Do Not Give Exactly-Once

Look at the three-action sequence:

```text
(A) Persist Spring Batch metadata
(B) Publish request to broker
(C) Worker commits business side effect
```

Because A and B do not share a transaction, the manager can crash **after A but before B** (work never sent) or **after B before confirming B succeeded** (work potentially sent twice). Because B and C do not share a transaction, the broker can redeliver after C. Therefore:

| Mechanism | What It Helps With | What It Does Not Solve Alone |
| --- | --- | --- |
| Durable request queue | Preserves messages **accepted by the broker** | Records that exist only in `JobRepository` and were never published |
| Publisher confirms | Tells the producer the broker confirmed the publish | Whether a worker processed it or the business DB committed |
| `JobRepository` transaction | Persists job/step metadata consistently | Atomic commit with an external broker |
| Reply aggregation | Receives worker-returned outcomes | Pending replies lost on manager process crash |
| Repository polling | Reads persisted child `StepExecution`s | Re-sending requests that were never published |
| Idempotent writer | Blocks duplicate side effects on replay | Guaranteeing every request gets dispatched |
| Custom outbox | Durably records dispatch intent, retries publish | Exactly-once business effect if the worker isn't idempotent |

**This yields two independent goals:** *no lost work* (at-least-once dispatch) and *no duplicated outcomes* (idempotent business processing). Addressing only one leads either to missing data or duplicates.

## 12. Transactional Outbox for the Manager: Ensuring Dispatch Commands Aren't Lost

An architecture can add a **dispatch outbox** to record "must send this request" in the database before a worker receives it. A separate publisher polls the outbox and dispatches requests, retrying if the manager crashes.

```mermaid
flowchart LR
    A["Partition manager: create StepExecution"] --> JR[("JobRepository")]
    A --> O[("Dispatch outbox: PENDING")]
    O --> P["Outbox publisher / dispatcher"]
    P --> MQ[("Broker")]
    MQ --> W["Idempotent worker"]
    W --> DB[("Business DB")]
    P -. "publish confirmed, mark SENT" .-> O
    O -. "retry PENDING/uncertain" .-> P
```

**Crucial note:** Spring Batch Integration **does not natively write an outbox** when `RemotePartitioningManagerStepBuilder` creates child `StepExecution`s. If you require **atomicity between metadata and outbox**, the application must implement a custom orchestrator/`PartitionHandler` layer, or rely on a reconciliation workflow with explicit contracts. Never simply add an outbox table and assume `StepExecution`s and outbox rows share a transaction automatically.

Example **application-designed** schema (PostgreSQL):

```sql
CREATE TABLE partition_dispatch_outbox (
    dispatch_id          UUID PRIMARY KEY,
    job_execution_id     BIGINT NOT NULL,
    step_execution_id    BIGINT NOT NULL,
    worker_step_name     VARCHAR(150) NOT NULL,
    dispatch_state       VARCHAR(20) NOT NULL DEFAULT 'PENDING',
    publish_attempts     INTEGER NOT NULL DEFAULT 0,
    next_attempt_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_error_code      VARCHAR(100),
    created_at           TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    sent_at              TIMESTAMPTZ,
    CONSTRAINT uq_partition_dispatch
      UNIQUE (job_execution_id, step_execution_id)
);

CREATE INDEX ix_dispatch_pending
    ON partition_dispatch_outbox (next_attempt_at, created_at)
    WHERE dispatch_state = 'PENDING';
```

**`dispatch_state='SENT'` only means the publisher met the defined "send confirmed" criterion**—it does not mean `StepExecution` is `COMPLETED`. Keep worker outcomes in `JobRepository` rather than inventing a synthetic `DONE` flag and treating it as equivalent.

### 12.1. Semantically Sound Outbox Write Flow

1. Create stable partition identities and valid `StepExecution` records.
2. Ensure matching outbox rows exist durably **under the same transactional or reconciliation contract**.
3. Publisher fetches `PENDING` rows with multi-instance contention avoidance.
4. Publish `StepExecutionRequest` with stable headers/idempotency keys.
5. Mark `SENT` only after broker publish acceptance criteria are met (and not unroutable if the broker supports returns).
6. If the publisher crashes between steps 4 and 5, the outbox may republish → **workers must tolerate duplicates**.
7. If a worker or manager crashes, reconcile the outbox against `JobRepository`, the broker, and business state to decide which commands still need sending.

The goal of an outbox is not "strictly one message ever," but **never forgetting a required request**, while keeping replay safe.

## 13. Publisher Failover Without Infinite Duplicate Dispatches

If two outbox publishers poll the same table simultaneously, use claiming/leasing/locking so both do not repeatedly dispatch the same row. Example batch read using PostgreSQL `FOR UPDATE SKIP LOCKED`:

```sql
BEGIN;

SELECT dispatch_id,
       job_execution_id,
       step_execution_id,
       worker_step_name
FROM partition_dispatch_outbox
WHERE dispatch_state = 'PENDING'
  AND next_attempt_at <= CURRENT_TIMESTAMP
ORDER BY created_at, dispatch_id
LIMIT :batchSize
FOR UPDATE SKIP LOCKED;

-- Application records processing ownership per its transaction/lease design.
-- Do not hold DB row locks across a slow network publish call.

COMMIT;
```

Merely running `SELECT ... FOR UPDATE` and **committing before publishing** releases the lock. If publishing happens outside the transaction, use a **persistent claim token/lease** or equivalent mechanism to prevent another publisher from picking up the same row immediately. That belongs to the dispatcher design, not a built-in feature of the SQL snippet.

A common state progression:

```text
PENDING -> CLAIMED(owner, claimVersion, leaseUntil)
CLAIMED -> SENT              if broker confirms + valid route
CLAIMED -> PENDING           if transient error and retries remain
CLAIMED -> QUARANTINED       if payload/schema invalid
CLAIMED -> CLAIMED (new owner, incremented claimVersion) when lease expires
```

**Fencing** via `claimVersion` stops a stale worker/publisher from marking `SENT` after losing ownership. However, it cannot recall a publish the old publisher already put on the wire: two messages with the same operation key may still arrive. Worker and business-store deduplication remain the final safeguard.

### 13.1. Publisher Confirms Are Not Consumer ACKs

In RabbitMQ, publisher confirms verify the broker accepted a publish per confirm mode; **consumer ACKs** confirm delivery on the worker side. Neither confirms that business side effects committed strictly once. If a publish is unroutable, handle returns/mandatory flags and routing keys per your topology—do not check a single confirm callback alone.

With retries and backoff, avoid high-rate bursts right after a broker outage; apply retry caps, jitter, and alerts. When republishing, preserve the exact **`jobExecutionId`, `stepExecutionId`, and `workerStepName`** matching the persisted execution—never fabricate new IDs by constructing arbitrary values.

## 14. Split-Brain: Two Managers Both Think They Own the Job

After Manager A loses network connectivity without dying, the orchestrator may spin up Manager B. If A regains connectivity, **both A and B may coordinate** the same `JobInstance` or queue simultaneously.

```mermaid
flowchart TD
    J["JobInstance / execution needing failover"] --> E["Manager election / owner lease"]
    E --> A["Manager A: owner epoch 18"]
    E --> B["Manager B: owner epoch 19"]
    A --> O[("Outbox / broker")]
    B --> O
    O --> W["Workers + business idempotency"]
    W --> DB[("Business DB")]
```

**Leader election or leases alone are insufficient.** If A already published requests before losing authority, those commands can still reach workers. If A retains background threads/network queues and publishes after B takes over, you need fencing or owner-epoch validation wherever operations can be gated.

| Layer | Control |
| --- | --- |
| Job scheduling | Single owner/launcher per `JobInstance` to prevent duplicate launches |
| Manager dispatch | Lease/leader election, fencing tokens, publisher ownership |
| Broker | Route each delivery once, while supporting redelivery |
| Worker | Check execution state, per-operation idempotency |
| Database | Unique business keys, transactions, and conditional updates |
| Reply handler | Distinguish old vs. new executions; avoid ACKing another manager's replies |

Never use `synchronized` or in-JVM locks as a **cross-node exclusivity guard**. If implementing an owner lease in a database, explicitly design **TTL, clock behavior, fencing, transactions, and post-network-partition recovery**. Never manually flip a `STARTED` `JobExecution` status in SQL just to let a new manager start immediately.

## 15. Worker Idempotency: Prerequisite for Safe Re-Dispatch

A manager crash leaves "was it published?" uncertain. Consequently, the practical approach is **allowing controlled republishing** while protecting side effects on the worker.

Example updating invoices by business ID:

```sql
CREATE TABLE invoice_result (
    snapshot_id       VARCHAR(100) NOT NULL,
    invoice_id        BIGINT NOT NULL,
    normalized_amount NUMERIC(18,2) NOT NULL,
    processed_at      TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_id, invoice_id)
);
```

```sql
INSERT INTO invoice_result (
    snapshot_id, invoice_id, normalized_amount
) VALUES (
    :snapshotId, :invoiceId, :normalizedAmount
)
ON CONFLICT (snapshot_id, invoice_id)
DO UPDATE SET normalized_amount = EXCLUDED.normalized_amount;
```

This is a **PostgreSQL example** assuming deterministic calculation over a snapshot. When the same invoice is reprocessed, no extra row is created; however, if the business operation is "credit balance" or "execute payment," a simple `UPSERT` is insufficient. You need a unique operation key + transactional deduplication, or an idempotency key honored by the target system.

**Do not choose broker `messageId` as the deduplication key**: when the manager outbox republishes, the message ID can change even for the same partition/chunk. For partitioning, an operation key might combine `snapshotId + invoiceId + operationType`; chunking likewise requires durable item/business keys rather than message `sequence` alone.

## 16. Never Change Partition Identity on Failover

Suppose the initial run uses:

```text
partition00: [0, 100000)
partition01: [100000, 200000)
partition02: [200000, 300000)
...
partition11: [1100000, 1200000)
```

Manager B fails over and generates `partition00..partition23` with smaller ID ranges **under the same `JobInstance`** without an explicit migration plan. The system loses the ability to reconcile completed child `StepExecution`s against remaining work.

**Must remain consistent:**

1. Identifying `JobParameters` to restart the right `JobInstance`.
2. Data source snapshot/cutoff, even if the DB changes while the manager is down.
3. Non-overlapping partition keys and data boundaries.
4. Worker step name; `StepExecutionRequest.stepName` must match `StepLocator`.
5. `ItemStream` names/logic and checkpoints, if readers maintain state.
6. Stable query ordering / primary key so paging readers do not skip rows on restart.

If the business decides to alter the data-splitting strategy, perform a **reconciled repartition/reprocess run** or a new `JobInstance` with designed idempotency—do not disguise key changes as an equivalent failover.

## 17. Prerequisites to Restart a JobInstance After a Manager Crash

The restart procedure begins not by clicking "restart," but by **verifying state**:

1. **Fencing:** verify the old manager no longer holds dispatch authority, and determine whether old workers are still alive.
2. **Metadata:** read `JobExecution`/`StepExecution` statuses; classify `COMPLETED`, `FAILED`, `STOPPED`, `STARTED`, `UNKNOWN`.
3. **Broker:** inspect ready/unacked request counts, reply backlogs, DLQs, publisher confirms, and queue bindings.
4. **Business:** reconcile committed outputs, operation keys, and external side effects.
5. **Root cause:** fix broker outage, connection exhaustion, OOM, DB locks, or misconfiguration.
6. **Restart eligibility:** confirm the execution is restartable per API/framework rules; never launch the same `JobInstance` while an execution is genuinely still running.
7. **Recovery:** invoke `JobOperator.restart(failedExecutionId)` or launch with exact identifying parameters per your orchestration design.
8. **Observation:** verify incomplete partitions finish and completed partitions do not repeat side effects.

Example using `JobOperator` **after restart prerequisites have been verified by an operator**:

```java
import org.springframework.batch.core.launch.JobOperator;

public final class JobRecoveryService {
    private final JobOperator jobOperator;

    public JobRecoveryService(JobOperator jobOperator) {
        this.jobOperator = jobOperator;
    }

    public Long restartAfterReconciliation(long failedExecutionId)
            throws Exception {
        // Caller must guarantee the old manager is fenced,
        // old workers are not contending, and state permits restart.
        return jobOperator.restart(failedExecutionId);
    }
}
```

**Never manually update `BATCH_JOB_EXECUTION.STATUS` or `BATCH_STEP_EXECUTION.STATUS` with SQL to "unlock" and rerun.** Metadata links contexts, execution IDs, and checkpoints; incomplete edits risk split-brain or data corruption. Abandoned `STARTED` executions need a dedicated recovery runbook; the Java method above does not solve that state by itself.

## 18. Runbook for a Manager Dying During Partial Publish

### Step 1 — Isolate and Collect Evidence

Record `jobInstanceId`, `jobExecutionId`, identifying parameters, `managerStepExecutionId`, crash timestamp, and process IDs. Ensure no concurrent manager is publishing for the same logical job.

### Step 2 — Inspect Metadata State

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

```sql
SELECT STEP_EXECUTION_ID,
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
ORDER BY STEP_EXECUTION_ID;
```

Note: these queries are **read-only observations**, not status-mutation commands. For partitioning, inspect `STEP_NAME` values like `invoiceWorker:partition05` and their contexts. A `StepExecution` not yet `COMPLETED` **does not prove** the message was never sent.

### Step 3 — Reconcile Transport

Inspect ready/unacked request queues, consumer counts, reply queues, DLQs, publisher returns/confirms, and dispatcher outbox state (if used). Never infer completion from a zero queue depth: workers may have consumed messages, messages may never have been published, or they may sit in a DLQ.

### Step 4 — Reconcile Business State

Compare committed IDs against the input snapshot. For aggregate calculations, check totals/checksums as well to catch incorrect values alongside missing/duplicate rows. Inspect external APIs and outboxes separately.

### Step 5 — Select Recovery Path

| Finding | Action |
| --- | --- |
| Manager dead, workers still processing validly | Avoid overlapping failover; observe and establish ownership before restarting |
| Some partitions `COMPLETED`, others never ran | Restart via Spring Batch mechanisms once state allows, preserving partition identity |
| Outbox `PENDING` rows exist for a still-valid execution | Dispatcher holding claim/lease may publish per the designed contract |
| Reply lost, yet worker already `COMPLETED` | Use repository polling/reconciliation; do not blindly rerun side effects |
| Request in "unknown publish" state | Do not guess; rely on at-least-once retry with idempotent writer and audit |
| Messages from old execution remain in queue | Classify as stale; do not blindly ACK/purge and destroy reconciliation evidence |
| Orphan `STARTED` execution | Confirm no live process remains, run valid recovery steps before restarting |

### Step 6 — Verify and Close the Incident

Close the incident only when final data shows zero missing/duplicate business keys, `JobExecution` has a valid terminal state, and no unreconciled requests/replies remain under policy. Retaining audited messages with TTL/retention for forensics is acceptable rather than forcing every physical queue strictly to 0.

## 19. Observability: Pinpointing the Exact Dropped Dispatch Stage

Each request should carry **trace/correlation** across manager, broker, and worker:

```text
event=partition_prepared
jobExecutionId=4200
stepExecutionId=4305
stepName=invoiceWorker
partitionKey=partition05
snapshotId=S42

event=request_published
jobExecutionId=4200
stepExecutionId=4305
dispatchId=2fdc...    # Example ID
publishConfirmed=true

event=worker_started
jobExecutionId=4200
stepExecutionId=4305
workerId=worker-03

event=worker_completed
jobExecutionId=4200
stepExecutionId=4305
status=COMPLETED
```

These events are an **application logging convention**, not built-in Spring Batch logs with these exact fields. Protect PII and avoid logging raw requests containing sensitive data.

Key metrics to track:

| Metric | Alert / Investigation |
| --- | --- |
| Created partitions vs. confirmed dispatches | Gap between metadata and broker |
| Unfinished `StepExecution`s and age | Long-lived orphan/in-flight needing reconciliation |
| Ready/unacked requests, redeliveries, DLQ | Slow workers, crashes, or poison messages |
| Unreconciled/stale/duplicate replies | Routing errors, manager crash, or restart |
| Outbox `PENDING/CLAIMED/SENT` and oldest age | Stalled dispatcher or stuck leases |
| Manager process restarts, leader epoch changes | Split-brain or ownership handoffs |
| Business applied/duplicate-suppressed counts, reconciliation drift | Missing or duplicated business results |
| DB connection waits, lock time, CPU/GC | Resource bottlenecks causing cascading crashes |

**Avoid high-cardinality labels:** do not attach per-`jobExecutionId`/`stepExecutionId` metric labels across millions of partitions. Keep fine-grained IDs in logs/traces and aggregate metrics by job type, worker pool, and result type.

### 19.1. Alerting on "Manager Crashed While Workers Are Still Running"

Build a dashboard displaying together:

- Current manager owner/lease/epoch and liveness.
- Active worker consumer count and partition age.
- Unfinished `JobExecution` and `StepExecution` counts.
- Queue ready/unacked counts and outbox backlog.
- Business commit throughput.

**Do not treat `STARTED` as a heartbeat**; an execution can stay `STARTED` after an abrupt process death. Combine application-designed process heartbeats/leases with DB activity signals.

## 20. Performance and Limits When Hardening Failover

Durable queues, outboxes, confirms, and audits increase reliability at a cost:

| Component | Benefit | Cost / New Bottleneck |
| --- | --- | --- |
| Outbox row per partition | Durable dispatch intent | DB writes + indexes + cleanup |
| Publisher confirms | Confirms broker acceptance | In-flight confirms, latency, retries |
| Repository polling | Decouples from reply loss | Frequent `JobRepository` queries |
| Durable reply queues | Preserves replies across crashes | Storage, ACK boundaries, stale messages |
| Idempotency table/unique key | Prevents duplicate side effects | Row locks, transaction contention |
| Leader lease/claim | Curbs split-brain dispatch | Fencing logic, lease expiry, clock skew |

Example: 1.2 million rows, 12 partitions, 4 worker processes × 2 consumers ⇒ nominal max concurrency around **8 partitions**; `gridSize=12` does not spawn 12 workers. If partitions are huge, workers run for minutes keeping requests unacked longer; if partitions are tiny (e.g., 12,000 partitions), metadata/queue/outbox overhead can outweigh parallelism gains.

Tuning guidelines:

1. Separate **partition count** from **worker concurrency**; never change both at once during benchmarks.
2. Measure p95/p99 dispatch latency, worker duration, time-to-detect-manager-failure, and time-to-recover.
3. Rate-limit outbox publishing and broker prefetch; avoid burst-replaying thousands of requests right after an outage.
4. Balance repository polling frequency against DB load and failure-detection SLAs.
5. Reduce business DB hotspots using business-key partitioning and idempotent writers.

Optimize operational targets around **validly committed throughput**, meaningful RTO/RPO, and zero missing/duplicate records—not raw requests published per second.

## 21. Failure Injection: Proving Failover Truly Works

Simply testing "stop manager and start it again" is not enough. Build a test environment with **a real broker, shared metadata DB, independent workers**, and a deterministic input snapshot. Example: 120,000 invoices, 12 non-overlapping partitions, at least two workers:

1. **Crash before metadata commit:** kill manager before creating child `StepExecution`s; verify restart does not create duplicate children.
2. **Crash after metadata save, before publish:** verify no partition is forgotten and no manual `BATCH_*` edits are needed.
3. **Crash after 5/12 requests:** record exact processed vs. unprocessed partitions and post-recovery outcomes.
4. **Publish timeout with unknown outcome:** broker receives while manager gets no confirm; test safe replay of the same request.
5. **Crash after full publish while workers run:** ensure the new manager does not run the same partition before old workers stop.
6. **Worker commits before reply:** manager crashes then job restarts; idempotent writer prevents duplicate side effects.
7. **Two split-brain managers:** simulate A's lease expiring while A still has a publishing thread; verify fencing and worker dedupe.
8. **Late replies:** ensure stale replies do not get recorded against a new attempt's `JobExecution`.
9. **Dispatcher crash after publish before marking SENT:** outbox replays without duplicating business outcomes.
10. **Poison message:** schema-invalid payload routes to DLQ without triggering a retry storm that stalls the job.
11. **Broker restart:** verify queue durability, reconnects, publisher confirms, DLQ, and response routing.
12. **Stress test:** vary concurrency 2/4/8/16 on a fixed dataset; measure metadata DB/outbox contention and RTO.

### Final Invariants That Must Hold

```text
Input unique invoice IDs             = 120,000
Output unique invoice IDs            = 120,000
Missing business IDs                 = 0
Duplicate committed business effects = 0
Unexpected partition overlap         = 0
Unknown dispatches after closing     = 0 (per reconciliation policy)
Final job status                     = COMPLETED after valid recovery
```

These are **test pass criteria**, not observed run numbers. For monetary calculations, add snapshot-scoped sums/checksums. Whenever a side effect sits outside the DB transaction, verify the target system and operation idempotency rather than checking `WRITE_COUNT` alone.

## 22. Common Pitfalls and How to Fix Them

| Pitfall | Real Problem | Replace With |
| --- | --- | --- |
| "Manager died, so rerun with a new timestamp" | Creates a new `JobInstance`, risking full rerun | Restart the original instance after reconciliation |
| "Child `StepExecution` exists, so request was sent" | Metadata holds no broker delivery receipt | Dispatch audit/outbox + broker evidence |
| "Queue is empty, so work is done" | Messages may be unsent or still unacked | Repository + request audit + business data |
| "Publisher confirm means worker processed it" | Confirm only reflects broker publish | Check `StepExecution` / business commits |
| "Resend everything to avoid losing work" | Duplicate side effects | Controlled replay + idempotency |
| "Repository polling eliminates lost-dispatch risk" | Polling only reads worker state | Recovery for never-published requests |
| "Durable reply queue means durable pending state" | State in manager RAM can be lost | Correlation/reconciliation and ACK boundaries |
| "Leader lease guarantees no two managers" | Split-brain when lease expires while old owner still runs | Fencing + worker idempotency |
| "Run SQL `STATUS=FAILED` to restart fast" | Can run concurrently with old worker and corrupt checkpoints | Ownership verification runbook + valid APIs |
| "Change partition keys to rebalance after crash" | Breaks alignment with prior metadata | Keep snapshot, keys, and bounds on restart |
| "Just add `synchronized` in the manager" | Does not coordinate across JVMs | DB lease / unique key / fencing |
| "Check `JobExecution=COMPLETED` only" | External side effects may be duplicated or lost | Reconcile business keys / snapshot |

## 23. Self-Check Questions

**Q1.** Manager creates 12 `StepExecution` records, publishes only 5 requests, and dies. Can we assert the remaining 7 partitions entered the broker?

**Answer:** No. `JobRepository` records execution existence/status, not broker publish confirmation; you need outbox/broker evidence and restart-based recovery.

**Q2.** Manager calls publish, times out, and crashes. Does a publish timeout prove the broker never received the message?

**Answer:** No. The broker may have received it while the confirm was lost. Design at-least-once retries paired with idempotent workers.

**Q3.** Why doesn't repository polling automatically fix partitions that were never dispatched?

**Answer:** Polling only observes `StepExecution` state; it does not create or resend a request lost prior to the broker without proper dispatch/restart recovery logic.

**Q4.** If a worker already committed a partition and the manager crashes before receiving the reply, should all side effects of that partition immediately rerun?

**Answer:** No. Inspect `StepExecution`, business state, and reply routing; if replaying a request, rely on idempotency and ownership checks to avoid double-writing.

**Q5.** Does an outbox row marked `SENT` prove the partition is `COMPLETED`?

**Answer:** No. Under the contract, `SENT` only means the broker confirmed the publish, not that the worker committed outputs.

**Q6.** Managers A and B both run because a lease expired while A was still alive. Does `synchronized` inside each process solve split-brain?

**Answer:** No. `synchronized` does not coordinate across JVMs; use ownership/fencing and idempotent workers.

**Q7.** In remote chunking, does a worker necessarily get a separate `StepExecution` for each `ChunkRequest`?

**Answer:** No. The manager tracks reader/step progress while workers process `ChunkRequest`s; metadata mechanics differ from remote partitioning.

**Q8.** When the manager crashes, why doesn't `STARTED` in the metadata table prove a worker is still running?

**Answer:** A process can terminate ungracefully before updating status. Combine metadata, liveness signals, broker delivery state, and DB activity.

## 24. References

- [Spring Batch 5.2 — Spring Batch Integration: Remote Partitioning](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): reply aggregation and repository polling strategies.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): remote chunking, partitioning, and recovery.
- [Spring Batch 5.2.2 API — MessageChannelPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/MessageChannelPartitionHandler.html): dispatching `StepExecutionRequest`, receiving replies or polling the repository, timeouts.
- [Spring Batch 5.2.2 API — RemotePartitioningManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html): `partitioner`, `outputChannel`, `inputChannel`, `jobExplorer`, `pollInterval`, `timeout`.
- [Spring Batch 5.2.2 API — StepExecutionRequest](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): payload required to execute a partition.
- [Spring Batch 5.2.2 API — ChunkMessageChannelItemWriter](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/integration/chunk/ChunkMessageChannelItemWriter.html): chunk request/reply, `maxWaitTimeouts`, and `throttleLimit`.
- [Spring Batch 5.2 — Job Restartability](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html): `JobInstance` and restart principles.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): restarting job executions from metadata.
- [Spring AMQP — AmqpTemplate / Correlated Publisher Confirms and Returns](https://docs.spring.io/spring-amqp/reference/amqp/template.html): publisher confirms, publisher returns, `CorrelationData`, and unroutable messages.

**Key takeaway:** When **a manager crashes mid-dispatch**, you can end up with **persisted metadata for unsent requests**, sent requests with unknown confirms, or committed workers whose replies the manager never accepted. No single data store tells the whole story. Safe failover requires combining **`JobRepository` + broker/dispatch evidence + business state**, preserving **partition identity and snapshots**, preventing **split-brain**, allowing **at-least-once dispatch with idempotent workers**, and restarting jobs only after verifying valid execution and ownership state. Success means **zero missed work and zero duplicated business side effects**—not merely bringing the manager back up.

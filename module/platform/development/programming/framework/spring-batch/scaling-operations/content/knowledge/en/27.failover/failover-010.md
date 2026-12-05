# Distributed Incident Recovery Runbook in Spring Batch

A Spring Batch job is processing ten million transactions using 24 partitions across multiple workers. Mid-batch-window, the manager restarts, the broker loses connectivity, one worker has already written data successfully while **its reply hasn't reached the manager**, and `JobRepository` still shows several `StepExecution`s in `STARTED` state. Creating a new `JobInstance` with a different `run.id` risks duplicate data processing; waiting indefinitely misses the SLA.

A **distributed incident recovery runbook** is a predefined sequence of steps to **detect → isolate → block duplicate processing → gather evidence → reconcile outcomes → recover → verify outputs**. It is not "click retry job" whenever a timeout appears. Specifically, **a lost response or missing ACK does not prove a business transaction didn't commit**.

This lesson belongs to the **Failover** chapter of module `SPRING_BATCH_SCALING_OPERATIONS`: scaling Spring Batch through multi-threaded steps, parallel steps, partitioning, remote partitioning, remote chunking, and distributed topologies while maintaining thread safety, retry/restart, and resource-aligned operations. Examples target Spring Batch 5.x with a JDBC `JobRepository`, PostgreSQL, and a redelivery-capable broker. Actual transaction, ACK, retry, and failover behavior must be verified on your deployed version and middleware.

> **Rule number one:** Never launch a new execution until you prove **the old worker/manager can no longer produce side effects** or have **fencing and idempotency** blocking duplicate effects.

## 1. Scope and Objectives of the Runbook

A successful incident recovery must satisfy:

1. **Safety:** never let two workers concurrently own the same partition/operation against policy.
2. **Data integrity:** drop zero items and never duplicate business operations that must be unique.
3. **Restartability:** `ExecutionContext` and metadata remain accurate enough to rerun via Spring Batch's lifecycle.
4. **Liveness:** processing can resume or fail cleanly under control, never remaining stuck indefinitely in "running."
5. **Auditability:** explain who authorized stopping/replaying and based on which evidence.

| Metric | Operational Meaning | Common Misconception |
| --- | --- | --- |
| **RTO** | Target time to restore processing capability | Not necessarily identical to total job completion time |
| **RPO** | Scope of checkpoints/state needing recovery or replay | Does not permit silently losing business transactions |
| **Batch SLA** | Deadline to finish required data volume | May differ from RTO |
| **Fencing** | Blocking old owners from writing after ownership transfers | Does not undo already-committed side effects |
| **Idempotency** | Replay does not generate duplicate business effects | Does not eliminate checkpoint or reconciliation needs |

In batch jobs, effective RPO can be **the items reprocessed from an older checkpoint**; those items still must be handled safely by the writer if already committed before the crash.

## 2. Understand Topology Before Recovering

```mermaid
flowchart LR
    TR["Scheduler / JobLauncher"] --> M["Manager"]
    M --> JR["JobRepository / JobExplorer"]
    JR --> MDB[("Metadata DB")]
    M --> Q["Broker request / reply"]
    Q --> W1["Worker A"]
    Q --> W2["Worker B"]
    Q --> W3["Worker N"]
    W1 --> DEST[("Business DB / External API")]
    W2 --> DEST
    W3 --> DEST
    W1 -.->|Remote partition metadata if needed| JR
    W2 -.->|Remote partition metadata if needed| JR
```

**Remote partitioning:** Manager creates partitions and `StepExecution`s; workers run partition steps and, in the common setup, access a **shared `JobRepository`**. Inspecting **partition IDs / `StepExecution` IDs** and worker states sits at the heart of the runbook.

**Remote chunking:** Manager typically owns the reader, logical `StepExecution`, and checkpoints; workers receive `ChunkRequest`s, process/write, and return `ChunkResponse`s. There is no "each chunk is its own `StepExecution`" rule. Inspect **request/reply correlation, reader checkpoints, broker deliveries, and business operation keys** to evaluate replay safety.

**Local partitioning / parallel flows:** May involve no broker, yet still produce stale state upon JVM death, datasource outages, pool exhaustion, or one flow finishing while a sibling stalls.

## 3. Incidents That Must Be Classified Properly

| Incident | Symptoms | Common Recovery Mistake |
| --- | --- | --- |
| Manager crash | `JobExecution` `STARTED`, nobody aggregating replies | Resending all partitions while workers still run |
| Worker crash | `StepExecution` `STARTED`, chunk/partition stops progressing | Assuming no side effects committed |
| Broker outage | Rising lag, request/reply timeouts, redeliveries | Purging queues and resending everything |
| `JobRepository` DB outage | Cannot save checkpoints or statuses | Deleting metadata or creating a new `JobInstance` |
| Business DB deadlock / outage | Writer rollbacks, lock waits, Hikari pending threads | Raising threads/pools/`retryLimit` unboundedly |
| External API outage | HTTP 429/503, response timeouts, resets | Retrying POST without idempotency |
| Network partition | Manager sees worker lost while worker keeps writing | Split-brain and dual writers |
| Version / schema mismatch | Reader/worker fails to deserialize context/messages | Replaying altered payload schemas without migration |
| Poison input | Same item fails repeatedly | Infinite retries blowing the batch window |
| Stale process / resource leak | Thread holds DB/API connection too long | Treating old `LAST_UPDATED` as a dead worker |

**Unknown outcome means do not auto-replay**, particularly for money transfers, financial state changes, or published events that partners may already have recorded.

## 4. Five Invariants to Preserve Across Every Failover

- **Identity:** `JobInstance` is defined by job name and **identifying `JobParameters`**, not by an execution ID or start date.
- **Ownership:** At any instant, only the authorized owner may mutate a partition/operation when logic disallows concurrency.
- **Durability:** An item is complete when its business effect commits per target rules—not merely when a message was sent.
- **Checkpoint:** `ExecutionContext` holds sufficient recovery data tied to a stable source snapshot/range.
- **Reconciliation:** Expected input keys, committed operation keys, skips, and unknown outcomes can be cross-checked.

Never invent a fresh identifying `run.id` just to bypass `JobExecutionAlreadyRunningException` or `JobInstanceAlreadyCompleteException`. That creates **a different `JobInstance`** and can double-run the same business date even when metadata is intact.

## 5. Severity Levels and Coordination Authority

| Reference Level | Signals | Action Direction |
| --- | --- | --- |
| **SEV-1** | Risk of duplicate/missing critical data, split-brain, unknown side effects | Block admission, fence, coordinate DBA and business owners |
| **SEV-2** | Multiple workers failing or job nearing SLA breach, no data corruption observed yet | Contain, gauge remaining SLA, controlled recovery |
| **SEV-3** | Single partition error; idempotency and restart verified | Bounded retry/restart, monitor |
| **SEV-4** | Brief warning without correctness or schedule impact | Collect baseline, schedule follow-up investigation |

For SEV-1, assemble an **incident commander**, Spring Batch owner, broker operator, DBA/business data owner, and business representative if data risk exists. Never automate out-of-band API mutations, queue purges, or unknown-outcome resolution without review.

## 6. Phase 0: Freeze New Load Without Blindly Killing Workers

Immediately upon detection:

1. Record job name, identifying parameters, `JobExecution` ID, step/partition IDs, source revision, timestamp, and SLA.
2. **Temporarily block schedulers/triggers from launching new executions** for the impacted business run.
3. Preserve broker queues/DLQs, pending replies, consumer offsets, and logs. Do not purge or manually ACK.
4. Halt uncontrolled deployments or auto-scaling that could spawn extra side-effecting workers.
5. **Drain** actively committing workers if safe; if ownership must move, enforce verified fencing/termination first.
6. Never edit schemas/`BATCH_*` tables, bump `run.id`, or reset offsets/checkpoints.
7. Snapshot metrics and open an incident record with a named decision-maker.

`JobOperator.stop(executionId)` (if used) is a **cooperative stop request**; it does not guarantee instant cancellation of in-flight HTTP calls or independent remote workers. Verify actual termination and side-effect outcomes.

## 7. Phase 1: Gather Correlated Evidence Across Systems

| Source | Evidence to Capture |
| --- | --- |
| Scheduler | Trigger/event ID, business date, launch count, leader epoch |
| Manager | `JobExecution` ID, partition list, request/reply IDs, process version |
| Worker | Worker instance, partition/`ChunkRequest` ID, operation key, attempts |
| Broker | Queue/topic, group, unacked/lag, delivery attempts, DLQ, retention |
| Metadata DB | Job/Step statuses, timestamps, counters, `VERSION`, checkpoints |
| Business DB | Operation IDs, unique constraints, committed rows |
| External API | Idempotency key, request correlation, status queries, remote outcomes |
| Infrastructure | Process/pod restarts, OOMs, network partitions, DB leader changes |
| Metrics | Pool pending/usage, deadlocks, HTTP 429/503s, committed throughput |

Example correlation record:

```text
businessRun       = settlement/2026-11-26
jobExecutionId    = 2142
stepExecutionId   = 7708
partitionName     = settlementWorker:partition07
operationKey      = settlement/2026-11-26/account-009271
chunkCorrelation  = chunk-b17
workerInstance    = worker-a-2
deliveryAttempt   = 2
```

These are hypothetical IDs. **Message IDs are not necessarily idempotency keys:** brokers can mint new IDs on republish, whereas the same business operation must retain an invariant key across restarts.

Never attach high-cardinality business keys or execution IDs to every metric label; keep them in access-controlled structured logs/traces with PII protection.

## 8. Phase 2: Read `JobRepository` Without Editing It Directly

For Spring Batch 5.x JDBC and PostgreSQL, these queries are **read-only**; adjust schema/table prefixes to match your deployment.

### Find `JobExecution`s by Job Name

```sql
SELECT
    ji.JOB_NAME, ji.JOB_INSTANCE_ID, ji.JOB_KEY,
    je.JOB_EXECUTION_ID, je.STATUS, je.EXIT_CODE,
    je.CREATE_TIME, je.START_TIME, je.END_TIME,
    je.LAST_UPDATED, je.VERSION
FROM BATCH_JOB_EXECUTION AS je
JOIN BATCH_JOB_INSTANCE AS ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE ji.JOB_NAME = :jobName
ORDER BY je.JOB_EXECUTION_ID DESC
LIMIT 50;
```

Multiple `JobExecution`s under one `JobInstance` may represent a **valid restart**, not necessarily a duplicate. However, multiple `JobInstance`s with differing identifying parameters can double-process one business date if `run.id` was added carelessly.

### List `StepExecution`s and Counters

```sql
SELECT
    STEP_EXECUTION_ID, STEP_NAME, STATUS, EXIT_CODE,
    VERSION, START_TIME, END_TIME, LAST_UPDATED,
    READ_COUNT, WRITE_COUNT, FILTER_COUNT,
    READ_SKIP_COUNT, PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT, COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

`STATUS='STARTED'` and `END_TIME IS NULL` **prove neither that a worker is alive nor that it is dead**. `LAST_UPDATED` is not a dedicated heartbeat; it can lag during long chunks, slow APIs, or if the JVM died before flushing.

### Query Partitions Belonging to an Execution

```sql
SELECT
    STEP_EXECUTION_ID, STEP_NAME, STATUS,
    READ_COUNT, WRITE_COUNT, COMMIT_COUNT,
    ROLLBACK_COUNT, START_TIME, LAST_UPDATED
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STEP_NAME LIKE :partitionPattern
ORDER BY STEP_NAME;
```

Counters reflect Spring Batch lifecycle state and **cannot prove business operations committed uniquely**, especially when writers invoke external APIs or a database under a different transaction manager.

## 9. `JobExplorer`: Safe Execution-Reading Code Pattern

`JobExplorer` lets applications inspect metadata without mutating status. Spring Batch 5.x:

```java
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;
import org.springframework.stereotype.Component;

@Component
public final class IncidentExecutionInspector {
    private final JobExplorer explorer;

    public IncidentExecutionInspector(JobExplorer explorer) {
        this.explorer = explorer;
    }

    public void inspect(long executionId) {
        JobExecution execution = explorer.getJobExecution(executionId);
        if (execution == null) {
            throw new IllegalArgumentException(
                    "Unknown JobExecution ID: " + executionId);
        }
        System.out.println("jobExecution=" + execution.getId()
                + " status=" + execution.getStatus()
                + " start=" + execution.getStartTime()
                + " end=" + execution.getEndTime());

        for (StepExecution step : execution.getStepExecutions()) {
            System.out.println("stepExecution=" + step.getId()
                    + " step=" + step.getStepName()
                    + " status=" + step.getStatus()
                    + " read=" + step.getReadCount()
                    + " write=" + step.getWriteCount()
                    + " rollback=" + step.getRollbackCount());
        }
    }
}
```

This snippet illustrates API usage only. In production, use structured loggers, auditing, and authorization; avoid dumping full `JobParameters` or `ExecutionContext`s that may contain tokens or PII.

If the metadata DB disconnects and `JobExplorer` queries fail, **never assume no `JobExecution` exists**. Restore connectivity and re-query.

## 10. Evaluating Workers and Broker Alongside Metadata

### Process / Worker

- Is the worker/PID/pod still running, or did it restart as a new instance?
- Are threads writing to DB, awaiting HTTP, blocked on semaphores, or committing?
- Is any request/partition active on **two workers** concurrently?
- Which image/schema/serialization version is the worker running?
- Is there genuine stop/drain/fencing confirmation?

### Broker

- Is the request queued, delivered, or unacked?
- Are queue age, retry/redelivery counts, consumer lag, or DLQ rising?
- Was a reply sent while the manager died before receiving it?
- Did a reply arrive post-timeout and get treated as unknown?
- Does message retention/TTL preserve recovery evidence?

### Metadata and Business Databases

- Is the current primary writable?
- Are Hikari checkout timeouts or long transactions blocking progress?
- Which business operation IDs actually committed?
- Are lock waits, deadlocks, isolation errors, or connection saturation occurring?
- Is metadata checkpointing lagging behind business outputs after a DB restore?

Never replay broker messages while the business database remains down; that only piles up queues and triggers retry storms.

## 11. Recovery Decision Tree

```mermaid
flowchart TD
    A["Distributed batch incident"] --> B["Stop new triggers/dispatches, preserve evidence"]
    B --> C{"Can old worker/manager still write?"}
    C -->|"Yes or unclear"| D["Drain/fence, verify old owner"]
    C -->|"Confirmed no"| E["Read repository + broker + business outputs"]
    D --> E
    E --> F{"Are business outcomes determined?"}
    F -->|"Not yet"| G["Reconcile, lookup status; never blind-replay"]
    F -->|"Yes"| H{"Does lifecycle allow restart?"}
    G --> H
    H -->|"Yes"| I["Restart exact JobInstance, keep identifying params"]
    H -->|"No / UNKNOWN"| J["Escalate, run dedicated recovery workflow"]
    I --> K["Canary, bounded concurrency, idempotent replay"]
    J --> K
    K --> L{"Outputs complete, zero duplicates, valid status?"}
    L -->|"Yes"| M["Close incident and run postmortem"]
    L -->|"No"| N["Halt ramp-up, keep reconciling"]
```

An incident with unknown outcomes or an unfenceable live worker is an **automatic-recovery blocker**. Never "bypass" blockers with SQL `UPDATE BATCH_STEP_EXECUTION.STATUS`.

## 12. Fencing to Prevent Split-Brain

**Split-brain** occurs when a deposed owner can still write after a new owner is appointed. For instance, a network partition makes the new manager see `worker-A` disconnected while `worker-A` keeps issuing HTTP POSTs.

Use monotonically increasing **fencing tokens**:

```text
operation = settlement/2026-11-26/partition07
ownerEpoch 41 -> worker-A (old)
ownerEpoch 42 -> worker-B (new)

Business writer must reject writes with ownerEpoch < 42
when fencing is enforced at the target write resource.
```

A manager-side lease **is insufficient** if writers never validate epochs. Issue and compare tokens via a consistent authority—ideally **atomically at the destination/gateway**. Never use unsynchronized host clocks as fencing tokens.

If an external API does not support fencing, minimize dual-writer risk via stopping/draining old workers, idempotency keys, and reconciliation. Nor does fencing undo side effects committed before the new token took effect.

## 13. Remote Partitioning: Manager Crashes While Workers Keep Running

```mermaid
sequenceDiagram
    participant M as Manager
    participant R as Shared JobRepository
    participant Q as Broker
    participant W as Partition worker
    participant D as Business DB
    M->>R: Create StepExecutions
    M->>Q: Send partition requests
    Q-->>W: Deliver partition07
    W->>D: Commit several chunks
    W->>R: Save ExecutionContext
    Note over M: Manager crashes
    W->>D: May keep writing
    W->>R: Metadata may keep updating
    Note over M,W: Replaying before checking active workers risks duplicates
```

**Recovery sequence:**

1. Stop new dispatches/launches for the same business run.
2. Verify the old manager is dead or fenced—not solely from lost heartbeats.
3. List partition `StepExecution` IDs, statuses, and last checkpoints.
4. Correlate each partition with worker identity, message deliveries, and business operation keys.
5. If a worker is processing safely, consider draining to completion; if transferring ownership, fence first.
6. Restore `JobRepository`/broker health and verify partition ownership.
7. Restart strictly via valid lifecycle, replaying needed partitions with idempotent writers.
8. Reconcile outputs across the full range, not only `COMPLETED` partitions.

In standard remote partitioning, workers and manager share `JobRepository`; keep schemas/prefixes, metadata DB, and transaction managers aligned. Two isolated repositories on two workers never form unified metadata.

## 14. Remote Partitioning: Crashes Across Different Commit Windows

| Crash Window | Likely Metadata State | What Must Be Verified |
| --- | --- | --- |
| Before reading data | Checkpoint unchanged | Did listeners/setup cause side effects? |
| After processor, before writer | Item uncommitted | Did processor call a side-effecting API or only enrich? |
| Inside business transaction | Rolled back or unknown on disconnect | Does target DB hold committed records? |
| After business commit, before separate metadata commit | Context may lag | Replay must be idempotent |
| After metadata update, before reply | Step state may be current | Missing reply never proves unprocessed |
| After worker finishes, before manager aggregates | Worker completed while manager waits | Inspect `StepExecution` and reply routing |

When metadata and business data use **two separate `DataSource`s / transaction managers**, commits can diverge. With one properly shared DB transaction resource, some metadata and business updates can commit atomically; **never assume** 2PC spans DB, HTTP, and broker.

When a JVM is killed, `finally` blocks and status-updating listeners may not run. A `STARTED` `StepExecution` authorizes neither assuming the worker lives nor directly editing metadata.

## 15. Remote Chunking: Lost `ChunkResponse` After Business Commit

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager Reader
    participant Q as Broker
    participant W as Chunk worker
    participant D as Business DB
    M->>Q: ChunkRequest (correlationId, operation keys)
    Q-->>W: Deliver
    W->>D: Process + write
    D-->>W: Commit OK
    Note over M: Manager crashes before receiving reply
    W->>Q: ChunkResponse or ACK per integration
    Note over Q: Reply may be lost / delayed / redelivered
    Note over M,D: Stale checkpoint does not prove DB didn't write
```

**Specific runbook actions:**

- Record manager read checkpoints, `ChunkRequest` correlation IDs, message IDs, worker IDs, and business operation keys.
- Reconcile chunks missing replies against the business DB/API.
- Retain request/reply DLQs and pending deliveries; never purge without a decision.
- On redelivery, writers need idempotency **keyed by operation key**, not broker delivery tag alone.
- Manager recovery must block the old manager from continuing to dispatch.
- Track backlogs, reply timeouts, and terminal status of the logical `StepExecution`.

**Never assume each chunk request has its own `StepExecution`.** `StepExecution` counts and checkpoint locations differ between remote chunking and remote partitioning. ACK/commit/reply ordering depends on middleware; verify your exact implementation.

## 16. Broker Outage: Reading Message States Accurately

| State | What May Have Happened | Safe Recovery |
| --- | --- | --- |
| Queued, undelivered | Worker never received | Wait for dependencies to heal then resume; don't republish needlessly |
| Delivered, unACKed | Worker processing **or** already committed | Check operation outcomes/correlation |
| ACKed, reply never reached manager | Manager hasn't checkpointed | Never assume worker didn't write |
| Redelivered | At least two delivery attempts | Idempotent consumer/writer |
| Moved to DLQ | Retries exhausted or permanent error | Classify before replaying |
| TTL expired | Request/reply evidence may be gone | Reconcile from ledger/snapshot |
| Out-of-order | Late update risks overwriting newer version | Version/sequence checks or operation commutativity |

RabbitMQ: inspect unacked counts, prefetch, DLQ/redeliveries, and consumer connections. Kafka: inspect consumer group lag, offset commits, rebalances, and partition assignments; Kafka offsets do not commit atomically with external PostgreSQL/HTTP. JMS: check session/ack/transaction modes.

**Never scale consumers unboundedly while target DB/APIs return 429 or sit saturated.** Stabilize downstreams first, bound concurrency, and drain the broker gradually.

## 17. `JobRepository` Outage: Metadata Diverges from Business Outcomes

When the metadata DB drops connectivity, `JobExplorer` fails queries, launchers cannot create `JobExecution`s, and workers cannot update `StepExecution`/context. Meanwhile, separate-transaction business DBs/APIs **may still keep writing**.

**Recovery sequence:**

1. Stop new launches and dispatches; preserve worker state and broker evidence.
2. Restore metadata DB primary, connection pools, schemas/prefixes, and compatible migrations.
3. Verify where the repository's final transaction committed or rolled back.
4. Identify live workers or in-flight side effects; drain or fence as needed.
5. Compare each partition/chunk's last checkpoint against committed operation keys at the target.
6. Verify `JobInstance` lifecycle and restartability before invoking `JobOperator`.
7. Run idempotent replay with bounded concurrency/rate; inspect all unknown operations.
8. Reconcile final job outputs and metadata.

**Never restore an old metadata snapshot and assume the business DB rolled back to the same instant.** If the two DBs restore to different points, business outputs may lead the repository; reconcile rather than deleting business rows by guesswork.

## 18. Business DB, HTTP API, and SFTP Outages

Downstream failures can spark **retry storms** that worsen failover:

- **Transient:** HTTP 429/502/503/504 per contract, connection resets, JDBC deadlocks/serialization conflicts—eligible for bounded retries after rollback/backoff.
- **Permanent:** bad payloads, invalid auth, schema mismatches—fail/quarantine; never retry forever.
- **Unknown outcome:** request sent then response timed out, or DB commit response lost—check status/ledger before replaying.

If a PostgreSQL transaction aborts with SQLSTATE `40001` or `40P01`, roll back **that entire transaction** before starting a fresh attempt. Never issue further SQL inside an aborted transaction.

Use exponential backoff with jitter, honor `Retry-After` if present, enforce overall time budgets, and use circuit breakers / admission control during prolonged outages. Avoid holding DB transactions, locks, or semaphore permits while sleeping in backoff when resources can be safely released.

For SFTP, verify complete vs. partial uploads, remote rename / atomic publish policies, checksums, and filename idempotency. Never assume a socket reset means no file landed.

## 19. Failure-Window Matrix: Business Commit, Checkpoint, and ACK

| Failure Window | Business Outcome | Repository | Broker | Rule |
| --- | --- | --- | --- | --- |
| Before side effect | Typically unwritten | Old checkpoint | Request likely still queued | Replay after verification |
| Mid-business transaction | Rolled back or unknown on disconnect | Likely old | Delivery in-flight | Check DB outcome |
| **After business commit, before separate metadata checkpoint** | **Written** | **Unrecorded** | May be unACKed | Idempotent replay / reconcile |
| After metadata update, before reply | Likely written | Updated state | Reply missing | Do not assume uncommitted |
| After ACK, before manager gets reply | Likely written | Implementation-dependent | ACKed, reply missing | Check correlation and outputs |
| Manager/worker crash after side effect | Likely written | Likely `STARTED` | Potential redelivery | Fencing + reconciliation |
| Metadata restored to old snapshot | Business may be ahead | Stale state | Independent offsets | Reconcile all three state stores |

**These milestones form a conceptual model, not a mandatory ordering for every Spring Integration/Kafka/JMS adapter.** Verify transaction boundaries, ACK timing, reply policies, and failure behavior on real middleware.

**Rule:** If you cannot prove an operation never ran, **never blindly replay**. Check status via idempotency keys or an audited reconciliation workflow first.

## 20. `JobInstance`/`JobExecution` Statuses Determine Restart Rights

Spring Batch separates **`JobInstance`** (logical job by name and identifying parameters) from **`JobExecution`** (a single run). One `JobInstance` can have multiple attempts across valid restarts.

| Observed `JobExecution` Status | Permissible Actions | Forbidden Actions |
| --- | --- | --- |
| `COMPLETED` | Reconcile business outcomes and close incident | Arbitrarily restarting the same `JobInstance` |
| `FAILED` | Restart if job is restartable and ownership is safe | Minting a new `run.id` to dodge lifecycle errors |
| `STOPPED` | Restart once stop genuinely finished on all workers | Assuming remote workers stopped just because manager says `STOPPED` |
| `STARTED` / `STARTING` | Inspect active processes, workers, transactions, and broker | Using stale `LAST_UPDATED` as excuse to flip status |
| `STOPPING` | Await/investigate cooperative stop; fence if needed | Running a parallel new job on the same business operations |
| `UNKNOWN` | Escalate, verify outcomes, run dedicated recovery | Auto-restarting like a routine `FAILED` run |
| Repository unreachable | Restore DB/connectivity then re-query | Treating "unreadable" as "no execution exists" |

**Never directly edit `BATCH_JOB_EXECUTION.STATUS` or `BATCH_STEP_EXECUTION.VERSION`** to force restarts. Metadata versioning and lifecycles exist to prevent overwrites and corrupt state under concurrent execution.

A `JobExecutionAlreadyRunningException` may be **the right protective signal** guarding the business run; never bypass it with fake identifying parameters.

## 21. `JobOperator.restart`: Only After Passing Safety Gates

Spring Batch 5.x provides `JobOperator` for job operations like stop and restart. Sample **API call pattern**, not a complete automated recovery engine:

```java
import org.springframework.batch.core.launch.JobOperator;

public final class ControlledJobRecovery {
    private final JobOperator operator;

    public ControlledJobRecovery(JobOperator operator) {
        this.operator = operator;
    }

    public Long restartAfterApproval(long previousExecutionId)
            throws Exception {

        // In real applications, MUST complete beforehand:
        // 1) Confirm old owner/worker stopped or is fenced.
        // 2) Verify lifecycle/restartability via JobExplorer.
        // 3) Reconcile business operations and in-flight broker messages.
        // 4) Obtain approval, write audit log, and enforce rate/concurrency guardrails.

        return operator.restart(previousExecutionId);
    }
}
```

Restart can be rejected if the `JobInstance` already completed, the job is non-restartable, the execution still appears running, the job configuration/registry isn't registered, or metadata DB/parameters fail. **Never treat rejections as an invitation to hack SQL state.**

Once the new execution ID is issued, record **`previousExecutionId → newExecutionId`** in your audit log. Verify it shares the exact `JobInstance` identity and valid `StepExecution`/restart checkpoints—not an unintended fresh `run.id`.

If a run sits in an ambiguous post-crash state that the framework blocks from restarting, follow a **dedicated, approved, tested operator recovery procedure**. Never promise `JobOperator` automatically infers remote workers stopped or restores external side effects.

## 22. Writer Idempotency: The Foundation of Safe Replay

An idempotency key must describe the **business operation**, staying invariant across every attempt, worker crash, and broker redelivery. Example:

```text
businessRun     = settlement/2026-11-26
operationKey    = settlement/2026-11-26/order-00001952
payloadVersion  = source-v3
```

Never use `JobExecutionId` or broker delivery tags as primary idempotency keys if they change across restarts.

### Single-PostgreSQL-Transaction Implementation

Assume the writer stores outputs and guards in **the same PostgreSQL DB/transaction**. Guard table keyed by operation:

```sql
CREATE TABLE business_operation_guard (
    operation_key VARCHAR(180) PRIMARY KEY,
    payload_digest CHAR(64) NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
```

Inside `ItemWriter`'s transaction, before writing business output:

```sql
INSERT INTO business_operation_guard (
    operation_key, payload_digest
) VALUES (
    :operationKey, :payloadDigest
)
ON CONFLICT (operation_key) DO NOTHING
RETURNING operation_key;
```

**If `INSERT` returns a row:** the transaction claimed the new operation; proceed with business writes in **the same transaction** and commit both guard and output. On rollback, both revert together.

**If zero rows return:** the operation key already exists or is contended; verify payload digest and business outcome. Never assume a valid duplicate if the same key carries a differing payload or inconsistent state.

Thanks to unique constraints and atomic transactions within **one database**, replays cannot duplicate logical operations. However:

- Verify the transaction manager and writer actually share the same `DataSource`, with zero pre-commit external side effects.
- Guard tables need indexing, business-window retention/cleanup, and controlled schema migrations.
- If an external API receives POSTs outside the DB, a local PostgreSQL transaction **does not cover HTTP outcomes**.
- If one operation updates multiple business tables, update all in one transaction or use proper saga/compensation patterns.
- Guards do not replace checking **the expected input set**; zero duplicates can still hide missing items.

### When External Systems Offer Idempotent APIs

Pass the identical `Idempotency-Key` for the same operation across all retries, store payload/version fingerprints, and run contract status lookups. Treat post-send timeouts as **outcome unknown**, never as guaranteed failure.

Never write a "DONE" guard in the local DB **before the remote API succeeds** when the remote effect sits outside the transaction: crashing in between permanently drops the message.

## 23. Transactional Outbox, Inbox, and Broker Deduplication

Three patterns frequently work together:

**Outbox:** Business transaction writes primary changes plus a publish-intent record **in the same database**. A publisher sends messages post-commit; if it crashes after sending and before updating the outbox, messages resend—so consumers still deduplicate.

**Inbox:** Consumer records operation keys and processed state. When inbox and business effects share one transaction, redeliveries detect already-finished operations. Check payload digests to avoid skipping a distinct operation that accidentally reused a key.

**Unknown-outcome reconciliation:** When external APIs forbid shared transactional commits, persist `PENDING/UNKNOWN/CONFIRMED` state with outcome-query and compensation workflows. Transition `UNKNOWN` to a terminal state only upon valid proof.

| Pattern | What It Achieves | What It Does Not Guarantee |
| --- | --- | --- |
| Unique key + idempotent DB writer | Never creates two logical rows for one operation | Does not block two external HTTP POSTs |
| Transactional outbox | Never loses publish intent when business DB commits | Single physical message delivery |
| Inbox / dedup | Consumer skips repeating business logic inside matching TX | Side effects outside that transaction |
| Fencing epoch | Old owner writes rejected **if target enforces check** | Rolling back already-committed side effects |
| Reconciliation | Verifies outcomes from authoritative business sources | Auto-repairing data when no verification source exists |

**End-to-end "exactly-once"** must be defined over specific business effects. Spring Batch restarts and at-least-once broker delivery do not create cross-system exactly-once on their own.

## 24. Checkpoints and Source Snapshots: Never Replay a Mutated Source

A restartable reader must know **where it stopped in the exact same input version**:

- Stable file paths, checksums/versions, and offsets/record numbers.
- Unique IDs/watermarks or keyset pagination with deterministic ordering.
- Source database snapshot versions or cutoff timestamps when live data mutates continuously.
- Partition ranges, tenants, or file mappings kept stable across restarts.
- `ExecutionContext` schemas/serializers compatible between old and new workers.

Offset pagination on a table undergoing continuous inserts/deletes causes page 50 on restart to hold different rows than page 50 on the initial run. Use snapshot transactions, immutable exports, keyset pagination, or watermarks instead.

**Partition ranges:** If `partition07` initially read `id=7,000,001..8,000,000`, never regenerate overlapping partition ranges post-crash and treat that as a normal restart. Keep persisted contexts/ranges or run a migration plan proven not to drop items.

When metadata and business DBs commit separately, checkpoints can lag behind applied business effects. Replaying from checkpoints **requires idempotent writers**; no cursor technique alone closes this failure window.

## 25. DLQ and Poison Messages: Approved Replay Boundaries

A DLQ message may stem from transient issues, schema errors, or bad business data. Classify before re-injecting:

1. Preserve original message, headers, correlation ID, operation key, schema/version, and masked exceptions.
2. Classify as `transient infrastructure`, `permanent data error`, or `unknown outcome`.
3. Inspect business outputs / idempotency ledger before replaying.
4. If transient and idempotency is verified, replay in small batches with rate caps and audit logs.
5. If permanent, fix the data or quarantine with an assigned business owner—never retry infinitely.
6. If unknown, reconcile or execute manual resolution workflows.
7. Monitor DLQ drain, committed outputs, exhausted retries, duplicates, and SLAs.
8. Purge/expire evidence per retention policy only after reconciliation completes.

**Never abuse `skipLimit` to silently drop mandatory records.** A `COMPLETED` `StepExecution` with skips does not prove business correctness.

## 26. Post-Outage Ramp-Up: Preventing Pool Exhaustion and Retry Storms

Right after recovery, hundreds of workers reconnecting simultaneously can overload Hikari/HTTP pools and DBs/APIs a second time.

Illustrative ramp-up plan:

| Stage | Active Workers | Advance Only When |
| --- | ---: | --- |
| Canary | 1–2 | Test operation succeeds, outputs accurate |
| Ramp 1 | 4 | Pool checkout timeouts near zero, P95 stable |
| Ramp 2 | 8 | Broker lag shrinking, lock waits normal |
| Production cap | 12 | Meeting SLA within quotas with headroom remaining |

Aggregate connection math across multiple JVMs:

\[
C_{\mathrm{cluster,max}}=
\sum_i \mathrm{replicas}_i\times C_{\mathrm{poolPerInstance},i}
\]

For example, 12 workers × HTTP pool of 16 per route means a **192-connection ceiling**, not 16 for the whole job. With HTTP/2 multiplexing, TCP connection count does not equal in-flight calls: add separate bulkheads or rate limiters.

Essential guardrails:

- Bounded executors/queues and broker prefetch—never unbounded dispatch.
- Exponential backoff **with jitter**, max attempts, and total deadlines.
- Cluster-/API-key-wide rate limiters when downstreams share quotas.
- Circuit breakers or fail-fast controls during extended outages.
- Never hold DB connections, locks, or semaphore permits while sleeping in backoff when safely releasable.
- Never bring new managers, new workers, and max autoscaling online simultaneously before the business DB has capacity.

Recovery must optimize **committed throughput**, not "requests sent" when every request gets 429s.

## 27. Independent Failovers of Metadata DB and Business DB

A tricky case: the metadata DB fails over to a new primary at time A, while the business DB restores/fails over at time B ≠ A.

Ask in order:

1. Up to which `StepExecution`/`ExecutionContext` did the metadata DB durably persist?
2. Which operation keys exist in the business DB after time B?
3. Where do broker offsets, requests/replies, and outbox/inbox records stand?
4. Do old workers retain writable sessions to the old primary; are network/DB fences active?
5. Were any events published without marking the outbox delivered?
6. Can reader snapshots/ranges still reproduce the original inputs?
7. Can we **reconcile delta operations** instead of replaying the whole dataset?
8. Did post-failover DB/proxy capacity shrink, requiring lower concurrency?

No `JobRepository` isolation level makes snapshots of **two separate databases** atomic without dedicated coordination. Reconcile by business key and run evidence-backed replays.

## 28. RTO, RPO, and SLA After an Outage

Suppose a job has **12,000,000 items in a 60-minute window**, and an outage lasts 10 minutes.

**Scenario A:** Zero items finished. Remaining processing window is 50 minutes:

\[
R_{\mathrm{required}}=
\frac{12,000,000}{50\times 60}
=4,000\text{ items/s}
\]

**Scenario B:** 4,000,000 items truly committed; 8,000,000 remain in 50 minutes:

\[
R_{\mathrm{required,remaining}}=
\frac{8,000,000}{3,000}
\approx 2,667\text{ items/s}
\]

Note: "4 million committed" must be verified from business outcomes—**never take `readCount` or broker ACK counts** as absolute truth when retries/rollbacks occurred.

A simple capacity condition:

\[
R_{\mathrm{safe}}\times T_{\mathrm{remaining}}
\ge N_{\mathrm{remaining}}
\]

Here `R_safe` is the sustained committed business operation rate within downstream quotas; `T_remaining` must subtract recovery, canary, warmup, and validation time. If capacity falls short, escalate to adjust SLAs, prioritize critical subsets, or extend the batch window—never crank up infinite retries to "catch up."

**RPO does not mean permission to drop records.** Replaying from older checkpoints preserves all business data when writers are idempotent and input snapshots stay fixed.

## 29. Minimum On-Call Observability

| Layer | Metrics | Questions Answered |
| --- | --- | --- |
| Job / step | Status, elapsed, read/write/commit/rollback counts | Which step stopped progressing? |
| Manager | Active partitions, requests sent, replies received, timeouts | Which partition/chunk is blocking? |
| Workers | Active threads, worker identity/version, in-flight ops | Is an old worker still writing? |
| Broker | Lag, queue age, unacked, redeliveries, DLQ, reply correlation | Which messages might redeliver? |
| `JobRepository` | DB availability, create/update/context latency, pool waits | Are checkpoints persisting durably? |
| Business DB | Committed operation IDs, deadlocks, SQL P95, unique conflicts | Which side effects already happened? |
| Remote API | Idempotency/status lookups, 429/503/timeouts, latency | Are outcomes confirmed or unknown? |
| Scheduler | Duplicate triggers, business keys, owner epochs | Did two managers launch together? |
| End-to-end | Committed business items/s, missing/duplicate counts, SLA remaining | Did recovery succeed? |

Never rely on `LAST_UPDATED` alone as a heartbeat: long chunks or slow APIs delay metadata updates while workers live. Automatic stale-execution detection requires process health, custom heartbeats, ownership/leases, and reconciliation.

Tag metrics by low-cardinality `job_type/step_type/pool/outcome`; keep execution IDs and operation keys in access-controlled structured logs/traces.

## 30. Read-Only SQL for Database Triage During Incidents

PostgreSQL examples (adapt privileges and schemas to your environment).

### Sessions Blocked on Locks

```sql
SELECT
    a.pid, a.application_name, a.state,
    a.wait_event_type, a.wait_event,
    a.xact_start,
    NOW() - a.xact_start AS transaction_age,
    pg_blocking_pids(a.pid) AS blocking_pids
FROM pg_stat_activity AS a
WHERE a.datname = current_database()
  AND cardinality(pg_blocking_pids(a.pid)) > 0
ORDER BY a.xact_start NULLS LAST;
```

### Session Counts by Application

```sql
SELECT
    datname, application_name, state, COUNT(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY datname, application_name, state
ORDER BY sessions DESC;
```

### Count Operation Keys by Business Run

```sql
-- business_operation_guard is an illustrative table, not part of BATCH_*.
SELECT
    COUNT(*) AS committed_operations,
    COUNT(DISTINCT operation_key) AS unique_operations
FROM business_operation_guard
WHERE operation_key LIKE :runKeyPrefix;
```

Because the illustrative guard table uses a primary key, both counts match; **this alone never proves all inputs finished**. Cross-check expected business keys, payload digests, outputs, and unknown operations. Avoid unindexed full-table scans on production.

**Never terminate sessions or edit `BATCH_*` to "unstick" a job before knowing what business effects a transaction holds.** DBA interventions require rollback analysis and audit logs.

## 31. Mandatory Fault-Injection Drills

| Scenario | Where Fault Is Injected | What Must Be Proven |
| --- | --- | --- |
| Manager crash post-dispatch | Kill manager while workers run | No automatic duplicates; old owner drained/fenced |
| Worker crash pre-commit | Mid-business transaction | Clean rollback/restart, zero missing outputs |
| Worker crash post-business commit | Before checkpoint/reply | Idempotent replay, zero double effects |
| Duplicate broker delivery | Same business operation key twice | Strictly one logical business outcome |
| Lost `ChunkResponse` | Worker commits while reply drops | Manager recovery doesn't assume "uncommitted" |
| Broker outage | Middleware unreachable for minutes | Retention, DLQ, and routing recover cleanly |
| `JobRepository` outage | Metadata DB drops during checkpoint | No fake `COMPLETED`; clean reconciliation |
| Business DB deadlock | Multiple workers contend on same keys | Bounded rollback/retry, accurate outputs |
| Network partition | Old worker alive while new manager rises | Fencing blocks dual writers |
| Split-brain managers | Two managers launch identical identity | Policy blocks overlapping business runs |
| HTTP timeout post-commit | API writes then drops response | Status/idempotency lookup blocks duplicate POST |
| Poison item | Bad payload/schema | Quarantine/DLQ, no infinite retries |
| HPA scale-out | 4 → 16 workers post-outage | Respects DB/HTTP quotas |
| Metadata DB snapshot restore | Restore older state in lab | Reconciliation spots ahead business outputs |
| Version mismatch | Old/new workers deserialize context differently | Fails cleanly without corrupting checkpoints |

Tests must validate **business outputs, `JobRepository` lifecycles, and broker states**, not merely log "worker recovered." Use latches/fault-injection hooks in isolated environments to crash **right before/after commit/ACK**; never stage deliberate outages on live partner production.

## 32. Five-Phase On-Call Runbook

### Phase A — Contain

- [ ] Halt new triggers/dispatches for the affected business key.
- [ ] Record incident ID, `JobExecution` ID, `StepExecution` IDs, versions, and timestamps.
- [ ] Never mint a new `run.id`, purge DLQs, or reset offsets/checkpoints.
- [ ] Preserve request/reply evidence and snapshot dashboards.
- [ ] If split-brain is suspected: drain/fence old writers before replaying.
- [ ] Throttle active partitions if DB/APIs are saturated.

### Phase B — Diagnose

- [ ] Use `JobExplorer`/read-only SQL to inspect metadata statuses and counters.
- [ ] Verify process and worker identities, not `LAST_UPDATED` alone.
- [ ] Inspect queued/unacked/lag/redeliveries/DLQ and reply routing.
- [ ] Check metadata DB connectivity, transactions, locks, and pools.
- [ ] Reconcile operation keys against actual business outputs.
- [ ] Classify transient, permanent, or unknown outcomes.

### Phase C — Decide

- [ ] New owner is valid and old workers hold zero write authority.
- [ ] `JobInstance` identity and restartability are confirmed.
- [ ] Know which partitions/chunks require replay from **checkpoints and outputs**.
- [ ] Choose `JobOperator.restart` or approved operator workflow—never `UPDATE` status.
- [ ] Define canary plan, concurrency cap, retry deadline, and rollback plan.
- [ ] Escalate if idempotency is missing or outcomes remain indeterminable.

### Phase D — Recover

- [ ] Restore DB, broker, and upstreams in dependency order.
- [ ] Run canary workload and verify accurate outputs.
- [ ] Restart with exact business identity when framework permits.
- [ ] Ramp workers/rates incrementally to avoid retry storms.
- [ ] Monitor checkpoints, broker lag, DLQs, committed throughput, and quotas.
- [ ] If corruption or missing items appear, halt ramp-up and resume reconciliation.

### Phase E — Verify and Close

- [ ] All expected business keys accounted for, zero duplicate side effects.
- [ ] Every required partition/chunk completed or approved in quarantine.
- [ ] Zero lingering old workers or unresolved in-flight reply outcomes.
- [ ] Repository statuses match reality; no ignored stale jobs remain.
- [ ] SLA/RTO/RPO recorded and escalated if breached.
- [ ] Save timeline, actions taken, versions, and postmortem.

## 33. Case Study: Worker Dies Post-Commit, Then Manager Loses Broker

Suppose `nightlyLedgerJob` processes **8,000,000 records** across 16 remote partitions. Each item has a stable operation key built from `businessDate + transactionId`. Repository and business DB use two separate PostgreSQL databases; the broker provides at-least-once delivery.

| Hypothetical Time | Event |
| --- | --- |
| 01:00 | Manager creates `JobExecution` 5100 and dispatches partition requests |
| 01:18 | Worker-07 commits ~420,000 operation keys |
| 01:18:02 | Metadata DB times out; worker-07's checkpoint stands at 400,000 |
| 01:18:04 | Worker-07 crashes before sending reply |
| 01:18:08 | Manager loses broker connection; `JobExecution` stays `STARTED` |
| 01:22 | Metadata/broker recover; `partition07` request may redeliver |
| 01:23 | Worker-09 prepares to re-read part of input |

**Step 1 — Fencing / ownership:** Confirm worker-07 truly stopped or lost write authority. Never let worker-09 run `partition07` concurrently unless writers tolerate it safely.

**Step 2 — Reconcile metadata and outputs:** `JobRepository` shows checkpoint 400,000, while the business ledger holds 420,000 committed operation keys. **Never assume keys are contiguous** just from the max value; check expected ID sets and every key.

**Step 3 — Decide on replay:** If DB guards/unique keys and idempotent writers share one transaction, reprocessing from the older checkpoint avoids duplicating logical operations. If the writer calls an external API lacking idempotency or status lookup, classify as unknown outcome and escalate.

**Step 4 — Restart properly:** Keep the exact `JobInstance` and valid restart policy; never mint a new business run via `run.id`. Run a canary, monitor rollbacks/duplicate conflicts, and ramp concurrency within limits.

**Step 5 — Sign-off:** All 8 million expected operations have verified outcomes, `JobRepository` lifecycle is clean, DLQs hold zero pending items, zero old workers remain writing, and SLA impact is logged.

**Lesson learned:** A metadata timeout post-business-commit cannot be fixed by bumping `retryLimit`. You must understand transaction boundaries and idempotent replay.

## 34. Postmortem: Hardening After Recovery

Mandatory questions:

1. Was the root trigger manager/worker, broker, database, deployment, or upstream?
2. Why did one failure trigger pool starvation or retry storms in another layer?
3. Did any old worker keep writing post-failover? Did fencing and ownership work?
4. Across which transaction boundaries did ACKs, replies, and checkpoints fall?
5. How many operations needed reconciliation and why?
6. Did any duplicate side effects, missing items, version mismatches, or inconsistent outputs occur?
7. Why were `LAST_UPDATED` and monitoring insufficient to tell whether workers lived?
8. Were RTO, RPO, batch SLA, and business data integrity met?
9. Which runbook step took longest or lacked permissions/access?
10. Which fault-injection regression tests should enter the pipeline?

Long-term improvements include stable operation keys, idempotent DB writers, transactional outboxes/inboxes, write-path fencing, bounded pools/executors, DLQ retention, API status lookups, dedicated heartbeats, and crash tests right after business commit / before reply.

Never declare "the job turned green" sufficient before reconciling business outputs.

## 35. Pre-Production Failover Readiness Checklist

- [ ] Separate SOPs exist for remote partitioning and remote chunking, with known metadata/checkpoint locations.
- [ ] `JobRepository` is durable, with schema/prefixes aligned to the topology.
- [ ] Identifying `JobParameters` stay stable; scheduler dedup and business run identity are unambiguous.
- [ ] Owner/leader election exists; fencing is enforced right on the write path where needed.
- [ ] Old workers can be drained/terminated with confirmation rather than relying on stale timestamps.
- [ ] Writers are idempotent by operation key and payload version/digest.
- [ ] Outboxes/inboxes/dedup or reconciliation guard against message redelivery.
- [ ] Reader checkpoints, ranges, and snapshots stay invariant across restarts.
- [ ] Remote API outcomes can be verified after timeouts.
- [ ] Transaction boundaries for ACKs, commits, replies, and `JobRepository` updates are explicitly mapped.
- [ ] Queue retention/DLQs, correlation IDs, and consumer-group/partition ownership are configured.
- [ ] `JobExplorer`/`JobOperator` recovery workflows include audit trails and approvals.
- [ ] Never mutate `STATUS`/`VERSION` directly in `BATCH_*` to bypass lifecycles.
- [ ] Observability covers `JobExecution`/`StepExecution`, pool waits, broker lag, and committed throughput.
- [ ] Cluster-wide rate/concurrency caps and bounded retry budgets/backoff/jitter are enforced.
- [ ] Fault-injected manager crashes, worker crashes pre-/post-commit, and lost replies.
- [ ] Tested metadata DB outages, snapshot rollbacks, network partitions, and split-brain.
- [ ] Defined RTO/RPO/batch SLA targets and post-outage capacity plans.
- [ ] Read-only logs/metrics/SQL support tracing by business operation ID with PII masking.
- [ ] DLQ/quarantine workflows and policies cover permanent and unknown outcomes.
- [ ] Data correctness criteria defined: complete keys, zero duplicate side effects.
- [ ] On-call runbooks, escalation paths, and periodic drills are active.

## 36. References

- [Spring Batch Reference — Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and identifying `JobParameters`.
- [Spring Batch Reference — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): transactions, repository, and lifecycle.
- [Spring Batch Reference — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_*` tables, versions, and `ExecutionContext`.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote chunking, remote partitioning, and concurrency.
- [Spring Batch Reference — Transactions and Retry](https://docs.spring.io/spring-batch/reference/transaction-appendix.html): rollbacks, retries, and transaction boundaries.
- [Spring Batch Reference — Monitoring and Metrics](https://docs.spring.io/spring-batch/reference/monitoring-and-metrics.html): job/step monitoring and observability.
- [Spring Batch 5.2 API — JobExplorer](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/explore/JobExplorer.html): read-only job execution metadata.
- [Spring Batch 5.2 API — JobOperator](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): stop/restart by execution ID.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, routing, and distributed integration.
- [Spring for Apache Kafka Reference](https://docs.spring.io/spring-kafka/reference/): consumer offsets, redeliveries, rebalances, and error handling.
- [Spring AMQP Reference](https://docs.spring.io/spring-amqp/reference/): RabbitMQ prefetch, ACKs, redeliveries, and DLQs.
- [PostgreSQL — Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): serialization and transaction conflicts.
- [PostgreSQL — Monitoring Database Activity](https://www.postgresql.org/docs/current/monitoring-stats.html): sessions, lock waits, and DB metrics.
- [HikariCP — Configuration](https://github.com/brettwooldridge/HikariCP#configuration-knobs-baby): connection pool timeouts and capacity.
- [OpenTelemetry — Traces](https://opentelemetry.io/docs/concepts/signals/traces/): correlation and distributed tracing.

> **Key takeaway:** Distributed incident recovery in Spring Batch does not mean "restart the job as fast as possible." **Block new admission, verify ownership/fencing, gather `JobRepository`–broker–business DB state, reconcile side effects, and only then replay.** Remote partitioning and remote chunking place checkpoints and replies differently; timeouts, missing ACKs, or lost replies **never prove an operation didn't commit**. Idempotent writers, stable checkpoints, bounded retries, fault-injection tests, and clear escalation paths form the foundation for recovering without missing or duplicating data. Acceptance rests on **accurate business outputs, valid `JobInstance`/`StepExecution` lifecycles, and provable RTO/RPO/SLA compliance**.

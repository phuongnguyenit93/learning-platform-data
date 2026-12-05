# Worker Process Crash: Detection, Recovery, and Data Integrity in Spring Batch

## 1. Objective and Real-World Scenario

In a **SPRING_BATCH_SCALING_OPERATIONS** system, a large-scale data processing job may run multiple workers in parallel: each worker processes a partition, or receives data chunks from a manager over a messaging system. Parallelization increases throughput, but raises an important operational question: **what happens if a worker process dies mid-processing?**

Suppose a reconciliation job of 8 million transactions consists of eight partitions, each processing one million transactions. Four worker JVMs run on different machines or containers. While worker B is processing partition `p03`, its container gets `OOMKilled` or the host loses power. Worker B disappears without reporting an error back to the manager and without executing normal resource shutdown hooks.

What the system must guarantee is not just starting another worker. It must also answer:

- Which chunks of `p03` **have committed**? Which have not?
- Does the metadata in `JobRepository` know that the worker has died?
- Was the orchestration message acknowledged, or will the broker redeliver it?
- Can a new worker re-read the missing portion of data **without duplicating business results**?
- If the old worker only lost connectivity rather than died, how do we prevent two workers from writing to the same partition concurrently?
- When should we use retry, when should we restart the entire `JobExecution`, and when is operational intervention required?

This lesson explains the failure lifecycle, the practical failover boundaries of Spring Batch, and how to build a safe recovery workflow for local partitioning, remote partitioning, and remote chunking.

**Lesson objectives:** distinguish a process crash from a caught Java exception, identify metadata states and points of data loss or duplicate processing, build a recovery protocol with idempotency, and verify it through fault injection.

## 2. How Does a Process Crash Differ from Normal Processing Errors?

A **process crash** occurs when the Java process or container running a worker terminates abruptly and does not complete the framework's error-handling flow. Common causes include:

| Incident | Example | Key Characteristics |
|---|---|---|
| Process killed by the OS | `SIGKILL`, `kill -9`, `OOMKilled` | No guarantee of running `finally`, closing readers, or updating state |
| JVM crash | Native error, JVM crash, runtime environment failure | May occur without throwing an exception handled by Batch |
| Host/node disconnect or power outage | Host failure, network partition | The manager cannot immediately tell whether the worker is dead or temporarily unreachable |
| Pod/container replacement | Eviction, node failure, deployment | The orchestrator may create a new process, but does not automatically restore the `StepExecution` context |
| Worker loses connection to broker/metadata DB | Broker timeout, dropped DB connection | The worker may still be running while the manager sees no response; risk of duplicate execution upon reassignment |

Conversely, if an `ItemProcessor` throws an exception and it is handled by Spring Batch, the framework still has the opportunity to roll back the transaction, apply retry/skip, update `BatchStatus`, and record the failure reason. When **the entire JVM dies**, those steps may never execute.

For example:

```java
// This error occurs inside a live JVM: the framework can catch and handle it.
throw new IllegalStateException("Remote service unavailable");

// By contrast, a JVM killed by SIGKILL/OOMKilled may not run error-handling code,
// afterStep listeners, finally blocks, or JobRepository updates.
```

Therefore, `retry(...)` and `skip(...)` in fault-tolerance configuration only handle **errors that pass through Batch's execution mechanism**. They do not replace process crash detection and distributed recovery.

## 3. Which Layers Are Affected by a Worker Crash?

A distributed batch system typically has at least four distinct state domains:

1. **In-memory worker state:** cursors, buffers, `@StepScope` objects, threads, and open connections. When the JVM dies, this is lost.
2. **Checkpoint state in `JobRepository`:** `JobExecution`, `StepExecution`, `ExecutionContext`, `readCount`, `writeCount`, exit status, and restart information persisted across appropriate commits.
3. **Business state:** changes committed to the database, exported files, emitted events, or external API calls.
4. **Message transport state:** requests/chunks sitting in a queue, acknowledged by the broker, in-flight, awaiting reply, or scheduled for redelivery.

These state domains **do not automatically commit atomically together**. A worker may successfully write business data before acknowledging the message; or a message may be acknowledged before the business transaction commits. This is the root cause of most subtle failover bugs.

```mermaid
flowchart LR
    M["Manager / Job launcher"] -->|"dispatch partition or chunk"| Q["Message broker"]
    Q --> W["Worker JVM"]
    W --> B["Business DB / External APIs"]
    W --> R["JobRepository / ExecutionContext"]
    W -.->|"reply / ack depending on model"| Q
    X["Crash / Network split"] -.-> W
    O["Orchestrator + monitoring"] -.->|"controlled detection and recovery"| M
```

The diagram illustrates a **generalized** architecture; local partitioning does not necessarily involve a broker, whereas remote chunking keeps the reader and much of the checkpointing responsibility on the manager. These differences determine exactly who can restart interrupted work.

## 4. Distinguishing Scaling Models Before Designing Failover

| Model | What Is the Worker Actually? | If a Worker Process Dies | Primary Recovery Conditions |
|---|---|---|---|
| **Multi-threaded Step** | Multiple threads processing chunks within **the same StepExecution** | If the JVM dies, the entire step in the process is interrupted; no per-thread fault isolation | Restart job/step from checkpoint; reader/writer and data ordering must be concurrency-safe |
| **Parallel Steps** | Multiple Steps running in the same job, each with its own `StepExecution` | If the JVM hosting the steps dies, all steps in that process are affected | Per-step metadata, restart rules, job state management |
| **Local partitioning** | Partitions have separate `StepExecution` instances, but typically run in the same JVM as the manager | If the JVM dies, both the manager and all local workers stop | Restart application/job, stable partitioning, checkpoints, and idempotency |
| **Remote partitioning** | A worker JVM runs **a complete worker Step**, including reader, processor, and writer | One worker process dies; remaining workers can continue | `JobRepository`, reliable control messaging, unfinished partition detection, and reassignment mechanism |
| **Remote chunking** | Manager reads data and sends chunks; workers receive chunks to process/write | In-flight chunks may lose replies, be redelivered, or be dropped depending on delivery/ack | Broker, correlation/reply, duplicate handling, chunk state, and manager-side checkpointing |

**Do not equate the orchestrator starting a new pod with Spring Batch automatically restarting the old partition.** A new JVM only has the process and application configuration; it does not automatically know which `StepExecution` or chunk to resume unless the orchestration and metadata are designed accordingly.

In remote partitioning, Spring Batch Integration, `PartitionHandler`, and the transport layer can provide request/reply distribution, but **the degree of automatic crash recovery** depends on how the handler, timeouts, broker, redelivery policy, `JobRepository`, and external orchestrator are configured. Never promise that every worker crash will automatically be reassigned.

## 5. Timeline: A Worker Dies Mid-Partition

Suppose the manager creates four partitions: `p00`, `p01`, `p02`, `p03`. Worker B receives `p02` covering the ID range 2,000,001 to 3,000,000.

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker B
    participant DB as Business DB
    participant R as JobRepository
    M->>R: Create StepExecution p02
    M->>Q: Dispatch p02
    Q->>W: Deliver request p02
    W->>R: STARTED (if update succeeds)
    loop Each chunk
        W->>DB: Commit business changes
        W->>R: Checkpoint / step metadata
    end
    Note over W: JVM killed by SIGKILL while processing
    M-->>Q: Reply wait expired / unresponsive detected
    Note over M,R: Status may still be STARTED
    M->>R: Read metadata, verify which partition is unfinished
    M->>M: Orchestrate recovery according to policy
```

In practice, the commit order between the business DB and `JobRepository` depends on how the transaction manager, datasource, and middleware are configured. The diagram only highlights **two kinds of durable data that must be inspected**, without claiming that the two commits occur separately or in a fixed order.

### Crash Points to Analyze

| Moment Worker Dies | Possible State | Consequence If Immediately Reassigned |
|---|---|---|
| Before receiving request | Request remains in broker or is lost depending on delivery configuration | If message is lost, the partition may never run |
| After receiving but before starting processing | Partition may already be `STARTING`/`STARTED` | Safer to reassign if no side effects occurred, but must be verified |
| Processing mid-chunk, before commit | DB transaction typically rolls back on connection close; external non-DB calls may have happened | Re-running the chunk may repeat external non-transactional side effects |
| After data commit, before checkpoint/ack/reply | Business data changed, but metadata/transport does not fully reflect it | Re-running may insert duplicate records or emit duplicate events |
| After checkpoint, before worker sends reply | Part or all of the partition may be complete without manager knowing | Must read durable state and reconcile; a timeout does not prove data wasn't written |
| After worker reports completion, before manager records it | Reply or aggregation result may be lost | Do not blindly relaunch; verify `StepExecution` and business outputs |

**Principle:** a timeout only proves *a result was not received in time*; it does not prove *the worker did not finish*. When this uncertainty cannot be resolved, assume the work **may have already occurred** and rely on idempotency.

## 6. What Does JobRepository Know When a Process Dies?

Spring Batch stores job and step management records in `JobRepository`, typically in metadata tables such as:

- `BATCH_JOB_INSTANCE`: logical identity of a job with its identifying job parameters.
- `BATCH_JOB_EXECUTION`: each execution of the job, along with its status and execution timestamps.
- `BATCH_STEP_EXECUTION`: status, metrics, and metadata for each step execution, including partitions.
- `BATCH_STEP_EXECUTION_CONTEXT` and `BATCH_JOB_EXECUTION_CONTEXT`: durable context used for restarts.

`BatchStatus` can hold values such as `STARTING`, `STARTED`, `COMPLETED`, `FAILED`, `STOPPED`, or `UNKNOWN`. If a worker dies **outside the framework's exception flow**, `StepExecution` may remain `STARTED` even though the process no longer exists. If the manager also dies, `JobExecution` may get stuck in `STARTED`.

It is essential to distinguish:

- **Status in DB**: the last event Spring Batch successfully persisted.
- **Actual process state**: whether the process is alive, retrying, dead, or disconnected.
- **Business outcome**: data actually committed or emitted externally.

These three states can diverge after a crash. An abnormally long `STARTED` record **is not sufficient proof** to mutate metadata to `FAILED` or replay a partition.

When preparing to restart, use inspection APIs such as `JobExplorer` to check job/step status and `ExecutionContext`. You can use `JobOperator` to start/stop/restart according to your Spring Batch version and job state, but a `stop` command requires cooperation from a running process and **cannot force a dead JVM to update its status**. Moreover, the framework normally prevents restarting a `JobInstance` if the repository still indicates an active execution.

Never directly edit `BATCH_*` tables, fake `COMPLETED`, or delete metadata just to "unblock" a stuck job. Doing so can corrupt restart history and cause missing data. When no suitable recovery API exists, follow an approved operational procedure, lock out duplicate work, back up/verify state, and only then update metadata in a version-compatible manner.

## 7. Safe Failover Requires Three Distinct Mechanisms

A fault-tolerant design needs all three components:

### 7.1. Failure Detection

Common signals include:

- Kubernetes/container runtime reports process exit, `OOMKilled`, or increasing pod restart count.
- Manager receives no heartbeat or reply before a deadline.
- Worker loses its coordination lease or stops updating its processing timestamp.
- `StepExecution` shows no increase in `readCount`/`writeCount`/`commitCount` within the expected window.
- Broker records redelivered requests, consumer disconnects, growing message backlog, or dead-letter queue (DLQ) routing.

**Note:** heartbeats and timeouts are only suspicion signals. A network split or long GC pause can make a live worker appear dead while it is still processing. Timeout thresholds must account for chunk duration, commit time, communication overhead, and tail latency; additionally verify process state and fencing before reassigning.

### 7.2. Compute Resource Recovery

The orchestrator can start a new worker—for instance, a Kubernetes Deployment maintaining the desired pod replica count. The new worker must have a compatible configuration version, as well as access to the broker, DB, secrets, and required resources.

However, a new pod **is not enough** to identify unfinished work. A clear worker protocol is required: claim the assigned partition, read the necessary `ExecutionContext`/checkpoint, and begin only when work ownership is valid.

### 7.3. Work and Outcome Recovery

True recovery includes verifying partition/chunk status, ensuring the old worker can no longer write, determining what has already committed, planning the retry/restart, and reconciling the final output against business requirements.

This workflow can be represented as follows:

```mermaid
flowchart TD
    A["No reply received / worker disappeared"] --> B["Check process, broker, and metadata"]
    B --> C{"Could the old worker still be running?"}
    C -->|Yes / unsure| D["Isolate write authority; lease or fencing"]
    C -->|Confirmed dead| E["Inventory commits, checkpoints, messages"]
    D --> E
    E --> F{"Is the work unit complete?"}
    F -->|Yes, provably| G["Finalize orchestration state under control"]
    F -->|No / unsure| H{"Idempotent and stable input?"}
    H -->|Yes| I["Requeue / restart via appropriate mechanism"]
    H -->|No| J["Stop, reconcile, remediate before replay"]
    I --> K["Reconcile data, metadata, and messages"]
    G --> K
```

## 8. Specific to Remote Partitioning: Recovering Per Partition

In remote partitioning, the manager splits work into separate `StepExecution` instances; each worker performs the complete read, process, and write cycle for its partition. One worker dying does not necessarily halt the remaining workers immediately, though the manager must evaluate overall status.

For example, the manager splits an ID range into partitions with stable names:

| Partition | ID Range | Hypothetical Pre-Crash Result |
|---|---:|---|
| `p00` | 1–1,000,000 | `COMPLETED` |
| `p01` | 1,000,001–2,000,000 | `COMPLETED` |
| `p02` | 2,000,001–3,000,000 | Worker died, metadata still `STARTED` |
| `p03` | 3,000,001–4,000,000 | `COMPLETED` |

After verifying that the old process no longer holds execution authority, the recovery goal is usually **to run only the unfinished portion of `p02`**. Metadata for `COMPLETED` partitions should be preserved to avoid unnecessary rework.

This requires:

1. **Stable partition names** across launches/restarts: `p02` must represent the same logical unit of work.
2. **Stable input boundaries**: `minId`/`maxId`, data snapshots, file names, or shard keys must not silently shift on restart.
3. **Meaningful checkpoints**: readers save state via `ItemStream`/`ExecutionContext` if resuming from the last committed point is supported.
4. **Controlled restart execution path**: after a crash, handle old `StepExecution` or `JobExecution` records stuck in `STARTED` without corrupting metadata.
5. **Idempotent writes**: because a window always exists where data commits before metadata updates, replay must not produce duplicate business outcomes.

**Specifically:** requeuing a partition message is not inherently equivalent to `JobOperator.restart(...)`. Whether to rerun an old `StepExecution`, create a new execution, or restart the entire `JobExecution` must be decided by Spring Batch and a compatible orchestration mechanism. Do not manually create another `StepExecution` with the same name inside an active job without controlling ownership and state.

### @StepScope and Crash Recovery

`@StepScope` gives each partition its own stateful reader/writer bound to its `StepExecution` and populated from `stepExecutionContext`. After a process dies, the old bean instance is gone; a new instance can be created from metadata when the appropriate execution runs again.

However, **scope does not preserve pointers in RAM**. Only durably persisted checkpoints help on restart. Therefore, readers need deterministic ordering, proper checkpointing, and must avoid mutating the query result set mid-run in ways that cause an offset pointer to skip records.

Faulty example: a reader runs `SELECT ... WHERE processed = false ORDER BY id`, while the writer updates `processed` to `true`. If the checkpoint stores the count of records read, restarting reruns the query over only remaining unprocessed rows while the cursor skips ahead by the old offset—causing missed records. A safer design uses a stable snapshot/ID range and lets the writer handle duplicates via idempotency.

## 9. Specific to Remote Chunking: Watch Acks and Message Redelivery

In remote chunking, **the manager owns the reader** and typically controls reading and checkpointing, while workers receive chunks to process and write. Consequently, worker failures cannot be handled identically to partitions.

An overview of the flow:

1. The manager reads a chunk and sends a correlatable request to the broker.
2. A worker receives the request, executes business logic, and sends a reply.
3. The manager aggregates results; exactly when a chunk is considered complete depends on the protocol and transaction configuration.
4. A worker can die at any step.

With a broker supporting durable messages and redelivery, if a worker dies **before acking**, the chunk can be redelivered. If the ack happened **before the business commit**, a crash can lose the chunk unless another mechanism resends it. If the business commit happened **before the ack**, a crash can cause the chunk to be processed twice.

| Failure Window | Risk | Design Mitigation |
|---|---|---|
| Send from manager fails | Chunk never reached broker, or arrived without sender knowing | Publisher confirms / appropriate transactions, correlation IDs, and lossless retry |
| Worker receives chunk, hasn't committed | Chunk is incomplete or unwritten | Broker ensures redelivery aligned with ack policy |
| Worker commits then crashes before ack/reply | Chunk may be re-executed | Idempotent writer, unique constraints, duplicate reply handling |
| Reply lost or arrives late | Manager cannot tell whether worker finished | Timeouts, correlation IDs, outcome reconciliation, safe replay rules |
| Manager dies | Reader/checkpoint and chunks awaiting replies are interrupted | Restart manager from durable state, handle in-flight chunks and late replies |

**At-least-once delivery** means a message can arrive more than once; it does not mean exactly-once business effect. Nor does a broker `ack` automatically create a distributed transaction across your database or external APIs.

When using RabbitMQ, Kafka, or similar systems, examine the exact semantics of your connector, transactions/offsets/acks, durability, ordering, retries, and dead-letter mechanisms. Do not blindly copy an ack policy from one model to another.

## 10. Idempotency: The Final Line of Defense on Replay

In distributed systems, it is rarely practical to guarantee that a chunk or partition **executes strictly once** across every combination of crash, timeout, and redelivery. The practical goal is **safe re-execution**, so that the final business effect occurs once per logical key.

### 10.1. Choosing a Stable Business Key

An idempotency key should represent **the unit of business outcome**, for example:

```text
business_day + order_id + operation_type
```

Do not rely solely on `worker_id`, pod name, or `StepExecution.id`: those values can change on restart, making the same transaction look like new work.

If the same order can legitimately be reprocessed for a different business day, the key must include the day or an appropriate version. If multiple event types must be emitted for the same order, the key must include `operation_type`/event type.

### 10.2. Database Design Example for a Replay-Safe Writer

Suppose the system computes daily order processing outcomes. Place a unique key in the database to **prevent duplicate inserts if two workers attempt to execute concurrently**:

```sql
-- Example for PostgreSQL.
CREATE TABLE processed_order (
    business_day DATE NOT NULL,
    order_id BIGINT NOT NULL,
    outcome VARCHAR(32) NOT NULL,
    PRIMARY KEY (business_day, order_id)
);

CREATE TABLE outbox_event (
    event_key VARCHAR(150) PRIMARY KEY,
    payload TEXT NOT NULL,
    delivered BOOLEAN NOT NULL DEFAULT FALSE
);
```

A Spring Batch 5.x writer uses `Chunk<? extends Order>`; when a worker replays the chunk, already-processed records will not be inserted again:

```java
import java.sql.Date;
import java.time.LocalDate;

import org.springframework.batch.item.Chunk;
import org.springframework.batch.item.ItemWriter;
import org.springframework.jdbc.core.JdbcTemplate;

// Here Order represents data normalized by the reader/processor.
record Order(long id, LocalDate businessDay) {}

final class IdempotentOrderWriter implements ItemWriter<Order> {
    private final JdbcTemplate jdbc;

    IdempotentOrderWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public void write(Chunk<? extends Order> chunk) {
        for (Order order : chunk) {
            int inserted = jdbc.update("""
                INSERT INTO processed_order (business_day, order_id, outcome)
                VALUES (?, ?, 'DONE')
                ON CONFLICT (business_day, order_id) DO NOTHING
                """,
                Date.valueOf(order.businessDay()),
                order.id());

            if (inserted == 1) {
                String eventKey =
                        order.businessDay() + ":ORDER_DONE:" + order.id();
                jdbc.update("""
                    INSERT INTO outbox_event (event_key, payload, delivered)
                    VALUES (?, ?, FALSE)
                    ON CONFLICT (event_key) DO NOTHING
                    """,
                    eventKey, "order-id=" + order.id());
            }
        }
    }
}
```

Conditions required for this example to hold:

- The Worker Step must execute `ItemWriter.write` inside **the chunk transaction** using the database's `PlatformTransactionManager`; both tables share **the same DB transaction**. If the transaction rolls back, both the processed record and outbox entry roll back together.
- PostgreSQL `ON CONFLICT DO NOTHING` is only a DB-level deduplication mechanism; when business logic requires **updating an outcome** or modifying previously processed data, you must also define versioning and a conflict resolution policy.
- Events are **not published directly** from the writer. A separate outbox publisher emits events post-commit and consumers must still support idempotency/deduplication, since the publisher itself can crash after sending but before marking `delivered`.
- Production code needs structured payloads, error observability, efficient batch writes, and handling for unexpected unique-key collisions; the snippet above prioritizes illustrating semantics.

If a writer directly invokes a payment API or sends an email inside a chunk, rolling back the DB transaction **does not undo** an external call that already succeeded. That requires an idempotency key accepted by the external service, an outbox pattern, or a separate reconciliation protocol.

### 10.3. Idempotency Does Not Replace Concurrency Control

Unique constraints prevent one class of duplicate writes, but do not eliminate all side effects or prevent two workers from wasting resources on the same partition. Whenever there is any chance **the old worker is still running** during reassignment, use **leases/fencing**:

- Each valid assignment receives a monotonically increasing epoch/fencing token.
- A worker may only write while its token remains valid; the target resource or write transaction must check the token atomically.
- When failing over to a new worker, the old token is invalidated; an old worker returning after a network split cannot commit further changes.

Simply keeping an `active=true` flag in the manager's memory or relying on heartbeats is insufficient to stop a network-partitioned worker from writing to the database.

## 11. Operational Runbook When a Worker Process Crash Is Detected

The procedure below is a **reference runbook**; adapt it to your specific architecture and Spring Batch version.

### Step 1: Identify the Exact Scope of Failure

Identify `jobName`, identifying job parameters, `JobInstance`, `JobExecution`, `StepExecution`/partition, worker identity, message ID, crash timestamp, and application deployment version. A single worker process may be running **multiple partitions**; never assume only one partition is affected.

On Kubernetes, inspect the container termination reason, restart count, pre-crash logs, DB connections, and broker state. If `OOMKilled`, check memory limits and chunk/buffer sizes; merely scaling up pod counts will not fix a memory issue.

### Step 2: Prevent Double Execution

Do not dispatch the same partition to another worker until you confirm the old worker has stopped **or** strong fencing is in place. If the manager/reconciler runs multiple replicas, use leader election, leases, or locking so two managers do not recover the same job concurrently.

### Step 3: Inspect Durable State

Read `JobRepository` via inspection APIs, cross-checking `JobExecution`, `StepExecution`, `ExecutionContext`, and the last update timestamp. Check the broker for in-flight requests, acks, redeliveries, and DLQs; then inspect the business DB, outbox, and output files.

If metadata is `STARTED` while no worker exists, classify it as an **orphan execution** requiring controlled handling. Do not automatically assume every chunk in that execution must rerun from scratch.

### Step 4: Choose Recovery Scope and Valid State Transitions

Determine whether the failure can still be surfaced within the current `JobExecution` or if the job needs to be restarted through framework mechanisms. If the job is still marked `STARTED`, a restart call may be rejected; resolve the stale state via a Spring Batch-compatible recovery flow first. Never run ad-hoc `UPDATE BATCH_* SET STATUS='FAILED'` SQL statements.

In remote partitioning, preserve completed partitions and prioritize recovering unfinished ones. In remote chunking, reconcile in-flight chunks and request/reply pairs; use deduplication to permit safe resends.

### Step 5: Relaunch with Correct Constraints

Preserve **the exact same identifying job parameters** when the goal is to restart the same `JobInstance`, while distinguishing non-identifying parameters that are safe to change. Changing identifying parameters creates a different `JobInstance`, re-running the entire business workload and bypassing old restart state.

Ensure code version, partition mapping, data snapshots, and reader configuration remain compatible with prior checkpoints. If the data schema or partitioning scheme must change, establish a migration/reconciliation plan instead of letting an old reader blindly resume.

### Step 6: Post-Recovery Reconciliation

Evaluate both **business outcomes** and **metadata**: expected record count, unique records written, outbox/pending events, status of every partition, retry/redelivery counts, remaining DLQ errors, and SLA lag. Document the root cause and remediation to prevent recurrence.

## 12. Design Decisions That Determine Fault Tolerance

| Decision | Risky Design | Preferred Design |
|---|---|---|
| Partitioning | Re-slicing by current row count on every retry | Stable logical keys, clear snapshots/ID ranges |
| Reader checkpoint | Keeping offsets in RAM only | Durable `ItemStream`/`ExecutionContext` with stable source and ordering |
| Messaging | Non-durable queues or acking before commit without a recovery protocol | Durable messages, appropriate acks, safe replay, and duplicate handling |
| Writer | Inserts without a business key, direct external API calls | Valid unique constraints/upserts, outbox, idempotency keys |
| Worker ownership | Treating a timeout as proof of worker death | Leases + fencing whenever concurrent execution is possible |
| Job metadata | Each worker using an ephemeral in-memory repository | Durable, HA `JobRepository` with proper transaction management |
| Scaling | Increasing concurrency indefinitely when backlog grows | Bounded by DB connection pools, lock contention, broker, and downstream limits |
| Deployment | Redeploying a new version mid-replay without schema compatibility checks | Versioning and compatibility for requests, checkpoints, and payloads |
| Monitoring | Checking only whether pods are Running | Tracking Batch status, partition progress, acks, DLQ, and business outcomes |

### JobRepository and Infrastructure Must Also Be Fault-Tolerant

Worker failover is meaningless if `JobRepository` uses an ephemeral database or if applications create in-memory metadata repositories. In production, the repository requires durable storage, proper backup and recovery, reliable transaction/locking behavior, and a database HA plan.

The broker must also provide retention and durability covering the recovery window. If messages expire quickly while a job stays failed longer, you need a reliable way to reconstruct requests from metadata rather than assuming messages remain in the queue.

When the manager runs multiple replicas, ensure only a single instance coordinates **any specific recovery**; manager autoscaling must not spawn duplicate executions of the same `JobExecution`.

## 13. Testing Crashes with Fault Injection

Do not rely solely on unit tests throwing exceptions in an `ItemProcessor`: those tests do not simulate a process dying post-commit or losing replies. You need integration tests with a durable DB and broker configured similarly to production.

A recommended staging test scenario:

1. Prepare an input dataset with a fixed count and unique identifiers, e.g., 100,000 orders.
2. Run a job with two or more workers; each partition has a stable name and data range.
3. Intentionally force-kill a **worker process** mid-processing. In a Linux test environment, `kill -9 <PID>` simulates an abrupt process termination; on Kubernetes, simulate container crash/`OOMKilled` with appropriate tooling. Never run fault injection on live production serving real business traffic.
4. Immediately inspect `JobRepository`, broker state, committed rows, and emitted events after the crash. Confirm that metadata may remain `STARTED`.
5. Let the system execute its recovery/runbook: fencing or confirming the old worker is dead, handling orphan state, and restarting/reassigning via supported mechanisms.
6. Repeat tests crashing **before commit**, **after commit but before ack/reply**, **on manager crash**, and **on network disconnect while the worker remains alive**.
7. Compare final output against a fault-free baseline; verify zero duplicate records, zero missing records, no unintended repeated side effects, and full traceability for every retry/redelivery.

### Concrete Pass Criteria

| Criterion | Expected Result |
|---|---|
| Completeness | Every item in the committed input snapshot has a valid outcome |
| Uniqueness | One business key produces only one business outcome as specified |
| Partition completion | Every partition's `StepExecution` reaches an appropriate terminal state, and the job finishes as expected |
| Replay | Redelivered messages or chunks produce no duplicate side effects |
| Orphans | No orphan `STARTED` executions remain without an explicit resolution |
| Split-brain prevention | An old worker cannot write once ownership has transferred |
| Recovery time | Time from detection to job completion stays within the RTO target |
| Acceptable data loss | Does not exceed the defined RPO; for workloads requiring zero record loss, verify every input item |

RTO (Recovery Time Objective) is the maximum acceptable time to recover; RPO (Recovery Point Objective) is the acceptable amount of data loss. For payment/reconciliation batches, business RPO is typically very strict; checkpointing is no excuse for losing records already present in the input.

## 14. Observability, Alerting, and Finding Post-Crash Bottlenecks

Monitor three groups of metrics together:

**Job/partition:** `BatchStatus`, `ExitStatus`, `readCount`, `writeCount`, `commitCount`, `rollbackCount`, start/last-updated times, retries, and pending partitions. A partition making no progress for too long warrants investigation, taking legitimate long chunks and I/O into account.

**Worker/process:** pod readiness, restarts, OOM kills, heap/native memory, CPU, GC pauses, thread count, waiting connection pools, DB latency, and downstream error rates. If crashes are caused by OOM, reducing chunk size, memory buffers, concurrency, or changing read/write patterns may be wiser than simply increasing heap.

**Messaging/output:** queue depth, oldest message age, unacked/in-flight messages, redeliveries, DLQ depth, request timeouts, missing replies, outbox backlog, duplicate rate blocked by unique keys, and reconciliation discrepancies.

An example of a practical alert: "A partition is in `STARTED`, `lastUpdated` is older than the operational threshold, no worker holds valid ownership, and progress has stalled." Combined criteria like these are far more reliable than watching `STARTED` alone or noticing a pod restart.

For large workloads, logs should carry `jobExecutionId`, `stepExecutionId`, `partitionName`, `messageId`, `businessKey`, and `workerId`. These keys link traces across manager, worker, broker, repository, and business systems.

## 15. Common Pitfalls

**"Kubernetes restarted the pod, so the partition will definitely resume."** A new pod has no built-in knowledge of the old partition's checkpoint or ownership. Job orchestration and recovery are still required.

**"Enabling retry handles SIGKILL."** Spring Batch retry only runs while the runtime is alive and catches an error; a dead worker cannot retry in place.

**"A timeout proves the worker hasn't committed."** A timeout only indicates a reply did not arrive in time. Before retrying, prepare for the possibility that the worker already committed.

**"The message broker guarantees exactly-once, so idempotency isn't needed."** Broker guarantees do not span your entire business database commit and external side effects; always verify the actual transaction boundary.

**"Changing `STARTED` to `FAILED` directly in the DB fixes everything."** Spring Batch metadata has relational links and checkpoints; uncontrolled row edits can corrupt restart history and cause duplicates or data loss.

**"`@StepScope` preserves reader state after a crash."** Scope only governs bean lifecycle; recoverable state requires durable checkpoints and a stable read source.

**"Keeping partition ID ranges disjoint is safe enough."** Partition replays, non-transactional side effects, or concurrent execution by old and new workers can still happen; you still need unique keys, idempotency/fencing, and reconciliation.

## 16. Pre-Production Failover Design Checklist

- [ ] Have local partitioning, remote partitioning, remote chunking, and checkpoint ownership been clearly distinguished?
- [ ] Do `JobRepository` and the message broker have appropriate durability, transaction support, and recovery capabilities?
- [ ] Does every partition/chunk have a stable identity, correlation ID, and input boundary?
- [ ] Are crash detection, timeouts, and handling of network-partitioned (still-alive) workers defined?
- [ ] Is there a safe procedure for resolving orphan `STARTED` executions without ad-hoc metadata edits?
- [ ] Is there a mechanism preventing two workers from holding write authority on the same partition during failover?
- [ ] Do the writer and all external side effects have suitable idempotency solutions?
- [ ] Have ack/retry/redelivery modes been validated alongside business transactions?
- [ ] Have crashes before/after commit, lost replies, manager crashes, and network splits been simulated?
- [ ] Are dashboards, alerts, runbooks, RTO/RPO targets, and post-recovery reconciliation steps in place?

## 17. Core Principles Summary

A worker process crash is a **process-loss failure**, not merely a chunk exception. When a crash occurs, JVM code cannot guarantee writing `FAILED`, sending a reply, or rolling back effects already committed in external non-transactional systems. Therefore, **JobRepository, the message broker, and business data must be reconciled together**.

A resilient solution rests on four pillars: **failure detection and verification**, **work ownership recovery**, **restart/replay from durable state**, and **idempotency to tolerate repeated execution**. Spring Batch provides the `JobExecution`/`StepExecution` model, checkpoints, and operational APIs; distributed architectures must complement these with infrastructure, protocols, fencing, observability, and runbooks. Implemented properly, the system scales across many workers while recovering cleanly when a process dies mid-workload.

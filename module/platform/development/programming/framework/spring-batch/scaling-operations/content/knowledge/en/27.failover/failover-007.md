# Timeouts and Dead Worker Detection in Distributed Spring Batch

When a Spring Batch job processes millions of records across multiple workers, the manager may **receive no reply** for many minutes even after dispatching requests. Does that mean a worker died, is processing a heavy partition, is throttled on CPU, is blocked on the database, lost network connectivity, or only lost its reply path? If the system treats every timeout as "worker dead" and immediately re-dispatches the same work, **two workers can mutate the same dataset concurrently**. Conversely, with no wait limit, the manager can stall indefinitely when a worker truly vanishes.

This lesson belongs to the **Failover** chapter of module `SPRING_BATCH_SCALING_OPERATIONS`: scaling Spring Batch via multi-threaded steps, parallel steps, partitioning, remote partitioning, and remote chunking while measuring bottlenecks, preserving thread safety, managing retry/restart, and operating within real resource limits. The topic **"Timeouts and Dead Worker Detection"** requires designing a **detect — verify — isolate — recover — reconcile** workflow, rather than just picking a timeout number.

Examples center on **Spring Batch Integration 5.2.x**, Java 17+, Spring Framework 6.x, RabbitMQ, and PostgreSQL. Mechanisms such as **application business heartbeats, leases, fencing, and detectors/dispatchers** here are **application-designed components**, not built-in Spring Batch switches. Time values and SQL snippets are illustrative and must be validated against actual latencies, versions, and infrastructure.

## 1. "Dead Worker" Actually Covers Several Distinct States

| Observed Symptom | Process Still Alive? | Might Work Still Be Progressing? | Accurate Conclusion |
| --- | --- | --- | --- |
| JVM killed via `SIGKILL`/`OOMKilled` | No | Not on that JVM; pre-crash commits persist | Worker process died; reconcile remaining work |
| JVM alive, threads deadlocked | Yes | Likely no | Process liveness alone never proves work progress |
| Long stop-the-world GC pause | Yes | Temporarily paused | Heartbeats may lag; avoid false positives |
| Broker connection lost | Possibly | Worker may still be committing to DB | Manager lost contact; **does not prove worker stopped** |
| Reply queue failed while request channel works | Yes | Possibly already finished | Lost reply does not mean lost business write |
| Very large partition or waiting on DB lock | Yes | Potentially slow or stalled | Must distinguish slow vs. stuck via progress |
| Zero worker consumers; requests sit in queue | Likely no process running | New requests unprocessed | Inspect broker ready/consumer counts rather than inferring from job status |
| Worker reached `COMPLETED`; manager still waits | Possibly exited | Outcomes may already be saved | Reconcile repository and reply routing |

**Principle:** a timeout signal tells you **something expected did not arrive within the allowed window**; it never by itself proves the root cause or whether business effects committed.

## 2. Five Signal Layers About a Worker

```mermaid
flowchart TD
    P["Process liveness: JVM / pod still running?"] --> C["Connectivity: broker, DB, API paths healthy?"]
    C --> W["Work progress: partition/chunk making progress?"]
    W --> O["Business outcome: committed accurately?"]
    O --> R["Has manager recorded the result?"]
```

1. **Process liveness:** PID/pod/process/OS heartbeat exists; health endpoint responds.
2. **Connectivity:** broker, database, HTTP, DNS, and reply paths work.
3. **Work progress:** worker updates committed item/chunk counts or recent progress milestones.
4. **Business outcome:** whether data committed and external side effects occurred.
5. **Acknowledgement:** `StepExecution`/`ChunkResponse`/manager received terminal status.

A worker can pass liveness probes while making **zero progress**, or finish committing while the **manager never sees the reply**. Separate **suspicion alerts** from **work-revocation decisions**.

## 3. How Remote Partitioning and Remote Chunking Differ

| Characteristic | Remote Partitioning | Remote Chunking |
| --- | --- | --- |
| Dispatched unit | One `StepExecutionRequest` per partition | One `ChunkRequest` holding chunk items |
| Who reads source data? | Worker `ItemReader` using `ExecutionContext` | Manager reads items; worker processes received chunk |
| Primary durable state | Child `StepExecution`/`ExecutionContext` in `JobRepository` | Manager `StepExecution`/reader checkpoint and chunk reply protocol |
| How manager waits | Reply aggregation or `JobRepository` polling | `ChunkResponse`s processed by manager |
| Worker dies mid-work | Partition recovers via metadata | Chunk request may redeliver; manager may await reply |
| What to reconcile | `stepExecutionId`, partition key, status, checkpoint | `jobId`, `sequence`, pending chunks, business idempotency |

In remote partitioning, a worker runs **a step execution**; in remote chunking, workers generally **do not get a separate child `StepExecution` per chunk**. Never equate "saw 0 chunk replies" directly with "0 step executions committed" or vice versa.

## 4. Diagram of Timeout Windows

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant W as Worker
    participant DB as Business DB
    participant JR as JobRepository
    M->>Q: Send request
    Q->>W: Deliver request
    W->>DB: Commit several chunks
    W->>JR: Update checkpoint (when applicable)
    Note over W: Worker slow / network lost / crashed?
    Note over M: Reply timeout expires
    M-->>M: Knows only "no reply yet"
    alt Worker still running
        W->>DB: Continues committing
        Note over M,W: Immediate resend risks duplicate execution
    else Worker truly dead
        Note over Q: Unacked request may redeliver
        Note over M: Needs recovery after reconciliation
    end
```

Crucially, **reply arrival time**, **commit time**, and **ACK time** can all differ. Broker and database operations are normally **non-atomic** unless governed by explicit distributed transaction design.

## 5. Seven Timeouts That Must Not Be Confused

| Timeout / Detector | Starts Counting From | What It Tells You | What It Does Not Guarantee |
| --- | --- | --- | --- |
| Broker publisher confirm timeout | Request publish | Broker did not confirm in time | That request definitely never entered the queue |
| Consumer delivery/ACK timeout | Broker delivers message, awaits ACK | Delivery wasn't ACKed within limit | That business DB didn't commit |
| Broker heartbeat / TCP idle detection | No frames/traffic on connection | Connection may no longer be healthy | Whether business threads make progress |
| Repository polling timeout | Manager waits for child `StepExecution`s to reach terminal state | Outcomes not reached within wait window | That worker died and reassignment is safe |
| Reply receive timeout | Manager waits for reply message | No reply arrived in wait window | That worker didn't commit/send output |
| HTTP/JDBC acquire/connect/read timeout | Waiting on pool, socket, or response | One I/O call didn't finish in time | That the whole step stopped |
| Business deadline / lease | Logical time window for an operation | SLA or lease exceeded if detector is accurate | That the old worker was blocked externally |

Setting timeouts too short triggers **false failures**; infinite timeouts inflate **MTTD (mean time to detect)** and stall jobs. Calibrate settings from **worst plausible latency + load + runtime behavior**, never from "each HTTP call averages 100 ms."

## 6. Spring Batch Remote Partitioning: Repository Polling Timeout

In Spring Batch Integration 5.2, `MessageChannelPartitionHandler` provides:

- `setPollInterval(long)`: interval between manager polls of `JobRepository`, in **milliseconds**; defaults to roughly **10 seconds**.
- `setTimeout(long)`: wait limit **when using repository polling**, in **milliseconds**; defaults to **-1 (no timeout in this mechanism)**.
- `setJobExplorer(...)`: reads worker metadata.

These parameters **never send a kill signal** to workers and **never turn `STARTED` into `FAILED` automatically**. Upon timeout, evaluate manager step and worker state per how the framework/application handles exceptions.

### 6.1. Manager Step Configuration Example with Spring Batch 5.2 Builder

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
class InvoicePartitionManagerConfig {

    @Bean
    Step invoicePartitionManager(
            JobRepository repository,
            JobExplorer explorer,
            @Qualifier("invoicePartitioner") Partitioner partitioner,
            @Qualifier("partitionRequests") MessageChannel requests) {
        return new RemotePartitioningManagerStepBuilder(
                "invoicePartitionManager", repository)
                .partitioner("invoiceWorker", partitioner)
                .gridSize(12)
                .outputChannel(requests)
                .jobExplorer(explorer)
                .pollInterval(5_000L)
                .timeout(900_000L)
                .build();
    }
}
```

This example **selects repository polling** by **omitting an input reply channel**; `Partitioner`, broker-backed `partitionRequests`, worker step, and infrastructure beans must be defined separately. The 5-second and 15-minute numbers are **purely illustrative**; real partition runtimes can be far longer.

**Technical boundary:** `gridSize(12)` hints partition count to the partitioner, **not 12 processes/threads**. The builder's timeout is **repository polling wait time**, not socket, JDBC, or heartbeat timeout. Never reuse the word `timeout` across layers without stating its exact scope.

### 6.2. Manager Using Reply Aggregation

When configuring `inputChannel(...)` to receive replies, waiting is governed by the **`MessagingTemplate`/gateway receive timeout and aggregator**, not automatically by repository polling `.timeout(...)`. The Javadoc notes that reply timeouts must exceed remote step completion time. A partition might run 40 minutes; a 30-second receive timeout causes false alarms unless you use an asynchronous protocol with explicit state tracking.

Reply aggregators can store correlation/pending state inside the manager process. After a manager crash, **old replies may no longer match the in-RAM state of the new manager**. Use durable reply transport, routing, and reconciliation—or repository polling where appropriate.

## 7. Spring Batch Remote Chunking: `maxWaitTimeouts` Differs from a Deadline

In Spring Batch 5.2 remote chunking, `RemoteChunkingManagerStepBuilder.maxWaitTimeouts(int)` configures how many times the manager polls for **non-null** results when finishing the step with pending requests. It acts as a **multiplier on the receive timeout** configured separately on the `MessagingTemplate`/gateway (writer default wait count is **40**).

Illustrative calculation:

```text
Gateway receive timeout:       5000 ms
maxWaitTimeouts:                  24
Max consecutive empty wait ≈ 24 × 5 s = 120 s
```

This is **sizing intuition for the wait loop**, not a strict end-to-end wall-clock job deadline. Interleaved replies, broker latency, send/receive delays, message processing, pending counts, and implementation details vary total elapsed time. Never set `maxWaitTimeouts=24` and claim workers are automatically cancelled at 120 seconds.

### 7.1. Remote Chunking Manager Step Example

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step invoiceRemoteChunkManager(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<Invoice> invoiceReader,
        @Qualifier("chunkRequests") MessageChannel requests,
        @Qualifier("chunkReplies") PollableChannel replies) {

    return new RemoteChunkingManagerStepBuilder<Invoice, Invoice>(
            "invoiceRemoteChunkManager", repository)
            .chunk(100)
            .transactionManager(transactionManager)
            .reader(invoiceReader)
            .outputChannel(requests)
            .inputChannel(replies)
            .maxWaitTimeouts(24)
            .build();
}
```

`Invoice` is an illustrative DTO, and the `@Bean` method sits inside a `@Configuration` class; a real project needs reader, channels, broker adapters, serializers, and workers. **Note:** the builder above sets the retry wait count without configuring the illustrative 5-second gateway `receiveTimeout`; configure `MessagingTemplate` separately if explicit bounds are needed and verify behavior in integration tests.

`maxWaitTimeouts` does not replace broker dead-lettering, consumer ACKs, or idempotent writers. A chunk committed by a worker whose reply was lost can still redeliver after recovery.

## 8. Broker Heartbeats Do Not Measure Item Processing Progress

In RabbitMQ, protocol heartbeats detect **an unresponsive TCP connection** within a negotiated interval. Heartbeats can continue firing from the I/O/connection thread while the worker's business thread is stuck in SQL or crunching millions of records.

Therefore:

- **Heartbeat OK**: broker socket is alive; **does not assert** the processor is making progress.
- **Heartbeat timeout**: suspects connection loss; **does not prove** the worker's DB transaction rolled back.
- **Consumer ACK received**: broker recorded delivery completion; **does not mean** manager received `StepExecution`/`ChunkResponse`.
- **Message still unacked**: delivery not ACKed yet; may be legitimately slow or stalled.

Per RabbitMQ semantics, with manual ACKs, if a channel/connection closes before ACK, unACKed deliveries are **requeued/redelivered** once the broker detects closure. Detection lag is non-zero; during a network partition, both sides can disagree temporarily.

**Never treat TCP link heartbeats as worker-progress heartbeats.** If you want to catch a stalled business step, emit a dedicated progress signal.

## 9. Consumer Acknowledgement Timeouts: Avoid Killing Long Partitions

Some broker/queue configs enforce a delivery acknowledgement timeout. If a remote partitioning request takes tens of minutes before the container listener ACKs, the broker's ACK deadline can expire mid-step, closing the consumer channel or redelivering per policy.

Your design must answer:

1. How long can a `StepExecutionRequest` keep a consumer delivery **unacked**?
2. Which ACK mode does the listener container use (`AUTO`/`MANUAL`/`NONE` depending on adapter)?
3. On processing failure, is the request **requeued, rejected, or sent to DLQ**? Is there a retry budget?
4. If the worker sends a reply yet the ACK fails to reach the broker, will the request redeliver?
5. What idempotency and metadata guards run if the same `StepExecutionRequest` redelivers?

**No single broker timeout fits every partition.** Base limits on actual partition duration, broker version, and client ACK policies. Auto-ACKing on delivery risks **losing requests if the worker dies before processing**; manual post-commit ACKs cut delivery loss without eliminating duplicates.

## 10. Failure Detectors Should Return "Suspect," Not Auto-Trigger Reruns

In distributed systems, "slow worker" and "dead worker" cannot always be cleanly separated by timeout alone. A solid detector combines **multiple signals**:

```mermaid
flowchart TD
    T["Request/partition exceeds wait SLA"] --> L{"Process/pod alive?"}
    L -- "No" --> M["Check JobRepository + broker + business outputs"]
    L -- "Yes / unclear" --> H{"App heartbeat and progress recent?"}
    H -- "Progressing" --> W["Keep ownership, warn slow, monitor"]
    H -- "Heartbeat OK, progress stalled" --> S["Suspect stuck: thread dump, DB locks, GC, CPU"]
    H -- "Heartbeat lost" --> N["Suspect disconnect/crash: verify multiple sources"]
    M --> F["Isolate old owner and reconcile before recovery"]
    S --> F
    N --> F
    F --> R{"Is execution safe to restart?"}
    R -- "Not yet" --> O["Keep investigating / drain / fence"]
    R -- "Yes" --> J["Restart via JobRepository + idempotency"]
```

**Never equate** a "no progress for 60s" alarm with "resend every partition after 60s." Resolve old worker ownership and committed results before reassigning.

## 11. Application Heartbeats: Two Distinct Timestamps

Strong observability tracks **two timestamps**:

- `lastSeenAt`: last time the process/worker agent emitted a liveness signal.
- `lastProgressAt`: latest time with **valid progress evidence**, such as a chunk commit, checkpoint, or advancing business offset.

Example:

```text
workerId=worker-04
instanceId=pod-04:boot-8f1
jobExecutionId=15020
stepExecutionId=15107
lastSeenAt=10:20:30
lastProgressAt=10:15:10
committedChunks=27
status=RUNNING
```

This snapshot shows **the worker process is still reporting alive**, yet **5 minutes 20 seconds passed with no progress**—insufficient to declare it dead. It might be executing an 8-minute transaction, or blocked on a DB lock.

**Never fake progress by incrementing a counter on every heartbeat tick:** a deadlocked worker would look healthy. Conversely, a reader committing checkpoints only per chunk naturally shows zero progress mid-long-chunk; calibrate thresholds to chunk duration.

### 11.1. Heartbeats Are Not Spring Batch Checkpoints

`StepExecution`/`ExecutionContext` follow the batch lifecycle with specific transaction/checkpoint semantics. Updating metadata columns like `BATCH_STEP_EXECUTION.STATUS`/`LAST_UPDATED` out-of-band to mimic heartbeats can break restarts.

If dedicated heartbeats are needed, write to an **independent table/metric** or monitoring service:

```text
worker_health(worker_id, instance_id, last_seen_at, lifecycle_state)
partition_progress(job_execution_id, step_execution_id,
                   owner_id, last_committed_at, committed_chunks)
```

This is an **application schema**, not built-in Spring Batch tables. If the heartbeat DB shares a connection pool already saturated by processors, delayed heartbeats can signal **DB starvation** rather than JVM death. Monitoring must account for that coupling.

## 12. Leases, Ownership, and Fencing: Timeouts Must Pair with Write Authority

A **lease** states that Worker A holds permission to process partition P **until a given timestamp**; it expires if A fails to renew. Yet **lease expiry does not kill A**. A might expire due to a network blip while still writing to the DB; B acquires the new lease and writes to the same partition—causing **split-brain**.

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lease store
    participant B as Worker B
    participant DB as Business DB
    A->>L: Claim partition07, generation=8
    L-->>A: OK, lease until 10:05
    Note over A: Slow network / GC pause
    B->>L: After 10:05, claim generation=9
    L-->>B: OK, new owner
    A->>DB: Attempt commit with generation=8
    DB-->>A: Fencing rejects if integrated
    B->>DB: Commit with generation=9
    DB-->>B: Success
```

A **fencing token** (such as a monotonically increasing `generation` number) enables the **write layer** to reject operations from deposed owners. Checking tokens in the lease table only **after already calling a payment API** still allows A's external effect; pair with downstream idempotency/fencing or proper transaction/compensation models.

### 12.1. Illustrative Lease Store Schema

PostgreSQL, **application-owned table**, not a replacement for `BATCH_STEP_EXECUTION`:

```sql
CREATE TABLE partition_lease (
    job_instance_key   VARCHAR(180) NOT NULL,
    partition_key      VARCHAR(100) NOT NULL,
    owner_id           VARCHAR(150),
    generation         BIGINT NOT NULL DEFAULT 0,
    lease_until        TIMESTAMPTZ,
    last_seen_at       TIMESTAMPTZ,
    last_progress_at   TIMESTAMPTZ,
    committed_chunks   BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (job_instance_key, partition_key)
);
```

Here `job_instance_key` must derive from **stable logical identity** (e.g., `JobInstanceId` or a managed snapshot+partition scope). Never key solely by partition name when multiple `JobInstance`s run concurrently, since `partition00` repeats across dates.

### 12.2. Claiming an Expired Lease and Incrementing the Fencing Token

Assuming the lease row already exists:

```sql
UPDATE partition_lease
   SET owner_id = :ownerId,
       generation = generation + 1,
       lease_until = clock_timestamp() + INTERVAL '2 minutes',
       last_seen_at = clock_timestamp()
 WHERE job_instance_key = :jobInstanceKey
   AND partition_key = :partitionKey
   AND (owner_id IS NULL OR lease_until < clock_timestamp())
RETURNING generation, lease_until;
```

If **1 row** updates, the caller claimed the new lease under DB atomicity. If **0 rows**, an active owner still holds the lease or the key doesn't exist; do not force concurrent execution. Production code must also cover row-creation races, unique constraints, transaction isolation, and expiration policies.

**Time caveat:** PostgreSQL `clock_timestamp()` uses the DB server's clock, avoiding pod-to-pod clock skew. Still, DB clocks can experience OS adjustments or timekeeping anomalies; test NTP/clock edge cases. Never compute or compare `lease_until` using individual worker clocks if significant skew exists.

### 12.3. Renewing a Lease Only for the Valid Owner + Generation

```sql
UPDATE partition_lease
   SET lease_until = clock_timestamp() + INTERVAL '2 minutes',
       last_seen_at = clock_timestamp()
 WHERE job_instance_key = :jobInstanceKey
   AND partition_key = :partitionKey
   AND owner_id = :ownerId
   AND generation = :generation
   AND lease_until > clock_timestamp()
RETURNING generation;
```

A worker observing **0 rows updated** must treat it as **lost ownership**: stop taking new work, stop processing cleanly at a safe boundary, and **never write further side effects** without valid fencing.

Update `last_progress_at` and `committed_chunks` only after **commit confirmation**—never bump them on every renewal. If the business DB is separate from the lease DB, progress reports may lag or drop despite business commits; logs, timers, and reconciliation must tolerate eventual consistency.

### 12.4. Leases Supplement, Never Replace, Framework Restarts

Spring Batch partition restarts rely on `JobRepository`, `StepExecution`, and checkpoints. **Never launch two concurrent `JobExecution`s for the same `JobInstance`** solely because an application lease expired. Fencing limits side effects, yet does not turn a `STARTED` step execution into a valid framework-restartable state by itself.

## 13. Detector State Models Should Be Multi-Tiered

An operational state machine might define:

```text
HEALTHY
  -> SLOW              latency exceeds budget while progress continues
  -> SUSPECT           signal lost or progress stalled past threshold
  -> INVESTIGATING     liveness / broker / metadata disagree
  -> ISOLATING         old worker needs fencing/draining
  -> CONFIRMED_LOST    verified no valid owner remains
  -> RECOVERING        orchestration executes controlled restart/redelivery
  -> RECONCILED        outcomes verified
```

This is an **application/runbook model**, not Spring Batch's `BatchStatus`. Never insert `SUSPECT` or `RECOVERING` into `BATCH_STEP_EXECUTION.STATUS`. Keep detector states in a dedicated monitoring/incident store.

### Why Include a `SUSPECT` Stage?

Over asynchronous networks, "missing a signal" only justifies suspicion. A 50-second stop-the-world GC pause can miss consecutive heartbeats before the worker resumes committing normally. If the detector hands the partition to B immediately, conflict ensues even while A runs fine.

**Revocation rule:** separate (1) **flagging `SUSPECT`/alerting** from (2) **fencing old owner and authorizing new owner**. Step 2 demands stronger preconditions and idempotent data handling.

## 14. Choosing Heartbeat Intervals and Deadlines from Real Metrics

Suppose the target is detecting a dead JVM within a few minutes. Illustrative design:

```text
Heartbeat interval       H = 15 s
Miss threshold           N = 4 misses
Heartbeat suspicion      approx N × H = 60 s
Lease TTL                L = 150 s
P99 chunk commit         P = 80 s
Observed P99.9 GC pause  G = 12 s
Network/DB jitter budget J = 20 s
```

These thresholds **do not guarantee** exact 60-second detection: scheduling drift, disconnects, and scrape intervals vary detection latency. `L` must allow headroom for legitimate renewal delays without holding stalled work excessively long when an owner dies.

**No single formula** like `L = P + G + J` fits all setups because heartbeats may run on a separate thread or share business transactions. Instead, measure real latencies:

- Heartbeat send/receive p95/p99/p99.9 latency.
- Stop-the-world GC pauses, CPU throttling, and container pauses.
- DB pool acquire wait, broker reconnects, and network partitions.
- Chunk commit p95/p99 and reasonable max partition runtime.
- False-positive frequency and post-kill MTTR.

Set thresholds **per workload class**. A partition reading a 2 TB file may run for hours while committing chunks every 20 seconds; a partition running a 25-minute stored procedure shows zero chunk progress for 25 minutes. A 60-second progress timeout **cannot apply to both**.

### 14.1. Timeouts Are Not Business SLA Deadlines

A job with an SLA to finish before 06:00 does not imply every partition must reply within 60 seconds. Separate:

```text
Network/transport deadline:  waiting on one I/O operation
Worker heartbeat deadline:   suspecting unresponsive process
Progress stall threshold:    suspecting zero forward progress
Partition max duration:      operational budget for one partition
Job SLA/deadline:            commitment to downstream business
```

Upon SLA breach, **stop/alert/escalate** differs from **kill/reassign**. `JobOperator.stop(...)` is cooperative and does not instantly abort custom user code or blocking remote API calls.

## 15. False Positives: Worker Alive Yet Flagged Dead

Common causes:

| Scenario | Why Detector Misclassifies | Mitigation |
| --- | --- | --- |
| Stop-the-world GC | Timers and heartbeat threads pause | Measure GC pause tails, size grace window accordingly |
| Kubernetes CPU throttling | Insufficient CPU time slice | Track `cpu.stat`, budget heartbeat and CPU |
| DB connection pool exhausted | DB heartbeat cannot acquire connection | Decouple health signals, monitor pool waits |
| Flaky broker network | Replies/heartbeats fail to reach manager | Independent broker metrics and process health |
| Large chunk commits | `lastProgressAt` ages while work proceeds | Size threshold to p99 chunk duration; avoid premature retries |
| Clock skew | Comparing timestamps from unsynchronized hosts | Prefer DB server time or monotonic elapsed durations |
| Overloaded manager | Manager falls behind polling replies | Check manager CPU/GC/queues before blaming workers |
| Stale monitoring cache | Dashboards lag behind real events | Compare raw timestamps and scrape lag |

When the manager times out due to its own overload, adding workers won't fix the root cause. If the manager's reply channel backs up, workers may finish cleanly while the manager reports missing replies.

## 16. Liveness, Readiness, and Startup Probes on Kubernetes

Kubernetes distinguishes:

- **`startupProbe`:** whether the app finished initializing before liveness/readiness checks start.
- **`livenessProbe`:** whether the process should **be restarted** when unhealthy by application criteria.
- **`readinessProbe`:** whether the process is ready to **receive traffic via a Service**.

Example **Pod container with HTTP health endpoints**:

```yaml
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 10
  failureThreshold: 24

livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: 8080
  periodSeconds: 15
  timeoutSeconds: 2
  failureThreshold: 4

readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: 8080
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

This **configuration snippet** assumes Spring Boot Actuator probe endpoints are enabled and workers expose an HTTP server. Headless consumer workers without an HTTP port require a process-appropriate probe (or a dedicated HTTP management endpoint). Values are illustrative; benchmark under slow startup or GC.

### 16.1. Does `readiness=false` Stop a Broker Consumer?

**Not automatically.** Kubernetes readiness stops routing traffic **via Service EndpointSlices**, yet a RabbitMQ listener maintaining an outbound connection to the broker **does not stop consuming** simply because its Pod turns `NotReady`. To drain consumers, the application must explicitly control `MessageListenerContainer`/consumer registration and ACK/ownership lifecycle.

### 16.2. Avoid External-Dependency Liveness Probes

If a liveness endpoint queries the DB/broker and fails whenever the DB has a brief network blip, Kubernetes can restart **every worker simultaneously**, triggering a reconnect storm and worsening the outage. Liveness should reflect conditions requiring a process restart; keep external dependencies in readiness or dedicated health checks. Probes never replace business progress monitoring.

A `livenessProbe` returning 200 while business threads are deadlocked is a **false negative**; add dedicated watchdog/progress detection to catch stuck processing.

## 17. Graceful Shutdown and Rolling Deployments

To minimize duplicates during scale-downs or redeployments:

1. Transition the instance to **DRAINING**, stopping new requests.
2. Stop/suspend listeners via container APIs—not just flipping Kubernetes readiness false.
3. Wait for active partitions/chunks to reach a **safe commit point** within `terminationGracePeriodSeconds`.
4. Send ACKs/replies cleanly once broker and business conditions are met.
5. Release resources (`ItemStream.close`, DB/HTTP pools) and record lifecycle state.
6. If grace expires and the process gets killed, expect redelivery; **idempotency** must hold.

There is **no guarantee** `@PreDestroy`/`ItemStream.close` executes on kernel `SIGKILL` or OOM kills. Moreover, a worker mid-way through a 40-minute step cannot "gracefully drain" within a 30-second grace period; design matching checkpoint/stop/resume strategies.

## 18. Observing `JobRepository` Metadata Without Mistaking It for a Heartbeat

Default tables typically include `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and `BATCH_STEP_EXECUTION_CONTEXT`. To inspect state:

```sql
SELECT JOB_EXECUTION_ID, JOB_INSTANCE_ID,
       STATUS, EXIT_CODE, START_TIME, END_TIME
FROM BATCH_JOB_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId;
```

```sql
SELECT STEP_EXECUTION_ID, JOB_EXECUTION_ID, STEP_NAME,
       STATUS, EXIT_CODE, READ_COUNT, WRITE_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT, START_TIME, END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
```

These queries are **read-only** and assume default table names. In remote partitioning, child steps carry names like `invoiceWorker:partition07`; `ExecutionContext` stores input bounds/snapshot and checkpoints.

**Key observation:** `BatchStatus.STARTED` can linger after a JVM dies without updating status. `WRITE_COUNT`/`COMMIT_COUNT` reflect execution metadata and cannot substitute for reconciling external side effects. Metadata timestamps are not 1-second heartbeats; they update at lifecycle/commit points, so an active step may not refresh `LAST_UPDATED` as frequently as expected.

### 18.1. Using `JobExplorer` for a Recovery Dashboard

Java snippet reading execution state:

```java
import org.springframework.batch.core.JobExecution;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.explore.JobExplorer;

public final class BatchExecutionInspector {
    private final JobExplorer explorer;

    public BatchExecutionInspector(JobExplorer explorer) {
        this.explorer = explorer;
    }

    public void inspect(long jobExecutionId) {
        JobExecution job = explorer.getJobExecution(jobExecutionId);
        if (job == null) {
            throw new IllegalArgumentException("Unknown JobExecution");
        }
        System.out.printf("job=%d status=%s%n",
                job.getId(), job.getStatus());
        for (StepExecution step : job.getStepExecutions()) {
            System.out.printf("step=%s id=%d status=%s commits=%d%n",
                    step.getStepName(), step.getId(),
                    step.getStatus(), step.getCommitCount());
        }
    }
}
```

`JobExplorer` reads a metadata snapshot at query time; it is not a live control channel and never "pings" workers. A manager missing `ChunkResponse`s must inspect broker and in-memory pending state, because remote chunking does not create child `StepExecution`s per request.

## 19. When a Worker Truly Dies, How Does Spring Batch Restart?

Spring Batch distinguishes:

- **`JobInstance`:** job name + identifying `JobParameters`.
- **`JobExecution`:** one run attempt of a `JobInstance`; valid restarts create a new execution.
- **`StepExecution`:** a step execution; remote partitioning tracks one per partition.

If a worker process crashes abruptly, the repository **does not automatically know the process died**, leaving metadata `STARTED`. Spring Batch documentation notes this requires **an operational/manual reconciliation decision** on whether to mark the execution `FAILED` or `ABANDONED`; mark `FAILED` only when restart is genuinely authorized and restart data is valid.

**Never run ad-hoc `UPDATE BATCH_STEP_EXECUTION SET STATUS='FAILED'` or spin up a new manager while the old owner lives.** If an emergency procedure must update metadata for an orphan execution, follow an approved runbook with liveness/ownership checks, backups/audits, cross-table consistency verification, and follow-up—never treat it as an automated reaction to timeouts.

For executions already in `FAILED` or `STOPPED`, invoke `JobOperator.restart(...)` when restartable and metadata is valid:

```java
import org.springframework.batch.core.launch.JobOperator;

public final class ControlledRestartService {
    private final JobOperator operator;

    public ControlledRestartService(JobOperator operator) {
        this.operator = operator;
    }

    public Long restartAfterOperatorApproval(long failedExecutionId)
            throws Exception {
        // Caller has verified old worker/manager stopped or is fenced,
        // and input snapshot + restart context remain valid.
        return operator.restart(failedExecutionId);
    }
}
```

This method neither checks liveness nor resolves orphan `STARTED` states. `JobOperator.stop(...)` is a **cooperative** stop request, not an external force-kill. Restarting a Kubernetes Pod does not automatically restart a `JobInstance`.

## 20. When the Manager Dies While Workers Remain Alive

Missing replies from a worker can happen because **the manager died** before reading replies or lost its reply channel connection:

```text
T0 manager publishes partition07 request
T1 worker receives and starts
T2 manager JVM crashes, losing pending reply state in RAM
T3 worker keeps committing chunks
T4 worker COMPLETED, reply published
T5 new manager starts without old wait state
```

Never resolve this by having "the new manager immediately resend partition07." In remote partitioning, **repository polling** can leverage committed `StepExecution` state during reconciliation, though it **does not automatically re-send never-published requests** if the manager died mid-dispatch. With reply aggregation, resolve routing, ownership, and pending correlations from the prior run.

If an old `JobExecution` still has live workers, restarting immediately risks two streams writing the same input. Determine ownership, wait/drain, or fence old workers before choosing a valid restart path.

## 21. Reply Routing to Avoid False Timeouts

If multiple manager instances listen on **one shared reply queue** as competing consumers, replies meant for A can be delivered to B. When B drops/ACKs them, A keeps waiting and flags the worker "missing" even though the worker hit `COMPLETED`.

Ensure the design provides:

- Replies routed to the right manager/`JobExecution`, or a shared router/aggregator with exact correlation.
- Protocol validation of `jobExecutionId`/`stepExecutionId` (partitioning) or `jobId`/`sequence` (chunking).
- Stale, duplicate, and out-of-order replies never double-counting outcomes.
- Recovery if replies were received into an **in-RAM** `QueueChannel` before the manager JVM crashed; broker queue durability **does not cover** ACKs into in-memory channels.

**Reply routing bugs are transport/correlation bugs**, not dead workers. Alert separately on `unmatched_reply`, `stale_reply`, `duplicate_reply`, and `manager_pending_without_worker_activity`.

## 22. Distinguishing Resource-Induced Timeouts from Real Failures

An overloaded worker may reply slowly while still performing valid work:

| Resource | What Can Happen | Where to Check |
| --- | --- | --- |
| Container CPU quota | Threads and GC get throttled | `cpu.stat`, CPU usage, GC pauses |
| Heap / memory | Long GC pauses or kernel OOM kills | Heap metrics, `memory.events`, pod restarts |
| JDBC pool | Reader/writer wait on connections; long TXs | Active/idle/pending counts, DB locks |
| HTTP pool / upstream | Processor waits on leases; response timeouts | Leased/pending, HTTP p99, 429/503 |
| Broker prefetch | Consumer hoards many unACKed requests | Ready/unacked counts, consumer count |
| Database locks | Partition blocks while liveness stays OK | Lock waits, SQL duration |
| File I/O / FDs | Very slow reader or `EMFILE` | I/O wait, `/proc/PID/fd`, disk space |

Simply raising timeouts to mask pool congestion **slows down dead-worker detection** without improving throughput. Measure the **true bottleneck**, then tune concurrency, pools, chunk sizes, timeouts, and job SLAs together.

## 23. Sizing Timeouts to Workload and Worker Count

Suppose 24 partitions, 6 worker instances, each running at most 2 concurrent partitions. Nominal concurrency is:

```text
active partitions <= 6 × 2 = 12
partitions total  = 24
completion waves  ≈ ceil(24 / 12) = 2 (assuming balanced partitions)
```

If partitions **average 8 minutes** yet **`p99 = 25 minutes`** due to skew or DB locks, a 10-minute repository polling timeout flags failures on **valid slow partitions**. Account for p99/p99.9, queue wait, and tail latency. Excessively huge timeouts (e.g., 24 hours) delay catching genuinely dead workers.

A helpful separation:

1. **Soft SLA warning:** partition exceeds p95 duration; alert only.
2. **Progress suspicion:** zero chunk commits beyond workload-calibrated threshold.
3. **Connectivity/liveness suspicion:** missing heartbeat/process health for multiple intervals.
4. **Hard operational deadline:** trigger isolation runbook and stop/restart decision.

Never configure **the exact same timeout** for a 2-minute ETL partition and a 2-hour ML partition. If work skews heavily, fix **partition sizing/skew** rather than merely stretching timeouts.

## 24. Safe Failover Workflow: Verify Before Reassigning

```mermaid
flowchart TD
    A["Alarm: reply/progress timeout"] --> B["Gather evidence from 4 sources"]
    B --> P["Process/pod health"]
    B --> Q["Broker ready/unacked/reply/DLQ"]
    B --> J["JobRepository + context"]
    B --> D["Business DB/external effects"]
    P --> C{"Could old worker still write?"}
    Q --> C
    J --> C
    D --> C
    C -- "Yes / unclear" --> X["No duplicate dispatch; investigate, drain/fence"]
    C -- "No, verified" --> Y{"Execution/restart context valid?"}
    X --> Y
    Y -- "Not yet" --> Z["Escalate / controlled manual reconciliation"]
    Y -- "Yes" --> R["Redelivery/restart via right orchestration"]
    R --> V["Reconcile outputs, statuses, and pending messages"]
```

**No single "failover-safe" button fits all workloads.** If a worker committed several chunks to DB without replying, replay may be safe via an idempotent writer; if it called a non-idempotent payment API, investigate or compensate before retrying.

## 25. Idempotency: The Backbone Behind Every Timeout and Redelivery

Suppose a request processes `invoiceId=9107`. Worker A writes to the DB and crashes before sending a reply; the broker delivers the request to Worker B. B reprocessing it is **expected under at-least-once delivery**, not a broker bug.

### 25.1. Writing Results by Unique Business Key

PostgreSQL example:

```sql
CREATE TABLE normalized_invoice (
    snapshot_id       VARCHAR(100) NOT NULL,
    invoice_id        BIGINT NOT NULL,
    normalized_amount NUMERIC(18,2) NOT NULL,
    PRIMARY KEY (snapshot_id, invoice_id)
);

INSERT INTO normalized_invoice(snapshot_id, invoice_id, normalized_amount)
VALUES (:snapshotId, :invoiceId, :normalizedAmount)
ON CONFLICT (snapshot_id, invoice_id)
DO UPDATE
  SET normalized_amount = EXCLUDED.normalized_amount;
```

This example is idempotent only for **deterministic computation**: identical snapshot and input always yield the same normalized amount. If the operation credits balances or triggers payments, enforce idempotency keys, conditional updates, or downstream contracts rather than treating any upsert as sufficient.

### 25.2. When the Request Is a POST to an External System

```text
T1  POST /charge?operationKey=invoice9107:pay:v1
T2  Server completes charge
T3  Reply lost / timeout
T4  Worker B retries with identical operationKey
```

The target system must **honor the exact operation key** and return or allow querying the processed outcome. Minting a fresh random UUID per retry defeats deduplication. When an API lacks idempotency, rely on outboxes, reconciliation, and business compensation—never turn timeouts into "unconditionally re-charge."

### 25.3. Transport Layer vs. Business Layer

```text
At-least-once dispatch + business deduplication
    => achieves domain-appropriate effectively-once outcomes

Broker ACK / JobRepository status
    != proof of exactly-once external side effects
```

Design response correlation and idempotency **independently**: a duplicate chunk reply may reflect an already-processed request; never double-count business summaries just because two messages arrived.

## 26. Runbook When Manager Reports "Worker Timeout"

### Step 1 — Scope Accurately

Collect `jobInstanceId`, `jobExecutionId`, `stepExecutionId` (or chunk `jobId`/`sequence`), worker/pod instance, queue, request send time, reply deadline, last heartbeat/progress timestamps, and deployment version. Specify the timeout type: **repository polling, reply receive, broker heartbeat, consumer ACK, HTTP/JDBC, or business SLA**.

### Step 2 — Check Whether the Worker Is Alive

Inspect pod status and last termination reason, process liveness, container restart count, app heartbeats, broker connections/consumer counts, and CPU/GC metrics. For a live process with stalled progress, capture thread dumps, DB locks, and pool waits if permitted.

### Step 3 — Reconcile the Broker

Inspect ready/unacked counts, redeliveries, DLQs, consumer connectivity, publisher confirms, and reply queues. **An empty queue does not prove requests finished**: messages may never have been published or may have been ACKed before business completion.

### Step 4 — Reconcile `JobRepository`

Read statuses and checkpoints of relevant `StepExecution`s. Do not treat `STARTED` as a heartbeat; do not mutate statuses to force restarts. For remote chunking, inspect the manager step and pending chunk correlations rather than searching for non-existent child partition `StepExecution`s.

### Step 5 — Reconcile Business Data

Cross-check business IDs/snapshots, row counts and sums/checksums, operation idempotency keys, and external side effects. Distinguish chunks committed without replies from uncommitted work.

### Step 6 — Isolate and Decide

If the old worker might still be running, **do not double-dispatch**. Drain, fence, and establish ownership first. If the worker is truly dead, proceed with redelivery or valid framework restarts using checkpoints and dedup—keeping partition names and ranges intact.

### Step 7 — Monitor and Close Incident

Track the job through completion, reconcile **zero missing/duplicate records**, verify stale replies and unacked messages, and confirm the timeout root cause was fixed. Record MTTD, MTTR, false positives, and SLA impact.

## 27. Quick Operator Decision Matrix

| Inspection Finding | Preferred Action | What Not to Do |
| --- | --- | --- |
| No reply, worker still committing steadily | Warn slow, continue monitoring | Restart same partition immediately |
| No progress, live process, waiting on DB lock | Diagnose SQL/DB, adjust timeout budget | Label DEAD and requeue |
| Worker `OOMKilled`, request unacked | Reconcile, await safe redelivery/restart | Assume DB rolled back all side effects |
| Worker `COMPLETED`, reply lost | Inspect repository, reply queue/routing | Rerun side effects without dedup |
| Manager died, worker still running | Fence new manager, establish ownership | Launch new `JobInstance` on same input unchecked |
| Broker heartbeat lost, pod alive | Check network/heartbeat/channel and DB activity | Conclude worker JVM died |
| Lease expired, old worker not confirmed stopped | Fence at business store, investigate | Rely on TTL alone to let B write |
| Orphan `STARTED` job execution | Controlled manual recovery | Arbitrarily SQL-update a single field |
| Queue DLQ holds poison message | Analyze schema error, controlled quarantine/replay | Infinite requeue causing retry storm |

## 28. Required Logging, Tracing, and Metrics

To debug timeouts, every event should carry IDs linkable across manager, broker, and worker:

```text
event=partition_dispatched
jobExecutionId=15020
stepExecutionId=15107
partitionKey=partition07
requestId=req-15107

event=worker_progress
workerId=worker-04
instanceId=pod-04:boot-8f1
jobExecutionId=15020
stepExecutionId=15107
committedChunks=27
ownerGeneration=8

event=reply_received
jobExecutionId=15020
stepExecutionId=15107
status=COMPLETED
correlationId=req-15107
```

This is an **application-defined log convention**, not default Spring Batch logs with these exact fields. Never log tokens, PII, or raw sensitive request payloads. Put granular IDs in logs; keep metric labels **low-cardinality** to avoid creating millions of time series.

| Metric | Purpose |
| --- | --- |
| `worker_heartbeat_age_seconds` p95/max | Detect lost liveness signals |
| `partition_progress_age_seconds` p95/max | Spot abnormally stalled processing |
| `worker_suspect_count` and false positives | Measure detector accuracy |
| `partition_duration_seconds` p50/p95/p99 | Size timeouts to workload |
| `manager_pending_replies` / oldest age | Locate reply-channel bottlenecks |
| `broker_ready/unacked/redelivered/DLQ` | Spot transport issues |
| `job_step_status_counts`, commits/rollbacks | Track batch state |
| `lease_claim_conflicts` / lost generations | Track split-brain and fencing |
| `CPU throttling/GC/DB pool pending` | Explain resource-induced false timeouts |
| `business_duplicate_suppressed` | Measure real idempotency hits |
| `MTTD/MTTR` and reconciliation drift | Evaluate failover operations |

**Never rely on one isolated metric** such as `lastSeenAt` to automatically kill partitions. Use correlated timelines, synchronized clocks, and awareness of monitoring scrape lags.

## 29. Failure Injection: Test Both Slowness and Real Crashes

A system not tested for timeouts under real faults tends to **pass happy paths yet duplicate writes on failover**. Use a test broker/DB, fixed input snapshot, and multiple workers; never simulate network cuts or kills on production.

1. **Worker killed before receiving request:** confirm broker retains/redelivers per ACK/durability policy.
2. **Worker crashes mid-transaction:** DB rolls back uncommitted work; checkpoints and outputs remain consistent.
3. **Crash after commit, before ACK/reply:** request redelivers, yet business operations do not repeat.
4. **Long worker GC pause:** manager raises slow/suspect alert without duplicate-dispatching while worker still owns work.
5. **CPU throttling:** lower test worker CPU limit; measure heartbeat latency, chunk p99, and false positives.
6. **5-minute DB lock:** liveness stays OK while progress stalls; detector classifies stuck/slow rather than dead.
7. **Cut worker's broker network:** heartbeats drop while worker process and transactions may keep running; fencing stops double writes.
8. **Manager crashes before reply:** worker finishes; manager recovers cleanly per repository/reply strategy.
9. **Delayed or dropped reply queue in test:** manager misses reply deadline without assuming business writes rolled back.
10. **Duplicate/stale/out-of-order replies:** completion counts do not double-increment or cross `JobExecution`s.
11. **Lease expiry while old worker stays alive:** new owner holds higher generation; business store rejects stale writer.
12. **Two split-brain managers:** two managers cannot coordinate the same `JobInstance` concurrently.
13. **Consumer ACK timeout on long partition:** inspect broker/lifecycle behavior and safe redelivery.
14. **Poison message DLQ:** bounded retries without infinite requeue loops.
15. **Scale down worker mid-chunk:** test draining, `terminationGracePeriodSeconds`, and post-grace kill.
16. **Restart failed `JobInstance`:** preserve identifying params, partition keys/snapshot, and business idempotency.
17. **Scale concurrency 2/4/8/16:** observe throughput, DB locks, broker backlog, and timeout false positives.
18. **Long-run stress:** track MTTR/false positives over hours; detect heartbeat starvation under pool saturation.

### Sample Test Result Matrix

| Test | Worker Alive? | Reply Arrives? | Business Commit? | Fencing Active? | Expected Outcome |
| --- | --- | --- | --- | --- | --- |
| A: slow worker | Yes | Late | Making progress | Ownership unchanged | No duplicate dispatch |
| B: process kill | No | No | Partial commits possible | Ownership resolved | Safe restart/redelivery |
| C: lost reply | Yes | No | Yes | Ownership unchanged | Reconcile before rerun |
| D: lease expiry | Possibly | Unknown | Possibly | Mandatory | Never two concurrent committing owners |
| E: manager crash | Workers may live | Unknown | Possibly | Per runbook | Zero lost or duplicated results |

**Never fabricate fake numbers** in this matrix—this is a test plan. Record time series, thread dumps, and business reconciliation per run.

### Data Invariants to Preserve

```text
Input unique business IDs                 = 100,000
Output unique business IDs                = 100,000
Missing IDs                               = 0
Duplicate committed business operations   = 0
Unexpected partition overlap              = 0
Unreconciled stale requests/replies       = 0 per policy
Final JobExecution status                 = COMPLETED after valid recovery
```

A request may be **delivered multiple times** by the broker; the invariant is **exact business outcomes**. For money and aggregates, check snapshot- and version-scoped sums/checksums as well, not row counts alone.

## 30. Common Pitfalls

| Pitfall | Why It Is Dangerous | Right Approach |
| --- | --- | --- |
| "No reply = worker dead" | Reply queue or correlation may be broken | Check process, broker, repository, and business store |
| "Broker heartbeat OK = job progressing" | I/O thread lives while processor is blocked | Separate heartbeat and progress signals |
| "`StepExecution.STARTED` proves worker runs" | Crashes leave repository un-updated | Combine process evidence and metadata |
| "Polling timeout kills the step" | Timeout stops waiting; does not kill remote worker | Stop/fence/restart via orchestration |
| "`maxWaitTimeouts` is an exact-second job deadline" | It counts reply wait cycles amid variable delays | Measure end-to-end and set contract thresholds |
| "Lease expired = old worker can't write" | Old worker may keep running | Fencing tokens + idempotency |
| "`readiness=false` stops RabbitMQ consumers" | Service routing differs from broker listeners | Explicitly drain/stop listeners |
| "Raising timeouts fixes all errors" | Merely hides DB/HTTP/CPU bottlenecks | Measure root causes and size properly |
| "Restarting Pod restarts Spring Batch job" | Does not create a valid `JobExecution` | Inspect `JobRepository` / `JobOperator` |
| "Editing `BATCH_*` via SQL is safe" | Breaks checkpoints and invites split-brain | Controlled manual reconciliation |
| "Consumer ACK proves DB commit" | Broker and DB run separate transactions | Business idempotency + reconciliation |
| "Generate a fresh UUID per retry to dedup" | Stops representing the same operation | Stable business-derived key |
| "Pick timeouts from mean chunk duration" | Tail latency/skew triggers false positives | Measure p95/p99, GC, network, and queues |
| "Duplicate reply means two business commits" | Transport can redeliver replies | Correlation, idempotency, and outcome checks |
| "Tag metrics with every item ID" | Cardinality explodes on large workloads | Put IDs in logs/traces; aggregate metrics |

## 31. Self-Check Questions

**Q1.** Manager repository polling times out after 15 minutes. Can we conclude the partition worker died?

**Answer:** No. Timeout only shows the worker hasn't reached a terminal state within the polling budget. It may be slow, missing metadata updates, or blocked behind an overloaded manager/DB.

**Q2.** A worker sends steady RabbitMQ heartbeats yet shows zero new `COMMIT_COUNT` for 10 minutes. Is that contradictory?

**Answer:** No. The broker socket can stay healthy while the business thread waits on a DB lock or processes a long chunk. You need independent progress signals and tail-calibrated thresholds.

**Q3.** Does `MessageChannelPartitionHandler.timeout(...)` govern repository polling or all reply-channel waits?

**Answer:** Per Spring Batch 5.2 Javadoc, it sets the wait timeout **when using repository polling**; reply channels use separate gateway/aggregator timeouts.

**Q4.** Remote chunking uses `receiveTimeout=5s` and `maxWaitTimeouts=24`. Will the job definitely cancel at 120 seconds?

**Answer:** No. That is a budget of empty wait cycles while draining pending replies—not an end-to-end wall-clock deadline or worker kill switch.

**Q5.** Worker A's lease expires at 10:05, B claims at 10:06, yet A keeps calling an API. Did lease expiry prevent duplicates?

**Answer:** No. You need fencing enforced at the side-effect layer or downstream idempotency keys in addition to lease store updates.

**Q6.** Why doesn't a failing `readinessProbe` necessarily stop a RabbitMQ listener from consuming?

**Answer:** Readiness controls Kubernetes Service routing; broker consumers open outbound connections and require explicit listener drain/stop logic.

**Q7.** After `kill -9`, the repository still shows `STARTED`. Should we call `JobOperator.restart` immediately?

**Answer:** No. Verify old workers/processes stopped, inspect side effects/checkpoints, and check repository state; orphan executions may require controlled reconciliation before the framework permits restart.

**Q8.** Worker commits cleanly then crashes before ACK. Broker redelivers. Is the broker broken?

**Answer:** No. That is the standard failure window of at-least-once delivery; workers must suppress duplicate side effects.

**Q9.** A worker runs slowly due to CPU throttling; should we raise the heartbeat threshold to one hour?

**Answer:** Not right away. Measure CPU quotas, tail latency, GC, and chunk durations; separate soft warnings from hard recovery and tune resources or concurrency to fix the cause.

**Q10.** When can a failover be declared successful?

**Answer:** When job/restart state is valid, zero policy-unreconciled pending requests/replies remain, and business outputs show **zero missing and zero duplicate records**, including external non-DB side effects.

## 32. Reference Documentation

- [Spring Batch 5.2 — Spring Batch Integration](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): remote partitioning, reply aggregation, and repository polling.
- [Spring Batch 5.2 — MessageChannelPartitionHandler API](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/partition/MessageChannelPartitionHandler.html): `setPollInterval`, `setTimeout`, `setMessagingOperations`.
- [Spring Batch 5.2 — RemotePartitioningManagerStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html): configuring partition managers.
- [Spring Batch 5.2 — RemoteChunkingManagerStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): `maxWaitTimeouts`, `inputChannel`, `throttleLimit`.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html): `JobExplorer`, `JobOperator`, `stop`, and orphan metadata after process crashes.
- [Spring Batch 5.2 — JobOperator API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/launch/JobOperator.html): `restart`/`stop` rules.
- [RabbitMQ — Heartbeats and TCP Keepalives](https://www.rabbitmq.com/docs/heartbeats): detecting dead connections.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): channel-loss redelivery, ACK/NACK, and publisher confirms.
- [Kubernetes — Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/): probe roles and misconfiguration risks.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioning, remote chunking, and scaling thread safety.

**Key takeaway:** **A timeout is a signal to investigate, not proof that a worker died.** Remote partitioning uses `StepExecution`/repository polling or reply aggregation; remote chunking manages pending `ChunkRequest`/`ChunkResponse` flows and distinct wait mechanics. Safe failover separates **process liveness — connectivity — business progress — ownership — committed outcomes**, calibrates timeouts to real latency, avoids false positives via heartbeats/monitoring, applies **leases + fencing + idempotency** where needed, and restarts only after reconciling metadata, broker state, and side effects. Success is not the manager getting a fast reply—it is **zero lost work, zero duplicate writes, and cleanly recoverable job state**.

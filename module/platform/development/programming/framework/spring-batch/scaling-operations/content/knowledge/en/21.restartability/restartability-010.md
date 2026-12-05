# Verifying Restarts in a Distributed Environment

## 1. Why Is "The Job Can Restart" Not Enough?

A Spring Batch job processes 40 million transactions across multiple workers. The manager dispatches work over a broker; each worker reads data, processes it, and writes to a database. At 90% completion, a worker is killed, the broker drops connection, or the manager restarts for node maintenance. Later, the dashboard displays `JobExecution COMPLETED`.

Can you conclude **zero data loss, zero duplicates, and zero repeated side effects** yet? **Not yet.** Technical success in Spring Batch status is a necessary condition, yet correctness also depends on target data, commit timing, in-flight messages, each worker's checkpoint, and how the restart was coordinated.

In the **Restartability** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module, **verifying restarts in a distributed environment** means **intentionally injecting failures at sensitive boundaries, restarting the exact JobInstance, and proving that both data and metadata still match the business contract**.

This module targets scaling large workloads using multi-threaded steps, parallel steps, partitioning, and distributed execution. In such environments, higher throughput increases concurrent transactions, queued messages, and hard-to-reproduce edge cases. **Restartability must be proven through testing, not merely by configuring `restartable=true`.**

### Learning Objectives

After this lesson, you will be able to:

1. Identify the `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` state that must stay invariant across restarts.
2. Distinguish restart mechanics across **remote partitioning**, **remote chunking**, and **remote step execution** by version.
3. Design tests that intentionally drop workers, managers, brokers, DBs, or replies at each **failure window**.
4. Verify **no missing data, no duplicate business writes, right versions, and accurate input scope** after restart.
5. Build repeatable test harnesses, metrics, reconciliation SQL, runbooks, and test evidence.
6. Recognize when **not to restart immediately**: orphaned `STARTED` metadata, still-writing workers, mutated snapshots, or uncertain side-effect outcomes.

## 2. Concepts to Pin Down Before Testing

| Concept | In Spring Batch | Meaning on Restart |
| --- | --- | --- |
| `JobInstance` | Job name + **identifying JobParameters** | Identifies the exact data batch and snapshot |
| `JobExecution` | One attempt to execute a JobInstance | Valid restart creates a new JobExecution for **the same** JobInstance |
| `StepExecution` | One execution of a step | Stores status and read/write/commit/rollback counts |
| `ExecutionContext` | Step/job checkpoint state | Restores reader/stream/partition state if compatible |
| `Partitioner` | Produces partition names and input contexts | Names, mappings, and input ranges must stay stable |
| `PartitionHandler` | Dispatches work to local/remote workers | Interacts with middleware, timeouts, replies, and outcomes |
| `JobRepository` | Persists batch metadata | Not a global transaction coordinator across all DBs, brokers, and HTTP |
| Broker | Transports requests/replies | Ack, redelivery, timeouts, and dedup depend on config |
| Business sink | DB/file/API receiving results | Where unique, properly versioned data must be proven |
| Snapshot/manifest | Locked input dataset | Must not mutate when restarting the same JobInstance |

**Restart is not rerun:** if an operator increments identifying `run.id`, `manifestId`, or renames the job, the framework creates a **new JobInstance** and reprocesses everything. This lesson focuses on restarting **the same JobInstance**; reruns/corrections are separate workflows with distinct contracts.

### 2.1. Four Levels of "Correctness" to Prove

1. **Metadata correctness:** valid Job/Step statuses, partitions complete properly, checkpoints remain readable.
2. **Data correctness:** target record set matches source/snapshot—no missing rows, no extras, no wrong versions.
3. **Effect correctness:** payment APIs, emails, broker events, or file publications are not triggered unintendedly across redeliveries/restarts.
4. **Operational correctness:** failures can be detected, old processes isolated, restarts controlled, monitored, and completed within RTO/SLA.

Never assert `BatchStatus.COMPLETED` alone; a job can complete while a processor misfiltered rows, a writer triggered a side effect twice, or a reply was aggregated incorrectly.

## 3. Comparing Restarts Across Distributed Models

| Model | Who Reads Input? | Unit Sent Over Middleware | Key Metadata | Characteristic Failure Point |
| --- | --- | --- | --- | --- |
| **Remote partitioning** | Each partition's worker | Command to execute **`StepExecution`** | Worker step name/partition ID, `ExecutionContext` | Worker commits yet manager misses result |
| **Remote chunking** | Manager | **`ChunkRequest`** containing items | Manager step/reader checkpoint, chunk request–reply correlation | Worker finishes write yet reply is lost or request redelivers |
| **Remote step** (Spring Batch 6.x+) | Remote worker step | Command to run a remote step | Remote step name, step execution/request context | Manager/worker remote step state desynchronization |
| **Local partitioning** | Workers in same JVM | Internal partitioned tasks | Partition StepExecution, reader state | JVM crash hits multiple tasks simultaneously |
| **Multi-threaded step** | Depends on version and step type | Work inside one StepExecution | Reader/processor state, chunk checkpoints | No separate StepExecution per thread |

### 3.1. Remote Partitioning

```mermaid
flowchart LR
    M["Manager Job + PartitionStep"] --> P["Frozen Partitioner"]
    P --> SE[("JobRepository: StepExecution per partition")]
    M --> Q[("Request queue / messaging")]
    Q --> W1["Worker A: reader → processor → writer"]
    Q --> W2["Worker B: reader → processor → writer"]
    W1 --> DB[("Business sink")]
    W2 --> DB
    W1 --> R[("Reply / repository state")]
    W2 --> R
    R --> M
    SE <--> M
    SE <--> W1
    SE <--> W2
```

Spring Batch manages metadata per worker partition. For example, `ordersWorkerStep:range-0001` and `ordersWorkerStep:range-0002` get their own StepExecutions; completed partitions normally do not rerun on restart while failed partitions recover per checkpoint/step policy. **However**, never infer that every side effect outside `JobRepository` occurred physically once: a worker may be invoked twice or die before its status is confirmed.

**Architecture note:** workers need `JobExplorer`/`JobRepository` access matching the topology; remote integration uses request/reply or repository polling depending on configuration. Never assume all workers share one JDBC URL or one transaction with the manager.

### 3.2. Remote Chunking

```mermaid
flowchart LR
    M["Manager: reader + builds chunks"] --> Q[("Chunk request queue")]
    Q --> W["Worker: processor + writer"]
    W --> DB[("DB / API / output")]
    W --> R[("Chunk reply channel")]
    R --> M
    Q -.->|"redelivery / DLQ"| D[("Request DLQ")]
    R -.->|"reply error / lost"| E["Manager waits / times out"]
```

Here workers handle a **chunk request**, not a separate `StepExecution` per chunk as in remote partitioning. Therefore, **never verify remote chunking by counting completed worker partitions**. Track **request–reply correlation, manager reader checkpoints, in-flight chunks, DB commits, and redeliveries**.

A worker may commit to the DB while its reply is lost. If the request is resent, the sink needs idempotency or an appropriate transaction protocol; receiving a **success reply** at the manager also does not prove only one external effect occurred.

### 3.3. Differences Between Spring Batch 5.x and 6.x

- Spring Batch **5.x** provides Java examples for local/remote partitioning and remote chunking via Spring Batch Integration alongside `JobRepository` and `StepExecution`.
- Spring Batch **6.x** adds models such as `RemoteStep` and local chunking; certain builder APIs, interfaces, and operational features changed.
- Spring Batch **6.x** provides `JobOperator.recover(...)` for handling JobExecutions left `STARTED` after abrupt JVM shutdowns (verify version/method signatures before use).
- When using **JMS** with Spring Integration 7.0.6+ in remote chunking/partitioning, check header mapping for `correlationId`, `sequenceNumber`, and `sequenceSize` on reply adapters, otherwise reply aggregators may fail to correlate.

The Java snippets below mostly follow **Spring Batch 5.x** to illustrate familiar APIs; the models and verification patterns apply across both 5.x and 6.x after checking target documentation. Never mix builder APIs across versions without compiling and verifying.

## 4. Define Success Criteria Before Injecting Failures

A deterministic test must have **pre-defined expected inputs, expected outputs, and metadata states**.

Suppose a job imports 120,000 events from snapshot `S-2026-11-26`. The manifest has four partitions of 30,000 records each, and the writer produces one unique row/business event per item at the sink.

| Criterion | What Must Be Asserted |
| --- | --- |
| Coverage | Every eligible input record has a valid output per filter/skip policy |
| No duplicates | Each `(businessBatchId, sourceRecordId)` appears exactly once in the sink |
| Correct version | Sink stores the business/latest source version matching the contract |
| Partition isolation | Partition A neither reads nor writes range B's data |
| Metadata | Restarting same JobInstance creates a **new JobExecution** and accurate final state |
| Completed partitions | Previously completed partitions do not re-execute by default unless configured otherwise |
| Failed partitions | Retried/restarted from valid state without missing the crash region |
| External effects | Only one business effect per idempotency key despite multiple deliveries |
| Snapshot | Restarted run reads the exact original snapshot/manifest |
| Recovery time | All steps meet RTO without overloading pools/brokers |
| Audit | Trace/correlation connects manager–worker–message–StepExecution–sink |

**Never rely solely on `writeCount` to verify zero duplicates**: `writeCount` measures framework-level step activity, not **unique business rows** in the DB. Replays can inflate `writeCount` while an idempotent UPSERT ignores unchanged rows—or conversely a buggy custom writer can miswrite while reporting tidy counts.

### 4.1. Input Contract: Immutability Is Foundational

Create the manifest once:

```json
{
  "businessBatchId": "billing-2026-11",
  "manifestId": "billing-2026-11-v1",
  "snapshotId": "snapshot-2026-11-26T00",
  "partitions": [
    {"name": "range-0000", "fromInclusive": 0, "toExclusive": 30000},
    {"name": "range-0001", "fromInclusive": 30000, "toExclusive": 60000},
    {"name": "range-0002", "fromInclusive": 60000, "toExclusive": 90000},
    {"name": "range-0003", "fromInclusive": 90000, "toExclusive": 120000}
  ]
}
```

This is an illustrative template, **not a database snapshot API**. Numeric ranges are just one slicing strategy; real manifests must guarantee full coverage, zero overlaps, and a **fixed name → dataset mapping across restarts**. Snapshot ID must resolve to a genuinely immutable input set, not just a live table name.

### 4.2. Identifying Parameters: Same JobInstance

```java
JobParameters parameters = new JobParametersBuilder()
        .addString("businessBatchId", "billing-2026-11", true)
        .addString("manifestId", "billing-2026-11-v1", true)
        .addString("testScenario", "worker-crash-after-commit", false)
        .toJobParameters();
```

`testScenario` is merely an **illustrative non-identifying parameter** so identity does not change on restart; better yet, drive fault injection from an external test controller instead of mutating parameters between runs. A JobInstance is defined by **job name + identifying parameters**. Never increment `run.id` to attempt a restart, because if it is identifying it creates a new JobInstance.

## 5. Failure Windows: Where Restarts Go Wrong Most Often

In distributed processing, one business operation spans milestones outside a single transaction:

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Business DB
    participant R as JobRepository
    M->>R: Write initial status / checkpoint
    M->>B: Send task/request
    B->>W: Deliver
    W->>D: Process and COMMIT
    W-->>B: ACK request depending on adapter
    W->>B: Publish reply
    B->>M: Deliver reply
    M->>R: Aggregate / record status
    Note over B,M: Crash or network drop can strike at any boundary
```

**The ordering of ACK and reply publish in the diagram is illustrative, not a protocol guarantee for every adapter.** In practice, `ack`, DB commit, and reply publish can be ordered differently or coordinated via transactions/outboxes. Tests must observe **the actual deployed implementation**.

### 5.1. Fault Matrix and Expectations

| Injection Point | What Can Happen | Required Evidence |
| --- | --- | --- |
| **Before request publish** | Manager hasn't dispatched work; status may show running | No lost partitions; proper restart/dispatch |
| **Publish succeeded, lost confirmation** | Manager thinks send failed; may resend | Broker message ID/correlation and sink free of duplicates |
| **After broker delivery, before worker processes** | Message redelivery or timeout | Task eventually processed or job fails observably |
| **Mid-writer transaction** | Rollback or partial external effects | DB row atomicity, rollback counts, idempotency |
| **After DB COMMIT, before ACK/reply** | Message may redeliver; manager lacks response | Sink holds one business record; zero duplicate side effects |
| **After reply publish, before manager consumes** | Worker finished; manager still waiting | Reply retention/correlation, accurate recovery status |
| **Manager receives reply before persisting metadata** | Side effect complete; repository lacks record | Reconciliation, no dangerous replay |
| **Worker writing while manager crashes** | Worker may keep running after manager dies | Fencing/waiting for quiescence before restarting |
| **Broker disconnect or restart** | In-flight/ack/message retention uncertain | Durability, redelivery, DLQ, and timeout metrics |
| **JobRepository disconnect** | Worker commits data yet fails to persist checkpoint | Idempotent rerun; status never faked as success |
| **Snapshot or object mutates between restarts** | Checkpoint points into different source | Fails on mismatch instead of silently reading new version |

**Test success criteria** do not require "every fault auto-restarts without human intervention." For indeterminate states, **failing clearly + requiring a runbook/reconciliation** can be far safer than infinite auto-restarts.

## 6. Testing Remote Partitioning: StepExecution Is the Primary Unit

### 6.1. Partition IDs and StepExecutions Must Be Durable

Example job `invoiceDistributedJob` with four worker partitions:

```text
JobInstance #77: invoiceDistributedJob(manifestId=M-001)

JobExecution #120:
  workerStep:range-0000 -> COMPLETED
  workerStep:range-0001 -> COMPLETED
  workerStep:range-0002 -> FAILED
  workerStep:range-0003 -> COMPLETED
  managerStep           -> FAILED

JobExecution #121 (restart same JobInstance #77):
  range-0000, range-0001, range-0003 normally do not rerun
  range-0002 reprocesses/resumes from valid checkpoint
  managerStep -> COMPLETED if all conditions pass
```

This is expected behavior **under default restarts when completed partitions are persisted properly**. Enabling `allowStartIfComplete(true)`, custom splitters, different flow configs, or unpersisted state changes behavior. Never assume every worker completed merely from worker logs saying "finished"; inspect real metadata.

### 6.2. Mandatory Partitioner Preflight

A good `Partitioner` must:

- Return **the exact partition names** locked in the JobInstance's manifest.
- Never recompute ranges from current `MAX(id)` or a changing file list.
- Never produce new mappings merely because `gridSize` or replica count changed.
- Never put credentials or raw payloads into `ExecutionContext`.
- Keep logical step names, reader names, and state keys compatible with checkpoints.

Deterministic partitioner example (Spring Batch 5.x SPI):

```java
record RangeSlice(String name, long fromInclusive, long toExclusive) {}

final class FrozenRangePartitioner implements Partitioner {

    private final String snapshotId;
    private final List<RangeSlice> slices;

    FrozenRangePartitioner(
            String snapshotId,
            List<RangeSlice> frozenSlices) {
        this.snapshotId = snapshotId;
        this.slices = List.copyOf(frozenSlices);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        for (RangeSlice slice : slices) {
            if (slice.fromInclusive() >= slice.toExclusive()) {
                throw new IllegalArgumentException("Invalid range");
            }
            ExecutionContext context = new ExecutionContext();
            context.putString("snapshotId", snapshotId);
            context.putLong("fromInclusive", slice.fromInclusive());
            context.putLong("toExclusive", slice.toExclusive());

            if (partitions.putIfAbsent(slice.name(), context) != null) {
                throw new IllegalStateException("Duplicate partition name");
            }
        }
        return partitions;
    }
}
```

This code **does not verify all overlaps/gaps itself**; that belongs to the manifest producer and preflight tests. Here `gridSize` is a hint ignored by the implementation: it builds exactly `slices.size()` partitions, not necessarily matching worker count.

### 6.3. Worker Reader Over a Fixed Snapshot

```java
@Bean("partitionReader")
@StepScope
JdbcPagingItemReader<InputRow> partitionReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['snapshotId']}") String snapshotId,
        @Value("#{stepExecutionContext['fromInclusive']}") Long from,
        @Value("#{stepExecutionContext['toExclusive']}") Long to) {

    return new JdbcPagingItemReaderBuilder<InputRow>()
            .name("partitionReader")
            .dataSource(dataSource)
            .selectClause("SELECT record_id, source_version, amount")
            .fromClause("FROM immutable_invoice_snapshot")
            .whereClause(
                    "WHERE snapshot_id = :snapshotId " +
                    "AND record_id >= :from " +
                    "AND record_id < :to")
            .parameterValues(Map.of(
                    "snapshotId", snapshotId,
                    "from", from,
                    "to", to))
            .sortKeys(Map.of("record_id", Order.ASCENDING))
            .rowMapper((rs, rowNum) -> new InputRow(
                    rs.getLong("record_id"),
                    rs.getLong("source_version"),
                    rs.getBigDecimal("amount")))
            .pageSize(200)
            .saveState(true)
            .build();
}
```

`InputRow` is an application record/domain type, not auto-generated by Spring Batch. Before using, prove `(snapshot_id, record_id)` is **unique** in the reader's slice; if multiple versions/rows share a record ID, this sort key is non-unique and must be expanded.

**Note:** `@StepScope` gives each worker `StepExecution` its own reader; it does not automatically make a singleton writer or processor thread-safe. If the source mutates, `JdbcPagingItemReader` can still drift even with `saveState(true)`.

### 6.4. Local Worker Step Example for Semantics Testing

Before introducing middleware into tests, verify the exact `Partitioner` and reader/writer using a **local partitioned step** with a persistent repository. This isolates logic/chunk bugs from transport issues.

```java
@Bean("invoiceWorkerStep")
Step invoiceWorkerStep(
        JobRepository repository,
        PlatformTransactionManager txManager,
        @Qualifier("partitionReader") ItemStreamReader<InputRow> reader,
        ItemWriter<InputRow> idempotentWriter) {

    return new StepBuilder("invoiceWorkerStep", repository)
            .<InputRow, InputRow>chunk(200, txManager)
            .reader(reader)
            .writer(idempotentWriter)
            .build();
}

@Bean("partitionTestExecutor")
ThreadPoolTaskExecutor partitionTestExecutor() {
    ThreadPoolTaskExecutor pool = new ThreadPoolTaskExecutor();
    pool.setCorePoolSize(3);
    pool.setMaxPoolSize(3);
    pool.setQueueCapacity(8);
    pool.setThreadNamePrefix("partition-test-");
    return pool;
}

@Bean("localPartitionManagerStep")
Step localPartitionManagerStep(
        JobRepository repository,
        @Qualifier("invoiceWorkerStep") Step worker,
        @Qualifier("frozenPartitioner") Partitioner partitioner,
        @Qualifier("partitionTestExecutor") TaskExecutor executor) {

    return new StepBuilder("localPartitionManagerStep", repository)
            .partitioner(worker.getName(), partitioner)
            .step(worker)
            .gridSize(3)
            .taskExecutor(executor)
            .build();
}
```

This is a **local test configuration** illustrating Spring Batch 5.x, **not complete remote partitioning**. When moving to remote, the manager uses `MessageChannelPartitionHandler`/builders and real transport channels, while workers use step handlers/`JobExplorer` per your version's config. **Never treat a passing local test as proof that broker/reply paths are safe.**

## 7. Testing Remote Chunking: Requests/Replies and Checkpoints

Remote chunking easily desynchronizes state because the manager reads and sends chunks, workers process and write, and the manager waits for replies.

### 7.1. Mandatory Scenarios

1. Manager publishes request; worker hasn't received it yet → broker restarts.
2. Worker receives request but dies before writer runs.
3. Worker mid-chunk write; DB times out/rolls back.
4. **Worker commits then dies before ACK or reply.**
5. Worker publishes reply; reply path is severed.
6. Reply reaches broker, yet manager restarts before consuming it.
7. Same request is redelivered twice across multiple workers.
8. Late reply arrives after manager already transitioned to failed/restarted.
9. Poison request/reply hits DLQ/DLT and job cannot finish.
10. Rolling upgrade across manager/worker causes deserialization/header mismatch.

### 7.2. Correlation Is Part of the Contract

Across requests and replies, the system must preserve headers/fields used by Spring Batch Integration's protocol to aggregate results, such as `correlationId` and sequence/ordering headers depending on the adapter.

With Spring Integration JMS in **6.1.x** docs, an allowlist example is:

```java
DefaultJmsHeaderMapper replyHeaderMapper =
        new DefaultJmsHeaderMapper(
                "correlationId", "sequenceNumber", "sequenceSize");
```

**This is a mapper configuration inside the Spring Integration/JMS layer, not a full replacement for the inbound adapter.** Attach the mapper to the **right reply message-driven channel adapter**. If too few headers are mapped, the reply aggregator loses correlation and hangs or fails. Never mint a fresh `correlationId` during re-drive to "repair" a broken reply: the manager will not recognize the response.

### 7.3. A DLQ Does Not Automatically Mark a Job `FAILED`

A request landing in a DLQ can leave the manager **waiting indefinitely for a reply that will never arrive**, depending on timeout/error flows. The broker knows the message failed; `JobRepository` only knows state updated by Spring Batch. Tests must verify:

- **Finite timeouts** on manager and operators, never hanging forever.
- DLQ depth/age, failure reason, and correlation for investigation.
- Fail/stop/recovery mechanics matching real state.
- Runbooks forbidding **bulk DLQ replay** without knowing whether workers already committed.

**Never send fake `SUCCESS` replies** or edit `BATCH_*` tables to mark chunks complete. If a worker committed yet the reply was lost, reconcile before deciding to reprocess.

## 8. Business Idempotency: The Barrier Against Duplicate Writes

Even strong metadata models do not yield end-to-end exactly-once across **DB + message broker + HTTP APIs**. Design for **at-least-once delivery with replay-safe handling** or a verified transaction/outbox protocol.

### 8.1. Business Keys Stable Across Restarts

| Key | Stable Across Restarts? | Use as Idempotency Key? |
| --- | --- | --- |
| `JobExecutionId` | **No**, restarts create new executions | Never use as sole key |
| `StepExecutionId` | Changes on new execution | Never use as business key |
| Broker delivery tag | Unstable across redeliveries | No |
| `businessBatchId` | Yes if contract holds | Good component of key |
| `sourceRecordId + sourceVersion` | Yes if source supplies durable identity/version | Usually suitable |
| `partitionName` | Yes if manifest is stable | Useful for tracing; insufficient for record uniqueness |
| Message sequence/correlation | Protocol-dependent | Used to match request–reply; audit before dedup use |

**Recommended key:** depending on business domain, `businessBatchId + sourceRecordId + operation` or `sourceSystem + sourceRecordId + sourceVersion`. When rerunning under a new version, decide whether to share idempotency keys or isolate output versions to avoid double-emitting side effects.

### 8.2. Illustrative Idempotent DB Sink

PostgreSQL table example:

```sql
CREATE TABLE invoice_projection (
    business_batch_id TEXT NOT NULL,
    record_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    PRIMARY KEY (business_batch_id, record_id)
);

INSERT INTO invoice_projection (
    business_batch_id, record_id, source_version, amount
)
VALUES (
    :batchId, :recordId, :sourceVersion, :amount
)
ON CONFLICT (business_batch_id, record_id)
DO UPDATE SET
    source_version = EXCLUDED.source_version,
    amount = EXCLUDED.amount
WHERE invoice_projection.source_version < EXCLUDED.source_version;
```

If replayed with the same version, the conditional `DO UPDATE` leaves the latest row untouched. **Requirement:** `source_version` must strictly order business changes; if two inputs share a version yet carry different values, fail/reconcile rather than arbitrarily letting first-arrival win.

`JdbcBatchItemWriter` offers row-update checks (e.g., `assertUpdates` across API versions). A conditional upsert can affect **0 rows** on a valid replay; test and adjust assertions/implementations intentionally rather than ignoring all write failures.

### 8.3. Out-of-DB Side Effects Need Dedicated Guards

- Payment APIs: API-supported **idempotency keys** plus status polling on ambiguous timeouts.
- Email/SMS: deduplicate by `businessEventId` so worker restarts never double-send.
- Kafka/broker: producer retries, outbox, or consumer deduplication.
- File/object outputs: write isolated staging files and publish via markers/versions—never append to one shared file from two workers.
- Incrementing counters like `balance = balance + amount`: **not idempotent** on replay; use a unique ledger or recompute aggregates from durable sources.

A Spring Batch transaction inside a worker **cannot roll back an already-completed HTTP request**. Testing the failure window after an external call and before checkpointing is mandatory whenever payments or notifications are involved.

## 9. Designing a Repeatable Distributed Test Suite

### 9.1. Minimum Test Infrastructure

An E2E test can use an isolated environment consisting of:

| Component | Testing Requirement |
| --- | --- |
| Manager JVM/container | Runs job with fixed identifying params; exposes status/logs |
| 2–4 worker JVMs/containers | Ability to kill/pause/restart **individual workers** |
| Test broker | Production-matching RabbitMQ/JMS/Kafka with ack/reply visibility |
| Persistent JDBC `JobRepository` | **Preserved** across restarts; never wipe schema mid-test |
| Source snapshot | Immutable dataset/manifest with row IDs and checksum |
| Business sink | Unique key/version-aware, separate from batch metadata if production is |
| Fault controller | Can inject network drops, DB outages, and process kills at checkpoints |
| Observability | Traces/correlation and metrics per job/partition/message |

You can use Testcontainers, Docker Compose, or a QA-managed staging cluster. **What is mandatory is not the specific tool**, but the ability to reproduce **exact failure timing** and preserve data/metadata across restarts.

### 9.2. Deterministic Seed Data

For example, seed 120,000 events across four ranges; intentionally include duplicate source IDs with the same business key/version to test deduplication if the contract allows. Compute and save **expected snapshot checksum** and **expected unique IDs** before running.

The test dataset should include:

- First/last items of each partition and exact range boundaries.
- Malformed files/objects, Unicode strings, and nullable fields.
- Records permitted to skip by business rules vs. records that must fail.
- One skewed partition noticeably larger than the rest.
- Duplicate deliveries and out-of-order source versions.
- New data arriving **after seal** to confirm it never leaks into the old JobInstance.

### 9.3. Synchronizing at Failure Points with Test Hooks

Do not rely purely on `Thread.sleep(500)` to kill right between commit and ack: results will be flaky. Use **test-only instrumentation**:

- Latches/barriers right **before calling writer** or **after transaction completion**.
- DB proxies/traffic control to stall commits and inject controlled failures.
- Broker proxies to block publish/ack/reply once side effects are observed.
- Test-only endpoints to kill a specific worker by request/partition correlation.
- Timeouts on every barrier so CI never hangs.

**Important:** throwing an exception inside `ItemWriter.write(...)` **within the transaction** normally rolls back DB writes in that transaction. That **does not** test the "after COMMIT" failure window. To test **commit succeeded yet reply/ack lost**, inject after the DB transaction actually commits (e.g., drop the reply at the broker, or kill the worker after verifying committed DB rows). Never confuse the two scenarios.

## 10. Prioritized Test Case Suite

### 10.1. P0 — Basic `JobRepository` and Worker Step Restart

**Arrange:** initialize four-range manifest, empty sink, manager/workers/broker ready.

**Act:** inject a controlled failure in `range-0002` before committing a chunk; wait for JobExecution to end `FAILED`, remove the fault, and restart with **identical identifying parameters**.

**Assert:**

1. **One JobInstance**, at least **two JobExecutions**.
2. Previously completed partitions do not re-execute by default.
3. Failed partition gets a new StepExecution/valid resume behavior.
4. Sink contains exact expected unique IDs and totals.
5. Final JobExecution is `COMPLETED` with no lingering `FAILED`/`STARTED` partitions.
6. No new JobInstance created via incremented `run.id`.

### 10.2. P0 — Worker Dies Immediately After DB Commit

**Arrange:** target a specific request/partition; configure a hook or network proxy to hold replies.

**Act:** wait until the row/chunk commits to the sink, block the reply from reaching the manager, kill the worker; wait for manager timeout/failure per policy. Bring worker back and perform a valid restart.

**Assert:**

- Business sink adds **no** duplicates when work is redelivered.
- Zero duplicate payments/emails/side effects.
- Log correlation traces both initial delivery and replay.
- Manager does not hang forever; final status is consistent or clearly diagnosable.
- `JobRepository` was not hand-edited to make the test "pass."

### 10.3. P0 — Manager Dies While Workers Are Still Running

**Arrange:** slow down two workers while another worker has just finished.

**Act:** kill the manager (ungracefully) while tasks are running. Identify live workers; **never restart immediately without knowing whether old workers have stopped**.

**Assert:**

- Test controller can **quiesce/fence** old workers or prove they stopped writing to the sink.
- Old `JobExecution` may remain `STARTED`; never assume Spring Batch auto-flips it to `FAILED`.
- Your version's supported recovery procedure is applied conditionally after reconciliation.
- Restart never lets two manager/worker generations race on the same logical partition unprotected.
- Zero lost or duplicated data.

### 10.4. P0 — Broker Restart and Lost Replies

**Arrange:** configure production-like queue/topic durability and proper publisher confirms/acks/offsets.

**Act:** restart the broker at three points: before worker receive, mid-worker processing, and after worker publishes reply.

**Assert:**

- Middleware retry/redelivery matches design.
- Requests are never silently marked `SUCCESS` without actual execution.
- Correlation/sequence headers remain intact.
- DLQ/DLT/timeouts have clear handling; job never stalls indefinitely.
- Sink is accurate after recovery or failure is diagnosable.

### 10.5. P0 — Snapshot Mutated Between Restarts

**Arrange:** lock manifest with object versions or snapshot IDs.

**Act:** attempt to overwrite a file/object at the same key or insert rows into a live source; restart the failed job.

**Assert:** workers either read **the exact locked version** or fail **loudly with a fingerprint mismatch**. Never "recover" by reading the new version under an old checkpoint. New events belong to a separate batch/correction.

### 10.6. P1 — DB/`JobRepository` Failures and Overload

- Kill DB before transaction commit → rollback and checkpoint recover cleanly.
- Kill DB right after business sink commit yet before metadata/reply → idempotency survives replay.
- `JobRepository` exhausts connections → manager/workers report error, never fake success.
- Worker pool/broker consumers exceed quota → rate limits, `TaskRejectedException`, or timeouts are observed and recovered properly.
- Prolonged API 429/503 → bounded retry/backoff, no storm, no duplicates.

### 10.7. P1 — Stops, Scale-In, and Rolling Deployments

- `JobOperator.stop(...)` invoked → job stops **cooperatively**, not necessarily instantaneously.
- Kubernetes sends SIGTERM and grace period expires → distinguish graceful stop from hard kill.
- Workers undergo rolling code/schema deploy → serializers and `ExecutionContext` stay compatible.
- Scale-in from 8 to 2 workers with in-flight messages → zero lost work, valid restarts.
- Restart with renamed reader/step → detects migration incompatibility.

## 11. Detailed Failure-Injection Matrix

| ID | Injected Fault | Metadata Expectation | Data Expectation | Observable Signals |
| --- | --- | --- | --- | --- |
| F01 | Worker throws before writer | Step/Job fails per policy | No writes from failed chunk | Exceptions, rollback count |
| F02 | DB rolls back during writer | Bounded retry or FAILED | No partial DB commit inside transaction | DB logs, rollbacks |
| F03 | Kill worker after commit before reply | May time out/ambiguous status | Zero duplicates after recovery | Sink rows, missing reply |
| F04 | Drop request after manager publish | Timeout/retry per policy | No final record loss | Publisher confirms, broker |
| F05 | Duplicate request delivery | Metadata avoids false success | Single business effect | Message IDs, dedup |
| F06 | Drop/corrupt correlation header | Aggregator fails/times out clearly | No blind replay | Correlation warnings |
| F07 | Broker down for 1 minute | Never self-reports completed | No missing/extra rows after recovery | Broker errors, queue lag |
| F08 | Manager killed, workers alive | May leave stale `STARTED` | No duplicate writes when fenced | Pod/generation IDs |
| F09 | `JobRepository` down | FAILED/stalled accurately | Sink success never mistaken for metadata success | DB pool, error logs |
| F10 | Replace object version on restart | Fails mismatch or pins old version | Never reads new source | Manifest checksum |
| F11 | Change partition order/IDs | Preflight blocks | No misbound checkpoints | Manifest diff |
| F12 | Deliver source version 8 then 7 | Job processes events per policy | Sink retains version 8 | Version-aware write |
| F13 | Worker outputs file then crashes | Partition fails/unconfirmed | Atomic/dedup file publish | Storage version |
| F14 | Remote reply lands in DLQ | Manager must not fake complete | No request replay prior to reconciliation | DLQ depth/age |
| F15 | Restart with different `run.id` | **New JobInstance**—test must catch | Never count as successful restart | JobInstance IDs |
| F16 | Graceful stop while worker busy | `STOPPED` once cleanly drained | Resumes remaining slice accurately | Stop latency |

**Not every scenario must end in `FAILED` immediately.** For instance, a hard crash can leave `STARTED`; what matters is that tests surface that state, never mask it, and verify a supported recovery procedure.

## 12. Metadata Assertions: Proving It Was a Real Restart

### 12.1. Unchanged `JobInstance`

Assume `first` ends `FAILED` and `second` is the `JobExecution` created by a valid restart. Java/JUnit verification template (Spring Batch 5.x; test harness provides `launchAndAwaitFailure`, `restartAndAwaitCompletion`):

```java
@Test
void restartKeepsJobInstanceButCreatesNewExecution() throws Exception {
    JobExecution first = harness.launchAndAwaitFailure(
            "invoiceDistributedJob", frozenParameters());

    assertEquals(BatchStatus.FAILED, first.getStatus());

    harness.disableFault("range-0002");

    JobExecution second = harness.restartAndAwaitCompletion(first.getId());

    assertEquals(BatchStatus.COMPLETED, second.getStatus());
    assertNotEquals(first.getId(), second.getId());
    assertEquals(
            first.getJobInstance().getInstanceId(),
            second.getJobInstance().getInstanceId());

    assertEquals(EXPECTED_RECORDS, sink.countUniqueBusinessRecords());
    assertEquals(EXPECTED_AMOUNT, sink.sumAmount());
    assertEquals(0L, sink.countDuplicateBusinessKeys());
}
```

**This is a pseudo-integration test—it will not run without `harness` and `sink`:** helpers must hit a **real `JobRepository`** and DB sink, poll until completion, and enforce timeouts. Never mock `JobRepository` or spin up a fresh in-memory repository for the restart; doing so fails to test metadata persistence.

### 12.2. Verifying Completed Partitions Do Not Rerun

For `partitionWorkerStep:range-0000` that completed in the first run, the test should:

1. Capture `JobInstanceId` of the first and last `JobExecution`.
2. Query `StepExecution` history **across all JobExecutions of the same JobInstance**.
3. Identify which partition IDs completed before failure and whether they ran again.
4. Under default settings, assert **zero new worker executions for completed partitions** after restart.
5. If business rules require `allowStartIfComplete(true)`, assert a dedicated expected count instead of the default assertion.

**Never inspect only the final JobExecution's StepExecutions:** completed partitions may appear only in the earlier execution, which is the exact expected behavior.

### 12.3. SQL Inspecting `JobRepository`

With the default JDBC schema (adjust prefix/schema/DB dialect as needed):

```sql
SELECT
    ji.JOB_INSTANCE_ID,
    ji.JOB_NAME,
    je.JOB_EXECUTION_ID,
    je.STATUS AS JOB_STATUS,
    je.EXIT_CODE AS JOB_EXIT_CODE,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS AS STEP_STATUS,
    se.EXIT_CODE AS STEP_EXIT_CODE,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_JOB_INSTANCE ji
JOIN BATCH_JOB_EXECUTION je
  ON je.JOB_INSTANCE_ID = ji.JOB_INSTANCE_ID
LEFT JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE ji.JOB_INSTANCE_ID = :job_instance_id
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

For partitioned jobs, a worker step is named like `invoiceWorkerStep:range-0002`; compare statuses and counts before/after restart. To inspect checkpoints, prefer supported `JobExplorer`/`ExecutionContext` APIs rather than decoding or editing raw binary/serialized payloads in `BATCH_STEP_EXECUTION_CONTEXT`.

### 12.4. SQL Checking Destination Data

```sql
-- Total output for a business batch:
SELECT
    business_batch_id,
    COUNT(*) AS output_rows,
    COUNT(DISTINCT record_id) AS unique_record_ids,
    SUM(amount) AS total_amount
FROM invoice_projection
WHERE business_batch_id = :business_batch_id
GROUP BY business_batch_id;

-- To verify source coverage, compare against snapshot:
SELECT src.record_id
FROM immutable_invoice_snapshot src
LEFT JOIN invoice_projection out
  ON out.business_batch_id = :business_batch_id
 AND out.record_id = src.record_id
WHERE src.snapshot_id = :snapshot_id
  AND out.record_id IS NULL;
```

This is a **minimum check**; add `filter/skip` predicates and version handling if the source holds multiple records per ID. Even if `PRIMARY KEY` enforces uniqueness, `COUNT(DISTINCT)` double-checks it yet cannot detect duplicates in **external** systems (emails/APIs/brokers)—maintain a dedicated audit ledger for those.

## 13. When the Manager Dies and Metadata Stays `STARTED`

This is the most delicate operational scenario. Under `kill -9` of the manager, the process has no chance to update `JobExecution`; the repository remains `STARTED`. Relaunching with the same identifying parameters is blocked because the framework thinks that JobExecution is still active.

### 13.1. Safe Procedure

1. **Confirm the old manager is truly dead** and no other instance owns the same job.
2. Confirm **old worker generations stopped/quiesced** or fencing prevents them from writing further.
3. Wait for or drain in-flight requests/replies per transport contract to prevent duplicate deliveries causing side effects.
4. Reconcile sink/business side effects and metadata to identify uncertain partitions/chunks.
5. Verify snapshot and `ExecutionContext` compatibility and source availability.
6. Choose the **supported recovery mechanism for your Spring Batch version** before restarting.
7. If state remains uncertain, escalate as an incident and **never** force `STARTED → FAILED` merely because a TTL expired.

### 13.2. Spring Batch 6.x Provides a `recover` API

Spring Batch 6.x's Advanced Metadata Usage guide introduces `JobOperator.recover(...)` for abrupt JVM shutdowns leaving executions in `STARTED`. Conceptual illustration:

```java
// Spring Batch 6.x: conditional operational pseudocode.
// NEVER call while old manager/workers are still actively processing.
JobExecution staleExecution = jobExplorer.getJobExecution(executionId);

verifyManagerIsGone(staleExecution);
verifyWorkersQuiescentOrFenced(staleExecution);
verifySourceAndSinkConsistency(staleExecution);

// After verification, call your running version's recover API.
// verify* helpers are implemented by the application/operations:
jobOperator.recover(staleExecution);

// Then restart using the matching overload/API of that Spring Batch version.
```

**The `verify*` functions are not Spring Batch APIs.** This snippet is a **runbook sketch**, not a complete production program. In Spring Batch 5.x, no equivalent `recover(...)` method may exist; follow your exact version's documentation and supported administrative procedures. **Never treat manual SQL updates on `BATCH_JOB_EXECUTION` as the default solution.**

**Do not guess:** metadata saying `STARTED` does not prove a worker is alive, and a dead pod does not prove side effects rolled back. Gather evidence from both sides.

### 13.3. Fencing to Prevent "Two Worker Generations Writing Simultaneously"

When recovering while an old worker might **come back to life** (network partitions, JVM pauses, broker consumer session timeouts), enforce isolation:

- Work leases or owner generation IDs attached to dispatches and checked by sinks/coordinators where applicable.
- Stop/drain old workers and wait for completion, or revoke credentials/routes in a controlled manner.
- Cap active managers via scheduler/admission control.
- Keep idempotency keys invariant across restarts so duplicate requests cannot produce two outcomes.
- Never assume a `TaskExecutor` pool size limits concurrency across multiple pods.

**A fencing token works only if the side-effect target actually checks the token/generation.** Logging an `epoch` field that the sink ignores will not block stale workers from committing.

## 14. Intentional Stop/Restart and Rolling Deployments

### 14.1. Graceful Stop vs. Hard Kill

`JobOperator.stop(executionId)` requests a cooperative stop via Spring Batch mechanisms. It cannot instantly interrupt a thread blocked in an HTTP call or custom code.

During node maintenance:

1. Pause schedulers from creating new JobInstances if needed.
2. Request stop and monitor `STOPPING → STOPPED` with a timeout.
3. Wait for workers to finish/ack in-flight units per contract or fence them before restarting.
4. Confirm snapshots, offsets, and metadata persisted.
5. Roll worker versions/serializers consistently, then restart the eligible JobInstance.

If the grace period expires and the container is killed, treat it as a **crash-recovery test**, no longer just a graceful-stop test.

### 14.2. Deployments and Compatibility

| Change Between Deployments | Restart Risk |
| --- | --- |
| Renaming worker step | Fails to match `StepExecution` identity |
| Renaming reader/writer | Loses checkpoint keys in `ExecutionContext` |
| Changing serializable context schema | Deserialization fails or state is lost |
| Changing JSON/Avro message schema | Request/reply fails across mixed worker versions |
| Changing partitioning algorithm | Same partition names map to new data |
| Changing DB schema | Reader/writer mapping or queries break |
| Changing business versioning rules | Old replay overwrites newer version |

Test **failure on build A → deploy build B → restart** using production-like staging data/metadata. Never test restarts only on a single fresh build.

## 15. End-to-End Restart Observability

### 15.1. Mandatory Correlation Logs

A structured log event should include:

```json
{
  "service": "invoice-batch-worker",
  "event": "chunk-write-committed",
  "businessBatchId": "billing-2026-11",
  "jobInstanceId": 77,
  "jobExecutionId": 120,
  "stepExecutionId": 998,
  "partitionName": "range-0002",
  "messageCorrelationId": "corr-example-123",
  "workerId": "worker-02",
  "workerGeneration": "gen-05",
  "recordCount": 200
}
```

Field names are **application-defined observability examples**, not fields automatically injected by the framework/broker. With remote chunking, `stepExecutionId` normally refers to the manager step rather than an individual partition; interpret logs accordingly. Never log full financial payloads, access tokens, PII, or raw serialized binaries. Avoid high-cardinality labels in metrics; keep granular IDs in access-controlled logs/audits.

### 15.2. Suggested Metrics

| Metric | Meaning |
| --- | --- |
| `batch_restart_attempts_total` | Restart attempts per job type |
| `batch_restart_success_total` | Completed and reconciled restarts |
| `batch_job_stale_started_total` | Executions stuck in `STARTED` past heartbeat policy |
| `batch_partition_failed_total` | Failed partitions per job |
| `batch_partition_replay_total` | Redelivered partitions/tasks |
| `remote_chunk_missing_replies` | Requests missing replies past timeout |
| `remote_chunk_duplicate_deliveries` | Requests received multiple times |
| `broker_dlq_depth` and `broker_oldest_age_seconds` | Failed messages requiring investigation |
| `sink_idempotency_conflicts_total` | Replays rejected/no-oped by business keys |
| `business_reconciliation_mismatch_total` | Data discrepancies after job/restart |
| `restart_recovery_seconds` | Actual RTO |
| `db_pool_pending_connections` | Overload risk during retry storms |

These are **suggested metric names**, not necessarily built-in Spring Batch/Actuator defaults. More critical than "retry count increased" are alerts for **retries rising while output stalls**, lost replies, stale executions, and reconciliation mismatches.

### 15.3. Distinguishing "Reply Received" from "Data Written"

Maintain at least two observation planes:

- **Control plane:** `JobRepository`, broker acks/replies, worker heartbeats.
- **Data plane:** business sink, unique keys, versions, source coverage, and publish markers.

The control plane can lag or diverge on timeouts while the data plane already committed. Relying on only one plane is insufficient for automating post-commit recovery.

## 16. Recovery Benchmarks and SLAs

Example workload: 40 million records, 16 partitions across 8 workers. This table is **strictly illustrative**:

| Scenario | Normal Duration | Post-Failure Recovery | Notes |
| --- | --- | --- | --- |
| No faults injected | 42 min | 0 | Baseline |
| One partition fails mid-chunk | 42 min expected | 9 min restart | Completed partitions preserved |
| Worker dies after DB commit | N/A | 11 min investigation + restart | Must prove zero duplicates |
| Manager dies, stale `STARTED` | N/A | 18 min fenced recovery | RTO depends on quiescence/metadata |
| 10-min broker outage | >42 min | 14 min drain/recovery | Queues and replies must hold |
| Full new-JobInstance rerun | 42 min expected | 42+ min | Not a restart; reloads every partition |

**There are no universal framework benchmarks** for these numbers. Recovery time includes **detection → isolation → verification → restart → reconciliation → publish**, not merely Spring Batch executing a step a second time.

### 16.1. RTO and RPO

- **RTO (Recovery Time Objective):** maximum allowed time from incident until data is recovered/published.
- **RPO (Recovery Point Objective):** acceptable data loss. For financial batches requiring zero lost locked records, business RPO is effectively zero for the target snapshot—and must be proven via testing.
- **Completeness SLO:** share of valid snapshot records producing accurate outcomes.
- **Duplicate effect SLO:** acceptable duplicate payments/notifications (many systems mandate 0 at the business level).
- **Freshness SLA:** latency from source lock until publication, including recovery time.

Reaching `BatchStatus.COMPLETED` fast while dropping a single monetary record still violates the contract.

## 17. Recommended Automated Test Pipeline

```mermaid
flowchart TB
    A["Provision test environment + persistent JobRepository"] --> B["Seed immutable snapshot and expected checksum"]
    B --> C["Launch JobInstance A"]
    C --> D["Wait for fault hook / transaction milestone"]
    D --> E["Inject fault: kill / drop reply / DB outage"]
    E --> F["Capture metadata, broker, and sink state pre-recovery"]
    F --> G{"Old manager/workers still active?"}
    G -->|Yes| H["Drain, quiesce, or fence"]
    G -->|No| I["Inspect JobExecution status"]
    H --> I
    I --> J{"Eligible for restart?"}
    J -->|No| K["Version-appropriate recovery/runbook & reconcile"]
    K --> J
    J -->|Yes| L["Restart same JobInstance"]
    L --> M["Await completion within timeout"]
    M --> N["Assert metadata + unique rows + totals + side effects"]
    N --> O["Archive report and cleanup environment"]
```

To make tests reliable in CI:

1. **Timeout every step:** JobExecution polling, worker waits, fault hooks, broker recovery.
2. **Deterministic test inputs** independent of `now()` or nondeterministic ordering.
3. **Preserve metadata DB/volumes** between runs inside the same test.
4. **Never reuse environments holding stray processes** across tests; clean or isolate via distinct run IDs.
5. **Collect evidence on failure** instead of wiping logs/queues before inspection.
6. **Run multiple iterations** for tight race windows to catch flakiness, though never rely on probability alone.
7. **Diff sink state before/after restart** to catch repeated side effects hidden behind clean metadata status.
8. **Test production-equivalent adapter/driver/DB/broker versions** rather than replacing everything with mocks.

### 17.1. Sample Test Report

```text
Scenario: F03 worker commit then reply lost
Job: invoiceDistributedJob
JobInstanceId: 77
First JobExecutionId: 120
Restart JobExecutionId: 121
Manifest: M-001 / snapshot S-001
Fault: drop reply for correlation corr-123 after sink commit
Old worker quiesced/fenced: YES
Before restart status: FAILED (validated)
Final job status: COMPLETED
Expected source unique IDs: 120000
Actual sink unique IDs: 120000
Unexpected duplicates: 0
Business amount diff: 0
Payment/notification duplicate effects: 0
Completed partitions rerun unexpectedly: 0
Result: PASS
```

All figures above are **illustrative**, not actual test output. If a test cannot prove old workers stopped, or out-of-DB side effects are unobservable, record `INCONCLUSIVE/BLOCKED` rather than `PASS`.

## 18. Production Runbook When Restarts Get Stuck

### 18.1. Common Symptoms

| Symptom | Likely Cause to Check | Priority Action |
| --- | --- | --- |
| Job stays `STARTED` with no manager pod | Crash before metadata update | Verify quiescence and run version-appropriate recovery |
| Manager alive yet waiting on replies | Reply routing/header/timeout bug | Check correlation and broker DLQ |
| Worker `COMPLETED` yet manager `FAILED` | Lost reply or aggregation failure | Reconcile sink/metadata before retrying |
| Worker processes same request repeatedly | Redelivery/retry storm | Check acks, retry policies, and idempotency |
| Restart spawns a new JobInstance | Identifying params changed | Compare job name, `manifestId`, and `run.id` |
| Completed partition reruns | Wrong `allowStartIfComplete`/partition mapping | Check configuration and `StepExecution` history |
| Restart reads new file version | Non-immutable manifest/object | Halt; restore old version or run correction |
| DB sink has duplicate records | Missing unique keys/idempotency | Stop re-drive, fix writer, reconcile |
| Reply DLQ growing fast | Worker reply/mapping error | Do not blindly replay requests |
| Job `COMPLETED` yet output incomplete | Missing business validation | Treat as incident/correction; do not fake restart of completed instance |

### 18.2. 8-Step Runbook

1. **Scope the incident:** `businessBatchId`, `manifestId`, `JobInstanceId`, `JobExecutionId`, partition/chunk correlation.
2. **Stop blast radius expansion:** disable duplicate scheduler launches and cap worker concurrency; never spawn extra JobInstances with new `run.id`.
3. **Capture evidence:** `JobRepository` metadata, broker queues/DLQs/headers, worker logs, DB sink versions, and external side effects.
4. **Verify ownership:** are old managers/workers still running? Drain/fence if needed.
5. **Reconcile:** uncommitted/committed/indeterminate state per unit of work; confirm whether the source snapshot changed.
6. **Pick recovery path:** restart old JobInstance when eligible; for stale `STARTED`, use version-appropriate recovery; if data drifted, halt and run a correction workflow.
7. **Execute under control:** bounded workers, retry/backoff, timeouts; monitor reply lag and DB connections.
8. **Close the incident:** verify unique business outputs, source coverage, zero duplicate side effects, Job status, publish version, and audit trail.

Never **hand-`UPDATE/DELETE` `BATCH_*` metadata** as routine practice; never forge fake success replies, never let the broker replay an entire DLQ without knowing commit state, and never restart while old workers are still writing.

## 19. Real-World Scenario: 25 Million Records, One Disconnected Worker

An organization processed **25 million records** overnight via remote partitioning across eight workers. The manager built 40 partitions identified by `tenant + ID range` in an immutable manifest.

### Timeline

1. 35 partitions `COMPLETED`, four partitions running, and one partition just committed its final chunk.
2. The broker disconnected, that worker failed to send its reply, and the manager timed out.
3. The first `JobExecution` ended `FAILED`; the sink already holds data from the newly committed partition.
4. Operations wants to increment `run.id` and re-run all 25 million records.

### What Should Be Verified Instead

- Query repository to pinpoint the **old JobInstance**, history of all 40 worker StepExecutions, and which partitions genuinely completed.
- Reconcile the sink by `businessBatchId + recordId`, especially that final reply-less chunk; inspect the deduplication ledger.
- Confirm no old workers are still writing after the manager failed.
- Restore broker connectivity, correlation/routing, and idempotent writer.
- Restart **the same JobInstance**; if metadata is stuck, apply version-appropriate recovery after verification.
- Monitor failed/unknown worker partitions; completed partitions skip by default.
- Publish the snapshot only when input counts, unique output counts, business totals, and side-effect audits all match.

### What to Report

Do not merely write "restart succeeded"—record: **same JobInstance**, `JobExecution` count, partitions re-executed, chunk redeliveries, DB commits/rollbacks, unique record counts, and any repeated out-of-DB events. On any mismatch, treat the job as **failing business correctness** even if status says `COMPLETED`.

## 20. Common Mistakes

| Claim | Reality |
| --- | --- |
| "Restartable job means remote workers auto-recover all errors." | Restartability metadata does not guarantee broker/DB/external API exactly-once. |
| "If a worker logs `COMPLETED`, the manager definitely got the reply." | Replies can be lost or miscorrelated. |
| "`JobRepository` guarantees every side effect runs once." | Step metadata is not synchronized atomically with external transactions. |
| "Job stuck `STARTED` after `kill -9`? Just restart right away." | Must confirm old processes stopped and apply version-appropriate recovery. |
| "Incrementing `run.id` is how you restart." | It can create a new JobInstance and reprocess everything. |
| "Just assert `BatchStatus.COMPLETED`." | Must reconcile source/sink, duplicates, and side effects. |
| "Remote chunking has a worker `StepExecution` per chunk." | Remote chunking differs from remote partitioning. |
| "Request sent successfully means worker committed." | Publish/delivery is not a business DB commit. |
| "Broker ACK means manager persisted checkpoint." | ACK and repository updates may sit in different transactions. |
| "Requeue/DLQ knows which chunks weren't written." | Reconciliation is needed; workers may commit before losing replies. |
| "Reader `saveState(true)` suffices for restarting mutable sources." | Checkpoints do not replace immutable snapshots/versions. |
| "Partitioner can regenerate names from the latest list." | New mappings can apply old checkpoints to different data. |
| "Use `JobExecutionId` as a payment idempotency key." | ExecutionId changes on restart, risking double charges/notifications. |
| "Failing inside `ItemWriter` proves post-commit crash." | Exceptions inside transactions normally roll back, unlike post-commit reply loss. |
| "A 4-thread pool caps the whole cluster at 4 workers." | Multiple pods/exec pools have independent limits; enforce cluster-wide quotas. |
| "No error logs means data is accurate." | Validate checksums, unique IDs, business totals, and monitoring. |
| "Hand-editing metadata to pass tests is fine." | Masks real bugs and breaks auditability/recovery. |
| "Local partitioning tests suffice to prove remote safety." | Local tests miss transport, redelivery, and reply correlation. |

## 21. Self-Check Questions

**Q1.** A job has two `JobExecution`s with the same `JobInstanceId`. Is the second usually a restart or a rerun?

*Hint:* It is another execution of the same JobInstance; when the prior one failed/stopped and restart is valid, it is a restart. Verify identifying parameters rather than merely counting executions.

**Q2.** A worker commits to the DB and dies before replying. Why can retrying the chunk cause duplication?

*Hint:* Manager/broker cannot confirm the side effect happened; the message may redeliver. Sinks require idempotency by business key/operation, not delivery tags.

**Q3.** After `kill -9` on the manager, metadata stays `STARTED`. Should you immediately run SQL to change it to `FAILED` and restart?

*Hint:* No. Ensure no old workers are still writing, reconcile state, and use the recovery path supported by your Spring Batch version.

**Q4.** A partition `COMPLETED` in the prior run, yet on restart a new file appears inside that same partition. What went wrong?

*Hint:* Manifest/partition identity was not immutable; the framework may skip new work or misbind checkpoints. New files belong to a separate batch/correction.

**Q5.** Why is intentionally throwing an exception inside a writer before commit insufficient to prove "commit succeeded yet reply lost"?

*Hint:* Throwing inside a transaction usually rolls back. Observe an actual commit, then drop/block the reply/ack outside the transaction layer.

**Q6.** Why is `JobExecutionId` unsuitable as the sole payment idempotency key?

*Hint:* Restarts mint a new `JobExecutionId`, so the same payment could be sent under a different key; use stable business operation IDs.

**Q7.** A remote chunking manager awaits a reply while the message sits in a DLQ. Can you manually mark the step completed?

*Hint:* No. A DLQ does not prove the worker failed to commit; apply correlation, timeouts, reconciliation, and recovery protocols rather than forging success.

## 22. Production Acceptance Checklist

- [ ] Clearly distinguish remote partitioning, remote chunking, and remote step per your target version.
- [ ] Shared persistent `JobRepository` accessible per topology for worker metadata.
- [ ] Fixed `JobInstance` identity and identifying `JobParameters` defined for restarts.
- [ ] Partition IDs/manifests/snapshots/reader keys stay invariant across restarts.
- [ ] Real-data tests verify DB sink unique keys/version-aware writes.
- [ ] Tests cover worker crashes before commit, mid-transaction, and **after commit before reply**.
- [ ] Tests cover manager crash with live workers, quiescence/fencing, and stale `STARTED`.
- [ ] Tests cover broker outages, redeliveries, lost replies, DLQs, and correlation headers.
- [ ] Never mint a new `run.id` to "restart" an old job.
- [ ] Timeouts and backoff configured on manager/workers so jobs never wait forever for replies.
- [ ] Business idempotency covers DBs, HTTP/APIs, broker events, and notifications.
- [ ] Reconciliation verifies input source IDs, unique sink IDs, totals/checksums, and source versions.
- [ ] Completed partitions never rerun unintendedly; failed partitions recover validly.
- [ ] Tests cover changed inputs/file version mismatches and schema/serializer drift.
- [ ] Stop/rolling-deploy tests distinguish graceful stops from hard kills.
- [ ] Metadata SQL/`JobExplorer` reports span **all JobExecutions of a JobInstance**.
- [ ] Metrics track stale-started, missing replies, retries, duplicate deliveries, and DB capacity.
- [ ] Documented recovery procedures match Spring Batch 5.x/6.x without blind `BATCH_*` table edits.
- [ ] E2E tests preserve repository and snapshots across restarts rather than substituting mocks.
- [ ] All fault scenarios enforce **timeouts**, auditing, and explicit cleanup/fencing.
- [ ] Record real PASS/FAIL/BLOCKED outcomes; never mark PASS when state is indeterminate.
- [ ] Benchmarked RTO, post-restart throughput, and cluster-wide concurrency limits.
- [ ] Data is published only once all required partitions/chunks complete and business reconciliation passes.

## References

- [Spring Batch Reference 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioning SPI, remote chunking, and restart semantics.
- [Spring Batch Reference 6.x — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): remote partitioning/chunking/remote step models and version differences.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): `MessageChannelPartitionHandler`, worker request handlers, chunk requests/replies, and JMS correlation headers.
- [Spring Batch — Domain Language of Batch](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/job/advanced-meta-data.html): `JobOperator.stop(...)`, restarts, recovery, and handling abrupt JVM shutdowns.
- [Spring Batch — Configuring a Job](https://docs.spring.io/spring-batch/reference/job/configuring-job.html): `restartable`/`preventRestart()` and `JobInstance`.
- [Spring Batch — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, `startLimit`, and `allowStartIfComplete`.
- [Spring Batch — Database ItemReaders and ItemWriters](https://docs.spring.io/spring-batch/reference/readers-and-writers/database.html): `JdbcPagingItemReader`, unique sort keys, and writers.
- [Spring Batch — Database Schema Appendix](https://docs.spring.io/spring-batch/reference/schema-appendix.html): `BATCH_JOB_INSTANCE`, `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and context tables.
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms): ack/nack/redelivery and publisher confirms.
- [RabbitMQ — Dead Letter Exchanges](https://www.rabbitmq.com/docs/dlx): dead-letter routing and why messages leave queues.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): conditional UPSERT for idempotent sinks.

**Key takeaway:** verifying distributed restarts does not stop at `JobExecution` flipping from `FAILED` to `COMPLETED`. You must prove **same JobInstance, accurate checkpoints and partition identities, zero stale worker generations still writing, error paths for every request/reply, no missing/duplicate sink records, and idempotent side effects**. Deliberately inject faults **after commit yet before ACK/reply**, collect evidence from both the control plane and data plane, and only then certify the system as safely restartable.

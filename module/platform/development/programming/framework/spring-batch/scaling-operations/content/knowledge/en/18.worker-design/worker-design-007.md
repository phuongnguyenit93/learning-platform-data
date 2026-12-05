# Worker Restart After a Process Crash

## 1. Context: A Process Can Vanish Mid-Chunk

In the **Worker Design** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, scaling large datasets with multi-threaded steps, parallel steps, partitioning, or distributed workers is valuable only if the system **can recover from failures**. One especially tricky failure is a *process crash*: the JVM is killed, a container is replaced, a host loses power, or the OS terminates the application **without letting Spring Batch complete its normal lifecycle**.

Consider a job reconciling 8 million transactions across eight partitions. A worker picks up partition 3, reads 200,000 records, commits several chunks, and then its JVM dies abruptly. The manager is still alive and may still be awaiting a reply, while `JobRepository` may still show the worker's `StepExecution` in `STARTED` status. Once the worker restarts, the question is not merely “what command re-runs it?” but also:

- Has the old worker truly stopped writing data, or did it simply **lose connectivity to the manager**?
- Which chunks committed? Which checkpoints persisted durably?
- Can the broker redeliver the old request?
- Is the current `JobExecution` waiting, marked failed, or stuck in `STARTED`?
- Could a restart accidentally mint a **new `JobInstance`**?
- If data was written yet the ACK/reply was lost, can the writer handle duplicate processing safely?

**Learning objectives:**

1. Distinguish *process crash* from timeouts, lost replies, and normal business exceptions.
2. Understand the roles of `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` during restart.
3. Analyze failure windows before/after chunk commit and before/after message ACK.
4. Build workers with stable checkpoints, idempotent writers, and clean job-restartability.
5. Know how to detect leftover `STARTED` executions after a crash without corrupting metadata manually.
6. Design recovery runbooks for local partitioning, remote partitioning, and remote chunking.
7. Run deliberate crash tests and reconcile **actual business keys**, not just status flags.

> **Core takeaway:** Spring Batch supports **metadata/checkpoint-driven restarts**, yet **restartability does not equal exactly-once business effects**. After a process crash, verify the true source of state, old worker liveness, checkpoints, and committed data before replaying any work unit.

## 2. Distinguishing Process Crashes from Easily Confused Failures

| Scenario | JVM/Worker Still Running? | Can Framework Run Cleanup/Listeners? | Recovery Risk |
| --- | --- | --- | --- |
| Exception in `ItemProcessor` | Usually yes | Typically runs rollback path, listeners, and `FAILED` update | Misconfigured retry/skip policy |
| Query/HTTP timeout | Possibly yes, depending on client | Possibly if call returns and throws | Side effect succeeded without caller knowing |
| Manager times out awaiting reply | Worker **may still be running** | Worker may continue normal lifecycle | Reassigning work while old owner is still active |
| Broker disconnect | Worker may be alive or dead | Cannot be inferred from broker alone | Redelivery / duplicate requests |
| Worker JVM receives `SIGKILL` or crashes | That process is dead | **No guarantee** `afterStep`, `close`, or shutdown hooks run | Stale metadata; unclear last checkpoint/commit |
| Manager JVM crashes while remote workers live | Workers may keep running | Manager never finishes lifecycle | Restarting manager while old workers aren't done |
| Container replaced mid-run | Old instance may have stopped; verify | Cannot rely on graceful shutdown | Late messages/replies, ownership shifts |

**A timeout is not proof of a process crash.** A 30-second heartbeat gap could stem from a GC pause, network partition, or heartbeat store outage. If a supervisor spins up a replacement worker on heartbeat timeout alone, you risk *zombie workers*: the old worker keeps writing while the coordinator handed the work to another instance.

## 3. Process Boundaries Across Spring Batch Models

### 3.1. Local Partitioning: One JVM Holds Manager and Worker Threads

`TaskExecutorPartitionHandler` hands partitions to a `TaskExecutor` inside the same process. If the **JVM crashes**, the manager and all worker threads vanish together. If only one task throws a normal exception, the JVM and sibling tasks may continue.

```text
JVM A:
  Job / PartitionStep manager
    +-- worker:partition0 (thread-1)
    +-- worker:partition1 (thread-2)
    +-- worker:partition2 (thread-3)
    +-- worker:partition3 (thread-4)

JVM A crashes
  => all threads in that process stop
  => JobRepository may still retain StepExecution STARTED
```

Restarting requires **relaunching the application/process** and recovering the job via repository metadata. `TaskExecutor` does not “resurrect” on its own after process death.

### 3.2. Remote Partitioning: Manager and Workers Run in Separate JVMs

In remote partitioning, the manager creates a `StepExecution` per partition and sends a `StepExecutionRequest` over middleware, while workers load execution/context from a shared `JobRepository` (or access metadata per the supported integration architecture).

```mermaid
flowchart LR
    subgraph Manager["Manager JVM"]
        PS["PartitionStep"] --> H["Remote PartitionHandler"]
    end
    H --> Q[("Request broker")]
    Q --> W1["Worker JVM 1<br/>partition0, partition1"]
    Q --> W2["Worker JVM 2<br/>partition2"]
    W1 --> JR[("JobRepository")]
    W2 --> JR
    W1 --> DB[("Business database")]
    W2 --> DB
    W1 -. "reply / status" .-> H
    W2 -. "reply / status" .-> H
```

When **worker JVM 2 crashes**, the manager and worker JVM 1 can keep running. When the **manager crashes**, worker JVMs 1 and 2 may still finish their work and update the repository. This makes automatic request replay delicate: **failure in one process does not mean other processes have stopped**.

### 3.3. Remote Chunking: Workers Receive Chunks Without Per-Chunk StepExecutions

Remote chunking keeps the `ItemReader` on the manager. The manager batches chunks, `ChunkMessageChannelItemWriter` sends `ChunkRequest`s, and workers process/write and emit `ChunkResponse`s. **Each chunk does not automatically receive an independent `StepExecution`** as in remote partitioning.

When a chunking worker crashes:

- The manager may have dispatched the chunk without receiving a response.
- The broker may redeliver the chunk depending on ACK/transaction settings.
- The chunk may already have committed before the worker died.
- Recovery relies on **request/chunk correlation** and **writer idempotency**.
- Source reader checkpoints on the manager must align with confirmed chunk outcomes.

**Do not copy-paste `StepExecution`-based partition restart logic onto individual `ChunkRequest`s.** The two models use different dispatch units and state mechanics.

## 4. Metadata as the Foundation for Restarts

### 4.1. Four Key Abstractions to Identify

| Component | Purpose | Role in Recovery |
| --- | --- | --- |
| `JobInstance` | Logical job unit keyed by job name + **identifying JobParameters** | Preserves job identity across restarts |
| `JobExecution` | Specific run/restart attempt of a `JobInstance` | Tracks run status and attempt history |
| `StepExecution` | Single execution of a step/worker partition | Step status, counters, errors, and checkpoints |
| `ExecutionContext` | Durable state scoped to a job/step execution | Reader position, partition bounds, recovery data |

Standard JDBC metadata tables:

```text
BATCH_JOB_INSTANCE
BATCH_JOB_EXECUTION
BATCH_JOB_EXECUTION_PARAMS
BATCH_JOB_EXECUTION_CONTEXT
BATCH_STEP_EXECUTION
BATCH_STEP_EXECUTION_CONTEXT
```

In partitioning, worker partitions typically bear names like `invoiceWorker:partition0`, `invoiceWorker:partition1`. On restart, new `StepExecution`s receive new IDs, while **partition names and business boundaries must stay stable**. Never treat `STEP_EXECUTION_ID` as the permanent identifier of a partition across runs.

### 4.2. Why Can `STARTED` Remain After a Crash?

When a worker starts, `JobRepository` records its lifecycle status. If the process dies **before the framework writes a terminal status**, the repository continues showing `STARTED` (or another non-terminal state).

```mermaid
sequenceDiagram
    participant M as Manager
    participant W as Worker JVM
    participant JR as JobRepository
    participant D as Business DB
    M->>W: execute partition P
    W->>JR: StepExecution STARTED
    loop Successful chunks
        W->>D: business writes
        W->>JR: checkpoint/counters
        W->>D: commit per transaction
    end
    Note over W: Sudden JVM crash
    W-xM: fails to send final response
    M->>JR: inspect StepExecution
    JR-->>M: may still read STARTED
    Note over M,JR: STARTED does not reveal whether process is alive
```

`JobRepository` is the source of truth for **persisted state**, not OS process supervision. If a process dies mid-transaction, databases typically roll back uncommitted transactions when the connection closes, though **timing and state must be verified against the DB/driver**; for non-transactional external side effects, rollback does not apply.

### 4.3. Never Alter JobParameters Just to Force a Re-Run

If the initial run used:

```text
jobName      = invoiceRiskJob
businessDate = 2026-11-26   (identifying)
snapshotId   = snapshot-v17 (identifying)
```

then restarting that exact job must keep those **identifying parameters**. Injecting a random `run.id` or current timestamp as an identifying parameter creates a **brand-new `JobInstance`**, causing the entire dataset to reprocess with zero linkage to prior checkpoints.

**Rule:** When business rules require resuming a failed `JobInstance`, use Spring Batch's restart mechanism with the exact same identifying parameters. Create a new `JobInstance` only when business logic genuinely calls for a fresh run with proper deduplication and reconciliation.

## 5. Checkpoints and Commits: Failure Windows After a Process Crash

In a chunk-oriented step, `ItemStream` persists progress:

```java
public interface ItemStream {
    void open(ExecutionContext executionContext);
    void update(ExecutionContext executionContext);
    void close();
}
```

- `open` restores reader/writer state at startup or restart.
- `update` writes checkpoints into `ExecutionContext` prior to commit in the chunk lifecycle.
- The framework and `JobRepository` persist metadata/checkpoints under the configured transaction setup.
- `close` releases resources on normal completion; **never rely on it running after `SIGKILL`**.

### 5.1. Typical Chunk Cycle

```mermaid
flowchart LR
    TX["Begin transaction"] --> R["Reader.read()"]
    R --> P["Processor.process()"]
    P --> W["Writer.write(chunk)"]
    W --> U["ItemStream.update(context)"]
    U --> META["JobRepository update"]
    META --> COMMIT["Commit transaction"]
    COMMIT --> NEXT["Next chunk"]
```

This simplified lifecycle highlights checkpoint placement. Real runs also involve listeners, EOF, skips, retries, rollbacks, and other callbacks. **`ItemStream.update` runs before commit**, so by itself it does not prove a chunk is durable.

### 5.2. Crash Matrix Around Commit

Suppose chunk size is 100, the first two chunks committed, and the third is in progress:

| Crash Timing | Third Chunk Data | Checkpoint After Crash | Restart Risk |
| --- | --- | --- | --- |
| Before `ItemWriter.write` | Nothing written for chunk 3 | Mark after chunk 2 | Reprocesses chunk 3 |
| Inside `write`, before commit | JDBC writes in TX typically roll back | Mark after chunk 2 **if metadata shares TX** | Re-reads chunk 3 items |
| After `ItemStream.update`, before commit | In-memory state updated, TX uncommitted | New checkpoint not durable if TX rolls back | Resumes from committed mark |
| Right after both data and metadata commit | Chunk 3 durably persisted | Corresponding checkpoint durable | Typically continues after chunk 3 |
| Business data commits, metadata in separate TX fails | Chunk 3 data may already exist | Still at chunk 2 mark | **Replay can cause duplicates** |
| External HTTP POST succeeded, chunk JDBC rolls back | POST side effect may persist | Old checkpoint mark | POST may be invoked again |
| Crash occurs right during commit | Outcome must be verified directly | Cannot be inferred from caller logs alone | Reconcile before replaying |

**Critical technical point:** If `JobRepository` and business data share **the same database transaction**, checkpoints and JDBC writes commit or roll back atomically. When using two separate DataSources/transaction managers, or external APIs/files/brokers, no system-wide atomicity exists by default.

### 5.3. Checkpoints Must Reflect a Stable Data Source

`JdbcCursorItemReader` or position-based readers require:

- A deterministic `ORDER BY` query.
- A stable input dataset or trustworthy snapshot/watermark.
- Reader names and partition boundaries unchanged across restarts.
- A dedicated `ExecutionContext` per worker `StepExecution` in partitioning.

**`saveState(true)` alone is insufficient** if source ordering shifts, rows are inserted/deleted behind the checkpoint, or the writer triggers non-transactional side effects.

## 6. A Redelivered Request Does Not Mean the Work Never Ran

Remote partitioning typically transports a `StepExecutionRequest`; remote chunking transports a `ChunkRequest`. When a worker crashes, the broker may redeliver messages depending on ACK/transaction settings.

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker A
    participant D as Target DB
    participant W2 as Worker B
    M->>B: publish request P
    B->>W: deliver request P
    W->>D: write / business commit
    D-->>W: commit OK
    Note over W: JVM crash before ACK or reply
    W-xB: no ACK / reply
    B->>W2: redeliver request P
    W2->>D: reprocess P ?
    Note over W2,D: Requires idempotency / ownership
```

If records were written yet the reply was lost, the manager **has no completion proof from the reply channel alone**. Broker redelivery is expected behavior under at-least-once delivery, so **the business writer must tolerate duplicate requests**.

### 6.1. Three Layers of Deduplication to Distinguish

| Layer | Example | What It Protects | Limitation |
| --- | --- | --- | --- |
| **Transport/message dedup** | Storing consumed request IDs / chunk IDs | Duplicate message deliveries | Fails if side effect commits while dedup record does not |
| **Ownership/lease/fencing** | Single valid owner per partition and generation | Prevents two workers processing the same data slice concurrently | Effective only if target resources enforce fencing/guards |
| **Business idempotency** | `UNIQUE(order_id)` + true upsert | Repeated writes never double business effects | Must address mutating updates and non-TX systems |

Defense in depth works best. `JobRepository` does not replace unique keys, outboxes, idempotency tokens, or target-side fencing.

### 6.2. Identifying the Work Unit Properly

- **Partition key**: `invoiceWorker:partition3`, the fixed ID/date/tenant slice within a `JobInstance`.
- **JobExecutionId**: ID of the current job run; changes on restart.
- **StepExecutionId**: ID of a worker step execution attempt; changes across attempts.
- **Transport message ID**: May change on republish; never use as a unique business key.
- **Business idempotency key**: Stable domain key, e.g., `order_id` + operation type.
- **Attempt/generation**: Distinguishes new and old owners during handoff.

Never conflate **the same logical partition** with **the same `StepExecutionId`** across restarts.

## 7. Detecting Worker Crashes: Heartbeats, Progress, and JobRepository

When a worker stops responding, inspect three axes:

| Signal | Source | Question Answered |
| --- | --- | --- |
| **Liveness** | Process/container status, dedicated heartbeat | Is the worker/process still emitting signals? |
| **Progress** | `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, business metrics | Is work advancing? |
| **Completion** | `BatchStatus`, `ExitStatus`, `END_TIME` | Has the framework recorded a terminal state? |

`BATCH_STEP_EXECUTION.LAST_UPDATED` **is not a steady heartbeat**. A long chunk may not have reached a commit boundary yet, leaving metadata unchanged while the worker is actively working.

Sample observation matrix:

| Heartbeat | Progress | `StepExecution` | Initial Reading |
| --- | --- | --- | --- |
| Fresh | Increasing | `STARTED` | Making progress |
| Fresh | Stalled for long | `STARTED` | Worker alive but possibly blocked on I/O |
| Stale | Stalled | `STARTED` | Suspected crash or network partition; verify |
| Stale | Stalled | `COMPLETED` | Worker likely finished and stopped pinging |
| Stale | Stalled | `FAILED` | Failure recorded; check restart eligibility |
| No heartbeat yet | None | Execution created, not running | Request likely still queued or unclaimed |

**Never restart solely on one “stale heartbeat” alert.** A manager losing connectivity to the heartbeat store could misdiagnose healthy workers as dead. If reassigning work automatically, ensure the old owner is genuinely blocked from side effects.

### 7.1. When Partition Ownership Is Required

Systems supporting automatic failover should enforce:

1. Contention-safe partition claims keyed by **JobInstance + partition key**.
2. Owner identity plus a **monotonically increasing generation/fencing token** on handoff.
3. Lease renewals checking current ownership.
4. Rejection of writes carrying an older generation at critical target resources.
5. Accepting a new owner only after claim completion, preventing late old results from overwriting newer status.

**A UUID attempt token is not a fencing token by itself.** A UUID identifies an attempt, yet carries no monotonic ordering between old and new owners. Fencing requires monotonic generations or equivalent target-enforced checks.

## 8. Safe Restart Procedure: Do Not Ignore Stuck STARTED States

### 8.1. Why You Cannot Always Just Call Restart Immediately

`JobOperator.restart(jobExecutionId)` restarts a `JobExecution` when restart preconditions hold. If the repository still considers the execution **running**, a normal restart is rejected. After a process crash, `STARTED` status in metadata does not automatically flip to `FAILED` simply because the OS process died.

Therefore, recovery sometimes requires **reconciling abandoned execution metadata** through a governed operational procedure after confirming the old process can no longer write. Never run ad-hoc SQL updates to “clean up” statuses or force `VERSION` to match. Once Spring Batch has properly recorded `FAILED` or `STOPPED`, standard restarts work normally.

### 8.2. Runbook from Detection to Restart

**Phase 1 — Identify the incident**

1. Identify `jobName`, `JobInstanceId`, `JobExecutionId`, `StepExecutionId`, and partition key.
2. Check actual processes/containers: terminated or merely partitioned from the manager?
3. Inspect broker queues/requests/replies, sibling workers, heartbeats/progress, and metadata.
4. Identify source/target systems, transaction managers, and checkpoint durability.

**Phase 2 — Isolate the old actor**

5. Block re-dispatch of the same partition while prior status is ambiguous.
6. Confirm the old owner stopped **or** is fenced against further side effects.
7. Check open/rolled-back transactions, DB locks, and external side effects.

**Phase 3 — Reconcile and recover metadata**

8. Cross-check `ExecutionContext` checkpoints against committed business keys.
9. If `JobExecution` remains `STARTED` after a crash, run the **version-appropriate Spring Batch recovery/state-reconciliation procedure** under controlled access and safety checks. Never issue blind `UPDATE BATCH_*` statements.
10. Verify which partitions are `COMPLETED` and which remain incomplete without altering boundaries or names on restart.

**Phase 4 — Restart and verify**

11. Restart **the same `JobInstance`** once the execution is in a restartable state.
12. Watch new workers for optimistic locking errors, retries/redeliveries, and queue backlogs.
13. Reconcile business key counts, checksums/monetary totals, and side effects; publish only after full validation.
14. Document root cause and tune timeouts, broker ACKs, DB pools, or heartbeat/fencing settings if needed.

> **Operational note:** Procedures for handling abandoned `STARTED` metadata depend on Spring Batch version, repository setup, access controls, and job state. Never rely on `JobOperator.stop()` as a guaranteed way to move a dead-JVM job to `STOPPED`: stop is a **cooperative signal**, not a metadata repair tool for vanished processes.

### 8.3. What Can Be Automated vs. What Must Not Be

| Action | Automatable? | Condition |
| --- | --- | --- |
| Detecting process/container exit | Yes | Reliable observability source |
| Alerting on stale heartbeats | Yes | Mark *suspect* only, with network/GC tolerance |
| Gathering metrics, thread dumps, status queries | Yes | Proper RBAC and sensitive-data masking |
| Holding new requests for suspect partitions | Yes | Coordinator/queue support |
| Transferring ownership to a new worker | Conditionally | Atomic claim + fencing/side-effect guard |
| Flipping `STARTED` to `FAILED` via SQL while old worker state is unknown | **No** | Risks corrupting metadata and double-execution |
| Minting a new `JobInstance` via random parameters | **Not for restarts** | Creates a different logical run |
| Replaying non-idempotent HTTP POSTs | **Unsafe** | Requires idempotency keys or compensation |

## 9. Spring Batch 5.x Example: Checkpointed Partition Worker

The local partitioning example below demonstrates **how to design a restartable worker**. It splits invoice IDs 1 through 800,000 into eight stable ranges; each worker reads its range, normalizes values, and upserts into PostgreSQL. For remote workers, the same partitioning/checkpoint principles apply, swapping the local handler for a remote partitioning configuration with shared `JobRepository` and transport.

**Sample assumptions:**

- Java 17+, Spring Batch 5.x, PostgreSQL.
- `invoice_source(id, amount)` has unique IDs and frozen source data for the run.
- `invoice_result(invoice_id, normalized_amount)` has `PRIMARY KEY(invoice_id)`.
- `JobRepository`, `PlatformTransactionManager`, and `DataSource` are properly configured.
- Each partition gets its own reader via `@StepScope`; no intra-worker multi-threaded chunking is enabled.

### 9.1. Generating Fixed Data Ranges

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.context.annotation.Bean;

@Bean
Partitioner invoicePartitioner() {
    return gridSize -> {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }
        long minId = 1L;
        long maxId = 800_000L;
        long total = maxId - minId + 1;
        int partitions = (int) Math.min(total, (long) gridSize);
        long base = total / partitions;
        long remainder = total % partitions;
        long from = minId;

        Map<String, ExecutionContext> contexts = new LinkedHashMap<>();
        for (int index = 0; index < partitions; index++) {
            long size = base + (index < remainder ? 1L : 0L);
            long to = from + size - 1;

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", from);
            context.putLong("toId", to);
            contexts.put("partition" + index, context);
            from = to + 1;
        }
        return contexts;
    };
}
```

With `gridSize=8`, the map contains eight partitions of 100,000 IDs each. **`gridSize` is a hint to `Partitioner.partition(gridSize)`**, not a binding guarantee of worker count. This example honors the hint.

Partition names `partition0` ... `partition7` and ID bounds must remain unchanged across restarts of the same `JobInstance`. Changing `gridSize` from 8 to 16 right after a crash can remap old names to new ranges, invalidating old checkpoints. Treat the partition plan as **part of the recovery contract**.

### 9.2. Step-Scoped Reader with Checkpointing

```java
import java.math.BigDecimal;
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

record Invoice(long id, BigDecimal amount) {}
record NormalizedInvoice(long id, BigDecimal amount) {}

@Bean
@StepScope
JdbcCursorItemReader<Invoice> invoiceReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcCursorItemReaderBuilder<Invoice>()
        .name("invoicePartitionReader")
        .dataSource(dataSource)
        .sql("""
            SELECT id, amount
            FROM invoice_source
            WHERE id BETWEEN ? AND ?
            ORDER BY id
            """)
        .preparedStatementSetter(ps -> {
            ps.setLong(1, fromId);
            ps.setLong(2, toId);
        })
        .rowMapper((rs, rowNum) ->
            new Invoice(rs.getLong("id"), rs.getBigDecimal("amount")))
        .saveState(true)
        .build();
}
```

Explanation:

- `@StepScope` binds the reader to each `StepExecution`, giving each partition an independent cursor and context.
- `fromId`/`toId` come from the partitioner's context.
- `ORDER BY id` yields deterministic reading order **provided the source dataset does not mutate**.
- `name("invoicePartitionReader")` namespaces the reader's state in `ExecutionContext`.
- `saveState(true)` enables reader checkpointing, which **does not** automatically provide exactly-once business effects.

If source data mutates before restart, position-based checkpoints can skip or duplicate rows. Financial workloads require snapshots, watermarks, and/or immutable ID lists for the processing cycle.

### 9.3. Business-Key Idempotent Writer

```java
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;

@Bean
ItemProcessor<Invoice, NormalizedInvoice> normalizeInvoice() {
    return invoice -> new NormalizedInvoice(
        invoice.id(),
        invoice.amount().setScale(
            2, java.math.RoundingMode.HALF_UP));
}

@Bean
JdbcBatchItemWriter<NormalizedInvoice> invoiceResultWriter(
        DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<NormalizedInvoice>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO invoice_result (invoice_id, normalized_amount)
            VALUES (:id, :amount)
            ON CONFLICT (invoice_id)
            DO UPDATE SET normalized_amount = EXCLUDED.normalized_amount
            """)
        .itemSqlParameterSourceProvider(item ->
            new MapSqlParameterSource()
                .addValue("id", item.id())
                .addValue("amount", item.amount()))
        .build();
}
```

This **PostgreSQL UPSERT** allows re-writing the same `invoice_id` without inserting a duplicate row. It is truly **business-idempotent** only when source data and normalization rules remain deterministic: if two workers write conflicting values for the same key, “last writer wins” can still be wrong.

For payments or event emission, never substitute a generic UPSERT for proper idempotency design. You may need `businessDate`/`version` guards, deduplication tables, outboxes, or compare-and-set.

### 9.4. Worker Step, Manager, and Job

```java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step invoiceWorker(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        JdbcCursorItemReader<Invoice> invoiceReader,
        ItemProcessor<Invoice, NormalizedInvoice> normalizeInvoice,
        JdbcBatchItemWriter<NormalizedInvoice> invoiceResultWriter) {

    return new StepBuilder("invoiceWorker", jobRepository)
        .<Invoice, NormalizedInvoice>chunk(100, transactionManager)
        .reader(invoiceReader)
        .processor(normalizeInvoice)
        .writer(invoiceResultWriter)
        .build();
}

@Bean
TaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("invoice-worker-");
    executor.initialize();
    return executor;
}

@Bean
Step invoiceManager(
        JobRepository jobRepository,
        @Qualifier("invoiceWorker") Step worker,
        Partitioner invoicePartitioner,
        @Qualifier("partitionExecutor") TaskExecutor executor) {

    return new StepBuilder("invoiceManager", jobRepository)
        .partitioner("invoiceWorker", invoicePartitioner)
        .step(worker)
        .gridSize(8)
        .taskExecutor(executor)
        .build();
}

@Bean
Job invoiceJob(JobRepository jobRepository,
               @Qualifier("invoiceManager") Step manager) {
    return new JobBuilder("invoiceJob", jobRepository)
        .start(manager)
        .build();
}
```

These are **core configuration beans**: place them in an appropriate `@Configuration` class, add DTO imports, and supply DataSource, schema, and `JobLauncher` when running.

Eight partitions are created while the executor runs **four threads**. If the local manager process crashes, all four working threads die too; a new application instance must recover the job from the repository. In remote partitioning, handlers and worker deployments differ, yet per-partition `StepExecution` and `ExecutionContext` remain the foundation.

### 9.5. Key Reminders for Distributed Execution

The code above illustrates **local partitioning**, not a complete remote worker setup. Converting to remote partitioning requires:

- Manager using a version-matched remote `PartitionHandler`/builder.
- Workers exposing a `Step` bean matching the exact name dispatched by the manager.
- Messaging adapters transporting `StepExecutionRequest`s and outcomes.
- Consistent metadata repository access across nodes.
- Timeouts, broker ACK/retry/DLQ, correlation, serialization, and security.
- Guards preventing two workers from executing the same partition upon redelivery.

Never replace `TaskExecutor` with a queue and assume the application automatically gains safe distributed restarts.

## 10. Performing Restarts via JobOperator

Once an execution is confirmed **finished in a restartable status**, use `JobOperator`:

```java
import org.springframework.batch.core.launch.JobOperator;

// Retrieve ID from JobExplorer / JobRepository per runbook.
// Restart only after status and ownership are verified.
long previousJobExecutionId = 1234L;
long newJobExecutionId = jobOperator.restart(previousJobExecutionId);
```

The ID above is illustrative. Spring Batch uses the repository to look up the `JobInstance` and history; it does not rely on arbitrary request payloads to recover partitions. Restarts are rejected if the execution is still running, the instance already completed, the job is non-restartable, or metadata is inconsistent.

### 10.1. What Not to Do

```sql
-- ANTI-PATTERN: Never directly update status/version to "unlock" restart.
UPDATE BATCH_JOB_EXECUTION
SET STATUS = 'FAILED'
WHERE JOB_EXECUTION_ID = :id;

UPDATE BATCH_STEP_EXECUTION
SET STATUS = 'FAILED'
WHERE JOB_EXECUTION_ID = :id;
```

These SQL snippets **illustrate dangerous actions—never execute them**. Direct updates bypass `VERSION`/optimistic locking, corrupt checkpoints, or enable concurrent double-execution.

If operators genuinely must recover abandoned `STARTED` metadata after a process crash, follow a version-tested administrative recovery procedure: confirm zero live workers remain, safeguard target data, use appropriate repository/recovery APIs, and audit every change. **Never assume Spring Batch provides a magic command that safely “fixes any stuck state” across all architectures.**

### 10.2. Restart vs. startNextInstance

| Operation | Purpose | Risk if Misused |
| --- | --- | --- |
| `JobOperator.restart(executionId)` | Resumes prior **`JobInstance`** if eligible | Rejected if status is non-terminal |
| `JobLauncher.run(job, sameIdentifyingParams)` | Depending on repository rules, may trigger restart of same instance | Must pass exact identifying params; handle duplicate launches |
| `JobOperator.startNextInstance(jobName)` | Creates **next `JobInstance`** via incrementer | Does not resume checkpoints of failed instance |
| Adding random `run.id` | Mints a brand-new job identity if identifying | Can reprocess the entire dataset |

Document clearly in runbooks that **crash recovery** and **starting a new cycle run** are two distinct operations.

## 11. Remote Partitioning: Handling Worker Restarts and Late Replies

### 11.1. When a Worker Crashes While the Manager Lives

Typical remote partitioning sequence:

1. Manager creates worker `StepExecution`s and publishes `StepExecutionRequest`s.
2. Worker receives request, starts step, commits several chunks.
3. Worker process crashes; request goes un-ACKed or reply never arrives.
4. Manager waits on handler, times out, polls repository status, or enters error path—depending on implementation/config.
5. Replacement worker instance starts; broker may redeliver request.
6. Verify the old owner truly stopped, check execution status, and validate launch rules before the new worker runs.

**Never assume remote partitioning automatically restarts a failed partition upon broker redelivery.** Handlers, transport, metadata, and restart strategy determine what happens when a message redelivers. Some states require operator intervention or restarting the full `JobExecution`.

### 11.2. When the Manager Crashes While Remote Workers Continue

This scenario is trickier:

```text
T0: Manager dispatches 8 partitions
T1: Workers A and B are processing; worker C is already COMPLETED
T2: Manager process crashes
T3: Workers A and B may still commit and update repository
T4: Manager restarts
T5: Blindly re-dispatching => risk of 2 workers on the same partition
```

Before a restarted manager re-dispatches work, check **whether workers from the prior attempt are still running**, inspect repository outcomes, queued replies, and fencing/idempotency rules. **Restarting the manager does not mean earlier remote workers died.**

### 11.3. Never Treat Replies as the Sole Source of Truth

Remote worker replies can arrive late, vanish, or duplicate. `JobRepository` exposes execution metadata, yet metadata itself can be mid-flight. Cross-check:

- `JobExecutionId`, `StepExecutionId`, and partition name in requests/replies.
- `BatchStatus`, `ExitStatus`, `ExecutionContext`, and `LAST_UPDATED` in the repository.
- Broker deliveries/redeliveries/DLQs and queue age.
- Committed business data.
- Live processes/containers and ownership/fencing state.

The manager should declare completion only per the handler/aggregator contract and required business checks.

## 12. Remote Chunking: Worker Crashes After Writing Yet Before Replying

Remote chunking differs from partitioning in that the manager reads items and dispatches **chunk payloads**:

```mermaid
sequenceDiagram
    participant M as Manager reader + message writer
    participant B as Request broker
    participant W as Worker chunk processor
    participant D as Target DB
    participant R as Reply broker
    M->>B: ChunkRequest #42
    B->>W: deliver chunk #42
    W->>D: process + write chunk #42
    D-->>W: commit OK
    Note over W: Process crash
    W-xR: fails to send ChunkResponse #42
    M->>M: chunk #42 remains outstanding
    B->>W: may redeliver when new worker appears
    Note over W,D: Writer must handle replay safely
```

To recover cleanly:

1. Use a meaningful **chunk/request correlation ID** per protocol rather than transport delivery IDs.
2. Preserve correlation/sequence headers across adapters, brokers, and rolling deployments.
3. Guard business writers with idempotency keys or proper transactions/deduplication.
4. Set bounded timeouts, retries, and DLQs so poison chunks do not stall the pipeline forever.
5. Track outstanding chunks and final replies—do not equate them with remote partitioning's per-worker `StepExecution` count.
6. Test crashes at both points: **before business commit** and **after business commit yet before reply**.

**Never manually advance the manager's reader checkpoint to “fix” a lost reply.** Understand how your Spring Batch Integration version's builder/manager writer aggregates outcomes and persists state.

## 13. Heartbeats and Crash Recovery: Use Without Corrupting Metadata

Periodic heartbeats help detect vanished workers. However:

- `LAST_UPDATED` in `BATCH_STEP_EXECUTION` is **metadata update time**, not a fixed-interval heartbeat.
- Never run a heartbeat thread calling `JobRepository.update(stepExecution)` concurrently with the chunk thread updating **the same `StepExecution`**: you risk stale-version/optimistic lock conflicts.
- Route periodic liveness heartbeats to a separate channel/table when needed.
- Fresh heartbeats do not prove forward progress; track `COMMIT_COUNT`/business counters.
- Stale heartbeats do not prove worker death; they may reflect network, GC, or heartbeat-store issues.

### 13.1. Watchdogs Must Never Force FAILED by Timestamp Alone

```text
IF now - lastHeartbeat > 30s:
    mark SUSPECT
    inspect process / metadata / broker / transactions
    do NOT immediately relaunch same partition
```

When recovery is warranted, the supervisor must follow ownership protocols and Batch state. Strong automatic failover requires **fencing or target-side old-writer rejection**; detecting stale heartbeats alone is not enough.

### 13.2. Distinguishing I/O Timeouts from Process Crashes

| Setting | What It Solves | What It Does Not Solve |
| --- | --- | --- |
| HTTP connect/read timeout | Bounds wait time for a single I/O call | Worker JVM killed |
| JDBC query/lock timeout | Limits database blocking time | Lost reply after commit |
| `chunkSize` and retry limit | Bounds chunk scope and retry attempts | Exactly-once side effects |
| Heartbeat freshness deadline | Flags lost liveness signals | Proving process death |
| Broker ACK/redelivery | Governs transport delivery | Business idempotency |
| `JobOperator.stop` | Cooperative job stop request | Immediately killing an unresponsive JVM/thread |
| Process supervisor/Kubernetes | Restarts JVM/container | Resuming the right `JobInstance`/partition |

**Process restart** (service redeployed) and **Batch job restart** (launching the next `JobExecution` of the same `JobInstance`) are **two independent actions**. An orchestrator bringing a pod back to `Running` does not guarantee the job resumed from its checkpoint.

## 14. Inspecting Post-Crash State via JobRepository

### 14.1. Querying a Single JobExecution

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
ORDER BY STEP_EXECUTION_ID;
```

Under partitioning, both manager and worker steps appear; workers typically have names like `invoiceWorker:partition0`. Never add the manager's aggregated `READ_COUNT` to all workers' read counts, or you will **double-count**.

### 14.2. Querying Across Multiple Attempts of the Same JobInstance

```sql
SELECT
    je.JOB_EXECUTION_ID,
    je.STATUS AS job_status,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS AS step_status,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
    ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_INSTANCE_ID = ?
ORDER BY je.JOB_EXECUTION_ID, se.STEP_EXECUTION_ID;
```

Never sum historical `WRITE_COUNT` values to infer unique business records: a partition may have partially written, rolled back, retried, or re-run after failures.

### 14.3. Inspecting Checkpoint Context During Investigation

```sql
SELECT
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    sec.SHORT_CONTEXT,
    sec.SERIALIZED_CONTEXT
FROM BATCH_STEP_EXECUTION se
JOIN BATCH_STEP_EXECUTION_CONTEXT sec
  ON sec.STEP_EXECUTION_ID = se.STEP_EXECUTION_ID
WHERE se.JOB_EXECUTION_ID = ?
ORDER BY se.STEP_EXECUTION_ID;
```

Context serialization is managed by your repository version. Never assume it is trivially editable JSON, and **never edit checkpoints via manual SQL**. For structured inspection, prefer `JobExplorer`/`JobRepository` APIs.

### 14.4. External Metrics to Cross-Check Beyond the Repository

| Source | Metrics | Questions Answered |
| --- | --- | --- |
| JVM/container | Restarts, exit codes, OOMKilled, process start time | Did the process truly crash or merely lag on the network? |
| JobRepository | Status, read/write/commit/rollback counts, context | How far were chunks/steps recorded? |
| Broker | Queue age, unacked, redeliveries, DLQ, reply backlog | Were requests/replies lost or redelivered? |
| Source DB | Snapshot/watermark, business key counts | Are inputs still immutable? |
| Target DB | Unique key counts, checksums, commit/lock metrics | What landed, and are there duplicates or gaps? |
| Heartbeat/lease | Owner, generation, lastSeen | Could an old worker still hold authority? |
| Tracing/logs | Request ID, partition key, `JobExecutionId` | Correlate events before and after crash |

If metrics show OOM crashes, investigate **heap, chunk size, payload size, GC, and worker concurrency**, rather than simply increasing retries.

## 15. Factors That Break Recovery Even with saveState(true)

| Misconception | Reality to Remember | Fix |
| --- | --- | --- |
| “Once the process comes back up, the job resumes automatically.” | JVM and Batch execution have separate lifecycles | Wire orchestrator to repository/restart flows |
| “`STARTED` means the worker is still alive.” | Could be leftover metadata after a crash | Verify process and transactions |
| “Stale heartbeat means re-dispatch immediately.” | Old worker may still be writing | Ownership/fencing/reconciliation |
| “Lost reply means the worker never committed.” | Commit may have occurred before reply | Idempotency and target DB verification |
| “`saveState(true)` guarantees exactly-once.” | Checkpoints don't cover non-TX side effects | Unique keys, outbox, reconciliation |
| “Changing `gridSize` on restart is harmless.” | Partition name/ID mappings may shift | Keep partition plan fixed |
| “Adding `run.id` recovers the failed job.” | Can create a brand-new `JobInstance` | Restart the same `JobInstance` |
| “You can just fix `STATUS` with SQL.” | Breaks optimistic locking and lifecycle | Use tested recovery APIs/procedures |
| “Exception handlers run after `SIGKILL`.” | Process never gets to call `afterStep` | Rely on durable metadata and external supervisors |
| “At-least-once broker means exactly-once DB.” | Delivery semantics differ from business effects | Idempotent writers/dedup |
| “Manager crash stops remote workers.” | Worker JVMs may keep running | Check remote ownership before restart |
| “Every partition must re-run after a crash.” | `COMPLETED` partitions are skipped on restart | Trust valid metadata and verify contexts |
| “Adding workers fixes every crash.” | Can worsen contention, OOMs, and API rate limits | Measure resource limits |

## 16. Designing Fault-Injection Tests Before Production

Restartability **must be proven**, not inferred from API docs. A typical test matrix:

| Experiment | Crash Timing | What Must Be Verified |
| --- | --- | --- |
| A | Before worker starts step | Request still delivers/recovers cleanly |
| B | Mid-`read/process` before writer | Zero missing data; checkpoint reverts to valid mark |
| C | Inside `ItemWriter.write` before commit | JDBC transaction rolls back; replay is safe |
| D | During or right at commit | Never guess blindly; reconcile transaction and checkpoint |
| E | After commit, before ACK/reply | Redelivery creates zero business duplicates |
| F | Worker crashes while manager stays alive | Manager/handler doesn't hang unboundedly; runbook applies |
| G | Manager crashes while remote workers live | Partition is not double-assigned to a new owner |
| H | Broker disconnect / duplicate messages | Correlation/dedup handles duplicates properly |
| I | Heartbeats drop while process keeps writing | No zombie writer corruption |
| J | Job has `COMPLETED` partitions plus one `FAILED` | Restart preserves completed work per policy |
| K | Source data mutates between restarts | System detects mutation or pins a snapshot |
| L | Process crash-loops on OOM or poison item | Bounded retry budget, alerting, and investigation halt |

### 16.1. Success Criteria Go Beyond COMPLETED

A recovery test should assert:

- **Job/step status:** terminal `COMPLETED` or clearly surfaced failure.
- **Coverage:** every business key in the input period is processed per policy.
- **Zero duplicate effects:** no unintended duplicate writes or contract-violating duplicate API calls.
- **Partition identity:** no two workers act as active owners of the same partition where prohibited.
- **Checkpoints:** reader/writer resume cleanly from committed state.
- **Observability:** metrics/logs/replies explain the crash cause and timing.
- **Bounded recovery:** no infinite retry loops; clear escalation path.

`JobRepository` may aggregate worker counts onto the manager: when reconciling, never sum manager counts with worker counts or sum all historical attempts to calculate unique business keys.

## 17. Practice Lab: Recovering a Worker After a Crash

**Scenario:** A job imports 2.4 million invoices across three worker JVMs using remote partitioning. The manager creates 12 partitions; each worker runs chunk size 200, writes to PostgreSQL, and calls a risk-lookup API (`GET`). The broker redelivers un-ACKed requests. The system must restart after crashes without duplicating business keys.

Steps:

1. Build a partitioner dividing data into 12 disjoint ID ranges; keep partition names and `fromId/toId` fixed for the `JobInstance`.
2. Equip workers with `@StepScope` readers, `ItemStream` checkpoints, and `UPSERT` or business-key idempotent writers. Explain why a read-only `GET` differs from a mutating `POST`.
3. Configure broker request/reply, worker concurrency, consumer ACK/redelivery/DLQ, and logging of `JobExecutionId`, `StepExecutionId`, and partition keys.
4. Run the job until several partitions commit multiple chunks. Kill **one worker JVM** mid-chunk without stopping the manager.
5. Inspect `BATCH_STEP_EXECUTION`, heartbeats, broker unacked messages, and target data. Separate leftover `STARTED` partitions from recorded `FAILED` ones.
6. Restart the worker process **without altering `JobParameters`**. Verify whether broker redelivery/handler resumes the request or configured job recovery is needed.
7. Trigger a crash after DB commit yet before reply. Verify replay creates no duplicate business keys or wrong values.
8. Crash the **manager** while other workers are still running. Document how to verify old owners before restarting the manager and re-dispatching work.
9. Keep the source snapshot unchanged, finish recovery, and run reconciliation queries comparing business keys and monetary totals.
10. Mutate source data between two attempts to demonstrate why position-based checkpoints fail without a snapshot/watermark.
11. Scale concurrency from 3 to 12 and measure pending DB connections, transaction latency, OOM/GC, time-to-recovery, and duplicate errors.
12. Write an operational runbook covering old-process verification, metadata recovery, restart, and escalation decisions.

### Self-Check Questions

1. How do process restarts differ from `JobOperator.restart`?
2. Why can a killed JVM leave `StepExecution.STARTED` in the repository?
3. In remote partitioning, why doesn't a manager crash automatically stop remote workers?
4. Why does `ItemStream.update` before commit still aid checkpoint recovery?
5. If the business DB commits yet the repository fails to save the checkpoint due to separate transactions, what happens?
6. When a worker writes to the DB and the broker redelivers the request, what prevents duplicate side effects?
7. Why is a stale heartbeat insufficient to reassign a partition to another worker?
8. What distinct roles do `JobInstance`, `JobExecution`, and `StepExecution` play during restart?
9. Why shouldn't you edit `VERSION`/`STATUS` via SQL to “unstick” a job?
10. Why is a remote chunking `ChunkRequest` not equivalent to a worker `StepExecution`?
11. If the source datasource mutates while a job is failed, how do you keep checkpoints reliable?
12. Which metrics distinguish worker crashes caused by OOM, DB locks, or network failures?

## 18. Official References

- [Spring Batch 5.2 — Job Restart](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html).
- [Spring Batch 5.2 — Configuring a Step / Restart](https://docs.spring.io/spring-batch/reference/5.2/step/chunk-oriented-processing/restart.html).
- [Spring Batch 5.2 — ItemStream](https://docs.spring.io/spring-batch/reference/5.2/readers-and-writers/item-stream.html).
- [Spring Batch 5.2 — JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html).
- [Spring Batch 5.2 — Batch Meta-Data Schema](https://docs.spring.io/spring-batch/reference/5.2/schema-appendix.html).
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html).
- [Spring Batch 5.2 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/externalizing-execution.html).
- [Spring Batch — JobOperator API](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/launch/JobOperator.html).

**Remember:** Worker restart after a process crash requires coordination across the **process supervisor**, **JobRepository**, **transactions/checkpoints**, **messaging ACK/replies**, and **idempotency/ownership**. A dead worker JVM does not mean the manager recorded `FAILED`, and a disconnected manager does not mean remote workers stopped. Preserve `JobInstance`/partition identity, verify commits and checkpoints, recover metadata via safe procedures, and restart the same work unit—reconciling actual target data before declaring success.

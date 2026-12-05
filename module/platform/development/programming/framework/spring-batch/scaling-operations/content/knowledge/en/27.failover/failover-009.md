# Checkpointing Before Node Loss in Spring Batch

## Learning Objectives

After this lesson, you will be able to:

- Explain the **last durable checkpoint** as the recovery point after a JVM, container, host, or worker node disappears—without confusing it with predicting the exact failure instant.
- Distinguish `JobExecutionContext`, `StepExecutionContext`, `ItemStream` state, `JobRepository` metadata, and committed outcomes in the business database.
- Describe a chunk's lifecycle, when checkpoints update, and the risks when a worker crashes **before or after a business commit**, or before the manager receives a reply.
- Design input snapshots, partition mappings, readers, and writers so a new worker resumes **without skipping or duplicating business effects**.
- Understand how failover differs across single-process, local partitioning, **remote partitioning**, and **remote chunking**.
- Use Java 17, Spring Batch 5.x, and PostgreSQL to build examples of a `@StepScope` reader, `ItemStream` checkpointing, idempotent writer, and manager/worker partitioning.
- Define controlled shutdown steps, node-loss detection, preventing old workers from writing (**fencing**), restarts, and progress observability.
- Evaluate trade-offs among chunk size, checkpoint freshness, transaction cost, connection pools, RTO/RPO, and throughput through controlled fault testing.

## 1. Problem: Nodes Do Not Announce When They Will Die

In the **SPRING_BATCH_SCALING_OPERATIONS** module, a job importing 12 million records is split across six worker JVMs. One worker is nearly done with its partition when the host resets or the container receives `SIGKILL`. Records sitting in the worker's buffers and variables on its heap vanish instantaneously.

The question is not "how do we call save checkpoint **right before** the node dies?" but rather:

> **Which checkpoint was durably persisted before the crash, and is it sufficient to resume on another node?**

If the last valid checkpoint corresponds to chunk 120, and the worker had begun chunk 121 without committing, the new worker must re-read the **unconfirmed portion** starting from checkpoint 120.

If the worker already committed business output for chunk 121 while updating `JobRepository` metadata failed, that slice may be re-executed. Therefore **checkpoints + transactions + idempotency** form a single unified design; merely "saving read position" is insufficient.

~~~mermaid
flowchart LR
    A["Immutable snapshot"] --> B["Worker A"]
    B --> C["Chunk transaction"]
    C --> D["Business output"]
    C --> E["Durable checkpoint in JobRepository"]
    B -. "Node crash" .-> F["RAM state lost"]
    E --> G["Recovery coordinator"]
    G --> H["Worker B"]
    H --> A
    H --> D
~~~

### Three Key Takeaways

1. **Never rely on a pre-crash callback.** Power loss, OOM kills, kernel panics, or network partitions can happen without `@PreDestroy`, shutdown hooks, or `StepExecutionListener.afterStep` running.
2. **Only durably committed state is trustworthy.** Logged reader counts or in-memory counters are not checkpoints.
3. **Spring Batch supports restarts via metadata**, yet cluster-wide worker/job failover does not happen automatically in every setup. You need a coordinator, old-owner identification, and a matching recovery workflow.

## 2. Terminology: Checkpoint, Progress, Restart, Failover

| Term | Practical Definition | Not Equivalent To |
| --- | --- | --- |
| **Progress in memory** | How far the reader has read in the current JVM | Committed data or durable checkpoint |
| **Checkpoint** | Persisted state sufficient to reopen a reader and resume | Proof of exactly-once for all side effects |
| **Chunk commit** | A chunk's transaction completes per configured transaction manager | Broker reply or manager observation |
| **`StepExecutionContext`** | State map for a `StepExecution`, holding reader position and partition inputs | Shared-memory map across all workers |
| **`JobExecutionContext`** | `JobExecution`-level state, typically persisted at step boundaries | Per-item/per-chunk worker checkpoint |
| **Restart** | Resuming a stopped/failed `JobInstance` using valid metadata | Creating a new job instance via a different `run.id` |
| **Failover** | Recovering work when the node/process owning it stops serving | Guaranteeing automatic success under every config |
| **Replay** | Re-executing a unit of work because commit status is uncertain | Always an error, or necessarily creating double results |
| **RTO** | Target time to restore processing capability | Interval between two checkpoints |
| **RPO** | Amount of processed work/state at risk of rework or loss under recovery contract | Exact count of guaranteed lost business records |

In ETL with immutable inputs and idempotent writers, a chunk may be re-read/re-written while final outputs stay accurate. **Define RPO and RTO around business outcomes**, not solely around how many items a reader scanned.

## 3. Chunk Lifecycle: Where Do Checkpoints Actually Occur?

Spring Batch runs chunk-oriented steps in cycles of read, process, write, and commit. For Step-managed `ItemStream`s, the framework drives `open(ExecutionContext)`, `update(ExecutionContext)`, and `close()` lifecycles to maintain restart state.

A simplified flow:

~~~mermaid
sequenceDiagram
    participant R as ItemReader/ItemStream
    participant P as ItemProcessor
    participant W as ItemWriter
    participant T as Chunk Transaction
    participant J as JobRepository
    T->>R: read item(s)
    R-->>P: items
    P-->>W: transformed items
    W->>T: write chunk
    T->>R: update(ExecutionContext)
    T->>J: persist StepExecution / context
    T->>T: Commit
    Note over T,J: Atomicity depends on datasource/transaction config
~~~

This diagram shows **logical intent**, not the exact API call sequence of every Spring Batch implementation. `ItemStream.update` executes as part of preparing checkpoint persistence at chunk boundaries; whether business data and metadata commit inside **the exact same physical transaction** depends on your repository, datasources, and transaction managers.

### Distinguish the Two Context Types

- **`StepExecutionContext`**: worker step state (e.g., input range, reader index, last committed key), typically persisted at chunk commit points per framework lifecycle.
- **`JobExecutionContext`**: shared `JobExecution`-level state (e.g., snapshot manifest/version or orchestration watermarks). It is typically updated between steps and **should not replace** per-chunk worker checkpoints.

Do not build a design where "the manager updates `JobExecutionContext` after every message" in place of `StepExecutionContext` without an explicit persistence and concurrency protocol.

### What Must a Valid Checkpoint Contain?

For a range-based reader:

~~~text
snapshotId: orders-snap-20261125
partitionName: partition0002
startInclusive: 4000001
endExclusive: 6000001
reader position: checkpoint managed by ItemStream
~~~

`snapshotId` and boundaries ensure the new worker opens **the right dataset and slice**, while reader position resumes **inside that slice**. An offset alone is useless if input ordering shifted or the snapshot disappeared.

## 4. Four Crash Points and Their Consequences

Distinguish crash timing relative to transactions and metadata. Never infer from an "item processed" log line that outputs actually committed.

| Node Loss Point | Business Effect | Metadata Checkpoint | Risk & Recovery Direction |
| --- | --- | --- | --- |
| **A. Before reader finishes chunk** | Current chunk normally uncommitted | Only prior checkpoint exists | Re-read from valid checkpoint |
| **B. After calling writer, before commit** | Likely uncommitted; rolls back if sharing DB TX | Chunk must not be treated as checkpointed | Replay chunk; verify external non-DB side effects |
| **C. Business DB committed, checkpoint unpersisted** | Data may already exist at target | Metadata still lags | Replay can occur; writer must be idempotent |
| **D. Checkpoint committed, reply/ACK to manager lost** | Output and metadata may already be complete | Durable state exists | Never equate timeout with uncommitted; check repo & outputs |

Example of Crash Type C:

~~~mermaid
sequenceDiagram
    participant WA as Worker A
    participant B as Business DB
    participant J as JobRepository
    participant RC as Recovery
    participant WB as Worker B
    WA->>B: Write chunk 121
    B-->>WA: COMMIT succeeded
    Note over WA,J: Node lost before metadata checkpoint
    RC->>J: Read last durable checkpoint
    J-->>RC: Chunk 120
    RC->>WB: Assign unconfirmed work
    WB->>B: Attempt write chunk 121
    B-->>WB: UPSERT / dedup keeps business result accurate
~~~

**Transaction boundary note:** when metadata and business data share **a properly configured single DB transaction**, gap C can be eliminated for writes inside that transaction. Across two DBs, two transaction managers, a broker, HTTP APIs, or email, never assume cross-system atomicity. Always prove boundaries with real config and fault injection.

## 5. Which Architecture Is Failing Over?

A dead node means different things across scaling models.

| Model | Where State / Reader Lives | When a Node Dies | Recovery Elements to Preserve |
| --- | --- | --- | --- |
| **Single-process multi-threaded step** | One `StepExecution`; threads may share components | JVM death halts entire step | Thread safety, shared reader checkpointing, and restart |
| **Parallel steps** | Each step has its `StepExecution` | Local JVM death hits all running steps | Per-step state and flow dependencies |
| **Local partitioning** | Separate worker `StepExecution`s in same JVM | JVM death stops all local workers | Per-partition contexts/checkpoints, manifest |
| **Remote partitioning** | Worker JVM reads its own slice | One worker dies; peers can continue | Shared `JobRepository`, snapshot, `StepExecution` ID, ownership |
| **Remote chunking** | Manager typically owns reader; workers process chunks | Worker lost while chunks sit in-flight | Manager reader checkpoint, request/reply correlation, delivery & dedup |

### Remote Partitioning Does Not Mean Automatic Failover

In typical Spring Batch Integration deployments, the manager creates worker `StepExecution`s and sends requests over middleware; workers read metadata from the shared `JobRepository` and execute the step. If a worker dies:

- The manager may time out or miss replies.
- `StepExecution` may remain `STARTED` in metadata because the dead process never wrote `FAILED`.
- Detecting which worker died, retrying/re-dispatching, or restarting the job depends on **coordinator/protocol/configuration**.
- A new worker may resume only once the risk of the old owner still running is resolved.
- Never delete `BATCH_*` metadata just to "hand off work" to another worker.

### Remote Chunking Requires Thinking About the Broker Too

The manager usually reads items and dispatches chunk requests; workers do not hold per-partition reader checkpoints as in partitioning. If a worker writes a chunk and loses its reply, the manager hits an **ambiguous** state requiring a safe correlation/retry protocol. Redelivered messages can cause duplicate side effects unless writers are idempotent.

## 6. Components That Must Remain Durable Outside the JVM

~~~mermaid
flowchart TD
    A["Manager / Worker JVMs: ephemeral"] --> B["Shared JDBC JobRepository"]
    A --> C["Immutable input snapshot / manifest"]
    A --> D["Business DB / durable outbox"]
    A --> E["Middleware / request-reply if distributed"]
    B --> R["Recovery workflow"]
    C --> R
    D --> R
    E --> R
    R --> N["New worker on another node"]
~~~

**Infrastructure invariants:**

1. **`JobRepository` uses durable, cluster-safe persistence.** Never use an in-memory repository as the source of truth for multi-node failover.
2. **All processes share compatible metadata:** JDBC schema, serializers, table prefixes, framework versions, DB privileges, and timeouts.
3. **Inputs live independently of nodes:** DB snapshots, versioned object storage, or durable manifests—never ephemeral local paths visible to only one pod.
4. **Partition names and input bounds preserve meaning** across restarts of the same `JobInstance`.
5. **Writers enforce business keys/idempotency** across attempts and workers.
6. **Access policies never rely on secrets stuffed into messages;** replacement workers authenticate with proper runtime identities.
7. **Broker retries, DLQs, and replies** follow explicit protocol—never assume "empty queue" means all chunks committed.
8. **Backups and restores stay semantically aligned** across metadata, input snapshots, and written outputs; restoring a repo to an older point can trigger replays requiring reconciliation.

Never store connections, cursor objects, Spring beans, HTTP clients, or tokens inside `ExecutionContext`. Store only small, stable serializable values and `ItemStream`-managed state.

## 7. PostgreSQL Example: Snapshots and Manifests for Clean Worker Handoff

A mutating live source prevents cursor checkpoints from identifying prior positions reliably. Hence, use an immutable snapshot.

~~~sql
CREATE TABLE batch_input_snapshot (
    snapshot_id VARCHAR(100) PRIMARY KEY,
    state VARCHAR(20) NOT NULL
        CHECK (state IN ('BUILDING', 'READY', 'EXPIRED')),
    expected_count BIGINT NOT NULL CHECK (expected_count >= 0)
);

CREATE TABLE batch_input_order (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_input_snapshot(snapshot_id),
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);

CREATE TABLE batch_partition_manifest (
    snapshot_id VARCHAR(100) NOT NULL
        REFERENCES batch_input_snapshot(snapshot_id),
    partition_name VARCHAR(100) NOT NULL,
    start_inclusive BIGINT NOT NULL,
    end_exclusive BIGINT NOT NULL,
    expected_count BIGINT NOT NULL,
    PRIMARY KEY (snapshot_id, partition_name),
    CHECK (start_inclusive < end_exclusive)
);

CREATE TABLE batch_order_result (
    snapshot_id VARCHAR(100) NOT NULL,
    order_id BIGINT NOT NULL,
    source_version BIGINT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (snapshot_id, order_id)
);
~~~

Snapshot tables must follow a strict consistency contract: data and partition manifests are captured, validated completely, and only then transitioned to `state='READY'`. If copying spans multiple transactions or external sources, use staged publishing/versioning so workers never see partial snapshots.

### Illustrative Partitioning

~~~text
snapshotId = orders-snap-20261125
partition0000 = [1,       2000001)
partition0001 = [2000001, 4000001)
partition0002 = [4000001, 6000001)
partition0003 = [6000001, 8000001)
~~~

Use `[startInclusive, endExclusive)` so adjacent boundaries never overlap. **Sparse IDs** do not hurt correctness, though they can cause skew; compute `expected_count` from actual rows, not ID range width.

### Never Recompute `MAX(id)` on Retry

If a replacement node runs `SELECT MAX(order_id) FROM live_order`, the input domain shifts. Prior reader checkpoints get reinterpreted over a changed dataset, dropping or duplicating rows. Job restarts must preserve **the exact `snapshotId` and manifest** rather than rebuilding a partition plan from live tables.

## 8. Java 17: `@StepScope` Reader Resuming from `StepExecutionContext`

Use `JdbcCursorItemReader` managed by Spring Batch as an `ItemStream`; it persists restart state when `saveState(true)` is enabled and the Step drives `open`/`update`/`close` properly.

~~~java
import javax.sql.DataSource;

import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

record SnapshotOrder(
        String snapshotId,
        long orderId,
        long sourceVersion,
        String payload) {}

@Configuration
public class CheckpointReaderConfiguration {

    @Bean("snapshotOrderReader")
    @StepScope
    JdbcCursorItemReader<SnapshotOrder> snapshotOrderReader(
            DataSource inputDataSource,
            @Value("#{stepExecutionContext['snapshotId']}")
                String snapshotId,
            @Value("#{stepExecutionContext['startInclusive']}")
                Long startInclusive,
            @Value("#{stepExecutionContext['endExclusive']}")
                Long endExclusive) {

        if (snapshotId == null || snapshotId.isBlank()
                || startInclusive == null || endExclusive == null
                || startInclusive >= endExclusive) {
            throw new IllegalArgumentException(
                    "Invalid worker checkpoint / partition context");
        }

        return new JdbcCursorItemReaderBuilder<SnapshotOrder>()
                .name("snapshotOrderReader")
                .dataSource(inputDataSource)
                .sql("""
                    SELECT order_id, source_version, payload
                    FROM batch_input_order
                    WHERE snapshot_id = ?
                      AND order_id >= ?
                      AND order_id < ?
                    ORDER BY order_id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setString(1, snapshotId);
                    ps.setLong(2, startInclusive);
                    ps.setLong(3, endExclusive);
                })
                .rowMapper((rs, rowNum) -> new SnapshotOrder(
                    snapshotId,
                    rs.getLong("order_id"),
                    rs.getLong("source_version"),
                    rs.getString("payload")))
                .fetchSize(500)
                .saveState(true)
                .build();
    }
}
~~~

### Why Is This Reader Restartable?

- `snapshotId` is fixed, so inputs never change across nodes.
- Each `StepExecution`/partition gets its own reader instance via `@StepScope`.
- `ORDER BY order_id` is unique within the snapshot via primary key `(snapshot_id, order_id)`.
- Context bounds match the slice, and `ItemStream` persists progress at framework-managed chunk boundaries.
- Any new node has compatible `DataSource`, driver, and read privileges without relying on the old node's in-RAM cursor.

**Limitation:** `@StepScope` does not make a reader **shared concurrently inside the same `StepExecution`** thread-safe. For multi-threaded steps, use a different design—or pick partitioning so each worker step owns isolated state.

### Read-Count Checkpoints Are Not Business Keys

With snapshotted inputs and deterministic ordering, read-count recovery works reliably. If the source mutates or SQL `ORDER BY` is non-deterministic, the same read count points to different items. When using keyset checkpoints for fast restarts, store **the last committed key**, never "the last read key" before transaction commit. Never disable `saveState` just to shave metadata I/O when jobs require resumability.

## 9. Idempotent Writers Protect the Gap Between Commit and Checkpoint

If a chunk writes outputs yet fails to persist its checkpoint, a new worker will attempt to write it again. With immutable snapshot data, final rows can be protected by unique business keys.

PostgreSQL example:

~~~java
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;

@Configuration
public class CheckpointWriterConfiguration {

    @Bean("orderResultWriter")
    ItemWriter<SnapshotOrder> orderResultWriter(JdbcTemplate jdbc) {
        return chunk -> {
            for (SnapshotOrder row : chunk) {
                jdbc.update("""
                    INSERT INTO batch_order_result(
                        snapshot_id, order_id, source_version, payload
                    )
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (snapshot_id, order_id) DO UPDATE
                    SET source_version = EXCLUDED.source_version,
                        payload = EXCLUDED.payload
                    WHERE (
                        batch_order_result.source_version,
                        batch_order_result.payload
                    ) IS DISTINCT FROM (
                        EXCLUDED.source_version,
                        EXCLUDED.payload
                    )
                    """,
                    row.snapshotId(), row.orderId(),
                    row.sourceVersion(), row.payload());
            }
        };
    }
}
~~~

Here, replaying **the same snapshot item** leaves **the exact same row state**. Yet DB-row idempotency alone cannot protect:

- `UPDATE balance = balance + delta` if rerun.
- Emails or SMS messages sent twice.
- Payment APIs that processed the first request while the response was lost.
- Events published twice to Kafka/RabbitMQ.
- Audit triggers that append a row on every write.

Those cases require **business operation keys**, unique ledgers, transactional outboxes/inboxes, or idempotency-capable endpoints, plus independent side-effect reconciliation. **A checkpoint is not an exactly-once guarantee.**

## 10. Java: Manager/Worker with Fixed Partitions and Bounded Pools

A `Partitioner` should load partition names/ranges from a `READY` manifest and produce compact `ExecutionContext`s per worker:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

record Range(long startInclusive, long endExclusive) {}

public final class StablePartitioner implements Partitioner {

    private final String snapshotId;
    private final Map<String, Range> manifestRanges;

    public StablePartitioner(
            String snapshotId,
            Map<String, Range> manifestRanges) {
        this.snapshotId = snapshotId;
        this.manifestRanges = Map.copyOf(manifestRanges);
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0 || snapshotId == null
                || snapshotId.isBlank() || manifestRanges.isEmpty()) {
            throw new IllegalArgumentException(
                    "Invalid immutable partition manifest");
        }

        Map<String, ExecutionContext> result =
                new LinkedHashMap<>();

        // Manifest already queried from READY table and validated beforehand.
        manifestRanges.entrySet().stream()
                .sorted(Map.Entry.comparingByKey())
                .forEach(e -> {
                    Range range = e.getValue();
                    if (range.startInclusive() >= range.endExclusive()) {
                        throw new IllegalArgumentException(
                                "Empty or reversed range");
                    }

                    ExecutionContext context = new ExecutionContext();
                    context.putString("snapshotId", snapshotId);
                    context.putLong("startInclusive", range.startInclusive());
                    context.putLong("endExclusive", range.endExclusive());
                    result.put(e.getKey(), context);
                });

        return result;
    }
}
~~~

This example uses a manifest **already loaded and validated**; it omits gap/overlap checks and snapshot boundary validation. In production, rows from `batch_partition_manifest` must have deterministic names, full coverage/disjointness, no edits once `READY`, and unchanged identity across restarts. `gridSize` is merely a partitioning/concurrency hint—never use it to **regenerate** mappings during failover.

Spring Batch 5.x local partitioning wiring:

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class CheckpointJobConfiguration {

    @Bean("checkpointWorker")
    Step checkpointWorker(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("snapshotOrderReader")
                JdbcCursorItemReader<SnapshotOrder> reader,
            @Qualifier("orderResultWriter")
                ItemWriter<SnapshotOrder> writer) {

        return new StepBuilder("checkpointWorker", repository)
                .<SnapshotOrder, SnapshotOrder>chunk(
                        200, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean("checkpointExecutor")
    ThreadPoolTaskExecutor checkpointExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("checkpoint-");
        executor.initialize();
        return executor;
    }

    @Bean("checkpointManager")
    Step checkpointManager(
            JobRepository repository,
            @Qualifier("checkpointWorker") Step worker,
            @Qualifier("snapshotPartitioner") Partitioner partitioner,
            @Qualifier("checkpointExecutor") TaskExecutor executor) {

        return new StepBuilder("checkpointManager", repository)
                .partitioner("checkpointWorker", partitioner)
                .step(worker)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean("checkpointJob")
    Job checkpointJob(
            JobRepository repository,
            @Qualifier("checkpointManager") Step manager) {

        return new JobBuilder("checkpointJob", repository)
                .start(manager)
                .build();
    }
}
~~~

Assumes `snapshotPartitioner` is supplied via `StablePartitioner` over a finalized manifest, with `DataSource`, `JobRepository`, `PlatformTransactionManager`, and `JdbcTemplate` configured by the app. `snapshotId` should be an **identifying `JobParameter`**. This snippet **illustrates local partitioning**, not the handlers and messaging protocols of remote partitioning.

If source, output, and repository use separate datasources or transaction managers, verify transaction boundaries and writer idempotency before production.

## 11. Node Loss Does Not Automatically Transition `JobExecution` to `FAILED`

During an abrupt outage, a process can die before Spring Batch writes terminal status. `JobExecution` or worker `StepExecution` in the repository may stay `STARTED` even with zero live processes.

Safe recovery steps:

1. **Confirm true node loss:** via orchestration/heartbeats, not a single request timeout.
2. **Prevent old owner from continuing to write:** Kubernetes pod termination, leases/locks/fencing, or isolation procedures.
3. **Inspect `JobRepository` and business outputs:** never assume unreported chunks are uncommitted.
4. **Move the execution to a restartable state using supported operational/framework tools**, never ad-hoc `BATCH_*` table edits or forced double runs.
5. **Relaunch with exact identifying parameters**, targeting the identical snapshot/manifest.
6. **Reconcile post-recovery:** `COMPLETED` status never replaces reconciling outputs by business key.

APIs like `JobExplorer` and `JobOperator` inspect and control executions per Spring Batch version; there is no single universal "fail over all running workers" call across all Spring Batch deployments.

### Never Swap `run.id` Just to Bypass `STARTED` Errors

Minting a new `run.id` creates a **different `JobInstance`** and runs from the beginning rather than resuming old checkpoints. That can cause writers to replay all outputs or repeat side effects. Create a new run only when full reprocessing is a planned business decision backed by idempotency.

### Watch Out for Orphan `STARTED` States

A `JobExecution` stuck in `STARTED` post-crash blocks standard API restarts until the incident is verified and handled properly. Recovery must rely on proof that the old process exited, ownership is gone, and a tested runbook is followed. Never instruct DBAs to blindly run SQL flipping `STATUS='FAILED'` without checking versions, locks, and checkpoints.

## 12. Handing Off Work from Worker A to Worker B

In remote partitioning, Worker B must reconstruct readers, processors, and writers purely from **data outside Node A**: metadata, immutable snapshots, manifests, dependency configs, and runtime credentials.

~~~mermaid
sequenceDiagram
    participant M as Manager / Orchestrator
    participant J as Shared JobRepository
    participant A as Worker A
    participant S as Immutable Snapshot
    participant D as Business DB
    participant B as Worker B
    M->>J: Create worker StepExecution / context
    M->>A: Dispatch partition P2
    A->>S: Read snapshot at checkpoint
    A->>D: Commit chunk
    A->>J: Persist checkpoint
    Note over A,M: Node A disconnects or crashes
    M->>M: Verify failure, isolate old owner
    M->>J: Check state and restartability
    J-->>M: Last durable checkpoint
    M->>B: Redispatch/restart via valid protocol
    B->>S: Reopen exact snapshot/range
    B->>D: Safe replay via business key
    B->>J: Persist new progress
    B-->>M: Report outcome
~~~

This diagram shows a **system-level recovery workflow**, not a guarantee that every default `PartitionHandler` performs all steps automatically.

Before reassigning work, prove:

1. Worker A truly stopped or is **fenced** from writing stale outputs.
2. `JobInstance`, identifying `JobParameters`, `snapshotId`, and partition bounds remain unchanged.
3. `JobRepository` holds metadata/checkpoints readable from another node.
4. Worker B has compatible framework, serializer, schema, and source/target permissions.
5. Writers are idempotent when business outputs committed without replies or metadata updates.
6. Pending requests/replies and DLQs follow an explicit protocol—never purged blindly.

Missing condition (1) lets the manager run the same partition on two nodes simultaneously. Missing (2) or (3) risks reinterpreting old checkpoints over mismatched data.

## 13. Remote Partitioning: Checkpoints Belong to Worker `StepExecution`s

In remote partitioning, the manager coordinates partitions; workers own readers, processors, and writers for their slices. Each worker `StepExecution` persists its own context.

~~~text
JobInstance: import-orders(snapshotId=orders-snap-20261125)

workerStep:partition0000
  status: COMPLETED
  context: snapshotId, range, and reader checkpoint

workerStep:partition0001
  status: FAILED / orphan STARTED
  context: snapshotId, range, and last durable reader checkpoint

workerStep:partition0002
  status: COMPLETED
  context: snapshotId, range, and reader checkpoint
~~~

**Never recompute `MAX(order_id)` or pick a fresh snapshot on Worker B.** On restart, `partition0001` must keep the exact same domain as the prior attempt. Changing `gridSize` and generating new partition mappings under **the same names** misaligns reader offsets or overlaps sibling partitions.

### Partition Count Differs from Pod Count

A 64-partition manifest can be processed by 4, 8, or 16 worker JVMs depending on your scheduler/handler. Changing **concurrency** never requires changing the 64 partition names/ranges of a `JobInstance` being restarted.

### When the Manager Dies Instead of a Worker

Workers can continue and commit even after the manager disconnects. Replies may be lost or sit in the broker until the manager returns. The replacement manager must inspect repository, broker, and output states—**never assuming every partition missing a reply never ran**.

## 14. Remote Chunking: Reader Checkpoints Live on the Manager

In remote chunking, the manager typically owns `ItemReader` and sends chunks over middleware; workers run processors/writers. Never look for a "chunk reader offset" inside a remote worker's `StepExecutionContext` if the protocol doesn't place it there.

| Component | Typical Location | Consequence on Node Loss |
| --- | --- | --- |
| Reader position | Manager step + `ItemStream` | Manager restart must restore input position |
| Chunk request | Broker / in-flight request channel | May redeliver after timeout |
| Business write | Worker-side DB/API | May commit before reply |
| Reply correlation | Message protocol + manager | Must match requests despite duplicates or out-of-order replies |
| Dedup guard | Business key / ledger / outbox | Prevents replay from repeating effects |

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker A
    participant D as Business DB
    participant B as Worker B
    M->>Q: Chunk request K
    Q->>A: Deliver K
    A->>D: Commit effect K
    Note over A,M: Reply / ACK lost
    Q->>B: Redelivery K
    B->>D: Attempt re-write K
    D-->>B: UPSERT/dedup preserves accurate output
    B-->>M: Reply K
~~~

A per-publish `messageId` or UUID **is not** a sufficient business key: after restart, the same record may land in a re-sliced chunk. Writers must deduplicate by **stable business record/operation identity**, not mutable `chunkId`s.

Old messages may linger in ready, unacked, delayed retry, DLQ, or reply channels; never purge them "to clean up" before verifying whether their side effects already committed.

## 15. Graceful Shutdown Helps, Yet Does Not Guarantee Checkpoints

During deployments or scale-downs, platforms usually send `SIGTERM`. Given enough time, workers should stop taking new work and finish or cleanly stop active chunks.

A draining sequence:

1. Mark the worker **draining** so the coordinator stops sending new partitions/chunks.
2. Stop accepting new business work before shutdown deadlines hit.
3. Commit or roll back the in-flight chunk cleanly per transaction semantics.
4. Let `ItemStream.update`/`JobRepository` persist checkpoints per lifecycle while still possible.
5. Close readers, writers, database connections, and consumers.
6. Reconcile in-flight requests/replies before transferring ownership.

**Never checkpoint only on shutdown:** `SIGKILL`, OOM, power loss, kernel panics, or network partitions give no guarantee that `@PreDestroy`, shutdown hooks, or `afterStep` execute.

### Kubernetes

`terminationGracePeriodSeconds` provides a window for controlled shutdown; once expired, containers get killed. `preStop`/readiness helps drain traffic, yet never guarantees the final chunk finishes committing in time.

Pod/Job restart policies spawning new containers **do not automatically resolve** `STARTED` `JobExecution`s or stop concurrent execution with an old node. Keep identifying parameters, shared repository, and ownership workflows intact.

## 16. Fencing: Stopping Old Nodes from Writing After Losing Ownership

The most dangerous case is not clean node death, but a **network partition**: the manager thinks Worker A is gone while A still reaches the business DB. The manager hands the partition to B, letting two workers write concurrently.

~~~mermaid
flowchart TD
    M["Coordinator"] --> L["Lease / ownership store"]
    L --> A["Worker A epoch 12"]
    A -. "Lost manager link" .-> M
    M --> B["Worker B epoch 13"]
    A --> D["Business DB"]
    B --> D
    D --> F{"Does output check epoch?"}
    F -->|"Yes"| OK["Reject old owner"]
    F -->|"No"| BAD["Risk of double side effect"]
~~~

**Lease timeouts alone are not enough.** A worker with an expired lease can still write if the destination never validates ownership.

Example PostgreSQL table for ownership epochs:

~~~sql
CREATE TABLE batch_partition_owner (
    snapshot_id VARCHAR(100) NOT NULL,
    partition_name VARCHAR(100) NOT NULL,
    owner_id VARCHAR(200) NOT NULL,
    epoch BIGINT NOT NULL CHECK (epoch > 0),
    lease_until TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_id, partition_name)
);
~~~

A coordinator can conditionally issue a new epoch:

~~~sql
INSERT INTO batch_partition_owner(
    snapshot_id, partition_name, owner_id, epoch, lease_until
)
VALUES (
    :snapshotId, :partitionName, :newOwner,
    1, CURRENT_TIMESTAMP + INTERVAL '60 seconds'
)
ON CONFLICT (snapshot_id, partition_name) DO UPDATE
SET owner_id = EXCLUDED.owner_id,
    epoch = batch_partition_owner.epoch + 1,
    lease_until = EXCLUDED.lease_until
WHERE batch_partition_owner.lease_until < CURRENT_TIMESTAMP
RETURNING epoch;
~~~

This SQL illustrates an **application-designed ownership record**, not a built-in Spring Batch API. If the existing lease hasn't expired, the query returns **0 rows**. Production systems also need lease renewals, monotonic epochs, coordinator verification, and transactional state management.

**True fencing must be enforced at the destination.** In PostgreSQL, one approach locks the epoch row with `FOR UPDATE` and writes business rows inside **the same DB transaction**, eliminating any TOCTOU gap between check and write. Across HTTP APIs, brokers, or separate DBs, use destination-side fencing/idempotency or isolate the old owner. Checking epoch once at method entry then writing in a separate transaction **is insufficient**.

`JobRepository` is not a general-purpose distributed lease/fencing service for arbitrary external side effects. Without reliable fencing, wait until you confirm the old worker stopped before taking over.

## 17. Checkpoint Frequency, Chunk Size, RTO, and RPO

Checkpointing too frequently adds transaction/metadata overhead; checkpointing too rarely increases replay volume on crash.

Suppose a worker processes an average of **8,000 items/second** with a chunk size of **200 items**:

~~~text
Idealized chunks/second = 8,000 / 200 = 40
Idealized compute time/chunk = 200 / 8,000 = 0.025 seconds
~~~

This **is not a benchmark**. Real runs incur DB commit latency, JDBC/metadata I/O, transaction locks, broker delays, retries, and GC. When the business DB and repository provably share one physical transaction, uncommitted work replays cleanly from chunk boundaries. With two transaction managers or in-flight messages, **never claim replayable items are always ≤ chunk size**.

| Choice | Advantage | Cost / Risk |
| --- | --- | --- |
| Small chunks | Frequent checkpoints, tiny rollbacks | Many commits, repository I/O, and locks |
| Large chunks | Fewer transactions | Larger replays/rollbacks, higher memory and commit times |
| Per-item checkpoint | Minimizes uncommitted rework in some models | Very high overhead; still no external API exactly-once |
| Checkpoint only on shutdown | Minimal writes | Zero protection against abrupt crashes |
| Many small partitions | Easier load balancing, shorter per-partition runs | Metadata/dispatch overhead and connection pressure |
| Immutable snapshots | Exact input repeatability on restart | Storage/retention cost and capture time |

### Breaking Down RTO

~~~text
RTO ≈ time to detect node loss
    + time to verify/isolate old owner
    + time to transition execution to restartable state
    + time to start new worker and open reader
    + time to replay uncertain portion
    + time to reconcile for safe continuation
~~~

Fast `JobLauncher.run()` startup does not mean fast failover if isolating the old owner or recovering orphan `STARTED` state takes long.

### Business-Level RPO

In transactional ETL over immutable inputs, replaying records does not lose committed outputs. However, a non-transactional external payment API or email service may have executed effects unknown to metadata. Define RPO by **business operations requiring reconciliation/replay, data at risk of loss, or completion lag**—not merely items read by the reader.

## 18. Resource Limits During Failover

Each worker may hold a reader cursor connection, business writer connection, repository connection, and broker connection. Actual counts depend on transaction managers and config—**never assume each worker uses only one JDBC connection**.

Suppose a 6-worker cluster nears a 60-DB-connection quota; if the coordinator spawns 18 new workers at once after a node timeout, boosting concurrency can make recovery **slower** via connection waits, deadlocks, and retry storms.

What to measure:

- Active/pending JDBC connections, acquisition wait times, total max pool size across JVMs.
- Business DB lock waits, deadlocks, commit latency, WAL/I/O, and slow queries.
- `JobRepository` metadata update latency and serialization/DB throughput.
- Reader reopen/skip duration, cursor fetch sizes, and input snapshot I/O.
- Broker ready/unacked/retry/DLQ depths and oldest message age.
- Worker CPU/heap/GC and thread-pool active/queued/rejected counts.
- Committed unique output business keys/sec—excluding retried no-ops.

During recovery windows, favor **bounded concurrency** and protect snapshot/DB stability. Never autoscale purely on queue depth without factoring in connection budgets and recovery load.

## 19. Observing the Last Durable Checkpoint

Suggested metrics (not built into every Spring Batch setup by default):

| Metric | Meaning |
| --- | --- |
| `last_chunk_commit_at` | Latest confirmed commit timestamp |
| `checkpoint_age_seconds` | How long checkpoints have been stationary |
| `step_read_count`, `step_write_count`, `step_commit_count` | Progress per `StepExecution` |
| `step_rollback_count` / retry count | Rework and failure volume |
| Worker heartbeat / last seen | Node-loss indicator (does not prove death alone) |
| Lease expiry and fencing epoch | Identifies takeovers and stale workers |
| `jobrepository_write_latency_seconds` | Metadata I/O bottleneck |
| `worker_reader_reopen_seconds` | Cost of resuming readers |
| `job_failover_duration_seconds` | Real RTO from failure to useful work |
| `output_missing_key_total` | Required business keys still missing |
| `output_duplicate_effect_total` | Duplicate side effects per ledger |
| `snapshot_version_mismatch_total` | Reading wrong input version |

Alert when a step remains `STARTED` with frozen checkpoints and lost heartbeats, when pending retries spike, when metadata writes slow down, or when two workers report the same partition under different epochs.

Never log full `ExecutionContext`s or sensitive payloads. Log at minimum: job/step execution IDs, partition name, `commitCount`, checkpoint freshness, owner epoch, and categorized error codes.

## 20. Failure Injection Testing Before Production

Actually **kill** processes/workers in staging against immutable snapshots and production-representative repository/broker setups.

| Failure Window | Simulation | Expected Outcome |
| --- | --- | --- |
| Before reading chunk | Kill worker before reader runs | Resumes from prior checkpoint |
| After reading some items | Kill mid-chunk | Chunk not treated as committed |
| After processor, before writer | Kill at paused checkpoint | No uncommitted chunk output written |
| After writer, before commit | Throw exception / roll back | Replays cleanly when reopened |
| Business DB commits before metadata | Inject metadata failure in dual-DB setup | Replay produces zero duplicate effects |
| Metadata commits before reply | Drop reply/ACK | Manager doesn't mistake timeout for failure |
| Manager lost, workers still run | Kill manager container | Zero dual owners and zero lost state |
| Worker network partition | Block control plane, keep DB path | Fencing rejects stale writer |
| Graceful `SIGTERM` | Scale down with drain window | Active chunk finishes or rolls back cleanly |
| `SIGKILL` / OOM kill | Abrupt termination | Recovery never depends on shutdown hooks |
| Snapshot deleted / wrong version | Intentionally disable snapshot source | Fails explicitly without falling back to live source |
| Mismatched serializer versions | Rolling deploy | Reads old context or fails clearly for migration |
| Changed `gridSize` / worker slots | Restart execution | Partition mapping stays fixed |
| Broker replays old request | Duplicate message | Idempotent writer and clean correlation |
| `JobRepository` temporarily down | Inject DB outage | Checkpoints never falsely marked committed |
| Business DB temporarily down | Inject writer error | Transactions, retries, and checkpoints stay accurate |
| Multiple workers under full DB pool | Load recovery | Zero retry storms or cascading outages |
| Post-failover reconciliation | Compare snapshot / outputs / side effects | Zero missing, zero extra, exact version |

### Golden Test Scenario

1. Build a fixed snapshot and run four partitions with chunk size 200.
2. Let one partition reach `COMPLETED`, one `FAILED`, and kill one mid-chunk.
3. Simulate a worker committing to the business DB while the manager loses its reply/metadata update in architectures with that window.
4. Confirm the old worker is isolated or fenced.
5. Recover using identical identifying `JobParameters` without changing snapshots or partitions.
6. Verify reader reopening, metadata checkpoints, and actual committed row counts.
7. Reconcile business outputs and external non-DB side effects.
8. Measure RTO/RPO and repeat across rolling worker versions.

**PASS** only when metadata, business results, ownership, and recovery duration meet targets; `COMPLETED` alone is insufficient.

## 21. Production Node-Loss Runbook

1. **Scope** `JobInstance`, `JobExecution`, worker `StepExecution`s, partitions, node-loss timestamp, and deployed versions.
2. **Pause dispatch** if duplicate-owner risk exists; never blindly issue extra tasks on timeout.
3. **Identify failure type:** process crash, `SIGTERM`, OOM, network partition, or broker loss.
4. **Isolate/fence old owner** before letting any replacement worker write the same business keys.
5. **Inspect `JobRepository`:** `STARTED`/`FAILED`/`COMPLETED` statuses, last checkpoints, and `commitCount`.
6. **Cross-check business DB and broker:** committed vs. uncommitted chunks, missing replies, pending retries/DLQs.
7. **Verify snapshot/manifest:** `READY` state, invariant version and bounds, retention still active.
8. **Verify replacement worker:** compatible repository, serializers, schemas, ACLs, secrets, version, and connection budget.
9. **Handle orphan executions per approved runbook/framework tooling**—never directly edit `BATCH_*` tables to force restarts.
10. **Restart the same `JobInstance`** once state is valid and resuming prior checkpoints is intended.
11. **Monitor replay** and business-key deduplication; do not mistake expected unique conflicts for errors.
12. **Reconcile** missing/extra/version mismatches plus external side effects independent of metadata status.
13. **Review RTO/RPO** and identify bottlenecks in detection, fencing, restart, or replay.
14. **Add a regression test** covering the exact failure window encountered.

Avoid dangerous actions: deleting `BATCH_STEP_EXECUTION_CONTEXT`, changing `run.id` solely to dodge `STARTED` executions, mutating snapshots tied to checkpoints, purging unreconciled queues, or scaling workers past capacity.

## 22. Case Study Exercise: Node Lost After Chunk 120

A remote partitioning job processes six million orders from a finalized snapshot:

~~~text
snapshotId: orders-snap-20261125

partition0000: [1,2000001)       COMPLETED
partition0001: [2000001,4000001) STARTED
partition0002: [4000001,6000001) STARTED

partition0001:
  chunkSize = 200
  last durable checkpoint = after chunk 120
  worker A was processing chunk 121
  business DB may have committed chunk 121
  reply/ACK has not reached manager

Incident: worker A suffers a network partition.
Coordinator plans to bring in worker B as replacement.
Worker A can still reach the business DB.
~~~

**Questions:**

1. Should Worker B resume using A's RAM/logs or which metadata?
2. Does the manager missing a reply prove chunk 121 did not commit?
3. Why is `@PreDestroy` insufficient to save checkpoints in this scenario?
4. What does an `UPSERT` writer keyed by `(snapshotId, orderId)` protect, and which side-effect risks remain?
5. Does a lease timeout by itself stop A from writing when B gets assigned?
6. If `partition0001`'s manifest changes to `[2500001, 4500001)` on restart, what happens?
7. If `JobRepository` and business DB use separate transaction managers, can checkpoints be assumed atomic with business commits?
8. The DB pool is nearly exhausted; will scaling from 6 to 18 workers during failover definitely cut RTO?
9. To confirm proper recovery, what must be reconciled?
10. If you mint a fresh identifying `run.id` to bypass the `STARTED` execution error, is that a checkpoint restart?

### Suggested Answers

- **(1)** The last durable `StepExecutionContext`/`JobRepository`, alongside the snapshot and partition bounds.
- **(2)** No. Chunk 121 may have committed with its reply lost; verify DB and metadata.
- **(3)** Network partitions and `SIGKILL` give no guarantee callbacks run.
- **(4)** Protects final row state, yet does not block duplicate emails, API calls, events, or audit triggers.
- **(5)** No. Confirm A stopped or enforce fencing tokens at the business destination.
- **(6)** Reader checkpoints belong to the old range, risking skipped records or overlapping sibling partitions.
- **(7)** Not by default; verify transaction boundaries and rely on idempotency.
- **(8)** No; connection/lock/retry storms can slow recovery down.
- **(9)** Complete business keys, zero extra outputs, exact versions/payloads, accurate external side effects, and valid ownership.
- **(10)** No; that launches a brand-new `JobInstance`/reprocess needing full duplicate protection.

## Pre-Production Checklist

- [ ] `JobRepository`, immutable snapshots, and manifests are durable off-node with backups/retention.
- [ ] Identifying `JobParameters`, partition names, and bounds remain invariant across restarts.
- [ ] Readers manage `ItemStream` state with `saveState` enabled as needed and `@StepScope` bound properly.
- [ ] Writers are replay-safe by business key; external side effects use ledgers, outboxes, or idempotency keys.
- [ ] Transaction boundaries between business DB and metadata are verified—no assumed cross-system atomicity.
- [ ] Clear distinction exists between dead nodes and network partitions/timeouts.
- [ ] Ownership, leases/fencing, or isolation procedures execute before takeover.
- [ ] New workers can read snapshot versions, repository schemas, and serialized contexts from prior versions.
- [ ] Graceful shutdown drains cleanly without serving as the sole checkpoint mechanism.
- [ ] Policies cover retries, DLQs, and replies without purging unreconciled work.
- [ ] Chunk sizes and worker counts are benchmarked against throughput, metadata I/O, and replay exposure.
- [ ] Tested kills pre-/post-commit, lost replies, manager crashes, fencing, and rolling deployments.
- [ ] Metrics track checkpoint age, recovery RTO/RPO, DB pools, `JobRepository`, and reconciliation.
- [ ] Runbook transitions orphan executions to restartable states through valid mechanisms.
- [ ] Business outputs publish only once validation and reconciliation pass.

## References

- [Spring Batch Reference – Domain Language](https://docs.spring.io/spring-batch/reference/domain.html): `JobInstance`, `StepExecution`, and `ExecutionContext`.
- [Spring Batch Reference – ItemStream](https://docs.spring.io/spring-batch/reference/readers-and-writers/item-stream.html): `open/update/close` and checkpointing.
- [Spring Batch Reference – Job Restart](https://docs.spring.io/spring-batch/reference/job.html): restartability and identifying `JobParameters`.
- [Spring Batch Reference – Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps and partitioning.
- [Spring Batch Reference – Spring Batch Integration](https://docs.spring.io/spring-batch/reference/spring-batch-integration.html): remote partitioning and chunking.
- [Spring Batch Reference – Configuring JobRepository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): JDBC metadata and transactions.
- [Spring Batch Reference – Late Binding](https://docs.spring.io/spring-batch/reference/step/late-binding.html): `@StepScope` and context binding.
- [Spring Batch 5.2 Reference](https://docs.spring.io/spring-batch/reference/5.2/index.html): APIs and configuration for the 5.x line.
- [Spring Framework – Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): boundaries and propagation.
- [PostgreSQL – Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html): consistency and commits.
- [PostgreSQL – INSERT/ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html): upserts and idempotency.
- [Kubernetes – Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination): grace periods and shutdown signals.

## Key Takeaway

**Checkpointing before node loss is not a last-second action, but durable state saved periodically while the job runs.** Spring Batch uses `ExecutionContext`, `ItemStream`, and `JobRepository` to restart, yet proper failover also demands **identical snapshots/partitions, isolated old owners, compatible state reading by replacement workers, idempotent writers, and business output reconciliation**. Graceful shutdown cuts rework yet cannot save abrupt crashes. Never equate timeouts, orphan `STARTED` states, or log counters with durable commits. When scaling across multiple JVMs, **measure RTO/RPO and crash-test around real transactions** so replacement workers resume the exact right work—not merely start up successfully.

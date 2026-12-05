# Partition-Based Stateless Workers in Spring Batch

## 1. Context and Goals

When a Spring Batch Job must process millions to hundreds of millions of records, a single-threaded Step may fail to meet its processing deadline. **Partitioning** splits the dataset into multiple independent segments; each segment is executed by a **worker Step**. Workers can run in the same JVM as the manager or across different processes/machines using the remote partitioning model.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, designing partition-based stateless workers is the foundation for scaling large data workloads while maintaining control over thread safety, retry/restart, correctness, and operational cost. The core question is: **If a worker stops mid-run and the partition is handed off to another worker, can the Job continue correctly without needing data that only existed in the old worker's memory?**

A worker is considered **stateless at the process level** when:

- The worker does not keep business state or progress that must survive process death inside instance fields, static variables, local caches, or temporary files readable only on that machine.
- Every partition has a **stable identifier** and **deterministic inputs**; required configuration/context is retrieved from a durable source or recoverable messages.
- Committed results and checkpoints are stored in a durable state store; reprocessing after a failure does not produce invalid side effects.
- Any compatible worker instance can pick up an eligible partition, regardless of which worker previously processed it.

**Stateless does not mean having no local variables.** While processing a chunk, an ItemReader, ItemProcessor, or ItemWriter can hold cursors, buffers, connections, and temporary counters. What matters is **never needing to recover these values from the old worker's private RAM**. State that must persist across a restart, if any, must be checkpointed and managed via StepExecution/ExecutionContext or an appropriate durable data store.

After this lesson, you will be able to design partition boundaries, build isolated worker Steps, manage state and checkpoints, analyze failure modes, and determine when it is safe to scale up the number of workers.

## 2. Where Do Workers Sit in the Partitioning Architecture?

### 2.1. Roles of Manager, Partitioner, and Worker

| Component | Responsibility | What Not to Do |
|---|---|---|
| Manager Step | Initialize/orchestrate partitions, track overall results and status | Hold the entire dataset for all partitions in RAM |
| Partitioner | Determine the partition set, key names, and range-describing metadata | Generate overlapping ranges without a deduplication mechanism |
| PartitionHandler | Decide how to execute/dispatch StepExecutions to workers | Infer a successful outcome without durable confirmation |
| Worker Step | Read, process, and write data belonging to the assigned partition | Rely on global variables or temporary files from another worker |
| JobRepository | Persist JobExecution, StepExecution, and ExecutionContext metadata for monitoring/restart | Treat it as an arbitrary cache that can lose data |
| Broker (if remote) | Transport requests/results between manager and workers | Assume it guarantees exactly-once semantics for the entire business operation |

~~~mermaid
flowchart TB
    J[Job / Manager Step] --> P[Partitioner creates ranges]
    P --> S[StepExecution and ExecutionContext]
    S --> R[(JobRepository)]
    S --> H[PartitionHandler]
    H --> Q[Local execution or remote broker]
    Q --> W1[Worker A]
    Q --> W2[Worker B]
    Q --> W3[Worker C]
    W1 --> DB[(Business Data)]
    W2 --> DB
    W3 --> DB
    W1 -. checkpoints and status .-> R
    W2 -. checkpoints and status .-> R
    W3 -. checkpoints and status .-> R
~~~

In **local partitioning**, multiple StepExecutions run concurrently in a single JVM through a TaskExecutor/PartitionHandler. In **remote partitioning**, the manager sends processing requests to workers in separate processes; workers typically access a shared JobRepository and business data according to the configured Spring Batch architecture. Both require isolating state **per partition**, because even a single JVM can process multiple partitions concurrently.

Distinguish this from **remote chunking**: in remote chunking, the manager typically reads the data and sends chunks to workers for processing/writing; whereas in remote partitioning, **each worker independently executes the Step for its assigned data slice**, usually including reading, processing, and writing.

### 2.2. Scope of a Partition

A partition is not a fixed worker. A partition is a **logical unit of work** with its own name and ExecutionContext. For example:

~~~text
JobExecution #317
  managerStep
    workerStep:range-0000 -> id [0, 250000)
    workerStep:range-0001 -> id [250000, 500000)
    workerStep:range-0002 -> id [500000, 750000)
    workerStep:range-0003 -> id [750000, 1000000)
~~~

The partition name **range-0000** and its key boundaries must continue to refer to the same range across restarts of the associated JobExecution/JobInstance. Initially, range-0000 may run on Worker A; when A fails, another worker process must be able to pick it up via the system's restart mechanism.

Do not conflate **partition number**, **worker instance ID**, **thread ID**, and **JobExecution ID**. They serve different purposes: the partition ID describes the work slice, the worker ID describes where execution happens at a given moment, the StepExecution records a single execution attempt, and the JobExecution records a Job run.

## 3. Partition-Based Statelessness Principles

### 3.1. Separating Business Data from Execution State

| Information Type | Examples | Appropriate Storage |
|---|---|---|
| Partition input | minId, maxIdExclusive, tenantKey, shardKey, snapshot watermark | Partition's ExecutionContext or durable configuration referenced from it |
| Checkpoint position | Validated item read count, recoverable page/offset, ItemStream state | Step ExecutionContext in JobRepository when reader/writer supports restart |
| Business output | Synced orders, computed records, export status | Durable target database/bucket; appropriate transaction or confirmation mechanism |
| Orchestration state | Step STARTED/FAILED/COMPLETED, commit/rollback count | JobRepository |
| Ephemeral state | Chunk buffer, JDBC cursor, connection, temporary thread-local | Worker RAM during the run; can be recreated |
| Observability info | Worker ID, host, error, duration, correlation ID | Centralized logs/traces/metrics; never used instead of checkpoints |

A common misconception is that **durably persisted StepExecution/ExecutionContext** makes a worker stateful from a deployment standpoint. Workers can still be destroyed and recreated; the new runtime retrieves partition context and checkpoints from the appropriate durable source.

Conversely, simply putting minId/maxId into a message is not enough to call a pipeline stateless if the writer stores emitted records in a pod-local cache and only flushes them at the end of the Job.

### 3.2. Never Share Mutable State Across Partitions

A worker can receive multiple partitions over time; even a single singleton Spring Bean instance may be invoked concurrently by multiple StepExecutions. Avoid patterns like this:

~~~java
// Wrong: state from one partition affects another partition.
@Component
class StatefulOrderProcessor implements ItemProcessor<OrderRow, OrderRow> {
    private long currentPartitionTotal = 0;

    @Override
    public OrderRow process(OrderRow item) {
        currentPartitionTotal += item.amountInCents();
        return item;
    }
}
~~~

The `currentPartitionTotal` field is shared mutable state if the singleton bean is called by multiple threads. It causes data races and cannot be recovered after a crash.

A pure processor can be expressed as follows:

~~~java
@Component
class StatelessOrderProcessor implements ItemProcessor<OrderRow, PreparedOrder> {

    @Override
    public PreparedOrder process(OrderRow item) {
        return new PreparedOrder(
            item.id(),
            item.amountInCents(),
            item.amountInCents() >= 0
        );
    }
}
~~~

Each `process` call depends only on its input; summing/aggregating results should be moved to an aggregation step with explicitly persisted data, or each partition can store its partial results in a durable store and aggregate later. If a processor calls an external service, you must evaluate the repeatability and side effects of that call; merely having no mutable fields in the processor does not make the entire operation idempotent.

**Design rule:** each StepExecution gets **its own context**, stateful resources have isolated lifecycles, and singletons are used only for components that truly hold no item- or partition-varying mutable state.

## 4. Designing Repeatable Partition Boundaries

### 4.1. Key-Range Partitioning

For an `orders` table with an `id` key, you can divide it into half-open intervals:

~~~sql
SELECT id, amount_in_cents
FROM orders
WHERE id >= :minId
  AND id <  :maxIdExclusive
ORDER BY id;
~~~

Half-open intervals **[minId, maxIdExclusive)** ensure adjacent partitions do not overlap. For example:

~~~text
partition-000: [1, 100001)
partition-001: [100001, 200001)
partition-002: [200001, 300001)
~~~

However, key ranges **do not automatically guarantee an immutable dataset**. If source data is updated, inserted, or deleted while the Job runs, different workers may observe different states. Decide on a clear policy: read from a pinned snapshot/replica, use a point-in-time watermark, record the input key set, or use a source data mechanism with appropriate consistency guarantees.

### 4.2. Partitioner Example with Stable Ranges

The Java snippet below illustrates a `Partitioner` splitting `[fromInclusive, untilExclusive)` into chunks. Boundary values should come from Job parameters or a snapshot fixed for the JobInstance; **never re-query a fresh `MAX(id)` on each restart** and silently shift the dataset.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public final class OrderRangePartitioner implements Partitioner {

    private final long fromInclusive;
    private final long untilExclusive;

    public OrderRangePartitioner(long fromInclusive, long untilExclusive) {
        if (fromInclusive >= untilExclusive) {
            throw new IllegalArgumentException("Empty or invalid range");
        }
        this.fromInclusive = fromInclusive;
        this.untilExclusive = untilExclusive;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize <= 0) {
            throw new IllegalArgumentException("gridSize must be positive");
        }

        long total = untilExclusive - fromInclusive;
        long size = (total + gridSize - 1) / gridSize;
        Map<String, ExecutionContext> result = new LinkedHashMap<>();

        long start = fromInclusive;
        int index = 0;
        while (start < untilExclusive) {
            long end = Math.min(untilExclusive, start + size);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", start);
            context.putLong("maxIdExclusive", end);
            result.put("range-" + String.format("%04d", index), context);

            start = end;
            index++;
        }

        return result;
    }
}
~~~

**Limitations of this example:** it assumes the key range fits within `long` and addition does not overflow; in production you must also handle very large ranges, empty datasets, and snapshot control. When records are unevenly distributed across keys, splitting by ID range can cause severe partition skew; measure actual record counts/workloads across the key space.

You must persist **the partition set and stable boundaries** for the JobInstance, while using a consistent partition naming convention. On restart, do not change the partitioning scheme just because `gridSize`, pod count, or worker count was scaled mid-way without evaluating the impact on completed StepExecutions and overlapping reads.

### 4.3. Choosing Partition Keys and Sizes

| Partitioning Strategy | Suitable When | Risks to Check |
|---|---|---|
| ID range | Keys have stable ordering, range queries are indexed | Gaps/skew, rows inserted mid-run |
| Business-key hash | Many independent keys, relatively uniform distribution | Hard to scan efficiently without proper indexes/filtering |
| Tenant/shard | Data is naturally isolated, per-tenant resource control needed | One large tenant becomes a straggler, hot shard |
| File/object list | Independent input files with durable locations | Oversized files, compressed formats hard to split by offset |
| Time/snapshot window | Data has stable time windows | Late arrivals, timezone boundaries, historical mutations |

Do not partition a sequential compressed file by arbitrary byte offsets if the format does not support safe splitting. Do not use `OFFSET/LIMIT` without a stable `ORDER BY` on mutating data as your primary partitioning mechanism.

**The number of logical partitions does not have to equal the number of workers.** Creating more smaller partitions than workers helps balance load, but increases metadata/scheduling overhead. The goal is to be small enough for partial retry on failure and large enough for efficient processing.

## 5. Configuring Isolated Worker Steps via ExecutionContext

### 5.1. Using @StepScope for Per-Step Readers

Inside a worker, **StepScope** creates beans scoped to a StepExecution's lifecycle and enables access to `stepExecutionContext` values. The example below uses standard Spring Batch 5 APIs with a JDBC cursor, bounded by an ID range:

~~~java
import javax.sql.DataSource;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;

@Bean
@StepScope
public JdbcCursorItemReader<OrderRow> orderReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxIdExclusive']}") Long maxIdExclusive) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
        .name("orderReader")
        .dataSource(dataSource)
        .sql("""
            SELECT id, amount_in_cents
            FROM orders
            WHERE id >= ? AND id < ?
            ORDER BY id
            """)
        .preparedStatementSetter(ps -> {
            ps.setLong(1, minId);
            ps.setLong(2, maxIdExclusive);
        })
        .rowMapper((rs, rowNum) -> new OrderRow(
            rs.getLong("id"),
            rs.getLong("amount_in_cents")
        ))
        .saveState(true)
        .build();
}
~~~

Here:

- Each StepExecution receives its own reader instance and reads the exact range from the partition context.
- Parameters are bound via `PreparedStatement`, avoiding direct string concatenation of dynamic values into SQL.
- `saveState(true)` allows the reader to persist state needed for restart via the `ItemStream`/`ExecutionContext` mechanism; it **does not replace** establishing deterministic input data.
- Cursor-based readers may hold database connections for a long time; evaluate connection pool sizing, fetch size, and driver constraints.
- Beans belonging to the same StepExecution can still be invoked concurrently if a multi-threaded step is configured **inside the partition**. `StepScope` alone does not make a stateful `ItemReader` thread-safe; only add intra-Step parallelism when thread safety is guaranteed.

Chunk-oriented worker Step example:

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
public Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderRow> orderReader,
        ItemWriter<OrderRow> orderWriter) {

    return new StepBuilder("workerStep", jobRepository)
        .<OrderRow, OrderRow>chunk(500, transactionManager)
        .reader(orderReader)
        .writer(orderWriter)
        .build();
}
~~~

These are **illustrative configuration fragments** that must be assembled with DataSource, ItemWriter, Job/Step beans, domain records, and complete partitioning configuration. Verify APIs and transaction sizing against your project's Spring Batch version; do not assume the imports above apply verbatim to every version.

### 5.2. ItemWriter Must Tolerate Retry/Restart

Suppose you write orders to a target PostgreSQL database. A common way to prevent duplicate records is a unique constraint on **business id** combined with an upsert:

~~~sql
INSERT INTO processed_orders (order_id, amount_in_cents, source_version)
VALUES (:orderId, :amountInCents, :sourceVersion)
ON CONFLICT (order_id)
DO UPDATE SET
    amount_in_cents = EXCLUDED.amount_in_cents,
    source_version = EXCLUDED.source_version
WHERE processed_orders.source_version <= EXCLUDED.source_version;
~~~

**Do not treat upsert as a universal exactly-once guarantee.** The SQL above only illustrates idempotent writes for a record shape with monotonically increasing versions; you must still verify policies for late-arriving data, overwrites, and business invariants. If a worker both writes to a DB and calls an email or payment API, a retry may trigger the side effect a second time. In that case, you need an idempotency key on the target service, the outbox/inbox pattern, or an appropriate transactional/reconciliation mechanism.

If the source and target reside in two separate databases that do not share a transaction, the JobRepository checkpoint and business results may not commit atomically. The design must anticipate the case where **results have been written but Step status has not yet been confirmed**, and reprocess safely.

### 5.3. Reproducible Processing Flow

~~~text
1. Worker receives a reference to the assigned StepExecution/partition.
2. Worker retrieves the partition's context from the configured source.
3. StepScope creates dedicated ItemReader/ItemWriter instances for the execution attempt.
4. Reader fetches data within the partition's boundaries.
5. Chunk is processed and writer persists data; committed within a transaction.
6. ItemStream/StepExecution updates checkpoints, counters, and status.
7. Worker returns results/notifications to the manager per the orchestration contract.
8. If the worker stops, the failed execution is recovered via the restart mechanism;
   another worker can resume without needing the old worker's RAM.
~~~

The ordering and commit boundaries of steps 5–6 depend on the actual transaction manager and repository configuration; do not treat this as an atomic multi-system protocol unless explicit transactional guarantees exist.

## 6. Retry, Restart, and Handling Worker Failures

### 6.1. Distinguishing Item Retry from Partition Restart

- **Item/chunk retry:** Spring Batch retries a transient failed operation according to a retry policy; backoff/skip may apply depending on configuration. Retrying still occurs within the same logical execution, though it may cause the writer/processor to be invoked multiple times.
- **Step/Job restart:** after a process or JobExecution fails, the system creates a subsequent execution via the restart mechanism and relies on durable state to resume incomplete work.
- **Message redelivery:** a broker may redeliver unacknowledged requests; you must prevent two workers from concurrently processing the same partition under the same identity and prevent duplicate side effects upon redelivery.

The launcher, JobRepository, message channels, retry/timeout settings, and operational procedures must be configured consistently. There is no single `"stateless=true"` flag that automatically solves all of these cases.

### 6.2. Failure Windows Worth Checking

| Failure Timing | What Can Happen | Recovery Design |
|---|---|---|
| Before worker starts | Request lost/unsent or pod did not receive it | Durable request/dispatch; controlled redelivery keyed by StepExecution |
| Mid-chunk, before commit | Uncommitted work must be redone | Transaction rollback; reader recovers from prior checkpoint |
| After business commit, before checkpoint/ack | Target write succeeded but manager does not know | Idempotent write/dedupe; reconcile outputs and checkpoints |
| During API retry | API may have succeeded despite client timeout | Idempotency key, reconciliation, and backoff |
| Worker A dies while holding lock/lease | Partition gets stuck or double-processed upon reassignment | Timeout, ownership/fencing, lock observability, and reclaim policy |
| Manager dies while workers keep running | Distributed state temporarily out of sync | Durable repository, state reconciliation mechanism on restart |
| One partition hits bad data | That partition is FAILED while others are COMPLETED | Restart only the failed partition; define skip/recovery policy |

In distributed systems, **at-least-once delivery** is the safe design assumption when no stronger guarantee is proven. Multiple systems may sit on the execution path (source DB, target DB, broker, JobRepository, APIs), so **business-level exactly-once must be proven via transaction boundaries and idempotency**, rather than inferred merely from a COMPLETED status or a single message send.

### 6.3. Conditions for Correct Restart

1. **Deterministic inputs:** each partition's dataset or watermark retains the exact same meaning when the Job is restarted.
2. **Stable partition names:** avoid changing range IDs or re-splitting the partition set between restarts without deliberate checkpoint migration.
3. **Restart-capable reader/writer:** verify `saveState`, `ItemStream`, sort keys, data ordering, and cursor reconstructability.
4. **Identifiable committed outputs:** unique constraints, version columns, idempotency keys, or reconciliation tables.
5. **No reliance on old workers:** messages, checkpoints, and failure state can all be read from durable storage.
6. **Bounded retries:** prevent retry storms that overload databases/APIs; separate transient errors from permanent data errors.

Note that Spring Batch generally **does not automatically live-migrate an active partition between two workers**. When a worker dies, detecting and restarting the work must be coordinated through the JobRepository and the system's retry/restart flow. If a disconnected worker is still running, you must have mechanisms to prevent two processes from writing the same data concurrently without control.

## 7. Thread Safety of Workers and Shared Resources

A stateless design reduces instance affinity, but **does not automatically make every bean thread-safe**.

| Object | Recommendation | Typical Pitfall |
|---|---|---|
| Partition context | Each partition has its own ExecutionContext | Sharing a single mutable object holding minId/maxId across workers |
| Cursor/paging ItemReader | StepScope bean; each StepExecution owns its reader | Singleton reader shared across partitions reading from the same cursor |
| Pure ItemProcessor | Singleton is usually fine when holding no mutable state | Accumulating fields or mutating state across threads |
| ItemWriter | Isolate state; writer uses transaction-bound connections/statements | Shared buffers flushing mixed records |
| Cache/lookup | Use only immutable data or versioned/synchronized caches | Stale caches producing wrong per-partition results |
| Connection/DataSource | Managed pool; enforce cluster-wide limits | Each worker opens too many connections and exhausts the DB |
| Retry/backoff | Cap total concurrency, add jitter where appropriate | Synchronized retries causing request storms |
| File/output | Per-partition target paths or safe append/merge mechanisms | Multiple workers writing concurrently to the same file unsynchronized |

If one worker process can run **k partitions simultaneously**, a StepScope bean separates instances across StepExecutions, but you must still verify the execution model of each Step and any libraries invoked. If you configure an additional `TaskExecutor` inside the worker Step itself, treat that as **a second level of parallelism** with its own thread-safety requirements.

### 7.1. Per-Partition Output Resource Naming

For file exports, write to separate outputs with deterministic names, for example:

~~~text
exports/{jobInstanceKey}/range-0000.part
exports/{jobInstanceKey}/range-0001.part
exports/{jobInstanceKey}/range-0002.part
~~~

Workers write to attempt-specific temporary files, then publish/rename using atomic storage semantics where supported. Never assume renames are atomic across every object storage system. After all partitions succeed, a merge/reconciliation Step validates counts and contents before publishing the final export. On retry, output naming must prevent overwriting another worker's valid output without ownership checks.

## 8. Scaling Based on Actual Resources

Statelessness makes swapping workers easier, but the useful number of workers depends on system-wide bottlenecks.

### 8.1. Distinguishing Concurrency from Partition Count

Suppose you have 32 partitions and 4 worker instances, each processing up to 2 partitions concurrently. Maximum concurrency is around **8 StepExecutions**, while 24 partitions wait. If you scale pods from 4 to 8 while the database only allows 12 connections for batch work, 16 active partitions may saturate the pool and fail to improve throughput.

An initial capacity estimate:

~~~text
concurrency = number of worker instances × concurrent partitions per instance

actual throughput <= min(
    read capacity,
    processing capacity,
    write capacity,
    API/queue quotas,
    pool/CPU/I/O limits
)
~~~

This is a bottleneck-oriented mental model, not an exact predictive formula for every Job. Measure throughput scaling, p95 chunk/SQL latency, queue wait time, CPU/GC, lock waits, pending connections, and remaining partitions to pick sensible scaling tiers.

### 8.2. Load Balancing and Stragglers

Partitions with equal key-range spans can vary wildly in record counts and processing cost. If 1 out of 32 partitions takes 40 minutes while the other 31 finish in 2 minutes, total Job duration is still dictated by the slowest partition.

Ways to reduce skew:

- Partition by **estimated data volume/workload**, not merely ID range width.
- Create smaller partitions and increase the logical partition count, balancing against metadata/broker/transaction overhead.
- Split oversized tenants/files/hot keys into segments with stable boundaries.
- Measure duration, records/sec, and retries per partition to expose imbalance.

Never dynamically re-split a running or already-checkpointed partition without specifying how business-level single-processing semantics are preserved.

## 9. Observing and Operating Stateless Workers

### 9.1. Logs, Metrics, and Traces

Worker logs must contain enough context to answer **which partition, in which Job, processed by which instance, how far it got, and what failed**. Include fields such as:

~~~text
jobName, jobInstanceId, jobExecutionId,
stepExecutionId, partitionName,
workerInstanceId, attempt, status,
readCount, writeCount, skipCount, rollbackCount,
durationMs, errorType, correlationId
~~~

Do not log items containing PII, secrets, or full payloads. **PartitionName/JobExecutionId** can appear in logs or traces for investigating a specific run, but avoid using them as standard metric tags if doing so causes unbounded cardinality.

Useful metrics:

- Partition counts by state: **queued, active, completed, failed, restarted**.
- Wall-clock duration per partition/Step; p50/p95/p99 chunk latency.
- Read/write throughput, errors, and retry/rollback/skip counts.
- Worker CPU, heap/GC, active concurrency, and internal queue depth.
- Connection-pool active/idle/pending counts, database lock waits, query/commit latency.
- Broker queue depth, request age, redelivery count, consumer lag, and ack duration (when remote).

StepExecution counters only reflect state that Spring Batch has persisted; runtime metrics fill in what is happening between checkpoints.

### 9.2. Running in Containers

Workers can run in ephemeral pods/containers, provided they have:

1. Compatible code versions and schemas matching the partition/JobRepository data.
2. Valid access permissions to databases/brokers/secrets and configured endpoints.
3. Graceful shutdown: stop accepting new partitions, finish or roll back the in-flight chunk within the shutdown grace period.
4. Clear startup/recovery: incomplete work is detected with a defined restart procedure, never blindly overwriting active execution state.
5. CPU, RAM, connection pool, and concurrency limits sized to infrastructure capacity, not merely host CPU core counts.
6. Health checks reflecting actual readiness to accept work; do not treat an open HTTP health endpoint as proof that the Job is making progress.

If the JobRepository uses a shared database, the availability and performance of that metadata database must be monitored closely. For remote partitioning over a broker, configure timeouts, durability, ack/redelivery, and message schema compatibility to match your infrastructure. **Deploying over a queue does not automatically give you complete restart safety**; failover scenarios must be tested end-to-end.

## 10. Anti-Patterns to Avoid

| Anti-Pattern | Why It Is Unsafe | Fix |
|---|---|---|
| Worker stores read position in a static variable | Crash loses checkpoint; multiple partitions race on state | Durable per-partition ItemStream/StepExecutionContext |
| Partition names depend on running pod count | Restart may mis-map already completed data | Stable partition keys and data boundaries per JobInstance |
| Shared singleton JdbcCursorItemReader | Cursor/position is stateful and not thread-safe by default | StepScope reader isolated per StepExecution |
| Multiple workers processing the same key range | Duplicates/lock contention, hard-to-reconcile results | Non-overlapping partitions, fencing, and idempotency |
| Acking messages before work is durably persisted | Requests are lost if the worker crashes | Ack-after-completion contract and recovery flow |
| Assuming redelivery is the only source of duplicates | Retries after commit and API timeouts also repeat side effects | Dedupe/idempotency at business boundaries |
| Blindly adding pods when the Job is slow | Worsens database/API/connection-pool contention | Establish baseline, measure bottlenecks, scale concurrency incrementally |
| Creating one huge partition | One straggler stalls the entire Job; retries are expensive | Smaller ranges, skew balancing, and metadata limits |
| Creating too many tiny partitions | High orchestration overhead, lock/connection churn | Choose granularity via benchmarking |
| Writing output files only to local disk | Other workers cannot resume; data is lost when pod terminates | Shared durable storage or end-of-step publish |
| Never testing crashes right after commit | Duplicate data or corrupted Step status upon restart | Fault injection across failure windows and data reconciliation |

## 11. Practice Case: Partitioned Order Synchronization

**Scenario:** Every night, 4 million `orders` records must be read and written to an analytics warehouse before 06:00. The system runs 3–8 worker replicas, each handling up to 2 partitions concurrently. Source and sink are separate databases, so no single transaction spans both.

**Proposed design for verification:**

1. At Job start, lock in a **snapshot watermark** along with the min/max ID bounds; record the snapshot identifier in a JobParameter or durable store tied to the JobInstance.
2. Generate half-open ID intervals named `range-0000`, `range-0001`, etc., keeping them stable across restarts. Sample key distribution so no single range holds disproportionately many records.
3. The worker Step receives `minId`/`maxIdExclusive` from `ExecutionContext`; a StepScope reader queries only rows within that range and pinned snapshot.
4. A pure processor transforms records. The writer upserts by stable business key, tolerating retries without creating invalid duplicate rows.
5. Use `JobRepository` for Step checkpoints and Job/partition tracking. The manager tracks status and execution duration from durable storage.
6. Benchmark with 2, 4, 8, and then 12 active partitions; monitor throughput, p95 commit latency, active connections, CPU/GC, and stragglers.
7. Test crashes before commit, immediately after commit, during API retries, when the manager disconnects, and when workers restart on a different host.
8. Reconcile row counts, unique keys, checksums/monetary totals, and snapshot consistency; only consider the Job successful when all business invariants pass.

### 11.1. Acceptance Test Scenarios

| Scenario | How to Execute | Expected Outcome |
|---|---|---|
| Normal run | Run 4 partitions across 2 workers | Every valid source record falls into exactly one partition and reaches the sink |
| Message redelivery | Redeliver the same partition request under infrastructure safety rules | No duplicates added and no uncontrolled concurrent writes |
| Crash mid-chunk | Kill worker before transaction commit | Uncommitted work rolls back/reprocesses; final result is accurate |
| Crash after commit | Kill worker after sink write but before completion ack | Retry may occur; idempotent writer and reconciliation stay accurate |
| Worker migration | Re-run a failed partition on a new replica | No dependency on private caches/files/fields from the old replica |
| High skew | Give 1 partition 80% of the data | Straggler is visible in metrics; intentional re-partitioning design applies |
| Database saturation | Increase concurrency step by step | Connection limits are respected; saturation inflection point is identified |
| Job restart | Restart the same JobInstance after a failed Step | Completed partitions are not unnecessarily redone; incomplete work resumes properly |

Active redelivery tests must follow the broker contract and orchestration mechanism to avoid illegally creating two concurrently active StepExecutions. The goal is to verify the system **withstands failures that can genuinely occur in production**, not to manually hack JobRepository metadata.

### 11.2. Pre-Production Readiness Checklist

- [ ] Partitions do not overlap; names and data boundaries remain stable across restarts.
- [ ] Source data uses an established snapshot/watermark or consistency strategy.
- [ ] Readers/Writers match StepExecution lifecycles and share no unsafe mutable state.
- [ ] Checkpoints are durably stored; crash recovery never depends on local RAM or disk.
- [ ] Target writes have idempotency, transaction, and reconciliation strategies suited to business rules.
- [ ] Retry limits, backoff, and lost/duplicate request handling are in place.
- [ ] Per-partition metrics and correlated Job/Step/worker logs are available.
- [ ] Bottlenecks across source, sink, broker, JobRepository, and connection pools have been measured.
- [ ] Worker kills, manager kills, message redelivery, and cross-replica restarts have been tested.
- [ ] Runbook clearly documents how to investigate FAILED/UNKNOWN/stuck-STARTED states and restart safely.

## 12. Conclusion

A partition-based stateless worker is **a contract guaranteeing worker replaceability**, not merely writing classes without fields. That contract demands **deterministic data scopes**, **durable context and checkpoints**, **processing resources isolated per StepExecution**, **retry-safe output writes**, and an orchestration and operational model capable of recovering when a process dies.

When those conditions are satisfied, you can scale worker instances up or down according to actual CPU, I/O, database, and broker capacity, apply local or remote partitioning, diagnose stragglers, and restart failed partitions while preserving correctness. Without idempotency, snapshots, or checkpoints, scaling out workers may make normal runs faster while introducing hard-to-repair corruption after failover.

**Implementation references:** Spring Batch Reference Documentation on Scaling and Parallel Processing, Partitioning, JobRepository, ExecutionContext, StepScope, ItemStream, and Restart; Spring Batch Integration documentation on remote partitioning; database documentation on transactions/isolation; and broker documentation on delivery/ack semantics. Verify APIs and configuration against your project's exact Spring Batch version.

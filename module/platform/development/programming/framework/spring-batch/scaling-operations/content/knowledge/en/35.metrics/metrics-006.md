# Worker Throughput in Spring Batch

## 1. Why Did Scaling Workers from 4 to 16 Not Make the Job Faster?

A system processes 12 million transactions via **remote partitioning**. The manager creates 48 partitions and dispatches `StepExecution`s to multiple workers. The dashboard shows workers hitting 15,000 items/second at times; when scaling from 4 to 16 workers, the sum of throughput curves looks sharply higher. Yet overall job completion time drops only from 25 to 23 minutes, PostgreSQL starts waiting on row locks, and one final partition drags on for 7 extra minutes.

The problem lies in how throughput is measured:

- A worker that reads fast does not necessarily write fast.
- Rising `writeCount` does not mean that many **new business records** landed in the database.
- Total rate over a **10-second window** cannot be computed by summing peak throughputs observed at **different instants**.
- Throughput while a worker is actively running excludes partition wait time, startup, retries, queuing, and job finalization.
- The fastest worker does not determine the outcome; the job usually has to wait for the **slowest partition** or the full set of work units to complete.

That is why you need a metrics system that both gives clear visibility into **workers** and reconciles against **`StepExecution`**, **`JobExecution`**, and **committed business outcomes**.

This lesson **"Worker throughput"** belongs to the **Metrics** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The module targets scaling Spring Batch for large data workloads via multi-threaded steps, parallel steps, partitioning, and distributed processing models, while learning how to measure bottlenecks, ensure thread safety, handle retries/restarts, operate jobs, and choose architectures matched to real resources.

After this lesson, you will be able to:

1. Define throughput accurately in terms of **reads, processed items, writer items, database affected rows, committed business keys, bytes**, and observation time.
2. Separate the throughput of a worker process, a worker `StepExecution`, a logical partition, and the entire job.
3. Collect `StepExecution` counts/latency via listeners while understanding the limits of each callback and metric.
4. Create Micrometer/Prometheus metrics with sensible cardinality; read `rate`, `increase`, P95 latency, and time-aligned aggregations.
5. Detect **partition skew, stragglers, idle workers**, retry storms, pool starvation, and database contention.
6. Evaluate scale-out via speedup, efficiency, saturation, and **end-to-end job wall-clock** rather than CPU/thread counts.
7. Measure how retries, redeliveries, restarts, lost ACKs, and idempotent writers affect metric reliability.
8. Design benchmarks, alerts, runbooks, and verification exercises for data correctness after raising concurrency.

**Example context:** Java 17+, Spring Batch 5.2.x, Spring Boot 3.x, Micrometer, Prometheus/Grafana, HikariCP, PostgreSQL. For Spring Batch 6.x/Boot 4.x, check the APIs and built-in metric names of your actual deployment version. Metrics defined in this lesson are **illustrative application metrics**, not claims that all of them are automatically emitted by Spring Batch.

## 2. Throughput Definitions Must Specify Units and Boundaries

Several charts may all read "rows/sec" while measuring completely different things. Before optimizing, agree on **what the numerator is**, **what interval the denominator covers**, **whether commits happened**, and **whether retries are recounted**.

| Metric name | Numerator | Denominator | Explanation |
|---|---|---|---|
| **Read item rate** | Items returned by the reader | Observed seconds | Fast source reads do not prove fast output |
| **Processed item rate** | Items received/processed by the processor | Seconds | May include filtered items; processor need not have side effects |
| **Writer input item rate** | Items passed to `ItemWriter.write` | Seconds | Pre-commit; retries can inflate attempt counts |
| **Step write-count rate** | Delta `StepExecution.writeCount` | Seconds | Follows Batch lifecycle, not actual new DB rows |
| **DB affected-row rate** | Rows actually INSERTed/UPDATEd/DELETEd per SQL/driver | Seconds | UPSERT/trigger/update counts need careful interpretation |
| **Unique committed business-key rate** | Valid new business keys accepted and committed | Seconds | Usually closest to useful throughput in idempotent ETL |
| **Byte throughput** | Bytes read/written at a specific layer | Seconds | Payload bytes differ from WAL, disk, and network bytes |
| **Job end-to-end throughput** | Valid business records across the entire job | Request/job launch to completion | Includes startup, queuing, tail, retries, and finalization per definition |

**These concepts are not interchangeable.** A writer running PostgreSQL `INSERT ... ON CONFLICT DO NOTHING` may receive 500 items and insert 480 rows because 20 keys already exist. `writeCount` may rise by 500 writer items after the chunk, while committed **new rows** are only 480. If those duplicates are legitimate, the job is not broken; the metric simply needs the right name.

### 2.1. Time Windows and Basic Formula

For a monotonically increasing counter `N(t)` measuring **one exact event type**:

\[
R_{\Delta t}=\frac{N(t_2)-N(t_1)}{t_2-t_1}
\]

For example, over 30 seconds a worker `StepExecution`'s `writeCount` grows from 8,000 to 44,000:

\[
R_{\mathrm{step-write}}\approx\frac{44\,000-8\,000}{30}
=1\,200\ \mathrm{items/s}
\]

This is the **step writer-item rate**, not proof that 1,200 new business rows/s were inserted. If a worker retries a rolled-back chunk, `write()` may be called for more items than are recorded after chunk commit. If a process is killed, in-memory metrics not yet scraped can be lost.

### 2.2. Denominator: Which Time Interval Matters?

- **Worker active time:** time the worker is actually executing an assigned execution/partition. Measures worker performance when busy.
- **Partition elapsed time:** from when a partition is assigned/started until its final state, which may include connection waits and retries.
- **Job wall-clock:** from an agreed request/launch milestone to job outcome, which may include scheduling/dispatch/queueing/final aggregation.
- **Cluster allocated time:** total pod/CPU-hours/worker-seconds paid for, including idle time if workers stay up.

A worker might hit 25,000 items/s while active yet stay active for only 10 seconds inside a 2-minute job. Never call 25,000 the average throughput of **the entire job** if workers spend most of the time waiting.

### 2.3. Uneven Item Sizes

100,000 records/s of 100-byte records differs completely from 100,000 records/s of 20 KiB JSON payloads. For I/O-heavy pipelines, measure in parallel:

\[
R_{\mathrm{MiB/s}}=\frac{\Delta\mathrm{bytes}}
{\Delta t\times 1\,048\,576}
\]

Payload sizes before and after compression differ; WAL size includes write amplification plus index/transaction overhead. Always state the measurement layer: **source payload**, **broker payload**, **estimated JDBC row bytes**, or **physical storage/WAL bytes**.

## 3. Worker and Partition Layers in Spring Batch

~~~mermaid
flowchart TB
    M["Manager JobExecution"] --> P["Partitioner / PartitionHandler"]
    P --> R["Request broker (remote partitioning)"]
    R --> A["Worker Pod A"]
    R --> B["Worker Pod B"]
    R --> C["Worker Pod C"]
    A --> SA["Worker StepExecution P0 / P4 / ..."]
    B --> SB["Worker StepExecution P1 / P5 / ..."]
    C --> SC["Worker StepExecution P2 / P6 / ..."]
    SA --> D[(Business DB)]
    SB --> D
    SC --> D
    SA --> J[(Shared JobRepository)]
    SB --> J
    SC --> J
~~~

**A worker is not synonymous with a partition.** One pod may handle multiple `StepExecution`s sequentially or concurrently depending on consumer concurrency. A partition may be **retried** in a different execution after restart while keeping its logical partition name and business range.

| Layer | Identity | Suitable metrics | Caution |
|---|---|---|---|
| Worker process/pod | `workerInstanceId`, pod/container | CPU, heap, GC, threads, pools, processed item rate | Pod IDs churn frequently; avoid unbounded metric labels |
| Worker `StepExecution` | `stepExecutionId`, step name, `JobExecution` | Counts, elapsed, skip/retry/rollback, status | ID is per attempt, distinct from logical partition |
| Logical partition | `partitionName`, input range/bucket, job identity | Expected/actual keys, partition elapsed, skew | Partition names can cause high cardinality in Prometheus |
| Manager `JobExecution` | `jobExecutionId`, `JobInstance` | End-to-end wall time, total unique output | Manager does not automatically track all business commits |
| Cluster/DB | Pools, broker, database | Active worker count, queue age, DB waits, WAL/IO | Shared resource counters cannot automatically be attributed to one job |

### 3.1. Comparing Concurrency Models

- **Sequential step:** one `StepExecution` processes chunks one by one; simplest for attributing delta counts to chunks.
- **Multi-threaded step:** multiple threads process chunks inside the **same `StepExecution`**. Step-scoped readers do **not** automatically become per-thread; instrumentation must avoid races and never assume sequential callbacks.
- **Parallel steps:** multiple independent `StepExecution`s that may contend on the same database.
- **Local partitioning:** each partition gets its own worker `StepExecution` inside one JVM.
- **Remote partitioning:** workers read using their own `ExecutionContext`, requiring a shared `JobRepository` and message transport.
- **Remote chunking:** the manager reads while workers process chunks; "worker read rate" differs because the reader lives on the **manager**.
- **Remote step in Spring Batch 6.x:** running a step in another process does not automatically split it into multiple partitions.

With remote models, **request published/ACK/reply** and **business commit** are distinct milestones. Never treat broker ACK rate as worker business throughput.

## 4. A Numerical Example: Aggregate Rate, Worker Rate, and Tail

Suppose a job has 1,000,000 unique valid records:

| Worker | Valid records processed in illustrative run | Active time | Rate while active |
|---|---:|---:|---:|
| A | 320,000 | 80 s | 4,000 items/s |
| B | 280,000 | 70 s | 4,000 items/s |
| C | 300,000 | 100 s | 3,000 items/s |
| D | 100,000 | 50 s | 2,000 items/s |

The reconciled total is 1,000,000. However:

- **Do not take the arithmetic mean** of the four worker rates and multiply by 4 if workers were active across non-overlapping intervals.
- **Do not sum peaks from different points in time**. To know cluster throughput at instant `t`, sum **each worker's rate over the same window**.
- If job wall-clock is 120 seconds, end-to-end throughput is roughly `1,000,000/120 ≈ 8,333` unique records/s, **not** `4,000+4,000+3,000+2,000 = 13,000` items/s.
- Total active worker-seconds = 300. An efficiency metric per active worker-second is `1,000,000/300 ≈ 3,333` items/s/active-worker-second. That differs from cluster wall rate.

This example uses **hypothetical numbers for learning calculations**, not a measured Spring Batch benchmark. With retries or duplicate rows, total output unique keys can be **smaller** than total writer attempts; adjust the numerator according to your business contract.

### 4.1. Throughput Curve Over Time

~~~text
throughput
 ^             _________
 |        ____/         \____
 |   ____/                    \___
 |__/                              \__
 +------------------------------------> time
    startup   steady   one slow partition
~~~

Near the end of a job, many workers have finished and only one heavy partition remains; aggregate rate drops. That may be a **straggler/tail**, not necessarily a CPU or database bug. Inspect partition sizes, ownership, skew, and actual elapsed times before autoscaling.

## 5. StepExecution Counts: Foundational, Not the Sole Source of Truth

`StepExecution` in Spring Batch tracks counters such as:

- `getReadCount()`: items read by the reader under the step lifecycle.
- `getWriteCount()`: items written per writer contributions recorded by the framework.
- `getFilterCount()`: items filtered by the processor (e.g., returning `null`).
- `getReadSkipCount()`, `getProcessSkipCount()`, `getWriteSkipCount()`.
- `getCommitCount()` and `getRollbackCount()`.
- `getStatus()` (`BatchStatus`) and `getExitStatus()` (`ExitStatus`).

**Counts are scoped to `StepExecution`.** On restart, a logical partition can gain a new execution with its own counters. Summing counts across multiple attempts to count final business records can recount retried work or miss non-transactional side effects. Inspect `JobRepository` and unique business keys together.

### 5.1. `writeCount` Is Not Committed New-Row Count

Within a chunk:

~~~text
Reader:        500 items
Processor:     filters 30 items
Writer:        receives 470 items
SQL:           ON CONFLICT DO NOTHING skips 20 duplicate keys
Business DB:   creates 450 new rows

Expected:
  Spring Batch writeCount may reflect 470 writer items.
  New unique rows for this snapshot = 450.
~~~

With triggers, multi-table writers, JPA flushes, special update counts, stored procedures, or downstream APIs, the gap grows wider. Reconcile outputs/ledgers or use atomic affected-row instrumentation with a clear contract—never label `writeCount` as `business_rows_committed`.

### 5.2. Read via APIs Rather Than Mutating the Repository

In job management code, use `JobExplorer`/`JobRepository` for your version to look up `JobExecution` and `StepExecution`. Read-only metadata table queries in staging help investigations, yet **never directly edit `BATCH_STEP_EXECUTION` to force state**.

Read-only example for the Spring Batch 5.x schema (verify tables/columns for your version):

~~~sql
SELECT STEP_EXECUTION_ID,
       JOB_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT, WRITE_COUNT,
       FILTER_COUNT,
       READ_SKIP_COUNT, PROCESS_SKIP_COUNT, WRITE_SKIP_COUNT,
       COMMIT_COUNT, ROLLBACK_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_EXECUTION_ID;
~~~

**Freshness of numbers:** metadata updates follow lifecycle/transaction/checkpoint cadence; a point-in-time query does not guarantee every worker has committed. Lag, clock skew, or dead workers can leave `STARTED` status until recovery. Never conclude "throughput = 0" just because the table did not change over a short window.

## 6. Three Metric Types: Counter, Timer, and Gauge

| Type | Use for | Do NOT use for |
|---|---|---|
| **Counter** (monotonic within process) | Observed items, retries, errors, completed attempts | Current queue depth, currently active workers |
| **Timer/histogram** | Writer call/chunk/step duration, acquire latency, partition time | Current backlog byte count |
| **Gauge** | Active workers, pending tasks, Hikari active, queue depth/oldest age | Cumulative work processed since system start |

### 6.1. Choosing Non-Misleading Metric Names

An application metric set might use:

~~~text
batch.worker.writer.calls
batch.worker.writer.items.attempted
batch.worker.chunk.writer.items.observed
batch.worker.step.duration
batch.worker.chunk.duration
batch.worker.step.errors
batch.worker.active.executions
batch.worker.partition.queue.age
batch.business.unique.keys.committed
~~~

These are **suggested metric names**, not a list automatically emitted by Spring Batch. With Prometheus, Micrometer typically converts names into `batch_worker_writer_items_attempted_total`, `batch_worker_step_duration_seconds_count`, or corresponding histograms/summaries depending on registry and distribution settings. **Inspect the live `/actuator/prometheus` endpoint** rather than guessing exported names from code.

### 6.2. Counters Do Not Erase Retries

If a writer is invoked for 100 items, then the transaction rolls back and retries, `writer.items.attempted` can increment by 200 before a single result commits. That counter helps spot **wasted work**, not the committed business rate.

If metrics live only in process memory, a pod crash loses increments not yet scraped by Prometheus. Thus, business reconciliation/ledgers are the source of truth for correctness, while telemetry provides **best-effort** visibility.

## 7. Measuring Post-Chunk Throughput with Micrometer

A basic design for a **worker step processing chunks sequentially per `StepExecution`** can use `StepExecutionListener` and `ChunkListener`. The listener below measures:

- `writeCount` delta after each **successfully completed chunk** in the Spring Batch lifecycle.
- Elapsed time from `beforeStep` to `afterStep` for each attempt reaching its final callback.
- Chunks reporting errors; do not call these "lost records."

### 7.1. Worker Listener

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.batch.core.BatchStatus;
import org.springframework.batch.core.ChunkListener;
import org.springframework.batch.core.ExitStatus;
import org.springframework.batch.core.StepExecution;
import org.springframework.batch.core.StepExecutionListener;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.stereotype.Component;

@Component
public class WorkerThroughputMetricsListener
        implements StepExecutionListener, ChunkListener {

    private final MeterRegistry registry;
    private final ConcurrentMap<Long, Long> startedNanos =
            new ConcurrentHashMap<>();
    private final ConcurrentMap<Long, Long> lastWriteCount =
            new ConcurrentHashMap<>();
    private final Counter observedWriterItems;
    private final Counter chunkErrors;

    public WorkerThroughputMetricsListener(MeterRegistry registry) {
        this.registry = registry;
        this.observedWriterItems = Counter.builder(
                "batch.worker.chunk.writer.items.observed")
                .tag("role", "event-worker")
                .register(registry);
        this.chunkErrors = Counter.builder(
                "batch.worker.chunk.errors")
                .tag("role", "event-worker")
                .register(registry);
    }

    @Override
    public void beforeStep(StepExecution execution) {
        Long id = execution.getId();
        if (id != null) {
            startedNanos.put(id, System.nanoTime());
            lastWriteCount.put(id, 0L);
        }
    }

    @Override
    public void afterChunk(ChunkContext context) {
        StepExecution execution =
                context.getStepContext().getStepExecution();
        Long id = execution.getId();
        if (id == null) {
            return;
        }
        long current = execution.getWriteCount();
        Long previous = lastWriteCount.put(id, current);
        if (previous != null && current > previous) {
            observedWriterItems.increment(current - previous);
        }
    }

    @Override
    public void afterChunkError(ChunkContext context) {
        chunkErrors.increment();
    }

    @Override
    public ExitStatus afterStep(StepExecution execution) {
        Long id = execution.getId();
        if (id != null) {
            Long started = startedNanos.remove(id);
            lastWriteCount.remove(id);
            if (started != null) {
                registry.timer(
                        "batch.worker.step.duration",
                        "role", "event-worker",
                        "result", statusTag(execution.getStatus()))
                        .record(System.nanoTime() - started,
                                TimeUnit.NANOSECONDS);
            }
        }
        return null; // Do not override existing ExitStatus.
    }

    private static String statusTag(BatchStatus status) {
        return status == BatchStatus.COMPLETED
                ? "completed" : "not_completed";
    }
}
~~~

This is **illustrative instrumentation for sequential chunks per `StepExecution`**. `afterChunk` runs when a chunk succeeds in the transaction lifecycle; delta `getWriteCount` measures **writer items recorded on `StepExecution`**, not newly created DB rows. With **multi-threaded chunks in the same `StepExecution`**, two callbacks can run concurrently and naive `getWriteCount()/put()` does not guarantee exact deltas; use atomic synchronization/snapshots or instrument **per-chunk contributions** under that concurrency model, with dedicated race tests.

**Other limitations:** if a worker process dies right before `afterChunk` or `afterStep`, in-JVM metrics may lag; if a process crashes after the business DB committed, instrumentation alone cannot confirm data accuracy. If a `StepExecution` already starts with checkpointed counts under a specialized restart flow, verify the initial delta baseline; tests must ensure progress is not recounted.

### 7.2. Registering the Listener on the Worker Step

~~~java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.transaction.PlatformTransactionManager;

// Inside a @Configuration class with dependency beans provided:
@Bean
public Step eventWorkerStep(
        JobRepository jobRepository,
        PlatformTransactionManager businessTransactionManager,
        ItemReader<SourceEvent> reader,
        ItemWriter<SourceEvent> writer,
        WorkerThroughputMetricsListener metricsListener) {

    return new StepBuilder("eventWorkerStep", jobRepository)
            .<SourceEvent, SourceEvent>chunk(
                    500, businessTransactionManager)
            .reader(reader)
            .writer(writer)
            .listener((StepExecutionListener) metricsListener)
            .listener((ChunkListener) metricsListener)
            .build();
}
~~~

`SourceEvent` is an application-defined DTO/record. The snippet above is only a **wiring snippet**; you still need reader, writer, datasource, and `Job`/manager/worker topology beans. If the reader also implements `ItemStream` for checkpointing, ensure Spring Batch sees the proper interface/lifecycle—especially with scoped proxies, register the reader as `ItemStreamReader`/an appropriate concrete type instead of hiding it behind too generic a bean type. With worker partitioning, the reader should late-bind `ExecutionContext` via `@StepScope` and never share mutable cursors across executions.

### 7.3. Never Tag Partition IDs as Unbounded Metric Labels

A remote `StepExecution` may be named `eventWorkerStep:partition-0042`; using the raw step name as a Prometheus tag creates hundreds of new time series per job. In the example, `role=event-worker` has a fixed set of values. Keep `jobExecutionId`, `stepExecutionId`, `partitionName`, and `workerInstanceId` in **structured logs/traces**, or use a dedicated event/metadata-store detail dashboard.

To compare throughput by job/step, use a **logical job/worker step name** tag with bounded cardinality rather than blindly using full partition-qualified step names.

## 8. Measuring Writer Call Latency Without Calling It Committed Throughput

In JDBC write jobs, `ItemWriter.write(...)` may call `executeBatch()` and return **before transaction commit**. In JPA, `EntityManager.flush()` can execute SQL while the transaction can still roll back. With remote workers, message ACKs and metadata updates introduce further boundaries.

A small decorator to time the writer method:

~~~java
import java.util.concurrent.TimeUnit;
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import org.springframework.batch.item.ItemWriter;

public final class TimedItemWriter<T> implements ItemWriter<T> {

    private final ItemWriter<T> delegate;
    private final Counter attemptedItems;
    private final Timer callTimer;

    public TimedItemWriter(
            ItemWriter<T> delegate, MeterRegistry registry) {
        this.delegate = delegate;
        this.attemptedItems = Counter.builder(
                "batch.worker.writer.items.attempted")
                .tag("role", "event-worker")
                .register(registry);
        this.callTimer = Timer.builder(
                "batch.worker.writer.call.duration")
                .tag("role", "event-worker")
                .description("Latency of ItemWriter.write call")
                .register(registry);
    }

    @Override
    public void write(org.springframework.batch.item.Chunk<? extends T> chunk)
            throws Exception {
        attemptedItems.increment(chunk.size());

        long start = System.nanoTime();
        try {
            delegate.write(chunk);
        } finally {
            callTimer.record(System.nanoTime() - start,
                    TimeUnit.NANOSECONDS);
        }
    }
}
~~~

**Notes:**

- `items.attempted` can increment multiple times for the same items during retries/rollbacks.
- The timer measures both **successful and failed** writer calls; you can add an error counter/classification.
- This decorator **only implements `ItemWriter`**. If the delegate also implements `ItemStream`, the wrapper can hide `ItemStream` lifecycle methods; forward `open/update/close` or register the delegate properly with the framework.
- If workers share a concurrent singleton writer, verify thread safety of the **delegate**—do not assume the wrapper makes it thread-safe.
- `writer.call.duration` is **not** `business.commit.duration`. Measuring commits requires appropriate transaction hooks/metrics, and measuring business output requires inspecting the **committed database**.

### 8.1. Moments When "Success" Can Be Recorded

~~~mermaid
sequenceDiagram
    participant W as ItemWriter
    participant D as Business database
    participant J as JobRepository
    participant B as Broker
    W->>D: JDBC batch SQL
    D-->>W: executeBatch returns
    Note over W,D: Writer-call timer stops here
    W->>D: COMMIT chunk transaction
    D-->>W: Commit acknowledged
    Note over W,D: Business output per transaction policy
    W->>J: Metadata/checkpoint per lifecycle
    W-->>B: Reply / ACK per transport
~~~

Ordering among business commit, metadata persistence, and ACK **depends on topology and transaction managers**; the diagram highlights milestones to distinguish, not a guaranteed ordering across all configurations. When the business DB and `JobRepository` share a local transaction, part of these milestones may be atomic; across separate DBs/brokers, there is no automatic atomicity.

## 9. A Business Ledger for Measuring "Committed Correctly" Instead of Writer Attempts

Suppose the source provides an immutable snapshot of events. The writer persists results into a table with a **unique business key**:

~~~sql
CREATE TABLE source_events (
    snapshot_key VARCHAR(80) NOT NULL,
    event_id     BIGINT NOT NULL,
    tenant_id    VARCHAR(64) NOT NULL,
    amount_cents BIGINT NOT NULL,
    PRIMARY KEY (snapshot_key, event_id)
);

CREATE TABLE processed_events (
    snapshot_key VARCHAR(80) NOT NULL,
    event_id     BIGINT NOT NULL,
    tenant_id    VARCHAR(64) NOT NULL,
    amount_cents BIGINT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (snapshot_key, event_id)
);
~~~

Each `(snapshot_key,event_id)` is one logical business record. If items can be replayed:

~~~sql
INSERT INTO processed_events
    (snapshot_key, event_id, tenant_id, amount_cents)
VALUES (:snapshotKey, :eventId, :tenantId, :amountCents)
ON CONFLICT (snapshot_key, event_id) DO NOTHING;
~~~

In PostgreSQL, `DO NOTHING` causes duplicate inserts to affect 0 rows; the DB does not add another output key. **However**, if the same key arrives with a different amount, `DO NOTHING` masks the payload conflict. In production, enforce an immutable snapshot, checksum/version policies, and detection/quarantine when keys are improperly reused.

### 9.1. Reconciling Unique Business Keys

~~~sql
SELECT count(*) AS committed_unique_keys,
       sum(amount_cents) AS committed_amount
FROM processed_events
WHERE snapshot_key = :snapshotKey;
~~~

With the primary key above, `count(*)` equals unique `event_id`s in the snapshot. Without a uniqueness constraint, you must check for duplicates as well.

Use a **fixed input snapshot** to compute expected outputs:

~~~sql
-- Present in input but missing from output:
SELECT event_id, tenant_id, amount_cents
FROM source_events
WHERE snapshot_key = :snapshotKey
EXCEPT
SELECT event_id, tenant_id, amount_cents
FROM processed_events
WHERE snapshot_key = :snapshotKey;
~~~

~~~sql
-- Output not matching input:
SELECT event_id, tenant_id, amount_cents
FROM processed_events
WHERE snapshot_key = :snapshotKey
EXCEPT
SELECT event_id, tenant_id, amount_cents
FROM source_events
WHERE snapshot_key = :snapshotKey;
~~~

Both sets being empty is a strong check for this illustrative **identity** transform. When a processor transforms or filters, compare against the **expected transformed dataset** rather than raw input. `EXCEPT` uses set semantics; without unique constraints, check multiplicity separately.

### 9.2. Calculating Useful Completion Rate

For a single snapshot, when a dashboard polls counts at `t_1` and `t_2`:

\[
R_{\mathrm{new\ keys}}\approx
\frac{C(t_2)-C(t_1)}{t_2-t_1}
\]

This is a **polling-based estimate on the output table**, valid when the output set grows monotonically, no deletes/overwrites alter counts, and no other job writes to the same snapshot. Never run `COUNT(*)` over huge tables every few seconds in production just for a dashboard: use transactional audit tables/counters, change streams, or budgeted scheduled aggregations.

### 9.3. Even Post-Commit Metrics Have Limits

You can register a transaction synchronization `afterCommit` callback to increment a counter **after the business DB transaction commits**, yet:

- An in-process callback will not run if the process dies immediately after DB commit.
- A writer chunk may contain many `DO NOTHING` duplicates, so `Chunk.size()` does not reveal new rows.
- The callback does not prove a broker, metadata store, or other resource committed.
- Exporters/scrapers can still drop increments during a crash window.

**Therefore, the business ledger/output is the source of truth for correctness; post-commit metrics only support near-real-time visibility.** When accounting precision is required, write to a ledger/event table inside the same transaction as business state and aggregate later rather than relying on an in-memory Micrometer counter as a ledger.

## 10. Prometheus: Computing Rates Correctly Across Counters and Pod Restarts

Prometheus is a common choice with Spring Boot Micrometer/Actuator. If custom counter `batch.worker.chunk.writer.items.observed` exports as `batch_worker_chunk_writer_items_observed_total`, query rate with:

~~~promql
sum(
  rate(batch_worker_chunk_writer_items_observed_total[5m])
)
~~~

**Verify exact Prometheus metric names on the live endpoint**, depending on registry naming conventions. This query measures **writer-item deltas observed at the chunk callback**, not the committed new business-key rate.

### 10.1. Time-Aligned Aggregation

With `role` and `instance` labels:

~~~promql
sum by (role) (
  rate(batch_worker_chunk_writer_items_observed_total[5m])
)
~~~

`rate` calculates counter change over the same window while handling counter resets on process restarts per Prometheus's algorithm. Then `sum` adds values **over the same time interval** across instances. Do not write:

~~~promql
rate(
  sum(batch_worker_chunk_writer_items_observed_total)[5m]
)
~~~

as an equivalent: summing counters across pods before taking `rate` lets counter resets, pod churn, and appearing/disappearing series corrupt the calculation. In fact, PromQL requires subquery syntax for range selectors on expressions; **apply `rate` at the series level first, then aggregate**.

### 10.2. Step-Completion Counters Do Not Plot Smoothly

If you only increment `batch.worker.step.items.written` **after the step completes**, the chart shows a spike at finish and stays 0 while running. It does not reflect the instantaneous throughput of a worker running for 60 minutes.

To see progress while running, use:

- Counters incremented after each successful chunk, with the caveats in section 7.
- Per-attempt reader/writer instrumentation to see stage rates (properly labeled).
- Business ledger/outbox metrics updated post-commit to track accepted outcomes.
- Periodic `StepExecution` snapshots paired with checkpoints, without guessing rates from timestamp-less deltas.

### 10.3. Counters, Gauges, and Histograms in PromQL

A few illustrative queries (after verifying metric names):

~~~promql
# Writer items observed over 15 minutes:
sum(increase(batch_worker_chunk_writer_items_observed_total[15m]))

# Writer attempt rate per role:
sum by (role) (
  rate(batch_worker_writer_items_attempted_total[5m])
)

# Active worker executions (if this gauge exists):
sum(batch_worker_active_executions)
~~~

P95 writer-call duration histogram:

~~~promql
histogram_quantile(
  0.95,
  sum by (le, role) (
    rate(batch_worker_writer_call_duration_seconds_bucket[5m])
  )
)
~~~

**Precondition:** the `Timer` metric must be configured to export appropriate histogram buckets; with only count/sum, `_bucket` may not exist. Never substitute average latency for P95. With Micrometer `Timer`s, time units and `_seconds` suffixes depend on the exporter; confirm via a live scrape.

### 10.4. Understand Data Loss Boundaries on Pod Crashes

Suppose a worker commits 100,000 business events and then dies before the next scrape. Prometheus may never see all local counter increments. After restart, the new counter starts at 0. `rate` handles resets **on the samples it saw**—it cannot recover increments that were never scraped.

Therefore:

- Use counters for **trend observation and alerting**.
- Use business output tables, ledgers, and `JobRepository` for **exact reconciliation**.
- For pods shorter-lived than the scrape interval, consider push/OTLP/export strategies suited to your architecture, while never treating any exporter as an absolute source of truth across crashes.

### 10.5. Avoid High-Cardinality Tags

Do not use:

~~~text
requestId, eventId, jobExecutionId,
stepExecutionId, partitionName with thousands of values,
arbitrary fileName, raw SQL, input path
~~~

as Prometheus tags per item/attempt. Those fields belong in **structured logs/traces or audit tables** with proper retention and access controls. Keep tags stable: `jobName`/logical `stepRole`, environment, worker role, status category, pool name, retryable error class.

`workerInstanceId`/pod name can work on short-term debug dashboards, yet pod churn inflates series. When comparing worker processes, use platform labels with suitable retention/aggregation policies and avoid combining them with execution/partition IDs on every metric.

## 11. What Should a "Worker Throughput Dashboard" Contain?

A useful dashboard is more than one giant "records/s" number. Organize it along a job's path:

| Area | Chart/metric | Purpose |
|---|---|---|
| **Ingress & dispatch** | Job arrivals, partition requests, broker queue age | Is work waiting before reaching workers? |
| **Worker active** | Active worker executions, active pods/threads | How many worker slots are truly busy? |
| **Read/processor** | Read rate, filter rate, process latency | Is the bottleneck input I/O or CPU? |
| **Writer/commit** | Writer attempts/s, successful-chunk item delta/s, writer-call P95, commit latency | Are DB writes slow? |
| **Business result** | New unique committed business keys/s, reconciliation mismatches | **Useful** throughput |
| **Retry/failures** | Rollbacks, retries, skips, deadlocks, failed partitions | Are we reprocessing the same data? |
| **Partition tail** | Active/completed partitions, P95/max partition elapsed | Is there a straggler? |
| **Resources** | Hikari pending, DB lock/WAL/IO, GC/CPU, broker redelivery | What is capping scale? |
| **SLO** | Time-to-first-chunk, job wall-clock, deadline misses | Are users getting results on time? |

A chart where writer attempts/s jumps while committed unique keys/s stays flat is a **red flag for investigation**: duplicate delivery, retries, `DO NOTHING`, rollbacks, or missing idempotency may be keeping the app busy without producing new output.

### 11.1. Relationships Among Rates

In a simple pipeline with no retries:

~~~text
read items
   ├─ filtered / skipped
   └─ items to writer
          ├─ duplicate / unchanged result
          └─ new committed business output
~~~

If you see `read_rate > write_rate`, check filtering/skipping and backpressure rather than automatically assuming the writer is stuck. If `writer_attempt_rate > read_rate` at some instant, the rates may span **different windows** or writer retries may be generating extra attempts.

### 11.2. Distinguish Instantaneous and Cumulative Views

- **Instantaneous (rolling window):** reveals bursts, stalls, backpressure, and recovery.
- **Cumulative per step:** reveals total read/write/skip/commit counts and completion progress.
- **Cumulative per business snapshot:** shows how many unique keys have been accepted.
- **Job-level wall-clock:** shows whether the pipeline meets its end-to-end SLA.

Never read an upward-sloping cumulative counter as rising throughput without taking `rate`. An always-increasing counter does **not** mean speed is increasing.

## 12. Partition Skew: A Slow Worker Does Not Necessarily Mean Weak CPU

In remote partitioning, `Partitioner` produces a set of work units. Two partitions with neighboring IDs do **not** guarantee equal row counts or durations if data has gaps, varying payload sizes, or one partition hits hot customers.

~~~mermaid
gantt
    title Worker execution durations - illustration
    dateFormat  X
    axisFormat %s
    section Worker A
    P0 : 0, 40
    P4 : 40, 85
    section Worker B
    P1 : 0, 42
    P5 : 42, 90
    section Worker C
    P2 : 0, 120
    section Worker D
    P3 : 0, 35
    P6 : 35, 76
~~~

This Gantt chart is a **hypothetical timeline**. Worker C holds partition P2 longer; other workers finish by 76–90 seconds, yet the job must wait until 120 seconds. Here, the **job tail** is a load-distribution issue, not just average rate.

### 12.1. Signs of Skew

- P50 partition finishes in 30 seconds while P99/max takes 180 seconds.
- One worker has low `readCount` yet high step duration: expensive items, DB locks, or I/O.
- Other workers sit mostly idle while **one huge partition** remains.
- Partitions have similar row counts yet wildly different processed bytes, SQL complexity, or external API latency.
- A few tenant/customer keys span multiple partitions and cause lock contention.

### 12.2. Computing Skew Metrics

For `k` completed partitions with durations `T_i`:

\[
T_{\mathrm{mean}}=\frac{1}{k}\sum_{i=1}^{k}T_i,\qquad
\mathrm{skewRatio}=\frac{\max_i T_i}{\mathrm{median}(T_i)}
\]

`max/median` gives a tail signal, though it is not a mandatory Spring Batch standard metric. If one partition has 100× more business rows than another, comparing raw duration is **unfair**; report `duration/unique-record`, payload bytes, retry counts, and resource waits too. With few partitions, P99 estimates are unstable; report **max** and actual distributions.

### 12.3. A Partition Unit Must Preserve Correctness Across Restarts

To reduce skew, you can:

1. Split partitions into smaller ranges, without creating millions of `StepExecution`s that overload metadata or the broker.
2. Partition by estimated weight (row counts/bytes/tenant complexity) instead of raw ID intervals.
3. Use dynamic work claiming at an appropriate design layer while preserving logical work IDs and idempotency.
4. Avoid having two partitions update the same hot aggregate key when you can shard by **write ownership**.
5. Measure cost on the **same immutable snapshot**, analyzing skew before changing the partition plan.

**Critically important:** a failed job needing restart usually relies on **saved partition names, `ExecutionContext`, and checkpoints**. Never change `gridSize`/partition plan mid-run and assume restart will continue cleanly. Re-partitioning requires an explicit migration/reconciliation policy.

### 12.4. Distinguish a Slow Partition from a Slow Worker

If partition P7 is always slow regardless of which pod runs it, the culprit is likely P7's data or hot keys. If every partition running on pod B is slow, check node throttling, GC, network, differing DB connection pool config, or consumer setup. Log/trace:

~~~text
jobExecutionId, stepExecutionId, partitionName,
workerInstanceId, inputRange, inputRows, inputBytes,
stepStartedAt, firstChunkAt, stepEndedAt,
readCount, writeCount, retryCount,
poolWaitMs, dbLockWaitMs, errorCategory
~~~

Do not push all those IDs into Prometheus labels; keep detailed correlation in logs/traces or operational/test audit tables.

## 13. Worker Utilization: Busy Processing or Just Waiting?

**Utilization** has at least three meanings:

1. **Allocated utilization:** worker pod/process has allocated resources and holds an assigned `StepExecution`.
2. **CPU utilization:** CPU actually computing relative to quota/cores.
3. **Useful utilization:** time spent producing valid work rather than sitting idle, retrying, or waiting.

A pod at 5% CPU with one `STARTED` worker and Hikari active connections = 1 may be **blocked on a DB row lock**, not "free to take more jobs."

### 13.1. Worker Active Count

Suggested metrics:

~~~text
batch.worker.active.executions{role="event-worker"} = 0..N
batch.worker.pending.assignments{role="event-worker"} = ...
batch.worker.idle.slots{role="event-worker"} = ...
~~~

Update these gauges when `StepExecution` starts/finishes/fails and upon process restarts; cross-check against broker consumer state/`JobRepository` because a pod can crash before its decrement callback runs. An in-memory gauge on a dead pod vanishes and does not reflect an execution still `STARTED` in the repository.

### 13.2. Capacity-Slot Utilization Formula

If a cluster has `C` worker slots observed over interval `T`:

\[
U_{\mathrm{slot}}=
\frac{\int_0^T A(t)\,dt}{C\,T}
\]

`A(t)` is the number of active slots at time `t`; `0 \le U_{\mathrm{slot}}\le 1` when consistently defined. This measures **slot occupancy**, not CPU utilization or committed business effect rate.

If autoscaling varies `C(t)` over time, replace the denominator with `\int_0^T C(t)\,dt` to reflect actual allocated slot-seconds instead of assuming one fixed worker count across the run.

### 13.3. A Worker with Multiple Concurrent Executions

For example, a worker pod has 4 consumer threads while its JDBC pool max is 2; if each execution needs at least one connection for its transaction and the reader holds another connection, 4 active `StepExecution`s simply leave threads **waiting on the pool**. As a result:

- Active executions rise while CPU stays low.
- Hikari pending and acquire P95 climb.
- Throughput stalls or drops.
- When hitting hot tenants/keys, lock waits worsen the slowdown.

Do not assume "CPU is low so let's raise consumer concurrency." Find the **real bottleneck** across pools, DB, broker, and downstream services.

## 14. Pinpointing Bottlenecks with Parallel Metric Signals

A standalone `worker throughput` number cannot explain "why is it slow." Place rates alongside latencies and resource waits:

| Symptom | Data to inspect | Primary possibility |
|---|---|---|
| Low read rate, idle writer | Source query P95, network/read I/O, reader connections | Source scan or reader bottleneck |
| Low process rate, high CPU | CPU profiles, allocations, GC, processor latency | CPU/serialization/validation |
| High writer-call P95, DB `Lock` waits rising | `pg_blocking_pids`, transaction age, hot keys | Row lock contention |
| High writer-call P95, DB WAL/IO saturation | WAL write/sync, disk latency, commit count | DB storage/commit bottleneck |
| Hikari pending rising, low DB CPU | Pool acquire time, cursor holds, `REQUIRES_NEW` | Pool starvation / long transactions |
| Broker queue age rising, workers idle | Consumer count, routing, subscriptions, serialization | Worker readiness / transport |
| Retry/error rate rising, committed unique rate flat | Exceptions, rollbacks/skips, duplicate checks | Wasted work / retry storm |
| All partitions fast except one | Partition bytes/rows, DB hotspots, max duration | Skew / straggler |
| CPU throttling rises when scaling replicas | K8s CPU quotas / node pressure, GC | Pod scheduling / CPU limits |

### 14.1. HikariCP Is a Key Throughput Signal

Monitor at minimum:

~~~text
hikaricp.connections.active
hikaricp.connections.idle
hikaricp.connections.pending
hikaricp.connections.acquire
hikaricp.connections.usage
~~~

Exported names vary by registry. In Prometheus metrics, dots usually become underscores, and Timers carry `_seconds` or `_seconds_count/_sum` suffixes. Inspect the endpoint in your live environment.

If `pending > 0` persists and `acquire P95` climbs:

- Connections may be held by cursor readers or long transactions.
- Nested `REQUIRES_NEW` transactions may borrow extra connections.
- One worker process may open multiple pools (business + metadata) with separate budgets.
- The database has lock waits; enlarging the pool just queues more transactions behind the same row.

**Connection pool size is not "optimal worker count."** With remote partitioning, sum pools across all replicas, including rolling deployment surges.

### 14.2. PostgreSQL Database Signals

Read-only query to inspect wait events:

~~~sql
SELECT state,
       wait_event_type,
       wait_event,
       count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY state, wait_event_type, wait_event
ORDER BY sessions DESC;
~~~

When suspecting row lock blockers:

~~~sql
SELECT pid, application_name, wait_event_type, wait_event,
       pg_blocking_pids(pid) AS blockers,
       now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND cardinality(pg_blocking_pids(pid)) > 0;
~~~

`transaction_age` is not exact lock-wait duration. PostgreSQL may report waiting on `transactionid` rather than an immediately obvious row lock; combine SQL, traces, and DBA logs to identify the hot key.

To monitor WAL (on PostgreSQL versions supporting `pg_stat_wal` and these fields):

~~~sql
SELECT wal_records, wal_fpi, wal_bytes,
       wal_write, wal_sync, wal_write_time, wal_sync_time,
       stats_reset
FROM pg_stat_wal;
~~~

These counters span the **entire PostgreSQL instance**, not an individual worker. `wal_write_time`/`wal_sync_time` are useful only if timing collection is enabled for your version/configuration. Take deltas between two points in time, account for other workloads sharing the DB, and do not confuse WAL bytes with payload bytes.

### 14.3. Fewer Workers Sometimes Yield Higher Throughput

If 16 workers concurrently update a single summary row, PostgreSQL must serialize those transactions. Scaling down to 4 workers can:

- Shrink lock queues.
- Shorten transaction and connection hold times.
- Cut deadlocks and retries.
- Increase committed unique outcomes per CPU-second.

Benchmarks must compare **wall-clock and output correctness** on the same workload—never pick the setup with the highest active execution count blindly.

## 15. Broker and Metadata Can Also Cap Worker Throughput

A worker seeing no requests or waiting to load `StepExecution` from the repository can show zero read/write rate even when the business DB is completely healthy.

### 15.1. Dissecting the Remote Partitioning Pipeline

~~~text
manager creates partitions
  -> JobRepository persists StepExecutions
  -> broker accepts request messages
  -> consumer receives request
  -> worker loads StepExecution
  -> reader starts reading business data
  -> writer/chunk transactions commit
  -> worker metadata/reply reaches manager
  -> manager aggregates final job status
~~~

Capture timestamps:

- `partitionCreatedAt`, `requestPublishedAt`.
- `requestReceivedAt`, `workerStepStartedAt`.
- `firstChunkAt`, `lastChunkAt`.
- `workerStepFinishedAt`, `replyReceivedAt`, `managerAggregatedAt`.

**Never subtract `System.nanoTime()` values from two different JVMs.** For cross-process durations, use synchronized timestamps/tracing or centralized observability; reserve `nanoTime` for intervals within the same process.

### 15.2. Queue Age and Prefetch

A broker holding 1,000 queued messages while only 10 workers are active does not automatically mean the writer is slow: consumer concurrency/prefetch may be low, routing may be misconfigured, or workers may not be subscribed yet. Conversely, overly high prefetch can **hide backlog inside consumers**, making broker queue depth look low while worker memory and in-flight work balloon.

Measure at least: **queue age, ready messages, unacked/in-flight, consumer count, redelivery rate, worker active executions**. RabbitMQ, Kafka, and JMS each have distinct semantics; never equate broker `ACK` with "DB committed" without an explicit contract.

### 15.3. JobRepository Throughput

A manager can create too many tiny partitions so that `StepExecution` metadata updates and request/reply traffic outweigh parallelism gains. Splitting 1 million rows into **100,000 partitions** can spend more effort creating executions than processing data. Benchmark the trade-off between **partition granularity** and:

- Metadata database writes, locks, and connection pools.
- Broker request/reply throughput.
- Worker startup and context initialization.
- Job/step restart and aggregation overhead.
- Tail skew and load balancing.

Do not slice partitions "as small as possible" if every unit of work triggers heavy round trips and metadata transactions.

## 16. Scale-Out: Speedup and Efficiency Only Hold for Equivalent Data

With the same immutable input snapshot, equivalently reset/prepared output state, and identical correctness requirements:

\[
S(N)=\frac{T(1)}{T(N)},\qquad
E(N)=\frac{S(N)}{N}
\]

Where `T(N)` is **job wall-clock** using `N` worker slots (or another consistent definition of `N`) and `T(1)` is the single-slot baseline. You can compute the equivalent from throughput provided the numerator is the same **unique committed records** over equivalent windows.

### 16.1. Hypothetical Speedup Example

| Worker slots | Job time | Speedup | Efficiency |
|---|---:|---:|---:|
| 1 | 80 min | 1.00× | 100% |
| 2 | 42 min | 1.90× | 95% |
| 4 | 23 min | 3.48× | 87% |
| 8 | 15 min | 5.33× | 67% |
| 16 | 13 min | 6.15× | 38% |

This is an **illustrative table**, not an actual benchmark. Diminishing speedup can stem from serial overhead, DB I/O/WAL, pools/locks, partition skew, metadata overhead, or startup/coordination.

**Never claim 16 workers are 16× faster** just because there are 16 pods. In this example, 16 workers cut time from 80 to 13 minutes—only ~6.15× speedup, at ~38% slot efficiency.

### 16.2. Worker Throughput vs. Job Throughput

If active aggregate throughput scales nearly linearly from 1→8 workers while **job wall-clock** barely budges, check:

- Startup, connection, and broker dispatch overhead.
- Partition tail after most workers have gone idle.
- Final aggregation or single-threaded report/merge steps.
- Overlap and duplicate work during retries.
- Work concentrated on a subset of partitions while remaining workers have nothing to do.
- Slow end-to-end downstream consumers even after the writer finishes.

For short jobs, startup/warm-up dominates; for long jobs, DB saturation and tail skew usually dominate. Measure both **time-to-first-chunk** and **job-complete** when SLAs require it.

### 16.3. Cost Efficiency

When workers run on Kubernetes or cloud infrastructure, you can add:

\[
\mathrm{cost\ efficiency} =
\frac{\mathrm{unique\ business\ outcomes}}
{\mathrm{allocated\ CPU\!-\!hours\ or\ cost}}
\]

A setup that finishes 8% faster while using twice as many pods may have worse cost efficiency. Yet if meeting a hard deadline is mandatory, higher cost can be the right trade-off. Always compare **throughput, correctness, tail latency, and cost** on the same workload.

## 17. Worker Throughput Ties Directly to Backpressure

If a producer emits 15,000 work units/second while the cluster commits only 10,000 business outcomes/second, backlog grows by roughly 5,000/second without throttling (assuming consistent units and no drops/expiry). **An unbounded queue cannot solve this**.

~~~mermaid
flowchart LR
    A["Producer / manager"] --> Q["Durable bounded backlog"]
    Q --> W["Worker concurrency limit"]
    W --> DB[(DB / downstream)]
    DB -.-> M["Throughput + latency + pressure metrics"]
    M -.-> W
    M -.-> Q
    M -.-> A
~~~

### 17.1. Actions When Downstream Saturates

- Lower **consumer concurrency/prefetch** so the broker retains pending work instead of pulling it into worker memory.
- Cap **manager partition dispatch/in-flight requests** to real capacity.
- Pause producers/pollers or reject/delay *new job requests* per contract.
- Let active chunks commit/roll back cleanly rather than killing the cluster during DB locks.
- Use bounded retries with backoff/jitter; never let retry storms boost attempted throughput while crushing useful throughput.
- Size active budgets from real DB/worker telemetry, not `gridSize` or `maximumPoolSize` alone.

### 17.2. Metrics Guiding Admission Control

An illustrative policy can transition across:

~~~text
NORMAL:
    queue age low
    committed rate rises when adding workers
    DB pool pending low

DEGRADED:
    writer/commit P95 rising
    DB lock/WAL/IO or pool pending saturated
    committed rate stops growing despite more active workers

RAMP_UP:
    after recovery, open admission gradually
    re-observe rate + P95 + queue age
~~~

Add **hysteresis/cooldown** to avoid flapping when metrics oscillate near thresholds. If multiple API/manager pods scale independently, synchronized ramp-up can cause a thundering herd; enforce cluster-wide caps via a shared admission budget.

**Never kill a running `StepExecution` to "optimize rate" without stop/restart/idempotency design.** Backpressure primarily throttles **newly accepted or dispatched work**, while in-flight work needs proper lifecycle recovery.

## 18. How Retries, Rollbacks, and Restarts Create "Phantom" Throughput

In distributed systems, an item may be **attempted multiple times** while being allowed to produce only one business effect. Key events:

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Business DB
    participant J as JobRepository
    M->>B: Send partition request
    B->>W: Deliver request
    W->>D: Writer batch SQL
    D-->>W: COMMIT succeeds
    Note over W,J: Worker disconnects/crashes before metadata or reply
    W--xJ: Progress not fully updated
    B->>W: Request redelivery / restart
    W->>D: Replay same business keys
    D-->>W: Idempotent conflict / no-op
    W->>J: Complete per recovery contract
~~~

On the first pass, the business DB committed `500` rows. On the second pass, the writer may be called again with the same `500` items; `writeCount`/attempted metrics rise, while **new unique keys** do not. Conversely, if a writer performs `account.balance = balance + delta` **without** an event ledger or idempotency guard, replay can **double** business output for unchanged input.

### 18.1. Four Counter Categories to Keep Separate

| Count | Example | Purpose |
|---|---|---|
| **Attempts** | 1,000 initial items + 500 replayed items = 1,500 writer attempts | Measure retry overhead |
| **Step `writeCount`** | Per chunk contributions of each `StepExecution` | Track Batch progress |
| **DB affected rows** | 1,000 first time, 0 on replay no-op | Understand SQL side effects |
| **Unique business outcomes** | Exact 1,000 keys | Prove business correctness |

Never sum `writeCount` across all `StepExecution`s and call it total unique output when a job restarted multiple times. A new step execution is an **attempt/run**, not a new business identity.

### 18.2. Metrics After a Worker Crash

When a pod dies, unscraped timers/counters vanish. `StepExecution` metadata may also lag behind the last chunk when the business DB uses a separate transaction manager. Thus, an "unusually low metric rate" does not necessarily mean the database lost data.

When diagnosing:

1. Check pod lifecycle and metrics scrape gaps.
2. Read `JobRepository` `JobExecution` and worker `StepExecution`s.
3. Query the business ledger/output to see committed results.
4. Trace broker redelivery/reply/ACK timelines.
5. Only then decide on restart/re-dispatch and how to interpret rates.

### 18.3. Preserve Identifying JobParameters

A `JobInstance` is identified by job name and identifying `JobParameters`. Properly restarting a failed job requires the **exact same identifying parameters** and a stable input snapshot/partition plan. Adding a fresh `run.id` just to re-run creates a **different `JobInstance`**, risking duplicate business effects if writers are not idempotent.

In remote partitioning, one logical partition can have multiple `StepExecution` attempts. Keep logical partition names/ranges, checkpoints, and serializer/worker versions compatible, and fence off old workers so they cannot cause side effects after work is re-dispatched.

### 18.4. Missing Reply Is Not Missing Data

A worker may have committed to the business DB and updated metadata while a broker outage prevented the manager from receiving the reply. Looking only at `reply_received_count`, the dashboard makes the worker look like "throughput = 0"; check the **shared repository and business output** before concluding.

At the same time, an early or duplicate `COMPLETED` reply is **not** proof that the manager can skip missing partitions. The manager must rely on execution identity/correlation, aggregation policy, and properly versioned metadata state.

## 19. Reproducible Worker Throughput Benchmarks

A valid benchmark keeps **equivalent workload** across trials. Never run fresh inserts on trial 1 and `ON CONFLICT DO NOTHING` on trial 2 and call the speedup "worker warm-up."

### 19.1. Fix Inputs, Outputs, and Environment

1. **Immutable snapshot:** identical business keys, payload sizes, and tenant/hot-key distributions.
2. **Target state:** reset/reseed staging output before each trial, or explicitly define an UPSERT/replay scenario.
3. **Schema:** keep unique indexes, FKs, triggers, and business constraints identical.
4. **Runtime:** record JDK, Spring Batch/Boot, JDBC driver, broker version, DB settings, and CPU/heap.
5. **Resources:** record worker pods, threads/consumer concurrency, Hikari pools, and DB instance capacity.
6. **Partition plan:** record `gridSize`, actual partition count/ranges, and strategy.
7. **Measurement windows:** report cold startup, first successful chunk, steady state, and job wall-clock.
8. **Correctness:** verify expected unique keys, amounts/checksums, and job status.

With multi-threaded steps, verify reader/writer thread safety before benchmarking; higher throughput caused by dropped inputs is a **bug**, not a speedup.

### 19.2. Test Matrix

| Trial | Worker concurrency | Chunk size | Partition count | Question |
|---|---:|---:|---:|---|
| A | 1 | 200 | 8 | Sequential baseline |
| B | 2 | 200 | 8 | Speedup from one to two workers |
| C | 4 | 200 | 8 | Do pool/DB still allow higher rate? |
| D | 8 | 200 | 16 | Impact of granularity and tail |
| E | 8 | 500 | 16 | Commit/JDBC batching overhead |
| F | 16 | 500 | 32 | Saturation point, metadata/broker load |
| G | 8 | 500 | 64 | Do overly small partitions raise overhead? |

This is an **experiment plan**, not results. To isolate one variable's impact, **change only one factor at a time**. This matrix also includes granularity trials—compare each against its proper baseline rather than attributing every difference to concurrency.

### 19.3. Record Complete Run Details

| Category | Data to capture |
|---|---|
| Identity | `jobName`, identifying params, snapshot, image/driver versions |
| Workload | Expected unique IDs, total input bytes, distribution/tenants |
| Settings | Chunk size, worker slots, broker prefetch, pool max, partitions |
| Start/tail | Scheduler/launch, first chunk, last worker, manager complete |
| Worker counts | Per-`StepExecution` read/write/filter/skip/commit/rollback |
| Throughput | Rolling writer item rate, committed unique keys/s, job wall rate |
| Latency | Writer-call P50/P95, chunk/commit P95, partition P95/max |
| Resources | CPU/GC, Hikari pending/acquire, DB lock/WAL/IO, broker age |
| Correctness | Exact key set, checksums, duplicates/mismatches, restart outcome |
| Incidents | Retry/rollback counts, deadlocks, worker/pod churn |

### 19.4. Test Skew Separately with Controlled Loads

To evaluate partition skew, use at least two datasets:

- **Uniform:** partitions have similar row/byte counts.
- **Skewed:** 60% of records belong to a few tenants or expensive/hot-row keys.

If both datasets share the same total row count yet behave very differently, analyze **cost distribution, DB contention, and partition plan** before tuning thread pools.

### 19.5. Observe Long Enough for Meaningful Samples

For a 10-second job, Prometheus `rate(...[5m])` smooths away bursts or lacks sufficient samples. Use **event timestamps/traces/job metadata** for short jobs, appropriate scrape intervals, and end-to-end wall-clock. For long jobs, rolling window rates work well; report multiple percentiles rather than a single best run.

**Never pick the highest single-minute throughput as representative of the whole job.** Run multiple trials, report median/variance and cache/JIT/startup conditions, and confirm identical final outputs.

## 20. Testing Your Instrumentation: Accurate Metrics Matter as Much as Accurate Jobs

Buggy instrumentation can trick operators into scaling workers needlessly. Test both **counting semantics** and resilience:

### 20.1. A Pure Java Rate Calculator Class

Separating per-second arithmetic from collectors makes unit testing easy:

~~~java
import java.time.Duration;

public final class WorkerRateCalculator {

    private WorkerRateCalculator() {}

    public static double perSecond(long deltaItems, Duration elapsed) {
        if (deltaItems < 0 || elapsed == null
                || elapsed.isZero() || elapsed.isNegative()) {
            throw new IllegalArgumentException("Invalid counter/window");
        }
        double seconds =
                elapsed.getSeconds() + elapsed.getNano() / 1_000_000_000.0;
        return deltaItems / seconds;
    }
}
~~~

~~~java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class WorkerRateCalculatorTest {

    @Test
    void computesRateForKnownWindow() {
        assertThat(WorkerRateCalculator.perSecond(
                36_000, Duration.ofSeconds(30)))
                .isEqualTo(1_200.0);
    }

    @Test
    void refusesInvalidElapsedTimeOrCounter() {
        assertThatThrownBy(() -> WorkerRateCalculator.perSecond(
                100, Duration.ZERO))
                .isInstanceOf(IllegalArgumentException.class);
        assertThatThrownBy(() -> WorkerRateCalculator.perSecond(
                -1, Duration.ofSeconds(5)))
                .isInstanceOf(IllegalArgumentException.class);
    }
}
~~~

This unit test checks arithmetic only; it **does not prove** `deltaItems` was collected accurately from `JobRepository`/Micrometer. If a counter resets on pod restart, the collector must handle resets/stream initialization before passing deltas here—never pass negative deltas and take absolute values.

### 20.2. Testing the Listener on a Real Worker Step

In an integration test using Spring Batch Test/`JobLauncherTestUtils` for your version:

1. Seed 1,203 input rows, `chunk(500)`, sequential worker step.
2. Have the processor filter a known subset and the writer write outputs with unique keys.
3. Verify successful chunk count, `StepExecution.readCount/writeCount`, and `chunk.writer.items.observed` per chosen semantics.
4. Inject a mid-chunk error to confirm `writer.items.attempted` rises while business output does not.
5. Run an `ON CONFLICT DO NOTHING` replay to verify writer item metrics and new-row counts diverge.
6. Use `SimpleMeterRegistry` in tests to inspect counters/timers **without needing a Prometheus server**.

Pseudocode assertions example:

~~~text
expectedNewBusinessKeys = 1_100
writerItemsAfterCommittedChunks = 1_203 - filteredItems

assert output unique business keys == expectedNewBusinessKeys
assert StepExecution.writeCount == writerItemsAfterCommittedChunks
assert Micrometer observed writer items ~ StepExecution.writeCount
assert attempted writer items >= observed writer items
~~~

This is an **illustrative test contract**, not a universal assertion for every fault-tolerant step. With skips, retries, custom writers, or crashes, relationships change; set expectations from your fixture and actual instrumentation. If a `StepExecution` fails to complete, `afterStep` may still record duration if the callback runs, whereas a hard pod crash will not.

### 20.3. Never Run Multi-Threaded Chunk Instrumentation "Blind"

The `lastWriteCount.put` listener in section 7 **assumes only one chunk callback executes at a time per `StepExecution`**. If a step uses `TaskExecutor` for concurrent chunks, you must:

- Simulate 2+ chunks finishing out of order.
- Use an atomic delta design or instrument **per-chunk committed contributions** without relying on one mutable snapshot.
- Test for races with barriers/latches rather than just `Thread.sleep`.
- Compare final observed counters against `StepExecution` committed writer-item counts under non-crash conditions.
- Distinguish **worker threads** from **remote worker processes**; one process may run multiple executions.

Similarly, active-execution gauges must increment/decrement safely across states, yet cannot rely on decrement callbacks when a container gets `SIGKILL`. Monitoring must detect dead pods via the orchestrator and stale executions in metadata.

### 20.4. Testing Prometheus Labels and Resets

- After scraping, verify exact metric families and suffixes.
- Simulate pod restarts/counter resets and verify dashboard `rate` does not spike spuriously.
- Verify `jobExecutionId`/`stepExecutionId`/raw partition IDs are absent from high-cardinality labels.
- Verify histogram buckets are enabled before using `histogram_quantile`.
- Verify rate queries apply **`rate` before `sum`**.
- Simulate pods shorter-lived than the scrape interval, documenting metrics as best-effort backed by business reconciliation.

## 21. Functional, Performance, and Failure Test Matrix

| Test | Input/condition | Pass criteria |
|---|---|---|
| Sequential read | 1 worker, 1,003 records | Read/processor/write counts and output keys match |
| Filter items | Processor intentionally returns `null` | `read > write` as expected, `filterCount` exact |
| Duplicate keys | `ON CONFLICT DO NOTHING` | Writer item count differs from newly committed rows as expected |
| Retry chunk | Transient DB error then rollback/retry | Attempts increase, unique business output has no duplicates |
| Worker crash pre-commit | Kill worker mid-transaction | Proper recovery; metric may miss yet output is right |
| Worker crash post-commit | Lost reply/metadata in split-resource topology | Idempotent replay and reconciliation |
| Multiple workers | 4 parallel workers, non-overlapping ranges | Same-window cluster rate, zero missing/duplicate records |
| Partition skew | One partition has many hot rows | P95/max partition duration reflects tail |
| Worker CPU-bound | Heavy processor | CPU/GC metrics match; DB not falsely blamed |
| DB lock-bound | Multiple partitions update one key | High lock waits, low commit/business throughput |
| Hikari saturated | Active executions exceed connection budget | Pending/acquire P95 rises and alerts trigger |
| Broker backlog | Controlled consumer pause | Queue age rises, worker rate drops; business DB not blamed |
| Manager metadata bottleneck | Many tiny partitions | Dispatch/aggregation latency observed |
| Multi-threaded chunks | Concurrent callbacks on one `StepExecution` | Instrumentation drops/doubles no deltas or is replaced |
| Pod churn / Prom reset | Restart pods mid-job | Rate queries handle resets; business ledger stays accurate |
| Short job | Job shorter than scrape interval | Dashboard flags sparse samples; wall-clock accurate |
| Scale-out | 1/2/4/8/16 workers same workload | Speedup, efficiency, DB pressure, and correctness tracked |
| Backpressure | Arrival rate > committed rate | Bounded queue/reject/delay, no retry storm |
| Mixed versions | Rolling deploy of mixed worker versions | Serialization/metadata semantics and metric contracts compatible |

**A benchmark/test passes** only when metrics explain behavior AND **business output correctness** holds. Never pass a test merely because `JobExecution.COMPLETED` or throughput lines look high.

## 22. Alerting and SLOs: When Is Throughput Actually an Incident?

A system may legitimately lower worker rate when input dries up. **Low throughput alone is not an error.** Alerts should account for demand, backlog, progress, and deadlines:

| Scenario | Alert? | Explanation |
|---|---|---|
| No input/queue, worker throughput = 0 | Usually no | Worker is legitimately idle |
| Queue age rising, active worker count = 0 despite valid requests | Yes | Workers not dispatched / consumers unready |
| Large queue backlog, high active workers, low committed rate | Yes | Downstream choke, retries, or locks |
| Writer attempts rising, unique business keys/s near 0 | Yes | Wasted work or replay/duplicate storm |
| Partition tail exceeding SLO | Yes | Straggler delaying the job |
| Worker pod restarts and counter resets | Possible lifecycle alert | Do not confuse reset with dropped business output |
| Job finishes on time, brief P95 spike | Depends on error budget | Avoid hyper-sensitive alerts on minor jitter |
| High committed unique rate yet data mismatch | **Page data incident immediately** | Correctness outweighs speed |

### 22.1. Job-Level or Worker-Level SLOs?

Example **application-defined** SLO (not a Spring Batch default):

> 99% of `daily-ledger` jobs complete and reconcile within 30 minutes of when the scheduler accepted the request, with zero missing or duplicate business keys for the snapshot.

Worker throughput is a **leading indicator** for the SLO, not the final SLO itself. A small job may meet deadlines even with low worker rates; a large job may show high worker rates yet still miss deadlines due to startup, partition tails, or aggregation.

A system can maintain two SLOs:

- **Service-level:** P95 queue wait, time to first chunk, end-to-end job completion, and deadline misses.
- **Data correctness:** exact expected key set/checksum, skip policy, idempotency/restart consistency.

When business requires accurate data, **never** set throughput targets that pressure teams into silent skips or dropping unique constraints.

### 22.2. Alerting on Lack of Progress

A "no progress" alert makes more sense than `rate < 100`:

~~~text
IF valid_pending_work > 0
AND active_workers > 0
AND committed_business_progress_delta == 0
FOR a configured observation window
THEN alert "Worker/DB pipeline stalled"
~~~

Exact thresholds depend on job profile. For an operation with 10-minute transactions, seeing zero progress every 30 seconds can be normal—track **in-flight** work and latency. For a 15-second job, a 10-minute window fires far too late.

### 22.3. Separating Performance Alerts from Data Incidents

A worker whose `writeCount` climbs steadily while output checksums fail is a **data-integrity incident**. Conversely, a worker slowed by 20 MiB records while still meeting SLAs may be an acceptable performance profile.

## 23. Runbook: Worker Throughput Drops Abnormally

### Step 1 — Confirm Which Metric You Are Viewing

Verify whether the dashboard shows `writer.items.attempted/s`, `StepExecution.writeCount/s`, DB affected-row rate, unique committed business keys/s, or bytes/s. If it is just an unlabeled "records/sec", **do not make scaling decisions yet**.

### Step 2 — Check Demand and Timeline

Check whether the source still has input, whether the manager is emitting partition requests, broker queue age, and `JobExecution` status. For newly started worker pods, separate **startup/warm-up** from steady-state processing. Check whether the run window / PromQL window has enough samples.

### Step 3 — Isolate Local vs. Cluster-Wide Scope

Compare worker instances:

- If one worker is slow across all partitions, inspect CPU throttling, heap/GC, connection pools, and node/network health.
- If one partition is slow across different workers, inspect data skew / hot keys.
- If the whole cluster slows together, inspect shared DB/broker/`JobRepository`/resource contention.

Never rely on one worker's peak rate to conclude cluster throughput rose.

### Step 4 — Compare Attempted, Step, and Committed Throughput

If attempts are high while business output is low:

- Check retries/rollbacks, duplicate delivery, `ON CONFLICT DO NOTHING`, and skipped records.
- Read `StepExecution` counts/status and the business ledger for the same snapshot.
- Check for lost ACKs/replies and pre-/post-commit worker crashes.
- If a business commit outcome is uncertain, **reconcile** before re-dispatching.

### Step 5 — Diagnose Bottleneck by Stage

| Where latency appears | Check first |
|---|---|
| Reader/source | Query/read P95, I/O, snapshot selectivity |
| Processor | CPU, GC, JSON/regex/serialization |
| Writer | JDBC batch call P95, SQL plan, unique constraints |
| Transaction commit | WAL sync/IO, chunk size, rollbacks |
| DB locks | `pg_stat_activity`, `pg_blocking_pids`, hot keys |
| Pool | Hikari pending, acquire P95, connection hold time |
| Broker | Consumer readiness, routing, prefetch, queue age |
| Metadata | `JobRepository` DB waits, partition count/granularity |
| Manager tail | Last partition, step aggregation, slowest worker |

### Step 6 — Curb Retry Storms and Overload

If the DB is saturated, **reduce worker concurrency/prefetch or pause dispatching new work**, keeping admissions/queued work durable. Use bounded retries with backoff/jitter rather than spawning more threads; never enlarge Hikari pools blindly while transactions contend on the same hot row.

### Step 7 — Verify Reader/Writer Thread Safety and Restart Semantics

Multi-threaded chunk steps can accidentally share mutable readers; remote partitioning needs `@StepScope` readers per `StepExecution` and a shared durable `JobRepository`. Never alter partition plans or identifying parameters across restarts; never use random `run.id` values to mask `FAILED` jobs.

### Step 8 — Reconcile Outputs

Compare exact business keys, checksums, and totals against the input snapshot. Matching row counts alone still risk **one duplicated key and one missing key**. Check exceptions, skips, and conflicting duplicate payloads before declaring a job complete.

### Step 9 — Test One Change at a Time

If DB writes are the bottleneck, vary chunk size, JDBC batch size, or worker concurrency in a controlled way. If skew is the bottleneck, try weighted partitioning. If the broker is the bottleneck, tune consumer/dispatch settings. Record throughput *and* job wall-clock *and* correctness every run.

### Step 10 — Update Capacity Baselines and Alerts

Save baselines for `committed_unique_keys/s`, max partition duration, writer P95, pool pending, DB waits, broker age, and resource cost per job type. Add a regression test for the root cause and tune SLOs/alerts to real workloads.

## 24. Common Mistakes When Measuring Worker Throughput

| Mistake | Why it is wrong | Replacement |
|---|---|---|
| `writeCount` = new business rows | Duplicates, upserts, triggers, and rollbacks skew it | Unique business key ledger and reconciliation |
| Summing worker peaks from different times | Not cluster throughput at a single instant | Same-window rates then `sum` |
| Summing `writeCount` across restarts as unique | Each attempt has its own counts | Logical partitions + business reconciliation |
| Treating `afterWrite` as commit confirmation | Callback runs before chunk commit | Observe chunk/transaction lifecycle and DB output |
| Treating `EntityManager.flush()` as COMMIT | Flushed SQL can still roll back | Dedicated commit/transaction metrics |
| Adding `stepExecutionId` to all Prometheus labels | Cardinality explodes with jobs/partitions | Low-cardinality tags; keep details in logs |
| Using `rate(sum(counter))` | Pod resets/churn corrupt it; syntax is non-equivalent | `sum(rate(counter[window]))` |
| Reading cumulative counters as rates | Curve always rises even as speed drops | `rate`/`increase` over a window |
| Treating a pod-crash metric gap as data loss | Scraping is best-effort; business DB may have committed | Repository/ledger reconciliation |
| Adding workers because CPU is low | Workers may be blocked on DB/locks/pools | DB wait/Hikari/queue metrics |
| Raising `gridSize` = raising active workers | Partitioner plan ≠ consumer concurrency | Measure actual active executions |
| Using the fastest worker as the baseline | Skew and tail dictate job completion | P95/max partition, job wall-clock |
| Comparing fresh INSERTs against duplicate no-ops | Not equivalent workloads | Reset/reseed staging target |
| Dropping SQL uniqueness to benchmark faster | Loses idempotency and correctness | Keep business constraints |
| Calling ACK rate business throughput | ACK differs from transaction commit | Business outcome metrics |
| Querying histogram P95 without buckets enabled | Returns empty or invalid results | Check `_bucket` and registry config |
| Treating example metric names as defaults | Versions/registries name differently | Inspect Actuator/Prometheus endpoints |
| Running manager and worker in one pod and calling it remote E2E | Skips process and network boundaries | Multi-process test with shared metadata |
| Watching only CPU/heap, ignoring metadata/broker | Bottlenecks hide in dispatch/`JobRepository` | Full-pipeline dashboard |

## 25. Checklist for Building a Worker Throughput Dashboard

- [ ] Defined the numerator: reads, processed items, writer attempts, `StepExecution.writeCount`, DB affected rows, or committed unique business keys.
- [ ] Defined the denominator: worker active time, step elapsed, job wall-clock, or allocated worker-seconds.
- [ ] Tracked both items/s and bytes/s when item sizes vary significantly.
- [ ] Never named a counter `committed` when incremented inside `ItemWriter.write` before COMMIT.
- [ ] Accurately documented `ChunkListener.afterChunk` and transaction manager semantics.
- [ ] Kept attempted writer calls separate from observed committed-step writer items.
- [ ] Maintained a business ledger/output to reconcile unique keys and checksums after restarts.
- [ ] Exposed `StepExecution` read/write/filter/skip/commit/rollback/status per lifecycle.
- [ ] Logged/traced `jobExecutionId`, `stepExecutionId`, logical partition, and worker identity.
- [ ] Excluded high-cardinality execution/partition/request IDs from general Prometheus time series.
- [ ] PromQL queries apply `rate` before `sum` and handle counter resets/scrape intervals properly.
- [ ] Enabled histogram buckets before displaying P95 via `histogram_quantile`.
- [ ] Tracked worker active/idle slots separately from worker pod counts.
- [ ] Compared worker rates over the **same time window**, never summing peaks from different times.
- [ ] Tracked P50/P95/max partition durations and slowest partition for tail visibility.
- [ ] Distinguished data skew from slow workers/nodes using `workerInstanceId`/`partitionName` logs.
- [ ] Included Hikari active/pending/acquire/usage, DB lock/WAL/IO, and broker queue age.
- [ ] Placed reader metrics appropriately for remote partitioning vs. remote chunking.
- [ ] Computed speedup/efficiency and job wall-clock on the same immutable snapshot.
- [ ] Used equivalent target output state in benchmarks—never comparing INSERTs against duplicate no-ops.
- [ ] Tracked retry/rollback/redelivery metrics without mixing attempts with unique business work.
- [ ] Never treated dashboards as an accounting source of truth across worker crashes.
- [ ] Configured backpressure when backlog grows without useful throughput gains.
- [ ] Tested multi-threaded step callback races if instrumenting a shared `StepExecution`.
- [ ] Tested pod churn/counter resets and jobs shorter than the scrape interval.
- [ ] Alerts trigger only on pending demand or SLO risk, not legitimate worker idle periods.
- [ ] Maintain runbooks separating reader, processor, writer, DB, broker, metadata, and partition tails.

## 26. Hands-On Exercises

### Exercise 1 — Computing Different Rates

A worker performs 40,000 writer attempts in 20 seconds. 4,000 attempts are retries, 2,000 rows are skipped by `ON CONFLICT DO NOTHING`, and 34,000 valid unique new rows are created. Calculate attempted writer rate and new committed business rate, and explain which event groups cause the difference. Explain why **`writeCount` alone** cannot reveal both numbers.

### Exercise 2 — Summing Rates at the Right Time

Worker A processes 3,000 items/s during `[0,10s)` and is then idle. Worker B is idle during `[0,10s)` and then processes 4,000 items/s during `[10,20s)`. Calculate cluster rate in both windows and the 20-second average. Explain why summing peaks `3,000 + 4,000 = 7,000` does not represent any real instant.

### Exercise 3 — Instrumenting a Worker Step

Add `WorkerThroughputMetricsListener` to a sequential chunk-oriented worker step using `SimpleMeterRegistry` in a test. Run 1,203 items with `chunk(500)`, a processor filtering 23 items, and an idempotent writer. Verify observed writer items, `StepExecution.writeCount`, chunk count, and output unique keys. Run a duplicate replay and distinguish business outcomes from writer-item metrics.

### Exercise 4 — Testing Multi-Threaded Steps

Keep a single `StepExecution` while configuring multiple chunk threads (after verifying reader/writer thread safety). Use a barrier/latch to force two chunks to finish close together and observe the limitation of `lastWriteCount.put`. Design safe per-chunk contribution instrumentation, compare the final total against committed-step writer items, and document concurrent-callback caveats.

### Exercise 5 — Building a PromQL Dashboard

From `batch_worker_chunk_writer_items_observed_total`, write PromQL queries for: overall 5-minute rate, rate by role, items over 15 minutes, and P95 writer-call duration with histogram buckets. Verify metric names on a live endpoint, simulate a pod restart, and prove `rate` runs before `sum`.

### Exercise 6 — Partition Skew

Create eight partitions: seven with 10,000 rows each and one with 100,000 rows. Run 4 workers and measure partition elapsed time, worker active/idle slots, max/median ratio, and total job duration. Choose a reweighting/repartitioning strategy for a **new job instance** and explain why you must not arbitrarily change the partition plan mid-restart.

### Exercise 7 — Hot Rows and Hikari Pools

Have 80% of events update a single summary row in PostgreSQL. Compare throughput, lock waits, and Hikari pending across worker concurrency 1/2/4/8. Then switch to append-only events and aggregate by separate write keys. Evaluate **committed unique outcomes/s** and correctness—not just attempted calls.

### Exercise 8 — End-to-End Remote Partitioning

Run a manager, a shared JDBC `JobRepository`, a real broker, and at least two worker processes. Log `jobExecutionId`/`stepExecutionId`/`partitionName`/`workerInstanceId` correlations. Compare `JobExplorer` step counts, broker ACKs, exact output key sets, and worker active rates. Crash a worker process mid-chunk and post-business-commit, verifying idempotent replay.

### Exercise 9 — Scale-Out Efficiency

Given `T(1)=80` min, `T(2)=42`, `T(4)=23`, `T(8)=15`, `T(16)=13`, compute `S(N)` and `E(N)`. Recommend an optimal worker count given a 20-minute SLO and CPU-hour cost constraints; list what assumptions must be measured before deciding.

### Exercise 10 — Short vs. Long Jobs

Compare a 10,000-item job and a 10-million-item job with the same 25-second worker startup and steady processing capacity. Explain why time-to-first-chunk matters more for short jobs while database saturation/tail skew matters more for long jobs.

### Exercise 11 — Metrics Lost After SIGKILL

A worker commits 20,000 rows and is hit with `SIGKILL` before the next Prometheus scrape. Describe what happens to in-memory counters, `StepExecution` metadata, broker replies, and the business DB across topologies. Design reconciliation so neither missing data is reported nor replays cause double effects.

### Exercise 12 — Incident Runbook

A dashboard reports:

~~~text
active_worker_executions: 32 -> 64
writer_attempts/s:       40k -> 82k
business_unique_keys/s:  35k -> 31k
Hikari pending:           0 -> 70
PostgreSQL Lock waits:    spiking sharply
oldest_queue_age:         1m -> 18m
rollback/retry:           spiking sharply
~~~

Determine whether this was a successful scale-out. Write a runbook prioritizing **reducing admission/worker pressure**, finding hot rows, inspecting transactions/pools, verifying input snapshots/output unique keys, and picking a config rollback point. Explain why spinning up 64 more workers is not a reliable fix.

### Self-Check Questions

- How does worker throughput differ from end-to-end job throughput?
- Is `StepExecution.writeCount` the number of newly committed rows?
- Why should you compute `sum(rate(counter[window]))` instead of summing worker peaks?
- Is a worker with low CPU and an active `StepExecution` actually idle?
- Why are P95/max partition durations more useful than the mean when a job has stragglers?
- Does a broker ACK guarantee the business DB committed?
- Why can restarting the same logical partition create a new `StepExecution`?
- Does counter reset handling on pod restart guarantee no unscraped telemetry was lost?
- What precondition is required before using `histogram_quantile`?
- Why does adding 16 workers usually fail to achieve a 16× speedup?
- If output `COUNT(*)` matches expected count, is that enough to confirm the exact business key set?
- When should low throughput **not** trigger an alert?

## 27. Summary

**Worker throughput** is a suite of measurements tied to **units of work, time intervals, and transaction boundaries**. In Spring Batch, `StepExecution.readCount/writeCount` and listener callbacks reveal progress per worker/partition, yet cannot substitute for **newly committed business keys**. When running distributed jobs, you must also account for broker dispatch/replies, shared `JobRepository`, retries, duplicates, worker/pod churn, and the slowest partition.

To evaluate scalability accurately, combine **rolling worker rates, active worker slots, partition skew/tail, writer/commit P95, Hikari/DB/broker pressure, job wall-clock, and business reconciliation**. Aggregate throughput via same-window rates, measure scale-out speedup/efficiency on the same snapshot, and never pick an architecture based on a single peak items/s figure or pod count.

**The ultimate goal is sustainable useful throughput: more valid business outcomes within the allotted time and resource budget, without corrupting data when workers retry, crash, or restart.**

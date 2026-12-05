# Thread-Based Local Partitioning in Spring Batch

## 1. Problem and Objectives

Suppose a job has to mark millions of orders as processed. Running a single step sequentially may make the total runtime too long, even when the server still has spare CPU capacity and the database can still serve additional queries. **Thread-based local partitioning** lets you split the dataset into non-overlapping slices and run the same *worker step* across multiple threads within **a single JVM process**.

This lesson belongs to the **Partitioning** topic of the `SPRING_BATCH_SCALING_OPERATIONS` module: scaling Spring Batch for high-volume workloads while measuring bottlenecks, preserving concurrency safety, supporting retry/restart, and selecting parallelism based on actual resources.

After this lesson, the reader will be able to:

- Distinguish thread-based partitioning from a standard multi-threaded step.
- Design a `Partitioner` that produces independent data ranges and configure a `TaskExecutor` to cap thread concurrency.
- Use `ExecutionContext` and `@StepScope` so each partition owns its own reader.
- Analyze restarts, idempotency, load distribution, and how to measure performance before increasing concurrency.

The examples below use **Spring Batch 5.x, Java 17+, and a relational database**; table names and configuration must be adapted for real applications. Partitioning speeds up processing when data slices are independent and processing resources have headroom. It does not guarantee faster execution if the database, network, or writer is already the bottleneck.

## 2. How Does a Partition Run?

The local partitioning model has two core roles (alongside the supporting components):

| Component | Responsibility |
|---|---|
| **Manager step** (also called partitioned step) | Invokes the `Partitioner` to create work slices, dispatches workers, and aggregates statuses. |
| **Partitioner** | Returns `Map<String, ExecutionContext>`; each key is a stable partition name, and each context holds that slice's data boundaries. |
| **Partition handler** | Uses a `TaskExecutor` to run worker steps in parallel inside the JVM. Configuring `.taskExecutor(...)` on the partition step uses the appropriate handler. |
| **Worker step** | Reads, processes, and writes data in chunks; each partition has its own `StepExecution` tracked by `JobRepository`. |
| **Step-scoped reader** | Reads the data range from `stepExecutionContext` and creates an independent reader per `StepExecution`. |

```mermaid
flowchart TD
    J[Job] --> M[Manager step]
    M --> P[Partitioner splits data domain]
    P --> C1[partition0: ID 1..250000]
    P --> C2[partition1: ID 250001..500000]
    P --> C3[partition2: ID 500001..750000]
    P --> C4[partition3: ID 750001..1000000]
    C1 --> T1[Thread 1: worker step]
    C2 --> T2[Thread 2: worker step]
    C3 --> T3[Thread 3: worker step]
    C4 --> T4[Thread 4: worker step]
    T1 --> R[JobRepository: separate StepExecutions]
    T2 --> R
    T3 --> R
    T4 --> R
    R --> M
```

For example, with 1,000,000 IDs, four partitions can be assigned four ranges as shown in the diagram. Each worker only selects records within its range. If `gridSize = 8` while the thread pool has four workers, Spring Batch can create eight partitions and execute at most four workers at once; the remaining partitions wait for a free thread.

**Difference from a multi-threaded step:** A multi-threaded step lets multiple threads process chunks concurrently within **one** step; shared readers or state may require synchronization. Partitioning creates **multiple separate `StepExecution`s** with separate data ranges and `ExecutionContext`s, making it easier to track outcomes and restart individual partitions. Even so, singleton beans, data sources, and external resources can still be shared: partitioning does not automatically make every component thread-safe.

## 3. Splitting Partitions Correctly

When splitting by primary key (`id`) ranges, partitions must satisfy three conditions:

1. **No overlap:** each ID belongs to only one partition; use closed intervals `[minId, maxId]` with contiguous boundaries.
2. **No gaps:** the union of all intervals must cover the entire target ID space. Missing IDs in the table do not cause errors.
3. **Restart stability:** partition names and boundaries must be reproduced consistently for the same job instance; avoid changing input data or the partitioning algorithm mid-flight.

A `Partitioner` can divide an ID range into nearly equal intervals, including cases that do not divide evenly:

```java
import java.util.LinkedHashMap;
import java.util.Map;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.item.ExecutionContext;

public class IdRangePartitioner implements Partitioner {
    private final long firstId;
    private final long lastId;

    public IdRangePartitioner(long firstId, long lastId) {
        if (firstId > lastId) {
            throw new IllegalArgumentException("Invalid ID range");
        }
        this.firstId = firstId;
        this.lastId = lastId;
    }

    @Override
    public Map<String, ExecutionContext> partition(int gridSize) {
        if (gridSize < 1) {
            throw new IllegalArgumentException("gridSize must be > 0");
        }

        long count = Math.addExact(Math.subtractExact(lastId, firstId), 1);
        int parts = (int) Math.min((long) gridSize, count);
        long baseSize = count / parts;
        long remainder = count % parts;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        long cursor = firstId;

        for (int i = 0; i < parts; i++) {
            long size = baseSize + (i < remainder ? 1 : 0);
            long end = Math.addExact(cursor, size - 1);

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", cursor);
            context.putLong("maxId", end);
            result.put("partition" + i, context);

            if (i + 1 < parts) {
                cursor = Math.addExact(end, 1);
            }
        }
        return result;
    }
}
```

With `firstId = 1`, `lastId = 10`, and `gridSize = 3`, the intervals are `1..4`, `5..7`, and `8..10`: no overlap and no missing IDs. Using `Math.addExact`/`subtractExact` detects `long` overflow instead of silently generating invalid boundaries. When the table is empty, the application should skip the step or avoid launching a processing job; this example assumes a valid ID range is supplied upfront.

**Important note:** equal *ID-range width* does not necessarily mean equal *row counts* or *processing time*. If 80% of the data sits in 20% of the ID range, one partition will run very slowly. With sparse IDs or uneven processing cost, gather histograms/counts per range, use a pre-locked key list, or split by boundaries that hold roughly equal record counts. Splitting with `MOD(id, n)` can balance better on some datasets, but risks losing the benefit of indexed range scans; measure with actual query execution plans.

## 4. Configuring Local Partitioning with Spring Batch

Assume a PostgreSQL table with a minimal schema:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    processed BOOLEAN NOT NULL DEFAULT FALSE
);
```

Goal: each worker reads IDs in its assigned range and updates `processed = TRUE`. The example intentionally reads by ID **without filtering `processed = FALSE`** so the read ordering does not shift as workers update the `processed` column. The write statement is idempotent: re-running the same ID still leaves `processed = TRUE`.

The following configuration illustrates the complete job, manager step, worker step, reader, writer, and executor. It assumes Spring Boot/Spring Batch has already configured `DataSource`, `JobRepository`, the transaction manager, and the Spring Batch metadata tables.

```java
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.batch.core.repository.JobRepository;

@Configuration
public class OrderPartitionJobConfiguration {

    @Bean
    public Job processOrdersJob(JobRepository repository,
            @Qualifier("partitionedOrdersStep") Step managerStep) {
        return new JobBuilder("processOrdersJob", repository)
                .start(managerStep)
                .build();
    }

    @Bean
    public Step partitionedOrdersStep(JobRepository repository,
            @Qualifier("ordersWorkerStep") Step worker,
            @Qualifier("orderPartitioner") Partitioner partitioner,
            @Qualifier("partitionExecutor") TaskExecutor executor) {
        return new StepBuilder("partitionedOrdersStep", repository)
                .partitioner("ordersWorkerStep", partitioner)
                .step(worker)
                .gridSize(8)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    public Partitioner orderPartitioner(
            @Value("${demo.orders.from-id}") long fromId,
            @Value("${demo.orders.to-id}") long toId) {
        return new IdRangePartitioner(fromId, toId);
    }

    @Bean
    public Step ordersWorkerStep(JobRepository repository,
            PlatformTransactionManager transactionManager,
            @Qualifier("ordersReader") JdbcCursorItemReader<Long> reader,
            JdbcBatchItemWriter<Long> ordersWriter) {
        return new StepBuilder("ordersWorkerStep", repository)
                .<Long, Long>chunk(500, transactionManager)
                .reader(reader)
                .writer(ordersWriter)
                .build();
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<Long> ordersReader(DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {
        return new JdbcCursorItemReaderBuilder<Long>()
                .name("ordersRangeReader")
                .dataSource(dataSource)
                .sql("SELECT id FROM orders "
                        + "WHERE id >= ? AND id <= ? ORDER BY id")
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxId);
                })
                .rowMapper((rs, rowNum) -> rs.getLong("id"))
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<Long> ordersWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Long>()
                .dataSource(dataSource)
                .sql("UPDATE orders SET processed = TRUE WHERE id = :id")
                .itemSqlParameterSourceProvider(
                        id -> new MapSqlParameterSource("id", id))
                .build();
    }

    @Bean
    public TaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("orders-partition-");
        return executor;
    }
}
```

Example properties:

```yaml
demo:
  orders:
    from-id: 1
    to-id: 1000000
```

Here `gridSize = 8` is the requested number of partitions passed to `Partitioner`, while the pool maximum of four threads is the actual concurrency limit at the executor level. The two values serve different purposes. `queueCapacity` lets tasks exceeding the thread count queue up instead of being rejected immediately when the executor is busy. In real deployments, configure the pool alongside a shutdown policy and application resource limits.

**In real systems, lock `fromId`/`toId` per job run**, for example from a snapshot or manifest table tied to `JobParameters`, and restore those exact boundaries on restart. Fixed properties in the example are purely illustrative; if they change between two restarts of the same job instance, the partitioning may no longer reflect the original input. If the source continuously receives new rows, enforce an explicit cutoff/snapshot rule rather than letting partitions arbitrarily observe newly arrived data.

### Why Is `@StepScope` Important?

`StepExecutionContext` holds `minId` and `maxId` for the **currently running partition**. The `@StepScope` annotation defers reader instantiation until an appropriate `StepExecution` exists. As a result, each partition receives its own `JdbcCursorItemReader` and cursor, along with its own checkpoint in metadata. If a stateful reader is configured as a singleton and shared across multiple workers, `open/read/update/close` calls can race with one another, causing skipped items, duplicate reads, or corrupted restart state.

In the sample above, the writer is a singleton but holds no read cursor or mutable per-partition data counters; write operations use the item input and Spring-managed database resources. For custom writers/processors, carefully inspect instance fields, buffers, non-thread-safe formatters, and external side effects. `@StepScope` only isolates the annotated bean; it does not isolate singletons that the bean references.

## 5. Chunks, Transactions, and Restart

Each worker processes chunks independently. With `chunk(500, transactionManager)`, up to 500 items are read and written in one chunk, and then the worker's transaction commits. One failing partition may roll back only the latest uncommitted chunk of that partition while other partitions have already committed successfully.

`JobRepository` records metadata for the manager and worker `StepExecution`s; Spring Batch uses this state when restarting a job instance. With stable partitioning, partitions already marked **COMPLETED** can be skipped, while failed/incomplete partitions resume according to reader/writer restartability and step policies. Avoid thinking of restart as "the entire job blindly reruns from scratch." Specifically:

- Configure `ItemStream` with a stable name, such as `.name("ordersRangeReader")`, so the reader checkpoint is saved to the corresponding worker's `ExecutionContext`.
- Keep partition names (`partition0`, `partition1`, …), the input dataset, SQL `ORDER BY` on a unique key, and boundaries stable on restart.
- Design writes to be **idempotent**. Committed chunks may still be retried in certain failure scenarios, especially when side effects sit outside the database transaction. Do not assume *exactly-once* semantics for email, HTTP, or message brokers solely from partitioning.
- If the reader filters on a field mutated by the writer, the result ordering/set can shift mid-read; position-based checkpoints become unreliable. Prefer a stable read source or query predicates that workers do not mutate.

To enable retries, configure *fault tolerance* on the worker step, for example (only when errors are genuinely recoverable):

```java
.faultTolerant()
.retry(org.springframework.dao.TransientDataAccessException.class)
.retryLimit(3)
```

Place this snippet after `.writer(...)` and before `.build()` in the worker step DSL. Do not endlessly retry data errors or invalid SQL. Retries happen within the failing chunk/step rather than turning the manager into an automatic fixer for all failures. When skipping bad records is needed, define the skip limit, how skipped records are persisted, and the impact on output correctness.

For tasks calling external services, you may need an **outbox, unique business key, or deduplication table** to prevent duplicate execution after rollback/restart. If job-wide snapshot consistency is required, add an isolation/version/cutoff strategy appropriate for your DB; chunk-level transactions do not automatically create a global snapshot across all partitions.

## 6. Setting `gridSize`, Thread Pool, and Chunk Size from Measured Data

Three parameters are frequently confused:

| Parameter | Controls | Typical Impact |
|---|---|---|
| `gridSize` | Requested number of work slices to generate | More partitions split work finer, but increase `StepExecution` count, metadata, and startup overhead. |
| `corePoolSize`/`maxPoolSize` | Number of worker threads that can run concurrently | Increases parallelism, but adds pressure on DB connections, locks, CPU, heap, and I/O. |
| `chunk size` | Number of items in one transaction | Larger chunks reduce commit overhead, but increase transaction duration, memory usage, and rollback scope. |

There is no universal "8 threads is optimal" value for every application. Start with a low configuration, then scale up with monitoring and observe bottlenecks:

1. Run a single-worker baseline keeping data, SQL, and hardware fixed; measure throughput, wall-clock time, CPU, RAM, GC, slow queries, and connection wait time.
2. Run 2 then 4 workers on the same workload; observe whether throughput keeps rising. Ensure connection pool limits, transaction locks, and DB IOPS sustain the concurrency.
3. Inspect duration/`readCount`/`writeCount`/`rollbackCount` for **each partition**. If most workers finish early while one partition runs much longer, re-split the data before adding threads.
4. Re-measure when changing chunk size. Stop increasing concurrency when throughput plateaus or timeouts, lock contention, and GC rise.

Example of measuring *speedup* with the same data volume:

\[
S(p) = \frac{T_1}{T_p}, \qquad E(p) = \frac{S(p)}{p}
\]

Where `T1` is the single-worker runtime, `Tp` is the runtime with up to `p` concurrent workers, and `E(p)` is parallel efficiency. If one worker takes 80 minutes and four workers take 28 minutes, then `S(4) ≈ 2.86` and `E(4) ≈ 0.71`. The gap from 4× reflects overhead and non-parallelizable components; identify the specific cause instead of blaming Spring Batch.

Metrics checklist to monitor in production:

| Layer | Metrics to Watch | Signals to Investigate |
|---|---|---|
| Spring Batch | Job/step duration, succeeded/failed partition counts, `readCount`, `writeCount`, `commitCount`, `rollbackCount`, skip/retry | One partition dragging on, rising rollbacks, or stalled step. |
| Executor/JVM | Active threads, queue depth, CPU, heap, GC, thread dumps | Many threads yet idle CPU waiting on I/O/locks; or heavy GC pauses. |
| Database | Connection pool active/wait, IOPS, lock waits, slow queries, scan/index plans | Connection exhaustion, update contention, or partition queries doing full table scans. |
| Business | Expected total IDs, actual processed records, duplicate/missing records | Mismatched counts or duplicated side effects. |

## 7. Common Design Mistakes

| Symptom | Possible Cause | Remedy |
|---|---|---|
| Same record processed twice | Overlapping ranges; query ignores bounds; retries with side effects | Verify disjointness, key/idempotency constraints, and actual SQL per worker. |
| Missing records | Wrong `<`/`<=` operator; result set changing mid-read; shifting cutoff | Use consistent intervals, test boundary cases, lock the dataset per run. |
| `ReaderNotOpenException` or erratic checkpoints | Stateful reader shared; wrong bean lifecycle | Make reader `@StepScope`, verify bean proxy and `ItemStream` name. |
| Many threads yet job is not faster | DB saturated, slow I/O, skewed partitions | Measure per-partition throughput, connection/lock waits, SQL plan; rebalance partitions. |
| Tasks rejected | Executor has too few threads and insufficient queue; executor shutting down | Cap partition count, tune pool/queue, manage lifecycle. |
| Restart produces unexpected results | Partition names/ranges changed; source data mutated; non-idempotent writer | Version the partition plan, lock the cutoff, design replay-safe writes. |

### Pre-Production Checklist

- [ ] Every partition has a unique key, non-overlapping boundaries, and queries enforce those boundaries.
- [ ] The source dataset/cutoff and partition plan remain stable for a job instance, including across restarts.
- [ ] Readers, cursors, and mutable state are created per `StepExecution`; shared beans are verified thread-safe.
- [ ] Writers have an idempotency strategy; side effects outside the transaction have deduplication controls.
- [ ] Executor, DB pool, chunk size, and partition count are capped based on measured resource capacity.
- [ ] Record-count reconciliation and per-partition metrics/logs exist to isolate failures.
- [ ] Killing a worker mid-run and restarting the job has been tested, verifying zero lost or duplicated business effects.

## 8. When to Choose Local Partitioning and When Not To

| Context | Appropriate Approach |
|---|---|
| Single JVM still has spare CPU/I/O; data splits independently; per-slice checkpoints needed | **Local partitioning** with `TaskExecutor`. |
| Need multiple concurrent chunks in the same step and data structures/reader allow safe sharing | Consider a **multi-threaded step**, after verifying thread safety. |
| Multiple independent stages, such as order processing and log aggregation | Consider **parallel flows/steps**, since this is parallelism across distinct steps. |
| One JVM lacks resources and workers must span multiple machines | Consider **remote partitioning** or another distributed model, with orchestration and network/worker monitoring. |
| DB is the bottleneck and already saturated by a single worker | Optimize queries, indexes, data layout, batch writes, and I/O limits before adding threads. |

Local partitioning is a practical scaling step before operating multiple workers across multiple machines: one JVM, simpler configuration, yet independent `StepExecution`s and checkpoints. Its real value lies in **splitting data cleanly, recovering accurately, and proving performance through measurement**, not in the raw number of threads spawned.

## 9. Hands-On Exercises

1. Seed records with IDs `1..103`, run `gridSize = 8`, and print `minId/maxId` for each partition. Verify the combined ranges cover all 103 IDs with zero overlap.
2. Create skewed data: 90% of records concentrated in the last ID range. Compare partition durations and propose a splitting approach balanced by record count.
3. Intentionally trigger a failure in one partition after several chunks have committed. Restart the same job instance, inspect partition metadata, and reconcile the count of orders with `processed = TRUE`.
4. Measure three pool configurations with 1, 2, and 4 threads on the same dataset. Compute `S(p)` and `E(p)`; record DB connection wait times, lock waits, and per-partition durations.

**Self-check questions:** Why does simply adding `.taskExecutor(...)` not guarantee the job runs faster? Why are `@StepScope` and stable partition names important for restarts? If the writer sends an email after updating the database, what mechanism must be added to prevent duplicate emails on retry?

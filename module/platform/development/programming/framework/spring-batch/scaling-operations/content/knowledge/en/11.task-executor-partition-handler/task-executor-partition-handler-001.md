# Configuring `TaskExecutorPartitionHandler` in Spring Batch

When a batch job must process millions of records, increasing `chunkSize` is often not enough to shorten execution time. One scaling approach in **Spring Batch Scaling Operations** is to split the dataset into **independent partitions** and assign them to multiple threads within the same JVM. `TaskExecutorPartitionHandler` is the component that implements this model: it coordinates worker `StepExecution` instances through a `TaskExecutor`.

This lesson focuses on how to configure `TaskExecutorPartitionHandler`, connect it with `Partitioner`, `Step`, and a thread pool; it then analyzes restartability, thread safety, retry, and resource bottlenecks. The examples use Java 17+, Spring Batch 5.x/Spring Boot 3.x, and PostgreSQL; for other versions, check the corresponding APIs.

## 1. Understanding the Role of `TaskExecutorPartitionHandler`

In partitioning, a **manager step** creates or receives a set of partitions through a `Partitioner`. Each partition has its own name and an `ExecutionContext` containing the data parameters that the worker must process. `TaskExecutorPartitionHandler` receives worker `StepExecution` instances from the step-splitting mechanism, schedules them on threads provided by a `TaskExecutor`, and collects the results so the manager step can determine the final status.

```mermaid
flowchart TD
    J[Batch Job] --> M[Manager / Partition Step]
    M --> P[Partitioner: generate ExecutionContext]
    P --> H[TaskExecutorPartitionHandler]
    H --> T[TaskExecutor: thread pool]
    T --> A[Worker StepExecution: part0]
    T --> B[Worker StepExecution: part1]
    T --> C[Worker StepExecution: part2]
    A --> R[(Data Store)]
    B --> R
    C --> R
    A --> E[JobRepository: per-partition status]
    B --> E
    C --> E
```

Three easily confused components have distinct responsibilities:

| Component | Responsibility | Configuration Example |
| --- | --- | --- |
| `Partitioner` | Defines non-overlapping data slices and attaches an `ExecutionContext` to each slice | `minId`, `maxId` of each ID range |
| `TaskExecutorPartitionHandler` | Executes the worker step on local threads and waits for results | `setStep`, `setTaskExecutor`, `setGridSize` |
| `TaskExecutor` | Manages thread count, queue, and thread lifecycle | `ThreadPoolTaskExecutor` with a 4-thread pool |

**Scope note:** This handler processes work in parallel *within a single application process*. It does not automatically dispatch work to remote JVMs or servers. For multiple execution nodes, a remote partitioning architecture and an appropriate communication mechanism are required.

### `gridSize` Is Different from Thread Count

Suppose `gridSize = 8` and the thread pool has 4 workers; the `Partitioner` may create 8 `StepExecution` instances, but at most 4 workers run concurrently at any given time. The remaining partitions wait in the queue. `gridSize` is a target size for splitting the data, **not** a direct thread-count configuration, and it does not guarantee that the `Partitioner` always returns that exact number of partitions (for example, when the table has few records or is empty).

Do not set `gridSize` equal to the record count. Each partition incurs initialization, connection, metadata persistence, and scheduling costs; overly small partitions can cause overhead to exceed useful processing time.

## 2. Business Example and Prerequisites

Suppose a job reads from the `orders` table and writes processed orders into `processed_orders`. Each order ID is assigned to a single partition; the partitions are independent and can therefore run in parallel.

```sql
-- PostgreSQL: two tables used for illustration, not the Spring Batch system schema.
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE processed_orders (
    order_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);
```

Suppose the actual ID range is `1..10_000`. When split into four partitions, you might get the ranges `[1,2500]`, `[2501,5000]`, `[5001,7500]`, and `[7501,10000]`. Missing IDs do not break correctness, but if the data is unevenly distributed, equal ID ranges may have different processing times.

The application requires a valid `DataSource`, `PlatformTransactionManager`, and `JobRepository`, along with the Spring Batch metadata tables. In the example, these infrastructure beans are provided by Spring Boot/Spring Batch; do not add `@EnableBatchProcessing` merely to enable jobs in a Boot application that already auto-configures Batch.

## 3. Complete Java Configuration

The snippet below demonstrates how to **explicitly declare `TaskExecutorPartitionHandler`** rather than only using the shorthand syntax of `PartitionStepBuilder`. It uses a chunk-oriented worker `Step`, a reader scoped separately for each partition, a writer that is safe when rewriting the same ID, and a manager step.

```java
package example.batch;

import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;
import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.PartitionHandler;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.dao.TransientDataAccessException;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrderPartitionJobConfig {

    record OrderRow(long id, BigDecimal amount) {}
    record IdBounds(Long minId, Long maxId) {}

    // 1. Run up to 4 workers concurrently; queue capacity for 8 partitions.
    @Bean("partitionTaskExecutor")
    public ThreadPoolTaskExecutor partitionTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-part-");
        return executor; // Spring initializes and manages the bean lifecycle.
    }

    // 2. Read MIN/MAX once; split into contiguous, non-overlapping ID ranges.
    @Bean("orderPartitioner")
    public Partitioner orderPartitioner(DataSource dataSource) {
        JdbcTemplate jdbc = new JdbcTemplate(dataSource);
        return gridSize -> {
            if (gridSize < 1) {
                throw new IllegalArgumentException("gridSize must be positive");
            }

            IdBounds bounds = jdbc.queryForObject(
                "SELECT MIN(id) AS min_id, MAX(id) AS max_id FROM orders",
                (rs, rowNum) -> new IdBounds(
                    rs.getObject("min_id", Long.class),
                    rs.getObject("max_id", Long.class))
            );

            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
            if (bounds == null || bounds.minId() == null) {
                return partitions; // No records to process.
            }

            long min = bounds.minId();
            long max = bounds.maxId();
            long count = max - min + 1;
            long width = count / gridSize + (count % gridSize == 0 ? 0 : 1);
            long start = min;
            int index = 0;

            while (start <= max) {
                long end = Math.min(max, start + width - 1);
                ExecutionContext context = new ExecutionContext();
                context.putLong("minId", start);
                context.putLong("maxId", end);
                partitions.put("part" + index++, context);
                if (end == max) break;
                start = end + 1;
            }
            return partitions;
        };
    }

    // 3. Each worker StepExecution gets its own reader via @StepScope.
    @Bean("orderReader")
    @StepScope
    public JdbcCursorItemReader<OrderRow> orderReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("orderReader")
            .dataSource(dataSource)
            .sql("SELECT id, amount FROM orders "
                + "WHERE id BETWEEN ? AND ? ORDER BY id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, minId);
                ps.setLong(2, maxId);
            })
            .rowMapper((rs, rowNum) ->
                new OrderRow(rs.getLong("id"), rs.getBigDecimal("amount")))
            .saveState(true)
            .build();
    }

    // 4. PostgreSQL UPSERT: rewriting the same ID produces consistent results.
    @Bean("orderWriter")
    public JdbcBatchItemWriter<OrderRow> orderWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OrderRow>()
            .dataSource(dataSource)
            .sql("INSERT INTO processed_orders (order_id, amount) "
                + "VALUES (?, ?) ON CONFLICT (order_id) "
                + "DO UPDATE SET amount = EXCLUDED.amount")
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setLong(1, item.id());
                ps.setBigDecimal(2, item.amount());
            })
            .build();
    }

    // 5. Worker processes chunks sequentially within its own partition.
    @Bean("orderWorkerStep")
    public Step orderWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("orderReader") JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("orderWriter") JdbcBatchItemWriter<OrderRow> writer) {

        return new StepBuilder("orderWorkerStep", jobRepository)
            .<OrderRow, OrderRow>chunk(200, transactionManager)
            .reader(reader)
            .writer(writer)
            .faultTolerant()
            .retry(TransientDataAccessException.class)
            .retryLimit(3)
            .build();
    }

    // 6. Handler executes worker StepExecutions within the same JVM.
    @Bean("orderPartitionHandler")
    public TaskExecutorPartitionHandler orderPartitionHandler(
            @Qualifier("orderWorkerStep") Step workerStep,
            @Qualifier("partitionTaskExecutor") TaskExecutor executor) {

        TaskExecutorPartitionHandler handler = new TaskExecutorPartitionHandler();
        handler.setStep(workerStep);
        handler.setTaskExecutor(executor);
        handler.setGridSize(8);
        return handler;
    }

    // 7. Manager step connects Partitioner with PartitionHandler.
    @Bean("orderManagerStep")
    public Step orderManagerStep(
            JobRepository jobRepository,
            @Qualifier("orderPartitioner") Partitioner partitioner,
            @Qualifier("orderPartitionHandler") PartitionHandler handler) {

        return new StepBuilder("orderManagerStep", jobRepository)
            .partitioner("orderWorkerStep", partitioner)
            .partitionHandler(handler)
            .build();
    }

    // 8. Job starts at the manager step.
    @Bean
    public Job processOrdersJob(
            JobRepository jobRepository,
            @Qualifier("orderManagerStep") Step managerStep) {

        return new JobBuilder("processOrdersJob", jobRepository)
            .start(managerStep)
            .build();
    }
}
```

This is a sample configuration focused on the partitioning mechanism. Actual execution requires configuring a PostgreSQL connection, creating the Spring Batch metadata schema, and ensuring compatible dependency versions. The `ON CONFLICT` SQL syntax is PostgreSQL-specific; if using another database, replace it with an equivalent upsert/deduplication mechanism. The ID range formula also assumes that the difference `max - min + 1` fits within the `long` range.

### Execution Flow of the Example

1. The job invokes `orderManagerStep`.
2. The manager asks `orderPartitioner` to split the ID range with `gridSize = 8`.
3. Each partition carries `minId` and `maxId` in its own `ExecutionContext`; names like `part0`, `part1`, etc. must remain stable across restarts of the same job instance.
4. `orderPartitionHandler` submits the worker `StepExecution` instances to a pool of at most 4 threads and collects results when workers complete.
5. Each worker has its own `@StepScope` reader and executes chunks of 200 records in their respective transactions.
6. `JobRepository` persists metadata for each `StepExecution`; the manager aggregates their statuses to determine the step/job outcome.

**Why is `@StepScope` needed?** `JdbcCursorItemReader` instances maintain read-position state (`ItemStream`) and must not share a single instance across multiple threads. Scoping by `StepExecution` allows the same reader configuration to be instantiated as separate instances, receive the right `minId`/`maxId`, and store read state in each worker's context. The `JdbcBatchItemWriter` in the example does not hold a read cursor or per-record mutable state and can be used as a shared bean; custom stateful writers must be audited or moved to step scope.

## 4. Meaning of Key Configuration Settings

| Configuration | In the Example | Meaning and What to Check |
| --- | --- | --- |
| `handler.setStep(workerStep)` | `orderWorkerStep` | The step executed once per worker `StepExecution` |
| `handler.setTaskExecutor(...)` | `ThreadPoolTaskExecutor` | How work is scheduled, maximum threads, and queueing behavior |
| `handler.setGridSize(8)` | 8 | Partition count hint for the splitter/partitioner; does not directly cap threads |
| `corePoolSize` / `maxPoolSize` | 4 / 4 | At most 4 workers run concurrently in this pool |
| `queueCapacity` | 8 | Holds partitions waiting for their turn; avoids rejecting tasks just because the pool is busy |
| `chunk(200, txManager)` | 200 | Each worker commits per chunk; there is no single global transaction across all partitions |
| `retryLimit(3)` | 3 | Total attempts for selected exceptions, including the initial attempt; does not replace full job restart |

Do not merely increase `maxPoolSize` when `queueCapacity` is large and `corePoolSize` is small: `ThreadPoolTaskExecutor` fills core threads first, then queues tasks; it typically expands toward max only when the queue is full. If `queueCapacity = 0` is set, partitions exceeding concurrent capacity may be rejected immediately depending on the rejection policy. For the example with 8 partitions and 4 workers, a queue of 8 elements is an easy-to-control starting point.

`TaskExecutorPartitionHandler` can also use `SimpleAsyncTaskExecutor` in small examples, but a bounded thread pool better protects CPU, connection pools, and the database. The Spring Batch thread count cannot sustainably exceed the actual capacity of the database or target system.

## 5. Designing Partitions Without Missing or Duplicating Data

A good `Partitioner` must satisfy three conditions:

- **Coverage:** every record to be processed belongs to at least one partition.
- **Non-overlapping:** a record is assigned to only one partition in the same run.
- **Restart reproducibility:** the same job instance can re-identify partitions by key and the locked dataset, avoiding shifted boundaries or omissions after a failure.

The example uses `BETWEEN ? AND ?`, which is **closed** on both ends, so the next partition must start at `end + 1`. A common bug is setting `part0 = [1,2500]` and `part1 = [2500,5000]`: record 2500 will be processed twice. If you use the `[start, end)` convention, the SQL must be `id >= ? AND id < ?`, and boundary calculations must follow that same convention.

Computing `MIN/MAX(id)` at the start of a run is only appropriate when input data is static or the business accepts a snapshot defined that way. For tables undergoing concurrent inserts/updates/deletes, use a snapshot marker (e.g., `created_at <= :cutoff`), a fixed list of IDs, an ID range passed via job parameters, or a staging table. Avoid letting running partitions observe different sets of records over time. If a table is very sparse or heavily skewed, consider partitioning by key list, hash, or time bucket instead of uniform ID ranges.

## 6. Restart, Retry, and Data Consistency

Partitioning creates multiple independent `StepExecution` instances within the same job instance. When a partition fails, success/failure information is stored in `JobRepository`; during a valid **restart** of the same job instance, Spring Batch uses this metadata to decide which partitions need to run again. Do not confuse a restart with launching a new job instance using different `JobParameters`: a new job is normally treated as a full run.

Rules to follow in production environments:

1. **Keep partition names stable**, such as `part0`, `part1`, and keep splitting logic consistent on restart. If the input fluctuates heavily, freeze the partition list or boundaries for the job instance.
2. **Scope checkpoints properly:** stateful readers/writers must use `ItemStream` with state isolated per worker `StepExecution`; do not use `static` variables, singleton counters, or shared cursors.
3. **Design idempotent writes:** for example, `processed_orders.order_id` has a unique key and uses an upsert statement. During retry/restart or a crash at a commit boundary, reprocessing an ID does not create duplicate records.
4. **Retry selectively:** only retry transient errors (`TransientDataAccessException`, recoverable connection timeouts). Schema errors, malformed data, or business rule violations usually require investigation and direct handling. `retryLimit` is not the same as the job restart count.
5. **Confirm transaction boundaries:** commits/rollbacks happen per chunk within each partition. There is no encompassing transaction across all partitions; if a job fails after three partitions have finished, the data committed by those three partitions remains persisted.

The example writer uses upsert to prevent duplicate rows in the output table, but upsert does not solve all side effects. If a worker calls an email API, writes to a non-rollbackable file, or publishes messages to another system, you need idempotency keys, an outbox pattern, or a separate compensation process.

### Illustrating a Restart Scenario

| Partition | First Run | Restart of Same Job Instance |
| --- | --- | --- |
| `part0` | `COMPLETED` | Normally not re-executed |
| `part1` | `FAILED` mid-chunk | May re-run from the appropriate state/checkpoint |
| `part2` | `COMPLETED` | Normally not re-executed |
| `part3` | `FAILED` due to DB timeout | May retry/restart depending on configuration and error |

Exact behavior depends on persisted metadata, current state, and `Partitioner` logic; therefore, always **verify restart behavior by intentionally injecting failures** before using it on critical data.

## 7. Performance: Measure Before Increasing Concurrency

Increasing from 1 to 4 threads does not guarantee a 4x throughput increase. If the CPU is idle while the database has already hit its I/O limit, adding workers only increases wait time, contention, and connection counts. If data is heavily skewed, the worker handling the largest partition may leave other threads idle early.

A sensible tuning workflow:

1. Measure a baseline with one worker: records/second, job duration, read/write ratio, query time, CPU, RAM, IOPS, connection pool wait, and rollback count.
2. Test `poolSize = 2`, `4`, `8` sequentially, along with `gridSize` values sufficient to distribute work; keep test data and DB configuration comparable.
3. Observe the **duration of the slowest partition**, not just average throughput. If one partition is too large, change the data-splitting strategy or moderately increase the partition count.
4. Tune `chunkSize` independently of thread count. Chunks that are too small increase transaction overhead; chunks that are too large increase lock hold time, RAM usage, and reprocessing cost on failure.
5. Choose a concurrency level where throughput still improves while resources retain headroom, then test restart, cancellation, and shutdown.

Monitor metrics: `readCount`, `writeCount`, `filterCount`, `skipCount`, `rollbackCount`, `exitStatus`, execution duration of each worker `StepExecution`, active/queued/rejected thread counts, active/idle/pending JDBC pool counts, and DB CPU/I/O/lock wait. With 4 workers using `JdbcCursorItemReader`, each reader may hold its own connection during reading in addition to the connection used by the write transaction; size the JDBC pool accordingly and reserve connections for metadata and other operations.

### Common Operational Issues

| Symptom | Common Cause | How to Check and Resolve |
| --- | --- | --- |
| `TaskRejectedException` on startup | Pool and queue cannot accept all tasks | Check `gridSize`, `core/maxPoolSize`, `queueCapacity`, and rejection policy |
| Throughput does not rise despite more threads | DB/disk/CPU saturated; skewed partitions | Compare elapsed time, slow queries, and per-partition durations |
| Reader errors or mixed data across partitions | Stateful reader/processor shared; missing `@StepScope` | Check bean scopes and mutable state |
| Records processed twice | Overlapping ID ranges, non-idempotent retry/restart | Check boundary conditions, unique keys, and writer logic |
| Connection exhaustion / lock timeouts | Multiple workers holding connections or locks concurrently | Reduce concurrency, optimize SQL/indexes, inspect JDBC pool and transactions |
| Job restart produces unexpected results | Partitions changed because source data shifted | Freeze the dataset; keep partition names and boundaries stable |

## 8. When to Choose `TaskExecutorPartitionHandler`?

| Model | Characteristics | Best Suited When |
| --- | --- | --- |
| Single-threaded chunk step | One worker runs chunks sequentially | Small datasets, simple requirements |
| Multi-threaded step | Multiple chunks of the **same step** are processed concurrently | Reader/processor/writer and state are concurrency-safe; requires thorough thread-safety verification |
| **Local partitioning** with `TaskExecutorPartitionHandler` | Each partition has its own `StepExecution` and `ExecutionContext`; multiple threads in the same JVM | Data splits cleanly by ID, file, tenant, or time range; sufficient CPU/RAM/DB for multiple workers |
| Parallel flows/steps | Run different steps or business flows concurrently | Independent processing branches, not necessarily the same data type |
| Remote partitioning | Manager distributes partitions to other processes/nodes via middleware | A single JVM lacks resources or work must be distributed across multiple machines |

Local partitioning is a good starting point when data can be divided into independent parts and clear per-part checkpoints are needed. If the bottleneck is a single saturated database source, moving to remote partitioning will not automatically fix that bottleneck; first optimize queries, indexes, batch writes, or data architecture.

## 9. Configuration Verification Checklist

Before deploying, perform at least the following checks:

- **Correctness:** datasets with contiguous IDs, missing IDs, an empty table, fewer records than `gridSize`, and records sitting directly on partition boundaries.
- **Isolation:** each worker reads only its assigned set of records; no stateful reader is shared; the output has unique key constraints.
- **Resources:** thread pool, queue, JDBC connection count, timeouts, and DB limits match realistic workloads.
- **Resilience:** intentionally fail one partition mid-run; verify that restarting neither drops nor duplicates records and that completed partitions are handled according to metadata.
- **Observability:** logs include `jobExecutionId`, `stepExecutionId`, partition name, and timing/read/write/error metrics to trace issues when failures occur.

### Self-Practice Exercises

1. Load 100,000 test orders and run with `gridSize = 1`, `4`, `8`, `16` and a 4-thread pool. Build a comparison table of job duration, records/second, DB utilization, and the slowest partition duration.
2. Create skewed data: 90% of records in 10% of the ID range. Compare ID-range partitioning against partitioning based on groups with roughly equal record counts.
3. Intentionally throw a `TransientDataAccessException` in the second partition after a few chunks, then restart the same job instance. Inspect the metadata and output table to explain exactly which parts were re-executed.

`TaskExecutorPartitionHandler` addresses **parallel execution of local partitions**. The effectiveness and reliability of the solution depend directly on how data is split, the state scope of readers/writers, transaction/retry/restart policies, and sizing the thread pool to measured resources.

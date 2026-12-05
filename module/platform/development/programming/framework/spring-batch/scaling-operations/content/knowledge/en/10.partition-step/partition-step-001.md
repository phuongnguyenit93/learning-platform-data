# StepBuilder.partition with Java config

## 1. Why is `PartitionStep` needed?

When a Spring Batch job has to read and write millions of records, execution time can be bottlenecked by a single sequentially processing step. `PartitionStep` allows splitting the dataset into multiple independent parts (*partitions*), then executing the same **worker step** definition for each part. This is a way to scale Spring Batch horizontally at the work level; the example below uses multiple threads within the **same JVM**.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, this technique needs to be considered together with bottleneck measurement, connection limits, thread safety, retry/restart, and job operations. Increasing the number of partitions only helps when the data source and processing infrastructure can sustain the corresponding level of parallelism.

Suppose the `source_orders` table has 1,000,000 orders with stable IDs. One worker can read IDs from 1 to 125,000, the next worker reads from 125,001 to 250,000, and so on. Each worker writes results and updates the execution state of **that specific partition** in the Spring Batch JobRepository.

Concepts to distinguish:

| Component | Responsibility |
|---|---|
| **Manager step** (`PartitionStep`) | Initializes and coordinates the partitions, and aggregates execution results. |
| **`Partitioner`** | Creates `Map<String, ExecutionContext>`; each key is a partition name, and each context holds routing data for the worker. |
| **Worker step** | A regular `Step` (e.g., chunk-oriented) executed multiple times, each time with its own `StepExecution`. |
| **`PartitionHandler`** | Dispatches partitions to workers and waits for results; can process locally or delegate to other JVMs. |
| **`TaskExecutor`** | With local partitioning, determines how threads are allocated to workers. |
| **`gridSize`** | A hint for the number of partitions given to `Partitioner`; not synonymous with the number of concurrent threads. |

Processing flow:

~~~mermaid
flowchart TD
    A[Job ordersPartitionJob] --> B[Manager: ordersManagerStep]
    B --> C[Partitioner splits ID range]
    C --> P0[part0: minId / maxId]
    C --> P1[part1: minId / maxId]
    C --> PN[partN: minId / maxId]
    P0 --> H[TaskExecutor and PartitionHandler]
    P1 --> H
    PN --> H
    H --> W[Worker step: ordersWorkerStep]
    W --> R[Reader receives partition ExecutionContext]
    R --> X[Processor / Writer in transaction]
    X --> J[JobRepository saves StepExecution]
~~~

The branches into `ordersWorkerStep` in the diagram represent **multiple independent executions** of the same step definition, not a single worker sharing read state.

## 2. Java config structure with `StepBuilder.partition`

In Spring Batch 5.x, a local manager step is typically declared as a chained builder:

~~~java
new StepBuilder("ordersManagerStep", jobRepository)
    .partitioner("ordersWorkerStep", orderIdPartitioner)
    .step(ordersWorkerStep)
    .gridSize(8)
    .taskExecutor(partitionTaskExecutor)
    .build();
~~~

Explanation of each point:

1. `new StepBuilder(..., jobRepository)` creates the step and associates it with the Batch metadata repository.
2. `partitioner("ordersWorkerStep", ...)` sets the child step name and provides the data-splitting algorithm. This name must match the registered worker step name.
3. `step(ordersWorkerStep)` specifies the step definition to run on each partition.
4. `gridSize(8)` asks the partitioner to consider creating up to about eight parts, depending on how `partition(int gridSize)` is implemented.
5. `taskExecutor(...)` selects local execution with workers running on a thread pool.

There is no need to create eight worker step beans. Spring Batch creates `StepExecution` instances named `ordersWorkerStep:part0`, `ordersWorkerStep:part1`, ... and passes the corresponding `ExecutionContext` to each execution.

### Sample data

The example uses PostgreSQL and Java 17 with the Spring Batch 5.x API. The source table holds data that remains stable throughout a job run; the target table has a primary key to support safe repeated writes during retry or restart.

~~~sql
CREATE TABLE source_orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE processed_orders (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);
~~~

The application must have `DataSource`, `JobRepository`, `PlatformTransactionManager`, the Spring Batch metadata tables, and the appropriate JDBC/Batch dependencies configured. If using Spring Boot, auto-configuration can create these components; the snippet below shows only the job configuration.

### Complete configuration

~~~java
import java.math.BigDecimal;
import java.util.LinkedHashMap;
import java.util.Map;

import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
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
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrdersPartitionJobConfiguration {

    public record OrderRow(long id, BigDecimal amount) {}

    @Bean
    public Job ordersPartitionJob(
            JobRepository jobRepository,
            @Qualifier("ordersManagerStep") Step managerStep) {
        return new JobBuilder("ordersPartitionJob", jobRepository)
                .start(managerStep)
                .build();
    }

    @Bean
    public Step ordersManagerStep(
            JobRepository jobRepository,
            @Qualifier("ordersWorkerStep") Step workerStep,
            @Qualifier("orderIdPartitioner") Partitioner partitioner,
            @Qualifier("partitionTaskExecutor")
                    ThreadPoolTaskExecutor executor) {

        return new StepBuilder("ordersManagerStep", jobRepository)
                .partitioner(workerStep.getName(), partitioner)
                .step(workerStep)
                .gridSize(8)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    public ThreadPoolTaskExecutor partitionTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("batch-partition-");
        // Spring manages the lifecycle and initializes the executor bean.
        return executor;
    }

    @Bean
    public Partitioner orderIdPartitioner(JdbcTemplate jdbc) {
        return gridSize -> {
            Long min = jdbc.queryForObject(
                    "SELECT MIN(id) FROM source_orders", Long.class);
            Long max = jdbc.queryForObject(
                    "SELECT MAX(id) FROM source_orders", Long.class);

            Map<String, ExecutionContext> partitions =
                    new LinkedHashMap<>();

            if (min == null || max == null) {
                // Worker reads 0 rows, yet the job still has one valid partition.
                ExecutionContext empty = new ExecutionContext();
                empty.putLong("minId", 1L);
                empty.putLong("maxId", 0L);
                partitions.put("part0", empty);
                return partitions;
            }

            int requested = Math.max(1, gridSize);
            long width = Math.max(1, (max - min) / requested + 1);

            long start = min;
            int index = 0;
            while (start <= max) {
                long end = Math.min(max, start + width - 1);
                ExecutionContext context = new ExecutionContext();
                context.putLong("minId", start);
                context.putLong("maxId", end);
                partitions.put("part" + index++, context);

                if (end == max) {
                    break;
                }
                start = end + 1;
            }

            return partitions;
        };
    }

    @Bean
    public Step ordersWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("ordersReader")
                    JdbcCursorItemReader<OrderRow> reader,
            @Qualifier("ordersWriter")
                    JdbcBatchItemWriter<OrderRow> writer) {

        return new StepBuilder("ordersWorkerStep", jobRepository)
                .<OrderRow, OrderRow>chunk(100, transactionManager)
                .reader(reader)
                .writer(writer)
                .build();
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<OrderRow> ordersReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("ordersReader")
                .dataSource(dataSource)
                .sql("""
                    SELECT id, amount
                    FROM source_orders
                    WHERE id BETWEEN ? AND ?
                    ORDER BY id
                    """)
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxId);
                })
                .rowMapper((rs, rowNum) ->
                        new OrderRow(
                                rs.getLong("id"),
                                rs.getBigDecimal("amount")))
                .saveState(true)
                .build();
    }

    @Bean
    public JdbcBatchItemWriter<OrderRow> ordersWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OrderRow>()
                .dataSource(dataSource)
                .sql("""
                    INSERT INTO processed_orders(id, amount)
                    VALUES (:id, :amount)
                    ON CONFLICT (id)
                    DO UPDATE SET amount = EXCLUDED.amount
                    """)
                .itemSqlParameterSourceProvider(item ->
                        new MapSqlParameterSource()
                                .addValue("id", item.id())
                                .addValue("amount", item.amount()))
                .build();
    }
}
~~~

**Design decisions in the example:**

- `orderIdPartitioner` splits the **ID space**, not evenly by record count. When IDs have gaps or a skewed distribution, the number of rows per partition can vary significantly. The formula assumes the ID range does not overflow `long`; for extreme key values or very large ranges, overflow-safe arithmetic should be used.
- `ExecutionContext` holds `minId` and `maxId` per partition. These values are attached by Spring Batch to `StepExecution` and can be persisted in the JobRepository to support restart.
- `@StepScope` creates a dedicated reader per `StepExecution` and allows resolving `stepExecutionContext` when the worker starts. Returning the concrete type `JdbcCursorItemReader` lets Spring Batch recognize the `ItemStream` interface to invoke `open/update/close` and save checkpoints.
- `ORDER BY id` establishes a deterministic read order; each range uses an inclusive `BETWEEN` condition on both bounds, and the generated ranges are **non-overlapping**.
- `chunk(100, transactionManager)` commits in chunks of 100 items, establishing checkpoint boundaries; this size should be tuned based on DB latency, record size, and worker count.
- The writer uses an upsert on key `id` (PostgreSQL syntax) so re-executing a chunk does not cause duplicate records. For other database engines, adjust the syntax and idempotency strategy accordingly.
- The executor bean allows at most **4 concurrent threads**, even though `gridSize` is 8. Remaining partitions wait in the queue. The thread pool must not exceed the capacity of DB connections, CPU, and I/O.

If the application has additional `Step`, `Partitioner`, or `TaskExecutor` beans, `@Qualifier` prevents ambiguous dependency injection errors in Java config.

## 3. What happens when the job runs?

With contiguous IDs from 1 to 1,000, the partitioner receives `gridSize=8`, computes `width=125`, and returns:

| Partition | `minId` | `maxId` | Worker reads |
|---|---:|---:|---|
| `part0` | 1 | 125 | `1..125` |
| `part1` | 126 | 250 | `126..250` |
| `part2` | 251 | 375 | `251..375` |
| `part3` | 376 | 500 | `376..500` |
| `part4` | 501 | 625 | `501..625` |
| `part5` | 626 | 750 | `626..750` |
| `part6` | 751 | 875 | `751..875` |
| `part7` | 876 | 1000 | `876..1000` |

Spring Batch creates the corresponding `StepExecution` instances; the executor can process up to four workers simultaneously. The completion order of partitions does not necessarily follow ID order. When all workers complete successfully, the manager step can complete; if a partition fails, the job typically reports failure based on the aggregated outcome.

The example can start with a reader-and-writer-only pipeline, then add an `ItemProcessor<OrderRow, ProcessedOrder>` to normalize or compute values. If the processor stores counters, mutable caches, or temporary state, you must ensure no unsynchronized state is shared across workers. Per-partition state should live in a bean with an appropriate scope.

## 4. Choosing `gridSize` and thread count using metrics

A configuration with eight partitions and four workers is often better than eight threads if the DB can only sustain around four long-running queries or four concurrent write streams. Parameters should be tuned independently:

| Parameter | Impact | What to measure |
|---|---|---|
| `gridSize` | Number of work units the partitioner is asked to create | Row-count skew, slowest worker duration, planning time |
| `corePoolSize/maxPoolSize` | Number of partitions executing concurrently | CPU, I/O throughput, DB wait time |
| `queueCapacity` | Number of queued tasks in the executor | Memory pressure, backpressure behavior, rejected tasks |
| `chunkSize` | Number of items per commit | Transaction duration, locks, rollbacks, throughput |
| JDBC connection pool | Number of connections available for reader, writer, and metadata | Active/idle/waiting connections, timeouts |

For example, four workers using `JdbcCursorItemReader` may hold multiple source connections open while reading; the writer and JobRepository also need DB access. Therefore, `maximumPoolSize=4` **does not mean** configuring the JDBC pool with four connections is sufficient. Measure actual demand and leave reasonable headroom for metadata/transactions.

A controlled performance test approach: run the same dataset with 1, 2, then 4 workers; record total job time, throughput (items/sec), CPU, pool wait, SQL duration, and the duration of the slowest partition. If adding workers causes throughput to plateau or drop, the bottleneck is likely in the DB, locks, network, data source, or metadata write overhead rather than thread count.

## 5. Thread safety, independence, and restart

**Partitioning differs from a multi-threaded step.** In a multi-threaded step, multiple threads can participate in processing within a single `StepExecution`; in partitioning, each partition has its own `StepExecution` and context. Still, singleton beans referenced by workers can be shared across threads. Specifically:

- Place readers with cursors, read positions, or mutable counters in `@StepScope`, and do not store partition data in `static` variables.
- Singleton processors/writers should only hold immutable configuration or thread-safe resources. Never use an unsynchronized mutable `List`/`HashMap` to record state across workers.
- Split partitions into **non-overlapping** processing domains. If two workers can write to the same key, there must be explicit transactional, locking, or conflict-resolution mechanisms.
- Keep partition names stable (`part0`, `part1`, ...) and data boundary pairs consistent across restarts. If the source continuously receives inserts/deletes, use a snapshot, a fixed watermark/cutoff via JobParameters, or a finalized key set.
- Re-running a `JobInstance` to restart requires passing the exact same identifying JobParameters from the failed run; changing identifying parameters usually creates a new job instance and does not inherit incomplete state. `JobOperator.restart(executionId)` can be used depending on application setup.

Suppose `part2` fails after three chunks have committed. That worker's metadata stores its read state at the latest checkpoint; `COMPLETED` workers do not necessarily have to re-run when restarting the same job instance. The failed portion can resume from its checkpoint, depending on the reader/writer and how JobRepository persists state. **Restart should not be treated as a duplicate-prevention mechanism:** failures or side effects outside the transaction may still require an idempotent writer such as upsert, unique constraints, or explicit business controls.

Limitation of the example: `MIN/MAX(id)` is computed every time the partitioner is called, and the read SQL has no cutoff condition. Therefore, the example assumes the source table remains stable during execution and restart. If the source changes continuously, lock down the run's scope before partitioning and apply the same filter predicate in both the partitioner and the reader. For data with uneven ID distribution, you can partition by hash, time range, tenant, or a precomputed key list; you must still prevent duplicates and omissions.

## 6. Operations, monitoring, and error handling

When monitoring a job, inspect `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, and each partition's execution context in the JobRepository (or the corresponding observability tool). `readCount`, `writeCount`, `filterCount`, `skipCount`, `rollbackCount`, and `exitStatus` on **worker executions** help pinpoint slow or failing ID ranges; do not look only at the manager step.

| Symptom | Common cause | Mitigation |
|---|---|---|
| One partition runs much longer than others | Skewed ID range, SQL missing a suitable index | Inspect execution plan, measure row counts per range, change partitioning strategy |
| More workers but lower throughput | DB saturation, lock contention, undersized connection pool | Reduce concurrency, optimize SQL/batch writes, check connection wait |
| `minId`/`maxId` fail to resolve | Reader missing `@StepScope` or wrong context key | Check key names, bean scope, and actual `StepExecution` |
| Reader errors under concurrent execution | Mutable reader shared across threads, shared cursor | Isolate instance per step, avoid unsafe mutable singletons |
| Restart has missing/duplicate rows | Shifting read scope, unstable checkpoint, non-transactional side effects | Fix snapshot/cutoff, use a stable sort key and idempotent writer |
| Partition fails repeatedly | SQL timeout, dirty data, overly long transaction | Classify retryable errors, configure bounded retry/skip, reduce chunk size |

`retry` and `skip` are configured on the worker step for business-appropriate errors, such as `.faultTolerant().retry(...).retryLimit(...)` on the chunk step builder. Only retry potentially transient errors such as deadlocks/timeouts; never infinitely retry malformed data. Restart relies on the JobRepository, so the repository must be durable and metadata must not be arbitrarily purged.

### Minimum tests before scaling up load

1. Load 1,000 rows with contiguous IDs, run the job with `gridSize=8` and a 4-thread pool; compare `COUNT(*)` between the target and source tables, confirming every `id` appears exactly once.
2. Test with gapped IDs, IDs not starting at 1, and an empty table; no out-of-range records should appear. Verify the case where there are fewer partitions/rows than threads.
3. Intentionally fail one partition after a few chunks, restart the **same JobInstance**, and verify complete data with no repeated side effects.
4. Check active connection counts and connection pool wait times while four workers run concurrently.
5. Use a sufficiently large dataset to compare 1, 2, and 4 workers; keep DB configuration and input volume identical for meaningful comparisons.

## 7. When should you switch to another model?

Local partitioning is a good fit when there is a clean way to split the data and a single JVM still has sufficient CPU, RAM, connections, and bandwidth. If one host no longer has enough resources, you can keep the **manager + partition context + worker** model and use remote partitioning: the manager sends requests over messaging middleware while worker JVMs receive and execute them; this requires configuring messaging infrastructure, result correlation, timeouts, retries, monitoring, and more complex deployment.

If the work consists of **independent stages**, using parallel flows/steps can be easier to reason about than splitting a single dataset. If you only need parallel item processing and can guarantee thread safety, a multi-threaded step may be simpler. The decision should be based on how data can be split, restart requirements, and measured bottlenecks.

**Key takeaway:** `StepBuilder.partition(...)` is where **partitioner**, **worker step**, **grid size**, and **execution mechanism** are wired into a manager step. Effectiveness and reliability come from clear data boundaries, adequate resources, proper scoping, stable checkpoints, idempotent writers, and per-partition observability.

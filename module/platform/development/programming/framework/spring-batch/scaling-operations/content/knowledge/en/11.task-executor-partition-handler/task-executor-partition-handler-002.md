# Linking `TaskExecutor` with a Worker Step via `TaskExecutorPartitionHandler`

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal of scaling Spring Batch is to increase the throughput of large-data workloads using multi-threaded steps, parallel steps, partitioning, and appropriate distributed approaches while preserving result correctness, thread safety, retry/restart capability, and operability. In the **TaskExecutorPartitionHandler** chapter, the central question is: **how does the manager assign multiple partitions to a worker step for parallel execution using a `TaskExecutor` within the same JVM?**

The answer is to wire **three distinct components**: `Partitioner` defines the data ranges, `TaskExecutorPartitionHandler` receives the `StepExecution` instances and schedules them, and the **worker `Step`** holds the read/process/write logic for each partition. In Spring Batch 5.2.x, the handler's two most important calls are `setTaskExecutor(...)` and `setStep(...)`; the manager step uses `.partitionHandler(handler)` to plug into the partitioning flow.

## 1. Distinguishing the Executor, Handler, and Worker Step

| Component | Responsibility | Not Responsible For |
| --- | --- | --- |
| Manager `PartitionStep` | Coordinates a run with multiple partitions and collects aggregated results | Directly reading and writing each partition's data |
| `Partitioner` | Produces a `partitionName -> ExecutionContext` map, such as non-overlapping ID ranges | Spawning threads itself or processing items |
| `StepExecutionSplitter` | Creates or recovers `StepExecution` instances for partitions via metadata | Configuring the executor's thread count |
| `TaskExecutorPartitionHandler` | Submits each partition `StepExecution` to the `TaskExecutor` and invokes the corresponding **worker `Step`** | Splitting the dataset itself or replacing the processor/writer |
| `TaskExecutor` | Runs tasks on threads, enforcing pool and queue policies | Understanding Spring Batch transactions/checkpoints |
| Worker `Step` | Executes read/process/write or tasklet logic using the partition's `ExecutionContext` | Deciding the total partition count for the job |
| `JobRepository` | Persists manager/worker statuses, metadata, and restart information | Resolving non-idempotent side effects in external systems |

```mermaid
flowchart TD
    J[Job] --> M[Manager PartitionStep]
    M --> P[Partitioner: split data]
    P --> S[StepExecutionSplitter: create StepExecutions]
    S --> H[TaskExecutorPartitionHandler]
    H -->|setTaskExecutor| E[TaskExecutor: 4-thread pool]
    H -->|setStep| W[Shared Worker Step configuration]
    E --> X1[Partition 0: dedicated StepExecution + Context]
    E --> X2[Partition 1: dedicated StepExecution + Context]
    E --> X3[Partition 2: dedicated StepExecution + Context]
    X1 --> W
    X2 --> W
    X3 --> W
    X1 -.-> R[(JobRepository)]
    X2 -.-> R
    X3 -.-> R
```

The `setStep` arrow shows that the handler knows **which `Step` object to invoke**. It does **not** create a copy of the `Step` bean for each thread. Partitions have their own `StepExecution` and `ExecutionContext`; the worker `Step` bean can be the same instance invoked multiple times. Resources with per-partition state, especially readers, should be configured with `@StepScope` so a separate instance is created for each `StepExecution`.

## 2. Three Connections That Determine Parallel Execution

```text
managerStep
    .partitioner("orders.worker", orderRangePartitioner)
    .partitionHandler(localPartitionHandler)

localPartitionHandler
    .setStep(workerStep)                // Worker Step that executes each partition
    .setTaskExecutor(partitionExecutor) // Pool that schedules partitions
    .setGridSize(8)                     // Hint for how many partitions to create
```

Specifically:

1. **`.partitioner("orders.worker", ...)`** specifies the worker step name used when creating `StepExecution` metadata for partitions. It does not replace passing the worker step object to the handler. The name must match the defined worker `Step`.
2. **`handler.setStep(workerStep)`** registers the exact **`Step` to be executed**. The worker step configures its transaction manager, reader, processor, writer, and listeners like a normal Spring Batch step.
3. **`handler.setTaskExecutor(partitionExecutor)`** determines how multiple worker step executions are scheduled. Without an asynchronous executor, the handler defaults to `SyncTaskExecutor`, so partitions run sequentially.
4. **`handler.setGridSize(8)`** passes a *hint* for the number of slices to the splitter/partitioner. The number 8 does not automatically spawn 8 threads; `Partitioner` may return fewer partitions, and the pool only runs as many threads as it is allocated.
5. **`.partitionHandler(localPartitionHandler)`** connects the manager `PartitionStep` to the configured handler. Missing this connection means the manager will not use the handler you just created.

Distinguish this from configuring `.taskExecutor(...)` **directly on a chunk worker step**: that turns the chunk step itself into a multi-threaded step, which is **a different layer of concurrency**. When already running multiple worker partitions in parallel, it is usually best to keep each worker step executing chunks sequentially first; only enable additional multi-threading *inside* the worker if benchmarks prove a benefit and thread safety, transactions, and connection budgets are verified.

## 3. Complete Wiring Example: Spring Batch 5.2.x

Suppose the source table `source_order(id BIGINT PRIMARY KEY, amount DECIMAL(...))` contains 10,000 records with contiguous IDs from 1 to 10,000. The target table `processed_order` has a unique key on `id`. We want to split into **8 partitions**, with at most **4 partitions running concurrently** within one JVM. The example uses the **Spring Batch 5.2.x** and Spring Framework APIs; Java imports are omitted below to focus on wiring. The application must configure `DataSource`, `JobRepository`, `PlatformTransactionManager`, and Spring Batch context/`StepScope` as usual.

### Step A — Create a Pool Dedicated to Partitions

```java
@Bean
public ThreadPoolTaskExecutor partitionExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("orders-partition-");
    executor.initialize();
    return executor;
}
```

With a fixed pool of 4 threads, at most 4 partition tasks run at a time, and remaining tasks wait in the queue as long as capacity permits. Queue capacity is an **executor** limit and does not guarantee backpressure on task submission if the pool fills up; choose an appropriate rejection/timeout policy. Avoid an unbounded `SimpleAsyncTaskExecutor` when the number of partitions or concurrent jobs is large.

### Step B — Split Data Without Overlap

```java
@Bean
public Partitioner orderRangePartitioner() {
    return gridSize -> {
        long min = 1L;
        long max = 10_000L;
        long total = max - min + 1;
        int partitions = Math.max(1, gridSize);
        long blockSize = (total + partitions - 1) / partitions;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        int index = 0;
        for (long from = min; from <= max; from += blockSize) {
            long to = Math.min(max, from + blockSize - 1);
            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", from);
            context.putLong("toId", to);
            result.put("partition" + index++, context);
        }
        return result;
    };
}
```

With `gridSize = 8`, the example produces 8 ranges of 1,250 IDs each. `partition0` receives `[1, 1250]`, `partition1` receives `[1251, 2500]`, and so on up to `partition7` receiving `[8751, 10000]`. These contexts are attached to `StepExecution` instances named similarly to `orders.worker:partition0`, `orders.worker:partition1`, ... in metadata.

**Important assumption:** IDs 1–10,000 are fixed prior to execution and the source data remains consistent across restarts. This hardcoded ID split is for illustration only. In production, fetch min/max or a partition list from data pinned to the job instance, and handle empty tables, sparse IDs, overly large ranges, and concurrent source changes during job execution. On restart, keep **partition names and boundary semantics stable**.

### Step C — Reader Fetching Data from `StepExecutionContext`

```java
record OrderRow(long id, BigDecimal amount) {}

@Bean
@StepScope
public JdbcCursorItemReader<OrderRow> orderRangeReader(
        DataSource dataSource,
        @Value("#{stepExecutionContext['fromId']}") Long fromId,
        @Value("#{stepExecutionContext['toId']}") Long toId) {

    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("orderRangeReader")
            .dataSource(dataSource)
            .sql("SELECT id, amount FROM source_order "
                    + "WHERE id BETWEEN ? AND ? ORDER BY id")
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) -> new OrderRow(
                    rs.getLong("id"), rs.getBigDecimal("amount")))
            .build();
}
```

`@StepScope` is the critical link when **a shared worker `Step` bean** executes multiple `StepExecution` instances in parallel. When Spring constructs the job configuration, `fromId` and `toId` are not yet fixed values. When the worker step actually runs a partition, a scoped reader is created for that `StepExecution`, resolving both parameters via SpEL. Each partition gets its own cursor and checkpoint state instead of threads contending over a single cursor.

A `@StepScope` bean is scoped per **`StepExecution`**, not per chunk or per Java thread. When using a scoped proxy for an `ItemStream`, declare a sufficiently specific `@Bean` return type like `JdbcCursorItemReader` in the example so that `open/update/close` lifecycle methods are recognized and invoked properly by the framework.

### Step D — Worker Step Performing the Business Logic

```java
@Bean
public JdbcBatchItemWriter<OrderRow> processedOrderWriter(
        DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<OrderRow>()
            .dataSource(dataSource)
            .sql("INSERT INTO processed_order (id, amount) VALUES (?, ?)")
            .itemPreparedStatementSetter((item, ps) -> {
                ps.setLong(1, item.id());
                ps.setBigDecimal(2, item.amount());
            })
            .build();
}

@Bean
public Step workerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        @Qualifier("orderRangeReader") JdbcCursorItemReader<OrderRow> reader,
        JdbcBatchItemWriter<OrderRow> writer) {

    return new StepBuilder("orders.worker", jobRepository)
            .<OrderRow, OrderRow>chunk(100, transactionManager)
            .reader(reader)
            .writer(writer)
            .build();
}
```

The worker step **does not need** `.taskExecutor(partitionExecutor)`: the outer handler already runs multiple invocations of the worker step across multiple threads. The worker uses a chunk size of 100, a per-partition reader, and a writer that can be shared if it honors the thread-safety contract (`JdbcBatchItemWriter` 5.2 Javadoc states that it is thread-safe after configuration completes). In production, the transaction manager must match the `DataSource`, the SQL must match the database dialect, and an ID-based deduplication mechanism is needed if retries or external side effects occur. This example primarily demonstrates wiring; schema/migrations, sample data, connection configuration, logging, and skip/retry policies are omitted.

If each item needs transformation, you can add `.processor(itemProcessor)`; the processor must have no shared mutable state, or any shared dependencies must be evaluated for thread safety.

### Step E — Linking Executor and Worker Step in the Handler

```java
@Bean
public PartitionHandler localPartitionHandler(
        @Qualifier("workerStep") Step workerStep,
        @Qualifier("partitionExecutor") TaskExecutor partitionExecutor) {

    TaskExecutorPartitionHandler handler =
            new TaskExecutorPartitionHandler();
    handler.setStep(workerStep);                 // Worker Step to execute
    handler.setTaskExecutor(partitionExecutor);  // Pool running partitions
    handler.setGridSize(8);                      // Hint for 8 partitions
    return handler;
}

@Bean
public Step managerStep(
        JobRepository jobRepository,
        @Qualifier("orderRangePartitioner") Partitioner partitioner,
        @Qualifier("localPartitionHandler") PartitionHandler handler) {

    return new StepBuilder("orders.manager", jobRepository)
            .partitioner("orders.worker", partitioner)
            .partitionHandler(handler)
            .build();
}

@Bean
public Job partitionedOrdersJob(
        JobRepository jobRepository,
        @Qualifier("managerStep") Step managerStep) {

    return new JobBuilder("partitionedOrdersJob", jobRepository)
            .start(managerStep)
            .build();
}
```

Three places share `orders.worker` intentionally: **(1)** the `Step` name declared via `new StepBuilder("orders.worker", ...)`, **(2)** the name passed to `partitioner("orders.worker", ...)` so the splitter creates partition executions, and **(3)** the worker step instance passed to `handler.setStep(workerStep)`. In practice, `setStep` takes the bean object itself; it does not look up the bean solely by the string name passed to `partitioner`.

### Required Imports (Spring Batch 5.2.x)

```java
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
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;
```

Place the beans and `record OrderRow` in the same `@Configuration` class (or Spring-managed classes with the same bean names); the application requires Spring Batch JDBC and Spring JDBC matching version 5.2.x. You can use Spring Boot Batch auto-configuration or an appropriate Batch infrastructure setup; avoid overlapping multiple `JobRepository`/`StepScope` configurations. The snippet focuses on **handler-executor-worker wiring**, so providing database infrastructure and test data belongs to the host application.

> **Version differences:** the Java code above uses the no-arg `TaskExecutorPartitionHandler()` and `.setStep(...)`, `.setTaskExecutor(...)` per the 5.2.x API. Spring Batch 6.x documentation includes examples using a constructor accepting `Step` and `TaskExecutor`; reader/writer packages/APIs also differ. When switching versions, consult the exact Javadoc of the installed dependencies and adjust imports, builders, and transaction configuration. Do not assume 5.2.x snippets will compile unmodified on 6.x.

## 4. What Happens When the Job Starts Running?

Assume 8 partitions and a 4-thread pool:

```mermaid
sequenceDiagram
    participant J as Job / Manager Step
    participant R as JobRepository
    participant H as TaskExecutorPartitionHandler
    participant E as TaskExecutor: 4 threads
    participant W as Worker Step

    J->>R: Create manager StepExecution
    J->>R: Create/fetch 8 partition StepExecutions + ExecutionContexts
    J->>H: handle(partition executions)
    H->>E: Submit partition0 ... partition7
    par 4 concurrent partitions
        E->>W: execute(StepExecution partition0)
        W->>R: checkpoint/commit partition0
    and
        E->>W: execute(StepExecution partition1)
        W->>R: checkpoint/commit partition1
    and
        E->>W: execute(StepExecution partition2)
        W->>R: checkpoint/commit partition2
    and
        E->>W: execute(StepExecution partition3)
        W->>R: checkpoint/commit partition3
    end
    E->>W: Run remaining partitions as slots open
    W-->>H: StepExecution result for each partition
    H-->>J: Collection of completed StepExecutions
    J->>R: Aggregate status for manager StepExecution
```

This is a logical view of the lifecycle; Spring Batch has internal implementation details such as `FutureTask`, splitters, and aggregators. Each worker step has its own `StepExecution` to count reads/writes/skips and store checkpoints. Completion order is **not guaranteed**: a smaller partition may finish first even if submitted later.

In the example, `gridSize = 8` while the pool has 4 threads. There are 8 work units, **not 8 workers running simultaneously**. Approximate runtime is influenced by the thread count and the longest partition; adding partitions can help balance load if slices take uneven times, but it also increases the cost of creating step executions, readers, transactions, and metadata.

## 5. `gridSize`, Thread Count, and Chunk Size Have Different Effects

| Parameter | What It Actually Controls | Example | Common Pitfall |
| --- | --- | --- | --- |
| `handler.setGridSize(8)` | Partition count hint requested from `Partitioner` by the splitter | 8 ID ranges | Does not mean 8 Java threads |
| `executor.setCorePoolSize(4)` | Core thread count in the pool | 4 worker threads | Does not automatically split data into 4 parts |
| `executor.setMaxPoolSize(4)` | Maximum thread limit | No more than 4 running tasks | Does not account for other jobs/pools contending on DB |
| `executor.setQueueCapacity(8)` | Maximum tasks waiting in the pool queue | 4 running, 4 waiting with 8 partitions | When multiple jobs share the pool, the queue can fill and cause rejections |
| `chunk(100, transactionManager)` | Target items per transaction chunk | About 13 chunks per 1,250-item partition | Not directly tied to partition count or thread count |

`gridSize` is often set close to the thread count when partitions are relatively balanced. It can be set higher than the thread count to break the data range into smaller slices and reduce **skew** (unequal partition sizes), though `Partitioner` decides the actual count and **on restart the prior split must be preserved**. You cannot change `gridSize` and assume already-persisted partition metadata will be safely re-sliced.

A case worth measuring: 8 partitions where one partition contains 70% of records due to skewed IDs. Even with 4 threads, most workers sit idle waiting for the heaviest partition. Split by actual volume, time, file, stable hash key, or use more smaller partitions rather than merely increasing pool size.

## 6. Thread Safety and `@StepScope` Considerations

**Local partitioning** can cause the same `Step` bean to execute multiple `StepExecution` instances concurrently. This differs from a sequential step running only one execution. Distinguish carefully:

- **Per-partition state:** `ExecutionContext`, cursors, checkpoints, source/target files, and temporary buffers should belong to each `StepExecution` or be isolated explicitly via transactions. `@StepScope` creates per-partition readers/processors/writers when needed.
- **Shared state:** singleton beans such as services, caches, writers, or clients shared across multiple partitions must be thread-safe if invoked concurrently.
- **Transactions:** each worker chunk has its own step transaction; a Java field or `AtomicLong` is not transactional data and does not automatically roll back when a chunk fails.
- **ThreadLocal:** do not use it as a business data source or checkpoint. Thread pools reuse threads, and a restart may run a partition on a different thread.

A **broken** example using a singleton reader that holds a cursor across multiple partitions:

```java
@Bean
public JdbcCursorItemReader<OrderRow> wrongSingletonReader(DataSource ds) {
    // Does not read fromId/toId from StepExecutionContext;
    // multiple partitions may contend over the cursor, duplicating or missing records.
    return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("sharedReader")
            .dataSource(ds)
            .sql("SELECT id, amount FROM source_order ORDER BY id")
            .rowMapper((rs, n) -> new OrderRow(
                    rs.getLong("id"), rs.getBigDecimal("amount")))
            .build();
}
```

Move the reader to `@StepScope` and bind each partition's actual ID range, as shown in Step C. `@StepScope` alone does not make **all dependencies** thread-safe: if a shared service holds a mutable `ArrayList` or an unsynchronized cache, race conditions still occur. Likewise, if two partitions write the same ID, a scoped writer does not replace database unique constraints or locking.

## 7. Restart, Checkpointing, and Avoiding Duplicate Processing

One advantage of partitioning is that each partition has its own **`StepExecution` and status**. For example, out of 8 partitions, 6 succeed, 1 fails on read, and 1 fails on write: the manager step is typically marked failed; when restarting the same `JobInstance` via Spring Batch mechanisms, completed partitions can be skipped while failed partitions resume from persisted state. Actual behavior depends on metadata state, restart settings, and the reader/writer's checkpoint capability.

Protect the following properties:

1. **Stable partition names and boundaries.** Do not arbitrarily change ID range partitioning between the initial run and a restart. To create fresh ranges for a new job, differentiate via appropriate `JobParameters`/`JobInstance`.
2. **Persistable checkpoints.** Readers are `ItemStream` instances opened, updated, and closed by Spring Batch according to lifecycle hooks; do not hide cursors inside singletons outside metadata management.
3. **Stable data sources.** A cursor reader restarting by read position can misbehave if rows are inserted/deleted/updated in the source table or if query ordering shifts. Use a fixed snapshot/dataset and a deterministic `ORDER BY`.
4. **Idempotent target writes.** Committed chunks may already be visible when a messaging step or side effect fails. For inserts, use unique keys and an upsert/dedup strategy if business logic allows reruns; do not blindly swallow all duplicate errors.
5. **Failure handling without dropping items.** Executor rejections due to a full queue must surface as observable, recoverable failures per configuration, never caught and ignored in a way that makes the manager report false success.

**Accurate distinction:** thread safety for reader/processor/writer does not guarantee **exactly-once** delivery for external non-transactional side effects. When a worker calls an API or writes files outside the database, design idempotency keys, staging/atomic renames, outbox patterns, or proper reconciliation jobs.

## 8. Common Wiring Errors and How to Diagnose Them

| Symptom | Common Cause | How to Verify / Fix |
| --- | --- | --- |
| Only one thread observed despite multiple partitions | Handler was not given an async executor; using default `SyncTaskExecutor`; or only 1 partition exists | Check `setTaskExecutor`, thread names, and actual `StepExecution` count |
| `TaskExecutorPartitionHandler` fails init due to missing `Step` | Forgot `setStep` or passed null | Inject the worker step bean and inspect `handler.getStep()` |
| Manager runs but workers get wrong data | Wrong name passed to `partitioner(...)`; missing key in `StepExecutionContext`; `@StepScope` missing | Compare `Step` names, log `stepExecutionId`, `fromId`/`toId`, and partition metadata |
| All partitions read the same ID range | Singleton reader or SpEL expression fails to read context | Use `@StepScope`; inspect SQL parameters and IDs read per partition |
| Duplicate or missing output | Overlapping partition ranges; mutable source; shared reader state | Verify min/max, `ORDER BY`, snapshot, and target unique keys |
| Pool full and tasks rejected | High `gridSize`, small queue, multiple jobs sharing the pool | Measure active/queue/rejected counts, adjust limits and failure handling |
| Adding threads does not speed up the job | DB connection pool, locks, writer, disk, or one overly heavy partition | Benchmark per partition, measure wait times and skew; tune partitioning |
| Rerun fails with `DuplicateKeyException` | Side effect already committed while checkpoint/restart or reload hit the same business ID | Verify transactions, job state, and idempotency; do not disable unique constraints |
| `@StepScope` present yet race still happens | A singleton dependency invoked by the scoped bean is not thread-safe | Audit the entire call chain, not just annotations on the reader |

## 9. Meaningful Testing Before Going to Production

For the 10,000-ID and 8-partition example, verify both **committed data** and **metadata**:

1. **Happy path:** `Job` finishes `COMPLETED` with exactly 8 worker `StepExecution` instances matching expected names/IDs; the union of output IDs equals the exact source set with no duplicates or gaps. Total `readCount`/`writeCount` aligns with sample data and configured filters/skips.
2. **True concurrency check:** log thread name, `stepExecutionId`, `partitionName`, and start/end timestamps; you should observe up to ~4 workers active concurrently. Swap the executor to `SyncTaskExecutor` in a control test to confirm the difference.
3. **Boundary testing:** overlapping or gapped ID ranges must fail tests; test datasets with ID gaps, skewed data, fewer records than `gridSize`, and empty partitions.
4. **Failure testing:** trigger a write error in one partition after several chunks, verify the manager does not report false success; restart the same job instance and verify output data and checkpoints.
5. **Resource testing:** test 2, 4, and 8 workers on the same dataset, measuring committed items/second, job duration, CPU, heap/GC, connection pool wait, locks, queue depth/rejections, and slowest partition duration.
6. **Shutdown/cancellation testing:** stop the job while multiple workers are active, verify error/status signaling and recoverability; ensure no unmanaged tasks keep running after a false manager completion.

A trustworthy outcome is more than `BatchStatus.COMPLETED`: if 10,000 input records have no filters, the target must hold **10,000 unique business IDs**, accurate values, and no out-of-range IDs. A job marked complete while missing 500 IDs due to a buggy partitioner is still a business failure.

## 10. Sizing Partitions and Threads to Real Resources

No `gridSize = CPU cores × N` rule fits every workload. With 4 concurrent worker chunks each using a DB connection, the DB pool needs enough connections for workers, `JobRepository`, and other application traffic; if workers call an external API, API quota may be the tighter limit.

**Hypothetical measurement example** (not official benchmark results):

| `gridSize` | Thread Pool | Duration | Observation | Decision |
| ---: | ---: | ---: | --- | --- |
| 1 | 1 | 40 min | Baseline, CPU idle | Candidate to scale |
| 4 | 4 | 14 min | DB has headroom, slices relatively balanced | Beneficial |
| 8 | 4 | 12 min | Smaller partitions interleave, reducing tail latency | Strong candidate |
| 16 | 4 | 12 min | Metadata/checkpoint overhead grows, throughput flat | No need for more partitions |
| 16 | 8 | 13 min | DB connection wait/locking increases | Excessive for DB |

Before changing configuration, ask: is data evenly distributed, do partitions keep cursors open long, do writers contend on the same table/locks, and is job duration dominated by CPU, DB, I/O, or APIs? A moderate number of relatively large partitions can be easier to restart and operate than thousands of tiny ones.

If a workload requires **multiple JVMs/machines**, `TaskExecutorPartitionHandler` directly executes only locally in a single JVM. Consider **remote partitioning** with a broker and `MessageChannelPartitionHandler` instead of expecting a higher `gridSize` to dispatch work to other hosts. If you need multiple completely independent flows in parallel, use **parallel steps**; if you only want concurrent chunks within one step, that is a different model from **local partitioning**. Choose based on data boundaries, transactions, and measured bottlenecks.

## 11. Checklist for Linking `TaskExecutor` with a Worker Step

- [ ] Manager is built with `partitioner(workerStepName, partitioner)` and `.partitionHandler(handler)`.
- [ ] Worker name in metadata matches the created `Step`; `handler.setStep(actualWorkerStep)` receives the actual `Step` object.
- [ ] `handler.setTaskExecutor(boundedExecutor)` receives the intended pool; no accidental synchronous execution remains.
- [ ] `gridSize` matches the data-splitting strategy; partition count is not confused with thread count.
- [ ] Readers and partition-specific state are isolated via `StepExecutionContext` and `@StepScope` when needed.
- [ ] Singleton writers/processors/services safely handle concurrent partitions or are appropriately scoped/synchronized.
- [ ] Metadata records, `JobRepository`, transaction manager, and source/target data support clean restarts.
- [ ] Verified that full queues, worker failures, rollbacks, and restarts neither drop nor duplicate business data.
- [ ] Benchmarked **committed** throughput, connection pool utilization, queue behavior, CPU/GC, and partition skew.
- [ ] Configuration and imports are verified against the exact Spring Batch version in use.

**Key takeaway:** the decisive link in local partitioning is `managerStep → PartitionHandler → (TaskExecutor + worker Step)`. `TaskExecutor` runs the **partition `StepExecution` instances**, `Step` encapsulates the business logic, and `ExecutionContext` isolates each partition's data. Wire these three connections properly, then verify scoping, transactions, checkpoints, and resources to make partitioning a safe scaling strategy.

## Official References

- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): configuring manager `PartitionStep`, `TaskExecutorPartitionHandler`, `gridSize`, `Partitioner`, and `@StepScope`.
- [Spring Batch 5.2 — `TaskExecutorPartitionHandler` API](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): `setStep`, `setTaskExecutor`, `afterPropertiesSet`, and `doHandle`.
- [Spring Batch 5.2 — `Partitioner` API](https://docs.spring.io/spring-batch/docs/5.2.2/api/org/springframework/batch/core/partition/support/Partitioner.html): conventions for generating partition contexts and names.
- [Spring Batch — `StepScope` API](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/core/scope/StepScope.html): `StepExecution`-scoped lifecycle and late-binding context.
- [Spring Batch — `JdbcBatchItemWriter` API](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/item/database/JdbcBatchItemWriter.html): thread-safety contract of the writer after configuration completes.

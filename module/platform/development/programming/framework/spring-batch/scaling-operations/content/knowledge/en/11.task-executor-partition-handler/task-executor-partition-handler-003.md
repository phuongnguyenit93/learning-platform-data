# Wiring the Delegate Step in `TaskExecutorPartitionHandler`

## 1. The Problem to Solve

When a Spring Batch job has to process millions of records, you can split the dataset into multiple **partitions** and have threads process independent slices of data. In the **local partitioning** model, `TaskExecutorPartitionHandler` receives the partition `StepExecution` instances and dispatches them to a `TaskExecutor` running within the same JVM.

The crux of the configuration is **wiring the right worker step (delegate step)**: the handler must know *which Step executes the business logic* for each partition. If you only create a `Partitioner` and a thread pool without attaching a delegate, no data-processing step is assigned to the threads.

After this lesson, you will be able to:

- Distinguish `managerStep`, `Partitioner`, `TaskExecutorPartitionHandler`, `TaskExecutor`, and `workerStep`.
- Bind a specific `Step` to the handler via `setStep(...)`, while declaring the matching delegate name in `partitioner(...)`.
- Pass a dedicated data range to each worker execution via `StepExecutionContext` and `@StepScope`.
- Verify that partitions actually run, support restarts, and do not step on each other's data.

> **Version scope:** the Java example below uses Spring Batch **5.x** APIs (`StepBuilder(name, jobRepository)`, `JobBuilder(name, jobRepository)`). When implementing on Spring Batch 6.x, check the API signatures and packages for the version in use.

## 2. What Is a Delegate Step?

In partitioning, the **manager step** is a coordinating `PartitionStep`. It does not directly read and write individual business records. It creates or retrieves `StepExecution` instances for the partitions, then invokes `PartitionHandler` to execute them.

The **delegate step** (or **worker step**) is the `Step` definition that contains the actual processing logic: a tasklet or a reader–processor–writer chain. `TaskExecutorPartitionHandler` holds a reference to this `Step` definition, and for each slice it invokes that step with **a different `StepExecution`**. Therefore, *the same `Step` bean* can serve multiple partitions, while each execution's name, `ExecutionContext`, status, metrics, and transaction are managed separately.

| Component | Responsibility | Main Configuration |
| --- | --- | --- |
| `Partitioner` | Splits data into `ExecutionContext` maps, each representing a unit of work | `partition(int gridSize)` |
| `managerStep` (`PartitionStep`) | Creates/tracks partitions and aggregates results | `.partitioner("workerStep", partitioner)` |
| `TaskExecutorPartitionHandler` | Receives worker `StepExecution` instances, runs them locally, and waits for results | `setStep(workerStep)`, `setTaskExecutor(...)` |
| `TaskExecutor` | Determines which tasks run concurrently on which threads | `ThreadPoolTaskExecutor` |
| `workerStep` (delegate) | Runs business logic for the data range stored in the partition's context | `Tasklet` or chunk step, `@StepScope` components |

High-level execution flow:

```mermaid
flowchart TD
    J[Job] --> M[managerStep: PartitionStep]
    M --> P[Partitioner]
    P --> C[Dedicated ExecutionContext per partition]
    C --> H[TaskExecutorPartitionHandler]
    H --> T[TaskExecutor: thread pool]
    T --> E0[workerStep:partition0]
    T --> E1[workerStep:partition1]
    T --> EN[workerStep:partitionN]
    E0 --> W[workerStep: shared delegate definition]
    E1 --> W
    EN --> W
    W --> R[StepExecution result per partition]
    R --> M
```

The boxes `workerStep:partition0` and `workerStep:partition1` represent **distinct executions**, not separate `Step` beans. The arrow returning to the manager illustrates result collection and aggregation, not individual workers directly calling the manager.

## 3. Wiring the Delegate with Java Configuration

Suppose the table `staging_event(id, processed)` contains records with key `id` and boolean flag `processed`. A job needs to mark IDs from **1 to 10,000** as processed. We split into four non-overlapping ranges and run up to four workers in parallel.

The example below assumes the application has already configured `JobRepository`, `PlatformTransactionManager`, `DataSource`, and `JdbcTemplate` (for example, with Spring Boot). Before running, the `staging_event` table must exist and the ID range must match the actual data.

```java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.StepContribution;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.PartitionHandler;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.partition.support.TaskExecutorPartitionHandler;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.scope.context.ChunkContext;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.step.tasklet.Tasklet;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.batch.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class LocalPartitionJobConfig {

    @Bean
    public Partitioner idRangePartitioner() {
        return gridSize -> {
            if (gridSize <= 0) {
                throw new IllegalArgumentException("gridSize must be positive");
            }

            long firstId = 1L;
            long lastId = 10_000L;
            long totalIds = lastId - firstId + 1;
            long partitionSize = Math.max(1L, (totalIds + gridSize - 1) / gridSize);

            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
            int index = 0;
            for (long fromId = firstId; fromId <= lastId; fromId += partitionSize) {
                long toId = Math.min(fromId + partitionSize - 1, lastId);
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", fromId);
                context.putLong("toId", toId);
                partitions.put("partition" + index++, context);
            }
            return partitions;
        };
    }

    // A dedicated Tasklet is created per partition StepExecution.
    @Bean
    @StepScope
    public RangeUpdateTasklet rangeUpdateTasklet(
            JdbcTemplate jdbcTemplate,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {
        return new RangeUpdateTasklet(jdbcTemplate, fromId, toId);
    }

    public static class RangeUpdateTasklet implements Tasklet {
        private final JdbcTemplate jdbcTemplate;
        private final long fromId;
        private final long toId;

        public RangeUpdateTasklet(JdbcTemplate jdbcTemplate, long fromId, long toId) {
            this.jdbcTemplate = jdbcTemplate;
            this.fromId = fromId;
            this.toId = toId;
        }

        @Override
        public RepeatStatus execute(StepContribution contribution, ChunkContext chunkContext) {
            int updated = jdbcTemplate.update(
                    "UPDATE staging_event SET processed = TRUE " +
                    "WHERE id BETWEEN ? AND ? AND processed = FALSE",
                    fromId, toId);
            contribution.incrementWriteCount(updated);
            return RepeatStatus.FINISHED;
        }
    }

    @Bean
    public Step workerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            RangeUpdateTasklet rangeUpdateTasklet) {
        return new StepBuilder("workerStep", jobRepository)
                .tasklet(rangeUpdateTasklet, transactionManager)
                .build();
    }

    @Bean
    public ThreadPoolTaskExecutor partitionTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("partition-");
        return executor;
    }

    @Bean
    public TaskExecutorPartitionHandler partitionHandler(
            @Qualifier("workerStep") Step workerStep,
            @Qualifier("partitionTaskExecutor") TaskExecutor executor) {
        TaskExecutorPartitionHandler handler = new TaskExecutorPartitionHandler();
        handler.setStep(workerStep);         // Wire the business delegate
        handler.setTaskExecutor(executor);   // Allow partitions to run in parallel
        handler.setGridSize(4);              // Hint for partition count
        return handler;
    }

    @Bean
    public Step managerStep(
            JobRepository jobRepository,
            Partitioner idRangePartitioner,
            PartitionHandler partitionHandler) {
        return new StepBuilder("managerStep", jobRepository)
                .partitioner("workerStep", idRangePartitioner)
                .partitionHandler(partitionHandler)
                .build();
    }

    @Bean
    public Job localPartitionJob(
            JobRepository jobRepository,
            @Qualifier("managerStep") Step managerStep) {
        return new JobBuilder("localPartitionJob", jobRepository)
                .start(managerStep)
                .build();
    }
}
```

In the code above, **three places must match semantically**:

1. The `workerStep` bean has Step name `"workerStep"` and actually holds the data-update logic.
2. `.partitioner("workerStep", idRangePartitioner)` informs the manager of the worker name used when creating `StepExecution` instances, e.g., `workerStep:partition0`.
3. `handler.setStep(workerStep)` passes **that exact worker Step object** for the handler to invoke per partition.

The `setStep(...)` call is where the **delegate wiring** directly occurs. `setTaskExecutor(...)` only chooses how tasks are dispatched, without replacing the delegate. For maintainability, keep the worker name consistent across `StepBuilder`, `partitioner(...)`, and the bean declaration; pay attention to letter casing as well.

## 4. Why Use `@StepScope` for Worker Logic?

In the example, `idRangePartitioner` creates the following contexts for `gridSize = 4`:

| Partition | `fromId` | `toId` | Expected `StepExecution` Name |
| --- | ---: | ---: | --- |
| `partition0` | 1 | 2,500 | `workerStep:partition0` |
| `partition1` | 2,501 | 5,000 | `workerStep:partition1` |
| `partition2` | 5,001 | 7,500 | `workerStep:partition2` |
| `partition3` | 7,501 | 10,000 | `workerStep:partition3` |

All workers use the same `workerStep` **definition**, yet each worker has a `StepExecutionContext` holding its own ID bounds. `@StepScope` lets Spring instantiate `RangeUpdateTasklet` at the moment a `StepExecution` begins and resolve values via:

```java
@Value("#{stepExecutionContext['fromId']}") Long fromId
@Value("#{stepExecutionContext['toId']}") Long toId
```

If you replace these two values with mutable fields on a singleton tasklet, threads could overwrite each other's bounds and update the wrong records. Therefore, **keep the `Step` as a regular bean**, and apply `@StepScope` (or per-execution isolation) only to components that require per-partition state (readers, stateful processors, stateful writers, tasklets, etc.). Do not annotate the `Step` bean itself with `@StepScope`.

For very large datasets, a tasklet executing a single `UPDATE` over an entire range as in the example is only viable if the database can handle that transaction. In real systems, replace it with a **chunk-oriented worker step** to read/write in batches, bound transactions, and apply item-level skip/retry. The handler's **delegate wiring** remains unchanged.

## 5. Auto-Wiring via `PartitionStepBuilder` as an Alternative

When you do not need a separate handler bean, Spring Batch provides a shorter local partitioning setup:

```java
return new StepBuilder("managerStep", jobRepository)
        .partitioner("workerStep", idRangePartitioner)
        .step(workerStep)
        .gridSize(4)
        .taskExecutor(partitionTaskExecutor)
        .build();
```

With this style, the builder uses `.step(workerStep)` and `.taskExecutor(...)` to construct an appropriate handler. Conversely, when you **already pass an explicit `partitionHandler(...)`**, configure `setStep(...)`, `setTaskExecutor(...)`, and `setGridSize(...)` **on that handler itself**. According to the `PartitionStepBuilder` API, `taskExecutor(...)` on the builder is ignored once an explicit `PartitionHandler` is supplied. Avoid mixing both styles and expecting builder thread-pool settings to override the handler.

## 6. Thread Safety, Performance, and Restart

### Thread Safety and Transactions

- Partitions must own **non-overlapping** data ranges, or writes must have explicit conflict prevention. In the example, `BETWEEN` ranges are partitioned by ID and never intersect.
- `JdbcTemplate` can be shared across threads; objects holding read cursors, counters, caches, or buffers that vary per partition must be isolated per `StepExecution` or properly synchronized.
- Each `TaskletStep` runs its transaction according to the configured `PlatformTransactionManager`. One partition's transaction is **not** shared with another partition; one partition failing does not roll back updates committed by other partitions.
- Using four threads does not guarantee a 4x speedup. Measure connection pool limits, lock/I/O contention, CPU, query duration, and partition size before increasing parallelism.
- `gridSize` is a **hint** to the splitter/partitioner for the number of partitions; `ThreadPoolTaskExecutor` is what limits concurrent tasks. A custom `Partitioner` may return a partition count different from `gridSize`.

### Restart and Idempotency

Spring Batch stores each `StepExecution` status in `JobRepository`. When restarting **the same `JobInstance`** after a failure, `COMPLETED` partitions normally do not re-run; failed or incomplete partitions are handled according to the framework's restart mechanism. Stable partition names make comparing results across runs straightforward.

The example uses `AND processed = FALSE`: re-running the same ID range will not update rows already marked. This is a form of **SQL-level idempotency**, useful if a task is retried. For logic with non-DB side effects (sending emails, calling APIs, writing files), you must add idempotency keys or safe replay mechanisms per work item; Spring Batch metadata alone does not protect external systems from duplicate side effects.

Partition splits must stay consistent within a run and its restart. Do not recompute min/max against mutated data or generate partitions with different names, as doing so can miss or double-process records. For mutating data, lock a watermark/snapshot via job parameters or persist appropriate boundaries.

## 7. Verifying the Delegate Wiring

After preparing Spring Batch metadata and test data, verify in sequence:

1. **Run the job:** for IDs 1–10,000, the handler uses up to four threads; data should split into four ranges as shown in the table in Section 4.
2. **Inspect metadata:** look for executions named `workerStep:partition0` through `workerStep:partition3`, alongside `managerStep`. Each worker's `WRITE_COUNT` reflects the number of updated rows in the example (if all initially had `processed = FALSE`, the expected sum is 10,000).
3. **Inspect data:** no rows in the target ID range remain `processed = FALSE`; IDs outside the range are untouched by this job.
4. **Test restart:** intentionally fail one partition in a test environment, re-run with the same identifying job parameters, and verify previously completed partitions are not re-executed while the failed slice resumes properly.
5. **Load test:** test concurrency levels 1, 2, and 4 on the same dataset, comparing throughput, duration, CPU, DB connection pool usage, and lock waits; do not blindly add threads if the DB is already saturated.

Reference query to inspect `StepExecution` rows for a job execution (table/column names follow the standard Spring Batch metadata schema):

```sql
SELECT STEP_NAME, STATUS, READ_COUNT, WRITE_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

With a tasklet worker running `UPDATE`, `READ_COUNT` may be 0; this lesson increments `WRITE_COUNT` via `StepContribution.incrementWriteCount(updated)`. Actual values depend on initial data and job state.

### Common Configuration Pitfalls

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Handler fails initialization or does not execute worker | Forgot `setStep(workerStep)` or passed wrong Step | Inject the right delegate bean and call `setStep(...)` before running the job |
| Only one thread processes work | No async executor attached; handler defaults to synchronous execution | Use `ThreadPoolTaskExecutor` and call `handler.setTaskExecutor(...)` |
| Thread pool configured on builder has no effect | Explicit `.partitionHandler(...)` is also used | Configure the executor directly on the handler |
| All partitions process the same ID range | Processing bean uses shared state or fails to read partition context | Use `@StepScope` for components needing `fromId`/`toId`; check key names and types |
| Restart causes duplicate updates/transmissions | Non-idempotent side effects or shifted partition boundaries | Use idempotency keys, stable boundaries, and test restarts |
| More threads make the job slower | DB pool, locks, or I/O saturated | Measure bottlenecks; tune partition count, pool size, and slice size |

## 8. Design Takeaways

`TaskExecutorPartitionHandler` is a way to **scale local partitioning** across multiple threads within the same JVM. For it to execute properly, the handler must be **wired to a delegate worker Step**; the worker name in `.partitioner(...)` must accurately represent that Step's role; and per-partition data must flow through `StepExecutionContext` into components safe under concurrency. Start with non-overlapping data splits, bound threads to real resources, verify restart behavior, and then scale the workload.

**Official references:**

- [Spring Batch Reference — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/scalability.html).
- [Spring Batch 5.2 API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html).
- [Spring Batch 5.2 API — PartitionStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html).
- [Spring Batch Reference 5.2 — Late Binding of Job and Step Attributes](https://docs.spring.io/spring-batch/reference/5.2/step/late-binding.html).

# StepExecution for Each Partition

## 1. Context and objectives

In the **JobRepository** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is not only to process large data faster using multi-threaded steps, parallel steps, partitioning, or distributed models, but also to understand **how the system records progress and recovers work**. When a step is split into multiple partitions, Spring Batch uses a separate `StepExecution` to manage the execution state of each partition. This is the foundation for observing performance, analyzing failures, and restarting only the work that needs to be rerun.

After this lesson, you will be able to:

- Distinguish `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext`.
- Explain why each partition gets its own `StepExecution` instead of all partitions updating a single counter.
- Read per-partition information in `JobRepository` metadata tables.
- Understand the relationship among `Partitioner`, manager step, worker step, `StepExecutionSplitter`, and `PartitionHandler`.
- Design stable partition keys, non-overlapping data splits, checkpoints, and safe restarts.
- Evaluate concurrency levels based on thread pools, DB connections, and actual bottlenecks.

> **Key takeaway:** A partition is an **independently trackable unit of execution**. The manager step has its own `StepExecution`; each worker partition also has its own `StepExecution`, along with that partition's status and `ExecutionContext`. `JobRepository` persists these records so Spring Batch can manage the job lifecycle and support restarts.

## 2. Placing `StepExecution` in the metadata hierarchy

Spring Batch has related concepts with different scopes:

| Concept | Scope | Role |
| --- | --- | --- |
| `JobInstance` | A logical job identified by the job name and **identifying JobParameters** | Groups runs/restarts of the same logical work |
| `JobExecution` | A specific run of a `JobInstance` | Stores job-level status, timestamps, errors, and steps executed in that run |
| `StepExecution` | One execution of a step within a `JobExecution` | Stores `BatchStatus`, `ExitStatus`, timestamps, read/write/skip/commit/rollback counts |
| Step `ExecutionContext` | Checkpoint/state data tied to a `StepExecution` | Stores partition parameters and information to help the reader/step resume work |
| Job `ExecutionContext` | State data at `JobExecution` level | Shares job-level state under specific rules; **does not replace** each partition's context |

The two most directly relevant metadata tables are:

- `BATCH_STEP_EXECUTION`: each row represents **one step execution** (with `STEP_EXECUTION_ID`, `STEP_NAME`, `JOB_EXECUTION_ID`, `STATUS`, counters, and timestamps).
- `BATCH_STEP_EXECUTION_CONTEXT`: stores the context/checkpoint data of the corresponding `StepExecution`.

`StepExecution` is **a record for a single execution attempt**, not an entity permanently identified by the partition name. When restarting the same `JobInstance`, Spring Batch may create a new `JobExecution` and new `StepExecution` records for the work that needs to rerun. Therefore, **do not use `STEP_EXECUTION_ID` as the business ID of a partition**.

## 3. Which `StepExecution` records do the manager step and each partition own?

Suppose a job processes orders with IDs from 1 to 1,000. The manager splits the data into four ranges; each range is assigned to a worker execution:

| Unit | Illustrative `STEP_NAME` | Data range |
| --- | --- | --- |
| Manager | `managerStep` | Coordinates four partitions, aggregates results |
| Partition 0 | `workerStep:partition0` | IDs 1–250 |
| Partition 1 | `workerStep:partition1` | IDs 251–500 |
| Partition 2 | `workerStep:partition2` | IDs 501–750 |
| Partition 3 | `workerStep:partition3` | IDs 751–1,000 |

In a typical partitioning configuration, **both the manager and each partition have a `StepExecution`**. For example, one run can have one `JobExecution` and five `StepExecution` records: one manager and four workers. The partition names in the example are formed by combining the worker step name and the keys returned by `Partitioner`; the actual naming scheme must remain stable across runs.

```mermaid
flowchart TD
    JI["JobInstance: orderImportJob"] --> JE["JobExecution: current run"]
    JE --> M["StepExecution: managerStep"]
    JE --> P0["StepExecution: workerStep:partition0"]
    JE --> P1["StepExecution: workerStep:partition1"]
    JE --> P2["StepExecution: workerStep:partition2"]
    JE --> P3["StepExecution: workerStep:partition3"]
    M -. "coordinates" .-> P0
    M -. "coordinates" .-> P1
    M -. "coordinates" .-> P2
    M -. "coordinates" .-> P3
    P0 --> C0["ExecutionContext: 1..250"]
    P1 --> C1["ExecutionContext: 251..500"]
    P2 --> C2["ExecutionContext: 501..750"]
    P3 --> C3["ExecutionContext: 751..1000"]
```

The links in the diagram represent logical relationships. A partition's `StepExecution` belongs to `JobExecution`; the manager coordinates them, rather than acting as a parent entity that replaces the metadata link to `JobExecution`.

### How independent is each partition?

Each worker partition:

1. Has its own `StepExecution` with its own name and status (`STARTING`, `STARTED`, `COMPLETED`, `FAILED`, ...).
2. Has its own `ExecutionContext`, such as `fromId`/`toId` so the reader knows its data range.
3. Has its own counters: `readCount`, `writeCount`, `filterCount`, `readSkipCount`, `processSkipCount`, `writeSkipCount`, `commitCount`, and `rollbackCount`.
4. Executes chunks and transactions according to the worker step lifecycle; if an error occurs, that partition's error details and status are persisted.
5. Can be targeted for rerun after a failure, depending on the restart policy and persisted metadata.

**This does not mean there is one transaction spanning all partitions.** One worker completing a chunk does not cause other workers to commit at the same time. Partitions have separate transaction boundaries. If one partition fails, other partitions may have already written and committed their data successfully.

## 4. How does Spring Batch create and coordinate these records?

Conceptual execution flow:

1. **Manager step starts.** `JobRepository` records the manager's `StepExecution`.
2. **Partitioner splits the work.** `Partitioner.partition(gridSize)` returns `Map<String, ExecutionContext>`. The map key is the **partition name**, and the value is the information needed for the worker to process it.
3. **Create or resolve worker executions.** The splitter, typically `SimpleStepExecutionSplitter` in the default model, coordinates with `JobRepository` to manage the `StepExecution` corresponding to each partition.
4. **Dispatch work.** `PartitionHandler` sends the worker executions to their execution target: threads in the same process for local partitioning, or remote workers for remote partitioning.
5. **Workers run chunks.** The reader retrieves parameters from `stepExecutionContext`; each worker updates its counters and checkpoint during execution.
6. **Collect results.** The manager aggregates statuses and counters from the worker executions according to the configured aggregator. The manager's outcome reflects the overall status.
7. **Persist metadata.** `JobRepository` provides data for operations to inspect which partitions completed, which failed, and prepare for restarts.

```mermaid
sequenceDiagram
    participant M as Manager Step
    participant P as Partitioner / Splitter
    participant R as JobRepository
    participant H as PartitionHandler
    participant W as Worker Step
    M->>P: partition(gridSize)
    P-->>M: partition0..partitionN + context
    M->>R: manage partition StepExecutions
    M->>H: dispatch StepExecutions
    loop Each partition
        H->>W: execute with own context
        W->>R: update status, checkpoint, metrics
        W-->>H: StepExecution after execution
    end
    H-->>M: worker results
    M->>R: write manager status after aggregation
```

**`gridSize` is a hint for splitting work**, not a guarantee that there will be that exact number of threads or partitions in every case. The actual number of partitions is decided by `Partitioner`; concurrency is determined by `PartitionHandler`, the executor, available workers, and resource limits.

## 5. Java example: each partition reads a separate ID range

This example uses the **Spring Batch 5.x** configuration API and local partitioning. The source table `orders(id, gross_amount)` has IDs from 1 to 1,000; the destination is `order_result(id, net_amount)`. Assume `DataSource`, `JobRepository`, and `PlatformTransactionManager` are already configured. The ID bounds in the example are hardcoded for clarity; in production, derive upper/lower bounds from a snapshot or stable data source.

```java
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
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class OrderPartitionConfiguration {
    record OrderRow(long id, BigDecimal gross) {}
    record OrderResult(long id, BigDecimal net) {}

    @Bean
    Partitioner orderPartitioner() {
        return gridSize -> {
            long minId = 1L;
            long maxId = 1_000L;
            int requested = Math.max(1, gridSize);
            long span = (maxId - minId + 1 + requested - 1) / requested;
            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

            for (long from = minId; from <= maxId; from += span) {
                long to = Math.min(maxId, from + span - 1);
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", from);
                context.putLong("toId", to);
                partitions.put("partition" + partitions.size(), context);
            }
            return partitions;
        };
    }

    @Bean
    @StepScope
    JdbcCursorItemReader<OrderRow> partitionReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {
        return new JdbcCursorItemReaderBuilder<OrderRow>()
            .name("partitionReader")
            .dataSource(dataSource)
            .sql("""
                SELECT id, gross_amount
                FROM orders
                WHERE id >= ? AND id <= ?
                ORDER BY id
                """)
            .preparedStatementSetter(ps -> {
                ps.setLong(1, fromId);
                ps.setLong(2, toId);
            })
            .rowMapper((rs, rowNum) -> new OrderRow(
                rs.getLong("id"), rs.getBigDecimal("gross_amount")))
            .saveState(true)
            .build();
    }

    @Bean
    ItemProcessor<OrderRow, OrderResult> orderProcessor() {
        return item -> new OrderResult(
            item.id(), item.gross().multiply(new BigDecimal("0.95")));
    }

    @Bean
    JdbcBatchItemWriter<OrderResult> orderWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OrderResult>()
            .dataSource(dataSource)
            .sql("""
                INSERT INTO order_result (id, net_amount)
                VALUES (:id, :net)
                """)
            .itemSqlParameterSourceProvider(row ->
                new MapSqlParameterSource()
                    .addValue("id", row.id())
                    .addValue("net", row.net()))
            .build();
    }

    @Bean
    Step workerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<OrderRow> partitionReader,
            ItemProcessor<OrderRow, OrderResult> orderProcessor,
            JdbcBatchItemWriter<OrderResult> orderWriter) {
        return new StepBuilder("workerStep", jobRepository)
            .<OrderRow, OrderResult>chunk(100, transactionManager)
            .reader(partitionReader)
            .processor(orderProcessor)
            .writer(orderWriter)
            .build();
    }

    @Bean
    TaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(4);
        executor.setThreadNamePrefix("partition-");
        executor.initialize();
        return executor;
    }

    @Bean
    Step managerStep(
            JobRepository jobRepository,
            Step workerStep,
            Partitioner orderPartitioner,
            TaskExecutor partitionExecutor) {
        return new StepBuilder("managerStep", jobRepository)
            .partitioner("workerStep", orderPartitioner)
            .step(workerStep)
            .gridSize(4)
            .taskExecutor(partitionExecutor)
            .build();
    }

    @Bean
    Job orderImportJob(JobRepository jobRepository, Step managerStep) {
        return new JobBuilder("orderImportJob", jobRepository)
            .start(managerStep)
            .build();
    }
}
```

Key details to examine in the example:

- `partitioner.partition(4)` creates four contexts containing `fromId`/`toId`. The ranges **do not overlap** and cover the entire ID domain from 1 to 1,000.
- The reader bean has `@StepScope` and reads values from `stepExecutionContext`. Each worker partition has its own step execution/context, so each reader is configured with its appropriate ID range.
- `workerStep` is a shared step definition, while **each partition is an independent execution** of that definition. You do not need to manually define four separate `Step` beans.
- `managerStep` creates the partitions and submits them to the executor; the pool has at most four worker threads. `gridSize(4)` does not automatically provision additional CPUs or DB connections.
- `order_result.id` should have a unique constraint. The `INSERT` pattern illustrates a simple write path; for replay/restart or external side effects, real applications need an idempotent write policy, typically via upsert or appropriate deduplication.
- `saveState(true)` lets the reader save its position for restarts **within each partition**. It does not replace keeping data ranges stable, testing checkpoints, and ensuring proper transactions.

### When should `@StepScope` be used?

If `fromId`/`toId` were placed in a singleton bean shared across workers, partitions would risk using the wrong data range. `@StepScope` enables late binding from the `ExecutionContext` of the currently executing step. In local partitioning, the standard model is **one worker StepExecution per partition**, rather than having multiple threads share a stateful reader.

This differs from a **multi-threaded step sharing one reader**: partitioning splits the data source into separate segments; a traditional multi-threaded step may require synchronizing `read()` on the shared reader.

## 6. Reading individual `StepExecution` data from `JobRepository`

Example query for the partitions of a single run:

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
    READ_SKIP_COUNT,
    PROCESS_SKIP_COUNT,
    WRITE_SKIP_COUNT
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = ?
ORDER BY STEP_EXECUTION_ID;
```

Replace `?` with the `JobExecution` ID when executing via JDBC. Illustrative result:

| `STEP_NAME` | `STATUS` | `READ_COUNT` | `WRITE_COUNT` | Meaning |
| --- | --- | ---: | ---: | --- |
| `workerStep:partition0` | `COMPLETED` | 250 | 250 | First ID range completed |
| `workerStep:partition1` | `COMPLETED` | 250 | 250 | Second ID range completed |
| `workerStep:partition2` | `FAILED` | 190 | 100 | Partially read, errored before completion |
| `workerStep:partition3` | `COMPLETED` | 250 | 250 | Last ID range completed |
| `managerStep` | `FAILED` | *depends on aggregation* | *depends on aggregation* | Manager reflects overall outcome |

**These numbers are illustrative**, not a fixed Spring Batch output. A partition's `READ_COUNT` and `WRITE_COUNT` are processing counters of the step execution; they **do not prove on their own** how many durable records exist at the destination after failures, rollbacks, and restarts. To verify correctness, inspect target data by business key.

With the default aggregator, the manager may receive **aggregated counts** from the workers. When building dashboards, avoid summing the manager's `READ_COUNT` together with each partition's `READ_COUNT`, as that would double-count.

`BATCH_STEP_EXECUTION_CONTEXT` stores context keyed by `STEP_EXECUTION_ID`. Depending on the version and serializer configuration, the context payload is stored in serialized form; read it through official APIs/management capabilities rather than relying on the serialized string format.

## 7. If one partition fails, how does restart work?

Suppose partitions 0, 1, and 3 are `COMPLETED`, while partition 2 is `FAILED`. The manager may finish as `FAILED`. When operations restart **the same `JobInstance`** with appropriate configuration and restart policies:

1. Spring Batch queries metadata from the previous steps/partitions.
2. Partitions already `COMPLETED` are typically **not rerun** under default behavior; incomplete partitions are considered for further execution.
3. The restart is a new `JobExecution`. The rerun work gets a corresponding `StepExecution` in the new execution; the system can use state/checkpoints from the previous attempt.
4. If the reader supports restart and the context remains consistent, it can resume near the last committed position rather than restarting the ID range from scratch.
5. The manager aggregates the status of the new run and updates metadata.

**Do not treat "rerun only the failed partition" as an unconditional guarantee.** The behavior depends on preserving `JobInstance` identity, partition names, state stored in `JobRepository`, policies allowing completed steps to rerun, and how the `Partitioner`/reader are implemented.

### Rules for making partitions restartable

| Issue | How to design |
| --- | --- |
| Partition names change between runs | Use stable keys like `partition0`, `partition1`, or deterministic domain naming |
| ID ranges are recalculated from mutated source data | Fix the snapshot/data boundaries for a given `JobInstance`; avoid changing partition meanings on restart |
| Ranges overlap or drop records | Design non-overlapping, complete predicates and test boundary conditions |
| `ExecutionContext` holds hard-to-serialize objects | Store small, serializable values sufficient to identify the unit of work |
| Data writes get executed again | Use unique keys, transactions, and business-safe idempotent write mechanisms |
| Failure mid-run after external side effects | Design idempotency keys, an outbox, or compensation/audit mechanisms |
| Cursor-based reader while source data changes | Establish snapshot consistency and test restarts at commit boundaries |

With partitioning, **data split boundaries must be more stable than worker execution schedules**. If `partition2` originally covered IDs 501–750 but on restart shifts to 451–675, an old checkpoint will no longer map accurately.

### Note on `PartitionNameProvider`

Some implementations may use `PartitionNameProvider` to supply the list of partition names on restart without recomputing all partitioning contexts. This is an optional optimization; the names returned by the provider must **match exactly** the names used by the partitioner in the previous run. It does not eliminate the requirement to preserve `ExecutionContext` and define a stable data source.

## 8. Distinguishing worker errors, manager errors, and status meanings

`BatchStatus` describes technical progress/lifecycle (`STARTING`, `STARTED`, `COMPLETED`, `FAILED`, `STOPPED`, ...). `ExitStatus` is an outcome that can drive subsequent flow decisions, such as branching on exit code. These two fields are related but **not identical**.

In partitioning:

- One partition can be `FAILED` while three other partitions are `COMPLETED`.
- The manager aggregates statuses from workers; the overall status does not erase error details specific to each partition.
- Individual `StepExecution` records store distinct counts and error details; looking only at `JobExecution` or only at the manager is insufficient for diagnosis.
- One `COMPLETED` partition does not imply that data across other partitions is consistent or that all job-wide side effects finished.

For diagnosis, correlate **`STEP_NAME` + `JOB_EXECUTION_ID` + `STATUS`**, then inspect the corresponding counts, exceptions, and execution context. When analyzing multiple restarts, group by `JobInstance` and by partition name rather than looking at only a single `JobExecution`.

## 9. Measuring throughput and managing resources as partition count grows

Separate `StepExecution` records help you spot slow partitions:

| Observation | Likely cause | Remediation |
| --- | --- | --- |
| One partition processes fewer records yet runs long | Data skew, DB locks, abnormal queries or processing | Compare per-partition durations, inspect query plans and data ranges |
| Many partitions wait for connections | JDBC pool smaller than concurrency | Cap the executor or increase pool size within DB capacity |
| Increasing `gridSize` does not improve speed | I/O/DB/CPU already saturated, handler not launching more workers | Measure pool, CPU, I/O, and actual active workers |
| High rollback/retry rate | Deadlocks, timeouts, shared resource contention | Inspect transactions and write constraints |
| Partition has high `READ_COUNT` but low `WRITE_COUNT` | Filtering, skipping, or errors before commit | Check skip counts, checkpoints, and actual record counts |
| Remote worker updates metadata late | `JobRepository` connectivity, messaging, or infrastructure issue | Check repository connectivity and reliability of the dispatch channel |

Do not increase partition count merely because the host has many CPUs. Set initial concurrency according to the scarcest resource: connection pool, IOPS, CPU, external API limits, and memory. Collect metrics per `StepExecution`, then tune `gridSize`, chunk size, and the executor on representative data.

### Local partitioning vs. remote partitioning

- **Local partitioning:** Workers run within the same application/JVM (typically via `TaskExecutorPartitionHandler`). Each partition still has its own `StepExecution`.
- **Remote partitioning:** The manager dispatches work to other processes/nodes over a transport; workers execute their assigned partitions. The design must still maintain `StepExecution` identity, `JobRepository` metadata, reliable delivery, and handling of worker disconnects.

Scaling out to multiple machines **does not automatically improve consistency**. Reliability depends on how nodes access metadata, delivery/retry strategies, destination transactions, and business idempotency.

## 10. Verification exercise

Using order data with 1,000 unique IDs, perform the following steps:

1. Run the example configuration with `gridSize(4)` and verify in `BATCH_STEP_EXECUTION` that the manager and four worker executions exist with the expected names.
2. Verify each worker has the right from/to context and that the total IDs processed have no duplicates or gaps. Reconcile distinct output IDs against source data.
3. Intentionally trigger a mid-run failure in one partition, such as at a specific ID; observe `STATUS`, `READ_COUNT`, `WRITE_COUNT`, `ROLLBACK_COUNT`, and actual rows in the destination table.
4. Fix the root cause, restart **the same `JobInstance`**, and verify which partition reruns and whether the checkpoint preserves the right ID range.
5. Increase workers to 8 in a **new job** with valid partitioning configuration, comparing throughput and DB connection wait times. Do not change the partition count mid-restart without evaluating partition mapping stability.

**Self-check questions:**

- Why do both the manager and partitions have `StepExecution` records even though there is only one `workerStep` definition?
- When `partition2` fails, what data in `JobRepository` supports a restart?
- Why should `STEP_EXECUTION_ID` not be used to permanently identify a partition?
- Why can summing the read count of the manager and workers produce an incorrect number?
- When changing `gridSize`, what limits determine whether throughput can actually increase?

**Remember:** `JobRepository` maintains execution history at the step level; partitioning turns each data slice into a worker `StepExecution` with its own context, counters, status, and checkpoint. This lets the system observe and restart the appropriate units of work. To scale safely, keep partition identities stable, split data without overlaps, test rollbacks/restarts, and cap concurrency according to real resources.

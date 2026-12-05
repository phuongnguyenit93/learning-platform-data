# PartitionStep and the Manager Role in Spring Batch

## 1. The Problem: Scaling a Step When Data Is Too Large

Suppose a job needs to process 10 million orders in the `orders` table. If there is only a single `Step` reading sequentially, the completion time may exceed the overnight batch window. We want to divide the orders into **non-overlapping** ID ranges, for example `[1, 2500001)`, `[2500001, 5000001)`…, and then process them concurrently. Spring Batch provides the **partitioning** mechanism for this scenario.

`PartitionStep` is the **coordinator step (manager step)**: it splits the work into multiple child `StepExecution` instances, delegates them to workers, waits for the results, and aggregates their statuses. Each worker executes **the same Step definition** but with its own `ExecutionContext`, so it only reads the portion of data assigned to it. The manager typically does not process individual business records itself.

After this lesson, you will be able to:

- Distinguish the manager `PartitionStep` from the worker `Step`, `Partitioner`, `StepExecutionSplitter`, `PartitionHandler`, and `JobRepository`.
- Configure in-JVM partitioning using `TaskExecutor` and data split by ID ranges.
- Explain why partition names, data boundaries, `@StepScope`, idempotency, and metadata determine retry/restart capability.
- Measure bottlenecks and choose the number of partitions and workers based on CPU, I/O, connection pool, and database load.

> **Scope:** This lesson focuses on the architecture and manager responsibilities in partitioning. Java examples use the Spring Batch **5.x API (illustrated with 5.2)**. Spring Batch 6 retains this concept, although some infrastructure packages/APIs have changed; check imports when upgrading versions.

## 2. Where Does PartitionStep Sit in the Architecture?

```mermaid
flowchart TD
    J[Job] --> M[PartitionStep: orders.manager]
    M --> S[StepExecutionSplitter]
    S --> P[Partitioner]
    P --> C1[ExecutionContext: partition0\nfromId=1, toIdExclusive=2501]
    P --> C2[ExecutionContext: partition1\nfromId=2501, toIdExclusive=5001]
    P --> C3[ExecutionContext: partition2\nfromId=5001, toIdExclusive=7501]
    P --> C4[ExecutionContext: partition3\nfromId=7501, toIdExclusive=10001]
    C1 --> H[PartitionHandler]
    C2 --> H
    C3 --> H
    C4 --> H
    H --> W1[Worker StepExecution 0]
    H --> W2[Worker StepExecution 1]
    H --> W3[Worker StepExecution 2]
    H --> W4[Worker StepExecution 3]
    W1 --> A[StepExecutionAggregator]
    W2 --> A
    W3 --> A
    W4 --> A
    A --> M
    M -. read/write metadata .-> R[(JobRepository)]
    H -. StepExecution metadata .-> R
```

The diagram uses ID ranges for **10,000 records for easy observation**, rather than the 10-million-record volume from the opening example. In real systems, a partition can carry primary key ranges, file names, customer IDs, shards, or a business key guaranteed not to overlap.

| Component | Primary Responsibility | Should Not Do |
| --- | --- | --- |
| **`PartitionStep` (manager)** | Initiate partitioning, coordinate workers, and aggregate results into the manager's Step status | Directly iterate over every record and execute business logic |
| **`Partitioner`** | Return `Map<String, ExecutionContext>`: unique partition names and input parameters | Spawn threads itself, run workers itself, or hold processing progress state |
| **`StepExecutionSplitter`** | Use the `Partitioner`, state in `JobRepository`, and execution run to determine the child `StepExecution` instances to run | Decide on its own how to communicate with remote workers |
| **`PartitionHandler`** | Execute/distribute worker `StepExecution` instances and collect results; can be local or remote | Compute data boundaries in place of `Partitioner` |
| **Worker `Step`** | Process a separate `ExecutionContext` using chunk/tasklet, commit, retry/skip according to its configuration | Share a stateful reader across multiple partitions |
| **`JobRepository`** | Store `JobExecution`, manager/worker `StepExecution` metadata, status, and `ExecutionContext` for monitoring/restart | Replace the output data store or guarantee idempotency for external systems on its own |

A job can have multiple sequential or parallel Steps; among them, `PartitionStep` itself is **one Step** of the job. In turn, it manages multiple **executions of the worker Step**, rather than creating a separate Spring `Step` bean definition for each partition.

### Manager Execution Flow

1. The job reaches `orders.manager` and creates a `StepExecution` for the manager.
2. Through the splitter, the manager requests partitioning. `Partitioner.partition(gridSize)` generates names `partition0`, `partition1`… along with an `ExecutionContext` (e.g., `fromId`, `toIdExclusive`).
3. The framework registers/recovers the corresponding worker `StepExecution` instances in metadata; names typically take the form `orders.worker:partition0`, `orders.worker:partition1`…
4. `PartitionHandler` decides **how to run** the workers. With `TaskExecutorPartitionHandler`, workers run on threads within the same JVM. With remote partitioning, distribution over messaging infrastructure is handled by configuration/integration.
5. Each worker creates its reader/processor/writer according to the partition context, processes the data, and updates its own status.
6. `StepExecutionAggregator` combines the worker results back into the manager; by default, Spring Batch provides standard aggregators. The job transitions to the next step or stops based on the configured status/flow.

**Distinguishing easily confused names:** `orders.manager` is the manager Step name; `orders.worker` is the worker Step name; `orders.worker:partition2` is the name of a **worker StepExecution**. `gridSize` is a hint for the number of work units, **not synonymous** with the number of threads, number of machines, or a guarantee to always create that exact number of partitions. `Partitioner` may return fewer or more depending on the splitting strategy, and a restart may reuse already-stored partitions.

## 3. Designing Partition Boundaries Before Writing Code

The two most important requirements are **covering all data to be processed** and **avoiding overlapping ranges**. With half-open intervals `[fromId, toIdExclusive)`, boundaries are contiguous without intersecting:

```text
partition0:  1 <= id <  2501
partition1: 2501 <= id <  5001
partition2: 5001 <= id <  7501
partition3: 7501 <= id < 10001
```

An `ExecutionContext` should hold **small, serializable parameters sufficient to reconstruct the query** (start/end ID, file name, shard identifier). Do not put a full list of millions of IDs or non-serializable objects into metadata.

Partitioning by ID **does not require contiguous IDs**: ranges remain non-overlapping even with ID gaps. However, if data is heavily skewed, each ID range may contain a different number of records; in that case, split into buckets based on statistics, files, tenants, or a list of ranges computed from actual data.

## 4. Local Partitioning Configuration Example (Spring Batch 5.2)

This example assumes PostgreSQL has a table `orders(id BIGINT PRIMARY KEY, processed BOOLEAN NOT NULL DEFAULT FALSE)` and a Spring Boot/Spring Batch app already configured with `DataSource`, `JobRepository`, and `PlatformTransactionManager`. To make verification easy, we process the ID range `[1, 10001)` into up to 4 partitions. In practice, fix the input range for **each job run** (for example, a snapshot/high-water mark recorded before the job starts) to avoid re-fetching continuously changing boundaries during a restart.

```java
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
import org.springframework.batch.item.database.JdbcPagingItemReader;
import org.springframework.batch.item.database.Order;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcPagingItemReaderBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class OrdersPartitionJobConfig {

    @Bean
    public Partitioner ordersPartitioner() {
        return gridSize -> {
            if (gridSize <= 0) {
                throw new IllegalArgumentException("gridSize must be positive");
            }
            long min = 1L;          // Demo: fix the run's input range
            long maxExclusive = 10_001L;
            long total = maxExclusive - min;
            long width = Math.max(1L, (total + gridSize - 1) / gridSize);

            Map<String, ExecutionContext> partitions = new LinkedHashMap<>();
            int index = 0;
            for (long from = min; from < maxExclusive; from += width) {
                ExecutionContext context = new ExecutionContext();
                context.putLong("fromId", from);
                context.putLong("toIdExclusive", Math.min(from + width, maxExclusive));
                partitions.put("partition" + index++, context);
            }
            return partitions;
        };
    }

    @Bean
    public ThreadPoolTaskExecutor partitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(16);
        executor.setThreadNamePrefix("orders-partition-");
        executor.initialize();
        return executor;
    }

    // One reader INSTANCE per worker StepExecution.
    @Bean
    @StepScope
    public JdbcPagingItemReader<Long> ordersReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toIdExclusive']}") Long toIdExclusive) {

        return new JdbcPagingItemReaderBuilder<Long>()
                .name("ordersReader")
                .dataSource(dataSource)
                .selectClause("SELECT id")
                .fromClause("FROM orders")
                .whereClause("WHERE id >= :fromId AND id < :toId")
                .parameterValues(Map.of("fromId", fromId, "toId", toIdExclusive))
                .sortKeys(Map.of("id", Order.ASCENDING))
                .rowMapper((rs, rowNum) -> rs.getLong("id"))
                .pageSize(500)
                .build();
    }

    // The writer can be shared because it holds no read cursor or partition state.
    @Bean
    public JdbcBatchItemWriter<Long> ordersWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<Long>()
                .dataSource(dataSource)
                .sql("UPDATE orders SET processed = TRUE "
                        + "WHERE id = ? AND processed = FALSE")
                .itemPreparedStatementSetter((id, ps) -> ps.setLong(1, id))
                .assertUpdates(false) // Already-processed ID => 0 updated rows is still valid
                .build();
    }

    @Bean
    public Step ordersWorkerStep(
            JobRepository repository,
            PlatformTransactionManager transactionManager,
            JdbcPagingItemReader<Long> ordersReader,
            JdbcBatchItemWriter<Long> ordersWriter) {
        return new StepBuilder("orders.worker", repository)
                .<Long, Long>chunk(500, transactionManager)
                .reader(ordersReader)
                .writer(ordersWriter)
                .build();
    }

    @Bean
    public Step ordersManagerStep(
            JobRepository repository,
            Partitioner ordersPartitioner,
            Step ordersWorkerStep,
            TaskExecutor partitionExecutor) {
        return new StepBuilder("orders.manager", repository)
                .partitioner("orders.worker", ordersPartitioner)
                .step(ordersWorkerStep)
                .gridSize(4)
                .taskExecutor(partitionExecutor)
                .build();
    }

    @Bean
    public Job ordersPartitionJob(JobRepository repository, Step ordersManagerStep) {
        return new JobBuilder("ordersPartitionJob", repository)
                .start(ordersManagerStep)
                .build();
    }
}
```

**Reading the example by responsibility:**

- `ordersPartitioner()` only computes `Map<partitionName, ExecutionContext>` and returns it to the manager. `LinkedHashMap` keeps the example order easy to follow; this order does not guarantee workers will **complete** in order.
- `.partitioner("orders.worker", ...)` configures the splitter using the partitioner and worker name; `.step(ordersWorkerStep)` selects the worker logic; `.gridSize(4)` requests the initial split level; `.taskExecutor(...)` uses the default `TaskExecutorPartitionHandler` to run locally.
- `@StepScope` defers reader creation until the worker actually runs and has a `stepExecutionContext`. Each worker receives two separate bounds instead of all workers sharing a single `JdbcPagingItemReader` with a shared read cursor/state.
- `sortKeys(id ASC)` selects a unique sort key for paging/restart. The query **does not filter `processed = FALSE`**: if records are progressively removed from the paginated result set while reading, the next page can shift or skip data depending on the paging mechanism. The writer sets the flag by ID; updating an already-processed record does not corrupt the result.
- `.assertUpdates(false)` is suitable **specifically for this idempotent example**, because some updates may validly return 0 rows. In business logic requiring exactly one row per order, you must check the updated row count and fail instead of disabling the check.

The example illustrates the architecture and core APIs; it does not include schema initialization configuration, handling records that appear mid-run, business code, security, or production infrastructure configuration. With real data, consider input snapshots, isolation levels, index design, and concurrency strategies across jobs.

### Why Is `@StepScope` Important?

An `ItemReader` often holds state: the number of records read, current page, cursor, and checkpoint data. If you inject **a singleton reader that is not thread-safe** into multiple workers, partitions can overwrite each other's read position, causing missed/duplicate records and broken restarts. Scoping to StepExecution creates an independent context. The reader is configured with the expression:

```java
@Value("#{stepExecutionContext['fromId']}") Long fromId
```

This value comes from the **worker's** `ExecutionContext`, not the manager's. `@StepScope` enables late binding, but **does not automatically solve all thread-safety issues**: a shared writer/processor must still be thread-safe or scoped separately; DAOs and services should not hold per-partition mutable state in singleton fields.

## 5. How Does the Manager Manage Errors, Retry, and Restart?

Partitioning can be safely rerun when **metadata and input data are properly designed**. Three concepts need to be separated:

| Scenario | Desired Behavior | Condition |
| --- | --- | --- |
| **Retry inside a worker** | Retry transiently failing operations according to the worker Step's retry/rollback policy | Only retry recoverable errors; side effects must be safe on retry |
| **Worker partition is FAILED** | Manager aggregates the failure; the job may stop. When restarting **the same JobInstance**, Spring Batch uses metadata to reprocess what needs to run | Persistent `JobRepository`, serializable `ExecutionContext`, and stable input |
| **Worker is already COMPLETED** | On a proper restart, completed partitions normally do not need to run again | Keep the original partition identifiers and metadata; do not force creation of a new JobInstance |
| **Re-running the job with new JobParameters** | Becomes a different JobInstance if identifying parameters differ; may reprocess data | Business rules must clearly define replay/duplicate handling and idempotency |

Suppose `partition0`, `partition1`, and `partition3` succeed, while `partition2` fails at the 600th record. On a restart of the same JobInstance, metadata lets the framework identify unfinished workers and restore progress from the reader's checkpoint/transaction. Only rely on "re-running only the unfinished part" when the writer, reader, checkpoint, and `JobRepository` all support restart accordingly; side effects outside the transaction (calling APIs, sending emails, publishing messages) need a separate deduplication mechanism.

**What the manager does not guarantee for you:**

1. **Exactly-once external side effects:** HTTP requests/messages may be sent before the transaction or metadata is committed. Consider an idempotency key based on business ID, unique constraints, inbox/outbox, or a deduplication mechanism.
2. **Fixed input:** Partitioning by `MAX(id)` or dynamic statistics may change between runs. Create a snapshot/high-water mark and store it in job parameters or appropriate metadata; do not silently change the boundaries of a JobInstance being restarted.
3. **Non-overlapping data:** Two partitions updating the same ID still risk races/locks; different partition names do not replace exclusive SQL conditions.
4. **Job-wide transactions:** Each worker chunk commits independently; one partition failing does not automatically roll back chunks already committed by other partitions.
5. **Resource limits:** The manager may create more executions than the database or downstream services can handle. Limit threads/connections and measure empirically.

### Diagnosing Restarts Using Metadata

With Spring Batch's default metadata schema, you can inspect `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION`, `BATCH_STEP_EXECUTION_CONTEXT`, and related tables. Operational query example (replace table/schema names according to your actual configuration):

```sql
SELECT step_name, status, read_count, write_count,
       commit_count, rollback_count, start_time, end_time
FROM BATCH_STEP_EXECUTION
WHERE job_execution_id = :jobExecutionId
ORDER BY step_execution_id;
```

Expect to see one row for `orders.manager` and rows for `orders.worker:partitionN`. Metadata is evidence of **how far execution progressed**, but for business reconciliation, you must still verify actual row/ID counts at the source and destination.

## 6. How Does `gridSize` Differ from Thread Count, Chunk Size, and Worker Count?

| Parameter | Effect | Example | How to Choose |
| --- | --- | --- | --- |
| `gridSize` | Hint for the initial number of `StepExecution`s/partitions to create | `4` → may yield 4 partitions | Based on work unit size, data skew, and partition creation overhead |
| Pool `core/maxPoolSize` | Limits how many local workers can actually run concurrently | Pool `4` → at most ~4 concurrent workers with this setup | Based on CPU, RAM, I/O, connection pool, and downstream quota |
| `chunk(500)` | Maximum number of items processed in a normal chunk transaction | Commit in batches of 500 items | Balance commit overhead, memory, rollback, and locking |
| `pageSize(500)` | Number of rows read per paging query | 500 rows/page | Based on SQL performance, network, and memory; does not have to equal chunk size |
| Number of remote worker nodes | Actual capacity when using remote partitioning | 3 nodes × 2 workers/node | Based on topology, distribution mechanism, and per-node resources |

If `gridSize = 16` and the pool only has 4 threads, the manager can create 16 partitions, but only around 4 local workers process concurrently while the rest wait for resources. Conversely, a 16-thread pool with 4 partitions will not conjure 16 useful tasks either. `gridSize` is not an infinite speed-up switch.

To choose the configuration, measure **before and after** on the same dataset and under the same load conditions:

- **Throughput:** completed items/second, total job duration, per-partition duration; a large gap between fast and slow partitions indicates load skew.
- **DB:** query time, busy connections, lock waits, deadlocks, IOPS, buffer/cache hit; increasing threads when the DB is already saturated usually slows the job down.
- **Application:** CPU, GC, heap, executor queue, I/O wait time, error/retry counts.
- **Downstream:** rate limits, latency, timeouts; if calling APIs, concurrency must fit service limits.

For example, if the system has only 8 DB connections shared among the job, metadata, and other tasks, creating a 16-worker pool can exhaust connections. Budget how many connections each worker can use concurrently, add headroom for `JobRepository` and other workloads, and then benchmark in steps of 1 → 2 → 4 → 8 workers. Keep scaling based on metrics rather than guessing from CPU core counts.

## 7. Local Manager vs. Remote Manager: What Changes?

In both models, **the manager remains responsible for partitioning, initialization/coordination, and aggregating results**. What changes primarily is how `PartitionHandler` executes workers:

| Aspect | Local Partitioning | Remote Partitioning |
| --- | --- | --- |
| Where workers run | Threads within the same JVM as the manager | Separate JVMs/processes/nodes via messaging/middleware and appropriate integration |
| Distribution mechanism | `TaskExecutorPartitionHandler` + `TaskExecutor` | Spring Batch Integration remote partitioning manager/worker builders or a suitable `PartitionHandler` |
| Advantages | Simple configuration, low communication overhead | Horizontal scaling across multiple machines, better resource isolation |
| Costs | Limited by a single JVM and DB load capacity | Broker/transport infrastructure, heartbeats, timeouts, duplicate delivery, more complex metadata configuration and operations |
| Shared requirements | Independent partitions, persistent metadata, properly scoped reader/writer | Same requirements as on the left, plus reliable request transmission/redelivery and safe result synchronization |

Do not confuse **remote partitioning** with **remote chunking**. Partitioning splits **input into independent StepExecutions**; remote chunking typically has the manager read the data and send chunks to workers for processing. If the data source can be clearly split into files, tenants, or ID ranges, partitioning is usually the natural choice. If the task requires splitting stages into different Steps running in parallel, consider `split`/parallel flows instead of partitioning.

When moving from local to remote, `Partitioner` and worker Step logic can be conceptually reused, but you must verify Spring Batch/Spring Batch Integration versions, protocols, duplicate message handling, and how workers access `JobRepository`/resources. Do not assume that merely swapping `taskExecutor()` for a message broker yields a safe distributed design.

## 8. Common Failure Modes and Troubleshooting

| Symptom | Cause to Check | Action |
| --- | --- | --- |
| Every partition reads the same data | Shared singleton reader; context not bound or SQL ignores boundaries | Use `@StepScope`, verify the expression and partition SQL `WHERE` clause |
| Some IDs are processed twice or skipped | Overlapping ID ranges, wrong `<=`/`<` bounds, data changing during pagination | Standardize on `[from, to)`, verify ID sets, keep a unique sort key and snapshot |
| Manager is no faster than sequential Step | Pool too small, DB/IO saturated, skewed partitions, lock waits | Measure per-worker duration; optimize SQL/indexes, adjust partitions and concurrency |
| Restart reprocesses too much data | Running a new JobInstance, checkpoints not persisted, unstable input | Check identifying JobParameters, metadata, and `ItemStream` mechanism |
| Connection/timeout errors spike as grid increases | Total concurrency exceeds DB/service limits | Reduce pool size, cap connections, add controlled backoff/retry |
| Job finishes but destination lacks data | Buggy writer/reconciliation logic, dynamic source filtering, or excessive error skipping | Reconcile total IDs, read/write/skip counts, test partition boundaries |

### Pre-Production Partitioning Checklist

- [ ] The problem has **independent** work units to split; no global processing order is required.
- [ ] Each partition has a stable name and non-overlapping input range; all target data is covered.
- [ ] Stateful readers/processors/writers are properly scoped or proven safe to share.
- [ ] `JobRepository` uses persistent storage; metadata, checkpoints, and retry/restart are tested with deliberate faults.
- [ ] Transactions, writers, and external non-DB side effects tolerate retry/replay with appropriate idempotency mechanisms.
- [ ] Thread pool, DB pool, downstream limits, and `gridSize` are tuned via benchmarks.
- [ ] Dashboards/logs track JobExecution ID, StepExecution/partition, throughput, errors, retry counts, and slowest partition time.
- [ ] Operational runbooks exist for when a partition fails: investigate root cause, reconcile progress, and restart **the same JobInstance** when appropriate.

## 9. Self-Check Exercises

**Exercise 1 — Reasoning about partitioning.** The ID range `[1, 101)` is split by `gridSize = 3` using the `ceil(total/gridSize)` algorithm. Write down the `[fromId, toIdExclusive)` pairs and prove that no ID appears in two partitions. (*Hint:* width is 34; the last partition may be smaller.)

**Exercise 2 — Designing restart.** A job has four partitions. Three partitions are `COMPLETED`, and one partition is `FAILED` after three chunks. Describe what metadata must remain intact and why creating new identifying JobParameters can cause data to be reprocessed. Propose an idempotency key for an external API call.

**Exercise 3 — Reading load charts.** When increasing the pool from 4 to 8 threads, throughput does not increase while DB connection usage and lock waits jump sharply. Explain why the manager/partitioner can still be correct even though the job is not faster; list two changes you would try before increasing threads further.

## 10. Key Takeaways

`PartitionStep` acts as the **manager of multiple worker StepExecutions**. `Partitioner` defines *which portion each worker processes*; the splitter and repository support execution/restart management; `PartitionHandler` defines *where and how workers run*; the aggregator brings results back to the manager. Practical effectiveness depends on partition quality, worker independence and safety, checkpoint/idempotency mechanisms, and resource bottlenecks — not just thread count.

**Official references:**

- [Spring Batch Reference — Scaling and Parallel Processing (partitioning)](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 API — `PartitionStepBuilder`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html)
- [Spring Batch 5.2 API — `Partitioner`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html)
- [Spring Batch 5.2 API — `JdbcPagingItemReaderBuilder`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/item/database/builder/JdbcPagingItemReaderBuilder.html)

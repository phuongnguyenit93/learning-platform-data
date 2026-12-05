# Manager step and worker step

## 1. Context and learning objectives

In the **SPRING_BATCH_SCALING_OPERATIONS** module, scaling Spring Batch for large data workloads must be grounded in actual bottlenecks, CPU/I/O limits, transactions, thread safety, and retry/restart capabilities. This lesson belongs to the **PartitionStep** chapter and focuses on the two central components of the **partitioning** architecture: the **manager step** and the **worker step**.

Suppose a job has to process 8 million transactions. If a single step reads, processes, and writes all the data, it can take hours. When the data can be split into independent ranges, we want to create multiple **StepExecution** instances, each responsible for one subset of data with its own checkpoint. Spring Batch provides `PartitionStep` and its coordinating components to do this within a single JVM or distributed across multiple machines.

After this lesson, you will be able to:

1. Describe the responsibilities of the manager step, worker step, and the `Partitioner`, `StepExecutionSplitter`, `PartitionHandler`, and `StepExecutionAggregator` interfaces.
2. Explain the difference between **partition count** (`gridSize`), **concurrently active workers**, and **chunk size**.
3. Write a local partitioning configuration: the manager creates ID ranges, and workers process one range via `ExecutionContext` and `@StepScope`.
4. Explain per-partition metadata, failure/restart behavior, and why exactly-once semantics cannot be inferred for side effects.
5. Measure performance, verify zero missed or duplicate records, and recognize when remote partitioning or another architecture is needed.

## 2. How do the manager step and worker step work?

The **manager step** is a `PartitionStep`. It is not a chunk step that reads all data and processes every item itself. The manager's primary job is to **create/recover work partitions, distribute them to workers, wait, and aggregate results**.

The **worker step** is a regular Spring Batch `Step` (chunk-oriented or tasklet). The same **step definition** is executed multiple times under different `StepExecution` instances; each execution receives an `ExecutionContext` describing the data it must process. The worker reads/processes/writes its slice of data and reports status through Spring Batch metadata.

```mermaid
flowchart TD
    J["Job: dailySettlement"] --> M["Manager Step: settlementManager"]
    M --> P["Partitioner / StepExecutionSplitter"]
    P --> C0["partition0: ID 1..250"]
    P --> C1["partition1: ID 251..500"]
    P --> C2["partition2: ID 501..750"]
    P --> C3["partition3: ID 751..1000"]
    C0 --> H["PartitionHandler"]
    C1 --> H
    C2 --> H
    C3 --> H
    H --> W0["Worker StepExecution 0"]
    H --> W1["Worker StepExecution 1"]
    H --> W2["Worker StepExecution 2"]
    H --> W3["Worker StepExecution 3"]
    W0 --> A["StepExecutionAggregator"]
    W1 --> A
    W2 --> A
    W3 --> A
    A --> M
```

The diagram illustrates **four partitions**, not a guarantee that exactly four threads run concurrently; that still depends on the `PartitionHandler`, thread pool, and system resources.

| Component | Primary responsibility | What should not be assigned to it |
| --- | --- | --- |
| **Manager / `PartitionStep`** | Initialize/recover partitions, coordinate workers, aggregate step results | Read/write every item of all partitions as a single bottleneck |
| **`Partitioner`** | Return `Map<String, ExecutionContext>` describing each partition's input range | Perform business I/O itself or update worker checkpoints |
| **`StepExecutionSplitter`** | Turn partition declarations into `StepExecution` instances to run, accounting for metadata/restart | Arbitrarily overwrite already completed executions |
| **`PartitionHandler`** | Dispatch work to local or remote workers and collect results | Decide the business data-splitting algorithm |
| **Worker step** | Process only its assigned range, manage its own execution's transactions/checkpoints | Read the entire dataset or write to the same range as another worker |
| **`StepExecutionAggregator`** | Aggregate worker statuses and counters for the manager step | Replace business result reconciliation in the database |
| **`JobRepository`** | Persist `StepExecution`, status, and `ExecutionContext` for restart | Guarantee that HTTP side effects or non-transactional operations happen only once |

**Key distinction to remember:** *manager step* and *worker step* are **roles**, not by default **two machines**. With local partitioning, both run inside the same application/JVM, though worker executions can run on different threads. With remote partitioning, the manager and workers can reside on different JVMs/network nodes.

## 3. Processing flow from launch to aggregation

A `JobInstance` can go through the following sequence:

1. The job reaches `settlementManager`. The framework creates a `StepExecution` for the manager.
2. The `Partitioner` (via the splitter) defines partitions with **stable** keys like `partition0`, `partition1`; each partition's `ExecutionContext` contains input parameters such as `minId` and `maxId`.
3. Spring Batch creates or looks up `StepExecution` metadata for the workers, named like `settlementWorker:partition0`, `settlementWorker:partition1`.
4. The `PartitionHandler` submits the worker executions to a local `TaskExecutor` or the corresponding remote dispatch mechanism.
5. Each worker opens step scope with **its own context**, reading/analyzing/writing only within its assigned range. The worker commits and updates metadata according to its step configuration.
6. The manager collects worker results, and the aggregator combines statuses and counters so the manager can determine success or failure.
7. If the job fails, restarting the same `JobInstance` relies on each worker's metadata; completed partitions are normally preserved, and failed partitions are re-executed when restart conditions allow.

Within a single JVM, `TaskExecutorPartitionHandler` is a common choice: it invokes the **entire worker step** on worker threads. Do not confuse this with attaching `.taskExecutor(...)` directly to a Spring Batch 6.x **chunk step**, where `ItemProcessor` is invoked concurrently while that step's reader/writer run sequentially.

## 4. Distinguishing gridSize, worker pool, and chunk size

Three parameters frequently appear together but address three different concerns:

| Parameter | Location | Controls | What it does not guarantee |
| --- | --- | --- | --- |
| `gridSize` | Manager / partition handler | Hints the number of `StepExecution` instances to split on the initial run; a partitioner may produce a count based on its own logic | Not equal to thread count, CPU count, or DB connection count |
| `corePoolSize / maxPoolSize` | `ThreadPoolTaskExecutor` | Number of threads the executor can maintain/create when tasks arrive | Does not create more partitions by itself; also depends on the queue |
| `chunkSize` | Worker chunk-oriented `Step` | Number of items typically processed in one transaction/commit interval | Does not determine the number of partitions or running workers |

For example, `gridSize=12` and a pool of four threads means there can be **12 data slices** but at most about **4 workers executing simultaneously** on that executor (assuming no other parallel mechanism). Some partitions must wait their turn.

If the dataset is large but the pool is small, increasing `gridSize` can improve load balancing across uneven partitions, but it also creates more `StepExecution` instances, metadata writes, and overhead. If `gridSize=2` while the pool has eight threads, at most two worker steps of this manager will run concurrently.

**`gridSize` is a hint passed to `Partitioner.partition(int gridSize)`; it is not an absolute constraint for every `Partitioner`.** `MultiResourcePartitioner`, for instance, may split according to the actual number of resources. Verify the actual number of created partitions through metadata rather than inferring from configuration.

## 5. Designing partitions around the data

A `Partitioner` returns a map of partition names and their corresponding `ExecutionContext`:

```java
public interface Partitioner {
    Map<String, ExecutionContext> partition(int gridSize);
}
```

In Spring Batch 6.x, `Partitioner` is in package `org.springframework.batch.core.partition`, while `ExecutionContext` is in `org.springframework.batch.infrastructure.item` (Spring Batch 5.x uses `org.springframework.batch.item.ExecutionContext`). Do not mix imports from the two versions.

You can partition by:

| Strategy | Context example | When suitable | Risks |
| --- | --- | --- | --- |
| Primary key range | `minId=1, maxId=250` | Stable numeric keys, efficient range queries | Sparse ID ranges or skewed load distribution |
| File list | `fileName=/data/day-01.csv` | Multiple independent files | File size imbalance, files modified after restart |
| Shard/tenant | `tenantId=VN_HCM` | Data isolated by tenant | A large tenant can become the slowest partition |
| Hash/bucket | `bucket=3, modulo=16` | Evenly distributed keys without contiguous ranges | Queries must leverage indexes or suitable DB features |
| Time range | `fromTs, toTs` | Windowed log and event tables | Time zones, open/closed bounds, late-arriving data |

For time intervals, use the **half-open** convention `[fromInclusive, toExclusive)` to avoid duplicate boundary processing. For integers, you can use `BETWEEN minId AND maxId`, ensuring the next range starts at `maxId + 1`.

A partition set must satisfy three properties:

1. **Coverage:** the union of all ranges equals the target dataset, with no missing items.
2. **Disjointness:** no two workers are assigned the same business key, unless the algorithm explicitly designs for duplicate handling.
3. **Stable identity:** partition names and range definitions remain stable across restarts; the data snapshot and read predicates do not shift uncontrollably.

If data is changing while the job runs, using only `MIN(id)` and `MAX(id)` at partitioning time is not enough to define a logical snapshot. You can use a `created_at <= cutoff` predicate, batch/claim statuses, snapshots, or a controlled synchronization strategy.

## 6. Local partitioning configuration with Spring Batch 6.x

Example: processing 1,000 invoices across four ID ranges. The manager creates the partitions; each worker executes a **tasklet** that updates the `processed` column for its range. Using a single SQL update in one transaction makes the manager/worker roles clear. For ranges of millions of records, you would typically choose a **chunk-oriented Step** worker to avoid overly long transactions and get per-partition checkpoints.

**Prerequisites for running the sample:**

- A `DataSource` and `PlatformTransactionManager` for JDBC, with bean names matching the application's repository configuration.
- A JDBC `JobRepository` with metadata tables matching the Spring Batch version and database vendor; in Spring Batch 6.x, explicitly choose `@EnableJdbcJobRepository`.
- Table `invoice_input(id BIGINT PRIMARY KEY, processed BOOLEAN NOT NULL)` exists and is populated with `id=1..1000`, `processed=FALSE`.
- The code below illustrates Batch bean configuration and SQL; it does not include connection credentials or sample data insertion statements.

```java
import java.util.LinkedHashMap;
import java.util.Map;

import javax.sql.DataSource;

import org.springframework.batch.core.job.Job;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.Step;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.core.step.tasklet.Tasklet;
import org.springframework.batch.core.configuration.annotation.EnableBatchProcessing;
import org.springframework.batch.core.configuration.annotation.EnableJdbcJobRepository;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.infrastructure.item.ExecutionContext;
import org.springframework.batch.infrastructure.repeat.RepeatStatus;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchProcessing
@EnableJdbcJobRepository
public class InvoicePartitionConfig {

    @Bean
    JdbcTemplate jdbcTemplate(DataSource dataSource) {
        return new JdbcTemplate(dataSource);
    }

    @Bean
    Partitioner invoiceRangePartitioner() {
        return gridSize -> {
            final long firstId = 1L;
            final long lastId = 1_000L;
            final long total = lastId - firstId + 1L;
            int partitions = (int) Math.min(total, Math.max(1, gridSize));
            long blockSize = (total + partitions - 1L) / partitions;

            Map<String, ExecutionContext> result = new LinkedHashMap<>();
            for (int i = 0; i < partitions; i++) {
                long minId = firstId + i * blockSize;
                if (minId > lastId) {
                    break;
                }
                long maxId = Math.min(lastId, minId + blockSize - 1L);
                ExecutionContext context = new ExecutionContext();
                context.putLong("minId", minId);
                context.putLong("maxId", maxId);
                result.put("partition" + i, context);
            }
            return result;
        };
    }

    // Each worker StepExecution gets a StepScope tasklet instance.
    @Bean
    @StepScope
    Tasklet invoiceRangeTasklet(
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId,
            JdbcTemplate jdbcTemplate) {

        return (contribution, chunkContext) -> {
            int updated = jdbcTemplate.update(
                "UPDATE invoice_input SET processed = TRUE " +
                "WHERE id BETWEEN ? AND ? AND processed = FALSE",
                minId, maxId
            );
            System.out.printf(
                "worker=%s, range=[%d,%d], updated=%d%n",
                Thread.currentThread().getName(), minId, maxId, updated
            );
            return RepeatStatus.FINISHED;
        };
    }

    @Bean
    Step invoiceWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceRangeTasklet") Tasklet tasklet) {

        return new StepBuilder("invoiceWorkerStep", jobRepository)
                .tasklet(tasklet)
                .transactionManager(transactionManager)
                .build();
    }

    @Bean("invoicePartitionExecutor")
    ThreadPoolTaskExecutor invoicePartitionExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(8);
        executor.setThreadNamePrefix("invoice-part-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        return executor; // Spring manages bean init and destroy
    }

    @Bean
    Step invoiceManagerStep(
            JobRepository jobRepository,
            @Qualifier("invoiceWorkerStep") Step workerStep,
            Partitioner invoiceRangePartitioner,
            @Qualifier("invoicePartitionExecutor")
                ThreadPoolTaskExecutor executor) {

        return new StepBuilder("invoiceManagerStep", jobRepository)
                .partitioner(workerStep.getName(), invoiceRangePartitioner)
                .step(workerStep)
                .gridSize(4)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    Job invoicePartitionJob(
            JobRepository jobRepository,
            @Qualifier("invoiceManagerStep") Step managerStep) {

        return new JobBuilder("invoicePartitionJob", jobRepository)
                .start(managerStep)
                .build();
    }
}
```

### Reading the configuration step by step

- `invoiceRangePartitioner()` returns four contexts with ranges `[1,250]`, `[251,500]`, `[501,750]`, `[751,1000]`. The names `partition0` through `partition3` are stable and searchable in metadata.
- `invoiceManagerStep` is the `PartitionStep`. `.partitioner(workerStep.getName(), ...)` picks the worker name so the framework constructs `StepExecution` names, while `.step(workerStep)` supplies the step definition to execute.
- `.taskExecutor(executor)` on the **manager** causes the **worker steps** to run locally on the thread pool, distinct from an executor running a processor inside a chunk step.
- `.gridSize(4)` asks the splitter to split into four partitions under the current algorithm. If the pool has only two workers, there are still four ranges, but at most two worker steps run simultaneously on the executor.
- `@StepScope` creates a tasklet instance per worker `StepExecution`; `@Value("#{stepExecutionContext['minId']}")` and `maxId` are resolved when the worker begins running. Do not declare these parameters as global singleton beans.
- `.transactionManager(transactionManager)` ensures the tasklet has an appropriate transaction. With the same datasource/transaction manager, the SQL update for the ID range runs inside the worker step's transaction.
- `UPDATE ... AND processed = FALSE` is an **idempotent** operation for a simple processed-flag scenario. For revenue calculations, fee charging, event publishing, or API calls, idempotency and reconciliation must be designed around the respective business contract.

**Important:** the example uses static input 1..1000 to clarify the architecture. In a real application, the `Partitioner` should derive ranges from data locked for the **`JobInstance`** or stable business parameters; do not use boundaries that shift across restarts and alter the processing domain.

### How to inspect status after running

You will see one manager execution such as `invoiceManagerStep` and worker executions named like:

```text
invoiceManagerStep
invoiceWorkerStep:partition0    minId=1    maxId=250
invoiceWorkerStep:partition1    minId=251  maxId=500
invoiceWorkerStep:partition2    minId=501  maxId=750
invoiceWorkerStep:partition3    minId=751  maxId=1000
```

Do not rely on **log appearance order** to determine which partition started first or committed first. Execution order depends on the scheduler, pool, locks, data skew, and database latency.

## 7. Chunk-oriented worker Step in large systems

In production, workers typically need to read, process, and write in chunks to keep transactions short, support retry/skip, and enable checkpoints.

Example configuration of a **Spring Batch 6.x** chunk-oriented worker:

```java
@Bean
Step invoiceChunkWorker(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        @Qualifier("partitionReader") ItemReader<Invoice> reader,
        ItemProcessor<Invoice, Result> processor,
        ItemWriter<Result> writer) {

    return new StepBuilder("invoiceChunkWorker", repository)
            .<Invoice, Result>chunk(100)
            .transactionManager(transactionManager)
            .reader(reader)
            .processor(processor)
            .writer(writer)
            .build();
}
```

The `Invoice` and `Result` types, reader, processor, and writer above are **domain components you define yourself**. Import Spring Batch 6.x item interfaces from `org.springframework.batch.infrastructure.item.*`.

The reader must pull `minId` / `maxId` from the **current worker execution's** context. For example, with `JdbcPagingItemReader` or a custom reader:

```java
@Bean
@StepScope
ItemReader<Invoice> partitionReader(
        @Value("#{stepExecutionContext['minId']}") Long minId,
        @Value("#{stepExecutionContext['maxId']}") Long maxId,
        DataSource dataSource) {
    // Create a dedicated reader for the partition; the query should include:
    // WHERE id >= :minId AND id <= :maxId
    // ORDER BY id
    // The actual reader must configure paging, row mapper,
    // saveState, and a unique name to ensure restartability.
    return buildInvoicePagingReader(dataSource, minId, maxId);
}
```

`buildInvoicePagingReader(...)` is just a **placeholder** indicating where to configure the reader for the data source; it must be concretely implemented before running. Using Spring Batch's built-in builders and queries with a unique, deterministic sort order is recommended.

**Crucial distinction:** the worker's chunk size is **not** the manager's `gridSize`. Each partition has multiple independent chunk commits; if a partition processes 250 records with `chunk(100)`, it typically needs three commits, though actual counters also depend on filtering, skips, rollbacks, read/write policies, and transaction configuration.

### Thread safety when workers run concurrently

- Independent worker `StepExecution` instances may share the same **Step definition**, but stateful components must be isolated per execution, typically using `@StepScope` for stateful readers/writers.
- Stateless singleton processors are generally safe to share; singletons holding a mutable `HashMap`/counter/buffer must be redesigned or properly synchronized.
- Never share a single JDBC `Connection` or `ResultSet` across multiple workers; use a `DataSource`/connection pool.
- With local partitioning, each worker has its own Step-level transaction. With remote partitioning, transactions live inside each worker's JVM and resources; the manager does not create a single distributed transaction spanning all machines.
- Never assume `ThreadLocal` context or logging MDC on the manager automatically propagates to workers. When correlation is needed, pass explicit job ID, step execution ID, and partition keys.

## 8. JobRepository, metadata, and partition restart

`JobRepository` records the manager and each worker execution along with their `ExecutionContext`. With a JDBC repository, `BATCH_STEP_EXECUTION` holds each worker execution and `BATCH_STEP_EXECUTION_CONTEXT` holds the input range or checkpoint.

Example first run:

| StepExecution | Status | Context | Notes |
| --- | --- | --- | --- |
| `invoiceManagerStep` | `FAILED` | Aggregated state | One worker failed so the manager cannot finish successfully |
| `invoiceWorkerStep:partition0` | `COMPLETED` | `minId=1, maxId=250` | Results committed |
| `invoiceWorkerStep:partition1` | `COMPLETED` | `minId=251, maxId=500` | Results committed |
| `invoiceWorkerStep:partition2` | `FAILED` | `minId=501, maxId=750` | May need to re-run from checkpoint |
| `invoiceWorkerStep:partition3` | `COMPLETED` | `minId=751, maxId=1000` | Results committed |

Restarting with the **exact same identifying JobParameters** creates a new `JobExecution` for the same `JobInstance`. The framework consults partition metadata to determine which executions are already completed and which are eligible to re-run; in the illustrated scenario, **partition2** needs to re-run, while the three completed partitions normally do not.

**Distinguish these concepts carefully:**

- **Restart:** resumes the same `JobInstance` after a failure or stop, relying on existing metadata and checkpoints.
- **New instance:** changing identifying params, such as `run.id`, creates a new instance; it does not use the old instance's restart history.
- **Retry:** a failed operation or chunk is retried within the same worker execution according to a retry policy; this may not require restarting the Job.
- **Business rerun:** recomputing all results for an already completed period requires its own business policy; never force a restart by manually editing `STATUS` in the DB.

### Limits of the once-only guarantee

Spring Batch documentation describes metadata coordinating workers with the semantics that **each worker step is executed once per JobExecution** in the partitioning model. This must not be interpreted as **exactly-once business effects**: a DB transaction can roll back, an HTTP request may have already gone out before a worker crashed, and a partition can be re-executed in a subsequent execution.

For safe restarts:

1. Generate stable partition names and keep data ranges unchanged on re-run.
2. Use a checkpoint/restart-capable reader if the worker processes multiple chunks; do not persist read position as if it were committed.
3. Enforce unique constraints or upsert by business key in the writer; design external side effects with idempotency keys or an outbox.
4. Never delete `BATCH_JOB_*`, `BATCH_STEP_EXECUTION*`, or reset sequences when jobs must be restartable.
5. Test failure per partition and reconcile the final set of IDs after restart: complete, no gaps, no duplicates.

### Repository durability in Spring Batch 6.x

Spring Batch 6.x may provide a `ResourcelessJobRepository` when only `@EnableBatchProcessing` is enabled. This implementation is **unsuitable for concurrent partitioning or durable restarts**. Select `@EnableJdbcJobRepository` or another durable repository with consistent transaction, schema, and connection configuration.

With **remote partitioning**, the manager and workers need supported access to metadata, typically via a shared repository. Ensure proper transactions and access permissions across JVMs. Never build a separate repository per worker and expect the manager to aggregate all states automatically.

## 9. Local partitioning vs. remote partitioning

| Topic | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Manager and workers | Same JVM, multiple threads | Usually across multiple JVMs/machines |
| Dispatch component | `TaskExecutorPartitionHandler` | Spring Batch Integration handler/messaging or equivalent infrastructure |
| Work transport | `TaskExecutor` dispatches `StepExecution` to local workers | Message/transport sends execution info to workers |
| Resource utilization | Shared CPU/RAM and usually shared DB pool | Can scale CPU/RAM and pools per node |
| Complexity | Lower, easier to debug | Higher: networking, deployment, timeouts, duplicate messages |
| State storage | `JobRepository`; each partition has its own metadata | Shared `JobRepository` and result-coordination mechanism |
| Common risks | Small pool, DB contention, skewed splits, shared state | Worker disconnect, message retries, skew, version mismatch |
| When to choose | Single JVM has enough resources, data is partitionable | Single JVM lacks capacity or multiple hosts are needed |

Remote workers still run a normal **Step** configured with reader/processor/writer/tasklet. The difference lies in **how `PartitionHandler` dispatches `StepExecution` and collects results**, not in rewriting all worker business logic.

Do not confuse with **remote chunking**:

- **Partitioning:** the manager assigns **data domains** (e.g., IDs 1..250), and workers independently read and process that partition's data.
- **Remote chunking:** the manager reads items and sends **chunks of items** to workers to process; the manager can become a read bottleneck.
- **Parallel steps:** run Steps with **different responsibilities** concurrently, such as generating reports and syncing with partners.
- **Multi-threaded chunk step (6.x):** runs **one Step's processor** in parallel; does not create independent `StepExecution` instances per data range.

### Remote does not mean all network failures are solved out of the box

Messaging and handler infrastructure dictate timeouts, acks, redelivery, worker discovery, and result return behavior. `JobRepository` helps manage metadata and restarts, but does not replace transport retry/timeout settings, nor does it undo non-transactional side effects.

Before migrating from local to remote, keep the same partition key definitions, worker Step, and data validation checks; the change is mainly in the orchestration layer. Test worker disconnects, duplicate message deliveries, worker restarts, and manager crashes.

## 10. Result aggregation and per-partition observability

`StepExecutionAggregator` aggregates metadata from worker executions back into the manager. Spring Batch's default `DefaultStepExecutionAggregator` suffices in many cases; you can supply a custom aggregator when business rules require different result reporting.

**Never treat total item count as sole proof of correctness.** If `partition0` writes 250 records, `partition1` duplicates 20, and `partition2` misses 20, the total record count may still match; only reconciling the **set of business keys** exposes the discrepancy.

A few operational queries when using a JDBC `JobRepository`, matching Spring Batch schema, and prefix `BATCH_`:

```sql
-- Status of the manager and each partition belonging to a JobExecution.
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       EXIT_CODE,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       START_TIME,
       END_TIME
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME;
```

```sql
-- Find incomplete partitions within a JobExecution.
SELECT STEP_NAME, STATUS, EXIT_CODE, EXIT_MESSAGE
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
  AND STEP_NAME LIKE 'invoiceWorkerStep:%'
  AND STATUS <> 'COMPLETED';
```

```sql
-- Reconcile business data not yet marked as processed.
SELECT id
FROM invoice_input
WHERE id BETWEEN 1 AND 1000
  AND processed = FALSE;
```

The `:jobExecutionId` SQL statements use named parameters; when running directly in a database CLI, substitute the actual value or use your tool's parameter binding syntax. `EXIT_MESSAGE` can be long; paginate or filter so you do not overload metadata tables when a job has tens of thousands of partitions.

**When a job restarts:** query `StepExecution` rows for the **same `JobInstance`**, not just the current `JobExecution`. Partitions completed in an earlier execution might not run again, so not all partitions will necessarily appear as new rows in the later execution.

### Minimum metrics

- Total manager duration, fastest/slowest/p95 worker duration, count of completed/failed/running partitions.
- `READ_COUNT`, `WRITE_COUNT`, `COMMIT_COUNT`, `ROLLBACK_COUNT`, skip/retry counts per worker.
- Active threads, queue length, and rejected task count on the executor.
- CPU saturation, heap/GC, active/pending connection pool counts, DB lock wait, and query latency.
- Partition skew ratio: if one worker takes 30 minutes while three others take 2 minutes, you likely need finer splits or a different partitioning strategy.

## 11. Handling skew, contention, and choosing gridSize

A single oversized partition can dominate the entire manager runtime because the manager must wait for the slowest worker.

Example with the same 1 million records:

| Design | Data distribution | Consequence |
| --- | --- | --- |
| 4 ID-even partitions, but one range has many "heavy" records | One worker is 10x slower | Three workers go idle early while the manager waits |
| 16 partitions, pool 4 | Smaller partitions, scheduler has more work units to feed idle workers | Better load balance, but higher metadata/transaction overhead |
| 1,000 partitions, pool 4 | Many tiny `StepExecution` instances | Metadata, context, and scheduling can become the bottleneck |
| 4 partitions, pool 16 | Only four worker steps execute | Twelve extra threads provide zero throughput gain |

Data-driven selection process:

1. Measure a sequential baseline on representative data, distinguishing CPU-bound, I/O-bound, locks, and network.
2. Pick an initial `gridSize` close to or slightly above the actual worker pool size, ensuring non-overlapping ranges and enough work per partition.
3. Benchmark pool sizes of 2, 4, 8... within connection, CPU, and DB limits, watching the slowest worker and tail latency.
4. If data is heavily skewed, moderately increase the partition count, switch to balanced buckets/hashes, or split by estimated cost. Keep **partition identity stable within the same `JobInstance`** when restart is required.
5. Bound scheduler concurrency: multiple concurrent `JobInstance` runs, each with its own pool, can push total active workers past DB capacity.

**Avoid picking partition count mechanically from CPU count.** When workers mainly query a database or call APIs, the limit is usually the connection pool, rate limits, or lock contention. For CPU-bound workers, growing the pool past available cores can increase context switching and GC overhead.

## 12. Testing manager and worker steps

A partitioning pipeline needs at least four distinct test categories:

| Category | What is verified | Evidence |
| --- | --- | --- |
| **Partitioner unit test** | Ranges cover everything, no overlaps, no unexpected empties; stable names | Compare ID sets/intervals and each partition's context |
| **Worker step test** | Worker only reads/writes within its given context; transactions and restarts work | DB rows within range, worker metadata |
| **Manager integration test** | Multiple worker executions created, handler runs concurrently as expected, aggregator reports accurate status | `StepExecution` rows, active threads, job outcome |
| **Failure/restart test** | One partition fails; restarting the same `JobInstance` re-runs only necessary work | Two `JobExecution` runs, no missing or duplicate business keys |

### A unit test for partitioning

Verify the algorithm from the example with concrete assertions:

```java
@Test
void partitionsHaveNoGapsOrOverlaps() {
    Map<String, ExecutionContext> parts =
            invoiceRangePartitioner().partition(4);

    assertEquals(4, parts.size());
    assertEquals(1L, parts.get("partition0").getLong("minId"));
    assertEquals(250L, parts.get("partition0").getLong("maxId"));
    assertEquals(251L, parts.get("partition1").getLong("minId"));
    assertEquals(1_000L, parts.get("partition3").getLong("maxId"));

    long expectedMin = 1L;
    for (ExecutionContext context : parts.values()) {
        assertEquals(expectedMin, context.getLong("minId"));
        assertTrue(context.getLong("maxId") >= expectedMin);
        expectedMin = context.getLong("maxId") + 1L;
    }
    assertEquals(1_001L, expectedMin);
}
```

*The test example above assumes `invoiceRangePartitioner()` can be called from test-scoped config/fixtures with JUnit imported; this is an illustration, not a command executed on a live project.*

### Controlled fault injection

With four partitions, configure `partition2` worker to intentionally throw an exception (without letting first-run retry swallow all errors). Verify the following:

1. The manager and first `JobExecution` end with the expected failure status.
2. Metadata exists for four workers; each partition retains its exact `minId/maxId`.
3. After fixing/disabling the fault, restart with the **exact same identifying JobParameters**, without adding a new `run.id`.
4. Completed partitions are not unnecessarily reprocessed, and `partition2` recovers according to policy.
5. The target DB has all 1,000 keys, zero duplicates, and accurate values; external API/file cases are verified separately for idempotency.
6. Test killing a worker/JVM mid-transaction and verify behavior on the real database vendor, not only H2.

**Never use `Thread.sleep(...)` and assert "job must finish faster than X ms" as proof of concurrency.** Use a `CountDownLatch`/`Phaser` with timeout or reliable active-worker observation to confirm at least two workers execute concurrently.

## 13. Differences when using Spring Batch 5.2

The manager/worker/partitioner/handler concepts remain essentially the same between Spring Batch 5.2 and 6.x, though several worker APIs changed:

| Topic | Spring Batch 5.2 | Spring Batch 6.x |
| --- | --- | --- |
| Creating manager Step | `new StepBuilder("manager", repository).partitioner(...).step(...).gridSize(...).taskExecutor(...)` | Manager configuration is similar |
| Worker chunk | `.chunk(100, transactionManager)` | `.chunk(100).transactionManager(transactionManager)` |
| Worker tasklet | `.tasklet(tasklet, transactionManager)` | `.tasklet(tasklet).transactionManager(transactionManager)` |
| `ExecutionContext` import | `org.springframework.batch.item.ExecutionContext` | `org.springframework.batch.infrastructure.item.ExecutionContext` |
| `Partitioner` import | `org.springframework.batch.core.partition.support.Partitioner` | `org.springframework.batch.core.partition.Partitioner` |
| Typical repository | JDBC repository via Batch 5.x infrastructure config | Must explicitly pick JDBC/Mongo when durable persistence is needed; defaults to resourceless in 6.x |

Worker example in Spring Batch 5.2:

```java
return new StepBuilder("invoiceWorkerStep", jobRepository)
        .<Invoice, Result>chunk(100, transactionManager)
        .reader(invoiceReader)
        .processor(invoiceProcessor)
        .writer(invoiceWriter)
        .build();
```

Do not confuse a **partitioning worker Step** with a **multi-threaded chunk Step**. Even in Spring Batch 5.2, partitioning still creates multiple independent worker `StepExecution` instances; depending on configuration, each worker may run sequentially within its range. Adding an executor inside the worker as well creates a **two-tier** concurrency model, requiring you to sum actual task/connection totals and making restart testing more complex.

## 14. Common issues and diagnostics

| Symptom | Common cause | Mitigation |
| --- | --- | --- |
| Increasing `gridSize` still runs only one worker | `SyncTaskExecutor` or single-thread pool; partitioner returns only one context | Check step execution names, thread logs, active pool threads, and partitioner output |
| Multiple workers process the same data | Overlapping partition ranges, reader forgot context filter | Test coverage/disjointness; bind min/max under `@StepScope` |
| Worker reads `minId` as `null` | Bean needing late binding is singleton, wrong context key | Apply `@StepScope` to the right bean; verify key names and metadata |
| Manager completes but output is wrong | Worker wrote bad business data; aggregator only combines metadata | Reconcile business keys, row values, and unique constraints |
| Restart reruns everything | Changed identifying JobParameters, unstable partition names, or purged metadata | Keep params/naming stable; check repository and checkpoints |
| Worker failed while manager remains `STARTED` | A worker has not returned results or is waiting on a timeout | Inspect each `StepExecution` and timeout/handler mechanisms |
| `OptimisticLockingFailureException` | Multiple actors improperly updating shared metadata | Verify `StepExecution` ownership; never manually alter `VERSION` |
| DB runs out of connections with many workers | Pool undersized for concurrent jobs/workers | Measure active/pending DB connections; reduce concurrency or carefully size up the pool |
| Pool queue full, `TaskRejectedException` | Too many partitions/tasks submitted for the pool/queue | Adjust `gridSize`, pool, and queue based on measured load |
| Manager slow due to one partition | Skewed data or worker hitting locks/hot keys | Compare per-partition durations; split more finely by work volume |
| Remote worker loses contact | Messaging/timeout issue, worker crash, or metadata unreachable | Check broker, handler, repository, and recovery policy |
| Restart produces duplicate results | Non-transactional side effects, missing idempotency | Use unique business keys/upsert/outbox or API idempotency keys |

## 15. Practice exercises

**Exercise A — Splitting an ID range.** A table has IDs 1..103 and `gridSize=4`. Write a `Partitioner` that creates four contexts so ranges are contiguous, non-overlapping, and each partition has at least one ID. If splitting with the `ceil(total/gridSize)` formula as in the example, compute the exact ranges and prove ID 103 is not missed.

**Exercise B — Tracking restart.** Four workers correspond to `partition0..partition3`, where `partition1` fails after committing two chunks; the other three partitions completed. Explain what metadata rows must exist, which step must re-run, and why the writer needs to be idempotent even when checkpoints are saved.

**Exercise C — Load balancing.** `gridSize=4`, pool 4, yet the processing times of the four partitions are 5, 5, 5, and 45 minutes respectively. Propose an approach that creates smaller partitions, listing tradeoffs around DB metadata and lock contention. Design a benchmark using the same workload and measure p95 and slowest partition duration.

**Exercise D — Choosing an architecture.** One job only reads a large file and sends millions of API requests to a rate-limited service, while another job must process 20 TB of data across multiple data centers. State criteria for choosing local partitioning, remote partitioning, or remote chunking; identify bottlenecks, retries, and metadata storage models for each option.

### Self-check questions

1. Why doesn't the manager step directly process every item across all partitions itself?
2. Does `gridSize=16` with a pool of 4 mean 16 threads run concurrently? Why or why not?
3. Who creates `Map<String, ExecutionContext>` and who dispatches `StepExecution` instances to workers?
4. Why is a `@StepScope` reader necessary when each worker reads a different ID range?
5. Distinguish between a worker step and a worker JVM; do they always map one-to-one?
6. If `partition0` completed and `partition1` failed, how does a restart of the same `JobInstance` behave?
7. Why does a total `WRITE_COUNT` matching the input count still fail to prove no records were lost or duplicated?
8. When is `PartitionNameProvider` useful, and what stability requirements apply to partition names?
9. Why doesn't the manager's transaction manager wrap all worker transactions across separate machines?
10. When migrating from Spring Batch 5.2 to 6.x, which imports and builders do you need to check?

## 16. References

- [Spring Batch 6.0 — Scaling and Parallel Processing, Partitioning](https://docs.spring.io/spring-batch/reference/6.0/scalability.html): manager/worker, `Partitioner`, `PartitionHandler`, `StepExecutionSplitter`, `gridSize`, and StepScope.
- [Spring Batch 6.x API — PartitionStepBuilder](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/builder/PartitionStepBuilder.html): `partitioner`, `step`, `gridSize`, `taskExecutor`, `partitionHandler`, and `aggregator`.
- [Spring Batch 6.x API — TaskExecutorPartitionHandler](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/support/TaskExecutorPartitionHandler.html): local worker Step execution.
- [Spring Batch 6.x API — Partitioner](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/partition/Partitioner.html): contract for generating `ExecutionContext` per `StepExecution`.
- [Spring Batch 6.x API — TaskletStepBuilder](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/core/step/builder/TaskletStepBuilder.html): tasklet Step configuration.
- [Spring Batch 6.0 — Batch Infrastructure Configuration](https://docs.spring.io/spring-batch/reference/6.0/job/configuring-infrastructure.html): durable repository and Batch infrastructure setup.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): partitioning model in Spring Batch 5.x.
- [Spring Batch 6.x — Meta-Data Schema](https://docs.spring.io/spring-batch/reference/6.0/schema-appendix.html): `StepExecution` tables and counters.

**Practical takeaway:** treat the manager as the **work-splitting, coordination, and aggregation unit**, the worker as the **data-processing unit with its own transactions and checkpoints**, and `JobRepository` as the **state persistence backbone for restarts**. Splitting ranges properly, keeping partition names stable, verifying idempotency, and measuring actual active worker counts are what allow partitioning to speed up your system safely.

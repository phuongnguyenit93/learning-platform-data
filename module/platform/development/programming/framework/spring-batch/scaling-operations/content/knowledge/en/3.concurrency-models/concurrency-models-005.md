# Partitioning Step in Spring Batch

A job aggregating 120 million transactions can take hours if a single sequential `Step` reads and writes the entire dataset. When the data can be split into independent slices—such as separate files or non-overlapping ID ranges—a **Partitioning Step** lets Spring Batch create multiple worker step executions, each responsible for its own slice of data. Partitions can run concurrently across multiple threads within **a single JVM** or be dispatched to other worker JVMs through a suitable distribution mechanism.

This lesson belongs to the **Concurrency Models** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: scaling Spring Batch for large data workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing, while measuring real bottlenecks, ensuring thread safety, handling retries/restarts, and maintaining operational stability. The content focuses on how **Partitioning Step** works, designing safe partitions, configuring local partitioning, and deciding when to use this model.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the **manager step – partitioner – worker step – partition handler** architecture.
2. Distinguish the manager's `StepExecution` from each partition's dedicated `StepExecution` and `ExecutionContext`.
3. Create a `Partitioner` by ID range or file while preserving stable names and data boundaries.
4. Configure local partitioning in Spring Batch 5.x using `StepBuilder`, `TaskExecutor`, `@StepScope` readers, and transactional writers.
5. Understand `gridSize`, actual concurrency, resource limits, and partition skew.
6. Analyze restarts when a partition fails, checkpoint boundaries, and idempotency.
7. Compare partitioning with multi-threaded steps, parallel steps, remote chunking, and remote partitioning.
8. Design load tests, failure tests, and data reconciliation checks before deployment.

## 2. What is a Partitioning Step?

**Partitioning** is the technique of dividing an input dataset or independent units of work into **multiple logical partitions**. In Spring Batch, each partition runs **the same worker step definition** but receives its own **ExecutionContext** so it knows which slice of data to process.

Example of a job reading orders in the ID range `1..1_200_000`:

| Partition key | Read range | Executing worker |
| --- | --- | --- |
| `range-00` | 1–100,000 | Worker StepExecution 0 |
| `range-01` | 100,001–200,000 | Worker StepExecution 1 |
| `range-02` | 200,001–300,000 | Worker StepExecution 2 |
| … | … | … |
| `range-11` | 1,100,001–1,200,000 | Worker StepExecution 11 |

All workers execute the same processing recipe and write logic. One worker must not read another worker's slice when partitions are designed to be non-overlapping. They may write to the same target table, provided the writer is safe under concurrent transactions.

~~~mermaid
flowchart LR
    I[("Orders source")] --> M["Manager Step"]
    M --> P["Partitioner<br/>creates 12 ExecutionContexts"]
    P --> S["StepExecutionSplitter"]
    S --> H["PartitionHandler"]
    H --> W1["orderWorker:range-00"]
    H --> W2["orderWorker:range-01"]
    H --> W3["orderWorker:range-02"]
    H --> WX["… other partitions"]
    W1 --> O[("Target table")]
    W2 --> O
    W3 --> O
    WX --> O
    W1 -.-> J[("JobRepository")]
    W2 -.-> J
    W3 -.-> J
    M -.-> J
~~~

The arrows from the handler to multiple workers represent **distinct StepExecutions**. In local partitioning, workers normally run on threads inside the same JVM. In remote partitioning, the handler distributes StepExecutions to other JVMs/workers; transport and metadata updates must be configured properly.

### 2.1. Split the work, not a single Java object

Partitioning is not sharing one `ItemReader` object and having threads increment its cursor together. The idea is to assign each worker a data range, for example:

~~~text
workerStep:range-00
  stepExecutionContext = {minId: 1, maxId: 100000}

workerStep:range-01
  stepExecutionContext = {minId: 100001, maxId: 200000}

workerStep:range-02
  stepExecutionContext = {minId: 200001, maxId: 300000}
~~~

Each worker uses values from its context to configure its reader. The dataset must have a **deterministic partitioning rule**; if records overlap between two partitions, the framework does not automatically deduplicate them.

### 2.2. Why is state usually easier to manage in partitioning than in a multi-threaded step?

In a **multi-threaded step**, multiple chunk tasks can share one `StepExecution` and the same stateful reader if configured that way. When chunks complete out of order, checkpointing becomes complex.

In **partitioning**, each partition gets its own `StepExecution` and `ExecutionContext`. When the reader is `@StepScope`, the reader bean belongs to each individual worker StepExecution. This isolates cursors and checkpoints per file or ID range, allowing restarts to rerun only incomplete partitions based on `JobRepository` history.

This does **not** automatically make singleton processors, writers, or services thread-safe: multiple partitions can still call the same singleton writer, JDBC pool, and target table. Reader scope is isolated, yet shared resources still require verification.

## 3. Components of the partitioning mechanism

| Component | Responsibility | What must hold true |
| --- | --- | --- |
| `PartitionStep` | Manager step coordinating split, execution, and aggregation | Stable manager/worker step names |
| `Partitioner` | Returns `Map<String, ExecutionContext>` defining each partition's name and data | No overlapping or omitted data ranges |
| `StepExecutionSplitter` | Creates/restores StepExecutions for partitions to run | Uses `JobRepository` history on restart |
| `PartitionHandler` | Dispatches/launches worker StepExecutions and collects results | Bounded concurrency and proper error handling |
| **Worker `Step`** | Reader → processor → writer → commits chunks within the partition | Thread safety, transactions, checkpoints |
| `JobRepository` | Stores JobExecution, manager/worker StepExecutions, and contexts | Durable, recoverable metadata |
| `StepExecutionAggregator` | Aggregates worker StepExecution metrics/statuses into the manager | Does not lose statuses or counts from prior partitions on restart |

### 3.1. Lifecycle when the manager starts

1. The Job reaches the manager partition step.
2. The manager invokes the splitter, which asks the partitioner for partition names and `ExecutionContext`s, then creates the corresponding StepExecutions.
3. `PartitionHandler` executes the StepExecutions via a local thread pool or transport to remote workers.
4. Each worker reads its assigned range, processes items, and commits chunks inside its worker step transactions.
5. Each worker updates the status and checkpoint of its **own StepExecution**.
6. The handler collects worker outcomes; the aggregator summarizes them onto the manager.
7. The manager and job resolve to success or failure based on partition outcomes and the job flow configuration.

This is a conceptual model for a single execution. Exact callbacks, result delivery, status update timing, and retries differ between `TaskExecutorPartitionHandler` and specific remote transports.

~~~mermaid
sequenceDiagram
    participant J as Job
    participant M as PartitionStep
    participant S as StepExecutionSplitter
    participant R as JobRepository
    participant H as PartitionHandler
    participant W as Worker Step
    J->>M: Run manager step
    M->>S: split(workerStep, gridSize)
    S->>R: Read partition metadata (if restart)
    R-->>S: StepExecution history
    S-->>M: Worker StepExecutions to run
    M->>H: handle(stepExecutions)
    H->>W: Execute worker with partition context
    W->>R: Persist commits/checkpoint/status
    W-->>H: StepExecution result
    H-->>M: Worker result set
    M->>R: Aggregate & write manager status
~~~

## 4. Designing a partitioner for large datasets

A good partitioner must answer four questions:

- **Coverage:** does every valid record belong to some partition?
- **Disjointness:** can any record appear in two partitions?
- **Stability:** when restarting the same JobInstance, are the exact same names and ranges reused?
- **Balance:** are partition processing times reasonably even?

Coverage and disjointness determine correctness; stability determines restartability; balance determines scalability.

### 4.1. Splitting by ID range

If a snapshot spans `[1, 1_200_000]` and is split into 12 slices of 100,000 IDs each, the worker query applies the corresponding filter:

~~~sql
SELECT order_id, amount
FROM orders
WHERE order_id BETWEEN :minId AND :maxId
ORDER BY order_id;
~~~

`BETWEEN` is inclusive on both ends. If the next range starts at the previous `maxId`, two partitions will overlap on the boundary record; it must start at `maxId + 1`. You can use half-open intervals `[startInclusive, endExclusive)` to reduce boundary mistakes.

**Do not assume contiguous IDs mean balanced data.** With deleted IDs, historical data clustered in one region, or processor time varying by order type, 12 equal ID ranges can still produce one partition that runs far longer than the rest.

### 4.2. Splitting by file or manifest

For instance, an import batch contains `orders-2026-11-25-001.csv`, `...002.csv`. The partitioner generates stable keys from file identifiers; each context holds the URI, checksum, and snapshot version:

~~~text
"file-001" -> {uri: ".../orders-001.csv", checksum: "..."}
"file-002" -> {uri: ".../orders-002.csv", checksum: "..."}
"file-003" -> {uri: ".../orders-003.csv", checksum: "..."}
~~~

Avoid naming partitions `partition0`/`partition1` from the unstable ordering of `File.listFiles()`. If file order changes before a restart, an old partition key could point to a different file, corrupting the checkpoint. **Freeze an input manifest** per JobInstance with stable partition names and reference metadata.

### 4.3. Splitting by business key

If multiple records for the same `customer_id` depend on order, you can assign all transactions of a customer to the same partition via key hashing or a fixed routing table. This prevents two workers from racing to update the same customer.

Be careful with `hash(customer_id) % partitionCount`: changing `partitionCount` across runs of the same JobInstance shifts keys across partitions and breaks checkpoint mapping. Routing must stay fixed to a partitioning/snapshot version for the lifetime of the JobInstance.

### 4.4. Snapshots and mid-run data mutations

Worker queries can have valid non-overlapping ranges and still miss or duplicate records if source data mutates while partitions read:

- A record is inserted with an ID inside a range that already finished reading.
- A record changes status so its `WHERE` filter membership shifts.
- Data is updated while different partitions read at different timestamps.

Establish a **data cutoff, snapshot, isolation level, or watermark strategy**. For large datasets, use an immutable staging/snapshot table or an `updated_at <= cutoff` boundary paired with stable conditions; a timestamp watermark alone does not eliminate every race if upstream updates records retroactively.

## 5. Java example: local partitioning with Spring Batch 5.2

The following example splits an order snapshot into 12 ID ranges and runs up to four worker StepExecutions concurrently **in the same JVM**. Each worker reads with a `@StepScope` reader, applies a 5% fee, and upserts results into PostgreSQL.

This is an **integration configuration example**, not a complete standalone application: it requires Spring Batch 5.2.x, matching Spring Framework/Boot, Java 17+, `DataSource`, `JobRepository`, a transaction manager, and source/target tables. The ID range count is hardcoded strictly for illustration; production must derive it from a reliable snapshot/manifest.

### 5.1. Illustrative source and target tables

~~~sql
-- PostgreSQL, minimal example
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL
);

CREATE TABLE order_summary (
    order_id BIGINT PRIMARY KEY,
    total_amount NUMERIC(18, 2) NOT NULL
);
~~~

### 5.2. Defining the Partitioner, worker step, and manager step

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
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
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.task.TaskExecutor;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class PartitioningExampleConfig {

    public record OrderRow(long id, BigDecimal amount) {}
    public record OrderResult(long id, BigDecimal total) {}

    @Bean
    public Partitioner orderRangePartitioner() {
        return gridSize -> {
            Map<String, ExecutionContext> parts = new LinkedHashMap<>();
            for (int i = 0; i < 12; i++) {
                long minId = 1L + i * 100_000L;
                long maxId = minId + 99_999L;
                ExecutionContext context = new ExecutionContext();
                context.putLong("minId", minId);
                context.putLong("maxId", maxId);
                parts.put(String.format("range-%02d", i), context);
            }
            return parts;
        };
        // Example fixes 12 ranges; gridSize is a hint, not a requirement
        // that the Partitioner must produce exactly gridSize partitions.
    }

    @Bean
    @StepScope
    public JdbcCursorItemReader<OrderRow> orderRangeReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        return new JdbcCursorItemReaderBuilder<OrderRow>()
                .name("orderRangeReader")
                .dataSource(dataSource)
                .sql("""
                     SELECT order_id, amount
                     FROM orders
                     WHERE order_id BETWEEN ? AND ?
                     ORDER BY order_id
                     """)
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxId);
                })
                .rowMapper((rs, rowNum) -> new OrderRow(
                        rs.getLong("order_id"),
                        rs.getBigDecimal("amount")))
                .fetchSize(500)
                .saveState(true)
                .build();
    }

    @Bean
    public ItemProcessor<OrderRow, OrderResult> addFeeProcessor() {
        BigDecimal factor = new BigDecimal("1.05");
        return row -> new OrderResult(
                row.id(),
                row.amount().multiply(factor)
                        .setScale(2, RoundingMode.HALF_UP));
    }

    @Bean
    public JdbcBatchItemWriter<OrderResult> orderSummaryWriter(
            DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OrderResult>()
                .dataSource(dataSource)
                .sql("""
                     INSERT INTO order_summary(order_id, total_amount)
                     VALUES (:id, :total)
                     ON CONFLICT (order_id)
                     DO UPDATE SET total_amount = EXCLUDED.total_amount
                     """)
                .itemSqlParameterSourceProvider(row ->
                        new MapSqlParameterSource()
                                .addValue("id", row.id())
                                .addValue("total", row.total()))
                .build();
    }

    @Bean
    public Step orderWorkerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<OrderRow> orderRangeReader,
            ItemProcessor<OrderRow, OrderResult> addFeeProcessor,
            JdbcBatchItemWriter<OrderResult> orderSummaryWriter) {

        return new StepBuilder("orderWorkerStep", jobRepository)
                .<OrderRow, OrderResult>chunk(500, transactionManager)
                .reader(orderRangeReader)
                .processor(addFeeProcessor)
                .writer(orderSummaryWriter)
                .build();
    }

    @Bean
    public TaskExecutor partitionTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(12);
        executor.setThreadNamePrefix("partition-");
        executor.initialize();
        return executor;
    }

    @Bean
    public Step orderManagerStep(
            JobRepository jobRepository,
            @Qualifier("orderRangePartitioner") Partitioner partitioner,
            @Qualifier("orderWorkerStep") Step worker,
            @Qualifier("partitionTaskExecutor") TaskExecutor executor) {

        return new StepBuilder("orderManagerStep", jobRepository)
                .partitioner("orderWorkerStep", partitioner)
                .step(worker)
                .gridSize(12)
                .taskExecutor(executor)
                .build();
    }

    @Bean
    public Job summarizeOrdersJob(
            JobRepository jobRepository,
            @Qualifier("orderManagerStep") Step orderManager) {

        return new JobBuilder("summarizeOrdersJob", jobRepository)
                .start(orderManager)
                .build();
    }
}
~~~

**How to read this configuration:**

- `orderRangePartitioner` produces 12 keys `range-00` through `range-11`, corresponding to 12 `ExecutionContext`s. The example intentionally ignores `gridSize` because the snapshot is fixed to 12 ranges.
- `partitioner("orderWorkerStep", partitioner)` binds the partitioner to the worker step name. Child StepExecutions are named `orderWorkerStep:range-00`, `...:range-01`, and so on.
- `@StepScope` gives each worker `StepExecution` its own reader and late-binds `minId`/`maxId` from context. The reader does not share a single mutable JDBC cursor across four threads.
- `chunk(500, transactionManager)` applies **inside each worker partition**. The manager does not directly read or write items.
- `taskExecutor` with core/max = 4 can run up to four worker steps concurrently in the illustrative executor while remaining partitions wait. `queueCapacity=12` only buffers waiting tasks—it does not mean 16 concurrent partitions.
- `gridSize(12)` is a hint to the splitter/partitioner, **not** a cap on worker threads, chunk size, or connection count.
- Upserting by `order_id` in the writer prevents reruns from creating duplicate rows; if business rules allow overlapping updates across versions, add versioning or explicit idempotency rules.
- JDBC sizing must account for reader cursor connections, writer transaction connections, JobRepository, and other steps. Never assume "4 workers = exactly 4 JDBC connections."

### 5.3. API notes

This example uses standard **Spring Batch 5.2.x** APIs. For Spring Batch 6.x or custom infrastructure, verify method signatures and how the transaction manager/datasource are wired in your version. Depending on reader type, cursor settings, fetch size, transaction isolation, and PostgreSQL driver behavior, open connection counts and checkpoint behavior vary; test against the real driver and database.

In real projects, `Partitioner` can also be implemented as a dedicated class to unit-test coverage/disjointness, obtain snapshot IDs from identifying `JobParameters`, and read a versioned manifest. Do not hardcode `1..1_200_000` if actual source data exceeds that range; records outside the range will simply be skipped silently without raising a default error.

## 6. What determines actual worker count at runtime?

Distinguish three common numbers:

- **Logical partition count (`P`):** how many data slices are created.
- **Concurrent workers (`C`):** how many StepExecutions run simultaneously.
- **Chunk size (`K`):** items per typical transaction chunk inside a worker.

With `P=12`, `C=4`, `K=500`:

~~~text
12 logical partitions
    |
    +-- up to 4 partitions actively running in executor
    |      |
    |      +-- each partition runs 500-item chunks sequentially
    |
    +-- 8 remaining partitions queued
~~~

If each partition has 100,000 items, one partition needs around 200 data chunks. That does **not** mean 800 chunks (4 × 200) run concurrently; in the local partitioning model, each worker step typically processes its partition's chunks **sequentially** unless the worker step itself is also configured with multi-threading.

### 6.1. Preliminary capacity math

Suppose one worker steadily processes 400 items/s alone without source/target contention. Four workers have an ideal ceiling of:

\[
R_{\mathrm{ideal}} = 4\times400 = 1{,}600\ \text{item/s}.
\]

For 1,200,000 items, ideal processing time is approximately:

\[
T_{\mathrm{ideal}}=\frac{1{,}200{,}000}{1{,}600}
=750\ \text{s}=12.5\ \text{minutes}.
\]

This ignores manager overhead, startup, context switching, skew, DB locks, I/O, transactions, validation, retries, and publishing. If the DB can commit at most 900 items/s under concurrent transactions, adding workers cannot sustainably exceed that ceiling.

### 6.2. `gridSize` does not determine throughput by itself

A partitioner may use `gridSize` to choose the slice count, or ignore it and read a known file list. `gridSize` is a hint for partitioning, not a mandate to produce that exact number of partitions.

For example, creating 200 partitions when the executor has 8 threads produces finer-grained work, which can improve load balancing if each slice is small enough. However, 200 partitions create extra StepExecutions, metadata writes, reader startups, and queries. Overly tiny partitions can let overhead drown out concurrency gains.

Conversely, having only two partitions with a 16-thread executor typically runs at most two independent worker StepExecutions in this model, leaving most threads idle.

## 7. Partition skew and load-balancing strategies

**Partition skew** happens when a few partitions take dramatically longer than others. Total job duration is usually governed by the slowest partition, even when other workers sit idle after finishing their slices.

Suppose eight partitions run on four threads:

| Partition | Contention-free duration | Cause |
| --- | ---: | --- |
| `range-00` through `range-06` | 2 minutes each | Few records, uniform processing |
| `range-07` | 20 minutes | Many records or records triggering slow API calls |

Whether using four or eight threads, the job is unlikely to finish in under ~**20 minutes** if `range-07` runs sequentially on one worker. You must analyze the skewed partition's data range rather than merely raising pool size.

Options:

1. Use **per-range histograms/counts** from the snapshot to build ranges with roughly equal record counts.
2. Split by files of comparable size and processing complexity.
3. Partition by stable hash key when ID distribution is uneven, while preserving per-key ordering requirements.
4. Create more smaller partitions than concurrency slots if metadata and startup overhead remain acceptable.
5. For skew caused by API calls or DB locks, optimize processors, writers, and access patterns before splitting further.

A partition's boundaries must remain **unchanged across restarts of the same JobInstance**. Changing the sharding scheme mid-way to "rescue" a failing partition can corrupt checkpoints and metadata; structural changes belong in a new JobInstance or a dedicated migration/reconciliation plan.

## 8. Thread safety and transactions with multiple partitions

Partitioning isolates reader state per worker StepExecution, yet many beans may still be shared:

| Component | Typically shared across workers? | What to verify |
| --- | --- | --- |
| `@StepScope` reader | Separate instance per StepExecution when configured right | Non-overlapping partition inputs, accurate checkpoints |
| Singleton `ItemProcessor` | May be shared | No mutable `currentItem` instance fields |
| Singleton `ItemWriter` | May be shared | Implementation safe under concurrent calls; transaction-bound resources |
| `DataSource` / HikariCP | Usually shared within the JVM | Connection count, acquire latency, pool pending |
| `JobRepository` | Shared | Metadata DB has sufficient throughput and consistent transactions |
| HTTP client/service | May be shared | Connection pool, thread safety, rate limits |
| Target table | Usually shared | Row locks, deadlocks, unique keys, partition conflicts |

### 8.1. Each worker chunk has its own transaction

In a chunk-oriented worker step, each chunk typically runs inside its own transaction. Multiple workers can hold open transactions simultaneously, so total lock contention rises with concurrency and write footprint.

Wrong example if two partitions increment the same balance:

~~~sql
-- Not idempotent; overlapping source records across partitions double-count.
UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;
~~~

If the goal is a deterministic final state keyed by ID, you can write via upsert:

~~~sql
INSERT INTO account_snapshot(account_id, final_balance, source_version)
VALUES (:account_id, :balance, :version)
ON CONFLICT (account_id) DO UPDATE
SET final_balance = EXCLUDED.final_balance,
    source_version = EXCLUDED.source_version
WHERE account_snapshot.source_version < EXCLUDED.source_version;
~~~

While upsert limits some duplicate effects, it does not automatically guarantee business correctness if partitions emit two conflicting values at the same version. For payments and side effects outside database transactions, use idempotency keys/outbox or target-system reconciliation.

### 8.2. Why do disjoint partitions still need idempotency?

A worker may commit a chunk and then crash before surrounding statuses are fully recorded. On restart, some items/chunks may be reprocessed depending on transaction/checkpoint timing. In remote partitioning, dropped connections or lost replies complicate recovery even further.

**Non-overlapping partitions** prevent two workers from intentionally claiming the same record in one split; **idempotency** protects business effects across retries, redeliveries, and restarts. Both safeguards solve different problems and both are necessary.

### 8.3. Database pool and transaction resources

With four active partitions, if each worker holds one JDBC cursor connection for reading and needs another for writing, required connections can exceed four—excluding JobRepository. Never set `maximumPoolSize` equal to thread count without measuring.

Example budget:

~~~text
DB allocates max 24 connections for batch
     4 reserved for JobRepository/manager and background load
     4 headroom for recovery/monitoring
    16 available for worker I/O

If each worker may hold up to 2 connections at once,
starting around 8 concurrent workers is a conservative ceiling,
then measure active/pending/hold time and DB waits.
~~~

This is an illustrative scenario, not a Spring Batch rule. Connections may be acquired in different phases; optimal sizing depends on transaction boundaries and empirical observation.

## 9. Restarting only the partitions that need recovery

A major advantage of Spring Batch partitioning is metadata tracked per **partition StepExecution**.

Suppose JobInstance `dailyOrders(snapshot=2026-11-25)` runs four partitions:

| Worker step name | 1st JobExecution | Restart of same JobInstance |
| --- | --- | --- |
| `orderWorkerStep:range-00` | `COMPLETED` | Skipped by default |
| `orderWorkerStep:range-01` | `COMPLETED` | Skipped by default |
| `orderWorkerStep:range-02` | `FAILED` | Selected to rerun |
| `orderWorkerStep:range-03` | `COMPLETED` | Skipped by default |

When restarting the same **JobInstance**, `SimpleStepExecutionSplitter` reads the saved partition statuses from `JobRepository`. Already-`COMPLETED` partitions normally do not rerun, while `FAILED`/`STOPPED` or incomplete partitions recover according to their state and restart policy. `gridSize` may be ignored when restoring the prior partition set.

~~~mermaid
flowchart TD
    A["Restart JobExecution of same JobInstance"] --> B["Inspect JobRepository"]
    B --> C{"Partition already COMPLETED?"}
    C -->|Yes| D["Skip rerunning partition<br/>reuse existing metadata"]
    C -->|No| E["Restore StepExecution / ExecutionContext"]
    E --> F["Worker resumes from valid checkpoint"]
    D --> G["Manager aggregates results"]
    F --> G
~~~

**Two levels to distinguish:**

- **Partition selection:** driven by partition names and prior StepExecution statuses.
- **Resuming inside a partition:** driven by `ItemReader`/`ItemStream` checkpoints and `ExecutionContext` at valid commits.

A `FAILED` partition may have committed 8,000 of 10,000 items. If the reader saved state accurately and input has not changed, restart can resume from the checkpoint rather than re-reading all 10,000 items.

### 9.1. Conditions for safe restarts

1. **Same JobInstance:** preserve identifying `JobParameters`; do not increment `run.id` to "restart."
2. **Durable metadata:** preserve `JobRepository` and `BATCH_STEP_EXECUTION` / `BATCH_STEP_EXECUTION_CONTEXT` tables.
3. **Stable names:** do not rename `orderWorkerStep` or change `range-02` to a different key before restarting.
4. **Stable input:** snapshot, files, and query ranges must not change meaning across attempts.
5. **Valid checkpoints:** `ItemStream` managed properly; context reflects committed work.
6. **Transactional/idempotent writer:** uncommitted chunks or external side effects must not duplicate business outcomes.
7. **Proper step policy:** do not enable `allowStartIfComplete(true)` on the worker if the intent is to skip completed partitions.
8. **Controlled operations:** verify old workers have actually stopped before restarting, especially in remote topologies.

You can use `JobOperator.restart(failedJobExecutionId)` on an eligible JobExecution to start a new attempt for the same JobInstance. Do not run an isolated worker step inside another JobInstance if you want to preserve manager linkage, metadata, and result aggregation.

### 9.2. `PartitionNameProvider` on restart

Some partitioners compute millions of ranges or scan large manifests before splitting. Implementing `PartitionNameProvider` lets the framework fetch **partition names** faster on restart without regenerating every context; saved contexts are reused for existing partitions.

The prerequisite is that names returned by `getPartitionNames(int gridSize)` must **match the partitioner keys** from the initial run. This is an optimization for fetching names, not permission to alter partition identities between runs.

## 10. Local partitioning vs. remote partitioning

The same manager/splitter/worker pattern can be executed with two distribution styles:

| Criterion | Local partitioning | Remote partitioning |
| --- | --- | --- |
| Where do workers run? | Multiple threads in **the same JVM** | Multiple JVMs/pods/hosts |
| PartitionHandler | Usually `TaskExecutorPartitionHandler` | Handler using messaging/transport or compatible distribution |
| Infrastructure | Local JobRepository and executor | Adds broker/network/routing/worker deployment |
| Input | Files or JDBC accessible inside the JVM | Every worker must reach the exact snapshot or shared storage |
| Failure modes | Thread exceptions / process crash | Beyond worker errors: broker/network/timeout/reply failures |
| Concurrency | Bounded by one JVM and downstream | Can scale across worker pods, still bounded by downstream |
| Restart | StepExecution metadata per partition | Same principle, plus consistent worker/response state handling |

**Remote partitioning is not remote chunking.** In remote partitioning, the manager distributes **StepExecution/partition definitions** so each worker **independently reads, processes, and writes** its own slice. In remote chunking, the manager **reads and produces chunk requests**, and workers receive chunks to process and write via request/reply middleware.

~~~text
Remote partitioning:
Manager -> distributes {workerStep:range-02, minId, maxId}
Worker  -> independently reads/processes/writes range-02

Remote chunking:
Manager -> reads and sends chunks of items
Worker  -> processes/writes chunks and sends replies
~~~

Remote partitioning fits when input can be split so workers read autonomously. Remote chunking fits when a centralized reader is fast enough while processors/writers need horizontal scaling. Both must account for networking, brokers, idempotency, and job operations.

## 11. Comparing Partitioning Step with other concurrency models

| Model | Unit of parallelism | State scope | When to choose |
| --- | --- | --- | --- |
| Sequential chunk step | Sequential chunks | Single StepExecution | Baseline, hard-to-split stateful input, SLA already met |
| Multi-threaded step | Multiple chunks in one step | Usually shared StepExecution; must handle shared reader/checkpoint | Independent chunks and thread-safe components |
| **Partitioning Step** | Multiple worker StepExecutions across shards | Each partition has its own ExecutionContext | Splittable input, per-shard checkpoint/restart control desired |
| Parallel steps | Multiple independent steps/flows | Per-step StepExecution | Pipeline has distinct independent business branches |
| Remote chunking | Chunk requests over middleware | Reader on manager, process/write on workers | Processor/writer need scale-out; reader is not the bottleneck |

The right choice depends on the data and real bottlenecks. If a source table only suffers from one slow query, splitting by ID can increase parallelism; yet if the database already saturates CPU or I/O, adding partitions only worsens contention. If multiple rows update the same account and need global order, design key-based routing or serialization before partitioning.

## 12. Benchmarking partitioning against SLA and bottlenecks

A sound measurement plan uses representative data with realistic record counts, value distributions, and concurrent background load. Suppose there are 12 million items with a 40-minute processing deadline:

\[
R_{\text{required}} =
\frac{12{,}000{,}000}{40\times60} = 5{,}000\ \text{item/s}.
\]

If a single-worker baseline reaches 900 items/s with low contention, test around six workers for an ideal capacity of 5,400 items/s. However, **you cannot conclude six workers will certainly meet the SLA**: aggregate throughput can drop when contending on the DB pool, APIs, or hot rows.

### 12.1. Illustrative test matrix

| Partition count | Concurrent workers | *Hypothetical* measured commit throughput | p95 worker chunk latency | Observation |
| ---: | ---: | ---: | ---: | --- |
| 1 | 1 | 900 item/s | 600 ms | Baseline |
| 12 | 2 | 1,720 item/s | 650 ms | Near-linear scaling |
| 12 | 4 | 3,150 item/s | 720 ms | Still gaining |
| 12 | 6 | 4,850 item/s | 850 ms | Near target, needs more headroom |
| 12 | 8 | 5,050 item/s | 1,600 ms | DB/lock saturation signs |
| 24 | 12 | 4,780 item/s | 2,900 ms | Contention rises, throughput drops |

These **hypothetical numbers** only illustrate a scaling curve; they are not Spring Batch benchmarks. To sustain 5,000 items/s with recovery headroom, you may need DB tuning, lower per-item latency, or revised resource allocation rather than settling on 8 workers with razor-thin headroom.

### 12.2. Essential metric suite

- **Batch/partition:** `JobExecutionId`, `StepExecutionId`, partition name, `readCount`, `writeCount`, `commitCount`, `rollbackCount`, skips/retries, and duration.
- **Skew:** per-partition duration, item count, p50/p95/p99 duration, and slowest finishing partition.
- **Executor:** active threads, queue depth, rejected tasks, task wait time.
- **DB/transactions:** Hikari active/pending/acquire latency, DB connection usage, lock waits/deadlocks, slow queries, transaction duration, IOPS.
- **JVM:** CPU quota/usage, heap, GC pauses, thread count, peak memory.
- **Remote (if applicable):** broker backlog, delivery/retry counts, worker liveness, request/response correlation.
- **Data correctness:** unique ID count, zero missing/duplicated ranges, post-restart checksum/reconciliation.

When one worker lags, total job runtime can be dominated by the last partition. Watch **max partition duration**, not just average worker duration. When tuning `gridSize` and concurrency, vary one parameter at a time to separate partitioning overhead from worker limits.

## 13. Partitioning Step test scenarios

Start with a snapshot of 120,000 unique `order_id`s split into 12 partitions; tag logs with `partitionKey`, `StepExecutionId`, and job ID.

| Scenario | Execution | Expected result |
| --- | --- | --- |
| Coverage | Run with 12 non-overlapping ranges | Every snapshot ID is processed by exactly one range |
| Range boundaries | Place rows at ID `100000` and `100001` | Both records land in adjacent partitions properly |
| Empty partition | One range has zero records | Worker completes cleanly empty without dropping other records |
| Varying concurrency | Same 12 partitions, test executor 1/2/4/8 | Final output is identical; throughput measured |
| Skew | One range has slow-to-process items | Long-tail measured; partition bottleneck identified |
| Writer conflict | Multiple partitions write to one table | No prolonged deadlocks; unique keys and transactions hold |
| Single-partition failure | Intentionally throw exception in `range-03` | Manager/job reflects error; remaining partitions have distinct states |
| Restart failed partition | Fix root cause, restart same JobInstance | By default, only incomplete partitions rerun |
| Crash after commit | Kill worker/process mid-run between chunks | Checkpoints and writer preserve results without gaps or duplicates |
| Input mutation | Modify snapshot after job fails | Violation detected; old checkpoint is not silently applied to new data |
| DB pool exhaustion | Shrink pool or over-provision workers | Metrics/alerts fire; proper backpressure/recovery |
| Remote worker silent loss | Drop replies or kill pod (if remote) | Reconcile and recover; never assume data was not written |

Post-run data must satisfy defined invariants:

~~~text
Count(DISTINCT output.order_id) == Count(expected source order_id)
Every expected source order_id has exactly one final business result
No order_id outside approved snapshot/ranges is processed
Aggregate totals match independently calculated reference
Restarted run produces same final business result as a clean run
~~~

When testing, use a durable `JobRepository`, a real target database in the test environment, and simulate crashes across multiple commit points. A unit test merely comparing `Partitioner.partition(...)` output against a map **is not sufficient** to prove restart and transaction safety.

### 13.1. Separating logic tests from integration tests

- **Partitioner unit tests:** prove unique names, full coverage, non-overlapping boundaries, and stability on fixed input; explicitly test half-open/closed boundary edges.
- **Worker integration tests:** reader receives correct `StepExecutionContext`, writer commits/rolls back properly, and checkpoints resume cleanly.
- **Manager end-to-end tests:** creates multiple StepExecutions, aggregates status properly, and restarts only failed slices.
- **Load tests:** run with representative volume and partition skew; inspect DB IOPS, connection pool, p95/p99, and deadlines.

These tests matter because they verify **contracts between components**, rather than repeating implementation details.

## 14. Common misconceptions

| Claim | Correction |
| --- | --- |
| "`gridSize=12` means 12 active threads." | `gridSize` is a partitioning hint; concurrency depends on `PartitionHandler`/executor and actual partition count. |
| "Each partition is a separate JobInstance." | Partitions are **worker StepExecutions** within one job orchestration, not independent JobInstances. |
| "Partitions are parallel chunks of one StepExecution." | That describes a multi-threaded step; partitioning gives each shard its own StepExecution. |
| "`@StepScope` creates a separate reader for every item." | It scopes to the partition's StepExecution, not per item. |
| "Splitting IDs evenly splits the work evenly." | Data density and processing cost may be unevenly distributed. |
| "Non-overlapping ranges mean the writer doesn't need idempotency." | Retries, crashes, and restarts can still reprocess chunks. |
| "Adding partitions always shortens job duration." | Metadata/reader startup, DB locks, I/O, and skew can cap throughput. |
| "Restarting a job means rerunning all partitions." | With stable names/metadata, `COMPLETED` partitions are normally skipped by default. |
| "You can rename partition keys after a failure with no impact." | Keys tie to StepExecution/ExecutionContext; renaming breaks restart matching. |
| "Remote partitioning and remote chunking are the same." | One ships partition ranges for workers to read; the other reads on the manager and ships item chunks. |

## 15. Checklist for adopting Partitioning Step

- [ ] Defined SLA, peak volume, and required commit throughput.
- [ ] Method to split input into **complete and non-overlapping** partitions.
- [ ] Partition names, data boundaries, and snapshots stay stable across restarts.
- [ ] Reader consumes `stepExecutionContext` properly and isolates state per `StepExecution`.
- [ ] Singleton processors, writers, and services verified for thread safety.
- [ ] Writer implements transactions, idempotency, and business versioning rules.
- [ ] Durable `JobRepository` preserves partition and chunk checkpoint history.
- [ ] `gridSize`, worker concurrency, and chunk size measured as **three separate variables**.
- [ ] Total JDBC/HTTP connections and DB capacity budgeted across all pods and steps.
- [ ] Monitoring skew, longest partition, pool pending, lock waits, and retry rates.
- [ ] Tested per-partition crash/restart with zero missing or duplicated results.
- [ ] Move to remote only when one JVM is insufficient and recovery infrastructure is planned.
- [ ] Runbook ready for handling failed partitions and reconciling data before restarting.

## 16. Self-check questions

1. How does a Partitioning Step differ from a multi-threaded step in storing `StepExecution` and `ExecutionContext`?
2. With 12 partitions, a 4-thread executor, and chunk size 500, how many worker partitions can run concurrently in the local illustrative setup?
3. Why must `range-00` and `range-01` never both include ID `100000`?
4. When source data continuously receives new records, what risk arises from recomputing `MAX(id)` on every restart?
5. Will the same `@StepScope` reader bean be shared as one cursor between two different partition StepExecutions?
6. When one partition is `FAILED` while three are `COMPLETED`, what normally reruns on restarting the same JobInstance, and under what conditions are the other three skipped?
7. Why might `gridSize=32` with 8 worker threads outperform `gridSize=8` under skewed workloads? What is the risk of too many partitions?
8. How do remote partitioning and remote chunking differ in where item reading takes place?
9. Six workers upsert into one DB table via a shared writer. When throughput stalls and DB lock waits rise, what should you investigate before adding workers?
10. Which invariants prove that parallel execution and restart match a clean run?

**Answer hints:** (1) Partitioning gives each shard its own StepExecution and context; a multi-threaded step usually shares one StepExecution. (2) Up to roughly four concurrent worker steps—not 12 or 2,000 concurrent chunks. (3) Overlap reads/writes the boundary record twice. (4) Unstable range/checkpoint boundaries and potentially missed records. (5) No; with scope functioning properly, each StepExecution gets its own reader bean. (6) Only incomplete partitions, provided names/metadata stay intact and re-running completed steps is disabled. (7) Smaller shards balance load better, at the cost of metadata/reader overhead. (8) Workers read in remote partitioning; the manager reads in remote chunking. (9) Row locks, indexes, transactions, and DB pool budgets. (10) Coverage, unique keys, checksums/totals, and idempotent output after restart.

## References

- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): overview of partitioning, manager/worker roles, `Partitioner`, `PartitionHandler`, and scaling models.
- [Spring Batch 5.2 Reference — Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html#partitioning): creating partitions and local `TaskExecutorPartitionHandler`.
- [Spring Batch API — `Partitioner`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/Partitioner.html): contract returning `Map<String, ExecutionContext>`.
- [Spring Batch API — `SimpleStepExecutionSplitter`](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/core/partition/support/SimpleStepExecutionSplitter.html): splitting and restoring partitions using `JobRepository`.
- [Spring Batch Reference — Step Scope](https://docs.spring.io/spring-batch/reference/step/late-binding.html): late binding and `StepExecutionContext`.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and restarts.

**Bottom line:** A Partitioning Step scales a data-processing step by creating **multiple worker StepExecutions with isolated data slices and checkpoints**. Correctness hinges on complete/non-overlapping splits, stable partition names and snapshots, transactional/idempotent writes, and scaling concurrency only when downstream still has capacity. This lets you scale heavy workloads, observe individual shards, and recover incomplete partitions without reprocessing data that already succeeded.

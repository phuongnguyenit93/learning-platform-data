# Local chunking in a single JVM with Spring Batch

A job that reads a CSV file, cleans data, and writes millions of records into PostgreSQL can be deployed as **a single Spring Batch application running on one JVM**. All reading, processing, writing, and chunk control happen within the same process; only the data systems the application accesses (files, databases, APIs) are external resources. This is the **local chunking** pattern commonly encountered when starting to build batch pipelines.

Local chunking can operate very reliably when using the right transaction boundaries, chunk sizes, and restart mechanisms. As data grows, you can add concurrency inside the JVM using a multi-threaded step, parallel steps, or local partitioning. However, switching to concurrent execution does not eliminate I/O limits, CPU bounds, or state-safety concerns.

This lesson belongs to the **Concurrency Models** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module focuses on scaling Spring Batch for large workloads through multi-threaded steps, parallel steps, partitioning, and distributed processing, while teaching how to measure bottlenecks, ensure thread safety, handle retries/restarts, and select architectures according to real resource constraints. The focus here is understanding **local chunking in one JVM** and the limits this model can handle before increasing system complexity.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the lifecycle of a chunk-oriented step running locally inside one JVM.
2. Distinguish sequential local chunking, multi-threaded steps, and local partitioning.
3. Understand commit/rollback boundaries, checkpoints, and the role of `JobRepository`.
4. Write a clean Spring Batch 5.x configuration with `ItemReader`, `ItemProcessor`, `ItemWriter`, `Job`, and `Step`.
5. Choose `chunk size`, batch writing strategies, and database resources based on measurements.
6. Evaluate thread safety and restartability before increasing thread counts.
7. Determine when local chunking suffices for the SLA and when to scale out to other models.

## 2. What is local chunking?

Here, **local** describes *where the Spring Batch components run*: the reader, processor, writer, and step logic run inside the same JVM process. **Chunking** is the approach of breaking a stream of records into small batches to process and commit group by group, rather than waiting until the entire dataset finishes before committing.

Local chunking describes a **deployment architecture**, not a separate `Step` type or standalone API called `LocalChunkingStep`. Spring Batch uses **chunk-oriented processing** and builders such as `StepBuilder`. Normally a chunk-oriented step executes sequentially on a single thread when no executor or concurrency mode is supplied.

Example of a job importing 1,000,000 records with `chunk size = 500`:

- The reader reads items one by one.
- The processor transforms or filters items according to rules.
- The writer receives a batch of processed items.
- The chunk's transaction commits; the corresponding checkpoint is updated per the framework mechanism.
- The loop continues until EOF.

In the ideal case with no errors or skips, the application processes around `1,000,000 / 500 = 2,000` data chunks. Actual transaction counts, listener invocations, and `commitCount` may differ from the number of data chunks due to loop termination, retries, skips, or transaction management semantics. Do not treat this division as an absolute guarantee of commit count.

### 2.1. Processing flow

~~~mermaid
flowchart TD
    I["JobLauncher / Scheduler"] --> J["Job: importOrdersJob"]
    J --> S["Step: importOrdersStep"]
    S --> R["ItemReader.read()"]
    R --> P["ItemProcessor.process(item)"]
    P --> C{"Reached commit interval<br/>or out of data?"}
    C -->|Not yet| R
    C -->|Yes| W["ItemWriter.write(chunk)"]
    W --> T{"Transaction succeeded?"}
    T -->|Yes| K["Commit + checkpoint per config"]
    K --> N{"More data?"}
    N -->|Yes| R
    N -->|No| Z["Step COMPLETED"]
    T -->|Error| F["Rollback / retry / skip / fail"]
    F --> S2["JobRepository persists state"]
    Z --> S2
~~~

This diagram is conceptual: inside a chunk transaction, the details of read/process/write behavior, retry/skip attempts, listener invocations, and when `ExecutionContext` is saved depend on the reader, writer, and fault-tolerance policy. Do not treat the diagram as the exact callback sequence for every Spring Batch case.

Core components:

| Component | Responsibility | Things to note |
| --- | --- | --- |
| `Job` | Groups steps and defines the workflow | `JobInstance` distinguishes each run via identifying parameters |
| `Step` | Defines a unit of work | Each step run creates a `StepExecution` |
| `ItemReader<I>` | Returns source items one by one; returns `null` at end of data | Readers with cursors/state need checkpoints for restart |
| `ItemProcessor<I,O>` | Transforms or filters items; returns `null` to filter | Filtering an item differs from skipping due to error |
| `ItemWriter<O>` | Writes the batch of processed items in a chunk | Must guarantee transactionality and safe reprocessing |
| `PlatformTransactionManager` | Controls commit/rollback | Must understand exactly which resources participate in the transaction |
| `JobRepository` | Stores job/step metadata and execution context | Must be durable if the job requires restart after a crash |
| `ItemStream` / `ExecutionContext` | Opens, updates, and restores read/write state | Do not store arbitrary state inconsistent with commits |

**Local does not mean all data lives in RAM.** You can read files on shared storage, query databases over JDBC, or call HTTP APIs; only the Spring Batch processing runtime lives in a single JVM.

## 3. Sequential local chunking as an easy-to-control baseline

In the basic sequential setup, one chunk completes before the next chunk begins. Advantages:

- Transaction boundaries are easy to trace.
- Cursor-based and checkpointed readers are usually simpler with a single thread.
- Read order and chunk completion order are more predictable, though business ordering still needs explicit constraints.
- No broker, request/reply mechanism, remote worker deployment, or distributed partition coordination is needed.
- You can measure a baseline before optimizing one variable at a time such as fetch size, chunk size, or batch write strategy.

Limitations:

- A single thread processing chunks may leave CPU idle while waiting on JDBC/network I/O.
- Does not utilize all CPU cores when the processor is compute-heavy and the workload is highly independent.
- A single sequential step may lack sufficient throughput to meet a deadline.
- A single JVM remains constrained by the host/container's heap, CPU quota, file descriptors, connection limits, and I/O.

Suppose each 200-item chunk takes 100 ms of CPU and 400 ms of blocking I/O:

\[
T_{\text{chunk}} \approx 0.1 + 0.4 = 0.5\text{ s}
\]

One thread's ideal maximum is roughly:

\[
\frac{200\text{ items}}{0.5\text{ s}}
= 400\text{ items/s}
\]

This is a hypothetical estimate. Startup overhead, serialization, commit logs, retries, GC, and varying item sizes can make actual measurements differ significantly. Measure **successfully committed** throughput, not `read()` call rate.

## 4. One JVM does not mean one thread

Three implementation styles are often confused:

| Model | Unit of concurrency | StepExecution/ExecutionContext | Characteristics |
| --- | --- | --- | --- |
| **Sequential local chunking** | Chunks of one step run one after another | One StepExecution per step run | Easiest to test and restart when the reader is stateful |
| **Multi-threaded step in JVM** | Multiple chunks of the same step dispatched via `TaskExecutor` | Chunks typically share **one StepExecution** | Can boost throughput, but reader/state/thread safety and commit order become complex |
| **Local partitioning in JVM** | Multiple partitions of the same worker step run in parallel | **Each partition has its own StepExecution and ExecutionContext** | Easy to isolate input/readers by file or stable ID range |

All three can run **inside a single JVM** without a broker. Only the second and third models run multiple pieces of work concurrently; partitioning gives each shard its own identity and checkpoint.

~~~mermaid
flowchart TB
    subgraph SEQ["Sequential chunk-oriented step"]
        A1["chunk 1"] --> A2["chunk 2"] --> A3["chunk 3"]
    end
    subgraph MT["Multi-threaded step: one StepExecution"]
        B0["TaskExecutor"] --> B1["chunk 1"]
        B0 --> B2["chunk 2"]
        B0 --> B3["chunk 3"]
    end
    subgraph PART["Local partitioning: multiple StepExecutions"]
        C0["Manager Step"] --> C1["partition A<br/>workerStep:A"]
        C0 --> C2["partition B<br/>workerStep:B"]
        C0 --> C3["partition C<br/>workerStep:C"]
    end
~~~

What distinguishes **local chunking** from **remote chunking** is that in remote chunking, the manager reads/splits chunks and sends requests over middleware for workers in other JVMs to process/write and reply. Local partitioning, meanwhile, can use multiple threads to run separate worker StepExecutions locally. The term "local chunking" is sometimes used informally to refer to chunk processing within one JVM; when documentation or design reviews require precision, specify whether you mean **sequential chunk-oriented step**, **multi-threaded step**, or **local partitioning**.

## 5. Spring Batch 5.x example: CSV → processor → PostgreSQL

Build a job importing transactions from a CSV file. Each row has `order_id` and `amount`. The processor adds a 5% service fee; the writer upserts into PostgreSQL. All reader/processor/writer execution happens inside **one JVM**, and the step runs sequentially when no `TaskExecutor` is configured.

This configuration example targets **Spring Batch 5.2.x with Spring Boot 3.x and Java 17+**; you must configure `DataSource`, `JobRepository`, `PlatformTransactionManager`, and actual file paths. Java records are used to keep the illustration concise; if using Spring Batch 6.x, verify the API against that exact version.

### 5.1. Data and target table

~~~text
order_id,amount
101,120.00
102,500.00
103,75.50
~~~

~~~sql
-- PostgreSQL, illustrative schema
CREATE TABLE order_amount (
    order_id BIGINT PRIMARY KEY,
    final_amount NUMERIC(18, 2) NOT NULL,
    imported_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

`order_id` is the unique business key. The table can use upsert so that a retried or restarted chunk does not create duplicate rows. Production rules must also define how to handle the same order ID arriving with different data versions.

### 5.2. Job and step configuration

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

import javax.sql.DataSource;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.file.FlatFileItemReader;
import org.springframework.batch.item.file.builder.FlatFileItemReaderBuilder;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.io.FileSystemResource;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
public class LocalOrderBatchConfig {

    public record OrderRow(long orderId, BigDecimal amount) {}
    public record OrderAmount(long orderId, BigDecimal finalAmount) {}

    @Bean
    @StepScope
    public FlatFileItemReader<OrderRow> orderReader(
            @Value("#{jobParameters['inputFile']}") String inputFile) {

        return new FlatFileItemReaderBuilder<OrderRow>()
                .name("orderReader")
                .resource(new FileSystemResource(inputFile))
                .linesToSkip(1)
                .saveState(true)
                .delimited()
                .names("order_id", "amount")
                .fieldSetMapper(fieldSet -> new OrderRow(
                        fieldSet.readLong("order_id"),
                        fieldSet.readBigDecimal("amount")))
                .build();
    }

    @Bean
    public ItemProcessor<OrderRow, OrderAmount> feeProcessor() {
        BigDecimal multiplier = new BigDecimal("1.05");
        return row -> new OrderAmount(
                row.orderId(),
                row.amount().multiply(multiplier)
                        .setScale(2, RoundingMode.HALF_UP));
    }

    @Bean
    public JdbcBatchItemWriter<OrderAmount> orderWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<OrderAmount>()
                .dataSource(dataSource)
                .sql("""
                        INSERT INTO order_amount(order_id, final_amount)
                        VALUES (:orderId, :finalAmount)
                        ON CONFLICT (order_id)
                        DO UPDATE SET final_amount = EXCLUDED.final_amount
                        """)
                .itemSqlParameterSourceProvider(row ->
                        new MapSqlParameterSource()
                                .addValue("orderId", row.orderId())
                                .addValue("finalAmount", row.finalAmount()))
                .build();
    }

    @Bean
    public Step importOrdersStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            FlatFileItemReader<OrderRow> orderReader,
            ItemProcessor<OrderRow, OrderAmount> feeProcessor,
            JdbcBatchItemWriter<OrderAmount> orderWriter) {

        return new StepBuilder("importOrdersStep", jobRepository)
                .<OrderRow, OrderAmount>chunk(500, transactionManager)
                .reader(orderReader)
                .processor(feeProcessor)
                .writer(orderWriter)
                .build(); // No TaskExecutor attached: sequential baseline
    }

    @Bean
    public Job importOrdersJob(
            JobRepository jobRepository, Step importOrdersStep) {

        return new JobBuilder("importOrdersJob", jobRepository)
                .start(importOrdersStep)
                .build();
    }
}
~~~

`JobRepository`, `DataSource`, and `PlatformTransactionManager` beans are supplied by the corresponding Spring Boot/Spring Batch configuration. The application must ensure the writer uses a transaction manager aligned with the target datasource itself. The snippet alone does not include the Spring Boot entry point, dependencies, metadata schema, or scheduling mechanism.

**Important details of the example:**

- `chunk(500, transactionManager)` configures roughly 500 input items per normal commit. When items are filtered or skipped, fewer items may be written than read.
- `ItemReader.read()` returns one `OrderRow` at a time; `FlatFileItemReader` implements `ItemStream`, so it saves position when `saveState(true)` is set and its lifecycle is managed by the framework.
- `@StepScope` late-binds `inputFile` from job parameters when the step executes; this creates one reader instance per StepExecution, not one reader per record.
- The processor here holds no mutable state across items; multiplication uses `BigDecimal` to avoid binary floating-point rounding errors.
- `JdbcBatchItemWriter` writes a chunk via JDBC batching inside the transaction.
- `ON CONFLICT ... DO UPDATE` is **PostgreSQL syntax** and does not apply verbatim to every database engine.
- Because `taskExecutor(...)` is not attached, this step uses **sequential chunk-oriented processing**; it does not automatically use multiple threads just because the machine has multiple CPU cores.

### 5.3. JobParameters and input immutability

For example, on launch, pass an identifying job parameter `inputFile` pointing to the batch cycle's file; in practice, also include a stable `businessDate` or `snapshotId`. To restart properly:

1. Reuse the **same JobInstance** (same job name and identifying parameters).
2. Ensure the input file preserves the same contents, line order, and access permissions.
3. Do not increment an identifying `run.id` to "restart," as that creates a different JobInstance.
4. Keep `JobRepository` and `ExecutionContext` intact so the reader can restore its checkpoint.

If the source file is appended to, replaced, or reordered after the job fails, the offset stored in `ExecutionContext` may no longer point to the right record. For high volume and recovery needs, read from an **immutable snapshot with a checksum/manifest**.

## 6. Transactions: why process in chunks?

Writing every single item in its own transaction creates high commit/log/round-trip overhead. Committing only once at the end of a 1-million-item job creates an extremely long-running transaction, holds locks, inflates memory, and forces a full rollback on failure. Chunking balances these two extremes.

Suppose `chunk size = 500`:

~~~text
BEGIN transaction (chunk #12)
    read/process items 5501..6000
    writer.write(500 processed items)
    update execution context / metadata per step mechanism
COMMIT transaction

BEGIN transaction (chunk #13)
    read/process items 6001..6500
    writer.write(...)
COMMIT transaction
~~~

Each chunk is the typical commit/rollback boundary. **Note:** not all resources participate in the same transaction; file cursors, JDBC writes, JMS publishes, and HTTP calls have different coordination levels. Calling an external API from a writer inside a DB transaction does not automatically roll back side effects on that API.

### 6.1. When an error occurs mid-chunk

| Failure point | Basic consequence | Condition for proper recovery |
| --- | --- | --- |
| Reader fails to read an invalid line | Chunk may roll back or transition to skip per policy | Explicit policy defining which data errors are skippable |
| Processor encounters a transient error | May retry if configured as a fault-tolerant step | Bounded retries; safe reprocessing |
| JDBC writer fails before commit | Changes inside the DB transaction roll back | Writer and transaction manager must coordinate properly |
| Process crashes after earlier chunks committed | Earlier chunks stay durable; active chunk is uncommitted | `ExecutionContext`/JobRepository restores the checkpoint |
| DB commit succeeds but external service times out/fails | Cross-system state may diverge | Outbox, idempotency keys, and reconciliation |
| Checkpoint metadata lost or inconsistent | Reader may replay or skip records | Protect JobRepository and use proper transactions |

Do not assume "local means exactly-once." With JDBC inside a properly managed transaction, strong consistency is achievable within that database; for external APIs, you need deduplication and dedicated reconciliation mechanisms.

### 6.2. Bounded retry example

Spring Batch provides fault-tolerant chunk processing:

~~~java
// Excerpt of StepBuilder configuration for an appropriate business scenario.
return new StepBuilder("importOrdersStep", jobRepository)
        .<OrderRow, OrderAmount>chunk(500, transactionManager)
        .reader(orderReader)
        .processor(feeProcessor)
        .writer(orderWriter)
        .faultTolerant()
        .retry(org.springframework.dao.TransientDataAccessException.class)
        .retryLimit(3)
        .build();
~~~

`retryLimit(3)` defines the attempt limit under Spring Batch's contract (including the initial attempt in the framework's counting rules); it does **not** always mean three extra attempts after the first. You should not retry every `Exception`: format-parsing errors, invalid unique keys, or deterministic business failures usually need separate handling. If retries overload the DB, combine them with backoff and throughput limits as needed.

This article uses retry as an illustration; real skip/retry policies must be defined by business requirements with alerting and tracking of skipped items.

## 7. Checkpoints and restarts inside one JVM

Spring Batch stores metadata to recover a JobInstance via `JobRepository`. A restart creates a **new JobExecution** for the same JobInstance; steps already `COMPLETED` are normally skipped, while incomplete steps rerun according to restart policies.

~~~mermaid
flowchart TD
    JI["JobInstance: importOrdersJob<br/>snapshot=2026-11-25"] --> E1["JobExecution #101 FAILED"]
    E1 --> S1["importOrdersStep<br/>committed multiple chunks"]
    S1 --> M[("JobRepository<br/>StepExecution + ExecutionContext")]
    JI --> E2["JobExecution #102<br/>restart"]
    M --> E2
    E2 --> S2["Reader restores position<br/>from saved checkpoint"]
    S2 --> OUT["Continue writing remaining items"]
~~~

For example, a step reads 100,000 records, commits through row 70,000, and crashes before committing the next chunk. If `FlatFileItemReader` saved its checkpoint properly, the input is immutable, and metadata was not lost, a restart can resume from the saved position. The uncommitted chunk will typically be re-read and reprocessed.

Conditions for safe restarts include:

- `JobRepository` is durable and is not wiped between runs.
- Input data does not change and JobParameters are not altered into a new JobInstance.
- Reader/writer honor `ItemStream` and checkpoint contracts properly.
- Transaction manager controls all write effects that need to roll back.
- Non-rollbackable side effects have idempotency or reconciliation mechanisms.
- `preventRestart()` is not enabled if business rules require recovering old JobInstances.
- Once a JobInstance is `COMPLETED`, Spring Batch normally refuses to "restart" it by creating a new JobExecution for the same instance; a separate reprocessing workflow is needed to rerun it.

**Do not set `allowStartIfComplete(true)` just to "keep the step active."** That setting lets an already-succeeded step rerun during certain restart scenarios, which can be unintended and cause duplicate side effects if the writer is not idempotent.

### 7.1. Local does not mean crash-proof

A JVM can be killed mid-transaction by OOM, node restarts, or deployments. `JobRepository` must reside on durable storage, and input and output files must remain accessible. If an in-memory database is used for metadata and the JVM dies, the job can lose the history needed to restart. For production, use a durable repository with backup/retention and real process-kill testing.

## 8. Choosing chunk size based on I/O and transactions

`Chunk size` (or commit interval) affects commit frequency, buffered record volume, and transaction hold time. It is **not** the worker thread count or input file size.

| Chunk size | Potential advantages | Risks to measure |
| --- | --- | --- |
| 1–10 | Small rollback scope, short transactions | Too many commits/round-trips |
| 100–500 | Often a reasonable starting point for many workloads | Depends on item size and writer speed |
| 1,000–5,000 | Lower commit overhead, larger JDBC batches | Longer locks, higher memory, larger rollback scope |
| Very large | Few transactions | Heap exhaustion, huge transaction logs, difficult recovery, and contention |

These ranges are **exploratory suggestions**, not Spring Batch defaults or universally optimal values. For items containing multi-MB images or JSON payloads, a chunk size of 500 may consume unacceptable memory. For rows of a few dozen bytes with a DB tuned for batch inserts, chunk size 500 might be small.

### 8.1. Estimating memory for a single chunk

If each processed item averages 10 KB and a chunk holds 500 items:

\[
500 \times 10\text{ KB} \approx 5\text{ MB}
\]

This is payload size alone, **excluding** object overhead, reader buffers, JDBC drivers, network buffers, Java collections, intermediate copies, and transaction state. If you later run 8 chunks concurrently, in-flight data volume grows substantially. Never use a 5 MB payload calculation to conclude that a 5 MB heap is enough.

### 8.2. Understanding commit counts

Suppose 2.4 million items are written with chunk size 500 and no filtering/skipping; the number of data chunks is roughly:

\[
2{,}400{,}000/500 = 4{,}800
\]

Each chunk incurs commit overhead. If a commit adds 15 ms beyond item processing, ideal commit overhead alone is roughly 72 seconds. Raising chunk size to 1,000 cuts data chunks to 2,400, but only pays off if the DB does not choke on locks, transaction logs, or RAM.

## 9. When to add threads inside the same JVM?

When a baseline shows one thread misses the SLA **and** resources still have headroom, you can consider a multi-threaded step:

~~~java
import org.springframework.core.task.TaskExecutor;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Bean
public TaskExecutor chunkExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(4);
    executor.setQueueCapacity(8);
    executor.setThreadNamePrefix("chunk-local-");
    executor.initialize();
    return executor;
}

// In StepBuilder:
// .taskExecutor(chunkExecutor)
~~~

This is a reference executor snippet; **do not add it directly to `importOrdersStep` in section 5 unless the reader is proven thread-safe and restartable under concurrency**. `FlatFileItemReader` is a stateful/cursor-based reader and is not inherently safe when multiple threads call the same instance.

Technical caveats:

- In a multi-threaded step, multiple worker threads can share **one StepExecution**. `@StepScope` is scoped per StepExecution and **does not** automatically create a separate reader per chunk thread.
- A reader synchronizing `read()` can prevent data races, yet does not by itself prove checkpoint safety when chunks commit out of order.
- `ThreadPoolTaskExecutor` has `maxPoolSize` and `queueCapacity`, yet actual concurrency may still be capped by repeat operations, reader locks, JDBC connections, or APIs.
- `throttleLimit` was deprecated in Spring Batch 5.x; for complex throttling needs, consult `StepBuilder.stepOperations(...)` and the API of your active version.
- When reader state or chunk restart isolation is needed, local partitioning with separate StepExecutions is usually easier to reason about.

There is no requirement to make every job concurrent. If runtime is 20 minutes inside a 4-hour window and the job restarts safely, **keeping the model simple** is usually better for operational cost.

## 10. Local partitioning: scaling inside the JVM with isolated checkpoints

If data can be split by file, key, or ID range, local partitioning can assign a dedicated reader to each partition:

~~~text
Manager Step
  ├─ workerStep:file-A -> File A, reader instance A, ExecutionContext A
  ├─ workerStep:file-B -> File B, reader instance B, ExecutionContext B
  └─ workerStep:file-C -> File C, reader instance C, ExecutionContext C
                      [TaskExecutor runs partitions in parallel]
~~~

Advantages:

- Partitions isolate data sources and checkpoints.
- Only failed partitions need to restart when partition names and metadata remain stable.
- Easy to bound data ranges and avoid multiple threads sharing one cursor.
- Uses extra CPU cores and overlaps I/O within a single JVM.

Limitations:

- You must design a partitioner with **restart-stable** names and data ranges.
- Partitions can be skewed (one shard holding 90% of the data).
- All workers still share the JVM/host's RAM, JDBC pool, and CPU.
- Running multiple partitions does not solve writer/database bottlenecks by itself.

If the goal is "run the same chunk step faster without breaking reader state," switching to partitioning is a well-grounded option **when the data can be split into independent domains**. Without safe data boundaries, partitioning is no silver bullet either.

## 11. Measure bottlenecks before scaling

Using the sequential model, identify where time is spent:

| Component | Measurement signal | Optimization direction |
| --- | --- | --- |
| Reader | Slow `read()`, slow queries, heavy disk reads | Indexes, fetch/page size, snapshots, streaming readers, fewer round-trips |
| Processor | CPU near core saturation, heavy GC | Optimize algorithms, reduce object allocation, controlled caching |
| Writer | Slow JDBC batch/commit, lock waits | Batch SQL, indexes, transaction size, separate write keys |
| Connection pool | Active/pending/acquire latency | Shorten connection hold time; balance Hikari max against DB budget |
| HTTP/external I/O | Rising p95/p99, 429/503, retries | Cap in-flight calls, rate limiting, backoff, valid caching |
| JVM/OS | CPU quota, heap, GC, disk IOPS | Provision the bottlenecked resource instead of just adding threads |
| JobRepository | Slow metadata/transactions | Check database, connections, and retention; avoid overly heavy metrics/logs |

### 11.1. Comparing committed throughput against SLA

Suppose **2,400,000 items** must complete within **40 minutes**:

\[
R_{\text{required}}=
\frac{2{,}400{,}000}{40\times60}
=1{,}000\text{ items/s}
\]

If the local chunking baseline achieves 700 items/s, estimated item-processing time is:

\[
T_{\text{baseline}}\approx
\frac{2{,}400{,}000}{700}
\approx 3{,}429\text{ s} \approx57.1\text{ minutes}
\]

This excludes setup, validation, publishing, and recovery time. You need to optimize/scale effective capacity or renegotiate the window. Adding 4 threads might reach 1,000 items/s if downstream has headroom, but you cannot assert that before benchmarking.

**A benchmark must measure accurate, durable output**, not just an increased `readCount`. With retries/skips, items read do not necessarily equal valid records written.

### 11.2. Benchmark one variable at a time

1. Run sequentially with `chunk=100` on a fixed snapshot; record throughput, latency, CPU, DB metrics, and output checksums.
2. Run sequentially with `chunk=500`, then `1,000`; compare commit overhead, heap, and lock duration.
3. If SLA is still missed, identify whether the bottleneck is reader, processor, or writer.
4. When data is independent and implementations are safe, test a `TaskExecutor` with 2/4/8 threads or corresponding partitioning.
5. When increasing concurrency, verify total JDBC/HTTP connections across all steps, pods, and online workloads.
6. Run a test with errors, rollbacks, a process crash, and restart; reconcile final output against the valid baseline.

True optimization means **reducing end-to-end duration** while still meeting quality/restart SLAs. Do not pick a config just because p50 chunk latency looks good while p99 and retries climb.

## 12. One JVM can bottleneck in multiple places

Suppose the executor has 8 threads while the JDBC pool has `maximumPoolSize=4` and every chunk holds a JDBC connection for the whole transaction:

~~~text
8 worker threads
  ├─ 4 threads holding DB connections
  └─ 4 threads waiting for a connection

JDBC pool max 4
  -> adding more threads will not necessarily increase DB throughput
~~~

If each transaction waits 2 seconds on an API while holding a DB connection and locks, database CPU may stay low while Hikari pending counts soar. Measure **connection hold time**, time inside transactions, and external wait time. Solutions include narrowing transaction scope or moving API calls outside the connection-holding window with proper idempotency/outbox design.

### 12.1. Reference formula for blocking I/O workloads

\[
N_{\text{threads}} \approx
N_{\text{CPU}}\left(1+\frac{W}{C}\right)
\]

Where `C` is CPU time per task and `W` is blocking I/O wait time, this formula can suggest initial concurrency. It assumes independent tasks and an unsaturated downstream. **Do not use this formula to set JDBC pool size equal to thread count** without accounting for held connections, transactions, and the overall database budget.

Little's law gives the average number of in-flight tasks:

\[
L = \lambda\times T_{\text{average}}
\]

For instance, achieving 100 requests/second at 0.2 seconds average latency requires roughly 20 requests in the system on average at steady state. This describes concurrency at the **measured boundary**, and does not imply every worker must hold 20 JDBC connections.

## 13. Local chunking vs. distributed options

| Requirement | Sequential local chunking | Multi-threaded step | Local partitioning | Remote chunking / partitioning |
| --- | --- | --- | --- | --- |
| Deployment simplicity | High | Medium | Medium | Lower due to coordination infrastructure |
| Fits hard-to-split stateful sources | Best with one sequential reader | Requires verifying reader concurrency | Only if shards can be separated | Remote chunking keeps the reader on the manager |
| Utilizing multiple CPU cores in one JVM | Limited | Good if CPU/IO can run independently | Good with balanced partitions | Scales across multiple JVMs |
| Per-shard checkpoints | No | Not built-in | Yes | Remote partitioning yes; remote chunking uses its own request/reply protocol |
| Middleware required | Not required | Not required | Not required | Usually needs a broker/messaging or distribution channel |
| Pressure on DB/API | Single chunk stream | Increases with concurrency | Increases with partition concurrency | Can grow rapidly with total workers |
| Failure/restart | Simpler | Risks from shared state/commit order | Rerun only failed partitions if designed properly | Also must handle broker, network, and worker crashes |

**Do not choose a model based on how many machines happen to be available.** Choose after knowing throughput targets, input/output limits, data splittability, ordering constraints, recovery SLA, and coordination costs.

### 13.1. When local chunking remains the right choice

- Input is small enough or the batch window is wide.
- Sequential execution already meets throughput with recovery buffer to spare.
- The reader has a hard-to-split cursor/checkpoint and correctness outweighs minor speedups.
- Downstream systems are already saturated; adding workers only increases contention.
- Operations prefers avoiding brokers and distributed complexity until truly needed.

### 13.2. When to step up to local partitioning

- Input can be split into non-overlapping files, ID ranges, or key groups.
- Unused CPU cores exist or I/O waits can overlap.
- Stateful readers need isolation per partition.
- You want to restart only failed shards via distinct partition names/ExecutionContexts.
- One JVM and DB/API still have enough headroom for higher concurrency.

### 13.3. When local is no longer enough

- One host exhausts CPU/RAM/I/O and still misses the deadline.
- Data is naturally distributed across multiple machines.
- Workers must scale independently from the manager for heavy CPU/IO processing.
- Infrastructure requires tolerating worker JVM crashes, redistributing work, and distributed monitoring.

Before moving to remote models, recalculate total DB pools, API quotas, middleware latency, serialization cost, retry/redelivery behavior, and `JobRepository` storage. Remote models increase scalability, yet can also make bugs harder to reproduce and recovery more complex.

## 14. Minimum test scenarios

For example, prepare a 100,000-order snapshot with a source checksum and run `importOrdersJob` in one JVM with `chunk=500`.

| Scenario | Execution | Expectation |
| --- | --- | --- |
| Baseline | Run immutable data to completion | Order counts and totals match source; Step `COMPLETED` |
| Rerun with new JobInstance | Use a new snapshot/key per business rules | Output handled according to defined upsert/reprocessing policy |
| Crash before commit | Intentionally fail on chunk 15 before writer commits | Uncommitted changes roll back; restart loses no items |
| Crash after commit | Kill process after several chunks commit | Restart uses checkpoint; no duplicate business effects |
| Mid-run input mutation | Modify/reorder source file while JobInstance is incomplete | Snapshot violation detected; does not silently continue |
| Data error | One row has an invalid amount | Job fails or skips per clear policy; reconciliation counts available |
| Slow DB | Simulate high query/commit latency | Throughput drop observed; no false conclusions about thread pool |
| Chunk-size benchmark | Compare 100/500/1,000 on identical input | Measure TPS, locks, memory, retries/rollbacks, and output correctness |
| Adding concurrency | Try 2/4 threads **only when beans are safe** | No duplicate/missed reads; checkpoints and output stay accurate |

When testing restarts, use a **durable JobRepository**, real transactions, and inspect `StepExecution`/`ExecutionContext` across both runs; do not merely mock a reader and assert repeated `read()` calls. If tested against an in-memory database that loses metadata on process death, the test does not prove production restartability.

### 14.1. Metrics to retain

- `JobExecution`: ID, status, start/end time, duration, restart count.
- `StepExecution`: `readCount`, `writeCount`, `filterCount`, `skipCount`, `commitCount`, `rollbackCount`.
- **Committed** items/second throughput, chunk duration p50/p95/p99.
- CPU quota/usage, heap, GC, disk I/O.
- JDBC pool active/idle/pending, connection acquire latency, slow queries, and DB locks.
- Unique business record count, monetary totals/checksums, reconciliation discrepancies.
- ETA versus deadline, plus headroom for validation/publishing/restarts.

Observability metrics can be integrated via Micrometer/Actuator and logged with `jobExecutionId`/`stepExecutionId`; exact metric names depend on Spring Batch/Spring Boot version and actual instrumentation.

## 15. Common misconceptions

| Claim | Correction |
| --- | --- |
| "Local chunking is a separate step API." | It describes chunk processing inside one JVM; the standard API is a chunk-oriented step. |
| "Inside one JVM there is always only one thread." | You can use multi-threaded steps, parallel steps, and local partitioning. |
| "Chunk size = thread count." | Chunk size is items per commit boundary; concurrency is determined by the executor and architecture. |
| "Local doesn't need a durable JobRepository." | Durable metadata is still required if restarts across process crashes are needed. |
| "Enabling `@StepScope` makes a reader thread-safe." | It scopes to StepExecution, not per chunk thread. |
| "A transaction rolls back HTTP requests already sent." | DB transactions do not automatically roll back out-of-transaction side effects. |
| "`saveState(false)` fixes all concurrency bugs." | It can destroy the ability to resume from checkpoints. |
| "Increasing chunk size always speeds things up." | Larger chunks increase lock duration, RAM usage, and rollback scope. |
| "Adding workers always raises throughput." | Readers, databases, APIs, and CPU/RAM can become bottlenecks. |
| "Job status `COMPLETED` means the output is right." | You must reconcile counts, values, and downstream readability. |

## 16. Checklist for choosing local chunking in production

- [ ] Defined SLA, time budget, peak volume, and committed throughput target.
- [ ] Verified input snapshot, business date, and stable identifying JobParameters.
- [ ] Selected `chunk size` after benchmarking commits, memory, locks, and rollbacks.
- [ ] Reader/processor/writer honor their contracts; data errors have skip/retry policies.
- [ ] Durable `JobRepository` and `ExecutionContext` support restarts across process crashes.
- [ ] DB writer and external side effects have proper transactions and business idempotency.
- [ ] Reader/processor/writer metrics measured to locate real bottlenecks without guessing.
- [ ] JDBC/HTTP pool budgets and JVM resources suffice even during retries/restarts.
- [ ] If increasing concurrency, beans and checkpoints have been tested for thread safety.
- [ ] Kill/restart tests passed and output reconciled with zero duplicates or gaps.
- [ ] Early alerts configured if processing + validation + publish ETA threatens the deadline.
- [ ] Clear criteria established for moving to partitioning or remote execution when one JVM is outgrown.

## 17. Self-check questions

1. Must local chunking always use one thread? Distinguish it from a multi-threaded step and local partitioning.
2. With 500,000 items and chunk size 500, roughly how many data chunks are there if nothing is filtered/skipped? Does that number always equal `StepExecution.commitCount`?
3. Why do `JobRepository` and `ExecutionContext` still matter even when a job runs in one JVM?
4. A job committed 60% of its chunks and the process crashed. What conditions allow restarting from the committed point?
5. Why can a writer calling a payment API inside a DB transaction still cause duplicate charges on retry?
6. With a stateful CSV reader and a goal of utilizing 8 CPU cores, why can't you just add `taskExecutor(8)` and call it done?
7. A job meets its SLA with 2 hours to spare and the DB throughput is saturated. Should you switch to remote chunking? Which metrics guide this decision?
8. If data can be divided into 20 fixed files and failed files must restart individually, which local model is usually better suited?
9. Chunk size 100 takes 50 minutes, while chunk size 1,000 takes 35 minutes but increases p99 locks and rollback scope. Which criteria determine the choice?
10. How do you prove that a restarted run produces the exact same business output as a clean run?

**Answer hints:** (1) No; local describes where execution runs, while concurrency depends on configuration. (2) About 1,000 data chunks; `commitCount` depends on lifecycle/error semantics. (3) To persist history, checkpoints, and recovery state across JobExecutions. (4) Immutable input, same JobInstance, durable metadata, accurate transactions/`ItemStream`, retry-safe writer. (5) HTTP does not necessarily share the DB transaction; idempotency keys/outbox are needed. (6) The reader has a mutable cursor unsafe across threads; checkpoints could also corrupt. (7) No if SLA and recovery are met; find the real bottleneck. (8) Local partitioning with a dedicated reader and StepExecution per file. (9) Throughput, memory, locks, tail latency, retry rate, and restart budget. (10) Match business keys, counts, checksums/totals, and JobRepository state after crash/restart.

## References

- [Spring Batch Reference — Chunk-oriented Processing](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing.html): reader/processor/writer cycle and commit intervals.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): `ItemStream`, ExecutionContext, and restarts.
- [Spring Batch Reference — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html): multi-threaded steps, parallel flows, local/remote partitioning, and remote chunking.
- [Spring Batch Reference — Job Repository](https://docs.spring.io/spring-batch/reference/job/configuring-repository.html): persisting durable job/step state.
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): transaction principles and resource boundaries.
- [HikariCP — About Pool Sizing](https://github.com/brettwooldridge/HikariCP/wiki/About-Pool-Sizing): database connection limits and why more connections do not always increase throughput.

**Bottom line:** Local chunking is the foundational model for running a **chunk-oriented step inside one JVM**. Running sequentially first clarifies transactions, checkpoints, data correctness, and throughput. When scaling is needed, measure bottlenecks, bound concurrency to downstream capacity, and clearly distinguish multi-threaded steps from local partitioning. A simple local job that restarts safely and meets its SLA is a valid architecture—do not distribute solely because the dataset is large.

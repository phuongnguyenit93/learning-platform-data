# Remote Step across processes in Spring Batch

When a Spring Batch job has to process tens of millions of records and a single machine no longer has enough CPU, RAM, or I/O bandwidth, you can **offload individual worker step executions to separate JVM processes**. The manager still orchestrates the job and tracks which data slice belongs to which worker; each worker receives a request identifying a `StepExecution`, reads the corresponding metadata, runs the reader–processor–writer pipeline for its assigned slice, and updates the result. This is how **remote step execution via remote partitioning** works.

In Spring Batch documentation, **"Remote Step" is not the official name of a distinct Step type**. The accurate phrasing for this topic is **remote partitioning of a StepExecution** over middleware—not to be confused with *remote chunking* (manager reads items, workers receive chunks) or *remote job launching* (sending a command to launch an entire Job on another host).

This lesson belongs to the **Concurrency Models** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The module's goal is scaling Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, and distributed models, grounded in bottleneck measurement, thread safety, retry/restart behavior, job operations, and real resource capacity. The following sections explain how remote steps operate, sample configurations, and mandatory safety invariants.

## 1. Learning objectives

After this lesson, you will be able to:

1. Describe the **manager → Partitioner → StepExecutionSplitter → PartitionHandler → remote worker** flow.
2. Explain `StepExecutionRequest`, `StepExecutionRequestHandler`, `StepLocator`, `JobExplorer`, and `JobRepository`.
3. Distinguish **reply aggregation** from **JobRepository polling** for collecting worker outcomes on the manager.
4. Configure a remote partitioning skeleton with Spring Batch Integration 5.2.x and a `@StepScope` worker step.
5. Design partition names, data boundaries, and checkpoints that remain stable across restarts.
6. Analyze duplicate messages, lost requests, worker crashes, and already-committed side effects.
7. Calculate concurrency from throughput, partition count, DB pools, and API quotas instead of relying solely on `gridSize`.
8. Test data accuracy/completeness, thread safety, restartability, and multi-process operational metrics.

## 2. Where does a Remote Step actually run?

A JobInstance can have its `JobExecution` run on the **manager JVM**. Inside that job, a **manager partition step** splits work into multiple `StepExecution` instances of **the same worker step**. Those `StepExecution`s are executed by separate worker services/JVMs.

Example of a job importing invoices from 8 immutable files:

| Work unit | Executing process | Scope |
| --- | --- | --- |
| `importInvoicesManager` | Manager JVM | Orchestrates 8 partitions, monitors status |
| `invoiceWorkerStep:file-001` | Worker JVM A | Reads, processes, writes file 001 |
| `invoiceWorkerStep:file-002` | Worker JVM B | Reads, processes, writes file 002 |
| `invoiceWorkerStep:file-003` | Worker JVM C | Reads, processes, writes file 003 |
| `invoiceWorkerStep:file-004` … `file-008` | Any worker with capacity | Remaining files |

The full name of a partition StepExecution typically follows `<workerStepName>:<partitionKey>`. **Workers A, B, and C are not three independent JobInstances.** They are processes executing parts of the same orchestrated job.

~~~mermaid
flowchart LR
    subgraph MANAGER["Manager JVM"]
      J["JobExecution"] --> M["PartitionStep<br/>importInvoicesManager"]
      M --> P["Partitioner + Splitter"]
      P --> H["MessageChannelPartitionHandler"]
    end
    H --> RQ[("Request queue")]
    RQ --> WA["Worker JVM A<br/>invoiceWorkerStep"]
    RQ --> WB["Worker JVM B<br/>invoiceWorkerStep"]
    RQ --> WC["Worker JVM C<br/>invoiceWorkerStep"]
    WA --> D[("Data source / destination")]
    WB --> D
    WC --> D
    WA --> JR[("Shared JobRepository")]
    WB --> JR
    WC --> JR
    M --> JR
    WA --> RS[("Reply queue<br/>if using replies")]
    WB --> RS
    WC --> RS
    RS --> H
~~~

The diagram illustrates two possible result paths: workers **must always update appropriate metadata through JobRepository**, while the reply queue serves as the feedback channel when the manager uses **reply aggregation**. If the manager **polls JobRepository**, you may omit the reply queue.

### 2.1. Why is it different from a multi-threaded step?

| Criterion | Multi-threaded step | Local partitioning | **Remote Step via partitioning** |
| --- | --- | --- | --- |
| Where does it run? | Threads in one JVM | Threads in one JVM | Multiple JVMs/pods/hosts |
| Unit of parallelism | Chunks of the same step | Worker StepExecution | Worker StepExecution |
| Metadata | Usually one shared StepExecution for chunks | Separate StepExecution per partition | Separate StepExecution per partition in shared repository |
| Reader | May share one mutable reader | Dedicated reader per partition/StepScope | Dedicated reader on remote worker/StepScope |
| Communication | In-process executor | In-process executor | Messaging/transport + metadata DB |
| Failure modes | Shared-state races, single-process crash | Adds skew, multiple partitions | Adds broker, network, worker lifecycle, stale statuses |
| Scalability | Limited to one JVM | Limited to one JVM | Add worker JVMs if source/target have capacity |

A remote worker **reads its own data range independently**. Thus remote partitioning scales reading as well when the source can be split by file/range/key; in remote chunking, the reader stays on the manager.

## 3. Core components and responsibilities

| Component | Responsibility |
| --- | --- |
| `PartitionStep` | Manager step coordinating splitting and result aggregation |
| `Partitioner` | Returns `Map<String, ExecutionContext>`: partition names and data parameters |
| `StepExecutionSplitter` | Creates/restores worker StepExecutions to run from `JobRepository` |
| `PartitionHandler` | Dispatches execution requests to workers and collects status |
| `MessageChannelPartitionHandler` | PartitionHandler backed by Spring Messaging/Spring Integration channels |
| `StepExecutionRequest` | DTO containing step name, `jobExecutionId`, and `stepExecutionId` so the worker locates the execution |
| `StepExecutionRequestHandler` | Receives requests, loads metadata, resolves the worker step, and executes it |
| `StepLocator` | Looks up a `Step` bean by name; commonly `BeanFactoryStepLocator` |
| `JobExplorer` | Reads JobExecution/StepExecution metadata from the repository |
| `JobRepository` | Durable source of truth for status, counters, and `ExecutionContext` |
| **Worker `Step`** | Runs `ItemReader` → `ItemProcessor` → `ItemWriter` and its own checkpoints |

Spring Batch Integration provides `RemotePartitioningManagerStepBuilder`, `RemotePartitioningWorkerStepBuilder`, and matching factories to reduce wiring boilerplate.

### 3.1. Request payload is StepExecution identity, not full data

Conceptually, a remote partitioning message carries:

~~~text
StepExecutionRequest
  stepName        = "invoiceWorkerStep"
  jobExecutionId  = 204
  stepExecutionId = 9018
~~~

`StepExecutionRequest` is a Spring Batch Integration class; do not mistake the snippet above for a default JSON wire format. Workers use the IDs to look up metadata and `ExecutionContext` already saved in the **shared JobRepository**. Values like `inputUri`, `minId`, or `maxId` belong to the partition context and **do not need** to be embedded as a full dataset inside the message.

Because of this, coordination messages stay tiny even when a partition holds millions of items. Contrast this with remote chunking, where requests carry batches of already-read items, incurring higher serialization/network costs.

### 3.2. One execution cycle

1. The manager creates a `JobExecution` and launches `PartitionStep`.
2. `Partitioner` determines keys and `ExecutionContext`s; the splitter persists child `StepExecution` rows with IDs in the repository.
3. `MessageChannelPartitionHandler` sends `StepExecutionRequest` messages to the request channel wired to middleware.
4. The broker/router delivers each request to an eligible remote worker.
5. `StepExecutionRequestHandler` uses `JobExplorer` to load the StepExecution and `StepLocator` to resolve the worker step bean by name.
6. The worker step builds its reader from `ExecutionContext`, runs chunks/tasklets, commits output, and writes status back to `JobRepository`.
7. Depending on configuration, the worker sends a reply or the manager polls the repository to learn when partitions finish.
8. The manager aggregates partition outcomes; the job continues or fails per `BatchStatus` and job flow rules.

~~~mermaid
sequenceDiagram
    participant M as Manager PartitionStep
    participant R as JobRepository
    participant B as Middleware
    participant W as Remote Worker
    participant D as Input/Output Storage
    M->>R: Create StepExecution + context per partition
    M->>B: StepExecutionRequest(stepName, jobExecutionId, stepExecutionId)
    B->>W: Deliver request
    W->>R: JobExplorer loads StepExecution + ExecutionContext
    W->>W: StepLocator resolves invoiceWorkerStep
    W->>D: Reader → Processor → Writer
    W->>R: Persist chunk checkpoint, counters, BatchStatus
    W-->>B: Reply if using reply aggregation
    B-->>M: Worker outcome (mode-dependent)
    M->>R: Aggregate metadata and persist manager status
~~~

**Do not treat successful request delivery as completed work.** A process that received the request can still fail before writing any data. Final outcomes must be verified from worker state and target output.

## 4. Two ways the manager detects worker completion

Spring Batch Integration supports two modes when using `MessageChannelPartitionHandler`.

### 4.1. Reply aggregation

~~~text
Manager outputChannel -> request queue -> remote worker
Manager inputChannel  <- reply queue   <- remote worker
                                      worker -> JobRepository
~~~

Workers send a reply message after executing the step; the manager collects and aggregates partition replies.

**Advantages:**

- The manager gets proactive result notifications.
- Easier to track request/reply latency, missing replies, and worker failures.
- Fits well when middleware guarantees clean routing and correlation.

**Edge cases to handle:**

- Delayed, lost, duplicate, or misrouted replies.
- Manager restarts while the queue still holds replies from an older execution.
- Reply channel/aggregator state must never be accidentally shared across multiple manager StepExecutions.

`MessageChannelPartitionHandler` documentation warns against casually sharing a handler's reply-channel instance across step instances: messages from different executions risk mixing. You need proper per-run/StepExecution routing and aggregation.

### 4.2. Polling JobRepository

~~~text
Manager outputChannel -> request queue -> remote workers
                                              |
                                        JobRepository
                                              ^
                                        Manager poll
~~~

The manager sends `StepExecutionRequest` messages and periodically uses `JobExplorer` to inspect the status of persisted partition StepExecutions. Workers **do not need to send reply messages** in this mode.

Relevant `RemotePartitioningManagerStepBuilder` options:

- `pollInterval(long)`: interval at which the manager queries worker statuses in the repository, in **milliseconds**.
- `timeout(long)`: polling wait limit, in **milliseconds**; always set a finite value for production rather than waiting forever.
- `jobExplorer(JobExplorer)`: metadata query source, assisted by factory configuration.

**Advantages:** eliminates reliance on reply destinations and reply correlation. **Trade-offs:** increases DB metadata reads proportionally to partition count and polling frequency; detection latency depends on poll interval; and you must handle workers stuck in `STARTED` or never writing a terminal status.

Do not configure reply aggregation and assume `pollInterval` automatically acts as a fallback; pick and test **one completion path with a clear contract**. When many managers run simultaneously, polling often simplifies reply routing, though timeouts, alerts, and repository capacity are still essential.

## 5. Prerequisites before splitting a Step across processes

Before wiring a broker, verify:

- **Splittable data:** by file, snapshot, ID range, or business key.
- **Workers can read inputs:** shared database, object storage, or mounted volume; never use local file paths that exist only on the manager host.
- **Shared metadata:** manager and all workers connect to the **same JobRepository** with matching schema/prefix and compatible versions.
- **Matching step name:** each worker's `StepLocator` can resolve the exact `invoiceWorkerStep` specified by the manager.
- **Immutable data source:** each partition's boundaries remain stable across JobInstance restarts.
- **Sufficient DB/API capacity:** scaling pods must not exceed connection limits, IOPS, lock capacity, or rate limits.
- **Safe side effects:** writers have transactions/idempotency or recoverable reconciliation.
- **Observability:** logs and metrics keyed by JobExecution and partition, plus alerts for timeouts, DLQs, and stuck partitions.
- **Operability:** clear procedure to stop stale workers, clean up stale statuses, and restart the matching JobInstance.

If a step depends on mutable state living only in the manager's heap (such as an unpersisted `Map` of "assigned records"), remote workers **cannot access that state**. Put required metadata in `ExecutionContext`, job parameters, or accessible storage, and ensure serializability.

## 6. Designing a stable, non-overlapping Partitioner

Suppose we import invoices with `invoice_id` from 1 to 800,000 in a fixed snapshot, creating eight partitions:

| Key | minId (inclusive) | maxId (inclusive) |
| --- | ---: | ---: |
| `range-00` | 1 | 100,000 |
| `range-01` | 100,001 | 200,000 |
| `range-02` | 200,001 | 300,000 |
| `range-03` | 300,001 | 400,000 |
| `range-04` | 400,001 | 500,000 |
| `range-05` | 500,001 | 600,000 |
| `range-06` | 600,001 | 700,000 |
| `range-07` | 700,001 | 800,000 |

A `Partitioner` returns `Map<String, ExecutionContext>`, where keys are logical names and contexts hold the two bounds:

~~~java
@Bean
public Partitioner invoiceRangePartitioner() {
    return gridSize -> {
        Map<String, ExecutionContext> partitions = new LinkedHashMap<>();

        // Fixed snapshot ID range for the example; production reads from manifest.
        for (int i = 0; i < 8; i++) {
            long minId = 1L + i * 100_000L;
            long maxId = minId + 99_999L;

            ExecutionContext context = new ExecutionContext();
            context.putLong("minId", minId);
            context.putLong("maxId", maxId);

            partitions.put(String.format("range-%02d", i), context);
        }
        return partitions;
    };
}
~~~

In this example, the partitioner **intentionally ignores `gridSize`** because the manifest defines exactly eight ranges. In production, reference a fixed list of files or ranges tied to `snapshotId` instead of hardcoding. `gridSize` is a **hint for partitioning**, not a worker JVM count and not a guarantee that work is split into that exact count.

### 6.1. Four critical properties

1. **Coverage:** every snapshot record falls into at least one partition.
2. **Disjointness:** no record falls into two partitions unless intentionally designed and handled properly by the writer.
3. **Stability:** the same JobInstance gets identical partition names and ranges on restart.
4. **Balance:** record counts and processing difficulty do not skew wildly across partitions.

Avoid generating `partition0` from unstable file-listing order. Renaming `range-03` to `partition-3` after a failure can break Spring Batch's matching against old StepExecution/ExecutionContext records. For continuously mutating inputs, enforce snapshots/watermarks and explicit data constraints; `WHERE id BETWEEN ...` alone does not guarantee snapshot consistency.

## 7. Manager JVM example with Spring Batch Integration 5.2.x

The example below uses **Spring Batch 5.2.x**, Java 17+, and `spring-batch-integration`/Spring Integration. The manager creates `PartitionStep` and does not run the worker's reader/processor/writer on this JVM.

Illustrative Java file for the **manager application**:

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.partition.support.Partitioner;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;
import org.springframework.batch.integration.partition.RemotePartitioningManagerStepBuilderFactory;
import org.springframework.batch.item.ExecutionContext;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.MessageChannel;

@Configuration
@EnableBatchIntegration
public class InvoiceManagerConfig {

    @Bean
    public Partitioner invoiceRangePartitioner() {
        return gridSize -> {
            Map<String, ExecutionContext> ranges = new LinkedHashMap<>();
            for (int i = 0; i < 8; i++) {
                long min = 1L + i * 100_000L;
                ExecutionContext c = new ExecutionContext();
                c.putLong("minId", min);
                c.putLong("maxId", min + 99_999L);
                ranges.put(String.format("range-%02d", i), c);
            }
            return ranges;
        };
    }

    @Bean
    public Step importInvoicesManager(
            RemotePartitioningManagerStepBuilderFactory managerFactory,
            @Qualifier("invoiceRangePartitioner") Partitioner partitioner,
            @Qualifier("outboundStepRequests") MessageChannel requests,
            @Qualifier("inboundStepReplies") MessageChannel replies) {

        return managerFactory.get("importInvoicesManager")
                .partitioner("invoiceWorkerStep", partitioner)
                .gridSize(8)
                .outputChannel(requests)
                .inputChannel(replies) // Reply aggregation mode
                .build();
    }

    @Bean
    public Job importInvoicesJob(
            JobRepository jobRepository,
            @Qualifier("importInvoicesManager") Step managerStep) {
        return new JobBuilder("importInvoicesJob", jobRepository)
                .start(managerStep)
                .build();
    }
}
~~~

`RemotePartitioningManagerStepBuilderFactory` is provided by `@EnableBatchIntegration` on configured Batch/Integration infrastructure. The manager must have `JobRepository`/`JobExplorer` and compatible middleware adapters. **Simply declaring `MessageChannel` beans does not connect the application to a broker**; they require concrete outbound and inbound flows/adapters.

Key points to grasp:

- `partitioner("invoiceWorkerStep", partitioner)` specifies the **worker step name** that remote workers must expose; bean/Step names on workers must match.
- The manager automatically uses the `MessageChannelPartitionHandler` created by the builder. Do not call `partitionHandler(...)` to swap it on `RemotePartitioningManagerStepBuilder`: the API rejects replacing the handler that way.
- `outputChannel(...)` sends `StepExecutionRequest` messages out to middleware.
- `inputChannel(...)` receives replies for reply aggregation; wiring the right reply destination requires Spring Integration configuration.
- `gridSize(8)` is passed as a partitioning hint; the example selects eight partitions from the manifest.
- Child `StepExecution`s and `ExecutionContext`s are saved in the **shared JobRepository** before workers execute them.

### 7.1. Polling the repository instead of using replies

This is an **alternative configuration**, not to be used alongside the manager bean above:

~~~java
@Bean
public Step importInvoicesManagerPolling(
        RemotePartitioningManagerStepBuilderFactory managerFactory,
        @Qualifier("invoiceRangePartitioner") Partitioner partitioner,
        @Qualifier("outboundStepRequests") MessageChannel requests) {

    return managerFactory.get("importInvoicesManager")
            .partitioner("invoiceWorkerStep", partitioner)
            .gridSize(8)
            .outputChannel(requests)
            // Do not declare inputChannel in polling mode.
            .pollInterval(5_000L)       // 5 seconds
            .timeout(3_600_000L)        // max 1 hour wait
            .build();
}
~~~

This snippet shows a **configuration choice**—do not define two beans with the same manager step name in a real application. In this mode, workers do not need to send replies; the manager reads worker StepExecution outcomes from the repository. With a timeout configured, have an operational procedure to verify whether workers are still running before restarting.

## 8. Worker JVM example: dedicated reader per remote StepExecution

The worker application must define the **same step name** `invoiceWorkerStep`. Upon receiving a `StepExecutionRequest`, the handler configured by Spring Batch Integration uses `StepLocator` to find this step and restores the context containing `minId`/`maxId`.

Define a `@StepScope` reader so each partition/StepExecution gets its own cursor:

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;
import javax.sql.DataSource;

import org.springframework.batch.core.Step;
import org.springframework.batch.core.configuration.annotation.StepScope;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;
import org.springframework.batch.integration.partition.RemotePartitioningWorkerStepBuilderFactory;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.database.JdbcBatchItemWriter;
import org.springframework.batch.item.database.JdbcCursorItemReader;
import org.springframework.batch.item.database.builder.JdbcBatchItemWriterBuilder;
import org.springframework.batch.item.database.builder.JdbcCursorItemReaderBuilder;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.namedparam.MapSqlParameterSource;
import org.springframework.messaging.MessageChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
@EnableBatchIntegration
public class InvoiceWorkerConfig {

    public record InvoiceRow(long id, BigDecimal amount) {}
    public record InvoiceTotal(long id, BigDecimal total) {}

    @Bean
    @StepScope
    public JdbcCursorItemReader<InvoiceRow> invoiceRangeReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['minId']}") Long minId,
            @Value("#{stepExecutionContext['maxId']}") Long maxId) {

        return new JdbcCursorItemReaderBuilder<InvoiceRow>()
                .name("invoiceRangeReader")
                .dataSource(dataSource)
                .sql("""
                     SELECT invoice_id, amount
                     FROM source_invoice
                     WHERE invoice_id BETWEEN ? AND ?
                     ORDER BY invoice_id
                     """)
                .preparedStatementSetter(ps -> {
                    ps.setLong(1, minId);
                    ps.setLong(2, maxId);
                })
                .rowMapper((rs, rowNumber) -> new InvoiceRow(
                        rs.getLong("invoice_id"),
                        rs.getBigDecimal("amount")))
                .fetchSize(500)
                .saveState(true)
                .build();
    }

    @Bean
    public ItemProcessor<InvoiceRow, InvoiceTotal> invoiceProcessor() {
        BigDecimal factor = new BigDecimal("1.05");
        return row -> new InvoiceTotal(
                row.id(),
                row.amount().multiply(factor)
                        .setScale(2, RoundingMode.HALF_UP));
    }

    @Bean
    public JdbcBatchItemWriter<InvoiceTotal> invoiceWriter(DataSource dataSource) {
        return new JdbcBatchItemWriterBuilder<InvoiceTotal>()
                .dataSource(dataSource)
                .sql("""
                     INSERT INTO invoice_total(invoice_id, total_amount)
                     VALUES (:id, :total)
                     ON CONFLICT (invoice_id)
                     DO UPDATE SET total_amount = EXCLUDED.total_amount
                     """)
                .itemSqlParameterSourceProvider(row ->
                        new MapSqlParameterSource()
                                .addValue("id", row.id())
                                .addValue("total", row.total()))
                .build();
    }

    @Bean
    public Step invoiceWorkerStep(
            RemotePartitioningWorkerStepBuilderFactory workerFactory,
            @Qualifier("incomingStepRequests") MessageChannel requests,
            @Qualifier("outgoingStepReplies") MessageChannel replies,
            PlatformTransactionManager transactionManager,
            JdbcCursorItemReader<InvoiceRow> invoiceRangeReader,
            ItemProcessor<InvoiceRow, InvoiceTotal> invoiceProcessor,
            JdbcBatchItemWriter<InvoiceTotal> invoiceWriter) {

        return workerFactory.get("invoiceWorkerStep")
                .inputChannel(requests)
                .outputChannel(replies)
                .<InvoiceRow, InvoiceTotal>chunk(250, transactionManager)
                .reader(invoiceRangeReader)
                .processor(invoiceProcessor)
                .writer(invoiceWriter)
                .build();
    }
}
~~~

**Limitations of the example:** this configures only the **worker step** and reader/writer; it omits the application entry point, creating `source_invoice`/`invoice_total` tables, shared JobRepository connection setup, `MessageChannel` beans, and JMS/AMQP adapters. Add those components and verify against your exact version's APIs before running.

**Technical points to understand:**

- `@StepScope` means **per StepExecution**, not per JVM, thread, or item. Each remote partition gets an independent context when scope is configured properly.
- `JdbcCursorItemReader` is stateful; never share one singleton mutable reader across multiple concurrent StepExecutions.
- `ORDER BY invoice_id` provides a unique identifier so read-position recovery is deterministic; the source must hold a stable snapshot.
- `JdbcBatchItemWriter` and the datasource use an appropriate transaction manager; each chunk on the worker has its own commit boundary.
- `ON CONFLICT` is PostgreSQL syntax; the upsert example avoids creating extra rows when the same item is replayed, but does not replace versioning/reconciliation rules when source data mutates.
- The worker factory creates the `StepExecutionRequestHandler`/integration wiring. Listeners, message converters, and transport channels from the broker to `incomingStepRequests` still require explicit configuration.
- When the manager uses **repository polling**, you can omit `outputChannel(replies)` in the corresponding worker config; keep the completion mode consistent on both sides.

### 8.1. Example schema

~~~sql
-- PostgreSQL, illustrative business tables only.
CREATE TABLE source_invoice (
    invoice_id BIGINT PRIMARY KEY,
    amount NUMERIC(18,2) NOT NULL
);

CREATE TABLE invoice_total (
    invoice_id BIGINT PRIMARY KEY,
    total_amount NUMERIC(18,2) NOT NULL
);
~~~

The `BATCH_JOB_*`, `BATCH_STEP_*`, and metadata context tables must be created using the corresponding Spring Batch schema—**not** from the two SQL statements above. Both manager and workers must share the same repository matching the running version's schema.

## 9. Middleware and routing across processes

The Spring Messaging channels in the example must connect to a transport technology such as JMS/AMQP or a custom handler.

~~~text
Manager JVM
  outboundStepRequests
       -> outbound adapter
       -> [remote.step.requests queue]
                |
                +-- Worker JVM A -> incomingStepRequests
                +-- Worker JVM B -> incomingStepRequests
                +-- Worker JVM C -> incomingStepRequests

Reply mode:
  Worker outgoingStepReplies
       -> outbound adapter
       -> [remote.step.replies queue]
       -> inbound adapter -> Manager inboundStepReplies

Polling mode:
  worker commits StepExecution metadata -> shared JobRepository
  manager polls statuses -> JobExplorer
~~~

For a **work queue**, multiple workers act as competing consumers rather than every worker receiving every request. Use a JMS **queue** or RabbitMQ queue with proper routing; pub/sub fanout is not the default for remote partitioning.

### 9.1. Transport guarantees: different from remote chunking, still requires design

Spring Batch documentation notes that because **remote partitioning relies on JobRepository** to manage StepExecution identity and restarts, distribution messages **do not strictly require** the same reliable delivery guarantees as remote chunking. However, this **does not mean** the network/broker cannot drop requests or every broker setup self-recovers:

- If a request is lost, a partition may not execute in the current attempt; the manager needs a timeout/failure and restart to resend it from metadata.
- If a request is delivered twice, metadata persistence alone does not guarantee external side effects execute once; verify deduplication and execution ownership.
- If a reply is lost in reply mode, the manager can wait and fail even though the worker updated metadata successfully; polling mode removes reply dependency.
- If a worker crashes after DB commit but before updating metadata, output reconciliation and idempotent writes are needed.
- If an old manager/worker generation keeps running while a new generation restarts, overlapping execution risks arise; enforce fencing and operational controls.

Production setups normally benefit from durable queues, persistent messages, publisher confirms, consumer acknowledgements, and bounded redelivery, yet **never promise business-level exactly-once just because transport flags are enabled**. Broker transport, JobRepository, and the business output database do not automatically share a distributed transaction.

### 9.2. Routing and contract protection

- Verify the message converter/serializer preserves `StepExecutionRequest` and resolves to the right type on workers.
- Deploy workers with matching Step names, code versions, and metadata schema versions.
- Enforce broker authentication and authorization; workers should only access required queues and databases.
- Avoid putting sensitive URLs, passwords, or PII in contexts or logs unnecessarily.
- When running multiple managers or job versions concurrently, ensure reply routing/correlation never mixes results.
- Define rolling-deploy compatibility rules: can new workers read `ExecutionContext`/messages from an in-flight job?

**A small request without embedded data** does not mean workers need no data permissions. Worker readers need network access, credentials, and query permissions to inputs; writers need transaction permissions on targets.

## 10. Restarts and handling failed partitions

Example JobInstance `importInvoicesJob(snapshot=2026-11-25)` with four partitions:

| Partition | JobExecution #204 outcome | On restarting the same JobInstance |
| --- | --- | --- |
| `invoiceWorkerStep:range-00` | `COMPLETED` | Skipped by default |
| `invoiceWorkerStep:range-01` | `COMPLETED` | Skipped by default |
| `invoiceWorkerStep:range-02` | `FAILED` | Selected to re-execute |
| `invoiceWorkerStep:range-03` | `COMPLETED` | Skipped by default |

Spring Batch's `StepExecutionSplitter` checks partition names and statuses in `JobRepository` on restart. Only StepExecutions needing recovery per policy are redistributed; `COMPLETED` partitions retain their prior outcomes.

**Distinguish two restart levels:**

1. **Partition-level:** the framework chooses which partitions need to rerun.
2. **Within-partition:** the reader/`ItemStream` uses `ExecutionContext` to resume from the last committed chunk checkpoint when possible.

Suppose `range-02` committed 8,000 of 10,000 records before failing. With `saveState(true)` on the reader, durable context persistence, and unchanged input, a restart can resume from the uncommitted portion rather than starting over at item 1.

### 10.1. Conditions for safe restarts

1. **Same JobInstance:** reuse identifying `JobParameters`; never increment `run.id` as a "reset."
2. **Intact metadata:** do not delete `BATCH_STEP_EXECUTION` or contexts of incomplete partitions.
3. **Stable names:** keep `invoiceWorkerStep` and keys `range-00`…`range-07` unchanged.
4. **Immutable snapshot:** do not recompute ranges from a fresh `MAX(id)` on restart and discard prior bounds.
5. **Compatible worker versions:** Java classes, SQL schemas, and serializers remain compatible.
6. **Valid reader checkpoints:** saved read position matches unchanged input.
7. **Idempotent writer:** retries, restarts, or crash boundaries never duplicate or corrupt business results.
8. **Block old-generation workers:** confirm old processes/consumers are no longer processing slices about to be re-sent.
9. **Status inspection procedure:** if the repository still shows `STARTED`/`UNKNOWN` after a crash, do not arbitrarily edit metadata.

For example, use `JobOperator.restart(failedExecutionId)` after confirming the job is in a restartable state. `JobOperator.restart` operates on a **JobExecution ID**—it does not take a partition key and does not automatically ensure every old remote worker has exited.

### 10.2. `allowStartIfComplete` and rerun policies

By default, `COMPLETED` partitions are skipped when restarting the same JobInstance. Enabling `allowStartIfComplete(true)` on the worker step can change that behavior so completed partitions rerun. When the requirement is "rerun only failed partitions," keep the default policy and test it empirically.

Do not treat `gridSize` as a repartitioning tool on restart. The splitter can restore old partition identities and ignore the new hint; changing names or ranges inside the same JobInstance is unsafe without a migration plan.

## 11. Transaction boundaries and preventing duplicate business writes

A remote worker may commit multiple chunks within a StepExecution while other workers simultaneously commit to the same database.

~~~text
Worker A: range-00 | chunk 1 COMMIT | chunk 2 COMMIT | chunk 3 ...
Worker B: range-01 | chunk 1 COMMIT | chunk 2 FAILED -> ROLLBACK
Worker C: range-02 | chunk 1 COMMIT | chunk 2 COMMIT | ...
~~~

**There is no single transaction** spanning the manager JVM + broker + all worker JVMs + output database by default. Chunk transactions are independent and can commit out of order.

### 11.1. Three distinct layers of safety

| Protection layer | What it solves | What it does NOT solve |
| --- | --- | --- |
| Partition coverage/disjointness | Every record is assigned to one proper shard | Side effects can still repeat on retry |
| JobRepository + StepExecution status | Tracks shards and selects what to restart | External APIs can still be called twice |
| Transactions + business idempotency | DB data and external effects stay consistent on replay | Partition names/snapshots could still be wrong |

Deterministic upsert example keyed by `invoice_id`:

~~~sql
INSERT INTO invoice_total(invoice_id, total_amount)
VALUES (:invoice_id, :total)
ON CONFLICT (invoice_id)
DO UPDATE SET total_amount = EXCLUDED.total_amount;
~~~

If records carry versions, add a condition preventing older versions from overwriting newer ones. **Never use** un-deduplicated increments:

~~~sql
-- Not idempotent if the same item is reprocessed after a crash.
UPDATE customer_balance
SET amount = amount + :invoice_amount
WHERE customer_id = :customer_id;
~~~

For payments, emails, HTTP APIs, or multiple non-XA databases, design idempotency keys, target unique constraints, transactional outboxes, or business reconciliation.

### 11.2. Worker dying right around commit

| Crash point | Possible state | Handling |
| --- | --- | --- |
| Before DB commit | Chunk rolls back or never commits | Safe to restart and retry |
| After DB commit, before durable checkpoint metadata | Output may exist while cursor/status lags | Transaction-aware metadata if available, idempotency, and reconciliation |
| After checkpoint, before reply | Worker finished yet reply was lost | Polling/reconciliation; reply mode needs proper timeout handling |
| After broker ACK, before manager learns outcome | Manager misses the signal | Rely on repository/timeouts and recovery procedure |
| Worker still running after manager fails | Business work continues unseen by old manager | Fencing, liveness/ownership checks before restart |

Never write a runbook saying "on timeout, immediately resend all partitions" without duplicate protection. A timeout means **the expected status has not been observed**, not that the worker performed no business writes.

## 12. Thread safety and state isolation in worker JVMs

A remote worker JVM can receive multiple `StepExecutionRequest` messages via listener concurrency. Check:

- Stateful `ItemReader`s are created per StepExecution (`@StepScope`), never sharing cursors across partitions.
- Singleton `ItemProcessor`/`ItemWriter` beans do not hold unsynchronized mutable `currentItem`, `runningTotal`, or buffer fields.
- `StepExecutionContext` is never shared across distinct worker steps.
- Each pod's JDBC connection pool has an explicit limit and does not hold DB connections across slow HTTP calls.
- HTTP clients, serializers, retry handlers, listeners, and caches carry clear thread-safety guarantees.
- If business logic requires per-customer/account ordering, keep related keys in the same partition or enforce versioning/locking/serialization.
- Workers have fixed thread pools or bounded listener concurrency; never scale unboundedly when broker backlogs grow.

**`@StepScope` does not mean one instance per thread** across every model. In remote partitioning, it helps because **each partition has its own StepExecution**. In a multi-threaded step, multiple chunk threads can share one StepExecution and the same StepScoped bean.

## 13. Capacity planning by resources and SLA

Suppose 12 million invoices must finish within 60 minutes of processing (excluding validation/publishing):

\[
R_{\mathrm{required}} =
\frac{12{,}000{,}000}{60\times60}
\approx 3{,}333.3\ \text{items/s}.
\]

If benchmarking shows a single worker StepExecution sustains **500 items/s** while downstream is unsaturated, the initial ideal worker count is:

\[
N_{\mathrm{ideal}} =
\left\lceil\frac{3{,}333.3}{500}\right\rceil=7.
\]

If you budget for at most **75% ideal efficiency** to leave headroom, candidate worker count is:

\[
N_{\mathrm{candidate}} =
\left\lceil\frac{3{,}333.3}{500\times0.75}\right\rceil=9.
\]

This is a **benchmark hypothesis**, not a guarantee that nine pods always sustain 3,333 items/s. When multiple workers write to the same database, per-worker throughput often drops; DB CPU/IOPS, locks, and connection pools can saturate.

### 13.1. Partition count differs from worker count

For example, choosing **32 logical partitions** and **9 concurrent workers**:

~~~text
32 partition StepExecutions
    |
    | 9 remote workers can work simultaneously
    | (depends on processes, consumers, and system capacity)
    |
    +-- remaining partitions queued by broker/dispatcher
~~~

Splitting finer than worker count can mitigate skew when each partition remains large enough to offset overhead. Still, 32 partitions create more metadata, contexts, cursors, and transaction tracking; exploding to tens of thousands of tiny partitions can overload the manager and `JobRepository`.

**`gridSize=32` does not mean 32 JVMs or 32 concurrent tasks.** It is a partition count hint for partitioners that use it. With a partitioner backed by a fixed manifest, partition count need not match `gridSize`.

### 13.2. Cluster-wide JDBC connection budget

Suppose there are 9 worker pods each with Hikari `maximumPoolSize=12` and 1 manager pool with `maximumPoolSize=8`:

\[
C_{\max,\mathrm{configured}} = 9\times12+8=116
\]

This is the **configured pool ceiling from the example**, not the number of connections always held concurrently. Remember other applications, manager replicas, auxiliary pools, and operational connections. The DB may run out of CPU/IOPS even when `max_connections` permits 116 connections.

If the reader holds a long-lived cursor connection while the writer needs a separate transaction connection, connections per worker StepExecution can exceed one. Measure Hikari active/pending counts, acquire latency, and DB wait events instead of assuming "one worker = one DB connection."

### 13.3. Bandwidth and data locality

In remote partitioning, workers read data independently; coordination traffic is lighter than remote chunking, yet **source data traffic** can grow with worker count. For example, 9 pods running range queries on an unindexed table can trigger 9 full table scans on the database. Mitigations include indexes, physically partitioned snapshots, object storage, or aligning partitions with data locality.

If workers span multiple availability zones, cross-zone network cost and source access permissions can also become measurable bottlenecks.

## 14. Observing progress and errors across processes

In a remote step, **manager logs alone are insufficient** because most reading, processing, and writing occur inside worker JVMs. Attach consistent tags/IDs:

| Layer | Metrics to measure |
| --- | --- |
| Manager | JobExecution ID, partitions created/dispatched, pending, completed, failed, reply/poll wait duration |
| Worker | Worker identity/pod, `StepExecutionId`, partition name, read/write/commit/rollback/skip counts, duration |
| Broker | Request backlog/oldest age, unacked count, redeliveries, DLQ depth, publish errors |
| JobRepository | Step status, update lag, stale `STARTED`, query/poll latency |
| Database | Active/pending connections, locks, deadlocks, query latency, IOPS, transaction TPS |
| JVM | CPU quota, GC, heap, thread count, resource saturation |
| Business output | Distinct IDs, missing record count, monetary totals/checksums, and freshness |
| SLA | Estimated completion, longest partition, recovery headroom, deadline risk |

### 14.1. Read-only metadata query

Example against the default Spring Batch metadata schema:

~~~sql
SELECT
    je.JOB_EXECUTION_ID,
    se.STEP_EXECUTION_ID,
    se.STEP_NAME,
    se.STATUS,
    se.READ_COUNT,
    se.WRITE_COUNT,
    se.COMMIT_COUNT,
    se.ROLLBACK_COUNT,
    se.START_TIME,
    se.END_TIME
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_STEP_EXECUTION se
  ON se.JOB_EXECUTION_ID = je.JOB_EXECUTION_ID
WHERE je.JOB_EXECUTION_ID = :jobExecutionId
ORDER BY se.STEP_NAME;
~~~

On restart, inspect the **entire JobExecution history of the same JobInstance**. Worker step `invoiceWorkerStep:range-02` may be `FAILED` in the first run and `COMPLETED` in the next; querying only the latest execution misses partitions that succeeded earlier.

Never manually flip `BATCH_STEP_EXECUTION.STATUS` to `COMPLETED` upon timeout to "let the manager proceed." Verify target output, worker liveness, checkpoints, and follow valid recovery procedures.

### 14.2. Partition skew and deadlines

If 31 partitions finish in 5 minutes while the 32nd takes 40 minutes, the overall job still waits on partition 32. Track the **longest-running partition**, records/bytes per partition, and per-partition completion rate—not just average worker duration.

A naive ETA of `totalRemainingItems / aggregateRate` looks overly optimistic while one huge shard runs sequentially; base ETAs on the critical path and remaining partition sizes.

## 15. Failure modes requiring runbooks

| Incident | Symptom | Controlled remediation |
| --- | --- | --- |
| Worker deployed with wrong version | `StepLocator` cannot find worker step name | Align bean names, contracts, and code versions |
| Worker cannot reach `JobRepository` | Error loading `StepExecutionRequest`/metadata | Check datasource, network, credentials, and schema |
| Messages not consumed | Queue depth rises with no worker logs | Check listeners, routing, consumer count, and DLQ |
| Worker crashes before commit | Partition `FAILED`/`STARTED`, missing output | Verify liveness; restart matching JobInstance |
| Worker commits but reply lost | Output exists, manager times out | Inspect repo; polling/reconciliation; no blind replay |
| Stale `STARTED` after `kill -9` | Metadata does not reflect dead process | Stop all old workers, reconcile, recover per procedure |
| Two managers run same snapshot concurrently | Overlapping JobInstances/side effects | Lock scheduling; validate identifying parameters |
| Input file exists only on manager | Worker `FileNotFoundException` | Use object/shared storage with URIs and checksums |
| Overlapping SQL ranges | Duplicate outputs/lock conflicts | Unit-test partitioner, boundary edges, and unique keys |
| DB connection pool exhausted | Pending workers, timeouts | Lower concurrency, optimize transactions, size cluster-wide |
| Broker sends duplicate request | Multiple execution requests for same ID | Metadata ownership, idempotent writer, prevent dual writes |
| External API rate limits | 429s / retry storms | Bounded retries, backoff/jitter, rate limiting, and idempotency |

A remote failure often spans **multiple layers**: message broker, worker runtime, JobRepository, and business database. Runbooks should specify inspection order, owners, and permitted actions—not merely "retry job."

## 16. End-to-end test plan

Create a snapshot of 800,000 invoices with unique IDs, a fixed manifest, and a target table keyed by `invoice_id`. Run the manager and at least three real worker JVMs backed by a durable JobRepository.

| Scenario | Execution | What to verify |
| --- | --- | --- |
| Single-worker baseline | Only one worker process active | Accurate output, performance baseline |
| Multiple workers | Run 3/6/9 replicas across 8/16/32 partitions | Throughput, scaling efficiency, DB/API budgets |
| Coverage/disjointness | Test IDs right on range boundaries | Zero missing or duplicate invoices |
| Different workers receive requests | Observe `StepExecutionRequest` IDs and worker pods | Workers use their own context, not the manager's reader |
| Out-of-order replies | Intentionally slow down one worker | Manager aggregates accurately per partition regardless of order |
| Repository polling | Run manager/workers without a reply channel | Manager confirms status via metadata and times out properly |
| Worker crash before commit | Kill process mid-chunk | DB rolls back properly; restart completes |
| Worker crash after commit | Kill right after write, before reply/metadata update | Output does not duplicate after replay/recovery |
| Manager crash | Kill manager while partitions are still running | Check old workers, JobRepository, controlled restart |
| Broker restart | Restart broker with pending requests | Visible, recoverable errors; never promise delivery beyond config |
| Shared repository outage | Briefly block metadata DB | Workers/manager never silently report success; alerts fire |
| Stale worker on restart | Delay an old worker while a new manager starts | Fencing/ownership prevents overlap |
| Mutated input | Alter manifest/file between runs | Reject unsafe recovery or require reprocessing |
| Partition skew | One shard has 10x data/CPU cost | Identify longest partition and reliable ETA |
| DB throttling | Increase lock latency / exhaust Hikari pool | Backpressure engages without a retry storm |
| Data reconciliation | Compare clean run with failed+restarted run | Identical final business outcome |

Writing only unit tests for `Partitioner.partition(gridSize)` is **insufficient**: you must test workers running in **separate processes**, loading state from JobRepository, committing real transactions, and surviving crashes.

### 16.1. Acceptance invariants

~~~text
Distinct(output.invoice_id) == ExpectedDistinct(source.invoice_id)
No invoice outside approved snapshot is included
No invoice in approved snapshot is missing
Final amount matches independent reference calculation
Restarted run final output == clean-run final output
Each required partition has a verifiable terminal state
No unsafe concurrent old/new worker generation remains active
~~~

Manager `BatchStatus.COMPLETED` is a necessary technical condition, not a substitute for data reconciliation. For side effects outside the DB transaction, verify metrics preventing duplicate dispatches or charges as well.

## 17. When NOT to move a Step to remote JVMs

Do not adopt remote partitioning solely because data volume is large. Consider staying local when:

- The job already meets its SLA with reasonable headroom and straightforward restarts.
- The data source cannot be safely split, or every worker would have to share one mutable cursor.
- The DB/API is already saturated; adding JVMs will not raise completion throughput.
- Workload size does not justify broker, JobRepository polling, deployment, and operational overhead.
- Remote workers cannot be granted secure access to source data and metadata.
- Crash/retry/rolling-upgrade complexity exceeds the team's monitoring and operational capacity.

**Model selection guide:**

| Condition | Model worth trying |
| --- | --- |
| Sequential step is fast enough | Local chunk-oriented step |
| Chunks are independent; reader/processor/writer are thread-safe in one JVM | Multi-threaded step |
| Multiple independent business branches | Parallel steps |
| Input splits into files/ranges; one JVM has sufficient resources | Local partitioning |
| Input is shardable; both reader and workers need to scale across JVMs | **Remote partitioning / remote StepExecution** |
| Centralized reader is fast enough while processing/writing is expensive | Remote chunking |
| Need to run an *entire job* in another process | Remote job launch/orchestrator — not remote partitioning |

A sound architectural decision combines **measured workloads, SLA targets, downstream limits, and a failure recovery plan**—not just pod counts or `gridSize`.

## 18. Common misconceptions

| Claim | Why is it wrong or incomplete? |
| --- | --- |
| "Remote Step is a distinct Spring Batch API." | The phrase describes cross-process execution; the pattern is typically remote partitioning of a StepExecution. |
| "Workers only receive items and write output." | That describes remote chunking; remote partitioning has workers **read data themselves**. |
| "Each remote worker is a JobInstance." | They execute StepExecutions of a job orchestrated by the manager. |
| "Messages carry the entire file or dataset to read." | `StepExecutionRequest` carries execution identity; input ranges live in repository context. |
| "The manager doesn't need a shared JobRepository." | Workers must access metadata for the same JobExecution/StepExecutions. |
| "With a reply queue, updating StepExecution isn't needed." | Metadata is the basis for recovery and status aggregation. |
| "Polling mode requires sending replies." | It relies on JobRepository without needing a reply channel. |
| "`gridSize=100` means 100 worker JVMs." | It is a partitioning hint, not a process or concurrency ceiling. |
| "Spring Batch guarantees external effects happen once." | Restart metadata does not create a distributed transaction across external APIs or other DBs. |
| "You can rename a partition to rerun a failed slice." | Renaming keys breaks matching against prior StepExecution/ExecutionContext records. |
| "`@StepScope` creates one singleton reader across the cluster." | Scope is per StepExecution; each partition gets its own reader and context when configured properly. |
| "A lost reply means the worker never wrote to the DB." | The worker may have committed even though the manager missed the signal. |

## 19. Production readiness checklist

- [ ] Throughput/SLA targets and bottleneck baseline measured from a local implementation.
- [ ] Partitioning strategy is complete, non-overlapping, uses stable names, and targets an immutable snapshot.
- [ ] Manager and workers share a JobRepository with matching schema/prefix/version, proper permissions, and security.
- [ ] `StepExecutionRequest` routes to the right worker Step; `StepLocator` resolves bean names.
- [ ] Explicitly chosen **reply aggregation** or **repository polling**; timeouts, alerts, and recovery configured.
- [ ] Middleware configured with competing consumers, appropriate durability/ACK/retry/DLQ policies, and serialization.
- [ ] Worker readers consume `StepExecutionContext` and checkpoint accurately; singleton processors/writers are thread-safe.
- [ ] Writers enforce transactions/idempotency; out-of-DB side effects have dedicated deduplication.
- [ ] Total DB/API connection budgets calculated across **all worker pods**, not a single JVM.
- [ ] Monitoring tracks per-partition metrics, longest partition, queue lag, stale StepExecutions, and SLA ETA.
- [ ] Passed tests for clean runs, crashes before/after commit, manager crashes, broker restarts, stale workers, and restarts.
- [ ] Runbook avoids arbitrary metadata edits and defines when to reconcile or reprocess.
- [ ] Code/schema rolling-deploy compatibility verified before changing worker versions.

## 20. Self-check questions

1. How does Remote Step execution via remote partitioning differ from remote chunking in where **item reading** happens?
2. Which identifiers does `StepExecutionRequest` need so a worker locates the right metadata?
3. Why must the manager and workers access the same `JobRepository`?
4. What are two ways the manager detects when remote partitions finish? When is polling helpful?
5. If `range-02` is `COMPLETED` while `range-03` is `FAILED`, what does restarting the same JobInstance do under default policy?
6. With `gridSize=32` and only 8 consumer/worker slots, how many worker steps can run concurrently?
7. A remote worker commits data and dies before publishing its reply. Does the timeout prove the worker did nothing?
8. Why does `@StepScope` prevent cursor sharing across partitions yet not guarantee a singleton writer is thread-safe?
9. With 9 worker pods each capping JDBC pools at 12 connections and 1 manager pool of 8 connections, what is the configured connection ceiling from this group?
10. A source table has no index on the partition key column while 10 workers run `BETWEEN` queries simultaneously. What bottleneck is likely?
11. Why is changing `run.id` or partition keys after a failure not a proper restart?
12. Which scenarios should you test to prove crash recovery across broker, workers, and DB?

**Hints:** (1) Workers read their own shards in remote partitioning; the manager reads in remote chunking. (2) Worker step name, JobExecution ID, StepExecution ID. (3) Workers read contexts and update statuses/checkpoints created by the manager. (4) Reply messages or repository polling; polling avoids reply-routing dependencies at the cost of extra reads. (5) Skips completed partitions and reruns incomplete ones if metadata/names stay stable. (6) Around 8, further bounded by listener concurrency and downstream. (7) No—inspect the repository and target output. (8) StepScope isolates per StepExecution; singleton writers can still hold shared state/resources. (9) `9×12+8=116`. (10) Multiple full table scans and I/O/lock pressure. (11) It creates a different JobInstance or breaks checkpoint mapping. (12) Worker crashes before/after commit, duplicate/lost requests, lost replies, manager crashes, stale executions, repository outages, and output reconciliation.

## References

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing / Partitioning](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): manager/worker roles, `PartitionHandler`, `StepExecutionSplitter`, remote StepExecution, and restarts.
- [Spring Batch 5.2 Reference — Spring Batch Integration / Remote Partitioning](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html): wiring remote partitioning, reply aggregation, and JobRepository polling (verify paths for your doc version).
- [Spring Batch 5.2 API — RemotePartitioningManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html): `partitioner`, `gridSize`, `outputChannel`, `inputChannel`, `pollInterval`, and `timeout`.
- [Spring Batch 5.2 API — RemotePartitioningWorkerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningWorkerStepBuilder.html): creating worker steps, `StepExecutionRequestHandler` integration, and replies.
- [Spring Batch 5.2 API — StepExecutionRequest](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/StepExecutionRequest.html): message contract carrying step name, JobExecution ID, and StepExecution ID.
- [Spring Batch 5.2 API — MessageChannelPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/MessageChannelPartitionHandler.html): two ways to collect worker statuses and shared JobRepository requirements.
- [Spring Batch Reference — Configuring a Step for Restart](https://docs.spring.io/spring-batch/reference/step/chunk-oriented-processing/restart.html): checkpoints, `ItemStream`, and restart policies.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, adapters, error channels, and JMS/AMQP integration.

**Bottom line:** In Spring Batch, a **Remote Step across processes** primarily means **remote partitioning**: the manager splits data into `StepExecution`s with stable identities; workers on other JVMs receive `StepExecutionRequest`s, independently read and process their shards, and update a **shared JobRepository**. The system scales safely only when input partitions do not overlap, checkpoints/restarts are reliable, side effects are idempotent, middleware is thoroughly observed, and concurrency is bounded by real database/API capacity.

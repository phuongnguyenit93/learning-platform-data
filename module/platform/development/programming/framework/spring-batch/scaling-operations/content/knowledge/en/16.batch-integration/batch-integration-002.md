# MessageChannelPartitionHandler in Spring Batch Integration

## Lesson objectives

After this lesson, you will be able to explain the role of `MessageChannelPartitionHandler` in **remote partitioning**, configure the work-dispatch flow from manager to workers over Spring Integration, choose an appropriate result-collection strategy, and evaluate risks related to throughput, thread safety, timeouts, retries, and restarts when running Spring Batch with large datasets.

In the **SPRING_BATCH_SCALING_OPERATIONS** module, the goal is to scale Spring Batch according to real-world bottlenecks: multi-threaded steps, parallel steps, partitioning, or distributed processing. `MessageChannelPartitionHandler` is a key component of the **remote partitioning** branch when a single JVM lacks sufficient resources or when workers need to be separated to process multiple partitions concurrently.

> **Version scope:** Java examples target Spring Batch **5.2.x** and a compatible Spring Integration version. APIs differ between Spring Batch 5.x and 6.x; check the Javadoc for your exact version before copying configuration. These examples focus on the partitioning mechanism, so broker connectivity, Spring Batch schema migrations, and application infrastructure are described as deployment prerequisites.

## 1. The problem MessageChannelPartitionHandler solves

Suppose a job needs to reconcile 8 million transactions. A sequential step runs for 4 hours; when increasing thread counts in the same JVM, the database and memory become limiting factors. You can split the transaction set into independent ID ranges or shards, then assign each range to a different worker.

`MessageChannelPartitionHandler` is the `PartitionHandler` implementation in **spring-batch-integration**. This component sits on the **manager** side and performs two tasks:

1. Sends a `StepExecutionRequest` message over a `MessageChannel` to instruct a worker to execute a `StepExecution` created for each partition.
2. Waits for the processing status of the partitions, either by **receiving replies over a channel** or **polling JobRepository**.

Thanks to `MessageChannel`, the manager does not need to know which JVM a worker resides in or whether communication happens over JMS, AMQP, or another transport layer. However, `MessageChannelPartitionHandler` **does not create a broker, does not split data itself, and does not automatically guarantee exactly-once execution**: `Partitioner` creates partitions; Spring Integration adapters connect channels to the transport; `JobRepository` stores state; and write logic must tolerate retries.

### Basic architecture

```mermaid
flowchart TD
    J["Job / Manager Step"] --> P["Partitioner + StepExecutionSplitter"]
    P --> H["MessageChannelPartitionHandler"]
    H --> MC["Request MessageChannel"]
    MC --> B[("Broker / Transport")]
    B --> W1["Worker A: workerStep"]
    B --> W2["Worker B: workerStep"]
    B --> W3["Worker C: workerStep"]
    W1 <--> R[("Shared JobRepository")]
    W2 <--> R
    W3 <--> R
    H -. "Status polling" .-> R
    W1 -. "Optional reply" .-> RC["Reply channel / aggregator"]
    W2 -. "Optional reply" .-> RC
    W3 -. "Optional reply" .-> RC
    RC -.-> H
```

The two dashed arrows represent **two options for collecting results**, not a requirement to use both at the same time.

| Component | Role | Where it runs |
| --- | --- | --- |
| `Partitioner` | Creates non-overlapping `ExecutionContext` entries, e.g. `fromId` and `toId` | Manager |
| `StepExecutionSplitter` | Creates or restores per-partition `StepExecution` instances, accounting for restarts | Manager |
| `MessageChannelPartitionHandler` | Sends requests and waits for partition results | Manager |
| `MessagingTemplate`, request channel | Sends `StepExecutionRequest` into the Spring Integration flow | Manager |
| Broker/transport, inbound adapter | Delivers requests to workers; can distribute across multiple consumers | Infrastructure + worker |
| `StepExecutionRequestHandler` | Looks up `StepExecution` in the repository, resolves the matching `Step`, and executes it | Worker |
| `JobRepository` / `JobExplorer` | Stores and queries job/step status and partition contexts | Manager + workers, shared metadata |
| `ItemReader`, `ItemProcessor`, `ItemWriter` | Executes a full partition with its own transactions and checkpoints | Worker |

**Distinguishing models:** Remote partitioning sends **an entire worker step as the unit of work**; each worker reads, processes, and writes independently. Remote chunking typically reads/chunks on the manager and sends chunks to workers for processing. A multi-threaded step uses multiple threads on a single step in the same process; parallel steps run different logical steps. These mechanisms address different bottlenecks.

## 2. Lifecycle of a partition

1. The job starts `managerStep`. `Partitioner` returns pairs of `partitionName → ExecutionContext`, such as `partition-0 → {fromId: 1, toId: 100000}`.
2. Spring Batch creates child `StepExecution` instances, attaches them to the `JobExecution`, and persists metadata in `JobRepository`.
3. `MessageChannelPartitionHandler` creates a `StepExecutionRequest` containing the worker step name and the corresponding `StepExecution` ID, then sends it to the request channel.
4. The adapter forwards the request to the broker; a worker receives the message from the broker and passes it to its inbound channel.
5. `StepExecutionRequestHandler` uses `JobExplorer` / `StepLocator` to retrieve the step execution and invoke the registered worker step of the same name. The worker uses the partition's `ExecutionContext` to scope its read range.
6. The worker commits chunks and updates step metadata in `JobRepository`. Independent workers may finish at different times.
7. The manager collects results by polling the repository or receiving aggregated replies.
8. The manager determines the aggregated status. One failed partition can cause the manager step and job to fail; when restarting the same `JobInstance`, Spring Batch leverages saved metadata to identify which work needs to re-run.

The `StepExecutionRequest` message is not meant for transporting millions of records. Large data stays at the worker's read source; the message only tells the worker **which step to run with which StepExecution**.

## 3. Two result-collection strategies

| Criterion | Polling JobRepository | Reply channel + aggregation |
| --- | --- | --- |
| How results are received | Manager periodically reads `StepExecution` status from the repository | Workers send resulting `StepExecution`s; Spring Integration aggregates replies |
| Key configuration | `JobExplorer`, `pollInterval`, `timeout`; no reply channel needed | Reply channel, correlation/sequence headers, aggregator, receive timeout |
| Transport complexity | Fewer message flows | Requires a reply flow and matching aggregation mechanism |
| Load on metadata DB | Increases with polling frequency and concurrent jobs | Primarily metadata updates from workers |
| Notable risks | Polling too frequently adds DB load; timing out before workers finish | Lost replies, stripped correlation headers, aggregator holding state too long |
| Best suited when | Simpler setup is preferred; workers already share JobRepository | Messaging infrastructure is solid and explicit reply/event mechanics are needed |

In Spring Batch 5.2.x, `MessageChannelPartitionHandler#setReplyChannel` accepts a `PollableChannel` for the reply path; these APIs may differ in newer versions. When using **polling**, `setTimeout` is how long the manager waits for workers to finish (default -1, meaning unlimited), and `setPollInterval` defaults to 10 seconds. When using **replies**, tune the `MessagingTemplate` receive timeout and aggregator timeout according to actual partition duration. Do not confuse these timeouts with network socket or transaction timeouts.

## 4. Example: remote partitioning with repository polling

Context: each worker processes an ID range of the `payment` table and writes to `processed_payment`. This example chooses repository polling to focus on `MessageChannelPartitionHandler`, rather than presenting full JMS/AMQP configuration.

### 4.1. Infrastructure prerequisites

- Manager and workers run compatible Spring Batch versions and access the **same JobRepository** with the same metadata schema/namespace. Workers must be able to see the `StepExecution` created by the manager.
- `spring-batch-integration`, `spring-integration-core`, and the adapter for your broker (e.g., JMS or AMQP) are present.
- The manager's request channel is connected via an outbound adapter to the work queue; the worker's inbound channel consumes from that queue. Two `DirectChannel` beans in two different JVMs **do not communicate over the network on their own**.
- The worker registers a `Step` bean named **`workerStep`**. Readers/writers and databases required by the worker must be available in the worker process.
- The business DB has an index on `payment.id` and a unique constraint on `processed_payment.payment_id`.

### 4.2. Partitioner generating non-overlapping ID ranges

```java
@Bean
Partitioner paymentPartitioner() {
    return gridSize -> {
        long firstId = 1L;
        long lastId = 1_000_000L; // Illustrative; in practice, derive from a fixed snapshot/dataset.
        long count = lastId - firstId + 1;
        int partitions = Math.max(1, gridSize);
        long width = (count + partitions - 1) / partitions;

        Map<String, ExecutionContext> result = new LinkedHashMap<>();
        for (int i = 0; i < partitions; i++) {
            long from = firstId + i * width;
            if (from > lastId) {
                break;
            }
            long to = Math.min(lastId, from + width - 1);

            ExecutionContext context = new ExecutionContext();
            context.putLong("fromId", from);
            context.putLong("toId", to);
            result.put("partition-" + i, context);
        }
        return result;
    };
}
```

`gridSize` is a **hint** for the number of partitions given to the splitter/partitioner, not the number of workers or active threads. If the partition count differs from the broker consumer count, remaining partitions wait in the queue. In production, lock down the target dataset via `JobParameters` or a corresponding snapshot so a restart does not shift data boundaries and cause duplicates or missed records.

### 4.3. Manager step

This example uses the Spring Batch Integration 5.2.x builder. `@EnableBatchIntegration` provides `RemotePartitioningManagerStepBuilderFactory`, which creates `MessageChannelPartitionHandler` and configures the necessary components.

```java
@Configuration
@EnableBatchIntegration
class ManagerConfig {

    @Bean
    Step managerStep(
            RemotePartitioningManagerStepBuilderFactory builders,
            Partitioner paymentPartitioner,
            @Qualifier("toWorkers") MessageChannel toWorkers) {

        return builders.get("managerStep")
                .partitioner("workerStep", paymentPartitioner)
                .gridSize(8)
                .outputChannel(toWorkers)
                // Do not declare inputChannel: manager polls JobRepository.
                .pollInterval(2_000L)         // 2 seconds
                .timeout(1_800_000L)          // 30 minutes
                .build();
    }

    @Bean
    Job paymentJob(JobRepository repository, Step managerStep) {
        return new JobBuilder("paymentJob", repository)
                .start(managerStep)
                .build();
    }

    @Bean("toWorkers")
    MessageChannel toWorkers() {
        return new DirectChannel();
    }
}
```

`toWorkers` here is only an **internal channel**. An `IntegrationFlow`/outbound adapter must connect that channel to the `batch.partition.requests` queue; workers have an inbound adapter consuming from the same queue. The factory is used to avoid manually configuring the handler and unnecessary aggregators. With repository polling, do not declare an `inputChannel` for replies.

### 4.4. Worker step reading its assigned slice

On the worker side, the builder creates the worker step and the flow receiving `StepExecutionRequest`. `@StepScope` ensures the reader retrieves `fromId` and `toId` from **the corresponding partition's StepExecutionContext** when the step runs, rather than using values from another partition.

```java
@Configuration
@EnableBatchIntegration
class WorkerConfig {

    @Bean
    Step workerStep(
            RemotePartitioningWorkerStepBuilderFactory builders,
            @Qualifier("fromManager") MessageChannel fromManager,
            PlatformTransactionManager transactionManager,
            JdbcPagingItemReader<Long> paymentIdReader,
            ItemWriter<Long> paymentWriter) {

        return builders.get("workerStep")
                .inputChannel(fromManager)
                // No outputChannel needed when manager polls JobRepository.
                .<Long, Long>chunk(500, transactionManager)
                .reader(paymentIdReader)
                .writer(paymentWriter)
                .build();
    }

    @Bean("fromManager")
    MessageChannel fromManager() {
        return new DirectChannel();
    }

    @Bean
    @StepScope
    JdbcPagingItemReader<Long> paymentIdReader(
            DataSource dataSource,
            @Value("#{stepExecutionContext['fromId']}") Long fromId,
            @Value("#{stepExecutionContext['toId']}") Long toId) {

        return new JdbcPagingItemReaderBuilder<Long>()
                .name("paymentIdReader")
                .dataSource(dataSource)
                .selectClause("SELECT id")
                .fromClause("FROM payment")
                .whereClause("WHERE id BETWEEN :fromId AND :toId")
                .sortKeys(Map.of("id", Order.ASCENDING))
                .parameterValues(Map.of("fromId", fromId, "toId", toId))
                .pageSize(500)
                .rowMapper((rs, rowNum) -> rs.getLong("id"))
                .build();
    }
}
```

The example assumes `paymentWriter` is a separate `ItemWriter<Long>` that writes transactionally and is **idempotent** (for example, PostgreSQL `INSERT ... ON CONFLICT (payment_id) DO NOTHING` with a unique key). In a real system, the row mapper, SQL paging, transaction isolation level, indexes, and writer must be benchmarked against representative data; do not use an in-memory counter reader if exact mid-partition restart is required.

> **Example limitations:** Outbound/inbound broker adapters, DataSource/JobRepository configuration, the business writer, and Java imports are omitted. Those depend on the deployment environment. This example shows where the handler fits and how partition info reaches the worker; it is not a runnable application if pasted verbatim.

### 4.5. When should you instantiate MessageChannelPartitionHandler directly?

Builders are usually the easiest option to maintain. When you need deep customization of `MessagingTemplate` or explicit bean lifecycle control, you can instantiate the handler directly:

```java
@Bean
MessageChannelPartitionHandler partitionHandler(
        @Qualifier("toWorkers") MessageChannel toWorkers,
        JobExplorer jobExplorer) {

    MessagingTemplate template = new MessagingTemplate();
    template.setDefaultChannel(toWorkers);
    template.setSendTimeout(10_000L);

    MessageChannelPartitionHandler handler = new MessageChannelPartitionHandler();
    handler.setStepName("workerStep");
    handler.setGridSize(8);
    handler.setMessagingOperations(template);
    handler.setJobExplorer(jobExplorer); // Spring Batch 5.2.x, polling mode.
    handler.setPollInterval(2_000L);
    handler.setTimeout(1_800_000L);
    return handler;
}
```

With manual configuration, attach this bean to `new StepBuilder("managerStep", jobRepository).partitioner("workerStep", partitioner).partitionHandler(partitionHandler).build()`. Do **not** call `partitionHandler(...)` on `RemotePartitioningManagerStepBuilder`: that specialized builder creates its own `MessageChannelPartitionHandler`, and the setter for an external handler throws `UnsupportedOperationException` in Spring Batch 5.2.x.

## 5. How does using a reply channel differ?

In reply mode, workers send completed `StepExecution` instances back to the manager. A Spring Integration aggregator groups responses by correlation/sequence metadata and forwards the **list of results** to the reply channel where the handler is waiting.

```mermaid
sequenceDiagram
    participant M as Manager handler
    participant Q as Request queue
    participant W as Worker
    participant A as Reply aggregator
    M->>Q: StepExecutionRequest #1, #2, #3
    Q->>W: Distribute requests
    W-->>A: StepExecution #2 (reply)
    W-->>A: StepExecution #1 (reply)
    W-->>A: StepExecution #3 (reply)
    A-->>M: Aggregated List of StepExecution
```

Key configuration points to cover completely:

1. The manager has a request channel and a reply channel of the type expected by your API version; the handler receives the aggregated replies.
2. Workers have an inbound request adapter and an outbound reply adapter.
3. The aggregator knows how to **correlate** replies from the same execution and when to release the group, including when replies fail or go missing.
4. `MessagingTemplate` and the aggregator have timeouts long enough for p95/p99 partition execution times, plus a group-expiry cleanup strategy.
5. The transport must preserve metadata required for correlation (especially `correlationId`, `sequenceNumber`, and `sequenceSize` across JMS/header mappers when required by your Spring Integration version). Test reply routing even when multiple `JobExecution` instances run concurrently.

In Spring Batch 5.2.x, manual configuration can call `handler.setReplyChannel(PollableChannel)` and configure a Spring Integration aggregator calling the handler's `aggregate(List<?>)` method. Do not wire individual replies directly into the channel where the handler expects the aggregated list. Avoid reusing a single handler/reply-channel instance without distinguishing between concurrent runs; per the 5.x Javadoc, scoping the handler to step/job scope reduces the risk of mixing replies.

If there is no specific requirement for reply events, repository polling is usually an easier starting point to control: it reduces the number of moving parts to maintain while using metadata already required for restarts.

## 6. Thread safety, performance, and resource limits

**Each partition corresponds to a separate StepExecution**, but that does not automatically make every bean thread-safe. Singleton beans sharing mutable state (buffers, mutable caches, cursors, legacy `SimpleDateFormat`, etc.) across workers or threads can introduce race conditions. Use `@StepScope` for stateful per-partition readers, ensure `ExecutionContext` is not shared carelessly, and size transactions and connection pools properly.

To choose concurrency, measure **end-to-end time**, not just CPU time:

| Signal | How to interpret | Common action |
| --- | --- | --- |
| Low worker CPU, long queue | Workers lack consumers or are waiting on I/O | Increase workers/consumers carefully; inspect DB |
| High worker CPU, spare DB headroom | Worker computation is the bottleneck | Add more workers or optimize processor |
| DB connection pool full, p95 query latency rising | DB is saturated; more workers only increase contention | Lower concurrency, tune SQL/indexes and pool size |
| Large variance in partition durations | Uneven data split or data skew | Use histogram/shard-based partitioner to reduce size skew |
| Broker lag rising despite low CPU/DB | Slow transport, producer/consumer, or acks | Measure message send, queue, prefetch, and consumers |
| Manager polling too often, high metadata DB load | Polling consumes heavy I/O on JobRepository | Increase `pollInterval` reasonably, cap concurrent jobs |

**Capacity example:** With 8 partitions and only 3 worker consumers, only about 3 partitions run concurrently; `gridSize=8` does not spin up 8 JVMs. If each worker holds up to 5 DB connections, 10 workers can require up to 50 connections on top of the manager and other apps. Do not increase `gridSize`, consumer count, chunk size, and pool size all at once without measuring each change.

Tuning principles:

- Start with relatively balanced partitions, large enough that messaging overhead is small compared to processing time.
- Choose `chunkSize` based on transaction latency, memory, and rollback cost; overly large chunks make retries expensive.
- Set timeouts longer than the longest expected duration **with a safety margin**, and monitor alerts as runs approach the threshold.
- Use indexes matching partition bounds and sort keys; verify execution plans to avoid repeated full scans.
- Monitor read/write/skip/retry counts, commit times, queue lag, active workers, partition duration, DB connection counts, restart rates, and final outcomes of each `StepExecution`.

## 7. Retry, restart, and incident handling

Spring Batch persists metadata for **controlled restarts**, but restartability does not mean transport and side effects are guaranteed to be exactly-once.

| Incident | Symptom | How to handle |
| --- | --- | --- |
| Message never reaches a worker | Partition makes no progress; manager may time out | Inspect queue, adapter, and deadlines; distinguish dispatch failure from slow execution before restarting |
| Worker dies mid-chunk | Uncommitted transaction rolls back; metadata may show step incomplete | Ensure shared JobRepository; restart according to job policy |
| Worker commits but reply is lost | Business data is written but manager never receives the reply | Poll metadata to reconcile; writer must be idempotent if message is redelivered |
| Broker delivers duplicate request | Same `StepExecutionRequest` may be received twice | Prevent duplicate side effects via unique keys/idempotency; control consumer/concurrency |
| Mismatched `workerStep` name | Worker cannot find the step to execute | Align names across `partitioner(...)`, handler, and worker `Step` bean |
| Manager times out while worker is still running | Manager fails while worker may still be writing | Verify metadata and transaction state before restarting; avoid overlapping job runs |
| One partition is much larger than others | Other workers sit idle while job remains unfinished | Adjust partitioning strategy; inspect data distribution and shard sizes |

For resilient error handling, apply all of the following layers together:

- **Business idempotency:** write by unique business key, upsert, or check state before applying effects. For external APIs, use idempotency keys or an appropriate outbox/inbox pattern.
- **Checkpointing:** prefer `ItemStream` readers/writers that save state via `ExecutionContext` across commits; remember metadata must commit in the proper transaction.
- **Bounded retries:** retry transient errors (deadlocks, transient network errors) with backoff; do not infinitely retry invalid data errors.
- **Identity-preserving restarts:** use the same identifying `JobParameters` when restarting a failed `JobInstance`; passing new parameters creates a new instance, risking duplicate processing if writers are not idempotent.
- **Operational coordination:** define procedures for draining queues, stopping workers cleanly, preventing two managers from processing the same logical dataset concurrently, and preserving metadata across deployments.

## 8. How to verify before production

Run a verifiable reconciliation test—for example, 1 million IDs split into 8 partitions. Reconcile the output dataset by business key against the input dataset, rather than relying solely on `BatchStatus=COMPLETED`.

1. **Exact range coverage:** every record falls in exactly one `fromId..toId` range with no boundary gaps and no overlaps; also test empty sets and non-contiguous IDs.
2. **Restart:** kill a worker mid-chunk and restart the failed job; already-completed partitions must not be miswritten, and re-run partitions must not produce duplicates.
3. **Duplicates/reordering:** simulate duplicate messages, out-of-order replies, or dropped replies; verify handling behavior, timeouts, and recovery steps.
4. **Load:** scale up workers step by step while tracking DB pool usage, CPU, queue lag, and latency; stop scaling when throughput stops improving.
5. **Isolation:** run two jobs with different parameters concurrently and verify correlation/replies and data do not cross-contaminate.
6. **Broker deploy/restart:** verify ack/redelivery policies, in-flight states, and resumability after service restarts.

Production warning signs to alert on include: `StepExecution` stuck longer than p99, continuously growing queue lag, timeouts, abnormal retry/skip counts, and discrepancies between total processed/written records across partitions.

## 9. When to choose MessageChannelPartitionHandler?

| Need | Appropriate choice |
| --- | --- |
| Step has thread-safe reader/writer and single-JVM resources suffice | Start with a multi-threaded step if appropriate |
| Different stages can run independently | Parallel steps |
| Split one step into partitions inside a single JVM | `TaskExecutorPartitionHandler` |
| Run workers on separate JVMs/machines, each reading and writing its partition | **`MessageChannelPartitionHandler` / remote partitioning** |
| Keep reading on the manager and ship chunks to workers | Remote chunking |

`MessageChannelPartitionHandler` is especially valuable when I/O or data can be cleanly partitioned, each worker needs full ownership of running a step, and infrastructure already provides a broker and shared JobRepository. If the real bottleneck is a single database, adding more workers can **slow the job down** due to connection contention, locking, and I/O. Scaling decisions should be based on before-and-after measurements.

## References

- [Spring Batch 5.2.x API — MessageChannelPartitionHandler](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/MessageChannelPartitionHandler.html): setters and result-collection mechanisms.
- [Spring Batch 5.2.x API — RemotePartitioningManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningManagerStepBuilder.html): configuring the manager with the builder.
- [Spring Batch 5.2.x API — RemotePartitioningWorkerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/partition/RemotePartitioningWorkerStepBuilder.html): configuring the worker.
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): remote partitioning, transport, reply aggregation, and deployment architecture.

**Key takeaway:** The handler only coordinates `StepExecution` instances over channels. The quality of a distributed system depends on data partitioning design, resource limits, JobRepository state, idempotent writes, and restart verification procedures.

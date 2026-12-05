# Manager and Remote Workers in Spring Batch Remote Chunking

## 1. Context: Why Separate the Manager and Workers?

In Spring Batch, a standard `chunk-oriented Step` reads data with an `ItemReader`, processes it with an `ItemProcessor`, and writes it with an `ItemWriter` within the same application. When processing or writing is CPU-intensive, involves slow external service calls, or requires dedicated resources, increasing the number of threads within the same JVM may not be enough. **Remote Chunking** separates reading and orchestration from processing and writing so that multiple independent processes can handle chunks concurrently.

This is one option in the `SPRING_BATCH_SCALING_OPERATIONS` module: scaling Spring Batch for large data volumes while measuring bottlenecks, controlling resources, ensuring concurrency safety, and designing operable retry/restart behavior. Remote Chunking is typically a good fit when **processing each item is significantly heavier than reading and distributing items**.

For example: a job reads 480,000 invoice records, evaluates complex pricing rules, calls a tax calculation service, and writes the results. Reading the invoice list is relatively fast, whereas processing each invoice takes substantial time. One manager reads and sends batches of 200 invoices over a queue; four independent workers receive these batches, perform the calculations, and write the results.

After this lesson, you should be able to clearly distinguish the responsibilities of both sides, understand the request/reply flow, configure the basic structure, and evaluate common failure points when distributing chunks.

## 2. Overall Architecture

```mermaid
flowchart LR
    A[Input DB / File] --> MR
    subgraph Manager["Manager: Spring Batch Job / Step"]
        MR["ItemReader + ChunkProvider"]
        MW["ChunkMessageChannelItemWriter"]
        RC["Receive ChunkResponse / update StepExecution"]
        MR --> MW
    end
    MW --> RQ[("Request queue")]
    RQ --> W1["Worker 1: Processor + Writer"]
    RQ --> W2["Worker 2: Processor + Writer"]
    RQ --> WN["Worker N: Processor + Writer"]
    W1 --> OUT[("Output DB / Service")]
    W2 --> OUT
    WN --> OUT
    W1 --> PQ[("Reply queue")]
    W2 --> PQ
    WN --> PQ
    PQ --> RC
    RC -. progress status .-> JR[("JobRepository")]
```

The two queues in the diagram are **physical communication channels** backed by a message broker, such as JMS. Spring Integration provides the `MessageChannel` beans and channel adapters that connect Java code to the broker. Workers are deployed as independent processes that can be scaled up or down based on load.

| Component | Owns Responsibility | Should Not Take On |
| --- | --- | --- |
| **Manager** | Launches the Job/Step, reads input, creates chunks, sends `ChunkRequest`, receives `ChunkResponse`, and tracks `StepExecution` and job state in `JobRepository`. | Performing all the heavy computation meant to be offloaded to workers. |
| **Remote worker** | Receives a chunk, invokes `ItemProcessor` (if configured) and `ItemWriter`, and sends success/failure replies back to the manager. | Independently reading the entire input source or launching a separate Job/Step per chunk. |
| **Message broker** | Stores/routes requests and replies, distributes requests across consumers, and supports ack/redelivery and load buffering per configuration. | Replacing application-level idempotency logic or guaranteeing atomic DB-and-message transactions. |
| **JobRepository** | Stores metadata for `JobExecution`, `StepExecution`, and `ExecutionContext` of the manager-orchestrated job. | Tracking each worker as an independent `StepExecution` by default. |

**Key distinction:** a remote worker in Remote Chunking is typically a **chunk-processing message listener**, not an independent Spring Batch Step. In Remote Partitioning, each worker typically executes a Step with its own data slice/`ExecutionContext`.

## 3. Lifecycle of a Chunk

Suppose `chunkSize = 200` and three workers are consuming requests from the same queue.

1. **Manager initializes the step:** `JobLauncher` starts the job; the manager creates a `StepExecution` and restores `ItemReader` state from `ExecutionContext` if this is a valid restart.
2. **Manager reads items:** `ItemReader` returns up to 200 records one by one; `ChunkProvider` groups them into a chunk. Reading remains centralized on the manager.
3. **Manager dispatches the request:** `ChunkMessageChannelItemWriter` packages the chunk into a `ChunkRequest` containing step/chunk identification metadata and sends it to the request channel/broker. The manager can continue reading and sending the next chunk while the previous one is still being processed.
4. **A worker receives the request:** with a competing-consumers queue model, each request delivery typically reaches one consumer at a time; the broker may redeliver it if processing or acknowledgment fails.
5. **Worker processes the chunk:** `RemoteChunkingWorkerBuilder` builds a handler that invokes `ItemProcessor` and `ItemWriter` on the received items. Database writes or external service calls happen on the worker side.
6. **Worker sends the result:** the worker sends a `ChunkResponse` to the reply channel, including the outcome and step statistics contributions. How the broker acks/commits depends on adapter, listener container, and transaction configuration.
7. **Manager aggregates results:** responses are correlated to the matching request/step; the manager updates metrics and handles errors. The step completes properly only when reading has finished **and** the required results have been processed according to the framework's mechanism.

Example distribution timeline (completion order may differ from dispatch order):

| Time | Manager | Worker A | Worker B | Worker C |
| --- | --- | --- | --- | --- |
| T1 | Sends C1, C2, C3 | Receives C1 | Receives C2 | Receives C3 |
| T2 | Continues sending C4 | Processing C1 | Completes C2, sends reply | Processing C3 |
| T3 | Receives reply C2, sends C5 | Completes C1, sends reply | Receives C4 | Completes C3, sends reply |
| T4 | Aggregates replies | Receives C5 | Continues processing | Ready for another chunk |

Do not assume replies arrive in order or that every request is delivered exactly once. Reply correlation and write logic must tolerate latency, redelivery, and late-arriving responses.

### Key Objects

- `ChunkRequest<T>`: carries the list of items and contextual metadata required for a worker to process them.
- `ChunkResponse`: reflects the chunk processing outcome so the manager can aggregate progress and failures.
- `ChunkMessageChannelItemWriter`: a specialized writer on the manager side that sends requests and receives results; it is **not** the writer that writes business tables.
- `RemoteChunkingManagerBuilder`: configures the manager step in Spring Batch 6.1+.
- `RemoteChunkingWorkerBuilder<I, O>`: configures the `IntegrationFlow` for a worker with a processor, writer, and two message channels.
- `MessageChannel` with JMS/AMQP adapters: bridges Spring Integration flows with the physical broker; Java channel objects in two JVMs are **not** the same shared object.

## 4. Configuring the Manager and Worker

The examples below illustrate the **Spring Batch 6.1** API. Assume `InvoiceInput`, `InvoiceResult`, `ItemReader`, `ItemProcessor`, `ItemWriter`, and the corresponding channel/broker beans already exist. The snippets focus on the wiring between manager and workers rather than a full copy-paste-runnable application.

### 4.1. Manager Side: Read, Send, and Receive Results

```java
@Configuration
public class InvoiceManagerConfig {

    @Bean
    Step invoiceManagerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InvoiceInput> invoiceReader,
            @Qualifier("managerRequests") MessageChannel requests,
            @Qualifier("managerReplies") SubscribableChannel replies) {

        return new RemoteChunkingManagerBuilder("invoiceManagerStep", jobRepository)
                .outputChannel(requests)   // ChunkRequest -> broker
                .inputChannel(replies)     // ChunkResponse <- broker
                .<InvoiceInput, InvoiceResult>chunk(200)
                .reader(invoiceReader)
                .transactionManager(transactionManager)
                .build();
    }
}
```

Here:

- `reader` exists only on the manager; it defines the input scope and read state used for restart.
- `chunk(200)` limits the number of items in one request. This is the distribution unit size, **not** the number of workers.
- `outputChannel` sends requests, and `inputChannel` receives replies. The message-sending writer is already configured by the builder; do not replace it with a business writer in the manager step.
- `transactionManager` is explicitly specified when the reader requires transactional resources. It **does not create** an automatic distributed transaction spanning the manager, broker, and worker database.
- The job containing this step is still declared and launched on the manager using standard Spring Batch mechanisms.

### 4.2. Worker Side: Receive, Process, and Reply

```java
@Configuration
public class InvoiceWorkerConfig {

    @Bean
    IntegrationFlow invoiceWorkerFlow(
            @Qualifier("workerRequests") MessageChannel incomingRequests,
            @Qualifier("workerReplies") MessageChannel outgoingReplies,
            ItemProcessor<InvoiceInput, InvoiceResult> invoiceProcessor,
            ItemWriter<InvoiceResult> invoiceWriter) {

        return new RemoteChunkingWorkerBuilder<InvoiceInput, InvoiceResult>()
                .inputChannel(incomingRequests)
                .itemProcessor(invoiceProcessor)
                .itemWriter(invoiceWriter)
                .outputChannel(outgoingReplies)
                .build();
    }
}
```

The worker runs as an independent Spring application, registering listeners via Spring Integration. Multiple worker replicas can use the same configuration and the same request queue to share load. In a basic Remote Chunking setup, **workers do not need access to the manager's `JobRepository`**. If business logic must access a target database, each worker still needs its own `DataSource` and appropriate transaction management.

`ItemProcessor` should be stateless across invocations; `ItemWriter` should write using business keys that prevent duplicates. If a single worker JVM processes multiple requests concurrently, every shared bean inside the worker must be safe under the actual concurrency level.

### 4.3. Wiring Channels to the Broker

Declaring `MessageChannel` beans alone only creates connections **within a single process**. For true remote execution, you need channel adapters to the request/reply queues. Illustrative flow wiring (JMS):

```text
Manager JVM:
  managerRequests (DirectChannel) -> JMS outbound -> queue "batch.rc.requests"
  queue "batch.rc.replies" -> JMS inbound -> managerReplies (DirectChannel in 6.1)

Worker JVM (each replica):
  queue "batch.rc.requests" -> JMS inbound -> workerRequests (DirectChannel)
  workerReplies (DirectChannel) -> JMS outbound -> queue "batch.rc.replies"
```

A reply-receiving adapter on the manager in recent Spring Integration versions needs to propagate correlation headers. For example:

```java
@Bean
IntegrationFlow repliesFromJms(
        ConnectionFactory connectionFactory,
        @Qualifier("managerReplies") MessageChannel managerReplies) {

    return IntegrationFlow
            .from(Jms.messageDrivenChannelAdapter(connectionFactory)
                    .destination("batch.rc.replies")
                    .headerMapper(new DefaultJmsHeaderMapper(
                            "correlationId", "sequenceNumber", "sequenceSize")))
            .channel(managerReplies)
            .get();
}
```

An easy-to-miss detail is `correlationId`, `sequenceNumber`, and `sequenceSize`. If the JMS header mapper on the **reply-receiving** side does not preserve the headers relied upon by reply aggregation, the manager may wait indefinitely or fail correlation. Make sure the headers used by your Spring Batch/Spring Integration configuration are preserved end-to-end across serialization, sending, receiving, and deserialization. Choose the header mapping configuration according to your library version and security requirements, avoiding exposing all headers unnecessarily.

A production application also needs `ConnectionFactory` configuration, durable queues, reliable message converters for `ChunkRequest`/`ChunkResponse`, broker permissions, message size limits, listener concurrency, and retry/ack policies. Use consistent message broker settings and serializers across manager and workers.

### 4.4. API Differences Across Spring Batch Versions

| Version | How to Create the Manager Step | Typical Reply Channel |
| --- | --- | --- |
| Spring Batch 5.2 / 6.0 | `RemoteChunkingManagerStepBuilderFactory.get("stepName")`, then `chunk(...).reader(...).outputChannel(...).inputChannel(...)`. | `PollableChannel`, typically `QueueChannel`. |
| Spring Batch 6.1+ | `new RemoteChunkingManagerBuilder("stepName", jobRepository)`; configure channels first, then `chunk(...)` returns the standard step builder. | `SubscribableChannel`, e.g. `DirectChannel`. |

The legacy factory/builder API is deprecated in 6.1 and scheduled for removal in 7.0. Do not mix 5.x reply-handling configuration with 6.1 manager snippets. Always verify API signatures against your actual dependencies; the Worker Builder continues to serve the purpose of constructing an `IntegrationFlow`.

## 5. Transaction Boundaries, Retry, and Restart

Remote Chunking has at least three distinct scopes to consider separately: **manager read progress**, **broker message delivery**, and **worker business side effects**. A single local Spring Batch transaction does not automatically span all three.

### 5.1. Why Can Duplicate Processing Happen?

Consider this sequence of events:

1. A worker receives chunk C17 containing invoice H101 and successfully writes it to the target DB.
2. The worker crashes before the manager receives the reply or before the broker records a successful ack.
3. The broker redelivers C17, or the manager restarts and generates equivalent work.
4. If the writer only executes `INSERT` without a deduplication key, H101 is written twice or triggers a unique constraint error.

Therefore, **at-least-once delivery + idempotent processing** is a safer design assumption than a generic "exactly once" promise. One implementation approach:

```sql
-- Illustrative example: one unique result per invoice/pricing version.
CREATE TABLE invoice_results (
    invoice_id       BIGINT NOT NULL,
    pricing_version  VARCHAR(40) NOT NULL,
    amount           DECIMAL(18, 2) NOT NULL,
    processed_at     TIMESTAMP NOT NULL,
    PRIMARY KEY (invoice_id, pricing_version)
);
```

The writer can perform an `UPSERT` by `(invoice_id, pricing_version)` inside a DB transaction; if external side effects involve sending emails, processing payments, or calling non-idempotent APIs, you need appropriate business keys/idempotency keys, a dedup table, or a transactional outbox. A deduplication key based on a **stable business identifier** is usually more useful than one tied solely to a single run's ID, because a job restart can create a new execution.

### 5.2. Handling Failures at Each Point

| Failure | Symptom | Mitigation Approach |
| --- | --- | --- |
| Manager loses broker connection | Requests fail to send; step fails or waits depending on configuration. | Retry with backoff for transient errors, track outstanding request counts, and keep reader state consistent with restart behavior. |
| Worker dies before write/ack | Requests back up or get redelivered by the broker. | Persistent queues, bounded redelivery, proper transaction/ack settings; scale workers or fix infrastructure issues. |
| Worker wrote DB but reply is lost | Manager does not see completion even though business side effects occurred. | Idempotent writer; monitor reply timeouts and reconcile with target DB before rerunning. |
| A malformed input item | A chunk may fail repeatedly and get stuck in the request queue. | Separate business errors from transient errors, apply retry/skip in the right place, and persist failed records with root causes for investigation. |
| Late or mismatched reply | Manager waits too long, hits correlation errors, or cannot complete the step. | Preserve correlation headers/IDs, configure controlled timeouts, and do not arbitrarily discard late replies. |
| Target DB overloaded | Workers queue up, timeouts, lock contention. | Reduce listener concurrency or chunk size, size connection pools appropriately, and optimize batch writes and indexes. |

Simply setting `retryLimit` on the manager and assuming every `ItemWriter` failure on a remote worker will be retried under the exact same policy is insufficient. You must identify where exceptions occur, how the handler/broker reports errors or redelivers messages, how the manager receives failures, and test retry/skip rules against your **actual dependency versions**.

### 5.3. Restart Does Not Mean Resuming Every Worker Call Exactly

`JobRepository`/`ExecutionContext` helps the manager track checkpoints and step state. By default, workers do not own input-reading checkpoints or their own `StepExecution`. On restart, chunks that were sent but not yet acknowledged may become candidates for redelivery or reconciliation depending on failure timing and transaction configuration.

A reliable restart design requires all of the following:

- The reader persists and restores its read position using the appropriate `ItemStream`/`ExecutionContext` mechanism.
- The broker has verified durability, ack, redelivery, and dead-letter queue policies.
- The writer is idempotent or backed by external side-effect reconciliation.
- Job/step/chunk identifiers are tracked so retries of the same request can be distinguished from re-runs of business data.
- Failure tests are executed for killing the manager, killing a worker after DB commit, dropping replies, and disconnecting the broker.

## 6. Thread Safety and Resource Limits

Adding more workers does not automatically parallelize the manager's reading phase. With Remote Chunking, the manager typically remains a **single centralized reader**. If `ItemReader` can read only 600 items/second, the overall system is unlikely to exceed that rate even if the worker pool can process 2,000 items/second.

On the worker side, a single JVM may run multiple concurrent listener consumers or run one consumer across multiple replicas. Choose `ItemProcessor`, `ItemWriter`, `DataSource`, and HTTP client beans that are safe for the configured concurrency level. Avoid holding per-chunk mutable state in singleton beans when multiple messages are processed concurrently.

Limits to measure together:

| Layer | Bottleneck Sign | Metrics to Watch |
| --- | --- | --- |
| Manager reader | Workers are idle, request queue is often empty. | Items/s read, DB read latency, query execution time, and fetch size. |
| Broker | Requests pile up or replies arrive slowly. | Queue depth, oldest message age, publish/consume rate, redeliveries, and DLQ count. |
| Worker CPU / external service | Request queue grows, workers are saturated. | Chunk processing time p50/p95/p99, CPU usage, API latency, and timeouts. |
| Target DB | Worker CPU is low yet writes are very slow. | Connection pool usage, wait time, commit latency, locks, deadlocks, and disk I/O. |
| Manager reply | Workers finish processing but the step stays open. | Outstanding request count, reply lag, correlation errors, and timeouts. |

### Initial Capacity Sizing Example

With 480,000 items and `chunkSize = 200`, there are roughly **2,400 requests** (assuming full chunks and no retries). Suppose one worker processes a chunk in 0.8 seconds on average and four workers run in parallel:

```text
Theoretical worker capacity ≈ 4 × 200 / 0.8 = 1,000 items/second
Actual throughput ≤ min(reader, broker, workers, target DB, dependent services)
```

If the manager can read at most 600 items/second, scaling from four to eight workers is unlikely to improve throughput. Conversely, chunks that are too small increase message and transaction overhead; chunks that are too large increase payload size, memory footprint, retry latency, and the number of items reprocessed on chunk failure.

Benchmark across chunk sizes (e.g., 50, 200, 500) and worker counts (1, 2, 4, 8) using realistic data. Observe both throughput and tail latency, redelivery count, message size, and DB/broker load; choose the configuration based on the real bottleneck.

## 7. Operating Manager and Workers Safely

A practical deployment workflow:

1. **Start messaging infrastructure:** create request/reply queues, configure durable/persistent messages where needed, retry/backoff, DLQ, retention, and access control/TLS.
2. **Deploy workers first:** verify consumers are connected to the broker, serializers and message versions are compatible, and the target DB/APIs are ready.
3. **Launch the manager:** run only one valid manager for a given `JobInstance`/`JobExecution` so two processes do not accidentally read and re-dispatch the same input set.
4. **Observe end-to-end:** emit structured logs with `jobExecutionId`, `stepExecutionId`, chunk/request ID, message ID, worker instance, and retry attempt; propagate these IDs into distributed tracing where appropriate.
5. **Scale with limits:** cap worker/consumer counts based on external service quotas, DB connection pools, and broker bandwidth, and monitor marginal gains as replicas increase.
6. **Stop/restart systematically:** manage in-flight requests, acks, reply timeouts, and reconcile committed side effects before restarting a job.

Do not log raw payloads containing sensitive data; identifiers and counters are usually sufficient for diagnostics. If write output depends on item ordering, multiple workers can break that order: partition processing by key, add ordering mechanisms, or choose a different pattern.

### Recommended Integration Test Scenarios

| Scenario | What to Verify |
| --- | --- |
| 1 worker, small dataset | Accurate results, expected read/write counts, job completes successfully. |
| 3–4 workers, varying chunk speeds | All chunks are aggregated despite out-of-order replies; no missing or duplicate output records. |
| Kill worker after DB commit before reply | Redelivery/restart produces no duplicate business side effects. |
| Disconnect broker while manager is sending | Job reflects a proper error/waiting state; recovery loses no chunks. |
| Reply missing `correlationId` or arriving late | System detects the error, alerts, and does not falsely report completion. |
| Continuously failing record (poison message) | Bounded retries, routed to DLQ/diagnostic log, no infinite loop. |
| Double the worker count | Actual throughput increases when workers are the bottleneck; otherwise identify the true limiting resource. |

## 8. When to Choose Remote Chunking?

| Pattern | Distribution Unit | Where Is Data Read? | Consider When |
| --- | --- | --- | --- |
| Multi-threaded Step | Work across multiple threads in the same JVM. | In the same process. | You need higher concurrency with simple infrastructure and thread-safe components. |
| Parallel Steps | Independent Steps/flows. | Per Step. | You have independent business stages that can run concurrently. |
| **Remote Chunking** | **Chunk containing already-read items.** | **Centralized reading on manager.** | `processor/writer` is heavy, input reading is fast, and you want to scale workers independently. |
| Remote Partitioning | A partition and `StepExecution` on a worker. | Each worker reads its assigned input slice. | The bottleneck is read/write I/O, and input can be split by range/key/file. |

**Selection rule:** if the manager reads input too slowly, Remote Chunking will not eliminate that bottleneck; consider partitioning or optimizing the reader. If the cost of sending data over the broker exceeds processing time, local processing may be more efficient. If business side effects are neither idempotent nor reconcilable, solve reliability before distributing load.

## 9. Key Takeaways

The manager owns **reading, chunking, sending requests, receiving replies, and orchestrating progress**. Remote workers own **processing and writing results for received chunks**; they do not become separate Spring Batch Steps by default. The broker enables load distribution while introducing boundaries around messaging, transactions, ordering, and replies. A sound Remote Chunking architecture must pair bottleneck measurement with idempotent writers, correlation header configuration, tested retry/restart behavior, and concurrency limits matched to real resources.

### References

- [Spring Batch 6.1 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/scalability.html)
- [Spring Batch 6.1 — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html)
- [API `RemoteChunkingManagerBuilder` (6.1)](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerBuilder.html)
- [API `RemoteChunkingWorkerBuilder` (6.1)](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html)
- [API `RemoteChunkingManagerStepBuilder` (5.2)](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html)

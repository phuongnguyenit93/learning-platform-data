# Replacing ItemWriter with a Message Writer

## 1. Objective and Context

In the **Remote Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we want to process large workloads across multiple processes/machines without forcing the manager to perform resource-intensive processing and writing itself. In a standard chunk-oriented step, `ItemWriter` writes results directly to a target file, database, or service. In **remote chunking**, the `ItemWriter` on the **manager** is replaced by a **message writer**: it dispatches **entire chunks of items** over a messaging system to workers; the workers use real business `ItemProcessor` and `ItemWriter` components to transform and persist the results.

After this lesson, you will be able to:

- Explain accurately **where the writer is replaced** and **where the business writer still lives**.
- Understand the flow of `ChunkRequest`, `ChunkResponse`, and replies from workers.
- Configure the manager with `RemoteChunkingManagerStepBuilder` and workers with `RemoteChunkingWorkerBuilder` in Spring Batch 5.2.
- Distinguish successful message dispatch from **a chunk being successfully processed and committed by a worker**.
- Design reliable send/receive channels, queue limits, idempotency, retry/restart, and bottleneck monitoring.
- Choose between remote chunking, multi-threaded steps, parallel steps, and partitioning based on actual read/process/write costs.

> **Keep in mind first:** In remote chunking, the manager **still reads and assembles chunks**; the **message writer replaces the writer on the manager**. Workers are where business processing and writing occur. This approach improves throughput only when the offloaded work on workers is heavy enough to outweigh serialization, broker, network, and reply costs; if the manager's reader is already the bottleneck, adding workers will rarely help.

## 2. How Does a Standard Step Differ from Remote Chunking?

### 2.1. Single-Process Step

```text
ItemReader -> ItemProcessor -> ItemWriter -> Database/File
             (same step)
```

The framework reads items, groups them into chunks, calls the processor and writer, and manages step transactions and metadata. When raising concurrency inside the same step via `TaskExecutor`, shared components must guarantee thread safety; if the reader or writer holds unsafe state, you must protect it or choose another pattern.

### 2.2. Remote Chunking

```mermaid
flowchart LR
    subgraph M["Manager process"]
        R["ItemReader"] --> C["Chunk builder"]
        C --> MW["ChunkMessageChannelItemWriter"]
        REPLIES["Reply channel"] --> AG["Aggregate results / StepExecution"]
    end
    MW --> REQ["Request broker / queue"]
    REQ --> W1["Worker 1: ItemProcessor + ItemWriter"]
    REQ --> W2["Worker 2: ItemProcessor + ItemWriter"]
    REQ --> W3["Worker 3: ItemProcessor + ItemWriter"]
    W1 --> RESP["Response broker / queue"]
    W2 --> RESP
    W3 --> RESP
    RESP --> REPLIES
```

Overall flow:

1. The manager calls `ItemReader.read()` to fetch source data and groups items into a chunk.
2. Instead of calling a writer that writes straight to target tables, the manager calls `ChunkMessageChannelItemWriter.write(chunk)`.
3. The message writer creates a chunk processing request and sends it to the **request channel** wired to middleware such as JMS or AMQP.
4. A worker receives the request, runs `ItemProcessor` logic (if any), calls the business `ItemWriter`, and generates a **reply** containing the processing outcome.
5. The manager receives and aggregates replies, updates progress, and completes the step once relevant chunks are handled or reports failure per configuration.

**The manager does not wait for each chunk to finish before reading/sending the next chunk** in remote chunking implementations. However, the manager **must track results and wait for outstanding replies** before the overall step can be considered successful. Delivering a request to the broker **does not mean** the data has been durably persisted on the worker.

### 2.3. Two Writers with Different Roles

| Location | Component | Responsibility | Writes Business Data? |
| --- | --- | --- | --- |
| Manager | `ChunkMessageChannelItemWriter<T>` | Packages and sends chunks, collects/aggregates processing results | **Not directly** |
| Worker | Real `ItemWriter<O>`, e.g. `JdbcBatchItemWriter<O>` | Writes processed data to target database/file/service | **Yes** |

Do not misread "replace `ItemWriter`" as "there is no `ItemWriter` anymore." The replacement happens only on the **manager side**: the real writer moves to the worker. If processing via `ItemProcessor` is needed, the standard structure places the processor on the worker alongside the business writer.

## 3. What Does the Message Writer Actually Do?

Spring Batch Integration provides the class:

```java
org.springframework.batch.integration.chunk.ChunkMessageChannelItemWriter<T>
```

This component implements `ItemWriter<T>` and performs a specialized role in place of a direct data writer. In the remote chunking flow, the key components to know are:

| Component | Purpose |
| --- | --- |
| `ChunkMessageChannelItemWriter<T>` | Dispatches chunk requests, tracks responses, and supplies results for manager aggregation |
| `ChunkRequest<T>` | Carries chunk data and metadata needed for workers to identify the request |
| `ChunkResponse` | Reflects the worker's chunk processing outcome, including contribution metrics and error status if any |
| `MessagingTemplate` | Sends messages over `MessageChannel`/Spring Integration |
| Request channel | Path for sending requests from manager to workers |
| Reply channel | Path for receiving responses from workers back to the manager |
| `ChunkProcessor` | Logic that processes one chunk on a worker; invokes the business processor and writer |
| `RemoteChunkingManagerStepBuilder` | Builder that creates a manager step and **automatically configures the message writer** |
| `RemoteChunkingWorkerBuilder` | Builder that creates an integration flow for workers to receive requests, process, and send responses |

In Spring Batch 5.2, the manager builder **does not allow overriding its writer with `.writer(customWriter)`**: that method throws `UnsupportedOperationException` because the builder must use `ChunkMessageChannelItemWriter`. Therefore, "replacing `ItemWriter` with a message writer" is normally accomplished **through the dedicated builder**, rather than manually wrapping a `JdbcBatchItemWriter` on the manager.

If you need to configure it manually via the corresponding API, the message writer can be initialized as illustrated below:

```java
// Illustrates Spring Batch Integration 5.2 API;
// requests is a MessageChannel, replies is a PollableChannel.
MessagingTemplate template = new MessagingTemplate();
template.setDefaultChannel(requests);
template.setReceiveTimeout(2_000);

ChunkMessageChannelItemWriter<Order> messageWriter =
        new ChunkMessageChannelItemWriter<>();
messageWriter.setMessagingOperations(template);
messageWriter.setReplyChannel(replies);
```

When using `RemoteChunkingManagerStepBuilder`, you typically **do not need to manually declare** `MessagingTemplate` and `ChunkMessageChannelItemWriter` beans. The builder creates them internally once given `outputChannel(...)` and `inputChannel(...)`. The manual example above serves only to clarify the message writer's responsibilities, **not as configuration to add alongside the builder**.

**Distinguish similar names:** `MessageChannelItemWriter` is a generic item/message writer in Spring Batch Integration. It does not replace the `ChunkRequest`/`ChunkResponse` protocol of `ChunkMessageChannelItemWriter`. For remote chunking with reply handling and aggregation, use the dedicated remote chunking API.

## 4. Manager Example: Replacing the Writer with Spring Batch 5.2 API

Suppose an application consumes source invoice records `InvoiceRow` with `id` and `amount`. Source reading on the manager is relatively fast, whereas fee calculations and writes on workers are time-consuming. The example below focuses on step configuration; database, broker, and adapter beans are declared separately.

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class InvoiceRemoteChunkManagerConfig {

    record InvoiceRow(long id, java.math.BigDecimal amount) {}

    @Bean
    Step invoiceManagerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<InvoiceRow> reader,
            @Qualifier("managerRequests") MessageChannel requests,
            @Qualifier("managerReplies") PollableChannel replies) {

        return new RemoteChunkingManagerStepBuilder
                <InvoiceRow, InvoiceRow>("invoiceManagerStep", jobRepository)
            .chunk(200)
            .reader(reader)
            .outputChannel(requests)
            .inputChannel(replies)
            .transactionManager(transactionManager)
            .build();
    }
}
```

**How to interpret each setting:**

- `chunk(200)`: the manager gathers up to 200 items per dispatch, except for the final chunk or when other completion policies apply.
- `reader(reader)`: reads data **on the manager**. This bean must still support appropriate state management/restart behavior.
- `outputChannel(requests)`: sends requests to a Spring Integration channel connected to an outbound broker adapter.
- `inputChannel(replies)`: receives `ChunkResponse` messages from workers; in the 5.2 API, this parameter requires a `PollableChannel`, typically a `QueueChannel` in the manager's application context.
- `transactionManager(transactionManager)`: supplies the transaction manager for the manager's step execution. It does not turn manager and worker transactions into a distributed transaction.
- **No `.writer(...)`:** the builder automatically wires the appropriate `ChunkMessageChannelItemWriter`.

The type parameter `<InvoiceRow, InvoiceRow>` on the manager indicates that the manager **does not transform the data** before sending; workers can apply an `ItemProcessor<InvoiceRow, ProcessedInvoice>` to produce a different output type. Both sides must agree on the data contract sent over messages.

### Channels and the Broker Are Essential

Example channel declarations **inside the manager**:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;

@Bean("managerRequests")
MessageChannel managerRequests() {
    return new DirectChannel();
}

@Bean("managerReplies")
PollableChannel managerReplies() {
    return new QueueChannel();
}
```

These two beans exist only within **a single application context**. `DirectChannel`/`QueueChannel` **do not communicate across JVMs on their own**. For true remote execution, the application must wire `managerRequests` to a JMS/AMQP outbound adapter and wire an inbound adapter receiving broker replies into `managerReplies`. Manager and workers must also share matching request/reply destinations.

```text
Manager managerRequests --[JMS/AMQP outbound]--> Broker queue: invoice.requests
Manager managerReplies  <--[JMS/AMQP inbound]--- Broker queue: invoice.replies
```

The configuration snippet above is a **core illustration**, not a standalone runnable application. You still need the `invoiceReader` bean, `Job`, database configuration, Spring Integration adapters, broker connections, credentials, and error handling.

## 5. Worker Example: Keeping the Business Writer Where Processing Happens

A worker receives a chunk from the broker, processes items, and writes results. The following example uses `RemoteChunkingWorkerBuilder` from Spring Batch Integration 5.2. Assume `ItemProcessor<InvoiceRow, ProcessedInvoice>`, `ItemWriter<ProcessedInvoice>`, and channels connected to inbound/outbound adapters are already defined.

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
class InvoiceRemoteChunkWorkerConfig {

    record InvoiceRow(long id, java.math.BigDecimal amount) {}
    record ProcessedInvoice(long id, java.math.BigDecimal finalAmount) {}

    @Bean
    IntegrationFlow invoiceWorkerFlow(
            @Qualifier("workerRequests") MessageChannel requests,
            @Qualifier("workerReplies") MessageChannel replies,
            ItemProcessor<InvoiceRow, ProcessedInvoice> processor,
            ItemWriter<ProcessedInvoice> businessWriter) {

        return new RemoteChunkingWorkerBuilder
                <InvoiceRow, ProcessedInvoice>()
            .inputChannel(requests)
            .outputChannel(replies)
            .itemProcessor(processor)
            .itemWriter(businessWriter)
            .build();
    }
}
```

On the worker:

1. `workerRequests` receives `ChunkRequest` messages sent by the manager from the broker.
2. `RemoteChunkingWorkerBuilder` builds the integration flow/handler to process incoming requests chunk by chunk.
3. `processor` transforms each input invoice into the business result.
4. `businessWriter` is what actually writes to the target, such as a `JdbcBatchItemWriter`.
5. The handler sends `ChunkResponse` to `workerReplies`; the outbound adapter forwards the response to the broker for the manager.

Each worker process shares a compatible configuration and can receive distinct chunks from the same request destination using competing-consumers semantics. **Actual concurrency** depends on consumer count, broker configuration, thread count, and target database capacity.

To minimize deployment bugs, define a shared DTO/message contract module between manager and worker applications. In the example above, the two `InvoiceRow` records across snippets are illustrative; in a real project both sides must reference **the exact same data type/serialization contract** rather than defining two separate Java classes and hoping Java serialization aligns.

### The Business Writer Can Still Use JDBC as Usual

```java
@Bean
JdbcBatchItemWriter<ProcessedInvoice> businessWriter(DataSource dataSource) {
    return new JdbcBatchItemWriterBuilder<ProcessedInvoice>()
        .dataSource(dataSource)
        .sql("""
            INSERT INTO invoice_result (invoice_id, final_amount)
            VALUES (:id, :finalAmount)
            """)
        .beanMapped()
        .build();
}
```

This snippet illustrates the **writer placed on the worker**. In actual Java code, include standard imports for the types, `DataSource`, and builder. You must configure transactions, a unique constraint on `invoice_result.invoice_id`, and an appropriate duplicate-write policy; a plain `INSERT` only prevents duplicates if the database enforces a constraint, and replays could still cause chunk failures when the key already exists.

## 6. Request, Response, and Transaction Boundaries

The hard part of "replacing the writer with a message writer" is not the `write(...)` method itself—it is **delegating work across a system boundary**.

```mermaid
sequenceDiagram
    participant M as Manager Step
    participant Q as Request Queue
    participant W as Worker
    participant DB as Target Database
    participant R as Reply Queue
    M->>M: read() + assemble chunk #42
    M->>Q: ChunkRequest #42
    Note over M: Can continue reading/sending other chunks
    Q->>W: deliver chunk #42
    W->>W: process items
    W->>DB: businessWriter.write(chunk)
    DB-->>W: transaction/write result
    W->>R: ChunkResponse #42
    R-->>M: correlated response
    M->>M: aggregate results, update step
```

### Sending a Request Is Not Committing at the Target

As soon as the broker accepts a request, the manager can continue dispatching subsequent chunks. The worker's target database may not have processed that chunk yet. If a worker fails after receiving the message, the manager may receive an error reply, a late reply, or no reply before timeout.

**Transactions do not automatically merge into a shared XA transaction:**

- Reader and manager transactions/checkpoints are scoped to the manager.
- Message consumption, item processing, and writing on a worker have their own transaction/ack scope depending on Spring Integration, broker adapter, and database configuration.
- A response can only be trusted as "successfully written" if the design ensures responses are emitted after the proper commit boundary. Having an automated handler does not substitute for verifying transaction/ack ordering end-to-end.

Whenever at least two storage systems (broker and database) are involved, test each failure case to determine whether **chunk replay**, **lost replies**, or **data committed without acking the request** can happen.

### Why Do Messages Need Correlation?

Chunks can finish **out of dispatch order**. The manager must know which request each `ChunkResponse` belongs to, and aggregate counts or errors for the corresponding chunk. Message headers such as `correlationId` and sequence-related headers can be critical for the Spring Integration aggregator.

With **JMS and Spring Integration 7.0.6+**, the Spring Batch documentation notes that the JMS header mapper may not automatically map `correlationId`, `sequenceNumber`, and `sequenceSize` from JMS properties back into Spring message headers. When configuring the reply inbound adapter, configure `DefaultJmsHeaderMapper` to preserve the headers required by your flow (or the explicit list documented for your version). If those headers are stripped, the aggregator may hang or throw correlation errors.

Illustrative example:

```java
new DefaultJmsHeaderMapper(
    "correlationId", "sequenceNumber", "sequenceSize");
```

This is an **example header mapper configuration from Spring Batch/Spring Integration 6.1 documentation**; do not assume identical API details on older versions. In all cases, test an end-to-end request/response round-trip through the actual broker to verify correlation works.

## 7. Retry, Restart, and Duplicate Data Handling

### 7.1. Scenarios to Test

| Failure | What Can Happen | Mitigation |
| --- | --- | --- |
| Broker accepts request but worker hasn't pulled it | Message stays queued or expires | Durable queues, explicit TTL/retry/DLQ |
| Worker receives request then crashes before write | Request may be redelivered | Proper ack/transaction setup, safe reprocessing |
| Worker commits DB write then crashes before sending reply | Manager may not know the chunk completed | Idempotent write by business key; reconcile target DB |
| Reply sent but manager fails to receive it | Manager times out or retries even though worker succeeded | Durable replies, correlation, tracing, recovery policy |
| Broker/transport delivers duplicate request | Same chunk processed multiple times by workers | Durable deduplication/idempotency keys |
| Manager restarts after failure | Some chunks may be regenerated/resent depending on checkpoint and state | Test restarts, checkpoints, unique constraints, reconciliation |

A practical implementation pattern is persisting an immutable business key (such as `invoice_id`) and using an **idempotent upsert** or tracking table (`processed_chunk_id`/`request_id`) when required. Only rely on `chunk_id` if that ID is genuinely stable and unique by design; never assume sequential numbers emitted by the manager remain identical across restarts.

Do not confuse **at-least-once broker delivery** with **exactly-once business effects**. An at-least-once broker can produce redeliveries; you need transactions, unique constraints, and/or idempotency protocols on the worker/target side.

### 7.2. The Manager Has `JobRepository` but Cannot Automatically See All Worker Transactions

`JobRepository` records job/step progress on the batch manager and aggregates statistics returned by remote chunking. However, a request entering the broker is not proof it committed in the worker database. A completed `StepExecution` with matching counts is an important operational signal, yet confirming business correctness still requires **reconciling against the actual target tables/destination**.

In remote chunking, workers do not create **a separate `StepExecution` per chunk** as in remote partitioning. The unit of work here is `ChunkRequest`; the manager continues to own its single logical step. If you want independent restartability per data slice with separate checkpoints, evaluate remote partitioning rather than assuming every message behaves like a partition step.

### 7.3. Practical Restart Strategy

For an invoice export job:

1. Order source records deterministically by ID, keeping the input dataset stable for a logical job run or using a snapshot.
2. Ensure the reader saves proper checkpoints so manager-side failures can recover cleanly.
3. On workers, write idempotently by `invoice_id` and define behavior when the same chunk/request is replayed.
4. After a failure, inspect broker queues/DLQ, batch metadata, written record counts, and any missing IDs.
5. Mark job recovery successful only when **output records satisfy all business completeness checks**.

Do not assume raising timeouts or setting infinite retries will cure failures: it can grow backlogs, prolong runtimes, and even amplify duplicate writes.

## 8. Measuring Throughput After Replacing the Writer with a Message Writer

In remote chunking, **the manager still does the reading**, so throughput is bounded by at least three tiers:

- **Reader/manager:** `read()` speed, items per chunk, message serialization/publishing time.
- **Messaging:** broker throughput, queue backlog, RTT, serialization, message size, consumer count, and ack overhead.
- **Worker/write target:** process/write duration, CPU, I/O, DB connection pool, transactions, and write contention.

Given measured average rates, a rough directional bound is:

\[
R_{\text{job}} \leq
\min(R_{\text{read}}, R_{\text{send}}, R_{\text{workers}}, R_{\text{destination}})
\]

All terms are measured in the same unit: **items/second**. This bound is an **intuitive model** that ignores startup/drain tails, retries, variable chunk sizes, and response aggregation overhead.

Suppose the manager reads up to **3,000 items/s**, the broker sustains **2,500 items/s**, four workers collectively process **4,000 items/s**, and the database writes **2,200 items/s**. The practical throughput ceiling across known components is roughly **2,200 items/s**. Adding two more workers will not break this ceiling while the database remains the limiting factor.

### Key Metrics Suite

| Group | Recommended Metrics | Meaning |
| --- | --- | --- |
| Manager | Items/s read, chunks/s sent, publish latency | Are the reader or message writer slow? |
| Broker | Queue depth, ingress/egress rates, redeliveries, DLQ, queue dwell time | Are workers keeping up? |
| Worker | Items/s processed, chunk duration, CPU/heap, processor/writer errors | Scale workers or optimize code? |
| Database | Connection wait, lock wait, transaction latency, batch write time | Is the target the bottleneck? |
| Reply | Response latency, unacknowledged request count, timeouts, correlation errors | Is the manager waiting too long on workers? |
| Correctness | Counts by business key, duplicate/missing IDs, retry/restart events | Did scaling preserve output accuracy? |

If worker CPU is saturated and the request queue is backed up, adding workers can help **provided** the database and broker have spare capacity. If the queue is shallow yet manager `read()` is slow, adding workers usually will not fix the bottleneck. If the reply queue breaks or correlation fails, workers may finish everything while the manager still reports errors or timeouts.

### Chunk Size Is a Variable That Must Be Measured

Overly small chunks create excessive requests, headers, acks, and round-trips. Overly large chunks inflate message size, in-memory retention, failure rework duration, and broker pressure. Test values like 100, 200, and 500 items/chunk on representative data, then choose based on throughput, P95 latency, memory, broker load, and replay risk. There is no universal optimal `chunkSize` for all workloads.

## 9. Common Configuration Pitfalls

| Symptom | Common Cause | What to Check |
| --- | --- | --- |
| Calling `.writer(...)` on `RemoteChunkingManagerStepBuilder` throws `UnsupportedOperationException` | The builder manages its own message writer | Remove `.writer(...)`; move the business writer to the worker |
| Manager cannot send requests | Channel is not wired to outbound adapter/broker | Check Spring Integration flow, broker connection, and destination |
| Workers never receive chunks | Wrong queue/binding, missing consumer | Check request destination, consumer group, and broker permissions |
| Workers finish writing but manager hangs | Replies not returning, missing correlation headers | Check reply adapter, channel, and header mapping |
| Data written yet restart reports duplicates | Worker redelivery or manager re-dispatch | Enforce unique constraints, idempotency, and duplicate request handling |
| Adding workers yields no items/s gain | Reader, DB, or broker is already saturated | Measure per-stage throughput instead of looking only at worker count |
| Class `ChunkMessageChannelItemWriter` not found | Missing `spring-batch-integration` or mismatched dependencies | Inspect dependency tree and aligned versions |
| Workers cannot deserialize DTO | Payload/schema/type/version mismatch | Check serializer, shared contract, and node rollout alignment |

Another architectural mistake is **replacing the writer with an arbitrary message producer** and calling it complete remote chunking. Calling `messageChannel.send(...)` inside an `ItemWriter` merely builds a one-way message stream; without request/response correlation, chunk outcomes, and error propagation, you have built a **custom messaging pipeline** rather than Spring Batch remote chunking semantics.

## 10. When to Choose Remote Chunking vs. Another Pattern?

| Need | Suitable Option |
| --- | --- |
| Fast manager reading, expensive worker processing/writing, want independent consumer scaling | **Remote chunking** |
| Want multiple threads in one JVM, with thread-safe read/process/write | Multi-threaded step |
| Dataset splits cleanly by ID, time, or tenant; want dedicated reader and checkpoint per slice | Local/remote **partitioning** |
| Independent business stages/steps that can run concurrently | **Parallel steps** |
| Strictly sequential write target or very slow reader | Optimize the source/target bottleneck first; adding workers won't suffice |
| Need to distribute uniform work across machines without forcing manager to read and ship every item | **Remote partitioning** may fit better |

**Quick comparison:**

```text
Remote chunking:
  Manager: reader + chunk assembly + message writer
  Worker : processor + business writer
  Distribution unit: chunk

Remote partitioning:
  Manager: split ranges + dispatch StepExecution/partitions
  Worker : reader + processor + writer per partition
  Distribution unit: partition/StepExecution
```

With remote partitioning, each worker typically reads its assigned range, relieving centralized reader pressure. However, you must design stable partition boundaries and manage `ExecutionContext`/restarts per partition. Never assume one pattern is universally superior to the other.

## 11. API Versions and Dependencies

`ChunkMessageChannelItemWriter` and the remote chunking builders live in the artifact:

```text
org.springframework.batch:spring-batch-integration
```

You also need Spring Integration and adapters compatible with your messaging middleware (JMS/AMQP or equivalent). Use appropriate dependency management/BOMs so Spring Batch modules share **the same version line**, avoiding mixing `spring-batch-core` and `spring-batch-integration` across major versions.

The Java examples above target **Spring Batch 5.2.x**:

```java
new RemoteChunkingManagerStepBuilder<InvoiceRow, InvoiceRow>(
    "invoiceManagerStep", jobRepository)
    .chunk(200)
    .reader(reader)
    .outputChannel(requests)
    .inputChannel(replies)
    .transactionManager(transactionManager)
    .build();
```

Notably, in **Spring Batch 6.1**, Javadoc introduces `RemoteChunkingManagerBuilder` with this style:

```java
new RemoteChunkingManagerBuilder("invoiceManagerStep", jobRepository)
    .outputChannel(requests)
    .inputChannel(replies)
    .<InvoiceRow, InvoiceRow>chunk(200)
    .reader(reader)
    .transactionManager(transactionManager)
    .build();
```

Do not copy/paste 6.1 builder APIs into a 5.2 application assuming they exist. Before writing runnable code, verify the **exact Javadoc for your version**, changed APIs, and the `MessageChannel` types expected by the builder. Spring Batch 6 also introduces significant package/infrastructure API changes, so 5.2 code should not be assumed source-compatible across all 6.x releases.

### Official References

- [Spring Batch — Scaling and Parallel Processing: Remote Chunking](https://docs.spring.io/spring-batch/reference/scalability.html).
- [Spring Batch — Externalizing Batch Process Execution: Remote Chunking](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html).
- [RemoteChunkingManagerStepBuilder — Spring Batch 5.2 API](https://docs.spring.io/spring-batch/docs/5.2.0/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html).
- [RemoteChunkingWorkerBuilder — Spring Batch 6 API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html).
- [RemoteChunkingManagerBuilder — Spring Batch 6.1 API](https://docs.spring.io/spring-batch/reference/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerBuilder.html).

## 12. Hands-On Exercise

**Scenario:** A job must read 2 million invoices. The manager reads everything in roughly 5 minutes, but per-item validation and fee calculation in the processor are CPU-intensive while the writer persists to a target database. The goal is to run three workers in separate processes to cut total runtime.

Step-by-step:

1. Starting from a local `reader -> processor -> writer` step, move the business processor and writer to the worker. Build the manager step using `RemoteChunkingManagerStepBuilder` with `chunk(200)`.
2. Create request/reply destinations on the broker; wire manager outbound request/inbound reply and worker inbound request/outbound reply. Run a small test chunk and verify request/response correlation.
3. Attach two worker consumers and measure items/s, chunk processing duration, queue depth, reply latency, and DB connection wait. Scale to three workers and compare.
4. Intentionally terminate a worker **after DB commit but before sending the reply**; verify redelivery and duplicate prevention via business keys.
5. Trigger a broker or manager failure while multiple chunks lack replies, then recover/restart cleanly; reconcile input IDs against distinct output IDs.
6. Experiment with increasing chunk size from 200 to 500, measuring throughput and message size. Evaluate whether more workers or larger chunks genuinely reduce total runtime.

**Self-check questions:**

1. Why does the manager still have an `ItemWriter` even though it does not write business data itself?
2. How does `ChunkMessageChannelItemWriter`'s role differ from a JDBC writer?
3. Why is calling `RemoteChunkingManagerStepBuilder.writer(customWriter)` not the standard way to implement remote chunking in Spring Batch 5.2?
4. If the broker reports a request was sent successfully, can you conclude the target database committed? Why or why not?
5. What must you test when a worker finishes writing but the response is lost?
6. If the manager reads at most 1,000 items/s, can scaling workers from 4 to 10 push throughput beyond that limit?
7. When is remote partitioning a better fit than remote chunking?

**Takeaway:** Replacing `ItemWriter` with a **message writer on the manager** is the centerpiece of remote chunking. `ChunkMessageChannelItemWriter` dispatches chunk requests and collects/aggregates replies, while workers retain the real business `ItemProcessor` and `ItemWriter`. To scale safely, pair durable messaging and accurate correlation with redelivery/idempotency handling, tested retry/restart flows, and resource-aware measurement across manager, broker, workers, and target systems.

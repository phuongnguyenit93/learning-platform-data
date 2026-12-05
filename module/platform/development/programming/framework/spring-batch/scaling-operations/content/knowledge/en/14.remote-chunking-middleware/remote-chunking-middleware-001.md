# Middleware for Transporting Chunk Messages in Spring Batch Remote Chunking

## 1. The Problem: Delivering a Chunk to the Right Worker and Receiving the Result

A job needs to process millions of order records. Reading records from the database takes only a few milliseconds per batch, but business validation and writing results can be much slower. Running all processing inside a single process turns CPU or external service calls into a bottleneck. **Remote chunking** allows a **manager** process to read data, split it into `chunk`s, and send those chunks to multiple **worker** processes for execution.

The topic of this lesson is the **chunk message transport middleware**: the messaging system sitting between the manager and the workers, delivering requests to workers and returning responses to the manager. This is part of scaling Spring Batch for high-volume workloads. Adding more workers only helps if the message transport path is reliable, supports load control, enables recovery, and preserves data correctness.

After this lesson, you will be able to:

- Describe the request/reply flow of remote chunking and the role of the message broker.
- Design channels, queues/destinations, adapters, and correlation mechanisms.
- Choose strategies for acknowledgment, duplicate delivery, retry, timeout, and dead-letter queues.
- Identify limits around thread safety, transactions, restarts, and throughput.
- Validate a middleware configuration before using it in a high-volume environment.

> **Scope:** Remote chunking distributes **groups of items** already read by the manager. Remote partitioning distributes **work units/StepExecution** so workers read data themselves. The two models have different transport and recovery requirements; do not mix up their terminology or transaction assumptions.

## 2. Where Does Middleware Sit in the Architecture?

```mermaid
flowchart LR
    DB[(Data source)] --> R[Manager: ItemReader]
    R --> C[ChunkProvider: create chunk]
    C --> MW[ChunkMessageChannelItemWriter]
    MW --> OUT[Request channel + outbound adapter]
    OUT --> Q[(Broker: request queue)]
    Q --> W1[Worker A: processor + writer]
    Q --> W2[Worker B: processor + writer]
    Q --> WN[Worker N: processor + writer]
    W1 --> REPLY[(Broker: reply queue)]
    W2 --> REPLY
    WN --> REPLY
    REPLY --> IN[Inbound adapter + reply channel]
    IN --> MW
    W1 --> TARGET[(Write target)]
    W2 --> TARGET
    WN --> TARGET
```

The manager remains responsible for reading items and creating chunks; the workers execute processing and writing. In Spring Batch Integration, `ChunkMessageChannelItemWriter` acts as the manager's special writer: it sends `ChunkRequest` messages and receives `ChunkResponse` messages to update processing results. The manager can continue producing subsequent chunks up to the limit of pending requests, then wait for the required responses before completing the step.

| Component | Responsibility | What to verify |
|---|---|---|
| `ItemReader` on manager | Reads items one by one and groups them into chunks | The reader is a potential bottleneck; read state must support restart |
| Request channel | Logical Spring Integration output in the manager | Channel is wired to an adapter that sends through the broker |
| Request queue/destination | Holds and distributes `ChunkRequest` to workers | Durability, competing consumers, prefetch, backlog |
| Worker inbound adapter | Converts broker messages into Spring messages | Message conversion, headers, message acknowledgment |
| Worker processing flow | Runs processor and writer on the received chunk | Thread safety, write transactions, idempotency |
| Reply queue/destination | Transports `ChunkResponse` back to the manager | Routing, correlation, reply durability |
| Reply channel on manager | Delivers responses to the result aggregation logic | No loss of messages or headers needed for reply matching |

`MessageChannel` is an **in-application** abstraction; by themselves, `DirectChannel` or `QueueChannel` only pass messages between Spring Integration components within the same process. To cross the network, you must add **outbound/inbound channel adapters or gateways** connected to JMS, AMQP, or an appropriate middleware. Creating two `MessageChannel` beans in two separate JVMs does not make them communicate automatically.

## 3. End-to-End Journey of a Chunk

Suppose the manager reads order IDs with a chunk size of 100 and three workers.

1. **Read and package.** The manager reads up to 100 order IDs and builds a `ChunkRequest` containing the item list along with step identification and contribution metadata.
2. **Send request.** `ChunkMessageChannelItemWriter` places the request onto the output channel; the outbound adapter serializes the payload, maps headers, and publishes it to the request queue.
3. **Distribute to a worker.** The broker delivers one message to one consumer in the competing consumer group. Worker A receives chunk 1, Worker B may receive chunk 2; **there is no guarantee that chunks complete in order**.
4. **Execute business logic.** The worker transforms items, writes to the target store, and builds a `ChunkResponse` containing success/failure status and the updated step contribution.
5. **Send reply.** The worker publishes the response to the reply destination; the manager-side adapter receives the response and forwards it to the reply channel.
6. **Correlate and complete.** The manager matches correlation metadata, collects pending responses, updates statistics, and determines the step outcome. Missing replies or error replies can cause the step to fail.

Two identification layers must be distinguished:

- **Chunk/run identity in the payload:** `ChunkRequest` carries the chunk sequence number, job identity, and `StepContribution`; `ChunkResponse` carries the corresponding metadata. Spring Batch uses them to track processing results.
- **Correlation at the Spring Integration/broker layer:** Message headers such as `correlationId`, `sequenceNumber`, and `sequenceSize` can be used by the reply aggregation flow. Adapters must preserve the required headers; they are not automatically preserved across every transport or converter.

Do not generate an arbitrary `correlationId` and overwrite framework metadata. If multiple jobs/managers run concurrently, design reply routing and run isolation so one manager does not accidentally consume replies meant for another.

### Conceptual Message Shape

The messages below **only illustrate the information to understand**, not Spring Batch's default JSON format:

```text
REQUEST
  Payload: ChunkRequest
    job identity = 812
    sequence = 27
    items = [order-2701, order-2702, ...]
    step contribution = <framework metadata>
  Transport headers: correlation/routing metadata

RESPONSE
  Payload: ChunkResponse
    job identity = 812
    sequence = 27
    status = success / failure
    step contribution = <updated metadata>
  Transport headers: correlation/routing metadata
```

Actual payloads are framework objects that require compatible converters/serializers on both the sending and receiving sides. If you want to use JSON, design a message converter suitable for nested objects and run real round-trip tests. **Do not replace `ChunkRequest` with an arbitrary DTO** when using Spring Batch Integration builders unless you have a clear conversion layer.

## 4. Choosing Middleware and Destination Topology

Spring Integration lets you use adapters matching your chosen middleware. JMS and AMQP are often suitable when you need queues, competing consumers, acknowledgments, retry/redelivery, and queue observability. Kafka or other transports can be used with appropriate integration, but you cannot assume every middleware shares the same work-queue and request/reply semantics.

| Criterion | Practical design question |
|---|---|
| Distribution model | Is a request delivered to **one** worker only, or broadcast to all subscribers? |
| Durability | Does the broker retain requests/replies when a process or broker restarts? Is message persistence enabled? |
| Acknowledgment | When does the broker receive ACK: after the worker finishes, or as soon as the message leaves the adapter? |
| Duplicate delivery | Can redelivery happen after a timeout or disconnect? How does the target store handle duplicates? |
| Ordering | Is ordering required? If so, is parallel distribution appropriate? |
| Load limits | What are the queue capacity, prefetch, consumer count, in-flight chunk limit, and message size? |
| Operations | Are there DLQs, backlog alerts, tracing, TLS, authentication, and destination permissions? |

### Suggested Queue Layout

```text
batch.chunk.requests                 # shared work queue
  |- worker-1 (competing consumer)
  |- worker-2 (competing consumer)
  '- worker-N (competing consumer)

batch.chunk.replies.<manager-run>    # or equivalent routing/correlation
  '- manager for the corresponding run

batch.chunk.requests.dlq             # unprocessable failed requests
batch.chunk.replies.dlq              # conversion/routing failed replies
```

The destination names above are examples only. Creating a separate reply queue for **every** job run is not mandatory; a shared reply queue can be used if safe routing/correlation is in place. What is mandatory is that replies for a run reach the exact logic waiting for them. For the request queue, competing consumers fit better than fan-out/pub-sub because a single chunk should not be processed by every worker.

### Chunk Size and Message Size

Chunk size directly affects middleware traffic:

```text
approximate requests = ceil(item count / chunk size)
approximate request volume = request count × average request size
```

For example, one million items with a chunk size of 200 produces about **5,000 requests**. If each request averages 50 KiB, the request path alone transfers roughly **244 MiB** of payload, before counting headers, replies, network overhead, and redelivery. If items carry large documents or complex object graphs, transport can become the bottleneck before worker CPU reaches its limit.

Prefer sending **the minimum data needed for processing** (such as IDs and required business fields), with payload size limits, instead of putting full entities with lazy associations or blobs into messages. However, if workers must re-query the data source, account for the added query cost and read consistency.

## 5. Configuration in Spring Batch Integration

The following example illustrates **connecting Spring Batch to message channels** using the Spring Batch 6.0.x API. To run genuinely distributed, you must wire these channels to broker adapters, configure converters, destinations, and error handling in **two separate applications**. Business beans/types such as `ItemReader<Long>` or `ProcessedOrder` are hypothetical application components.

### Manager: Reading Items and Sending Chunks

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step remoteOrdersStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<Long> orderIdReader,
        @Qualifier("managerRequestChannel") MessageChannel requests,
        @Qualifier("managerReplyChannel") PollableChannel replies) {

    return new RemoteChunkingManagerStepBuilder<Long, Long>(
                    "remoteOrdersStep", jobRepository)
            .reader(orderIdReader)
            .chunk(100)
            .outputChannel(requests)
            .inputChannel(replies)
            .throttleLimit(12)
            .transactionManager(transactionManager)
            .build();
}
```

- `outputChannel(requests)` is where the manager **sends requests** to the adapter toward the broker.
- `inputChannel(replies)` is where the manager **receives replies** delivered by the inbound adapter. In the 6.0.x API shown here, the manager takes a `PollableChannel`.
- `throttleLimit(12)` caps the number of pending requests so the manager does not emit unbounded traffic when workers or the broker slow down. This value is illustrative and must be measured and tuned.
- The manager **does not configure a business writer** on this builder: the chunk-sending writer is created internally by remote chunking. Business data writing lives on the worker.

### Worker: Processing and Replying

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
IntegrationFlow remoteOrdersWorker(
        @Qualifier("workerRequestChannel") MessageChannel requests,
        @Qualifier("workerReplyChannel") MessageChannel replies,
        ItemProcessor<Long, ProcessedOrder> processor,
        ItemWriter<ProcessedOrder> writer) {

    return new RemoteChunkingWorkerBuilder<Long, ProcessedOrder>()
            .inputChannel(requests)
            .outputChannel(replies)
            .itemProcessor(processor)
            .itemWriter(writer)
            .build();
}
```

`RemoteChunkingWorkerBuilder` builds a Spring Integration flow that processes requests and emits responses. Each worker instance can run on a separate host/container; all consume from the request queue according to the broker's distribution mechanism.

Example wiring diagram that the adapters must implement:

```text
Manager requestChannel -> broker outbound adapter -> request queue
Worker request queue  -> broker inbound adapter  -> workerRequestChannel
Worker replyChannel  -> broker outbound adapter -> reply queue
Manager reply queue  -> broker inbound adapter  -> managerReplyChannel
```

For newer versions, **the builder API may change**: Spring Batch 6.1 introduces `RemoteChunkingManagerBuilder` to gradually replace `RemoteChunkingManagerStepBuilder`. When upgrading, verify the exact API of your running dependencies, including reply channel type, chunk declaration, and transaction manager; do not blindly copy configurations between 5.x, 6.0.x, and 6.1.x.

## 6. Easy-to-Miss Detail: JMS Headers and Reply Correlation

When using JMS as the transport, successfully round-tripping the payload is **not enough**. Spring Integration message headers used for correlation must be mapped to JMS properties and restored on the receiving side.

With **Spring Integration 7.0.6+**, `DefaultJmsHeaderMapper` restricts inbound mapping of user properties by default. The Spring Batch documentation emphasizes that if you do not allow the `correlationId`, `sequenceNumber`, and `sequenceSize` headers on the JMS inbound adapter **receiving replies**, the reply aggregator may fail to correlate messages, hang waiting, or throw:

```text
IllegalStateException: Null correlation not allowed
```

Illustration of the relevant configuration on the JMS inbound adapter (abbreviated, not a complete `IntegrationFlow`):

```java
Jms.messageDrivenChannelAdapter(connectionFactory)
        .destination("batch.chunk.replies")
        .headerMapper(new DefaultJmsHeaderMapper(
                "correlationId", "sequenceNumber", "sequenceSize"));
```

You can allow all headers with `new DefaultJmsHeaderMapper("*")`, though production should prefer an allowlist of headers actually needed. Check the request direction as well if your flow uses other headers for correlation or routing. Broker-generated headers like the JMS correlation ID and Spring Integration's `correlationId` **are not automatically the same field**; verify the exact mapper and conversion along the live path.

When using AMQP or other transports, the same principle holds: verify that headers pass through the outbound converter, broker, and inbound converter without being dropped or having their types altered. When multiple managers/jobs run concurrently, test reply routing explicitly.

## 7. Delivery, Transactions, and Data Correctness

**The broker acknowledging receipt of a message does not mean a worker has committed the business write.** The manager, broker, and worker are separate transaction boundaries. No single database transaction automatically spans manager reading, request publishing, worker processing, and reply sending.

Messaging systems typically provide **at-least-once delivery** when persistent messaging and redelivery are enabled. Therefore, **duplicate processing** can occur even when each message is normally delivered to only one consumer. Never infer an "exactly-once" guarantee for business data from the broker alone.

| Scenario | What can happen | Defensive design |
|---|---|---|
| Manager publishes and loses connection before receiving confirmation | Unclear whether the broker received it; resending may create duplicates | Appropriate publisher confirms/transactions, business identifiers, idempotent writes |
| Worker crashes before committing data | Broker redelivers the request after timeout or rollback | Acknowledge message after successful processing, bounded retries |
| Worker commits data but crashes before sending reply | Chunk may be reprocessed; manager still lacks a response | Idempotent writer, durable replies, recovery and reconciliation policies |
| Reply is lost or has wrong route/header | Manager waits until timeout or receives the wrong reply | Keep reply channel/destination durable, preserve correlation, alert on unmatched replies |
| Deserialization error or persistently invalid item | Poison message causes a redelivery loop | Distinguish transient vs. permanent errors, backoff, DLQ, and remediation workflow |
| Manager restarts while requests are still in flight | Stale requests/replies arrive later; state diverges between sides | Restart from JobRepository, isolate/route by run, verify idempotency |

### Acknowledgment Should Align with Work Completion

With synchronous listeners, acknowledging after the handler finishes and required transactions succeed is usually a sound starting point. **Be careful when a flow hands messages off to a `QueueChannel` or `ExecutorChannel`:** passing a message to another thread can cause the listener to treat receipt as complete before the write logic actually finishes. When using asynchronous processing, verify the acknowledgment semantics of the adapter/listener container and error feedback path rather than assuming ACK always follows commit.

When a worker updates a database, the DB transaction protects the worker's write operations; broker transactions protect message receipt/send within the broker's capabilities. These are **two distinct scopes** unless coordinated transactions are deliberately implemented. Therefore, idempotency is a core design requirement.

### Idempotent Writer: Prefer a Business Key

For example, a target table storing results per order and processing version:

```sql
CREATE TABLE processed_order (
    source_order_id BIGINT NOT NULL,
    processing_version VARCHAR(30) NOT NULL,
    normalized_total DECIMAL(18, 2) NOT NULL,
    PRIMARY KEY (source_order_id, processing_version)
);
```

Workers can use `UPSERT` or conditional updates within the same DB transaction so duplicate processing for the same `(source_order_id, processing_version)` does not produce duplicate records. For external APIs, pass a stable idempotency key and understand the receiver's deduplication policy. **Chunk sequence numbers should not be the sole business key**: chunk boundaries can change across restarts, filtering, or chunk-size changes.

If an operation has non-repeatable side effects (transferring funds, issuing documents, sending emails), design an outbox, business state tracking, and separate reconciliation; enabling broker retries alone does not prevent executing an action twice.

## 8. Retry, Timeout, DLQ, and Restart

Separate three error layers to design distinct policies:

1. **Transport:** broker connection loss, publish failure, deserialization failure, or missing reply. Retries at the adapter/broker need backoff, a max attempt count, and error observability.
2. **Chunk processing:** worker receives the message, but business logic fails. Only retry transient errors (e.g., overloaded external service) within a bounded budget; permanent data errors should route to a dedicated handling path.
3. **Job/step:** manager fails to collect enough results or receives failures, causing the job/step to become FAILED. Recovery goes through `JobRepository` and Spring Batch's restart mechanism; verify written data when chunks may be re-emitted or redelivered.

Do not conflate **message retry** with **Spring Batch retry/skip**. Broker retry controls whether a message is redelivered; item- or chunk-level retry/skip governs how Batch logic handles failures. How the two layers interact depends on the actual configuration of both worker and manager.

The manager's `maxWaitTimeouts` parameter limits how many times it waits for responses without progress at the end of a step. This value works alongside the messaging gateway's receive timeout; it is **not a per-processor-call timeout**. If set too low, slow but healthy workers may be marked failed; if too high, a dead worker leaves the job waiting too long. Measure the chunk completion time distribution, especially p95/p99, before configuring it.

**A DLQ is not where business processing finishes.** Messages sent to a DLQ still require root-cause classification, replay safety analysis, and audited remediation. Before replaying, determine whether items were partially written, whether side effects occurred, and whether the manager is still awaiting that request's response or has already terminated.

## 9. Performance Tuning at Very Large Scale

An approximate model for throughput in **items/second**:

```text
actual throughput <= min(
    reader rate,
    sum of worker processing rates,
    target write rate,
    middleware transport/serialization capacity
)
```

Adding workers will not increase throughput if the manager reads slowly, the target database is lock-contended or out of connections, or the broker is bottlenecked on serialization. Measure throughput, latency, and queue depth whenever you change a parameter.

| Parameter | Increasing it can help | But can also cause |
|---|---|---|
| Chunk size | Fewer messages, lower per-request overhead | Larger messages, more items reprocessed on failure, higher p99 latency |
| Worker/consumer count | Higher parallelism for CPU/I/O-heavy workloads | DB contention, connection exhaustion, external service rate limits |
| Prefetch | Less broker wait time per worker | Workers hoarding unprocessed messages, uneven distribution |
| Pending requests (`throttleLimit`) | Better pipelining when workers are slow | Higher backlog, memory pressure, and more in-flight data |
| Connections/broker nodes | Less transport congestion when the broker is the bottleneck | Higher overhead, coordination pressure, and operational complexity |

Start with a moderate chunk size, such as 50–200 items **for experimentation only**, then compare configurations based on actual payload size and worker processing duration. Do not treat the sample range as a universal optimum.

### Metrics to Monitor

- **Manager:** items read/sec, chunks emitted/sec, pending chunks, reply wait time, FAILED/restarted step count.
- **Broker:** queue depth, oldest message age, publish/consume rates, unacked count, redeliveries, message size, DLQ count.
- **Worker:** active chunks, processing latency p50/p95/p99, business errors, DB connection count, CPU/RAM/GC.
- **Target store:** commit latency, lock contention, blocked duplicates, incomplete records, and replay counts.

A growing request queue **might** indicate too few workers, or it might mean workers are waiting on the DB. Inspect queue age, consumer utilization, DB timings, and reader speed together before scaling.

## 10. Operations and Symptom-Based Troubleshooting

| Symptom | Check first | Remediation |
|---|---|---|
| Manager waits for replies indefinitely | Are messages in the reply queue; are correlation/sequence headers intact | Check JMS header mapper, inbound adapter, reply routing, and wait settings |
| Workers receive no requests | Is there backlog in the request queue; are consumers/subscriptions running | Check destination, bindings, connection, credentials, and listener state |
| Some items are written twice | Redelivery, worker restart, reply lost after commit | Check business keys, unique constraints, idempotency, and ACK timing |
| Adding workers gives no speedup | Reader throughput, broker publish rate, target DB | Identify the real bottleneck before increasing concurrency |
| Queue grows rapidly while workers are idle | Wrong routing, conversion errors, adapter not polling/consuming | Check adapter logs, DLQ, message headers, and converter |
| Messages piling up in DLQ | Poison data, schema/version mismatch, converter errors | Classify failures, fix root cause, replay with reconciliation |
| Old responses appear after restart | Shared reply destination across runs, in-flight requests | Check run isolation, correlation, timeouts, and drain policies |

When deploying to production:

1. Configure separate broker permissions so the manager can publish requests/consume replies and workers can consume requests/publish replies; enable TLS over untrusted networks.
2. Establish a coordinated deployment process for **message converter versions and payload types** between manager and workers; test rolling upgrades with both old and new versions.
3. Cap message size, consumer count, concurrency, prefetch, and pending requests according to CPU/RAM/DB budgets.
4. Define **stop/drain/restart** procedures: handle in-flight messages, replies in transit, and queued requests; never arbitrarily purge queues while a job is active.
5. Include trace/correlation identifiers in logs and metrics without logging payloads containing sensitive data; set alerts on backlog, age, DLQ, reply errors, and restart rates.

## 11. Recommended Hands-On Exercise

Build a job that reads IDs for 100,000 orders, with workers simulating validation and writing status into a table with a unique key. Use a JMS or RabbitMQ broker, create two separate manager/worker applications, and start with a chunk size of 100 and 2 workers.

Run the following experiments in order:

1. Measure total duration, chunks/sec, request queue depth, and p95 worker processing time with 1, 2, 4, and 8 workers. Identify the point where adding workers stops helping.
2. Abruptly terminate a worker **after the DB commit but before publishing the reply** (for example via fault injection); verify that redelivery/restart does not create duplicate rows.
3. Temporarily disconnect the broker while the manager is publishing, and record publish/ACK behavior and the aftermath once connectivity recovers.
4. Intentionally misconfigure JMS inbound reply headers in a test environment, observe the correlation failure, and then fix the mapper.
5. Inject a message with a deserialization error, observe retry attempts, the DLQ, and how to replay after fixing the converter.

An implementation passes when chunks are processed accurately by workers, the manager completes only after aggregating valid results, no duplicate data appears after retries/restarts, errors are traceable, and queue backlogs cannot grow unbounded without alerting.

## 12. When to Choose Remote Chunking

Remote chunking fits when **reading data is relatively fast**, while **processing/writing each item is resource-intensive** and can be distributed independently. If the manager's reader already accounts for most of the runtime, sending chunks over a broker only adds latency, serialization, and operational overhead. When the dataset partitions cleanly by key or range and you want each worker to **read data itself**, evaluate remote partitioning. For moderate workloads and simpler systems, a multi-threaded step or parallel steps may be more appropriate after verifying thread safety.

**Key takeaway:** Middleware in remote chunking is part of the data processing path. Queue topology, header mapping, ACKs, duplicate handling, idempotency, in-flight limits, and system observability must be designed together to scale throughput while keeping retries, restarts, and operations safe.

## References

- [Spring Batch Reference — Scaling and Parallel Processing, Remote Chunking](https://docs.spring.io/spring-batch/reference/6.0/scalability.html).
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/6.0/spring-batch-integration/externalizing-execution.html).
- [Spring Batch API — ChunkMessageChannelItemWriter](https://docs.spring.io/spring-batch/docs/6.0.x/api/org/springframework/batch/integration/chunk/ChunkMessageChannelItemWriter.html).
- [Spring Batch API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/6.0.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html).
- [Spring Integration Reference — AMQP Inbound Endpoint Acknowledge Mode](https://docs.spring.io/spring-integration/reference/amqp/inbound-ack.html).

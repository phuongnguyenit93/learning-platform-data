# Message Channels and Brokers in Spring Batch Remote Chunking

In **remote chunking**, Spring Batch splits work into **chunks** in a manager process, then sends those chunks over a messaging system so multiple workers in other processes or machines can process them. The manager needs a path to **send requests**, a path to **receive replies**, and a way to know which chunks have finished. Three components are frequently confused: **Spring Integration message channels**, the **message broker**, and **Spring Batch metadata**; each has a distinct responsibility.

This lesson belongs to the **Remote Chunking Middleware** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. Under the goal of scaling Spring Batch for high-volume workloads, you will learn how to connect message channels to brokers, choose a topology, control concurrency and message durability, measure bottlenecks, keep data accurate across retries/restarts, and operate jobs within real resource budgets. Examples focus on **Spring Batch Integration 5.2.x** with Spring Integration; APIs may differ in the Spring Batch 6.x branch.

## 1. The Big Picture: Manager, Worker, Channel, and Broker

The manager reads data from an `ItemReader`, groups items into chunks, and dispatches them as `ChunkRequest`s. Workers receive requests, run `ItemProcessor` (if configured) and `ItemWriter`, and return `ChunkResponse`s. The manager collects replies to record progress and determine step completion.

```mermaid
flowchart LR
    subgraph M["Manager process"]
        R["ItemReader"] --> C["Build ChunkRequest"]
        C --> OC["request MessageChannel"]
        IC["reply PollableChannel"] --> A["Aggregate ChunkResponse"]
    end
    subgraph B["Message broker"]
        RQ[("requests queue")]
        PQ[("replies queue")]
    end
    subgraph W["One or more worker processes"]
        WI["request MessageChannel"] --> P["ItemProcessor + ItemWriter"]
        P --> WO["reply MessageChannel"]
    end
    OC --> OUT["outbound adapter"]
    OUT --> RQ
    RQ --> IN["inbound adapter"]
    IN --> WI
    WO --> WOUT["outbound adapter"]
    WOUT --> PQ
    PQ --> MIN["inbound adapter"]
    MIN --> IC
```

Read the diagram in four legs:

1. **Manager → request channel → broker**: builds messages carrying chunks to process; the outbound adapter translates messages into the broker's protocol.
2. **Broker → worker request channel**: the broker distributes messages to eligible consumers, and workers run business logic.
3. **Worker → reply channel → broker**: the worker sends success or failure results tied to the chunk.
4. **Broker → manager reply channel**: the manager receives replies, matches results back to original requests, and checks how many pending chunks remain in the step.

**Important:** in remote chunking, the manager still owns the **step** and typically manages the reader and checkpoints. Workers normally act as **chunk-processing message listeners** via `ChunkHandler`, rather than each worker having its own `StepExecution` as in **remote partitioning**. So do not look for a `BATCH_STEP_EXECUTION` row per worker process and conclude metadata is missing.

## 2. How Does a Message Channel Differ from a Message Broker?

`MessageChannel` is an abstraction for **passing messages between endpoints inside Spring Integration**. It can connect components directly within a JVM or route messages through adapters to external middleware.

A `Message broker` is an **independent messaging system** such as RabbitMQ, ActiveMQ/JMS, or a suitable streaming platform. The broker manages queues/topics, consumers, buffering, routing, acknowledgments, and redelivery according to each technology's guarantees.

| Component | Responsibility | Examples |
| --- | --- | --- |
| `MessageChannel` | Internal API for sending/receiving `Message<?>` in Spring Integration | `DirectChannel`, `QueueChannel` |
| Inbound/outbound adapters | Bridge messages across Spring Integration and middleware boundaries | AMQP inbound/outbound adapters, JMS adapters |
| Broker | Routes, stores, and delivers messages across processes | RabbitMQ queue/exchange, JMS queue |
| `ChunkRequest` / `ChunkResponse` | Spring Batch Integration remote chunking protocol payloads | Input chunk and processing outcome |
| `JobRepository` | Persists job/step state, checkpoints, and restart metadata | `BATCH_JOB_EXECUTION`, `BATCH_STEP_EXECUTION` |

**Simply declaring a `DirectChannel` does not persist messages on a broker.** Only when an adapter or handler connects to a broker do messages cross process boundaries. Likewise, a default in-memory `QueueChannel` only buffers messages temporarily inside the JVM; it does not replace a durable broker.

### 2.1. Common Channel Types

| Channel | Characteristics | Where does it fit in remote chunking? |
| --- | --- | --- |
| `DirectChannel` | Invokes subscribers synchronously on the sender thread | Fits wiring manager requests or worker requests/replies to adapters |
| `QueueChannel` | `PollableChannel` buffering messages for consumers calling `receive` | Manager reply channel can use `QueueChannel` per Spring Batch 5.2 builder API |
| `ExecutorChannel` | Hands execution to another executor, asynchronous within the JVM | Add only when thread decoupling is truly needed with controlled error/backpressure handling |
| `PublishSubscribeChannel` | Broadcasts messages to multiple subscribers | Useful for observability/auditing, **unsuitable for having every worker process the same chunk** |

A request message in remote chunking must normally be processed by **one worker logically**, following a competing-consumers model. Broadcasting the same chunk to every worker via pub/sub duplicates work unless explicit deduplication is engineered.

## 3. What Travels Through the Broker?

Spring Batch Integration 5.2 provides:

- `ChunkRequest<T>`: carries a `Chunk` of items, a `sequence` number, `jobId` identity per API, and `StepContribution`.
- `ChunkResponse`: carries `sequence`, `jobId`, `StepContribution`, a `successful` flag, error message, and redelivery metadata when applicable.
- `ChunkMessageChannelItemWriter` on the manager: emits requests and collects worker results.
- `ChunkProcessorChunkHandler` on the worker: invokes processor/writer to handle the chunk.

These are **Spring Batch Java objects**. What byte representation crosses RabbitMQ/JMS depends on your message converter, serializer, and header mapper. The logical illustration below is **not the default JSON wire format**:

```text
Request:
  jobId: 7821
  sequence: 17
  items: [Invoice(101), Invoice(102), Invoice(103)]
  contribution: <step contribution metadata>

Response:
  jobId: 7821
  sequence: 17
  successful: true
  contribution: <chunk processing result>
```

When multiple requests run concurrently, replies **can arrive out of order**: sequence 17 can finish before sequence 16. Never use arrival order to determine which chunk belongs to which job. Spring Batch's protocol and aggregator rely on correlation data; required Spring Integration **message headers** must also survive across adapters.

### 3.1. Correlation and Reply Routing

There are two information layers:

1. **Payload data**: `jobId`, `sequence`, and `StepContribution` inside `ChunkRequest`/`ChunkResponse`.
2. **Spring Messaging/Spring Integration headers**: correlation, sequencing, and protocol headers that each adapter maps to broker metadata.

If an adapter drops required headers, replies may fail to group or match properly. With JMS, inspect `DefaultJmsHeaderMapper`: headers such as `correlationId`, `sequenceNumber`, and `sequenceSize` must be preserved when the flow relies on them. With AMQP, also verify how message converters/header mappers propagate custom headers through the broker.

When **multiple manager jobs or manager instances** run concurrently, never let instances compete blindly for each other's replies on a shared queue without partitioning/routing and proper correlation. If Manager A steals Manager B's reply, one job can hang forever even though workers finished. A viable design uses separate reply destinations per manager instance/run or a router with durable correlation; every option must account for manager restarts and queue cleanup.

## 4. Two Independent Flows: Request and Reply

Remote chunking requires **both directions**. Seeing the request queue drain to 0 does not prove the manager received the replies needed to finish the step.

| Leg | Application channel | Illustrative broker destination | If it fails |
| --- | --- | --- | --- |
| Manager sends chunk | `managerRequests` | `batch.chunk.requests` | Request never reaches broker or publish goes unconfirmed |
| Worker receives chunk | `workerRequests` | `batch.chunk.requests` | Worker is down; messages pile up queued or unacked |
| Worker sends result | `workerReplies` | `batch.chunk.replies` | Worker finishes work, yet reply is lost or delayed |
| Manager receives result | `managerReplies` | `batch.chunk.replies` | Manager hits timeout; pending replies climb |

The request and reply paths can use **two independent queues**; this topology is usually easier to observe than mixing them. In RabbitMQ, exchanges/routing keys and queue bindings decide which queue receives a message; naming a `MessageChannel` in Java does not create a broker queue. With RabbitMQ's default exchange, a routing key equal to a declared queue name is a simple demo routing setup.

### 4.1. Why Is the Manager Input a PollableChannel?

In Spring Batch Integration 5.2, `RemoteChunkingManagerStepBuilder.inputChannel(...)` expects a `PollableChannel` so the manager can poll for replies. `QueueChannel` is a straightforward choice for examples. `outputChannel(...)` takes a `MessageChannel` for pushing requests out.

**Durability warning:** a default `QueueChannel` buffers messages in memory. If an inbound adapter pulls a reply and ACKs it off the broker before the manager processes it, and the app crashes, the reply in the internal queue vanishes. For strict recovery requirements, design the inbound adapter/store/ACK and reply recovery carefully; a durable broker alone **does not close this gap**.

## 5. Example Configuration with Spring Batch Integration 5.2 and RabbitMQ

The example splits into **two applications**: manager and worker. Both need compatible dependencies for Spring Batch, Spring Batch Integration, Spring Integration AMQP, and Spring AMQP; worker and manager must agree on item types, message conversion, and protocol version. Infrastructure must already provide queues `batch.chunk.requests` and `batch.chunk.replies`, permissions, and bindings.

The code focuses on the **channel and broker contract**; the application provides reader, processor, writer beans, DB datasource, and RabbitMQ connection configuration.

### 5.1. Manager: Reading Items, Sending Requests, and Receiving Replies

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.channel.QueueChannel;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Configuration
class ManagerChunkConfiguration {

    @Bean
    MessageChannel managerRequests() {
        return new DirectChannel();
    }

    @Bean
    PollableChannel managerReplies() {
        return new QueueChannel();
    }

    @Bean
    Step remoteChunkManagerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            @Qualifier("invoiceReader") ItemReader<Invoice> reader,
            @Qualifier("managerRequests") MessageChannel requests,
            @Qualifier("managerReplies") PollableChannel replies) {

        return new RemoteChunkingManagerStepBuilder<Invoice, Invoice>(
                "remoteChunkManagerStep", jobRepository)
                .chunk(100)
                .reader(reader)
                .outputChannel(requests)
                .inputChannel(replies)
                .transactionManager(transactionManager)
                .build();
    }
}
```

In the snippet above, `Invoice` is a transportable DTO (e.g., `record Invoice(long id, BigDecimal amount) implements Serializable` if using an appropriate Java serializer). **In real deployments, prefer a safe, versioned interchange format** with an allowed-types list rather than arbitrary deserialization from untrusted messages.

`RemoteChunkingManagerStepBuilder` installs `ChunkMessageChannelItemWriter` automatically. **Do not call `.writer(...)` to replace the manager's writer**: pushing chunks across middleware is the job of this specialized writer. The manager's reader must manage checkpoints and consistent input so restarts work cleanly.

### 5.2. Manager: Bridging Channels ↔ RabbitMQ

```java
import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.amqp.dsl.Amqp;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;

@Configuration
class ManagerAmqpBridge {

    @Bean
    IntegrationFlow managerRequestOutbound(
            @Qualifier("managerRequests") MessageChannel requestChannel,
            AmqpTemplate amqpTemplate) {
        return IntegrationFlow.from(requestChannel)
                .handle(Amqp.outboundAdapter(amqpTemplate)
                        .routingKey("batch.chunk.requests"))
                .get();
    }

    @Bean
    IntegrationFlow managerReplyInbound(
            ConnectionFactory rabbitConnectionFactory,
            @Qualifier("managerReplies") PollableChannel replyChannel) {
        return IntegrationFlow
                .from(Amqp.inboundAdapter(
                        rabbitConnectionFactory, "batch.chunk.replies"))
                .channel(replyChannel)
                .get();
    }
}
```

These two `IntegrationFlow` beans illustrate the **adapter** role. By themselves they do not ensure durable queues, publisher confirms, message converters, retry/DLQ, header mapping, or durable reply storage. Those must be added for production.

### 5.3. Worker: Receiving Chunks and Running Business Logic

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.channel.DirectChannel;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
class WorkerChunkConfiguration {

    @Bean
    MessageChannel workerRequests() {
        return new DirectChannel();
    }

    @Bean
    MessageChannel workerReplies() {
        return new DirectChannel();
    }

    @Bean
    IntegrationFlow remoteChunkWorkerFlow(
            @Qualifier("workerRequests") MessageChannel requests,
            @Qualifier("workerReplies") MessageChannel replies,
            ItemProcessor<Invoice, Invoice> processor,
            ItemWriter<Invoice> writer) {
        return new RemoteChunkingWorkerBuilder<Invoice, Invoice>()
                .inputChannel(requests)
                .outputChannel(replies)
                .itemProcessor(processor)
                .itemWriter(writer)
                .build();
    }
}
```

`RemoteChunkingWorkerBuilder.build()` creates an `IntegrationFlow` to process requests and emit replies. Workers execute processor/writer logic; **they do not re-read the original dataset using the manager's reader**. When multiple consumers or threads run inside one worker process, verify thread safety of processors/writers and the transactional boundary of DB writes.

### 5.4. Worker: Bridging Back to the Manager

```java
import org.springframework.amqp.core.AmqpTemplate;
import org.springframework.amqp.rabbit.connection.ConnectionFactory;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.amqp.dsl.Amqp;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
class WorkerAmqpBridge {

    @Bean
    IntegrationFlow workerRequestInbound(
            ConnectionFactory rabbitConnectionFactory,
            @Qualifier("workerRequests") MessageChannel requestChannel) {
        return IntegrationFlow
                .from(Amqp.inboundAdapter(
                        rabbitConnectionFactory, "batch.chunk.requests"))
                .channel(requestChannel)
                .get();
    }

    @Bean
    IntegrationFlow workerReplyOutbound(
            @Qualifier("workerReplies") MessageChannel replyChannel,
            AmqpTemplate amqpTemplate) {
        return IntegrationFlow.from(replyChannel)
                .handle(Amqp.outboundAdapter(amqpTemplate)
                        .routingKey("batch.chunk.replies"))
                .get();
    }
}
```

The manager application needs a `Job` to launch `remoteChunkManagerStep`; the worker runs the `IntegrationFlow` and middleware listener. These classes are **process-specific illustrative fragments**; they are not runnable standalone applications because reader, writer, converter, broker connection, DB schema, transaction policy, and queue declarations are omitted. Do not run both manager and worker bridges in the same application context unintentionally.

## 6. Choosing a Broker and Routing Model

No single broker fits every workload; evaluate the request/reply model, delivery guarantees, operational capabilities, and latency of each technology.

| Technology | Typical integration pattern | Advantages for this use case | Things to watch |
| --- | --- | --- | --- |
| RabbitMQ/AMQP | Exchange → queue; Spring Integration AMQP adapters | Competing consumers, ACK/NACK, DLQ, flexible routing | Queue durability, publisher confirms, prefetch, dead-lettering, and retries |
| JMS broker (e.g., ActiveMQ) | Request/reply queues via JMS adapters | Enterprise/JMS ecosystem, transactions, message listeners | Header mapping, destinations, session transactions, redelivery |
| Kafka | Topics/partitions, consumer groups; requires tailored integration/coordination | High throughput, log retention, offset replay | Reply/correlation design, partition ordering, offset commits, duplicates; not a drop-in queue request/reply replacement |
| In-JVM channels | Pure `DirectChannel`/`QueueChannel` | Fast local contract testing | Cannot span processes and not durable |

**RabbitMQ default exchange example:** sending to routing key `batch.chunk.requests` lands in the queue of that name if the queue is declared and the broker routes via the default exchange by queue name. If using a custom exchange, declare the exchange, queue bindings, and routing keys explicitly. With multiple workers subscribed to **one request queue**, the broker load-balances across consumers; using a fanout exchange to per-worker queues multiplies message copies.

**Why isn't a single shared topic recommended for everything?** Remote chunking requires the manager to track completed requests and receive matching replies. Pub/sub broadcast can make multiple workers run the same chunk, while log-based topics like Kafka require custom design for correlation, consumer group/offset handling, and result tracking.

## 7. Delivery Semantics: Sent, Received, Processed, Acknowledged

There are at least four distinct milestones:

```text
Manager publishes request
    -> broker confirms receipt of request
    -> worker consumer receives request
    -> worker writes DB and sends reply
    -> manager receives reply and updates step state
```

**Publisher confirm** only proves the broker accepted or handled the publish per broker semantics; it **does not prove a worker committed business work**. **Consumer ACK** tells the broker the message may be treated as received/handled at the consumer's ACK point; it also **does not prove the manager received the reply**.

### 7.1. Why Does At-Least-Once Usually Lead to Reprocessing?

Suppose a worker commits to the DB and crashes before sending the reply or ACKing the message:

```mermaid
sequenceDiagram
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Database
    M->>B: ChunkRequest(jobId=7821, sequence=17)
    B->>W: Deliver request
    W->>D: Write data
    D-->>W: Commit succeeded
    Note over W: Worker crashes before reply/ACK
    B-->>W: Request may redeliver to another worker
    Note over M,B: Manager has not received ChunkResponse
```

If the message is redelivered, **the same chunk can run a second time**. Conversely, if the message is ACKed before DB commit and the worker crashes, the request loses automatic redelivery. You cannot fuse DB and broker transactions into one atomic unit merely by using `DirectChannel` or enabling retries.

To prevent data loss and duplication:

1. Make writers **idempotent** using an agreed business key or unique constraint.
2. When needed, maintain an inbox/deduplication table keyed finely enough to distinguish `job/run + chunk/item`, updated in the same transaction as the business write.
3. For external side effects like sending emails, calling payment APIs, or emitting events, use an outbox or appropriate idempotency keys.
4. Design the order **DB commit – publish reply – consumer ACK** around the listener container's real transaction boundaries; inspect crash windows between operations.
5. Configure bounded retries, backoff, and DLQs so data errors do not loop in infinite requeues.

**Never claim end-to-end exactly-once** merely because a broker has transactions or publisher confirms. Business-level exactly-once requires verified deduplication rules, transactions, and recovery procedures.

### 7.2. Do Not Equate Broker Retry with Spring Batch Retry

| Mechanism | Retry unit | Where configured | What to check |
| --- | --- | --- | --- |
| Broker redelivery | One request/reply message | Listener container, ACK/NACK, retry/DLQ | Message can re-run or arrive late |
| Item/chunk processing retry | Processor/writer logic and related exceptions | Spring Batch and worker logic | Side effects must be idempotent; no unbounded loops |
| Job restart | A new `JobExecution` under the same `JobInstance` | `JobRepository`, reader checkpoint, job parameters | Dispatched chunks lacking replies may need reconciliation |

When designing, document **who** decides retries, **how many times**, **after what delay**, and **who** handles DLQ messages. If both broker and application retry without bounds, a single error can trigger a retry storm.

## 8. Headers, Converters, and Version Compatibility

Remote chunking transfers objects containing both business payloads and metadata. A converter error can strike **before worker logic even runs**; a header-mapping error can leave a completed chunk unrecognized by the manager.

Verify the following:

- Manager and workers share compatible **library versions** for item schemas, `ChunkRequest`, and `ChunkResponse`.
- Converters support the message data types; if using JSON, define required fields, `BigDecimal`/datetime formats, versions, and unknown-field policies explicitly.
- Do not enable unrestricted Java native deserialization from untrusted sources; allowlist required classes and lock down queue publish permissions.
- Correlation/sequence headers are **mapped across both outbound and inbound adapters**. Some adapters map only standard AMQP/JMS headers by default and drop custom headers.
- Bound message sizes; oversized chunks inflate RAM, network latency, queue depth, and redelivery duration.
- During multi-version rolling deployments, preserve backward/forward contract compatibility; test Manager vA against Worker vB before sharing a queue.

Do not replace `ChunkRequest` with custom JSON holding `items` while dropping `jobId`, `sequence`, or `StepContribution` and expect the worker builder to work out of the box. Custom wire protocols require matching conversion and handling at both ends.

## 9. Tuning Concurrency and Backpressure Through the Broker

Suppose the manager produces `1,000,000` items with `chunkSize=500`, roughly **2,000 chunk requests**, excluding empty/trailing chunks if your implementation uses them. If 8 worker consumers run concurrently, queued requests far exceed active workers.

Primary tuning knobs:

| Knob | Effect | Risk when pushed too high |
| --- | --- | --- |
| `chunkSize` | Items per request and messaging overhead | Large payloads, long transactions, more items retried on error |
| Worker process count | Total distributed processing capacity | DB/API overload, extra JVM/process overhead |
| Consumer concurrency | Concurrent requests inside each worker | Writer/DB pool contention, loss of ordering |
| Broker prefetch | In-flight/unacked messages buffered per consumer | Workers hoard messages, skewed load balancing, RAM pressure |
| Queue depth / in-flight limit | Absorbs speed mismatch between sides | Higher latency, more dispatched work before errors surface |
| Connection pool | Total DB connections across all workers | Connection exhaustion or DB saturation |
| Reply consumption capacity | Manager result-collection speed | Reply backlog and manager timeouts despite healthy workers |

**Backpressure** means limiting how many requests the manager pushes into the system when workers or the broker fall behind. Never raise `prefetch` blindly and assume throughput rises; it can simply inflate unacked message counts without increasing committed items/sec.

In remote chunking, **the manager still reads and builds chunks**. If the reader is the bottleneck, adding workers won't help; if workers are CPU-bound, adding workers can help; if the shared DB is the bottleneck, adding consumers can worsen lock waits.

### 9.1. Illustrative Sizing Calculation

Suppose measurements show:

```text
Manager generates requests:  100 chunks/sec
Each worker processes:        15 chunks/sec
4 workers:                   ~60 chunks/sec
8 workers:                  ~120 chunks/sec (assuming DB is not yet saturated)
```

With 4 workers, the request queue tends to accumulate ~40 chunks/sec while the manager keeps reading at the same pace. With 8 workers, theoretical worker capacity exceeds the request generation rate, yet end-to-end throughput still cannot exceed what the manager produces. This is only a rough model; measure live queue depth, message age, broker publish latency, and committed item counts.

## 10. Failure Scenarios: Where Are Messages Stuck?

| Symptom | Area to inspect | How to verify/resolve |
| --- | --- | --- |
| Request queue grows steadily | Workers, consumer concurrency, or slow DB/API | Measure worker duration, DB locks, connection waits; scale within limits |
| Request queue empty, step not finished | Reply queue, manager reply channel, pending requests | Match replies by `jobId/sequence`; check ACKs, consumer, and timeouts |
| Workers finished, manager waiting for replies | Reply route, converter/header mapping, or crashed manager | Check routing key/queue, correlation headers, DLQ, and logs |
| A chunk is processed twice | Broker redelivery after crash or retry | Enforce idempotency keys; inspect ACK/commit boundaries |
| Some messages fail deserialization | DTO schema or converter version mismatch | Align contract, serialization format, and type allowlist |
| Queue still holds messages from old jobs | Missing TTL/cleanup policy or aborted run | Identify ownership, per-run isolation, and safe stale-message handling |
| Multiple managers, replies go missing | Competing consumption on a shared reply queue | Route replies per manager/run and verify correlation |
| Worker crash causes requeue loop | Unbounded retries, missing DLQ | Cap attempts, add backoff, classify errors, handle DLQ |
| Producer sees publish success but no output | Confirm ≠ worker commit | Trace full chain request → write → reply and inspect target store |

With `RabbitMQ`, monitor **ready messages**, **unacked messages**, consumer count, publish/ack/redelivery rates, dead-letter count, and connection/channel errors. With `JMS`, analogous concepts usually appear as queue depth, delivery attempts, consumer sessions, and DLQ counts; exact metric names vary by broker.

## 11. End-to-End Tracking in Spring Batch

`JobRepository` records the manager's `JobExecution` and `StepExecution` status. In remote chunking, individual worker processes do not each hold their own `StepExecution`, so job/step table rows **do not equal** broker request counts.

Querying the manager step:

```sql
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
ORDER BY STEP_EXECUTION_ID;
```

Combine metrics from both sides:

| Measurement point | Metrics to collect | Purpose |
| --- | --- | --- |
| Manager | `jobExecutionId`, `stepExecutionId`, chunks sent/awaiting reply, read duration | Spot reader/manager bottlenecks |
| Broker | Queue depth, message age, unacked, redeliveries, DLQ, publish confirms | Detect transport congestion and message loss |
| Worker | Chunks received/processed/failed, processor/writer duration, CPU/GC | Evaluate individual worker capacity |
| Target DB/API | Rows committed, slow queries, connection/lock waits, non-DB errors | Verify actual business execution |
| Manager reply path | Replies received, correlation mismatches, timeouts, pending requests | Catch workers finishing while replies stall |

Never rely solely on `WRITE_COUNT` to prove accurate processing when redeliveries occur. Reconcile committed business IDs against the input snapshot, checking uniqueness and emitted side effects. For long-term metrics, avoid tagging every `jobExecutionId` or `sequence` because of extreme cardinality; keep granular IDs in logs/traces with appropriate retention.

## 12. Restarts, Stale Messages, and Transaction Boundaries

A realistic scenario:

1. The manager sends `ChunkRequest(sequence=17)` and then loses connectivity.
2. A worker processes it successfully and sends `ChunkResponse(sequence=17)`.
3. The manager crashes before recording the reply and checkpoint.
4. A scheduler restarts the same `JobInstance`; one or more chunks may be re-emitted while stale messages still sit in the request/reply queues.

What to design:

- **Keep the input snapshot and job/run identity stable**; do not alter source data or naming rules between the initial run and restart without accounting for replay.
- **Prevent stale replies from applying to a new job execution**. Define clear correlation rules, stale-message handling, and cleanup.
- **Verify writer deduplication** for already-committed chunks/items; never substitute random message IDs for business keys if deduplication must span restarts.
- **Set meaningful timeouts**: waiting too briefly fails jobs while workers are still working; waiting too long delays detecting dead workers.
- **Document transaction boundaries** across source reads, request publishing, worker execution, reply publishing, and ACK. Broker and database rarely share an automatic global transaction.
- **Run failure injection tests**: kill a worker after DB commit but before ACK; restart the manager with unconsumed replies; pause the broker; delay or duplicate replies.

In the manager builder example, `maxWaitTimeouts(...)` only governs wait cycles at the end of the step; tune it alongside channel receive timeouts, chunk length, broker load, and worker-failure plans. Never mask a misconfigured reply route behind a massive timeout.

## 13. Minimum Integration Test Plan

A lab should use a **real broker or equivalent environment**, not just two `DirectChannel`s inside one JVM, because routing, ACK, and redelivery bugs only surface across real middleware.

1. Seed 1,000 invoices with unique IDs, `chunkSize=100`, and two worker consumers.
2. Run normally; verify workers receive all requests, the manager gets all replies, and the target holds all 1,000 IDs.
3. Kill one worker **before DB write**; verify unacked requests redeliver per broker policy.
4. Kill one worker **after DB commit but before reply/ACK**; confirm idempotency and redelivery produce zero duplicate business records.
5. Temporarily block the reply route; observe reply backlog and manager wait behavior.
6. Scale consumers to 4 and 8, measuring throughput, queue depth, and DB connections/locks to locate saturation.
7. Restart the manager under the same `JobInstance` after an error; reconcile processed items, leftover messages, and metadata.
8. Inject a poison/bad-schema message in a test environment; verify converter rejection, DLQ routing, and absence of infinite requeue loops.

### Data Invariants to Verify

```text
Valid input business IDs = 1,000
Valid committed business IDs = 1,000
IDs appearing more than once in final output = 0
Requests awaiting reply without reconciliation after job end = 0
```

The first two invariants are business requirements; the last must be verified against protocol state and message cleanup policies. A `COMPLETED` job that still produced duplicate side effects fails acceptance.

## 14. Self-Check Exercises

**Question 1.** The manager uses a `DirectChannel` for request output and configures no outbound broker adapter. Will a worker running on another machine receive messages?

**Answer:** No. `DirectChannel` only delivers messages within the same application context/JVM. An adapter or gateway is required to transmit messages across middleware.

**Question 2.** Why does a `QueueChannel` for manager replies not mean replies are stored durably?

**Answer:** A default `QueueChannel` stores messages in JVM memory. If the broker already ACKed the reply before the manager processed it and the JVM crashes, the reply is lost from the internal queue; durability and ACK boundaries must be designed explicitly.

**Question 3.** A worker commits to the DB and crashes before sending a reply. The broker may redeliver the request. Can you claim exactly-once processing solely by configuring durable queues?

**Answer:** No. Durable queues preserve messages according to broker guarantees; they do not make DB writes idempotent. Business keys/deduplication or coordinated transactions are still required.

**Question 4.** Four worker processes listen for requests, but a fanout exchange routes to four separate queues—one per worker. Is this still competing-consumers load balancing?

**Answer:** No. Fanout can copy every request to all four queues. To process each chunk once logically, use a shared queue/consumer group and proper routing.

**Question 5.** The request queue is empty, yet the manager is not `COMPLETED`. Where should you check first?

**Answer:** Check the reply queue, reply adapter/channel, correlation, wait timeouts, and pending chunk state; an empty request queue does not prove the manager received every reply.

## 15. References

- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): `outputChannel(MessageChannel)`, `inputChannel(PollableChannel)`, `chunk(...)`, and manager writer.
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): worker `IntegrationFlow`, processor/writer, request/reply channels.
- [Spring Batch 5.2 API — ChunkRequest](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkRequest.html) and [ChunkResponse](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/ChunkResponse.html): request/reply chunk metadata.
- [Spring Batch — Scaling and Parallel Processing: Remote Chunking](https://docs.spring.io/spring-batch/reference/scalability.html#remote-chunking): manager/worker model and when remote chunking fits.
- [Spring Integration — AMQP Outbound Channel Adapter](https://docs.spring.io/spring-integration/reference/amqp/outbound-channel-adapter.html) and [Inbound Channel Adapter](https://docs.spring.io/spring-integration/reference/amqp/inbound-channel-adapter.html): routing keys, consumers, ACKs, header mapping.
- [Spring Batch Integration — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): request/reply topology and Spring Integration broker integration.

**Key takeaway:** Spring Integration `MessageChannel`s connect components inside an application; **adapters** connect channels to a **broker**; the broker distributes requests/replies across processes; Spring Batch aggregates chunk results and manages job state. A healthy remote chunking architecture requires **correct routing, preserved correlation, transparent ACK/transaction boundaries, idempotent writers, backpressure, and two-way monitoring** before scaling worker counts.

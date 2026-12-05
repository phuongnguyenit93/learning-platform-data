# Single Consumer per Message in Remote Chunking

In **Spring Batch remote chunking**, the manager reads data and splits it into chunks; multiple workers running in separate processes or machines receive chunks via middleware to process and write results. To scale the number of workers without duplicating work, each chunk processing request must be delivered to **a single consumer in the worker pool**, rather than broadcasting the same request to every worker. This is a foundational requirement for middleware used in remote chunking.

This lesson belongs to the **Remote Chunking Middleware** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The goal is to understand the *single consumer per message* mechanism accurately, how to configure a competing-consumers model, distinguish message ownership from an exactly-once processing guarantee, and operate safely when scaling workers for high-volume workloads.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain why each *chunk request* should be delivered to only one worker per delivery attempt.
2. Distinguish **queues with competing consumers** from **publish/subscribe broadcasting each message to multiple subscribers**.
3. Choose how to use a JMS queue, RabbitMQ queue, or Kafka consumer group based on middleware characteristics.
4. Design *acknowledgement*, redelivery, idempotency, and worker-to-manager reply handling.
5. Verify that the system truly distributes work, detect duplicates, monitor backlogs, and locate bottlenecks when scaling.

## 2. What Does Single Consumer Mean Exactly?

Suppose the manager creates three requests, each containing a chunk of 100 records:

| Request | Records | Worker assigned on first delivery |
| --- | --- | --- |
| `C-101` | 1–100 | Worker A |
| `C-102` | 101–200 | Worker C |
| `C-103` | 201–300 | Worker B |

Three workers listen on the same queue, but **each specific message is delivered by the broker to one consumer**, and different messages can be processed concurrently on different workers. It does not require pinning a worker to a specific chunk type, nor does it require having only one worker in the entire system.

Two ideas are frequently confused:

- **Single consumer *per message delivery***: when dispatching a request, the broker picks one available consumer. When multiple consumers subscribe to the queue, they compete to receive different messages.
- **Exactly-once business processing**: the business effect of a request occurs only once across the entire job lifecycle, including crashes and restarts. Using competing consumers alone **does not** automatically provide this guarantee.

If Worker A already updated the database but lost its connection before acknowledging the message, the broker may redeliver `C-101` to Worker B. That is **two executions over time**, even though each delivery selected only one consumer. The application must tolerate this scenario.

> Practical rule: **each request has one consumer per delivery; data writes must be safe when a request is redelivered**.

## 3. Where This Requirement Fits in Spring Batch Architecture

Remote chunking splits a chunk-oriented step into two sides:

- **Manager** owns the `ItemReader`, creates `ChunkRequest`s from items, and sends requests over an outgoing channel. The manager receives `ChunkResponse`s to aggregate results and step status.
- **Worker** receives requests, runs `ItemProcessor` (if present) and `ItemWriter`, and sends replies back. Multiple workers share the request source to distribute load.
- **Middleware** transports requests and replies, handling delivery, message storage, acknowledgements, redelivery on failure, and recovery support.

~~~mermaid
flowchart LR
    S[(Data source)] --> M["Manager<br/>ItemReader → chunk"]
    M -->|ChunkRequest| Q[("Request queue<br/>competing consumers")]
    Q -->|pick one consumer| A["Worker A"]
    Q -->|or| B["Worker B"]
    Q -->|or| C["Worker C"]
    A --> D[(Data target)]
    B --> D
    C --> D
    A -->|ChunkResponse| R[("Reply queue")]
    B -->|ChunkResponse| R
    C -->|ChunkResponse| R
    R --> M
~~~

The three edges from the request queue to the three workers represent **three candidate destinations**; they do not mean a message is copied three times. If a request is delivered to A, B and C do not also receive that request in the same delivery.

Spring Batch Integration provides components such as `ChunkMessageChannelItemWriter`, `ChunkRequest`, `ChunkResponse`, and manager/worker builders to implement the exchange. In remote chunking, reading and chunking remain centralized on the manager; adding workers only helps when processing/writing is more expensive than reading and sending. If the manager or target database is already saturated, adding consumers may not increase throughput.

### 3.1. Do Not Confuse Request and Reply

Two logical flows are normally required:

| Flow | Content | Meaning of single consumer |
| --- | --- | --- |
| Request | Manager → workers | A chunk request is delivered to one worker per delivery |
| Reply | Worker → manager | Replies must reach the exact waiting manager/step; if multiple managers exist, they must be routed or correlated properly |

You cannot assume that because the request queue works properly, the reply queue is automatically correct. The system must also preserve request–reply correlation metadata and handle late, duplicate, or lost replies.

## 4. How Do Competing Consumers and Publish/Subscribe Differ?

### 4.1. Correct Setup: Multiple Workers Sharing One Logical Queue

For example, the broker has queue `batch.chunk.requests` and three workers consume from that queue:

~~~text
Manager -- C-101, C-102, C-103 --> batch.chunk.requests
                                          |
                           +--------------+--------------+
                           |              |              |
                        Worker A       Worker B       Worker C
                           |              |              |
                         C-101          C-103          C-102
~~~

Which worker receives which message depends on dispatch scheduling, available consumers, unacked message counts, prefetch, and broker policy. Distribution generally does not guarantee strict round-robin; the goal is **splitting work, not duplicating work**.

### 4.2. Incorrect Request Setup: An Independent Subscription per Worker

Suppose the manager publishes `C-101` to a topic, and each worker has its own subscription/queue:

~~~text
                          +--> subscription-A --> Worker A --> processes C-101
Manager -- C-101 --> Topic
                          +--> subscription-B --> Worker B --> processes C-101
                          +--> subscription-C --> Worker C --> processes C-101
~~~

Result: all three workers can write the same chunk. If the writer increments balances, deducts inventory, or calls APIs with side effects, business corruption can occur even when every worker succeeds.

For **remote chunking requests**, use a *work queue* model or an equivalent *consumer group* mechanism. Pub/sub can fit broadcasting events to multiple independent systems, but not splitting a single workload across workers.

### 4.3. Comparison of Common Middleware

| Middleware | How to get one consumer per delivery | Common pitfalls |
| --- | --- | --- |
| **JMS** | Multiple `MessageListener`s consuming **the same Queue** | Using a Topic or separate durable subscriptions causes each subscriber to receive its own copy |
| **RabbitMQ / AMQP** | Workers consume **the same queue**, optionally with multiple consumers per worker | Binding each worker's separate queue to the same fanout exchange broadcasts duplicate work |
| **Kafka** | Workers share **the same `group.id`**; each partition is assigned to one consumer in the group at a time | Using different `group.id` values gives each group the full stream; useful consumers are capped by partition count |

Kafka is an offset-based log, not an AMQP/JMS-style work queue with per-message acks. When using Kafka as a transport, design adapters, offset commits, retries, and reply routing to fit Spring Batch Integration rather than treating Kafka mechanics as a drop-in queue clone.

Some systems require ordering by business key. **Single consumer per message does not guarantee global ordering**. You may need key-based routing into a partition/sequential lane, or a writer that tolerates out-of-order execution. Locking the entire queue to a single consumer usually negates scaling benefits.

## 5. Acknowledgement, Redelivery, and Reliability

Remote chunking middleware typically aims for three properties:

1. A message successfully sent by the manager must survive broker/worker failures per the chosen durability policy.
2. Each time the broker delivers a request, one consumer receives ownership to process it.
3. If successful processing is not confirmed, the request can be **redelivered** per retry/ack policy.

Together, these three properties usually yield **at-least-once delivery**, meaning *duplicate processing is possible*. A broker cannot automatically make a DB write and a message ack atomic when they belong to two independent transactional resources.

### 5.1. Typical Sequence

~~~text
1. Manager builds C-101 and sends it to the durable request queue.
2. Broker delivers C-101 to Worker A; message is in-flight/unacked.
3. Worker A processes items and commits business changes.
4. Worker A sends a success response to the reply stream.
5. Consumer/broker completes ack according to the configured transport mechanism.
6. Manager correlates the response with request C-101 and aggregates StepContribution.
~~~

This is a mental model, not a promise that every adapter strictly executes steps 3–5 in that exact order. Inspect transaction boundaries, ack semantics, and reply handling for your specific technology.

### 5.2. Failure Point Analysis

| When failure occurs | Risk | Desired design |
| --- | --- | --- |
| Before worker commits DB | Request is incomplete | Rollback; broker can redeliver |
| After worker commits DB but before ack | DB has changed, broker may redeliver | Idempotent writer or deduplication inside the same business transaction |
| Broker considers request complete, but reply never reaches manager | Manager waits or times out | Reply/state recovery mechanism, in-flight tracking, and correlation handling |
| Worker receives a request from a previous run | Risk of repeating business effects | Recognize already-processed requests, avoid duplicate writes, preserve reply contract |
| Message fails repeatedly | Infinite retries, queue blockage | Bounded retries, backoff, and dead-letter queue for separate handling |

**Do not ack early just to shrink queue backlog.** If you ack before durably saving results and the worker crashes, the message can be lost before the job performs the work. Conversely, late ack can increase redeliveries; handle this at the data layer.

In Spring AMQP, `AcknowledgeMode.AUTO` means the container acks after the listener completes normally—it does **not** mean the broker auto-acks on delivery. `AcknowledgeMode.MANUAL` requires the application to explicitly ack/nack; it fits special coordination or control needs, but demands strict error handling. Defaults, retries, and requeuing depend on listener container configuration.

## 6. Ensuring Business Effects Are Not Duplicated

Each chunk request typically includes an item list and metadata for the manager to correlate results. However, **deduplicating by chunk sequence number alone is insufficient**: two different jobs can both have chunk 1, and a restart can produce new requests with overlapping work ranges. Choose an identifier scoped appropriately.

Distinguish two levels of idempotency:

- **Chunk/message level**: use a stable request identifier within the exact execution context (e.g., execution identity plus sequence) to avoid executing the exact same request repeatedly. On broker redelivery, the worker must still satisfy the reply protocol; never silently drop a request and leave the manager waiting forever.
- **Business/item level**: use a durable unique business key, such as `order_id` + `calculation_version`, so even a job rerun or a new chunk containing the same order will not apply side effects twice.

### 6.1. Idempotent Writer Example

Suppose a job computes order totals, aiming for one summary row per `order_id`. In PostgreSQL:

~~~sql
CREATE TABLE order_summary (
    order_id BIGINT PRIMARY KEY,
    total_amount NUMERIC(18, 2) NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Can be re-executed for the same order_id without inserting extra rows.
INSERT INTO order_summary (order_id, total_amount)
VALUES (:order_id, :total_amount)
ON CONFLICT (order_id)
DO UPDATE SET
    total_amount = EXCLUDED.total_amount,
    updated_at = now();
~~~

Here the write is a **deterministic target-state assignment**, so retrying with the same values does not double-add money. By contrast:

~~~sql
-- Not idempotent: running twice adds the amount twice.
UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;
~~~

For operations that inherently produce side effects such as transferring funds, sending emails, or calling payment APIs, use an **idempotency key honored by the target**, unique constraints, or a processing ledger combined with transactions/outbox. Do not rely solely on memory inside one worker: a request can be redelivered to another worker.

### 6.2. Request-Level Deduplication Table

An illustrative approach is:

~~~sql
CREATE TABLE processed_chunk_request (
    request_scope VARCHAR(160) NOT NULL,
    chunk_sequence INT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (request_scope, chunk_sequence)
);
~~~

`request_scope` must be built from a stable identifier suited to the request lifecycle, distinguishing jobs/steps as needed. In Spring Batch, `ChunkRequest` accessors can differ across versions (for example, job identification in 5.x vs. 6.x APIs), so check the exact version in your project.

During processing, marking the request and updating business data should occur in **the same transaction of the same database** whenever possible. If the processed marker commits first and the business write fails, redelivery is wrongly skipped. If the business write commits before the marker is saved, redelivery can still double-write. You also need to store or reconstruct a valid reply when encountering a duplicate message to honor the manager's contract.

Do not build a custom deduplication layer outside the Spring Batch pipeline that bypasses retry/skip and how the framework computes `StepContribution`. When message-level deduplication is needed, integrate it at a well-understood transaction boundary and test duplicate-reply scenarios.

## 7. Reference Configuration with Spring Batch Integration

Spring Batch Integration provides builders to construct the worker's chunk processing flow. The Java example below illustrates **Spring Batch 5.x** (verify API signatures if using 6.x):

~~~java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
class RemoteChunkWorkerConfiguration {

    @Bean
    IntegrationFlow remoteChunkWorker(
            MessageChannel incomingChunkRequests,
            MessageChannel outgoingChunkReplies,
            ItemProcessor<Long, OrderSummary> orderProcessor,
            ItemWriter<OrderSummary> orderWriter) {

        return new RemoteChunkingWorkerBuilder<Long, OrderSummary>()
                .itemProcessor(orderProcessor)
                .itemWriter(orderWriter)
                .inputChannel(incomingChunkRequests)
                .outputChannel(outgoingChunkReplies)
                .build();
    }
}
~~~

`OrderSummary` is an illustrative business type; `MessageChannel`s, processor, writer, and broker connections must be declared separately. This example shows only the **worker flow**; it does not create queues, configure message converters, define the manager job, or cover every operational concern.

All worker instances can share the same flow configuration. What enforces single-consumer semantics is **how the `incomingChunkRequests` inbound adapter consumes from the broker**: every worker must consume from the same logical work queue (or the same consumer group if using a Kafka-like transport).

### 7.1. Example Concurrency Limits for a RabbitMQ Listener

For an application using **Spring AMQP `@RabbitListener` and SimpleRabbitListenerContainer** consuming from a single queue, an illustrative configuration is:

~~~yaml
spring:
  rabbitmq:
    listener:
      simple:
        concurrency: 2
        max-concurrency: 4
        prefetch: 1
        acknowledge-mode: auto
~~~

This configuration tunes that specific listener container; **it does not automatically apply** to every Spring Integration AMQP inbound adapter. For Spring Integration adapters, apply concurrency/prefetch/ack settings directly to the container the adapter actually uses. Avoid creating a separate request queue per worker.

`prefetch: 1` helps limit unacked messages per consumer during slow processing, enabling fairer distribution in some scenarios; it is an initial test setting, not the universal optimum for all workloads. You can raise prefetch when processing is fast and the broker/DB have headroom, after measuring.

### 7.2. Queue Naming and Routing Design

Example for one job with one worker pool:

~~~text
Direct exchange: batch.remote.request
Routing key:     order-summary.chunk
Shared queue:    batch.order-summary.requests
Consumers:       worker-1, worker-2, worker-3

Reply exchange:  batch.remote.reply
Reply queue:     batch.order-summary.replies.<manager-instance>
~~~

Names are illustrative only. If multiple managers or multiple jobs run concurrently, specify reply scoping and ensure each manager receives only its own responses. Never broadcast replies to all managers and let each manager filter ad hoc; design controlled routing/correlation.

Especially with **JMS + Spring Integration**, headers used for reply correlation/aggregation such as `correlationId`, `sequenceNumber`, and `sequenceSize` must pass through mappers and adapters. Some Spring Integration versions enforce a header allowlist; if mapping is missing, workers finish requests yet the manager still fails to aggregate replies.

## 8. Choosing Consumer Count Without Breaking Correctness

Single consumer does not forbid concurrency. If there are 12 independent requests and 4 consumers, up to 4 requests can run simultaneously across the 4 consumers (excluding prefetch buffering). Approximate capacity:

\[
\text{Ideal max worker throughput (chunks/s)}
\approx \frac{\text{active consumer count}}{\text{average processing time per chunk (s)}}
\]

For example, if each chunk takes 0.4 s on average and 6 consumers stay busy, ideal worker-layer capacity is about **15 chunks/s**. If the manager only supplies 8 chunks/s, workers sit idle; if the target DB can handle only 10 chunks/s, scaling to 12 consumers will not lift throughput to 30 chunks/s.

While tuning, monitor these together:

| Observation | Indication | Where to investigate |
| --- | --- | --- |
| `ready/queued` grows steadily, workers always busy | Processing rate is slower than request dispatch rate | CPU, chunk processing duration, consumer count, DB slowness |
| `unacked/in-flight` is high while write throughput is low | Slow workers, excessive prefetch, or stalled tasks | Latency, thread dumps, transactions, network |
| Workers idle, manager emits few chunks | Bottleneck in reader/manager or data source | Reader queries, request network transfer, chunk size |
| DB connection pool exhausted, deadlocks rising | Target oversubscription | Reduce concurrency, check indexes/locks and transactions |
| Delayed replies, manager timeouts | Reply channel bottleneck or correlation error | Reply queue, header mapping, manager consumer, request ID logs |
| Redeliveries/DLQ rising | Repeated failures or consumer crashes | Retry/backoff, business errors, poison messages, deduplication |

Do not increase consumers based on queue length alone. Measure **completed chunks/s, p95/p99 latency, CPU, I/O, DB connections, lock waits, redelivery counts**, and error rates. A concurrency change may speed up light loads while collapsing the target DB under real traffic.

### 8.1. Thread Safety Is Still Mandatory

A single worker instance can run multiple listener threads. `ItemProcessor`, `ItemWriter`, services they invoke, and any caches/shared state must be thread-safe. Avoid mutable instance fields holding `currentOrder` or `currentChunk` if shared across threads. Prefer immutable data, call-local state, and properly thread-safe writers.

Single consumer per request **does not** guarantee a Spring bean is accessed by only one thread. When ordering per account/order is required, use business locks, key-based routing, or explicit serialization; never assume one queue means one thread.

## 9. Restart, Retry, and Duplicate Message Rules

A job may restart after either the manager or a worker stops. The manager normally restores job state from `JobRepository`, while the broker may still hold unacked requests or late replies. Distinguish:

- **Worker retry**: retrying a request/item according to a retry policy upon transient failure. Requires backoff and retry caps.
- **Broker redelivery**: the broker re-dispatches an unacked message; a different worker instance may receive it.
- **Job restart**: creating the next step execution from repository-saved state; this can generate requests containing business data processed previously.

Healthy operation requires workers whose business effects are safe to repeat and a manager that does not lose track of completed requests. Real guarantees depend on transport, transactions, and framework configuration; **never call the whole system "exactly once" just because each queue delivery has one consumer**.

When replies are duplicated, the manager/reply aggregator must behave predictably. When a reply is lost after DB commit, raising timeouts alone does not solve the root cause. For complex integrations, design state recovery, response deduplication, or an outbox for events/replies based on system boundaries, and verify via crash tests.

### 9.1. DLQ Policy

An undecodable message, constraint-violating record, or permanent business error should not requeue forever. Use bounded retries and route to a **dead-letter queue (DLQ)** with enough metadata for investigation:

~~~json
{
  "job": "orderSummaryJob",
  "requestId": "job-instance-87/chunk-12",
  "messageId": "C-101",
  "attempt": 5,
  "errorType": "InvalidOrderData",
  "errorSummary": "Missing currency for order 9012"
}
~~~

This is an illustrative observability payload, not Spring Batch's default `ChunkRequest` format. DLQ handling must distinguish messages safe to replay as-is from messages requiring data fixes before replay; every replay must still pass through idempotency controls.

## 10. Single-Consumer Test Scenarios

Deploy an environment with one manager, one request queue, and three workers. Tag each request with a stable observability ID; log on start, commit, reply, and ack. Using test data, run the following checks:

| Test | Action | Expected result |
| --- | --- | --- |
| 1. Load sharing | Send 100 independent chunks, three workers listening on one queue | Multiple workers process different requests; one request is not fanned out to all three simultaneously as three copies |
| 2. Wrong topology | Temporarily switch to three separate queues/subscriptions, one per worker | Observe duplicated request execution; confirm this topology is invalid |
| 3. Crash before commit | Kill a worker before transaction commits | Request is redelivered or handled by failure policy; DB holds no partial effects |
| 4. Crash after commit, before ack | Simulate lost ack after DB commit | Redelivery may occur; final business outcome is not duplicated |
| 5. Duplicate reply | Resend a reply for the same request in testing | Manager does not double-count contribution and logs/handles clearly |
| 6. Manager/reply failure | Temporarily block replies or strip correlation headers in staging | Metrics/alerts flag waiting requests; root cause is identifiable without false job success |
| 7. Scale workers | Compare 1, 2, 4, 8 consumers on identical workload | Throughput rises until a bottleneck hits; final record counts and business values stay identical |

Before production, fix an input test dataset and verify invariants:

~~~text
Final unique order_summary count
    == valid orders requiring aggregation

total_amount for each order
    == value computed from the trusted source

No request is silently dropped
    and every failed request leaves a trace for remediation
~~~

When counting *request receipts* in logs, a single request may appear multiple times due to retries. What must hold is **no intentional fan-out of one work item to multiple workers** and **no duplicated business effects**.

## 11. Common Misconceptions

| Claim | Assessment and reason |
| --- | --- |
| "For single consumer, you can run only one worker." | **False.** Multiple workers can compete on the same queue; each request goes to one consumer per delivery. |
| "One queue with three consumers processes every message exactly once." | **False.** A crash after commit but before ack can trigger redelivery; idempotency is required. |
| "Giving each worker its own queue bound to a fanout exchange balances load." | **False.** Fanout copies messages to every bound queue. |
| "Enabling manual ack achieves exactly-once." | **False.** Ack is not automatically atomic with DB transactions and replies. |
| "One consumer per message guarantees global ordering." | **False.** Multiple messages run concurrently and can finish out of order. |
| "Adding consumers always increases throughput." | **False.** The manager, broker, target DB, connections, or locks can be the bottleneck. |
| "With Kafka sharing one `group.id`, you can scale consumers infinitely." | **False.** Active parallel consumers in a group are practically bounded by the number of assigned partitions. |

## 12. Self-Check Questions

1. Why is a JMS Topic with three independent subscriptions dangerous for remote chunking requests, even if all three workers succeed?
2. Distinguish delivering a message to one consumer **at a time** from requiring a business effect to **occur only once**.
3. A worker finishes writing an order and crashes before ack. Which components must work together to handle the redelivered request?
4. When scaling from 4 to 8 workers leaves throughput flat while DB lock waits climb, what should you inspect and adjust first?
5. If the request queue works fine but the manager hangs waiting for replies, which topology and metadata items should you check?

**Answer hints:** (1) A Topic delivers copies to multiple subscriptions, causing the same chunk to be processed multiple times. (2) The first is broker delivery semantics; the second is an end-to-end system property requiring idempotency/transactions. (3) Broker redelivery, idempotent worker, transactions, and reply/manager correlation. (4) Inspect DB contention and reduce/throttle concurrency. (5) Reply route/queue, reply consumer state, `correlationId`, and required sequence headers.

## References

- [Spring Batch Reference — Scaling and Parallel Processing, Remote Chunking](https://docs.spring.io/spring-batch/reference/scalability.html): manager/worker model and middleware requirements for remote chunking.
- [Spring Batch Reference — Externalizing Batch Process Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): using Spring Integration, request/reply flows, and JMS header mapping notes.
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/current/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): reference for configuring the worker flow; verify against your exact version.
- [Spring AMQP — Message Listener Container Configuration](https://docs.spring.io/spring-amqp/reference/amqp/containerAttributes.html): concurrency, prefetch, ack, and listener container attributes.
- [Apache Kafka — KafkaConsumer API](https://kafka.apache.org/39/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html): consumer groups and partition assignment rules.

**Key takeaway:** Remote chunking scales by letting multiple workers **compete for distinct chunk requests** over a shared work stream. The "single consumer per message" requirement governs per-delivery routing; reliability across retries, restarts, and redeliveries still depends on transaction design, idempotency, and reply correlation.

# Worker Processes `ChunkProcessor` in Remote Chunking

In **Spring Batch Remote Chunking**, the *manager* is responsible for reading data, grouping elements into chunks, and dispatching them over a messaging system. **Workers** receive chunks, execute the `ChunkProcessor` logic (typically comprising an `ItemProcessor` and an `ItemWriter`), and send results back to the manager. This organization lets you scale out the number of workers for large datasets while keeping input reading and job coordination state on the manager.

This lesson belongs to the **Remote Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module: focusing on the lifecycle of a chunk inside the worker, processor/writer configuration, transaction boundaries, parallel execution, retry/restart, operations, and bottleneck measurement. The content assumes compatible Spring Batch and Spring Batch Integration components; the illustrated API signatures target the Spring Batch 5.x line and should be verified against your actual dependency versions.

## 1. Where Does the Worker Sit in the Architecture?

```mermaid
flowchart LR
    S[(Data source)] --> R[Manager: ItemReader]
    R --> C[Manager: assemble chunk]
    C --> Q[(Request queue / channel)]
    Q --> W1[Worker 1: ChunkProcessor]
    Q --> W2[Worker 2: ChunkProcessor]
    Q --> WN[Worker N: ChunkProcessor]
    W1 --> D[(Write target)]
    W2 --> D
    WN --> D
    W1 --> P[(Reply queue / channel)]
    W2 --> P
    WN --> P
    P --> M[Manager: correlate replies, update StepExecution]
```

In the standard model:

| Component | Primary Responsibility | Important Notes |
|---|---|---|
| Manager | Reads via `ItemReader`, defines chunk boundaries, sends `ChunkRequest`, receives `ChunkResponse`, coordinates step progress | The manager can become a bottleneck when reading or sending/receiving messages is slow. |
| Broker/transport | Transfers requests and replies between processes | Requires configuration for durability, acknowledgment, redelivery, queue limits, and latency monitoring. |
| Worker | Receives one request, runs `ChunkProcessor`, sends result or error | Does not re-read the source dataset for this chunk; scales out via multiple instances. |
| `JobRepository`/metadata | Records job/step state for monitoring and restart | Orchestration state belongs to the manager; never treat worker memory as the source of restart state. |
| Target datastore | Persists write effects of `ItemWriter` | Needs transactions and duplicate-write protection against redelivery. |

Remote chunking differs from **remote partitioning**: remote partitioning assigns *partitions/step executions* so each worker independently reads a data slice; remote chunking sends **items already read and grouped into chunks by the manager** for workers to process and write.

## 2. What Does `ChunkProcessor` Actually Do?

`ChunkProcessor<I>` is the component that executes processing on a `Chunk<I>` in Spring Batch's chunk-oriented processing infrastructure. In the common `SimpleChunkProcessor<I, O>` implementation, work is organized into two phases:

1. Iterate through each input item, invoking `ItemProcessor<I, O>` to transform or validate data. If `process` returns `null`, that item is **filtered** out of the output.
2. Invoke `ItemWriter<O>` with the resulting items to persist to the target. An unhandled exception during processing or writing fails the request and flows through the configured error-handling policy.

`StepContribution` is used to accumulate counts related to chunk processing; the handler packages that information into a response so the manager can correlate it to the matching request. Returning a **successful** processing reply does not mean the entire pipeline is durably checkpointed: the broker, write transaction, and manager metadata are separate boundaries.

```mermaid
sequenceDiagram
    autonumber
    participant M as Manager
    participant Q as Request channel
    participant W as Worker/Chunk handler
    participant CP as ChunkProcessor
    participant DB as Database
    participant P as Reply channel
    M->>Q: ChunkRequest (item list, ID/correlation)
    Q->>W: Deliver request
    W->>CP: Process chunk
    CP->>CP: ItemProcessor for each item
    CP->>DB: ItemWriter persists data
    DB-->>CP: Commit or transaction failure
    CP-->>W: Processing result / exception
    W->>P: ChunkResponse (result / error)
    P-->>M: Reply matching request
    M->>M: Aggregate contributions, continue/mark failed
```

In real execution flows, the transport can redeliver a request. Therefore, workers must be designed to receive the same work again without corrupting business data.

### Commonly Confused Concepts

- **`ChunkRequest`**: the message containing read items along with metadata for tying execution and replies together; exact serialization format depends on version and transport.
- **`ChunkProcessor`**: the component that transforms items and writes output. It does not manage reading the input source.
- **Chunk handler**: the integration layer that receives requests, invokes `ChunkProcessor`, and builds `ChunkResponse`. Applications typically configure the handler via builders rather than decoding requests manually.
- **`StepContribution`**: metrics contributed by a chunk to the step, such as read/filtered/written counts; it is not a distributed transaction spanning worker and manager.
- **Chunk size**: the number of items the manager packs into each request, a parameter affecting network cost, memory, latency, and the scope of rework on failure.

## 3. Configuring the Worker with Spring Batch Integration

Conceptually, a worker needs: an **inbound request channel**, an **outbound reply channel**, an optional `ItemProcessor`, an `ItemWriter`, and infrastructure moving messages to and from the broker. Spring Batch Integration provides `RemoteChunkingWorkerBuilder` to wire these components into the chunk handler mechanism.

The example below uses Java 17+, Spring Batch 5.x, and PostgreSQL. Scenario: each `Order` is transformed into an aggregated `PaymentProjection` record and written to the target table keyed by `order_id`. This example illustrates **worker** configuration; `workerRequests` and `workerReplies` must be connected to the actual broker via Spring Integration adapters compatible with the manager.

```java
import java.math.BigDecimal;

import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.integration.config.annotation.EnableBatchIntegration;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.messaging.MessageChannel;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

record Order(String id, BigDecimal amount) {}
record PaymentProjection(String orderId, BigDecimal total) {}

@Configuration
@EnableBatchIntegration
class RemoteChunkWorkerConfiguration {

    @Bean
    IntegrationFlow workerFlow(
            RemoteChunkingWorkerBuilder<Order, PaymentProjection> workerBuilder,
            @Qualifier("workerRequests") MessageChannel requests,
            @Qualifier("workerReplies") MessageChannel replies,
            ItemProcessor<Order, PaymentProjection> processor,
            ItemWriter<PaymentProjection> writer) {

        return workerBuilder
                .itemProcessor(processor)
                .itemWriter(writer)
                .inputChannel(requests)
                .outputChannel(replies)
                .build();
    }

    @Bean
    ItemProcessor<Order, PaymentProjection> orderProcessor() {
        return order -> {
            if (order.amount() == null || order.amount().signum() < 0) {
                throw new IllegalArgumentException("Invalid amount: " + order.id());
            }
            return new PaymentProjection(order.id(), order.amount());
        };
    }

    @Bean
    TransactionTemplate workerTransaction(PlatformTransactionManager transactionManager) {
        return new TransactionTemplate(transactionManager);
    }

    @Bean
    ItemWriter<PaymentProjection> projectionWriter(
            JdbcTemplate jdbc, TransactionTemplate workerTransaction) {
        return chunk -> workerTransaction.executeWithoutResult(status -> {
            for (PaymentProjection item : chunk) {
                jdbc.update("""
                    INSERT INTO payment_projection(order_id, total)
                    VALUES (?, ?)
                    ON CONFLICT (order_id)
                    DO UPDATE SET total = EXCLUDED.total
                    """, item.orderId(), item.total());
            }
        });
    }
}
```

Core points from the example:

- `RemoteChunkingWorkerBuilder` takes the processor and writer and wires the flow: receive request → process chunk → emit reply. Internally, the chunk handler delegates to the chunk processing mechanism; you do not manually write a message-polling loop or call `process` from a controller.
- `ItemProcessor` **holds no shared mutable state** and causes no external side effects. Pure transformations are the safest choice when scaling workers or concurrency threads.
- `TransactionTemplate` wraps all writes for a chunk into **one local database transaction**. If the third statement fails, earlier statements in the same transaction roll back provided they share the same transaction manager/data source.
- PostgreSQL `ON CONFLICT` requires a unique constraint on `payment_projection(order_id)` and turns the write into an *upsert*. For the same item and value, receiving the request again does not create duplicate rows.
- `workerRequests` and `workerReplies` are logical channels. If they are merely in-memory `DirectChannel`s without broker adapters, the system **does not yet communicate across processes**.

The example omits broker setup, schema migrations, security, and fault-tolerance options to keep focus on the worker. You must configure matching message converters between manager and workers, request/reply correlation IDs, acknowledgment modes, flow control, and error policies suited to your adapter.

### If You Need to Configure `ChunkProcessor` Directly

At its core, the processor is typically equivalent to:

```java
// Illustrates the chunk processing component, not a complete worker flow.
ChunkProcessor<Order> chunkProcessor =
        new SimpleChunkProcessor<Order, PaymentProjection>(orderProcessor, projectionWriter);
```

`SimpleChunkProcessor` is a good fit when filter/process/write logic is straightforward. When you need complex item-level retry or skip behavior, use the fault-tolerant chunk processing mechanism matching your Spring Batch version and test how failures affect the whole chunk and reply; never assume `faultTolerant()` configured on the manager automatically governs an `ItemProcessor` running inside a worker process. Manually invoking `ChunkProcessor` also does not replace the chunk handler, which remains responsible for constructing and correlating `ChunkResponse`.

## 4. Lifecycle of a Request Inside the Worker

1. **Receive request:** the broker delivers a message to a consumer; the payload is deserialized according to the agreed format. The message must carry request identifiers so the manager recognizes the reply.
2. **Validate and guard input:** check schema compatibility, required fields, and size limits. Do not assume a request is always valid just because it came from the manager.
3. **Process:** the handler calls `ChunkProcessor`; the processor may filter items, enforce business rules, and produce outputs. Logic must not store mutable counters in singletons or depend on arrival order across workers.
4. **Write:** the writer applies changes within an appropriate transaction. Database or API calls should be bounded by connection pools, timeouts, and explicit retry policies.
5. **Reply:** the handler emits the result or failure; the reply path needs sufficient durability and correlation so the manager never loses track of processed chunks.
6. **Complete delivery:** broker acknowledgment/redelivery must coordinate with writing and sending the reply. Exact operation names, ack timing, transactions, and settings depend on the broker/adapter; never assume a DB commit automatically acknowledges the message.

For a chunk of 500 items, `ItemProcessor` may turn 500 items into 490 valid items, filtering 10 by returning `null`, and `ItemWriter` then writes those 490 results. If an unhandled exception occurs, the system must clearly decide whether **the whole chunk fails**, **a specific item retries**, or **it is skipped per policy**. Never swallow exceptions and return a success reply when data was not fully persisted.

## 5. Transactions, Redelivery, and Data Correctness

### No Automatic ACID Transaction Across Manager, Broker, and Worker

A single execution involves at least three distinct persistent states: checkpoint/metadata on the manager, message state in the broker, and business data in the writer. Committing in one place **does not** implicitly commit the others. Therefore, never treat a success reply as proof of system-wide *exactly-once* guarantees.

| Failure Scenario | Possible Consequence | Mitigation |
|---|---|---|
| Worker dies before DB write | Broker may redeliver the unacknowledged request | Use durable queues, bounded redelivery, and consumer recovery. |
| Partial write then failure | Target data could be left inconsistent if statements autocommit | Wrap the writer in one local transaction; roll back the entire chunk. |
| DB commits but reply is lost | Manager may wait, time out, retry, or re-dispatch work | Idempotent writer, stable correlation, monitor reply queue. |
| Reply sent but manager fails before checkpoint | Restart may re-dispatch an already-written chunk | Persist idempotent write effects keyed by business key, test real restarts. |
| Permanently failing request redelivers endlessly | Poison message keeps consumers busy and clogs the queue | Cap retry attempts, route to dead-letter queue, alert, manual remediation flow. |

**Idempotency** is the most important worker design requirement when writes may be re-executed:

- For **upsert/projection** writes, enforce a unique key on a stable business identifier and update to the same result on repeated requests.
- For **ledger entries/debits/emails**, a simple upsert may not suffice. Use a dedup table or idempotency key alongside the business mutation, recorded in the **same transaction** as the primary effect; for external APIs, use API idempotency keys or an outbox.
- Prefer item-level business keys (e.g., `order_id` + event type), because relying solely on chunk sequence numbers can break when a restart alters chunk boundaries or item grouping.
- Never use a `static Set`, local memory cache, or thread-local as the sole ledger: multiple workers have separate memory, and in-memory state is lost on process restart.

Example tracking table design for a non-overwrite side effect:

```sql
CREATE TABLE processed_event (
    event_id VARCHAR(128) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- In the same transaction as the business mutation:
INSERT INTO processed_event(event_id)
VALUES (:event_id)
ON CONFLICT (event_id) DO NOTHING;

-- Execute the side effect only when the INSERT added one row.
```

This is a **conceptual pattern**, not sufficient SQL by itself to guard an external-service side effect. The application must inspect the inserted row count, execute data writes within the same transaction, and design a separate outbox/idempotency flow for operations outside the DB transaction.

### Distinguishing Retry, Redelivery, and Restart

| Mechanism | Unit of Work | Triggered By | Controls Required |
|---|---|---|---|
| Transient error retry | One business call or write operation | Fault-tolerance/worker logic | Max attempts, retryable exceptions, backoff, duplicate side effects. |
| Broker redelivery | Same message/request | Broker and consumer acknowledgment | Delivery count cap, DLQ, duplicate messages, duplicate replies. |
| Job restart | Re-running step/job from metadata | Manager + `JobRepository` | Reader state, in-flight request state, writer idempotency. |

If a worker calls a slow API and hits a timeout, enforce timeouts and retry only business-approved transient errors. Never infinitely retry data errors such as missing codes or invalid schemas. Some brokers retry at the *message* level while worker logic also retries per item; coordinate both layers to avoid unexpected retry multiplication.

In this model, **a worker should not restart the entire Job on its own** when one chunk fails. The manager determines step/job state, while messaging handles request redelivery per agreed policy.

## 6. Thread Safety When Scaling Out Workers

Remote chunking scales by running multiple worker instances or increasing consumer concurrency (if supported by the adapter). Each worker may process different chunks simultaneously; within one process, multiple requests can also share singleton beans.

Practical rules:

- Keep `ItemProcessor` **stateless**: keep intermediate variables local to methods, and avoid storing `currentOrder`, `lastResult`, plain counters, or mutable `ArrayList`s on singleton fields.
- `ItemWriter` must tolerate concurrent chunk invocations. `JdbcTemplate` is safe to share under normal configuration, with connections managed per transaction; never share a `Connection`, `PreparedStatement`, or mutable buffer across requests.
- If an item must be processed **strictly in order** relative to another item sharing the same business key, add locking, versioning/optimistic locking, key-based partitioning, or per-key serialization at the message/DB layer. Scaling workers can cause chunks to finish out of dispatch order.
- Do not assume `@StepScope`, `ExecutionContext`, `JobParameters`, or thread-locals from the manager process transfer intact to workers. Pass minimal business data through supported contracts and test step-context creation against your framework version.
- Size concurrency to target resources, not just worker CPU. If each request holds a DB connection, total concurrent consumers must fit within connection pool limits and database write capacity.

Example of **incorrect** shared state:

```java
class UnsafeProcessor implements ItemProcessor<Order, PaymentProjection> {
    private String currentOrderId; // overwritten when multiple threads invoke process

    @Override
    public PaymentProjection process(Order order) {
        currentOrderId = order.id();
        return new PaymentProjection(currentOrderId, order.amount());
    }
}
```

The simple fix is using purely local variables and returning the result directly like `orderProcessor` above. If caching is unavoidable, define synchronization, sizing, and invalidation explicitly; even a thread-safe cache does not guarantee cross-machine business ordering.

## 7. Operating Workers: Measure, Detect, and Resolve Bottlenecks

When scaling from 2 to 8 workers barely changes throughput, the bottleneck may be a **slow manager reader**, a **congested broker**, a **slow target database**, or an **exhausted connection pool**. Observe the entire request → worker → reply path rather than looking only at worker CPU.

| Metric | Meaning | Signal Worth Investigating |
|---|---|---|
| Request queue depth, oldest message age | Wait time before a worker picks up work | Steady queue growth: processing capacity lags behind manager dispatch rate. |
| Active requests, chunk processing time p50/p95 | Worker execution duration | p95 climbs after scaling out: DB/API or lock contention may be overloaded. |
| Retry/redelivery/DLQ counts | Transient and persistent errors | Rising alongside falling throughput: many requests are being reworked. |
| Reply queue depth and reply wait time | Health of the return path | Writer committed but manager has not received results: risk of timeout/replay. |
| DB write latency, connection pool active/wait | Target datastore capacity | Workers waiting on connections or locks: optimize SQL/target before adding consumers. |
| Items/sec, chunks/sec, filtered/error counts | Business output and effective rate | High chunk throughput but low item throughput may indicate chunks are too small. |

In principle, end-to-end throughput is capped by the slowest link:

```text
system throughput <= min(
    manager item read/dispatch rate,
    total worker item processing capacity,
    broker request/reply transfer rate,
    target database or API throughput
)
```

Suppose each worker can process a 100-item chunk in 2 seconds; 6 workers have a theoretical capacity of roughly 300 items/sec before other overhead. If the database can safely sustain only 180 writes/sec, adding more workers usually just lengthens queues and contention. This is a **capacity estimate** that must be verified under realistic load with representative item counts, payload sizes, and processing time distributions.

**Chunk size tuning tip:** overly small chunks generate excessive request and reply messages; overly large chunks bloat message size, memory usage, write transaction duration, and failure rework cost. Test with representative data (e.g., 50, 200, and 500 items/chunk), measuring p95 duration, retries, queue depth, and DB load. Avoid optimizing purely for average throughput if tail latency or error rates spike noticeably.

### Quick Troubleshooting Table

| Symptom | Check First | Typical Action |
|---|---|---|
| Request queue grows, workers mostly idle | Adapters, subscriptions, consumer groups, broker permissions | Fix connectivity/consumers, verify requests reach the right channel. |
| Worker CPU high, DB healthy | Heavy processor, allocations/GC, data structures | Profile processor, optimize algorithms; scale horizontally after measuring. |
| More workers yet flat throughput | DB locks, pool saturation, write throughput, manager read rate | Lower concurrency, improve batch SQL/indexes/pool, or scale target capacity carefully. |
| Duplicate DB rows after restart | Business keys, dedup logic, and INSERT statement type | Add unique keys and an idempotent writer; retest lost-reply scenario. |
| Manager waits forever despite DB having rows | Reply channel, correlation, TTL, timeout, deserialization errors | Fix reply contract/routing; cross-check request IDs and worker logs. |
| One message loops repeatedly | Root exception, delivery count, DLQ, bad-data handling | Classify errors; route unrecoverable errors to DLQ with controlled handling. |

For cross-process tracing, log valid identifiers such as `jobExecutionId`, `stepExecutionId`, request/chunk correlation ID, worker instance, and duration; use distributed tracing when available. Avoid logging full item payloads or sensitive data. Keep message schemas synchronized during rolling updates and alert on slow replies, rising DLQ counts, or growing queue backlogs.

## 8. Test Procedure Before Running High-Volume Loads

1. **Happy path:** have the manager dispatch multiple chunks; verify every request receives a matching reply and target row counts plus processed/filtered counters match source data.
2. **Processor data error:** intentionally inject invalid items; verify exception types, skip/retry policy, step status, and error logging. Never turn errors into silent successes.
3. **Writer rollback:** force an error on the Nth write statement; verify the local transaction leaves no half-written chunk and the message follows error policy.
4. **Mid-flight worker loss:** kill an instance mid-processing and restart consumers; verify redelivery and zero duplicate records.
5. **Lost reply after commit:** simulate a writer commit where the reply never reaches the manager; verify repeat execution triggers no second side effect.
6. **Manager restart:** stop the job/manager while requests are in flight, then restart via Spring Batch restart mechanics; verify total item counts, metadata status, and zero lost or duplicated business data.
7. **Stress test:** scale worker count and chunk size systematically, recording throughput, p95 latency, connection pools, and queues; identify a stable concurrency level before production rollout.

A benchmark proves performance only when comparing **before/after** numbers on the same dataset under equivalent resource limits. A restart test proves safety only when real failures are injected right at commit, broker reply, and manager checkpoint boundaries.

## 9. Scalable Worker Design Checklist

- [ ] Workers receive only manager-read items and use Spring Batch Integration's `ChunkProcessor`/handler to process and write.
- [ ] Requests and replies use consistent schemas, serialization, correlation, queues/channels, and timeouts across manager and workers.
- [ ] Processor holds no shared mutable state; writer uses local transactions and does not rely on chunk completion order unless guaranteed.
- [ ] Write effects enforce unique keys/idempotency; tested for successful commit with lost reply.
- [ ] Transient error retries are bounded; permanently invalid records are logged with a handling path such as DLQ or operational workflow.
- [ ] Logging/tracing and metrics cover queues, workers, replies, DB, retries, and throughput.
- [ ] Restart, redelivery, rollback, and concurrency tested under realistic load before scaling out workers.

**Key takeaway:** The worker running `ChunkProcessor` consumes manager-dispatched chunks, performs transformations/writes, and reports outcomes. Reliability does not depend solely on `ItemProcessor`/`ItemWriter` code: it requires coordinating local transactions, idempotency, messaging contracts, retry/restart mechanisms, and resource observability. Only once these foundations are verified does adding workers genuinely scale Spring Batch for large workloads.

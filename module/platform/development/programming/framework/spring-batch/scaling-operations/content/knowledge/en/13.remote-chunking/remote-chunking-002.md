# Manager Reads Items and Dispatches Chunks in Remote Chunking

## 1. Problem: When Reading and Processing Have Different Characteristics

A batch job needs to read 5 million transactions from a centralized database, evaluate heavy business rules, and write the results to a target system. If reading, processing, and writing all run inside a single JVM, the application can become bottlenecked by CPU or worker wait time even when the data source still has plenty of capacity to supply items.

In the **Remote Chunking** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module, we split responsibilities so that **the manager reads items, groups them into chunks, and sends chunks over middleware, while workers receive chunks to process and write**. This architecture aligns with the module's goal of scaling Spring Batch for large workloads while measuring bottlenecks, ensuring thread safety, handling retry/restart, and operating jobs within real resource limits.

By the end of this lesson, you should be able to:

- Accurately explain the responsibilities of the manager and workers in remote chunking.
- Trace the journey of a chunk from `ItemReader` to request message, worker processing, and reply back to the manager.
- Distinguish remote chunking from multi-threaded steps, local chunking, and remote partitioning.
- Analyze transaction boundaries, message acknowledgment, duplicate delivery/processing scenarios, and restart behavior.
- Propose strategies for load distribution, backpressure, limiting in-flight chunks, monitoring, and operations.
- Outline Spring Batch Integration configuration and test critical failure scenarios.

> **Key takeaway:** In remote chunking, **the manager owns the input reading stream and decides which chunks are sent**. Workers typically run `ItemProcessor` and `ItemWriter`; workers **do not independently read separate input partitions** as in remote partitioning.

## 2. Overview of Manager → Middleware → Workers Architecture

Three primary component groups:

1. **Manager:** runs the job/step, hosts the `ItemReader`, gathers items into chunks according to the commit interval, dispatches chunk processing requests, and tracks replies.
2. **Middleware:** delivers requests to workers and replies back to the manager. For example, a message broker/channels with Spring Integration; this communication layer requires durability, acknowledgment, timeout, and error-handling policies.
3. **Worker:** receives a chunk, invokes `ItemProcessor` for each item if present, invokes `ItemWriter` for the processed items, and reports the result back to the manager following the framework protocol.

```mermaid
flowchart LR
    subgraph M["Manager JVM"]
      R["ItemReader"] --> C["Assemble chunk"]
      C --> Q["Send ChunkRequest"]
      ACK["Receive ChunkResponse"] --> S["Track step results"]
    end

    subgraph B["Messaging middleware"]
      REQ["Request channel / queue"]
      REP["Reply channel / queue"]
    end

    subgraph W["Worker JVMs"]
      W1["Worker A: process → write"]
      W2["Worker B: process → write"]
      W3["Worker C: process → write"]
    end

    Q --> REQ
    REQ --> W1
    REQ --> W2
    REQ --> W3
    W1 --> REP
    W2 --> REP
    W3 --> REP
    REP --> ACK
```

A common source of confusion is the word **chunk**. A chunk does not necessarily map to a fixed worker, a data partition, or a transaction spanning multiple machines. A chunk is simply the batch of items sent by the manager. The broker or distribution mechanism can deliver consecutive chunks to different workers.

### Illustrative Example

A reader returns 1,000 items ordered by ID. With a chunk size of 100, there are roughly 10 chunks assuming no read errors or early termination conditions.

- The manager reads the first 100 items, packages them into chunk 1, and sends the request.
- Worker B receives chunk 1, processes it, and writes the data.
- While waiting for the reply, the manager can continue dispatching subsequent chunks depending on the in-flight request limit configuration.
- Worker A may finish chunk 2 before Worker B completes chunk 1.
- The manager receives the results, correlates them with the corresponding requests, and updates progress according to the framework mechanism.

**Chunk completion order is not guaranteed.** If the business requirement demands output in ID order, the design must enforce ordering at the data layer or choose a different processing model.

## 3. Specific Responsibilities of the Manager

### 3.1. The Manager Is the Input Reading Point

In a typical remote chunking model:

```text
Manager:
    read(item 1)
    read(item 2)
    ...
    read(item N)
    build chunk of N items
    send chunk to request channel
    track matching reply

Worker:
    receive chunk
    process(item) if processor exists
    write(processedItems)
    return processing status
```

The reader can use JDBC cursor/paging, files, or any other source supported by Spring Batch. Because the reader lives on the manager, **the data stream flows from the source through the manager before reaching workers**, and fetch, serialization, network, and memory costs can become bottlenecks on the manager.

In remote partitioning, the manager assigns data ranges or partition instructions and each worker opens its own reader for its assigned slice. The two models diverge right at where the reader lives.

### 3.2. The Manager Builds Chunks, Not Heavy Business Processing by Default

Suppose we configure these components:

- `ItemReader<OrderEvent>` on the manager: reads `OrderEvent` records.
- `ItemProcessor<OrderEvent, SettlementRow>` on the worker: performs calculations and data enrichment.
- `ItemWriter<SettlementRow>` on the worker: writes reports.

If the processor is genuinely CPU-heavy, adding workers can increase throughput. However, if JDBC reading already consumes most of the runtime or each item is huge, scaling out workers will yield little gain.

### 3.3. The Manager Controls the Job/Step Lifecycle

The manager's `JobRepository` stores `JobInstance`, `JobExecution`, `StepExecution` metadata, and restart state. The manager consumes replies to determine which chunks have been processed under the Spring Batch Integration messaging contract.

Do not assume that "the manager received a reply" equates to an ACID transaction spanning both the broker and the worker. Manager state, broker messages, and worker commits belong to separate boundaries unless you deliberately implement a fully supported distributed transaction mechanism.

## 4. What Gets Sent Over the Middleware?

### 4.1. Requests Carry the Items of a Chunk

Spring Batch Integration provides the building blocks for remote chunking and request/reply messages, conceptually represented as `ChunkRequest` and `ChunkResponse`. A request carries the list of items to process along with metadata to correlate replies back to dispatched work. A reply reports the processing outcome so the manager can continue orchestration.

This is a **logical representation**, not the official wire/JSON format of the library:

```json
{
  "stepExecutionId": 1234,
  "chunkSequence": 17,
  "items": [
    {"orderId": 901, "amount": 150000},
    {"orderId": 902, "amount": 210000}
  ],
  "correlationKey": "step-1234-chunk-17"
}
```

In a real implementation, **do not manually alter Spring Batch Integration's internal payload** based on the example above. Use the message classes, converters, and serializers appropriate for your Spring Batch/Spring Integration version.

### 4.2. Outbound and Reply Channels Must Align

The manager has an **outbound request channel** and an **inbound reply channel**. Workers use the corresponding inbound request and outbound reply channels, typically via integration flows wired to the broker.

| Flow | Starts At | Ends At | Must Guarantee |
| --- | --- | --- | --- |
| Chunk request | Manager | One processing worker | Routing, payload compatibility, redelivery, and message size limits |
| Chunk reply | Worker | Manager | Correlation, timeouts, and replies not getting lost or misrouted to another step |
| Error / dead-letter | Broker or worker | Operations system | Preserving root cause and business key for analysis |
| Metrics/logs | Manager + worker | Monitoring | Tracing across the same job, step, request, and worker |

**The request queue and reply queue serve different roles.** If replies are routed to the wrong destination, a worker may commit to the DB while the manager waits until timeout.

### 4.3. Payload Size Is a Real Cost

If each transferred item serializes to an average of 2 KiB, a 500-item chunk equals roughly 1,000 KiB of raw payload before headers and framing overhead. Larger chunks reduce request count but inflate message size, increasing latency and memory pressure across producer, broker, and consumer.

In a message-based item-shipping architecture, verify:

- Do items serialize and deserialize reliably across manager and worker versions?
- Are there oversized objects, JPA entities still attached to a persistence context, or sensitive fields?
- What are the broker's message size limits, in-flight limits, and prefetch settings?
- Will payload schemas change during a rolling upgrade of manager and workers?

Prefer clean DTOs containing only what processing needs. Avoid shipping entire object graphs if workers only inspect a few fields.

## 5. End-to-End Processing Chain of a Chunk

Suppose chunk C42 needs to be read and written:

1. The manager runs its `Step` chunk loop, reads items, and assembles C42.
2. The manager's message-sending component dispatches C42 onto the request channel/broker.
3. The broker delivers the request to an available worker.
4. The worker receives the request, the processor transforms each item, and the writer persists the results.
5. The worker builds a reply per protocol and sends it to the reply channel.
6. The manager receives the reply, correlates it to chunk C42, continues processing, and updates step/checkpoint state via the framework.
7. Once all required chunks are confirmed successful and the reader reaches end-of-input, the manager completes the step according to completion criteria.

```mermaid
sequenceDiagram
    participant R as Reader
    participant M as Manager
    participant B as Broker
    participant W as Worker
    participant D as Target DB
    R->>M: Return items for chunk C42
    M->>B: Send request C42
    B->>W: Deliver request C42
    W->>W: Process items in chunk
    W->>D: Write output
    D-->>W: Write result / local commit
    W->>B: Send reply C42
    B-->>M: Return reply C42
    M->>M: Update step state
```

The diagram shows only the happy path; **there is no single network transaction** spanning all arrows. Broker delivery acknowledgment does not mean the writer has committed; a successful reply does not mean external non-DB side effects can roll back.

### Three Types of Signals to Distinguish

| Signal | What It Confirms | Does Not Guarantee |
| --- | --- | --- |
| Broker accepts request | Middleware accepted/persisted the message per configuration | Worker finished processing |
| Worker finishes write and emits reply | Worker reports it processed the chunk | Manager received it and persisted final state |
| Manager finishes step `COMPLETED` | Spring Batch orchestrated and recorded completion per workflow | No external business error or target data consistency without reconciliation |

The gaps between these signals are where lost replies, redelivery, timeouts, and duplicates occur.

## 6. Conceptual Configuration with Spring Batch Integration

Spring Batch provides a messaging integration module, **Spring Batch Integration**, for building remote chunking. On the manager side, the builder is typically `RemoteChunkingManagerStepBuilder`; on the worker side, `RemoteChunkingWorkerBuilder`. Related classes connect chunk steps with `MessageChannel`s and integration flows.

The template below illustrates the **implementation structure for Spring Batch 5.x** and is not a standalone runnable application: you must provide `JobRepository`, transaction manager, reader/processor/writer beans, channels, transport, serializers, and timeout settings matching your actual library versions.

### 6.1. Manager Step

```java
// Illustrative configuration skeleton; omits beans, imports, and integration flows.
@Bean
public Step managerStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<OrderEvent> orderReader,
        MessageChannel outboundRequests,
        PollableChannel inboundReplies) {

    return new RemoteChunkingManagerStepBuilder<OrderEvent, SettlementRow>(
                    "managerStep", jobRepository)
            .chunk(200, transactionManager)
            .reader(orderReader)
            .outputChannel(outboundRequests)
            .inputChannel(inboundReplies)
            .build();
}
```

Here:

- `orderReader` is configured only on the manager. The manager knows which item to read next.
- `chunk(200, transactionManager)` sets the commit interval and the transaction manager used for the manager's step execution; it does not create a cross-JVM transaction.
- `outboundRequests` feeds the integration flow that dispatches requests to middleware.
- `inboundReplies` receives results returned by workers for the manager to correlate.

**Verify API signatures against the installed Spring Batch Integration version.** Before running in production, fully configure messaging adapters, repository, timeouts/in-flight request limits, and lost-reply handling.

### 6.2. Worker Flow

```java
// Illustrative structure; requires beans/config for transactions and transport.
@Bean
public IntegrationFlow workerFlow(
        ItemProcessor<OrderEvent, SettlementRow> orderProcessor,
        ItemWriter<SettlementRow> orderWriter,
        MessageChannel inboundRequests,
        MessageChannel outboundReplies) {

    return new RemoteChunkingWorkerBuilder<OrderEvent, SettlementRow>()
            .itemProcessor(orderProcessor)
            .itemWriter(orderWriter)
            .inputChannel(inboundRequests)
            .outputChannel(outboundReplies)
            .build();
}
```

The worker has no `ItemReader<OrderEvent>` in the flow above; **data arrives pre-packaged inside the chunk request**. Worker transaction setup for write operations must align with how the worker consumes messages and accesses the target datastore.

Workers can run across multiple instances—for example, three containers listening to the same request destination and sharing load via broker delivery semantics. Configure consumer concurrency/prefetch and ensure **one request is processed by one worker per delivery** (though the broker may still redeliver if acknowledgment is lost).

**Do not create three broadcast-style subscriptions for the same request** if your goal is load sharing. Broadcasting delivers the same chunk to every worker and risks duplicate writes. You need competing-consumer semantics or single-worker routing.

### 6.3. Messaging Topology Is Not the Same as Batch Topology

Builder code defines the wiring between batch steps and message channels, while **transport integration flows** determine whether messages traverse RabbitMQ, JMS, or similar infrastructure. That wiring is an additional application responsibility.

An example logical topology:

```text
Manager:
  outboundRequests -> broker queue batch.chunk.requests
  inboundReplies   <- broker queue batch.chunk.replies

Workers:
  inboundRequests  <- broker queue batch.chunk.requests
  outboundReplies  -> broker queue batch.chunk.replies

Requirements:
  - Workers share load from the request queue
  - Correlation mechanism between requests and replies
  - Limits on message size, in-flight requests, and timeouts
  - Redelivery, dead-letter handling, and error reconciliation
```

The queue names above are **illustrative**, not defaults created automatically by Spring Batch. Internal channels and broker destinations must be wired consistently on both sides.

## 7. Transaction Boundaries: Do Not Confuse "Sent" with "Committed"

Remote chunking places a network boundary between manager and writer. There is no end-to-end ACID guarantee:

```text
Manager JVM                 Middleware                Worker JVM
[read / metadata] --request--> [queue] --delivery--> [process/write DB]
       ^                                                   |
       |-------------------- reply -------------------------|
```

Reading and metadata updates are coordinated by the manager, while writing occurs on the worker. Each side may use different transaction managers and data sources; the broker has its own message acknowledgment semantics.

### Scenario 1: Worker Fails Before Successful Write

The worker receives a chunk, but the processor throws an exception or the DB transaction rolls back. Depending on the handling mechanism, the request may be redelivered or an error reply sent back to the manager. Policies for retry, skip, and marking `FAILED` must be explicit; never allow infinite redelivery for an unrecoverable malformed record.

### Scenario 2: Worker Commits DB Then Reply Is Lost

1. The worker processes chunk C42, writes data to the DB, and commits.
2. The connection drops before the reply reaches the manager.
3. The manager lacks sufficient evidence to conclude chunk C42 succeeded.
4. Timeout or recovery mechanisms may trigger reprocessing of the same chunk.

In this case, the writer must be **idempotent**: a redelivery must not create duplicate business effects—for example, using a unique key `(business_date, order_id)` and controlled `UPSERT` instead of unconstrained inserts.

### Scenario 3: Manager Crashes After Sending Requests

The manager may not have persisted the corresponding checkpoint state yet while the broker still holds requests and workers may have processed them. Upon restart, item or chunk replay can occur depending on reader, repository, and middleware contracts.

**Therefore, manager restart state and worker deduplication must be tested together.** Never claim "exactly once" simply because the broker or `JobRepository` persists state.

### Scenario 4: Worker Calls an External API

Chunk C42 calls a loyalty-points API and then the DB writer fails. The external API may have already mutated external state that does not roll back with the DB. Use idempotency keys, an outbox/inbox pattern, or compensating transactions where required by the business.

| Boundary | What Can Be Guaranteed Within Scope? | What Still Requires Design |
| --- | --- | --- |
| Worker DB transaction | Commit/rollback of SQL writes in the same transaction | Retry/redelivery after commit |
| Broker ack | Delivery receipt or processing confirmation per configuration | Not equivalent to DB commit |
| Manager checkpoint | Progress persistence per Spring Batch mechanics | Lost replies or crashes between boundaries |
| External API/file | Behavior of the external system | Idempotency, compensation, reconciliation |

**Principle:** Use local transactions scoped appropriately, combined with idempotent writers and tested recovery. Only consider distributed transactions if your architecture, middleware, and all resources genuinely support them and business requirements justify the cost.

## 8. Correlation, Timeouts, and Late Replies

With multiple workers, the manager may dispatch C1, C2, and C3 back-to-back yet receive replies in the order C3, C1, C2.

Track the following:

- **Job/step identity:** replies must belong to the right execution.
- **Chunk/request identity:** which request does a reply correspond to?
- **Outcome and errors:** did the chunk succeed, fail, time out, or get processed as a duplicate?
- **Timestamps:** when was the request sent, received by a worker, and completed?
- **Terminal state handling:** after a step fails or restarts, are stale late replies handled safely?

When using Spring Batch Integration, rely on the library's built-in messaging/correlation mechanisms rather than inventing custom key strings and mutating batch state without understanding the internal flow.

### Timeout Does Not Automatically Mean Worker Failure

If the manager times out waiting for a reply, possible causes include:

1. The request has not been picked up by a worker because the queue is backed up.
2. The worker is taking longer than expected to process.
3. The worker already committed, but the reply was not sent or was misrouted.
4. The reply was sent, but the manager temporarily failed to receive it.

**Do not automatically delete written output** or create a new `JobInstance` solely because the manager timed out. Inspect request state, worker logs, target DB rows, and recovery policy.

### Dead-Letter Queues and Poison Messages

For an item that consistently causes worker errors, unbounded redelivery can tie up resources on the same chunk indefinitely. Cap retries, route to a DLQ/quarantine when appropriate, and record the root cause and business key for manual intervention or controlled replay.

Having multiple items in a single chunk makes isolating one bad item harder than single-message processing. Define which items workers may skip, how full-chunk rollback behaves, and how the manager determines which results are valid.

## 9. Thread Safety, State, and Worker Independence

A worker can receive multiple concurrent requests if consumer concurrency is configured above 1. Under concurrency:

- `ItemProcessor` should be stateless or share only thread-safe state.
- `ItemWriter` must be safe under concurrent calls and handle duplicate writes from redelivery.
- Worker connection pools and transaction managers must accommodate concurrent requests.
- Do not use simple mutable counters/caches to store business checkpoints across workers.
- Worker instances can start or stop at any time, so never rely on a worker's JVM memory to track completed items.

If workers need reference data, ensure proper cache versioning and invalidation; if they query an auxiliary data source, that is **enrichment/lookup** on the worker and does not change the principle that the manager reads the **primary input stream** in remote chunking.

**Manager thread-safety note:** Remote chunking generally relieves the manager from running heavy processors/writers, but the reader still needs proper step-level configuration. If you manually introduce multiple threads reading the same cursor and dispatching requests, that is a separate architectural change requiring renewed evaluation of thread safety and checkpointing. Never assume remote chunking makes a reader thread-safe automatically.

## 10. Throughput: How Fast Can the Manager Read vs. Workers Process?

A directional estimate:

```text
End-to-end throughput
    <= min(
         manager read + serialize rate,
         broker transfer capacity,
         sum of sustainable worker processing rates,
         destination write capacity
       )
```

Benchmark example:

| Component | Sustainable Capacity |
| --- | ---: |
| Manager read + dispatch | 12,000 items/sec |
| Middleware transfer | 15,000 items/sec |
| Four workers, ~3,500 items/sec each | 14,000 items/sec |
| Target DB steady-state writes | 9,000 items/sec |

Maximum end-to-end throughput is roughly **9,000 items/sec** before accounting for remaining overhead. Adding a fifth worker will not relieve the bottleneck at the target DB.

Before benchmarking, avoid summing theoretical worker capacities and promising an SLA. Experiments must use representative datasets and monitor **data correctness**, p95/p99 latency, retry rates, and memory.

### 10.1. Chunk Size Affects Both Sides

Large chunks:

- Reduce relative request, routing, and reply overhead per item.
- Can improve batch write efficiency.
- Increase message size, memory usage, processing/rollback duration, and redelivery cost on failure.

Small chunks:

- Distribute work more evenly and shorten per-task response times.
- Increase message traffic, metadata/correlation overhead, and commit overhead.

**Experiment:** Test chunk sizes of 100, 250, and 500 under identical conditions, measuring sustained throughput, message size, latency, broker queue depth, transaction rollbacks, and failure recovery time.

### 10.2. Limiting Concurrent In-Flight Chunks

If the manager dispatches chunks faster than workers complete them, the request queue grows continuously. This consumes broker disk/RAM, increases wait times, and makes SLAs unpredictable.

You need **backpressure** at the orchestration layer: cap in-flight requests, tune broker prefetch/concurrency appropriately, use bounded queues where possible, and alert on queue age thresholds. The in-flight limiting mechanism must match your framework and version; never place an unbounded queue between the reader and the broker.

### 10.3. The Data Model Is the Deciding Factor

Remote chunking works well when:

- The manager can read items relatively quickly.
- The processor/writer is CPU- or I/O-intensive and scales across multiple workers.
- Item payloads are compact enough to ship through middleware.
- Chunks are independent, or the writer tolerates arbitrary completion order.
- Idempotency and state observability are explicitly designed.

If the reader is stuck on a slow cursor, or each item is tens of MB, optimize the reader, change the reading strategy, or consider partitioning so workers read the source data directly.

## 11. How Does Remote Chunking Differ from Remote Partitioning?

| Aspect | Remote Chunking | Remote Partitioning |
| --- | --- | --- |
| Where primary input is read | **Manager** | **Partition workers** |
| What the manager sends | **Item data inside chunks** | Work partition metadata, e.g. ID ranges or file paths |
| What workers do | Process and write received items | Read, process, and write assigned partitions |
| Batch metadata | Manager coordinates step/chunks and replies | Manager owns partition `StepExecution`s; worker steps process separate slices |
| Network cost | Ships item payloads across middleware | Typically ships mostly partition instructions/status |
| Typical bottleneck | Manager reader + serialization + broker | Partition skew, source data contention, target DB |
| Restart | Must handle chunk replay, lost replies, and reader checkpoints | Must manage state/restart per partition |
| Best suited when | Reader is light, processing/writing is heavy, shipping items is practical | Data splits cleanly into ranges/files and workers can read independently |

Do not call remote chunking "partitioning across multiple machines." The two patterns place reading responsibility in completely different places. Likewise, **parallel steps** run distinct steps concurrently, and a **multi-threaded step** runs multiple chunks locally without shipping payloads over a broker.

## 12. Real-World Scenario: Order Risk Scoring

**Problem:** Every night there are 3 million orders. The manager reads the transactional DB sequentially with checkpointing. Each order requires CPU-intensive risk scoring, and workers write to the `order_risk_score` table keyed by `(business_date, order_id)`. The SLA requires completion before 05:00.

### Implementation Plan

1. The manager uses a reader returning an `OrderEvent` DTO with `orderId`, `businessDate`, and essential calculation fields. Avoid shipping JPA entities with lazy relationships or unused columns.
2. Start with a chunk size of 200 items; the manager dispatches requests through a request channel wired to a durable queue.
3. Four workers consume from the request queue. Each worker uses a stateless processor and a writer backed by unique keys and controlled `UPSERT`.
4. Workers send replies via Spring Batch Integration after local transaction processing/writing.
5. The manager tracks replies, step status, and checkpoints; monitoring covers both the request queue and reply queue.
6. Intentionally kill a worker after DB commit but before the manager receives the reply. Verify redelivery/restart produces no duplicate rows.
7. Scale from four to eight workers only if worker CPU is saturated and the DB, broker, and reader have headroom; measure actual throughput and SLA impact afterward.

### Rough Estimate

If sustained end-to-end throughput reaches 8,000 items/sec, processing 3 million items alone takes roughly:

```text
3,000,000 / 8,000 = 375 seconds ≈ 6.25 minutes
```

This is only a directional division, **not a committed job duration**. Total runtime is also affected by source reading, warm-up, queuing, outliers, errors/retries, reconciliation, and publishing. Measure under peak load and leave adequate headroom in the batch window.

### What State Must Be Reconciled?

- Total input count for the business date.
- Items read by the reader and items filtered/skipped by policy.
- Distinct business keys written.
- Requests pending, in-progress, timed out, or routed to DLQ.
- Chunks acknowledged by the manager and retry/redelivery counts.
- Post-restart output matching the expected input set with no missing or duplicated records.

**Do not use "replies received" as a substitute for output data quality checks.**

## 13. Fault Injection Testing and Operational Runbook

| Fault Injection Scenario | Verification Question |
| --- | --- |
| Worker crashes before write | Is the request reprocessed? Does the manager stop or time out cleanly? |
| Worker crashes after DB commit before reply | Are duplicate writes prevented? Is the writer truly idempotent? |
| Broker goes down while manager is sending | How does the manager respond? Are read chunks recovered properly? |
| Manager crashes with in-flight requests | Does restart accurately reconcile completed vs. incomplete chunks? |
| Late or duplicate reply | Does correlation hold? Does it corrupt step status? |
| Poison item inside a chunk | Are retries bounded? Is there a DLQ/quarantine with clear diagnostics? |
| Worker overloaded | How do queue depth, message age, and timeouts grow? Is backpressure active? |
| Target DB deadlock or connection exhaustion | Are rollbacks/retries scoped properly without causing retry storms? |
| Rolling deployment of manager/workers | Are converters, payload schemas, and versions compatible? |

**A minimal runbook:**

1. Inspect the manager's `JobExecution`/`StepExecution` and the timestamp of the incident.
2. Check broker request/reply queues, DLQ, message age, and consumer health.
3. Cross-reference logs by chunk/request correlation and business key against actual rows in the worker DB.
4. Identify chunks that committed with lost replies, unprocessed chunks, or poison chunks.
5. Recover under the retry/restart policy of the same `JobInstance`; avoid creating new identifying parameters to force a full input rerun.
6. After recovery, reconcile input/output counts, step state, and external side effects; publish output only after quality checks pass.

With multiple workers, log `jobName`, `jobInstanceId`, `stepExecutionId`, `chunk correlation`, `workerId`, duration, and error type. Do not dump full sensitive personal data into log messages just to "debug more easily."

## 14. Common Misconceptions

**"Remote chunking gives each worker its own reader."** Incorrect for the standard pattern: the manager reads items and sends chunks. If workers read assigned data ranges themselves, that architecture is closer to remote partitioning.

**"Broker ack means the DB write succeeded."** Broker ack confirms message handling at the middleware level, not necessarily a committed DB transaction.

**"Once the worker sends a reply, the whole job is exactly-once."** Replies can be lost after commit; the manager can restart or replay. Idempotency and reconciliation are still required.

**"Adding workers always increases throughput."** If the manager reader, network, broker, or target DB is already saturated, adding workers only increases contention and queuing.

**"Larger chunks are always better."** Oversized chunks inflate messages, lengthen retry/rollback times, clog the broker, and create work imbalance across workers.

**"All worker side effects roll back with the manager."** Worker and manager transactions do not automatically form a distributed transaction.

**"Having `JobRepository` eliminates the need for DLQ/monitoring."** Step metadata does not replace monitoring message flows, reply timeouts, queue backlogs, and transient failures.

## 15. Remote Chunking Design Checklist

- [ ] Clear justification for centralized manager reading and distributed worker processing/writing.
- [ ] Manager reader supports proper checkpointing/restart and has sufficient throughput.
- [ ] Request/reply channels, broker routing, correlation, and serializers are compatible across all parties.
- [ ] Limits configured for payload size, in-flight requests, queue length/age, timeouts, and retries.
- [ ] Worker processor/writer are thread-safe for configured concurrency and idempotent against duplicates/redelivery.
- [ ] Target DB transaction and broker ack/reply semantics are understood and tested for lost replies after commit.
- [ ] DLQ/quarantine and a poison-message handling procedure are in place.
- [ ] Metrics exist for manager, broker, workers, and DB; both throughput **and** data correctness are tracked.
- [ ] Fault injection tests executed: manager/worker crashes, broker/reply loss, restart, rolling updates.
- [ ] Remote partitioning evaluated as an alternative if the manager reader is the bottleneck or workers should read directly.

## 16. Self-Check Questions

1. In remote chunking, why can the manager still be the bottleneck even when 20 workers are deployed?
2. What is the most important difference between a remote chunking request and a remote partitioning assignment?
3. If a worker commits to the DB successfully but the manager never receives the reply, what states can arise and what data-protection strategy is required?
4. Why can increasing chunk size reduce overhead yet increase retry cost and oversized-message risk?
5. The broker acked the request, yet the worker reported a write error. Why can you not conclude the chunk completed?
6. Distinguish transport-level retry, worker business-logic retry, and Spring Batch manager restart.
7. For a workload where the reader takes 80% of the time and the processor is very fast, what should you optimize before adding workers?

**Hint for question 3:** The data may already be committed on the worker while the manager has not recorded the outcome. Retry or restart can re-execute the same chunk, so the writer needs business keys and idempotent handling, plus state reconciliation across manager, broker, and DB.

## 17. Core Takeaways

- **The manager reads items, builds chunks, and sends chunks**; workers receive chunks to process and write. This is the defining trait of remote chunking.
- A request/reply flow does not create an ACID transaction across manager, broker, and workers. You must design for timeouts, duplicates, lost replies, and restarts.
- Spring Batch Integration provides the building blocks for the manager step and worker flow; transport, serialization, observability, and error policies still require proper configuration.
- Throughput is bounded by the slowest stage among reader, middleware, workers, and destination datastore. Scaling workers requires measuring and controlling backpressure.
- If data can be split by range/file so workers can read directly, **remote partitioning** is an alternative architecture worth considering.
- Data correctness after failures and recovery is a mandatory prerequisite before declaring remote chunking a successful scaling solution.

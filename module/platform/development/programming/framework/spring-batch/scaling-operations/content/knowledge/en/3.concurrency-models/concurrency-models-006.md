# Remote chunking over middleware in Spring Batch

A batch job needs to read 20 million invoices from a centralized data source, enrich each invoice via a tax calculation service, and write results to a database. The reader can supply 15,000 items/second, while a single JVM's processor and writer can handle only around 2,000 items/second. **Remote chunking** is an option to keep the reader on a **manager** and ship chunks across middleware such as JMS or RabbitMQ to multiple **workers** running in other JVMs.

Crucial point: remote chunking is not simply "adding a queue to go faster." It changes process boundaries, transactions, replies, and error handling. A worker may commit data successfully while its reply gets lost, leaving the manager thinking the chunk never finished. Without idempotency, retries can cause duplicate business writes. Therefore, you must design **request/reply, durability, redelivery, timeouts, checkpoints, backpressure, and operations** as a distributed system.

This lesson belongs to the **Concurrency Models** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. The overall goal is scaling large data workloads with multi-threaded steps, parallel steps, partitioning, and suitable distributed processing; measuring bottlenecks; ensuring thread safety, retry/restart, job operations; and selecting architectures based on real resource capacity. The topic here is **Remote chunking over middleware**.

## 1. Learning objectives

After this lesson, you will be able to:

1. Explain the roles of **manager**, **remote workers**, **middleware**, and the flow of `ChunkRequest`/`ChunkResponse`.
2. Distinguish remote chunking from multi-threaded steps and remote partitioning.
3. Design a **work queue + reply channel** topology with competing consumers, correlation, and in-flight limits.
4. Configure a Spring Batch Integration 5.2.x skeleton using `RemoteChunkingManagerStepBuilder` and `RemoteChunkingWorkerBuilder`.
5. Analyze transaction/ACK boundaries, lost replies, redelivery, duplicates, and dead-letter queues.
6. Design writer idempotency and verifiable retry/restart policies.
7. Estimate preliminary throughput, chunk size, worker concurrency, payload size, and manager/broker/DB bottlenecks.
8. Test worker crashes, broker outages, duplicate deliveries, stale replies, and SLA compliance.

## 2. What is remote chunking?

**Remote chunking** splits execution of a chunk-oriented step across multiple **processes**:

- **Manager:** runs the Spring Batch job/step, uses `ItemReader` to fetch source items, groups items into chunks, dispatches requests to middleware, receives worker results, and aggregates step state.
- **Workers:** receive chunks already populated with items, execute `ItemProcessor` (if present) and `ItemWriter`, and reply to the manager indicating whether chunk processing succeeded or failed.
- **Middleware:** transports requests and replies across processes; coordinates competing consumers, buffering, and delivery semantics.

The manager retains responsibility for reading and **does not delegate data-range querying to workers**. Unlike remote partitioning, workers normally do not receive an independent `StepExecution` to read their own partitions.

~~~mermaid
flowchart LR
    SRC[("Data source")] --> MR["Manager JVM<br/>Spring Batch Step<br/>ItemReader"]
    MR --> CW["ChunkMessageChannelItemWriter<br/>sends ChunkRequest"]
    CW --> Q[("Request queue<br/>durable")]
    Q --> W1["Worker JVM A<br/>processor + writer"]
    Q --> W2["Worker JVM B<br/>processor + writer"]
    Q --> W3["Worker JVM C<br/>processor + writer"]
    W1 --> DB[("Output DB / API")]
    W2 --> DB
    W3 --> DB
    W1 --> RQ[("Reply queue<br/>durable")]
    W2 --> RQ
    W3 --> RQ
    RQ --> MA["Manager receives ChunkResponse<br/>correlates / aggregates"]
    MA --> JR[("JobRepository")]
~~~

A request queue has multiple **competing consumers**: each delivered message is routed by the broker to a single consumer rather than broadcast to **every worker**. The broker may redeliver the same message after a timeout, connection loss, or negative acknowledgement; "one consumer per delivery" **does not mean exactly-once business effects**.

### 2.1. Lifecycle of a chunk

Suppose the manager uses `chunk size = 200`:

1. The reader reads up to 200 items from the source for a chunk cycle.
2. The manager builds a `ChunkRequest` containing items and correlation metadata, then sends it over the **request channel** to the broker.
3. The broker delivers the message to an available worker.
4. The worker deserializes the message, runs the processor and writer, and commits transactional changes appropriately.
5. The worker builds a `ChunkResponse` and sends it back to the manager via the **reply channel**.
6. The manager matches the reply to the corresponding request, incorporates step contribution metrics, and evaluates errors and progress.
7. The manager should mark the step complete only once required chunks have been processed and acknowledged according to the configured policy.

Remote chunking lets the manager keep preparing and sending chunks while workers process earlier ones. Consequently, the manager must bound **in-flight requests** so it does not read ahead unboundedly.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant B as Request Broker
    participant W as Worker B
    participant D as Output DB
    participant R as Reply Broker
    M->>M: read + group 200 items
    M->>B: ChunkRequest(seq=17, items)
    B->>W: Deliver request
    W->>W: ItemProcessor
    W->>D: ItemWriter / commit
    D-->>W: Commit OK
    W->>R: ChunkResponse(seq=17, success)
    W->>B: ACK per adapter policy
    R->>M: Deliver response
    M->>M: Correlate + aggregate
    Note over M,R: ACK, DB commit, and reply publish do not automatically belong to one distributed transaction
~~~

The ACK ordering in this diagram is an **idealized model for discussion**, not a default applied to every adapter. Exact ACK timing before/after reply publishing, auto/manual ACK, local/external transactions, and failure cases depend on Spring Integration, listener container, and broker configuration.

## 3. Distinguishing remote chunking from other models

| Model | Who reads data? | Distributed unit | Metadata/Checkpoint | Typically chosen when |
| --- | --- | --- | --- | --- |
| Sequential chunk step | One local step | None | Local StepExecution/ExecutionContext | Workload meets SLA; simplicity prioritized |
| Multi-threaded step | Same step's reader | Chunks via a thread pool in one JVM | Usually shared StepExecution | Reader/processor/writer thread-safe; host has headroom |
| Local partitioning | Dedicated reader per partition | Worker StepExecutions across threads | Separate context per partition | Splittable files/ID ranges; per-shard restart wanted |
| **Remote chunking** | **Manager** | **Item-bearing ChunkRequest** over middleware | Manager tracks chunks/step; workers handle requests | Fast reader; heavy processor/writer |
| Remote partitioning | **Each remote worker** | StepExecution/partition and data range | Context + StepExecution per partition | Workers can read shards directly; reader must scale |

The deciding factor: **whether the manager is the bottleneck**.

If the processor takes 100 ms per item while the reader pulls 20,000 items/second, distributing workers can help. However, if the reader only supplies 1,000 items/second against a 10,000 items/second SLA, adding 50 workers will not lift that ceiling. In that case, evaluate splitting the source with partitioning or optimizing the reader, indexes, and I/O.

### 3.1. Do not confuse with single-item messaging

Remote chunking sends **a batch of items in one ChunkRequest**, not necessarily one message per item. This lowers messaging overhead, but increases payload size and the amount of work reprocessed on error. Chunk size, in-flight window, and worker count are **three distinct parameters**.

## 4. What must middleware guarantee?

Spring Batch remote chunking assumes middleware durable enough to transport chunks and replies reliably. A practical design requires:

| Requirement | Reason |
| --- | --- |
| **Durable request queue** | Broker restarts must not wipe out unprocessed requests |
| **Persistent messages** | A durable queue alone is insufficient if messages are not persisted |
| **Competing-consumer semantics** | Each request is assigned to one worker per delivery |
| **Redelivery on worker death** | Unacknowledged messages can be routed to another worker |
| **Durable/recoverable reply path** | Worker success with a lost reply can stall or fail the manager |
| **Correlation** | Manager must match each response to the exact chunk and execution |
| **Flow control / backpressure** | Prevent millions of in-flight requests when workers run slowly |
| **DLQ and bounded retries** | Poison messages must not loop forever or block indefinitely |
| **Security and compatibility** | Least-privilege publish/consume permissions, schema versioning, and serialization compatibility |

**At-least-once transport** is usually the safe design assumption: the same chunk request **may arrive multiple times**. Stronger business-level guarantees can only be claimed once the entire protocol, transactions, idempotency, and recovery flow are verified.

### 4.1. JMS, RabbitMQ/AMQP, and Kafka

- **JMS queue:** well-suited for work queues, transactions/acknowledgements, and competing consumers; distinguish queues from topics. Topic fanout to every subscriber is **not** the desired work distribution pattern.
- **RabbitMQ (AMQP):** use an exchange routing to one request queue with multiple consumers pulling from it, plus a dedicated reply queue/channel. Enable durable queues, persistent publishing, publisher confirms/returns, and consumer ACKs aligned with business boundaries. Publisher confirms alone do not make DB + broker atomic.
- **Kafka:** message-based workers can be built with a **consumer group**, but you must manage partition counts, offset commits, rebalances, request/reply correlation, and ordering. Kafka does not natively provide Spring Batch Integration's RPC/reply pattern; adapters and recovery must be custom-designed. A consumer group allows at most one active consumer per Kafka partition at a time, so concurrency is bounded by partitions.

Do not swap JMS/AMQP for Kafka solely because a Kafka cluster already exists. Check request/reply semantics, retention, payload size limits, replay behavior, and how the manager awaits outcomes.

### 4.2. Minimal topology

~~~text
Manager:
  outboundChunkRequests --> [batch.chunk.requests] --> Worker pool
  inboundChunkReplies  <-- [batch.chunk.replies]  <-- Worker pool

Optional:
  [batch.chunk.requests.dlq]  <-- rejected/poison requests
  [batch.chunk.replies.dlq]   <-- unprocessable/stale replies
~~~

Queue names here are purely illustrative. If multiple managers/JobExecutions run concurrently, ensure reply routing/correlation prevents one manager from consuming and discarding another manager's replies. Options include **per-manager/job-execution reply destinations** or a properly routing reply router with persistence. Do not simply declare a "shared reply queue" and assume Spring Batch automatically prevents competing consumers from stealing each other's responses.

## 5. ChunkRequest, ChunkResponse, and correlation

In Spring Batch Integration, the relevant classes include:

- `ChunkRequest<T>`: wraps a chunk's items along with remote processing metadata; version 5.2 includes sequence, execution identity, and `StepContribution` info.
- `ChunkResponse`: returns the chunk processing outcome and step contribution statistics.
- `ChunkMessageChannelItemWriter`: manager-side writer using Spring Integration to send requests and collect/aggregate worker replies.
- `ChunkProcessorChunkHandler`: worker handler executing the processor/writer chain on the incoming request.
- `RemoteChunkingManagerStepBuilder` and `RemoteChunkingWorkerBuilder`: builders assisting with manager/worker wiring.

You do not need to invent custom JSON payloads named `ChunkRequest` when using Spring Batch Integration's message contract. However, when **choosing custom serializers/transports**, ensure type/schema compatibility, correlation headers, and versioning match between manager and workers.

### 5.1. Identity for correlation

A request must be distinguished by **run + chunk sequence** (along with suitable routing metadata), not simply queue arrival order. Requests can complete out of order:

~~~text
Manager sends:    chunk #17, chunk #18, chunk #19
Workers finish:   chunk #18, chunk #17, chunk #19
Manager receives: response #18, #17, #19
~~~

This is normal in parallel execution. The manager must correlate replies accurately, avoiding accepting stale replies from a prior JobExecution or attributing a valid response to the wrong chunk.

**Warning:** Spring Integration correlation headers must survive transit through middleware. When using JMS or custom serializers, check header mapping for `correlationId` and any sequence/aggregation headers required by your version. If the converter drops these headers, arriving replies will fail to match requests.

### 5.2. Serialization and contract

Payloads may carry hundreds or thousands of items. Define:

- Serializable data types containing no JDBC connections, file handles, or session-bound lazy-loading entities.
- Message schema versioning and compatibility behavior when manager and workers run different versions.
- Maximum chunk payload size, broker/client limits, timeouts, and compression where appropriate.
- PII handling, encryption in transit/at rest, broker access controls, and data retention/logging policies.
- Idempotency and tracing fields derived **from durable inputs**, not random IDs that change on retry.

Avoid Java native serialization by default without evaluating security and compatibility risks. You can use versioned schemas and safe message converters suited to your stack, provided the converter preserves Spring Batch Integration's contract.

## 6. Manager configuration example with Spring Batch 5.2.x

The following example uses **Spring Batch Integration 5.2.x** APIs to illustrate the **exact wiring points** between manager and middleware. Channels are connected to **real brokers via separate adapters**; declaring channels alone without adapters will not perform remote processing.

Assume the input item is an `InvoiceRow` record. The manager only reads and dispatches `InvoiceRow` items; the processor and writer run inside worker processes.

### 6.1. Shared message contracts

~~~java
// Shared contract library for manager and workers.
// InvoiceRow.java
import java.io.Serializable;
import java.math.BigDecimal;

public record InvoiceRow(long invoiceId,
                         BigDecimal amount,
                         long sourceVersion)
        implements Serializable {}

// InvoiceResult.java
import java.io.Serializable;
import java.math.BigDecimal;

public record InvoiceResult(long invoiceId,
                            BigDecimal netAmount,
                            long sourceVersion)
        implements Serializable {}
~~~

These are example Java records. Real serializers may use JSON/Avro/Protobuf per an agreed contract; `implements Serializable` **does not force** Java native serialization over the broker.

### 6.2. Manager step reading and dispatching chunks

~~~java
import org.springframework.batch.core.Job;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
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
public class InvoiceManagerConfiguration {

    @Bean
    public Step invoiceManagerStep(
            JobRepository jobRepository,
            PlatformTransactionManager transactionManager,
            ItemReader<InvoiceRow> invoiceReader,
            @Qualifier("outboundChunkRequests") MessageChannel requests,
            @Qualifier("inboundChunkReplies") PollableChannel replies) {

        return new RemoteChunkingManagerStepBuilder<InvoiceRow, InvoiceRow>(
                "invoiceManagerStep", jobRepository)
                .chunk(200)
                .reader(invoiceReader)
                .transactionManager(transactionManager)
                .outputChannel(requests)   // manager -> broker -> workers
                .inputChannel(replies)     // workers -> broker -> manager
                .maxWaitTimeouts(40)       // number of reply wait timeouts, not 40 seconds
                .build();
    }

    @Bean
    public Job invoiceJob(
            JobRepository jobRepository,
            @Qualifier("invoiceManagerStep") Step managerStep) {
        return new JobBuilder("invoiceJob", jobRepository)
                .start(managerStep)
                .build();
    }
}
~~~

`ItemReader<InvoiceRow>` must be configured to read an immutable input snapshot and support checkpointing if the job needs restarts. You can use `JdbcPagingItemReader`, `FlatFileItemReader`, or another suitable reader; do not leave datasources or queries unspecified in production.

Key points:

- `RemoteChunkingManagerStepBuilder` builds a manager-side writer dedicated to sending chunks. **Do not call `writer(customWriter)`** to replace it; actual business writing runs on workers.
- `chunk(200)` controls items per normal chunk request, not worker count or queue prefetch.
- `outboundChunkRequests` and `inboundChunkReplies` are **Spring Messaging channels**; they must connect to real broker outbound/inbound adapters.
- `inputChannel` on the manager in API 5.2 expects a `PollableChannel`. Do not arbitrarily swap in a `DirectChannel` when compiling against this builder.
- `maxWaitTimeouts(40)` is the **maximum number of wait timeouts**; actual duration depends on the receive timeout configured in the messaging gateway/template. Do not assume "40 means 40 seconds."
- The manager uses `JobRepository` to store JobExecution/StepExecution state. Remote chunking workers **do not by default create a separate JobInstance/StepExecution per chunk**.

### 6.3. Where does broker wiring live?

~~~text
Manager Spring Integration:
  MessageChannel outboundChunkRequests
      -> outbound adapter / gateway
      -> durable request queue

  durable reply queue
      -> appropriate inbound adapter / bridge
      -> PollableChannel inboundChunkReplies
~~~

In production code, define `@Bean` channels and `IntegrationFlow`/adapters connecting the queues, selecting serializers/header mappers, destinations/routing, error channels, and confirmation/ack policies. No single wiring setup fits every JMS/RabbitMQ/Kafka deployment by default.

**Execution note:** the Java snippet in section 6.2 is a *manager step* configuration ready to integrate into an application, **not a standalone end-to-end runnable sample**, because the reader, channels, and middleware adapters are supplied outside the snippet.

## 7. Worker configuration example with Spring Batch Integration

Workers do not read the invoice source directly. They receive `InvoiceRow` items inside a chunk request, compute fees, and write results. In Spring Batch Integration 5.2.x, the builder constructs an **IntegrationFlow** hosting the chunk handler.

~~~java
import java.math.BigDecimal;
import java.math.RoundingMode;

import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Configuration
public class InvoiceWorkerConfiguration {

    @Bean
    public ItemProcessor<InvoiceRow, InvoiceResult> invoiceProcessor() {
        BigDecimal factor = new BigDecimal("0.95");
        return row -> new InvoiceResult(
                row.invoiceId(),
                row.amount().multiply(factor)
                        .setScale(2, RoundingMode.HALF_UP),
                row.sourceVersion());
    }

    @Bean
    public IntegrationFlow remoteInvoiceWorker(
            @Qualifier("inboundChunkRequests") MessageChannel requests,
            @Qualifier("outboundChunkReplies") MessageChannel replies,
            ItemProcessor<InvoiceRow, InvoiceResult> invoiceProcessor,
            @Qualifier("invoiceWriter") ItemWriter<InvoiceResult> invoiceWriter) {

        return new RemoteChunkingWorkerBuilder<InvoiceRow, InvoiceResult>()
                .inputChannel(requests)
                .itemProcessor(invoiceProcessor)
                .itemWriter(invoiceWriter)
                .outputChannel(replies)
                .build();
    }
}
~~~

The worker writer `invoiceWriter` must be defined separately—for instance, a `JdbcBatchItemWriter` writing inside a database transaction with unique keys and idempotency. Workers also require adapter wiring:

~~~text
Worker Spring Integration:
  durable request queue
      -> inbound listener adapter
      -> MessageChannel inboundChunkRequests
      -> remoteInvoiceWorker IntegrationFlow
      -> MessageChannel outboundChunkReplies
      -> outbound adapter
      -> durable reply queue
~~~

Worker applications can run multiple replicas sharing **one request queue** in a competing-consumer pattern. Each replica may process one or multiple requests concurrently depending on consumer/container concurrency; verify thread safety of processors, writers, clients, and shared resources.

### 7.1. Worker transactions

What to verify goes beyond "does the writer use JDBC?":

- Does the listener container start an appropriate transaction?
- Does the DB write run inside a real transaction and commit before the request is ACKed?
- Is reply publishing durably confirmed?
- If DB commit succeeds but reply publishing fails, will the message be redelivered?
- If reply publishing succeeds but request ACK fails, can the worker be invoked again?
- If the worker calls an API outside the transaction, does the target system enforce an idempotency key?

The builder manages the remote chunk processing flow, yet **does not create an atomic distributed transaction across DB, broker, and APIs**.

### 7.2. Avoiding shared mutable state

A stateless `ItemProcessor` scales horizontally easily. A singleton writer may be called concurrently by multiple requests and requires implementation verification. Workers must not keep mutable `currentInvoice` or `currentChunk` fields at singleton scope. With request/reply, state tied to a chunk belongs in the message context, transaction context, or keyed durable storage.

## 8. ACK boundaries, commits, and duplicate write cases

Consider three events:

1. **D:** database commits business data.
2. **R:** reply is accepted and durably stored by the broker.
3. **A:** request is acknowledged (ACKed) as processed so the broker stops redelivering it.

Unless these three events share a distributed transaction with proper guarantees, crash windows exist:

| Failure window | What can happen | Mitigation |
| --- | --- | --- |
| Before D | DB transaction rolls back; request may be redelivered | Bounded retries; worker reprocesses safely |
| After D, before R | Data is written; manager never gets the result | Idempotent writer; replaying request does not double-write |
| After R, before A | Manager may receive reply while request still redelivers | Dedupe requests; prevent duplicate replies from skewing aggregation |
| After A, reply lost before manager | Request is gone from queue; manager waits/times out | Durable replies, correlation, recovery, and reconciliation |
| Manager crashes with chunks in-flight | Broker/workers may still process old requests | Isolate job execution identity; controlled recovery procedure |
| Broker restarts with non-durable messages | Requests/replies may be lost | Durable queues, persistent messages, publisher confirms |

**Business-level exactly-once cannot be guaranteed by `autoAck=false` or `durable=true` flags alone.** In practice, design for **at-least-once delivery** and enforce **effectively-once business effects** via idempotency + unique constraints + reconciliation.

### 8.1. Idempotent writer example keyed by business key

PostgreSQL allows deterministic upserts by invoice ID and source version:

~~~sql
CREATE TABLE invoice_result (
    invoice_id BIGINT PRIMARY KEY,
    net_amount NUMERIC(18, 2) NOT NULL,
    source_version BIGINT NOT NULL
);

INSERT INTO invoice_result(invoice_id, net_amount, source_version)
VALUES (:invoice_id, :net_amount, :source_version)
ON CONFLICT (invoice_id)
DO UPDATE SET
    net_amount = EXCLUDED.net_amount,
    source_version = EXCLUDED.source_version
WHERE invoice_result.source_version < EXCLUDED.source_version;
~~~

If the same `invoice_id`/`source_version` arrives again, the write neither creates extra rows nor double-adds amounts. If the same version arrives with conflicting payload values, handle the conflict explicitly instead of silently treating it as success. When output depends on current DB state, consider snapshots/locking and recalculation rules.

A classic **non-idempotent** write:

~~~sql
-- If the same request is reprocessed, the balance may be incremented again.
UPDATE account_balance
SET balance = balance + :amount
WHERE account_id = :account_id;
~~~

For charges, transfers, emails, SMS, or side-effecting HTTP APIs, use **target-system idempotency keys**, transactional outbox/inbox tables, or transaction reconciliation. A DB upsert into an intermediate table does not prevent sending an email twice.

### 8.2. Chunk-request deduplication

You can track requests that have committed business writes in a table:

~~~sql
CREATE TABLE processed_chunk (
    execution_key VARCHAR(120) NOT NULL,
    chunk_sequence INTEGER NOT NULL,
    committed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (execution_key, chunk_sequence)
);
~~~

Execution rule **inside the same DB transaction** when outputs reside on that database:

~~~text
BEGIN
  INSERT processed_chunk(execution_key, sequence)
     ON CONFLICT DO NOTHING
  IF inserted:
      execute deterministic business write for all items
  ELSE:
      do not repeat business write
COMMIT

Publish success reply (even when duplicate was already processed)
ACK request per listener policy
~~~

This is *transactional pseudocode*; implement it with real transaction APIs and handle two consumers racing on the same key. If the worker writes across multiple DBs or calls external APIs, inserting a row into a dedupe table is **insufficient** to guarantee atomicity across all side effects.

**The execution key must be durable and never collide across job runs.** If a restart regenerates chunk sequences, sequence-level idempotency alone may not match equivalent work. Protection via **business keys and source versions** is normally still required even with request deduplication.

### 8.3. Duplicate replies and stale responses

In a distributed system, two replies may arrive for the same chunk, or a reply may arrive from an already-restarted JobExecution. Reply routing/correlation must:

- Match run, step, and chunk identifiers accurately.
- Never double-count `StepContribution` statistics on duplicate replies.
- Never accept an old reply as proof of success for a new request.
- Log and route stray or unmatchable messages to a handling channel.
- Perform real output reconciliation whenever metadata state conflicts with target data.

Do not directly edit `BATCH_STEP_EXECUTION` to "turn it green" without verifying target data and confirming old workers have stopped.

## 9. Timeouts, retries, and DLQ

### 9.1. Error classification

| Error category | Examples | Handling approach |
| --- | --- | --- |
| Permanent data error | Invalid JSON/schema, bad amount | Reject/DLQ; skip if business allows with reconciliation |
| Transient worker error | DB timeout, HTTP 503 | Bounded retries with backoff |
| Broker/transport error | Network disconnect, broker failover | Reconnect, publisher confirms, and redelivery |
| Resource exhaustion | DB pool depleted, queue full, memory pressure | Backpressure; tune concurrency/transactions |
| Lost reply | Worker committed, manager never received reply | Correlation, durable replies, output checks/idempotency |
| Worker crash | Process dies after a few chunks | Redeliver unacked requests without duplicate writes |
| Manager crash | JobRepository/queues hold unfinished work | Verify old workers, reconcile, restart matching JobInstance |

Never retry every exception endlessly. A poison message repeatedly requeuing can starve healthy requests behind it. Use exponential backoff with jitter, retry limits, DLQs, and clear alerting/triage.

### 9.2. A timeout is a signal, not proof the worker failed to write

If the manager sees no reply within 30 seconds, possible causes include:

- Worker is processing the chunk slowly.
- Worker committed to the DB, then the broker lost the reply.
- Reply was misrouted or lost correlation headers.
- Large broker backlog.
- Worker died before committing.
- Manager's reply consumer failed or isn't running.

**Do not automatically resend requests and write output again solely on a timeout** without idempotency. Understand the manager's timeout settings, Spring Integration's receive timeout, message TTL, and the broker's redelivery policy.

### 9.3. A DLQ is not "fire and forget"

When a chunk lands in a DLQ, the manager may still be waiting for a reply and the JobExecution may fail or time out. The handling workflow should:

1. Identify the original request, business date, run/chunk identity, and root cause.
2. Check whether the DB/output already committed before the message reached the DLQ.
3. Fix configuration or data under controlled change management.
4. Decide whether to **replay the exact request** or restart the job/step, avoiding running two conflicting paths at once.
5. Reconcile outcomes and record recovery evidence.

Monitor DLQs for message count, message age, error reasons, and triage time; avoid auto-purging while a JobInstance still needs recovery.

## 10. Checkpoints and restarts in remote chunking

Remote chunking distributes **item processing**, while the **manager remains responsible for reading**. Therefore, the manager's reader checkpoint and job metadata are critical.

If the manager sends requests #21–#25 and then crashes, multiple states may coexist:

- Some workers committed and sent replies.
- Some workers committed but their replies never arrived.
- Some requests are still sitting in the queue.
- Some requests were never durably published.
- `JobRepository` does not yet reflect work completed outside the manager's transaction.

When restarting the same JobInstance, reconcile in-flight messages and already-written data before letting new workers process. Launching a brand-new JobInstance with a different identifying `run.id` **is not a safe restart**; it can replay data from the beginning.

### 10.1. Conditions for reliable resume

- Durable `JobRepository` preserving `JobExecution`/`StepExecution`/`ExecutionContext` and supporting restart.
- Reader with valid `ItemStream` checkpoints and an immutable source dataset.
- Request/reply queues exist with accurate routing and correlation.
- Worker concurrency is controlled; **two execution generations** must not simultaneously cause conflicting business effects.
- Business writes are idempotent or deduplicated at the right transaction boundary.
- A recovery/reconciliation procedure exists when the manager loses state while workers are still active.
- Replies from prior executions are never mistaken for successes of a new execution.

**Difference from remote partitioning:** remote chunking workers normally do not have per-message StepExecutions in JobRepository. You cannot simply borrow "skip COMPLETED partitions" logic and assume Spring Batch automatically skips re-sent chunk requests.

### 10.2. Crash timeline illustration

~~~mermaid
flowchart TD
    A["Manager sends chunk #27"] --> B["Broker delivers to worker"]
    B --> C["Worker writes DB / commits successfully"]
    C --> D{"Manager received reply?"}
    D -->|Yes| E["Record chunk completion"]
    D -->|No| F["Lost reply / manager crash"]
    F --> G["Inspect status, output, and broker"]
    G --> H["Controlled replay/restart"]
    H --> I["Idempotent writer / request dedupe"]
    I --> E
~~~

This is why **failure tests** must be built in from the start rather than dealing with duplicates only after reaching production.

## 11. Designing thread safety in the worker pool

Any worker instance can handle a chunk request. With multiple listener threads inside the same worker JVM, singleton processors, writers, and services can be invoked concurrently:

| Component | Typical issue | Control |
| --- | --- | --- |
| Processor | Mutable `currentItem` field, unsafe caches | Stateless/immutable design; concurrent structures when needed |
| Writer | Shared instance buffers, mixed transactions | Thread-safe implementation, transaction-bound resources |
| HTTP client | Undersized or unsafe connection pool | Compliant client, bounded in-flight calls and timeouts |
| DB pool | Multiple consumers waiting for connections | Hikari pending/acquire latency, connection budget |
| Message converter | Mutable serializer state | Thread-safe converter and versioned schemas |
| Retry listener | Mutable in-memory counters | Thread-safe metrics; never treat memory counts as commit counts |
| Logs/traces | Missing correlation, leaked PII | Per-request MDC, redaction, and retention policies |

One worker instance can receive the same request type from multiple JobExecutions. Never store "current batch cycle" state in static/singleton fields without tying it to request identity.

## 12. Capacity planning: when does adding workers actually help?

Set illustrative parameters:

- `N` = 10,000,000 items to process.
- `K` = 200 items/chunk.
- `D` = 1 hour allocated purely for processing.
- `S` = 0.25 seconds average latency for one worker to process and write **one chunk** when downstream still has capacity.

Required throughput:

\[
R_{\text{items}} = \frac{10{,}000{,}000}{3600}
\approx 2{,}778\text{ item/s}.
\]

Chunks/second that must be dispatched and completed:

\[
R_{\text{chunks}} = \frac{2{,}778}{200}
\approx 13.89\text{ chunk/s}.
\]

By Little's law with **0.25 s average latency** for worker processing:

\[
L_{\text{worker}}\approx 13.89\times 0.25
\approx 3.47\text{ average in-flight chunks}.
\]

On average, at least roughly **4 concurrent worker request executions** are needed if every assumption holds. To absorb tail latency, retries, messaging overhead, and I/O variance, you must test higher levels and set backpressure—do not treat this as an exact production config.

### 12.1. A pipeline has multiple throughput ceilings

Actual throughput cannot exceed its weakest link:

\[
R_{\text{end-to-end}} \le
\min(R_{\text{reader}},
R_{\text{broker}},
R_{\text{workers}},
R_{\text{database}},
R_{\text{reply/aggregation}}).
\]

For instance, the manager reader only reaches 2,000 items/s against a target of 2,778 items/s. Even adding 20 workers cannot hit the target with the same reader and source. Optimize the query, cut parsing overhead, or change architecture so multiple workers **read independently** (remote partitioning) if the data can be split.

### 12.2. Calculating message counts and payload sizes

With `N=10,000,000`, `K=200`:

\[
M_{\text{request}}\approx
10{,}000{,}000/200=50{,}000\text{ request messages}.
\]

If each serialized item averages 2 KiB, one request payload is roughly:

\[
200\times2\text{ KiB}=400\text{ KiB}
\]

before headers, serialization overhead, and framing. 50,000 request messages produce around **19 GiB of logical payload** before compression/overhead, plus reply traffic. Check max message size limits, disk, publisher throughput, memory, and broker retention. If items are huge, consider sending **data references** or choosing remote partitioning instead of pushing full items through the broker.

### 12.3. Tuning chunk size and concurrency

| Parameter | Increasing may help | But may cause |
| --- | --- | --- |
| Chunk size | Fewer messages, lower dispatch overhead | Larger payloads, wider retry scope, longer worker transactions |
| Worker replicas | More CPU/JVM/HTTP clients | Higher total DB connections, locks, and API quota consumption |
| Consumers per worker | Higher in-flight when workers wait on I/O | Thread-safety issues, memory pressure, pool exhaustion |
| Manager send window | Keeps workers fed | Broker backlog/memory spikes; harder recovery if in-flight is huge |
| Broker prefetch | Fewer message fetch round-trips | Messages queued inside workers longer; poor fairness |
| Queue retention/TTL | Prevents stale messages living forever | TTL expiring while workers are validly busy; lost requests/replies |

Never change chunk size, pod count, prefetch, and DB pool in the same benchmark run; when throughput shifts, you won't know which change caused it.

## 13. Bottlenecks in remote chunking

### 13.1. Manager reader is the bottleneck

If the manager reader parses too slowly or runs a long-locking DB query, the request queue stays empty while workers sit idle. Inspect read items/s, chunk read/grouping duration, source query plans, manager CPU/GC, and source I/O.

### 13.2. Broker backlog grows steadily

If requests enqueue faster than completions, queue depth and oldest-message age climb. Compare manager enqueue rate, worker dequeue rate, worker commit rate, and reply rate. Do not assume adding replicas always solves it: DB/APIs may be saturated or payloads oversized.

### 13.3. Writer database is the bottleneck

Many workers concurrently upserting into a table with hot indexes or shared locks can drive TPS down. Check row locks, deadlocks, WAL/log flushes, IOPS, connection pool active/pending counts, transaction duration, and SQL batching. Adding concurrency when the DB is saturated usually worsens SLAs.

### 13.4. Broken reply queue or correlation

The request queue drains while the manager stays blocked, the reply queue grows, or unmatched replies spike. Check header mapping, reply destinations, consumer lifecycle, and deserialization errors instead of immediately assuming workers failed to write.

### 13.5. Retry storm

When the DB times out or an HTTP API returns 429, if every worker retries immediately, requests/second surge while successes drop. Bound retries, add backoff with jitter, enforce rate limiters and circuit breakers per business rules, and keep deduplication active.

## 14. Observing and operating remote chunking

Key metric groups:

| Group | Metrics | Question |
| --- | --- | --- |
| Manager | items read/s, requests sent/s, outstanding requests, replies matched/unmatched, StepExecution status | Is the manager feeding work fast enough? Are replies correlating properly? |
| Broker | ready/unacked queue depth, oldest age, redelivery count, DLQ, publish confirm latency | Is the broker or worker slow? Are messages lost or poisoned? |
| Workers | active consumers, processed chunks/s, p95/p99 processing latency, failures, retries | Does worker throughput scale when adding capacity? |
| Database/API | active/pending connections, lock waits, transaction TPS, API 429/5xx/latency | Does downstream still have headroom? |
| JVM/OS | CPU quota, heap/GC, thread count, network, disk I/O | Is a process or host resource overloaded? |
| Data quality | unique business keys, expected vs. committed counts, checksum/reconciliation | Are there duplicate or lost effects? |
| SLA | projected finish time, remaining backlog time, recovery cushion | Is the deadline at risk if a worker or broker fails? |

Do not watch queue depth alone. Zero queue depth can mean the broker delivered everything while thousands of messages sit **unacked** or stuck in slow processing. Conversely, high queue depth can mean the manager intentionally read ahead while downstream still comfortably meets the deadline.

### 14.1. Logging with request identity

Example **custom-designed** log entry, not a Spring Batch default JSON format:

~~~json
{
  "job": "invoiceJob",
  "jobExecutionId": 204,
  "step": "invoiceManagerStep",
  "chunkSequence": 37,
  "requestId": "run204-chunk37",
  "workerId": "invoice-worker-3",
  "attempt": 2,
  "itemCount": 200,
  "dbCommit": true,
  "replyPublished": true,
  "durationMs": 312
}
~~~

IDs must match the real contract/correlation metadata; never generate a fresh random `requestId` on broker redelivery and treat it as a different chunk. Avoid logging full payloads when they contain sensitive fields or large volumes.

### 14.2. Actionable alerts

- **Slow manager reader:** reader throughput falls below the rate needed for the SLA window.
- **High queue lag:** oldest request age and estimated drain time exceed the recovery budget.
- **Reply lag:** requests are consumed while replies fail to climb proportionally.
- **DLQ > 0:** messages need triage; separate permanent data errors from infrastructure incidents.
- **Rising duplicates/replays:** inspect worker crashes, broker ACKs, serializers, and idempotency.
- **SLA at risk:** ETA based on **remaining time + backlog + validation/publish** exceeds the internal deadline.

Alerts need an owner, severity, linked dashboard, and runbook; alerting only after JobExecution turns `FAILED` is usually too late to preserve recovery buffer.

## 15. End-to-end testing across multiple processes

Use an immutable snapshot of 100,000 uniquely keyed invoices; set up a manager, a broker, and at least two worker JVMs/containers. Reconcile output after each scenario.

| Scenario | Test method | Expected outcome |
| --- | --- | --- |
| Baseline | Run 1 worker with real request/reply | Expected counts, values, and measured timing |
| Competing consumers | Run 3 workers on the same request queue | Each delivery goes to one consumer, not fanned out to all three |
| Out-of-order replies | Slow worker B down relative to worker C | Manager matches replies to the right chunks regardless of arrival order |
| Duplicate request | Republish/redeliver the same ChunkRequest | Zero duplicate business effects |
| Worker crash before DB commit | Kill worker mid-write | DB rolls back; redelivered request succeeds |
| Worker crash after DB commit | Kill worker before reply/ACK finishes | Safe replay via idempotent writer |
| Manager crash mid-batch | Kill manager while requests are in-flight | JobRepository remains intact; safe reconcile/restart workflow |
| Broker restart | Restart broker while messages sit in queues | Only messages with configured durability guarantees recover properly |
| Lost/misrouted reply | Block reply consumer or break correlation | Manager times out/alerts cleanly without duplicate writes |
| Poison message | Send invalid payload schema | Bounded retries, routed to DLQ/classified, never requeues forever |
| DB saturation | Shrink connection pool or over-scale worker pods | Pending metric climbs; backpressure engages instead of a retry storm |
| API 429/503 | Simulate rate limiting | Backoff/jitter and in-flight caps hold |
| Mixed-version workers | Deploy two contract versions if policy permits | Message schema versions interoperate or reject cleanly |
| Peak workload | Scale up volume, item size, skew, and latency | Throughput, heap, queues, replies, and SLA stay within budget |

**Do not rely on mock-only tests** to conclude the system can restart safely. Test at least one real worker crash after DB commit, one broker restart, and one manager crash, inspecting both `JobRepository` metadata and target data.

### 15.1. Acceptance data invariants

~~~text
Distinct business IDs in output == Expected IDs for snapshot
No invoice missing and no invalid invoice added
Final amount and source version match independent reference
Replay / redelivery does not increase business side effects
All required chunk replies are matched or failure is made visible
After controlled restart, final output == clean-run output
~~~

A job reporting `BatchStatus.COMPLETED` while missing invoices due to a worker's premature ACK is still a business failure. Output reconciliation matters just as much as metadata status.

## 16. Choosing remote chunking vs. remote partitioning

Use these decision questions:

1. **Does the reader need to scale?** If yes, remote partitioning usually fits better because workers read their own shards. Remote chunking keeps the reader on the manager.
2. **Can data be split into independent ranges?** With stable files/ID ranges, partitioning gives per-partition checkpoints; otherwise remote chunking can simplify distributing processor work.
3. **Is shipping items through a broker affordable?** Large items and worker-accessible sources make remote partitioning or passing references cheaper.
4. **Is per-shard checkpoint isolation required?** Remote partitioning keeps StepExecution/ExecutionContext per partition; remote chunking keeps reader/chunk tracking on the manager.
5. **Is middleware operational overhead justified?** When workloads meet SLAs on a single JVM, remote adds failure modes unnecessarily.
6. **Does downstream have capacity?** If the writer DB is saturated, neither model scales throughput with worker count.

Workload examples:

- Manager reads a 400 MB file very quickly; each item invokes CPU-heavy AI/OCR and workers are independent: **remote chunking** can make sense.
- Data consists of 100 independent files of several GB each and workers can read object storage directly: **remote partitioning** usually makes sense.
- Source database allows only one very slow query and workers cannot read independently: **optimize the source/query first**; do not expect remote chunking to fix the bottleneck.
- 300,000 items finish in 10 minutes on one JVM inside a 3-hour SLA window: keeping a **local chunk step** is usually simpler.

## 17. Pre-production checklist

- [ ] SLA, data volume, peak/seasonality, and target commit throughput quantified.
- [ ] Proven that the **manager reader is not the primary bottleneck**.
- [ ] Request queue uses competing-consumer semantics, durable queues/persistent publishing, and proper ACKs.
- [ ] Reply path is durable with accurate routing/correlation per run and chunk; header mapping verified.
- [ ] Limits set on in-flight requests, broker backlog, max payload size, worker concurrency, and backpressure.
- [ ] Message contracts are versioned with safe serialization and data-security checks.
- [ ] Worker processors, writers, and services are thread-safe under multiple consumers per JVM.
- [ ] DB writes use transactions, unique constraints, and idempotency; external side effects have dedicated safeguards.
- [ ] Bounded retries, backoff/jitter, DLQs, alerts, and controlled replay procedures in place.
- [ ] Durable JobRepository, accurate reader checkpoints, and immutable input snapshots verified.
- [ ] Tested worker crashes **before/after commit**, manager crashes, lost replies, and broker restarts.
- [ ] Monitoring covers request/reply rates, ready/unacked queues, p95/p99 latency, DB/APIs, and SLOs.
- [ ] Total DB connections and API quotas budgeted across all worker pods and online traffic.
- [ ] Runbook distinguishes chunk retry, JobInstance restart, and business reprocessing.
- [ ] Output reconciled after both a clean run and failure/recovery tests.

## 18. Self-check questions

1. In remote chunking, which component reads items and which writes output? Why is this not remote partitioning?
2. Why does the request queue need competing consumers instead of publish/subscribe fanout?
3. The manager sends chunk #10 then #11, yet reply #11 arrives before #10. What should happen?
4. A worker commits to the DB and dies before sending its reply. Why can retrying the same request cause duplicate writes, and what verifiable solution prevents it?
5. You have a durable queue but publish messages in non-persistent mode. Does that guarantee messages survive a broker restart?
6. Why does `maxWaitTimeouts(40)` not necessarily equal 40 seconds?
7. The request queue is empty, `unacked` is very high, and worker CPU is low. What causes should you investigate?
8. The manager reads 1,000 items/s while the SLA requires 4,000 items/s; will adding 20 workers hit the target?
9. Does remote chunking guarantee workers run exactly-once and external non-DB side effects occur only once?
10. When the broker redelivers chunks while execution/chunk sequences can shift after restart, why is idempotency **by business key** required?
11. With 200 items per chunk averaging 2 KiB serialized, roughly how many KiB is the request payload alone, and which resources must be checked?
12. When should remote partitioning be preferred over remote chunking?

**Answer hints:** (1) Manager reads and splits chunks, workers process/write; remote partitioning lets workers read ranges themselves. (2) Each delivery must go to one consumer; fanout duplicates work. (3) Correlate by request/run/sequence rather than assuming arrival order. (4) At-least-once delivery can replay; DB upserts/unique keys and transactional deduplication prevent duplicates. (5) Insufficient; durability requires both durable queues and persistent messages with broker guarantees. (6) It is a count of wait cycles; duration depends on receive timeout. (7) Workers holding messages while waiting on DB/APIs, listener concurrency/prefetch, or stuck ACKs/transactions. (8) No, if the reader is a hard ceiling. (9) No; transactions/idempotency/outbox are required. (10) Sequence numbers are not stable business keys across all forms of reprocessing. (11) Around 400 KiB before overhead; check broker max message size, network/memory, and retry scope. (12) When shards are independent, the reader needs scaling, or per-partition checkpoints are desired.

## References

- [Spring Batch 5.2 Reference — Scaling and Parallel Processing / Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html): manager/worker architecture and middleware requirement to deliver each request to a single consumer.
- [Spring Batch Reference — Spring Batch Integration: Externalizing Execution](https://docs.spring.io/spring-batch/reference/spring-batch-integration/externalizing-execution.html): how Spring Integration supports remote chunking, request/reply channels, and worker handlers.
- [Spring Batch 5.2 API — RemoteChunkingManagerStepBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html): `inputChannel`, `outputChannel`, `maxWaitTimeouts`, and the manager builder.
- [Spring Batch 5.2 API — RemoteChunkingWorkerBuilder](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html): configuring the worker integration flow and processor/writer.
- [Spring Batch 5.2 API — Remote Chunking Package](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/package-summary.html): `ChunkRequest`, `ChunkResponse`, `ChunkMessageChannelItemWriter`, and handlers.
- [Spring Integration Reference](https://docs.spring.io/spring-integration/reference/): message channels, adapters, error handling, and JMS/AMQP integration.
- [RabbitMQ — Reliability Guide](https://www.rabbitmq.com/docs/reliability): acknowledgements, confirms, durability, and fault-tolerance boundaries.

**Bottom line:** Remote chunking offloads **chunk processing and writing** to worker JVMs while **the manager keeps reading data and tracking step progress**. Middleware requires a work queue with competing consumers, reliable request/reply messaging, and accurate correlation. Adding workers only pays off when neither the manager nor downstream is bottlenecked; data safety still rests on checkpoints, transactions, idempotency, and crash/replay testing. Choose remote chunking when chunk processing cost significantly exceeds reading and transport cost, and your team and infrastructure are ready to operate a distributed pipeline.

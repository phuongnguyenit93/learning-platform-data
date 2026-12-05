# Chunk Redelivery When a Worker Fails in Spring Batch Remote Chunking

> **Chapter:** Remote Chunking Middleware  
> **Goal:** Understand how messaging middleware redelivers chunks when a worker fails or crashes, distinguish broker ACKs from Spring Batch processing outcomes, build idempotent writers, choose sensible retry/DLQ policies, and test restarts when scaling workloads across multiple JVMs. Spring Batch examples use **5.2.x**, Java 17, and Spring Integration.

## 1. Scenario: A Worker Dies After Receiving a Chunk

A job importing 10 million transactions has a **manager** reading records and splitting them into 100-item chunks. The manager sends chunks to a message broker. Multiple workers in separate JVMs consume chunks, normalize transactions, and write to PostgreSQL.

While Worker B is processing a chunk, B's process is killed. The critical questions are not just "does the broker redeliver the message?", but:

- Does the broker know the worker **did not finish**?
- Was the chunk committed to the database **before the worker died**?
- Did the reply reach the manager?
- If the chunk is redelivered to Worker C, will records be **written twice**?
- Will the job falsely report `COMPLETED` if a reply is lost?
- On restarting the JobInstance, will the manager re-read/re-send already committed items?

**Redelivery** is the messaging middleware delivering **the same chunk request** again to a consumer after an event such as consumer disconnect, processing failure, broker transaction rollback, or missing ACK per configuration. Redelivery is the foundation for recovery, **not a guarantee that each item is written only once**.

### Illustrative Timeline

```text
t0  manager          publishes chunk #42 (100 transactions) to request queue
t1  broker           delivers chunk #42 to worker B
t2  worker B         writes data to DB
t3  worker B         dies before completing ACK / reply
t4  broker           redelivers chunk #42 to worker C
t5  worker C         reprocesses items of chunk #42
t6  manager          receives success / failure reply to decide step outcome
```

At `t3`, partial or full chunk effects may already have committed depending on worker transaction boundaries. Therefore Worker C **must handle receiving the same request safely**, even if B actually succeeded in writing.

## 2. Where Middleware Sits in Remote Chunking Architecture

Spring Batch remote chunking differs from remote partitioning:

- **Remote chunking:** The manager owns the `ItemReader`, packages items into chunks, and sends them out. Workers receive chunks and run `ItemProcessor`/`ItemWriter`. The manager collects worker replies.
- **Remote partitioning:** The manager sends partition descriptions; each worker runs **an independent Step**, typically with its own reader, processor, writer, and `StepExecution`.

In remote chunking, reading remains centralized on the manager. This model fits when **process/write** cost outweighs messaging overhead; it is a poor fit if the manager reads slowly, messages are huge, or the target database is already saturated.

```mermaid
flowchart TD
    subgraph MANAGER["Manager JVM"]
       R["ItemReader"] --> CH["Package ChunkRequest"]
       CH --> OUT["Request output channel"]
       IN["Reply input channel"] --> AGG["Collect ChunkResponse<br/>update StepExecution"]
    end
    OUT --> Q[("Durable request queue")]
    Q --> W1["Worker A<br/>process + write"]
    Q --> W2["Worker B<br/>process + write"]
    Q --> W3["Worker C<br/>process + write"]
    W1 --> DB[("Target database")]
    W2 --> DB
    W3 --> DB
    W1 --> REP[("Reply queue / channel")]
    W2 --> REP
    W3 --> REP
    REP --> IN
    W2 -. "crash / unacked" .-> Q
```

Related Spring Batch Integration **5.2.x** components:

| Component | Where? | Responsibility |
| --- | --- | --- |
| `RemoteChunkingManagerStepBuilder` | Manager | Builds manager step with a request-sending writer instead of a business writer |
| `ChunkMessageChannelItemWriter` | Manager | Sends `ChunkRequest`s and collects `ChunkResponse`s into step execution |
| `RemoteChunkingWorkerBuilder` | Worker | Builds an `IntegrationFlow` receiving chunks, invoking processor/writer, emitting replies |
| `ChunkProcessorChunkHandler` | Worker | Processes one request via `ChunkProcessor` |
| `ChunkRequest<T>` | Over the wire | Request carrying items and required chunk metadata |
| `ChunkResponse` | Over the wire | Processing result plus step contribution metadata |
| JMS / AMQP + Spring Integration adapters | Middleware | Transport, queues, ACK/nack, redelivery, DLQ, routing |

Per remote chunking architecture, middleware must support **durable** delivery and dispatch one message copy to **one consumer at a time** under normal operation. However, after failures it can still **deliver duplicates over time**. Never equate "single consumer" with "never duplicated".

## 3. Broker ACK Differs from Spring Batch ChunkResponse

This is the easiest point to misinterpret in implementation.

| Signal | Emitted by | Meaning |
| --- | --- | --- |
| **Broker delivery** | JMS/AMQP broker | Request was delivered to a consumer |
| **Message ACK/commit** | Listener container / consumer per config | Broker can remove the request from the queue as handled at the messaging layer |
| **DB commit** | Worker's transaction manager | Writer changes are committed in the target resource |
| **`ChunkResponse`** | Worker / Spring Batch Integration | Worker reports chunk outcome for manager aggregation |
| **Manager step `COMPLETED`** | Spring Batch manager | Aggregating step satisfied completion conditions for processing and replies |

**Never treat ACK and DB commit as a single atomic action** without an explicit coordinated transaction mechanism. They usually belong to **two separate systems**.

Dangerous configurations:

- **ACK too early:** Broker sees success before DB commit. Worker crashes after ACK before commit → broker **does not redeliver**; chunk is at risk of loss.
- **ACK after commit:** DB committed while ACK has not completed. Worker crashes → broker redelivers; chunk may be **reprocessed**.
- **Reply before DB commit:** Manager can observe success while DB may still roll back → corrupted outcome.
- **DB commit then lost reply:** Worker finished while manager remains unaware; manager needs timeout/recovery paths and workers must be idempotent if redelivered.

Logically recommended processing order:

```text
receive request → validate → process → DB commit → prepare/publish reply → broker ACK
```

This is a **design target**, not an order guaranteed by default across every JMS/AMQP adapter. Even following this order leaves a crash window between DB commit and reply/ACK; therefore deduplication/idempotency and disconnect tests are mandatory.

### Timeline After DB Commit Before ACK

```mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Broker
    participant A as Worker A
    participant DB as Database
    participant B as Worker B
    M->>Q: ChunkRequest #42
    Q->>A: Deliver #42
    A->>DB: Process and COMMIT data
    Note over A: Crash before reply/ACK
    Q->>B: Redeliver #42
    B->>DB: Idempotent write / dedup
    DB-->>B: No duplicate side effects
    B->>Q: Success reply (per transport)
    B->>Q: ACK request
    Q-->>M: ChunkResponse #42
    M->>M: Aggregate, complete only when appropriate
```

Actual reply sending and ACK ordering must account for listener container transactions, outbound adapters, and the broker—not just the diagram.

## 4. Which Delivery Guarantee Is Realistic?

In a distributed system, a worker cannot distinguish every case of "did the prior worker commit or not?" merely from receiving a request. These two scenarios look identical to the broker:

- Worker A died **before DB commit**.
- Worker A **committed DB successfully, then died before ACK**.

In both, the broker may redeliver the request. Thus a common realistic choice is:

**At-least-once delivery + idempotent processing + monitoring/reconciliation.**

- **At-most-once:** Does not attempt redelivery after certain failures; risks losing work.
- **At-least-once:** Requests can be redelivered; must tolerate duplicates.
- **Exactly-once effect:** An **end-to-end business** goal achieved through transactions, idempotency, unique keys, and recovery workflows; not an automatic property of `@Transactional` or "durable queues".

A broker can offer strong transactions/ack semantics for **the broker itself**, which does not mean an external DB automatically joins the same atomic commit. Distributed/XA transactions are a separate infrastructure choice with substantial operational cost and constraints; they **do not exist by default** in remote chunking.

## 5. Worker Failure Scenarios and Redelivery Impact

| Failure | Can request redeliver? | Risk to resolve |
| --- | --- | --- |
| Worker dies before receiving request | Yes, if request was published durably | Request stays queued; another worker picks it up |
| Worker receives then dies before DB commit, unacked | Yes, when broker requeues per config | Safe reprocessing; uncommitted transaction rolls back |
| Worker commits DB then dies before ACK | Yes | Duplicate writes/side effects if writer is non-idempotent |
| Consumer ACKs before DB commit then dies | **Likely not** | Lost chunk: premature ACK is a delivery design bug |
| DB writes succeed, reply fails to reach manager | May not auto-redeliver if request was ACKed | Manager waits/times out; needs reconciliation or safe proactive retry |
| Manager dies while requests are in flight | Depends on queue, reply, and checkpoint state | Chunks may finish while manager is absent |
| Worker throws unfixable data error | May redeliver repeatedly if misconfigured | Poison message; requires redelivery cap / DLQ |
| Broker restarts | Recovers only durably persisted messages | Queue/message persistence and publisher confirms |
| Two workers process duplicates due to network/lease issue | Possible in custom setups | Concurrent deduplication, unique keys, prevent double side effects |

**Do not assume every broker requeues unhandled messages by default.** JMS and AMQP have distinct ACK/transaction/requeue rules; outcomes depend on listener containers, acknowledgment modes, channel transactions, broker policies, and queue durability settings.

## 6. Designing Idempotency Keys for Chunks and Individual Items

There are **two distinct identification layers**.

### Request/Chunk Layer

Spring Batch's `ChunkRequest` carries correlation data such as step execution and sequence. For custom deduplication tracking, a **request dispatch** can be identified by a tuple:

```text
requestIdentity = service + jobExecutionId + stepExecutionId + chunkSequence
```

Preserve the same identity when the **broker redelivers the same request**. Creating a brand-new message with an arbitrary sequence on resend breaks request-level deduplication.

However, **request keys alone are insufficient across restarts**: restarting the same JobInstance creates a new `JobExecution`/`StepExecution`, changing request identity even for the same business items.

### Business Item Layer

Add a stable key independent of execution attempts:

```text
itemIdentity = sourceSystem + sourceRecordId + businessVersion
```

For example, `sourceSystem=accounting`, `sourceRecordId=INV-00127`, `businessVersion=3`. Depending on business rules, the key can be simpler (`sourceRecordId` alone) or include a version so valid updates are not overwritten.

| Key | Protects best against | Limitations |
| --- | --- | --- |
| Request/chunk ID | Same request redelivered due to broker/worker error | May not recognize items re-read in a new JobExecution |
| Item business key | Writing the same business record multiple times | Requires versioning and conflict semantics |
| Event ID | Executing side effects/events at most once per contract | Must be preserved end-to-end from source to target |
| Database unique constraint | Prevents duplicate rows at storage layer | Does not automatically block duplicate emails or HTTP calls |

**Never generate a random ID per processing attempt as a deduplication key.** Two redeliveries get two different IDs and defeat deduplication.

## 7. Idempotent Writer: PostgreSQL and Spring Batch Worker Example

Suppose every invoice from the source has an **immutable** `source_record_id`. Table with a unique key:

```sql
CREATE TABLE invoice_import (
    source_record_id VARCHAR(120) PRIMARY KEY,
    amount NUMERIC(18, 2) NOT NULL,
    source_hash VARCHAR(64) NOT NULL
);
```

With immutable data, the minimal strategy is `INSERT ... ON CONFLICT DO NOTHING`. Re-sending the same record will not insert another row.

```java
package com.example.batch.remote;

import java.math.BigDecimal;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

public class IdempotentInvoiceWriterConfig {

    public record Invoice(
            String sourceRecordId,
            BigDecimal amount,
            String sourceHash) {}

    @Bean
    public ItemWriter<Invoice> invoiceWorkerWriter(
            JdbcTemplate jdbc,
            PlatformTransactionManager workerTransactionManager) {

        TransactionTemplate tx = new TransactionTemplate(
                workerTransactionManager);

        return chunk -> tx.executeWithoutResult(status -> {
            for (Invoice item : chunk) {
                jdbc.update("""
                    INSERT INTO invoice_import
                        (source_record_id, amount, source_hash)
                    VALUES (?, ?, ?)
                    ON CONFLICT (source_record_id) DO NOTHING
                    """,
                    item.sourceRecordId(),
                    item.amount(),
                    item.sourceHash());
            }
        });
    }
}
```

**Things to understand before using this pattern:**

1. `TransactionTemplate` starts/joins a transaction on the **worker thread executing the writer**. JDBC writes inside share one transaction provided `JdbcTemplate` uses a `DataSource` managed by that transaction manager.
2. When the broker redelivers after DB commit, a duplicate-key insert creates no new row. However, `DO NOTHING` **can mask differences between two payloads sharing the same ID**; add a `source_hash` check or reject/alert on non-matching conflicts.
3. With `ON CONFLICT DO NOTHING`, JDBC update counts can be 0; if switching to `JdbcBatchItemWriter`, verify `assertUpdates` settings and business policy when count is 0.
4. This pattern is idempotent **only for DB rows**. If you also send emails, update non-transactional caches, or call payment APIs before or after the writer, those actions need their own idempotency/outbox mechanisms.
5. `TransactionTemplate` **does not wrap broker request ACK and reply in a single transaction**. JMS/AMQP listeners, outbound adapters, and broker configs are a separate layer.
6. When pairing with a worker processor that generates new outputs, keep the processor **stateless or deterministic**; generating UUIDs, random values, or current timestamps per attempt yields non-equivalent redelivery outputs.

### Never Confuse an Insert Conflict with Business Success

Suppose invoice `sourceRecordId=INV-42` arrives first with `amount=100`, then on redelivery with `amount=999`. `ON CONFLICT DO NOTHING` preserves the old value and returns SQL success even though source data **contradicts itself**. Production systems should verify checksums/versions on conflict and raise errors/quarantine rather than silently treating conflicting requests as equivalent.

## 8. Two Deduplication Styles: Item Keys and Chunk Ledgers

If you need to track which chunks committed, you can maintain a **chunk ledger** in the same DB transaction as business writes.

```sql
CREATE TABLE processed_chunk (
    request_key VARCHAR(180) PRIMARY KEY,
    payload_checksum VARCHAR(64) NOT NULL,
    committed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Conceptual flow (this is **pseudocode**, not a built-in API on `RemoteChunkingWorkerBuilder`):

```text
BEGIN WORKER DB TRANSACTION
  INSERT processed_chunk(request_key, payload_checksum)
    ON CONFLICT DO NOTHING

  IF request_key already existed:
      verify payload_checksum matches original request
      IF matches and chunk record already committed: skip business writes
      ELSE: FAIL with conflict / in-progress error
  ELSE:
      validate + write all items using idempotent writer
COMMIT WORKER DB TRANSACTION

Publish ChunkResponse per remote chunking contract
ACK request per broker/listener semantics
```

Because the marker and writes share the same transaction, if the worker crashes before commit, **the marker also rolls back** and redelivery can reprocess it. Once committed, duplicate deliveries recognize the marker and skip rewriting.

**Important race point:** Two consumers may receive two copies of the same request nearly simultaneously. Never use an in-memory `HashSet` to decide "this chunk already ran." Database unique constraints and transaction isolation/locking must enforce deterministic behavior on concurrent same-key inserts. In PostgreSQL, unique-conflict inserts wait for the concurrent transaction to finish; handle timeouts and errors appropriately.

A chunk-level ledger does not replace item business keys when the manager restarts and **creates new chunks containing old items** under new request keys. End-to-end restart correctness requires item-level idempotency or snapshots/manifests coordinated with manager metadata.

### When Is an Outbox Required?

If you need to write to the DB and guarantee a **result event** is eventually emitted, one pattern writes an `outbox` row inside the same DB transaction and uses a separate publisher to send messages and mark them sent. That publisher can also emit duplicates on crash, so consumers/reply handlers must handle duplicates.

When integrating with Spring Batch remote chunking, never blindly replace `ChunkResponse` with an outbox without preserving correlation, contributions/counters, and `ChunkMessageChannelItemWriter`'s waiting state. An outbox is an architectural choice requiring full integration testing, **not the default behavior** of the two builders.

## 9. Manager and Worker Example in Spring Batch Integration 5.2

The snippets below illustrate **Batch Integration wiring**, excluding full end-to-end JMS/AMQP adapter configs. Channel beans must connect to a real broker with durable request and reply destinations.

### Manager Step

```java
import org.springframework.batch.core.Step;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.integration.chunk.RemoteChunkingManagerStepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.messaging.MessageChannel;
import org.springframework.messaging.PollableChannel;
import org.springframework.transaction.PlatformTransactionManager;

@Bean
Step invoiceManagerStep(
        JobRepository repository,
        PlatformTransactionManager managerTransactionManager,
        @Qualifier("invoiceReader") ItemReader<Invoice> reader,
        @Qualifier("outgoingChunkRequests") MessageChannel outgoing,
        @Qualifier("incomingChunkReplies") PollableChannel incoming) {

    return new RemoteChunkingManagerStepBuilder<Invoice, Invoice>(
            "invoiceManagerStep", repository)
            .chunk(100)
            .reader(reader)
            .transactionManager(managerTransactionManager)
            .outputChannel(outgoing)
            .inputChannel(incoming)
            .maxWaitTimeouts(20)
            .build();
}
```

- `Invoice` is an application-defined item type (e.g., the record in Section 7).
- The manager has an `ItemReader` and **configures no business `ItemWriter`**. The builder installs a writer that dispatches chunks and collects replies.
- `incoming` must be a `PollableChannel` per the Spring Batch 5.2 API (such as a `QueueChannel` wired to an inbound broker adapter), not an arbitrary `MessageChannel`.
- `maxWaitTimeouts(20)` bounds how many times the manager waits without progress at the end of the step, per configured messaging template/receive timeout. **It does not mean 20 broker redeliveries** or 20 business retries.
- `transactionManager` governs **manager-side** transaction boundaries, especially if the reader uses transactional resources. It does not span remote worker DB transactions.

### Worker Integration Flow

```java
import org.springframework.batch.integration.chunk.RemoteChunkingWorkerBuilder;
import org.springframework.batch.item.ItemProcessor;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Bean;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.integration.dsl.IntegrationFlow;
import org.springframework.messaging.MessageChannel;

@Bean
IntegrationFlow invoiceWorkerFlow(
        ItemProcessor<Invoice, Invoice> processor,
        @Qualifier("invoiceWorkerWriter") ItemWriter<Invoice> writer,
        @Qualifier("incomingChunkRequests") MessageChannel incoming,
        @Qualifier("outgoingChunkReplies") MessageChannel outgoing) {

    return new RemoteChunkingWorkerBuilder<Invoice, Invoice>()
            .itemProcessor(processor)
            .itemWriter(writer)
            .inputChannel(incoming)
            .outputChannel(outgoing)
            .build();
}
```

The builder constructs a flow with `ChunkProcessorChunkHandler` on the worker. This config does not control when the broker request is ACKed: that belongs to the **listener container + Spring Integration adapters** wired to `incomingChunkRequests` and `outgoingChunkReplies`.

**Application boundary:** these two snippets omit `spring-batch-integration` dependencies, broker clients, serializers, reply adapters, TLS/auth, retry/DLQ, and the overall `Job`. Use Spring Integration/JMS/AMQP versions compatible with Batch 5.2 and test in a real runtime environment.

### Why Not Call `.taskExecutor(...)` on the Worker Builder?

`RemoteChunkingWorkerBuilder` builds an `IntegrationFlow`; **concurrent consumer thread count** is controlled by the inbound message listener container, executor, concurrency settings, and worker instance count. That is transport/integration configuration, distinct from `StepBuilder.taskExecutor(...)` in a local multi-threaded chunk step.

## 10. Redelivery and Dead-Letter Queues: What Must Be Configured

A system using JMS or RabbitMQ/AMQP requires policies at the **message consumer layer**. Exact setting names depend on broker/adapter/version; the table below states principles rather than claiming one universal config across every middleware.

| Topic | Decision needed | Risk if omitted |
| --- | --- | --- |
| Durable request queue | Queue and messages survive broker restarts | Request loss after broker outage |
| Publisher confirms | Manager knows the broker accepted the message | Client "send succeeded" does not mean durable storage |
| Manual/transacted acknowledgment | ACK only after processing and reply are secured per protocol | Early ACK loses requests; late ACK causes duplicates |
| Prefetch / consumer concurrency | Bound in-flight chunks per worker | A dead worker pins too many unacked messages |
| Redelivery delay/backoff | Pause on transient errors (DB down, broker glitch) | Tight retry loops worsen outages |
| Max delivery attempts | Cap retries by error category | Poison messages loop forever |
| DLQ / parking queue | Hold unprocessable requests after exceeding threshold | Lost audit trail; no manual recovery path |
| Reply durability / correlation | Manager receives or recovers results | DB commits while manager waits forever |
| Message TTL / retention | Do not expire long-running jobs prematurely | Messages expire before workers consume them |
| Serializer/schema version | Workers understand item and request formats | Deserialization failures block replay across upgrades |
| Security | Producer/consumer auth, encryption, size limits | Spoofed messages, data leaks, overload |

**Never mix retry layers carelessly:**

1. **Item retry** (Spring Batch fault tolerance) for item-level business/DB errors, configured where execution happens.
2. **Listener/broker redelivery** for chunk requests when transport/consumer failed to complete.
3. **Job restart** re-running the `JobInstance` from manager metadata.

Layer 2 can redeliver **the entire chunk**, even after Layer 1 already retried individual items. Setting 5 attempts at each layer can multiply writer invocations dramatically. Measure and cap **total retry amplification**.

### Poison Chunks: Data That Redelivery Cannot Fix

A chunk carrying malformed data or violating business rules fails on every worker unless data or policy changes. Infinite redelivery:

- keeps workers busy,
- inflates queue backlogs,
- drives up DB connections/locks/retries,
- can prevent the manager from finishing.

Classify failures:

- **Transient:** bounded retries with backoff.
- **Permanent:** fail explicitly; route to DLQ/quarantine with payload reference and sanitized error details.
- **Unknown:** default to fail and investigate; never blindly skip `Exception.class`.

**DLQ does not mean job success.** If a worker routes a request to a DLQ, the manager must receive a failure signal or step-decision path—never silently treat the chunk as completed.

## 11. Timeouts, Duplicate Replies, and Manager State

The manager cannot assume "no reply received" means "worker has not committed." This creates the **uncertain outcome** problem.

Three real states to distinguish:

| What manager observes | What worker may actually have done | Controlled action |
| --- | --- | --- |
| Received success `ChunkResponse` | Committed per worker protocol | Aggregate contribution; guard against duplicate responses |
| Received failure reply | Worker processing failed | Apply designed fail/retry policy; never hide errors |
| Timed out with no reply | Unreceived, still running, committed, or reply lost | Inspect correlation, queues, logs, DB ledger; resend only if idempotent |

Late or duplicate responses must also be tested. Never invent a new `requestId` for the same request and send a fresh reply pretending it is another chunk; correlation between `ChunkRequest` and `ChunkResponse` must honor the Spring Batch Integration contract.

**Never manually update `StepExecution` to `COMPLETED` merely because rows exist in the target table.** The manager still needs accurate results, counters, and status for other chunks. Follow a verified recovery protocol or job restart.

### Manager Restart with In-Flight Messages

All of these can exist simultaneously:

- old-run request messages in the broker;
- workers currently writing or having already written old-chunk outputs;
- replies not yet consumed by the crashed manager;
- a new `JobExecution` after restart with different metadata.

Safe restarts require **run/epoch identification**, isolating channels/correlation or fencing old messages, auditing all leftover requests, and keeping item business keys stable. Avoid consuming old-run replies as valid replies for the new run just because chunk sequence numbers match.

If you choose to purge request/reply queues after a failed job, remember that deleting messages **does not roll back** already-committed DB writes.

## 12. Adding Workers: Higher Throughput Also Raises Redelivery Exposure

Remote chunking lets the manager distribute work across processes. Yet scaling workers also amplifies:

- connection pool and DB lock pressure,
- in-flight chunks exposed when a process dies,
- chunk memory and serialization buffers,
- concurrent reply volume,
- request timeout risk if processing latency has a long tail.

Keep these parameters distinct:

| Parameter | Controls | Not equivalent to |
| --- | --- | --- |
| Manager `chunkSize` | Items per request message | Worker count |
| Worker JVM count | Independent process/write capacity | Partition count |
| Listener concurrency | Concurrent requests inside one JVM | Retry count |
| Broker prefetch | Messages pre-dispatched to a consumer | Committed request count |
| DB connection pool | Connections for worker transactions | Message queue capacity |
| Reply timeout | How long manager awaits results | Broker ACK timeout |

For example, 10 workers × 4 consumers × prefetch 10 can let the broker pre-deliver up to **400 requests** depending on config and conditions, even if far fewer chunks are actively on CPU. If one worker dies, many unacked prefetched requests trigger a wave of redeliveries. Never crank up prefetch just to "go faster" when the writer/DB is already the bottleneck.

```text
Successful throughput = valid committed business items / total job duration

Redelivery rate = redelivered request messages / total deliveries

Duplicate-effect rate = duplicated business side effects / total processed items
```

High redelivery with a 0 duplicate-effect rate shows idempotency is protecting data, though it still burns CPU, DB, and bandwidth. Conversely, seemingly high throughput achieved by ignoring failed replies or skipping data is not successful scaling.

## 13. Observability: Tracing Requests Across Manager, Broker, and Workers

Useful logs must tie together:

- manager's `jobExecutionId` and `stepExecutionId`;
- `chunkSequence` or correlation/request identity;
- broker `messageId`;
- `workerId`, consumer thread, process/host;
- `deliveryAttempt`/redelivered flag (when provided by broker);
- send/receive timestamps, DB transaction duration, commit/reply/ack status;
- exception family, retry count, DLQ reason.

```text
INFO  manager stepExecutionId=901 chunkSeq=42 event=publish brokerMessageId=m123
INFO  worker-A chunkSeq=42 delivery=1 event=received
INFO  worker-A chunkSeq=42 delivery=1 event=db_commit
WARN  broker   chunkSeq=42 delivery=1 event=consumer_disconnected
INFO  worker-B chunkSeq=42 delivery=2 event=received redelivered=true
INFO  worker-B chunkSeq=42 delivery=2 event=already_applied
INFO  worker-B chunkSeq=42 delivery=2 event=reply_published
INFO  manager stepExecutionId=901 chunkSeq=42 event=reply_received status=COMPLETED
```

These logs are illustrative, not keys/fields emitted automatically by Spring Batch. JMS may provide `JMSRedelivered` or broker-specific delivery counts; AMQP exposes a `redelivered` flag and policy/header metadata. Never rely solely on delivery counts to prove data committed.

Build dashboards covering:

| Metric | Why |
| --- | --- |
| Pending/unacked request count, DLQ depth | Spot backlogs, stuck requests, and poison messages |
| Redelivery count/rate by error type | Distinguish worker crashes from data errors |
| Request latency p50/p95/p99 | Tune timeouts and worker capacity |
| Active worker consumers, DB pool pending | Isolate CPU/DB/concurrency bottlenecks |
| Manager outstanding chunks, reply wait time | Detect lost replies or under-provisioned workers |
| Successful items/s and job duration | Measure real throughput |
| Duplicate-key conflicts / ledger hits | Quantify how often idempotency absorbs replays |
| Restart/fail counts, quarantine backlog | Track reliability and recovery |

Never put `stepExecutionId`, `chunkSeq`, `requestId`, or source record IDs into **Prometheus metric labels** due to extreme cardinality; keep those IDs in structured logs/traces. Protect sensitive payload data and limit per-item logging on large workloads.

## 14. Controlled Fault-Injection Exercises

### Exercise A — Worker Crash Before Commit

Run a manager and two workers against a durable broker with 1,000 test items and chunk size 100. Kill a worker after it receives a chunk but **before DB commit**, while the message is unacked. Verify the broker redelivers to the other worker, zero items are lost, and the manager receives complete results.

### Exercise B — Worker Crash After Commit, Before ACK

Enable an idempotent writer keyed by `source_record_id`. Inject a fault right after DB commit but before sending reply/ACK. Another worker picks up the redelivered chunk; verify the DB has **one row per business key**, even though writer invocations exceeded one.

### Exercise C — Lost Reply

Let a worker commit and ACK the request, while blocking the reply path back to the manager. Observe the manager timing out or failing per config. Inspect the ledger/DB instead of blindly resending; rehearse controlled recovery/restart and verify zero duplicate data.

### Exercise D — Poison Message and DLQ

Create a chunk with permanently invalid data. Configure a low max delivery attempts limit and backoff. Verify that after the threshold, the request routes to the DLQ with correlation and reason; the manager must **not** silently report `COMPLETED`. Practice fixing the data and replaying.

### Exercise E — Broker Restart

Restart the broker while requests are waiting. Compare durable queue/message settings against non-durable settings, verifying remaining requests and job completion; never equate publisher send with broker persistent confirm.

### Exercise F — Concurrent Duplicates

Send two requests carrying the same business key to two consumers almost simultaneously. Verify unique constraints and transactions handle the race cleanly; verify zero double side effects in the DB and ensure workers do not return success if two payloads share a key but differ in checksum.

### Exercise G — Load Testing

Test combinations of chunk size 50/100/500, listener concurrency 1/2/4, worker JVMs 1/2/4, and prefetch 1/10. Record real throughput, DB waits, redelivery rates, reply latency, and queue depths. Choose configuration based on throughput, error rate, and recoverability together.

### Production Readiness Checklist

- [ ] Broker request queue and messages are durable, with publisher confirms enabled.
- [ ] Actual ACK/nack/redelivery behavior verified on **your exact adapter and container**.
- [ ] DB commit and reply/ACK are ordered per protocol; never assumed atomic.
- [ ] Writer is idempotent by **business item key** with payload-conflict detection.
- [ ] Bounded redelivery/backoff, DLQ, and alerts exist for unprocessable chunks.
- [ ] Manager configures timeouts and procedures for lost/duplicate/late replies.
- [ ] Worker kills before/after DB commit and broker restarts have been rehearsed.
- [ ] Restarting the same JobInstance creates zero duplicates/missing items; stale messages are fenced/correlated.
- [ ] Queue depth, unacked counts, redeliveries, outstanding chunks, DB waits, and throughput are monitored.
- [ ] No PII/secrets logged and no dynamic IDs used as metric tags.

## 15. Self-Check Questions

1. Why does broker redelivery of a `ChunkRequest` not prove the prior worker failed to write to the database?
2. How do a request ACK and a `ChunkResponse` differ?
3. Why is idempotency by `stepExecutionId + chunkSequence` insufficient across restarts?
4. When can `ON CONFLICT DO NOTHING` mask data inconsistencies?
5. If a reply is lost after DB commit, what should the manager do before attempting to resend?
6. Should poison chunks redeliver forever? How does a DLQ affect job status?
7. Why does `RemoteChunkingWorkerBuilder` not control listener concurrency and broker ACK timing by itself?
8. When is remote partitioning a better fit than remote chunking?

## 16. Official Documentation

- [Spring Batch 5.2 — Scaling and Parallel Processing: Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Spring Batch Integration: Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html)
- [Spring Batch 5.2 — RemoteChunkingManagerStepBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingManagerStepBuilder.html)
- [Spring Batch 5.2 — RemoteChunkingWorkerBuilder API](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/RemoteChunkingWorkerBuilder.html)
- [Spring Batch 5.2 — ChunkRequest / ChunkResponse and integration package](https://docs.spring.io/spring-batch/docs/5.2.x/api/org/springframework/batch/integration/chunk/package-summary.html)
- [Spring Integration Reference — JMS Support](https://docs.spring.io/spring-integration/reference/jms.html)
- [Spring Integration Reference — AMQP Support](https://docs.spring.io/spring-integration/reference/amqp.html)
- [Spring Framework — TransactionTemplate](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)

> **Version and scope note:** Code examples use **Spring Batch 5.2.x** builders. Spring Batch 6 changes several package/builder APIs; do not copy 5.2 snippets verbatim into 6.x. The ledger pseudocode and ACK/reply ordering are **design contracts** to verify in tests, not automatic features enabled merely by calling the builders. Real durability and redelivery depend on the broker, inbound/outbound adapters, and transaction configuration.

**Key takeaway:** When a remote worker dies, middleware **can redeliver the same chunk** regardless of whether the prior worker already committed data. To scale Spring Batch safely, keep broker ACK, worker DB commit, `ChunkResponse`, and manager state cleanly separated; combine durable delivery, business-key idempotency, bounded retries/DLQs, observability, and crash/restart testing.

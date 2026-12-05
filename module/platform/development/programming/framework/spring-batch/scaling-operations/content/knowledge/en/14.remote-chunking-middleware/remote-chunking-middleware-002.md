# Durable Delivery for Chunks in Spring Batch Remote Chunking

## 1. The Problem: Sending Chunks to Workers Without Losing Data

A job needs to transform 20 million transactions. The Spring Batch manager reads the source and groups records into 200-item chunks, then sends those chunks to multiple workers over RabbitMQ or JMS. One worker commits to the target store successfully but crashes before sending its reply; another time, the manager loses its broker connection right after sending a request. **Which chunks were processed? Which chunks will be redelivered? Will redelivery cause duplicate writes?**

This is the **durable chunk delivery** problem in the **Remote Chunking Middleware** chapter of the `SPRING_BATCH_SCALING_OPERATIONS` module. The goal is not just higher throughput, but large-scale data processing that can recover from network, broker, worker, and manager failures while preserving business correctness.

After this lesson, you will be able to:

- Explain the roles of the manager, workers, and request/reply middleware, and why remote chunking requires durable messaging.
- Distinguish **message durability**, **publisher confirms**, **consumer acknowledgments**, **business commits**, and **processing completion**.
- Design **at-least-once delivery + idempotent handling** to withstand duplicate sends/receives, timeouts, crashes, and restarts.
- Configure foundational RabbitMQ/JMS settings, retries, dead-letter queues, correlation, prefetch, and appropriate backpressure.
- Test specific failure windows and observe chunk, queue, worker, `JobRepository`, and database state.

> **Technical scope:** described against Spring Batch 5.x / Spring Batch Integration 5.x architecture; API names and properties may vary by version. RabbitMQ examples are **illustrative infrastructure configurations**, not a complete, immediately runnable remote chunking application. Specific guarantees depend on the broker, transaction manager, serializer, adapters, and actual deployment.

## 2. Flow: Manager → Request Queue → Worker → Reply Queue → Manager

```mermaid
flowchart LR
    S[(Data source)] --> R[Manager Step\nItemReader + ChunkProvider]
    R --> M[ChunkMessageChannelItemWriter\nemits ChunkRequest]
    M --> Q[(Durable request queue)]
    Q --> W1[Worker A\nItemProcessor + ItemWriter]
    Q --> W2[Worker B\nItemProcessor + ItemWriter]
    Q --> W3[Worker C\nItemProcessor + ItemWriter]
    W1 --> D[(DB / business target)]
    W2 --> D
    W3 --> D
    W1 --> P[(Durable reply queue)]
    W2 --> P
    W3 --> P
    P --> A[Manager receives ChunkResponse\nreconciles results]
    A --> B[(JobRepository)]
```

In remote chunking:

1. **The Manager** holds the `ItemReader`, reads data, and builds chunks. The manager sends a **`ChunkRequest`** containing the items over a `MessageChannel` wired to middleware.
2. **The Request broker/queue** stores and dispatches each delivery to one consumer at a time. Multiple competing workers consuming from a single queue provide dynamic load balancing.
3. **Workers** receive chunks, run `ItemProcessor` and `ItemWriter`, and send a **`ChunkResponse`** back to the manager. Remote chunking workers typically **do not run their own Spring Batch Job/Step with a separate JobRepository** like remote partitioning workers do.
4. **The Manager** receives replies, correlates results with the dispatched chunks, and completes the Step status. `ChunkMessageChannelItemWriter` details and waiting/aggregating replies are handled by Spring Batch Integration according to your configuration.

Remote chunking has **two messaging directions to care about**: requests from manager to worker **and** replies from worker to manager. Keeping requests durable is not enough if a successful reply is lost, leaving the manager unaware that the chunk finished. The Spring Batch Reference emphasizes that remote chunking requires durable middleware with guaranteed delivery and only **one consumer at a time per message delivery**. This **does not mean** each chunk is processed only once over its lifetime.

### Comparison with Remote Partitioning

| Aspect | Remote chunking | Remote partitioning |
| --- | --- | --- |
| Where data is read | Manager reads and packages items | Each worker Step reads its assigned input slice |
| Unit sent over middleware | Item chunks and processing replies | Command to execute a partition/StepExecution and its status |
| What the worker executes | `ChunkProcessor` / `ItemProcessor` / `ItemWriter` | Worker Step with reader, processor, writer, and checkpoints |
| Message durability requirement | **Critical:** items that leave the manager must reach a worker or be safely reconstructed | Can recover from worker StepExecution metadata; different distribution protocol |
| Common bottlenecks | Manager reading/packaging, broker, serialization, workers, target DB | Partitioning strategy, worker readers/DB, shared resources |

## 3. "Durable" and "Processed" Are Four Distinct Concepts

| Guarantee level | Signal | What is **not yet** guaranteed |
| --- | --- | --- |
| **Persistent message + durable queue** | Broker is configured to persist messages and queues across restarts | Publisher may not know whether the broker stored it safely |
| **Publisher confirm** | Broker confirms it received/processed the publish per queue policy | Whether a worker consumed it, committed data, or the manager got a reply |
| **Consumer ACK** | Broker knows the consumer allows removing the delivery from the queue | Whether DB data and reply are consistent, if ACK happens at the wrong time |
| **Business commit** | Target DB write transaction succeeded | Whether the reply reached the manager or consumer ACK reached the broker |
| **Manager receives/correlates reply** | Manager has chunk processing info | Whether the manager's final transaction/metadata committed or restart deduplication holds |

**Durable delivery** is the broker/transport's ability to retain and redeliver messages across defined failure scenarios. It usually entails **at-least-once delivery**: a message may reach a worker more than once, especially when an ACK is lost or a connection drops after commit. **Exactly-once business effect** is a separate concern requiring transactions, idempotency, unique constraints, or target-side reconciliation.

To achieve reliable at-least-once delivery, you must simultaneously consider durability during **publishing**, **ACK** timing, **redelivery** behavior, **reply** storage, and correctness in the **database/side effects**. No single `durable=true` flag replaces this entire design.

## 4. Chunk Identification and Correlation Across Middleware

In Spring Batch 5.2, `ChunkRequest<T>` carries fields such as `sequence`, `items`, `jobId`, and `StepContribution`. Metadata used by the framework to coordinate request/reply must survive serialization, the broker, and header mapping. When integrating with Spring Integration, preserve the **correlation headers** used by the aggregator; JMS/AMQP adapters and message converters may have version-specific header mapping rules.

A **message contract** should clarify:

| Field/info | Meaning | Rule |
| --- | --- | --- |
| `jobId`, `sequence` in `ChunkRequest` | Chunk identity/context within a framework coordination run | Do not arbitrarily replace or mutate in adapters |
| `correlationId` and aggregation headers | Match replies back to the waiting request/group | Propagated in both directions; not stripped by converters |
| `messageId` | Trace a message at the transport layer | Useful for observability, **not necessarily** a business key |
| `businessEventId` / `orderId` + `version` | Identify the item processing effect at the target | Stable across retries/redeliveries, even if messages are repackaged |
| `schemaVersion` | Payload serialization contract | Maintain compatibility policy during rolling manager/worker deploys |

For example, request `jobId=830, sequence=7` contains 200 items. The broker can redeliver the same `ChunkRequest`; the manager can also re-dispatch work after a failure. **Do not rely solely on `jobId:sequence` as a long-term business deduplication key** if chunks can be packaged differently under a new JobInstance, a changed chunk size, or a changed source. For payment transactions, a suitable key is `transactionId` (plus business version when needed); for order snapshots, `orderId + sourceVersion`.

Two operational notes:

- **Serialization:** items in a chunk must serialize/deserialize with matching versions, and message sizes must stay within broker and worker limits. Do not ship objects holding connections/sessions or non-serializable state.
- **Reply routing:** replies must route back to the exact waiting manager/JobExecution; avoid temporary non-durable reply queues if you want protection across broker restarts. Even so, a durable reply queue **does not automatically restore** in-memory aggregator state if the manager process dies; design a separate restart/reconciliation procedure.

## 5. RabbitMQ: Minimum Conditions for Durable Request/Reply

RabbitMQ is one middleware option for remote chunking via Spring Integration AMQP. To deploy with RabbitMQ, verify **every layer**.

### 5.1. Durable Queues and Persistent Messages

A **durable** queue survives broker restarts; messages marked **persistent** go through the broker's durable storage path for that queue type. To reduce message loss risk on node failure, consider **quorum queues** with an appropriate node/replica count. With classic queues, even durable queues and persistent messages have an unsafe confirmation window without **publisher confirms**.

The Spring AMQP topology example below creates request, reply, and dead-letter queues along with exchanges and routing keys. This is **infrastructure configuration**, not yet wired to Spring Batch Integration `MessageChannel` beans.

```java
import org.springframework.amqp.core.BindingBuilder;
import org.springframework.amqp.core.Declarables;
import org.springframework.amqp.core.DirectExchange;
import org.springframework.amqp.core.Queue;
import org.springframework.amqp.core.QueueBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class ChunkBrokerTopology {
    @Bean
    public Declarables remoteChunkingQueues() {
        DirectExchange exchange =
                new DirectExchange("batch.chunk.exchange", true, false);
        DirectExchange deadExchange =
                new DirectExchange("batch.chunk.dlx", true, false);

        Queue requests = QueueBuilder.durable("batch.chunk.requests")
                .withArgument("x-queue-type", "quorum")
                .deadLetterExchange("batch.chunk.dlx")
                .deadLetterRoutingKey("chunk.failed")
                .build();

        Queue replies = QueueBuilder.durable("batch.chunk.replies")
                .withArgument("x-queue-type", "quorum")
                .build();

        Queue deadLetters = QueueBuilder.durable("batch.chunk.dead")
                .withArgument("x-queue-type", "quorum")
                .build();

        return new Declarables(
                exchange, deadExchange, requests, replies, deadLetters,
                BindingBuilder.bind(requests).to(exchange).with("chunk.request"),
                BindingBuilder.bind(replies).to(exchange).with("chunk.reply"),
                BindingBuilder.bind(deadLetters).to(deadExchange).with("chunk.failed"));
    }
}
```

To send requests, the outbound adapter must publish to `batch.chunk.exchange` with routing key `chunk.request`; workers publish replies with `chunk.reply`. Inbound adapters must read from the corresponding queues. On existing systems, re-declaring a queue with altered arguments can be rejected by the broker; manage topology consistently through infrastructure/deployment tooling. Quorum queues require proper cluster configuration and operational policies; setting `x-queue-type=quorum` on a single node **does not automatically make the system HA**.

In Spring Boot, you can configure the RabbitMQ client as follows:

```yaml
spring:
  rabbitmq:
    publisher-confirm-type: correlated
    publisher-returns: true
    template:
      mandatory: true
    listener:
      simple:
        acknowledge-mode: manual
        prefetch: 5
        concurrency: 2
```

**Explanation:** `publisher-confirm-type: correlated` enables tracking publisher confirms; `publisher-returns` and `mandatory` detect publishes that cannot be routed to a queue. `acknowledge-mode: manual` delegates ACK control to the consumer; `prefetch` bounds unacknowledged deliveries held by a consumer.

**Configuration warning:** `spring.rabbitmq.listener.simple.*` properties primarily apply to listener containers auto-configured by Spring Boot under that model. **Custom Spring Integration adapters/flows or injected containers may not pick up these properties.** Inspect the actual listener container instance, configure `acknowledgeMode`/prefetch directly if needed, and observe behavior after startup.

### 5.2. Publisher Confirms and Returned/Unroutable Messages

The publishing workflow should ensure:

1. Send a persistent request with valid correlation/id metadata and the correct routing key.
2. Wait for or asynchronously handle the broker **confirm** tied to that request; verify success per the queue type's guarantees.
3. Handle **returns** when a message reaches no queue even though the exchange accepted the publish. A publisher confirm can still ACK an unroutable message if returns are not checked.
4. When publish outcome is uncertain due to timeout/disconnect, prefer a **controlled resend** + idempotency strategy; never infer "not sent" merely because the client missed a confirm.

Distinguish clearly:

- **Broker publisher ACK**: broker processed the publish according to queue guarantees.
- **Consumer ACK**: consumer agrees to remove the delivery from the queue after processing.
- **ChunkResponse**: worker returns the business processing result to the manager.

These three signals serve three different purposes. A publisher confirm **does not** prove a worker wrote to the DB; a consumer ACK **does not** replace a valid `ChunkResponse`.

### 5.3. JMS Option

With JMS, ensure **persistent delivery mode**, durable queues/destinations, appropriate acknowledgment/session transaction settings, broker redelivery handling, and a DLQ. Some JMS setups can participate in transactions alongside other resources when using an appropriate transaction manager, but **you do not automatically get a distributed DB + JMS transaction** simply by enabling `sessionTransacted`.

For Spring Integration JMS, verify mapping for `correlationId`, `sequenceNumber`, `sequenceSize`, or whichever headers your framework/version actually uses; if a converter strips them, the reply aggregator may fail to match replies. When using JMS 2.x or Jakarta JMS, check your Spring Integration/Spring Batch version before copying code from documentation for another version.

## 6. ACK Must Come After Processing Is Recoverable

Suppose a worker receives request R. The following order is **unsafe**:

```text
receive R -> ACK R -> write DB -> publish reply
                    |
             worker crashes here => request deleted, data not written
```

A better sequence is to ACK only after the result has been **committed** and the reply path is protected:

```text
receive R
   -> validate + process (idempotent)
   -> COMMIT target data
   -> publish durable reply, verify publisher confirm
   -> ACK request R
```

This is the **logical order to preserve**, not a snippet to copy verbatim into every Spring Integration flow. In a real consumer, verify exactly when the listener container issues ACK—especially when `DirectChannel`, `ExecutorChannel`, async processing, transaction boundaries, and error channels are combined. Spring AMQP's `AUTO` mode typically ACKs when **the synchronous processing flow returns normally**; if an adapter returns before DB/reply work finishes on another thread, ACK can arrive too early.

Even with the better ordering, failure windows remain:

- **DB committed, worker crashes before ACK:** the request is redelivered; the writer must prevent duplicate writes.
- **Reply published, worker crashes before ACK:** the request may be reprocessed and emit another reply; the manager must handle correlation/duplicates safely per framework mechanics.
- **DB committed, reply publish fails:** the request can be redelivered; the worker must resend the reply without repeating business side effects.

If DB writes and reply emission must survive crashes atomically, you can use a **transactional outbox**: in the same DB transaction, write the business result and an outbox record containing the reply to publish. An independent relay sends outbox entries to the broker, tracks publisher confirms, and marks them sent. The relay can send duplicates on crash, so the manager still needs idempotent reply handling. When publishing replies directly, control ACK and retries so requests are not deleted before replies are secured.

## 7. Failure Windows Table: Lost Messages, Duplicate Messages, and Recovery

| Failure point | What can happen | Required design |
| --- | --- | --- |
| Manager reads chunk, crashes **before publish** | Chunk never reaches broker; reader checkpoint may mismatch if poorly designed | Align checkpoints with dispatch appropriately, or use outbox/source replay and test restarts |
| Publish succeeds, **confirm lost in transit** | Manager doesn't know if broker received it; resending creates duplicates | Stable message/business IDs, bounded retries, idempotent writer |
| Broker restarts before message is safely persisted | Request may be lost under insufficiently durable configuration | Durable queues, persistent delivery, publisher confirms, proper HA/replication |
| Worker crashes **before DB commit and before ACK** | Request is unacked, broker redelivers | Transaction rollback, consumer redelivery, retryable error handling |
| Worker commits successfully, crashes **before ACK** | Request is redelivered; data already exists | Unique key/UPSERT or ledger, handle duplicates as safe success |
| Worker commits successfully, **reply is lost** | Manager hangs/times out while data is already committed | Durable reply queue, confirms, replay/reconciliation; timeout does not mean unprocessed |
| Reply received, manager crashes **before metadata update** | In-memory state and `JobRepository` can diverge | Restart the same JobInstance, inspect target DB state, idempotency, and reconciliation workflow |
| Poison chunk always fails data validation | Continuous NACK requeue clogs the queue | Error classification, bounded retries, DLQ, and fix/replay procedure |
| Message has no valid route | Broker accepts publish but no worker ever sees the request | Mandatory publish + returns, monitor bindings/queues |

**Important:** the manager's `JobRepository` transaction, the worker's target DB transaction, and the broker's transaction/message ACK are normally **three separate scopes**. They do not commit atomically together. Unless you use a protocol/transaction manager providing cross-resource consistency, design for repeated execution of the same work and include a reconciliation step.

## 8. Idempotent ItemProcessor/ItemWriter: Deduplication at the Business Layer

Suppose a worker receives item `OrderEvent(eventId, accountId, points)`. Once an event is processed, redelivery must not add points a second time. Instead of:

```sql
-- Unsafe under redelivery:
UPDATE account_points
SET total_points = total_points + :points
WHERE account_id = :accountId;
```

use a **stable event ID**, store a ledger with a unique constraint, and only add points when recording the new event succeeds.

```sql
CREATE TABLE order_score_ledger (
    event_id       VARCHAR(128) PRIMARY KEY,
    account_id     BIGINT NOT NULL,
    points         BIGINT NOT NULL
);

CREATE TABLE account_points (
    account_id     BIGINT PRIMARY KEY,
    total_points   BIGINT NOT NULL DEFAULT 0
);

-- PostgreSQL: single SQL statement inside the worker's transaction.
WITH newly_applied AS (
    INSERT INTO order_score_ledger (event_id, account_id, points)
    VALUES (:eventId, :accountId, :points)
    ON CONFLICT (event_id) DO NOTHING
    RETURNING account_id, points
)
INSERT INTO account_points (account_id, total_points)
SELECT account_id, points
FROM newly_applied
ON CONFLICT (account_id) DO UPDATE
SET total_points = account_points.total_points + EXCLUDED.total_points;
```

When an event arrives the first time, the CTE inserts into the ledger and adds points. If the same `eventId` arrives a second time, `newly_applied` is empty, so no points are added. The database unique constraint protects even when two workers race concurrently.

**Caveats for this example:** `eventId` must be unique per **immutable business event**—do not regenerate a UUID on every message send, and do not rely solely on chunk sequence numbers. If the same `eventId` arrives with different payload values (`accountId`, `points`), `ON CONFLICT DO NOTHING` hides the inconsistency: verify/audit mismatches and raise an error. Multi-statement designs must place all statements inside **the same DB transaction**; the CTE above shows how to execute atomically in a single PostgreSQL statement, though it does not by itself cover external non-DB side effects.

The processor should also be a **deterministic transformation** based on the item and a pinned rule version. If the processor calls a payment API, sends an email, or uses `Instant.now()` to decide outputs, DB writer idempotency alone is insufficient. External APIs require an `Idempotency-Key`, outbox/inbox, or equivalent deduplication mechanism.

## 9. Retry, Requeue, DLQ, and Poison Messages

Do not handle every failure with unbounded `NACK(requeue=true)`. Distinguish:

| Error type | Examples | Handling |
| --- | --- | --- |
| **Transient** | DB connection timeout, broker unavailable, HTTP 503 | Bounded retries with backoff/jitter; keep request eligible for redelivery |
| **Non-retryable business error** | Missing required field, invalid enum, out-of-range data | Reject/route to DLQ or quarantine, capture full context for remediation |
| **Unknown outcome** | Timeout after DB/API may already have committed | Query state by business ID before replay or idempotent retry |
| **Infrastructure saturation** | High DB lock wait, API 429, too many unacked messages | Reduce concurrency/prefetch, apply backpressure; avoid retry storms |

A DLQ is a **holding area for investigation**, not an automatic way to declare a chunk complete. When a request lands in the DLQ, the manager may still be waiting for a reply. You need an operational runbook deciding whether to fix and safely replay, send an appropriate failure response to the manager, or fail the job for proper restart. Never silently drop a chunk from the business flow just because a queue exhausted retries.

In RabbitMQ, dead-lettering can trigger via reject/nack without requeue, TTL, queue limits, or delivery limits, depending on queue type and policy. **The durability of the DLQ path must also be verified**: some dead-lettering configurations have weaker transfer guarantees during broker failures; with quorum queues, review at-least-once dead-lettering according to your version and policy. Do not assume merely declaring a DLX guarantees zero loss for dead-lettered messages.

### Defining Practical Retry Limits

Choose retry counts based on your time budget, error recovery profile, and load impact. For example, a transient DB error might retry 3 times with 1 s, 2 s, 4 s backoff; however, if the DB is globally overloaded, every worker retrying simultaneously worsens DB pressure. Limit total concurrency, cap unacked deliveries, and track redelivery counts to detect poison messages.

## 10. Backpressure, Prefetch, and Load Capacity

Remote chunking scales processor/writer execution, but **the manager still reads and splits chunks**. The broker acts as a buffer between read speed and processing speed. If the manager consistently publishes faster than workers process, backlog grows, increasing disk/RAM usage, latency, and recovery time on failure.

| Parameter | Impact | Tuning decision |
| --- | --- | --- |
| `chunkSize` | Items per request; affects payload size and publish rate | Balance serialization cost, latency, transaction scope, and max message size |
| Worker concurrency | Requests processed concurrently | Size to CPU, RAM, DB connections, and downstream quotas |
| `prefetch` | Unacked deliveries held per consumer before the broker pauses | Enough to keep workers fed, not so high that consumers hoard chunks |
| Broker queue depth | Queued requests waiting | Monitor backlog; decide when to throttle the manager |
| Unacked count | Messages delivered to consumers but not yet ACKed | Detect stuck workers, slow processing, or broken ACK logic |
| Publisher confirm latency | Time for broker to confirm message durability | Reflects broker persistence/replication, connections, and disk |
| Reply latency / outstanding requests | Time from chunk send to `ChunkResponse` receipt | Determines timeouts and the in-flight chunk limit |

Example: 4 workers, each processing ~2 chunks/s, while the manager emits 15 chunks/s. Over 10 minutes, the request queue can grow by roughly `(15 - 8) × 600 = 4,200 chunks` if no throttle or variance intervenes. Increasing prefetch does not make a worker compute faster; it only pins more deliveries on that worker and can worsen load fairness.

For large workloads, **measure end-to-end throughput by committed chunks and replies confirmed by the manager**, not just messages published. Evaluate manager CPU (serialization, reader), worker CPU (processor), DB locks/connections, broker I/O, and network. If manager reading is the bottleneck, remote chunking may yield little gain; consider partitioning to distribute reading when data divides into independent ranges.

## 11. Job Restarts and What Happens When the Manager Crashes?

When a worker dies while the manager stays alive, broker redelivery can route the request to another worker as long as ACK/transactions are configured correctly. When **the manager dies**, recovery is trickier: durable request/reply queues keep messages from vanishing in the broker, yet **aggregator state, pending request tracking, and manager checkpoints may live partly in memory or metadata** depending on implementation and version.

Therefore, never assume "durable queues + Spring Batch JobRepository" automatically gives a seamless resume for every old in-flight request:

1. Identify the manager's `JobInstance`, `JobExecution`, `StepExecution`, and metadata before restarting.
2. Inspect remaining requests in the broker, unconsumed replies, and data already committed by workers in the target store.
3. Account for correlation/reply aggregation when a new manager/JobExecution starts; late-arriving replies must be handled intentionally.
4. Restart **the same JobInstance** when policy calls for it; avoid generating new identifying JobParameters that accidentally reprocess the entire source.
5. If chunks are re-dispatched, rely on business keys and idempotent writers to prevent duplicate effects; reconcile item/transaction counts.
6. If dispatch state is lost, maintain a reconciliation/replay runbook against source and target data. An outbox or chunk-tracking table may be necessary depending on required guarantees.

Note: `JobRepository` is the source of Spring Batch metadata, **not a broker**, and the broker holds in-flight messages, **not the business ledger**. A sound design coordinates all three: JobRepository, middleware, and target data.

## 12. Observability and Alerting in Operations

To pinpoint bottlenecks and prove the system is genuinely durable, monitor:

- **Manager:** chunks emitted, confirm successes/failures/timeouts, returned/unroutable counts, outstanding requests, matched replies, duplicate/late replies, Step duration.
- **Broker:** request/reply/DLQ depth, ready/unacked counts, redeliveries, consumer count, publisher confirm latency, free disk, flow control, connection/channel reconnects.
- **Worker:** chunk processing latency p50/p95/p99, commit throughput, retry count, DB rollbacks, serialization/schema errors, deduplicated events, poison message rate.
- **Database:** unique conflicts, lock waits, active connections, transaction latency, processed business ID counts, and inconsistency signals.
- **JobRepository:** `JobExecution` and `StepExecution` status, read/write/rollback counts; reconcile against the ledger or target tables rather than trusting counters alone.

Alert on **useful completion rate**: steadily rising queue backlog, stagnant unacked counts, reply latency over threshold, manager running without receiving replies, rising retries/DLQs, or target data reconciliation mismatches. Include `jobExecutionId`, `stepName`, `chunkSequence`, and message ID in logs/traces; avoid high-cardinality metric labels keyed by individual transaction IDs.

## 13. Failure Injection Test Scenarios

| Scenario | How to test | Expected correct outcome |
| --- | --- | --- |
| Broker restart while requests are queued | Stop and restart broker per runbook | Messages are preserved within durability guarantees; workers resume consuming |
| Routed publish succeeds, manager misses confirm | Cut connection right after broker receives publish | System can safely resend without duplicating business results |
| Worker crashes before DB commit | Kill worker after receive, before commit | Transaction rolls back; request is redelivered |
| Worker crashes right after DB commit before ACK | Kill worker in an injected fault window | Request may redeliver; ledger/unique key blocks duplicate writes |
| Reply not durably stored by broker | Induce reply publish/confirm failure | Do not ACK request prematurely; retry/outbox/reconciliation covers it |
| Reply arrives late or twice | Vary processing time, replay request | Correlation stays accurate; manager does not mis-complete a chunk |
| Manager crashes with many chunks in flight | Kill and restart the same JobInstance | In-flight reconciliation runbook works without losing or duplicating business events |
| Poison chunk | Send an item that fails deserialization/validation | Bounded retries, DLQ/quarantine, manager gets failure status or job fails cleanly |
| DB capacity exceeded | Increase workers/prefetch | Saturation appears via retries/locks; capping concurrency restores stability |

Tests must record **sent/ACKed/redelivered message counts**, committed DB row counts, blocked duplicates, and manager state. Simply verifying a broker restart succeeds **is not enough** to prove correctness across commit-vs-ACK failure windows. When injecting faults in real environments, use isolated test datasets and controlled cleanup/reconciliation.

## 14. Pre-Production Checklist

- [ ] Both request **and reply** queues/destinations are durable and match broker HA policy.
- [ ] Critical messages use appropriate delivery mode/persistence; **publisher confirms** and unroutable/returns checks are enabled.
- [ ] Consumers ACK only after processing/commit and reply protection complete per design; actual Spring Integration adapter behavior is verified.
- [ ] A **business** idempotency key and target unique constraint/ledger exist to tolerate redelivery.
- [ ] Required correlation/headers survive serialization, broker transit, adapters, and rolling deploys.
- [ ] Retries separate transient errors, data errors, and uncertain outcomes; backoff, limits, and DLQs are configured.
- [ ] Runbooks exist for DLQ chunks, lost replies, manager restarts, and leftover requests/replies.
- [ ] Queue depth, unacked counts, duplicate counts, reply latency, worker throughput, and actual committed data are measured.
- [ ] Chunk size, concurrency, prefetch, and broker node counts are sized to CPU, disk, network, DB connections, and recovery needs.
- [ ] Crashes before/after DB commit, before/after ACK, publisher confirm timeouts, and manager crashes have been tested with zero target data corruption.

## 15. Self-Check Exercises

**Exercise 1 — Distinguishing three ACKs.** The manager sends request R, and RabbitMQ returns a publisher confirm ACK. No worker has received the request yet. Can the chunk be marked complete? State what additional conditions are needed for the manager to confirm business completion.

**Exercise 2 — Crash after commit.** A worker added 100 points for transaction T, then crashed before sending ACK. The broker redelivers T to another worker. Design the key/ledger so total points still increase by only 100, and explain why an in-memory `HashSet` inside the worker is insufficient.

**Exercise 3 — Detecting backlog.** The manager publishes 24 chunks/s, and 6 workers each process 3 chunks/s. Assuming steady rates, by how many chunks does the backlog grow after 5 minutes? Which metrics would you check before scaling workers from 6 to 10?

**Exercise 4 — Late replies.** The manager restarts while 40 chunks still lack replies. One worker already committed data and published its reply to a durable queue. How would you reconcile `JobRepository`, messages, and the target table to avoid both losing items and writing duplicates? Why should you not immediately purge "old" replies without verifying?

## 16. Key Takeaways

Durable delivery in remote chunking is an **end-to-end problem**: the manager emits chunks, the broker stores and distributes them, workers commit, publish replies, and ACK, and the manager receives/correlates results before updating progress. Durable queues and persistent messages are only the starting point; you also need publisher confirms, well-timed ACKs, durable replies, retries/DLQs, and **idempotency at the target system**. Design for the reality that **a message can arrive more than once and a result may not be confirmed on time**. With that in place, you can scale out across many workers while keeping restarts, reconciliation, and operations safe.

**Official References:**

- [Spring Batch 5.2 — Scaling and Parallel Processing: Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/scalability.html)
- [Spring Batch 5.2 — Spring Batch Integration: Remote Chunking](https://docs.spring.io/spring-batch/reference/5.2/spring-batch-integration/sub-elements.html)
- [Spring Batch 5.2 — `ChunkRequest` API](https://www.springframework.org/spring-batch/docs/5.2.3/api/org/springframework/batch/integration/chunk/ChunkRequest.html)
- [RabbitMQ — Consumer Acknowledgements and Publisher Confirms](https://www.rabbitmq.com/docs/confirms)
- [RabbitMQ — Quorum Queues](https://www.rabbitmq.com/docs/quorum-queues)
- [Spring Integration — AMQP Inbound Channel Adapter](https://docs.spring.io/spring-integration/reference/amqp/inbound-channel-adapter.html)

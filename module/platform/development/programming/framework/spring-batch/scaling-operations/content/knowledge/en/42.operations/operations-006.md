# Replaying Dead-Letter Messages When Scaling Spring Batch

In high-volume data processing systems, a message routed to a **dead-letter queue (DLQ)** or **dead-letter topic (DLT)** is not necessarily permanently corrupt data. The cause might be a temporary downstream outage, a schema conversion bug, misconfigured consumers, or a record failing a business rule. **Replaying dead-letter messages** is the workflow of selecting, validating, and re-submitting those messages once the root cause of failure has been resolved.

In `SPRING_BATCH_SCALING_OPERATIONS`, replay must be designed alongside Spring Batch features such as chunk transactions, `JobRepository`, restart, partitioning, multi-threaded steps, and remote chunking. The goal is not merely to drain the DLQ: you must guarantee data is never applied twice, avoid choking the primary workload, and ensure outcomes can be reconciled.

## 1. Learning Outcomes

After completing this lesson, you will be able to:

- Distinguish between **in-flight retries**, **Spring Batch job restarts**, and **replaying messages from a DLQ/DLT**.
- Determine when messages are eligible for replay, which metadata to preserve, and which root causes must be fixed beforehand.
- Design a controlled replay pipeline with batching, idempotency, transactions, checkpoints, and load throttling.
- Operate and reconcile a replay campaign with RabbitMQ or Kafka in a distributed Spring Batch architecture.
- Recognize subtle pitfalls such as dead-letter loops, duplicate side effects, out-of-order updates, and replaying stale chunks after a job has already finished.

## 2. Where Does DLQ/DLT Fit in the Batch Pipeline?

A Spring Batch application can read data from databases, files, or message brokers. In architectures using RabbitMQ/Kafka, a message is typically sent to a DLQ/DLT once the consumer exhausts its retry budget or deems it non-processable. Applications may also persist failed records to a *quarantine* table for later remediation.

```mermaid
flowchart LR
    A[Producer / upstream] --> B[Primary queue or topic]
    B --> C[Consumer / batch worker]
    C --> D{Processed successfully?}
    D -- Yes --> E[Write result and acknowledge]
    D -- No --> F{Immediately retryable error?}
    F -- Yes --> G[Bounded retry with backoff]
    G --> C
    F -- No / retries exhausted --> H[DLQ / DLT / quarantine]
    H --> I[Triage, fix root cause, approve]
    I --> J[Controlled replay job]
    J --> K[Replay queue / topic]
    K --> C
```

These mechanisms do not replace one another:

| Mechanism | Scope | When to use | Key takeaway |
|---|---|---|---|
| Retry inside consumer or chunk | Same processing attempt, bounded retries | Timeouts, transient network errors, brief deadlocks | Use backoff; do not retry data errors indefinitely |
| Restart Spring Batch job | Reuses `JobRepository` state for a restartable `JobInstance` | Job or step failed and needs to resume from a valid checkpoint | Restarting does not automatically pull messages back from a DLQ |
| Replay DLQ/DLT | Messages already diverted from the primary stream | Root cause fixed; selected messages need redelivery | Counts as a fresh delivery; may collide with an earlier delivery |
| Rerun entire job with new parameters | An independent execution | Business logic requires recomputing the full dataset | Broad blast radius; prone to side effects without deduplication |

**Spring Batch note:** configuring `.retry(...)`, `.skip(...)`, or a `SkipListener` does not automatically create a broker DLQ. If you want to store skipped items, the application must implement its own error-persistence mechanism aligned with transaction boundaries.

## 3. When Is a Dead-Letter Message Eligible for Replay?

Never replay in bulk simply because DLQ depth is rising. First classify the failure cause and verify whether the current consumer version can process the message.

| Cause | Action before replay | Typical decision |
|---|---|---|
| Dependent service outage | Verify service recovery, check current error rate | Replay in small batches with rate limiting |
| Timeout or DB connection limit | Fix pool/timeouts, assess capacity and primary load | Replay when spare capacity exists; avoid peak spikes |
| Schema incompatibility | Update serializer/deserializer, add migration | Replay after consumers support the legacy payload format |
| Data violates business rules | Evaluate data fixability, obtain sign-off | Quarantine or discard with reason; never auto-replay |
| Deterministic code bug | Fix and deploy code, validate with representative sample | Replay after confirming the fix works |
| Duplicate, expired, or already-applied message | Check business key and target state | Skip with audit record; do not duplicate side effects |

Checklist before starting a replay:

1. Root cause identified and confirmed not to reproduce on a test sample.
2. Exact DLQ/DLT source, time window, tenant, event type, and candidate message set selected, with invalid records excluded.
3. Consumer is idempotent; schema, business state, and ordering remain compatible.
4. Message count, payload size, safe replay rate, and headroom of DB, broker, and downstream APIs estimated.
5. Pause criteria, approvers (if required by process), reconciliation method, and source retention policy defined.

Messages with missing payloads, bad checksums, unreadable encoding, or expired eligibility must remain in **quarantine** for investigation. Never purge a DLQ solely to shrink backlog metrics without a data-handling decision.

## 4. Retaining Enough Metadata to Replay Accurately

Storing only the payload is usually insufficient. Dead messages can originate from multiple topics/queues, partitions, and `JobExecution` runs. When replaying, you need to know **what failed, where it failed, why, and how many attempts occurred**.

An envelope for an internal DLQ storage table might look like this (illustrative values):

```json
{
  "messageId": "evt-order-8701",
  "eventType": "OrderConfirmed",
  "schemaVersion": 2,
  "source": {
    "broker": "kafka",
    "destination": "orders.events",
    "partition": 3,
    "offset": 105421
  },
  "batch": {
    "jobName": "syncOrdersJob",
    "jobExecutionId": 4821,
    "stepName": "processOrdersPartition2"
  },
  "failure": {
    "category": "DOWNSTREAM_TIMEOUT",
    "attempts": 4,
    "firstFailedAt": "2026-10-05T02:10:00Z"
  },
  "traceId": "trace-sample-42",
  "payload": {
    "orderId": "ORD-8701",
    "status": "CONFIRMED"
  }
}
```

Key fields include `messageId`/business key, `eventType`, `schemaVersion`, original destination, event timestamp, attempt count, error code, trace/correlation ID, and job/step/partition identifiers when applicable. You can also add `replayCampaignId`, `replayAttempt`, `replayedAt`, `operator`, and processing status for auditing.

- **RabbitMQ:** with a dead-letter exchange, the broker can attach an `x-death` header (origin, reason, death count, etc.). Configure dead-letter exchange, routing key, and bindings correctly; do not assume every message carries complete headers.
- **Kafka:** a DLQ is usually a separate *DLT topic* published by the application or framework (such as `DeadLetterPublishingRecoverer` in Spring Kafka), not an automatic feature on every consumer. Headers for topic, partition, offset, and exception depend on producer/recoverer configuration and must be verified.
- **Batch metadata:** `JobExecutionId`, `StepExecutionId`, and `partitionId` aid traceability, but are **not business idempotency keys**. A single message can be touched across multiple job runs.

Store only metadata and data necessary for recovery; avoid persisting sensitive data inside exception stack traces, and enforce access control, encryption, and retention policies aligned with data governance.

## 5. Choosing a Replay Strategy

| Strategy | Implementation | Advantages | Limitations and prerequisites |
|---|---|---|---|
| Republish directly from DLQ to original queue/topic | Operational tool or consumer reads DLQ and republishes | Simple for small counts and straightforward incidents | Hard to audit and throttle at scale; requires safe ack/commit |
| Replay via dedicated queue/topic | DLQ consumer forwards messages to a replay channel processed by concurrency-capped workers | Isolates recovery load from main traffic; easy to observe | Must decide ordering guarantees and share business logic |
| **Spring Batch recovery job** | Snapshot candidates into a manifest; reader fetches batches, writer stages outbox, publisher dispatches to broker | Checkpoints, metrics, partitioning, restartability, and scheduled control | Requires durable candidate store, duplicate handling, and reconciliation |

For a handful of messages, controlled manual republishing may suffice. When a DLQ holds tens of thousands to millions of messages, run a *replay campaign* with fixed filters, quotas, states, and auditing. A batch recovery job leverages chunking and partitioning without forcing primary consumers to scan the entire DLQ.

### Recommended recovery job flow

```mermaid
flowchart TD
    A[DLQ / DLT] --> B[Ingest into durable quarantine table]
    B --> C[Create approved candidate manifest]
    C --> D[Spring Batch replay job]
    D --> E[Chunk transaction: write replay outbox]
    E --> F[Outbox publisher]
    F --> G[Broker confirms publish]
    G --> H[Idempotent business consumer]
    H --> I[Reconcile terminal state]
    I --> J[Store campaign report]
```

In this design, **the manifest is an immutable list of IDs for a campaign**. Freezing the candidate set lets the job restart without shifting the underlying read set. The outbox table shares the same database and transaction as the replay step's write operation; the publisher polls the outbox, dispatches messages, and marks them published once the broker confirms. The publisher may still deliver a message more than once if a failure happens between broker acceptance and updating the row: consumers must remain idempotent.

Avoid using `JdbcPagingItemReader` to filter directly on `status = 'PENDING'` while updating `status` on read rows mid-pagination: a mutating query predicate can skip records. Read from an immutable manifest, split stable ID ranges, or use an explicitly checkpointed claim strategy.

## 6. Example: Spring Batch Writing an Outbox for Replay

Suppose an order-sync task hit a downstream API outage and failed messages were captured in a quarantine table. An operator selects eligible messages, generates a `campaignId`, and builds a manifest. Each manifest row maps to a `ReplayCandidate` containing a deterministic replay ID, original message ID, payload, and target destination.

Illustrative outbox schema using PostgreSQL:

```sql
CREATE TABLE replay_outbox (
    replay_id           UUID PRIMARY KEY,
    campaign_id         UUID NOT NULL,
    original_message_id VARCHAR(160) NOT NULL,
    destination         VARCHAR(255) NOT NULL,
    payload             TEXT NOT NULL,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at        TIMESTAMPTZ
);

CREATE INDEX idx_replay_outbox_unpublished
    ON replay_outbox (created_at)
    WHERE published_at IS NULL;
```

Writer configuration in Spring Batch 5 (using builder APIs with `JobRepository` and `PlatformTransactionManager`):

```java
import java.util.UUID;
import javax.sql.DataSource;
import org.springframework.batch.core.Step;
import org.springframework.batch.core.job.builder.JobBuilder;
import org.springframework.batch.core.Job;
import org.springframework.batch.core.repository.JobRepository;
import org.springframework.batch.core.step.builder.StepBuilder;
import org.springframework.batch.item.ItemReader;
import org.springframework.batch.item.ItemWriter;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;

record ReplayCandidate(
    UUID replayId,
    UUID campaignId,
    String originalMessageId,
    String destination,
    String payload
) {}

@Configuration
class DeadLetterReplayConfiguration {
    @Bean
    ItemWriter<ReplayCandidate> stageReplayWriter(DataSource dataSource) {
        JdbcTemplate jdbc = new JdbcTemplate(dataSource);
        return chunk -> {
            for (ReplayCandidate candidate : chunk.getItems()) {
                jdbc.update("""
                    INSERT INTO replay_outbox
                      (replay_id, campaign_id, original_message_id, destination, payload)
                    VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT (replay_id) DO NOTHING
                    """,
                    candidate.replayId(), candidate.campaignId(),
                    candidate.originalMessageId(), candidate.destination(),
                    candidate.payload());
            }
        };
    }

    @Bean
    Step replayDeadLetterStep(
        JobRepository repository,
        PlatformTransactionManager transactionManager,
        ItemReader<ReplayCandidate> approvedManifestReader,
        ItemWriter<ReplayCandidate> stageReplayWriter
    ) {
        return new StepBuilder("replayDeadLetterStep", repository)
            .<ReplayCandidate, ReplayCandidate>chunk(100, transactionManager)
            .reader(approvedManifestReader)
            .writer(stageReplayWriter)
            .build();
    }

    @Bean
    Job replayDeadLetterJob(JobRepository repository, Step replayDeadLetterStep) {
        return new JobBuilder("replayDeadLetterJob", repository)
            .start(replayDeadLetterStep)
            .build();
    }
}
```

This is the **staging** portion of the solution, not a complete application. `approvedManifestReader` must read from the approved ID list, maintain checkpoints on restart, and filter by the exact `campaignId` (typically injected via job parameters on a `@StepScope` bean). `replayId` must be generated **deterministically**—for example, a UUID derived from `(campaignId, originalMessageId)`—so rerunning the same campaign produces the same unique key. Avoid generating random UUIDs per read.

`ON CONFLICT (replay_id) DO NOTHING` ensures writing to the outbox does not insert duplicate rows when a chunk is re-executed. This syntax is PostgreSQL-specific; other databases require equivalent syntax. The `DataSource` used by `JdbcTemplate` and the step's transaction manager must participate in the same transaction for outbox writes. When spanning multiple DBs/transaction managers, redesign consistency boundaries accordingly.

The publisher runs separately: fetches rows where `published_at IS NULL`, claims them so two publishers cannot grab the same row, publishes with `originalMessageId` and `replayId`, waits for broker confirmation, and updates `published_at`. Note that `published_at` means **accepted by the broker**, not successfully processed by the downstream consumer. End-to-end acknowledgments or business reconciliation are still needed to confirm completion.

### Idempotency in replay consumers

A replay can repeat even when the publisher and broker behave properly, because a consumer may commit side effects and then lose connectivity before acknowledging the message. Therefore, consumers must deduplicate on the **original event ID or business key**, not solely on the campaign's `replayId`.

Example with PostgreSQL, in the **same transaction** as the business update:

```sql
INSERT INTO processed_event (event_id, processed_at)
VALUES (:originalMessageId, CURRENT_TIMESTAMP)
ON CONFLICT (event_id) DO NOTHING
RETURNING event_id;
```

If the statement returns no row, the event was already processed and the consumer skips the side effect. If a new row is returned, the consumer applies the business change inside **that exact same transaction**; on rollback, the dedup record rolls back too. The `processed_event` table must have a unique constraint on `event_id`. For workflows supporting intentional reprocessing (e.g., recomputing a new version), key deduplication on business rules rather than blindly blocking all prior event IDs.

**End-to-end exactly-once cannot be inferred solely from Spring Batch transactions, broker acknowledgments, or an outbox.** Across multiple services and data stores, design for duplicate delivery by making side effects idempotent or adding compensating actions.

## 7. RabbitMQ vs. Kafka: How Replay Differs

### RabbitMQ

Typically, the primary queue configures a dead-letter exchange (DLX) to route messages that are rejected/nacked without requeue, exceed TTL, or hit retry limits to a DLQ. To replay, an app or ops tool **publishes a new message** to the chosen exchange/routing key.

The safe pattern for a DLQ-draining consumer is: receive message → durably persist to staging/outbox or publish with broker confirm → **only then ack the DLQ message**. Acking before the next hop accepts risks losing the replay copy on a crash. If publishing succeeds but the DLQ ack fails, the message may arrive twice: deduplication handles that case.

Never rely on infinite `basicNack(requeue=true)` as a replay mechanism. It creates poison-message loops and starves consumers. Track replay attempt counts in application-managed metadata, enforce a cap, and route repeat failures back to quarantine with explicit reasons.

### Kafka

A DLT is typically a separate topic, such as `orders.events.DLT`, written by an application error handler/recoverer. The replay job reads DLT records by offset range or manifest and **produces a new record** to the target processing topic. The new record receives a new offset; there is no "reset single-record offset" operation on the primary topic equivalent to replaying an individual message.

Commit the DLT consumer offset only after data is durably staged or publishing is guaranteed under your chosen transactional design. When using Kafka transactions, understand their exact boundary; they do not automatically make external DB writes atomic. Preserve the original key if business rules require events for the same entity to stay on the same partition, and account for older replayed events arriving after newer ones.

| Aspect | RabbitMQ | Kafka |
|---|---|---|
| Dead-letter | Topology-configured DLX/queue | DLT topic typically published by app/framework |
| Removing from DLQ/DLT | Ack message after safe persistence/publish | Commit offset after safe persistence/publish |
| Ordering | Depends on queue and concurrency; republishing shifts position | Ordered per partition; replay appends at a new offset |
| Origin trail | Headers such as `x-death` (when present) | Topic/partition/offset and DLT headers (if written) |
| Sensitive points | Nack/requeue loops, publisher confirms | Offset commits, key/partitioning, transactional boundaries |

## 8. Connecting Replay to Spring Batch Scaling Models

Replaying adds real load onto live systems; the larger the worker pool, the higher the risk of overload and duplicate delivery.

| Model | Replay risks | Control measures |
|---|---|---|
| Multi-threaded step | Shared non-thread-safe reader/state; duplicate writes on retry | Per-partition readers or concurrency-safe readers; idempotent writers |
| Parallel steps | Steps may touch the same records or downstream systems | Isolate input slices, business locks, pool/connection caps |
| Local/remote partitioning | Two partitions receive overlapping ranges; restarts shift boundaries | Immutable manifest, disjoint ID partitions, independent checkpoints |
| Remote chunking | Stale chunk messages arrive after manager/worker state changed | Correlate `jobExecutionId`, `stepExecutionId`, `chunkId`; verify state and guard against replay |
| Multiple consumer instances | Replay triggers traffic bursts, lock contention, and connection saturation | Concurrency limits, backpressure, jittered retries |

Specifically for **remote chunking**, chunk coordination messages should never be blindly replayed once the original `JobExecution` has finished. First reconcile `JobRepository` status, target business writes, `chunkId`/correlation IDs, and manager/worker readiness. In most cases, a supported job/step restart or converting failed items into an independent recovery task is far safer than injecting stale chunk-protocol messages.

If a replay job is partitioned, each partition needs its own manifest slice, its own reader instance (`@StepScope` when appropriate), and separate progress metrics. Tune `gridSize`, thread counts, connection pools, broker prefetch, and dispatch rates against measured bottlenecks rather than scaling everything up at once.

## 9. Runbook for Operating a Replay Campaign

An operational workflow can follow these steps:

1. **Scope:** lock down DLQ/DLT source, message count and age, error categories, time window, tenants, and target destinations. Capture an immutable snapshot/manifest of approved IDs.
2. **Fix and canary test:** confirm the root issue is resolved; test a small representative batch in a controlled environment or safe lane and inspect final output data.
3. **Create campaign:** generate a unique `campaignId`, record expected message count, throughput/concurrency caps, run window, and pause criteria. Use job parameters to isolate campaigns so restart states never collide.
4. **Chunked staging:** Spring Batch reads the fixed manifest, writes to the outbox transactionally, and supports restarts via job state and unique keys; keep original failure records during reconciliation.
5. **Backpressure-aware publishing:** dispatch at a rate downstream systems tolerate; slow down or pause if APIs/DBs degrade. Never let replay exhaust connection pools or broker consumers needed by primary traffic.
6. **Reconcile:** distinguish candidates, staged, broker-confirmed, business-succeeded, deduplicated, newly failed, and remaining pending counts. Every record must end with a terminal status or explicit backlog reason.
7. **Close campaign:** archive logs/audits, parameters, code versions, outcomes, and disposition of unrecoverable messages. Apply data retention cleanup only after reconciliation passes.

Example: 12,000 messages failed during an inventory lookup API outage. Once the API recovers, operators select 10,500 still-valid messages into a manifest, canary-replay 100 messages, then ramp up based on API latency. Another 1,000 messages already handled via another path are marked `DEDUPLICATED` by the consumer, while schema-corrupt messages stay in quarantine. Never equate "10,500 messages published" with "10,500 business updates completed."

### Metrics to monitor

| Group | Recommended metrics/alerts | Purpose |
|---|---|---|
| Backlog | DLQ depth, oldest-message age, replay-eligible count | Track backlog size and recovery lag |
| Throughput | Replay staged/s, published/s, consumer success/s | Compare dispatch rate against actual processing rate |
| Quality | Re-dead-letter rate, errors by category, duplicate count | Detect unresolved root causes |
| Resources | DB pool saturation, CPU, heap, broker lag, downstream p95/p99 | Keep replay within resource budgets |
| Reconciliation | Pending/staged/published/processed/rejected per campaign | Ensure zero messages are silently dropped |

Example automatic pause triggers: re-dead-letter rate spikes above the canary baseline, downstream hits rate limits, DB connection pool nears exhaustion, or primary workload latency breaches operational thresholds. Thresholds must reflect system SLOs and empirical measurements.

## 10. Failure Scenarios Easy to Mishandle

**Scenario A — Crash after DB commit, before broker ack.** The message is redelivered; if the consumer only checks `replayId` while the original event was already processed in an earlier campaign, side effects repeat. Deduplicate on original event ID / business key within the same transaction as the data mutation.

**Scenario B — An item is skipped in Spring Batch and sent straight to DLQ from a callback.** If the callback calls the broker outside the transaction and the chunk subsequently rolls back, DB and broker states diverge. Use an outbox or transaction-aligned error persistence and build deduplication for restarts.

**Scenario C — Replaying an old event after a newer update.** An `OrderConfirmed` event arriving after `OrderCancelled` can overwrite newer state. Enforce version/sequence checks or conditional state transitions; keeping the original Kafka partition key only lowers risk partially and does not fix late replay arrivals.

**Scenario D — Workers drain DLQ in bulk and max out `gridSize`.** Replay saturates the DB, slows down the primary job, and triggers cascading retries/DLQs. Isolate connection budgets and throttle to downstream capacity rather than treating publisher throughput as the sole success metric.

**Scenario E — Job restarts while the candidate set shifts.** A reader paginating on `status = 'PENDING'` while the writer updates `status` skips records. Freeze the campaign ID list and use deterministic outbox keys for safe restarts.

## 11. Applied Exercise

You operate a Spring Batch job consuming payment events via Kafka and using remote partitioning for reconciliation. After a faulty deployment, 30,000 events land in the DLT topic. The primary system continues receiving live events.

Design a replay plan answering these questions:

1. What minimum metadata must be stored to trace the original event, topic/partition/offset, and associated `JobExecution`?
2. How do you select the exact 30,000 events while excluding events already reconciled or expired?
3. How do you guarantee a crash between `publish`, `ack/commit`, and DB updates never produces duplicate payments or reconciliations?
4. Should you use a dedicated replay queue/topic or push back to the primary topic? What determines concurrency limits and ordering?
5. Which metrics prove the campaign is genuinely complete rather than merely showing the publisher drained all messages?

**Reference hints:** create an approved manifest and idempotency keys per event/business entity; use chunked Spring Batch outbox staging; confirm publishes; enforce version/state checks and deduplication in consumers; cap load by lag and resource headroom; reconcile every state to terminal business outcomes. With remote partitioning, replay only independent business payloads after checking prior job status—never replay expired chunk-coordination messages.

## 12. Takeaways to Remember

- Replay is a **stateful, verifiable recovery workflow**, not an operation of swapping routing keys and endlessly resending.
- Spring Batch provides chunks, checkpoints, restarts, and partitioning for recovery jobs; broker publishing and business processing still require idempotency, transactions/outboxes, and backpressure control.
- Ack/commit or publisher confirms prove only one leg of a message's journey. Correctness must be verified at final business state.
- Every campaign needs strict scope boundaries, preserved origin evidence, categorized repeat failures, and clear pause/reconciliation controls.
